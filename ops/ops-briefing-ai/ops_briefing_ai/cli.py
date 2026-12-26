import asyncio
from pathlib import Path
from typing import Annotated, Optional

import typer

from ops_briefing_ai.config import get_settings
from ops_briefing_ai.llm import maybe_generate_llm_summary
from ops_briefing_ai.models import BriefingRequest
from ops_briefing_ai.outputs import maybe_post_chainlog, maybe_send_discord
from ops_briefing_ai.rendering import render_json, render_markdown
from ops_briefing_ai.sources import collect_events
from ops_briefing_ai.summarizer import build_briefing

app = typer.Typer(help="Generate concise ops briefings from ops event feeds and files.")


@app.callback()
def main() -> None:
    """Generate concise ops briefings."""


@app.command()
def brief(
    file: Annotated[list[Path], typer.Option("--file", "-f", help="Local JSON or JSONL file.")] = [],
    chainlog_url: Annotated[Optional[str], typer.Option(help="Chainlog /events URL.")] = None,
    public_status_url: Annotated[Optional[str], typer.Option(help="Public Ops Status /api/status URL.")] = None,
    edgepower_url: Annotated[Optional[str], typer.Option(help="EdgePower /events URL.")] = None,
    title: Annotated[str, typer.Option(help="Briefing title.")] = "Ops Briefing",
    output: Annotated[
        str, typer.Option("--output", "-o", help="Write briefing to this file instead of stdout.")
    ] = "",
    output_format: Annotated[str, typer.Option(help="markdown or json.")] = "markdown",
    use_llm: Annotated[bool, typer.Option(help="Use configured LLM HTTP endpoint.")] = False,
    post_chainlog: Annotated[bool, typer.Option(help="Post briefing as an ops.briefing event.")] = False,
    send_discord: Annotated[bool, typer.Option(help="Send briefing to configured Discord webhook.")] = False,
) -> None:
    request = BriefingRequest(
        chainlog_events_url=chainlog_url,
        public_ops_status_url=public_status_url,
        edgepower_events_url=edgepower_url,
        files=[str(path) for path in file],
        title=title,
        output_format=output_format,  # type: ignore[arg-type]
        use_llm=use_llm,
        post_chainlog=post_chainlog,
        send_discord=send_discord,
    )
    rendered = asyncio.run(run_brief(request))
    if output:
        Path(output).write_text(rendered, encoding="utf-8")
        typer.echo(f"Wrote {output}")
    else:
        typer.echo(rendered, nl=False)


async def run_brief(request: BriefingRequest) -> str:
    settings = get_settings()
    events = await collect_events(
        chainlog_events_url=request.chainlog_events_url or str(settings.chainlog_events_url or ""),
        public_ops_status_url=request.public_ops_status_url or str(settings.public_ops_status_url or ""),
        edgepower_events_url=request.edgepower_events_url or str(settings.edgepower_events_url or ""),
        files=request.files,
        inline_events=request.inline_events,
        timeout=settings.request_timeout_seconds,
    )
    llm_summary = await maybe_generate_llm_summary(events, settings, request.use_llm)
    briefing = build_briefing(events, title=request.title, llm_summary=llm_summary)
    await maybe_post_chainlog(briefing, settings, request.post_chainlog)
    await maybe_send_discord(briefing, settings, request.send_discord)
    if request.output_format == "json":
        return render_json(briefing)
    return render_markdown(briefing)


if __name__ == "__main__":
    app()
