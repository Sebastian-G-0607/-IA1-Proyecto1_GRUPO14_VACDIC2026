from __future__ import annotations

from typing import Any

from fastapi import APIRouter, HTTPException, Query, status

from app.prolog_engine import motor_prolog
from app.schemas import (
    AntecedentePayload,
    CasoCreatePayload,
    CasoUpdatePayload,
    CriteriosCasoPayload,
    DeclaracionPayload,
    EnfermedadCandidataPayload,
    EvidenciaPayload,
    EvidenciaUpdatePayload,
    InteraccionPayload,
    MedicamentoCreatePayload,
    MedicamentoUpdatePayload,
    PacientePayload,
    PistaPayload,
)

router = APIRouter(
    prefix="/api/admin",
    tags=["Módulo Administrativo (HU-09)"],
)


def _validar_atomo_o_422(valor: str, campo: str) -> str:
    try:
        return motor_prolog.validar_atomo(valor, campo)
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc)
        ) from exc


def _verificar_caso_existe(caso_id: str) -> str:
    cid = _validar_atomo_o_422(caso_id, "caso_id")
    if motor_prolog.obtener_caso(cid) is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"El caso clínico '{cid}' no existe en Prolog.",
        )
    return cid


def _aplicar_criterios(caso_id: str, criterios: CriteriosCasoPayload) -> dict[str, int]:
    for c in criterios.criterios_sintoma:
        motor_prolog.agregar_criterio_sintoma(
            caso_id, c.enfermedad, c.evidencia_id, c.peso
        )
    for c in criterios.criterios_antecedente:
        motor_prolog.agregar_criterio_antecedente(
            caso_id, c.enfermedad, c.antecedente_id, c.peso
        )
    for c in criterios.criterios_evolucion:
        motor_prolog.agregar_criterio_evolucion(
            caso_id, c.enfermedad, c.min_horas, c.max_horas
        )
    for c in criterios.criterios_minimo:
        motor_prolog.agregar_criterio_minimo(caso_id, c.enfermedad, c.evidencias)
    for c in criterios.criterios_exclusion:
        motor_prolog.agregar_criterio_exclusion(
            caso_id, c.enfermedad, c.evidencia_id, c.valor_disparador, c.motivo
        )
    for a in criterios.sintomas_alarma:
        motor_prolog.agregar_sintoma_alarma(caso_id, a.evidencia_id, a.motivo)
    for conf in criterios.conflictos_declaraciones:
        motor_prolog.agregar_conflicto_declaraciones(
            caso_id, conf.declaracion_1, conf.declaracion_2, conf.explicacion
        )
    for conf in criterios.conflictos_evidencia:
        motor_prolog.agregar_conflicto_evidencia(
            caso_id, conf.declaracion_id, conf.evidencia_id, conf.explicacion
        )

    return {
        "criterios_sintoma": len(criterios.criterios_sintoma),
        "criterios_antecedente": len(criterios.criterios_antecedente),
        "criterios_evolucion": len(criterios.criterios_evolucion),
        "criterios_minimo": len(criterios.criterios_minimo),
        "criterios_exclusion": len(criterios.criterios_exclusion),
        "sintomas_alarma": len(criterios.sintomas_alarma),
        "conflictos_declaraciones": len(criterios.conflictos_declaraciones),
        "conflictos_evidencia": len(criterios.conflictos_evidencia),
    }


@router.get("/casos")
def listar_casos_admin() -> dict[str, Any]:
    casos = motor_prolog.listar_casos()
    detalle = []
    for c in casos:
        cid = c["caso_id"]
        detalle.append(
            {
                **c,
                "paciente": motor_prolog.obtener_paciente(cid),
                "conteos": {
                    "enfermedades_candidatas": len(
                        motor_prolog.listar_enfermedades_candidatas(cid)
                    ),
                    "evidencias": len(motor_prolog.listar_evidencias(cid)),
                    "antecedentes": len(motor_prolog.listar_antecedentes(cid)),
                    "declaraciones": len(motor_prolog.listar_declaraciones(cid)),
                    "pistas": len(motor_prolog.listar_pistas(cid)),
                },
            }
        )
    return {"total": len(detalle), "casos": detalle}


