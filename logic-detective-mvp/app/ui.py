from __future__ import annotations

import os
from collections.abc import Callable, MutableMapping
from dataclasses import dataclass, field
from typing import Any

import httpx
from fastapi import FastAPI
from nicegui import app as nicegui_app
from nicegui import ui

NOMBRE_APLICACION = "Logic Detective: Diagnóstico y Farmacia"
SUBTITULO_ACADEMICO = "Sistema Experto Simbólico · Inteligencia Artificial · SWI-Prolog"
DESCRIPCION_APLICACION = (
    "Juego académico de investigación clínica y razonamiento farmacológico basado en "
    "lógica simbólica. Investigá síntomas, signos, antecedentes y declaraciones, detectá "
    "contradicciones, formulá un diagnóstico fundamentado y verificá tratamientos seguros "
    "con inferencia en tiempo real sobre SWI-Prolog."
)

UI_MOUNT_PATH = "/ui"
RUTA_INICIO = f"{UI_MOUNT_PATH}/"
RUTA_CONSULTA_TEMPLATE = f"{UI_MOUNT_PATH}/consulta/{{consulta_id}}"
RUTA_INFORME_TEMPLATE = f"{UI_MOUNT_PATH}/consulta/{{consulta_id}}/informe"
RUTA_ADMIN = f"{UI_MOUNT_PATH}/admin"

STORAGE_KEY_CONSULTAS = "consultas_por_caso"
STORAGE_KEY_INVESTIGADOR = "investigador"
INVESTIGADOR_POR_DEFECTO = "medico_investigador"

VISTAS_HABILITADAS: dict[str, bool] = {
    "inicio": True,
    "consulta": True,   # Implementada en HU-11 (issue #11)
    "informe": True,    # Implementada en HU-12 (issue #12)
    "admin": True,      # Implementada en HU-13 (issue #13)
}

ESTADOS_UI: dict[str, dict[str, str]] = {
    "sin_iniciar": {
        "etiqueta": "Sin iniciar",
        "accion": "Iniciar",
        "icono": "play_arrow",
        "badge_classes": "bg-slate-100 text-slate-700 border border-slate-200",
        "btn_color": "teal-8",
        "dot_color": "bg-slate-400",
    },
    "en_progreso": {
        "etiqueta": "En curso",
        "accion": "Continuar",
        "icono": "arrow_forward",
        "badge_classes": "bg-amber-50 text-amber-800 border border-amber-200",
        "btn_color": "amber-9",
        "dot_color": "bg-amber-500",
    },
    "completado": {
        "etiqueta": "Completado",
        "accion": "Ver resultado",
        "icono": "assignment_turned_in",
        "badge_classes": "bg-emerald-50 text-emerald-800 border border-emerald-200",
        "btn_color": "green-8",
        "dot_color": "bg-emerald-500",
    },
}

DIFICULTAD_UI: dict[str, tuple[str, str]] = {
    "basico": ("Básico", "bg-sky-50 text-sky-800 border border-sky-200"),
    "intermedio": ("Intermedio", "bg-indigo-50 text-indigo-800 border border-indigo-200"),
    "avanzado": ("Avanzado", "bg-rose-50 text-rose-800 border border-rose-200"),
}


class ApiError(RuntimeError):
    """Error base al consumir la API de Logic Detective."""


class ApiConexionError(ApiError):
    """Error de red, timeout o indisponibilidad de conexión con la API."""


class ApiRespuestaError(ApiError):
    """Error HTTP inesperado devuelto por el backend."""

    def __init__(self, status_code: int, detail: str) -> None:
        self.status_code = status_code
        self.detail = detail
        super().__init__(f"Error HTTP {status_code}: {detail}")


class ApiNoEncontradoError(ApiRespuestaError):
    """Error HTTP 404 cuando la consulta o recurso ya no existe en el backend."""

    def __init__(self, detail: str) -> None:
        super().__init__(404, detail)


class ApiConflictoError(ApiRespuestaError):
    """Error HTTP 409 cuando el recurso aún no está disponible (p. ej., informe pendiente)."""

    def __init__(self, detail: str) -> None:
        super().__init__(409, detail)


@dataclass
class CasoVistaItem:
    caso_id: str
    titulo: str
    dificultad: str
    motivo: str
    estado_codigo: str = "sin_iniciar"
    consulta_id: str | None = None
    sesion: dict[str, Any] | None = None
    error_estado: str | None = None

    @property
    def etiqueta_estado(self) -> str:
        return ESTADOS_UI.get(self.estado_codigo, ESTADOS_UI["sin_iniciar"])["etiqueta"]

    @property
    def etiqueta_accion(self) -> str:
        return ESTADOS_UI.get(self.estado_codigo, ESTADOS_UI["sin_iniciar"])["accion"]


@dataclass
class CatalogoUsuarioResult:
    items: list[CasoVistaItem] = field(default_factory=list)
    sesiones_limpiadas: list[str] = field(default_factory=list)
    advertencias_conexion: list[str] = field(default_factory=list)


def url_consulta(consulta_id: str) -> str:
    return RUTA_CONSULTA_TEMPLATE.format(consulta_id=consulta_id)


def url_informe(consulta_id: str) -> str:
    return RUTA_INFORME_TEMPLATE.format(consulta_id=consulta_id)


def url_admin() -> str:
    return RUTA_ADMIN


def ruta_interna_nicegui(destino: str) -> str:
    """Convierte una ruta pública bajo /ui en la ruta interna relativa al mount_path de NiceGUI.

    NiceGUI antepone automáticamente `options.prefix` (`/ui`) al ejecutar `ui.navigate.to(...)`
    cuando el destino comienza con `/`. Normalizar aquí evita duplicar `/ui/ui/...`.
    """
    prefijo = UI_MOUNT_PATH.rstrip("/")
    if not prefijo:
        return destino or "/"
    if destino == prefijo or destino == f"{prefijo}/":
        return "/"
    if destino.startswith(f"{prefijo}/"):
        return destino[len(prefijo):]
    return destino or "/"


