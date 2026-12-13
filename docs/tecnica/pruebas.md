# Pruebas Automatizadas

El proyecto cuenta con **54 pruebas automatizadas** divididas en dos niveles complementarios: **25 pruebas lógicas en SWI-Prolog (`plunit`)** y **29 pruebas en Python (`pytest`)** que cubren puente PySwip, API REST e interfaz NiceGUI.

---

## 1. Tipos de pruebas y herramientas usadas

| Nivel | Herramienta | Ubicación | Qué valida |
|---|---|---|---|
| **Lógica Prolog (unitarias y dominio)** | SWI-Prolog `plunit` | `logic-detective-mvp/prolog/pruebas/*.plt` | Reglas de inferencia, exclusión, probabilidades, contradicciones, farmacia, fachada `api_*` y requisitos mínimos de los 3 casos. |
| **Integración Python–Prolog** | `pytest` | `logic-detective-mvp/tests/test_prolog_engine.py` | Carga de `main.pl`, serialización JSON, inferencia de los 3 casos, filtros de farmacia, sincronización admin y aislamiento progresivo `_sesion`. |
| **API REST / End-to-End de consulta** | `pytest` + `fastapi.testclient.TestClient` | `logic-detective-mvp/tests/test_api_consulta.py` | Flujo completo de investigación progresiva, bitácora, informe final, aislamiento entre sesiones y errores HTTP 404/400. |
| **API Administrativa** | `pytest` + `TestClient` | `logic-detective-mvp/tests/test_api_admin.py` | CRUD de casos, pacientes, medicamentos, interacciones, visor de base de conocimiento y recarga en memoria. |
| **Interfaz Web (NiceGUI)** | `pytest` + mocks de cliente HTTP | `logic-detective-mvp/tests/test_ui_inicio.py`, `test_ui_consulta.py`, `test_ui_informe.py`, `test_ui_admin.py` | Rutas `/ui/*`, manejo de sesiones en `user_storage`, revelación progresiva, envío seguro de diagnóstico sin duplicación, descarga HTML y formularios admin. |

---

## 2. Cómo ejecutar las pruebas

### Pruebas de SWI-Prolog (`plunit`)
Desde la raíz del repositorio:
```bash
swipl -g "consult('logic-detective-mvp/prolog/pruebas/prueba_todo.plt'), run_tests, halt" -t "halt(1)"
```

### Pruebas de Python (`pytest`)
Desde `logic-detective-mvp/`:
```bash
python -m pytest tests -v
```

> Nota: Para ejecutar `pytest`, `swi-prolog` debe estar instalado en el sistema porque `app/prolog_engine.py` inicializa `PrologService()` al importarse. También pueden ejecutarse dentro de Docker o en el pipeline de GitHub Actions.

---

## 3. Cobertura y detalle de casos probados

### A. Suite Prolog (`prolog/pruebas/prueba_todo.plt` — 25 tests)
- **`prueba_caso1.plt` (4 tests):** 4 enfermedades candidatas, datos completos de paciente, mínimos de evidencias/antecedentes/declaraciones y descarte de `ibuprofeno`, `aspirina` y `naproxeno` en dengue.
- **`prueba_caso2.plt` (3 tests):** Mínimos del caso digestivo y discriminación por evolución > 72h y coprológico hacia `amebiasis`.
- **`prueba_caso3.plt` (3 tests):** Mínimos del caso respiratorio y descarte por alergia a penicilina, hipertensión (`pseudoefedrina`) e interacción con `warfarina`.
- **`prueba_farmacia.plt` (5 tests):** Mínimo de 15 medicamentos en catálogo, recomendación segura de `paracetamol` y `azitromicina`, descartes por embarazo/edad y bloqueo preventivo de AINEs si dengue sigue sin descartarse.
- **`prueba_inferencia.plt` (6 tests):** Diagnóstico más probable de los 3 casos (`dengue`, `amebiasis`, `sinusitis`), alarmas, complicaciones asociadas, respeto estricto al `ValorDisparador` de exclusión e inferencia progresiva aislada por sesión.
- **`prueba_contradicciones_explicador.plt` (4 tests):** Contradicciones en los 3 casos, generación de `informe_final_caso/2`, fachada `api_*` + CRUD dinámico y requisito de haber descubierto ambos elementos para reportar contradicciones en sesión.

### B. Suite Python (`tests/` — 29 tests)
- **`test_prolog_engine.py` (5 tests):** Carga inicial y serialización JSON, inferencia de 3 casos, descartes y alternativas de farmacia, sincronización admin $\rightarrow$ Prolog e inferencia progresiva por sesión.
- **`test_api_consulta.py` (3 tests):** Flujo E2E completo de consulta progresiva, bitácora e informe; diagnóstico sin evidencia suficiente y aislamiento entre dos sesiones simultáneas; manejo de HTTP 404 y 400.
- **`test_api_admin.py` (3 tests):** CRUD completo de caso y sincronización con consulta; CRUD de medicamentos/interacciones y vista de conocimiento; edición de paciente y recarga (`POST /api/admin/recargar`).
- **`test_ui_inicio.py` (6 tests):** Preservación de `/api/*` y `/docs` junto a `/ui`, catálogo real/dinámico, ciclo de sesión individual (`sin_iniciar` $\rightarrow$ `en_progreso` $\rightarrow$ `completado`), limpieza de referencia 404, catálogo vacío y manejo de error de conexión.
- **`test_ui_consulta.py` (4 tests):** Normalización de rutas `/ui`, renderizado sin efectos secundarios, revelación progresiva con reanudación de sesión y limpieza de caché local ante 404.
- **`test_ui_informe.py` (5 tests):** Estados pendiente/404/ok, reapertura solo lectura, manejo seguro de pérdida de conexión tras POST sin reenviar duplicado, descarga HTML con escape de observaciones y limpieza de referencia 404.
- **`test_ui_admin.py` (3 tests):** Habilitación de `/ui/admin`, helpers de listas y restricciones (`edad_min`, `embarazo_prohibido`) y flujo admin de alta/edición + visor Prolog.

---

## 4. Relación entre pruebas y criterios de aceptación

| Criterio de aceptación del enunciado | Pruebas que lo verifican |
|---|---|
| Al menos 3 casos con >=4 candidatas, >=10 evidencias, >=5 antecedentes, >=5 declaraciones | `prueba_caso1.plt`, `prueba_caso2.plt`, `prueba_caso3.plt` |
| Catálogo >= 15 medicamentos con indicaciones, contraindicaciones e interacciones | `prueba_farmacia.plt::catalogo_minimo_15_medicamentos`, `test_api_admin.py` |
| Descarte de dengue antes de recomendar AINEs e ibuprofeno contraindicado | `prueba_caso1.plt`, `prueba_farmacia.plt`, `test_prolog_engine.py` |
| Detección de contradicciones entre declaraciones y evidencias | `prueba_contradicciones_explicador.plt`, `test_api_consulta.py` |
| Investigación progresiva sin revelar todo al inicio y registro en bitácora | `prueba_inferencia.plt`, `test_api_consulta.py`, `test_ui_consulta.py` |
| Módulo administrativo sincronizado en tiempo real con Prolog | `test_api_admin.py`, `test_prolog_engine.py`, `test_ui_admin.py` |
| Informe final completo con diagnóstico, tratamiento, descartes y reglas activadas | `prueba_contradicciones_explicador.plt`, `test_api_consulta.py`, `test_ui_informe.py` |
