from __future__ import annotations

import os
import re
import threading
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any

from pyswip import Atom, Functor, Prolog, Variable

ATOM_PATTERN = re.compile(r"^[a-z][a-z0-9_]*$")
EDAD_MIN_PATTERN = re.compile(r"^edad_min\(\s*(\d+)\s*\)$")

BASE_DIR = Path(__file__).resolve().parent.parent
DEFAULT_MAIN_PL = BASE_DIR / "prolog" / "main.pl"

PREDICADOS_DINAMICOS: list[tuple[str, int]] = [
    ("caso", 4),
    ("paciente", 8),
    ("enfermedad_candidata", 3),
    ("evidencia", 6),
    ("antecedente", 4),
    ("declaracion", 5),
    ("pista_caso", 3),
    ("criterio_sintoma", 4),
    ("criterio_antecedente", 4),
    ("criterio_evolucion", 4),
    ("criterio_minimo", 3),
    ("criterio_exclusion", 5),
    ("sintoma_alarma", 3),
    ("enfermedad_asociada", 3),
    ("conflicto_declaraciones", 4),
    ("conflicto_evidencia", 4),
    ("medicamento", 8),
    ("interaccion_farmaco", 4),
    ("descubierto", 3),
]

ARCHIVOS_DATOS_RELATIVOS: list[str] = [
    "casos/caso1_fiebre.pl",
    "casos/caso2_digestivo.pl",
    "casos/caso3_respiratorio.pl",
    "farmacia/catalogo.pl",
]


