from __future__ import annotations

import asyncio
import logging

import discord
from discord import app_commands

from .allowlist import Principal, is_allowed, role_ids_from_member_roles
from .config import BotConfig, load_config
from .formatting import compact_json, discord_block, format_service_result
from .services import OpsServiceClient
from .validation import (
    validate_edgepower_job,
    validate_mesh_message,
    validate_room,
)

LOGGER = logging.getLogger(__name__)


def principal_from_interaction(interaction: discord.Interaction) -> Principal:
    user_id = interaction.user.id
    guild_id = interaction.guild_id
    roles = getattr(interaction.user, "roles", [])
    return Principal(
        user_id=user_id,
        guild_id=guild_id,
        role_ids=role_ids_from_member_roles(roles),
    )


async def require_allowed(interaction: discord.Interaction, config: BotConfig) -> bool:
    if is_allowed(config, principal_from_interaction(interaction)):
        return True
    await interaction.response.send_message(
        "You are not allowlisted to use ops controls.", ephemeral=True
    )
    return False


class OpsBot(discord.Client):
    def __init__(self, config: BotConfig, services: OpsServiceClient) -> None:
        intents = discord.Intents.default()
        super().__init__(intents=intents)
        self.config = config
        self.services = services
        self.tree = app_commands.CommandTree(self)
        self._register_commands()

    async def setup_hook(self) -> None:
        if self.config.allowed_guild_ids:
            for guild_id in self.config.allowed_guild_ids:
                guild = discord.Object(id=guild_id)
                self.tree.copy_global_to(guild=guild)
                await self.tree.sync(guild=guild)
                LOGGER.info("synced guild slash commands for guild_id=%s", guild_id)
        else:
            await self.tree.sync()
            LOGGER.info("synced global slash commands")

    async def close(self) -> None:
        await self.services.aclose()
        await super().close()

    def _register_commands(self) -> None:
        ops_group = app_commands.Group(name="ops", description="Public ops controls")
        config = self.config
        services = self.services

        @ops_group.command(name="health", description="Check configured service health")
        async def health(interaction: discord.Interaction) -> None:
            if not await require_allowed(interaction, config):
                return
            await interaction.response.defer(ephemeral=True)
            results = await services.check_health()
            body = "\n".join(format_service_result(result) for result in results)
            await interaction.followup.send(discord_block("Ops Health", body), ephemeral=True)

        @ops_group.command(
            name="chainlog_recent", description="Show recent Chainlog events"
        )
        async def chainlog_recent(interaction: discord.Interaction) -> None:
            if not await require_allowed(interaction, config):
                return
            await interaction.response.defer(ephemeral=True)
            result = await services.chainlog_recent()
            if not result.ok:
                await interaction.followup.send(
                    discord_block("Chainlog Recent", format_service_result(result)),
                    ephemeral=True,
                )
                return
            await interaction.followup.send(
                discord_block("Chainlog Recent", f"```json\n{compact_json(result.data)}\n```"),
                ephemeral=True,
            )

        @ops_group.command(name="edgepower_job", description="Create a safe EdgePower job")
        @app_commands.describe(
            kind="Allowed job kind: echo, sha256, sleep, or checksum",
            payload_json="JSON object payload for the coordinator",
        )
        async def edgepower_job(
            interaction: discord.Interaction, kind: str, payload_json: str
        ) -> None:
            if not await require_allowed(interaction, config):
                return
            try:
                payload = validate_edgepower_job(kind, payload_json)
            except ValueError as exc:
                await interaction.response.send_message(str(exc), ephemeral=True)
                return

            await interaction.response.defer(ephemeral=True)
            normalized_kind = kind.strip().lower()
            result = await services.create_edgepower_job(normalized_kind, payload)
            if not result.ok:
                await interaction.followup.send(
                    discord_block("EdgePower Job", format_service_result(result)),
                    ephemeral=True,
                )
                return
            await interaction.followup.send(
                discord_block("EdgePower Job", f"```json\n{compact_json(result.data)}\n```"),
                ephemeral=True,
            )

        @ops_group.command(name="status", description="Read Public Ops Status")
        async def status(interaction: discord.Interaction) -> None:
            if not await require_allowed(interaction, config):
                return
            await interaction.response.defer(ephemeral=True)
            result = await services.public_status()
            if not result.ok:
                await interaction.followup.send(
                    discord_block("Public Ops Status", format_service_result(result)),
                    ephemeral=True,
                )
                return
            await interaction.followup.send(
                discord_block("Public Ops Status", f"```json\n{compact_json(result.data)}\n```"),
                ephemeral=True,
            )

        @ops_group.command(name="mesh_post", description="Post to a Mesh Relay room")
        async def mesh_post(
            interaction: discord.Interaction, room: str, message: str
        ) -> None:
            if not await require_allowed(interaction, config):
                return
            try:
                safe_room = validate_room(room)
                safe_message = validate_mesh_message(message)
            except ValueError as exc:
                await interaction.response.send_message(str(exc), ephemeral=True)
                return

            await interaction.response.defer(ephemeral=True)
            result = await services.mesh_post(safe_room, safe_message)
            if not result.ok:
                await interaction.followup.send(
                    discord_block("Mesh Post", format_service_result(result)),
                    ephemeral=True,
                )
                return
            await interaction.followup.send(
                discord_block("Mesh Post", f"posted to `{safe_room}`"),
                ephemeral=True,
            )

        self.tree.add_command(ops_group)


async def run_bot() -> None:
    logging.basicConfig(level=logging.INFO)
    config = load_config()
    services = OpsServiceClient(
        chainlog_url=config.chainlog_url,
        edgepower_url=config.edgepower_coordinator_url,
        public_status_url=config.public_ops_status_url,
        mesh_relay_url=config.mesh_relay_url,
        timeout=config.http_timeout_seconds,
    )
    bot = OpsBot(config=config, services=services)
    await bot.start(config.discord_bot_token)


def main() -> None:
    asyncio.run(run_bot())
