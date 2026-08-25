# Contrato de API

La referencia interactiva se publica en `/docs`, la alternativa en `/redoc` y el contrato OpenAPI en `/openapi.json`. Este documento fija la semántica que un consumidor no debe inferir sólo del schema.

## Autenticación

`POST /v1/notifications` requiere el header:

```http
X-API-Key: <clave configurada por el propietario>
```

Una clave ausente o incorrecta devuelve el mismo `401` genérico. Los endpoints `/`, `/health/live`, `/health/ready` y la documentación no requieren clave.

## Enviar una notificación

```http
POST /v1/notifications
Content-Type: application/json
X-API-Key: ...
```

```json
{
  "title": "Deploy terminado",
  "body": "La versión 1.4.0 quedó disponible.",
  "source": "github-actions",
  "severity": "success",
  "link": "https://example.com/runs/123"
}
```

| Campo | Tipo | Obligatorio | Límite | Semántica |
|---|---|---:|---:|---|
| `title` | string | Sí | 1–200 | Asunto breve, una línea. |
| `body` | string | Sí | 1–3500 | Texto normal; admite saltos de línea. |
| `source` | string | No | 1–100 | Agente, job o sistema emisor. |
| `severity` | string | No | 1–32 | Contexto libre, por ejemplo `success`, `warning` o `error`. |
| `link` | URL HTTP(S) | No | límite del schema URL | Recurso relacionado. |

Los campos desconocidos y caracteres de control no soportados se rechazan. El cliente envía texto, no HTML. Notify escapa todos los valores y controla el formato final de Telegram.

## Respuesta exitosa

```http
HTTP/1.1 200 OK
X-Request-ID: e1933350-8708-4fac-b86e-c2bd835901ec
X-RateLimit-Limit: 3
X-RateLimit-Remaining: 2
```

```json
{
  "status": "delivered",
  "request_id": "e1933350-8708-4fac-b86e-c2bd835901ec",
  "provider": "telegram",
  "provider_message_id": "42"
}
```

`delivered` significa que Telegram respondió `ok=true`; no significa que el destinatario leyó el mensaje.

## Errores

Todos los errores controlados usan esta forma:

```json
{
  "error": {
    "code": "invalid_request",
    "message": "The request payload is invalid.",
    "request_id": "e1933350-8708-4fac-b86e-c2bd835901ec",
    "details": [
      {"field": "title", "code": "missing"}
    ]
  }
}
```

| HTTP | `error.code` | Acción del consumidor |
|---:|---|---|
| 401 | `unauthorized` | Corregir o rotar la API key; no reintentar igual. |
| 422 | `invalid_request` | Corregir el payload. |
| 422 | `message_too_long` | Reducir el contenido. |
| 429 | `rate_limit_exceeded` | Esperar `Retry-After`. |
| 502 | `provider_rejected` | Revisar la configuración o el payload; el detalle de Telegram no se expone. |
| 503 | `provider_rate_limited` | Esperar `Retry-After`. |
| 503 | `provider_unavailable` | Reintentar con backoff y límite. |
| 504 | `provider_timeout` | Reintentar con cautela: Telegram podría haber recibido la primera llamada. |
| 500 | `internal_error` | Reintentar con backoff limitado y conservar `request_id`. |

El rate limit local tiene capacidad 3 y repone 30 solicitudes por minuto. Vive en memoria de una sola instancia y se reinicia con el proceso.

## Correlación

El cliente puede enviar un `X-Request-ID` de 1 a 64 caracteres usando letras, números, `.`, `_` o `-`. Si no es válido, Notify genera un UUID. Todas las respuestas devuelven el identificador efectivo.

## Salud

- `GET /health/live`: proceso HTTP vivo.
- `GET /health/ready`: configuración validada y aplicación ensamblada.

Ninguno llama a Telegram. Por tanto, readiness no garantiza que Telegram esté disponible en ese instante.
