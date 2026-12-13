# Arquitectura del Sistema — Logic Detective: Diagnóstico y Farmacia

> **Aviso académico:** *Logic Detective: Diagnóstico y Farmacia* es un sistema experto con fines exclusivamente académicos. No sustituye el criterio de un profesional de la salud y no debe utilizarse con pacientes reales.

---

## 1. Descripción general de la arquitectura

*Logic Detective: Diagnóstico y Farmacia* sigue una arquitectura web en capas centrada en **inteligencia artificial simbólica**. La separación principal garantiza que **toda la lógica de inferencia clínica, detección de contradicciones, cálculo de probabilidades y filtrado de seguridad farmacológica resida exclusivamente en SWI-Prolog**, mientras que **Python** actúa como capa de exposición REST (FastAPI), puente de integración (PySwip), gestión de sesiones/bitácora en memoria y presentación web (NiceGUI).

Las decisiones clave de diseño son:

1. **Separación estricta entre razonamiento simbólico y aplicación web:** Prolog ejecuta todas las deducciones (`prolog/motor/` y `prolog/farmacia/`), sin duplicar reglas clínicas en Python.
2. **Aislamiento por sesión de consulta:** La API registra descubrimientos progresivos (`descubierto/3`) por `consulta_id`, permitiendo que múltiples usuarios o pruebas investiguen un caso sin revelar toda la información desde el inicio.
3. **Sincronización dinámica en memoria:** El módulo administrativo modifica hechos `dynamic`/`multifile` en Prolog (`assertz`/`retractall`) a través de `api.pl` y `PrologService`, reflejando los cambios de inmediato en nuevas consultas.
4. **Despliegue unificado en contenedor:** Un único servicio Docker (`logic-detective`) empaqueta Python 3.11 + SWI-Prolog + NiceGUI + FastAPI en el puerto `4000` (configurable por variable de entorno `PORT`).

---

## 2. Diagrama de componentes

```mermaid
flowchart LR
    U["Usuario / Evaluador (Navegador Web)"] -->|"HTTP/WebSocket :4000"| UI["Interfaz Web NiceGUI (/ui)"]
    U -->|"HTTP REST"| API["API REST FastAPI (/api/*, /docs)"]
    UI -->|"httpx (AsyncClient)"| API
    API -->|"Estado de sesión y bitácora"| BIT["BitacoraManager (app/bitacora.py)"]
    API -->|"Consultas y CRUD"| PYSWIP["Puente PrologService (app/prolog_engine.py)"]
    PYSWIP -->|"Hilo único + RLock (PySwip)"| SWIPL["SWI-Prolog (prolog/main.pl)"]
    SWIPL --> SCH["schema.pl (Hechos dinámicos)"]
    SWIPL --> CASOS["casos/*.pl (3 casos clínicos)"]
    SWIPL --> FARM["farmacia/catalogo.pl + recomendador.pl"]
    SWIPL --> MOT["motor/inferencia.pl + contradicciones.pl + explicador.pl"]
    SWIPL --> FAC["api.pl (Fachada plana)"]
```

---

## 3. Responsabilidad de cada componente

