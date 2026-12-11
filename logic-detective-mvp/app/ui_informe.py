from __future__ import annotations

import html
import re
from collections.abc import Callable, MutableMapping
from dataclasses import dataclass
from datetime import datetime
from typing import Any

from nicegui import app as nicegui_app
from nicegui import ui

from app.ui import (
    DIFICULTAD_UI,
    NOMBRE_APLICACION,
    STORAGE_KEY_CONSULTAS,
    ApiConexionError,
    ApiConflictoError,
    ApiConsultaClient,
    ApiError,
    ApiNoEncontradoError,
    ApiRespuestaError,
    guardar_consulta_usuario,
    inyectar_estilos_base,
    obtener_mapa_consultas,
    ruta_interna_nicegui,
    url_consulta,
)

AVISO_SIMULACION_ACADEMICA = (
    "Simulación académica · Todo diagnóstico, puntaje, justificación lógica y "
    "recomendación farmacológica proviene exclusivamente del motor experto en SWI-Prolog. "
    "Este informe tiene propósito educativo y no sustituye una evaluación clínica real."
)

NIVEL_PROB_INFORME_UI: dict[str, tuple[str, str]] = {
    "alta": ("Alta", "bg-emerald-50 text-emerald-800 border border-emerald-200"),
    "media": ("Media", "bg-amber-50 text-amber-800 border border-amber-200"),
    "baja": ("Baja", "bg-sky-50 text-sky-800 border border-sky-200"),
    "descartada": ("Descartada", "bg-rose-50 text-rose-800 border border-rose-200"),
    "sin_evidencia": ("Sin evidencia", "bg-slate-100 text-slate-600 border border-slate-200"),
}

ETIQUETAS_TIPO_MOTIVO: dict[str, str] = {
    "alergia": "Alergia",
    "embarazo": "Embarazo",
    "edad": "Restricción de edad",
    "interaccion": "Interacción farmacológica",
    "contraindicacion_diagnostico": "Contraindicación por diagnóstico",
    "contraindicacion_cronica": "Enfermedad crónica",
}


@dataclass
class EnvioDiagnosticoResult:
    """Resultado seguro del envío de diagnóstico sin reintentos automáticos del POST."""

    estado: str  # "enviado" | "ya_completado" | "no_procesado" | "incierto" | "no_encontrada" | "error"
    informe: dict[str, Any] | None = None
    mensaje: str = ""


@dataclass
class InformeCargaResult:
    """Resultado de lectura de GET /api/consulta/{consulta_id}/informe."""

    estado: str  # "ok" | "pendiente" | "no_encontrada" | "error"
    informe: dict[str, Any] | None = None
    mensaje: str = ""


def _formatear_fecha_iso(iso_str: str | None) -> str:
    if not iso_str:
        return "No registrada"
    try:
        dt = datetime.fromisoformat(str(iso_str).replace("Z", "+00:00"))
        return dt.strftime("%Y-%m-%d %H:%M:%S UTC")
    except Exception:
        return str(iso_str)


def _formatear_lista_clinica(items: Any, vacio: str) -> list[str]:
    if not isinstance(items, list) or not items:
        return [vacio]
    limpios = [str(x).replace("_", " ").strip() for x in items if str(x).strip()]
    return limpios or [vacio]


def _es_vacio_clinico(texto: str) -> bool:
    return texto.strip().lower() in {"ninguna", "ninguno", "sin registros", "no reporta"}


def _mapa_nombres_candidatas(informe: dict[str, Any]) -> dict[str, str]:
    candidatas = informe.get("enfermedades_candidatas")
    if not isinstance(candidatas, list):
        return {}
    return {
        str(c.get("enfermedad_id")): str(c.get("nombre") or c.get("enfermedad_id"))
        for c in candidatas
        if isinstance(c, dict) and c.get("enfermedad_id")
    }


def _nombre_enfermedad(enf_id: str | None, mapa_nombres: dict[str, str]) -> str:
    if not enf_id:
        return "No determinado"
    return mapa_nombres.get(enf_id, str(enf_id).replace("_", " ").capitalize())


def _limpiar_referencia_consulta(
    user_storage: MutableMapping[str, Any], consulta_id: str
) -> None:
    mapa = obtener_mapa_consultas(user_storage)
    nuevo = {cid: cons for cid, cons in mapa.items() if cons != consulta_id}
    if len(nuevo) != len(mapa):
        user_storage[STORAGE_KEY_CONSULTAS] = nuevo


async def verificar_estado_tras_incertidumbre(
    api_client: ApiConsultaClient, consulta_id: str
) -> EnvioDiagnosticoResult:
    """Verifica mediante endpoints de solo lectura si el servidor ya procesó el diagnóstico."""
    try:
        informe = await api_client.obtener_informe(consulta_id)
        return EnvioDiagnosticoResult(
            estado="ya_completado",
            informe=informe,
            mensaje=(
                "El servidor confirmó que el diagnóstico ya fue procesado y el informe final está disponible."
            ),
        )
    except ApiConflictoError:
        return EnvioDiagnosticoResult(
            estado="no_procesado",
            mensaje=(
                "Se verificó en el servidor que el diagnóstico todavía no fue registrado. "
                "Podés intentar confirmarlo nuevamente."
            ),
        )
    except ApiNoEncontradoError as exc:
        return EnvioDiagnosticoResult(estado="no_encontrada", mensaje=str(exc))
    except ApiError:
        pass

    # Respaldo de solo lectura contra el estado de la sesión
    try:
        estado_data = await api_client.obtener_estado_consulta(consulta_id)
    except ApiError as exc:
        return EnvioDiagnosticoResult(
            estado="incierto",
            mensaje=(
                "No se pudo establecer conexión para confirmar si el servidor procesó el diagnóstico. "
                f"Verificá nuevamente antes de reenviar ({exc})."
            ),
        )

    if estado_data is None:
        return EnvioDiagnosticoResult(
            estado="no_encontrada",
            mensaje=f"La consulta '{consulta_id}' ya no existe en el servidor.",
        )

    sesion = estado_data.get("sesion") or {}
    if sesion.get("estado") == "completado":
        return EnvioDiagnosticoResult(
            estado="ya_completado",
            informe=None,
            mensaje=(
                "El servidor indica que la consulta ya está completada. "
                "Podés abrir el informe final guardado."
            ),
        )

    return EnvioDiagnosticoResult(
        estado="no_procesado",
        mensaje=(
            "La consulta sigue en curso en el servidor sin diagnóstico emitido. "
            "Podés intentar enviarlo nuevamente."
        ),
    )


async def enviar_diagnostico_seguro(
    api_client: ApiConsultaClient,
    consulta_id: str,
    diagnostico: str,
    observaciones: str | None = None,
) -> EnvioDiagnosticoResult:
    """Envía POST /api/consulta/{consulta_id}/diagnosticar una sola vez.

    Si se pierde la conexión durante el POST, NO reintenta automáticamente el POST:
    verifica primero el estado/informe en modo solo lectura antes de permitir otro envío.
    """
    try:
        informe = await api_client.emitir_diagnostico(
            consulta_id=consulta_id,
            diagnostico=diagnostico,
            observaciones=observaciones,
        )
        return EnvioDiagnosticoResult(
            estado="enviado",
            informe=informe,
            mensaje="Diagnóstico confirmado y registrado correctamente.",
        )
    except ApiConexionError:
        verificacion = await verificar_estado_tras_incertidumbre(
            api_client, consulta_id
        )
        if verificacion.estado == "ya_completado":
            verificacion.mensaje = (
                "Se perdió la conexión durante el envío, pero el servidor confirmó que "
                "el diagnóstico ya fue procesado y el informe está disponible."
            )
        elif verificacion.estado == "no_procesado":
            verificacion.mensaje = (
                "Se perdió la conexión durante el envío y el servidor confirmó que el "
                "diagnóstico no fue registrado. Podés intentar enviarlo nuevamente."
            )
        elif verificacion.estado == "incierto":
            verificacion.mensaje = (
                "Se perdió la conexión y no se pudo confirmar si el servidor procesó el envío. "
                "Usá «Verificar estado» antes de volver a enviar para evitar duplicados."
            )
        return verificacion
    except ApiNoEncontradoError as exc:
        return EnvioDiagnosticoResult(estado="no_encontrada", mensaje=str(exc))
    except ApiRespuestaError as exc:
        return EnvioDiagnosticoResult(estado="error", mensaje=str(exc))


