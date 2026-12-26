from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable

from .config import BotConfig


@dataclass(frozen=True)
class Principal:
    user_id: int
    guild_id: int | None = None
    role_ids: frozenset[int] = frozenset()


def is_allowed(config: BotConfig, principal: Principal) -> bool:
    if not config.has_allowlist:
        return True
    if principal.user_id in config.allowed_user_ids:
        return True
    if principal.guild_id is not None and principal.guild_id in config.allowed_guild_ids:
        return True
    return bool(config.allowed_role_ids.intersection(principal.role_ids))


def role_ids_from_member_roles(roles: Iterable[object]) -> frozenset[int]:
    ids: set[int] = set()
    for role in roles:
        role_id = getattr(role, "id", None)
        if isinstance(role_id, int):
            ids.add(role_id)
    return frozenset(ids)
