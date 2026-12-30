"""GCM family state and command semantics (gas valve controller).

Register contract of the 64-register poll:

- R0: close command target; writing 0 closes the valve. It is never read as state.
- R1: valve, 0 = closed, any other value = open.
- R2: default lock time in minutes; R3: remaining lock time in minutes.
- R4: fire detection, 0 = normal, any other value = alarm.
- R5: battery level, 0..3 = replace/low/medium/full; any other value is unknown.
- R6: valve open count.

No remote open command is defined; close is the only write.
"""
from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from typing import TYPE_CHECKING

from .definition import CommandExecution, CommandValue, DeviceDefinition, Feature

if TYPE_CHECKING:
    from .state import DeviceSnapshot

BATTERY_LEVELS: tuple[str, ...] = ("replace", "low", "medium", "full")
CLOSE_INTENT: tuple[int, int] = (0, 0)


@dataclass(frozen=True)
class GcmState:
    valve_open: bool
    default_lock_minutes: int
    remaining_lock_minutes: int
    fire_alarm: bool
    battery: str | None
    open_count: int


def decode_gcm(registers: Sequence[int]) -> GcmState:
    battery = registers[5]
    return GcmState(
        valve_open=registers[1] != 0,
        default_lock_minutes=registers[2],
        remaining_lock_minutes=registers[3],
        fire_alarm=registers[4] != 0,
        battery=BATTERY_LEVELS[battery] if 0 <= battery < len(BATTERY_LEVELS) else None,
        open_count=registers[6],
    )


async def _close_policy(snapshot: DeviceSnapshot, value: CommandValue, execution: CommandExecution) -> None:
    """Write the close command, then publish one readback.

    Close is sent regardless of the published valve state; the next ordinary poll
    reconciles a valve that is still moving.
    """
    if value is not True:
        raise ValueError("GCM close requires the True invocation token")
    if execution.refresh is None:
        raise ValueError("GCM close requires the refresh effect")
    await execution.write(CLOSE_INTENT)
    await execution.refresh()


DEFINITION = DeviceDefinition(decode=decode_gcm, features={
    "close": Feature(command=_close_policy),
})