def normalizar_estado_sesion(estado_backend: str | None) -> str:
    if estado_backend == "en_progreso":
        return "en_progreso"
    if estado_backend == "completado":
        return "completado"
    return "sin_iniciar"


def obtener_mapa_consultas(user_storage: MutableMapping[str, Any]) -> dict[str, str]:
    raw = user_storage.get(STORAGE_KEY_CONSULTAS)
    if not isinstance(raw, dict):
        return {}
    return {
        str(k): str(v)
        for k, v in raw.items()
        if isinstance(k, str) and isinstance(v, str) and k.strip() and v.strip()
    }


def guardar_consulta_usuario(
    user_storage: MutableMapping[str, Any], caso_id: str, consulta_id: str
) -> dict[str, str]:
    mapa = obtener_mapa_consultas(user_storage)
    mapa[caso_id] = consulta_id
    user_storage[STORAGE_KEY_CONSULTAS] = mapa
    return mapa


def eliminar_consulta_usuario(
    user_storage: MutableMapping[str, Any], caso_id: str
) -> dict[str, str]:
    mapa = obtener_mapa_consultas(user_storage)
    if caso_id in mapa:
        del mapa[caso_id]
        user_storage[STORAGE_KEY_CONSULTAS] = mapa
    return mapa


def _extraer_detalle_error(response: httpx.Response) -> str:
    try:
        data = response.json()
        if isinstance(data, dict) and data.get("detail") is not None:
            detail = data["detail"]
            if isinstance(detail, list):
                partes: list[str] = []
                for err in detail:
                    if isinstance(err, dict):
                        loc = ".".join(
                            str(p) for p in (err.get("loc") or []) if p != "body"
                        )
                        msg = str(err.get("msg") or err)
                        partes.append(f"{loc}: {msg}" if loc else msg)
                    else:
                        partes.append(str(err))
                if partes:
                    return "; ".join(partes)
            return str(detail)
    except Exception:
        pass
    texto = response.text.strip()
    return texto or response.reason_phrase or "Error desconocido en el servidor."


