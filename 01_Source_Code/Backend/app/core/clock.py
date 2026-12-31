"""Injected Virtual Clock Service (Ext 05 & Ext 07).

In production, offset_seconds == 0 so now() returns real UTC time.
In Demo / Judge Lab / Pytest mode, advance(hours=...) or set_time(...) shifts
all SLA, Escalation FSM, and Silent Citizen timers deterministically and reversibly.
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any


class VirtualClock:
    def __init__(self) -> None:
        self._offset: timedelta = timedelta(0)
        self._frozen_at: datetime | None = None

    def real_now(self) -> datetime:
        return datetime.now(timezone.utc).replace(tzinfo=None)

    def now(self) -> datetime:
        if self._frozen_at is not None:
            return self._frozen_at + self._offset
        return self.real_now() + self._offset

    def advance(self, *, hours: float = 0.0, minutes: float = 0.0, days: float = 0.0) -> datetime:
        self._offset += timedelta(days=days, hours=hours, minutes=minutes)
        return self.now()

    def set_time(self, target_utc: datetime, freeze: bool = False) -> datetime:
        naive = target_utc.astimezone(timezone.utc).replace(tzinfo=None) if target_utc.tzinfo else target_utc
        if freeze:
            self._frozen_at = naive
            self._offset = timedelta(0)
        else:
            self._frozen_at = None
            self._offset = naive - self.real_now()
        return self.now()

    def reset(self) -> datetime:
        self._offset = timedelta(0)
        self._frozen_at = None
        return self.now()

    def snapshot(self) -> dict[str, Any]:
        real = self.real_now()
        cur = self.now()
        offset_sec = int((cur - real).total_seconds())
        return {
            "simulated_now_utc": cur.isoformat() + "Z",
            "real_now_utc": real.isoformat() + "Z",
            "offset_seconds": offset_sec,
            "offset_hours": round(offset_sec / 3600.0, 2),
            "is_simulated": (self._offset != timedelta(0)) or (self._frozen_at is not None),
            "frozen": self._frozen_at is not None,
        }


clock = VirtualClock()
