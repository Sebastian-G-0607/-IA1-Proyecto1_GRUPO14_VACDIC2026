from __future__ import annotations

import asyncio
from typing import Any

import httpx
import pytest
from fastapi.testclient import TestClient

from app.bitacora import gestor_bitacora
from app.prolog_engine import motor_prolog
from app.ui import (
    STORAGE_KEY_CONSULTAS,
    VISTAS_HABILITADAS,
    ApiConsultaClient,
    construir_catalogo_usuario,
    guardar_consulta_usuario,
    obtener_mapa_consultas,
    ruta_interna_nicegui,
    url_informe,
)
from app.ui_informe import (
    cargar_informe_consulta,
    enviar_diagnostico_seguro,
    generar_informe_html,
    nombre_archivo_informe,
)
from main import app


@pytest.fixture(autouse=True)
def reset_estado() -> None:
    motor_prolog.recargar()
    gestor_bitacora.limpiar()


def test_ruta_informe_habilitada_y_estados_pendiente_404_y_ok() -> None:
    assert VISTAS_HABILITADAS["informe"] is True
    assert VISTAS_HABILITADAS["admin"] is False
    assert url_informe("cons_abc") == "/ui/consulta/cons_abc/informe"
    assert ruta_interna_nicegui("/ui/consulta/cons_abc/informe") == "/consulta/cons_abc/informe"

    with TestClient(app) as client:
        cid = client.post(
            "/api/consulta/iniciar",
            json={"caso_id": "caso_fiebre", "investigador": "Dra. Ana"},
        ).json()["consulta_id"]

        # Informe todavía pendiente (409 en API -> pantalla amigable con vuelta a investigación)
        resp_pend = client.get(f"/ui/consulta/{cid}/informe")
        assert resp_pend.status_code == 200
        assert "Informe todavía pendiente" in resp_pend.text

        # Consulta inexistente (404 en API -> pantalla amigable con vuelta a Inicio)
        resp_404 = client.get("/ui/consulta/cons_inexistente_hu12/informe")
        assert resp_404.status_code == 200
        assert "Consulta no encontrada" in resp_404.text

        # Emitir diagnóstico y verificar vista completa del informe
        resp_diag = client.post(
            f"/api/consulta/{cid}/diagnosticar",
            json={"diagnostico": "dengue", "observaciones": "Controlar plaquetas."},
        )
        assert resp_diag.status_code == 200

        resp_ok = client.get(f"/ui/consulta/{cid}/informe")
        assert resp_ok.status_code == 200
        assert "Fiebre y dolor de cuerpo" in resp_ok.text
        assert "Mateo Morales" in resp_ok.text
        assert "Evaluación del investigador" in resp_ok.text
        assert "Conclusión según evidencia descubierta en la sesión" in resp_ok.text
        assert "Conclusión según el caso completo (Prolog)" in resp_ok.text
        assert "Recomendación farmacológica" in resp_ok.text
        assert "Bitácora del caso" in resp_ok.text
        assert "Simulación académica" in resp_ok.text


def test_envio_diagnostico_reapertura_solo_lectura_y_estado_completado_en_inicio() -> None:
    api_client = ApiConsultaClient(app)
    storage_usuario: dict[str, Any] = {}

    cid = asyncio.run(
        api_client.iniciar_consulta("caso_fiebre", investigador="Dr. House")
    )["consulta_id"]
    guardar_consulta_usuario(storage_usuario, "caso_fiebre", cid)

    # Descubrir evidencia suficiente antes de emitir el diagnóstico
    asyncio.run(api_client.examinar_sintomas(cid))
    asyncio.run(api_client.revisar_signos(cid))
    asyncio.run(api_client.solicitar_prueba(cid, "prueba_ns1_dengue"))

    envio = asyncio.run(
        enviar_diagnostico_seguro(
            api_client,
            cid,
            diagnostico="dengue",
            observaciones="Evitar AINEs y vigilar signos de alarma.",
        )
    )
    assert envio.estado == "enviado"
    assert envio.informe is not None
    assert envio.informe["estado"] == "completado"
    assert envio.informe["evaluacion_investigador"]["acierto_diagnostico"] is True
    assert envio.informe["evaluacion_investigador"]["evidencia_suficiente"] is True
    assert (
        envio.informe["evaluacion_investigador"]["observaciones"]
        == "Evitar AINEs y vigilar signos de alarma."
    )

    pasos_tras_envio = len(asyncio.run(api_client.obtener_bitacora(cid))["bitacora"])

    # Abrir y recargar el informe dos veces: lectura pura, NO vuelve a emitir diagnóstico
    carga_1 = asyncio.run(cargar_informe_consulta(api_client, cid, storage_usuario))
    carga_2 = asyncio.run(cargar_informe_consulta(api_client, cid, storage_usuario))
    assert carga_1.estado == "ok" and carga_2.estado == "ok"
    assert carga_1.informe is not None and carga_1.informe["consulta_id"] == cid

    pasos_tras_recargas = len(asyncio.run(api_client.obtener_bitacora(cid))["bitacora"])
    assert pasos_tras_recargas == pasos_tras_envio

    # En la vista de Inicio (HU-10), el caso aparece como «Completado» / «Ver resultado»
    catalogo = asyncio.run(construir_catalogo_usuario(api_client, storage_usuario))
    item = next(i for i in catalogo.items if i.caso_id == "caso_fiebre")
    assert item.consulta_id == cid
    assert item.estado_codigo == "completado"
    assert item.etiqueta_estado == "Completado"
    assert item.etiqueta_accion == "Ver resultado"


