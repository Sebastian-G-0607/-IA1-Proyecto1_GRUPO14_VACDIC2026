# Despliegue en la Nube (AWS EC2)

El despliegue productivo de **Logic Detective: Diagnóstico y Farmacia** se realiza en una máquina virtual **AWS EC2** en la región `us-east-1`, ejecutando el contenedor Docker publicado en GitHub Container Registry (`ghcr.io`).

---

## 1. Proveedor e infraestructura

- **Proveedor:** Amazon Web Services (AWS) — Amazon EC2.
- **Región:** `us-east-1` (N. Virginia), configurada en `.github/workflows/aws-deploy.yaml`.
- **Tipo de instancia:** EC2 - T3.micro - Ubuntu
- **URL pública del sistema:** [https://18-207-144-159.nip.io/ui/](https://18-207-144-159.nip.io/ui/)

---

## 2. Pasos de creación y configuración de la máquina virtual

1. **Lanzamiento de instancia EC2:** Crear instancia Linux (Ubuntu LTS) en `us-east-1` con par de llaves SSH (`.pem`) asociado.
2. **Configuración de Security Group (Firewall):**
   - **SSH (`22/TCP`):** Acceso para administración y despliegue vía GitHub Actions.
   - **HTTP aplicación (`4000/TCP`):** Abierto (`0.0.0.0/0`) para acceder a la interfaz web (`/ui/`), Swagger (`/docs`) y API (`/api/*`).
3. **Instalación de Docker y Docker Compose en la VM:**
   ```bash
   sudo apt-get update
   sudo apt-get install -y ca-certificates curl gnupg
   # Instalación oficial de Docker Engine y docker-compose-plugin
   curl -fsSL https://get.docker.com | sudo sh
   sudo usermod -aG docker $USER
   ```
4. **Preparación del directorio de trabajo:**
   ```bash
   mkdir -p ~/logic-detective
   ```

---

## 3. Despliegue automatizado vs. manual

### Despliegue automatizado (CI/CD)
Cada vez que se aprueba e integra un cambio en `main` que afecte `logic-detective-mvp/**` o `docker-compose.yml`, el job `deploy` de `.github/workflows/aws-deploy.yaml`:
1. Copia `docker-compose.yml` a `~/logic-detective` en la EC2.
2. Autentica Docker contra `ghcr.io`.
3. Descarga la imagen `ghcr.io/<owner>/logic-detective-app:latest`.
4. Ejecuta `docker compose -f docker-compose.yml up -d --remove-orphans`.

### Ejecución manual directa en la VM (respaldo)
Si se requiere levantar o verificar manualmente dentro de la instancia EC2:
```bash
cd ~/logic-detective
export IMAGE_NAME=ghcr.io/sebastian-g-0607/logic-detective-app:latest
docker compose pull
docker compose up -d
docker compose ps
```

---

## 4. Consideraciones de seguridad

- **Llaves y secretos:** La llave SSH privada (`AWS_SSH_KEY`), host (`AWS_HOST`) y usuario (`AWS_USER`) se resguardan exclusivamente en *GitHub Repository Secrets*, nunca en el repositorio.
- **Imágenes firmadas/centralizadas:** La instancia EC2 descarga únicamente la imagen construida después de pasar las pruebas automatizadas.
- **Alcance académico:** Al ser un entorno demostrativo sin datos reales de pacientes, el tráfico se sirve sobre HTTP en el puerto `4000` y no almacena información médica sensible ni credenciales personales. En un entorno productivo real se recomendaría añadir HTTPS (TLS vía Nginx/ALB + Let's Encrypt) y autenticación de usuarios.
