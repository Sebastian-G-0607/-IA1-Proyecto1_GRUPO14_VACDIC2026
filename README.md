# Logic Detective: Diagnóstico y Farmacia

Repositorio del proyecto **Logic Detective: Diagnóstico y Farmacia**, desarrollado para el Laboratorio de Inteligencia Artificial 1, Escuela de Vacaciones Diciembre 2026.

> **Aviso académico:** el sistema no sustituye el criterio de un profesional de la salud y no debe utilizarse con pacientes reales.

## Inicio rápido

```bash
cd logic-detective-mvp
python -m pip install -r requirements.txt
uvicorn main:app --host 0.0.0.0 --port 4000
```

- Interfaz: `http://localhost:4000/ui`
- Swagger: `http://localhost:4000/docs`

## Documentación

La documentación completa se encuentra en [`docs/`](docs/README.md):

- [Documentación técnica](docs/tecnica/)
- [Casos clínicos](docs/casos/)
- [Manual de usuario](docs/manual/manual-usuario.md)
- [Gestión GitHub](docs/gestion/)
- [Informe de participación](docs/informe-participacion.md)

## Contenido del repositorio

- `logic-detective-mvp/app/`: API y interfaz Python.
- `logic-detective-mvp/prolog/`: base de conocimiento y pruebas `plunit`.
- `logic-detective-mvp/tests/`: pruebas `pytest`.
- `docs/`: documentación técnica y entregables.
- `docker-compose.yml`: despliegue con Docker Compose.
- `.github/workflows/aws-deploy.yaml`: CI/CD y despliegue AWS.
