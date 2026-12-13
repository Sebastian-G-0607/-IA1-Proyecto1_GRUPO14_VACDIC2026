# Documentación de la API REST

La API está construida con **FastAPI** (`logic-detective-mvp/main.py`) y ofrece documentación interactiva OpenAPI/Swagger en `/docs` y ReDoc en `/redoc`.

---

## 1. Endpoints generales y estado del sistema

| Método | Ruta | Descripción |
|---|---|---|
| `GET` | `/` | Metadatos del sistema, cantidad de casos cargados, medicamentos en catálogo y rutas a `/docs` y `/ui`. |
| `GET` | `/api/health` | Verificación de salud (`status: "ok"`, `prolog_cargado: true/false`, lista de IDs de casos). |

---

## 2. Módulo de Consulta e Investigación (`app/api_consulta.py`)

Prefijo: `/api/consulta`. Todos los endpoints de sesión requieren un `consulta_id` generado al iniciar la consulta y registran automáticamente cada acción en `BitacoraManager`.

| Método | Ruta | Parámetros / Body | Descripción |
|---|---|---|---|
| `GET` | `/api/consulta/casos` | — | Lista los casos disponibles en Prolog junto con su estado actual (`sin_iniciar`, `en_progreso`, `completado`). |
| `GET` | `/api/consulta/sesiones` | — | Lista todas las sesiones registradas en memoria. |
| `POST` | `/api/consulta/iniciar` | JSON `{caso_id, investigador}` | Inicia una sesión (`201 Created`), devuelve `consulta_id`, datos del caso, paciente y enfermedades candidatas. |
| `GET` | `/api/consulta/{consulta_id}` | Path `consulta_id` | Estado actual de la sesión, caso, paciente y candidatas. |
| `GET` | `/api/consulta/{consulta_id}/interrogar` | Query opcional `emisor=paciente\|familiar` | Revela declaraciones del paciente o familiares y las marca descubiertas en Prolog. |
| `GET` | `/api/consulta/{consulta_id}/antecedentes` | Path `consulta_id` | Revela antecedentes y factores de riesgo del caso. |
| `GET` | `/api/consulta/{consulta_id}/sintomas` | Path `consulta_id` | Revela evidencias de tipo `sintoma`. |
| `GET` | `/api/consulta/{consulta_id}/signos` | Path `consulta_id` | Revela evidencias de tipo `signo`. |
| `GET` | `/api/consulta/{consulta_id}/pruebas` | Query opcional `incluir_resultados=bool` | Lista las pruebas del caso; oculta `valor` y `tiempo_horas` de las aún no solicitadas (salvo `incluir_resultados=true`). |
| `POST` | `/api/consulta/{consulta_id}/pruebas` | JSON `{prueba_id?}` | Solicita una prueba específica (o todas si `prueba_id` es `null`) y revela sus resultados. |
| `GET` | `/api/consulta/{consulta_id}/linea-temporal` | Path `consulta_id` | Devuelve las evidencias descubiertas ordenadas cronológicamente por Prolog. |
| `GET` | `/api/consulta/{consulta_id}/analisis` | Path `consulta_id` | Ejecuta inferencia progresiva en Prolog: compatibilidades, criterios mínimos, descartes, alarmas, probabilidades y progreso. |
| `GET` | `/api/consulta/{consulta_id}/contradicciones` | Path `consulta_id` | Detecta contradicciones entre declaraciones y evidencias descubiertas en la sesión. |
| `POST` / `GET` | `/api/consulta/{consulta_id}/pista` | Path `consulta_id` | Desbloquea la siguiente pista ordenada del caso. |
| `POST` | `/api/consulta/{consulta_id}/diagnosticar` | JSON `{diagnostico, observaciones?}` | Emite diagnóstico final, evalúa acierto, calcula tratamiento seguro/descartado/alternativas en Prolog, cierra la sesión y retorna el informe completo. |
| `GET` | `/api/consulta/{consulta_id}/bitacora` | Path `consulta_id` | Devuelve el historial cronológico de acciones ejecutadas en la sesión. |
| `GET` | `/api/consulta/{consulta_id}/informe` | Path `consulta_id` | Recupera el informe final de una sesión completada (`409` si aún no se emite diagnóstico). |
| `POST` | `/api/consulta/{consulta_id}/reiniciar` | Path `consulta_id` | Limpia `descubierto/3` en Prolog para esa sesión y reinicia contadores y bitácora. |

