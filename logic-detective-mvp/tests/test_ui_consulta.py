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
    ApiConexionError,
    ApiConsultaClient,
    guardar_consulta_usuario,
    obtener_mapa_consultas,
    ruta_interna_nicegui,
    url_consulta,
)
from app.ui_consulta import (
    cargar_estado_inicial_consulta,
    guardar_en_cache_consulta,
    obtener_cache_consulta,
    sincronizar_post_accion,
)
from main import app


@pytest.fixture(autouse=True)
def reset_estado() -> None:
    motor_prolog.recargar()
    gestor_bitacora.limpiar()


def test_normalizacion_rutas_y_habilitacion_hu11() -> None:
    assert VISTAS_HABILITADAS["inicio"] is True
    assert VISTAS_HABILITADAS["consulta"] is True
    assert VISTAS_HABILITADAS["informe"] is False
    assert VISTAS_HABILITADAS["admin"] is False

    assert url_consulta("cons_abc123") == "/ui/consulta/cons_abc123"
    assert ruta_interna_nicegui("/ui/consulta/cons_abc123") == "/consulta/cons_abc123"
    assert ruta_interna_nicegui("/ui/") == "/"
    assert ruta_interna_nicegui("/ui") == "/"


def test_ruta_ui_consulta_renderiza_sin_efectos_secundarios() -> None:
    with TestClient(app) as client:
        resp_inicio = client.post(
            "/api/consulta/iniciar",
            json={"caso_id": "caso_fiebre", "investigador": "Dra. Ana"},
        )
        assert resp_inicio.status_code == 201
        cid = resp_inicio.json()["consulta_id"]

        # Montar la página dos veces (carga inicial + recarga)
        resp_ui_1 = client.get(f"/ui/consulta/{cid}")
        assert resp_ui_1.status_code == 200
        assert "text/html" in resp_ui_1.headers["content-type"]
        assert "Fiebre y dolor de cuerpo" in resp_ui_1.text
        assert "Mateo Morales" in resp_ui_1.text

        resp_ui_2 = client.get(f"/ui/consulta/{cid}")
        assert resp_ui_2.status_code == 200

        # Verificar que ni la carga ni la recarga agregaron acciones, revelaron pruebas ni consumieron pistas
        bitacora = client.get(f"/api/consulta/{cid}/bitacora").json()
        assert bitacora["total_pasos"] == 1
        assert [b["accion"] for b in bitacora["bitacora"]] == ["iniciar_consulta"]

        pruebas = client.get(f"/api/consulta/{cid}/pruebas").json()["pruebas"]
        assert len(pruebas) >= 2
        assert all(p["solicitada"] is False and p["valor"] is None for p in pruebas)

        sesion = client.get(f"/api/consulta/{cid}").json()["sesion"]
        assert sesion["pistas_reveladas"] == []
        assert sesion["evidencias_descubiertas"] == []
        assert sesion["declaraciones_descubiertas"] == []
        assert sesion["antecedentes_descubiertos"] == []

        # Consulta inexistente muestra pantalla amigable
        resp_404_ui = client.get("/ui/consulta/cons_inexistente_hu11")
        assert resp_404_ui.status_code == 200
        assert "Consulta no encontrada" in resp_404_ui.text


