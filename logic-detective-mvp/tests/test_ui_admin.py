from __future__ import annotations

import asyncio

import pytest
from fastapi.testclient import TestClient

from app.bitacora import gestor_bitacora
from app.prolog_engine import motor_prolog
from app.ui import VISTAS_HABILITADAS, ApiConflictoError, ApiRespuestaError, ruta_interna_nicegui, url_admin
from app.ui_admin import (
    ApiAdminClient,
    construir_restricciones,
    descomponer_restricciones,
    parsear_lista_texto,
)
from main import app


@pytest.fixture(autouse=True)
def reset_estado() -> None:
    motor_prolog.recargar()
    gestor_bitacora.limpiar()


def test_ruta_ui_admin_habilitada_y_renderiza_secciones() -> None:
    assert VISTAS_HABILITADAS["admin"] is True
    assert url_admin() == "/ui/admin"
    assert ruta_interna_nicegui("/ui/admin") == "/admin"

    with TestClient(app) as client:
        resp = client.get("/ui/admin")
        assert resp.status_code == 200
        assert "text/html" in resp.headers["content-type"]
        assert "Módulo Administrativo" in resp.text
        assert "Casos clínicos" in resp.text
        assert "Medicamentos" in resp.text
        assert "Base de conocimiento" in resp.text
        assert "Fiebre y dolor de cuerpo" in resp.text


def test_helpers_listas_y_restricciones_medicamentos() -> None:
    assert parsear_lista_texto("dengue, influenza,  covid_19 ") == [
        "dengue",
        "influenza",
        "covid_19",
    ]
    assert parsear_lista_texto("", default=["ninguna"]) == ["ninguna"]

    emb, edad, otras = descomponer_restricciones(
        ["embarazo_prohibido", "edad_min(12)", "lactancia_precaucion"]
    )
    assert emb is True
    assert edad == 12
    assert otras == "lactancia_precaucion"

    reconstruidas = construir_restricciones(True, 12, "lactancia_precaucion")
    assert reconstruidas == [
        "embarazo_prohibido",
        "edad_min(12)",
        "lactancia_precaucion",
    ]


