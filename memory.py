from __future__ import annotations

from dataclasses import dataclass
from hashlib import sha256
from typing import Iterable

from slotgame.domain.events import EventEnvelope


def _canonical_event_bytes(event: EventEnvelope) -> bytes:
    payload = {
        "event_id": event.event_id,
        "event_type": event.event_type,
        "occurred_at": event.occurred_at.isoformat(),
        "session_id": event.session_id,
        "operator_id": event.operator_id,
        "jurisdiction": event.jurisdiction,
        "version": event.version,
        "payload": event.payload,
        "hash_prev": event.hash_prev,
    }
    return repr(payload).encode("utf-8")


@dataclass
class InMemoryLedger:
    _events: list[EventEnvelope]
    _hash_root: str

    def __init__(self) -> None:
        self._events = []
        self._hash_root = "GENESIS"

    @property
    def hash_root(self) -> str:
        return self._hash_root

    @property
    def events(self) -> tuple[EventEnvelope, ...]:
        return tuple(self._events)

    def append(self, event: EventEnvelope) -> EventEnvelope:
        previous_hash = self._events[-1].hash_self if self._events else "GENESIS"
        if self._events and event.hash_prev and event.hash_prev != previous_hash:
            raise ValueError("hash chain mismatch")
        if not self._events and event.hash_prev not in ("", "GENESIS"):
            raise ValueError("genesis event must start from GENESIS or blank")

        stored = EventEnvelope(
            event_id=event.event_id,
            event_type=event.event_type,
            occurred_at=event.occurred_at,
            session_id=event.session_id,
            operator_id=event.operator_id,
            jurisdiction=event.jurisdiction,
            version=event.version,
            payload=event.payload,
            hash_prev=previous_hash,
            signature=event.signature,
        )
        event_hash = sha256(previous_hash.encode("utf-8") + b"|" + _canonical_event_bytes(stored)).hexdigest()
        stored = EventEnvelope(
            event_id=stored.event_id,
            event_type=stored.event_type,
            occurred_at=stored.occurred_at,
            session_id=stored.session_id,
            operator_id=stored.operator_id,
            jurisdiction=stored.jurisdiction,
            version=stored.version,
            payload=stored.payload,
            hash_prev=stored.hash_prev,
            hash_self=event_hash,
            signature=stored.signature,
        )
        self._events.append(stored)
        self._hash_root = event_hash
        return stored

    def replay(self, session_id: str) -> Iterable[EventEnvelope]:
        return tuple(event for event in self._events if event.session_id == session_id)

    def verify_chain(self) -> bool:
        previous_hash = "GENESIS"
        for event in self._events:
            if event.hash_prev != previous_hash:
                return False
            expected = sha256(previous_hash.encode("utf-8") + b"|" + _canonical_event_bytes(event)).hexdigest()
            if event.hash_self != expected:
                return False
            previous_hash = event.hash_self
        return True
