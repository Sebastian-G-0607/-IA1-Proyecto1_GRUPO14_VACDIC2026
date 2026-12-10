from __future__ import annotations

from typing import Any, Literal

from fastapi import APIRouter, HTTPException, Query, status

from app.bitacora import SesionNoEncontradaError, gestor_bitacora
from app.prolog_engine import motor_prolog
from app.schemas import (
    EmitirDiagnosticoRequest,
    IniciarConsultaRequest,
    SolicitarPruebaRequest,
)

router = APIRouter(
    prefix="/api/consulta",
    tags=["Módulo de Consulta e Investigación (HU-08)"],
)


def _obtener_sesion_o_404(consulta_id: str) -> dict[str, Any]:
    try:
        return gestor_bitacora.obtener_sesion(consulta_id)
    except SesionNoEncontradaError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc


def _registrar_descubrimientos_sesion(
    consulta_id: str, tipo: str, item_ids: list[str]
) -> None:
    if not item_ids:
        return
    motor_prolog.registrar_descubrimientos(consulta_id, tipo, item_ids)
    gestor_bitacora.marcar_descubiertos(consulta_id, tipo, item_ids)


def _resumen_progreso_investigacion(
    consulta_id: str, caso_id: str
) -> dict[str, Any]:
    sesion = gestor_bitacora.obtener_sesion(consulta_id)
    todas_evidencias = motor_prolog.listar_evidencias(caso_id)
    todas_pruebas = [e for e in todas_evidencias if e["tipo"] == "prueba"]
    todos_antecedentes = motor_prolog.listar_antecedentes(caso_id)
    todas_declaraciones = motor_prolog.listar_declaraciones(caso_id)
    return {
        "evidencias_descubiertas": len(sesion["evidencias_descubiertas"]),
        "evidencias_totales": len(todas_evidencias),
        "pruebas_solicitadas": len(sesion["pruebas_solicitadas"]),
        "pruebas_totales": len(todas_pruebas),
        "antecedentes_descubiertos": len(sesion["antecedentes_descubiertos"]),
        "antecedentes_totales": len(todos_antecedentes),
        "declaraciones_descubiertas": len(sesion["declaraciones_descubiertas"]),
        "declaraciones_totales": len(todas_declaraciones),
    }


@router.get("/casos")
def listar_casos_disponibles() -> dict[str, Any]:
    casos = motor_prolog.listar_casos()
    casos_con_estado = [
        {
            **caso,
            "estado": gestor_bitacora.estado_caso(caso["caso_id"]),
        }
        for caso in casos
    ]
    return {"total": len(casos_con_estado), "casos": casos_con_estado}


@router.get("/sesiones")
def listar_sesiones_consulta() -> dict[str, Any]:
    sesiones = gestor_bitacora.listar_sesiones()
    return {"total": len(sesiones), "sesiones": sesiones}


@router.post("/iniciar", status_code=status.HTTP_201_CREATED)
def iniciar_consulta(payload: IniciarConsultaRequest) -> dict[str, Any]:
    try:
        caso_id = motor_prolog.validar_atomo(payload.caso_id, "caso_id")
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc)) from exc

    caso = motor_prolog.obtener_caso(caso_id)
    if caso is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"El caso clínico '{caso_id}' no existe en la base de conocimiento.",
        )

    sesion = gestor_bitacora.iniciar_sesion(caso_id, investigador=payload.investigador)
    paciente = motor_prolog.obtener_paciente(caso_id)
    candidatas = motor_prolog.listar_enfermedades_candidatas(caso_id)

    return {
        "consulta_id": sesion["consulta_id"],
        "estado": sesion["estado"],
        "investigador": sesion["investigador"],
        "iniciada_en": sesion["iniciada_en"],
        "caso": caso,
        "paciente": paciente,
        "enfermedades_candidatas": candidatas,
    }


@router.get("/{consulta_id}")
def obtener_estado_consulta(consulta_id: str) -> dict[str, Any]:
    sesion = _obtener_sesion_o_404(consulta_id)
    caso_id = sesion["caso_id"]
    return {
        "sesion": sesion,
        "caso": motor_prolog.obtener_caso(caso_id),
        "paciente": motor_prolog.obtener_paciente(caso_id),
        "enfermedades_candidatas": motor_prolog.listar_enfermedades_candidatas(caso_id),
    }