---

## 3. Módulo Administrativo (`app/api_admin.py`)

Prefijo: `/api/admin`. Todas las operaciones modifican dinámicamente la base de conocimiento en SWI-Prolog.

### Casos clínicos y elementos del caso
| Método | Ruta | Descripción |
|---|---|---|
| `GET` | `/api/admin/casos` | Lista casos con datos del paciente y conteos de candidatas, evidencias, antecedentes, declaraciones y pistas. |
| `GET` | `/api/admin/casos/{caso_id}` | Detalle completo del caso, contradicciones y hechos Prolog serializados. |
| `POST` | `/api/admin/casos` | Crea un caso completo (`201 Created`) con paciente, candidatas, evidencias, antecedentes, declaraciones, pistas y criterios. |
| `PUT` | `/api/admin/casos/{caso_id}` | Actualiza título, dificultad, motivo y opcionalmente datos del paciente. |
| `DELETE` | `/api/admin/casos/{caso_id}` | Elimina un caso y todos sus hechos asociados en Prolog. |
| `PUT` / `POST` | `/api/admin/casos/{caso_id}/paciente` | Crea o actualiza los datos del paciente del caso. |
| `POST` | `/api/admin/casos/{caso_id}/enfermedades` | Agrega o actualiza una enfermedad candidata (`201 Created`). |
| `DELETE` | `/api/admin/casos/{caso_id}/enfermedades/{enfermedad_id}` | Elimina una enfermedad candidata del caso. |
| `POST` | `/api/admin/casos/{caso_id}/evidencias` | Agrega una evidencia (`201 Created`). |
| `PUT` | `/api/admin/casos/{caso_id}/evidencias/{evidencia_id}` | Actualiza una evidencia existente. |
| `DELETE` | `/api/admin/casos/{caso_id}/evidencias/{evidencia_id}` | Elimina una evidencia del caso. |
| `POST` | `/api/admin/casos/{caso_id}/antecedentes` | Agrega un antecedente o factor de riesgo (`201 Created`). |
| `DELETE` | `/api/admin/casos/{caso_id}/antecedentes/{antecedente_id}` | Elimina un antecedente. |
| `POST` | `/api/admin/casos/{caso_id}/declaraciones` | Agrega una declaración de paciente o familiar (`201 Created`). |
| `DELETE` | `/api/admin/casos/{caso_id}/declaraciones/{declaracion_id}` | Elimina una declaración. |
| `POST` | `/api/admin/casos/{caso_id}/pistas` | Agrega o actualiza una pista por orden (`201 Created`). |
| `POST` | `/api/admin/casos/{caso_id}/criterios` | Registra criterios de síntoma, antecedente, evolución, mínimos, exclusión, alarmas y conflictos (`201 Created`). |

### Catálogo farmacéutico y base de conocimiento
| Método | Ruta | Descripción |
|---|---|---|
| `GET` | `/api/admin/medicamentos` | Lista todos los medicamentos cargados en Prolog. |
| `GET` | `/api/admin/medicamentos/{med_id}` | Obtiene el detalle de un medicamento. |
| `POST` | `/api/admin/medicamentos` | Agrega un nuevo medicamento (`201 Created`, `409` si ya existe). |
| `PUT` | `/api/admin/medicamentos/{med_id}` | Actualiza un medicamento existente. |
| `DELETE` | `/api/admin/medicamentos/{med_id}` | Elimina un medicamento del catálogo. |
| `GET` | `/api/admin/interacciones` | Lista las interacciones farmacológicas registradas. |
| `POST` | `/api/admin/interacciones` | Registra o actualiza una interacción (`201 Created`). |
| `DELETE` | `/api/admin/interacciones` | Elimina una interacción pasando query params `farmaco_a` y `farmaco_b`. |
| `GET` | `/api/admin/conocimiento` | Devuelve los hechos cargados en Prolog en texto literal y estructurado (admite `?caso_id=...`). |
| `POST` | `/api/admin/recargar` | Restaura la base de conocimiento desde los archivos `.pl` originales. |

