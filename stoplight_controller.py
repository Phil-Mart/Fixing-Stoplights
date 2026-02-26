"""Adaptive stoplight controller for a two-approach intersection.

This module turns the high-level idea of camera + queue detection into a safer,
more efficient state machine than threshold-only rules.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass
class ApproachState:
    queue: int = 0
    arrivals_per_minute: float = 0.0
    passed: int = 0
    wait_seconds: int = 0


class AdaptiveStoplightController:
    """Two-phase adaptive controller (Street A vs Street 1).

    Safety and efficiency principles:
    - Never jump directly from one green to the other; use yellow + all-red.
    - Enforce min and max green to prevent oscillation and starvation.
    - Use a weighted score instead of hard percentage thresholds.
    """

    def __init__(
        self,
        min_green_s: int = 12,
        max_green_s: int = 55,
        yellow_s: int = 3,
        all_red_s: int = 1,
        starvation_s: int = 90,
        switch_gap: float = 1.15,
    ) -> None:
        self.min_green_s = min_green_s
        self.max_green_s = max_green_s
        self.yellow_s = yellow_s
        self.all_red_s = all_red_s
        self.starvation_s = starvation_s
        self.switch_gap = switch_gap

        self.a = ApproachState()
        self.b = ApproachState()

        self.active_green = "A"  # "A" or "B"
        self.phase = "GREEN"  # "GREEN", "YELLOW", "ALL_RED"
        self.phase_timer = 0

    def update_sensors(
        self,
        street_a_queue: int,
        street_b_queue: int,
        street_a_arrivals_per_minute: float,
        street_b_arrivals_per_minute: float,
    ) -> None:
        self.a.queue = max(street_a_queue, 0)
        self.b.queue = max(street_b_queue, 0)
        self.a.arrivals_per_minute = max(street_a_arrivals_per_minute, 0.0)
        self.b.arrivals_per_minute = max(street_b_arrivals_per_minute, 0.0)

    def _score(self, ap: ApproachState) -> float:
        # Queue dominates, waiting time prevents starvation, arrivals look ahead.
        return (2.0 * ap.queue) + (0.03 * ap.wait_seconds) + (0.5 * ap.arrivals_per_minute)

    def _other(self, which: str) -> str:
        return "B" if which == "A" else "A"

    def _state(self, which: str) -> ApproachState:
        return self.a if which == "A" else self.b

    def _increment_waits(self) -> None:
        if self.active_green == "A" and self.phase == "GREEN":
            self.a.wait_seconds = 0
            self.b.wait_seconds += 1
        elif self.active_green == "B" and self.phase == "GREEN":
            self.b.wait_seconds = 0
            self.a.wait_seconds += 1
        else:
            self.a.wait_seconds += 1
            self.b.wait_seconds += 1

    def _should_switch_green(self) -> bool:
        current = self._state(self.active_green)
        other = self._state(self._other(self.active_green))

        if self.phase_timer < self.min_green_s:
            return False

        # Hard cap on green duration.
        if self.phase_timer >= self.max_green_s:
            return True

        # Force service if opposite side has waited too long.
        if other.wait_seconds >= self.starvation_s and other.queue > 0:
            return True

        current_score = self._score(current)
        other_score = self._score(other)

        # No demand anywhere: keep one side green in flashing mode decision layer.
        if current.queue == 0 and other.queue == 0:
            return False

        # Switch only when opposite demand clearly exceeds current demand.
        return other_score > (self.switch_gap * max(current_score, 0.1))

    def _serve_green(self) -> None:
        # Rough service model: 1 car/s when green and queued.
        ap = self._state(self.active_green)
        if ap.queue > 0:
            ap.queue -= 1
            ap.passed += 1

    def tick(self) -> dict[str, str | int | bool]:
        """Advance controller by one second and return signal outputs."""
        self.phase_timer += 1
        self._increment_waits()

        if self.phase == "GREEN":
            self._serve_green()
            if self._should_switch_green():
                self.phase = "YELLOW"
                self.phase_timer = 0

        elif self.phase == "YELLOW":
            if self.phase_timer >= self.yellow_s:
                self.phase = "ALL_RED"
                self.phase_timer = 0

        elif self.phase == "ALL_RED":
            if self.phase_timer >= self.all_red_s:
                self.active_green = self._other(self.active_green)
                self.phase = "GREEN"
                self.phase_timer = 0

        return self.signals()

    def signals(self) -> dict[str, str | int | bool]:
        if self.phase == "GREEN":
            a = "GREEN" if self.active_green == "A" else "RED"
            b = "GREEN" if self.active_green == "B" else "RED"
        elif self.phase == "YELLOW":
            a = "YELLOW" if self.active_green == "A" else "RED"
            b = "YELLOW" if self.active_green == "B" else "RED"
        else:
            a = "RED"
            b = "RED"

        low_traffic_flash_mode = self.a.queue == 0 and self.b.queue == 0

        return {
            "street_a_light": a,
            "street_b_light": b,
            "phase": self.phase,
            "active_green": self.active_green,
            "phase_timer": self.phase_timer,
            "street_a_queue": self.a.queue,
            "street_b_queue": self.b.queue,
            "street_a_passed": self.a.passed,
            "street_b_passed": self.b.passed,
            "low_traffic_flash_mode": low_traffic_flash_mode,
        }
