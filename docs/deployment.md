# Despliegue continuo

El workflow `.github/workflows/ci-cd.yml` aplica este flujo:

1. En pull requests y `main`, ejecuta Ruff, format check, mypy y pytest.
2. Sólo en `main`, construye una imagen `linux/amd64`, publica las etiquetas trazables `sha-<commit>` y `main`, y captura el digest inmutable generado por el registry.
3. El job protegido por el Environment `production` fija la release al digest exacto y copia su definición junto con un `.env` temporal a la VPS.
4. La VPS descarga la imagen, reemplaza el contenedor y espera su health check.
5. Si la nueva versión no queda saludable, `deploy-remote.sh` restaura automáticamente la definición anterior.

No se abre el puerto 8000 en la VPS. El contenedor se une a la red Docker externa `reverse-proxy`, desde donde Nginx Proxy Manager puede resolver el servicio como `notify:8000`.

## 1. Usar la clave SSH dedicada a despliegues

La identidad de automatización ya está creada en `~/.ssh/id_ed25519_deploy`, separada de las claves personal y de GitLab. Está instalada para el usuario `ubuntu` y puede reutilizarse únicamente en repositorios confiables que desplieguen en esta VPS.

Comprueba la identidad y el acceso desde tu PC:

```bash
ssh-keygen -lf ~/.ssh/id_ed25519_deploy.pub
ssh -F /dev/null \
  -i ~/.ssh/id_ed25519_deploy \
  -o IdentitiesOnly=yes \
  ubuntu@149.56.47.9 true
```

La huella esperada es `SHA256:1L1QmvlVPa1S0MRl7bYwMloXyXrSGuXCikUQfjGy++w` y su comentario es `github-actions-deploy`. No regeneres ni sobrescribas esa ruta. El workflow necesita una clave sin passphrase porque se ejecuta sin interacción.

Compartir esta identidad entre proyectos simplifica la operación, pero también comparte su alcance: un repositorio comprometido podría acceder a la misma VPS. Limita el secreto a Environments protegidos de repositorios propios y confiables, y rota la clave si cualquiera de ellos se ve comprometido.

## 2. Verificar la clave conservada del host

```bash
ssh-keygen -lf ~/.ssh/vps_known_hosts
```

La huella ED25519 observada y verificada durante la preparación de la VPS es:

```text
SHA256:RkGWpXl73VthPTgKQwRW8f1WfcNhdQVRn3ULiBFTqWc
```

No continúes si la huella ED25519 obtenida es distinta. El contenido completo de `~/.ssh/vps_known_hosts`, no sólo la huella, será el secreto `VPS_KNOWN_HOSTS`. Este archivo identifica a la VPS y puede reutilizarse en los repositorios confiables que despliegan al mismo host.

## 3. Crear el Environment de GitHub

En `Triplerush/Notify_relay` abre:

`Settings → Environments → New environment → production`

Configura `main` como única deployment branch. Para despliegue completamente continuo no agregues aprobación manual; si prefieres controlar cada salida, agrega un required reviewer y el job esperará aprobación antes de acceder a los secretos.

### Variables del Environment

| Nombre | Valor |
|---|---|
| `VPS_HOST` | `149.56.47.9` |
| `VPS_PORT` | `22` |
| `VPS_USER` | `ubuntu` |
| `DEPLOY_PATH` | `/home/ubuntu/proyects/notify` |

### Secretos del Environment

| Nombre | Contenido |
|---|---|
| `VPS_SSH_PRIVATE_KEY` | Contenido completo de `~/.ssh/id_ed25519_deploy`. |
| `VPS_KNOWN_HOSTS` | Contenido completo de `~/.ssh/vps_known_hosts`. |
| `NOTIFY_API_KEY` | API key de producción de 32–256 letras, números, `_` o `-`. Se recomienda generar una nueva con `openssl rand -hex 32`. |
| `TELEGRAM_BOT_TOKEN` | Token real entregado por BotFather. |
| `TELEGRAM_CHAT_ID` | Identificador numérico real del chat. |

No agregues `GITHUB_TOKEN`: GitHub lo crea por ejecución. El workflow limita sus permisos por job y lo usa para publicar y descargar la imagen del mismo repositorio.

## 4. Verificar la configuración de Actions

En `Settings → Actions → General`:

- permite ejecutar Actions en el repositorio;
- conserva habilitadas las acciones de GitHub y las acciones verificadas usadas por el workflow;
- comprueba que ninguna política de organización impida `packages: write` para `GITHUB_TOKEN`.

Las referencias de acciones están fijadas a commits concretos para evitar que una etiqueta mutable cambie el código ejecutado. Dependencias actuales: `actions/checkout`, `astral-sh/setup-uv` y las acciones oficiales de Docker.

## 5. Publicar los commits

Completa localmente los commits del MVP sin hacer push. Después configura el Environment, crea el commit final exclusivo de CI/CD y confirma que sus cinco secretos existen antes del primer push:

```bash
git status
git log --oneline --decorate -5
git push origin main
```

El primer push ejecutará calidad, publicará la imagen y desplegará en `/home/ubuntu/proyects/notify`. Revisa `Actions → CI and CD` y confirma que los tres jobs estén verdes.

## 6. Configurar Nginx Proxy Manager tras el primer deploy

Abre un túnel desde tu PC:

```bash
ssh -L 8181:127.0.0.1:81 notify-vps
```

En `http://127.0.0.1:8181`, crea un Proxy Host:

| Campo | Valor |
|---|---|
| Domain Names | `notify.triplerush.tech` |
| Scheme | `http` |
| Forward Hostname / IP | `notify` |
| Forward Port | `8000` |
| Block Common Exploits | Activado |
| Websockets Support | No requerido |

En SSL solicita un certificado Let's Encrypt para `notify.triplerush.tech`, acepta los términos y activa Force SSL y HTTP/2. No agregues un port mapping público al Compose de producción.

## Verificación y operación

```bash
curl --fail --silent --show-error https://notify.triplerush.tech/health/ready

ssh notify-vps \
  'cd /home/ubuntu/proyects/notify && docker compose --project-name notify ps'

ssh notify-vps \
  'cd /home/ubuntu/proyects/notify && docker compose --project-name notify logs --tail=100 notify'
```

Para enviar una notificación usa el mismo contrato de `agent-integration.md`, cambiando `NOTIFY_BASE_URL` por `https://notify.triplerush.tech` y usando `NOTIFY_API_KEY` como secreto del consumidor.

## Rotación

- Para rotar la API key, cambia `NOTIFY_API_KEY` en el Environment y ejecuta manualmente `CI and CD` sobre `main`; después actualiza los consumidores.
- Para rotar Telegram, cambia `TELEGRAM_BOT_TOKEN` y vuelve a ejecutar el workflow.
- Para rotar SSH, instala primero una clave pública nueva en la VPS, actualiza `VPS_SSH_PRIVATE_KEY` en cada repositorio que use la identidad compartida, prueba sus despliegues y luego elimina la clave pública anterior.
- Nunca pegues valores secretos en logs, issues, commits o variables no secretas.
