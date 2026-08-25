import uvicorn

from notify_relay.bootstrap import create_app
from notify_relay.config.settings import load_settings


def main() -> None:
    settings = load_settings()
    app = create_app(settings=settings)
    uvicorn.run(
        app,
        host=settings.app.host,
        port=settings.app.port,
        log_level=settings.app.log_level.lower(),
        access_log=False,
        log_config=None,
    )


if __name__ == "__main__":
    main()
