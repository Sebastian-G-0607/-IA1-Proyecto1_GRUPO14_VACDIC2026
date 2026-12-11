from __future__ import annotations

import json

from app.prolog_engine import motor_prolog


def test_carga_inicial_y_serializacion_json() -> None:
    motor_prolog.recargar()
    casos = motor_prolog.listar_casos()
    ids_casos = {c["caso_id"] for c in casos}
    assert {"caso_fiebre", "caso_digestivo", "caso_respiratorio"}.issubset(ids_casos)

    meds = motor_prolog.listar_medicamentos()
    assert len(meds) >= 15

    serializado = json.dumps({"casos": casos, "medicamentos": meds}, ensure_ascii=False)
    assert "caso_fiebre" in serializado
    assert "edad_min(6)" in serializado


def test_inferencia_tres_casos_clinicos() -> None:
    motor_prolog.recargar()
    assert motor_prolog.diagnostico_final("caso_fiebre")["enfermedad"] == "dengue"
    assert motor_prolog.diagnostico_final("caso_digestivo")["enfermedad"] == "amebiasis"
    assert motor_prolog.diagnostico_final("caso_respiratorio")["enfermedad"] == "sinusitis"

    compatibles_f1 = motor_prolog.compatibles_sintomas("caso_fiebre")
    assert "dengue" in compatibles_f1
    assert "influenza" in compatibles_f1


def test_farmacia_descartes_completos_y_alternativas() -> None:
    motor_prolog.recargar()
    descartados_dengue = motor_prolog.medicamentos_descartados("caso_fiebre", "dengue")
    ids_desc = {d["medicamento_id"] for d in descartados_dengue}
    assert {"ibuprofeno", "aspirina", "naproxeno"}.issubset(ids_desc)

    seguros_dengue = motor_prolog.medicamentos_seguros("caso_fiebre", "dengue")
    ids_seg = {s["medicamento_id"] for s in seguros_dengue}
    assert "paracetamol" in ids_seg

    alts_resp = motor_prolog.alternativas_seguras(
        "caso_respiratorio", "sinusitis", "amoxicilina"
    )
    assert any(a["alternativa_id"] == "azitromicina" for a in alts_resp)


def test_sincronizacion_inmediata_admin_a_prolog() -> None:
    motor_prolog.recargar()
    try:
        motor_prolog.guardar_medicamento(
            med_id="med_prueba_sync",
            nombre="Med Prueba Sync",
            principio_activo="pa_prueba",
            clase="clase_prueba",
            indicaciones=["dengue"],
            contraindicaciones=[],
            restricciones=["edad_min(30)"],
            dosis_referencia="100 mg cada 12h",
        )
        descartados = motor_prolog.medicamentos_descartados("caso_fiebre", "dengue")
        encontrado = [
            d for d in descartados if d["medicamento_id"] == "med_prueba_sync"
        ]
        assert len(encontrado) == 1
        assert encontrado[0]["tipo_motivo"] == "edad"
    finally:
        motor_prolog.recargar()


def test_inferencia_progresiva_por_sesion_y_filtro_farmacia() -> None:
    motor_prolog.recargar()
    cons_a = "cons_unit_a"
    cons_b = "cons_unit_b"
    motor_prolog.limpiar_sesion(cons_a)
    motor_prolog.limpiar_sesion(cons_b)

    assert motor_prolog.diagnostico_final_sesion(cons_a, "caso_fiebre") is None
    assert motor_prolog.obtener_linea_temporal_sesion(cons_a, "caso_fiebre") == []
    assert motor_prolog.todas_contradicciones_sesion(cons_a, "caso_fiebre")["total"] == 0

    motor_prolog.registrar_descubrimientos(
        cons_a, "evidencia", ["fiebre_alta", "dolor_retroocular", "prueba_ns1_dengue"]
    )
    diag_a = motor_prolog.diagnostico_final_sesion(cons_a, "caso_fiebre")
    assert diag_a is not None
    assert diag_a["enfermedad"] == "dengue"
    assert motor_prolog.diagnostico_final_sesion(cons_b, "caso_fiebre") is None

    descartados_amebiasis = motor_prolog.medicamentos_descartados(
        "caso_digestivo", "amebiasis"
    )
    ids_amebiasis = {m["medicamento_id"] for m in descartados_amebiasis}
    assert "pseudoefedrina" not in ids_amebiasis
    assert "doxiciclina" not in ids_amebiasis

    motor_prolog.limpiar_sesion(cons_a)
    motor_prolog.limpiar_sesion(cons_b)
