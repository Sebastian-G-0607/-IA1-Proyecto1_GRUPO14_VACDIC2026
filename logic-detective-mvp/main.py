from __future__ import annotations

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api_admin import router as admin_router
from app.api_consulta import router as consulta_router
from app.prolog_engine import motor_prolog
from app.ui import UI_MOUNT_PATH, crear_interfaz

app = FastAPI(
    title="Logic Detective: Diagnóstico y Farmacia API",
    description=(
        "API REST del sistema experto médico-farmacéutico basado en SWI-Prolog y PySwip. "
        "Incluye el módulo de consulta progresiva con bitácora e informe final (HU-08) "
        "y el módulo administrativo sincronizado en tiempo real con Prolog (HU-09)."
    ),
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(consulta_router)
app.include_router(admin_router)


@app.get("/", tags=["Sistema"])
def inicio() -> dict[str, object]:
    casos = motor_prolog.listar_casos()
    meds = motor_prolog.listar_medicamentos()
    return {
        "nombre": "Logic Detective: Diagnóstico y Farmacia",
        "proposito": (
            "Sistema experto basado en inferencia lógica en Prolog para investigar casos clínicos, "
            "detectar contradicciones, determinar el diagnóstico más probable y recomendar "
            "tratamientos farmacológicos seguros."
        ),
        "estado": "activo",
        "casos_disponibles": len(casos),
        "medicamentos_catalogo": len(meds),
        "documentacion": "/docs",
        "interfaz": UI_MOUNT_PATH,
    }


@app.get("/api/health", tags=["Sistema"])
def healthcheck() -> dict[str, object]:
    casos = motor_prolog.listar_casos()
    return {
        "status": "ok",
        "prolog_cargado": len(casos) > 0,
        "casos": [c["caso_id"] for c in casos],
    }


crear_interfaz(app)
