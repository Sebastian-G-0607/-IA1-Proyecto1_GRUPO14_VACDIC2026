# Contenerización con Docker y Docker Compose

El proyecto incluye un `Dockerfile` en `logic-detective-mvp/Dockerfile` y un archivo de orquestación `docker-compose.yml` en la raíz del repositorio.

---

## 1. Explicación del `Dockerfile`

Ubicación: `logic-detective-mvp/Dockerfile`

```dockerfile
FROM python:3.11-slim

RUN apt-get update && apt-get install -y --no-install-recommends \
    swi-prolog \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

EXPOSE 4000
CMD ["sh", "-c", "uvicorn main:app --host 0.0.0.0 --port ${PORT:-4000}"]
```

### Detalles clave
- **Imagen base (`python:3.11-slim`):** Reduce el tamaño de imagen manteniendo compatibilidad completa con PySwip y FastAPI.
- **Instalación de SWI-Prolog:** Instala `swi-prolog` vía `apt-get` con `--no-install-recommends` y limpia `/var/lib/apt/lists/*` para minimizar capas.
- **Caché de dependencias:** Copia `requirements.txt` e instala dependencias Python antes de copiar el resto del código fuente (`COPY . .`).
- **Puerto configurable:** Expone el puerto `4000` y arranca Uvicorn escuchando en `0.0.0.0:${PORT:-4000}`.

---

## 2. Explicación de `docker-compose.yml`

Ubicación: `docker-compose.yml` (raíz del repositorio)

```yaml
services:
  logic-detective:
    image: ${IMAGE_NAME}
    container_name: logic-detective
    restart: unless-stopped
    ports:
      - "${PORT:-4000}:${PORT:-4000}"
    environment:
      - PORT=${PORT:-4000}
    healthcheck:
      test: ["CMD", "python", "-c", "import urllib.request; urllib.request.urlopen('http://localhost:${PORT:-4000}/docs')"]
      interval: 30s
      timeout: 5s
      retries: 3
      start_period: 15s
    logging:
      driver: "json-file"
      options:
        max-size: "10m"
        max-file: "3"
```

---

## 3. Servicios, puertos, volúmenes, redes y variables de entorno

- **Servicio único:** `logic-detective` (contenedor `logic-detective`).
- **Red:** Utiliza la red bridge por defecto creada por Docker Compose.
- **Volúmenes:** No monta volúmenes externos persistentes; la base de conocimiento Prolog y la aplicación se empaquetan dentro de la imagen y el estado de sesiones/ediciones administrativas reside en memoria mientras el contenedor está activo.
- **Puertos:** Mapea `${PORT:-4000}:${PORT:-4000}` (por defecto `4000:4000`).
- **Healthcheck:** Consulta `http://localhost:${PORT:-4000}/docs` cada 30 segundos (timeout 5s, 3 reintentos, periodo inicial 15s).
- **Política de logs:** Driver `json-file` rotado a máximo 3 archivos de 10 MB.

### Variables de entorno
| Variable | Valor por defecto | Uso |
|---|---|---|
| `IMAGE_NAME` | *(requerida en `docker-compose.yml`)* | Imagen a descargar/levantar (en producción: `ghcr.io/<owner>/logic-detective-app:latest`, o localmente p. ej. `logic-detective-app:local`). |
| `PORT` | `4000` | Puerto de escucha de Uvicorn y mapeo del contenedor. |
| `PROLOG_MAIN_PATH` | `<app>/prolog/main.pl` | Ruta opcional para sobreescribir el archivo raíz de Prolog. |

---

## 4. Comandos para construir y levantar localmente

### Opción A: Construir y ejecutar usando `docker-compose.yml`
```bash
# 1. Construir la imagen local desde logic-detective-mvp/
docker build -t logic-detective-app:local ./logic-detective-mvp

# 2. Levantar el servicio indicando IMAGE_NAME
IMAGE_NAME=logic-detective-app:local docker compose up -d

# 3. Verificar estado y logs
docker compose ps
docker compose logs -f logic-detective
```

### Opción B: Ejecución directa con `docker run`
```bash
docker build -t logic-detective-app:local ./logic-detective-mvp
docker run -d --name logic-detective -p 4000:4000 logic-detective-app:local
```

### Acceso una vez levantado
- **Interfaz Web:** `http://localhost:4000/ui/`
- **Swagger / OpenAPI:** `http://localhost:4000/docs`
- **Healthcheck API:** `http://localhost:4000/api/health`

### Detener el servicio
```bash
docker compose down
```

---


## 5. Solución de problemas comunes

| Síntoma | Causa probable | Solución |
|---|---|---|
| `ERROR: The IMAGE_NAME variable is not set` al usar `docker compose` | No se definió `IMAGE_NAME` en el entorno ni en `.env`. | Ejecutar `IMAGE_NAME=logic-detective-app:local docker compose up -d` o crear un `.env` con `IMAGE_NAME=...`. |
| Puerto `4000` ya en uso | Otro proceso o contenedor ocupa el puerto `4000`. | Ejecutar con otro puerto: `PORT=8080 IMAGE_NAME=logic-detective-app:local docker compose up -d`. |
| Error al importar `pyswip` dentro del contenedor | Falta `swi-prolog` en la imagen. | Reconstruir sin caché: `docker build --no-cache -t logic-detective-app:local ./logic-detective-mvp`. |
| Contenedor marcado como `unhealthy` | La app tardó más de 15s o falló al cargar `main.pl`. | Revisar logs con `docker logs logic-detective`. |
