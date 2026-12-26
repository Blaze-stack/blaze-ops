from typing import Any, Optional

from fastapi import Depends, FastAPI, Header, HTTPException, Request, status

from chainlog_webhook_relay.chainlog_client import ChainlogClient, ChainlogClientError
from chainlog_webhook_relay.config import Settings, get_settings
from chainlog_webhook_relay.normalizers import normalize_generic_event, normalize_github_event
from chainlog_webhook_relay.security import require_relay_secret, verify_github_signature


def create_app() -> FastAPI:
    service = FastAPI(title="Chainlog Webhook Relay", version="0.1.0")

    @service.get("/health")
    async def health(settings: Settings = Depends(get_settings)) -> dict[str, Any]:
        return {
            "status": "ok",
            "chainlog_configured": bool(settings.chainlog_url),
        }

    @service.post("/webhooks/generic", status_code=status.HTTP_202_ACCEPTED)
    async def generic_webhook(
        payload: dict[str, Any],
        x_relay_secret: Optional[str] = Header(default=None, alias="X-Relay-Secret"),
        settings: Settings = Depends(get_settings),
        chainlog: ChainlogClient = Depends(get_chainlog_client),
    ) -> dict[str, Any]:
        require_relay_secret(settings.relay_secret, x_relay_secret)
        event = normalize_generic_event(payload)
        result = await append_to_chainlog(chainlog, event)
        return {"status": "accepted", "chainlog": result}

    @service.post("/webhooks/github", status_code=status.HTTP_202_ACCEPTED)
    async def github_webhook(
        request: Request,
        x_github_event: Optional[str] = Header(default=None, alias="X-GitHub-Event"),
        x_github_delivery: Optional[str] = Header(default=None, alias="X-GitHub-Delivery"),
        x_hub_signature_256: Optional[str] = Header(default=None, alias="X-Hub-Signature-256"),
        settings: Settings = Depends(get_settings),
        chainlog: ChainlogClient = Depends(get_chainlog_client),
    ) -> dict[str, Any]:
        body = await request.body()
        verify_github_signature(settings.github_webhook_secret, body, x_hub_signature_256)

        try:
            payload = await request.json()
        except ValueError as exc:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid JSON payload.") from exc
        if not isinstance(payload, dict):
            raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="JSON payload must be an object.")

        event = normalize_github_event(payload, x_github_event, x_github_delivery)
        result = await append_to_chainlog(chainlog, event)
        return {"status": "accepted", "chainlog": result}

    return service


def get_chainlog_client(settings: Settings = Depends(get_settings)) -> ChainlogClient:
    return ChainlogClient(
        base_url=str(settings.chainlog_url),
        timeout_seconds=settings.chainlog_timeout_seconds,
        retries=settings.chainlog_retries,
    )


async def append_to_chainlog(chainlog: ChainlogClient, event: dict[str, Any]) -> dict[str, Any]:
    try:
        return await chainlog.append_event(event)
    except ChainlogClientError as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Chainlog is unavailable or rejected the event.",
        ) from exc


app = create_app()
