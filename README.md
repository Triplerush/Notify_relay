# Notify Relay

Servicio HTTP pequeño y autocontenido que recibe notificaciones autenticadas y las entrega de forma síncrona a Telegram.

## Características del MVP

- FastAPI y Python 3.12.
- `POST /v1/notifications` protegido por `X-API-Key`.
- Presentación HTML controlada y datos dinámicos escapados.
- Rate limiting token bucket en memoria: capacidad 3, reposición 30/min.
- Logs JSON seguros y correlación mediante `X-Request-ID`.
- Sin base de datos, cola ni reintentos internos.
- OpenAPI en `/docs`, `/redoc` y `/openapi.json`.
- Suite unitaria/de integración y ejecución reproducible con Docker.

## Inicio rápido con Python

Requisitos: Python 3.12 y [uv](https://docs.astral.sh/uv/).

```bash
cp .env.example .env
# Edita .env con una API key propia, TELEGRAM__BOT_TOKEN y TELEGRAM__CHAT_ID.
uv sync
uv run python -m notify_relay
```

La API queda en `http://127.0.0.1:8000`. Consulta [docs/local-development.md](docs/local-development.md) para probarla sin consumir el límite accidentalmente y [docs/agent-integration.md](docs/agent-integration.md) para integrar un agente o proceso.

## Inicio rápido con Docker

```bash
cp .env.example .env
# Edita los secretos de .env.
docker compose up --build
```

El puerto se publica sólo en `127.0.0.1:8000` para la prueba local. La exposición pública se realizará posteriormente mediante la red `reverse-proxy` y Nginx Proxy Manager.

## Calidad

```bash
uv run ruff check .
uv run ruff format --check .
uv run mypy src tests
uv run pytest
```

No se ha agregado GitHub Actions en esta iteración.

## Documentación

- [Contrato de API](docs/api.md)
- [Integración de agentes y procesos](docs/agent-integration.md)
- [Arquitectura del código](docs/architecture.md)
- [Desarrollo y prueba local](docs/local-development.md)

Las decisiones de producto, constitución, requisitos y backlog SDD viven fuera del repositorio de código, en `../docs/sdd/` dentro del workspace del proyecto.