@router.get("/casos/{caso_id}")
def obtener_caso_admin(caso_id: str) -> dict[str, Any]:
    cid = _verificar_caso_existe(caso_id)
    kb_caso = motor_prolog.obtener_base_conocimiento(caso_id=cid)
    return {
        "caso": motor_prolog.obtener_caso(cid),
        "paciente": motor_prolog.obtener_paciente(cid),
        "enfermedades_candidatas": motor_prolog.listar_enfermedades_candidatas(cid),
        "evidencias": motor_prolog.listar_evidencias(cid),
        "antecedentes": motor_prolog.listar_antecedentes(cid),
        "declaraciones": motor_prolog.listar_declaraciones(cid),
        "pistas": motor_prolog.listar_pistas(cid),
        "contradicciones": motor_prolog.todas_contradicciones(cid),
        "hechos_prolog": kb_caso["hechos"],
    }


@router.post("/casos", status_code=status.HTTP_201_CREATED)
def crear_caso(payload: CasoCreatePayload) -> dict[str, Any]:
    cid = _validar_atomo_o_422(payload.caso_id, "caso_id")
    if motor_prolog.obtener_caso(cid) is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Ya existe un caso clínico con id '{cid}'. Use PUT para editarlo.",
        )

    try:
        caso = motor_prolog.guardar_caso(
            cid, payload.titulo, payload.dificultad, payload.motivo
        )
        if payload.paciente is not None:
            p = payload.paciente
            motor_prolog.guardar_paciente(
                cid,
                p.nombre,
                p.edad,
                p.peso_kg,
                p.embarazo,
                p.alergias,
                p.enfermedades_cronicas,
                p.medicamentos_actuales,
            )
        for enf in payload.enfermedades_candidatas:
            motor_prolog.agregar_enfermedad_candidata(
                cid, enf.enfermedad_id, enf.nombre
            )
        for ev in payload.evidencias:
            motor_prolog.guardar_evidencia(
                cid,
                ev.evidencia_id,
                ev.tipo,
                ev.valor,
                ev.tiempo_horas,
                ev.descripcion,
            )
        for ant in payload.antecedentes:
            motor_prolog.guardar_antecedente(
                cid, ant.antecedente_id, ant.categoria, ant.descripcion
            )
        for decl in payload.declaraciones:
            motor_prolog.guardar_declaracion(
                cid,
                decl.declaracion_id,
                decl.emisor,
                decl.afirmacion_clave,
                decl.texto,
            )
        for pista in payload.pistas:
            motor_prolog.guardar_pista(cid, pista.orden, pista.texto)
        if payload.criterios is not None:
            _aplicar_criterios(cid, payload.criterios)
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc)
        ) from exc

    return {
        "mensaje": f"Caso clínico '{cid}' creado y sincronizado en Prolog.",
        "caso": caso,
        "paciente": motor_prolog.obtener_paciente(cid),
    }


@router.put("/casos/{caso_id}")
def actualizar_caso(caso_id: str, payload: CasoUpdatePayload) -> dict[str, Any]:
    cid = _verificar_caso_existe(caso_id)
    try:
        caso = motor_prolog.guardar_caso(
            cid, payload.titulo, payload.dificultad, payload.motivo
        )
        if payload.paciente is not None:
            p = payload.paciente
            motor_prolog.guardar_paciente(
                cid,
                p.nombre,
                p.edad,
                p.peso_kg,
                p.embarazo,
                p.alergias,
                p.enfermedades_cronicas,
                p.medicamentos_actuales,
            )
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc)
        ) from exc

    return {
        "mensaje": f"Caso clínico '{cid}' actualizado en Prolog.",
        "caso": caso,
        "paciente": motor_prolog.obtener_paciente(cid),
    }