---

## 4. Ejemplos de Request / Response

### Iniciar consulta (`POST /api/consulta/iniciar`)
**Request:**
```json
{
  "caso_id": "caso_fiebre",
  "investigador": "Dra. Ana"
}
```
**Response (`201 Created`):**
```json
{
  "consulta_id": "cons_a1b2c3d4",
  "estado": "en_progreso",
  "investigador": "Dra. Ana",
  "iniciada_en": "2026-12-12T18:00:00+00:00",
  "caso": {
    "caso_id": "caso_fiebre",
    "titulo": "Fiebre y dolor de cuerpo",
    "dificultad": "intermedio",
    "motivo": "Paciente de 24 años con fiebre alta de 3 días, dolor detrás de los ojos, mialgias intensas y erupción cutánea leve."
  },
  "paciente": {
    "caso_id": "caso_fiebre",
    "nombre": "Mateo Morales",
    "edad": 24,
    "peso_kg": 68,
    "embarazo": "no",
    "alergias": ["ninguna"],
    "enfermedades_cronicas": ["gastritis_leve"],
    "medicamentos_actuales": ["omeprazol"]
  },
  "enfermedades_candidatas": [
    {"enfermedad_id": "dengue", "nombre": "Dengue"},
    {"enfermedad_id": "influenza", "nombre": "Influenza estacional"},
    {"enfermedad_id": "covid_19", "nombre": "COVID-19"},
    {"enfermedad_id": "faringitis_bacteriana", "nombre": "Faringitis bacteriana"}
  ]
}
```

### Emitir diagnóstico (`POST /api/consulta/{consulta_id}/diagnosticar`)
**Request:**
```json
{
  "diagnostico": "dengue",
  "observaciones": "Antígeno NS1 positivo y plaquetas bajas; evitar AINEs."
}
```
**Response (`200 OK` - extracto):**
```json
{
  "consulta_id": "cons_a1b2c3d4",
  "estado": "completado",
  "evaluacion_investigador": {
    "diagnostico_emitido": "dengue",
    "acierto_diagnostico": true,
    "evidencia_suficiente": true,
    "respaldado_por_evidencia_descubierta": true
  },
  "conclusion_prolog": {
    "diagnostico_mas_probable": {"enfermedad": "dengue", "puntaje": 100, "nivel": "alta"}
  }
}
```

---

## 5. Códigos de estado y error

| Código HTTP | Significado en la API | Casos típicos |
|---|---|---|
| `200 OK` | Operación exitosa | Consultas GET, actualizaciones PUT, eliminación DELETE, emisión de diagnóstico. |
| `201 Created` | Recurso o sesión creada | `POST /api/consulta/iniciar`, `POST /api/admin/casos`, `POST /api/admin/medicamentos`. |
| `400 Bad Request` | Regla de negocio inválida | Emitir un diagnóstico que no pertenece a las enfermedades candidatas del caso. |
| `404 Not Found` | Recurso inexistente | `consulta_id`, `caso_id`, `prueba_id`, `med_id` o interacción no encontrada. |
| `409 Conflict` | Conflicto de estado o duplicado | Pedir `/informe` antes de emitir diagnóstico, o crear un caso/medicamento con ID existente. |
| `422 Unprocessable Entity` | Error de validación | Payload Pydantic inválido o identificador que no cumple el formato de átomo Prolog (`^[a-z][a-z0-9_]*$`). |

---

## 6. Autenticación

El sistema es un simulador académico sin gestión de cuentas ni autenticación por tokens; las rutas `/api/*` y `/ui/*` están abiertas para facilitar evaluación académica y pruebas automatizadas. En `/ui/`, el usuario únicamente indica su nombre de investigador (almacenado en `nicegui_app.storage.user`) para etiquetar sus sesiones en bitácora.
