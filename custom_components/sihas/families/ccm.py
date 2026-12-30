"""CCM Home Assistant presentation owner."""
from __future__ import annotations

from homeassistant.components.sensor import SensorDeviceClass, SensorEntity, SensorStateClass
from homeassistant.components.switch import SwitchDeviceClass, SwitchEntity
from homeassistant.const import PERCENTAGE, Platform, UnitOfElectricCurrent, UnitOfElectricPotential, UnitOfPower

from .registration import FamilyRegistration
from ..const import ICON_POWER_SOCKET
from ..devices import ccm as ccm_semantics
from ..devices.definition import fixed
from ..devices.state import DeviceBinding
from ..entity import SihasEntity, SihasProjection
from ..runtime import SihasRuntime
from ..sensor import SihasSensorEntityDescription

CCM_SENSOR_DESCRIPTIONS = tuple(
    SihasSensorEntityDescription(
        key=key, translation_key=key, device_class=device_class, native_unit_of_measurement=unit,
        state_class=SensorStateClass.MEASUREMENT, value_handler=reading,
    )
    for key, device_class, unit, reading in (
        ("voltage", SensorDeviceClass.VOLTAGE, UnitOfElectricPotential.VOLT, lambda state: state.voltage),
        ("current", SensorDeviceClass.CURRENT, UnitOfElectricCurrent.AMPERE, lambda state: state.current),
        ("power", SensorDeviceClass.POWER, UnitOfPower.WATT, lambda state: state.power),
        ("power_factor", SensorDeviceClass.POWER_FACTOR, PERCENTAGE, lambda state: state.power_factor),
    )
)


class Ccm300(SihasEntity, SwitchEntity):
    """CCM-300: a physical smart power outlet/plug (on/off plus voltage/current/power/
    power_factor attributes), matching `SwitchDeviceClass.OUTLET` exactly.
    """

    _attr_icon = ICON_POWER_SOCKET
    _attr_device_class = SwitchDeviceClass.OUTLET

    def __init__(self, runtime: SihasRuntime) -> None:
        super().__init__(runtime, entity_key='switch')

    @property
    def is_on(self):
        return self._state

    async def async_turn_on(self, **kwargs) -> None:
        await self.runtime.commands.async_execute("power", True)

    async def async_turn_off(self, **kwargs):
        await self.runtime.commands.async_execute("power", False)

    def _project_state(self) -> None:
        state = self.coordinator.data.state
        self._state = state.powered
        self._attributes[SensorDeviceClass.VOLTAGE] = state.voltage
        self._attributes[SensorDeviceClass.CURRENT] = state.current
        self._attributes[SensorDeviceClass.POWER] = state.power
        self._attributes[SensorDeviceClass.POWER_FACTOR] = state.power_factor


class CcmSensor(SihasProjection, SensorEntity):
    """One electrical measurement of the outlet, also published as an attribute of its switch."""

    entity_description: SihasSensorEntityDescription

    def __init__(self, runtime: SihasRuntime, description: SihasSensorEntityDescription) -> None:
        super().__init__(runtime, entity_key=description.key)
        self.entity_description = description

    def _project_state(self) -> None:
        self._attr_native_value = self.entity_description.value_handler(self.coordinator.data.state)


FAMILY = FamilyRegistration(
    prepare=lambda config, firmware: DeviceBinding(fixed(ccm_semantics.DEFINITION)),
    entities={
        Platform.SENSOR: lambda runtime: [CcmSensor(runtime, description) for description in CCM_SENSOR_DESCRIPTIONS],
        Platform.SWITCH: lambda runtime: [Ccm300(runtime)],
    },
)