@router.delete("/casos/{caso_id}")
def eliminar_caso(caso_id: str) -> dict[str, Any]:
    cid = _validar_atomo_o_422(caso_id, "caso_id")
    eliminado = motor_prolog.eliminar_caso(cid)
    if not eliminado:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"El caso clínico '{cid}' no existe.",
        )
    return {"mensaje": f"Caso clínico '{cid}' eliminado de Prolog.", "caso_id": cid}


@router.put("/casos/{caso_id}/paciente")
@router.post("/casos/{caso_id}/paciente")
def guardar_paciente_caso(caso_id: str, payload: PacientePayload) -> dict[str, Any]:
    cid = _verificar_caso_existe(caso_id)
    try:
        paciente = motor_prolog.guardar_paciente(
            cid,
            payload.nombre,
            payload.edad,
            payload.peso_kg,
            payload.embarazo,
            payload.alergias,
            payload.enfermedades_cronicas,
            payload.medicamentos_actuales,
        )
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc)
        ) from exc
    return {"mensaje": "Paciente sincronizado en Prolog.", "paciente": paciente}


@router.post("/casos/{caso_id}/enfermedades", status_code=status.HTTP_201_CREATED)
def agregar_enfermedad_candidata(
    caso_id: str, payload: EnfermedadCandidataPayload
) -> dict[str, Any]:
    cid = _verificar_caso_existe(caso_id)
    try:
        item = motor_prolog.agregar_enfermedad_candidata(
            cid, payload.enfermedad_id, payload.nombre
        )
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc)
        ) from exc
    return {"mensaje": "Enfermedad candidata sincronizada.", "enfermedad": item}


@router.delete("/casos/{caso_id}/enfermedades/{enfermedad_id}")
def eliminar_enfermedad_candidata(caso_id: str, enfermedad_id: str) -> dict[str, Any]:
    cid = _verificar_caso_existe(caso_id)
    eid = _validar_atomo_o_422(enfermedad_id, "enfermedad_id")
    if not motor_prolog.eliminar_enfermedad_candidata(cid, eid):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"La enfermedad '{eid}' no está registrada en el caso '{cid}'.",
        )
    return {"mensaje": f"Enfermedad '{eid}' eliminada del caso '{cid}'."}


@router.post("/casos/{caso_id}/evidencias", status_code=status.HTTP_201_CREATED)
def agregar_evidencia_caso(
    caso_id: str, payload: EvidenciaPayload
) -> dict[str, Any]:
    cid = _verificar_caso_existe(caso_id)
    try:
        ev = motor_prolog.guardar_evidencia(
            cid,
            payload.evidencia_id,
            payload.tipo,
            payload.valor,
            payload.tiempo_horas,
            payload.descripcion,
        )
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc)
        ) from exc
    return {"mensaje": "Evidencia sincronizada en Prolog.", "evidencia": ev}


@router.put("/casos/{caso_id}/evidencias/{evidencia_id}")
def actualizar_evidencia_caso(
    caso_id: str, evidencia_id: str, payload: EvidenciaUpdatePayload
) -> dict[str, Any]:
    cid = _verificar_caso_existe(caso_id)
    evid = _validar_atomo_o_422(evidencia_id, "evidencia_id")
    ev = motor_prolog.guardar_evidencia(
        cid,
        evid,
        payload.tipo,
        payload.valor,
        payload.tiempo_horas,
        payload.descripcion,
    )
    return {"mensaje": "Evidencia actualizada en Prolog.", "evidencia": ev}


