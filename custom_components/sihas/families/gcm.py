"""GCM Home Assistant presentation owner."""
from __future__ import annotations

from collections.abc import Callable

from homeassistant.components.binary_sensor import BinarySensorDeviceClass, BinarySensorEntity
from homeassistant.components.sensor import SensorDeviceClass, SensorEntity, SensorStateClass
from homeassistant.components.valve import ValveDeviceClass, ValveEntity, ValveEntityFeature
from homeassistant.const import Platform, UnitOfTime

from .registration import FamilyRegistration
from ..devices import gcm as gcm_semantics
from ..devices.definition import fixed
from ..devices.state import DeviceBinding
from ..entity import SihasEntity
from ..runtime import SihasRuntime


class GcmValve(SihasEntity, ValveEntity):
    """Gas valve: reports open/closed and offers only close; no remote open exists."""

    _attr_device_class = ValveDeviceClass.GAS
    _attr_supported_features = ValveEntityFeature.CLOSE
    _attr_reports_position = False

    def __init__(self, runtime: SihasRuntime) -> None:
        super().__init__(runtime, entity_key='valve', translation_key='valve')

    async def async_close_valve(self) -> None:
        await self.runtime.commands.async_execute('close', True)

    def _project_state(self) -> None:
        self._attr_is_closed = not self.coordinator.data.state.valve_open


class GcmFireSensor(SihasEntity, BinarySensorEntity):
    """Fire detection; is_on=True means the device reports a fire alarm."""

    _attr_device_class = BinarySensorDeviceClass.SAFETY

    def __init__(self, runtime: SihasRuntime) -> None:
        super().__init__(runtime, entity_key='fire_alarm', translation_key='fire_alarm')

    def _project_state(self) -> None:
        self._attr_is_on = self.coordinator.data.state.fire_alarm


class GcmLockTimeSensor(SihasEntity, SensorEntity):
    """Default or remaining lock time in whole minutes."""

    _attr_device_class = SensorDeviceClass.DURATION
    _attr_native_unit_of_measurement = UnitOfTime.MINUTES

    def __init__(self, runtime: SihasRuntime, entity_key: str, reading: Callable[[gcm_semantics.GcmState], int]) -> None:
        super().__init__(runtime, entity_key=entity_key, translation_key=entity_key)
        self._reading = reading

    def _project_state(self) -> None:
        self._attr_native_value = self._reading(self.coordinator.data.state)


class GcmBatterySensor(SihasEntity, SensorEntity):
    """Battery level; a value outside the four levels is unknown."""

    _attr_device_class = SensorDeviceClass.ENUM
    _attr_options = list(gcm_semantics.BATTERY_LEVELS)

    def __init__(self, runtime: SihasRuntime) -> None:
        super().__init__(runtime, entity_key='battery_level', translation_key='battery_level')

    def _project_state(self) -> None:
        self._attr_native_value = self.coordinator.data.state.battery


class GcmOpenCountSensor(SihasEntity, SensorEntity):
    """Number of times the valve has opened, as reported by the device."""

    _attr_state_class = SensorStateClass.TOTAL_INCREASING

    def __init__(self, runtime: SihasRuntime) -> None:
        super().__init__(runtime, entity_key='open_count', translation_key='open_count')

    def _project_state(self) -> None:
        self._attr_native_value = self.coordinator.data.state.open_count


def gcm_sensors(runtime: SihasRuntime) -> list[SensorEntity]:
    return [
        GcmLockTimeSensor(runtime, 'default_lock_time', lambda state: state.default_lock_minutes),
        GcmLockTimeSensor(runtime, 'remaining_lock_time', lambda state: state.remaining_lock_minutes),
        GcmBatterySensor(runtime),
        GcmOpenCountSensor(runtime),
    ]


FAMILY = FamilyRegistration(
    prepare=lambda config, firmware: DeviceBinding(fixed(gcm_semantics.DEFINITION)),
    entities={
        Platform.BINARY_SENSOR: lambda runtime: [GcmFireSensor(runtime)],
        Platform.SENSOR: gcm_sensors,
        Platform.VALVE: lambda runtime: [GcmValve(runtime)],
    },
)
