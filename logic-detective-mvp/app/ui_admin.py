from __future__ import annotations

import re
from collections.abc import Callable
from typing import Any

from nicegui import ui

from app.ui import (
    DIFICULTAD_UI,
    NOMBRE_APLICACION,
    ApiConexionError,
    ApiConflictoError,
    ApiConsultaClient,
    ApiError,
    ApiNoEncontradoError,
    ApiRespuestaError,
    inyectar_estilos_base,
    ruta_interna_nicegui,
)

EDAD_MIN_RESTRICCION_RE = re.compile(r"^edad_min\(\s*(\d+)\s*\)$")

OPCIONES_DIFICULTAD: dict[str, str] = {
    "basico": "Básico",
    "intermedio": "Intermedio",
    "avanzado": "Avanzado",
}

OPCIONES_EMBARAZO: dict[str, str] = {
    "no": "No",
    "si": "Sí",
}

OPCIONES_TIPO_EVIDENCIA: dict[str, str] = {
    "sintoma": "Síntoma",
    "signo": "Signo clínico",
    "prueba": "Prueba diagnóstica",
}

OPCIONES_VALOR_EVIDENCIA: dict[str, str] = {
    "presente": "Presente",
    "ausente": "Ausente",
    "positivo": "Positivo",
    "negativo": "Negativo",
}

OPCIONES_EMISOR: dict[str, str] = {
    "paciente": "Paciente",
    "familiar": "Familiar",
}

ESTILO_TIPO_EVIDENCIA: dict[str, tuple[str, str]] = {
    "sintoma": ("Síntoma", "bg-sky-50 text-sky-800 border border-sky-200"),
    "signo": ("Signo", "bg-indigo-50 text-indigo-800 border border-indigo-200"),
    "prueba": ("Prueba", "bg-purple-50 text-purple-800 border border-purple-200"),
}

ESTILO_VALOR_EVIDENCIA: dict[str, tuple[str, str]] = {
    "presente": ("Presente", "bg-emerald-50 text-emerald-800 border border-emerald-200"),
    "positivo": ("Positivo", "bg-amber-50 text-amber-900 border border-amber-300"),
    "ausente": ("Ausente", "bg-slate-100 text-slate-600 border border-slate-200"),
    "negativo": ("Negativo", "bg-slate-100 text-slate-700 border border-slate-300"),
}

GRUPOS_BASE_CONOCIMIENTO: list[tuple[str, str, bool]] = [
    ("casos", "Casos clínicos", True),
    ("pacientes", "Pacientes", True),
    ("enfermedades_candidatas", "Enfermedades candidatas", False),
    ("evidencias", "Evidencias (síntomas, signos y pruebas)", True),
    ("antecedentes", "Antecedentes", False),
    ("declaraciones", "Declaraciones", True),
    ("pistas", "Pistas", False),
    ("criterios_sintoma", "Criterios de síntoma", False),
    ("criterios_antecedente", "Criterios de antecedente", False),
    ("criterios_evolucion", "Criterios de evolución", False),
    ("criterios_minimo", "Criterios mínimos", False),
    ("criterios_exclusion", "Criterios de exclusión", False),
    ("sintomas_alarma", "Síntomas de alarma", False),
    ("enfermedades_asociadas", "Enfermedades asociadas", False),
    ("conflictos_declaraciones", "Conflictos entre declaraciones", False),
    ("conflictos_evidencia", "Conflictos declaración vs evidencia", False),
    ("medicamentos", "Medicamentos", True),
    ("interacciones_farmaco", "Interacciones farmacológicas", False),
]


def parsear_lista_texto(
    texto: str | None, *, default: list[str] | None = None
) -> list[str]:
    partes = [
        item.strip()
        for item in str(texto or "").replace("\n", ",").split(",")
        if item.strip()
    ]
    if not partes and default is not None:
        return list(default)
    return partes


def formatear_lista_texto(items: Any) -> str:
    if not isinstance(items, list):
        return ""
    return ", ".join(str(x).strip() for x in items if str(x).strip())


def descomponer_restricciones(
    restricciones: list[str] | None,
) -> tuple[bool, int | None, str]:
    embarazo_prohibido = False
    edad_min: int | None = None
    otras: list[str] = []
    for raw in restricciones or []:
        texto = str(raw).strip()
        if not texto:
            continue
        lower = texto.lower()
        if lower == "embarazo_prohibido":
            embarazo_prohibido = True
            continue
        match = EDAD_MIN_RESTRICCION_RE.match(lower)
        if match:
            edad_min = int(match.group(1))
            continue
        otras.append(texto)
    return embarazo_prohibido, edad_min, ", ".join(otras)


def construir_restricciones(
    embarazo_prohibido: bool,
    edad_min: int | float | str | None,
    otras_texto: str | None = None,
) -> list[str]:
    salida: list[str] = []
    if embarazo_prohibido:
        salida.append("embarazo_prohibido")
    if edad_min is not None and str(edad_min).strip() != "":
        edad_int = int(float(str(edad_min).strip()))
        if edad_int < 0:
            raise ValueError("La edad mínima no puede ser negativa.")
        salida.append(f"edad_min({edad_int})")
    for extra in parsear_lista_texto(otras_texto):
        if extra not in salida:
            salida.append(extra)
    return salida


def formatear_error_admin(exc: Exception) -> str:
    if isinstance(exc, ApiConexionError):
        return str(exc)
    if isinstance(exc, ApiConflictoError):
        return f"Conflicto: {exc.detail}"
    if isinstance(exc, ApiNoEncontradoError):
        return f"Registro no encontrado: {exc.detail}"
    if isinstance(exc, ApiRespuestaError):
        if exc.status_code == 422:
            return f"Error de validación: {exc.detail}"
        return f"Error del servidor ({exc.status_code}): {exc.detail}"
    return str(exc)


class ApiAdminClient(ApiConsultaClient):
    """Cliente HTTP asíncrono para los endpoints administrativos /api/admin."""

    async def listar_casos_admin(self) -> dict[str, Any]:
        resp = await self._solicitar("GET", "/api/admin/casos")
        self._verificar_respuesta_ok(resp)
        data = self._parsear_json_dict(
            resp, "La respuesta del listado administrativo de casos es inválida."
        )
        if not isinstance(data.get("casos"), list):
            raise ApiRespuestaError(
                resp.status_code, "El formato del listado de casos es inválido."
            )
        return data

    async def obtener_caso_admin(self, caso_id: str) -> dict[str, Any]:
        resp = await self._solicitar("GET", f"/api/admin/casos/{caso_id}")
        self._verificar_respuesta_ok(resp)
        return self._parsear_json_dict(
            resp, "La respuesta del detalle del caso es inválida."
        )

    async def crear_caso(self, payload: dict[str, Any]) -> dict[str, Any]:
        resp = await self._solicitar("POST", "/api/admin/casos", json_body=payload)
        self._verificar_respuesta_ok(resp, codigos_ok=(201,))
        return self._parsear_json_dict(
            resp, "La respuesta al crear el caso es inválida."
        )

    async def actualizar_caso(
        self, caso_id: str, payload: dict[str, Any]
    ) -> dict[str, Any]:
        resp = await self._solicitar(
            "PUT", f"/api/admin/casos/{caso_id}", json_body=payload
        )
        self._verificar_respuesta_ok(resp, codigos_ok=(200,))
        return self._parsear_json_dict(
            resp, "La respuesta al actualizar el caso es inválida."
        )

    async def guardar_paciente(
        self, caso_id: str, payload: dict[str, Any]
    ) -> dict[str, Any]:
        resp = await self._solicitar(
            "PUT", f"/api/admin/casos/{caso_id}/paciente", json_body=payload
        )
        self._verificar_respuesta_ok(resp, codigos_ok=(200,))
        return self._parsear_json_dict(
            resp, "La respuesta al guardar el paciente es inválida."
        )

    async def crear_evidencia(
        self, caso_id: str, payload: dict[str, Any]
    ) -> dict[str, Any]:
        resp = await self._solicitar(
            "POST", f"/api/admin/casos/{caso_id}/evidencias", json_body=payload
        )
        self._verificar_respuesta_ok(resp, codigos_ok=(201,))
        return self._parsear_json_dict(
            resp, "La respuesta al crear la evidencia es inválida."
        )

    async def actualizar_evidencia(
        self, caso_id: str, evidencia_id: str, payload: dict[str, Any]
    ) -> dict[str, Any]:
        resp = await self._solicitar(
            "PUT",
            f"/api/admin/casos/{caso_id}/evidencias/{evidencia_id}",
            json_body=payload,
        )
        self._verificar_respuesta_ok(resp, codigos_ok=(200,))
        return self._parsear_json_dict(
            resp, "La respuesta al actualizar la evidencia es inválida."
        )

    async def guardar_declaracion(
        self, caso_id: str, payload: dict[str, Any]
    ) -> dict[str, Any]:
        """Crea o actualiza (upsert nativo en Prolog) una declaración clínica del caso."""
        resp = await self._solicitar(
            "POST", f"/api/admin/casos/{caso_id}/declaraciones", json_body=payload
        )
        self._verificar_respuesta_ok(resp, codigos_ok=(201,))
        return self._parsear_json_dict(
            resp, "La respuesta al guardar la declaración es inválida."
        )

    async def listar_medicamentos(self) -> dict[str, Any]:
        resp = await self._solicitar("GET", "/api/admin/medicamentos")
        self._verificar_respuesta_ok(resp)
        data = self._parsear_json_dict(
            resp, "La respuesta del catálogo de medicamentos es inválida."
        )
        if not isinstance(data.get("medicamentos"), list):
            raise ApiRespuestaError(
                resp.status_code, "El formato del catálogo de medicamentos es inválido."
            )
        return data

    async def obtener_medicamento(self, med_id: str) -> dict[str, Any]:
        resp = await self._solicitar("GET", f"/api/admin/medicamentos/{med_id}")
        self._verificar_respuesta_ok(resp)
        return self._parsear_json_dict(
            resp, "La respuesta del medicamento es inválida."
        )

    async def crear_medicamento(self, payload: dict[str, Any]) -> dict[str, Any]:
        resp = await self._solicitar(
            "POST", "/api/admin/medicamentos", json_body=payload
        )
        self._verificar_respuesta_ok(resp, codigos_ok=(201,))
        return self._parsear_json_dict(
            resp, "La respuesta al crear el medicamento es inválida."
        )

    async def actualizar_medicamento(
        self, med_id: str, payload: dict[str, Any]
    ) -> dict[str, Any]:
        resp = await self._solicitar(
            "PUT", f"/api/admin/medicamentos/{med_id}", json_body=payload
        )
        self._verificar_respuesta_ok(resp, codigos_ok=(200,))
        return self._parsear_json_dict(
            resp, "La respuesta al actualizar el medicamento es inválida."
        )

    async def obtener_conocimiento(
        self, caso_id: str | None = None
    ) -> dict[str, Any]:
        params = {"caso_id": caso_id} if caso_id else None
        resp = await self._solicitar(
            "GET", "/api/admin/conocimiento", params=params
        )
        self._verificar_respuesta_ok(resp)
        return self._parsear_json_dict(
            resp, "La respuesta de la base de conocimiento es inválida."
        )