@router.delete("/casos/{caso_id}/evidencias/{evidencia_id}")
def eliminar_evidencia_caso(caso_id: str, evidencia_id: str) -> dict[str, Any]:
    cid = _verificar_caso_existe(caso_id)
    evid = _validar_atomo_o_422(evidencia_id, "evidencia_id")
    if not motor_prolog.eliminar_evidencia(cid, evid):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"La evidencia '{evid}' no existe en el caso '{cid}'.",
        )
    return {"mensaje": f"Evidencia '{evid}' eliminada del caso '{cid}'."}


@router.post("/casos/{caso_id}/antecedentes", status_code=status.HTTP_201_CREATED)
def agregar_antecedente_caso(
    caso_id: str, payload: AntecedentePayload
) -> dict[str, Any]:
    cid = _verificar_caso_existe(caso_id)
    try:
        ant = motor_prolog.guardar_antecedente(
            cid, payload.antecedente_id, payload.categoria, payload.descripcion
        )
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc)
        ) from exc
    return {"mensaje": "Antecedente sincronizado en Prolog.", "antecedente": ant}


@router.delete("/casos/{caso_id}/antecedentes/{antecedente_id}")
def eliminar_antecedente_caso(caso_id: str, antecedente_id: str) -> dict[str, Any]:
    cid = _verificar_caso_existe(caso_id)
    aid = _validar_atomo_o_422(antecedente_id, "antecedente_id")
    if not motor_prolog.eliminar_antecedente(cid, aid):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"El antecedente '{aid}' no existe en el caso '{cid}'.",
        )
    return {"mensaje": f"Antecedente '{aid}' eliminado del caso '{cid}'."}


@router.post("/casos/{caso_id}/declaraciones", status_code=status.HTTP_201_CREATED)
def agregar_declaracion_caso(
    caso_id: str, payload: DeclaracionPayload
) -> dict[str, Any]:
    cid = _verificar_caso_existe(caso_id)
    try:
        decl = motor_prolog.guardar_declaracion(
            cid,
            payload.declaracion_id,
            payload.emisor,
            payload.afirmacion_clave,
            payload.texto,
        )
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc)
        ) from exc
    return {"mensaje": "Declaración sincronizada en Prolog.", "declaracion": decl}


@router.delete("/casos/{caso_id}/declaraciones/{declaracion_id}")
def eliminar_declaracion_caso(caso_id: str, declaracion_id: str) -> dict[str, Any]:
    cid = _verificar_caso_existe(caso_id)
    did = _validar_atomo_o_422(declaracion_id, "declaracion_id")
    if not motor_prolog.eliminar_declaracion(cid, did):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"La declaración '{did}' no existe en el caso '{cid}'.",
        )
    return {"mensaje": f"Declaración '{did}' eliminada del caso '{cid}'."}


@router.post("/casos/{caso_id}/pistas", status_code=status.HTTP_201_CREATED)
def agregar_pista_caso(caso_id: str, payload: PistaPayload) -> dict[str, Any]:
    cid = _verificar_caso_existe(caso_id)
    pista = motor_prolog.guardar_pista(cid, payload.orden, payload.texto)
    return {"mensaje": "Pista sincronizada en Prolog.", "pista": pista}


@router.post("/casos/{caso_id}/criterios", status_code=status.HTTP_201_CREATED)
def agregar_criterios_caso(
    caso_id: str, payload: CriteriosCasoPayload
) -> dict[str, Any]:
    cid = _verificar_caso_existe(caso_id)
    try:
        resumen = _aplicar_criterios(cid, payload)
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc)
        ) from exc
    return {
        "mensaje": f"Criterios lógicos sincronizados en Prolog para '{cid}'.",
        "resumen": resumen,
    }


@router.get("/medicamentos")
def listar_medicamentos() -> dict[str, Any]:
    meds = motor_prolog.listar_medicamentos()
    return {"total": len(meds), "medicamentos": meds}


@router.get("/medicamentos/{med_id}")
def obtener_medicamento(med_id: str) -> dict[str, Any]:
    mid = _validar_atomo_o_422(med_id, "medicamento_id")
    med = motor_prolog.obtener_medicamento(mid)
    if med is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"El medicamento '{mid}' no existe en el catálogo.",
        )
    return med


