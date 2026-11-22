from __future__ import annotations
from .i18n import tr, number

from dataclasses import dataclass


def duration(seconds):
    minutes, seconds = divmod(max(0, int(seconds)), 60)
    hours, minutes = divmod(minutes, 60)
    return f"{hours}:{minutes:02d}:{seconds:02d}" if hours else f"{minutes}:{seconds:02d}"


@dataclass(frozen=True)
class PhaseProgress:
    """Measured work within one phase; unknown totals stay indeterminate."""

    stage: str
    label: str
    completed: int = 0
    total: int | None = None
    unit: str = "Bilder"

    @property
    def percent(self):
        if self.total is None:
            return None
        return 100 if self.total == 0 else min(100, int(self.completed * 100 / self.total))

    def details(self, elapsed, phase_elapsed):
        values = [tr('Laufzeit {p0}', p0=(duration(elapsed)))]
        if self.unit == "Byte":
            done = number(self.completed / 1024**2, '.1f')
            total = number(self.total / 1024**2, '.1f') if self.total is not None else None
            values.append(f"{done} / {total} MiB" if total else f"{done} MiB")
        elif self.unit and (self.total is not None or self.completed):
            done = number(self.completed)
            total = number(self.total) if self.total is not None else None
            unit = tr(self.unit)
            values.append(f"{done} / {total} {unit}" if total else f"{done} {unit}")
        if self.total and 0 < self.completed < self.total and phase_elapsed >= 1:
            remaining = phase_elapsed * (self.total - self.completed) / self.completed
            values.append(tr('Phase noch ca. {p0}', p0=(duration(remaining))))
        return " · ".join(values)
