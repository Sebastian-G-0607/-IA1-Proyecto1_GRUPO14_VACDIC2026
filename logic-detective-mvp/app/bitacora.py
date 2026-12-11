from __future__ import annotations

import threading
import uuid
from datetime import datetime, timezone
from typing import Any


class SesionNoEncontradaError(KeyError):
    pass


class BitacoraManager:

    def __init__(self) -> None:
        self._lock = threading.RLock()
        self._sesiones: dict[str, dict[str, Any]] = {}

    @staticmethod
    def _ahora_iso() -> str:
        return datetime.now(timezone.utc).isoformat()

    def iniciar_sesion(
        self, caso_id: str, investigador: str = "medico_investigador"
    ) -> dict[str, Any]:
        consulta_id = f"cons_{uuid.uuid4().hex[:8]}"
        ahora = self._ahora_iso()
        sesion: dict[str, Any] = {
            "consulta_id": consulta_id,
            "caso_id": caso_id,
            "investigador": investigador,
            "estado": "en_progreso",
            "iniciada_en": ahora,
            "finalizada_en": None,
            "pruebas_solicitadas": [],
            "evidencias_descubiertas": [],
            "antecedentes_descubiertos": [],
            "declaraciones_descubiertas": [],
            "pistas_reveladas": [],
            "acciones_consultadas": [],
            "bitacora": [],
            "diagnostico_emitido": None,
            "observaciones": None,
            "informe_final": None,
        }
        with self._lock:
            self._sesiones[consulta_id] = sesion
            self.registrar_accion(
                consulta_id,
                accion="iniciar_consulta",
                detalle=f"Consulta iniciada para el caso '{caso_id}' por '{investigador}'.",
                resumen={"caso_id": caso_id},
            )
            return self._copia_publica(sesion)

    def obtener_sesion(self, consulta_id: str) -> dict[str, Any]:
        with self._lock:
            sesion = self._sesiones.get(consulta_id)
            if sesion is None:
                raise SesionNoEncontradaError(
                    f"No existe una consulta activa o histórica con id '{consulta_id}'."
                )
            return self._copia_publica(sesion)

    def listar_sesiones(self) -> list[dict[str, Any]]:
        with self._lock:
            return [self._copia_publica(s) for s in self._sesiones.values()]

    def estado_caso(self, caso_id: str) -> str:
        with self._lock:
            sesiones_caso = [
                s for s in self._sesiones.values() if s["caso_id"] == caso_id
            ]
            if not sesiones_caso:
                return "sin_iniciar"
            return sesiones_caso[-1]["estado"]

    def registrar_accion(
        self,
        consulta_id: str,
        accion: str,
        detalle: str,
        resumen: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        with self._lock:
            sesion = self._sesiones.get(consulta_id)
            if sesion is None:
                raise SesionNoEncontradaError(
                    f"No existe la consulta '{consulta_id}'."
                )
            paso = len(sesion["bitacora"]) + 1
            entrada = {
                "paso": paso,
                "timestamp": self._ahora_iso(),
                "accion": accion,
                "detalle": detalle,
                "resumen": resumen or {},
            }
            sesion["bitacora"].append(entrada)
            if accion not in sesion["acciones_consultadas"]:
                sesion["acciones_consultadas"].append(accion)
            return dict(entrada)

    def marcar_pruebas_solicitadas(
        self, consulta_id: str, prueba_ids: list[str]
    ) -> list[str]:
        with self._lock:
            sesion = self._sesiones.get(consulta_id)
            if sesion is None:
                raise SesionNoEncontradaError(
                    f"No existe la consulta '{consulta_id}'."
                )
            for pid in prueba_ids:
                if pid not in sesion["pruebas_solicitadas"]:
                    sesion["pruebas_solicitadas"].append(pid)
            return list(sesion["pruebas_solicitadas"])

    def obtener_pruebas_solicitadas(self, consulta_id: str) -> list[str]:
        with self._lock:
            sesion = self._sesiones.get(consulta_id)
            if sesion is None:
                raise SesionNoEncontradaError(
                    f"No existe la consulta '{consulta_id}'."
                )
            return list(sesion["pruebas_solicitadas"])

    def marcar_descubiertos(
        self, consulta_id: str, tipo: str, item_ids: list[str]
    ) -> list[str]:
        mapa_campos = {
            "evidencia": "evidencias_descubiertas",
            "antecedente": "antecedentes_descubiertos",
            "declaracion": "declaraciones_descubiertas",
        }
        campo = mapa_campos.get(tipo)
        if campo is None:
            raise ValueError(f"Tipo de descubrimiento no soportado: '{tipo}'.")
        with self._lock:
            sesion = self._sesiones.get(consulta_id)
            if sesion is None:
                raise SesionNoEncontradaError(
                    f"No existe la consulta '{consulta_id}'."
                )
            for item_id in item_ids:
                if item_id not in sesion[campo]:
                    sesion[campo].append(item_id)
            return list(sesion[campo])

    def reiniciar_sesion(self, consulta_id: str) -> dict[str, Any]:
        with self._lock:
            sesion = self._sesiones.get(consulta_id)
            if sesion is None:
                raise SesionNoEncontradaError(
                    f"No existe la consulta '{consulta_id}'."
                )
            self._sesiones[consulta_id] = self._sesiones.pop(consulta_id)
            sesion["estado"] = "en_progreso"
            sesion["iniciada_en"] = self._ahora_iso()
            sesion["finalizada_en"] = None
            sesion["pruebas_solicitadas"] = []
            sesion["evidencias_descubiertas"] = []
            sesion["antecedentes_descubiertos"] = []
            sesion["declaraciones_descubiertas"] = []
            sesion["pistas_reveladas"] = []
            sesion["acciones_consultadas"] = []
            sesion["bitacora"] = []
            sesion["diagnostico_emitido"] = None
            sesion["observaciones"] = None
            sesion["informe_final"] = None
            self.registrar_accion(
                consulta_id,
                accion="reiniciar_consulta",
                detalle=f"Consulta reiniciada para el caso '{sesion['caso_id']}'.",
                resumen={"caso_id": sesion["caso_id"]},
            )
            return self._copia_publica(sesion)

    def registrar_pista_revelada(
        self, consulta_id: str, todas_pistas: list[dict[str, Any]]
    ) -> dict[str, Any]:
        with self._lock:
            sesion = self._sesiones.get(consulta_id)
            if sesion is None:
                raise SesionNoEncontradaError(
                    f"No existe la consulta '{consulta_id}'."
                )
            usadas = len(sesion["pistas_reveladas"])
            if not todas_pistas:
                return {
                    "pista": None,
                    "mensaje": "No hay pistas registradas para este caso.",
                    "pistas_usadas": 0,
                    "pistas_totales": 0,
                    "pistas_restantes": 0,
                }

            if usadas < len(todas_pistas):
                pista = todas_pistas[usadas]
                sesion["pistas_reveladas"].append(pista)
                usadas += 1
                mensaje = "Nueva pista desbloqueada."
            else:
                pista = todas_pistas[-1]
                mensaje = "Ya se han desbloqueado todas las pistas disponibles."

            return {
                "pista": pista,
                "mensaje": mensaje,
                "pistas_usadas": usadas,
                "pistas_totales": len(todas_pistas),
                "pistas_restantes": max(0, len(todas_pistas) - usadas),
            }

    def completar_consulta(
        self,
        consulta_id: str,
        diagnostico_emitido: str,
        observaciones: str | None,
        informe_final: dict[str, Any],
    ) -> dict[str, Any]:
        with self._lock:
            sesion = self._sesiones.get(consulta_id)
            if sesion is None:
                raise SesionNoEncontradaError(
                    f"No existe la consulta '{consulta_id}'."
                )
            sesion["estado"] = "completado"
            sesion["finalizada_en"] = self._ahora_iso()
            sesion["diagnostico_emitido"] = diagnostico_emitido
            sesion["observaciones"] = observaciones
            informe_final["estado"] = sesion["estado"]
            informe_final["finalizada_en"] = sesion["finalizada_en"]
            informe_final["bitacora"] = [dict(e) for e in sesion["bitacora"]]
            informe_final["resumen_investigacion"]["total_acciones_bitacora"] = len(
                sesion["bitacora"]
            )
            sesion["informe_final"] = informe_final
            return dict(informe_final)

    def obtener_bitacora(self, consulta_id: str) -> list[dict[str, Any]]:
        with self._lock:
            sesion = self._sesiones.get(consulta_id)
            if sesion is None:
                raise SesionNoEncontradaError(
                    f"No existe la consulta '{consulta_id}'."
                )
            return [dict(e) for e in sesion["bitacora"]]

    def obtener_informe_final(self, consulta_id: str) -> dict[str, Any] | None:
        with self._lock:
            sesion = self._sesiones.get(consulta_id)
            if sesion is None:
                raise SesionNoEncontradaError(
                    f"No existe la consulta '{consulta_id}'."
                )
            if sesion["informe_final"] is None:
                return None
            return dict(sesion["informe_final"])

    def limpiar(self) -> None:
        with self._lock:
            self._sesiones.clear()

    @staticmethod
    def _copia_publica(sesion: dict[str, Any]) -> dict[str, Any]:
        return {
            "consulta_id": sesion["consulta_id"],
            "caso_id": sesion["caso_id"],
            "investigador": sesion["investigador"],
            "estado": sesion["estado"],
            "iniciada_en": sesion["iniciada_en"],
            "finalizada_en": sesion["finalizada_en"],
            "pruebas_solicitadas": list(sesion["pruebas_solicitadas"]),
            "evidencias_descubiertas": list(sesion["evidencias_descubiertas"]),
            "antecedentes_descubiertos": list(sesion["antecedentes_descubiertos"]),
            "declaraciones_descubiertas": list(sesion["declaraciones_descubiertas"]),
            "pistas_reveladas": list(sesion["pistas_reveladas"]),
            "acciones_consultadas": list(sesion["acciones_consultadas"]),
            "total_pasos_bitacora": len(sesion["bitacora"]),
            "diagnostico_emitido": sesion["diagnostico_emitido"],
            "observaciones": sesion["observaciones"],
        }


gestor_bitacora = BitacoraManager()
