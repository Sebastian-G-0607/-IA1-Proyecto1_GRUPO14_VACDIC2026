# Integración y Despliegue Continuo (CI/CD)

El flujo de CI/CD está automatizado con **GitHub Actions** en el archivo [`.github/workflows/aws-deploy.yaml`](../../.github/workflows/aws-deploy.yaml).

---

## 1. Descripción del flujo de GitHub Actions

El workflow **Logic Detective Deploy** se divide en tres jobs secuenciales:

1. **`test`** (Integración Continua / Calidad):
   - Ejecuta sobre `ubuntu-latest`.
   - Configura Python 3.11 con caché de `pip` (`logic-detective-mvp/requirements.txt`).
   - Instala `swi-prolog` mediante `apt-get`.
   - Instala las dependencias de Python.
   - Ejecuta toda la suite lógica en SWI-Prolog:
     `swipl -g "consult('logic-detective-mvp/prolog/pruebas/prueba_todo.plt'), run_tests, halt" -t "halt(1)"`
   - Ejecuta toda la suite de pruebas en Python desde `logic-detective-mvp/`:
     `python -m pytest tests -v`
2. **`build`** (`needs: test`):
   - Depende de que todas las pruebas Prolog y Python aprueben.
   - Define el nombre de imagen `ghcr.io/<owner_en_minusculas>/logic-detective-app:latest`.
   - Construye la imagen Docker desde `./logic-detective-mvp`.
   - Inicia sesión en GitHub Container Registry (`ghcr.io`) con `GITHUB_TOKEN` y publica la imagen (`docker push`).
3. **`deploy`** (`needs: build`):
   - Copia `docker-compose.yml` hacia la carpeta `logic-detective` en la instancia AWS EC2 mediante `appleboy/scp-action@v0.1.7`.
   - Se conecta por SSH (`appleboy/ssh-action@v1.0.3`), autentica en `ghcr.io`, descarga la nueva imagen (`docker compose pull`), reinicia el contenedor (`docker compose up -d --remove-orphans`) y limpia imágenes huérfanas (`docker image prune -f`).

---

## 2. Eventos que lo disparan

- **`push` a la rama `main`** cuando existen cambios en:
  - `logic-detective-mvp/**`
  - `docker-compose.yml`
- **`workflow_dispatch`**: ejecución manual bajo demanda desde la pestaña *Actions* de GitHub.

[https://github.com/Sebastian-G-0607/-IA1-Proyecto1_GRUPO14_VACDIC2026/actions](https://github.com/Sebastian-G-0607/-IA1-Proyecto1_GRUPO14_VACDIC2026/actions)

![](../images/ci-cd.png)


---

## 3. Reglas de protección de la rama `main`

De acuerdo con la política de trabajo del equipo y `.github/CODEOWNERS` (`* @Sebastian-G-0607`):
- No se permiten push directos a `main`.
- Todo cambio se integra mediante Pull Request vinculado a un issue (`Closes #...`).
- Se requiere aprobación de revisión cruzada por otro integrante del equipo.
- Se exige que las verificaciones de CI concluyan con éxito antes de hacer merge.

---

## 4. Estrategia de despliegue

El despliegue utiliza **publicación de imagen en GHCR + actualización por Docker Compose sobre SSH** en AWS EC2 (`us-east-1`). Esta estrategia garantiza que la máquina virtual de producción no compile dependencias ni ejecute pruebas localmente, sino que descargue exactamente la imagen validada por el job `test` y construida en `build`.

### Secretos configurados en GitHub
- `AWS_HOST`: IP pública o DNS de la instancia EC2.
- `AWS_USER`: Usuario SSH de la VM (por ejemplo `ubuntu` o `ec2-user`).
- `AWS_SSH_KEY`: Llave privada SSH para acceso automatizado desde GitHub Actions.
- `GITHUB_TOKEN`: Token automático de GitHub Actions con permisos `packages: write` / `read`.
