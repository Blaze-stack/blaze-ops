from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
import time
from typing import Any

from .clients import ChainlogClient, MeshRelayClient
from .config import AppConfig
from .mapping import (
    chainlog_dedupe_keys,
    map_chainlog_event_to_mesh_summary,
    map_mesh_message_to_chainlog_event,
)
from .outputs import DiscordWebhookOutput, JsonlOutput
from .redaction import Redactor
from .store import DedupeStore


@dataclass
class ServiceStats:
    mesh_messages_seen: int = 0
    mesh_messages_published: int = 0
    mesh_messages_deduped: int = 0
    chainlog_events_seen: int = 0
    chainlog_summaries_posted: int = 0
    errors: list[str] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return not self.errors


class BridgeService:
    def __init__(
        self,
        *,
        config: AppConfig,
        mesh_client: MeshRelayClient,
        chainlog_client: ChainlogClient,
        store: DedupeStore,
        redactor: Redactor,
        jsonl_output: JsonlOutput | None = None,
        discord_output: DiscordWebhookOutput | None = None,
    ) -> None:
        self.config = config
        self.mesh_client = mesh_client
        self.chainlog_client = chainlog_client
        self.store = store
        self.redactor = redactor
        self.jsonl_output = jsonl_output
        self.discord_output = discord_output

    @classmethod
    def from_config(cls, config: AppConfig) -> "BridgeService":
        mesh_client = MeshRelayClient(
            config.mesh.base_url,
            token_env=config.mesh.token_env,
            timeout_seconds=config.mesh.timeout_seconds,
            signature_secret_env=config.mesh.signature_secret_env,
        )
        chainlog_client = ChainlogClient(
            config.chainlog.base_url,
            token_env=config.chainlog.token_env,
            ingest_path=config.chainlog.ingest_path,
            poll_path=config.chainlog.poll_path,
            timeout_seconds=config.chainlog.timeout_seconds,
        )
        jsonl_output = JsonlOutput(config.outputs.jsonl_path) if config.outputs.write_jsonl else None
        discord_output = None
        if config.discord.enabled and config.outputs.publish_discord and config.discord.webhook_url_env:
            discord_output = DiscordWebhookOutput(
                webhook_url_env=config.discord.webhook_url_env,
                timeout_seconds=config.discord.timeout_seconds,
            )
        return cls(
            config=config,
            mesh_client=mesh_client,
            chainlog_client=chainlog_client,
            store=DedupeStore(config.outputs.sqlite_path),
            redactor=Redactor(config.redaction),
            jsonl_output=jsonl_output,
            discord_output=discord_output,
        )

    def run_once(self) -> ServiceStats:
        stats = ServiceStats()
        since = (datetime.now(timezone.utc) - timedelta(minutes=self.config.poll.since_minutes)).isoformat()

        for room in self.config.mesh.rooms:
            if not room.mesh_to_chainlog_enabled:
                continue
            try:
                messages = self.mesh_client.list_room_messages(
                    room.id,
                    since=since,
                    limit=self.config.poll.page_size,
                )
            except Exception as exc:  # noqa: BLE001 - service should continue other rooms.
                stats.errors.append(f"mesh poll failed for room {room.id}: {exc}")
                continue

            for message in messages:
                stats.mesh_messages_seen += 1
                try:
                    integrity = self.mesh_client.verify_message(message)
                    mapped = map_mesh_message_to_chainlog_event(
                        room=room,
                        message=message,
                        integrity=integrity,
                        redactor=self.redactor,
                        source=self.config.chainlog.source,
                    )
                    if self.store.has_seen(mapped.dedupe_keys):
                        stats.mesh_messages_deduped += 1
                        continue
                    self.store.record_event(
                        mapped.event,
                        direction="mesh_to_chainlog",
                        room_id=room.id,
                        dedupe_keys=mapped.dedupe_keys,
                    )
                    self.store.mark_seen(
                        mapped.dedupe_keys,
                        metadata={"direction": "mesh_to_chainlog", "room_id": room.id},
                    )
                    self._publish_mesh_event(room, mapped.event)
                    stats.mesh_messages_published += 1
                except Exception as exc:  # noqa: BLE001 - keep the bridge moving.
                    stats.errors.append(f"message handling failed for room {room.id}: {exc}")

        if self.config.chainlog_to_mesh.enabled:
            self._run_chainlog_to_mesh(stats)

        return stats

    def run_forever(self, *, interval_seconds: float | None = None, max_iterations: int | None = None) -> ServiceStats:
        interval = interval_seconds or self.config.poll.interval_seconds
        configured_max = max_iterations if max_iterations is not None else self.config.poll.max_iterations
        aggregate = ServiceStats()
        iterations = 0
        while True:
            stats = self.run_once()
            aggregate.mesh_messages_seen += stats.mesh_messages_seen
            aggregate.mesh_messages_published += stats.mesh_messages_published
            aggregate.mesh_messages_deduped += stats.mesh_messages_deduped
            aggregate.chainlog_events_seen += stats.chainlog_events_seen
            aggregate.chainlog_summaries_posted += stats.chainlog_summaries_posted
            aggregate.errors.extend(stats.errors)
            iterations += 1
            if configured_max is not None and iterations >= configured_max:
                return aggregate
            time.sleep(interval)

    def _publish_mesh_event(self, room: Any, event: dict[str, Any]) -> None:
        if room.publish_to_jsonl and self.jsonl_output:
            self.jsonl_output.publish(event)
        if room.publish_to_chainlog and self.config.chainlog.enabled and self.config.outputs.publish_chainlog:
            self.chainlog_client.publish_event(event)
        if room.publish_to_discord and self.discord_output:
            self.discord_output.publish(event)

    def _run_chainlog_to_mesh(self, stats: ServiceStats) -> None:
        cursor_name = "chainlog_to_mesh_since"
        since = self.store.get_cursor(cursor_name)
        if not since:
            since = (datetime.now(timezone.utc) - timedelta(minutes=self.config.poll.since_minutes)).isoformat()
        try:
            events = self.chainlog_client.list_events(
                since=since,
                event_types=self.config.chainlog_to_mesh.event_types,
                limit=self.config.poll.page_size,
            )
        except Exception as exc:  # noqa: BLE001
            stats.errors.append(f"chainlog poll failed: {exc}")
            return

        for event in events:
            stats.chainlog_events_seen += 1
            if event.get("source") == self.config.chainlog.source:
                continue
            keys = chainlog_dedupe_keys(event)
            if self.store.has_seen(keys):
                continue
            try:
                summary = map_chainlog_event_to_mesh_summary(
                    event,
                    redactor=self.redactor,
                    prefix=self.config.chainlog_to_mesh.prefix,
                )
                self.mesh_client.post_room_message(
                    self.config.chainlog_to_mesh.room_id or "",
                    summary,
                    metadata={"bridge": "mesh-room-bridge", "source": "chainlog"},
                )
                record = {
                    "id": keys[0],
                    "type": "chainlog.summary_posted",
                    "source": "mesh-room-bridge",
                    "observed_at": datetime.now(timezone.utc).isoformat(),
                    "summary": summary,
                    "public_safe": True,
                    "chainlog_event": self.redactor.redact_value(dict(event)),
                }
                self.store.record_event(
                    record,
                    direction="chainlog_to_mesh",
                    room_id=self.config.chainlog_to_mesh.room_id,
                    dedupe_keys=keys,
                )
                self.store.mark_seen(keys, metadata={"direction": "chainlog_to_mesh"})
                stats.chainlog_summaries_posted += 1
            except Exception as exc:  # noqa: BLE001
                stats.errors.append(f"chainlog summary post failed: {exc}")

        self.store.set_cursor(cursor_name, datetime.now(timezone.utc).isoformat())