| Componente | Ubicación en el repositorio | Responsabilidad principal |
|---|---|---|
| **Interfaz Web (NiceGUI)** | `logic-detective-mvp/app/ui.py`, `ui_consulta.py`, `ui_informe.py`, `ui_admin.py` | Vistas web montadas bajo `/ui`: catálogo de casos (`/ui/`), investigación progresiva (`/ui/consulta/{id}`), informe final descargable (`/ui/consulta/{id}/informe`) y administración (`/ui/admin`). |
| **Punto de entrada FastAPI** | `logic-detective-mvp/main.py` | Inicializa la aplicación FastAPI, configura CORS, expone `/` y `/api/health`, registra los routers `/api/consulta` y `/api/admin` y monta NiceGUI en `/ui`. |
| **API de Consulta** | `logic-detective-mvp/app/api_consulta.py` | Orquesta sesiones de investigación progresiva: inicio de consulta, interrogatorio, síntomas, signos, antecedentes, solicitud de pruebas, pistas, análisis lógico, contradicciones, diagnóstico final e informe. |
| **API Administrativa** | `logic-detective-mvp/app/api_admin.py` | Expone operaciones CRUD para casos, pacientes, enfermedades candidatas, evidencias, antecedentes, declaraciones, pistas, criterios clínicos, medicamentos, interacciones y visualización/recarga de la base de conocimiento. |
| **Gestor de Bitácora** | `logic-detective-mvp/app/bitacora.py` | Mantiene en memoria (protegido con `threading.RLock`) las sesiones de consulta (`cons_<hex>`), historial paso a paso, elementos descubiertos, pistas reveladas e informe final generado. |
| **Puente PySwip** | `logic-detective-mvp/app/prolog_engine.py` | Encapsula `pyswip.Prolog` en un `ThreadPoolExecutor(max_workers=1)` serializado con `RLock`, valida átomos (`^[a-z][a-z0-9_]*$`), escapa cadenas y normaliza términos Prolog a tipos JSON de Python. |
| **Esquema y Fachada Prolog** | `logic-detective-mvp/prolog/main.pl`, `schema.pl`, `api.pl` | Define predicados `dynamic`/`multifile`, carga todos los módulos y expone predicados planos `api_*` consumibles desde PySwip sin estructuras anidadas complejas. |
| **Motor de Inferencia** | `logic-detective-mvp/prolog/motor/inferencia.pl`, `contradicciones.pl`, `explicador.pl` | Evalúa compatibilidad (síntomas, antecedentes, evolución, criterios mínimos), exclusiones, alarmas, puntajes, diagnóstico más probable, contradicciones y trazas de reglas activadas (modo global y modo por sesión). |
| **Módulo de Farmacia** | `logic-detective-mvp/prolog/farmacia/catalogo.pl`, `recomendador.pl` | Modela 19 medicamentos e interacciones farmacológicas y filtra tratamientos seguros descartando fármacos por alergia, diagnóstico, riesgo de dengue (AINEs), enfermedad crónica, embarazo, edad o interacción. |
| **Casos Clínicos** | `logic-detective-mvp/prolog/casos/caso1_fiebre.pl`, `caso2_digestivo.pl`, `caso3_respiratorio.pl` | Contienen los hechos, criterios clínicos, alarmas, complicaciones y conflictos de los 3 casos obligatorios (`caso_fiebre`, `caso_digestivo`, `caso_respiratorio`). |

---

## 4. Flujo de una consulta típica

1. **Inicio de sesión:** El usuario entra a `/ui/` y selecciona un caso (por ejemplo `caso_fiebre`). La UI llama a `POST /api/consulta/iniciar`, que crea un `consulta_id` único en `BitacoraManager` y retorna datos básicos del caso, paciente y enfermedades candidatas (sin revelar hallazgos ni diagnóstico).
2. **Investigación progresiva:** El usuario ejecuta acciones en `/ui/consulta/{consulta_id}`:
   - Interrogar al paciente/familiares (`GET /api/consulta/{id}/interrogar`).
   - Examinar síntomas (`GET /api/consulta/{id}/sintomas`) y signos (`GET /api/consulta/{id}/signos`).
   - Revisar antecedentes (`GET /api/consulta/{id}/antecedentes`).
   - Solicitar pruebas diagnósticas (`POST /api/consulta/{id}/pruebas`).
3. **Registro de descubrimiento:** Cada endpoint registra los IDs revelados en `BitacoraManager` y ejecuta `api_registrar_descubrimiento(ConsultaId, Tipo, ItemId)` en Prolog para asertar hechos `descubierto/3`.
4. **Inferencia en tiempo real:** Al consultar línea temporal, contradicciones o análisis lógico (`GET /api/consulta/{id}/analisis`), PySwip consulta los predicados `*_sesion` en Prolog (`probabilidad_diagnostico_sesion/5`, `diagnostico_descartado_sesion/4`, etc.), considerando **únicamente** la evidencia descubierta hasta ese momento.
5. **Emisión de diagnóstico e informe final:** Cuando el usuario emite su diagnóstico (`POST /api/consulta/{id}/diagnosticar`), el backend evalúa tanto la inferencia de sesión como la evaluación global en Prolog, calcula medicamentos seguros, descartados y alternativas en `recomendador.pl`, guarda el informe completo en `BitacoraManager` y redirige a `/ui/consulta/{id}/informe`.

