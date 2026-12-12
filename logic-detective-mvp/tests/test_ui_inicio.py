from __future__ import annotations

import asyncio
from typing import Any

import httpx
import pytest
from fastapi.testclient import TestClient

from app.bitacora import gestor_bitacora
from app.prolog_engine import motor_prolog
from app.ui import (
    NOMBRE_APLICACION,
    STORAGE_KEY_CONSULTAS,
    UI_MOUNT_PATH,
    ApiConexionError,
    ApiConsultaClient,
    construir_catalogo_usuario,
    guardar_consulta_usuario,
    obtener_mapa_consultas,
)
from main import app


@pytest.fixture(autouse=True)
def reset_estado() -> None:
    motor_prolog.recargar()
    gestor_bitacora.limpiar()


def test_api_y_documentacion_se_conservan_con_interfaz_montada() -> None:
    with TestClient(app) as client:
        resp_root = client.get("/")
        assert resp_root.status_code == 200
        body_root = resp_root.json()
        assert body_root["nombre"] == NOMBRE_APLICACION
        assert body_root["documentacion"] == "/docs"
        assert body_root["interfaz"] == UI_MOUNT_PATH

        resp_docs = client.get("/docs")
        assert resp_docs.status_code == 200

        resp_health = client.get("/api/health")
        assert resp_health.status_code == 200
        assert resp_health.json()["status"] == "ok"

        resp_casos = client.get("/api/consulta/casos")
        assert resp_casos.status_code == 200
        assert resp_casos.json()["total"] >= 3

        resp_ui = client.get(f"{UI_MOUNT_PATH}/")
        assert resp_ui.status_code == 200
        assert "text/html" in resp_ui.headers["content-type"]
        assert NOMBRE_APLICACION in resp_ui.text


def test_catalogo_usuario_casos_reales_y_dinamicos() -> None:
    api_client = ApiConsultaClient(app)
    storage_usuario: dict[str, Any] = {}

    resultado = asyncio.run(construir_catalogo_usuario(api_client, storage_usuario))
    ids = {item.caso_id for item in resultado.items}
    assert {"caso_fiebre", "caso_digestivo", "caso_respiratorio"}.issubset(ids)
    assert all(item.estado_codigo == "sin_iniciar" for item in resultado.items)
    assert all(item.etiqueta_estado == "Sin iniciar" for item in resultado.items)
    assert all(item.etiqueta_accion == "Iniciar" for item in resultado.items)

    # Agregar un caso real mediante la API administrativa y verificar que aparece en el catálogo
    with TestClient(app) as client:
        resp_create = client.post(
            "/api/admin/casos",
            json={
                "caso_id": "caso_dinamico_hu10",
                "titulo": "Caso clínico dinámico HU-10",
                "dificultad": "basico",
                "motivo": "Caso agregado dinámicamente para verificar carga desde backend.",
            },
        )
        assert resp_create.status_code == 201

    resultado_actualizado = asyncio.run(
        construir_catalogo_usuario(api_client, storage_usuario)
    )
    caso_nuevo = next(
        (i for i in resultado_actualizado.items if i.caso_id == "caso_dinamico_hu10"),
        None,
    )
    assert caso_nuevo is not None
    assert caso_nuevo.titulo == "Caso clínico dinámico HU-10"
    assert caso_nuevo.etiqueta_estado == "Sin iniciar"
    assert caso_nuevo.etiqueta_accion == "Iniciar"


