from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


HASH_KEYS = ("hash", "event_hash", "message_hash", "record_hash", "id_hash", "cid")
PREV_KEYS = ("prev", "prev_hash", "previous", "previous_hash", "parent_hash", "previousHash")


@dataclass(frozen=True)
class ChainGap:
    index: int
    expected: str
    actual: str
    previous_index: int


@dataclass(frozen=True)
class VerificationReport:
    ok: bool
    scanned: int
    checked: int
    gaps: list[ChainGap] = field(default_factory=list)
    duplicates: list[str] = field(default_factory=list)
    missing_hash_indexes: list[int] = field(default_factory=list)
    missing_prev_indexes: list[int] = field(default_factory=list)
    first_hash: str | None = None
    last_hash: str | None = None


def verify_chain(items: list[dict[str, Any]]) -> VerificationReport:
    gaps: list[ChainGap] = []
    duplicates: list[str] = []
    missing_hash_indexes: list[int] = []
    missing_prev_indexes: list[int] = []
    seen_hashes: set[str] = set()
    previous_hash: str | None = None
    previous_index: int | None = None
    first_hash: str | None = None
    last_hash: str | None = None
    checked = 0

    for index, item in enumerate(items):
        current_hash = find_hash(item)
        current_prev = find_prev(item)

        if current_hash is None:
            missing_hash_indexes.append(index)
        else:
            if first_hash is None:
                first_hash = current_hash
            last_hash = current_hash
            if current_hash in seen_hashes:
                duplicates.append(current_hash)
            seen_hashes.add(current_hash)

        if current_prev is None:
            missing_prev_indexes.append(index)
        elif previous_hash is not None:
            checked += 1
            if current_prev != previous_hash:
                gaps.append(
                    ChainGap(
                        index=index,
                        expected=previous_hash,
                        actual=current_prev,
                        previous_index=previous_index if previous_index is not None else index - 1,
                    )
                )

        if current_hash is not None:
            previous_hash = current_hash
            previous_index = index

    return VerificationReport(
        ok=not gaps and not duplicates,
        scanned=len(items),
        checked=checked,
        gaps=gaps,
        duplicates=duplicates,
        missing_hash_indexes=missing_hash_indexes,
        missing_prev_indexes=missing_prev_indexes,
        first_hash=first_hash,
        last_hash=last_hash,
    )


def find_hash(item: dict[str, Any]) -> str | None:
    return _find_string(item, HASH_KEYS)


def find_prev(item: dict[str, Any]) -> str | None:
    value = _find_string(item, PREV_KEYS)
    if value in ("", "null", "none", "genesis"):
        return None
    return value


def _find_string(item: dict[str, Any], keys: tuple[str, ...]) -> str | None:
    for key in keys:
        if key in item:
            value = item[key]
            if value is None:
                return None
            text = str(value).strip()
            return text or None
    nested = item.get("chain")
    if isinstance(nested, dict):
        for key in keys:
            if key in nested:
                value = nested[key]
                if value is None:
                    return None
                text = str(value).strip()
                return text or None
    return None
