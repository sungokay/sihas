"""Platform for climate integration."""

from __future__ import annotations

from typing import Final

from homeassistant.components.climate.const import ClimateEntityFeature
from homeassistant.const import Platform
from homeassistant.core import callback, HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import DEFAULT_PARALLEL_UPDATES
from .entity import family_entities
from .runtime import SihasConfigEntry

PARALLEL_UPDATES: Final = DEFAULT_PARALLEL_UPDATES


async def async_setup_entry(
    hass: HomeAssistant, entry: SihasConfigEntry, async_add_entities: AddEntitiesCallback
) -> None:
    """Add the published climate entities, and later those that a changed publication adds, such as new rooms."""
    runtime = entry.runtime_data
    added: set[str] = set()

    @callback
    def add_new_entities() -> None:
        entities = [entity for entity in family_entities(runtime, Platform.CLIMATE) if entity.entity_key not in added]
        if entities:
            added.update(entity.entity_key for entity in entities)
            async_add_entities(entities)

    add_new_entities()
    entry.async_on_unload(runtime.coordinator.async_add_listener(add_new_entities))


ROOM_SUPPORTED_FEATURES: Final = (
    ClimateEntityFeature.TARGET_TEMPERATURE
    | ClimateEntityFeature.TURN_ON
    | ClimateEntityFeature.TURN_OFF
)


# BCM
