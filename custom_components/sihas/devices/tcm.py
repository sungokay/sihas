"""Existing TCM temperature and run-mode interpretation."""
from collections.abc import Sequence
from dataclasses import dataclass
from decimal import Decimal, ROUND_FLOOR
from enum import IntEnum

from .definition import CommandExecution, DeviceDefinition, Feature, register_writes

POWER = 0
TARGET = 1
CURRENT = 3
RUN_MODE = 7


class RunMode(IntEnum):
    HEATING = 0
    COOLING = 1


@dataclass(frozen=True)
class TcmState:
    powered: bool
    # None is a run-mode value without a known meaning.
    mode: RunMode | None
    current_temperature: float
    target_temperature: float


def decode(registers: Sequence[int]) -> TcmState:
    run_mode = registers[RUN_MODE]
    mode = RunMode(run_mode) if run_mode in (RunMode.HEATING, RunMode.COOLING) else None
    return TcmState(registers[POWER] != 0, mode, registers[CURRENT] / 10, registers[TARGET] / 10)


def power_command(powered: bool) -> tuple[int, int]:
    return POWER, 1 if powered else 0


def mode_command(heating: bool) -> tuple[int, int]:
    return RUN_MODE, RunMode.HEATING if heating else RunMode.COOLING


def _nearest_steps(temperature: float, step: float) -> int:
    """Whole `step` units nearest to `temperature`; an exact midpoint selects the higher temperature.

    Decimal arithmetic on the shortest float text keeps midpoint decisions independent of binary representation error.
    """
    units = Decimal(str(temperature)) / Decimal(str(step))
    return int((units + Decimal("0.5")).to_integral_value(rounding=ROUND_FLOOR))


def temperature_command(temperature: float) -> tuple[int, int]:
    return TARGET, _nearest_steps(temperature, 0.1)


async def async_mode_transition(mode: str, execution: CommandExecution) -> None:
    """Preserve the verified TCM power-then-mode sequencing."""
    if mode == "off":
        await execution.write(power_command(False))
        return
    await execution.write(power_command(True))
    await execution.write(mode_command(mode == "heat"))


async def _mode_policy(snapshot, mode: str, execution: CommandExecution) -> None:
    await async_mode_transition(mode, execution)


DEFINITION = DeviceDefinition(decode=decode, features={
    "mode": Feature(read_supported=True, command=_mode_policy),
    "power": Feature(read_supported=True, command=register_writes(lambda snapshot, value: (power_command(value),))),
    "temperature": Feature(read_supported=True, command=register_writes(lambda snapshot, value: (temperature_command(value),))),
})