async def cargar_informe_consulta(
    api_client: ApiConsultaClient,
    consulta_id: str,
    user_storage: MutableMapping[str, Any],
) -> InformeCargaResult:
    """Carga el informe guardado mediante lectura pura: GET /api/consulta/{consulta_id}/informe."""
    try:
        informe = await api_client.obtener_informe(consulta_id)
    except ApiNoEncontradoError as exc:
        _limpiar_referencia_consulta(user_storage, consulta_id)
        return InformeCargaResult(estado="no_encontrada", mensaje=str(exc))
    except ApiConflictoError as exc:
        return InformeCargaResult(estado="pendiente", mensaje=exc.detail)
    except ApiError as exc:
        return InformeCargaResult(estado="error", mensaje=str(exc))

    caso = informe.get("caso")
    caso_id = str((caso or {}).get("caso_id") or "").strip() if isinstance(caso, dict) else ""
    if caso_id:
        guardar_consulta_usuario(user_storage, caso_id, consulta_id)

    return InformeCargaResult(estado="ok", informe=informe)


def nombre_archivo_informe(informe: dict[str, Any], consulta_id: str) -> str:
    caso = informe.get("caso") if isinstance(informe.get("caso"), dict) else {}
    caso_id = str((caso or {}).get("caso_id") or "caso").strip()
    slug_caso = re.sub(r"[^a-zA-Z0-9_-]+", "_", caso_id).strip("_") or "caso"
    slug_cons = re.sub(r"[^a-zA-Z0-9_-]+", "_", consulta_id).strip("_") or "consulta"
    return f"informe_{slug_caso}_{slug_cons}.html"


