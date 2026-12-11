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


def test_crud_caso_completo_y_sincronizacion_con_consulta() -> None:
    payload_nuevo_caso = {
        "caso_id": "caso_prueba_admin",
        "titulo": "Cuadro febril administrativo",
        "dificultad": "basico",
        "motivo": "Paciente creado desde el módulo administrativo para verificar inferencia en Prolog.",
        "paciente": {
            "nombre": "Carlos Vega",
            "edad": 30,
            "peso_kg": 72,
            "embarazo": "no",
            "alergias": ["ninguna"],
            "enfermedades_cronicas": ["ninguna"],
            "medicamentos_actuales": ["ninguno"],
        },
        "enfermedades_candidatas": [
            {"enfermedad_id": "influenza", "nombre": "Influenza"},
            {"enfermedad_id": "resfriado_comun", "nombre": "Resfriado común"},
        ],
        "evidencias": [
            {
                "evidencia_id": "fiebre_alta",
                "tipo": "sintoma",
                "valor": "presente",
                "tiempo_horas": 24,
                "descripcion": "Fiebre de 39 C",
            },
            {
                "evidencia_id": "tos_seca",
                "tipo": "sintoma",
                "valor": "presente",
                "tiempo_horas": 24,
                "descripcion": "Tos seca persistente",
            },
        ],
        "antecedentes": [
            {
                "antecedente_id": "sin_vacuna",
                "categoria": "habito",
                "descripcion": "Sin vacuna de influenza",
            }
        ],
        "declaraciones": [
            {
                "declaracion_id": "decl_p1",
                "emisor": "paciente",
                "afirmacion_clave": "fiebre_ayer",
                "texto": "Empecé con fiebre ayer.",
            }
        ],
        "pistas": [{"orden": 1, "texto": "Revise los criterios de influenza."}],
        "criterios": {
            "criterios_sintoma": [
                {"enfermedad": "influenza", "evidencia_id": "fiebre_alta", "peso": 40},
                {"enfermedad": "influenza", "evidencia_id": "tos_seca", "peso": 35},
            ],
            "criterios_minimo": [
                {"enfermedad": "influenza", "evidencias": ["fiebre_alta", "tos_seca"]}
            ],
        },
    }

    resp_create = client.post("/api/admin/casos", json=payload_nuevo_caso)
    assert resp_create.status_code == 201

    assert client.post("/api/admin/casos", json=payload_nuevo_caso).status_code == 409

    resp_kb = client.get("/api/admin/conocimiento?caso_id=caso_prueba_admin")
    assert resp_kb.status_code == 200
    kb = resp_kb.json()
    assert kb["resumen"]["casos"] == 1
    assert kb["resumen"]["evidencias"] == 2
    assert kb["resumen"]["criterios_sintoma"] == 2

    cid = client.post(
        "/api/consulta/iniciar", json={"caso_id": "caso_prueba_admin"}
    ).json()["consulta_id"]
    resp_diag = client.post(
        f"/api/consulta/{cid}/diagnosticar", json={"diagnostico": "influenza"}
    )
    assert resp_diag.status_code == 200
    assert resp_diag.json()["evaluacion_investigador"]["acierto_diagnostico"] is True

    resp_put = client.put(
        "/api/admin/casos/caso_prueba_admin",
        json={
            "titulo": "Cuadro febril actualizado",
            "dificultad": "avanzado",
            "motivo": "Motivo editado desde Admin.",
        },
    )
    assert resp_put.status_code == 200
    assert resp_put.json()["caso"]["titulo"] == "Cuadro febril actualizado"

    resp_del = client.delete("/api/admin/casos/caso_prueba_admin")
    assert resp_del.status_code == 200
    assert client.get("/api/admin/casos/caso_prueba_admin").status_code == 404


def test_crud_medicamentos_e_interacciones_y_vista_kb() -> None:
    resp_list = client.get("/api/admin/medicamentos")
    assert resp_list.status_code == 200
    assert resp_list.json()["total"] >= 15

    resp_new = client.post(
        "/api/admin/medicamentos",
        json={
            "medicamento_id": "med_nuevo_admin",
            "nombre": "Antiviral Admin",
            "principio_activo": "antiviral_x",
            "clase": "antiviral_especial",
            "indicaciones": ["dengue"],
            "contraindicaciones": [],
            "restricciones": ["edad_min(18)"],
            "dosis_referencia": "200 mg cada 12 horas",
        },
    )
    assert resp_new.status_code == 201
    assert resp_new.json()["medicamento"]["restricciones"] == ["edad_min(18)"]

    resp_edit = client.put(
        "/api/admin/medicamentos/med_nuevo_admin",
        json={
            "nombre": "Antiviral Admin v2",
            "principio_activo": "antiviral_x",
            "clase": "antiviral_especial",
            "indicaciones": ["dengue"],
            "contraindicaciones": ["dengue"],
            "restricciones": ["edad_min(18)"],
            "dosis_referencia": "400 mg cada 24 horas",
        },
    )
    assert resp_edit.status_code == 200
    assert resp_edit.json()["medicamento"]["nombre"] == "Antiviral Admin v2"

    descartados = motor_prolog.medicamentos_descartados("caso_fiebre", "dengue")
    assert any(
        d["medicamento_id"] == "med_nuevo_admin"
        and d["tipo_motivo"] == "contraindicacion_diagnostico"
        for d in descartados
    )

    kb_total = client.get("/api/admin/conocimiento").json()
    assert kb_total["resumen"]["casos"] >= 3
    assert kb_total["resumen"]["medicamentos"] >= 20
    assert any(
        m["medicamento_id"] == "med_nuevo_admin"
        for m in kb_total["hechos"]["medicamentos"]
    )

    assert client.delete("/api/admin/medicamentos/med_nuevo_admin").status_code == 200
    assert client.get("/api/admin/medicamentos/med_nuevo_admin").status_code == 404


def test_edicion_paciente_y_recarga_conocimiento() -> None:
    resp_pac = client.put(
        "/api/admin/casos/caso_digestivo/paciente",
        json={
            "nombre": "Lucia Fernandez",
            "edad": 35,
            "peso_kg": 76,
            "embarazo": "si",
            "alergias": ["sulfonamidas"],
            "enfermedades_cronicas": ["ninguna"],
            "medicamentos_actuales": ["ninguno"],
        },
    )
    assert resp_pac.status_code == 200
    descartados = motor_prolog.medicamentos_descartados("caso_digestivo", "amebiasis")
    assert any(
        d["medicamento_id"] == "metronidazol" and d["tipo_motivo"] == "embarazo"
        for d in descartados
    )

    resp_rec = client.post("/api/admin/recargar")
    assert resp_rec.status_code == 200
    assert resp_rec.json()["recargado"] is True
    assert motor_prolog.obtener_paciente("caso_digestivo")["embarazo"] == "no"

    assert client.get("/").status_code == 200
    assert client.get("/api/health").json()["status"] == "ok"