@router.get("/{consulta_id}/interrogar")
def interrogar(
    consulta_id: str,
    emisor: Literal["paciente", "familiar"] | None = Query(
        default=None,
        description="Filtrar declaraciones por 'paciente' o 'familiar'. Si se omite, devuelve ambas.",
    ),
) -> dict[str, Any]:
    sesion = _obtener_sesion_o_404(consulta_id)
    caso_id = sesion["caso_id"]
    declaraciones = motor_prolog.listar_declaraciones(caso_id, emisor=emisor)
    ids_decl = [d["declaracion_id"] for d in declaraciones]
    _registrar_descubrimientos_sesion(consulta_id, "declaracion", ids_decl)

    accion = f"interrogar_{emisor}" if emisor else "interrogar_paciente_y_familiares"
    gestor_bitacora.registrar_accion(
        consulta_id,
        accion=accion,
        detalle=f"Interrogatorio realizado (filtro emisor={emisor or 'todos'}).",
        resumen={"cantidad_declaraciones": len(declaraciones)},
    )
    return {
        "consulta_id": consulta_id,
        "caso_id": caso_id,
        "emisor": emisor or "todos",
        "total": len(declaraciones),
        "declaraciones": declaraciones,
    }


@router.get("/{consulta_id}/antecedentes")
def revisar_antecedentes(consulta_id: str) -> dict[str, Any]:
    sesion = _obtener_sesion_o_404(consulta_id)
    caso_id = sesion["caso_id"]
    antecedentes = motor_prolog.listar_antecedentes(caso_id)
    ids_ant = [a["antecedente_id"] for a in antecedentes]
    _registrar_descubrimientos_sesion(consulta_id, "antecedente", ids_ant)

    gestor_bitacora.registrar_accion(
        consulta_id,
        accion="revisar_antecedentes",
        detalle="Revisión de antecedentes clínicos y factores de riesgo.",
        resumen={"cantidad_antecedentes": len(antecedentes)},
    )
    return {
        "consulta_id": consulta_id,
        "caso_id": caso_id,
        "total": len(antecedentes),
        "antecedentes": antecedentes,
    }


@router.get("/{consulta_id}/sintomas")
def examinar_sintomas(consulta_id: str) -> dict[str, Any]:
    sesion = _obtener_sesion_o_404(consulta_id)
    caso_id = sesion["caso_id"]
    sintomas = motor_prolog.listar_evidencias(caso_id, tipo="sintoma")
    ids_sint = [s["evidencia_id"] for s in sintomas]
    _registrar_descubrimientos_sesion(consulta_id, "evidencia", ids_sint)

    gestor_bitacora.registrar_accion(
        consulta_id,
        accion="examinar_sintomas",
        detalle="Evaluación de síntomas reportados en el caso.",
        resumen={"cantidad_sintomas": len(sintomas)},
    )
    return {
        "consulta_id": consulta_id,
        "caso_id": caso_id,
        "total": len(sintomas),
        "sintomas": sintomas,
    }


@router.get("/{consulta_id}/signos")
def revisar_signos(consulta_id: str) -> dict[str, Any]:
    sesion = _obtener_sesion_o_404(consulta_id)
    caso_id = sesion["caso_id"]
    signos = motor_prolog.listar_evidencias(caso_id, tipo="signo")
    ids_sig = [s["evidencia_id"] for s in signos]
    _registrar_descubrimientos_sesion(consulta_id, "evidencia", ids_sig)

    gestor_bitacora.registrar_accion(
        consulta_id,
        accion="revisar_signos",
        detalle="Examen físico y revisión de signos clínicos.",
        resumen={"cantidad_signos": len(signos)},
    )
    return {
        "consulta_id": consulta_id,
        "caso_id": caso_id,
        "total": len(signos),
        "signos": signos,
    }


@router.get("/{consulta_id}/pruebas")
def listar_pruebas_caso(
    consulta_id: str,
    incluir_resultados: bool = Query(
        default=False,
        description="Si es true, revela todas las pruebas y registra la consulta en bitácora.",
    ),
) -> dict[str, Any]:
    sesion = _obtener_sesion_o_404(consulta_id)
    caso_id = sesion["caso_id"]
    todas_pruebas = motor_prolog.listar_evidencias(caso_id, tipo="prueba")

    if incluir_resultados:
        ids = [p["evidencia_id"] for p in todas_pruebas]
        solicitadas = gestor_bitacora.marcar_pruebas_solicitadas(consulta_id, ids)
        _registrar_descubrimientos_sesion(consulta_id, "evidencia", ids)
        gestor_bitacora.registrar_accion(
            consulta_id,
            accion="consultar_todas_pruebas",
            detalle="Consulta directa de todas las pruebas diagnósticas del caso.",
            resumen={"pruebas": ids},
        )
    else:
        solicitadas = gestor_bitacora.obtener_pruebas_solicitadas(consulta_id)

    pruebas_vista = []
    for p in todas_pruebas:
        pid = p["evidencia_id"]
        ya_pedida = pid in solicitadas
        pruebas_vista.append(
            {
                "prueba_id": pid,
                "descripcion": p["descripcion"],
                "solicitada": ya_pedida,
                "valor": p["valor"] if ya_pedida else None,
                "tiempo_horas": p["tiempo_horas"] if ya_pedida else None,
            }
        )

    return {
        "consulta_id": consulta_id,
        "caso_id": caso_id,
        "total": len(pruebas_vista),
        "pruebas": pruebas_vista,
    }