def _envolver_admin_client(base_client: ApiConsultaClient) -> ApiAdminClient:
    if isinstance(base_client, ApiAdminClient):
        return base_client
    return ApiAdminClient(
        base_client._fastapi_app,
        base_url=base_client._base_url,
        transport=base_client._custom_transport,
        timeout=base_client._timeout,
    )


def _construir_payload_paciente(
    nombre: str,
    edad_raw: Any,
    peso_raw: Any,
    embarazo: str,
    alergias_txt: str,
    cronicas_txt: str,
    meds_txt: str,
) -> dict[str, Any]:
    nombre_limpio = str(nombre or "").strip()
    if not nombre_limpio:
        raise ValueError("El nombre del paciente es obligatorio.")
    if edad_raw is None or str(edad_raw).strip() == "":
        raise ValueError("La edad del paciente es obligatoria.")
    if peso_raw is None or str(peso_raw).strip() == "":
        raise ValueError("El peso (kg) del paciente es obligatorio.")
    try:
        edad_int = int(float(str(edad_raw).strip()))
    except ValueError as exc:
        raise ValueError("La edad debe ser un número entero válido.") from exc
    try:
        peso_flt = float(str(peso_raw).strip())
    except ValueError as exc:
        raise ValueError("El peso (kg) debe ser un número válido.") from exc
    if edad_int < 0 or edad_int > 130:
        raise ValueError("La edad debe estar entre 0 y 130 años.")
    if peso_flt <= 0:
        raise ValueError("El peso (kg) debe ser mayor que 0.")

    return {
        "nombre": nombre_limpio,
        "edad": edad_int,
        "peso_kg": peso_flt,
        "embarazo": embarazo if embarazo in OPCIONES_EMBARAZO else "no",
        "alergias": parsear_lista_texto(alergias_txt, default=["ninguna"]),
        "enfermedades_cronicas": parsear_lista_texto(cronicas_txt, default=["ninguna"]),
        "medicamentos_actuales": parsear_lista_texto(meds_txt, default=["ninguno"]),
    }


def _mostrar_error_en_contenedor(contenedor: ui.column, mensaje: str | None) -> None:
    contenedor.clear()
    if not mensaje:
        return
    with contenedor:
        with ui.row().classes(
            "w-full items-start gap-2 rounded-xl bg-rose-50 border border-rose-200 p-3 text-xs text-rose-900"
        ):
            ui.icon("error_outline", size="18px").classes("text-rose-700 mt-0.5")
            ui.label(mensaje).classes("leading-relaxed")


