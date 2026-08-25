# Arquitectura del código

Notify usa capas con un puerto de salida, suficiente para aplicar inversión de dependencias sin convertir un relay pequeño en una arquitectura ceremonial.

```text
FastAPI API ──> SendNotification ──> NotificationSender (puerto)
                                              ^
                                              |
                                  TelegramNotificationSender
```

## Módulos

- `domain`: `Notification`, `DeliveryReceipt`, errores tipados y `NotificationSender`. No importa frameworks.
- `application`: caso de uso `SendNotification`; sólo coordina el puerto.
- `api`: schema, autenticación como dependencia, rutas, middleware y respuestas de error.
- `infrastructure/security`: comparación de API key en tiempo constante y fingerprint no reversible para rate limiting.
- `infrastructure/rate_limit`: token bucket async, acotado y con limpieza por antigüedad.
- `infrastructure/telegram`: renderer HTML y cliente de Telegram mediante HTTPX.
- `infrastructure/observability`: logging JSON con allowlist de campos.
- `config`: objeto raíz Pydantic y secciones inmutables.
- `bootstrap`: composition root y ciclo de vida de recursos.

No hay `repositories` porque no hay persistencia. No hay `controllers` como clases: en FastAPI las funciones de ruta son el adaptador HTTP equivalente. Los modelos HTTP tampoco pasan al núcleo; la ruta los convierte a `Notification`.

## Extensión

Un proveedor nuevo implementa `NotificationSender` y se selecciona durante el bootstrap. Una base de datos futura requeriría primero un caso de uso real y un puerto definido desde `application` o `domain`; no debe importarse un ORM desde el núcleo.

Las decisiones normativas y ADR completas están en `../../docs/sdd/architecture.md` dentro del workspace.
