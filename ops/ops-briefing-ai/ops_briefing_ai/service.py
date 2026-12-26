from fastapi import FastAPI
from fastapi.responses import JSONResponse, PlainTextResponse

from ops_briefing_ai.config import get_settings
from ops_briefing_ai.llm import maybe_generate_llm_summary
from ops_briefing_ai.models import BriefingRequest
from ops_briefing_ai.outputs import maybe_post_chainlog, maybe_send_discord
from ops_briefing_ai.rendering import render_markdown
from ops_briefing_ai.sources import collect_events
from ops_briefing_ai.summarizer import build_briefing

app = FastAPI(title="Ops Briefing AI", version="0.1.0")


@app.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok"}


@app.post("/briefings")
async def create_briefing(request: BriefingRequest):
    settings = get_settings()
    events = await collect_events(
        chainlog_events_url=request.chainlog_events_url or optional_str(settings.chainlog_events_url),
        public_ops_status_url=request.public_ops_status_url
        or optional_str(settings.public_ops_status_url),
        edgepower_events_url=request.edgepower_events_url or optional_str(settings.edgepower_events_url),
        files=request.files,
        inline_events=request.inline_events,
        timeout=settings.request_timeout_seconds,
    )
    llm_summary = await maybe_generate_llm_summary(events, settings, request.use_llm)
    briefing = build_briefing(events, title=request.title, llm_summary=llm_summary)
    chainlog_posted = await maybe_post_chainlog(briefing, settings, request.post_chainlog)
    discord_sent = await maybe_send_discord(briefing, settings, request.send_discord)

    if request.output_format == "json":
        body = briefing.model_dump(mode="json")
        body["_outputs"] = {"chainlog_posted": chainlog_posted, "discord_sent": discord_sent}
        return JSONResponse(body)
    return PlainTextResponse(render_markdown(briefing), media_type="text/markdown")


def optional_str(value):
    return str(value) if value else None
