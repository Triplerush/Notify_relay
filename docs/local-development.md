# Desarrollo y prueba local

## 1. Preparar el entorno

```bash
cp .env.example .env
openssl rand -hex 32
```

Copia la salida en `SECURITY__API_KEY`. Completa manualmente `TELEGRAM__BOT_TOKEN` y `TELEGRAM__CHAT_ID` con los valores que ya verificaste. No uses `export` de la VPS: la aplicación lee el `.env` local.

Las variables se agrupan por sección:

| Sección | Variables principales |
|---|---|
| `APP__` | entorno, nivel de log, host y puerto |
| `SECURITY__` | API key del relay |
| `TELEGRAM__` | token, chat, base URL y timeout |
| `NOTIFICATIONS__` | máximo visible y preview de enlaces |
| `RATE_LIMIT__` | capacidad, refill y límites de memoria |

## 2. Ejecutar con Python

```bash
uv sync
uv run python -m notify_relay
```

En otra terminal:

```bash
curl --silent --show-error http://127.0.0.1:8000/health/ready
curl --silent --show-error http://127.0.0.1:8000/openapi.json | jq '.info'
```

Después usa el ejemplo de `agent-integration.md`. Cada arranque dispone inicialmente de tres tokens; se repone uno cada dos segundos con la configuración predeterminada.

## 3. Ejecutar calidad y pruebas

Las pruebas usan un sender fake o un transporte HTTP simulado. Nunca contactan al bot real y no leen tu `.env`.

```bash
uv run ruff check .
uv run ruff format --check .
uv run mypy src tests
uv run pytest
```

## 4. Ejecutar con Docker

Con el mismo `.env`:

```bash
docker compose config
docker compose up --build
```

Prueba salud y una notificación desde otra terminal. Para terminar:

```bash
docker compose down
```

Compose publica el servicio sólo en loopback, ejecuta el contenedor sin privilegios, usa filesystem de solo lectura y rota logs a 10 MB por tres archivos.

## Diagnóstico seguro

```bash
docker compose logs --tail=100 notify
```

Los eventos no incluyen token, API key, título, cuerpo ni link. Usa `request_id` para relacionar una respuesta con los eventos del proceso. Un `502` suele indicar rechazo de Telegram; `503` indisponibilidad o límite; `504` timeout.

No pegues el contenido de `.env` en chats o incidencias. Para validar sólo el formato del token sin mostrarlo, puede usarse una comprobación local que imprima únicamente válido/no válido.
