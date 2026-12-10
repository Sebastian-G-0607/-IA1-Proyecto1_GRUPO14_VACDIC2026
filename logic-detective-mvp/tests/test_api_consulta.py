from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from app.bitacora import gestor_bitacora
from app.prolog_engine import motor_prolog
from main import app


@pytest.fixture(autouse=True)
def reset_estado() -> None:
    motor_prolog.recargar()
    gestor_bitacora.limpiar()


client = TestClient(app)


def test_flujo_completo_investigacion_progresiva_bitacora_e_informe() -> None:
    resp_casos = client.get("/api/consulta/casos")
    assert resp_casos.status_code == 200
    casos = resp_casos.json()["casos"]
    caso_fiebre = next(c for c in casos if c["caso_id"] == "caso_fiebre")
    assert caso_fiebre["estado"] == "sin_iniciar"

    resp_inicio = client.post(
        "/api/consulta/iniciar",
        json={"caso_id": "caso_fiebre", "investigador": "Dr. House"},
    )
    assert resp_inicio.status_code == 201
    datos_inicio = resp_inicio.json()
    cid = datos_inicio["consulta_id"]
    assert datos_inicio["estado"] == "en_progreso"
    assert datos_inicio["paciente"]["nombre"] == "Mateo Morales"
    assert len(datos_inicio["enfermedades_candidatas"]) == 4

    assert client.get(f"/api/consulta/{cid}/informe").status_code == 409

    analisis_vacio = client.get(f"/api/consulta/{cid}/analisis").json()
    assert analisis_vacio["evidencia_suficiente"] is False
    assert analisis_vacio["diagnostico_mas_probable_actual"] is None
    assert analisis_vacio["analisis"]["diagnosticos_descartados"] == []
    assert analisis_vacio["analisis"]["sintomas_alarma"] == []
    assert all(
        p["puntaje"] == 0 and p["nivel"] == "sin_evidencia"
        for p in analisis_vacio["analisis"]["probabilidades"]
    )
    assert client.get(f"/api/consulta/{cid}/linea-temporal").json()["total_eventos"] == 0
    assert client.get(f"/api/consulta/{cid}/contradicciones").json()["total"] == 0

    resp_int_pac = client.get(f"/api/consulta/{cid}/interrogar?emisor=paciente")
    assert resp_int_pac.status_code == 200
    assert all(d["emisor"] == "paciente" for d in resp_int_pac.json()["declaraciones"])
    assert client.get(f"/api/consulta/{cid}/contradicciones").json()["total"] == 0

    resp_int_fam = client.get(f"/api/consulta/{cid}/interrogar?emisor=familiar")
    assert resp_int_fam.status_code == 200
    assert len(resp_int_fam.json()["declaraciones"]) >= 1
    assert client.get(f"/api/consulta/{cid}/contradicciones").json()["total"] == 1

    assert client.get(f"/api/consulta/{cid}/antecedentes").json()["total"] >= 5
    assert client.get(f"/api/consulta/{cid}/sintomas").json()["total"] >= 1
    assert client.get(f"/api/consulta/{cid}/signos").json()["total"] >= 1
    assert client.get(f"/api/consulta/{cid}/contradicciones").json()["total"] >= 2

    pruebas_antes = client.get(f"/api/consulta/{cid}/pruebas").json()["pruebas"]
    assert all(p["solicitada"] is False and p["valor"] is None for p in pruebas_antes)

    resp_pedir_ns1 = client.post(
        f"/api/consulta/{cid}/pruebas", json={"prueba_id": "prueba_ns1_dengue"}
    )
    assert resp_pedir_ns1.status_code == 200
    assert resp_pedir_ns1.json()["resultados"][0]["valor"] == "positivo"

    pruebas_despues = client.get(f"/api/consulta/{cid}/pruebas").json()["pruebas"]
    ns1 = next(p for p in pruebas_despues if p["prueba_id"] == "prueba_ns1_dengue")
    assert ns1["solicitada"] is True and ns1["valor"] == "positivo"
    otras = [p for p in pruebas_despues if p["prueba_id"] != "prueba_ns1_dengue"]
    assert all(p["solicitada"] is False and p["valor"] is None for p in otras)

    analisis_parcial = client.get(f"/api/consulta/{cid}/analisis").json()["analisis"]
    assert len(analisis_parcial["diagnosticos_descartados"]) == 1

    client.post(f"/api/consulta/{cid}/pruebas")

    linea = client.get(f"/api/consulta/{cid}/linea-temporal").json()["linea_temporal"]
    assert len(linea) >= 10
    assert linea[0]["horas_evolucion"] >= linea[-1]["horas_evolucion"]

    analisis = client.get(f"/api/consulta/{cid}/analisis").json()["analisis"]
    assert "dengue" in analisis["diagnosticos_no_descartables"]
    assert len(analisis["diagnosticos_descartados"]) >= 3

    contrad = client.get(f"/api/consulta/{cid}/contradicciones").json()
    assert contrad["total"] >= 2

    p1 = client.post(f"/api/consulta/{cid}/pista").json()
    p2 = client.post(f"/api/consulta/{cid}/pista").json()
    assert p1["pista"]["orden"] == 1
    assert p2["pista"]["orden"] == 2
    assert p1["pistas_usadas"] == 1 and p2["pistas_usadas"] == 2

    resp_diag = client.post(
        f"/api/consulta/{cid}/diagnosticar",
        json={
            "diagnostico": "dengue",
            "observaciones": "Evitar AINEs por trombocitopenia y dolor abdominal.",
        },
    )
    assert resp_diag.status_code == 200
    informe = resp_diag.json()
    assert informe["estado"] == "completado"
    assert informe["evaluacion_investigador"]["acierto_diagnostico"] is True
    assert informe["evaluacion_investigador"]["evidencia_suficiente"] is True
    assert informe["evaluacion_investigador"]["respaldado_por_evidencia_descubierta"] is True
    assert informe["conclusion_sesion"]["diagnostico_mas_probable"]["enfermedad"] == "dengue"
    assert informe["conclusion_prolog"]["diagnostico_mas_probable"]["enfermedad"] == "dengue"
    assert any(
        m["medicamento_id"] == "paracetamol"
        for m in informe["tratamiento_recomendado"]["medicamentos_seguros"]
    )
    assert any(
        m["medicamento_id"] == "ibuprofeno"
        for m in informe["tratamiento_recomendado"]["medicamentos_descartados"]
    )
    assert informe["tratamiento_recomendado"]["referencia_medica"]["requiere_referencia"] is True
    assert len(informe["justificacion_logica"]["reglas_diagnostico"]) >= 1
    assert len(informe["bitacora"]) >= 12
    assert "emitir_diagnostico" in informe["resumen_investigacion"]["acciones_realizadas"]

    resp_bit = client.get(f"/api/consulta/{cid}/bitacora")
    assert resp_bit.status_code == 200
    assert resp_bit.json()["total_pasos"] == len(informe["bitacora"])

    resp_inf = client.get(f"/api/consulta/{cid}/informe")
    assert resp_inf.status_code == 200
    assert resp_inf.json()["consulta_id"] == cid

    casos_fin = client.get("/api/consulta/casos").json()["casos"]
    assert next(c for c in casos_fin if c["caso_id"] == "caso_fiebre")["estado"] == "completado"

    resp_reinicio = client.post(f"/api/consulta/{cid}/reiniciar")
    assert resp_reinicio.status_code == 200
    assert resp_reinicio.json()["sesion"]["estado"] == "en_progreso"
    casos_post_reinicio = client.get("/api/consulta/casos").json()["casos"]
    assert next(c for c in casos_post_reinicio if c["caso_id"] == "caso_fiebre")["estado"] == "en_progreso"
    assert client.get(f"/api/consulta/{cid}/analisis").json()["evidencia_suficiente"] is False