def test_ciclo_sesion_individual_iniciar_continuar_completar_y_aislamiento() -> None:
    api_client = ApiConsultaClient(app)
    storage_usuario_a: dict[str, Any] = {}
    storage_usuario_b: dict[str, Any] = {}

    # Usuario A inicia un caso real mediante POST /api/consulta/iniciar
    inicio_a = asyncio.run(
        api_client.iniciar_consulta("caso_fiebre", investigador="Dra. Ana")
    )
    consulta_id_a = inicio_a["consulta_id"]
    assert inicio_a["estado"] == "en_progreso"
    guardar_consulta_usuario(storage_usuario_a, "caso_fiebre", consulta_id_a)

    # Al recargar el catálogo para Usuario A, recupera la misma sesión como «En curso»
    cat_a = asyncio.run(construir_catalogo_usuario(api_client, storage_usuario_a))
    item_a = next(i for i in cat_a.items if i.caso_id == "caso_fiebre")
    assert item_a.consulta_id == consulta_id_a
    assert item_a.estado_codigo == "en_progreso"
    assert item_a.etiqueta_estado == "En curso"
    assert item_a.etiqueta_accion == "Continuar"

    # Usuario B no comparte estado con Usuario A y ve el mismo caso como «Sin iniciar»
    cat_b = asyncio.run(construir_catalogo_usuario(api_client, storage_usuario_b))
    item_b = next(i for i in cat_b.items if i.caso_id == "caso_fiebre")
    assert item_b.consulta_id is None
    assert item_b.estado_codigo == "sin_iniciar"
    assert item_b.etiqueta_estado == "Sin iniciar"
    assert item_b.etiqueta_accion == "Iniciar"

    # Completar la consulta en el backend y verificar estado «Completado» / «Ver resultado»
    with TestClient(app) as client:
        resp_diag = client.post(
            f"/api/consulta/{consulta_id_a}/diagnosticar",
            json={"diagnostico": "dengue", "observaciones": "Verificación HU-10"},
        )
        assert resp_diag.status_code == 200
        assert resp_diag.json()["estado"] == "completado"

    cat_a_fin = asyncio.run(construir_catalogo_usuario(api_client, storage_usuario_a))
    item_a_fin = next(i for i in cat_a_fin.items if i.caso_id == "caso_fiebre")
    assert item_a_fin.consulta_id == consulta_id_a
    assert item_a_fin.estado_codigo == "completado"
    assert item_a_fin.etiqueta_estado == "Completado"
    assert item_a_fin.etiqueta_accion == "Ver informe"
    assert "24 años" in item_a_fin.motivo
    assert "24 anos" not in item_a_fin.motivo


def test_limpieza_referencia_obsoleta_cuando_servidor_devuelve_404() -> None:
    api_client = ApiConsultaClient(app)
    storage_usuario: dict[str, Any] = {
        STORAGE_KEY_CONSULTAS: {"caso_fiebre": "cons_inexistente_404"}
    }

    resultado = asyncio.run(construir_catalogo_usuario(api_client, storage_usuario))
    item = next(i for i in resultado.items if i.caso_id == "caso_fiebre")
    assert item.estado_codigo == "sin_iniciar"
    assert item.etiqueta_estado == "Sin iniciar"
    assert item.consulta_id is None
    assert "caso_fiebre" not in obtener_mapa_consultas(storage_usuario)
    assert len(resultado.sesiones_limpiadas) == 1


def test_catalogo_vacio() -> None:
    def _handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/api/consulta/casos":
            return httpx.Response(200, json={"total": 0, "casos": []})
        return httpx.Response(404, json={"detail": "Not found"})

    api_client = ApiConsultaClient(app, transport=httpx.MockTransport(_handler))
    resultado = asyncio.run(construir_catalogo_usuario(api_client, {}))
    assert resultado.items == []
    assert resultado.advertencias_conexion == []


def test_error_conexion_en_catalogo_y_preservacion_en_error_estado() -> None:
    def _fail_all(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("Servidor no disponible", request=request)

    failing_client = ApiConsultaClient(app, transport=httpx.MockTransport(_fail_all))
    with pytest.raises(ApiConexionError):
        asyncio.run(construir_catalogo_usuario(failing_client, {}))

    # Error solo al consultar la sesión individual: debe conservar consulta_id y reportar advertencia
    def _fail_session_only(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/api/consulta/casos":
            return httpx.Response(
                200,
                json={
                    "total": 1,
                    "casos": [
                        {
                            "caso_id": "caso_fiebre",
                            "titulo": "Fiebre y dolor de cuerpo",
                            "dificultad": "intermedio",
                            "motivo": "Motivo de prueba",
                            "estado": "en_progreso",
                        }
                    ],
                },
            )
        raise httpx.ConnectError("Timeout al verificar sesión", request=request)

    storage_usuario: dict[str, Any] = {
        STORAGE_KEY_CONSULTAS: {"caso_fiebre": "cons_guardada_123"}
    }
    partial_client = ApiConsultaClient(
        app, transport=httpx.MockTransport(_fail_session_only)
    )
    resultado = asyncio.run(construir_catalogo_usuario(partial_client, storage_usuario))
    assert obtener_mapa_consultas(storage_usuario)["caso_fiebre"] == "cons_guardada_123"
    assert len(resultado.advertencias_conexion) == 1
    assert resultado.items[0].consulta_id == "cons_guardada_123"
    assert resultado.items[0].error_estado is not None
