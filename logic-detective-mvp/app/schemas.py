from __future__ import annotations

from typing import Literal
from pydantic import BaseModel, Field


class IniciarConsultaRequest(BaseModel):

    caso_id: str = Field(..., examples=["caso_fiebre"])
    investigador: str = Field(default="medico_investigador", examples=["Dra. Ana"])


class SolicitarPruebaRequest(BaseModel):

    prueba_id: str | None = Field(
        default=None,
        description="ID de la prueba a solicitar. Si se omite, se revelan todas las pruebas pendientes.",
        examples=["prueba_ns1_dengue"],
    )


class EmitirDiagnosticoRequest(BaseModel):

    diagnostico: str = Field(..., examples=["dengue"])
    observaciones: str | None = Field(
        default=None,
        description="Notas clínicas opcionales que quedan registradas en la bitácora.",
    )


class PacientePayload(BaseModel):

    nombre: str = Field(..., min_length=1, examples=["Mateo Morales"])
    edad: int = Field(..., ge=0, le=130, examples=[24])
    peso_kg: float = Field(..., gt=0, examples=[68])
    embarazo: Literal["si", "no"] = Field(default="no")
    alergias: list[str] = Field(default_factory=lambda: ["ninguna"])
    enfermedades_cronicas: list[str] = Field(default_factory=lambda: ["ninguna"])
    medicamentos_actuales: list[str] = Field(default_factory=lambda: ["ninguno"])


class EnfermedadCandidataPayload(BaseModel):

    enfermedad_id: str = Field(..., examples=["dengue"])
    nombre: str = Field(..., min_length=1, examples=["Dengue"])


class EvidenciaPayload(BaseModel):

    evidencia_id: str = Field(..., examples=["fiebre_alta"])
    tipo: Literal["sintoma", "signo", "prueba"]
    valor: Literal["presente", "ausente", "positivo", "negativo"]
    tiempo_horas: int = Field(..., ge=0, examples=[72])
    descripcion: str = Field(..., min_length=1)


class EvidenciaUpdatePayload(BaseModel):

    tipo: Literal["sintoma", "signo", "prueba"]
    valor: Literal["presente", "ausente", "positivo", "negativo"]
    tiempo_horas: int = Field(..., ge=0)
    descripcion: str = Field(..., min_length=1)


class AntecedentePayload(BaseModel):

    antecedente_id: str = Field(..., examples=["viaje_zona_endemica"])
    categoria: str = Field(..., examples=["viaje"])
    descripcion: str = Field(..., min_length=1)


class DeclaracionPayload(BaseModel):

    declaracion_id: str = Field(..., examples=["decl_f1"])
    emisor: Literal["paciente", "familiar"]
    afirmacion_clave: str = Field(..., examples=["niega_viajes"])
    texto: str = Field(..., min_length=1)


class PistaPayload(BaseModel):

    orden: int = Field(..., ge=1, examples=[1])
    texto: str = Field(..., min_length=1)


class CriterioSintomaItem(BaseModel):
    enfermedad: str
    evidencia_id: str
    peso: int = Field(..., ge=1, le=100)


class CriterioAntecedenteItem(BaseModel):
    enfermedad: str
    antecedente_id: str
    peso: int = Field(..., ge=1, le=100)


class CriterioEvolucionItem(BaseModel):
    enfermedad: str
    min_horas: int = Field(..., ge=0)
    max_horas: int = Field(..., ge=0)


class CriterioMinimoItem(BaseModel):
    enfermedad: str
    evidencias: list[str] = Field(..., min_length=1)


class CriterioExclusionItem(BaseModel):
    enfermedad: str
    evidencia_id: str
    valor_disparador: Literal["presente", "ausente", "positivo", "negativo"]
    motivo: str = Field(..., min_length=1)


class SintomaAlarmaItem(BaseModel):
    evidencia_id: str
    motivo: str = Field(..., min_length=1)


class ConflictoDeclaracionesItem(BaseModel):
    declaracion_1: str
    declaracion_2: str
    explicacion: str = Field(..., min_length=1)


class ConflictoEvidenciaItem(BaseModel):
    declaracion_id: str
    evidencia_id: str
    explicacion: str = Field(..., min_length=1)


class CriteriosCasoPayload(BaseModel):

    criterios_sintoma: list[CriterioSintomaItem] = Field(default_factory=list)
    criterios_antecedente: list[CriterioAntecedenteItem] = Field(default_factory=list)
    criterios_evolucion: list[CriterioEvolucionItem] = Field(default_factory=list)
    criterios_minimo: list[CriterioMinimoItem] = Field(default_factory=list)
    criterios_exclusion: list[CriterioExclusionItem] = Field(default_factory=list)
    sintomas_alarma: list[SintomaAlarmaItem] = Field(default_factory=list)
    conflictos_declaraciones: list[ConflictoDeclaracionesItem] = Field(default_factory=list)
    conflictos_evidencia: list[ConflictoEvidenciaItem] = Field(default_factory=list)


class CasoCreatePayload(BaseModel):

    caso_id: str = Field(..., examples=["caso_migrana"])
    titulo: str = Field(..., min_length=1, examples=["Cefalea intensa"])
    dificultad: Literal["basico", "intermedio", "avanzado"] = Field(default="intermedio")
    motivo: str = Field(..., min_length=1)
    paciente: PacientePayload | None = None
    enfermedades_candidatas: list[EnfermedadCandidataPayload] = Field(default_factory=list)
    evidencias: list[EvidenciaPayload] = Field(default_factory=list)
    antecedentes: list[AntecedentePayload] = Field(default_factory=list)
    declaraciones: list[DeclaracionPayload] = Field(default_factory=list)
    pistas: list[PistaPayload] = Field(default_factory=list)
    criterios: CriteriosCasoPayload | None = None


class CasoUpdatePayload(BaseModel):

    titulo: str = Field(..., min_length=1)
    dificultad: Literal["basico", "intermedio", "avanzado"] = Field(default="intermedio")
    motivo: str = Field(..., min_length=1)
    paciente: PacientePayload | None = None


class MedicamentoCreatePayload(BaseModel):

    medicamento_id: str = Field(..., examples=["acetaminofen_iv"])
    nombre: str = Field(..., min_length=1, examples=["Paracetamol IV"])
    principio_activo: str = Field(..., examples=["acetaminofen"])
    clase: str = Field(..., examples=["analgesico_antipiretico"])
    indicaciones: list[str] = Field(default_factory=list)
    contraindicaciones: list[str] = Field(default_factory=list)
    restricciones: list[str] = Field(
        default_factory=list,
        examples=[["embarazo_prohibido", "edad_min(12)"]],
    )
    dosis_referencia: str = Field(..., min_length=1)


class MedicamentoUpdatePayload(BaseModel):

    nombre: str = Field(..., min_length=1)
    principio_activo: str
    clase: str
    indicaciones: list[str] = Field(default_factory=list)
    contraindicaciones: list[str] = Field(default_factory=list)
    restricciones: list[str] = Field(default_factory=list)
    dosis_referencia: str = Field(..., min_length=1)


class InteraccionPayload(BaseModel):

    farmaco_a: str = Field(..., examples=["aine"])
    farmaco_b: str = Field(..., examples=["warfarina"])
    severidad: Literal["leve", "moderada", "grave"]
    motivo: str = Field(..., min_length=1)
