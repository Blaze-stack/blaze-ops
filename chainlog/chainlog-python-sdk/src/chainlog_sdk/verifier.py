from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Mapping


HASH_KEYS = ("hash", "head_hash", "event_hash")
PREV_HASH_KEYS = ("prev_hash", "previous_hash", "parent_hash")


def first_present(event: Mapping[str, Any], keys: tuple[str, ...]) -> str:
    for key in keys:
        value = event.get(key)
        if isinstance(value, str) and value:
            return value
    return ""


def event_hash(event: Mapping[str, Any]) -> str:
    return first_present(event, HASH_KEYS)


def previous_hash(event: Mapping[str, Any]) -> str:
    return first_present(event, PREV_HASH_KEYS)


@dataclass
class ChainVerification:
    ok: bool
    orientation: str
    checked_links: int
    event_count: int
    missing_hashes: int = 0
    mismatches: list[dict[str, Any]] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "ok": self.ok,
            "orientation": self.orientation,
            "checked_links": self.checked_links,
            "event_count": self.event_count,
            "missing_hashes": self.missing_hashes,
            "mismatches": self.mismatches,
        }


def verify_chain_links(
    events: list[Mapping[str, Any]],
    *,
    newest_first: bool | None = None,
) -> ChainVerification:
    if newest_first is True:
        return _verify_orientation(events, orientation="newest-first")
    if newest_first is False:
        return _verify_orientation(events, orientation="chronological")

    candidates = [
        _verify_orientation(events, orientation="newest-first"),
        _verify_orientation(events, orientation="chronological"),
    ]
    candidates.sort(key=lambda item: (not item.ok, len(item.mismatches), item.missing_hashes))
    best = candidates[0]
    if len(events) <= 1:
        best.orientation = "single-event"
    return best


def _verify_orientation(events: list[Mapping[str, Any]], *, orientation: str) -> ChainVerification:
    missing_hashes = sum(1 for event in events if not event_hash(event))
    mismatches: list[dict[str, Any]] = []
    checked_links = 0

    if orientation == "newest-first":
        pairs = ((index, events[index], events[index + 1]) for index in range(max(0, len(events) - 1)))
    else:
        pairs = ((index, events[index + 1], events[index]) for index in range(max(0, len(events) - 1)))

    for index, current, previous in pairs:
        current_prev_hash = previous_hash(current)
        previous_event_hash = event_hash(previous)
        if not current_prev_hash and not previous_event_hash:
            continue
        checked_links += 1
        if current_prev_hash != previous_event_hash:
            mismatches.append(
                {
                    "index": index,
                    "expected_previous_hash": previous_event_hash,
                    "actual_previous_hash": current_prev_hash,
                    "orientation": orientation,
                }
            )

    ok = missing_hashes == 0 and not mismatches
    return ChainVerification(
        ok=ok,
        orientation=orientation,
        checked_links=checked_links,
        event_count=len(events),
        missing_hashes=missing_hashes,
        mismatches=mismatches,
    )

