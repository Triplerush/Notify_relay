from fastapi import APIRouter

from notify_relay import __version__
from notify_relay.api.schemas import HealthResponse, ServiceInfoResponse

router = APIRouter(tags=["Service"])


@router.get("/", response_model=ServiceInfoResponse, include_in_schema=False)
async def service_info() -> ServiceInfoResponse:
    return ServiceInfoResponse(
        name="Notify Relay",
        version=__version__,
        docs="/docs",
        openapi="/openapi.json",
    )


@router.get(
    "/health/live",
    response_model=HealthResponse,
    summary="Liveness probe",
    description="Confirms that the HTTP process is alive. It does not call Telegram.",
)
async def liveness() -> HealthResponse:
    return HealthResponse()


@router.get(
    "/health/ready",
    response_model=HealthResponse,
    summary="Readiness probe",
    description="Confirms that startup configuration and dependency assembly succeeded.",
)
async def readiness() -> HealthResponse:
    return HealthResponse()