class ApiConsultaClient:
    """Cliente HTTP asíncrono para consumir los endpoints reales de /api/consulta."""

    def __init__(
        self,
        fastapi_app: FastAPI,
        *,
        base_url: str | None = None,
        transport: httpx.AsyncBaseTransport | None = None,
        timeout: float = 10.0,
    ) -> None:
        self._fastapi_app = fastapi_app
        env_url = os.getenv("LOGIC_DETECTIVE_API_BASE_URL", "").strip()
        self._base_url = (base_url or env_url).rstrip("/") or None
        self._custom_transport = transport
        self._timeout = timeout

    def _crear_cliente(self) -> httpx.AsyncClient:
        if self._custom_transport is not None:
            return httpx.AsyncClient(
                transport=self._custom_transport,
                base_url=self._base_url or "http://logic-detective.local",
                timeout=self._timeout,
            )
        if self._base_url:
            return httpx.AsyncClient(
                base_url=self._base_url,
                timeout=self._timeout,
            )
        return httpx.AsyncClient(
            transport=httpx.ASGITransport(app=self._fastapi_app),
            base_url="http://logic-detective.local",
            timeout=self._timeout,
        )

    async def _solicitar(
        self,
        method: str,
        path: str,
        *,
        params: dict[str, Any] | None = None,
        json_body: dict[str, Any] | None = None,
    ) -> httpx.Response:
        try:
            async with self._crear_cliente() as client:
                return await client.request(
                    method, path, params=params, json=json_body
                )
        except httpx.RequestError as exc:
            raise ApiConexionError(
                "No se pudo establecer conexión con la API de Logic Detective. "
                "Verificá que el servidor esté disponible e intentá nuevamente."
            ) from exc

    @staticmethod
    def _parsear_json_dict(
        resp: httpx.Response, mensaje_invalido: str
    ) -> dict[str, Any]:
        try:
            data = resp.json()
        except Exception as exc:
            raise ApiRespuestaError(resp.status_code, mensaje_invalido) from exc
        if not isinstance(data, dict):
            raise ApiRespuestaError(resp.status_code, mensaje_invalido)
        return data

    @staticmethod
    def _verificar_respuesta_ok(
        resp: httpx.Response, *, codigos_ok: tuple[int, ...] = (200,)
    ) -> None:
        if resp.status_code == 404:
            raise ApiNoEncontradoError(_extraer_detalle_error(resp))
        if resp.status_code == 409:
            raise ApiConflictoError(_extraer_detalle_error(resp))
        if resp.status_code not in codigos_ok:
            raise ApiRespuestaError(resp.status_code, _extraer_detalle_error(resp))

    async def listar_casos(self) -> list[dict[str, Any]]:
        resp = await self._solicitar("GET", "/api/consulta/casos")
        if resp.status_code != 200:
            raise ApiRespuestaError(resp.status_code, _extraer_detalle_error(resp))
        try:
            data = resp.json()
        except Exception as exc:
            raise ApiRespuestaError(
                resp.status_code, "La respuesta del catálogo de casos no es JSON válido."
            ) from exc
        casos = data.get("casos", [])
        if not isinstance(casos, list):
            raise ApiRespuestaError(
                resp.status_code, "El formato del catálogo de casos es inválido."
            )
        return casos

    async def iniciar_consulta(
        self, caso_id: str, investigador: str = INVESTIGADOR_POR_DEFECTO
    ) -> dict[str, Any]:
        nombre_inv = (investigador or "").strip() or INVESTIGADOR_POR_DEFECTO
        resp = await self._solicitar(
            "POST",
            "/api/consulta/iniciar",
            json_body={"caso_id": caso_id, "investigador": nombre_inv},
        )
        if resp.status_code not in (200, 201):
            raise ApiRespuestaError(resp.status_code, _extraer_detalle_error(resp))
        try:
            data = resp.json()
        except Exception as exc:
            raise ApiRespuestaError(
                resp.status_code, "La respuesta al iniciar la consulta no es JSON válido."
            ) from exc
        if not isinstance(data, dict) or not data.get("consulta_id"):
            raise ApiRespuestaError(
                resp.status_code, "El servidor no devolvió un consulta_id válido."
            )
        return data

    async def obtener_estado_consulta(self, consulta_id: str) -> dict[str, Any] | None:
        resp = await self._solicitar("GET", f"/api/consulta/{consulta_id}")
        if resp.status_code == 404:
            return None
        if resp.status_code != 200:
            raise ApiRespuestaError(resp.status_code, _extraer_detalle_error(resp))
        try:
            data = resp.json()
        except Exception as exc:
            raise ApiRespuestaError(
                resp.status_code, "La respuesta del estado de la consulta no es JSON válido."
            ) from exc
        if not isinstance(data, dict) or not isinstance(data.get("sesion"), dict):
            raise ApiRespuestaError(
                resp.status_code, "El formato del estado de la consulta es inválido."
            )
        return data

    # --- Endpoints de solo lectura para la vista de consulta (HU-11) ---

    async def listar_pruebas(
        self, consulta_id: str, *, incluir_resultados: bool = False
    ) -> dict[str, Any]:
        resp = await self._solicitar(
            "GET",
            f"/api/consulta/{consulta_id}/pruebas",
            params={"incluir_resultados": str(incluir_resultados).lower()},
        )
        self._verificar_respuesta_ok(resp)
        data = self._parsear_json_dict(
            resp, "La respuesta del listado de pruebas no es JSON válido."
        )
        if not isinstance(data.get("pruebas"), list):
            raise ApiRespuestaError(
                resp.status_code, "El formato del listado de pruebas es inválido."
            )
        return data

    async def obtener_bitacora(self, consulta_id: str) -> dict[str, Any]:
        resp = await self._solicitar("GET", f"/api/consulta/{consulta_id}/bitacora")
        self._verificar_respuesta_ok(resp)
        data = self._parsear_json_dict(
            resp, "La respuesta de la bitácora no es JSON válido."
        )
        if not isinstance(data.get("bitacora"), list):
            raise ApiRespuestaError(
                resp.status_code, "El formato de la bitácora es inválido."
            )
        return data

    # --- Endpoints de investigación progresiva (registran acciones en backend) ---

    async def interrogar(
        self, consulta_id: str, *, emisor: str | None = None
    ) -> dict[str, Any]:
        params = {"emisor": emisor} if emisor else None
        resp = await self._solicitar(
            "GET", f"/api/consulta/{consulta_id}/interrogar", params=params
        )
        self._verificar_respuesta_ok(resp)
        return self._parsear_json_dict(
            resp, "La respuesta del interrogatorio no es JSON válido."
        )

    async def examinar_sintomas(self, consulta_id: str) -> dict[str, Any]:
        resp = await self._solicitar("GET", f"/api/consulta/{consulta_id}/sintomas")
        self._verificar_respuesta_ok(resp)
        return self._parsear_json_dict(
            resp, "La respuesta de síntomas no es JSON válido."
        )

    async def revisar_signos(self, consulta_id: str) -> dict[str, Any]:
        resp = await self._solicitar("GET", f"/api/consulta/{consulta_id}/signos")
        self._verificar_respuesta_ok(resp)
        return self._parsear_json_dict(
            resp, "La respuesta de signos clínicos no es JSON válido."
        )

    async def revisar_antecedentes(self, consulta_id: str) -> dict[str, Any]:
        resp = await self._solicitar(
            "GET", f"/api/consulta/{consulta_id}/antecedentes"
        )
        self._verificar_respuesta_ok(resp)
        return self._parsear_json_dict(
            resp, "La respuesta de antecedentes no es JSON válido."
        )

    async def solicitar_prueba(
        self, consulta_id: str, prueba_id: str
    ) -> dict[str, Any]:
        resp = await self._solicitar(
            "POST",
            f"/api/consulta/{consulta_id}/pruebas",
            json_body={"prueba_id": prueba_id},
        )
        self._verificar_respuesta_ok(resp)
        return self._parsear_json_dict(
            resp, "La respuesta de solicitud de prueba no es JSON válido."
        )

    async def obtener_linea_temporal(self, consulta_id: str) -> dict[str, Any]:
        resp = await self._solicitar(
            "GET", f"/api/consulta/{consulta_id}/linea-temporal"
        )
        self._verificar_respuesta_ok(resp)
        return self._parsear_json_dict(
            resp, "La respuesta de la línea temporal no es JSON válido."
        )

    async def pedir_pista(self, consulta_id: str) -> dict[str, Any]:
        resp = await self._solicitar("POST", f"/api/consulta/{consulta_id}/pista")
        self._verificar_respuesta_ok(resp)
        return self._parsear_json_dict(
            resp, "La respuesta de pistas no es JSON válido."
        )

    async def revisar_contradicciones(self, consulta_id: str) -> dict[str, Any]:
        resp = await self._solicitar(
            "GET", f"/api/consulta/{consulta_id}/contradicciones"
        )
        self._verificar_respuesta_ok(resp)
        return self._parsear_json_dict(
            resp, "La respuesta de contradicciones no es JSON válido."
        )

    async def analizar_sesion(self, consulta_id: str) -> dict[str, Any]:
        resp = await self._solicitar("GET", f"/api/consulta/{consulta_id}/analisis")
        self._verificar_respuesta_ok(resp)
        return self._parsear_json_dict(
            resp, "La respuesta del análisis de sesión no es JSON válido."
        )

    # --- Endpoints de diagnóstico e informe final (HU-12) ---

    async def emitir_diagnostico(
        self,
        consulta_id: str,
        diagnostico: str,
        observaciones: str | None = None,
    ) -> dict[str, Any]:
        obs_limpia = (observaciones or "").strip() or None
        payload: dict[str, Any] = {
            "diagnostico": diagnostico,
            "observaciones": obs_limpia,
        }
        resp = await self._solicitar(
            "POST",
            f"/api/consulta/{consulta_id}/diagnosticar",
            json_body=payload,
        )
        self._verificar_respuesta_ok(resp, codigos_ok=(200,))
        return self._parsear_json_dict(
            resp, "La respuesta al emitir el diagnóstico no es JSON válido."
        )

    async def obtener_informe(self, consulta_id: str) -> dict[str, Any]:
        resp = await self._solicitar("GET", f"/api/consulta/{consulta_id}/informe")
        self._verificar_respuesta_ok(resp, codigos_ok=(200,))
        return self._parsear_json_dict(
            resp, "La respuesta del informe final no es JSON válido."
        )