class PrologService:

    def __init__(self, main_pl_path: Path | str | None = None) -> None:
        env_path = os.getenv("PROLOG_MAIN_PATH")
        self.main_pl_path = Path(main_pl_path or env_path or DEFAULT_MAIN_PL).resolve()
        if not self.main_pl_path.exists():
            raise FileNotFoundError(
                f"No se encontró la base de conocimiento Prolog en: {self.main_pl_path}"
            )

        self.prolog_dir = self.main_pl_path.parent
        self._lock = threading.RLock()
        self._executor = ThreadPoolExecutor(
            max_workers=1, thread_name_prefix="pyswip-engine"
        )
        self.prolog: Prolog | None = None
        self._ejecutar_en_hilo(self._inicializar_prolog)

    def _inicializar_prolog(self) -> None:
        self.prolog = Prolog()
        self._consultar_archivo(self.main_pl_path)

    def _consultar_archivo(self, file_path: Path) -> None:
        assert self.prolog is not None
        cwd_anterior = Path.cwd()
        try:
            os.chdir(self.prolog_dir)
            self.prolog.consult(file_path.as_posix())
        finally:
            os.chdir(cwd_anterior)

    def _ejecutar_en_hilo(self, fn: Any, *args: Any, **kwargs: Any) -> Any:
        with self._lock:
            future = self._executor.submit(fn, *args, **kwargs)
            return future.result()

    def _query(self, consulta: str) -> list[dict[str, Any]]:

        def _run() -> list[dict[str, Any]]:
            assert self.prolog is not None
            resultados_raw = list(self.prolog.query(consulta))
            return [
                {k: self._normalizar_valor(v) for k, v in fila.items()}
                for fila in resultados_raw
            ]

        return self._ejecutar_en_hilo(_run)

    def _execute_bool(self, consulta: str) -> bool:

        def _run() -> bool:
            assert self.prolog is not None
            return bool(list(self.prolog.query(consulta)))

        return self._ejecutar_en_hilo(_run)

    def recargar(self) -> dict[str, Any]:

        def _run() -> None:
            assert self.prolog is not None
            for pred, aridad in PREDICADOS_DINAMICOS:
                args = ", ".join(["_"] * aridad)
                list(self.prolog.query(f"retractall({pred}({args}))"))

            cwd_anterior = Path.cwd()
            try:
                os.chdir(self.prolog_dir)
                for rel in ARCHIVOS_DATOS_RELATIVOS:
                    ruta = (self.prolog_dir / rel).resolve()
                    if ruta.exists():
                        self.prolog.consult(ruta.as_posix())
            finally:
                os.chdir(cwd_anterior)

        self._ejecutar_en_hilo(_run)
        return {
            "recargado": True,
            "archivo_principal": self.main_pl_path.as_posix(),
            "casos_cargados": len(self.listar_casos()),
            "medicamentos_cargados": len(self.listar_medicamentos()),
        }


    @classmethod
    def _normalizar_valor(cls, valor: Any) -> Any:
        if isinstance(valor, bytes):
            return valor.decode("utf-8")
        if isinstance(valor, Atom):
            return cls._normalizar_valor(valor.value)
        if isinstance(valor, Functor):
            nombre = cls._normalizar_valor(valor.name)
            args = [cls._normalizar_valor(a) for a in (valor.args or [])]
            if args:
                return f"{nombre}({', '.join(str(a) for a in args)})"
            return str(nombre)
        if isinstance(valor, Variable):
            return None
        if isinstance(valor, list):
            return [cls._normalizar_valor(item) for item in valor]
        if isinstance(valor, tuple):
            return [cls._normalizar_valor(item) for item in valor]
        if isinstance(valor, (int, float, bool)):
            return valor
        return str(valor)

    @staticmethod
    def validar_atomo(valor: str, campo: str = "identificador") -> str:
        limpio = valor.strip().lower()
        if not ATOM_PATTERN.match(limpio):
            raise ValueError(
                f"El campo '{campo}' debe ser un identificador válido en minúsculas "
                f"(solo letras, números y '_', iniciando con letra). Recibido: {valor!r}"
            )
        return limpio

    @staticmethod
    def _escapar_atomo_entrecomillado(texto: str) -> str:
        limpio = str(texto).replace("\\", "\\\\").replace("'", "\\'")
        return f"'{limpio}'"

    @classmethod
    def _formatear_atomo_o_texto(cls, valor: str) -> str:
        limpio = str(valor).strip()
        if ATOM_PATTERN.match(limpio):
            return limpio
        return cls._escapar_atomo_entrecomillado(limpio)

    @classmethod
    def _formatear_lista_atomos(cls, items: list[str]) -> str:
        elementos = [cls._formatear_atomo_o_texto(str(item).lower()) for item in items if str(item).strip()]
        return "[" + ", ".join(elementos) + "]"

    @classmethod
    def _formatear_lista_restricciones(cls, items: list[str]) -> str:
        elementos: list[str] = []
        for item in items:
            raw = str(item).strip().lower()
            if not raw:
                continue
            match = EDAD_MIN_PATTERN.match(raw)
            if match:
                elementos.append(f"edad_min({int(match.group(1))})")
            else:
                elementos.append(cls._formatear_atomo_o_texto(raw))
        return "[" + ", ".join(elementos) + "]"


    def listar_casos(self) -> list[dict[str, Any]]:
        filas = self._query("api_listar_casos(CasoId, Titulo, Dificultad, Motivo)")
        return [
            {
                "caso_id": f["CasoId"],
                "titulo": f["Titulo"],
                "dificultad": f["Dificultad"],
                "motivo": f["Motivo"],
            }
            for f in filas
        ]

    def obtener_caso(self, caso_id: str) -> dict[str, Any] | None:
        cid = self.validar_atomo(caso_id, "caso_id")
        filas = self._query(f"api_listar_casos({cid}, Titulo, Dificultad, Motivo)")
        if not filas:
            return None
        f = filas[0]
        return {
            "caso_id": cid,
            "titulo": f["Titulo"],
            "dificultad": f["Dificultad"],
            "motivo": f["Motivo"],
        }

    def obtener_paciente(self, caso_id: str) -> dict[str, Any] | None:
        cid = self.validar_atomo(caso_id, "caso_id")
        filas = self._query(
            f"api_paciente({cid}, Nombre, Edad, PesoKg, Embarazo, Alergias, Cronicas, MedsActuales)"
        )
        if not filas:
            return None
        f = filas[0]
        return {
            "caso_id": cid,
            "nombre": f["Nombre"],
            "edad": f["Edad"],
            "peso_kg": f["PesoKg"],
            "embarazo": f["Embarazo"],
            "alergias": f["Alergias"] if isinstance(f["Alergias"], list) else [],
            "enfermedades_cronicas": f["Cronicas"] if isinstance(f["Cronicas"], list) else [],
            "medicamentos_actuales": f["MedsActuales"] if isinstance(f["MedsActuales"], list) else [],
        }

    def listar_enfermedades_candidatas(self, caso_id: str) -> list[dict[str, Any]]:
        cid = self.validar_atomo(caso_id, "caso_id")
        filas = self._query(
            f"api_enfermedades_candidatas({cid}, EnfermedadId, NombreLegible)"
        )
        return [
            {
                "enfermedad_id": f["EnfermedadId"],
                "nombre": f["NombreLegible"],
            }
            for f in filas
        ]

    def listar_evidencias(
        self, caso_id: str, tipo: str | None = None
    ) -> list[dict[str, Any]]:
        cid = self.validar_atomo(caso_id, "caso_id")
        if tipo is not None:
            tipo_atom = self.validar_atomo(tipo, "tipo")
            consulta = (
                f"api_evidencias_por_tipo({cid}, {tipo_atom}, EvidenciaId, Valor, TiempoHoras, Descripcion)"
            )
            filas = self._query(consulta)
            return [
                {
                    "evidencia_id": f["EvidenciaId"],
                    "tipo": tipo_atom,
                    "valor": f["Valor"],
                    "tiempo_horas": f["TiempoHoras"],
                    "descripcion": f["Descripcion"],
                }
                for f in filas
            ]

        filas = self._query(
            f"api_evidencias_por_tipo({cid}, Tipo, EvidenciaId, Valor, TiempoHoras, Descripcion)"
        )
        return [
            {
                "evidencia_id": f["EvidenciaId"],
                "tipo": f["Tipo"],
                "valor": f["Valor"],
                "tiempo_horas": f["TiempoHoras"],
                "descripcion": f["Descripcion"],
            }
            for f in filas
        ]

    def listar_antecedentes(self, caso_id: str) -> list[dict[str, Any]]:
        cid = self.validar_atomo(caso_id, "caso_id")
        filas = self._query(
            f"api_antecedentes({cid}, AntecedenteId, Categoria, Descripcion)"
        )
        return [
            {
                "antecedente_id": f["AntecedenteId"],
                "categoria": f["Categoria"],
                "descripcion": f["Descripcion"],
            }
            for f in filas
        ]

    def listar_declaraciones(
        self, caso_id: str, emisor: str | None = None
    ) -> list[dict[str, Any]]:
        cid = self.validar_atomo(caso_id, "caso_id")
        filas = self._query(
            f"api_declaraciones({cid}, DeclId, Emisor, AfirmacionClave, Texto)"
        )
        resultado = [
            {
                "declaracion_id": f["DeclId"],
                "emisor": f["Emisor"],
                "afirmacion_clave": f["AfirmacionClave"],
                "texto": f["Texto"],
            }
            for f in filas
        ]
        if emisor:
            emisor_norm = self.validar_atomo(emisor, "emisor")
            resultado = [d for d in resultado if d["emisor"] == emisor_norm]
        return resultado

    def obtener_linea_temporal(self, caso_id: str) -> list[dict[str, Any]]:
        cid = self.validar_atomo(caso_id, "caso_id")
        filas = self._query(
            f"api_linea_temporal({cid}, Horas, EvidenciaId, Tipo, Valor, Descripcion)"
        )
        return [
            {
                "horas_evolucion": f["Horas"],
                "evidencia_id": f["EvidenciaId"],
                "tipo": f["Tipo"],
                "valor": f["Valor"],
                "descripcion": f["Descripcion"],
            }
            for f in filas
        ]

    def listar_pistas(self, caso_id: str) -> list[dict[str, Any]]:
        cid = self.validar_atomo(caso_id, "caso_id")
        filas = self._query(f"api_pista_caso({cid}, Orden, TextoPista)")
        pistas = [
            {"orden": f["Orden"], "texto": f["TextoPista"]}
            for f in filas
        ]
        pistas.sort(key=lambda x: x["orden"])
        return pistas


    def compatibles_sintomas(self, caso_id: str) -> list[str]:
        cid = self.validar_atomo(caso_id, "caso_id")
        filas = self._query(
            f"enfermedad_candidata({cid}, Enfermedad, _), api_compatibles_sintomas({cid}, Enfermedad)"
        )
        return list(dict.fromkeys(f["Enfermedad"] for f in filas))

    def compatibles_antecedentes(self, caso_id: str) -> list[str]:
        cid = self.validar_atomo(caso_id, "caso_id")
        filas = self._query(
            f"enfermedad_candidata({cid}, Enfermedad, _), api_compatibles_antecedentes({cid}, Enfermedad)"
        )
        return list(dict.fromkeys(f["Enfermedad"] for f in filas))

    def compatibles_evolucion(self, caso_id: str) -> list[str]:
        cid = self.validar_atomo(caso_id, "caso_id")
        filas = self._query(f"api_compatibles_evolucion({cid}, Enfermedad)")
        return list(dict.fromkeys(f["Enfermedad"] for f in filas))

    def criterios_minimos(self, caso_id: str) -> list[str]:
        cid = self.validar_atomo(caso_id, "caso_id")
        filas = self._query(f"api_criterios_minimos({cid}, Enfermedad)")
        return list(dict.fromkeys(f["Enfermedad"] for f in filas))

    def diagnosticos_descartados(self, caso_id: str) -> list[dict[str, Any]]:
        cid = self.validar_atomo(caso_id, "caso_id")
        filas = self._query(f"api_descartados({cid}, Enfermedad, Motivo)")
        vistos: set[tuple[str, str]] = set()
        salida: list[dict[str, Any]] = []
        for f in filas:
            clave = (f["Enfermedad"], f["Motivo"])
            if clave not in vistos:
                vistos.add(clave)
                salida.append({"enfermedad": f["Enfermedad"], "motivo": f["Motivo"]})
        return salida

    def diagnosticos_no_descartables(self, caso_id: str) -> list[str]:
        cid = self.validar_atomo(caso_id, "caso_id")
        filas = self._query(f"api_no_descartables({cid}, Enfermedad)")
        return list(dict.fromkeys(f["Enfermedad"] for f in filas))

    def sintomas_alarma(self, caso_id: str) -> list[dict[str, Any]]:
        cid = self.validar_atomo(caso_id, "caso_id")
        filas = self._query(f"api_alarmas({cid}, EvidenciaId, Motivo)")
        return [
            {"evidencia_id": f["EvidenciaId"], "motivo": f["Motivo"]}
            for f in filas
        ]

    def evidencias_por_enfermedad(self, caso_id: str) -> dict[str, list[str]]:
        cid = self.validar_atomo(caso_id, "caso_id")
        filas = self._query(
            f"api_evidencias_enfermedad({cid}, Enfermedad, EvidenciaId)"
        )
        mapa: dict[str, list[str]] = {}
        for f in filas:
            enf = f["Enfermedad"]
            ev = f["EvidenciaId"]
            mapa.setdefault(enf, [])
            if ev not in mapa[enf]:
                mapa[enf].append(ev)
        return mapa

    def enfermedades_asociadas(self, caso_id: str) -> list[dict[str, Any]]:
        cid = self.validar_atomo(caso_id, "caso_id")
        filas = self._query(
            f"api_asociadas({cid}, Enfermedad, Complicacion, Descripcion)"
        )
        return [
            {
                "enfermedad": f["Enfermedad"],
                "complicacion": f["Complicacion"],
                "descripcion": f["Descripcion"],
            }
            for f in filas
        ]

    def probabilidades_diagnostico(self, caso_id: str) -> list[dict[str, Any]]:
        cid = self.validar_atomo(caso_id, "caso_id")
        filas = self._query(f"api_probabilidad({cid}, Enfermedad, Score, Nivel)")
        ranking = [
            {
                "enfermedad": f["Enfermedad"],
                "puntaje": f["Score"],
                "nivel": f["Nivel"],
            }
            for f in filas
        ]
        ranking.sort(key=lambda item: item["puntaje"], reverse=True)
        return ranking

    def diagnostico_final(self, caso_id: str) -> dict[str, Any] | None:
        cid = self.validar_atomo(caso_id, "caso_id")
        filas = self._query(f"api_diagnostico_final({cid}, Enfermedad, Score, Nivel)")
        if not filas:
            return None
        f = filas[0]
        return {
            "enfermedad": f["Enfermedad"],
            "puntaje": f["Score"],
            "nivel": f["Nivel"],
        }

    def evaluacion_completa_criterios(self, caso_id: str) -> dict[str, Any]:
        return {
            "compatibles_sintomas": self.compatibles_sintomas(caso_id),
            "compatibles_antecedentes": self.compatibles_antecedentes(caso_id),
            "compatibles_evolucion": self.compatibles_evolucion(caso_id),
            "criterios_minimos_cumplidos": self.criterios_minimos(caso_id),
            "diagnosticos_descartados": self.diagnosticos_descartados(caso_id),
            "diagnosticos_no_descartables": self.diagnosticos_no_descartables(caso_id),
            "sintomas_alarma": self.sintomas_alarma(caso_id),
            "evidencias_por_enfermedad": self.evidencias_por_enfermedad(caso_id),
            "enfermedades_asociadas": self.enfermedades_asociadas(caso_id),
            "probabilidades": self.probabilidades_diagnostico(caso_id),
        }


    def contradicciones_declaraciones(self, caso_id: str) -> list[dict[str, Any]]:
        cid = self.validar_atomo(caso_id, "caso_id")
        filas = self._query(
            f"api_contradiccion_declaracion({cid}, DeclId1, DeclId2, Explicacion)"
        )
        return [
            {
                "tipo": "declaracion_vs_declaracion",
                "declaracion_1": f["DeclId1"],
                "declaracion_2": f["DeclId2"],
                "explicacion": f["Explicacion"],
            }
            for f in filas
        ]

    def contradicciones_evidencia(self, caso_id: str) -> list[dict[str, Any]]:
        cid = self.validar_atomo(caso_id, "caso_id")
        filas = self._query(
            f"api_contradiccion_evidencia({cid}, DeclId, EvidenciaId, Explicacion)"
        )
        return [
            {
                "tipo": "declaracion_vs_evidencia",
                "declaracion_id": f["DeclId"],
                "evidencia_id": f["EvidenciaId"],
                "explicacion": f["Explicacion"],
            }
            for f in filas
        ]

    def todas_contradicciones(self, caso_id: str) -> dict[str, Any]:
        entre_decl = self.contradicciones_declaraciones(caso_id)
        con_ev = self.contradicciones_evidencia(caso_id)
        return {
            "entre_declaraciones": entre_decl,
            "con_evidencias": con_ev,
            "total": len(entre_decl) + len(con_ev),
        }

    def reglas_activadas_diagnostico(self, caso_id: str) -> list[dict[str, Any]]:
        cid = self.validar_atomo(caso_id, "caso_id")
        filas = self._query(
            f"api_regla_activada({cid}, ReglaId, Categoria, Detalle)"
        )
        return [
            {
                "regla_id": f["ReglaId"],
                "categoria": f["Categoria"],
                "detalle": f["Detalle"],
            }
            for f in filas
        ]

    def explicacion_tratamiento(self, caso_id: str) -> list[dict[str, Any]]:
        cid = self.validar_atomo(caso_id, "caso_id")
        filas = self._query(
            f"api_explicacion_tratamiento({cid}, MedId, Estado, Detalle)"
        )
        return [
            {
                "medicamento_id": f["MedId"],
                "estado": f["Estado"],
                "detalle": f["Detalle"],
            }
            for f in filas
        ]


    def medicamentos_indicados(self, diagnostico: str) -> list[str]:
        diag = self.validar_atomo(diagnostico, "diagnostico")
        filas = self._query(f"api_meds_indicados({diag}, MedId)")
        return list(dict.fromkeys(f["MedId"] for f in filas))

    def medicamentos_seguros(
        self, caso_id: str, diagnostico: str
    ) -> list[dict[str, Any]]:
        cid = self.validar_atomo(caso_id, "caso_id")
        diag = self.validar_atomo(diagnostico, "diagnostico")
        filas = self._query(
            f"api_meds_seguros({cid}, {diag}, MedId, Nombre, DosisRef)"
        )
        return [
            {
                "medicamento_id": f["MedId"],
                "nombre": f["Nombre"],
                "dosis_referencia": f["DosisRef"],
            }
            for f in filas
        ]

    def medicamentos_descartados(
        self, caso_id: str, diagnostico: str
    ) -> list[dict[str, Any]]:
        cid = self.validar_atomo(caso_id, "caso_id")
        diag = self.validar_atomo(diagnostico, "diagnostico")
        filas = self._query(
            f"api_meds_descartados_relevantes({cid}, {diag}, MedId, Nombre, TipoMotivo, Motivo)"
        )
        vistos: set[str] = set()
        salida: list[dict[str, Any]] = []
        for f in filas:
            mid = f["MedId"]
            if mid not in vistos:
                vistos.add(mid)
                salida.append(
                    {
                        "medicamento_id": mid,
                        "nombre": f["Nombre"],
                        "tipo_motivo": f["TipoMotivo"],
                        "motivo": f["Motivo"],
                    }
                )
        return salida

    def alternativas_seguras(
        self, caso_id: str, diagnostico: str, med_descartado: str | None = None
    ) -> list[dict[str, Any]]:
        cid = self.validar_atomo(caso_id, "caso_id")
        diag = self.validar_atomo(diagnostico, "diagnostico")
        if med_descartado:
            med = self.validar_atomo(med_descartado, "med_descartado")
            filas = self._query(
                f"api_alternativa_segura({cid}, {diag}, {med}, AltMedId, AltDosis)"
            )
            return [
                {
                    "medicamento_descartado": med,
                    "alternativa_id": f["AltMedId"],
                    "dosis_referencia": f["AltDosis"],
                }
                for f in filas
            ]

        filas = self._query(
            f"api_alternativa_segura({cid}, {diag}, MedDescartado, AltMedId, AltDosis)"
        )
        vistos: set[tuple[str, str]] = set()
        salida: list[dict[str, Any]] = []
        for f in filas:
            clave = (f["MedDescartado"], f["AltMedId"])
            if clave not in vistos:
                vistos.add(clave)
                salida.append(
                    {
                        "medicamento_descartado": f["MedDescartado"],
                        "alternativa_id": f["AltMedId"],
                        "dosis_referencia": f["AltDosis"],
                    }
                )
        return salida

    def requiere_referencia(self, caso_id: str, diagnostico: str) -> dict[str, Any]:
        cid = self.validar_atomo(caso_id, "caso_id")
        diag = self.validar_atomo(diagnostico, "diagnostico")
        filas = self._query(f"api_requiere_referencia({cid}, {diag}, Flag, Motivo)")
        if not filas:
            return {"requiere_referencia": False, "flag": "no", "motivo": ""}
        f = filas[0]
        return {
            "requiere_referencia": f["Flag"] == "si",
            "flag": f["Flag"],
            "motivo": f["Motivo"],
        }

    def recomendacion_tratamiento(
        self, caso_id: str, diagnostico: str
    ) -> dict[str, Any]:
        seguros = self.medicamentos_seguros(caso_id, diagnostico)
        descartados = self.medicamentos_descartados(caso_id, diagnostico)
        referencia = self.requiere_referencia(caso_id, diagnostico)

        alternativas: list[dict[str, Any]] = []
        for desc in descartados:
            alternativas.extend(
                self.alternativas_seguras(
                    caso_id, diagnostico, desc["medicamento_id"]
                )
            )

        return {
            "diagnostico": self.validar_atomo(diagnostico, "diagnostico"),
            "medicamentos_indicados": self.medicamentos_indicados(diagnostico),
            "medicamentos_seguros": seguros,
            "medicamentos_descartados": descartados,
            "alternativas_seguras": alternativas,
            "referencia_medica": referencia,
        }

    def registrar_descubrimientos(
        self, consulta_id: str, tipo: str, item_ids: list[str]
    ) -> list[str]:
        cons_id = self.validar_atomo(consulta_id, "consulta_id")
        tipo_atom = self.validar_atomo(tipo, "tipo")
        registrados: list[str] = []
        for item in item_ids:
            item_atom = self.validar_atomo(item, "item_id")
            self._execute_bool(
                f"api_registrar_descubrimiento({cons_id}, {tipo_atom}, {item_atom})"
            )
            registrados.append(item_atom)
        return registrados

    def limpiar_sesion(self, consulta_id: str) -> None:
        cons_id = self.validar_atomo(consulta_id, "consulta_id")
        self._execute_bool(f"api_limpiar_sesion({cons_id})")

    def obtener_linea_temporal_sesion(
        self, consulta_id: str, caso_id: str
    ) -> list[dict[str, Any]]:
        cons_id = self.validar_atomo(consulta_id, "consulta_id")
        cid = self.validar_atomo(caso_id, "caso_id")
        filas = self._query(
            f"api_linea_temporal_sesion({cons_id}, {cid}, Horas, EvidenciaId, Tipo, Valor, Descripcion)"
        )
        return [
            {
                "horas_evolucion": f["Horas"],
                "evidencia_id": f["EvidenciaId"],
                "tipo": f["Tipo"],
                "valor": f["Valor"],
                "descripcion": f["Descripcion"],
            }
            for f in filas
        ]

    def compatibles_sintomas_sesion(
        self, consulta_id: str, caso_id: str
    ) -> list[str]:
        cons_id = self.validar_atomo(consulta_id, "consulta_id")
        cid = self.validar_atomo(caso_id, "caso_id")
        filas = self._query(
            f"enfermedad_candidata({cid}, Enfermedad, _), "
            f"api_compatibles_sintomas_sesion({cons_id}, {cid}, Enfermedad)"
        )
        return list(dict.fromkeys(f["Enfermedad"] for f in filas))

    def compatibles_antecedentes_sesion(
        self, consulta_id: str, caso_id: str
    ) -> list[str]:
        cons_id = self.validar_atomo(consulta_id, "consulta_id")
        cid = self.validar_atomo(caso_id, "caso_id")
        filas = self._query(
            f"enfermedad_candidata({cid}, Enfermedad, _), "
            f"api_compatibles_antecedentes_sesion({cons_id}, {cid}, Enfermedad)"
        )
        return list(dict.fromkeys(f["Enfermedad"] for f in filas))

    def compatibles_evolucion_sesion(
        self, consulta_id: str, caso_id: str
    ) -> list[str]:
        cons_id = self.validar_atomo(consulta_id, "consulta_id")
        cid = self.validar_atomo(caso_id, "caso_id")
        filas = self._query(
            f"api_compatibles_evolucion_sesion({cons_id}, {cid}, Enfermedad)"
        )
        return list(dict.fromkeys(f["Enfermedad"] for f in filas))

    def criterios_minimos_sesion(
        self, consulta_id: str, caso_id: str
    ) -> list[str]:
        cons_id = self.validar_atomo(consulta_id, "consulta_id")
        cid = self.validar_atomo(caso_id, "caso_id")
        filas = self._query(
            f"api_criterios_minimos_sesion({cons_id}, {cid}, Enfermedad)"
        )
        return list(dict.fromkeys(f["Enfermedad"] for f in filas))

    def diagnosticos_descartados_sesion(
        self, consulta_id: str, caso_id: str
    ) -> list[dict[str, Any]]:
        cons_id = self.validar_atomo(consulta_id, "consulta_id")
        cid = self.validar_atomo(caso_id, "caso_id")
        filas = self._query(
            f"api_descartados_sesion({cons_id}, {cid}, Enfermedad, Motivo)"
        )
        vistos: set[tuple[str, str]] = set()
        salida: list[dict[str, Any]] = []
        for f in filas:
            clave = (f["Enfermedad"], f["Motivo"])
            if clave not in vistos:
                vistos.add(clave)
                salida.append({"enfermedad": f["Enfermedad"], "motivo": f["Motivo"]})
        return salida

    def diagnosticos_no_descartables_sesion(
        self, consulta_id: str, caso_id: str
    ) -> list[str]:
        cons_id = self.validar_atomo(consulta_id, "consulta_id")
        cid = self.validar_atomo(caso_id, "caso_id")
        filas = self._query(
            f"api_no_descartables_sesion({cons_id}, {cid}, Enfermedad)"
        )
        return list(dict.fromkeys(f["Enfermedad"] for f in filas))

    def sintomas_alarma_sesion(
        self, consulta_id: str, caso_id: str
    ) -> list[dict[str, Any]]:
        cons_id = self.validar_atomo(consulta_id, "consulta_id")
        cid = self.validar_atomo(caso_id, "caso_id")
        filas = self._query(
            f"api_alarmas_sesion({cons_id}, {cid}, EvidenciaId, Motivo)"
        )
        return [
            {"evidencia_id": f["EvidenciaId"], "motivo": f["Motivo"]}
            for f in filas
        ]

    def evidencias_por_enfermedad_sesion(
        self, consulta_id: str, caso_id: str
    ) -> dict[str, list[str]]:
        cons_id = self.validar_atomo(consulta_id, "consulta_id")
        cid = self.validar_atomo(caso_id, "caso_id")
        filas = self._query(
            f"api_evidencias_enfermedad_sesion({cons_id}, {cid}, Enfermedad, EvidenciaId)"
        )
        mapa: dict[str, list[str]] = {}
        for f in filas:
            enf = f["Enfermedad"]
            ev = f["EvidenciaId"]
            mapa.setdefault(enf, [])
            if ev not in mapa[enf]:
                mapa[enf].append(ev)
        return mapa

    def probabilidades_diagnostico_sesion(
        self, consulta_id: str, caso_id: str
    ) -> list[dict[str, Any]]:
        cons_id = self.validar_atomo(consulta_id, "consulta_id")
        cid = self.validar_atomo(caso_id, "caso_id")
        filas = self._query(
            f"api_probabilidad_sesion({cons_id}, {cid}, Enfermedad, Score, Nivel)"
        )
        ranking = [
            {
                "enfermedad": f["Enfermedad"],
                "puntaje": f["Score"],
                "nivel": f["Nivel"],
            }
            for f in filas
        ]
        ranking.sort(key=lambda item: item["puntaje"], reverse=True)
        return ranking

    def diagnostico_final_sesion(
        self, consulta_id: str, caso_id: str
    ) -> dict[str, Any] | None:
        cons_id = self.validar_atomo(consulta_id, "consulta_id")
        cid = self.validar_atomo(caso_id, "caso_id")
        filas = self._query(
            f"api_diagnostico_final_sesion({cons_id}, {cid}, Enfermedad, Score, Nivel)"
        )
        if not filas:
            return None
        f = filas[0]
        return {
            "enfermedad": f["Enfermedad"],
            "puntaje": f["Score"],
            "nivel": f["Nivel"],
        }

    def evaluacion_completa_criterios_sesion(
        self, consulta_id: str, caso_id: str
    ) -> dict[str, Any]:
        return {
            "compatibles_sintomas": self.compatibles_sintomas_sesion(consulta_id, caso_id),
            "compatibles_antecedentes": self.compatibles_antecedentes_sesion(consulta_id, caso_id),
            "compatibles_evolucion": self.compatibles_evolucion_sesion(consulta_id, caso_id),
            "criterios_minimos_cumplidos": self.criterios_minimos_sesion(consulta_id, caso_id),
            "diagnosticos_descartados": self.diagnosticos_descartados_sesion(consulta_id, caso_id),
            "diagnosticos_no_descartables": self.diagnosticos_no_descartables_sesion(consulta_id, caso_id),
            "sintomas_alarma": self.sintomas_alarma_sesion(consulta_id, caso_id),
            "evidencias_por_enfermedad": self.evidencias_por_enfermedad_sesion(consulta_id, caso_id),
            "enfermedades_asociadas": self.enfermedades_asociadas(caso_id),
            "probabilidades": self.probabilidades_diagnostico_sesion(consulta_id, caso_id),
        }

    def contradicciones_declaraciones_sesion(
        self, consulta_id: str, caso_id: str
    ) -> list[dict[str, Any]]:
        cons_id = self.validar_atomo(consulta_id, "consulta_id")
        cid = self.validar_atomo(caso_id, "caso_id")
        filas = self._query(
            f"api_contradiccion_declaracion_sesion({cons_id}, {cid}, DeclId1, DeclId2, Explicacion)"
        )
        return [
            {
                "tipo": "declaracion_vs_declaracion",
                "declaracion_1": f["DeclId1"],
                "declaracion_2": f["DeclId2"],
                "explicacion": f["Explicacion"],
            }
            for f in filas
        ]

    def contradicciones_evidencia_sesion(
        self, consulta_id: str, caso_id: str
    ) -> list[dict[str, Any]]:
        cons_id = self.validar_atomo(consulta_id, "consulta_id")
        cid = self.validar_atomo(caso_id, "caso_id")
        filas = self._query(
            f"api_contradiccion_evidencia_sesion({cons_id}, {cid}, DeclId, EvidenciaId, Explicacion)"
        )
        return [
            {
                "tipo": "declaracion_vs_evidencia",
                "declaracion_id": f["DeclId"],
                "evidencia_id": f["EvidenciaId"],
                "explicacion": f["Explicacion"],
            }
            for f in filas
        ]

    def todas_contradicciones_sesion(
        self, consulta_id: str, caso_id: str
    ) -> dict[str, Any]:
        entre_decl = self.contradicciones_declaraciones_sesion(consulta_id, caso_id)
        con_ev = self.contradicciones_evidencia_sesion(consulta_id, caso_id)
        return {
            "entre_declaraciones": entre_decl,
            "con_evidencias": con_ev,
            "total": len(entre_decl) + len(con_ev),
        }

    def reglas_activadas_diagnostico_sesion(
        self, consulta_id: str, caso_id: str
    ) -> list[dict[str, Any]]:
        cons_id = self.validar_atomo(consulta_id, "consulta_id")
        cid = self.validar_atomo(caso_id, "caso_id")
        filas = self._query(
            f"api_regla_activada_sesion({cons_id}, {cid}, ReglaId, Categoria, Detalle)"
        )
        return [
            {
                "regla_id": f["ReglaId"],
                "categoria": f["Categoria"],
                "detalle": f["Detalle"],
            }
            for f in filas
        ]

    def medicamentos_seguros_sesion(
        self, consulta_id: str, caso_id: str, diagnostico: str
    ) -> list[dict[str, Any]]:
        cons_id = self.validar_atomo(consulta_id, "consulta_id")
        cid = self.validar_atomo(caso_id, "caso_id")
        diag = self.validar_atomo(diagnostico, "diagnostico")
        filas = self._query(
            f"api_meds_seguros_sesion({cons_id}, {cid}, {diag}, MedId, Nombre, DosisRef)"
        )
        return [
            {
                "medicamento_id": f["MedId"],
                "nombre": f["Nombre"],
                "dosis_referencia": f["DosisRef"],
            }
            for f in filas
        ]

    def medicamentos_descartados_sesion(
        self, consulta_id: str, caso_id: str, diagnostico: str
    ) -> list[dict[str, Any]]:
        cons_id = self.validar_atomo(consulta_id, "consulta_id")
        cid = self.validar_atomo(caso_id, "caso_id")
        diag = self.validar_atomo(diagnostico, "diagnostico")
        filas = self._query(
            f"api_meds_descartados_sesion({cons_id}, {cid}, {diag}, MedId, Nombre, TipoMotivo, Motivo)"
        )
        vistos: set[str] = set()
        salida: list[dict[str, Any]] = []
        for f in filas:
            mid = f["MedId"]
            if mid not in vistos:
                vistos.add(mid)
                salida.append(
                    {
                        "medicamento_id": mid,
                        "nombre": f["Nombre"],
                        "tipo_motivo": f["TipoMotivo"],
                        "motivo": f["Motivo"],
                    }
                )
        return salida

    def alternativas_seguras_sesion(
        self,
        consulta_id: str,
        caso_id: str,
        diagnostico: str,
        med_descartado: str,
    ) -> list[dict[str, Any]]:
        cons_id = self.validar_atomo(consulta_id, "consulta_id")
        cid = self.validar_atomo(caso_id, "caso_id")
        diag = self.validar_atomo(diagnostico, "diagnostico")
        med = self.validar_atomo(med_descartado, "med_descartado")
        filas = self._query(
            f"api_alternativa_segura_sesion({cons_id}, {cid}, {diag}, {med}, AltMedId, AltDosis)"
        )
        return [
            {
                "medicamento_descartado": med,
                "alternativa_id": f["AltMedId"],
                "dosis_referencia": f["AltDosis"],
            }
            for f in filas
        ]

    def requiere_referencia_sesion(
        self, consulta_id: str, caso_id: str, diagnostico: str
    ) -> dict[str, Any]:
        cons_id = self.validar_atomo(consulta_id, "consulta_id")
        cid = self.validar_atomo(caso_id, "caso_id")
        diag = self.validar_atomo(diagnostico, "diagnostico")
        filas = self._query(
            f"api_requiere_referencia_sesion({cons_id}, {cid}, {diag}, Flag, Motivo)"
        )
        if not filas:
            return {"requiere_referencia": False, "flag": "no", "motivo": ""}
        f = filas[0]
        return {
            "requiere_referencia": f["Flag"] == "si",
            "flag": f["Flag"],
            "motivo": f["Motivo"],
        }

    def recomendacion_tratamiento_sesion(
        self, consulta_id: str, caso_id: str, diagnostico: str
    ) -> dict[str, Any]:
        seguros = self.medicamentos_seguros_sesion(consulta_id, caso_id, diagnostico)
        descartados = self.medicamentos_descartados_sesion(
            consulta_id, caso_id, diagnostico
        )
        referencia = self.requiere_referencia_sesion(
            consulta_id, caso_id, diagnostico
        )
        alternativas: list[dict[str, Any]] = []
        for desc in descartados:
            alternativas.extend(
                self.alternativas_seguras_sesion(
                    consulta_id, caso_id, diagnostico, desc["medicamento_id"]
                )
            )
        return {
            "diagnostico": self.validar_atomo(diagnostico, "diagnostico"),
            "medicamentos_indicados": self.medicamentos_indicados(diagnostico),
            "medicamentos_seguros": seguros,
            "medicamentos_descartados": descartados,
            "alternativas_seguras": alternativas,
            "referencia_medica": referencia,
        }


    def guardar_caso(
        self, caso_id: str, titulo: str, dificultad: str, motivo: str
    ) -> dict[str, Any]:
        cid = self.validar_atomo(caso_id, "caso_id")
        dif = self.validar_atomo(dificultad, "dificultad")
        tit_pl = self._escapar_atomo_entrecomillado(titulo)
        mot_pl = self._escapar_atomo_entrecomillado(motivo)
        self._execute_bool(f"api_agregar_caso({cid}, {tit_pl}, {dif}, {mot_pl})")
        return self.obtener_caso(cid)

    def eliminar_caso(self, caso_id: str) -> bool:
        cid = self.validar_atomo(caso_id, "caso_id")
        if self.obtener_caso(cid) is None:
            return False
        consultas = [
            f"retractall(caso({cid}, _, _, _))",
            f"retractall(paciente({cid}, _, _, _, _, _, _, _))",
            f"retractall(enfermedad_candidata({cid}, _, _))",
            f"retractall(evidencia({cid}, _, _, _, _, _))",
            f"retractall(antecedente({cid}, _, _, _))",
            f"retractall(declaracion({cid}, _, _, _, _))",
            f"retractall(pista_caso({cid}, _, _))",
            f"retractall(criterio_sintoma({cid}, _, _, _))",
            f"retractall(criterio_antecedente({cid}, _, _, _))",
            f"retractall(criterio_evolucion({cid}, _, _, _))",
            f"retractall(criterio_minimo({cid}, _, _))",
            f"retractall(criterio_exclusion({cid}, _, _, _, _))",
            f"retractall(sintoma_alarma({cid}, _, _))",
            f"retractall(conflicto_declaraciones({cid}, _, _, _))",
            f"retractall(conflicto_evidencia({cid}, _, _, _))",
        ]
        for q in consultas:
            self._execute_bool(q)
        return True

    def guardar_paciente(
        self,
        caso_id: str,
        nombre: str,
        edad: int,
        peso_kg: float,
        embarazo: str,
        alergias: list[str],
        cronicas: list[str],
        meds_actuales: list[str],
    ) -> dict[str, Any]:
        cid = self.validar_atomo(caso_id, "caso_id")
        emb = self.validar_atomo(embarazo, "embarazo")
        nom_pl = self._escapar_atomo_entrecomillado(nombre)
        al_pl = self._formatear_lista_atomos(alergias or ["ninguna"])
        cr_pl = self._formatear_lista_atomos(cronicas or ["ninguna"])
        meds_pl = self._formatear_lista_atomos(meds_actuales or ["ninguno"])
        self._execute_bool(
            f"api_agregar_paciente({cid}, {nom_pl}, {int(edad)}, {peso_kg}, {emb}, {al_pl}, {cr_pl}, {meds_pl})"
        )
        return self.obtener_paciente(cid)

    def agregar_enfermedad_candidata(
        self, caso_id: str, enfermedad_id: str, nombre_legible: str
    ) -> dict[str, Any]:
        cid = self.validar_atomo(caso_id, "caso_id")
        eid = self.validar_atomo(enfermedad_id, "enfermedad_id")
        nom_pl = self._escapar_atomo_entrecomillado(nombre_legible)
        self._execute_bool(f"retractall(enfermedad_candidata({cid}, {eid}, _))")
        self._execute_bool(f"assertz(enfermedad_candidata({cid}, {eid}, {nom_pl}))")
        return {"caso_id": cid, "enfermedad_id": eid, "nombre": nombre_legible}

    def eliminar_enfermedad_candidata(self, caso_id: str, enfermedad_id: str) -> bool:
        cid = self.validar_atomo(caso_id, "caso_id")
        eid = self.validar_atomo(enfermedad_id, "enfermedad_id")
        existe = bool(self._query(f"enfermedad_candidata({cid}, {eid}, _)"))
        if not existe:
            return False
        self._execute_bool(f"retractall(enfermedad_candidata({cid}, {eid}, _))")
        return True

    def guardar_evidencia(
        self,
        caso_id: str,
        evidencia_id: str,
        tipo: str,
        valor: str,
        tiempo_horas: int,
        descripcion: str,
    ) -> dict[str, Any]:
        cid = self.validar_atomo(caso_id, "caso_id")
        evid = self.validar_atomo(evidencia_id, "evidencia_id")
        tipo_atom = self.validar_atomo(tipo, "tipo")
        val_atom = self.validar_atomo(valor, "valor")
        desc_pl = self._escapar_atomo_entrecomillado(descripcion)
        self._execute_bool(
            f"api_agregar_evidencia({cid}, {evid}, {tipo_atom}, {val_atom}, {int(tiempo_horas)}, {desc_pl})"
        )
        return {
            "caso_id": cid,
            "evidencia_id": evid,
            "tipo": tipo_atom,
            "valor": val_atom,
            "tiempo_horas": int(tiempo_horas),
            "descripcion": descripcion,
        }

    def eliminar_evidencia(self, caso_id: str, evidencia_id: str) -> bool:
        cid = self.validar_atomo(caso_id, "caso_id")
        evid = self.validar_atomo(evidencia_id, "evidencia_id")
        existe = bool(self._query(f"evidencia({cid}, {evid}, _, _, _, _)"))
        if not existe:
            return False
        self._execute_bool(f"retractall(evidencia({cid}, {evid}, _, _, _, _))")
        return True

    def guardar_antecedente(
        self, caso_id: str, antecedente_id: str, categoria: str, descripcion: str
    ) -> dict[str, Any]:
        cid = self.validar_atomo(caso_id, "caso_id")
        aid = self.validar_atomo(antecedente_id, "antecedente_id")
        cat = self.validar_atomo(categoria, "categoria")
        desc_pl = self._escapar_atomo_entrecomillado(descripcion)
        self._execute_bool(
            f"api_agregar_antecedente({cid}, {aid}, {cat}, {desc_pl})"
        )
        return {
            "caso_id": cid,
            "antecedente_id": aid,
            "categoria": cat,
            "descripcion": descripcion,
        }

    def eliminar_antecedente(self, caso_id: str, antecedente_id: str) -> bool:
        cid = self.validar_atomo(caso_id, "caso_id")
        aid = self.validar_atomo(antecedente_id, "antecedente_id")
        existe = bool(self._query(f"antecedente({cid}, {aid}, _, _)"))
        if not existe:
            return False
        self._execute_bool(f"retractall(antecedente({cid}, {aid}, _, _))")
        return True

    def guardar_declaracion(
        self,
        caso_id: str,
        declaracion_id: str,
        emisor: str,
        afirmacion_clave: str,
        texto: str,
    ) -> dict[str, Any]:
        cid = self.validar_atomo(caso_id, "caso_id")
        did = self.validar_atomo(declaracion_id, "declaracion_id")
        em = self.validar_atomo(emisor, "emisor")
        clave = self.validar_atomo(afirmacion_clave, "afirmacion_clave")
        texto_pl = self._escapar_atomo_entrecomillado(texto)
        self._execute_bool(
            f"api_agregar_declaracion({cid}, {did}, {em}, {clave}, {texto_pl})"
        )
        return {
            "caso_id": cid,
            "declaracion_id": did,
            "emisor": em,
            "afirmacion_clave": clave,
            "texto": texto,
        }

    def eliminar_declaracion(self, caso_id: str, declaracion_id: str) -> bool:
        cid = self.validar_atomo(caso_id, "caso_id")
        did = self.validar_atomo(declaracion_id, "declaracion_id")
        existe = bool(self._query(f"declaracion({cid}, {did}, _, _, _)"))
        if not existe:
            return False
        self._execute_bool(f"retractall(declaracion({cid}, {did}, _, _, _))")
        return True

    def guardar_pista(self, caso_id: str, orden: int, texto: str) -> dict[str, Any]:
        cid = self.validar_atomo(caso_id, "caso_id")
        texto_pl = self._escapar_atomo_entrecomillado(texto)
        self._execute_bool(f"retractall(pista_caso({cid}, {int(orden)}, _))")
        self._execute_bool(f"assertz(pista_caso({cid}, {int(orden)}, {texto_pl}))")
        return {"caso_id": cid, "orden": int(orden), "texto": texto}

    def agregar_criterio_sintoma(
        self, caso_id: str, enfermedad: str, evidencia_id: str, peso: int
    ) -> dict[str, Any]:
        cid = self.validar_atomo(caso_id, "caso_id")
        enf = self.validar_atomo(enfermedad, "enfermedad")
        evid = self.validar_atomo(evidencia_id, "evidencia_id")
        self._execute_bool(f"retractall(criterio_sintoma({cid}, {enf}, {evid}, _))")
        self._execute_bool(
            f"assertz(criterio_sintoma({cid}, {enf}, {evid}, {int(peso)}))"
        )
        return {
            "caso_id": cid,
            "enfermedad": enf,
            "evidencia_id": evid,
            "peso": int(peso),
        }

    def agregar_criterio_antecedente(
        self, caso_id: str, enfermedad: str, antecedente_id: str, peso: int
    ) -> dict[str, Any]:
        cid = self.validar_atomo(caso_id, "caso_id")
        enf = self.validar_atomo(enfermedad, "enfermedad")
        aid = self.validar_atomo(antecedente_id, "antecedente_id")
        self._execute_bool(f"retractall(criterio_antecedente({cid}, {enf}, {aid}, _))")
        self._execute_bool(
            f"assertz(criterio_antecedente({cid}, {enf}, {aid}, {int(peso)}))"
        )
        return {
            "caso_id": cid,
            "enfermedad": enf,
            "antecedente_id": aid,
            "peso": int(peso),
        }

    def agregar_criterio_evolucion(
        self, caso_id: str, enfermedad: str, min_horas: int, max_horas: int
    ) -> dict[str, Any]:
        cid = self.validar_atomo(caso_id, "caso_id")
        enf = self.validar_atomo(enfermedad, "enfermedad")
        self._execute_bool(f"retractall(criterio_evolucion({cid}, {enf}, _, _))")
        self._execute_bool(
            f"assertz(criterio_evolucion({cid}, {enf}, {int(min_horas)}, {int(max_horas)}))"
        )
        return {
            "caso_id": cid,
            "enfermedad": enf,
            "min_horas": int(min_horas),
            "max_horas": int(max_horas),
        }

    def agregar_criterio_minimo(
        self, caso_id: str, enfermedad: str, evidencias: list[str]
    ) -> dict[str, Any]:
        cid = self.validar_atomo(caso_id, "caso_id")
        enf = self.validar_atomo(enfermedad, "enfermedad")
        evs_validas = [self.validar_atomo(e, "evidencia_id") for e in evidencias]
        evs_pl = self._formatear_lista_atomos(evs_validas)
        self._execute_bool(f"retractall(criterio_minimo({cid}, {enf}, _))")
        self._execute_bool(f"assertz(criterio_minimo({cid}, {enf}, {evs_pl}))")
        return {"caso_id": cid, "enfermedad": enf, "evidencias": evs_validas}

    def agregar_criterio_exclusion(
        self,
        caso_id: str,
        enfermedad: str,
        evidencia_id: str,
        valor_disparador: str,
        motivo: str,
    ) -> dict[str, Any]:
        cid = self.validar_atomo(caso_id, "caso_id")
        enf = self.validar_atomo(enfermedad, "enfermedad")
        evid = self.validar_atomo(evidencia_id, "evidencia_id")
        val = self.validar_atomo(valor_disparador, "valor_disparador")
        mot_pl = self._escapar_atomo_entrecomillado(motivo)
        self._execute_bool(
            f"retractall(criterio_exclusion({cid}, {enf}, {evid}, _, _))"
        )
        self._execute_bool(
            f"assertz(criterio_exclusion({cid}, {enf}, {evid}, {val}, {mot_pl}))"
        )
        return {
            "caso_id": cid,
            "enfermedad": enf,
            "evidencia_id": evid,
            "valor_disparador": val,
            "motivo": motivo,
        }

    def agregar_sintoma_alarma(
        self, caso_id: str, evidencia_id: str, motivo: str
    ) -> dict[str, Any]:
        cid = self.validar_atomo(caso_id, "caso_id")
        evid = self.validar_atomo(evidencia_id, "evidencia_id")
        mot_pl = self._escapar_atomo_entrecomillado(motivo)
        self._execute_bool(f"retractall(sintoma_alarma({cid}, {evid}, _))")
        self._execute_bool(f"assertz(sintoma_alarma({cid}, {evid}, {mot_pl}))")
        return {"caso_id": cid, "evidencia_id": evid, "motivo": motivo}

    def agregar_conflicto_declaraciones(
        self, caso_id: str, decl_id_1: str, decl_id_2: str, explicacion: str
    ) -> dict[str, Any]:
        cid = self.validar_atomo(caso_id, "caso_id")
        d1 = self.validar_atomo(decl_id_1, "declaracion_id_1")
        d2 = self.validar_atomo(decl_id_2, "declaracion_id_2")
        exp_pl = self._escapar_atomo_entrecomillado(explicacion)
        self._execute_bool(f"retractall(conflicto_declaraciones({cid}, {d1}, {d2}, _))")
        self._execute_bool(
            f"assertz(conflicto_declaraciones({cid}, {d1}, {d2}, {exp_pl}))"
        )
        return {
            "caso_id": cid,
            "declaracion_1": d1,
            "declaracion_2": d2,
            "explicacion": explicacion,
        }

    def agregar_conflicto_evidencia(
        self, caso_id: str, decl_id: str, evidencia_id: str, explicacion: str
    ) -> dict[str, Any]:
        cid = self.validar_atomo(caso_id, "caso_id")
        did = self.validar_atomo(decl_id, "declaracion_id")
        evid = self.validar_atomo(evidencia_id, "evidencia_id")
        exp_pl = self._escapar_atomo_entrecomillado(explicacion)
        self._execute_bool(f"retractall(conflicto_evidencia({cid}, {did}, {evid}, _))")
        self._execute_bool(
            f"assertz(conflicto_evidencia({cid}, {did}, {evid}, {exp_pl}))"
        )
        return {
            "caso_id": cid,
            "declaracion_id": did,
            "evidencia_id": evid,
            "explicacion": explicacion,
        }


    def listar_medicamentos(self) -> list[dict[str, Any]]:
        filas = self._query(
            "medicamento(MedId, Nombre, PA, Clase, Indicaciones, Contraindicaciones, Restricciones, Dosis)"
        )
        return [
            {
                "medicamento_id": f["MedId"],
                "nombre": f["Nombre"],
                "principio_activo": f["PA"],
                "clase": f["Clase"],
                "indicaciones": f["Indicaciones"] if isinstance(f["Indicaciones"], list) else [],
                "contraindicaciones": (
                    f["Contraindicaciones"] if isinstance(f["Contraindicaciones"], list) else []
                ),
                "restricciones": f["Restricciones"] if isinstance(f["Restricciones"], list) else [],
                "dosis_referencia": f["Dosis"],
            }
            for f in filas
        ]

    def obtener_medicamento(self, med_id: str) -> dict[str, Any] | None:
        mid = self.validar_atomo(med_id, "medicamento_id")
        filas = self._query(
            f"medicamento({mid}, Nombre, PA, Clase, Indicaciones, Contraindicaciones, Restricciones, Dosis)"
        )
        if not filas:
            return None
        f = filas[0]
        return {
            "medicamento_id": mid,
            "nombre": f["Nombre"],
            "principio_activo": f["PA"],
            "clase": f["Clase"],
            "indicaciones": f["Indicaciones"] if isinstance(f["Indicaciones"], list) else [],
            "contraindicaciones": (
                f["Contraindicaciones"] if isinstance(f["Contraindicaciones"], list) else []
            ),
            "restricciones": f["Restricciones"] if isinstance(f["Restricciones"], list) else [],
            "dosis_referencia": f["Dosis"],
        }

    def guardar_medicamento(
        self,
        med_id: str,
        nombre: str,
        principio_activo: str,
        clase: str,
        indicaciones: list[str],
        contraindicaciones: list[str],
        restricciones: list[str],
        dosis_referencia: str,
    ) -> dict[str, Any]:
        mid = self.validar_atomo(med_id, "medicamento_id")
        pa = self.validar_atomo(principio_activo, "principio_activo")
        cl = self.validar_atomo(clase, "clase")
        nom_pl = self._escapar_atomo_entrecomillado(nombre)
        ind_pl = self._formatear_lista_atomos(indicaciones)
        contra_pl = self._formatear_lista_atomos(contraindicaciones)
        rest_pl = self._formatear_lista_restricciones(restricciones)
        dosis_pl = self._escapar_atomo_entrecomillado(dosis_referencia)
        self._execute_bool(
            f"api_agregar_medicamento({mid}, {nom_pl}, {pa}, {cl}, {ind_pl}, {contra_pl}, {rest_pl}, {dosis_pl})"
        )
        return self.obtener_medicamento(mid)

    def eliminar_medicamento(self, med_id: str) -> bool:
        mid = self.validar_atomo(med_id, "medicamento_id")
        if self.obtener_medicamento(mid) is None:
            return False
        self._execute_bool(f"api_eliminar_medicamento({mid})")
        return True

    def listar_interacciones(self) -> list[dict[str, Any]]:
        filas = self._query("interaccion_farmaco(A, B, Severidad, Motivo)")
        return [
            {
                "farmaco_a": f["A"],
                "farmaco_b": f["B"],
                "severidad": f["Severidad"],
                "motivo": f["Motivo"],
            }
            for f in filas
        ]

    def guardar_interaccion(
        self, farmaco_a: str, farmaco_b: str, severidad: str, motivo: str
    ) -> dict[str, Any]:
        a = self.validar_atomo(farmaco_a, "farmaco_a")
        b = self.validar_atomo(farmaco_b, "farmaco_b")
        sev = self.validar_atomo(severidad, "severidad")
        mot_pl = self._escapar_atomo_entrecomillado(motivo)
        self._execute_bool(f"retractall(interaccion_farmaco({a}, {b}, _, _))")
        self._execute_bool(
            f"assertz(interaccion_farmaco({a}, {b}, {sev}, {mot_pl}))"
        )
        return {
            "farmaco_a": a,
            "farmaco_b": b,
            "severidad": sev,
            "motivo": motivo,
        }

    def eliminar_interaccion(self, farmaco_a: str, farmaco_b: str) -> bool:
        a = self.validar_atomo(farmaco_a, "farmaco_a")
        b = self.validar_atomo(farmaco_b, "farmaco_b")
        existe = bool(self._query(f"interaccion_farmaco({a}, {b}, _, _)"))
        if not existe:
            return False
        self._execute_bool(f"retractall(interaccion_farmaco({a}, {b}, _, _))")
        return True


    def obtener_base_conocimiento(
        self, caso_id: str | None = None
    ) -> dict[str, Any]:
        filtro_caso = self.validar_atomo(caso_id, "caso_id") if caso_id else "_"

        casos = [
            {
                "caso_id": f["CasoId"],
                "titulo": f["Titulo"],
                "dificultad": f["Dificultad"],
                "motivo": f["Motivo"],
                "hecho_prolog": (
                    f"caso({f['CasoId']}, {self._escapar_atomo_entrecomillado(f['Titulo'])}, "
                    f"{f['Dificultad']}, {self._escapar_atomo_entrecomillado(f['Motivo'])})."
                ),
            }
            for f in self._query(
                f"caso({filtro_caso if caso_id else 'CasoId'}, Titulo, Dificultad, Motivo)"
                if not caso_id
                else f"CasoId = {filtro_caso}, caso(CasoId, Titulo, Dificultad, Motivo)"
            )
        ]

        pacientes = [
            {
                "caso_id": f["CasoId"],
                "nombre": f["Nombre"],
                "edad": f["Edad"],
                "peso_kg": f["Peso"],
                "embarazo": f["Emb"],
                "alergias": f["Al"],
                "enfermedades_cronicas": f["Cr"],
                "medicamentos_actuales": f["Meds"],
                "hecho_prolog": (
                    f"paciente({f['CasoId']}, {self._escapar_atomo_entrecomillado(f['Nombre'])}, "
                    f"{f['Edad']}, {f['Peso']}, {f['Emb']}, {f['Al']}, {f['Cr']}, {f['Meds']})."
                ),
            }
            for f in self._query(
                "paciente(CasoId, Nombre, Edad, Peso, Emb, Al, Cr, Meds)"
                if not caso_id
                else f"CasoId = {filtro_caso}, paciente(CasoId, Nombre, Edad, Peso, Emb, Al, Cr, Meds)"
            )
        ]

        candidatas = [
            {
                "caso_id": f["CasoId"],
                "enfermedad_id": f["Enf"],
                "nombre": f["Nombre"],
                "hecho_prolog": (
                    f"enfermedad_candidata({f['CasoId']}, {f['Enf']}, "
                    f"{self._escapar_atomo_entrecomillado(f['Nombre'])})."
                ),
            }
            for f in self._query(
                "enfermedad_candidata(CasoId, Enf, Nombre)"
                if not caso_id
                else f"CasoId = {filtro_caso}, enfermedad_candidata(CasoId, Enf, Nombre)"
            )
        ]

        evidencias = [
            {
                "caso_id": f["CasoId"],
                "evidencia_id": f["EvId"],
                "tipo": f["Tipo"],
                "valor": f["Val"],
                "tiempo_horas": f["H"],
                "descripcion": f["Desc"],
                "hecho_prolog": (
                    f"evidencia({f['CasoId']}, {f['EvId']}, {f['Tipo']}, {f['Val']}, "
                    f"{f['H']}, {self._escapar_atomo_entrecomillado(f['Desc'])})."
                ),
            }
            for f in self._query(
                "evidencia(CasoId, EvId, Tipo, Val, H, Desc)"
                if not caso_id
                else f"CasoId = {filtro_caso}, evidencia(CasoId, EvId, Tipo, Val, H, Desc)"
            )
        ]

        antecedentes = [
            {
                "caso_id": f["CasoId"],
                "antecedente_id": f["AntId"],
                "categoria": f["Cat"],
                "descripcion": f["Desc"],
                "hecho_prolog": (
                    f"antecedente({f['CasoId']}, {f['AntId']}, {f['Cat']}, "
                    f"{self._escapar_atomo_entrecomillado(f['Desc'])})."
                ),
            }
            for f in self._query(
                "antecedente(CasoId, AntId, Cat, Desc)"
                if not caso_id
                else f"CasoId = {filtro_caso}, antecedente(CasoId, AntId, Cat, Desc)"
            )
        ]

        declaraciones = [
            {
                "caso_id": f["CasoId"],
                "declaracion_id": f["DeclId"],
                "emisor": f["Emisor"],
                "afirmacion_clave": f["Clave"],
                "texto": f["Texto"],
                "hecho_prolog": (
                    f"declaracion({f['CasoId']}, {f['DeclId']}, {f['Emisor']}, {f['Clave']}, "
                    f"{self._escapar_atomo_entrecomillado(f['Texto'])})."
                ),
            }
            for f in self._query(
                "declaracion(CasoId, DeclId, Emisor, Clave, Texto)"
                if not caso_id
                else f"CasoId = {filtro_caso}, declaracion(CasoId, DeclId, Emisor, Clave, Texto)"
            )
        ]

        pistas = [
            {
                "caso_id": f["CasoId"],
                "orden": f["Orden"],
                "texto": f["Texto"],
                "hecho_prolog": (
                    f"pista_caso({f['CasoId']}, {f['Orden']}, "
                    f"{self._escapar_atomo_entrecomillado(f['Texto'])})."
                ),
            }
            for f in self._query(
                "pista_caso(CasoId, Orden, Texto)"
                if not caso_id
                else f"CasoId = {filtro_caso}, pista_caso(CasoId, Orden, Texto)"
            )
        ]

        criterios_sintoma = [
            {
                "caso_id": f["CasoId"],
                "enfermedad": f["Enf"],
                "evidencia_id": f["EvId"],
                "peso": f["Peso"],
                "hecho_prolog": f"criterio_sintoma({f['CasoId']}, {f['Enf']}, {f['EvId']}, {f['Peso']}).",
            }
            for f in self._query(
                "criterio_sintoma(CasoId, Enf, EvId, Peso)"
                if not caso_id
                else f"CasoId = {filtro_caso}, criterio_sintoma(CasoId, Enf, EvId, Peso)"
            )
        ]

        criterios_antecedente = [
            {
                "caso_id": f["CasoId"],
                "enfermedad": f["Enf"],
                "antecedente_id": f["AntId"],
                "peso": f["Peso"],
                "hecho_prolog": f"criterio_antecedente({f['CasoId']}, {f['Enf']}, {f['AntId']}, {f['Peso']}).",
            }
            for f in self._query(
                "criterio_antecedente(CasoId, Enf, AntId, Peso)"
                if not caso_id
                else f"CasoId = {filtro_caso}, criterio_antecedente(CasoId, Enf, AntId, Peso)"
            )
        ]

        criterios_evolucion = [
            {
                "caso_id": f["CasoId"],
                "enfermedad": f["Enf"],
                "min_horas": f["MinH"],
                "max_horas": f["MaxH"],
                "hecho_prolog": f"criterio_evolucion({f['CasoId']}, {f['Enf']}, {f['MinH']}, {f['MaxH']}).",
            }
            for f in self._query(
                "criterio_evolucion(CasoId, Enf, MinH, MaxH)"
                if not caso_id
                else f"CasoId = {filtro_caso}, criterio_evolucion(CasoId, Enf, MinH, MaxH)"
            )
        ]

        criterios_minimo = [
            {
                "caso_id": f["CasoId"],
                "enfermedad": f["Enf"],
                "evidencias": f["Lista"],
                "hecho_prolog": f"criterio_minimo({f['CasoId']}, {f['Enf']}, {f['Lista']}).",
            }
            for f in self._query(
                "criterio_minimo(CasoId, Enf, Lista)"
                if not caso_id
                else f"CasoId = {filtro_caso}, criterio_minimo(CasoId, Enf, Lista)"
            )
        ]

        criterios_exclusion = [
            {
                "caso_id": f["CasoId"],
                "enfermedad": f["Enf"],
                "evidencia_id": f["EvId"],
                "valor_disparador": f["Val"],
                "motivo": f["Motivo"],
                "hecho_prolog": (
                    f"criterio_exclusion({f['CasoId']}, {f['Enf']}, {f['EvId']}, {f['Val']}, "
                    f"{self._escapar_atomo_entrecomillado(f['Motivo'])})."
                ),
            }
            for f in self._query(
                "criterio_exclusion(CasoId, Enf, EvId, Val, Motivo)"
                if not caso_id
                else f"CasoId = {filtro_caso}, criterio_exclusion(CasoId, Enf, EvId, Val, Motivo)"
            )
        ]

        sintomas_alarma = [
            {
                "caso_id": f["CasoId"],
                "evidencia_id": f["EvId"],
                "motivo": f["Motivo"],
                "hecho_prolog": (
                    f"sintoma_alarma({f['CasoId']}, {f['EvId']}, "
                    f"{self._escapar_atomo_entrecomillado(f['Motivo'])})."
                ),
            }
            for f in self._query(
                "sintoma_alarma(CasoId, EvId, Motivo)"
                if not caso_id
                else f"CasoId = {filtro_caso}, sintoma_alarma(CasoId, EvId, Motivo)"
            )
        ]

        asociadas = [
            {
                "enfermedad": f["Enf"],
                "complicacion": f["Comp"],
                "descripcion": f["Desc"],
                "hecho_prolog": (
                    f"enfermedad_asociada({f['Enf']}, {f['Comp']}, "
                    f"{self._escapar_atomo_entrecomillado(f['Desc'])})."
                ),
            }
            for f in self._query("enfermedad_asociada(Enf, Comp, Desc)")
        ]

        conflictos_decl = [
            {
                "caso_id": f["CasoId"],
                "declaracion_1": f["D1"],
                "declaracion_2": f["D2"],
                "explicacion": f["Exp"],
                "hecho_prolog": (
                    f"conflicto_declaraciones({f['CasoId']}, {f['D1']}, {f['D2']}, "
                    f"{self._escapar_atomo_entrecomillado(f['Exp'])})."
                ),
            }
            for f in self._query(
                "conflicto_declaraciones(CasoId, D1, D2, Exp)"
                if not caso_id
                else f"CasoId = {filtro_caso}, conflicto_declaraciones(CasoId, D1, D2, Exp)"
            )
        ]

        conflictos_ev = [
            {
                "caso_id": f["CasoId"],
                "declaracion_id": f["D"],
                "evidencia_id": f["Ev"],
                "explicacion": f["Exp"],
                "hecho_prolog": (
                    f"conflicto_evidencia({f['CasoId']}, {f['D']}, {f['Ev']}, "
                    f"{self._escapar_atomo_entrecomillado(f['Exp'])})."
                ),
            }
            for f in self._query(
                "conflicto_evidencia(CasoId, D, Ev, Exp)"
                if not caso_id
                else f"CasoId = {filtro_caso}, conflicto_evidencia(CasoId, D, Ev, Exp)"
            )
        ]

        medicamentos = [
            {
                **med,
                "hecho_prolog": (
                    f"medicamento({med['medicamento_id']}, "
                    f"{self._escapar_atomo_entrecomillado(med['nombre'])}, "
                    f"{med['principio_activo']}, {med['clase']}, "
                    f"{med['indicaciones']}, {med['contraindicaciones']}, "
                    f"{med['restricciones']}, "
                    f"{self._escapar_atomo_entrecomillado(med['dosis_referencia'])})."
                ),
            }
            for med in self.listar_medicamentos()
        ]

        interacciones = [
            {
                **inter,
                "hecho_prolog": (
                    f"interaccion_farmaco({inter['farmaco_a']}, {inter['farmaco_b']}, "
                    f"{inter['severidad']}, {self._escapar_atomo_entrecomillado(inter['motivo'])})."
                ),
            }
            for inter in self.listar_interacciones()
        ]

        hechos = {
            "casos": casos,
            "pacientes": pacientes,
            "enfermedades_candidatas": candidatas,
            "evidencias": evidencias,
            "antecedentes": antecedentes,
            "declaraciones": declaraciones,
            "pistas": pistas,
            "criterios_sintoma": criterios_sintoma,
            "criterios_antecedente": criterios_antecedente,
            "criterios_evolucion": criterios_evolucion,
            "criterios_minimo": criterios_minimo,
            "criterios_exclusion": criterios_exclusion,
            "sintomas_alarma": sintomas_alarma,
            "enfermedades_asociadas": asociadas,
            "conflictos_declaraciones": conflictos_decl,
            "conflictos_evidencia": conflictos_ev,
            "medicamentos": medicamentos,
            "interacciones_farmaco": interacciones,
        }

        resumen = {clave: len(lista) for clave, lista in hechos.items()}
        resumen["total_hechos"] = sum(resumen.values())

        return {
            "archivo_base": self.main_pl_path.as_posix(),
            "filtro_caso_id": caso_id,
            "resumen": resumen,
            "hechos": hechos,
        }

motor_prolog = PrologService()
