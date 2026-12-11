from __future__ import annotations

from collections.abc import Callable, MutableMapping
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any

from nicegui import app as nicegui_app
from nicegui import ui

from app.ui import (
    DIFICULTAD_UI,
    ESTADOS_UI,
    NOMBRE_APLICACION,
    STORAGE_KEY_CONSULTAS,
    VISTAS_HABILITADAS,
    ApiConsultaClient,
    ApiError,
    ApiNoEncontradoError,
    guardar_consulta_usuario,
    inyectar_estilos_base,
    normalizar_estado_sesion,
    obtener_mapa_consultas,
    ruta_interna_nicegui,
    url_informe,
)
from app.ui_informe import (
    enviar_diagnostico_seguro,
    verificar_estado_tras_incertidumbre,
)

STORAGE_KEY_CACHE_CONSULTA = "cache_consulta_ui"

ETIQUETAS_ACCION_BITACORA: dict[str, tuple[str, str]] = {
    "iniciar_consulta": ("Consulta iniciada", "play_circle"),
    "interrogar_paciente": ("Interrogatorio al paciente", "record_voice_over"),
    "interrogar_familiar": ("Interrogatorio al familiar", "groups"),
    "interrogar_paciente_y_familiares": ("Interrogatorio completo", "forum"),
    "examinar_sintomas": ("Examen de síntomas", "sick"),
    "revisar_signos": ("Examen físico (signos)", "monitor_heart"),
    "revisar_antecedentes": ("Revisión de antecedentes", "history_edu"),
    "solicitar_pruebas": ("Solicitud de pruebas", "science"),
    "consultar_todas_pruebas": ("Consulta de todas las pruebas", "biotech"),
    "ver_linea_temporal": ("Línea temporal consultada", "timeline"),
    "detectar_contradicciones": ("Verificación de contradicciones", "gpp_maybe"),
    "pedir_pista": ("Pista solicitada", "tips_and_updates"),
    "analizar_inferencia": ("Análisis lógico (Prolog)", "psychology"),
    "emitir_diagnostico": ("Diagnóstico final emitido", "assignment_turned_in"),
    "reiniciar_consulta": ("Consulta reiniciada", "restart_alt"),
}

NIVEL_PROB_UI: dict[str, tuple[str, str]] = {
    "alta": ("Alta", "bg-emerald-50 text-emerald-800 border border-emerald-200"),
    "media": ("Media", "bg-amber-50 text-amber-800 border border-amber-200"),
    "baja": ("Baja", "bg-sky-50 text-sky-800 border border-sky-200"),
    "descartada": ("Descartada", "bg-rose-50 text-rose-800 border border-rose-200"),
    "sin_evidencia": ("Sin evidencia", "bg-slate-100 text-slate-600 border border-slate-200"),
}


@dataclass
class ConsultaInicialResult:
    consulta_id: str
    no_encontrada: bool = False
    sesion: dict[str, Any] = field(default_factory=dict)
    caso: dict[str, Any] = field(default_factory=dict)
    paciente: dict[str, Any] = field(default_factory=dict)
    enfermedades_candidatas: list[dict[str, Any]] = field(default_factory=list)
    pruebas: list[dict[str, Any]] = field(default_factory=list)
    bitacora: list[dict[str, Any]] = field(default_factory=list)
    pistas_reveladas: list[dict[str, Any]] = field(default_factory=list)
    cache_recuperado: dict[str, Any] = field(default_factory=dict)


def _formatear_hora(iso_str: str | None) -> str:
    if not iso_str:
        return ""
    try:
        dt = datetime.fromisoformat(str(iso_str).replace("Z", "+00:00"))
        return dt.strftime("%H:%M:%S UTC")
    except Exception:
        return str(iso_str)


def _formatear_lista_clinica(items: Any, valor_vacio: str) -> list[str]:
    if not isinstance(items, list) or not items:
        return [valor_vacio]
    limpios = [str(x).replace("_", " ").strip() for x in items if str(x).strip()]
    return limpios or [valor_vacio]


def _es_item_vacio_clinico(texto: str) -> bool:
    return texto.strip().lower() in {"ninguna", "ninguno", "sin registros", "no reporta"}


def obtener_cache_consulta(
    user_storage: MutableMapping[str, Any], consulta_id: str
) -> dict[str, Any]:
    raw = user_storage.get(STORAGE_KEY_CACHE_CONSULTA)
    if not isinstance(raw, dict):
        return {}
    entry = raw.get(consulta_id)
    return dict(entry) if isinstance(entry, dict) else {}


def guardar_en_cache_consulta(
    user_storage: MutableMapping[str, Any],
    consulta_id: str,
    clave: str,
    valor: Any,
) -> dict[str, Any]:
    raw = user_storage.get(STORAGE_KEY_CACHE_CONSULTA)
    mapa = dict(raw) if isinstance(raw, dict) else {}
    actual = dict(mapa.get(consulta_id) or {}) if isinstance(mapa.get(consulta_id), dict) else {}
    actual[clave] = valor
    mapa[consulta_id] = actual
    user_storage[STORAGE_KEY_CACHE_CONSULTA] = mapa
    return actual


def limpiar_cache_consulta(
    user_storage: MutableMapping[str, Any], consulta_id: str
) -> None:
    raw = user_storage.get(STORAGE_KEY_CACHE_CONSULTA)
    if not isinstance(raw, dict) or consulta_id not in raw:
        return
    mapa = dict(raw)
    mapa.pop(consulta_id, None)
    user_storage[STORAGE_KEY_CACHE_CONSULTA] = mapa


def _limpiar_referencia_por_consulta_id(
    user_storage: MutableMapping[str, Any], consulta_id: str
) -> None:
    mapa = obtener_mapa_consultas(user_storage)
    nuevo = {cid: cons for cid, cons in mapa.items() if cons != consulta_id}
    if len(nuevo) != len(mapa):
        user_storage[STORAGE_KEY_CONSULTAS] = nuevo
    limpiar_cache_consulta(user_storage, consulta_id)


def validar_cache_contra_sesion(
    cache_local: dict[str, Any], sesion: dict[str, Any]
) -> dict[str, Any]:
    """Conserva únicamente hallazgos en caché que coincidan con lo ya descubierto en el backend."""
    if not cache_local:
        return {}

    acciones = set(sesion.get("acciones_consultadas") or [])
    evidencias_desc = set(sesion.get("evidencias_descubiertas") or [])
    antecedentes_desc = set(sesion.get("antecedentes_descubiertos") or [])
    declaraciones_desc = set(sesion.get("declaraciones_descubiertas") or [])

    validado: dict[str, Any] = {}

    if (
        "declaraciones_paciente" in cache_local
        and ("interrogar_paciente" in acciones or "interrogar_paciente_y_familiares" in acciones)
    ):
        decls = cache_local["declaraciones_paciente"]
        if isinstance(decls, list) and (not decls or any(d.get("declaracion_id") in declaraciones_desc for d in decls)):
            validado["declaraciones_paciente"] = decls

    if (
        "declaraciones_familiar" in cache_local
        and ("interrogar_familiar" in acciones or "interrogar_paciente_y_familiares" in acciones)
    ):
        decls = cache_local["declaraciones_familiar"]
        if isinstance(decls, list) and (not decls or any(d.get("declaracion_id") in declaraciones_desc for d in decls)):
            validado["declaraciones_familiar"] = decls

    if "sintomas" in cache_local and "examinar_sintomas" in acciones:
        sints = cache_local["sintomas"]
        if isinstance(sints, list) and (not sints or any(s.get("evidencia_id") in evidencias_desc for s in sints)):
            validado["sintomas"] = sints

    if "signos" in cache_local and "revisar_signos" in acciones:
        sigs = cache_local["signos"]
        if isinstance(sigs, list) and (not sigs or any(s.get("evidencia_id") in evidencias_desc for s in sigs)):
            validado["signos"] = sigs

    if "antecedentes" in cache_local and "revisar_antecedentes" in acciones:
        ants = cache_local["antecedentes"]
        if isinstance(ants, list) and (not ants or any(a.get("antecedente_id") in antecedentes_desc for a in ants)):
            validado["antecedentes"] = ants

    if "linea_temporal" in cache_local and "ver_linea_temporal" in acciones:
        validado["linea_temporal"] = cache_local["linea_temporal"]

    if "contradicciones" in cache_local and "detectar_contradicciones" in acciones:
        validado["contradicciones"] = cache_local["contradicciones"]

    if "analisis" in cache_local and "analizar_inferencia" in acciones:
        validado["analisis"] = cache_local["analisis"]

    if "pista_meta" in cache_local and "pedir_pista" in acciones:
        validado["pista_meta"] = cache_local["pista_meta"]

    return validado


async def cargar_estado_inicial_consulta(
    api_client: ApiConsultaClient,
    consulta_id: str,
    user_storage: MutableMapping[str, Any],
) -> ConsultaInicialResult:
    """Carga el estado inicial usando EXCLUSIVAMENTE endpoints de solo lectura.

    Endpoints invocados (ninguno revela evidencia nueva ni agrega entradas en bitácora):
    - GET /api/consulta/{consulta_id}
    - GET /api/consulta/{consulta_id}/pruebas?incluir_resultados=false
    - GET /api/consulta/{consulta_id}/bitacora
    """
    estado_data = await api_client.obtener_estado_consulta(consulta_id)
    if estado_data is None:
        _limpiar_referencia_por_consulta_id(user_storage, consulta_id)
        return ConsultaInicialResult(consulta_id=consulta_id, no_encontrada=True)

    pruebas_data = await api_client.listar_pruebas(
        consulta_id, incluir_resultados=False
    )
    bitacora_data = await api_client.obtener_bitacora(consulta_id)

    sesion = estado_data.get("sesion") or {}
    caso = estado_data.get("caso") or {}
    paciente = estado_data.get("paciente") or {}
    candidatas = list(estado_data.get("enfermedades_candidatas") or [])

    caso_id = str(sesion.get("caso_id") or caso.get("caso_id") or "").strip()
    if caso_id:
        guardar_consulta_usuario(user_storage, caso_id, consulta_id)

    cache_bruto = obtener_cache_consulta(user_storage, consulta_id)
    cache_validado = validar_cache_contra_sesion(cache_bruto, sesion)
    if cache_bruto and cache_validado != cache_bruto:
        raw = user_storage.get(STORAGE_KEY_CACHE_CONSULTA)
        mapa = dict(raw) if isinstance(raw, dict) else {}
        if cache_validado:
            mapa[consulta_id] = cache_validado
        else:
            mapa.pop(consulta_id, None)
        user_storage[STORAGE_KEY_CACHE_CONSULTA] = mapa

    pistas_backend = list(sesion.get("pistas_reveladas") or [])

    return ConsultaInicialResult(
        consulta_id=consulta_id,
        no_encontrada=False,
        sesion=sesion,
        caso=caso,
        paciente=paciente,
        enfermedades_candidatas=candidatas,
        pruebas=list(pruebas_data.get("pruebas") or []),
        bitacora=list(bitacora_data.get("bitacora") or []),
        pistas_reveladas=pistas_backend,
        cache_recuperado=cache_validado,
    )