def generar_informe_html(informe: dict[str, Any]) -> str:
    """Genera una copia HTML autónoma y legible a partir exclusivamente de los datos del informe."""
    e = html.escape
    mapa_nombres = _mapa_nombres_candidatas(informe)
    consulta_id = str(informe.get("consulta_id") or "Sin ID")
    investigador = str(informe.get("investigador") or "No especificado")
    iniciada = _formatear_fecha_iso(informe.get("iniciada_en"))
    finalizada = _formatear_fecha_iso(informe.get("finalizada_en"))

    caso = informe.get("caso") if isinstance(informe.get("caso"), dict) else {}
    paciente = informe.get("paciente") if isinstance(informe.get("paciente"), dict) else {}
    eval_inv = (
        informe.get("evaluacion_investigador")
        if isinstance(informe.get("evaluacion_investigador"), dict)
        else {}
    )
    conc_sesion = (
        informe.get("conclusion_sesion")
        if isinstance(informe.get("conclusion_sesion"), dict)
        else {}
    )
    conc_prolog = (
        informe.get("conclusion_prolog")
        if isinstance(informe.get("conclusion_prolog"), dict)
        else {}
    )
    trat_emitido = (
        informe.get("tratamiento_recomendado")
        if isinstance(informe.get("tratamiento_recomendado"), dict)
        else {}
    )
    trat_prolog = (
        informe.get("tratamiento_segun_prolog")
        if isinstance(informe.get("tratamiento_segun_prolog"), dict)
        else {}
    )
    justif = (
        informe.get("justificacion_logica")
        if isinstance(informe.get("justificacion_logica"), dict)
        else {}
    )
    contrad_ses = (
        informe.get("contradicciones_descubiertas")
        if isinstance(informe.get("contradicciones_descubiertas"), dict)
        else {}
    )
    contrad_all = (
        informe.get("contradicciones")
        if isinstance(informe.get("contradicciones"), dict)
        else {}
    )
    bitacora = informe.get("bitacora") if isinstance(informe.get("bitacora"), list) else []

    def _html_conclusion(titulo: str, conc: dict[str, Any]) -> str:
        dmp = conc.get("diagnostico_mas_probable")
        if isinstance(dmp, dict) and dmp.get("enfermedad"):
            dmp_txt = (
                f"<strong>{e(_nombre_enfermedad(dmp.get('enfermedad'), mapa_nombres))}</strong> "
                f"(<code>{e(str(dmp.get('enfermedad')))}</code>) · "
                f"Puntaje del motor académico: <strong>{e(str(dmp.get('puntaje', 0)))} pts</strong> · "
                f"Nivel: {e(str(dmp.get('nivel', '—')))}"
            )
        else:
            dmp_txt = "Sin evidencia suficiente para determinar un diagnóstico más probable."

        filas_rank = []
        for item in conc.get("ranking_probabilidades") or []:
            eid = str(item.get("enfermedad") or "")
            filas_rank.append(
                f"<tr><td>{e(_nombre_enfermedad(eid, mapa_nombres))} <code>({e(eid)})</code></td>"
                f"<td>{e(str(item.get('puntaje', 0)))} pts</td>"
                f"<td>{e(str(item.get('nivel', '—')))}</td></tr>"
            )
        tabla_rank = (
            "<table><thead><tr><th>Enfermedad candidata</th><th>Puntaje (motor académico)</th><th>Nivel</th></tr></thead>"
            f"<tbody>{''.join(filas_rank)}</tbody></table>"
            if filas_rank
            else "<p>Sin ranking disponible.</p>"
        )

        desc_items = [
            f"<li><strong>{e(_nombre_enfermedad(d.get('enfermedad'), mapa_nombres))}</strong>: {e(str(d.get('motivo', '')))}</li>"
            for d in (conc.get("diagnosticos_descartados") or [])
        ]
        alarmas_items = [
            f"<li><code>{e(str(a.get('evidencia_id', '')))}</code>: {e(str(a.get('motivo', '')))}</li>"
            for a in (conc.get("sintomas_alarma") or [])
        ]
        return (
            f"<div class='card'><h3>{e(titulo)}</h3>"
            f"<p><strong>Diagnóstico más probable:</strong> {dmp_txt}</p>"
            f"{tabla_rank}"
            + (f"<h4>Diagnósticos descartados</h4><ul>{''.join(desc_items)}</ul>" if desc_items else "")
            + (f"<h4>Síntomas de alarma</h4><ul>{''.join(alarmas_items)}</ul>" if alarmas_items else "")
            + "</div>"
        )

    def _html_tratamiento(titulo: str, trat: dict[str, Any]) -> str:
        if not trat:
            return f"<div class='card'><h3>{e(titulo)}</h3><p>Sin datos de tratamiento devueltos por la API.</p></div>"
        diag_t = str(trat.get("diagnostico") or "")
        ref = trat.get("referencia_medica") if isinstance(trat.get("referencia_medica"), dict) else {}
        seguros = trat.get("medicamentos_seguros") or []
        descartados = trat.get("medicamentos_descartados") or []
        alternativas = trat.get("alternativas_seguras") or []

        ref_html = ""
        if ref.get("requiere_referencia"):
            ref_html = (
                f"<div class='alert warn'><strong>Referencia médica recomendada:</strong> "
                f"{e(str(ref.get('motivo') or 'Indicada por el motor lógico.'))}</div>"
            )

        if seguros:
            seg_rows = "".join(
                f"<tr><td>{e(str(m.get('nombre', m.get('medicamento_id', ''))))} "
                f"<code>({e(str(m.get('medicamento_id', '')))})</code></td>"
                f"<td>{e(str(m.get('dosis_referencia', 'No especificada')))}</td></tr>"
                for m in seguros
            )
            seg_html = (
                "<h4>Medicamentos recomendados (seguros)</h4>"
                "<table><thead><tr><th>Medicamento</th><th>Dosis de referencia</th></tr></thead>"
                f"<tbody>{seg_rows}</tbody></table>"
            )
        else:
            motivo_sin = str(ref.get("motivo") or "El motor no devolvió medicamentos recomendados para este perfil.")
            seg_html = (
                "<h4>Medicamentos recomendados (seguros)</h4>"
                f"<p>No se recomendaron medicamentos seguros. Motivo: {e(motivo_sin)}</p>"
            )

        desc_html = ""
        if descartados:
            desc_rows = "".join(
                f"<tr><td>{e(str(m.get('nombre', m.get('medicamento_id', ''))))}</td>"
                f"<td>{e(ETIQUETAS_TIPO_MOTIVO.get(str(m.get('tipo_motivo', '')), str(m.get('tipo_motivo', '—'))))}</td>"
                f"<td>{e(str(m.get('motivo', '')))}</td></tr>"
                for m in descartados
            )
            desc_html = (
                "<h4>Medicamentos descartados</h4>"
                "<table><thead><tr><th>Medicamento</th><th>Categoría</th><th>Justificación</th></tr></thead>"
                f"<tbody>{desc_rows}</tbody></table>"
            )

        alt_html = ""
        if alternativas:
            alt_rows = "".join(
                f"<tr><td><code>{e(str(a.get('medicamento_descartado', '')))}</code></td>"
                f"<td><code>{e(str(a.get('alternativa_id', '')))}</code></td>"
                f"<td>{e(str(a.get('dosis_referencia', 'No especificada')))}</td></tr>"
                for a in alternativas
            )
            alt_html = (
                "<h4>Alternativas seguras</h4>"
                "<table><thead><tr><th>En reemplazo de</th><th>Alternativa</th><th>Dosis de referencia</th></tr></thead>"
                f"<tbody>{alt_rows}</tbody></table>"
            )

        return (
            f"<div class='card'><h3>{e(titulo)} — {e(_nombre_enfermedad(diag_t, mapa_nombres))}</h3>"
            f"{ref_html}{seg_html}{desc_html}{alt_html}</div>"
        )

    def _html_contradicciones(titulo: str, cont: dict[str, Any]) -> str:
        entre = cont.get("entre_declaraciones") or []
        con_ev = cont.get("con_evidencias") or []
        if not entre and not con_ev:
            return f"<h4>{e(titulo)}</h4><p>Sin contradicciones detectadas.</p>"
        items = [
            f"<li><strong>Declaración vs Declaración</strong> (<code>{e(str(c.get('declaracion_1', '')))}</code> ↔ "
            f"<code>{e(str(c.get('declaracion_2', '')))}</code>): {e(str(c.get('explicacion', '')))}</li>"
            for c in entre
        ] + [
            f"<li><strong>Declaración vs Evidencia</strong> (<code>{e(str(c.get('declaracion_id', '')))}</code> ↔ "
            f"<code>{e(str(c.get('evidencia_id', '')))}</code>): {e(str(c.get('explicacion', '')))}</li>"
            for c in con_ev
        ]
        return f"<h4>{e(titulo)} ({len(items)})</h4><ul>{''.join(items)}</ul>"

    def _html_reglas_diag(titulo: str, reglas: list[dict[str, Any]]) -> str:
        if not reglas:
            return f"<h4>{e(titulo)}</h4><p>Sin reglas activadas.</p>"
        lis = "".join(
            f"<li><code>{e(str(r.get('regla_id', '')))}</code> [{e(str(r.get('categoria', '')))}]: "
            f"{e(str(r.get('detalle', '')))}</li>"
            for r in reglas
        )
        return f"<h4>{e(titulo)} ({len(reglas)})</h4><ul>{lis}</ul>"

    reglas_trat = justif.get("reglas_tratamiento") or []
    reglas_trat_html = (
        "<h4>Reglas de evaluación farmacológica ("
        + str(len(reglas_trat))
        + ")</h4><ul>"
        + "".join(
            f"<li><code>{e(str(r.get('medicamento_id', '')))}</code> [{e(str(r.get('estado', '')))}]: "
            f"{e(str(r.get('detalle', '')))}</li>"
            for r in reglas_trat
        )
        + "</ul>"
        if reglas_trat
        else "<h4>Reglas de evaluación farmacológica</h4><p>Sin reglas registradas.</p>"
    )

    bitacora_rows = "".join(
        f"<tr><td>#{e(str(b.get('paso', '')))}</td>"
        f"<td><code>{e(str(b.get('accion', '')))}</code></td>"
        f"<td>{e(_formatear_fecha_iso(b.get('timestamp')))}</td>"
        f"<td>{e(str(b.get('detalle', '')))}</td></tr>"
        for b in bitacora
    )
    bitacora_html = (
        "<table><thead><tr><th>Paso</th><th>Acción</th><th>Fecha/Hora</th><th>Detalle</th></tr></thead>"
        f"<tbody>{bitacora_rows}</tbody></table>"
        if bitacora_rows
        else "<p>Sin entradas registradas en la bitácora.</p>"
    )

    diag_emitido = str(eval_inv.get("diagnostico_emitido") or "")
    acierto_txt = "Sí (coincide con el diagnóstico más probable del caso completo)" if eval_inv.get("acierto_diagnostico") else "No (difiere del diagnóstico más probable del caso completo)"
    ev_suf_txt = "Sí" if eval_inv.get("evidencia_suficiente") else "No"
    resp_ses_txt = "Sí" if eval_inv.get("respaldado_por_evidencia_descubierta") else "No"
    obs_txt = str(eval_inv.get("observaciones") or "").strip()
    adv_txt = str(eval_inv.get("advertencia") or "").strip()

    trat_extra_html = ""
    if trat_prolog and trat_prolog.get("diagnostico") != trat_emitido.get("diagnostico"):
        trat_extra_html = _html_tratamiento(
            "Tratamiento según el diagnóstico más probable de Prolog (caso completo)",
            trat_prolog,
        )

    return f"""<!DOCTYPE html>
<html lang="es">
<head>
  <meta charset="utf-8" />
  <title>Informe Final · {e(str(caso.get('titulo') or consulta_id))} · {e(NOMBRE_APLICACION)}</title>
  <style>
    body {{ font-family: 'Segoe UI', system-ui, -apple-system, sans-serif; color: #0f172a; background: #f8fafc; margin: 0; padding: 24px; line-height: 1.5; }}
    .wrap {{ max-width: 960px; margin: 0 auto; }}
    .banner {{ background: #0f172a; color: #f8fafc; padding: 20px 24px; border-radius: 12px; margin-bottom: 18px; }}
    .banner h1 {{ margin: 0 0 6px 0; font-size: 24px; }}
    .banner p {{ margin: 4px 0; color: #cbd5e1; font-size: 13px; }}
    .card {{ background: #ffffff; border: 1px solid #e2e8f0; border-radius: 12px; padding: 18px 20px; margin-bottom: 16px; }}
    h2 {{ margin: 0 0 12px 0; font-size: 18px; color: #0f766e; border-bottom: 1px solid #e2e8f0; padding-bottom: 6px; }}
    h3 {{ margin: 0 0 10px 0; font-size: 16px; color: #0f172a; }}
    h4 {{ margin: 14px 0 6px 0; font-size: 14px; color: #334155; }}
    table {{ width: 100%; border-collapse: collapse; margin: 8px 0 12px 0; font-size: 13px; }}
    th, td {{ border: 1px solid #e2e8f0; padding: 8px 10px; text-align: left; vertical-align: top; }}
    th {{ background: #f1f5f9; font-weight: 600; }}
    code {{ background: #f1f5f9; padding: 1px 5px; border-radius: 4px; font-size: 12px; }}
    .alert {{ padding: 10px 14px; border-radius: 8px; margin: 10px 0; font-size: 13px; }}
    .alert.warn {{ background: #fffbeb; border: 1px solid #fde68a; color: #92400e; }}
    .alert.info {{ background: #f0fdfa; border: 1px solid #99f6e4; color: #115e59; }}
    ul {{ margin: 6px 0 10px 18px; padding: 0; font-size: 13px; }}
    li {{ margin-bottom: 4px; }}
  </style>
</head>
<body>
  <div class="wrap">
    <div class="banner">
      <h1>{e(NOMBRE_APLICACION)} — Informe Final</h1>
      <p>Caso: <strong>{e(str(caso.get('titulo') or 'Sin título'))}</strong> (<code>{e(str(caso.get('caso_id') or ''))}</code>) · Dificultad: {e(str(caso.get('dificultad') or '—'))}</p>
      <p>Consulta: <code>{e(consulta_id)}</code> · Investigador: {e(investigador)} · Inicio: {e(iniciada)} · Fin: {e(finalizada)}</p>
    </div>

    <div class="alert info">{e(AVISO_SIMULACION_ACADEMICA)}</div>

    <div class="card">
      <h2>Caso y Paciente</h2>
      <p><strong>Motivo de consulta:</strong> {e(str(caso.get('motivo') or 'No especificado'))}</p>
      <p><strong>Paciente:</strong> {e(str(paciente.get('nombre') or 'No registrado'))} · Edad: {e(str(paciente.get('edad', '—')))} años · Peso: {e(str(paciente.get('peso_kg', '—')))} kg · Embarazo: {e(str(paciente.get('embarazo', 'no')))}</p>
      <p><strong>Alergias:</strong> {e(', '.join(_formatear_lista_clinica(paciente.get('alergias'), 'ninguna')))}</p>
      <p><strong>Enfermedades crónicas:</strong> {e(', '.join(_formatear_lista_clinica(paciente.get('enfermedades_cronicas'), 'ninguna')))}</p>
      <p><strong>Medicamentos actuales:</strong> {e(', '.join(_formatear_lista_clinica(paciente.get('medicamentos_actuales'), 'ninguno')))}</p>
    </div>

    <div class="card">
      <h2>Evaluación del Investigador</h2>
      <p><strong>Diagnóstico enviado:</strong> {e(_nombre_enfermedad(diag_emitido, mapa_nombres))} (<code>{e(diag_emitido)}</code>)</p>
      <p><strong>Acierto diagnóstico:</strong> {e(acierto_txt)}</p>
      <p><strong>Evidencia suficiente descubierta en la sesión:</strong> {e(ev_suf_txt)}</p>
      <p><strong>Respaldado por lo descubierto en la sesión:</strong> {e(resp_ses_txt)}</p>
      {f"<p><strong>Observaciones del investigador:</strong> {e(obs_txt)}</p>" if obs_txt else ""}
      {f"<div class='alert warn'><strong>Advertencia del backend:</strong> {e(adv_txt)}</div>" if adv_txt else ""}
    </div>

    {_html_conclusion("Conclusión según evidencia descubierta en la sesión", conc_sesion)}
    {_html_conclusion("Conclusión según el caso completo en Prolog", conc_prolog)}

    {_html_tratamiento("Tratamiento recomendado para el diagnóstico emitido", trat_emitido)}
    {trat_extra_html}

    <div class="card">
      <h2>Explicación Lógica y Contradicciones</h2>
      {_html_reglas_diag("Reglas diagnósticas activadas en la sesión", list(justif.get("reglas_diagnostico_sesion") or []))}
      {_html_reglas_diag("Reglas diagnósticas del caso completo", list(justif.get("reglas_diagnostico") or []))}
      {reglas_trat_html}
      {_html_contradicciones("Contradicciones descubiertas en la sesión", contrad_ses)}
      {_html_contradicciones("Contradicciones totales del caso", contrad_all)}
    </div>

    <div class="card">
      <h2>Bitácora de Investigación ({len(bitacora)} pasos)</h2>
      {bitacora_html}
    </div>
  </div>
</body>
</html>
"""