def test_perdida_conexion_en_post_verifica_estado_sin_reintentar_post() -> None:
    # Caso A: POST falla por red, pero el servidor sí procesó el informe (GET /informe -> 200)
    post_count_a = 0

    def _handler_a(request: httpx.Request) -> httpx.Response:
        nonlocal post_count_a
        if request.method == "POST" and request.url.path.endswith("/diagnosticar"):
            post_count_a += 1
            raise httpx.ConnectError("Conexión interrumpida", request=request)
        if request.method == "GET" and request.url.path.endswith("/informe"):
            return httpx.Response(
                200,
                json={"consulta_id": "cons_a", "estado": "completado"},
            )
        return httpx.Response(404)

    client_a = ApiConsultaClient(app, transport=httpx.MockTransport(_handler_a))
    res_a = asyncio.run(enviar_diagnostico_seguro(client_a, "cons_a", "dengue"))
    assert post_count_a == 1
    assert res_a.estado == "ya_completado"
    assert res_a.informe is not None

    # Caso B: POST falla por red y GET /informe devuelve 409 (el servidor NO lo procesó)
    post_count_b = 0

    def _handler_b(request: httpx.Request) -> httpx.Response:
        nonlocal post_count_b
        if request.method == "POST" and request.url.path.endswith("/diagnosticar"):
            post_count_b += 1
            raise httpx.ConnectError("Conexión interrumpida", request=request)
        if request.method == "GET" and request.url.path.endswith("/informe"):
            return httpx.Response(
                409,
                json={"detail": "El informe final aún no está disponible."},
            )
        return httpx.Response(404)

    client_b = ApiConsultaClient(app, transport=httpx.MockTransport(_handler_b))
    res_b = asyncio.run(enviar_diagnostico_seguro(client_b, "cons_b", "dengue"))
    assert post_count_b == 1
    assert res_b.estado == "no_procesado"

    # Caso C: Red completamente caída tanto en POST como en las verificaciones de lectura
    post_count_c = 0

    def _handler_c(request: httpx.Request) -> httpx.Response:
        nonlocal post_count_c
        if request.method == "POST":
            post_count_c += 1
        raise httpx.ConnectError("Sin red", request=request)

    client_c = ApiConsultaClient(app, transport=httpx.MockTransport(_handler_c))
    res_c = asyncio.run(enviar_diagnostico_seguro(client_c, "cons_c", "dengue"))
    assert post_count_c == 1
    assert res_c.estado == "incierto"


def test_copia_html_descargable_corresponde_al_caso_y_escapa_observaciones() -> None:
    api_client = ApiConsultaClient(app)
    cid = asyncio.run(
        api_client.iniciar_consulta("caso_respiratorio", investigador="Dra. Vega")
    )["consulta_id"]
    asyncio.run(api_client.examinar_sintomas(cid))
    asyncio.run(api_client.revisar_signos(cid))
    asyncio.run(api_client.revisar_antecedentes(cid))

    envio = asyncio.run(
        enviar_diagnostico_seguro(
            api_client,
            cid,
            diagnostico="sinusitis",
            observaciones="Alergia a penicilina <script>alert(1)</script>",
        )
    )
    assert envio.estado == "enviado" and envio.informe is not None

    nombre_archivo = nombre_archivo_informe(envio.informe, cid)
    assert nombre_archivo == f"informe_caso_respiratorio_{cid}.html"

    html_doc = generar_informe_html(envio.informe)
    assert "Problema respiratorio" in html_doc
    assert "Roberto Castillo" in html_doc
    assert cid in html_doc
    assert "Simulación académica" in html_doc
    assert "Puntaje del motor académico" in html_doc
    assert "azitromicina" in html_doc.lower()
    assert "amoxicilina" in html_doc.lower()
    assert "<script>alert(1)</script>" not in html_doc
    assert "&lt;script&gt;alert(1)&lt;/script&gt;" in html_doc


def test_carga_informe_404_limpia_referencia_obsoleta() -> None:
    api_client = ApiConsultaClient(app)
    storage: dict[str, Any] = {
        STORAGE_KEY_CONSULTAS: {"caso_fiebre": "cons_desaparecida_404"}
    }
    res = asyncio.run(
        cargar_informe_consulta(api_client, "cons_desaparecida_404", storage)
    )
    assert res.estado == "no_encontrada"
    assert "caso_fiebre" not in obtener_mapa_consultas(storage)
