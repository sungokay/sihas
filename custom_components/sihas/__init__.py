"""The sihas integration."""
from __future__ import annotations

from functools import partial
import logging

from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryError

from .runtime import SihasConfigEntry
from .composition import get_composition
from .config_facts import device_config

_LOGGER = logging.getLogger(__name__)

PLATFORMS: list[str] = [
    "binary_sensor",
    "button",
    "climate",
    "cover",
    "light",
    "number",
    "select",
    "sensor",
    "switch",
    "valve",
]


async def async_setup_entry(hass: HomeAssistant, entry: SihasConfigEntry) -> None:
    try:
        device_config(entry.data)
        composition = get_composition(hass)
        observation = await composition.async_refresh_firmware(entry)
        device = device_config(entry.data)
    except (KeyError, TypeError, ValueError) as err:
        raise ConfigEntryError(f"Invalid SiHAS configuration: {err}") from err
    # Operational facts come from the entry; the observation is display-only.
    runtime = composition.create_runtime(device, entry, observation)
    if runtime is None:
        # An accepted identifier without evidenced semantics loads without runtime or platforms.
        _LOGGER.debug("Set up SiHAS config entry %s without device semantics", entry.entry_id)
        return
    entry.async_on_unload(runtime.commands.async_shutdown)
    # HA raises ConfigEntryNotReady on communication/protocol failure and
    # shuts down the coordinator on failed/cancelled setup.
    await runtime.coordinator.async_config_entry_first_refresh()
    # Fix this setup's device-information projection to the first publication so
    # every platform registers the same metadata; polling continues unchanged.
    _ = runtime.device_metadata
    entry.runtime_data = runtime
    # Platforms receive the complete first publication. Successful unload or
    # cancelled forwarding releases runtime; failed unload retains its ownership.
    entry.async_on_unload(partial(delattr, entry, "runtime_data"))
    _LOGGER.debug("Set up SiHAS config entry %s", entry.entry_id)
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)


async def async_unload_entry(hass: HomeAssistant, entry: SihasConfigEntry) -> None:
    _LOGGER.debug("Unloading SiHAS config entry %s", entry.entry_id)
    runtime = getattr(entry, "runtime_data", None)
    if runtime is None:
        return
    commands = runtime.commands
    unload_ok = False
    try:
        # Close admission before platform removal or waiting for active commands.
        # HA cannot replace this runtime until this integration unload returns.
        await commands.async_quiesce()
        # A failed platform unload raises ConfigEntryError; HA then retains the old runtime.
        await hass.config_entries.async_unload_platforms_or_raise(entry, PLATFORMS)
        await commands.async_shutdown()
        unload_ok = True
    finally:
        # A failed platform unload, exception or cancellation retains the old runtime in HA.
        if not unload_ok:
            commands.resume()
