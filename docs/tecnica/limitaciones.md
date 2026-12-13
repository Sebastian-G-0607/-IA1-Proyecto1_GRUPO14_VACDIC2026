# Limitaciones, Alcance Académico y Riesgos

## 1. Aviso académico obligatorio

> **ADVERTENCIA IMPORTANTE:** *Logic Detective: Diagnóstico y Farmacia* es un proyecto exclusivamente académico desarrollado para el curso **Laboratorio de Inteligencia Artificial 1 (Escuela de Vacaciones Diciembre 2026)**.
>
> **No sustituye el criterio, la evaluación clínica ni la prescripción de un médico o farmacéutico profesional.** Los casos clínicos, criterios de puntaje y dosis de medicamentos se utilizan únicamente con fines educativos y de demostración de inteligencia artificial simbólica; **no debe utilizarse con pacientes reales**.

---

## 2. Limitaciones de la base de conocimiento

1. **Modelo simplificado de casos:** Cada caso clínico modela 4 enfermedades candidatas cerradas (`enfermedad_candidata/3`) con un conjunto acotado de síntomas, signos, pruebas y antecedentes. Enfermedades fuera de esa lista no son consideradas por el motor para ese caso.
2. **Pesos y puntajes heurísticos deterministas:** Los puntajes asignados en `criterio_sintoma/4` y `criterio_antecedente/4` son pesos expertos fijos calibrados para fines pedagógicos, no probabilidades epidemiológicas reales (bayesiana o estadística poblacional).
3. **Contradicciones premodeladas:** La detección de inconsistencias se apoya en hechos explícitos `conflicto_declaraciones/4` y `conflicto_evidencia/4` declarados por el ingeniero de conocimiento, no en procesamiento de lenguaje natural libre sobre texto arbitrario.
4. **Dosis de referencia estándar:** El catálogo farmacéutico (`catalogo.pl`) registra dosis de referencia en texto para adultos o población general según el caso; no calcula ajuste posológico automático por peso corporal (`PesoKg`) o depuración renal/hepática cuantitativa.

---

## 3. Limitaciones del motor de inferencia y arquitectura

1. **Persistencia en memoria RAM:** Tanto `BitacoraManager` (`app/bitacora.py`) como los hechos dinámicos agregados o editados en SWI-Prolog (`assertz`/`retractall`) residen en memoria. Al reiniciar el contenedor o invocar `POST /api/admin/recargar`, se pierden las sesiones previas y la base de conocimiento vuelve al estado de los archivos `.pl`.
2. **Concurrencia serializada en PySwip:** Debido a que `pyswip` opera sobre un hilo único (`ThreadPoolExecutor(max_workers=1)`), las consultas Prolog se ejecutan de forma secuencial. Esto es suficiente para carga académica/demo, pero limitaría escenarios de muy alta concurrencia simultánea.
3. **Sin autenticación ni control de acceso por roles:** Cualquier visitante de `/ui/admin` puede crear, modificar o eliminar casos y medicamentos en memoria.

---

## 4. Riesgos y recomendaciones

| Riesgo | Impacto | Recomendación / Mitigación |
|---|---|---|
| Interpretación de resultados por un usuario no técnico como diagnóstico real | Alto | Mantener visible el aviso académico en la pantalla de inicio (`/ui/`), en el informe (`/ui/consulta/{id}/informe`) y en la copia HTML descargable. |
| Pérdida de casos creados en `/ui/admin` al reiniciar Docker | Medio | Documentar que los casos permanentes deben guardarse como archivos `.pl` en `prolog/casos/` y versionarse en Git. |
| Uso de identificadores no válidos en el módulo admin | Bajo | Validación previa en Pydantic y `PrologService.validar_atomo` (`^[a-z][a-z0-9_]*$`) con mensajes claros en UI y HTTP `422`. |
| Desincronización por recarga o reinicio durante una consulta abierta | Bajo | La UI limpia referencias `404` obsoletas en `user_storage` y muestra mensajes claros para iniciar una nueva sesión. |
