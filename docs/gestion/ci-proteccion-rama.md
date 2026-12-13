# CI y protección de rama

## Workflow

[Workflow `aws-deploy.yaml`](https://github.com/Sebastian-G-0607/-IA1-Proyecto1_GRUPO14_VACDIC2026/blob/main/.github/workflows/aws-deploy.yaml)

El workflow se ejecuta en `push` a `main` y mediante ejecución manual (`workflow_dispatch`) con los siguientes pasos:

1. Checkout.
2. Python 3.11.
3. Instalación de SWI-Prolog.
4. Instalación de dependencias.
5. Pruebas Prolog `plunit`.
6. Pruebas Python `pytest`.
7. Construcción y publicación de imagen GHCR.
8. Despliegue por SSH en AWS EC2.

## Reglas requeridas

- Pull request obligatorio.
- Sin push directo a `main`.
- Al menos una aprobación distinta del autor.
- Workflow de CI obligatorio antes de integrar.

Estas reglas deben confirmarse desde la configuración de GitHub.