def registrar_pagina_admin(
    api_client_factory: Callable[[], ApiConsultaClient],
) -> None:
    """Registra la vista administrativa pública /ui/admin bajo el montaje /ui."""

    @ui.page("/admin")
    async def pagina_admin() -> None:
        ui.page_title(f"Módulo Administrativo · {NOMBRE_APLICACION}")
        inyectar_estilos_base()

        admin_client = _envolver_admin_client(api_client_factory())

        estado: dict[str, Any] = {
            "seccion_activa": "casos",  # casos | medicamentos | conocimiento
            "casos": [],
            "caso_seleccionado_id": None,
            "caso_detalle": None,
            "filtro_tipo_evidencia": "todas",
            "error_casos": None,
            "error_detalle": None,
            "medicamentos": [],
            "filtro_med_texto": "",
            "error_medicamentos": None,
            "kb_data": None,
            "kb_filtro_caso": "__todos__",
            "kb_filtro_texto": "",
            "error_kb": None,
        }

        root_notificaciones = ui.element("div").classes("hidden")

        def _notificar(mensaje: str, tipo: str = "info") -> None:
            with root_notificaciones:
                ui.notify(mensaje, type=tipo, position="bottom-right", timeout=4500)

        def _ir_inicio() -> None:
            with root_notificaciones:
                ui.navigate.to(ruta_interna_nicegui("/ui/"))

        # --- Diálogo reutilizable para todos los formularios administrativos ---
        dialogo_form = ui.dialog().props("persistent")
        with dialogo_form:
            dialogo_card = ui.card().classes(
                "w-full max-w-2xl bg-white rounded-2xl p-6 shadow-xl max-h-[90vh] overflow-y-auto"
            )

        # --- Encabezado superior ---
        with ui.header(elevated=False).classes(
            "bg-white/95 backdrop-blur border-b border-slate-200 text-slate-900 px-4 sm:px-6 py-3"
        ):
            with ui.row().classes(
                "w-full max-w-7xl mx-auto items-center justify-between gap-3 flex-wrap"
            ):
                with ui.row().classes("items-center gap-3 flex-wrap"):
                    ui.button(
                        "Volver al inicio",
                        icon="arrow_back",
                        on_click=_ir_inicio,
                    ).props("outline dense no-caps color=teal-8").classes(
                        "font-semibold rounded-lg px-3"
                    )
                    with ui.row().classes("items-center gap-2"):
                        ui.icon("admin_panel_settings", size="24px").classes(
                            "text-teal-700"
                        )
                        with ui.column().classes("gap-0"):
                            ui.label("Módulo Administrativo").classes(
                                "text-sm sm:text-base font-bold text-slate-900 leading-tight"
                            )
                            ui.label(NOMBRE_APLICACION).classes(
                                "text-xs text-slate-500 leading-tight"
                            )

                with ui.row().classes("items-center gap-2 flex-wrap"):
                    ui.label("Sincronizado con SWI-Prolog").classes(
                        "text-xs font-semibold text-teal-900 bg-teal-50 border border-teal-200 px-2.5 py-1 rounded-full"
                    )

        # --- Contenido principal ---
        with ui.column().classes(
            "w-full max-w-7xl mx-auto px-4 sm:px-6 py-6 gap-5"
        ):
            # Aviso de persistencia en memoria
            with ui.row().classes(
                "w-full items-start gap-2.5 rounded-xl bg-amber-50 border border-amber-200 px-4 py-3"
            ):
                ui.icon("memory", size="20px").classes("text-amber-800 mt-0.5")
                ui.label(
                    "Base de conocimiento activa en memoria: los cambios guardados se reflejan "
                    "inmediatamente en SWI-Prolog durante la ejecución actual y se pierden al reiniciar "
                    "el servidor o recargar Prolog desde disco."
                ).classes("text-xs sm:text-sm text-amber-950 leading-relaxed")

            # Navegación entre las 3 secciones claras
            tabs_container = ui.row().classes(
                "w-full items-center gap-2 flex-wrap border-b border-slate-200 pb-3"
            )
            seccion_container = ui.column().classes("w-full gap-5")

            with ui.row().classes(
                "w-full items-center justify-between gap-2 flex-wrap pt-4 mt-2 "
                "border-t border-slate-200 text-xs text-slate-500"
            ):
                ui.label(
                    "Logic Detective: Diagnóstico y Farmacia · Gestión de conocimiento en SWI-Prolog"
                )
                ui.label("HU-13 · Módulo Administrativo")

        # =====================================================================
        # CARGA DE DATOS DESDE LA API REAL
        # =====================================================================

        async def _cargar_casos(*, mantener_seleccion: bool = True) -> None:
            try:
                data = await admin_client.listar_casos_admin()
                estado["casos"] = list(data.get("casos") or [])
                estado["error_casos"] = None
            except ApiError as exc:
                estado["error_casos"] = formatear_error_admin(exc)
                return

            ids_disponibles = [str(c.get("caso_id")) for c in estado["casos"]]
            sel = estado["caso_seleccionado_id"]
            if not mantener_seleccion or sel not in ids_disponibles:
                estado["caso_seleccionado_id"] = (
                    ids_disponibles[0] if ids_disponibles else None
                )
            if estado["caso_seleccionado_id"]:
                await _cargar_detalle_caso(estado["caso_seleccionado_id"])
            else:
                estado["caso_detalle"] = None

        async def _cargar_detalle_caso(caso_id: str) -> None:
            estado["caso_seleccionado_id"] = caso_id
            try:
                detalle = await admin_client.obtener_caso_admin(caso_id)
                estado["caso_detalle"] = detalle
                estado["error_detalle"] = None
            except ApiError as exc:
                estado["error_detalle"] = formatear_error_admin(exc)

        async def _cargar_medicamentos() -> None:
            try:
                data = await admin_client.listar_medicamentos()
                estado["medicamentos"] = list(data.get("medicamentos") or [])
                estado["error_medicamentos"] = None
            except ApiError as exc:
                estado["error_medicamentos"] = formatear_error_admin(exc)

        async def _cargar_conocimiento() -> None:
            filtro = estado["kb_filtro_caso"]
            caso_param = None if not filtro or filtro == "__todos__" else str(filtro)
            try:
                data = await admin_client.obtener_conocimiento(caso_id=caso_param)
                estado["kb_data"] = data
                estado["error_kb"] = None
            except ApiError as exc:
                estado["error_kb"] = formatear_error_admin(exc)

        # =====================================================================
        # FORMULARIOS (CREAR Y EDITAR) — CONSERVAN DATOS ANTE ERRORES
        # =====================================================================

        def _abrir_form_caso(*, caso_existente: dict[str, Any] | None = None) -> None:
            es_edicion = caso_existente is not None
            caso_id_init = str(caso_existente.get("caso_id") or "") if es_edicion else ""
            titulo_init = str(caso_existente.get("titulo") or "") if es_edicion else ""
            dif_init = str(caso_existente.get("dificultad") or "intermedio") if es_edicion else "intermedio"
            motivo_init = str(caso_existente.get("motivo") or "") if es_edicion else ""

            enviando = {"activo": False}
            dialogo_card.clear()

            with dialogo_card:
                with ui.row().classes(
                    "w-full items-center justify-between gap-2 pb-3 mb-3 border-b border-slate-100"
                ):
                    ui.label(
                        f"Editar caso clínico ({caso_id_init})"
                        if es_edicion
                        else "Nuevo caso clínico"
                    ).classes("text-lg font-bold text-slate-900")
                    ui.button(
                        icon="close",
                        on_click=lambda: None if enviando["activo"] else dialogo_form.close(),
                    ).props("flat round dense size=sm color=blue-grey-7")

                error_box = ui.column().classes("w-full mb-3")

                with ui.column().classes("w-full gap-3"):
                    inp_id = ui.input(
                        label="ID del caso (átomo Prolog, ej.: caso_migrana) *",
                        value=caso_id_init,
                        placeholder="caso_ejemplo",
                    ).props("outlined dense").classes("w-full")
                    if es_edicion:
                        inp_id.disable()

                    inp_titulo = ui.input(
                        label="Título del caso *",
                        value=titulo_init,
                        placeholder="Cefalea intensa con fotofobia",
                    ).props("outlined dense").classes("w-full")

                    sel_dif = ui.select(
                        OPCIONES_DIFICULTAD,
                        value=dif_init if dif_init in OPCIONES_DIFICULTAD else "intermedio",
                        label="Dificultad *",
                    ).props("outlined dense").classes("w-full")

                    inp_motivo = ui.textarea(
                        label="Motivo de consulta *",
                        value=motivo_init,
                        placeholder="Descripción clínica inicial del cuadro del paciente.",
                    ).props("outlined autogrow rows=2").classes("w-full")

                    # Al crear un caso nuevo, la API acepta paciente inicial en la misma solicitud
                    chk_incluir_pac = None
                    pac_inputs: dict[str, Any] = {}
                    if not es_edicion:
                        chk_incluir_pac = ui.checkbox(
                            "Incluir ficha inicial del paciente en esta misma solicitud (opcional)",
                            value=False,
                        ).classes("text-sm font-medium text-slate-700 mt-1")
                        pac_panel = ui.column().classes(
                            "w-full gap-2.5 rounded-xl bg-slate-50 border border-slate-200 p-4"
                        )
                        pac_panel.bind_visibility_from(chk_incluir_pac, "value")
                        with pac_panel:
                            ui.label("Datos iniciales del paciente").classes(
                                "text-xs font-bold uppercase tracking-wide text-slate-600"
                            )
                            pac_inputs["nombre"] = ui.input(
                                label="Nombre del paciente *", placeholder="Carlos Vega"
                            ).props("outlined dense bg-color=white").classes("w-full")
                            with ui.element("div").classes(
                                "w-full grid grid-cols-1 sm:grid-cols-3 gap-2.5"
                            ):
                                pac_inputs["edad"] = ui.number(
                                    label="Edad (años) *", value=30, min=0, max=130, step=1
                                ).props("outlined dense bg-color=white").classes("w-full")
                                pac_inputs["peso"] = ui.number(
                                    label="Peso (kg) *", value=70, min=0.5, step=0.5
                                ).props("outlined dense bg-color=white").classes("w-full")
                                pac_inputs["embarazo"] = ui.select(
                                    OPCIONES_EMBARAZO, value="no", label="Embarazo"
                                ).props("outlined dense bg-color=white").classes("w-full")
                            pac_inputs["alergias"] = ui.input(
                                label="Alergias (átomos separados por coma)",
                                value="ninguna",
                            ).props("outlined dense bg-color=white").classes("w-full")
                            pac_inputs["cronicas"] = ui.input(
                                label="Enfermedades crónicas (separadas por coma)",
                                value="ninguna",
                            ).props("outlined dense bg-color=white").classes("w-full")
                            pac_inputs["meds"] = ui.input(
                                label="Medicamentos actuales (separados por coma)",
                                value="ninguno",
                            ).props("outlined dense bg-color=white").classes("w-full")

                with ui.row().classes("w-full justify-end gap-2 pt-4 mt-2 border-t border-slate-100"):
                    btn_cancel = ui.button(
                        "Cancelar",
                        on_click=lambda: None if enviando["activo"] else dialogo_form.close(),
                    ).props("outline no-caps color=blue-grey-8").classes("font-semibold rounded-lg px-4")
                    btn_save = ui.button(
                        "Guardar cambios" if es_edicion else "Crear caso",
                        icon="save",
                    ).props("unelevated no-caps color=teal-8").classes("font-bold rounded-lg px-4")

                    async def _guardar_caso_click() -> None:
                        if enviando["activo"]:
                            return
                        _mostrar_error_en_contenedor(error_box, None)

                        cid_val = str(inp_id.value or "").strip()
                        titulo_val = str(inp_titulo.value or "").strip()
                        dif_val = str(sel_dif.value or "intermedio")
                        motivo_val = str(inp_motivo.value or "").strip()

                        if not es_edicion and not cid_val:
                            _mostrar_error_en_contenedor(
                                error_box, "El ID del caso es obligatorio."
                            )
                            return
                        if not titulo_val:
                            _mostrar_error_en_contenedor(
                                error_box, "El título del caso es obligatorio."
                            )
                            return
                        if not motivo_val:
                            _mostrar_error_en_contenedor(
                                error_box, "El motivo de consulta es obligatorio."
                            )
                            return

                        paciente_payload: dict[str, Any] | None = None
                        if chk_incluir_pac is not None and chk_incluir_pac.value:
                            try:
                                paciente_payload = _construir_payload_paciente(
                                    pac_inputs["nombre"].value,
                                    pac_inputs["edad"].value,
                                    pac_inputs["peso"].value,
                                    str(pac_inputs["embarazo"].value or "no"),
                                    str(pac_inputs["alergias"].value or ""),
                                    str(pac_inputs["cronicas"].value or ""),
                                    str(pac_inputs["meds"].value or ""),
                                )
                            except ValueError as exc:
                                _mostrar_error_en_contenedor(error_box, str(exc))
                                return

                        enviando["activo"] = True
                        btn_save.disable()
                        btn_save.props("loading")
                        btn_cancel.disable()
                        try:
                            if es_edicion:
                                await admin_client.actualizar_caso(
                                    caso_id_init,
                                    {
                                        "titulo": titulo_val,
                                        "dificultad": dif_val,
                                        "motivo": motivo_val,
                                    },
                                )
                                objetivo_id = caso_id_init
                                msg_ok = f"Caso '{objetivo_id}' actualizado en Prolog."
                            else:
                                payload_create: dict[str, Any] = {
                                    "caso_id": cid_val,
                                    "titulo": titulo_val,
                                    "dificultad": dif_val,
                                    "motivo": motivo_val,
                                }
                                if paciente_payload is not None:
                                    payload_create["paciente"] = paciente_payload
                                res = await admin_client.crear_caso(payload_create)
                                objetivo_id = str(
                                    (res.get("caso") or {}).get("caso_id") or cid_val
                                )
                                msg_ok = f"Caso '{objetivo_id}' creado en Prolog."
                        except ApiError as exc:
                            _mostrar_error_en_contenedor(
                                error_box, formatear_error_admin(exc)
                            )
                            btn_save.props(remove="loading")
                            btn_save.enable()
                            btn_cancel.enable()
                            enviando["activo"] = False
                            return

                        enviando["activo"] = False
                        dialogo_form.close()
                        estado["caso_seleccionado_id"] = objetivo_id
                        await _cargar_casos(mantener_seleccion=True)
                        _renderizar_seccion_actual()
                        _notificar(msg_ok, tipo="positive")

                    btn_save.on_click(_guardar_caso_click)

            dialogo_form.open()

        def _abrir_form_paciente(
            caso_id: str, paciente_existente: dict[str, Any] | None
        ) -> None:
            es_edicion = paciente_existente is not None
            p = paciente_existente or {}
            enviando = {"activo": False}
            dialogo_card.clear()

            with dialogo_card:
                with ui.row().classes(
                    "w-full items-center justify-between gap-2 pb-3 mb-3 border-b border-slate-100"
                ):
                    ui.label(
                        f"Editar paciente de {caso_id}"
                        if es_edicion
                        else f"Registrar paciente para {caso_id}"
                    ).classes("text-lg font-bold text-slate-900")
                    ui.button(
                        icon="close",
                        on_click=lambda: None if enviando["activo"] else dialogo_form.close(),
                    ).props("flat round dense size=sm color=blue-grey-7")

                error_box = ui.column().classes("w-full mb-3")

                with ui.column().classes("w-full gap-3"):
                    inp_nombre = ui.input(
                        label="Nombre completo *",
                        value=str(p.get("nombre") or ""),
                        placeholder="Mateo Morales",
                    ).props("outlined dense").classes("w-full")

                    with ui.element("div").classes(
                        "w-full grid grid-cols-1 sm:grid-cols-3 gap-3"
                    ):
                        inp_edad = ui.number(
                            label="Edad (0-130 años) *",
                            value=p.get("edad") if p.get("edad") is not None else 30,
                            min=0,
                            max=130,
                            step=1,
                        ).props("outlined dense").classes("w-full")
                        inp_peso = ui.number(
                            label="Peso (kg, > 0) *",
                            value=p.get("peso_kg") if p.get("peso_kg") is not None else 70,
                            min=0.5,
                            step=0.5,
                        ).props("outlined dense").classes("w-full")
                        sel_emb = ui.select(
                            OPCIONES_EMBARAZO,
                            value=str(p.get("embarazo") or "no")
                            if str(p.get("embarazo") or "no") in OPCIONES_EMBARAZO
                            else "no",
                            label="Embarazo *",
                        ).props("outlined dense").classes("w-full")

                    inp_alergias = ui.input(
                        label="Alergias (átomos Prolog separados por coma)",
                        value=formatear_lista_texto(p.get("alergias")) or "ninguna",
                        placeholder="ninguna o penicilina, sulfonamidas",
                    ).props("outlined dense").classes("w-full")

                    inp_cronicas = ui.input(
                        label="Enfermedades crónicas (átomos separados por coma)",
                        value=formatear_lista_texto(p.get("enfermedades_cronicas")) or "ninguna",
                        placeholder="ninguna o gastritis_leve, hipertension_arterial",
                    ).props("outlined dense").classes("w-full")

                    inp_meds = ui.input(
                        label="Medicamentos actuales (átomos separados por coma)",
                        value=formatear_lista_texto(p.get("medicamentos_actuales")) or "ninguno",
                        placeholder="ninguno o omeprazol, warfarina",
                    ).props("outlined dense").classes("w-full")

                with ui.row().classes("w-full justify-end gap-2 pt-4 mt-2 border-t border-slate-100"):
                    btn_cancel = ui.button(
                        "Cancelar",
                        on_click=lambda: None if enviando["activo"] else dialogo_form.close(),
                    ).props("outline no-caps color=blue-grey-8").classes("font-semibold rounded-lg px-4")
                    btn_save = ui.button(
                        "Guardar paciente", icon="save"
                    ).props("unelevated no-caps color=teal-8").classes("font-bold rounded-lg px-4")

                    async def _guardar_pac_click() -> None:
                        if enviando["activo"]:
                            return
                        _mostrar_error_en_contenedor(error_box, None)
                        try:
                            payload = _construir_payload_paciente(
                                str(inp_nombre.value or ""),
                                inp_edad.value,
                                inp_peso.value,
                                str(sel_emb.value or "no"),
                                str(inp_alergias.value or ""),
                                str(inp_cronicas.value or ""),
                                str(inp_meds.value or ""),
                            )
                        except ValueError as exc:
                            _mostrar_error_en_contenedor(error_box, str(exc))
                            return

                        enviando["activo"] = True
                        btn_save.disable()
                        btn_save.props("loading")
                        btn_cancel.disable()
                        try:
                            await admin_client.guardar_paciente(caso_id, payload)
                        except ApiError as exc:
                            _mostrar_error_en_contenedor(
                                error_box, formatear_error_admin(exc)
                            )
                            btn_save.props(remove="loading")
                            btn_save.enable()
                            btn_cancel.enable()
                            enviando["activo"] = False
                            return

                        enviando["activo"] = False
                        dialogo_form.close()
                        await _cargar_casos(mantener_seleccion=True)
                        _renderizar_seccion_actual()
                        _notificar(
                            f"Ficha de paciente sincronizada en Prolog para '{caso_id}'.",
                            tipo="positive",
                        )

                    btn_save.on_click(_guardar_pac_click)

            dialogo_form.open()

        def _abrir_form_evidencia(
            caso_id: str, evidencia_existente: dict[str, Any] | None = None
        ) -> None:
            es_edicion = evidencia_existente is not None
            ev = evidencia_existente or {}
            ev_id_init = str(ev.get("evidencia_id") or "")
            enviando = {"activo": False}
            dialogo_card.clear()

            with dialogo_card:
                with ui.row().classes(
                    "w-full items-center justify-between gap-2 pb-3 mb-3 border-b border-slate-100"
                ):
                    ui.label(
                        f"Editar evidencia ({ev_id_init})"
                        if es_edicion
                        else f"Nueva evidencia para {caso_id}"
                    ).classes("text-lg font-bold text-slate-900")
                    ui.button(
                        icon="close",
                        on_click=lambda: None if enviando["activo"] else dialogo_form.close(),
                    ).props("flat round dense size=sm color=blue-grey-7")

                error_box = ui.column().classes("w-full mb-3")

                with ui.column().classes("w-full gap-3"):
                    inp_id = ui.input(
                        label="ID de evidencia (átomo Prolog, ej.: fiebre_alta, prueba_pcr) *",
                        value=ev_id_init,
                        placeholder="fiebre_alta",
                    ).props("outlined dense").classes("w-full")
                    if es_edicion:
                        inp_id.disable()

                    with ui.element("div").classes(
                        "w-full grid grid-cols-1 sm:grid-cols-3 gap-3"
                    ):
                        sel_tipo = ui.select(
                            OPCIONES_TIPO_EVIDENCIA,
                            value=str(ev.get("tipo") or "sintoma")
                            if str(ev.get("tipo") or "sintoma") in OPCIONES_TIPO_EVIDENCIA
                            else "sintoma",
                            label="Tipo *",
                        ).props("outlined dense").classes("w-full")

                        sel_valor = ui.select(
                            OPCIONES_VALOR_EVIDENCIA,
                            value=str(ev.get("valor") or "presente")
                            if str(ev.get("valor") or "presente") in OPCIONES_VALOR_EVIDENCIA
                            else "presente",
                            label="Resultado / valor *",
                        ).props("outlined dense").classes("w-full")

                        inp_horas = ui.number(
                            label="Tiempo de evolución (horas >= 0) *",
                            value=ev.get("tiempo_horas")
                            if ev.get("tiempo_horas") is not None
                            else 24,
                            min=0,
                            step=1,
                        ).props("outlined dense").classes("w-full")

                    inp_desc = ui.textarea(
                        label="Descripción clínica *",
                        value=str(ev.get("descripcion") or ""),
                        placeholder="Fiebre de 39 C desde hace 24 horas.",
                    ).props("outlined autogrow rows=2").classes("w-full")

                with ui.row().classes("w-full justify-end gap-2 pt-4 mt-2 border-t border-slate-100"):
                    btn_cancel = ui.button(
                        "Cancelar",
                        on_click=lambda: None if enviando["activo"] else dialogo_form.close(),
                    ).props("outline no-caps color=blue-grey-8").classes("font-semibold rounded-lg px-4")
                    btn_save = ui.button(
                        "Guardar evidencia", icon="save"
                    ).props("unelevated no-caps color=teal-8").classes("font-bold rounded-lg px-4")

                    async def _guardar_ev_click() -> None:
                        if enviando["activo"]:
                            return
                        _mostrar_error_en_contenedor(error_box, None)

                        ev_id_val = str(inp_id.value or "").strip()
                        tipo_val = str(sel_tipo.value or "sintoma")
                        valor_val = str(sel_valor.value or "presente")
                        desc_val = str(inp_desc.value or "").strip()

                        if not es_edicion and not ev_id_val:
                            _mostrar_error_en_contenedor(
                                error_box, "El ID de evidencia es obligatorio."
                            )
                            return
                        if inp_horas.value is None or str(inp_horas.value).strip() == "":
                            _mostrar_error_en_contenedor(
                                error_box, "El tiempo en horas es obligatorio."
                            )
                            return
                        try:
                            horas_int = int(float(str(inp_horas.value).strip()))
                        except ValueError:
                            _mostrar_error_en_contenedor(
                                error_box, "El tiempo en horas debe ser un número entero."
                            )
                            return
                        if horas_int < 0:
                            _mostrar_error_en_contenedor(
                                error_box, "El tiempo en horas debe ser mayor o igual a 0."
                            )
                            return
                        if not desc_val:
                            _mostrar_error_en_contenedor(
                                error_box, "La descripción clínica es obligatoria."
                            )
                            return

                        enviando["activo"] = True
                        btn_save.disable()
                        btn_save.props("loading")
                        btn_cancel.disable()
                        try:
                            if es_edicion:
                                await admin_client.actualizar_evidencia(
                                    caso_id,
                                    ev_id_init,
                                    {
                                        "tipo": tipo_val,
                                        "valor": valor_val,
                                        "tiempo_horas": horas_int,
                                        "descripcion": desc_val,
                                    },
                                )
                                msg_ok = f"Evidencia '{ev_id_init}' actualizada en Prolog."
                            else:
                                await admin_client.crear_evidencia(
                                    caso_id,
                                    {
                                        "evidencia_id": ev_id_val,
                                        "tipo": tipo_val,
                                        "valor": valor_val,
                                        "tiempo_horas": horas_int,
                                        "descripcion": desc_val,
                                    },
                                )
                                msg_ok = f"Evidencia '{ev_id_val}' creada en Prolog."
                        except ApiError as exc:
                            _mostrar_error_en_contenedor(
                                error_box, formatear_error_admin(exc)
                            )
                            btn_save.props(remove="loading")
                            btn_save.enable()
                            btn_cancel.enable()
                            enviando["activo"] = False
                            return

                        enviando["activo"] = False
                        dialogo_form.close()
                        await _cargar_casos(mantener_seleccion=True)
                        _renderizar_seccion_actual()
                        _notificar(msg_ok, tipo="positive")

                    btn_save.on_click(_guardar_ev_click)

            dialogo_form.open()

        def _abrir_form_declaracion(
            caso_id: str, decl_existente: dict[str, Any] | None = None
        ) -> None:
            es_edicion = decl_existente is not None
            d = decl_existente or {}
            decl_id_init = str(d.get("declaracion_id") or "")
            enviando = {"activo": False}
            dialogo_card.clear()

            with dialogo_card:
                with ui.row().classes(
                    "w-full items-center justify-between gap-2 pb-3 mb-3 border-b border-slate-100"
                ):
                    ui.label(
                        f"Editar declaración ({decl_id_init})"
                        if es_edicion
                        else f"Nueva declaración para {caso_id}"
                    ).classes("text-lg font-bold text-slate-900")
                    ui.button(
                        icon="close",
                        on_click=lambda: None if enviando["activo"] else dialogo_form.close(),
                    ).props("flat round dense size=sm color=blue-grey-7")

                if es_edicion:
                    ui.label(
                        "La actualización usa la operación upsert nativa de Prolog "
                        "(POST /api/admin/casos/{caso_id}/declaraciones con el mismo declaracion_id)."
                    ).classes("text-xs text-slate-500 mb-3")

                error_box = ui.column().classes("w-full mb-3")

                with ui.column().classes("w-full gap-3"):
                    inp_id = ui.input(
                        label="ID de declaración (átomo Prolog, ej.: decl_p1) *",
                        value=decl_id_init,
                        placeholder="decl_p1",
                    ).props("outlined dense").classes("w-full")
                    if es_edicion:
                        inp_id.disable()

                    with ui.element("div").classes(
                        "w-full grid grid-cols-1 sm:grid-cols-2 gap-3"
                    ):
                        sel_emisor = ui.select(
                            OPCIONES_EMISOR,
                            value=str(d.get("emisor") or "paciente")
                            if str(d.get("emisor") or "paciente") in OPCIONES_EMISOR
                            else "paciente",
                            label="Emisor *",
                        ).props("outlined dense").classes("w-full")

                        inp_clave = ui.input(
                            label="Afirmación clave (átomo Prolog) *",
                            value=str(d.get("afirmacion_clave") or ""),
                            placeholder="niega_viajes",
                        ).props("outlined dense").classes("w-full")

                    inp_texto = ui.textarea(
                        label="Texto de la declaración *",
                        value=str(d.get("texto") or ""),
                        placeholder="No he viajado recientemente fuera de la ciudad.",
                    ).props("outlined autogrow rows=2").classes("w-full")

                with ui.row().classes("w-full justify-end gap-2 pt-4 mt-2 border-t border-slate-100"):
                    btn_cancel = ui.button(
                        "Cancelar",
                        on_click=lambda: None if enviando["activo"] else dialogo_form.close(),
                    ).props("outline no-caps color=blue-grey-8").classes("font-semibold rounded-lg px-4")
                    btn_save = ui.button(
                        "Guardar declaración", icon="save"
                    ).props("unelevated no-caps color=teal-8").classes("font-bold rounded-lg px-4")

                    async def _guardar_decl_click() -> None:
                        if enviando["activo"]:
                            return
                        _mostrar_error_en_contenedor(error_box, None)

                        did_val = decl_id_init if es_edicion else str(inp_id.value or "").strip()
                        emisor_val = str(sel_emisor.value or "paciente")
                        clave_val = str(inp_clave.value or "").strip()
                        texto_val = str(inp_texto.value or "").strip()

                        if not did_val:
                            _mostrar_error_en_contenedor(
                                error_box, "El ID de declaración es obligatorio."
                            )
                            return
                        if not clave_val:
                            _mostrar_error_en_contenedor(
                                error_box, "La afirmación clave es obligatoria."
                            )
                            return
                        if not texto_val:
                            _mostrar_error_en_contenedor(
                                error_box, "El texto de la declaración es obligatorio."
                            )
                            return

                        enviando["activo"] = True
                        btn_save.disable()
                        btn_save.props("loading")
                        btn_cancel.disable()
                        try:
                            await admin_client.guardar_declaracion(
                                caso_id,
                                {
                                    "declaracion_id": did_val,
                                    "emisor": emisor_val,
                                    "afirmacion_clave": clave_val,
                                    "texto": texto_val,
                                },
                            )
                        except ApiError as exc:
                            _mostrar_error_en_contenedor(
                                error_box, formatear_error_admin(exc)
                            )
                            btn_save.props(remove="loading")
                            btn_save.enable()
                            btn_cancel.enable()
                            enviando["activo"] = False
                            return

                        enviando["activo"] = False
                        dialogo_form.close()
                        await _cargar_casos(mantener_seleccion=True)
                        _renderizar_seccion_actual()
                        _notificar(
                            f"Declaración '{did_val}' {'actualizada' if es_edicion else 'creada'} en Prolog.",
                            tipo="positive",
                        )

                    btn_save.on_click(_guardar_decl_click)

            dialogo_form.open()

        async def _abrir_form_medicamento(med_id_editar: str | None = None) -> None:
            es_edicion = med_id_editar is not None
            med: dict[str, Any] = {}
            if es_edicion:
                try:
                    med = await admin_client.obtener_medicamento(med_id_editar)
                except ApiError as exc:
                    _notificar(formatear_error_admin(exc), tipo="negative")
                    return

            emb_proh_init, edad_min_init, otras_rest_init = descomponer_restricciones(
                med.get("restricciones")
            )
            enviando = {"activo": False}
            dialogo_card.clear()

            with dialogo_card:
                with ui.row().classes(
                    "w-full items-center justify-between gap-2 pb-3 mb-3 border-b border-slate-100"
                ):
                    ui.label(
                        f"Editar medicamento ({med_id_editar})"
                        if es_edicion
                        else "Nuevo medicamento"
                    ).classes("text-lg font-bold text-slate-900")
                    ui.button(
                        icon="close",
                        on_click=lambda: None if enviando["activo"] else dialogo_form.close(),
                    ).props("flat round dense size=sm color=blue-grey-7")

                error_box = ui.column().classes("w-full mb-3")

                with ui.column().classes("w-full gap-3"):
                    inp_id = ui.input(
                        label="ID del medicamento (átomo Prolog, ej.: acetaminofen_iv) *",
                        value=str(med.get("medicamento_id") or ""),
                        placeholder="med_ejemplo",
                    ).props("outlined dense").classes("w-full")
                    if es_edicion:
                        inp_id.disable()

                    inp_nombre = ui.input(
                        label="Nombre comercial / legible *",
                        value=str(med.get("nombre") or ""),
                        placeholder="Paracetamol IV",
                    ).props("outlined dense").classes("w-full")

                    with ui.element("div").classes(
                        "w-full grid grid-cols-1 sm:grid-cols-2 gap-3"
                    ):
                        inp_pa = ui.input(
                            label="Principio activo (átomo Prolog) *",
                            value=str(med.get("principio_activo") or ""),
                            placeholder="acetaminofen",
                        ).props("outlined dense").classes("w-full")

                        inp_clase = ui.input(
                            label="Clase farmacológica (átomo Prolog) *",
                            value=str(med.get("clase") or ""),
                            placeholder="analgesico_antipiretico",
                        ).props("outlined dense").classes("w-full")

                    inp_dosis = ui.input(
                        label="Dosis de referencia *",
                        value=str(med.get("dosis_referencia") or ""),
                        placeholder="500 mg cada 8 horas vía oral",
                    ).props("outlined dense").classes("w-full")

                    inp_ind = ui.input(
                        label="Indicaciones (átomos de enfermedades separados por coma)",
                        value=formatear_lista_texto(med.get("indicaciones")),
                        placeholder="dengue, influenza",
                    ).props("outlined dense").classes("w-full")

                    inp_contra = ui.input(
                        label="Contraindicaciones (átomos separados por coma)",
                        value=formatear_lista_texto(med.get("contraindicaciones")),
                        placeholder="gastritis, insuficiencia_hepatica_severa",
                    ).props("outlined dense").classes("w-full")

                    with ui.column().classes(
                        "w-full gap-2 rounded-xl bg-slate-50 border border-slate-200 p-3.5"
                    ):
                        ui.label("Restricciones de seguridad").classes(
                            "text-xs font-bold uppercase tracking-wide text-slate-600"
                        )
                        chk_emb_proh = ui.checkbox(
                            "Prohibido en embarazo (embarazo_prohibido)",
                            value=emb_proh_init,
                        )
                        with ui.element("div").classes(
                            "w-full grid grid-cols-1 sm:grid-cols-2 gap-3"
                        ):
                            inp_edad_min = ui.number(
                                label="Edad mínima en años (genera edad_min(N))",
                                value=edad_min_init,
                                min=0,
                                max=120,
                                step=1,
                            ).props("outlined dense bg-color=white clearable").classes("w-full")
                            inp_otras_rest = ui.input(
                                label="Otras restricciones (opcional, separadas por coma)",
                                value=otras_rest_init,
                                placeholder="lactancia_precaucion",
                            ).props("outlined dense bg-color=white").classes("w-full")

                with ui.row().classes("w-full justify-end gap-2 pt-4 mt-2 border-t border-slate-100"):
                    btn_cancel = ui.button(
                        "Cancelar",
                        on_click=lambda: None if enviando["activo"] else dialogo_form.close(),
                    ).props("outline no-caps color=blue-grey-8").classes("font-semibold rounded-lg px-4")
                    btn_save = ui.button(
                        "Guardar medicamento", icon="save"
                    ).props("unelevated no-caps color=teal-8").classes("font-bold rounded-lg px-4")

                    async def _guardar_med_click() -> None:
                        if enviando["activo"]:
                            return
                        _mostrar_error_en_contenedor(error_box, None)

                        mid_val = (
                            str(med_id_editar)
                            if es_edicion
                            else str(inp_id.value or "").strip()
                        )
                        nombre_val = str(inp_nombre.value or "").strip()
                        pa_val = str(inp_pa.value or "").strip()
                        clase_val = str(inp_clase.value or "").strip()
                        dosis_val = str(inp_dosis.value or "").strip()

                        if not mid_val:
                            _mostrar_error_en_contenedor(
                                error_box, "El ID del medicamento es obligatorio."
                            )
                            return
                        if not nombre_val:
                            _mostrar_error_en_contenedor(
                                error_box, "El nombre del medicamento es obligatorio."
                            )
                            return
                        if not pa_val:
                            _mostrar_error_en_contenedor(
                                error_box, "El principio activo es obligatorio."
                            )
                            return
                        if not clase_val:
                            _mostrar_error_en_contenedor(
                                error_box, "La clase farmacológica es obligatoria."
                            )
                            return
                        if not dosis_val:
                            _mostrar_error_en_contenedor(
                                error_box, "La dosis de referencia es obligatoria."
                            )
                            return

                        try:
                            restricciones_lista = construir_restricciones(
                                bool(chk_emb_proh.value),
                                inp_edad_min.value,
                                str(inp_otras_rest.value or ""),
                            )
                        except ValueError as exc:
                            _mostrar_error_en_contenedor(error_box, str(exc))
                            return

                        cuerpo_base = {
                            "nombre": nombre_val,
                            "principio_activo": pa_val,
                            "clase": clase_val,
                            "indicaciones": parsear_lista_texto(str(inp_ind.value or "")),
                            "contraindicaciones": parsear_lista_texto(
                                str(inp_contra.value or "")
                            ),
                            "restricciones": restricciones_lista,
                            "dosis_referencia": dosis_val,
                        }

                        enviando["activo"] = True
                        btn_save.disable()
                        btn_save.props("loading")
                        btn_cancel.disable()
                        try:
                            if es_edicion:
                                await admin_client.actualizar_medicamento(
                                    mid_val, cuerpo_base
                                )
                                msg_ok = f"Medicamento '{mid_val}' actualizado en Prolog."
                            else:
                                await admin_client.crear_medicamento(
                                    {"medicamento_id": mid_val, **cuerpo_base}
                                )
                                msg_ok = f"Medicamento '{mid_val}' creado en Prolog."
                        except ApiError as exc:
                            _mostrar_error_en_contenedor(
                                error_box, formatear_error_admin(exc)
                            )
                            btn_save.props(remove="loading")
                            btn_save.enable()
                            btn_cancel.enable()
                            enviando["activo"] = False
                            return

                        enviando["activo"] = False
                        dialogo_form.close()
                        await _cargar_medicamentos()
                        _renderizar_seccion_actual()
                        _notificar(msg_ok, tipo="positive")

                    btn_save.on_click(_guardar_med_click)

            dialogo_form.open()

        # =====================================================================
        # RENDERIZADO DE LAS 3 SECCIONES
        # =====================================================================

        def _renderizar_tabs() -> None:
            tabs_container.clear()
            secciones = [
                ("casos", "Casos clínicos", "folder_open"),
                ("medicamentos", "Medicamentos", "medication"),
                ("conocimiento", "Base de conocimiento", "code"),
            ]
            with tabs_container:
                for clave, etiqueta, icono in secciones:
                    activa = estado["seccion_activa"] == clave

                    async def _cambiar(_e: Any, destino: str = clave) -> None:
                        estado["seccion_activa"] = destino
                        _renderizar_tabs()
                        if destino == "casos":
                            await _cargar_casos(mantener_seleccion=True)
                        elif destino == "medicamentos":
                            await _cargar_medicamentos()
                        elif destino == "conocimiento":
                            await _cargar_casos(mantener_seleccion=True)
                            await _cargar_conocimiento()
                        _renderizar_seccion_actual()

                    btn = ui.button(etiqueta, icon=icono, on_click=_cambiar)
                    if activa:
                        btn.props("unelevated no-caps color=teal-8").classes(
                            "font-bold rounded-xl px-4"
                        )
                    else:
                        btn.props("outline no-caps color=blue-grey-8").classes(
                            "font-semibold rounded-xl px-4"
                        )

        def _renderizar_seccion_casos() -> None:
            with seccion_container:
                if estado["error_casos"]:
                    with ui.card().classes(
                        "w-full bg-rose-50 border border-rose-200 rounded-2xl p-5 shadow-none"
                    ):
                        with ui.row().classes(
                            "w-full items-center justify-between gap-3 flex-wrap"
                        ):
                            ui.label(str(estado["error_casos"])).classes(
                                "text-sm text-rose-900"
                            )

                            async def _retry_casos() -> None:
                                await _cargar_casos(mantener_seleccion=True)
                                _renderizar_seccion_actual()

                            ui.button(
                                "Reintentar", icon="refresh", on_click=_retry_casos
                            ).props("unelevated dense no-caps color=red-8")

                with ui.element("div").classes(
                    "w-full grid grid-cols-1 lg:grid-cols-12 gap-5 items-start"
                ):
                    # Columna izquierda: Lista de casos clínicos
                    with ui.card().classes(
                        "lg:col-span-4 w-full bg-white border border-slate-200 rounded-2xl p-5 shadow-sm flex flex-col gap-3"
                    ):
                        with ui.row().classes(
                            "w-full items-center justify-between gap-2 flex-wrap"
                        ):
                            with ui.row().classes("items-center gap-2"):
                                ui.icon("folder_open", size="22px").classes("text-teal-700")
                                ui.label(
                                    f"Casos clínicos ({len(estado['casos'])})"
                                ).classes("text-base font-bold text-slate-900")
                            with ui.row().classes("items-center gap-1.5"):
                                ui.button(
                                    "Nuevo caso",
                                    icon="add",
                                    on_click=lambda: _abrir_form_caso(caso_existente=None),
                                ).props("unelevated dense no-caps color=teal-8").classes(
                                    "font-semibold rounded-lg px-3"
                                )

                                async def _refrescar_casos() -> None:
                                    await _cargar_casos(mantener_seleccion=True)
                                    _renderizar_seccion_actual()

                                ui.button(
                                    icon="refresh", on_click=_refrescar_casos
                                ).props("flat round dense color=teal-8")

                        if not estado["casos"]:
                            ui.label(
                                "No hay casos clínicos registrados en Prolog."
                            ).classes("text-sm text-slate-500")
                        else:
                            with ui.column().classes("w-full gap-2"):
                                for c in estado["casos"]:
                                    cid = str(c.get("caso_id") or "")
                                    seleccionado = cid == estado["caso_seleccionado_id"]
                                    dif_raw = str(c.get("dificultad") or "intermedio").lower()
                                    dif_lbl, dif_cls = DIFICULTAD_UI.get(
                                        dif_raw,
                                        (dif_raw.capitalize(), "bg-slate-100 text-slate-700"),
                                    )
                                    conteos = c.get("conteos") or {}
                                    pac_c = c.get("paciente")

                                    async def _seleccionar(
                                        _e: Any, elegido: str = cid
                                    ) -> None:
                                        await _cargar_detalle_caso(elegido)
                                        _renderizar_seccion_actual()

                                    card_cls = (
                                        "bg-teal-50 border-teal-400 ring-1 ring-teal-300"
                                        if seleccionado
                                        else "bg-slate-50/70 border-slate-200 hover:border-teal-300"
                                    )
                                    with ui.element("div").classes(
                                        f"w-full rounded-xl border p-3.5 cursor-pointer transition {card_cls}"
                                    ).on("click", _seleccionar):
                                        with ui.row().classes(
                                            "w-full items-center justify-between gap-2 flex-wrap"
                                        ):
                                            ui.label(str(c.get("titulo") or cid)).classes(
                                                "text-sm font-bold text-slate-900"
                                            )
                                            ui.label(dif_lbl).classes(
                                                f"text-[11px] font-semibold px-2 py-0.5 rounded-full {dif_cls}"
                                            )
                                        ui.label(cid).classes(
                                            "text-xs font-mono text-slate-500 mt-0.5"
                                        )
                                        pac_txt = (
                                            f"Paciente: {pac_c.get('nombre')}"
                                            if isinstance(pac_c, dict) and pac_c.get("nombre")
                                            else "Sin paciente asignado"
                                        )
                                        ui.label(
                                            f"{pac_txt} · Evidencias: {conteos.get('evidencias', 0)} · "
                                            f"Declaraciones: {conteos.get('declaraciones', 0)}"
                                        ).classes("text-[11px] text-slate-500 mt-1")

                    # Columna derecha: Detalle y gestión del caso seleccionado
                    with ui.column().classes("lg:col-span-8 w-full gap-5"):
                        if estado["error_detalle"]:
                            with ui.card().classes(
                                "w-full bg-rose-50 border border-rose-200 rounded-2xl p-5 shadow-none"
                            ):
                                ui.label(str(estado["error_detalle"])).classes(
                                    "text-sm text-rose-900"
                                )

                        detalle = estado["caso_detalle"]
                        if not isinstance(detalle, dict) or not detalle.get("caso"):
                            with ui.card().classes(
                                "w-full bg-white border border-dashed border-slate-300 rounded-2xl p-8 shadow-none text-center"
                            ):
                                ui.label(
                                    "Seleccioná un caso clínico del listado o creá uno nuevo para editar sus datos."
                                ).classes("text-sm text-slate-600")
                            return

                        caso_obj = detalle["caso"]
                        cid_sel = str(caso_obj["caso_id"])
                        paciente_obj = detalle.get("paciente")
                        evidencias_list = list(detalle.get("evidencias") or [])
                        declaraciones_list = list(detalle.get("declaraciones") or [])
                        dif_sel = str(caso_obj.get("dificultad") or "intermedio").lower()
                        dif_lbl_s, dif_cls_s = DIFICULTAD_UI.get(
                            dif_sel, (dif_sel.capitalize(), "bg-slate-100 text-slate-700")
                        )

                        # 1A. Metadatos del caso
                        with ui.card().classes(
                            "w-full bg-white border border-slate-200 rounded-2xl p-5 shadow-sm flex flex-col gap-3"
                        ):
                            with ui.row().classes(
                                "w-full items-start justify-between gap-3 flex-wrap"
                            ):
                                with ui.column().classes("gap-1"):
                                    with ui.row().classes("items-center gap-2 flex-wrap"):
                                        ui.label(cid_sel).classes(
                                            "text-xs font-mono font-semibold text-teal-900 bg-teal-50 border border-teal-200 px-2.5 py-0.5 rounded-full"
                                        )
                                        ui.label(dif_lbl_s).classes(
                                            f"text-xs font-semibold px-2.5 py-0.5 rounded-full {dif_cls_s}"
                                        )
                                    ui.label(str(caso_obj.get("titulo") or "")).classes(
                                        "text-xl font-extrabold text-slate-900"
                                    )
                                ui.button(
                                    "Editar caso",
                                    icon="edit",
                                    on_click=lambda c=caso_obj: _abrir_form_caso(
                                        caso_existente=c
                                    ),
                                ).props("outline dense no-caps color=teal-8").classes(
                                    "font-semibold rounded-lg px-3"
                                )
                            ui.label(str(caso_obj.get("motivo") or "")).classes(
                                "text-sm text-slate-600 leading-relaxed"
                            )

                        # 1B. Paciente asociado
                        with ui.card().classes(
                            "w-full bg-white border border-slate-200 rounded-2xl p-5 shadow-sm flex flex-col gap-3"
                        ):
                            with ui.row().classes(
                                "w-full items-center justify-between gap-2 flex-wrap"
                            ):
                                with ui.row().classes("items-center gap-2"):
                                    ui.icon("person", size="22px").classes("text-teal-700")
                                    ui.label("Paciente del caso").classes(
                                        "text-base font-bold text-slate-900"
                                    )
                                ui.button(
                                    "Editar paciente" if paciente_obj else "Registrar paciente",
                                    icon="edit" if paciente_obj else "add",
                                    on_click=lambda cid=cid_sel, p=paciente_obj: _abrir_form_paciente(
                                        cid, p
                                    ),
                                ).props("outline dense no-caps color=teal-8").classes(
                                    "font-semibold rounded-lg px-3"
                                )

                            if not paciente_obj:
                                ui.label(
                                    "Este caso todavía no tiene una ficha de paciente registrada."
                                ).classes(
                                    "text-sm text-slate-500 bg-slate-50 border border-dashed border-slate-200 rounded-xl p-4 w-full"
                                )
                            else:
                                emb_txt = (
                                    "Sí"
                                    if str(paciente_obj.get("embarazo") or "no").lower() == "si"
                                    else "No"
                                )
                                with ui.element("div").classes(
                                    "w-full grid grid-cols-2 sm:grid-cols-4 gap-2.5"
                                ):
                                    for lbl, val in (
                                        ("Nombre", str(paciente_obj.get("nombre") or "—")),
                                        ("Edad", f"{paciente_obj.get('edad', '—')} años"),
                                        ("Peso", f"{paciente_obj.get('peso_kg', '—')} kg"),
                                        ("Embarazo", emb_txt),
                                    ):
                                        with ui.element("div").classes(
                                            "rounded-xl bg-slate-50 border border-slate-200 px-3 py-2"
                                        ):
                                            ui.label(lbl).classes("text-xs text-slate-500")
                                            ui.label(val).classes(
                                                "text-sm font-bold text-slate-900"
                                            )
                                with ui.column().classes("w-full gap-1 text-xs text-slate-700"):
                                    ui.label(
                                        f"Alergias: {formatear_lista_texto(paciente_obj.get('alergias')) or 'ninguna'}"
                                    )
                                    ui.label(
                                        f"Enfermedades crónicas: {formatear_lista_texto(paciente_obj.get('enfermedades_cronicas')) or 'ninguna'}"
                                    )
                                    ui.label(
                                        f"Medicamentos actuales: {formatear_lista_texto(paciente_obj.get('medicamentos_actuales')) or 'ninguno'}"
                                    )

                        # 1C. Evidencias (Síntomas, Signos y Pruebas)
                        with ui.card().classes(
                            "w-full bg-white border border-slate-200 rounded-2xl p-5 shadow-sm flex flex-col gap-3"
                        ):
                            with ui.row().classes(
                                "w-full items-center justify-between gap-2 flex-wrap"
                            ):
                                with ui.row().classes("items-center gap-2"):
                                    ui.icon("science", size="22px").classes("text-teal-700")
                                    ui.label(
                                        f"Evidencias: síntomas, signos y pruebas ({len(evidencias_list)})"
                                    ).classes("text-base font-bold text-slate-900")
                                ui.button(
                                    "Nueva evidencia",
                                    icon="add",
                                    on_click=lambda cid=cid_sel: _abrir_form_evidencia(
                                        cid, None
                                    ),
                                ).props("unelevated dense no-caps color=teal-8").classes(
                                    "font-semibold rounded-lg px-3"
                                )

                            # Filtro visual por tipo
                            with ui.row().classes("items-center gap-1.5 flex-wrap"):
                                for f_key, f_lbl in (
                                    ("todas", "Todas"),
                                    ("sintoma", "Síntomas"),
                                    ("signo", "Signos"),
                                    ("prueba", "Pruebas"),
                                ):
                                    activo_f = estado["filtro_tipo_evidencia"] == f_key

                                    def _set_filtro_ev(
                                        _e: Any, fk: str = f_key
                                    ) -> None:
                                        estado["filtro_tipo_evidencia"] = fk
                                        _renderizar_seccion_actual()

                                    b_f = ui.button(f_lbl, on_click=_set_filtro_ev)
                                    b_f.props(
                                        f"{'unelevated' if activo_f else 'flat'} dense no-caps "
                                        f"color={'teal-8' if activo_f else 'blue-grey-7'}"
                                    ).classes("text-xs rounded-full px-3")

                            evs_filtradas = [
                                ev
                                for ev in evidencias_list
                                if estado["filtro_tipo_evidencia"] == "todas"
                                or ev.get("tipo") == estado["filtro_tipo_evidencia"]
                            ]

                            if not evs_filtradas:
                                ui.label(
                                    "No hay evidencias registradas para este filtro."
                                ).classes(
                                    "text-sm text-slate-500 bg-slate-50 border border-dashed border-slate-200 rounded-xl p-4 w-full"
                                )
                            else:
                                with ui.column().classes("w-full gap-2"):
                                    for ev in evs_filtradas:
                                        tipo_lbl, tipo_cls = ESTILO_TIPO_EVIDENCIA.get(
                                            str(ev.get("tipo") or ""),
                                            (str(ev.get("tipo") or ""), "bg-slate-100 text-slate-700"),
                                        )
                                        val_lbl, val_cls = ESTILO_VALOR_EVIDENCIA.get(
                                            str(ev.get("valor") or ""),
                                            (str(ev.get("valor") or ""), "bg-slate-100 text-slate-700"),
                                        )
                                        with ui.element("div").classes(
                                            "w-full rounded-xl bg-slate-50 border border-slate-200 p-3.5"
                                        ):
                                            with ui.row().classes(
                                                "w-full items-start justify-between gap-2 flex-wrap"
                                            ):
                                                with ui.column().classes("gap-1 flex-1 min-w-[200px]"):
                                                    with ui.row().classes(
                                                        "items-center gap-2 flex-wrap"
                                                    ):
                                                        ui.label(tipo_lbl).classes(
                                                            f"text-xs font-semibold px-2.5 py-0.5 rounded-full {tipo_cls}"
                                                        )
                                                        ui.label(val_lbl).classes(
                                                            f"text-xs font-semibold px-2.5 py-0.5 rounded-full {val_cls}"
                                                        )
                                                        ui.label(
                                                            f"{ev.get('tiempo_horas', 0)} h"
                                                        ).classes("text-xs text-slate-500 font-medium")
                                                        ui.label(
                                                            str(ev.get("evidencia_id") or "")
                                                        ).classes("text-xs font-mono text-slate-400")
                                                    ui.label(
                                                        str(ev.get("descripcion") or "")
                                                    ).classes("text-sm text-slate-800")

                                                ui.button(
                                                    "Editar",
                                                    icon="edit",
                                                    on_click=lambda cid=cid_sel, e_obj=ev: _abrir_form_evidencia(
                                                        cid, e_obj
                                                    ),
                                                ).props("flat dense no-caps color=teal-8").classes(
                                                    "font-semibold rounded-lg"
                                                )

                        # 1D. Declaraciones (Testimonios)
                        with ui.card().classes(
                            "w-full bg-white border border-slate-200 rounded-2xl p-5 shadow-sm flex flex-col gap-3"
                        ):
                            with ui.row().classes(
                                "w-full items-center justify-between gap-2 flex-wrap"
                            ):
                                with ui.row().classes("items-center gap-2"):
                                    ui.icon("record_voice_over", size="22px").classes(
                                        "text-teal-700"
                                    )
                                    ui.label(
                                        f"Declaraciones ({len(declaraciones_list)})"
                                    ).classes("text-base font-bold text-slate-900")
                                ui.button(
                                    "Nueva declaración",
                                    icon="add",
                                    on_click=lambda cid=cid_sel: _abrir_form_declaracion(
                                        cid, None
                                    ),
                                ).props("unelevated dense no-caps color=teal-8").classes(
                                    "font-semibold rounded-lg px-3"
                                )

                            if not declaraciones_list:
                                ui.label(
                                    "Este caso todavía no tiene declaraciones registradas."
                                ).classes(
                                    "text-sm text-slate-500 bg-slate-50 border border-dashed border-slate-200 rounded-xl p-4 w-full"
                                )
                            else:
                                with ui.column().classes("w-full gap-2"):
                                    for decl in declaraciones_list:
                                        em = str(decl.get("emisor") or "paciente")
                                        em_cls = (
                                            "bg-teal-50 text-teal-800 border border-teal-200"
                                            if em == "paciente"
                                            else "bg-indigo-50 text-indigo-800 border border-indigo-200"
                                        )
                                        with ui.element("div").classes(
                                            "w-full rounded-xl bg-slate-50 border border-slate-200 p-3.5"
                                        ):
                                            with ui.row().classes(
                                                "w-full items-start justify-between gap-2 flex-wrap"
                                            ):
                                                with ui.column().classes("gap-1 flex-1 min-w-[200px]"):
                                                    with ui.row().classes(
                                                        "items-center gap-2 flex-wrap"
                                                    ):
                                                        ui.label(
                                                            OPCIONES_EMISOR.get(em, em.capitalize())
                                                        ).classes(
                                                            f"text-xs font-semibold px-2.5 py-0.5 rounded-full {em_cls}"
                                                        )
                                                        ui.label(
                                                            f"{decl.get('declaracion_id', '')} · {decl.get('afirmacion_clave', '')}"
                                                        ).classes("text-xs font-mono text-slate-500")
                                                    ui.label(
                                                        f"«{decl.get('texto', '')}»"
                                                    ).classes("text-sm text-slate-800 italic")

                                                ui.button(
                                                    "Editar",
                                                    icon="edit",
                                                    on_click=lambda cid=cid_sel, d_obj=decl: _abrir_form_declaracion(
                                                        cid, d_obj
                                                    ),
                                                ).props("flat dense no-caps color=teal-8").classes(
                                                    "font-semibold rounded-lg"
                                                )

        def _renderizar_seccion_medicamentos() -> None:
            with seccion_container:
                if estado["error_medicamentos"]:
                    with ui.card().classes(
                        "w-full bg-rose-50 border border-rose-200 rounded-2xl p-5 shadow-none"
                    ):
                        with ui.row().classes(
                            "w-full items-center justify-between gap-3 flex-wrap"
                        ):
                            ui.label(str(estado["error_medicamentos"])).classes(
                                "text-sm text-rose-900"
                            )

                            async def _retry_meds() -> None:
                                await _cargar_medicamentos()
                                _renderizar_seccion_actual()

                            ui.button(
                                "Reintentar", icon="refresh", on_click=_retry_meds
                            ).props("unelevated dense no-caps color=red-8")

                with ui.card().classes(
                    "w-full bg-white border border-slate-200 rounded-2xl p-5 shadow-sm flex flex-col gap-4"
                ):
                    with ui.row().classes(
                        "w-full items-center justify-between gap-3 flex-wrap"
                    ):
                        with ui.row().classes("items-center gap-2"):
                            ui.icon("medication", size="24px").classes("text-teal-700")
                            with ui.column().classes("gap-0"):
                                ui.label(
                                    f"Catálogo de medicamentos ({len(estado['medicamentos'])})"
                                ).classes("text-lg font-bold text-slate-900")
                                ui.label(
                                    "Creá y editá fichas farmacológicas sincronizadas en tiempo real con Prolog."
                                ).classes("text-xs text-slate-500")

                        with ui.row().classes("items-center gap-2 flex-wrap"):
                            inp_busq_med = ui.input(
                                value=estado["filtro_med_texto"],
                                placeholder="Buscar por nombre, ID o clase...",
                            ).props("outlined dense clearable").classes("w-56")

                            def _filtrar_med(e: Any) -> None:
                                estado["filtro_med_texto"] = str(e.value or "")
                                _renderizar_lista_meds()

                            inp_busq_med.on_value_change(_filtrar_med)

                            async def _nuevo_med() -> None:
                                await _abrir_form_medicamento(None)

                            ui.button(
                                "Nuevo medicamento", icon="add", on_click=_nuevo_med
                            ).props("unelevated no-caps color=teal-8").classes(
                                "font-bold rounded-lg px-4"
                            )

                            async def _refrescar_meds() -> None:
                                await _cargar_medicamentos()
                                _renderizar_seccion_actual()

                            ui.button(
                                "Actualizar", icon="refresh", on_click=_refrescar_meds
                            ).props("outline no-caps color=teal-8").classes(
                                "font-semibold rounded-lg"
                            )

                    lista_meds_box = ui.column().classes("w-full")

                    def _renderizar_lista_meds() -> None:
                        lista_meds_box.clear()
                        q = estado["filtro_med_texto"].strip().lower()
                        filtrados = [
                            m
                            for m in estado["medicamentos"]
                            if not q
                            or q in str(m.get("nombre") or "").lower()
                            or q in str(m.get("medicamento_id") or "").lower()
                            or q in str(m.get("principio_activo") or "").lower()
                            or q in str(m.get("clase") or "").lower()
                        ]
                        with lista_meds_box:
                            if not filtrados:
                                ui.label(
                                    "No se encontraron medicamentos con ese criterio."
                                ).classes(
                                    "text-sm text-slate-500 bg-slate-50 border border-dashed border-slate-200 rounded-xl p-6 w-full text-center"
                                )
                                return

                            with ui.element("div").classes(
                                "w-full grid grid-cols-1 md:grid-cols-2 gap-4"
                            ):
                                for m in filtrados:
                                    mid = str(m.get("medicamento_id") or "")
                                    with ui.element("div").classes(
                                        "w-full rounded-xl bg-slate-50 border border-slate-200 p-4 flex flex-col justify-between gap-3"
                                    ):
                                        with ui.column().classes("w-full gap-1.5"):
                                            with ui.row().classes(
                                                "w-full items-start justify-between gap-2"
                                            ):
                                                with ui.column().classes("gap-0"):
                                                    ui.label(
                                                        str(m.get("nombre") or mid)
                                                    ).classes("text-base font-bold text-slate-900")
                                                    ui.label(
                                                        f"{mid} · PA: {m.get('principio_activo', '—')} · Clase: {m.get('clase', '—')}"
                                                    ).classes("text-xs font-mono text-slate-500")

                                                async def _editar_m(
                                                    _e: Any, med_target: str = mid
                                                ) -> None:
                                                    await _abrir_form_medicamento(med_target)

                                                ui.button(
                                                    "Editar", icon="edit", on_click=_editar_m
                                                ).props("outline dense no-caps color=teal-8").classes(
                                                    "font-semibold rounded-lg px-3"
                                                )

                                            ui.label(
                                                f"Dosis de referencia: {m.get('dosis_referencia') or '—'}"
                                            ).classes("text-xs font-medium text-slate-700")
                                            ui.label(
                                                f"Indicaciones: {formatear_lista_texto(m.get('indicaciones')) or 'ninguna'}"
                                            ).classes("text-xs text-emerald-900")
                                            ui.label(
                                                f"Contraindicaciones: {formatear_lista_texto(m.get('contraindicaciones')) or 'ninguna'}"
                                            ).classes("text-xs text-rose-900")
                                            ui.label(
                                                f"Restricciones: {formatear_lista_texto(m.get('restricciones')) or 'ninguna'}"
                                            ).classes("text-xs text-amber-900")

                    _renderizar_lista_meds()

        def _renderizar_seccion_conocimiento() -> None:
            with seccion_container:
                if estado["error_kb"]:
                    with ui.card().classes(
                        "w-full bg-rose-50 border border-rose-200 rounded-2xl p-5 shadow-none"
                    ):
                        with ui.row().classes(
                            "w-full items-center justify-between gap-3 flex-wrap"
                        ):
                            ui.label(str(estado["error_kb"])).classes(
                                "text-sm text-rose-900"
                            )

                            async def _retry_kb() -> None:
                                await _cargar_conocimiento()
                                _renderizar_seccion_actual()

                            ui.button(
                                "Reintentar", icon="refresh", on_click=_retry_kb
                            ).props("unelevated dense no-caps color=red-8")

                kb = estado["kb_data"] or {}
                resumen = kb.get("resumen") or {}
                hechos = kb.get("hechos") or {}

                with ui.card().classes(
                    "w-full bg-white border border-slate-200 rounded-2xl p-5 shadow-sm flex flex-col gap-4"
                ):
                    with ui.row().classes(
                        "w-full items-center justify-between gap-3 flex-wrap"
                    ):
                        with ui.row().classes("items-center gap-2"):
                            ui.icon("code", size="24px").classes("text-teal-700")
                            with ui.column().classes("gap-0"):
                                ui.label("Visor de Base de Conocimiento (SWI-Prolog)").classes(
                                    "text-lg font-bold text-slate-900"
                                )
                                ui.label(
                                    f"Total de hechos activos: {resumen.get('total_hechos', 0)} · "
                                    "«Actualizar» consulta la base activa en memoria (no restaura desde disco)."
                                ).classes("text-xs text-slate-500")

                        with ui.row().classes("items-center gap-2 flex-wrap"):
                            opciones_filtro_caso: dict[str, str] = {
                                "__todos__": "Todos los casos"
                            }
                            for c in estado["casos"]:
                                cid = str(c.get("caso_id") or "")
                                if cid:
                                    opciones_filtro_caso[cid] = (
                                        f"{c.get('titulo') or cid} ({cid})"
                                    )

                            async def _cambiar_filtro_caso(e: Any) -> None:
                                estado["kb_filtro_caso"] = str(e.value or "__todos__")
                                await _cargar_conocimiento()
                                _renderizar_seccion_actual()

                            ui.select(
                                opciones_filtro_caso,
                                value=estado["kb_filtro_caso"]
                                if estado["kb_filtro_caso"] in opciones_filtro_caso
                                else "__todos__",
                                label="Filtrar por caso",
                                on_change=_cambiar_filtro_caso,
                            ).props("outlined dense").classes("w-64")

                            inp_kb_q = ui.input(
                                value=estado["kb_filtro_texto"],
                                placeholder="Buscar texto en hechos...",
                            ).props("outlined dense clearable").classes("w-52")

                            async def _actualizar_kb() -> None:
                                await _cargar_casos(mantener_seleccion=True)
                                await _cargar_conocimiento()
                                _renderizar_seccion_actual()
                                _notificar(
                                    "Base de conocimiento activa actualizada.",
                                    tipo="info",
                                )

                            ui.button(
                                "Actualizar", icon="refresh", on_click=_actualizar_kb
                            ).props("unelevated no-caps color=teal-8").classes(
                                "font-bold rounded-lg px-4"
                            )

                    # Resumen compacto por categorías principales
                    with ui.row().classes("w-full items-center gap-2 flex-wrap"):
                        for clave_r, label_r in (
                            ("casos", "Casos"),
                            ("pacientes", "Pacientes"),
                            ("evidencias", "Evidencias"),
                            ("declaraciones", "Declaraciones"),
                            ("medicamentos", "Medicamentos"),
                            ("interacciones_farmaco", "Interacciones"),
                        ):
                            ui.label(
                                f"{label_r}: {resumen.get(clave_r, 0)}"
                            ).classes(
                                "text-xs font-semibold bg-slate-100 text-slate-700 border border-slate-200 px-2.5 py-1 rounded-full"
                            )

                    hechos_box = ui.column().classes("w-full gap-2.5")

                    def _renderizar_hechos_filtrados() -> None:
                        hechos_box.clear()
                        q_txt = estado["kb_filtro_texto"].strip().lower()
                        mostrados_total = 0

                        with hechos_box:
                            for clave_g, titulo_g, abrir_defecto in GRUPOS_BASE_CONOCIMIENTO:
                                items_g = list(hechos.get(clave_g) or [])
                                lineas = [
                                    str(it.get("hecho_prolog") or "")
                                    for it in items_g
                                    if isinstance(it, dict) and it.get("hecho_prolog")
                                ]
                                if q_txt:
                                    lineas = [
                                        ln for ln in lineas if q_txt in ln.lower()
                                    ]
                                if not lineas:
                                    continue
                                mostrados_total += len(lineas)
                                abrir = bool(q_txt) or abrir_defecto
                                with ui.expansion(
                                    f"{titulo_g} ({len(lineas)})",
                                    icon="list_alt",
                                    value=abrir,
                                ).classes(
                                    "w-full border border-slate-200 rounded-xl bg-slate-50/50"
                                ):
                                    bloque = "\n".join(lineas)
                                    ui.label(bloque).classes(
                                        "w-full select-text font-mono text-xs text-slate-800 "
                                        "bg-white border border-slate-200 rounded-lg p-3.5 whitespace-pre-wrap break-all"
                                    )

                            if mostrados_total == 0:
                                ui.label(
                                    "No hay hechos de Prolog que coincidan con el filtro actual."
                                ).classes(
                                    "text-sm text-slate-500 bg-slate-50 border border-dashed border-slate-200 rounded-xl p-6 w-full text-center"
                                )

                    def _on_kb_search(e: Any) -> None:
                        estado["kb_filtro_texto"] = str(e.value or "")
                        _renderizar_hechos_filtrados()

                    inp_kb_q.on_value_change(_on_kb_search)
                    _renderizar_hechos_filtrados()

        def _renderizar_seccion_actual() -> None:
            seccion_container.clear()
            if estado["seccion_activa"] == "casos":
                _renderizar_seccion_casos()
            elif estado["seccion_activa"] == "medicamentos":
                _renderizar_seccion_medicamentos()
            else:
                _renderizar_seccion_conocimiento()

        _renderizar_tabs()
        await _cargar_casos(mantener_seleccion=False)
        _renderizar_seccion_actual()