```mermaid
sequenceDiagram
    actor M as Médico Investigador
    participant UI as NiceGUI (/ui)
    participant API as FastAPI (/api/consulta)
    participant BIT as BitacoraManager
    participant PL as SWI-Prolog (api.pl)

    M->>UI: Selecciona caso e inicia consulta
    UI->>API: POST /api/consulta/iniciar
    API->>BIT: Crea sesión y paso 1 en bitácora
    API-->>UI: consulta_id + caso + paciente
    M->>UI: Interroga / examina / solicita prueba
    UI->>API: GET/POST acción de investigación
    API->>PL: api_registrar_descubrimiento(cons_x, tipo, id)
    API->>BIT: Registra hallazgo y paso en bitácora
    M->>UI: Solicita análisis lógico
    UI->>API: GET /api/consulta/{id}/analisis
    API->>PL: api_probabilidad_sesion / api_descartados_sesion / api_alarmas_sesion
    PL-->>API: Ranking, exclusiones y alarmas
    M->>UI: Emite diagnóstico final
    UI->>API: POST /api/consulta/{id}/diagnosticar
    API->>PL: api_diagnostico_final + api_meds_seguros + api_meds_descartados + api_regla_activada
    API->>BIT: Cierra sesión y guarda informe
    API-->>UI: Informe final completo
```

---

## 5. Tecnologías usadas y justificación

| Tecnología | Versión / Referencia | Justificación en el proyecto |
|---|---|---|
| **SWI-Prolog** | `swi-prolog` (Debian apt en Docker) | Motor estándar de programación lógica con soporte para predicados `dynamic`/`multifile`, `findall/3`, `sort/4`, `format/2` y pruebas unitarias con `plunit` (`.plt`). |
| **Python** | `3.11-slim` | Lenguaje principal del backend, puente de integración y pruebas automatizadas. |
| **FastAPI + Uvicorn** | `fastapi>=0.115.0`, `uvicorn[standard]>=0.30.0` | Framework REST tipado con validación automática mediante Pydantic v2 (`schemas.py`) y documentación interactiva OpenAPI en `/docs`. |
| **PySwip** | `pyswip>=0.3.2` | Puente nativo hacia la biblioteca compartida de SWI-Prolog (`libswipl`), permitiendo consultar y actualizar hechos en memoria desde Python. |
| **NiceGUI** | `nicegui>=2.0.0` | Framework web en Python integrado directamente sobre FastAPI (`ui.run_with`), agilizando la creación de interfaces reactivas sin separar un proyecto frontend Node.js. |
| **pytest + httpx** | `pytest>=8.0.0`, `httpx>=0.27.0` | Pruebas automatizadas de motor Prolog, endpoints REST (`TestClient`) y lógica de interfaz. |
| **Docker & Docker Compose** | `Dockerfile`, `docker-compose.yml` | Garantiza portabilidad entre desarrollo, CI y despliegue en la nube con SWI-Prolog y dependencias Python preinstaladas. |
| **GitHub Actions + AWS EC2** | `.github/workflows/aws-deploy.yaml` | Automatiza pruebas Prolog/Python, construcción y publicación de imagen en GHCR y despliegue continuo en instancia EC2. |

---

## 6. Diagrama de despliegue

```mermaid
flowchart TB
    DEV["Desarrollador / PR a main"] -->|"git push / merge"| GHA["GitHub Actions (aws-deploy.yaml)"]
    subgraph CI ["Pipeline CI/CD en GitHub"]
        T["Job test: swipl (prueba_todo.plt) + pytest"] --> B["Job build: docker build & push"]
        B --> GHCR["GitHub Container Registry (ghcr.io/<owner>/logic-detective-app:latest)"]
    end
    GHA --> T
    subgraph AWS ["Máquina Virtual AWS EC2 (us-east-1)"]
        SSH["Job deploy (SCP docker-compose.yml + SSH)"] --> DC["Docker Compose"]
        DC --> CONT["Contenedor logic-detective (Puerto 4000:4000)"]
    end
    GHCR -->|"docker compose pull"| DC
    USER["Usuario final (Internet)"] -->|"HTTP :4000 (/ui, /docs, /api/*)"| CONT
```

