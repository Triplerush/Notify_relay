# Código de Notify

Esta carpeta contendrá exclusivamente el servicio, sus pruebas y los artefactos de desarrollo y despliegue, incluyendo Docker y GitHub Actions.

La implementación todavía no ha comenzado. El contrato y la arquitectura iniciales ya fueron cerrados en `../docs/sdd/`; el siguiente paso es inicializar el Git local y crear la estructura del servicio dentro de esta carpeta.

Los secretos reales, incluido el token de Telegram y el `chat_id`, se configurarán mediante un archivo `.env` local o de despliegue. No deben registrarse en Git ni incluirse en la imagen Docker.