@router.post("/medicamentos", status_code=status.HTTP_201_CREATED)
def crear_medicamento(payload: MedicamentoCreatePayload) -> dict[str, Any]:
    mid = _validar_atomo_o_422(payload.medicamento_id, "medicamento_id")
    if motor_prolog.obtener_medicamento(mid) is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"El medicamento '{mid}' ya existe. Use PUT para editarlo.",
        )

    try:
        med = motor_prolog.guardar_medicamento(
            mid,
            payload.nombre,
            payload.principio_activo,
            payload.clase,
            payload.indicaciones,
            payload.contraindicaciones,
            payload.restricciones,
            payload.dosis_referencia,
        )
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc)
        ) from exc

    return {"mensaje": f"Medicamento '{mid}' agregado a Prolog.", "medicamento": med}


@router.put("/medicamentos/{med_id}")
def actualizar_medicamento(
    med_id: str, payload: MedicamentoUpdatePayload
) -> dict[str, Any]:
    mid = _validar_atomo_o_422(med_id, "medicamento_id")
    if motor_prolog.obtener_medicamento(mid) is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"El medicamento '{mid}' no existe en el catálogo.",
        )

    try:
        med = motor_prolog.guardar_medicamento(
            mid,
            payload.nombre,
            payload.principio_activo,
            payload.clase,
            payload.indicaciones,
            payload.contraindicaciones,
            payload.restricciones,
            payload.dosis_referencia,
        )
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc)
        ) from exc

    return {"mensaje": f"Medicamento '{mid}' actualizado en Prolog.", "medicamento": med}


@router.delete("/medicamentos/{med_id}")
def eliminar_medicamento(med_id: str) -> dict[str, Any]:
    mid = _validar_atomo_o_422(med_id, "medicamento_id")
    if not motor_prolog.eliminar_medicamento(mid):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"El medicamento '{mid}' no existe en el catálogo.",
        )
    return {"mensaje": f"Medicamento '{mid}' eliminado de Prolog.", "medicamento_id": mid}


@router.get("/interacciones")
def listar_interacciones() -> dict[str, Any]:
    interacciones = motor_prolog.listar_interacciones()
    return {"total": len(interacciones), "interacciones": interacciones}


@router.post("/interacciones", status_code=status.HTTP_201_CREATED)
def guardar_interaccion(payload: InteraccionPayload) -> dict[str, Any]:
    try:
        inter = motor_prolog.guardar_interaccion(
            payload.farmaco_a, payload.farmaco_b, payload.severidad, payload.motivo
        )
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc)
        ) from exc
    return {"mensaje": "Interacción farmacológica sincronizada.", "interaccion": inter}


@router.delete("/interacciones")
def eliminar_interaccion(
    farmaco_a: str = Query(...), farmaco_b: str = Query(...)
) -> dict[str, Any]:
    a = _validar_atomo_o_422(farmaco_a, "farmaco_a")
    b = _validar_atomo_o_422(farmaco_b, "farmaco_b")
    if not motor_prolog.eliminar_interaccion(a, b):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"No existe interacción registrada entre '{a}' y '{b}'.",
        )
    return {"mensaje": f"Interacción entre '{a}' y '{b}' eliminada de Prolog."}


@router.get("/conocimiento")
def visualizar_base_conocimiento(
    caso_id: str | None = Query(
        default=None,
        description="Opcional: filtra los hechos clínicos por un caso específico.",
    ),
) -> dict[str, Any]:
    if caso_id is not None:
        caso_id = _validar_atomo_o_422(caso_id, "caso_id")
    return motor_prolog.obtener_base_conocimiento(caso_id=caso_id)


@router.post("/recargar")
def recargar_base_conocimiento() -> dict[str, Any]:
    return motor_prolog.recargar()