async def sincronizar_post_accion(
    api_client: ApiConsultaClient,
    consulta_id: str,
    *,
    incluir_pruebas: bool = False,
) -> dict[str, Any]:
    """Sincroniza bitácora, resumen de sesión y (opcionalmente) pruebas en modo solo lectura."""
    bitacora_data = await api_client.obtener_bitacora(consulta_id)
    estado_data = await api_client.obtener_estado_consulta(consulta_id)
    pruebas_data = (
        await api_client.listar_pruebas(consulta_id, incluir_resultados=False)
        if incluir_pruebas
        else None
    )
    return {
        "bitacora": list(bitacora_data.get("bitacora") or []),
        "sesion": (estado_data or {}).get("sesion") if estado_data else None,
        "pruebas": list(pruebas_data.get("pruebas") or []) if pruebas_data else None,
    }


def _formatear_resumen_bitacora(resumen: Any) -> list[str]:
    if not isinstance(resumen, dict) or not resumen:
        return []
    salida: list[str] = []
    for k, v in resumen.items():
        etiqueta = str(k).replace("_", " ")
        if isinstance(v, list):
            valor_str = ", ".join(str(x) for x in v) if v else "ninguno"
        elif isinstance(v, bool):
            valor_str = "sí" if v else "no"
        elif v is None:
            continue
        else:
            valor_str = str(v)
        salida.append(f"{etiqueta}: {valor_str}")
    return salida