@router.post("/{consulta_id}/pruebas")
def solicitar_pruebas(
    consulta_id: str, payload: SolicitarPruebaRequest | None = None
) -> dict[str, Any]:
    sesion = _obtener_sesion_o_404(consulta_id)
    caso_id = sesion["caso_id"]
    todas_pruebas = motor_prolog.listar_evidencias(caso_id, tipo="prueba")

    prueba_id = payload.prueba_id if payload else None
    if prueba_id:
        try:
            pid = motor_prolog.validar_atomo(prueba_id, "prueba_id")
        except ValueError as exc:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc)
            ) from exc

        encontradas = [p for p in todas_pruebas if p["evidencia_id"] == pid]
        if not encontradas:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"La prueba '{pid}' no existe en el caso '{caso_id}'.",
            )
        reveladas = encontradas
    else:
        reveladas = todas_pruebas

    ids_revelados = [p["evidencia_id"] for p in reveladas]
    gestor_bitacora.marcar_pruebas_solicitadas(consulta_id, ids_revelados)
    _registrar_descubrimientos_sesion(consulta_id, "evidencia", ids_revelados)
    gestor_bitacora.registrar_accion(
        consulta_id,
        accion="solicitar_pruebas",
        detalle=f"Solicitud de pruebas diagnósticas: {', '.join(ids_revelados) or 'ninguna'}.",
        resumen={"pruebas_solicitadas": ids_revelados},
    )

    return {
        "consulta_id": consulta_id,
        "caso_id": caso_id,
        "resultados": reveladas,
    }


@router.get("/{consulta_id}/linea-temporal")
def ver_linea_temporal(consulta_id: str) -> dict[str, Any]:
    sesion = _obtener_sesion_o_404(consulta_id)
    caso_id = sesion["caso_id"]
    linea = motor_prolog.obtener_linea_temporal_sesion(consulta_id, caso_id)

    gestor_bitacora.registrar_accion(
        consulta_id,
        accion="ver_linea_temporal",
        detalle="Consulta de la línea temporal de evidencias descubiertas en la sesión.",
        resumen={"eventos": len(linea)},
    )
    return {
        "consulta_id": consulta_id,
        "caso_id": caso_id,
        "total_eventos": len(linea),
        "linea_temporal": linea,
    }


@router.get("/{consulta_id}/analisis")
def analizar_criterios_y_probabilidades(consulta_id: str) -> dict[str, Any]:
    sesion = _obtener_sesion_o_404(consulta_id)
    caso_id = sesion["caso_id"]
    analisis = motor_prolog.evaluacion_completa_criterios_sesion(consulta_id, caso_id)
    diagnostico_sesion = motor_prolog.diagnostico_final_sesion(consulta_id, caso_id)
    progreso = _resumen_progreso_investigacion(consulta_id, caso_id)

    gestor_bitacora.registrar_accion(
        consulta_id,
        accion="analizar_inferencia",
        detalle="Ejecución de análisis lógico progresivo en Prolog según hallazgos descubiertos.",
        resumen={
            "evidencia_suficiente": diagnostico_sesion is not None,
            "no_descartables": analisis["diagnosticos_no_descartables"],
            "alarmas": len(analisis["sintomas_alarma"]),
        },
    )
    return {
        "consulta_id": consulta_id,
        "caso_id": caso_id,
        "evidencia_suficiente": diagnostico_sesion is not None,
        "diagnostico_mas_probable_actual": diagnostico_sesion,
        "progreso_investigacion": progreso,
        "analisis": analisis,
    }