async def construir_catalogo_usuario(
    api_client: ApiConsultaClient,
    user_storage: MutableMapping[str, Any],
) -> CatalogoUsuarioResult:
    """Carga casos reales desde la API y reconcilia el estado por usuario con consulta_id."""
    casos_raw = await api_client.listar_casos()
    mapa_actual = obtener_mapa_consultas(user_storage)
    mapa_actualizado = dict(mapa_actual)
    hubo_cambios_storage = False

    resultado = CatalogoUsuarioResult()

    for caso in casos_raw:
        caso_id = str(caso.get("caso_id", "")).strip()
        if not caso_id:
            continue
        titulo = str(caso.get("titulo") or caso_id)
        dificultad = str(caso.get("dificultad") or "intermedio")
        motivo = str(caso.get("motivo") or "Sin descripción clínica disponible.")

        consulta_guardada = mapa_actualizado.get(caso_id)
        if not consulta_guardada:
            resultado.items.append(
                CasoVistaItem(
                    caso_id=caso_id,
                    titulo=titulo,
                    dificultad=dificultad,
                    motivo=motivo,
                    estado_codigo="sin_iniciar",
                )
            )
            continue

        try:
            estado_data = await api_client.obtener_estado_consulta(consulta_guardada)
        except ApiError as exc:
            # No se elimina la referencia porque no se confirmó inexistencia (404).
            resultado.advertencias_conexion.append(
                f"No se pudo verificar la sesión '{consulta_guardada}' de «{titulo}»: {exc}"
            )
            resultado.items.append(
                CasoVistaItem(
                    caso_id=caso_id,
                    titulo=titulo,
                    dificultad=dificultad,
                    motivo=motivo,
                    estado_codigo="en_progreso",
                    consulta_id=consulta_guardada,
                    error_estado=str(exc),
                )
            )
            continue

        if estado_data is None:
            # El servidor confirmó 404: limpiar referencia obsoleta del almacenamiento individual.
            mapa_actualizado.pop(caso_id, None)
            hubo_cambios_storage = True
            resultado.sesiones_limpiadas.append(titulo)
            resultado.items.append(
                CasoVistaItem(
                    caso_id=caso_id,
                    titulo=titulo,
                    dificultad=dificultad,
                    motivo=motivo,
                    estado_codigo="sin_iniciar",
                )
            )
            continue

        sesion = estado_data.get("sesion") or {}
        if sesion.get("caso_id") and sesion.get("caso_id") != caso_id:
            mapa_actualizado.pop(caso_id, None)
            hubo_cambios_storage = True
            resultado.sesiones_limpiadas.append(titulo)
            resultado.items.append(
                CasoVistaItem(
                    caso_id=caso_id,
                    titulo=titulo,
                    dificultad=dificultad,
                    motivo=motivo,
                    estado_codigo="sin_iniciar",
                )
            )
            continue

        estado_norm = normalizar_estado_sesion(sesion.get("estado"))
        resultado.items.append(
            CasoVistaItem(
                caso_id=caso_id,
                titulo=titulo,
                dificultad=dificultad,
                motivo=motivo,
                estado_codigo=estado_norm,
                consulta_id=consulta_guardada,
                sesion=sesion,
            )
        )

    if hubo_cambios_storage:
        user_storage[STORAGE_KEY_CONSULTAS] = mapa_actualizado

    return resultado


def inyectar_estilos_base() -> None:
    ui.add_head_html(
        """
        <style>
            :root {
                --ld-bg: #f4f7f9;
                --ld-surface: #ffffff;
                --ld-ink: #0f172a;
                --ld-muted: #475569;
                --ld-accent: #0f766e;
                --ld-border: #e2e8f0;
            }
            html {
                scroll-behavior: smooth;
            }
            body {
                background-color: var(--ld-bg);
                color: var(--ld-ink);
                font-family: 'Inter', 'Segoe UI', system-ui, -apple-system, sans-serif;
            }
            .ld-hero-bg {
                background: linear-gradient(135deg, #0f172a 0%, #134e4a 62%, #0f766e 100%);
            }
            .ld-case-card {
                transition: transform 0.16s ease, box-shadow 0.16s ease, border-color 0.16s ease;
            }
            .ld-case-card:hover {
                transform: translateY(-2px);
                box-shadow: 0 12px 24px -10px rgba(15, 23, 42, 0.14);
                border-color: #99f6e4;
            }
        </style>
        """
    )