def registrar_pagina_informe(
    api_client_factory: Callable[[], ApiConsultaClient],
) -> None:
    """Registra la vista pública /ui/consulta/{consulta_id}/informe bajo el montaje /ui."""

    @ui.page("/consulta/{consulta_id}/informe")
    async def pagina_informe(consulta_id: str) -> None:
        ui.page_title(f"Informe Final {consulta_id} · {NOMBRE_APLICACION}")
        inyectar_estilos_base()

        api_client = api_client_factory()
        estado: dict[str, Any] = {
            "cargando": True,
            "resultado_estado": "cargando",  # ok | pendiente | no_encontrada | error
            "mensaje": "",
            "informe": None,
        }

        root_notificaciones = ui.element("div").classes("hidden")

        def _notificar(mensaje: str, tipo: str = "info") -> None:
            with root_notificaciones:
                ui.notify(mensaje, type=tipo, position="bottom-right", timeout=4500)

        def _ir_inicio() -> None:
            with root_notificaciones:
                ui.navigate.to(ruta_interna_nicegui("/ui/"))

        def _ir_investigacion() -> None:
            with root_notificaciones:
                ui.navigate.to(ruta_interna_nicegui(url_consulta(consulta_id)))

        def _descargar_informe() -> None:
            informe_actual = estado.get("informe")
            if not isinstance(informe_actual, dict):
                _notificar("No hay un informe cargado para descargar.", tipo="warning")
                return
            contenido_html = generar_informe_html(informe_actual).encode("utf-8")
            nombre_archivo = nombre_archivo_informe(informe_actual, consulta_id)
            with root_notificaciones:
                ui.download(
                    contenido_html,
                    filename=nombre_archivo,
                    media_type="text/html; charset=utf-8",
                )
            _notificar(f"Descargando copia del informe ({nombre_archivo}).", tipo="positive")

        # --- Encabezado superior ---
        with ui.header(elevated=False).classes(
            "bg-white/95 backdrop-blur border-b border-slate-200 text-slate-900 px-4 sm:px-6 py-3"
        ):
            with ui.row().classes(
                "w-full max-w-7xl mx-auto items-center justify-between gap-3 flex-wrap"
            ):
                with ui.row().classes("items-center gap-2.5 flex-wrap"):
                    ui.button(
                        "Volver al inicio",
                        icon="arrow_back",
                        on_click=_ir_inicio,
                    ).props("outline dense no-caps color=teal-8").classes(
                        "font-semibold rounded-lg px-3"
                    )
                    ui.button(
                        "Ver investigación",
                        icon="science",
                        on_click=_ir_investigacion,
                    ).props("flat dense no-caps color=teal-8").classes(
                        "font-semibold rounded-lg px-2.5"
                    )
                    with ui.row().classes("items-center gap-2"):
                        ui.icon("assignment_turned_in", size="22px").classes(
                            "text-emerald-700"
                        )
                        with ui.column().classes("gap-0"):
                            ui.label("Informe Final").classes(
                                "text-sm sm:text-base font-bold text-slate-900 leading-tight"
                            )
                            ui.label(NOMBRE_APLICACION).classes(
                                "text-xs text-slate-500 leading-tight"
                            )

                with ui.row().classes("items-center gap-2 flex-wrap"):
                    ui.label(f"Sesión: {consulta_id}").classes(
                        "text-xs font-mono font-semibold text-emerald-900 bg-emerald-50 "
                        "border border-emerald-200 px-2.5 py-1 rounded-full"
                    )

                    btn_descargar_hdr = ui.button(
                        "Descargar informe (HTML)",
                        icon="download",
                        on_click=_descargar_informe,
                    ).props("unelevated dense no-caps color=teal-8").classes(
                        "font-semibold rounded-lg px-3"
                    )
                    btn_descargar_hdr.disable()

                    async def _click_recargar() -> None:
                        await cargar_datos(mostrar_loading=True)

                    btn_recargar = ui.button(
                        "Actualizar",
                        icon="refresh",
                        on_click=_click_recargar,
                    ).props("flat dense no-caps color=teal-8").classes(
                        "font-semibold rounded-lg px-2.5"
                    )

        main_container = ui.column().classes(
            "w-full max-w-7xl mx-auto px-4 sm:px-6 py-6 gap-6"
        )

        def _renderizar_conclusion_card(
            titulo: str,
            subtitulo: str,
            conc: dict[str, Any] | None,
            mapa_nombres: dict[str, str],
            *,
            acento_clases: str,
        ) -> None:
            with ui.card().classes(
                f"w-full bg-white border {acento_clases} rounded-2xl p-5 shadow-sm flex flex-col gap-3"
            ):
                with ui.column().classes("gap-0.5"):
                    ui.label(titulo).classes("text-base font-bold text-slate-900")
                    ui.label(subtitulo).classes("text-xs text-slate-500")

                if not isinstance(conc, dict):
                    ui.label("La API no devolvió esta conclusión.").classes(
                        "text-sm text-slate-500"
                    )
                    return

                dmp = conc.get("diagnostico_mas_probable")
                with ui.element("div").classes(
                    "w-full rounded-xl bg-slate-50 border border-slate-200 p-3.5"
                ):
                    ui.label("Diagnóstico más probable (Prolog)").classes(
                        "text-xs font-semibold uppercase tracking-wide text-slate-500"
                    )
                    if isinstance(dmp, dict) and dmp.get("enfermedad"):
                        eid = str(dmp["enfermedad"])
                        pts = dmp.get("puntaje", 0)
                        niv = str(dmp.get("nivel") or "sin_evidencia")
                        niv_lbl, niv_cls = NIVEL_PROB_INFORME_UI.get(
                            niv, (niv.capitalize(), "bg-slate-100 text-slate-700")
                        )
                        with ui.row().classes(
                            "items-center justify-between gap-2 flex-wrap mt-1"
                        ):
                            with ui.column().classes("gap-0"):
                                ui.label(_nombre_enfermedad(eid, mapa_nombres)).classes(
                                    "text-lg font-extrabold text-slate-900"
                                )
                                ui.label(eid).classes("text-xs font-mono text-slate-400")
                            ui.label(
                                f"Puntaje del motor académico: {pts} pts · Nivel: {niv_lbl}"
                            ).classes(
                                f"text-xs font-semibold px-2.5 py-1 rounded-full {niv_cls}"
                            )
                    else:
                        ui.label(
                            "Sin evidencia suficiente en esta evaluación para determinar un diagnóstico más probable."
                        ).classes("text-sm text-amber-800 font-medium mt-1")

                ranking = list(conc.get("ranking_probabilidades") or [])
                if ranking:
                    ui.label(
                        "Ranking de candidatas (puntaje del motor académico, no porcentaje clínico)"
                    ).classes("text-xs font-semibold text-slate-600 mt-1")
                    with ui.column().classes("w-full gap-1.5"):
                        for item in ranking:
                            eid = str(item.get("enfermedad") or "")
                            pts = item.get("puntaje", 0)
                            niv = str(item.get("nivel") or "sin_evidencia")
                            niv_lbl, niv_cls = NIVEL_PROB_INFORME_UI.get(
                                niv, (niv.capitalize(), "bg-slate-100 text-slate-700")
                            )
                            with ui.row().classes(
                                "w-full items-center justify-between gap-2 rounded-lg bg-slate-50 border border-slate-200 px-3 py-2 flex-wrap"
                            ):
                                with ui.row().classes("items-center gap-2"):
                                    ui.label(_nombre_enfermedad(eid, mapa_nombres)).classes(
                                        "text-sm font-semibold text-slate-800"
                                    )
                                    ui.label(eid).classes("text-xs font-mono text-slate-400")
                                ui.label(f"{pts} pts · {niv_lbl}").classes(
                                    f"text-xs font-semibold px-2.5 py-0.5 rounded-full {niv_cls}"
                                )

                descartados = list(conc.get("diagnosticos_descartados") or [])
                if descartados:
                    with ui.column().classes("w-full gap-1.5 pt-1"):
                        ui.label("Diagnósticos descartados").classes(
                            "text-xs font-semibold text-slate-600"
                        )
                        for d in descartados:
                            with ui.element("div").classes(
                                "w-full rounded-lg bg-rose-50/70 border border-rose-200 px-3 py-2 text-xs text-rose-900"
                            ):
                                ui.label(
                                    f"{_nombre_enfermedad(d.get('enfermedad'), mapa_nombres)}: {d.get('motivo', '')}"
                                )

                alarmas = list(conc.get("sintomas_alarma") or [])
                if alarmas:
                    with ui.column().classes(
                        "w-full gap-1 rounded-xl bg-amber-50 border border-amber-200 p-3"
                    ):
                        ui.label("Síntomas de alarma").classes(
                            "text-xs font-bold text-amber-950"
                        )
                        for al in alarmas:
                            ui.label(
                                f"• {al.get('evidencia_id', '')}: {al.get('motivo', '')}"
                            ).classes("text-xs text-amber-900")

                asociadas = list(conc.get("enfermedades_asociadas") or [])
                if asociadas:
                    with ui.column().classes("w-full gap-1 pt-1"):
                        ui.label("Complicaciones / enfermedades asociadas").classes(
                            "text-xs font-semibold text-slate-600"
                        )
                        for asoc in asociadas:
                            ui.label(
                                f"• {_nombre_enfermedad(asoc.get('enfermedad'), mapa_nombres)} → "
                                f"{asoc.get('complicacion', '')}: {asoc.get('descripcion', '')}"
                            ).classes("text-xs text-slate-700")

        def _renderizar_tratamiento_card(
            titulo: str,
            subtitulo: str,
            trat: dict[str, Any] | None,
            mapa_nombres: dict[str, str],
        ) -> None:
            with ui.card().classes(
                "w-full bg-white border border-slate-200 rounded-2xl p-5 shadow-sm flex flex-col gap-4"
            ):
                with ui.row().classes(
                    "w-full items-center justify-between gap-2 flex-wrap"
                ):
                    with ui.row().classes("items-center gap-2"):
                        ui.icon("medication", size="22px").classes("text-teal-700")
                        with ui.column().classes("gap-0"):
                            ui.label(titulo).classes("text-base font-bold text-slate-900")
                            ui.label(subtitulo).classes("text-xs text-slate-500")
                    if isinstance(trat, dict) and trat.get("diagnostico"):
                        ui.label(
                            f"Diagnóstico evaluado: {_nombre_enfermedad(trat.get('diagnostico'), mapa_nombres)}"
                        ).classes(
                            "text-xs font-semibold text-teal-900 bg-teal-50 border border-teal-200 px-3 py-1 rounded-full"
                        )

                if not isinstance(trat, dict):
                    ui.label("La API no devolvió datos de tratamiento.").classes(
                        "text-sm text-slate-500"
                    )
                    return

                ref = (
                    trat.get("referencia_medica")
                    if isinstance(trat.get("referencia_medica"), dict)
                    else {}
                )
                if ref.get("requiere_referencia"):
                    with ui.row().classes(
                        "w-full items-start gap-2.5 rounded-xl bg-amber-50 border border-amber-300 p-3.5"
                    ):
                        ui.icon("local_hospital", size="22px").classes(
                            "text-amber-800 mt-0.5"
                        )
                        with ui.column().classes("gap-0.5"):
                            ui.label("Referencia médica recomendada").classes(
                                "text-sm font-bold text-amber-950"
                            )
                            ui.label(
                                str(
                                    ref.get("motivo")
                                    or "Indicada por las reglas de seguridad de Prolog."
                                )
                            ).classes("text-xs text-amber-900 leading-relaxed")

                seguros = list(trat.get("medicamentos_seguros") or [])
                descartados = list(trat.get("medicamentos_descartados") or [])
                alternativas = list(trat.get("alternativas_seguras") or [])

                with ui.element("div").classes(
                    "w-full grid grid-cols-1 lg:grid-cols-2 gap-4"
                ):
                    # Medicamentos seguros
                    with ui.column().classes("w-full gap-2"):
                        with ui.row().classes("items-center gap-1.5"):
                            ui.icon("check_circle", size="18px").classes("text-emerald-700")
                            ui.label(
                                f"Medicamentos recomendados ({len(seguros)})"
                            ).classes("text-sm font-bold text-slate-900")
                        if not seguros:
                            motivo_vacio = str(
                                ref.get("motivo")
                                or "El backend no devolvió medicamentos recomendados para este diagnóstico y perfil de paciente."
                            )
                            ui.label(
                                f"Sin medicamentos recomendados. {motivo_vacio}"
                            ).classes(
                                "text-xs text-slate-700 bg-slate-50 border border-dashed border-slate-300 rounded-xl p-3.5 w-full"
                            )
                        else:
                            for m in seguros:
                                with ui.element("div").classes(
                                    "w-full rounded-xl bg-emerald-50/50 border border-emerald-200 p-3 flex flex-col gap-1"
                                ):
                                    with ui.row().classes(
                                        "items-center justify-between gap-2 flex-wrap"
                                    ):
                                        ui.label(
                                            str(m.get("nombre") or m.get("medicamento_id") or "")
                                        ).classes("text-sm font-bold text-emerald-950")
                                        ui.label(str(m.get("medicamento_id") or "")).classes(
                                            "text-xs font-mono text-emerald-800"
                                        )
                                    ui.label(
                                        f"Dosis de referencia: {m.get('dosis_referencia') or 'No especificada por la API'}"
                                    ).classes("text-xs text-slate-700 font-medium")

                    # Medicamentos descartados
                    with ui.column().classes("w-full gap-2"):
                        with ui.row().classes("items-center gap-1.5"):
                            ui.icon("block", size="18px").classes("text-rose-700")
                            ui.label(
                                f"Medicamentos descartados ({len(descartados)})"
                            ).classes("text-sm font-bold text-slate-900")
                        if not descartados:
                            ui.label(
                                "No se registraron medicamentos descartados para este diagnóstico."
                            ).classes(
                                "text-xs text-slate-600 bg-slate-50 border border-slate-200 rounded-xl p-3.5 w-full"
                            )
                        else:
                            for m in descartados:
                                tipo_m = str(m.get("tipo_motivo") or "")
                                tipo_lbl = ETIQUETAS_TIPO_MOTIVO.get(
                                    tipo_m, tipo_m.replace("_", " ").capitalize() or "Seguridad"
                                )
                                with ui.element("div").classes(
                                    "w-full rounded-xl bg-rose-50/50 border border-rose-200 p-3 flex flex-col gap-1"
                                ):
                                    with ui.row().classes(
                                        "items-center justify-between gap-2 flex-wrap"
                                    ):
                                        ui.label(
                                            str(m.get("nombre") or m.get("medicamento_id") or "")
                                        ).classes("text-sm font-bold text-rose-950")
                                        ui.label(tipo_lbl).classes(
                                            "text-xs font-semibold bg-rose-100 text-rose-800 px-2 py-0.5 rounded-full"
                                        )
                                    ui.label(str(m.get("motivo") or "")).classes(
                                        "text-xs text-rose-900"
                                    )

                if alternativas:
                    with ui.column().classes("w-full gap-2 pt-2 border-t border-slate-100"):
                        with ui.row().classes("items-center gap-1.5"):
                            ui.icon("swap_horiz", size="18px").classes("text-teal-700")
                            ui.label(
                                f"Alternativas seguras sugeridas ({len(alternativas)})"
                            ).classes("text-sm font-bold text-slate-900")
                        with ui.element("div").classes(
                            "w-full grid grid-cols-1 md:grid-cols-2 gap-2.5"
                        ):
                            for alt in alternativas:
                                with ui.element("div").classes(
                                    "rounded-xl bg-teal-50/50 border border-teal-200 p-3"
                                ):
                                    ui.label(
                                        f"En reemplazo de {alt.get('medicamento_descartado', '')} → {alt.get('alternativa_id', '')}"
                                    ).classes("text-xs font-bold text-teal-950")
                                    ui.label(
                                        f"Dosis de referencia: {alt.get('dosis_referencia') or 'No especificada'}"
                                    ).classes("text-xs text-slate-700 mt-0.5")

        def _renderizar() -> None:
            main_container.clear()
            res_estado = estado["resultado_estado"]

            if estado["cargando"]:
                btn_descargar_hdr.disable()
                with main_container:
                    with ui.card().classes(
                        "w-full bg-white border border-slate-200 rounded-2xl p-10 shadow-none"
                    ):
                        with ui.column().classes("w-full items-center gap-3"):
                            ui.spinner(size="lg", color="teal-8")
                            ui.label(
                                f"Cargando informe final de la consulta {consulta_id}..."
                            ).classes("text-sm font-medium text-slate-600")
                return

            if res_estado == "no_encontrada":
                btn_descargar_hdr.disable()
                with main_container:
                    with ui.card().classes(
                        "w-full max-w-xl mx-auto bg-white border border-amber-200 rounded-2xl p-8 shadow-sm mt-6"
                    ):
                        with ui.column().classes("w-full items-center text-center gap-3"):
                            ui.icon("search_off", size="46px").classes("text-amber-600")
                            ui.label("Consulta no encontrada").classes(
                                "text-xl font-bold text-slate-900"
                            )
                            ui.label(
                                f"La consulta «{consulta_id}» ya no existe en el servidor. "
                                "Volvé a Inicio para seleccionar un caso."
                            ).classes("text-sm text-slate-600")
                            ui.button(
                                "Volver a Inicio",
                                icon="home",
                                on_click=_ir_inicio,
                            ).props("unelevated no-caps color=teal-8").classes(
                                "font-bold rounded-xl px-5 mt-2"
                            )
                return

            if res_estado == "pendiente":
                btn_descargar_hdr.disable()
                with main_container:
                    with ui.card().classes(
                        "w-full max-w-xl mx-auto bg-white border border-sky-200 rounded-2xl p-8 shadow-sm mt-6"
                    ):
                        with ui.column().classes("w-full items-center text-center gap-3"):
                            ui.icon("pending_actions", size="46px").classes("text-sky-700")
                            ui.label("Informe todavía pendiente").classes(
                                "text-xl font-bold text-slate-900"
                            )
                            ui.label(
                                estado["mensaje"]
                                or "Todavía no se emitió un diagnóstico final para esta consulta."
                            ).classes("text-sm text-slate-600")
                            with ui.row().classes("items-center gap-2.5 flex-wrap pt-2"):
                                ui.button(
                                    "Volver a la investigación",
                                    icon="science",
                                    on_click=_ir_investigacion,
                                ).props("unelevated no-caps color=teal-8").classes(
                                    "font-bold rounded-xl px-5"
                                )
                                ui.button(
                                    "Volver a Inicio",
                                    icon="home",
                                    on_click=_ir_inicio,
                                ).props("outline no-caps color=blue-grey-8").classes(
                                    "font-semibold rounded-xl px-4"
                                )
                return

            if res_estado != "ok" or not isinstance(estado.get("informe"), dict):
                btn_descargar_hdr.disable()
                with main_container:
                    with ui.card().classes(
                        "w-full max-w-xl mx-auto bg-rose-50 border border-rose-200 rounded-2xl p-8 shadow-none mt-6"
                    ):
                        with ui.column().classes("w-full items-start gap-3"):
                            with ui.row().classes("items-center gap-2"):
                                ui.icon("cloud_off", size="28px").classes("text-rose-700")
                                ui.label("No se pudo cargar el informe final").classes(
                                    "text-lg font-bold text-rose-950"
                                )
                            ui.label(
                                estado["mensaje"] or "Error desconocido al leer el informe."
                            ).classes("text-sm text-rose-900")
                            with ui.row().classes("items-center gap-2 flex-wrap pt-1"):
                                ui.button(
                                    "Reintentar",
                                    icon="refresh",
                                    on_click=_click_recargar,
                                ).props("unelevated no-caps color=red-8").classes(
                                    "font-semibold rounded-lg"
                                )
                                ui.button(
                                    "Volver a Inicio",
                                    icon="home",
                                    on_click=_ir_inicio,
                                ).props("outline no-caps color=blue-grey-8").classes(
                                    "font-semibold rounded-lg"
                                )
                return

            btn_descargar_hdr.enable()
            informe: dict[str, Any] = estado["informe"]
            mapa_nombres = _mapa_nombres_candidatas(informe)
            caso = informe.get("caso") if isinstance(informe.get("caso"), dict) else {}
            paciente = informe.get("paciente") if isinstance(informe.get("paciente"), dict) else {}
            eval_inv = (
                informe.get("evaluacion_investigador")
                if isinstance(informe.get("evaluacion_investigador"), dict)
                else {}
            )
            conc_sesion = informe.get("conclusion_sesion")
            conc_prolog = informe.get("conclusion_prolog")
            trat_emitido = informe.get("tratamiento_recomendado")
            trat_prolog = informe.get("tratamiento_segun_prolog")
            justif = (
                informe.get("justificacion_logica")
                if isinstance(informe.get("justificacion_logica"), dict)
                else {}
            )
            contrad_ses = (
                informe.get("contradicciones_descubiertas")
                if isinstance(informe.get("contradicciones_descubiertas"), dict)
                else {}
            )
            contrad_all = (
                informe.get("contradicciones")
                if isinstance(informe.get("contradicciones"), dict)
                else {}
            )
            resumen = (
                informe.get("resumen_investigacion")
                if isinstance(informe.get("resumen_investigacion"), dict)
                else {}
            )
            bitacora = list(informe.get("bitacora") or [])

            dif_raw = str(caso.get("dificultad") or "intermedio").lower()
            dif_etiqueta, _ = DIFICULTAD_UI.get(dif_raw, (dif_raw.capitalize(), ""))

            with main_container:
                # Aviso académico
                with ui.row().classes(
                    "w-full items-start gap-2.5 rounded-xl bg-teal-50 border border-teal-200 px-4 py-3"
                ):
                    ui.icon("school", size="20px").classes("text-teal-700 mt-0.5")
                    ui.label(AVISO_SIMULACION_ACADEMICA).classes(
                        "text-xs sm:text-sm text-teal-950 leading-relaxed"
                    )

                # Hero del informe + Evaluación del investigador
                with ui.element("section").classes(
                    "w-full rounded-2xl ld-hero-bg text-white p-6 shadow-md"
                ):
                    with ui.row().classes(
                        "w-full items-start justify-between gap-4 flex-wrap"
                    ):
                        with ui.column().classes("gap-2 max-w-4xl"):
                            with ui.row().classes("items-center gap-2 flex-wrap"):
                                ui.label("INFORME FINAL · COMPLETADO").classes(
                                    "text-xs font-bold tracking-wider uppercase bg-emerald-400/20 text-emerald-100 "
                                    "px-3 py-0.5 rounded-full border border-emerald-300/30"
                                )
                                ui.label(f"Caso: {caso.get('caso_id') or '—'}").classes(
                                    "text-xs font-mono bg-white/15 text-teal-100 px-2.5 py-0.5 rounded-full"
                                )
                                ui.label(f"Dificultad: {dif_etiqueta}").classes(
                                    "text-xs bg-white/15 text-white px-2.5 py-0.5 rounded-full"
                                )
                            ui.label(
                                str(caso.get("titulo") or "Informe clínico")
                            ).classes("text-2xl sm:text-3xl font-extrabold text-white")
                            ui.label(
                                str(caso.get("motivo") or "Sin motivo de consulta registrado.")
                            ).classes("text-sm text-slate-100/90 leading-relaxed")
                            ui.label(
                                f"Investigador: {informe.get('investigador', '—')} · "
                                f"Inicio: {_formatear_fecha_iso(informe.get('iniciada_en'))} · "
                                f"Cierre: {_formatear_fecha_iso(informe.get('finalizada_en'))}"
                            ).classes("text-xs text-teal-100/90")

                        ui.button(
                            "Descargar copia (HTML)",
                            icon="download",
                            on_click=_descargar_informe,
                        ).props("unelevated no-caps color=white text-color=teal-10").classes(
                            "font-bold rounded-xl px-4"
                        )

                # Evaluación del investigador y ficha del paciente
                with ui.element("div").classes(
                    "w-full grid grid-cols-1 lg:grid-cols-12 gap-5"
                ):
                    # Evaluación del investigador
                    with ui.card().classes(
                        "lg:col-span-7 w-full bg-white border border-slate-200 rounded-2xl p-5 shadow-sm flex flex-col gap-3"
                    ):
                        with ui.row().classes("items-center gap-2"):
                            ui.icon("fact_check", size="22px").classes("text-teal-700")
                            ui.label("Evaluación del investigador").classes(
                                "text-base font-bold text-slate-900"
                            )

                        diag_emitido = str(eval_inv.get("diagnostico_emitido") or "")
                        acierto = bool(eval_inv.get("acierto_diagnostico"))
                        ev_suf = bool(eval_inv.get("evidencia_suficiente"))
                        respaldado = bool(
                            eval_inv.get("respaldado_por_evidencia_descubierta")
                        )
                        obs = str(eval_inv.get("observaciones") or "").strip()
                        adv = str(eval_inv.get("advertencia") or "").strip()

                        with ui.element("div").classes(
                            "w-full rounded-xl bg-slate-50 border border-slate-200 p-4"
                        ):
                            ui.label("Diagnóstico enviado").classes(
                                "text-xs uppercase font-semibold text-slate-500"
                            )
                            with ui.row().classes(
                                "items-center justify-between gap-2 flex-wrap mt-1"
                            ):
                                with ui.column().classes("gap-0"):
                                    ui.label(
                                        _nombre_enfermedad(diag_emitido, mapa_nombres)
                                    ).classes("text-xl font-extrabold text-slate-900")
                                    ui.label(diag_emitido).classes(
                                        "text-xs font-mono text-slate-400"
                                    )
                                ui.label(
                                    "Acierto diagnóstico" if acierto else "No coincide con Prolog"
                                ).classes(
                                    "text-xs font-bold px-3 py-1 rounded-full "
                                    + (
                                        "bg-emerald-100 text-emerald-900 border border-emerald-300"
                                        if acierto
                                        else "bg-rose-100 text-rose-900 border border-rose-300"
                                    )
                                )

                        with ui.row().classes("w-full gap-2 flex-wrap"):
                            ui.label(
                                "Evidencia descubierta suficiente: Sí"
                                if ev_suf
                                else "Evidencia descubierta suficiente: No"
                            ).classes(
                                "text-xs font-semibold px-3 py-1 rounded-full "
                                + (
                                    "bg-emerald-50 text-emerald-800 border border-emerald-200"
                                    if ev_suf
                                    else "bg-amber-50 text-amber-900 border border-amber-200"
                                )
                            )
                            ui.label(
                                "Respaldado por lo descubierto: Sí"
                                if respaldado
                                else "Respaldado por lo descubierto: No"
                            ).classes(
                                "text-xs font-semibold px-3 py-1 rounded-full "
                                + (
                                    "bg-teal-50 text-teal-800 border border-teal-200"
                                    if respaldado
                                    else "bg-slate-100 text-slate-700 border border-slate-200"
                                )
                            )

                        if obs:
                            with ui.element("div").classes(
                                "w-full rounded-xl bg-slate-50 border border-slate-200 p-3"
                            ):
                                ui.label("Observaciones del investigador").classes(
                                    "text-xs font-semibold text-slate-600"
                                )
                                ui.label(obs).classes("text-sm text-slate-800 mt-1")

                        if adv:
                            with ui.row().classes(
                                "w-full items-start gap-2 rounded-xl bg-amber-50 border border-amber-300 p-3"
                            ):
                                ui.icon("warning_amber", size="20px").classes(
                                    "text-amber-800 mt-0.5"
                                )
                                with ui.column().classes("gap-0.5"):
                                    ui.label("Advertencia del backend").classes(
                                        "text-xs font-bold text-amber-950"
                                    )
                                    ui.label(adv).classes("text-xs text-amber-900")

                    # Ficha del paciente
                    with ui.card().classes(
                        "lg:col-span-5 w-full bg-white border border-slate-200 rounded-2xl p-5 shadow-sm flex flex-col gap-3"
                    ):
                        with ui.row().classes("items-center gap-2"):
                            ui.icon("person", size="22px").classes("text-teal-700")
                            ui.label("Paciente").classes(
                                "text-base font-bold text-slate-900"
                            )
                        if not paciente:
                            ui.label("Sin datos de paciente en el informe.").classes(
                                "text-sm text-slate-500"
                            )
                        else:
                            emb = "Sí" if str(paciente.get("embarazo") or "no").lower() == "si" else "No"
                            with ui.element("div").classes(
                                "w-full grid grid-cols-2 gap-2.5"
                            ):
                                for lbl_p, val_p in (
                                    ("Nombre", str(paciente.get("nombre") or "—")),
                                    ("Edad", f"{paciente.get('edad', '—')} años"),
                                    ("Peso", f"{paciente.get('peso_kg', '—')} kg"),
                                    ("Embarazo", emb),
                                ):
                                    with ui.element("div").classes(
                                        "rounded-lg bg-slate-50 border border-slate-200 px-3 py-2"
                                    ):
                                        ui.label(lbl_p).classes("text-xs text-slate-500")
                                        ui.label(val_p).classes("text-sm font-bold text-slate-900")

                            for lbl_l, raw_l, vacio_l, cls_l in (
                                ("Alergias", paciente.get("alergias"), "ninguna", "bg-rose-50 text-rose-800 border border-rose-200"),
                                ("Crónicas", paciente.get("enfermedades_cronicas"), "ninguna", "bg-amber-50 text-amber-900 border border-amber-200"),
                                ("Medicación actual", paciente.get("medicamentos_actuales"), "ninguno", "bg-sky-50 text-sky-900 border border-sky-200"),
                            ):
                                with ui.row().classes("items-center gap-1.5 flex-wrap"):
                                    ui.label(f"{lbl_l}:").classes(
                                        "text-xs font-semibold text-slate-600"
                                    )
                                    for item_t in _formatear_lista_clinica(raw_l, vacio_l):
                                        c_chip = (
                                            "bg-slate-100 text-slate-600 border border-slate-200"
                                            if _es_vacio_clinico(item_t)
                                            else cls_l
                                        )
                                        ui.label(item_t).classes(
                                            f"text-xs px-2 py-0.5 rounded-full {c_chip}"
                                        )

                # Conclusiones de Prolog: Sesión vs Caso completo
                with ui.element("div").classes(
                    "w-full grid grid-cols-1 lg:grid-cols-2 gap-5"
                ):
                    _renderizar_conclusion_card(
                        "Conclusión según evidencia descubierta en la sesión",
                        "Evaluación en Prolog restringida únicamente a lo descubierto durante esta consulta.",
                        conc_sesion,
                        mapa_nombres,
                        acento_clases="border-teal-200",
                    )
                    _renderizar_conclusion_card(
                        "Conclusión según el caso completo (Prolog)",
                        "Evaluación de referencia en Prolog con toda la base clínica del caso.",
                        conc_prolog,
                        mapa_nombres,
                        acento_clases="border-indigo-200",
                    )

                # Tratamiento recomendado (y referencia según Prolog si difiere)
                _renderizar_tratamiento_card(
                    "Recomendación farmacológica para el diagnóstico enviado",
                    "Evaluación de seguridad, contraindicaciones e interacciones calculada por Prolog.",
                    trat_emitido,
                    mapa_nombres,
                )
                if (
                    isinstance(trat_prolog, dict)
                    and isinstance(trat_emitido, dict)
                    and trat_prolog.get("diagnostico") != trat_emitido.get("diagnostico")
                ):
                    _renderizar_tratamiento_card(
                        "Referencia farmacológica según diagnóstico más probable (Prolog)",
                        "Tratamiento de referencia para el diagnóstico más probable del caso completo.",
                        trat_prolog,
                        mapa_nombres,
                    )

                # Explicación lógica (Reglas activadas y Contradicciones)
                with ui.element("div").classes(
                    "w-full grid grid-cols-1 lg:grid-cols-2 gap-5"
                ):
                    # Reglas activadas
                    with ui.card().classes(
                        "w-full bg-white border border-slate-200 rounded-2xl p-5 shadow-sm flex flex-col gap-3"
                    ):
                        with ui.row().classes("items-center gap-2"):
                            ui.icon("psychology", size="22px").classes("text-teal-700")
                            ui.label("Explicación lógica · Reglas activadas").classes(
                                "text-base font-bold text-slate-900"
                            )

                        for sub_r, lista_r in (
                            (
                                "Reglas diagnósticas activadas en la sesión",
                                list(justif.get("reglas_diagnostico_sesion") or []),
                            ),
                            (
                                "Reglas diagnósticas del caso completo",
                                list(justif.get("reglas_diagnostico") or []),
                            ),
                        ):
                            ui.label(f"{sub_r} ({len(lista_r)})").classes(
                                "text-xs font-bold text-slate-700 pt-1"
                            )
                            if not lista_r:
                                ui.label("Sin reglas activadas.").classes(
                                    "text-xs text-slate-500"
                                )
                            else:
                                with ui.column().classes("w-full gap-1.5"):
                                    for r in lista_r:
                                        with ui.element("div").classes(
                                            "w-full rounded-lg bg-slate-50 border border-slate-200 p-2.5 text-xs"
                                        ):
                                            with ui.row().classes(
                                                "items-center justify-between gap-2 flex-wrap"
                                            ):
                                                ui.label(str(r.get("regla_id") or "")).classes(
                                                    "font-mono font-semibold text-teal-800"
                                                )
                                                ui.label(str(r.get("categoria") or "")).classes(
                                                    "bg-white border border-slate-200 px-2 py-0.5 rounded text-slate-600"
                                                )
                                            ui.label(str(r.get("detalle") or "")).classes(
                                                "text-slate-700 mt-1"
                                            )

                        reglas_trat = list(justif.get("reglas_tratamiento") or [])
                        ui.label(
                            f"Reglas de evaluación farmacológica ({len(reglas_trat)})"
                        ).classes("text-xs font-bold text-slate-700 pt-1")
                        if not reglas_trat:
                            ui.label("Sin reglas farmacológicas registradas.").classes(
                                "text-xs text-slate-500"
                            )
                        else:
                            with ui.column().classes("w-full gap-1.5"):
                                for rt in reglas_trat:
                                    est = str(rt.get("estado") or "")
                                    est_cls = (
                                        "bg-emerald-50 text-emerald-800 border border-emerald-200"
                                        if est == "seguro"
                                        else "bg-rose-50 text-rose-800 border border-rose-200"
                                    )
                                    with ui.element("div").classes(
                                        "w-full rounded-lg bg-slate-50 border border-slate-200 p-2.5 text-xs"
                                    ):
                                        with ui.row().classes(
                                            "items-center justify-between gap-2 flex-wrap"
                                        ):
                                            ui.label(str(rt.get("medicamento_id") or "")).classes(
                                                "font-mono font-semibold text-slate-800"
                                            )
                                            ui.label(est).classes(
                                                f"px-2 py-0.5 rounded-full font-semibold {est_cls}"
                                            )
                                        ui.label(str(rt.get("detalle") or "")).classes(
                                            "text-slate-700 mt-1"
                                        )

                    # Contradicciones
                    with ui.card().classes(
                        "w-full bg-white border border-slate-200 rounded-2xl p-5 shadow-sm flex flex-col gap-3"
                    ):
                        with ui.row().classes("items-center gap-2"):
                            ui.icon("gpp_maybe", size="22px").classes("text-amber-700")
                            ui.label("Contradicciones detectadas").classes(
                                "text-base font-bold text-slate-900"
                            )

                        for sub_c, cont_obj in (
                            ("Descubiertas durante la sesión", contrad_ses),
                            ("Contradicciones totales del caso", contrad_all),
                        ):
                            entre = list(cont_obj.get("entre_declaraciones") or [])
                            con_ev = list(cont_obj.get("con_evidencias") or [])
                            total_c = int(cont_obj.get("total", len(entre) + len(con_ev)))
                            ui.label(f"{sub_c} ({total_c})").classes(
                                "text-xs font-bold text-slate-700 pt-1"
                            )
                            if total_c == 0:
                                ui.label("Sin contradicciones detectadas.").classes(
                                    "text-xs text-slate-500 bg-slate-50 border border-slate-200 rounded-lg p-2.5 w-full"
                                )
                            else:
                                with ui.column().classes("w-full gap-1.5"):
                                    for c in entre:
                                        with ui.element("div").classes(
                                            "w-full rounded-lg bg-amber-50 border border-amber-200 p-2.5 text-xs"
                                        ):
                                            ui.label(
                                                f"Declaración vs Declaración ({c.get('declaracion_1', '')} ↔ {c.get('declaracion_2', '')})"
                                            ).classes("font-bold text-amber-950")
                                            ui.label(str(c.get("explicacion") or "")).classes(
                                                "text-amber-900 mt-0.5"
                                            )
                                    for c in con_ev:
                                        with ui.element("div").classes(
                                            "w-full rounded-lg bg-rose-50 border border-rose-200 p-2.5 text-xs"
                                        ):
                                            ui.label(
                                                f"Declaración vs Evidencia ({c.get('declaracion_id', '')} ↔ {c.get('evidencia_id', '')})"
                                            ).classes("font-bold text-rose-950")
                                            ui.label(str(c.get("explicacion") or "")).classes(
                                                "text-rose-900 mt-0.5"
                                            )

                # Bitácora del caso y resumen de investigación
                with ui.card().classes(
                    "w-full bg-white border border-slate-200 rounded-2xl p-5 shadow-sm flex flex-col gap-3"
                ):
                    with ui.row().classes(
                        "w-full items-center justify-between gap-2 flex-wrap"
                    ):
                        with ui.row().classes("items-center gap-2"):
                            ui.icon("receipt_long", size="22px").classes("text-teal-700")
                            ui.label("Bitácora del caso").classes(
                                "text-base font-bold text-slate-900"
                            )
                        ui.label(
                            f"{len(bitacora)} pasos · "
                            f"Pruebas: {len(resumen.get('pruebas_solicitadas') or [])} · "
                            f"Pistas: {resumen.get('pistas_utilizadas', 0)}"
                        ).classes(
                            "text-xs font-semibold text-teal-900 bg-teal-50 border border-teal-200 px-3 py-1 rounded-full"
                        )

                    if not bitacora:
                        ui.label("Sin entradas en la bitácora del informe.").classes(
                            "text-sm text-slate-500"
                        )
                    else:
                        with ui.column().classes("w-full gap-2"):
                            for entrada in bitacora:
                                with ui.element("div").classes(
                                    "w-full rounded-xl bg-slate-50 border border-slate-200 p-3 flex flex-col gap-1"
                                ):
                                    with ui.row().classes(
                                        "w-full items-center justify-between gap-2 flex-wrap"
                                    ):
                                        with ui.row().classes("items-center gap-2"):
                                            ui.label(f"#{entrada.get('paso', '?')}").classes(
                                                "text-xs font-bold font-mono text-white bg-teal-700 px-1.5 py-0.5 rounded"
                                            )
                                            ui.label(str(entrada.get("accion") or "")).classes(
                                                "text-xs font-mono font-semibold text-slate-800"
                                            )
                                        ui.label(
                                            _formatear_fecha_iso(entrada.get("timestamp"))
                                        ).classes("text-[11px] font-mono text-slate-400")
                                    ui.label(str(entrada.get("detalle") or "")).classes(
                                        "text-xs text-slate-700"
                                    )

                with ui.row().classes(
                    "w-full items-center justify-between gap-2 flex-wrap pt-4 mt-2 "
                    "border-t border-slate-200 text-xs text-slate-500"
                ):
                    ui.label(
                        "Logic Detective: Diagnóstico y Farmacia · Simulación académica con SWI-Prolog"
                    )
                    ui.label("HU-12 · Diagnóstico, tratamiento e informe final")

        async def cargar_datos(*, mostrar_loading: bool = False) -> None:
            if mostrar_loading:
                estado["cargando"] = True
                _renderizar()
            btn_recargar.disable()
            resultado = await cargar_informe_consulta(
                api_client, consulta_id, nicegui_app.storage.user
            )
            estado["cargando"] = False
            estado["resultado_estado"] = resultado.estado
            estado["mensaje"] = resultado.mensaje
            estado["informe"] = resultado.informe
            btn_recargar.enable()
            _renderizar()

        await cargar_datos(mostrar_loading=False)