def test_revelacion_progresiva_bitacora_y_reanudacion_misma_consulta() -> None:
    api_client = ApiConsultaClient(app)
    storage_usuario: dict[str, Any] = {}

    inicio = asyncio.run(
        api_client.iniciar_consulta("caso_fiebre", investigador="Dr. House")
    )
    cid = inicio["consulta_id"]
    guardar_consulta_usuario(storage_usuario, "caso_fiebre", cid)

    # 1. Carga inicial solo lectura: hallazgos ocultos y 1 paso en bitácora
    estado_0 = asyncio.run(
        cargar_estado_inicial_consulta(api_client, cid, storage_usuario)
    )
    assert estado_0.no_encontrada is False
    assert estado_0.caso["caso_id"] == "caso_fiebre"
    assert estado_0.paciente["nombre"] == "Mateo Morales"
    assert len(estado_0.enfermedades_candidatas) == 4
    assert len(estado_0.bitacora) == 1
    assert all(p["solicitada"] is False and p["valor"] is None for p in estado_0.pruebas)
    assert estado_0.pistas_reveladas == []

    # 2. Interrogar solo al paciente y sincronizar bitácora
    res_pac = asyncio.run(api_client.interrogar(cid, emisor="paciente"))
    assert res_pac["emisor"] == "paciente"
    assert all(d["emisor"] == "paciente" for d in res_pac["declaraciones"])
    guardar_en_cache_consulta(
        storage_usuario, cid, "declaraciones_paciente", res_pac["declaraciones"]
    )
    sync_1 = asyncio.run(sincronizar_post_accion(api_client, cid))
    assert len(sync_1["bitacora"]) == 2
    assert sync_1["bitacora"][-1]["accion"] == "interrogar_paciente"

    # 3. Interrogar al familiar, examinar síntomas, signos y antecedentes
    res_fam = asyncio.run(api_client.interrogar(cid, emisor="familiar"))
    assert all(d["emisor"] == "familiar" for d in res_fam["declaraciones"])
    guardar_en_cache_consulta(
        storage_usuario, cid, "declaraciones_familiar", res_fam["declaraciones"]
    )

    res_sint = asyncio.run(api_client.examinar_sintomas(cid))
    assert res_sint["total"] >= 1
    guardar_en_cache_consulta(storage_usuario, cid, "sintomas", res_sint["sintomas"])

    res_sig = asyncio.run(api_client.revisar_signos(cid))
    assert res_sig["total"] >= 1
    guardar_en_cache_consulta(storage_usuario, cid, "signos", res_sig["signos"])

    res_ant = asyncio.run(api_client.revisar_antecedentes(cid))
    assert res_ant["total"] >= 1
    guardar_en_cache_consulta(
        storage_usuario, cid, "antecedentes", res_ant["antecedentes"]
    )

    # 4. Solicitar únicamente una prueba individual
    res_prueba = asyncio.run(api_client.solicitar_prueba(cid, "prueba_ns1_dengue"))
    assert res_prueba["resultados"][0]["evidencia_id"] == "prueba_ns1_dengue"
    assert res_prueba["resultados"][0]["valor"] == "positivo"

    sync_prueba = asyncio.run(
        sincronizar_post_accion(api_client, cid, incluir_pruebas=True)
    )
    assert sync_prueba["pruebas"] is not None
    ns1 = next(p for p in sync_prueba["pruebas"] if p["prueba_id"] == "prueba_ns1_dengue")
    otras = [p for p in sync_prueba["pruebas"] if p["prueba_id"] != "prueba_ns1_dengue"]
    assert ns1["solicitada"] is True and ns1["valor"] == "positivo"
    assert all(p["solicitada"] is False and p["valor"] is None for p in otras)

    # 5. Línea temporal, contradicciones, pista y análisis lógico
    res_lt = asyncio.run(api_client.obtener_linea_temporal(cid))
    assert res_lt["total_eventos"] >= 1

    res_cont = asyncio.run(api_client.revisar_contradicciones(cid))
    assert res_cont["total"] >= 1
    assert "entre_declaraciones" in res_cont and "con_evidencias" in res_cont

    res_pista = asyncio.run(api_client.pedir_pista(cid))
    assert res_pista["pista"]["orden"] == 1
    assert res_pista["pistas_usadas"] == 1
    assert res_pista["pistas_restantes"] >= 1

    res_analisis = asyncio.run(api_client.analizar_sesion(cid))
    assert "progreso_investigacion" in res_analisis
    assert len(res_analisis["analisis"]["probabilidades"]) == 4

    sync_final = asyncio.run(sincronizar_post_accion(api_client, cid))
    pasos_antes_recarga = len(sync_final["bitacora"])
    assert pasos_antes_recarga == 11

    # 6. Reanudar / recargar la misma consulta: NO repite acciones, NO pide pruebas ni consume pistas
    reanudada = asyncio.run(
        cargar_estado_inicial_consulta(api_client, cid, storage_usuario)
    )
    assert reanudada.no_encontrada is False
    assert len(reanudada.bitacora) == pasos_antes_recarga
    assert len(reanudada.pistas_reveladas) == 1
    assert reanudada.pistas_reveladas[0]["orden"] == 1
    ns1_rec = next(p for p in reanudada.pruebas if p["prueba_id"] == "prueba_ns1_dengue")
    otras_rec = [p for p in reanudada.pruebas if p["prueba_id"] != "prueba_ns1_dengue"]
    assert ns1_rec["solicitada"] is True and ns1_rec["valor"] == "positivo"
    assert all(p["solicitada"] is False and p["valor"] is None for p in otras_rec)
    assert "declaraciones_paciente" in reanudada.cache_recuperado
    assert "sintomas" in reanudada.cache_recuperado


def test_consulta_inexistente_limpia_storage_y_error_conexion_conserva_referencia() -> None:
    api_client = ApiConsultaClient(app)
    storage_usuario: dict[str, Any] = {
        STORAGE_KEY_CONSULTAS: {"caso_fiebre": "cons_obsoleta_999"}
    }
    guardar_en_cache_consulta(
        storage_usuario, "cons_obsoleta_999", "sintomas", [{"evidencia_id": "x"}]
    )

    res_404 = asyncio.run(
        cargar_estado_inicial_consulta(api_client, "cons_obsoleta_999", storage_usuario)
    )
    assert res_404.no_encontrada is True
    assert "caso_fiebre" not in obtener_mapa_consultas(storage_usuario)
    assert obtener_cache_consulta(storage_usuario, "cons_obsoleta_999") == {}

    # Error de conexión conserva la referencia intacta
    def _fail(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("Sin conexión", request=request)

    storage_con_error: dict[str, Any] = {
        STORAGE_KEY_CONSULTAS: {"caso_fiebre": "cons_activa_123"}
    }
    failing_client = ApiConsultaClient(app, transport=httpx.MockTransport(_fail))
    with pytest.raises(ApiConexionError):
        asyncio.run(
            cargar_estado_inicial_consulta(
                failing_client, "cons_activa_123", storage_con_error
            )
        )
    assert obtener_mapa_consultas(storage_con_error)["caso_fiebre"] == "cons_activa_123"