def test_flujo_admin_alta_edicion_y_visor_prolog() -> None:
    admin = ApiAdminClient(app)

    # 1. Crear caso clínico completo con paciente inicial
    res_create = asyncio.run(
        admin.crear_caso(
            {
                "caso_id": "caso_admin_hu13",
                "titulo": "Cefalea de prueba HU-13",
                "dificultad": "basico",
                "motivo": "Motivo inicial de prueba.",
                "paciente": {
                    "nombre": "Ana Prueba",
                    "edad": 28,
                    "peso_kg": 62.5,
                    "embarazo": "no",
                    "alergias": ["ninguna"],
                    "enfermedades_cronicas": ["ninguna"],
                    "medicamentos_actuales": ["ninguno"],
                },
            }
        )
    )
    assert res_create["caso"]["caso_id"] == "caso_admin_hu13"

    # Conflicto 409 al crear duplicado
    with pytest.raises(ApiConflictoError):
        asyncio.run(
            admin.crear_caso(
                {
                    "caso_id": "caso_admin_hu13",
                    "titulo": "Duplicado",
                    "dificultad": "basico",
                    "motivo": "Duplicado",
                }
            )
        )

    # 2. Editar caso y paciente
    asyncio.run(
        admin.actualizar_caso(
            "caso_admin_hu13",
            {
                "titulo": "Cefalea editada HU-13",
                "dificultad": "avanzado",
                "motivo": "Motivo actualizado.",
            },
        )
    )
    asyncio.run(
        admin.guardar_paciente(
            "caso_admin_hu13",
            {
                "nombre": "Ana Prueba Editada",
                "edad": 29,
                "peso_kg": 64.0,
                "embarazo": "si",
                "alergias": ["penicilina"],
                "enfermedades_cronicas": ["gastritis_leve"],
                "medicamentos_actuales": ["omeprazol"],
            },
        )
    )

    # 3. Crear y editar evidencias (síntoma y prueba)
    asyncio.run(
        admin.crear_evidencia(
            "caso_admin_hu13",
            {
                "evidencia_id": "cefalea_pulsatil",
                "tipo": "sintoma",
                "valor": "presente",
                "tiempo_horas": 12,
                "descripcion": "Cefalea pulsatil moderada",
            },
        )
    )
    asyncio.run(
        admin.actualizar_evidencia(
            "caso_admin_hu13",
            "cefalea_pulsatil",
            {
                "tipo": "sintoma",
                "valor": "presente",
                "tiempo_horas": 24,
                "descripcion": "Cefalea pulsatil intensa editada",
            },
        )
    )
    asyncio.run(
        admin.crear_evidencia(
            "caso_admin_hu13",
            {
                "evidencia_id": "prueba_pcr_hu13",
                "tipo": "prueba",
                "valor": "negativo",
                "tiempo_horas": 4,
                "descripcion": "Prueba rápida de descarte",
            },
        )
    )
    asyncio.run(
        admin.actualizar_evidencia(
            "caso_admin_hu13",
            "prueba_pcr_hu13",
            {
                "tipo": "prueba",
                "valor": "positivo",
                "tiempo_horas": 6,
                "descripcion": "Prueba rápida positiva editada",
            },
        )
    )

    # 4. Crear y editar declaración mediante upsert nativo
    asyncio.run(
        admin.guardar_declaracion(
            "caso_admin_hu13",
            {
                "declaracion_id": "decl_hu13",
                "emisor": "paciente",
                "afirmacion_clave": "niega_fiebre",
                "texto": "No he tenido fiebre.",
            },
        )
    )
    asyncio.run(
        admin.guardar_declaracion(
            "caso_admin_hu13",
            {
                "declaracion_id": "decl_hu13",
                "emisor": "familiar",
                "afirmacion_clave": "reporta_fiebre",
                "texto": "Tuvo fiebre anoche (editado).",
            },
        )
    )

    # 5. Crear y editar medicamento con restricciones estructuradas
    asyncio.run(
        admin.crear_medicamento(
            {
                "medicamento_id": "med_hu13",
                "nombre": "Farmaco HU13",
                "principio_activo": "compuesto_hu13",
                "clase": "analgesico_hu13",
                "indicaciones": ["dengue"],
                "contraindicaciones": ["gastritis_leve"],
                "restricciones": construir_restricciones(True, 15, ""),
                "dosis_referencia": "250 mg cada 12 horas",
            }
        )
    )
    asyncio.run(
        admin.actualizar_medicamento(
            "med_hu13",
            {
                "nombre": "Farmaco HU13 Editado",
                "principio_activo": "compuesto_hu13",
                "clase": "analgesico_hu13",
                "indicaciones": ["dengue", "influenza"],
                "contraindicaciones": ["gastritis_leve"],
                "restricciones": construir_restricciones(False, 18, ""),
                "dosis_referencia": "500 mg cada 12 horas",
            },
        )
    )

    # Error de validación 422 al enviar átomo Prolog inválido
    with pytest.raises(ApiRespuestaError) as exc_info:
        asyncio.run(
            admin.crear_caso(
                {
                    "caso_id": "Caso Invalido Con Espacios",
                    "titulo": "Inválido",
                    "dificultad": "basico",
                    "motivo": "Prueba 422",
                }
            )
        )
    assert exc_info.value.status_code == 422

    # 6. Verificar recarga desde API y reflejo real en el Visor de Conocimiento Prolog
    detalle = asyncio.run(admin.obtener_caso_admin("caso_admin_hu13"))
    assert detalle["caso"]["titulo"] == "Cefalea editada HU-13"
    assert detalle["paciente"]["nombre"] == "Ana Prueba Editada"
    assert detalle["paciente"]["embarazo"] == "si"
    assert len(detalle["evidencias"]) == 2
    assert len(detalle["declaraciones"]) == 1
    assert detalle["declaraciones"][0]["emisor"] == "familiar"
    assert detalle["declaraciones"][0]["texto"] == "Tuvo fiebre anoche (editado)."

    kb_caso = asyncio.run(admin.obtener_conocimiento(caso_id="caso_admin_hu13"))
    assert kb_caso["filtro_caso_id"] == "caso_admin_hu13"
    assert kb_caso["resumen"]["casos"] == 1
    assert kb_caso["resumen"]["pacientes"] == 1
    assert kb_caso["resumen"]["evidencias"] == 2
    assert kb_caso["resumen"]["declaraciones"] == 1
    assert any(
        "Cefalea editada HU-13" in c["hecho_prolog"] for c in kb_caso["hechos"]["casos"]
    )
    assert any(
        "Farmaco HU13 Editado" in m["hecho_prolog"] and "edad_min(18)" in m["hecho_prolog"]
        for m in kb_caso["hechos"]["medicamentos"]
    )