@router.get("/{consulta_id}/contradicciones")
def revisar_contradicciones(consulta_id: str) -> dict[str, Any]:
    sesion = _obtener_sesion_o_404(consulta_id)
    caso_id = sesion["caso_id"]
    contradicciones = motor_prolog.todas_contradicciones_sesion(consulta_id, caso_id)

    gestor_bitacora.registrar_accion(
        consulta_id,
        accion="detectar_contradicciones",
        detalle="Verificación lógica en Prolog de inconsistencias entre elementos descubiertos.",
        resumen={"total_contradicciones": contradicciones["total"]},
    )
    return {
        "consulta_id": consulta_id,
        "caso_id": caso_id,
        **contradicciones,
    }


def _entregar_pista(consulta_id: str) -> dict[str, Any]:
    sesion = _obtener_sesion_o_404(consulta_id)
    caso_id = sesion["caso_id"]
    todas_pistas = motor_prolog.listar_pistas(caso_id)
    resultado_pista = gestor_bitacora.registrar_pista_revelada(
        consulta_id, todas_pistas
    )

    gestor_bitacora.registrar_accion(
        consulta_id,
        accion="pedir_pista",
        detalle=resultado_pista["mensaje"],
        resumen={
            "pistas_usadas": resultado_pista["pistas_usadas"],
            "pistas_restantes": resultado_pista["pistas_restantes"],
        },
    )
    return {
        "consulta_id": consulta_id,
        "caso_id": caso_id,
        **resultado_pista,
    }


@router.post("/{consulta_id}/pista")
def pedir_pista_post(consulta_id: str) -> dict[str, Any]:
    return _entregar_pista(consulta_id)


@router.get("/{consulta_id}/pista")
def pedir_pista_get(consulta_id: str) -> dict[str, Any]:
    return _entregar_pista(consulta_id)


