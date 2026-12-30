"""One static device-family registration entry."""
from __future__ import annotations

from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from datetime import timedelta
from typing import Any

from homeassistant.const import Platform
from homeassistant.helpers.entity import Entity

from ..devices.state import DeviceBinding
from ..devices.sensitive import SensitiveField
from ..runtime import SihasRuntime

EntityFactory = Callable[[SihasRuntime], list[Entity]]
Interpreter = Callable[[tuple[int, ...], Any], dict]


@dataclass(frozen=True)
class FamilyRegistration:
    """Everything common code needs to know about one accepted type identifier.

    `prepare` binds the family semantics from configured CFG and firmware; an accepted
    identifier without evidenced semantics has none and gets no runtime. `entities`
    maps each HA platform the family uses to its presentation factory.
    `rejected_read_hint` is user guidance appended to the failure message when the
    device rejects a read, and `rejected_read_error` is the config-flow error key
    shown for that rejection. `identified_by_address` states that manual setup may take the
    device facts from an identification reply, so it needs only the IP.
    """

    prepare: Callable[[int, str | None], DeviceBinding] | None = None
    poll_interval: timedelta = timedelta(seconds=5)
    first_refresh_retry: int = 3
    diagnostics: Interpreter | None = None
    sensitive: tuple[SensitiveField, ...] = ()
    entities: Mapping[Platform, EntityFactory] = field(default_factory=dict)
    rejected_read_hint: str | None = None
    rejected_read_error: str = "request_rejected"
    identified_by_address: bool = True
