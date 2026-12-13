# Matriz de trazabilidad

| Requisito | Issue / Milestone | PR | Evidencia | Entregable | Estado |
|---|---|---|---|---|---|
| 3 casos clínicos | Milestones 1-3 | #30, #31, #35 | Archivos `caso1/caso2/caso3` | [Casos](../casos/) | Implementado |
| 4 enfermedades por caso | Milestone 1 | #23 | `casos/*.pl` | [Base Prolog](../tecnica/base-conocimiento-prolog.md) | Implementado |
| 10 evidencias por caso | Milestone 1 | #23 | Predicados `evidencia/6` | Casos clínicos | Implementado |
| 5 antecedentes por caso | Milestone 1 | #23 | Predicados `antecedente/4` | Casos clínicos | Implementado |
| 5 declaraciones por caso | Milestone 1 | #23 | Predicados `declaracion/5` | Casos clínicos | Implementado |
| 10 reglas por caso | Milestone 1 | #23 | Criterios y reglas `.pl` | Casos clínicos | Implementado |
| 15 medicamentos | Milestone 1 | #23 | `catalogo.pl` contiene 19 | [Catálogo](../casos/catalogo-medicamentos.md) | Implementado |
| Contradicciones | Milestones 1-2 | #23, #24 | `contradicciones.pl` | Casos y API | Implementado |
| Recomendación segura | Milestone 1-2 | #23, #24 | `recomendador.pl` | Casos y API | Implementado |
| Justificación lógica | Milestones 1-2 | #23, #24 | `explicador.pl` | Informe final | Implementado |
| Informe final | Milestone 2-3 | #31, #35 | API/informe/descarga HTML | [Manual](../manual/manual-usuario.md) | Implementado |
| Docker y Compose | Milestone 4 | #27 | Dockerfile/compose | [Docker](../tecnica/docker.md) | Implementado |
| CI/CD | Milestone 4 | #28, #34 | GitHub Actions | [CI/CD](../tecnica/ci-cd.md) | Implementado |
| Despliegue AWS | Milestone 4 | #34 | Workflow deploy EC2 | [Despliegue](../tecnica/despliegue.md) | Implementado en pipeline; URL por confirmar |
| Manual con capturas | Milestone 4 | Pendiente | Marcadores de captura | [Manual](../manual/manual-usuario.md) | Pendiente evidencia visual |