def _registrar_paginas(
    api_client_factory: Callable[[], ApiConsultaClient],
) -> None:
    @ui.page("/")
    async def pagina_inicio() -> None:
        ui.page_title(NOMBRE_APLICACION)
        inyectar_estilos_base()

        api_client = api_client_factory()
        iniciando_casos: set[str] = set()
        estado_vista: dict[str, Any] = {
            "cargando": True,
            "items": [],
            "error_general": None,
            "advertencias": [],
            "aviso_navegacion": None,
        }

        if STORAGE_KEY_INVESTIGADOR not in nicegui_app.storage.user:
            nicegui_app.storage.user[STORAGE_KEY_INVESTIGADOR] = INVESTIGADOR_POR_DEFECTO

        def _obtener_investigador() -> str:
            valor = str(
                nicegui_app.storage.user.get(STORAGE_KEY_INVESTIGADOR) or ""
            ).strip()
            return valor or INVESTIGADOR_POR_DEFECTO

        def _notificar(
            mensaje: str, tipo: str = "info", timeout: int = 5000
        ) -> None:
            with aviso_container:
                ui.notify(
                    mensaje,
                    type=tipo,
                    position="bottom-right",
                    timeout=timeout,
                )

        def _mostrar_aviso_navegacion(
            titulo: str,
            mensaje: str,
            ruta_preparada: str,
            tipo: str = "info",
            consulta_id: str | None = None,
        ) -> None:
            estado_vista["aviso_navegacion"] = {
                "titulo": titulo,
                "mensaje": mensaje,
                "ruta": ruta_preparada,
                "tipo": tipo,
                "consulta_id": consulta_id,
            }
            _renderizar_aviso_navegacion()
            _notificar(mensaje, tipo=tipo, timeout=5000)

        def _navegar_o_avisar(
            vista: str,
            destino: str,
            *,
            titulo_aviso: str,
            mensaje_pendiente: str,
            consulta_id: str | None = None,
        ) -> None:
            if VISTAS_HABILITADAS.get(vista, False):
                with aviso_container:
                    ui.navigate.to(ruta_interna_nicegui(destino))
                return
            _mostrar_aviso_navegacion(
                titulo=titulo_aviso,
                mensaje=mensaje_pendiente,
                ruta_preparada=destino,
                tipo="info",
                consulta_id=consulta_id,
            )

        async def _ir_a_modulo_consulta() -> None:
            await ui.run_javascript(
                "const el = document.getElementById('casos-clinicos');"
                "if (el) { el.scrollIntoView({ behavior: 'smooth', block: 'start' }); }"
            )

        def _ir_a_modulo_admin() -> None:
            _navegar_o_avisar(
                "admin",
                url_admin(),
                titulo_aviso="Módulo Administrativo (pendiente de HU-13)",
                mensaje_pendiente=(
                    "El acceso al Módulo Administrativo está preparado en "
                    f"{url_admin()} y se habilitará en la implementación de la HU-13."
                ),
            )

        # --- Barra de navegación superior ---
        with ui.header(elevated=False).classes(
            "bg-white/95 backdrop-blur border-b border-slate-200 text-slate-900 px-4 sm:px-6 py-3"
        ):
            with ui.row().classes(
                "w-full max-w-6xl mx-auto items-center justify-between gap-3 flex-wrap"
            ):
                with ui.row().classes("items-center gap-2.5"):
                    ui.icon("biotech", size="28px").classes("text-teal-700")
                    with ui.column().classes("gap-0"):
                        ui.label("Logic Detective").classes(
                            "text-base sm:text-lg font-bold tracking-tight text-slate-900 leading-tight"
                        )
                        ui.label("Diagnóstico y Farmacia").classes(
                            "text-xs text-slate-500 leading-tight"
                        )

                with ui.row().classes("items-center gap-2 flex-wrap"):
                    ui.button(
                        "Módulo de Consulta",
                        icon="medical_information",
                        on_click=_ir_a_modulo_consulta,
                    ).props("flat no-caps color=teal-8").classes(
                        "font-semibold text-sm rounded-lg px-3"
                    )
                    ui.button(
                        "Módulo Administrativo",
                        icon="admin_panel_settings",
                        on_click=_ir_a_modulo_admin,
                    ).props("outline no-caps color=blue-grey-8").classes(
                        "font-semibold text-sm rounded-lg px-3"
                    )

        # --- Contenido principal ---
        with ui.column().classes(
            "w-full max-w-6xl mx-auto px-4 sm:px-6 py-6 sm:py-8 gap-6"
        ):
            # --- Hero / Presentación ---
            with ui.element("section").classes(
                "w-full rounded-2xl ld-hero-bg text-white p-6 sm:p-8 shadow-md"
            ):
                with ui.column().classes("gap-4 max-w-4xl"):
                    with ui.row().classes("items-center gap-2 flex-wrap"):
                        ui.label(SUBTITULO_ACADEMICO).classes(
                            "text-xs font-semibold tracking-wide uppercase "
                            "bg-white/15 text-teal-100 px-3 py-1 rounded-full border border-white/20"
                        )
                    ui.label(NOMBRE_APLICACION).classes(
                        "text-2xl sm:text-4xl font-extrabold tracking-tight leading-tight text-white"
                    )
                    ui.label(DESCRIPCION_APLICACION).classes(
                        "text-sm sm:text-base text-slate-100/90 leading-relaxed"
                    )
                    with ui.row().classes("items-center gap-3 pt-1 flex-wrap"):
                        ui.button(
                            "Ir al Módulo de Consulta",
                            icon="search",
                            on_click=_ir_a_modulo_consulta,
                        ).props("unelevated no-caps color=white text-color=teal-10").classes(
                            "font-bold rounded-xl px-5 py-2.5 shadow-sm"
                        )
                        ui.button(
                            "Módulo Administrativo",
                            icon="tune",
                            on_click=_ir_a_modulo_admin,
                        ).props("outline no-caps color=white").classes(
                            "font-semibold rounded-xl px-5 py-2.5"
                        )

                # Resumen dinámico de estados del usuario
                resumen_container = ui.row().classes(
                    "w-full grid grid-cols-2 sm:grid-cols-4 gap-3 pt-6 mt-6 border-t border-white/15"
                )

            # --- Banner de aviso de navegación / sesión activa ---
            aviso_container = ui.column().classes("w-full")

            # --- Sección de catálogo de casos ---
            with ui.element("section").props("id=casos-clinicos").classes("w-full"):
                with ui.row().classes(
                    "w-full items-end justify-between gap-4 flex-wrap mb-4"
                ):
                    with ui.column().classes("gap-1"):
                        ui.label("Casos clínicos disponibles").classes(
                            "text-xl sm:text-2xl font-bold text-slate-900"
                        )
                        ui.label(
                            "Seleccioná un caso para iniciar una investigación nueva, "
                            "continuar tu sesión activa o revisar el resultado final."
                        ).classes("text-sm text-slate-600")

                    with ui.row().classes("items-center gap-2.5 flex-wrap"):
                        inv_input = (
                            ui.input(
                                label="Investigador",
                                value=_obtener_investigador(),
                                placeholder=INVESTIGADOR_POR_DEFECTO,
                            )
                            .props("dense outlined bg-color=white")
                            .classes("w-52 sm:w-56")
                        )

                        def _guardar_investigador(e: Any) -> None:
                            nuevo = str(getattr(e, "value", "") or "").strip()
                            nicegui_app.storage.user[STORAGE_KEY_INVESTIGADOR] = (
                                nuevo or INVESTIGADOR_POR_DEFECTO
                            )

                        inv_input.on_value_change(_guardar_investigador)

                        async def _click_recargar() -> None:
                            await cargar_catalogo(mostrar_loading=True)

                        btn_recargar = ui.button(
                            "Actualizar",
                            icon="refresh",
                            on_click=_click_recargar,
                        ).props("outline no-caps color=teal-8").classes(
                            "font-semibold rounded-lg"
                        )

                advertencias_container = ui.column().classes("w-full gap-2 mb-4")
                catalogo_container = ui.column().classes("w-full")

            # --- Pie de página académico ---
            with ui.row().classes(
                "w-full items-center justify-between gap-2 flex-wrap pt-4 mt-2 "
                "border-t border-slate-200 text-xs text-slate-500"
            ):
                ui.label(
                    "Logic Detective: Diagnóstico y Farmacia · Inferencia simbólica con SWI-Prolog"
                )
                ui.label("HU-10 · Vista de Inicio y selección de casos")

        def _renderizar_resumen() -> None:
            resumen_container.clear()
            items: list[CasoVistaItem] = estado_vista["items"]
            total = len(items)
            sin_iniciar = sum(1 for i in items if i.estado_codigo == "sin_iniciar")
            en_curso = sum(1 for i in items if i.estado_codigo == "en_progreso")
            completados = sum(1 for i in items if i.estado_codigo == "completado")

            tarjetas = [
                ("Casos disponibles", str(total), "folder_open"),
                ("Sin iniciar", str(sin_iniciar), "radio_button_unchecked"),
                ("En curso", str(en_curso), "pending_actions"),
                ("Completados", str(completados), "task_alt"),
            ]
            with resumen_container:
                for etiqueta, valor, icono in tarjetas:
                    with ui.element("div").classes(
                        "rounded-xl bg-white/10 border border-white/15 px-4 py-3"
                    ):
                        with ui.row().classes("items-center justify-between gap-2"):
                            ui.label(etiqueta).classes("text-xs text-teal-100 font-medium")
                            ui.icon(icono, size="18px").classes("text-teal-200")
                        ui.label(valor).classes("text-2xl font-bold text-white mt-1")

        def _renderizar_aviso_navegacion() -> None:
            aviso_container.clear()
            aviso = estado_vista["aviso_navegacion"]
            if not aviso:
                return
            with aviso_container:
                with ui.card().classes(
                    "w-full bg-teal-50 border border-teal-200 shadow-none rounded-xl p-4"
                ):
                    with ui.row().classes(
                        "w-full items-start justify-between gap-3 flex-nowrap"
                    ):
                        with ui.row().classes("items-start gap-3"):
                            ui.icon("route", size="22px").classes("text-teal-700 mt-0.5")
                            with ui.column().classes("gap-1"):
                                ui.label(aviso["titulo"]).classes(
                                    "text-sm font-bold text-teal-950"
                                )
                                ui.label(aviso["mensaje"]).classes(
                                    "text-sm text-teal-900"
                                )
                                with ui.row().classes("items-center gap-2 flex-wrap pt-1"):
                                    if aviso.get("consulta_id"):
                                        ui.label(
                                            f"consulta_id: {aviso['consulta_id']}"
                                        ).classes(
                                            "text-xs font-mono bg-white text-teal-900 "
                                            "border border-teal-200 px-2 py-0.5 rounded"
                                        )
                                    ui.label(
                                        f"Ruta preparada: {aviso['ruta']}"
                                    ).classes(
                                        "text-xs font-mono bg-white text-slate-700 "
                                        "border border-slate-200 px-2 py-0.5 rounded"
                                    )

                        def _cerrar_aviso() -> None:
                            estado_vista["aviso_navegacion"] = None
                            _renderizar_aviso_navegacion()

                        ui.button(icon="close", on_click=_cerrar_aviso).props(
                            "flat round dense size=sm color=teal-9"
                        )

        def _renderizar_advertencias() -> None:
            advertencias_container.clear()
            advertencias: list[str] = estado_vista["advertencias"]
            if not advertencias:
                return
            with advertencias_container:
                with ui.card().classes(
                    "w-full bg-amber-50 border border-amber-200 shadow-none rounded-xl p-4"
                ):
                    with ui.row().classes(
                        "w-full items-center justify-between gap-3 flex-wrap"
                    ):
                        with ui.row().classes("items-start gap-2.5"):
                            ui.icon("warning_amber", size="22px").classes(
                                "text-amber-700 mt-0.5"
                            )
                            with ui.column().classes("gap-1"):
                                ui.label(
                                    "No se pudo verificar el estado de algunas sesiones guardadas"
                                ).classes("text-sm font-semibold text-amber-950")
                                for msg in advertencias:
                                    ui.label(msg).classes("text-xs text-amber-900")
                        ui.button(
                            "Reintentar",
                            icon="refresh",
                            on_click=_click_recargar,
                        ).props("outline dense no-caps color=amber-9").classes(
                            "font-semibold rounded-lg"
                        )

        async def _manejar_accion_caso(
            item: CasoVistaItem, boton: ui.button
        ) -> None:
            caso_id = item.caso_id

            # Caso 1: Iniciar nueva consulta
            if item.estado_codigo == "sin_iniciar" or not item.consulta_id:
                if caso_id in iniciando_casos:
                    return
                # Re-verificar storage por si otro evento ya guardó la sesión
                mapa_actual = obtener_mapa_consultas(nicegui_app.storage.user)
                if caso_id in mapa_actual:
                    await cargar_catalogo(mostrar_loading=False)
                    return

                iniciando_casos.add(caso_id)
                boton.disable()
                boton.props("loading")
                try:
                    respuesta = await api_client.iniciar_consulta(
                        caso_id, investigador=_obtener_investigador()
                    )
                    consulta_id = str(respuesta["consulta_id"])
                    guardar_consulta_usuario(
                        nicegui_app.storage.user, caso_id, consulta_id
                    )
                    item.consulta_id = consulta_id
                    item.estado_codigo = normalizar_estado_sesion(
                        respuesta.get("estado") or "en_progreso"
                    )
                    item.error_estado = None
                    item.sesion = {
                        "consulta_id": consulta_id,
                        "caso_id": caso_id,
                        "estado": item.estado_codigo,
                        "investigador": respuesta.get(
                            "investigador", _obtener_investigador()
                        ),
                        "total_pasos_bitacora": 1,
                    }
                    _renderizar_resumen()
                    _renderizar_catalogo()
                    _navegar_o_avisar(
                        "consulta",
                        url_consulta(consulta_id),
                        titulo_aviso=f"Consulta iniciada para «{item.titulo}»",
                        mensaje_pendiente=(
                            f"Se inició la investigación con sesión {consulta_id}. "
                            f"La vista de investigación progresiva ({url_consulta(consulta_id)}) "
                            "se implementará en la HU-11."
                        ),
                        consulta_id=consulta_id,
                    )
                except ApiError as exc:
                    _notificar(
                        f"No se pudo iniciar el caso «{item.titulo}»: {exc}",
                        tipo="negative",
                    )
                    boton.props(remove="loading")
                    boton.enable()
                finally:
                    iniciando_casos.discard(caso_id)
                return

            # Caso 2 y 3: Continuar o Ver resultado reutilizando el mismo consulta_id
            consulta_id = item.consulta_id
            boton.disable()
            boton.props("loading")
            try:
                estado_actual = await api_client.obtener_estado_consulta(consulta_id)
            except ApiError as exc:
                _notificar(
                    f"Error de conexión al recuperar la consulta {consulta_id}: {exc}",
                    tipo="negative",
                )
                boton.props(remove="loading")
                boton.enable()
                return

            if estado_actual is None:
                eliminar_consulta_usuario(nicegui_app.storage.user, caso_id)
                item.consulta_id = None
                item.estado_codigo = "sin_iniciar"
                item.sesion = None
                item.error_estado = None
                _renderizar_resumen()
                _renderizar_catalogo()
                _notificar(
                    f"La consulta anterior de «{item.titulo}» ya no existe en el servidor. "
                    "Podés iniciar una nueva investigación.",
                    tipo="warning",
                )
                return

            sesion = estado_actual.get("sesion") or {}
            estado_norm = normalizar_estado_sesion(sesion.get("estado"))
            item.estado_codigo = estado_norm
            item.sesion = sesion
            item.error_estado = None
            _renderizar_resumen()
            _renderizar_catalogo()

            if estado_norm == "completado":
                _navegar_o_avisar(
                    "informe",
                    url_informe(consulta_id),
                    titulo_aviso=f"Resultado disponible para «{item.titulo}»",
                    mensaje_pendiente=(
                        f"Reutilizando la consulta completada {consulta_id}. "
                        f"La vista de diagnóstico e informe ({url_informe(consulta_id)}) "
                        "se implementará en la HU-12."
                    ),
                    consulta_id=consulta_id,
                )
            else:
                _navegar_o_avisar(
                    "consulta",
                    url_consulta(consulta_id),
                    titulo_aviso=f"Continuando «{item.titulo}»",
                    mensaje_pendiente=(
                        f"Se recuperó tu sesión activa {consulta_id}. "
                        f"La vista de investigación progresiva ({url_consulta(consulta_id)}) "
                        "se implementará en la HU-11."
                    ),
                    consulta_id=consulta_id,
                )

        def _renderizar_catalogo() -> None:
            catalogo_container.clear()

            if estado_vista["cargando"]:
                with catalogo_container:
                    with ui.card().classes(
                        "w-full bg-white border border-slate-200 rounded-2xl p-10 shadow-none"
                    ):
                        with ui.column().classes("w-full items-center justify-center gap-3"):
                            ui.spinner(size="lg", color="teal-8")
                            ui.label("Cargando casos clínicos desde el servidor...").classes(
                                "text-sm font-medium text-slate-600"
                            )
                return

            if estado_vista["error_general"]:
                with catalogo_container:
                    with ui.card().classes(
                        "w-full bg-rose-50 border border-rose-200 rounded-2xl p-6 shadow-none"
                    ):
                        with ui.column().classes("items-start gap-3"):
                            with ui.row().classes("items-center gap-2"):
                                ui.icon("cloud_off", size="26px").classes("text-rose-700")
                                ui.label("No se pudieron cargar los casos clínicos").classes(
                                    "text-base font-bold text-rose-950"
                                )
                            ui.label(str(estado_vista["error_general"])).classes(
                                "text-sm text-rose-900"
                            )
                            ui.button(
                                "Reintentar",
                                icon="refresh",
                                on_click=_click_recargar,
                            ).props("unelevated no-caps color=red-8").classes(
                                "font-semibold rounded-lg"
                            )
                return

            items: list[CasoVistaItem] = estado_vista["items"]
            if not items:
                with catalogo_container:
                    with ui.card().classes(
                        "w-full bg-white border border-dashed border-slate-300 rounded-2xl p-10 shadow-none"
                    ):
                        with ui.column().classes(
                            "w-full items-center text-center gap-3 max-w-md mx-auto"
                        ):
                            ui.icon("inventory_2", size="40px").classes("text-slate-400")
                            ui.label("No hay casos clínicos disponibles").classes(
                                "text-lg font-bold text-slate-800"
                            )
                            ui.label(
                                "El catálogo devuelto por el servidor está vacío. "
                                "Cuando se registren casos en la base de conocimiento, aparecerán aquí automáticamente."
                            ).classes("text-sm text-slate-600")
                            ui.button(
                                "Volver a consultar",
                                icon="refresh",
                                on_click=_click_recargar,
                            ).props("outline no-caps color=teal-8").classes(
                                "font-semibold rounded-lg mt-1"
                            )
                return

            with catalogo_container:
                with ui.element("div").classes(
                    "w-full grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-5"
                ):
                    for item in items:
                        meta_estado = ESTADOS_UI.get(
                            item.estado_codigo, ESTADOS_UI["sin_iniciar"]
                        )
                        dif_etiqueta, dif_classes = DIFICULTAD_UI.get(
                            item.dificultad.lower(),
                            (
                                item.dificultad.capitalize(),
                                "bg-slate-100 text-slate-700 border border-slate-200",
                            ),
                        )

                        with ui.card().classes(
                            "ld-case-card w-full bg-white border border-slate-200 "
                            "rounded-2xl p-5 shadow-sm flex flex-col justify-between gap-4"
                        ):
                            with ui.column().classes("w-full gap-3"):
                                # Estado y dificultad
                                with ui.row().classes(
                                    "w-full items-center justify-between gap-2 flex-wrap"
                                ):
                                    with ui.row().classes(
                                        f"items-center gap-1.5 px-2.5 py-1 rounded-full text-xs font-semibold "
                                        f"{meta_estado['badge_classes']}"
                                    ):
                                        ui.element("span").classes(
                                            f"w-2 h-2 rounded-full {meta_estado['dot_color']}"
                                        )
                                        ui.label(meta_estado["etiqueta"])

                                    ui.label(dif_etiqueta).classes(
                                        f"px-2.5 py-1 rounded-full text-xs font-semibold {dif_classes}"
                                    )

                                # Título y motivo clínico
                                ui.label(item.titulo).classes(
                                    "text-lg font-bold text-slate-900 leading-snug"
                                )
                                ui.label(item.motivo).classes(
                                    "text-sm text-slate-600 leading-relaxed"
                                )

                                # Información de sesión individual si existe
                                if item.consulta_id:
                                    with ui.column().classes(
                                        "w-full rounded-xl bg-slate-50 border border-slate-200 p-3 gap-1"
                                    ):
                                        with ui.row().classes(
                                            "w-full items-center justify-between gap-2 flex-wrap"
                                        ):
                                            ui.label("Sesión activa" if item.estado_codigo != "completado" else "Sesión completada").classes(
                                                "text-xs font-semibold text-slate-600"
                                            )
                                            ui.label(item.consulta_id).classes(
                                                "text-xs font-mono font-semibold text-teal-800 "
                                                "bg-teal-50 px-2 py-0.5 rounded border border-teal-200"
                                            )
                                        if item.sesion:
                                            pasos = item.sesion.get("total_pasos_bitacora")
                                            diag = item.sesion.get("diagnostico_emitido")
                                            detalles: list[str] = []
                                            if isinstance(pasos, int):
                                                detalles.append(
                                                    f"{pasos} {'paso' if pasos == 1 else 'pasos'} en bitácora"
                                                )
                                            if diag:
                                                detalles.append(f"Diagnóstico: {diag}")
                                            if detalles:
                                                ui.label(" · ".join(detalles)).classes(
                                                    "text-xs text-slate-500"
                                                )
                                        if item.error_estado:
                                            ui.label(
                                                "Estado pendiente de verificación por error de conexión."
                                            ).classes("text-xs text-amber-800 font-medium")

                            # Acción principal de la tarjeta
                            with ui.row().classes(
                                "w-full items-center justify-between gap-2 pt-3 border-t border-slate-100"
                            ):
                                ui.label(item.caso_id).classes(
                                    "text-xs font-mono text-slate-400"
                                )
                                btn_accion = ui.button(
                                    meta_estado["accion"],
                                    icon=meta_estado["icono"],
                                ).props(
                                    f"unelevated no-caps color={meta_estado['btn_color']}"
                                ).classes("font-semibold rounded-xl px-4")

                                async def _on_click_caso(
                                    _e: Any,
                                    current_item: CasoVistaItem = item,
                                    current_btn: ui.button = btn_accion,
                                ) -> None:
                                    await _manejar_accion_caso(current_item, current_btn)

                                btn_accion.on_click(_on_click_caso)

        async def cargar_catalogo(mostrar_loading: bool = True) -> None:
            if mostrar_loading:
                estado_vista["cargando"] = True
                estado_vista["error_general"] = None
                _renderizar_catalogo()
            btn_recargar.disable()
            try:
                resultado = await construir_catalogo_usuario(
                    api_client, nicegui_app.storage.user
                )
                estado_vista["items"] = resultado.items
                estado_vista["error_general"] = None
                estado_vista["advertencias"] = resultado.advertencias_conexion
                if resultado.sesiones_limpiadas:
                    nombres = ", ".join(resultado.sesiones_limpiadas)
                    _notificar(
                        f"Se limpiaron referencias de sesiones expiradas en el servidor ({nombres}).",
                        tipo="info",
                    )
            except ApiError as exc:
                estado_vista["error_general"] = str(exc)
                estado_vista["advertencias"] = []
            finally:
                estado_vista["cargando"] = False
                btn_recargar.enable()
                _renderizar_resumen()
                _renderizar_advertencias()
                _renderizar_catalogo()

        await cargar_catalogo(mostrar_loading=False)


def crear_interfaz(
    fastapi_app: FastAPI,
    *,
    api_client_factory: Callable[[], ApiConsultaClient] | None = None,
    mount_path: str = UI_MOUNT_PATH,
    storage_secret: str | None = None,
) -> None:
    """Registra las páginas NiceGUI de Logic Detective y las monta sobre FastAPI."""
    if getattr(fastapi_app.state, "nicegui_interfaz_montada", False):
        return

    factory = api_client_factory or (lambda: ApiConsultaClient(fastapi_app))
    _registrar_paginas(factory)

    from app.ui_admin import registrar_pagina_admin
    from app.ui_consulta import registrar_pagina_consulta
    from app.ui_informe import registrar_pagina_informe

    registrar_pagina_consulta(factory)
    registrar_pagina_informe(factory)
    registrar_pagina_admin(factory)

    secret = (
        storage_secret
        or os.getenv("NICEGUI_STORAGE_SECRET")
        or "logic-detective-storage-secret-hu10"
    )
    ui.run_with(
        fastapi_app,
        mount_path=mount_path,
        storage_secret=secret,
        title=NOMBRE_APLICACION,
        language="es",
    )
    fastapi_app.state.nicegui_interfaz_montada = True
