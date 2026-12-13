# Logic Detective: Diagnóstico y Farmacia

Documentación del proyecto **Logic Detective: Diagnóstico y Farmacia**, desarrollado para el Laboratorio de Inteligencia Artificial 1, Escuela de Vacaciones Diciembre 2026.

> **Aviso académico:** el sistema no sustituye el criterio de un profesional de la salud y no debe utilizarse con pacientes reales.

## Propósito

Logic Detective es un sistema experto web que utiliza una base de conocimiento en **SWI-Prolog** para analizar casos clínicos, detectar contradicciones, calcular probabilidades diagnósticas y recomendar medicamentos académicamente seguros. **Python/FastAPI** expone la API, **PySwip** integra el motor lógico, **NiceGUI** presenta la interfaz y **Docker** permite el despliegue reproducible.

## Equipo

| Integrante | Rol de proyecto |
|---|---|
| Sebastián Romero | Product Owner |
| Eduardo Sebastián Gutierrez | DevOps y calidad (QA) |
| Christian Chinchilla | Desarrollador de aplicación |
| Eduardo Lau | Ingeniero de conocimiento |

La distribución y evidencias por persona están en [informe de participación](gestion/informe-participacion.md).

## Tecnologías

- Python 3.11
- FastAPI y Uvicorn
- NiceGUI
- PySwip
- SWI-Prolog
- pytest y pruebas `plunit`
- Docker y Docker Compose
- GitHub Actions
- AWS EC2 y GHCR

## Documentación

- [Arquitectura](tecnica/arquitectura.md)
- [Base de conocimiento Prolog](tecnica/base-conocimiento-prolog.md)
- [Integración Python-Prolog](tecnica/integracion-python-prolog.md)
- [API REST](tecnica/api.md)
- [Docker](tecnica/docker.md)
- [CI/CD](tecnica/ci-cd.md)
- [Pruebas](tecnica/pruebas.md)
- [Despliegue](tecnica/despliegue.md)
- [Limitaciones](tecnica/limitaciones.md)
- [Manual de usuario](manual/manual-usuario.md)
- [Solución de problemas](manual/solucion-problemas.md)
- [Casos clínicos](casos/)
- [Gestión GitHub](gestion/)
- [Informe de participación](informe-participacion.md)
- [Anexos y plantillas](anexos/)

## Ejecución local

### Requisitos

- Python 3.11
- SWI-Prolog instalado
- `pip`

### Ejecución

```bash
cd logic-detective-mvp
python -m pip install -r requirements.txt
uvicorn main:app --host 0.0.0.0 --port 4000
```

Accesos:

- Interfaz: `http://localhost:4000/ui`
- API: `http://localhost:4000/api`
- Swagger: `http://localhost:4000/docs`

### Docker Compose

```bash
export IMAGE_NAME=ghcr.io/<propietario>/logic-detective-app:latest
docker compose up -d
```

El servicio escucha el puerto `4000`.

## Pruebas

```bash
cd logic-detective-mvp
python -m pytest tests -v

swipl -g "consult('logic-detective-mvp/prolog/pruebas/prueba_todo.plt'), run_tests, halt" -t "halt(1)"
```

La suite completa está documentada en [Pruebas](tecnica/pruebas.md).

## Evidencias del repositorio

- [Repositorio en GitHub](https://github.com/Sebastian-G-0607/-IA1-Proyecto1_GRUPO14_VACDIC2026)
- [Issues](https://github.com/Sebastian-G-0607/-IA1-Proyecto1_GRUPO14_VACDIC2026/issues)
- [Pull requests](https://github.com/Sebastian-G-0607/-IA1-Proyecto1_GRUPO14_VACDIC2026/pulls)
- [Milestones](https://github.com/Sebastian-G-0607/-IA1-Proyecto1_GRUPO14_VACDIC2026/milestones)
- [GitHub Actions](https://github.com/Sebastian-G-0607/-IA1-Proyecto1_GRUPO14_VACDIC2026/actions)
- [Workflow de despliegue](https://github.com/Sebastian-G-0607/-IA1-Proyecto1_GRUPO14_VACDIC2026/blob/main/.github/workflows/aws-deploy.yaml)