def registrar_pagina_consulta(
    api_client_factory: Callable[[], ApiConsultaClient],
) -> None:
    """Registra la vista de investigación progresiva en /consulta/{consulta_id} (bajo /ui)."""

    @ui.page("/consulta/{consulta_id}")
    async def pagina_consulta(consulta_id: str) -> None:
        ui.page_title(f"Consulta {consulta_id} · {NOMBRE_APLICACION}")
        inyectar_estilos_base()

        api_client = api_client_factory()
        acciones_en_curso: set[str] = set()

        estado: dict[str, Any] = {
            "cargando_inicial": True,
            "no_encontrada": False,
            "error_inicial": None,
            "error_lectura_actual": None,
            "sesion": {},
            "caso": {},
            "paciente": {},
            "candidatas": [],
            "pruebas": [],
            "bitacora": [],
            "pistas": [],
            "pista_meta": None,
            "declaraciones_paciente": None,
            "declaraciones_familiar": None,
            "sintomas": None,
            "signos": None,
            "antecedentes": None,
            "linea_temporal": None,
            "contradicciones": None,
            "analisis": None,
            "errores_accion": {},
            "aviso_pendiente": None,
        }

        # Contenedor persistente que nunca se limpia ni elimina: contexto seguro para notify/navigate
        root_notificaciones = ui.element("div").classes("hidden")

        def _notificar(
            mensaje: str, tipo: str = "info", timeout: int = 4500
        ) -> None:
            with root_notificaciones:
                ui.notify(
                    mensaje,
                    type=tipo,
                    position="bottom-right",
                    timeout=timeout,
                )

        def _volver_al_inicio() -> None:
            with root_notificaciones:
                ui.navigate.to(ruta_interna_nicegui("/ui/"))

        def _ir_a_informe() -> None:
            destino = url_informe(consulta_id)
            if VISTAS_HABILITADAS.get("informe", False):
                with root_notificaciones:
                    ui.navigate.to(ruta_interna_nicegui(destino))
                return
            estado["aviso_pendiente"] = (
                f"El diagnóstico final, la recomendación farmacológica y el informe "
                f"({destino}) se implementarán en la HU-12."
            )
            _renderizar_aviso_pendiente()
            _notificar(estado["aviso_pendiente"], tipo="info", timeout=5000)

        # --- Diálogo de emisión y confirmación de diagnóstico final (HU-12) ---
        diag_state: dict[str, Any] = {
            "paso": "seleccion",  # seleccion | confirmacion | incierto | ya_completado
            "diagnostico": None,
            "observaciones": "",
            "enviando": False,
            "error": None,
        }
        dialogo_diagnostico = ui.dialog().props("persistent")
        with dialogo_diagnostico:
            dialogo_diag_card = ui.card().classes(
                "w-full max-w-lg bg-white rounded-2xl p-6 shadow-xl"
            )

        def _cerrar_dialogo_diagnostico() -> None:
            if diag_state["enviando"]:
                return
            dialogo_diagnostico.close()

        async def _verificar_estado_envio_incierto(btn_verif: ui.button) -> None:
            if diag_state["enviando"]:
                return
            diag_state["enviando"] = True
            btn_verif.disable()
            btn_verif.props("loading")
            try:
                res = await verificar_estado_tras_incertidumbre(
                    api_client, consulta_id
                )
            finally:
                diag_state["enviando"] = False

            if res.estado == "ya_completado":
                diag_state["paso"] = "ya_completado"
                diag_state["error"] = res.mensaje
                _renderizar_dialogo_diagnostico()
                _notificar(res.mensaje, tipo="positive")
                return
            if res.estado == "no_procesado":
                diag_state["paso"] = "confirmacion"
                diag_state["error"] = res.mensaje
                _renderizar_dialogo_diagnostico()
                _notificar(res.mensaje, tipo="info")
                return
            if res.estado == "no_encontrada":
                dialogo_diagnostico.close()
                estado["no_encontrada"] = True
                _limpiar_referencia_por_consulta_id(nicegui_app.storage.user, consulta_id)
                _renderizar_pantalla_completa()
                _notificar(res.mensaje, tipo="warning")
                return

            diag_state["paso"] = "incierto"
            diag_state["error"] = res.mensaje
            _renderizar_dialogo_diagnostico()
            _notificar(res.mensaje, tipo="warning")

        async def _confirmar_envio_diagnostico(btn_conf: ui.button) -> None:
            if diag_state["enviando"] or not diag_state.get("diagnostico"):
                return
            diag_state["enviando"] = True
            diag_state["error"] = None
            btn_conf.disable()
            btn_conf.props("loading")
            try:
                res = await enviar_diagnostico_seguro(
                    api_client=api_client,
                    consulta_id=consulta_id,
                    diagnostico=str(diag_state["diagnostico"]),
                    observaciones=str(diag_state.get("observaciones") or ""),
                )
            finally:
                diag_state["enviando"] = False

            if res.estado == "enviado":
                dialogo_diagnostico.close()
                _notificar(res.mensaje, tipo="positive")
                _ir_a_informe()
                return

            if res.estado == "ya_completado":
                diag_state["paso"] = "ya_completado"
                diag_state["error"] = res.mensaje
                _renderizar_dialogo_diagnostico()
                _notificar(res.mensaje, tipo="positive")
                return

            if res.estado == "incierto":
                diag_state["paso"] = "incierto"
                diag_state["error"] = res.mensaje
                _renderizar_dialogo_diagnostico()
                _notificar(res.mensaje, tipo="warning")
                return

            if res.estado == "no_encontrada":
                dialogo_diagnostico.close()
                estado["no_encontrada"] = True
                _limpiar_referencia_por_consulta_id(nicegui_app.storage.user, consulta_id)
                _renderizar_pantalla_completa()
                _notificar(res.mensaje, tipo="warning")
                return

            # no_procesado o error de validación
            diag_state["paso"] = "confirmacion"
            diag_state["error"] = res.mensaje
            _renderizar_dialogo_diagnostico()
            _notificar(res.mensaje, tipo="negative")

        def _renderizar_dialogo_diagnostico() -> None:
            dialogo_diag_card.clear()
            candidatas = estado["candidatas"]
            caso = estado["caso"]
            paso_actual = diag_state["paso"]

            with dialogo_diag_card:
                with ui.row().classes(
                    "w-full items-center justify-between gap-2 pb-3 mb-3 border-b border-slate-100"
                ):
                    with ui.row().classes("items-center gap-2"):
                        ui.icon("fact_check", size="24px").classes("text-teal-700")
                        ui.label("Emitir diagnóstico final").classes(
                            "text-lg font-bold text-slate-900"
                        )
                    ui.button(
                        icon="close", on_click=_cerrar_dialogo_diagnostico
                    ).props("flat round dense size=sm color=blue-grey-7")

                if diag_state.get("error"):
                    estilo_err = (
                        "bg-emerald-50 border-emerald-200 text-emerald-900"
                        if paso_actual == "ya_completado"
                        else "bg-amber-50 border-amber-200 text-amber-950"
                        if paso_actual == "incierto"
                        else "bg-rose-50 border-rose-200 text-rose-900"
                    )
                    with ui.row().classes(
                        f"w-full items-start gap-2 rounded-xl border p-3 mb-3 text-xs {estilo_err}"
                    ):
                        ui.icon("info", size="18px").classes("mt-0.5")
                        ui.label(str(diag_state["error"]))

                if paso_actual == "ya_completado":
                    ui.label(
                        "La consulta ya se encuentra completada en el servidor con su informe final generado."
                    ).classes("text-sm text-slate-700 mb-4")
                    with ui.row().classes("w-full justify-end gap-2"):
                        ui.button(
                            "Cerrar", on_click=_cerrar_dialogo_diagnostico
                        ).props("flat no-caps color=blue-grey-8")

                        def _abrir_y_cerrar() -> None:
                            dialogo_diagnostico.close()
                            _ir_a_informe()

                        ui.button(
                            "Abrir informe final",
                            icon="assignment_turned_in",
                            on_click=_abrir_y_cerrar,
                        ).props("unelevated no-caps color=teal-8").classes(
                            "font-bold rounded-lg px-4"
                        )
                    return

                if paso_actual == "incierto":
                    ui.label(
                        "No se reenvió el diagnóstico automáticamente para evitar duplicados. "
                        "Verificá primero si el servidor registró el informe."
                    ).classes("text-sm text-slate-700 mb-4")
                    with ui.row().classes("w-full justify-end gap-2 flex-wrap"):
                        ui.button(
                            "Cancelar", on_click=_cerrar_dialogo_diagnostico
                        ).props("outline no-caps color=blue-grey-8").classes(
                            "font-semibold rounded-lg"
                        )
                        btn_v = ui.button(
                            "Verificar estado en el servidor",
                            icon="refresh",
                        ).props("unelevated no-caps color=amber-9").classes(
                            "font-bold rounded-lg px-4"
                        )

                        async def _click_v(_e: Any, b: ui.button = btn_v) -> None:
                            await _verificar_estado_envio_incierto(b)

                        btn_v.on_click(_click_v)
                    return

                if paso_actual == "seleccion":
                    ui.label(
                        "Seleccioná una enfermedad candidata del caso y agregá observaciones opcionales."
                    ).classes("text-sm text-slate-600 mb-3")

                    if not candidatas:
                        ui.label(
                            "Este caso no tiene enfermedades candidatas registradas para seleccionar."
                        ).classes("text-sm text-rose-700 mb-4")
                        with ui.row().classes("w-full justify-end"):
                            ui.button(
                                "Cancelar", on_click=_cerrar_dialogo_diagnostico
                            ).props("outline no-caps color=blue-grey-8")
                        return

                    opciones = {
                        str(c["enfermedad_id"]): f"{c.get('nombre') or c['enfermedad_id']} ({c['enfermedad_id']})"
                        for c in candidatas
                        if c.get("enfermedad_id")
                    }
                    radio_diag = ui.radio(
                        opciones,
                        value=diag_state.get("diagnostico"),
                    ).classes("w-full mb-3")
                    radio_diag.on_value_change(
                        lambda e: diag_state.__setitem__("diagnostico", e.value)
                    )

                    obs_area = ui.textarea(
                        label="Observaciones clínicas (opcional)",
                        value=str(diag_state.get("observaciones") or ""),
                        placeholder="Ej.: Evitar AINEs por signos de alarma y trombocitopenia.",
                    ).props("outlined autogrow rows=2").classes("w-full mb-4")
                    obs_area.on_value_change(
                        lambda e: diag_state.__setitem__("observaciones", e.value or "")
                    )

                    def _ir_a_confirmacion() -> None:
                        if not diag_state.get("diagnostico"):
                            diag_state["error"] = (
                                "Seleccioná una enfermedad candidata antes de continuar."
                            )
                            _renderizar_dialogo_diagnostico()
                            return
                        diag_state["error"] = None
                        diag_state["paso"] = "confirmacion"
                        _renderizar_dialogo_diagnostico()

                    with ui.row().classes("w-full justify-end gap-2 flex-wrap"):
                        ui.button(
                            "Cancelar", on_click=_cerrar_dialogo_diagnostico
                        ).props("outline no-caps color=blue-grey-8").classes(
                            "font-semibold rounded-lg px-4"
                        )
                        ui.button(
                            "Continuar a confirmación",
                            icon="arrow_forward",
                            on_click=_ir_a_confirmacion,
                        ).props("unelevated no-caps color=teal-8").classes(
                            "font-bold rounded-lg px-4"
                        )
                    return

                # paso_actual == "confirmacion"
                diag_id = str(diag_state.get("diagnostico") or "")
                diag_nombre = _nombre_enfermedad(diag_id)
                obs_limpia = str(diag_state.get("observaciones") or "").strip()

                ui.label(
                    "Confirmá el diagnóstico que vas a enviar al motor Prolog:"
                ).classes("text-sm text-slate-700 mb-3")

                with ui.column().classes(
                    "w-full rounded-xl bg-slate-50 border border-slate-200 p-4 gap-2 mb-3"
                ):
                    ui.label(
                        f"Caso: {caso.get('titulo') or caso.get('caso_id') or '—'} · Sesión: {consulta_id}"
                    ).classes("text-xs text-slate-500 font-mono")
                    ui.label(f"Diagnóstico a enviar: {diag_nombre}").classes(
                        "text-base font-extrabold text-teal-900"
                    )
                    ui.label(f"Identificador: {diag_id}").classes(
                        "text-xs font-mono text-slate-500"
                    )
                    ui.label(
                        f"Observaciones: {obs_limpia}"
                        if obs_limpia
                        else "Observaciones: sin observaciones adicionales."
                    ).classes("text-xs text-slate-700")

                ui.label(
                    "Al confirmar, se cerrará la consulta y se generará el informe final académico. "
                    "Si pulsás Cancelar, la investigación quedará intacta."
                ).classes("text-xs text-slate-500 mb-4")

                def _volver_a_seleccion() -> None:
                    if diag_state["enviando"]:
                        return
                    diag_state["error"] = None
                    diag_state["paso"] = "seleccion"
                    _renderizar_dialogo_diagnostico()

                with ui.row().classes("w-full justify-end gap-2 flex-wrap"):
                    ui.button(
                        "Volver a editar", on_click=_volver_a_seleccion
                    ).props("flat no-caps color=blue-grey-8").classes(
                        "font-semibold rounded-lg"
                    )
                    ui.button(
                        "Cancelar", on_click=_cerrar_dialogo_diagnostico
                    ).props("outline no-caps color=blue-grey-8").classes(
                        "font-semibold rounded-lg px-3"
                    )
                    btn_conf = ui.button(
                        "Confirmar y enviar diagnóstico",
                        icon="check_circle",
                    ).props("unelevated no-caps color=green-8").classes(
                        "font-bold rounded-lg px-4"
                    )

                    async def _click_conf(_e: Any, b: ui.button = btn_conf) -> None:
                        await _confirmar_envio_diagnostico(b)

                    btn_conf.on_click(_click_conf)

        def _abrir_dialogo_diagnostico() -> None:
            if normalizar_estado_sesion(estado["sesion"].get("estado")) == "completado":
                _ir_a_informe()
                return
            diag_state["paso"] = "seleccion"
            diag_state["diagnostico"] = None
            diag_state["observaciones"] = ""
            diag_state["enviando"] = False
            diag_state["error"] = None
            _renderizar_dialogo_diagnostico()
            dialogo_diagnostico.open()

        def _aplicar_cache_en_estado(cache: dict[str, Any]) -> None:
            for clave in (
                "declaraciones_paciente",
                "declaraciones_familiar",
                "sintomas",
                "signos",
                "antecedentes",
                "linea_temporal",
                "contradicciones",
                "analisis",
                "pista_meta",
            ):
                if clave in cache:
                    estado[clave] = cache[clave]

        def _guardar_cache(clave: str, valor: Any) -> None:
            guardar_en_cache_consulta(
                nicegui_app.storage.user, consulta_id, clave, valor
            )

        def _nombre_enfermedad(enf_id: str) -> str:
            for c in estado["candidatas"]:
                if c.get("enfermedad_id") == enf_id:
                    return str(c.get("nombre") or enf_id)
            return enf_id.replace("_", " ").capitalize()

        # --- Encabezado superior ---
        with ui.header(elevated=False).classes(
            "bg-white/95 backdrop-blur border-b border-slate-200 text-slate-900 px-4 sm:px-6 py-3"
        ):
            with ui.row().classes(
                "w-full max-w-7xl mx-auto items-center justify-between gap-3 flex-wrap"
            ):
                with ui.row().classes("items-center gap-3 flex-wrap"):
                    ui.button(
                        "Volver al inicio",
                        icon="arrow_back",
                        on_click=_volver_al_inicio,
                    ).props("outline dense no-caps color=teal-8").classes(
                        "font-semibold rounded-lg px-3"
                    )
                    with ui.row().classes("items-center gap-2"):
                        ui.icon("biotech", size="24px").classes("text-teal-700")
                        with ui.column().classes("gap-0"):
                            ui.label("Módulo de Consulta").classes(
                                "text-sm sm:text-base font-bold text-slate-900 leading-tight"
                            )
                            ui.label(NOMBRE_APLICACION).classes(
                                "text-xs text-slate-500 leading-tight"
                            )

                with ui.row().classes("items-center gap-2 flex-wrap"):
                    header_status_container = ui.row().classes(
                        "items-center gap-2 flex-wrap"
                    )

                    async def _click_refrescar_lectura() -> None:
                        await recargar_solo_lectura(es_inicial=False)

                    btn_refrescar = ui.button(
                        "Actualizar lectura",
                        icon="refresh",
                        on_click=_click_refrescar_lectura,
                    ).props("flat dense no-caps color=teal-8").classes(
                        "font-semibold text-sm rounded-lg px-2.5"
                    )
                    ui.link("API Docs", "/docs", new_tab=True).classes(
                        "text-xs font-medium text-slate-500 hover:text-teal-700 px-2 py-1 no-underline"
                    )

        # --- Contenedor principal ---
        main_container = ui.column().classes(
            "w-full max-w-7xl mx-auto px-4 sm:px-6 py-6 gap-5"
        )

        # Referencias a contenedores internos del workspace (creados una vez al montar datos)
        refs: dict[str, Any] = {}

        def _renderizar_header_estado() -> None:
            header_status_container.clear()
            estado_cod = normalizar_estado_sesion(estado["sesion"].get("estado"))
            meta = ESTADOS_UI.get(estado_cod, ESTADOS_UI["en_progreso"])
            with header_status_container:
                ui.label(f"Sesión: {consulta_id}").classes(
                    "text-xs font-mono font-semibold text-teal-900 bg-teal-50 "
                    "border border-teal-200 px-2.5 py-1 rounded-full"
                )
                if not estado["no_encontrada"] and estado["sesion"]:
                    with ui.row().classes(
                        f"items-center gap-1.5 px-2.5 py-1 rounded-full text-xs font-semibold "
                        f"{meta['badge_classes']}"
                    ):
                        ui.element("span").classes(
                            f"w-2 h-2 rounded-full {meta['dot_color']}"
                        )
                        ui.label(meta["etiqueta"])

        def _renderizar_aviso_pendiente() -> None:
            cont = refs.get("aviso_pendiente")
            if cont is None:
                return
            cont.clear()
            texto = estado.get("aviso_pendiente")
            if not texto:
                return
            with cont:
                with ui.card().classes(
                    "w-full bg-teal-50 border border-teal-200 rounded-xl p-3.5 shadow-none"
                ):
                    with ui.row().classes(
                        "w-full items-center justify-between gap-2 flex-nowrap"
                    ):
                        with ui.row().classes("items-center gap-2"):
                            ui.icon("info", size="20px").classes("text-teal-700")
                            ui.label(texto).classes("text-sm text-teal-900")

                        def _cerrar() -> None:
                            estado["aviso_pendiente"] = None
                            _renderizar_aviso_pendiente()

                        ui.button(icon="close", on_click=_cerrar).props(
                            "flat round dense size=sm color=teal-9"
                        )

        def _renderizar_error_lectura() -> None:
            cont = refs.get("error_lectura")
            if cont is None:
                return
            cont.clear()
            err = estado.get("error_lectura_actual")
            if not err:
                return
            with cont:
                with ui.card().classes(
                    "w-full bg-amber-50 border border-amber-200 rounded-xl p-3.5 shadow-none"
                ):
                    with ui.row().classes(
                        "w-full items-center justify-between gap-3 flex-wrap"
                    ):
                        with ui.row().classes("items-center gap-2"):
                            ui.icon("cloud_off", size="20px").classes("text-amber-800")
                            ui.label(
                                f"Error al actualizar lectura desde el servidor (se conserva lo ya mostrado): {err}"
                            ).classes("text-sm text-amber-950")
                        ui.button(
                            "Reintentar lectura",
                            icon="refresh",
                            on_click=_click_refrescar_lectura,
                        ).props("outline dense no-caps color=amber-9").classes(
                            "font-semibold rounded-lg"
                        )

        def _renderizar_error_panel(clave: str) -> None:
            err = estado["errores_accion"].get(clave)
            if not err:
                return
            with ui.row().classes(
                "w-full items-center gap-2 rounded-lg bg-rose-50 border border-rose-200 px-3 py-2 text-xs text-rose-900"
            ):
                ui.icon("error_outline", size="18px").classes("text-rose-700")
                ui.label(err)

        def _renderizar_ficha_caso() -> None:
            cont = refs.get("ficha_caso")
            if cont is None:
                return
            cont.clear()
            caso = estado["caso"]
            sesion = estado["sesion"]
            dif_raw = str(caso.get("dificultad") or "intermedio").lower()
            dif_etiqueta, dif_classes = DIFICULTAD_UI.get(
                dif_raw,
                (dif_raw.capitalize(), "bg-slate-100 text-slate-700 border border-slate-200"),
            )
            estado_cod = normalizar_estado_sesion(sesion.get("estado"))

            with cont:
                with ui.element("section").classes(
                    "w-full rounded-2xl ld-hero-bg text-white p-5 sm:p-6 shadow-md"
                ):
                    with ui.row().classes(
                        "w-full items-start justify-between gap-4 flex-wrap"
                    ):
                        with ui.column().classes("gap-2 max-w-4xl"):
                            with ui.row().classes("items-center gap-2 flex-wrap"):
                                ui.label(
                                    f"Caso: {caso.get('caso_id') or sesion.get('caso_id') or '—'}"
                                ).classes(
                                    "text-xs font-mono bg-white/15 text-teal-100 px-2.5 py-0.5 rounded-full border border-white/20"
                                )
                                ui.label(f"Dificultad: {dif_etiqueta}").classes(
                                    "text-xs font-semibold bg-white/15 text-white px-2.5 py-0.5 rounded-full border border-white/20"
                                )
                                if sesion.get("investigador"):
                                    ui.label(
                                        f"Investigador: {sesion['investigador']}"
                                    ).classes(
                                        "text-xs bg-white/10 text-slate-100 px-2.5 py-0.5 rounded-full"
                                    )
                            ui.label(
                                str(caso.get("titulo") or "Caso clínico en investigación")
                            ).classes("text-2xl sm:text-3xl font-extrabold tracking-tight text-white")
                            with ui.column().classes("gap-0.5"):
                                ui.label("Motivo de consulta").classes(
                                    "text-xs uppercase tracking-wider font-semibold text-teal-200"
                                )
                                ui.label(
                                    str(caso.get("motivo") or "Sin motivo de consulta registrado.")
                                ).classes("text-sm sm:text-base text-slate-100/95 leading-relaxed")

                        with ui.column().classes("items-end gap-2"):
                            if estado_cod == "completado":
                                ui.button(
                                    "Ver informe final",
                                    icon="assignment_turned_in",
                                    on_click=_ir_a_informe,
                                ).props("unelevated no-caps color=white text-color=teal-10").classes(
                                    "font-bold rounded-xl px-4"
                                )
                            else:
                                ui.button(
                                    "Diagnóstico final",
                                    icon="fact_check",
                                    on_click=_abrir_dialogo_diagnostico,
                                ).props("unelevated no-caps color=white text-color=teal-10").classes(
                                    "font-bold rounded-xl px-4 text-xs sm:text-sm shadow-sm"
                                )

                    if estado_cod == "completado":
                        diag_guardado = sesion.get("diagnostico_emitido")
                        with ui.row().classes(
                            "w-full items-center justify-between gap-3 flex-wrap mt-4 rounded-xl "
                            "bg-emerald-500/20 border border-emerald-200/40 px-4 py-2.5"
                        ):
                            ui.label(
                                f"Esta consulta ya está completada"
                                + (
                                    f" (diagnóstico enviado: {_nombre_enfermedad(str(diag_guardado))})."
                                    if diag_guardado
                                    else "."
                                )
                                + " Podés abrir el informe final guardado."
                            ).classes("text-xs sm:text-sm text-emerald-50 font-medium")
                            ui.button(
                                "Abrir informe guardado",
                                icon="open_in_new",
                                on_click=_ir_a_informe,
                            ).props("outline dense no-caps color=white").classes(
                                "font-semibold rounded-lg px-3"
                            )

                    # Indicadores compactos de descubrimiento de la sesión
                    evid_n = len(sesion.get("evidencias_descubiertas") or [])
                    ant_n = len(sesion.get("antecedentes_descubiertos") or [])
                    decl_n = len(sesion.get("declaraciones_descubiertas") or [])
                    pruebas_n = len(sesion.get("pruebas_solicitadas") or [])
                    pistas_n = len(sesion.get("pistas_reveladas") or [])
                    with ui.row().classes(
                        "w-full grid grid-cols-2 sm:grid-cols-5 gap-2.5 pt-4 mt-4 border-t border-white/15"
                    ):
                        for label_kpi, val_kpi in (
                            ("Declaraciones", str(decl_n)),
                            ("Evidencias", str(evid_n)),
                            ("Antecedentes", str(ant_n)),
                            ("Pruebas pedidas", str(pruebas_n)),
                            ("Pistas usadas", str(pistas_n)),
                        ):
                            with ui.element("div").classes(
                                "rounded-xl bg-white/10 border border-white/15 px-3 py-2"
                            ):
                                ui.label(label_kpi).classes("text-xs text-teal-100")
                                ui.label(val_kpi).classes("text-lg font-bold text-white")

        def _renderizar_paciente_y_candidatas() -> None:
            cont = refs.get("paciente_candidatas")
            if cont is None:
                return
            cont.clear()
            paciente = estado["paciente"]
            candidatas = estado["candidatas"]
            analisis_actual = estado.get("analisis")
            prob_por_enf: dict[str, dict[str, Any]] = {}
            descartadas_por_enf: dict[str, str] = {}
            criterios_min_set: set[str] = set()
            if isinstance(analisis_actual, dict):
                an = analisis_actual.get("analisis") or {}
                for p in an.get("probabilidades") or []:
                    prob_por_enf[str(p.get("enfermedad"))] = p
                for d in an.get("diagnosticos_descartados") or []:
                    descartadas_por_enf[str(d.get("enfermedad"))] = str(d.get("motivo") or "")
                criterios_min_set = set(an.get("criterios_minimos_cumplidos") or [])

            with cont:
                with ui.element("div").classes(
                    "w-full grid grid-cols-1 lg:grid-cols-12 gap-5"
                ):
                    # Tarjeta de Datos del Paciente
                    with ui.card().classes(
                        "lg:col-span-6 w-full bg-white border border-slate-200 rounded-2xl p-5 shadow-sm"
                    ):
                        with ui.row().classes("items-center gap-2 mb-3"):
                            ui.icon("person", size="22px").classes("text-teal-700")
                            ui.label("Datos del paciente").classes(
                                "text-base font-bold text-slate-900"
                            )

                        if not paciente:
                            ui.label(
                                "No hay datos de paciente registrados para este caso."
                            ).classes("text-sm text-slate-500")
                        else:
                            with ui.element("div").classes(
                                "w-full grid grid-cols-2 sm:grid-cols-4 gap-3 mb-4"
                            ):
                                embarazo_raw = str(paciente.get("embarazo") or "no").lower()
                                embarazo_txt = "Sí" if embarazo_raw == "si" else "No"
                                for titulo_d, val_d in (
                                    ("Nombre", str(paciente.get("nombre") or "—")),
                                    ("Edad", f"{paciente.get('edad', '—')} años"),
                                    ("Peso", f"{paciente.get('peso_kg', '—')} kg"),
                                    ("Embarazo", embarazo_txt),
                                ):
                                    with ui.element("div").classes(
                                        "rounded-xl bg-slate-50 border border-slate-200 px-3 py-2"
                                    ):
                                        ui.label(titulo_d).classes(
                                            "text-xs text-slate-500 font-medium"
                                        )
                                        ui.label(val_d).classes(
                                            "text-sm font-bold text-slate-900 mt-0.5"
                                        )

                            with ui.column().classes("w-full gap-2.5"):
                                for seccion_lbl, lista_raw, vacio_txt, estilo_alerta in (
                                    (
                                        "Alergias",
                                        paciente.get("alergias"),
                                        "ninguna",
                                        "bg-rose-50 text-rose-800 border border-rose-200",
                                    ),
                                    (
                                        "Enfermedades crónicas",
                                        paciente.get("enfermedades_cronicas"),
                                        "ninguna",
                                        "bg-amber-50 text-amber-900 border border-amber-200",
                                    ),
                                    (
                                        "Medicamentos actuales",
                                        paciente.get("medicamentos_actuales"),
                                        "ninguno",
                                        "bg-sky-50 text-sky-900 border border-sky-200",
                                    ),
                                ):
                                    with ui.row().classes("items-center gap-2 flex-wrap"):
                                        ui.label(f"{seccion_lbl}:").classes(
                                            "text-xs font-semibold text-slate-600 min-w-[140px]"
                                        )
                                        for item_txt in _formatear_lista_clinica(
                                            lista_raw, vacio_txt
                                        ):
                                            clase_chip = (
                                                "bg-slate-100 text-slate-600 border border-slate-200"
                                                if _es_item_vacio_clinico(item_txt)
                                                else estilo_alerta
                                            )
                                            ui.label(item_txt).classes(
                                                f"text-xs font-medium px-2.5 py-0.5 rounded-full {clase_chip}"
                                            )

                    # Tarjeta de Enfermedades Candidatas
                    with ui.card().classes(
                        "lg:col-span-6 w-full bg-white border border-slate-200 rounded-2xl p-5 shadow-sm"
                    ):
                        with ui.row().classes(
                            "w-full items-center justify-between gap-2 mb-3 flex-wrap"
                        ):
                            with ui.row().classes("items-center gap-2"):
                                ui.icon("medical_services", size="22px").classes(
                                    "text-teal-700"
                                )
                                ui.label("Enfermedades candidatas").classes(
                                    "text-base font-bold text-slate-900"
                                )
                            ui.label(f"{len(candidatas)} hipótesis").classes(
                                "text-xs font-semibold text-slate-500 bg-slate-100 px-2.5 py-0.5 rounded-full"
                            )

                        if not candidatas:
                            ui.label(
                                "No hay enfermedades candidatas definidas para este caso."
                            ).classes("text-sm text-slate-500")
                        else:
                            with ui.element("div").classes(
                                "w-full grid grid-cols-1 sm:grid-cols-2 gap-2.5"
                            ):
                                for cand in candidatas:
                                    eid = str(cand.get("enfermedad_id") or "")
                                    nombre = str(cand.get("nombre") or eid)
                                    prob = prob_por_enf.get(eid)
                                    descartada_motivo = descartadas_por_enf.get(eid)

                                    with ui.element("div").classes(
                                        "rounded-xl border border-slate-200 bg-slate-50/70 p-3 flex flex-col gap-1.5"
                                    ):
                                        with ui.row().classes(
                                            "w-full items-center justify-between gap-2"
                                        ):
                                            ui.label(nombre).classes(
                                                "text-sm font-bold text-slate-900"
                                            )
                                            if prob:
                                                niv = str(prob.get("nivel") or "sin_evidencia")
                                                niv_lbl, niv_cls = NIVEL_PROB_UI.get(
                                                    niv,
                                                    (niv.capitalize(), "bg-slate-100 text-slate-700"),
                                                )
                                                ui.label(
                                                    f"{prob.get('puntaje', 0)} pts · {niv_lbl}"
                                                ).classes(
                                                    f"text-xs font-semibold px-2 py-0.5 rounded-full {niv_cls}"
                                                )
                                        ui.label(eid).classes(
                                            "text-xs font-mono text-slate-400"
                                        )
                                        if eid in criterios_min_set:
                                            ui.label("Cumple criterios mínimos").classes(
                                                "text-xs font-medium text-emerald-700"
                                            )
                                        if descartada_motivo:
                                            ui.label(
                                                f"Descartada: {descartada_motivo}"
                                            ).classes("text-xs text-rose-700")

        async def _ejecutar_accion(
            clave_accion: str,
            boton: ui.button | None,
            coro_accion: Callable[[], Any],
            *,
            incluir_pruebas_sync: bool = False,
            on_exito: Callable[[dict[str, Any]], None],
            mensaje_error_prefijo: str,
        ) -> None:
            if clave_accion in acciones_en_curso:
                return
            acciones_en_curso.add(clave_accion)
            estado["errores_accion"].pop(clave_accion, None)
            if boton is not None:
                boton.disable()
                boton.props("loading")
            try:
                datos = await coro_accion()
            except ApiNoEncontradoError as exc:
                estado["no_encontrada"] = True
                _limpiar_referencia_por_consulta_id(nicegui_app.storage.user, consulta_id)
                _renderizar_pantalla_completa()
                _notificar(str(exc), tipo="warning")
                return
            except ApiError as exc:
                estado["errores_accion"][clave_accion] = f"{mensaje_error_prefijo}: {exc}"
                _notificar(estado["errores_accion"][clave_accion], tipo="negative")
                if boton is not None:
                    boton.props(remove="loading")
                    boton.enable()
                _renderizar_paneles_investigacion()
                return
            finally:
                acciones_en_curso.discard(clave_accion)

            on_exito(datos)

            # Sincronizar bitácora y estado desde el backend (solo lectura)
            try:
                sync = await sincronizar_post_accion(
                    api_client,
                    consulta_id,
                    incluir_pruebas=incluir_pruebas_sync,
                )
                estado["bitacora"] = sync["bitacora"]
                if sync["sesion"] is not None:
                    estado["sesion"] = sync["sesion"]
                    estado["pistas"] = list(sync["sesion"].get("pistas_reveladas") or [])
                if sync["pruebas"] is not None:
                    estado["pruebas"] = sync["pruebas"]
                estado["error_lectura_actual"] = None
            except ApiError as exc:
                estado["error_lectura_actual"] = str(exc)
                _notificar(
                    f"La acción se completó, pero falló la actualización de bitácora: {exc}",
                    tipo="warning",
                )

            if boton is not None:
                try:
                    boton.props(remove="loading")
                    boton.enable()
                except Exception:
                    pass

            _renderizar_header_estado()
            _renderizar_error_lectura()
            _renderizar_ficha_caso()
            _renderizar_paciente_y_candidatas()
            _renderizar_paneles_investigacion()
            _renderizar_bitacora()

        def _renderizar_panel_interrogatorio() -> None:
            cont = refs.get("panel_interrogatorio")
            if cont is None:
                return
            cont.clear()
            decl_pac = estado["declaraciones_paciente"]
            decl_fam = estado["declaraciones_familiar"]
            decl_ids_backend = list(estado["sesion"].get("declaraciones_descubiertas") or [])
            acciones_backend = set(estado["sesion"].get("acciones_consultadas") or [])

            with cont:
                with ui.card().classes(
                    "w-full bg-white border border-slate-200 rounded-2xl p-5 shadow-sm"
                ):
                    with ui.row().classes(
                        "w-full items-center justify-between gap-3 flex-wrap mb-3"
                    ):
                        with ui.row().classes("items-center gap-2"):
                            ui.icon("record_voice_over", size="22px").classes(
                                "text-teal-700"
                            )
                            with ui.column().classes("gap-0"):
                                ui.label("Interrogatorio").classes(
                                    "text-base font-bold text-slate-900"
                                )
                                ui.label(
                                    "Entrevistá por separado al paciente y al familiar para detectar inconsistencias."
                                ).classes("text-xs text-slate-500")

                        with ui.row().classes("items-center gap-2 flex-wrap"):
                            btn_pac = ui.button(
                                "Interrogar al paciente",
                                icon="person_search",
                            ).props("unelevated dense no-caps color=teal-8").classes(
                                "font-semibold rounded-lg px-3"
                            )
                            btn_fam = ui.button(
                                "Interrogar al familiar",
                                icon="groups",
                            ).props("outline dense no-caps color=teal-8").classes(
                                "font-semibold rounded-lg px-3"
                            )

                            async def _click_pac(_e: Any, b: ui.button = btn_pac) -> None:
                                await _ejecutar_accion(
                                    "interrogar_paciente",
                                    b,
                                    lambda: api_client.interrogar(
                                        consulta_id, emisor="paciente"
                                    ),
                                    on_exito=lambda data: (
                                        estado.__setitem__(
                                            "declaraciones_paciente",
                                            list(data.get("declaraciones") or []),
                                        ),
                                        _guardar_cache(
                                            "declaraciones_paciente",
                                            list(data.get("declaraciones") or []),
                                        ),
                                        _notificar(
                                            f"Declaraciones del paciente reveladas ({data.get('total', 0)}).",
                                            tipo="positive",
                                        ),
                                    ),
                                    mensaje_error_prefijo="Error al interrogar al paciente",
                                )

                            async def _click_fam(_e: Any, b: ui.button = btn_fam) -> None:
                                await _ejecutar_accion(
                                    "interrogar_familiar",
                                    b,
                                    lambda: api_client.interrogar(
                                        consulta_id, emisor="familiar"
                                    ),
                                    on_exito=lambda data: (
                                        estado.__setitem__(
                                            "declaraciones_familiar",
                                            list(data.get("declaraciones") or []),
                                        ),
                                        _guardar_cache(
                                            "declaraciones_familiar",
                                            list(data.get("declaraciones") or []),
                                        ),
                                        _notificar(
                                            f"Declaraciones del familiar reveladas ({data.get('total', 0)}).",
                                            tipo="positive",
                                        ),
                                    ),
                                    mensaje_error_prefijo="Error al interrogar al familiar",
                                )

                            btn_pac.on_click(_click_pac)
                            btn_fam.on_click(_click_fam)

                    _renderizar_error_panel("interrogar_paciente")
                    _renderizar_error_panel("interrogar_familiar")

                    todas_decls: list[dict[str, Any]] = []
                    if isinstance(decl_pac, list):
                        todas_decls.extend(decl_pac)
                    if isinstance(decl_fam, list):
                        todas_decls.extend(decl_fam)

                    if todas_decls:
                        with ui.column().classes("w-full gap-2.5 mt-2"):
                            for decl in todas_decls:
                                emisor = str(decl.get("emisor") or "paciente")
                                es_pac = emisor == "paciente"
                                badge_cls = (
                                    "bg-teal-50 text-teal-800 border border-teal-200"
                                    if es_pac
                                    else "bg-indigo-50 text-indigo-800 border border-indigo-200"
                                )
                                with ui.element("div").classes(
                                    "w-full rounded-xl bg-slate-50 border border-slate-200 p-3.5"
                                ):
                                    with ui.row().classes(
                                        "items-center justify-between gap-2 flex-wrap mb-1.5"
                                    ):
                                        ui.label(
                                            "Paciente" if es_pac else "Familiar"
                                        ).classes(
                                            f"text-xs font-semibold px-2.5 py-0.5 rounded-full {badge_cls}"
                                        )
                                        ui.label(
                                            f"{decl.get('declaracion_id', '')} · {decl.get('afirmacion_clave', '')}"
                                        ).classes("text-xs font-mono text-slate-400")
                                    ui.label(f"«{decl.get('texto', '')}»").classes(
                                        "text-sm text-slate-800 italic leading-relaxed"
                                    )
                    elif decl_ids_backend or (
                        "interrogar_paciente" in acciones_backend
                        or "interrogar_familiar" in acciones_backend
                    ):
                        with ui.element("div").classes(
                            "w-full rounded-xl bg-slate-50 border border-dashed border-slate-300 p-3.5 text-sm text-slate-600"
                        ):
                            ui.label(
                                "Declaraciones ya registradas en la sesión del servidor: "
                                + (", ".join(decl_ids_backend) if decl_ids_backend else "sin detalle expuesto en lectura inicial.")
                            )
                            ui.label(
                                "Para evitar repetir acciones automáticamente en bitácora, pulsá el botón correspondiente solo si deseás volver a consultarlas."
                            ).classes("text-xs text-slate-500 mt-1")
                    else:
                        ui.label(
                            "Aún no se ha realizado el interrogatorio. Las declaraciones permanecen ocultas hasta que entrevistés al paciente o al familiar."
                        ).classes(
                            "text-sm text-slate-500 bg-slate-50 border border-dashed border-slate-200 rounded-xl p-4 w-full"
                        )

        def _renderizar_panel_examen_y_antecedentes() -> None:
            cont = refs.get("panel_examen")
            if cont is None:
                return
            cont.clear()
            sintomas = estado["sintomas"]
            signos = estado["signos"]
            antecedentes = estado["antecedentes"]
            pruebas_ids_backend = set(estado["sesion"].get("pruebas_solicitadas") or [])
            evid_ids_backend = [
                eid
                for eid in (estado["sesion"].get("evidencias_descubiertas") or [])
                if eid not in pruebas_ids_backend
            ]
            ant_ids_backend = list(estado["sesion"].get("antecedentes_descubiertos") or [])

            with cont:
                with ui.card().classes(
                    "w-full bg-white border border-slate-200 rounded-2xl p-5 shadow-sm"
                ):
                    with ui.row().classes(
                        "w-full items-center justify-between gap-3 flex-wrap mb-3"
                    ):
                        with ui.row().classes("items-center gap-2"):
                            ui.icon("monitor_heart", size="22px").classes(
                                "text-teal-700"
                            )
                            with ui.column().classes("gap-0"):
                                ui.label("Examen físico y Antecedentes").classes(
                                    "text-base font-bold text-slate-900"
                                )
                                ui.label(
                                    "Revelá síntomas reportados, signos clínicos y antecedentes relevantes."
                                ).classes("text-xs text-slate-500")

                        with ui.row().classes("items-center gap-2 flex-wrap"):
                            btn_sint = ui.button(
                                "Examinar síntomas", icon="sick"
                            ).props("unelevated dense no-caps color=teal-8").classes(
                                "font-semibold rounded-lg px-3"
                            )
                            btn_sig = ui.button(
                                "Revisar signos", icon="favorite"
                            ).props("outline dense no-caps color=teal-8").classes(
                                "font-semibold rounded-lg px-3"
                            )
                            btn_ant = ui.button(
                                "Revisar antecedentes", icon="history_edu"
                            ).props("outline dense no-caps color=blue-grey-8").classes(
                                "font-semibold rounded-lg px-3"
                            )

                            async def _click_sint(_e: Any, b: ui.button = btn_sint) -> None:
                                await _ejecutar_accion(
                                    "examinar_sintomas",
                                    b,
                                    lambda: api_client.examinar_sintomas(consulta_id),
                                    on_exito=lambda data: (
                                        estado.__setitem__(
                                            "sintomas", list(data.get("sintomas") or [])
                                        ),
                                        _guardar_cache(
                                            "sintomas", list(data.get("sintomas") or [])
                                        ),
                                        _notificar(
                                            f"Síntomas examinados ({data.get('total', 0)} hallazgos).",
                                            tipo="positive",
                                        ),
                                    ),
                                    mensaje_error_prefijo="Error al examinar síntomas",
                                )

                            async def _click_sig(_e: Any, b: ui.button = btn_sig) -> None:
                                await _ejecutar_accion(
                                    "revisar_signos",
                                    b,
                                    lambda: api_client.revisar_signos(consulta_id),
                                    on_exito=lambda data: (
                                        estado.__setitem__(
                                            "signos", list(data.get("signos") or [])
                                        ),
                                        _guardar_cache(
                                            "signos", list(data.get("signos") or [])
                                        ),
                                        _notificar(
                                            f"Signos clínicos revisados ({data.get('total', 0)} hallazgos).",
                                            tipo="positive",
                                        ),
                                    ),
                                    mensaje_error_prefijo="Error al revisar signos clínicos",
                                )

                            async def _click_ant(_e: Any, b: ui.button = btn_ant) -> None:
                                await _ejecutar_accion(
                                    "revisar_antecedentes",
                                    b,
                                    lambda: api_client.revisar_antecedentes(consulta_id),
                                    on_exito=lambda data: (
                                        estado.__setitem__(
                                            "antecedentes",
                                            list(data.get("antecedentes") or []),
                                        ),
                                        _guardar_cache(
                                            "antecedentes",
                                            list(data.get("antecedentes") or []),
                                        ),
                                        _notificar(
                                            f"Antecedentes revisados ({data.get('total', 0)} registros).",
                                            tipo="positive",
                                        ),
                                    ),
                                    mensaje_error_prefijo="Error al revisar antecedentes",
                                )

                            btn_sint.on_click(_click_sint)
                            btn_sig.on_click(_click_sig)
                            btn_ant.on_click(_click_ant)

                    _renderizar_error_panel("examinar_sintomas")
                    _renderizar_error_panel("revisar_signos")
                    _renderizar_error_panel("revisar_antecedentes")

                    hay_revelados = (
                        sintomas is not None
                        or signos is not None
                        or antecedentes is not None
                    )
                    if not hay_revelados:
                        if evid_ids_backend or ant_ids_backend:
                            with ui.element("div").classes(
                                "w-full rounded-xl bg-slate-50 border border-dashed border-slate-300 p-3.5 text-sm text-slate-600"
                            ):
                                if evid_ids_backend:
                                    ui.label(
                                        "Evidencias ya registradas en la sesión: "
                                        + ", ".join(evid_ids_backend)
                                    )
                                if ant_ids_backend:
                                    ui.label(
                                        "Antecedentes ya registrados en la sesión: "
                                        + ", ".join(ant_ids_backend)
                                    ).classes("mt-1")
                                ui.label(
                                    "Pulsá un botón solo si necesitás volver a consultar el detalle."
                                ).classes("text-xs text-slate-500 mt-1")
                        else:
                            ui.label(
                                "Los síntomas, signos clínicos y antecedentes permanecen ocultos hasta que ejecutés cada acción de examen."
                            ).classes(
                                "text-sm text-slate-500 bg-slate-50 border border-dashed border-slate-200 rounded-xl p-4 w-full"
                            )
                        return

                    with ui.column().classes("w-full gap-4 mt-2"):
                        for subtitulo, lista_ev, icono_ev in (
                            ("Síntomas reportados", sintomas, "sick"),
                            ("Signos clínicos", signos, "favorite"),
                        ):
                            if lista_ev is None:
                                continue
                            with ui.column().classes("w-full gap-2"):
                                with ui.row().classes("items-center gap-1.5"):
                                    ui.icon(icono_ev, size="18px").classes("text-teal-700")
                                    ui.label(
                                        f"{subtitulo} ({len(lista_ev)})"
                                    ).classes("text-sm font-bold text-slate-800")
                                if not lista_ev:
                                    ui.label("Sin hallazgos registrados.").classes(
                                        "text-xs text-slate-500"
                                    )
                                else:
                                    with ui.element("div").classes(
                                        "w-full grid grid-cols-1 md:grid-cols-2 gap-2.5"
                                    ):
                                        for ev in lista_ev:
                                            val = str(ev.get("valor") or "")
                                            val_cls = (
                                                "bg-emerald-50 text-emerald-800 border border-emerald-200"
                                                if val in {"presente", "positivo"}
                                                else "bg-slate-100 text-slate-600 border border-slate-200"
                                            )
                                            with ui.element("div").classes(
                                                "rounded-xl bg-slate-50 border border-slate-200 p-3 flex flex-col gap-1"
                                            ):
                                                with ui.row().classes(
                                                    "w-full items-center justify-between gap-2"
                                                ):
                                                    ui.label(val.capitalize()).classes(
                                                        f"text-xs font-semibold px-2 py-0.5 rounded-full {val_cls}"
                                                    )
                                                    ui.label(
                                                        f"{ev.get('tiempo_horas', 0)} h evolución"
                                                    ).classes("text-xs text-slate-500 font-medium")
                                                ui.label(str(ev.get("descripcion") or "")).classes(
                                                    "text-sm text-slate-800"
                                                )
                                                ui.label(str(ev.get("evidencia_id") or "")).classes(
                                                    "text-xs font-mono text-slate-400"
                                                )

                        if antecedentes is not None:
                            with ui.column().classes("w-full gap-2"):
                                with ui.row().classes("items-center gap-1.5"):
                                    ui.icon("history_edu", size="18px").classes(
                                        "text-teal-700"
                                    )
                                    ui.label(
                                        f"Antecedentes ({len(antecedentes)})"
                                    ).classes("text-sm font-bold text-slate-800")
                                if not antecedentes:
                                    ui.label("Sin antecedentes registrados.").classes(
                                        "text-xs text-slate-500"
                                    )
                                else:
                                    with ui.element("div").classes(
                                        "w-full grid grid-cols-1 md:grid-cols-2 gap-2.5"
                                    ):
                                        for ant in antecedentes:
                                            with ui.element("div").classes(
                                                "rounded-xl bg-slate-50 border border-slate-200 p-3 flex flex-col gap-1"
                                            ):
                                                with ui.row().classes(
                                                    "items-center justify-between gap-2"
                                                ):
                                                    ui.label(
                                                        str(ant.get("categoria") or "general").capitalize()
                                                    ).classes(
                                                        "text-xs font-semibold bg-sky-50 text-sky-800 "
                                                        "border border-sky-200 px-2 py-0.5 rounded-full"
                                                    )
                                                    ui.label(
                                                        str(ant.get("antecedente_id") or "")
                                                    ).classes("text-xs font-mono text-slate-400")
                                                ui.label(
                                                    str(ant.get("descripcion") or "")
                                                ).classes("text-sm text-slate-800")

        def _renderizar_panel_pruebas() -> None:
            cont = refs.get("panel_pruebas")
            if cont is None:
                return
            cont.clear()
            pruebas: list[dict[str, Any]] = estado["pruebas"]
            solicitadas_count = sum(1 for p in pruebas if p.get("solicitada"))

            with cont:
                with ui.card().classes(
                    "w-full bg-white border border-slate-200 rounded-2xl p-5 shadow-sm"
                ):
                    with ui.row().classes(
                        "w-full items-center justify-between gap-2 flex-wrap mb-3"
                    ):
                        with ui.row().classes("items-center gap-2"):
                            ui.icon("science", size="22px").classes("text-teal-700")
                            with ui.column().classes("gap-0"):
                                ui.label("Pruebas diagnósticas").classes(
                                    "text-base font-bold text-slate-900"
                                )
                                ui.label(
                                    "Los resultados permanecen ocultos hasta que solicités cada prueba de forma individual."
                                ).classes("text-xs text-slate-500")
                        ui.label(
                            f"{solicitadas_count} / {len(pruebas)} solicitadas"
                        ).classes(
                            "text-xs font-semibold text-teal-800 bg-teal-50 border border-teal-200 px-2.5 py-0.5 rounded-full"
                        )

                    for k in list(estado["errores_accion"].keys()):
                        if k.startswith("prueba:"):
                            _renderizar_error_panel(k)

                    if not pruebas:
                        ui.label(
                            "Este caso no tiene pruebas diagnósticas disponibles."
                        ).classes("text-sm text-slate-500")
                        return

                    with ui.column().classes("w-full gap-2.5"):
                        for prueba in pruebas:
                            pid = str(prueba.get("prueba_id") or "")
                            solicitada = bool(prueba.get("solicitada"))
                            valor = prueba.get("valor")
                            horas = prueba.get("tiempo_horas")

                            with ui.element("div").classes(
                                "w-full rounded-xl border p-3.5 "
                                + (
                                    "bg-emerald-50/40 border-emerald-200"
                                    if solicitada
                                    else "bg-slate-50 border-slate-200"
                                )
                            ):
                                with ui.row().classes(
                                    "w-full items-center justify-between gap-3 flex-wrap"
                                ):
                                    with ui.column().classes("gap-1 flex-1 min-w-[200px]"):
                                        with ui.row().classes("items-center gap-2 flex-wrap"):
                                            ui.label(
                                                str(prueba.get("descripcion") or pid)
                                            ).classes("text-sm font-semibold text-slate-900")
                                            ui.label(pid).classes(
                                                "text-xs font-mono text-slate-400"
                                            )
                                        if solicitada:
                                            val_str = str(valor or "revelado")
                                            val_badge_cls = (
                                                "bg-amber-100 text-amber-900 border border-amber-300"
                                                if val_str in {"positivo", "presente"}
                                                else "bg-slate-200 text-slate-800 border border-slate-300"
                                            )
                                            with ui.row().classes(
                                                "items-center gap-2 flex-wrap pt-0.5"
                                            ):
                                                ui.label(
                                                    f"Resultado: {val_str.upper()}"
                                                ).classes(
                                                    f"text-xs font-bold px-2.5 py-0.5 rounded-full {val_badge_cls}"
                                                )
                                                if horas is not None:
                                                    ui.label(
                                                        f"{horas} h de evolución"
                                                    ).classes("text-xs text-slate-600")
                                        else:
                                            ui.label(
                                                "Pendiente · Resultado oculto"
                                            ).classes("text-xs text-slate-500 italic")

                                    if solicitada:
                                        ui.label("Solicitada").classes(
                                            "text-xs font-semibold text-emerald-800 bg-emerald-100 px-3 py-1 rounded-full"
                                        )
                                    else:
                                        btn_pedir = ui.button(
                                            "Solicitar prueba",
                                            icon="biotech",
                                        ).props(
                                            "unelevated dense no-caps color=amber-9"
                                        ).classes("font-semibold rounded-lg px-3")

                                        async def _click_prueba(
                                            _e: Any,
                                            prueba_actual: str = pid,
                                            b: ui.button = btn_pedir,
                                        ) -> None:
                                            await _ejecutar_accion(
                                                f"prueba:{prueba_actual}",
                                                b,
                                                lambda: api_client.solicitar_prueba(
                                                    consulta_id, prueba_actual
                                                ),
                                                incluir_pruebas_sync=True,
                                                on_exito=lambda data: _notificar(
                                                    f"Resultado recibido para prueba '{prueba_actual}'.",
                                                    tipo="positive",
                                                ),
                                                mensaje_error_prefijo=f"Error al solicitar '{prueba_actual}'",
                                            )

                                        btn_pedir.on_click(_click_prueba)

        def _renderizar_paneles_herramientas() -> None:
            cont = refs.get("panel_herramientas")
            if cont is None:
                return
            cont.clear()
            linea = estado["linea_temporal"]
            contrad = estado["contradicciones"]
            pistas = estado["pistas"]
            pista_meta = estado["pista_meta"]
            analisis = estado["analisis"]

            with cont:
                with ui.element("div").classes(
                    "w-full grid grid-cols-1 md:grid-cols-2 gap-5"
                ):
                    # --- Línea temporal ---
                    with ui.card().classes(
                        "w-full bg-white border border-slate-200 rounded-2xl p-5 shadow-sm flex flex-col gap-3"
                    ):
                        with ui.row().classes(
                            "w-full items-center justify-between gap-2 flex-wrap"
                        ):
                            with ui.row().classes("items-center gap-2"):
                                ui.icon("timeline", size="22px").classes("text-teal-700")
                                ui.label("Línea temporal").classes(
                                    "text-base font-bold text-slate-900"
                                )
                            btn_lt = ui.button(
                                "Consultar línea temporal", icon="schedule"
                            ).props("outline dense no-caps color=teal-8").classes(
                                "font-semibold rounded-lg px-3"
                            )

                            async def _click_lt(_e: Any, b: ui.button = btn_lt) -> None:
                                await _ejecutar_accion(
                                    "linea_temporal",
                                    b,
                                    lambda: api_client.obtener_linea_temporal(consulta_id),
                                    on_exito=lambda data: (
                                        estado.__setitem__(
                                            "linea_temporal",
                                            list(data.get("linea_temporal") or []),
                                        ),
                                        _guardar_cache(
                                            "linea_temporal",
                                            list(data.get("linea_temporal") or []),
                                        ),
                                        _notificar(
                                            f"Línea temporal actualizada ({data.get('total_eventos', 0)} eventos).",
                                            tipo="info",
                                        ),
                                    ),
                                    mensaje_error_prefijo="Error al consultar línea temporal",
                                )

                            btn_lt.on_click(_click_lt)

                        _renderizar_error_panel("linea_temporal")

                        if linea is None:
                            ui.label(
                                "Todavía no se ha consultado la línea temporal de los hallazgos descubiertos."
                            ).classes(
                                "text-xs text-slate-500 bg-slate-50 border border-dashed border-slate-200 rounded-xl p-3.5"
                            )
                        elif not linea:
                            ui.label(
                                "Aún no hay eventos en la línea temporal porque no se han descubierto evidencias clínicas."
                            ).classes(
                                "text-xs text-slate-600 bg-slate-50 border border-slate-200 rounded-xl p-3.5"
                            )
                        else:
                            with ui.column().classes("w-full gap-2"):
                                for ev in linea:
                                    with ui.row().classes(
                                        "w-full items-start gap-2.5 rounded-xl bg-slate-50 border border-slate-200 p-2.5 flex-nowrap"
                                    ):
                                        ui.label(
                                            f"{ev.get('horas_evolucion', 0)}h"
                                        ).classes(
                                            "text-xs font-bold font-mono text-teal-900 bg-teal-100 "
                                            "px-2 py-0.5 rounded shrink-0"
                                        )
                                        with ui.column().classes("gap-0.5"):
                                            ui.label(
                                                str(ev.get("descripcion") or ev.get("evidencia_id") or "")
                                            ).classes("text-xs font-medium text-slate-800")
                                            ui.label(
                                                f"{ev.get('tipo', '')} · {ev.get('valor', '')} · {ev.get('evidencia_id', '')}"
                                            ).classes("text-[11px] font-mono text-slate-400")

                    # --- Contradicciones ---
                    with ui.card().classes(
                        "w-full bg-white border border-slate-200 rounded-2xl p-5 shadow-sm flex flex-col gap-3"
                    ):
                        with ui.row().classes(
                            "w-full items-center justify-between gap-2 flex-wrap"
                        ):
                            with ui.row().classes("items-center gap-2"):
                                ui.icon("gpp_maybe", size="22px").classes("text-amber-700")
                                ui.label("Contradicciones").classes(
                                    "text-base font-bold text-slate-900"
                                )
                            btn_cont = ui.button(
                                "Detectar contradicciones", icon="rule"
                            ).props("outline dense no-caps color=amber-9").classes(
                                "font-semibold rounded-lg px-3"
                            )

                            async def _click_cont(_e: Any, b: ui.button = btn_cont) -> None:
                                await _ejecutar_accion(
                                    "contradicciones",
                                    b,
                                    lambda: api_client.revisar_contradicciones(consulta_id),
                                    on_exito=lambda data: (
                                        estado.__setitem__("contradicciones", data),
                                        _guardar_cache("contradicciones", data),
                                        _notificar(
                                            f"Verificación completada: {data.get('total', 0)} contradicciones detectadas.",
                                            tipo="warning" if data.get("total", 0) > 0 else "info",
                                        ),
                                    ),
                                    mensaje_error_prefijo="Error al detectar contradicciones",
                                )

                            btn_cont.on_click(_click_cont)

                        _renderizar_error_panel("contradicciones")

                        if contrad is None:
                            ui.label(
                                "Ejecutá la verificación lógica en Prolog para buscar inconsistencias entre declaraciones y evidencias descubiertas."
                            ).classes(
                                "text-xs text-slate-500 bg-slate-50 border border-dashed border-slate-200 rounded-xl p-3.5"
                            )
                        else:
                            entre_decl = list(contrad.get("entre_declaraciones") or [])
                            con_ev = list(contrad.get("con_evidencias") or [])
                            total_c = int(contrad.get("total", len(entre_decl) + len(con_ev)))
                            if total_c == 0:
                                ui.label(
                                    "Todavía no hay contradicciones detectadas con lo descubierto hasta ahora."
                                ).classes(
                                    "text-xs text-slate-600 bg-slate-50 border border-slate-200 rounded-xl p-3.5"
                                )
                            else:
                                with ui.column().classes("w-full gap-2"):
                                    for c in entre_decl:
                                        with ui.element("div").classes(
                                            "w-full rounded-xl bg-amber-50 border border-amber-200 p-3"
                                        ):
                                            ui.label(
                                                f"Declaración vs Declaración ({c.get('declaracion_1', '')} ↔ {c.get('declaracion_2', '')})"
                                            ).classes("text-xs font-bold text-amber-950")
                                            ui.label(str(c.get("explicacion") or "")).classes(
                                                "text-xs text-amber-900 mt-1"
                                            )
                                    for c in con_ev:
                                        with ui.element("div").classes(
                                            "w-full rounded-xl bg-rose-50 border border-rose-200 p-3"
                                        ):
                                            ui.label(
                                                f"Declaración vs Evidencia ({c.get('declaracion_id', '')} ↔ {c.get('evidencia_id', '')})"
                                            ).classes("text-xs font-bold text-rose-950")
                                            ui.label(str(c.get("explicacion") or "")).classes(
                                                "text-xs text-rose-900 mt-1"
                                            )

                    # --- Pistas ---
                    with ui.card().classes(
                        "w-full bg-white border border-slate-200 rounded-2xl p-5 shadow-sm flex flex-col gap-3"
                    ):
                        sin_pistas_restantes = (
                            isinstance(pista_meta, dict)
                            and pista_meta.get("pistas_restantes") == 0
                        )
                        with ui.row().classes(
                            "w-full items-center justify-between gap-2 flex-wrap"
                        ):
                            with ui.row().classes("items-center gap-2"):
                                ui.icon("tips_and_updates", size="22px").classes(
                                    "text-indigo-700"
                                )
                                ui.label("Pistas del caso").classes(
                                    "text-base font-bold text-slate-900"
                                )
                            btn_pista = ui.button(
                                "Pedir pista", icon="lightbulb"
                            ).props("unelevated dense no-caps color=indigo-8").classes(
                                "font-semibold rounded-lg px-3"
                            )
                            if sin_pistas_restantes:
                                btn_pista.disable()

                            async def _click_pista(_e: Any, b: ui.button = btn_pista) -> None:
                                def _aplicar_pista(data: dict[str, Any]) -> None:
                                    meta = {
                                        "mensaje": data.get("mensaje"),
                                        "pistas_usadas": data.get("pistas_usadas"),
                                        "pistas_totales": data.get("pistas_totales"),
                                        "pistas_restantes": data.get("pistas_restantes"),
                                    }
                                    estado["pista_meta"] = meta
                                    _guardar_cache("pista_meta", meta)
                                    pista_obj = data.get("pista")
                                    if isinstance(pista_obj, dict):
                                        ordenes = {p.get("orden") for p in estado["pistas"]}
                                        if pista_obj.get("orden") not in ordenes:
                                            estado["pistas"].append(pista_obj)
                                    _notificar(
                                        str(data.get("mensaje") or "Pista consultada."),
                                        tipo="info",
                                    )

                                await _ejecutar_accion(
                                    "pedir_pista",
                                    b,
                                    lambda: api_client.pedir_pista(consulta_id),
                                    on_exito=_aplicar_pista,
                                    mensaje_error_prefijo="Error al solicitar pista",
                                )

                            btn_pista.on_click(_click_pista)

                        _renderizar_error_panel("pedir_pista")

                        if isinstance(pista_meta, dict) and pista_meta.get("pistas_restantes") is not None:
                            ui.label(
                                f"{pista_meta.get('mensaje') or ''} · "
                                f"Usadas: {pista_meta.get('pistas_usadas', len(pistas))} / {pista_meta.get('pistas_totales', '?')} · "
                                f"Pistas restantes: {pista_meta.get('pistas_restantes')}"
                            ).classes(
                                "text-xs font-semibold text-indigo-900 bg-indigo-50 border border-indigo-200 px-3 py-1.5 rounded-lg"
                            )

                        if not pistas:
                            ui.label(
                                "Todavía no solicitaste pistas. Pulsá «Pedir pista» solo cuando necesités orientación adicional."
                            ).classes(
                                "text-xs text-slate-500 bg-slate-50 border border-dashed border-slate-200 rounded-xl p-3.5"
                            )
                        else:
                            with ui.column().classes("w-full gap-2"):
                                for p in pistas:
                                    with ui.element("div").classes(
                                        "w-full rounded-xl bg-indigo-50/50 border border-indigo-200 p-3"
                                    ):
                                        ui.label(f"Pista #{p.get('orden', '?')}").classes(
                                            "text-xs font-bold text-indigo-900"
                                        )
                                        ui.label(str(p.get("texto") or "")).classes(
                                            "text-xs text-slate-800 mt-1 leading-relaxed"
                                        )

                    # --- Análisis de criterios y probabilidades (sesión) ---
                    with ui.card().classes(
                        "w-full bg-white border border-slate-200 rounded-2xl p-5 shadow-sm flex flex-col gap-3"
                    ):
                        with ui.row().classes(
                            "w-full items-center justify-between gap-2 flex-wrap"
                        ):
                            with ui.row().classes("items-center gap-2"):
                                ui.icon("psychology", size="22px").classes(
                                    "text-teal-700"
                                )
                                ui.label("Análisis lógico (Prolog)").classes(
                                    "text-base font-bold text-slate-900"
                                )
                            btn_an = ui.button(
                                "Analizar criterios", icon="analytics"
                            ).props("outline dense no-caps color=teal-8").classes(
                                "font-semibold rounded-lg px-3"
                            )

                            async def _click_an(_e: Any, b: ui.button = btn_an) -> None:
                                await _ejecutar_accion(
                                    "analizar_sesion",
                                    b,
                                    lambda: api_client.analizar_sesion(consulta_id),
                                    on_exito=lambda data: (
                                        estado.__setitem__("analisis", data),
                                        _guardar_cache("analisis", data),
                                        _notificar(
                                            "Análisis lógico actualizado con la evidencia descubierta.",
                                            tipo="info",
                                        ),
                                    ),
                                    mensaje_error_prefijo="Error al analizar criterios",
                                )

                            btn_an.on_click(_click_an)

                        _renderizar_error_panel("analizar_sesion")

                        if not isinstance(analisis, dict):
                            texto_analisis = (
                                "Esta consulta ya fue completada; podés revisar el informe final guardado o consultar el análisis lógico de la sesión."
                                if normalizar_estado_sesion(estado["sesion"].get("estado")) == "completado"
                                else "Consultá los criterios y puntajes inferidos por Prolog según los hallazgos descubiertos en esta sesión. "
                                "Cuando estés listo, usá el botón «Diagnóstico final» para enviar tu decisión y generar el informe."
                            )
                            ui.label(texto_analisis).classes(
                                "text-xs text-slate-500 bg-slate-50 border border-dashed border-slate-200 rounded-xl p-3.5"
                            )
                        else:
                            ev_suf = bool(analisis.get("evidencia_suficiente"))
                            prog = analisis.get("progreso_investigacion") or {}
                            an = analisis.get("analisis") or {}
                            alarmas = list(an.get("sintomas_alarma") or [])
                            probs = list(an.get("probabilidades") or [])

                            ui.label(
                                "Evidencia suficiente para orientar hipótesis"
                                if ev_suf
                                else "Evidencia aún insuficiente — continuá investigando"
                            ).classes(
                                "text-xs font-semibold px-3 py-1.5 rounded-lg "
                                + (
                                    "bg-emerald-50 text-emerald-900 border border-emerald-200"
                                    if ev_suf
                                    else "bg-amber-50 text-amber-900 border border-amber-200"
                                )
                            )

                            if prog:
                                ui.label(
                                    f"Progreso: Evidencias {prog.get('evidencias_descubiertas', 0)}/{prog.get('evidencias_totales', 0)} · "
                                    f"Pruebas {prog.get('pruebas_solicitadas', 0)}/{prog.get('pruebas_totales', 0)} · "
                                    f"Antecedentes {prog.get('antecedentes_descubiertos', 0)}/{prog.get('antecedentes_totales', 0)} · "
                                    f"Declaraciones {prog.get('declaraciones_descubiertas', 0)}/{prog.get('declaraciones_totales', 0)}"
                                ).classes("text-xs text-slate-600")

                            if probs:
                                with ui.column().classes("w-full gap-1.5"):
                                    for p in probs:
                                        eid = str(p.get("enfermedad") or "")
                                        pts = int(p.get("puntaje") or 0)
                                        niv = str(p.get("nivel") or "sin_evidencia")
                                        niv_lbl, niv_cls = NIVEL_PROB_UI.get(
                                            niv, (niv.capitalize(), "bg-slate-100 text-slate-700")
                                        )
                                        with ui.row().classes(
                                            "w-full items-center justify-between gap-2 rounded-lg bg-slate-50 border border-slate-200 px-2.5 py-1.5"
                                        ):
                                            ui.label(_nombre_enfermedad(eid)).classes(
                                                "text-xs font-semibold text-slate-800"
                                            )
                                            ui.label(f"{pts} pts · {niv_lbl}").classes(
                                                f"text-[11px] font-semibold px-2 py-0.5 rounded-full {niv_cls}"
                                            )

                            if alarmas:
                                with ui.column().classes(
                                    "w-full gap-1 rounded-xl bg-rose-50 border border-rose-200 p-2.5"
                                ):
                                    ui.label("Síntomas de alarma detectados").classes(
                                        "text-xs font-bold text-rose-900"
                                    )
                                    for al in alarmas:
                                        ui.label(
                                            f"• {al.get('evidencia_id', '')}: {al.get('motivo', '')}"
                                        ).classes("text-xs text-rose-800")

        def _renderizar_paneles_investigacion() -> None:
            _renderizar_panel_interrogatorio()
            _renderizar_panel_examen_y_antecedentes()
            _renderizar_panel_pruebas()
            _renderizar_paneles_herramientas()

        def _renderizar_bitacora() -> None:
            cont = refs.get("bitacora")
            if cont is None:
                return
            cont.clear()
            entradas: list[dict[str, Any]] = estado["bitacora"]

            with cont:
                with ui.card().classes(
                    "w-full bg-white border border-slate-200 rounded-2xl p-5 shadow-sm lg:sticky lg:top-20"
                ):
                    with ui.row().classes(
                        "w-full items-center justify-between gap-2 pb-3 mb-3 border-b border-slate-100"
                    ):
                        with ui.row().classes("items-center gap-2"):
                            ui.icon("receipt_long", size="22px").classes("text-teal-700")
                            with ui.column().classes("gap-0"):
                                ui.label("Bitácora de investigación").classes(
                                    "text-base font-bold text-slate-900"
                                )
                                ui.label("Registro cronológico desde el backend").classes(
                                    "text-xs text-slate-500"
                                )
                        ui.label(
                            f"{len(entradas)} {'paso' if len(entradas) == 1 else 'pasos'}"
                        ).classes(
                            "text-xs font-bold text-teal-800 bg-teal-50 border border-teal-200 px-2.5 py-0.5 rounded-full"
                        )

                    if not entradas:
                        ui.label(
                            "Todavía no hay entradas registradas en la bitácora."
                        ).classes("text-sm text-slate-500")
                        return

                    with ui.column().classes(
                        "w-full gap-2.5 max-h-[68vh] overflow-y-auto pr-1"
                    ):
                        for entrada in entradas:
                            paso_num = entrada.get("paso", "?")
                            accion = str(entrada.get("accion") or "accion")
                            etiqueta, icono = ETIQUETAS_ACCION_BITACORA.get(
                                accion, (accion.replace("_", " ").capitalize(), "bolt")
                            )
                            detalle = str(entrada.get("detalle") or "")
                            hora = _formatear_hora(entrada.get("timestamp"))
                            resumen_items = _formatear_resumen_bitacora(
                                entrada.get("resumen")
                            )

                            with ui.element("div").classes(
                                "w-full rounded-xl bg-slate-50 border border-slate-200 p-3 flex flex-col gap-1.5"
                            ):
                                with ui.row().classes(
                                    "w-full items-center justify-between gap-2 flex-wrap"
                                ):
                                    with ui.row().classes("items-center gap-1.5"):
                                        ui.label(f"#{paso_num}").classes(
                                            "text-xs font-bold font-mono text-white bg-teal-700 px-1.5 py-0.5 rounded"
                                        )
                                        ui.icon(icono, size="16px").classes(
                                            "text-teal-700"
                                        )
                                        ui.label(etiqueta).classes(
                                            "text-xs font-bold text-slate-900"
                                        )
                                    if hora:
                                        ui.label(hora).classes(
                                            "text-[11px] font-mono text-slate-400"
                                        )

                                ui.label(detalle).classes(
                                    "text-xs text-slate-700 leading-relaxed"
                                )
                                ui.label(accion).classes(
                                    "text-[11px] font-mono text-slate-400"
                                )

                                if resumen_items:
                                    with ui.row().classes(
                                        "items-center gap-1.5 flex-wrap pt-1"
                                    ):
                                        for pill in resumen_items:
                                            ui.label(pill).classes(
                                                "text-[11px] bg-white text-slate-700 "
                                                "border border-slate-200 px-2 py-0.5 rounded-md"
                                            )

        def _renderizar_pantalla_completa() -> None:
            main_container.clear()
            refs.clear()
            _renderizar_header_estado()

            if estado["cargando_inicial"]:
                with main_container:
                    with ui.card().classes(
                        "w-full bg-white border border-slate-200 rounded-2xl p-10 shadow-none"
                    ):
                        with ui.column().classes("w-full items-center gap-3"):
                            ui.spinner(size="lg", color="teal-8")
                            ui.label(
                                f"Cargando consulta {consulta_id} desde el servidor..."
                            ).classes("text-sm font-medium text-slate-600")
                return

            if estado["no_encontrada"]:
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
                                f"La consulta «{consulta_id}» ya no existe en el servidor o fue reiniciada. "
                                "Volvé al listado de casos para iniciar una nueva investigación."
                            ).classes("text-sm text-slate-600")
                            ui.button(
                                "Volver al listado de casos",
                                icon="home",
                                on_click=_volver_al_inicio,
                            ).props("unelevated no-caps color=teal-8").classes(
                                "font-bold rounded-xl px-5 mt-2"
                            )
                return

            if estado["error_inicial"]:
                with main_container:
                    with ui.card().classes(
                        "w-full max-w-xl mx-auto bg-rose-50 border border-rose-200 rounded-2xl p-8 shadow-none mt-6"
                    ):
                        with ui.column().classes("w-full items-start gap-3"):
                            with ui.row().classes("items-center gap-2"):
                                ui.icon("cloud_off", size="28px").classes("text-rose-700")
                                ui.label("No se pudo cargar la consulta").classes(
                                    "text-lg font-bold text-rose-950"
                                )
                            ui.label(str(estado["error_inicial"])).classes(
                                "text-sm text-rose-900"
                            )
                            with ui.row().classes("items-center gap-2 flex-wrap pt-1"):
                                async def _reintentar_inicial() -> None:
                                    await recargar_solo_lectura(es_inicial=True)

                                ui.button(
                                    "Reintentar lectura",
                                    icon="refresh",
                                    on_click=_reintentar_inicial,
                                ).props("unelevated no-caps color=red-8").classes(
                                    "font-semibold rounded-lg"
                                )
                                ui.button(
                                    "Volver al listado de casos",
                                    icon="arrow_back",
                                    on_click=_volver_al_inicio,
                                ).props("outline no-caps color=blue-grey-8").classes(
                                    "font-semibold rounded-lg"
                                )
                return

            # Workspace completo de consulta
            with main_container:
                refs["error_lectura"] = ui.column().classes("w-full")
                refs["aviso_pendiente"] = ui.column().classes("w-full")
                refs["ficha_caso"] = ui.column().classes("w-full")
                refs["paciente_candidatas"] = ui.column().classes("w-full")

                with ui.element("div").classes(
                    "w-full grid grid-cols-1 lg:grid-cols-12 gap-6 items-start"
                ):
                    with ui.column().classes("lg:col-span-8 w-full gap-5"):
                        refs["panel_interrogatorio"] = ui.column().classes("w-full")
                        refs["panel_examen"] = ui.column().classes("w-full")
                        refs["panel_pruebas"] = ui.column().classes("w-full")
                        refs["panel_herramientas"] = ui.column().classes("w-full")

                    with ui.column().classes("lg:col-span-4 w-full"):
                        refs["bitacora"] = ui.column().classes("w-full")

                with ui.row().classes(
                    "w-full items-center justify-between gap-2 flex-wrap pt-4 mt-2 "
                    "border-t border-slate-200 text-xs text-slate-500"
                ):
                    ui.label(
                        "Logic Detective: Diagnóstico y Farmacia · Inferencia simbólica con SWI-Prolog"
                    )
                    ui.label("HU-11 · Módulo de Consulta e investigación progresiva")

            _renderizar_error_lectura()
            _renderizar_aviso_pendiente()
            _renderizar_ficha_caso()
            _renderizar_paciente_y_candidatas()
            _renderizar_paneles_investigacion()
            _renderizar_bitacora()

        async def recargar_solo_lectura(*, es_inicial: bool = False) -> None:
            btn_refrescar.disable()
            try:
                resultado = await cargar_estado_inicial_consulta(
                    api_client, consulta_id, nicegui_app.storage.user
                )
            except ApiNoEncontradoError:
                estado["cargando_inicial"] = False
                estado["no_encontrada"] = True
                estado["error_inicial"] = None
                _limpiar_referencia_por_consulta_id(nicegui_app.storage.user, consulta_id)
                _renderizar_pantalla_completa()
                btn_refrescar.enable()
                return
            except ApiError as exc:
                estado["cargando_inicial"] = False
                if es_inicial or not estado["sesion"]:
                    estado["error_inicial"] = str(exc)
                    _renderizar_pantalla_completa()
                else:
                    # Conservar todo lo mostrado y permitir reintentar lectura
                    estado["error_lectura_actual"] = str(exc)
                    _renderizar_error_lectura()
                    _notificar(
                        f"Error de conexión al actualizar la lectura: {exc}",
                        tipo="negative",
                    )
                btn_refrescar.enable()
                return

            estado["cargando_inicial"] = False
            estado["no_encontrada"] = resultado.no_encontrada
            estado["error_inicial"] = None
            estado["error_lectura_actual"] = None

            if not resultado.no_encontrada:
                estado["sesion"] = resultado.sesion
                estado["caso"] = resultado.caso
                estado["paciente"] = resultado.paciente
                estado["candidatas"] = resultado.enfermedades_candidatas
                estado["pruebas"] = resultado.pruebas
                estado["bitacora"] = resultado.bitacora
                estado["pistas"] = resultado.pistas_reveladas
                _aplicar_cache_en_estado(resultado.cache_recuperado)

            if es_inicial or not refs or resultado.no_encontrada:
                _renderizar_pantalla_completa()
            else:
                _renderizar_header_estado()
                _renderizar_error_lectura()
                _renderizar_ficha_caso()
                _renderizar_paciente_y_candidatas()
                _renderizar_paneles_investigacion()
                _renderizar_bitacora()

            btn_refrescar.enable()

        await recargar_solo_lectura(es_inicial=True)
