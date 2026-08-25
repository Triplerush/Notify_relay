# Integración para agentes y procesos

Esta guía puede entregarse directamente a cualquier agente, script o job. No necesita conocer Telegram ni su formato HTML.

## Instrucción reutilizable

> Para notificar, realiza `POST {NOTIFY_BASE_URL}/v1/notifications` con JSON y los headers `Content-Type: application/json` y `X-API-Key: {NOTIFY_API_KEY}`. Envía siempre `title` y `body`; puedes añadir `source`, `severity` y `link`. Considera éxito únicamente un HTTP 200 con `status=delivered`. En 429 respeta `Retry-After`; en 503/504 usa backoff limitado; no reintentes automáticamente 401 o 422. Nunca escribas la API key en logs ni en el repositorio.

## curl

```bash
export NOTIFY_BASE_URL="http://127.0.0.1:8000"
export NOTIFY_API_KEY="tu-clave-local"

curl --fail-with-body --silent --show-error \
  --request POST "${NOTIFY_BASE_URL}/v1/notifications" \
  --header "Content-Type: application/json" \
  --header "X-API-Key: ${NOTIFY_API_KEY}" \
  --header "X-Request-ID: manual-test-001" \
  --data '{
    "title": "Tarea completada",
    "body": "Las pruebas terminaron correctamente.",
    "source": "codex",
    "severity": "success"
  }'
```

## Python con HTTPX

```python
import os

import httpx

payload = {
    "title": "Proceso bloqueado",
    "body": "Se requiere una decisión para continuar.",
    "source": "agent",
    "severity": "warning",
}

response = httpx.post(
    f"{os.environ['NOTIFY_BASE_URL']}/v1/notifications",
    headers={"X-API-Key": os.environ["NOTIFY_API_KEY"]},
    json=payload,
    timeout=15,
)
response.raise_for_status()
result = response.json()
assert result["status"] == "delivered"
```

## GitHub Actions más adelante

Cuando se cree el arnés de Actions, `NOTIFY_BASE_URL` y `NOTIFY_API_KEY` deberán almacenarse como GitHub Secrets. En esta iteración no existe ningún workflow; el contrato HTTP será el mismo.

## Política de reintentos del cliente

- `429`: esperar al menos el valor entero de `Retry-After`.
- `503`: usar backoff exponencial con jitter y un número pequeño de intentos.
- `504`: existe ambigüedad; un reintento puede duplicar el mensaje porque el MVP no implementa idempotencia.
- `401`, `422`: detenerse y corregir credencial o payload.
- `502`: normalmente requiere revisar configuración; no hacer un bucle ilimitado.

El cliente debe conservar el `request_id` de la respuesta al reportar un problema, pero no necesita conocer el `provider_message_id` para operar.