@router.post("/{consulta_id}/diagnosticar")
def emitir_diagnostico(
    consulta_id: str, payload: EmitirDiagnosticoRequest
) -> dict[str, Any]:
    sesion = _obtener_sesion_o_404(consulta_id)
    caso_id = sesion["caso_id"]

    try:
        diag_emitido = motor_prolog.validar_atomo(payload.diagnostico, "diagnostico")
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc)
        ) from exc

    candidatas = motor_prolog.listar_enfermedades_candidatas(caso_id)
    ids_candidatas = {c["enfermedad_id"] for c in candidatas}
    if ids_candidatas and diag_emitido not in ids_candidatas:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=(
                f"El diagnóstico '{diag_emitido}' no pertenece a las enfermedades "
                f"candidatas del caso '{caso_id}': {sorted(ids_candidatas)}"
            ),
        )

    gestor_bitacora.registrar_accion(
        consulta_id,
        accion="emitir_diagnostico",
        detalle=f"Médico investigador emite diagnóstico final: '{diag_emitido}'.",
        resumen={
            "diagnostico_emitido": diag_emitido,
            "observaciones": payload.observaciones,
        },
    )
    sesion = gestor_bitacora.obtener_sesion(consulta_id)

    diag_sesion = motor_prolog.diagnostico_final_sesion(consulta_id, caso_id)
    evaluacion_sesion = motor_prolog.evaluacion_completa_criterios_sesion(
        consulta_id, caso_id
    )
    contradicciones_sesion = motor_prolog.todas_contradicciones_sesion(
        consulta_id, caso_id
    )
    reglas_diag_sesion = motor_prolog.reglas_activadas_diagnostico_sesion(
        consulta_id, caso_id
    )

    diag_prolog = motor_prolog.diagnostico_final(caso_id)
    evaluacion = motor_prolog.evaluacion_completa_criterios(caso_id)
    tratamiento_emitido = motor_prolog.recomendacion_tratamiento_sesion(
        consulta_id, caso_id, diag_emitido
    )
    tratamiento_prolog = (
        motor_prolog.recomendacion_tratamiento(caso_id, diag_prolog["enfermedad"])
        if diag_prolog
        else tratamiento_emitido
    )
    contradicciones = motor_prolog.todas_contradicciones(caso_id)
    reglas_diag = motor_prolog.reglas_activadas_diagnostico(caso_id)
    reglas_trat = motor_prolog.explicacion_tratamiento(caso_id)

    evidencia_suficiente = diag_sesion is not None
    respaldado_por_sesion = bool(
        diag_sesion and diag_sesion["enfermedad"] == diag_emitido
    )
    acierto = bool(diag_prolog and diag_prolog["enfermedad"] == diag_emitido)
    advertencia = (
        None
        if evidencia_suficiente
        else "Diagnóstico emitido sin haber descubierto evidencia clínica suficiente en la sesión."
    )

    informe_base = {
        "consulta_id": consulta_id,
        "investigador": sesion["investigador"],
        "estado": "completado",
        "iniciada_en": sesion["iniciada_en"],
        "finalizada_en": None,
        "caso": motor_prolog.obtener_caso(caso_id),
        "paciente": motor_prolog.obtener_paciente(caso_id),
        "enfermedades_candidatas": candidatas,
        "evaluacion_investigador": {
            "diagnostico_emitido": diag_emitido,
            "observaciones": payload.observaciones,
            "acierto_diagnostico": acierto,
            "evidencia_suficiente": evidencia_suficiente,
            "respaldado_por_evidencia_descubierta": respaldado_por_sesion,
            "advertencia": advertencia,
        },
        "conclusion_sesion": {
            "evidencia_suficiente": evidencia_suficiente,
            "diagnostico_mas_probable": diag_sesion,
            "ranking_probabilidades": evaluacion_sesion["probabilidades"],
            "diagnosticos_descartados": evaluacion_sesion["diagnosticos_descartados"],
            "sintomas_alarma": evaluacion_sesion["sintomas_alarma"],
        },
        "conclusion_prolog": {
            "diagnostico_mas_probable": diag_prolog,
            "ranking_probabilidades": evaluacion["probabilidades"],
            "diagnosticos_descartados": evaluacion["diagnosticos_descartados"],
            "sintomas_alarma": evaluacion["sintomas_alarma"],
            "enfermedades_asociadas": evaluacion["enfermedades_asociadas"],
        },
        "tratamiento_recomendado": tratamiento_emitido,
        "tratamiento_segun_prolog": tratamiento_prolog,
        "contradicciones_descubiertas": contradicciones_sesion,
        "contradicciones": contradicciones,
        "justificacion_logica": {
            "reglas_diagnostico_sesion": reglas_diag_sesion,
            "reglas_diagnostico": reglas_diag,
            "reglas_tratamiento": reglas_trat,
        },
        "resumen_investigacion": {
            "acciones_realizadas": list(sesion["acciones_consultadas"]),
            "pruebas_solicitadas": list(sesion["pruebas_solicitadas"]),
            "evidencias_descubiertas": list(sesion["evidencias_descubiertas"]),
            "antecedentes_descubiertos": list(sesion["antecedentes_descubiertos"]),
            "declaraciones_descubiertas": list(sesion["declaraciones_descubiertas"]),
            "pistas_utilizadas": len(sesion["pistas_reveladas"]),
            "total_acciones_bitacora": 0,
        },
        "bitacora": [],
    }

    informe_completo = gestor_bitacora.completar_consulta(
        consulta_id=consulta_id,
        diagnostico_emitido=diag_emitido,
        observaciones=payload.observaciones,
        informe_final=informe_base,
    )
    return informe_completo


@router.get("/{consulta_id}/bitacora")
def obtener_bitacora_consulta(consulta_id: str) -> dict[str, Any]:
    sesion = _obtener_sesion_o_404(consulta_id)
    bitacora = gestor_bitacora.obtener_bitacora(consulta_id)
    return {
        "consulta_id": consulta_id,
        "caso_id": sesion["caso_id"],
        "estado": sesion["estado"],
        "total_pasos": len(bitacora),
        "bitacora": bitacora,
    }


@router.get("/{consulta_id}/informe")
def obtener_informe_caso(consulta_id: str) -> dict[str, Any]:
    _obtener_sesion_o_404(consulta_id)
    informe = gestor_bitacora.obtener_informe_final(consulta_id)
    if informe is None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="El informe final aún no está disponible; primero debe emitirse un diagnóstico.",
        )
    return informe


@router.post("/{consulta_id}/reiniciar")
def reiniciar_consulta(consulta_id: str) -> dict[str, Any]:
    sesion = _obtener_sesion_o_404(consulta_id)
    caso_id = sesion["caso_id"]
    motor_prolog.limpiar_sesion(consulta_id)
    sesion_reiniciada = gestor_bitacora.reiniciar_sesion(consulta_id)
    return {
        "mensaje": f"Consulta '{consulta_id}' reiniciada correctamente.",
        "sesion": sesion_reiniciada,
        "caso": motor_prolog.obtener_caso(caso_id),
        "paciente": motor_prolog.obtener_paciente(caso_id),
        "enfermedades_candidatas": motor_prolog.listar_enfermedades_candidatas(caso_id),
    }