def test_diagnostico_sin_evidencia_y_aislamiento_entre_sesiones() -> None:
    cid1 = client.post("/api/consulta/iniciar", json={"caso_id": "caso_fiebre"}).json()["consulta_id"]
    cid2 = client.post("/api/consulta/iniciar", json={"caso_id": "caso_fiebre"}).json()["consulta_id"]

    client.get(f"/api/consulta/{cid1}/sintomas")
    assert client.get(f"/api/consulta/{cid1}/analisis").json()["evidencia_suficiente"] is True
    assert client.get(f"/api/consulta/{cid2}/analisis").json()["evidencia_suficiente"] is False

    resp_prem = client.post(
        f"/api/consulta/{cid2}/diagnosticar",
        json={"diagnostico": "dengue"},
    )
    assert resp_prem.status_code == 200
    datos_prem = resp_prem.json()
    assert datos_prem["evaluacion_investigador"]["evidencia_suficiente"] is False
    assert datos_prem["evaluacion_investigador"]["respaldado_por_evidencia_descubierta"] is False
    assert datos_prem["evaluacion_investigador"]["advertencia"] is not None
    assert datos_prem["conclusion_sesion"]["diagnostico_mas_probable"] is None


def test_consulta_errores_404_y_400() -> None:
    assert client.post("/api/consulta/iniciar", json={"caso_id": "no_existe"}).status_code == 404
    assert client.get("/api/consulta/cons_inexistente/bitacora").status_code == 404

    cid = client.post("/api/consulta/iniciar", json={"caso_id": "caso_fiebre"}).json()["consulta_id"]
    resp_bad_diag = client.post(
        f"/api/consulta/{cid}/diagnosticar", json={"diagnostico": "enfermedad_inventada"}
    )
    assert resp_bad_diag.status_code == 400
