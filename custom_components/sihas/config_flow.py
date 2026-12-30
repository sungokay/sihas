"""Workflow UX over shared configured facts and async-safe device validation.

Zeroconf, DHCP and manual steps only establish device facts and identity; the shared
confirm step collects the optional network SSID and is the only entry-creation point.
"""
from __future__ import annotations

import asyncio
from dataclasses import replace
from fnmatch import fnmatchcase
import logging
from typing import Any

import voluptuous as vol
from homeassistant import config_entries
from homeassistant.config_entries import ConfigFlowResult
from homeassistant.data_entry_flow import AbortFlow
from homeassistant.helpers.service_info import dhcp, zeroconf
from homeassistant.helpers.update_coordinator import UpdateFailed

from .const import CONF_CFG, CONF_IP, CONF_MAC, CONF_SSID, CONF_TYPE, DOMAIN
from .errors import ModbusNotEnabledError, RequestRejectedError
from .families import FAMILIES
from .protocol.const import MAC_OUI, SUPPORT_DEVICE
from .runtime import SihasDeviceConfig
from .util import canonical_mac
from .composition import DeviceIdentityMismatch, get_composition
from .config_facts import InvalidSsid, UnsupportedDeviceType, config_data, default_name, device_config, normalize_ssid

_LOGGER = logging.getLogger(__name__)
_SSID_FIELD = vol.Optional(CONF_SSID)
# A form waits for this scan, so it gives up sooner than the scan of a device that has just joined the network.
_IDENTIFY_ATTEMPTS = 3


def _fixed_mac(station_mac: str, hostname: str) -> str | None:
    """The fixed device MAC behind a DHCP station MAC, or None when the client is not recognizable as a device.

    The dynamic MAC option replaces only the OUI of the station MAC; the hostname `sihas_<type>_<last six digits>`,
    the scan reply and the device identity keep the fixed MAC.
    """
    fixed = canonical_mac(MAC_OUI + station_mac.replace(":", "")[6:])
    tail = fixed.replace(":", "")[6:]
    if station_mac == fixed or fnmatchcase(hostname.partition(".")[0].lower(), f"sihas_???_{tail}"):
        return fixed
    return None


class ConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    """Preserve discovery confirmation and canonical-MAC ConfigEntry identity."""

    VERSION = 1
    MINOR_VERSION = 2

    def __init__(self) -> None:
        self._device: SihasDeviceConfig | None = None
        self._manual_ip = ""

    async def async_step_zeroconf(self, discovery_info: zeroconf.ZeroconfServiceInfo) -> ConfigFlowResult:
        try:
            parts = discovery_info.hostname.split(".")[0].split("_")
            device = device_config({
                CONF_IP: discovery_info.host, CONF_MAC: MAC_OUI + parts[2],
                CONF_TYPE: parts[1].upper(), CONF_CFG: int(discovery_info.properties[CONF_CFG], 16),
            })
        except UnsupportedDeviceType:
            return self.async_abort(reason="unsupported_device")
        except (IndexError, KeyError, TypeError, ValueError):
            return self.async_abort(reason="invalid_input")
        entry = await self.async_set_unique_id(device.mac)
        if entry is not None and entry.data.get(CONF_IP, device.ip) != device.ip:
            # An advertised name alone does not move a configured device.
            observed = await self._async_discovered_device(device.ip, device.mac, attempts=_IDENTIFY_ATTEMPTS)
            if observed.device_type != device.device_type:
                return self.async_abort(reason="device_mismatch")
        self._abort_if_unique_id_configured(updates={CONF_IP: device.ip})
        return await self._async_confirm_device(device)

    async def async_step_dhcp(self, discovery_info: dhcp.DhcpServiceInfo) -> ConfigFlowResult:
        station_mac = canonical_mac(discovery_info.macaddress)
        mac = _fixed_mac(station_mac, discovery_info.hostname)
        if mac is None:
            return self.async_abort(reason="invalid_input")
        # Keep the existing device-startup wait; scan itself runs in an executor.
        await asyncio.sleep(10)
        await self.async_set_unique_id(mac)
        if station_mac == mac:
            self._abort_if_unique_id_configured(updates={CONF_IP: discovery_info.ip})
        device = await self._async_discovered_device(discovery_info.ip, mac)
        # A derived identity moves a configured device only after the scan reply confirmed it.
        self._abort_if_unique_id_configured(updates={CONF_IP: discovery_info.ip})
        return await self._async_confirm_device(device)

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Identify the device at the entered address; without usable facts continue with manual entry."""
        errors = {}
        if user_input is not None:
            if not (ip := user_input[CONF_IP]):
                errors["base"] = "invalid_input"
            elif (device := await self._async_identified_device(ip)) is None:
                self._manual_ip = ip
                return await self.async_step_manual()
            elif (error := await self._async_new_device_error(device)) is None:
                return await self._async_confirm_device(device)
            else:
                errors["base"] = error
        schema = vol.Schema({vol.Required(CONF_IP): str})
        return self.async_show_form(step_id="user", data_schema=self.add_suggested_values_to_schema(schema, user_input), errors=errors)

    async def async_step_manual(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        errors = {}
        if user_input is not None:
            try:
                device = device_config(user_input)
            except UnsupportedDeviceType:
                errors["base"] = "unsupported_device"
            except (KeyError, TypeError, ValueError):
                errors["base"] = "invalid_input"
            else:
                if (error := await self._async_new_device_error(device)) is None:
                    return await self._async_confirm_device(device)
                errors["base"] = error
        schema = vol.Schema({
            vol.Required(CONF_IP): str, vol.Required(CONF_MAC): str,
            vol.Required(CONF_TYPE): vol.In(SUPPORT_DEVICE), vol.Required(CONF_CFG): int,
        })
        suggested = user_input if user_input is not None else {CONF_IP: self._manual_ip}
        return self.async_show_form(step_id="manual", data_schema=self.add_suggested_values_to_schema(schema, suggested), errors=errors)

    async def _async_discovered_device(self, ip: str, mac: str, *, attempts: int = 10) -> SihasDeviceConfig:
        """Facts scanned at a discovered address whose reply confirms `mac`; aborts the flow otherwise."""
        try:
            device = await get_composition(self.hass).async_identify(ip, mac, attempts=attempts)
        except DeviceIdentityMismatch as err:
            raise AbortFlow("device_mismatch") from err
        except UnsupportedDeviceType as err:
            raise AbortFlow("unsupported_device") from err
        except (IndexError, KeyError, TypeError, ValueError) as err:
            raise AbortFlow("invalid_response") from err
        except OSError as err:
            raise AbortFlow("cannot_connect") from err
        if device is None:
            raise AbortFlow("cannot_connect")
        return device

    async def _async_identified_device(self, ip: str) -> SihasDeviceConfig | None:
        """Device-reported facts at the entered address, or None when they must be entered manually.

        The entered address stays the endpoint; the address in the reply is not used.
        """
        try:
            device = await get_composition(self.hass).async_identify(ip, None, attempts=_IDENTIFY_ATTEMPTS)
        except (OSError, ValueError) as err:
            _LOGGER.debug("Identification of %s failed: %s", ip, type(err).__name__)
            return None
        if device is None or not FAMILIES[device.device_type].identified_by_address:
            return None
        return replace(device, ip=ip)

    async def _async_new_device_error(self, device: SihasDeviceConfig) -> str | None:
        """Claim the device identity, aborting a duplicate, then check communication; the form error key or None."""
        await self.async_set_unique_id(device.mac)
        self._abort_if_unique_id_configured()
        return await self._async_validation_error(device)

    async def _async_confirm_device(self, device: SihasDeviceConfig) -> ConfigFlowResult:
        self._device = device
        self.context["title_placeholders"] = {CONF_TYPE: device.device_type, CONF_MAC: device.mac}
        return await self.async_step_confirm()

    async def async_step_confirm(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        assert self._device is not None
        errors = {}
        if user_input is not None:
            try:
                ssid = normalize_ssid(user_input.get(CONF_SSID))
            except InvalidSsid:
                errors[CONF_SSID] = "invalid_ssid"
            else:
                name = default_name(self._device)
                return self.async_create_entry(title=name, data=config_data(replace(self._device, name=name, ssid=ssid)))
        return self.async_show_form(
            step_id="confirm", data_schema=self.add_suggested_values_to_schema(vol.Schema({_SSID_FIELD: str}), user_input),
            description_placeholders={CONF_MAC: self._device.mac, CONF_TYPE: self._device.device_type}, errors=errors,
        )

    async def async_step_reconfigure(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        entry = self._get_reconfigure_entry()
        errors = {}
        if user_input is not None:
            try:
                ssid = normalize_ssid(user_input.get(CONF_SSID))
                device = device_config({**entry.data, CONF_IP: user_input[CONF_IP]})
            except InvalidSsid:
                errors[CONF_SSID] = "invalid_ssid"
            except (KeyError, TypeError, ValueError):
                errors["base"] = "invalid_input"
            else:
                await self.async_set_unique_id(device.mac)
                self._abort_if_unique_id_mismatch(reason="wrong_device")
                if (error := await self._async_validation_error(device)) is None:
                    return self.async_update_reload_and_abort(entry, data_updates={CONF_IP: device.ip, CONF_SSID: ssid})
                errors["base"] = error
        schema = vol.Schema({vol.Required(CONF_IP): str, _SSID_FIELD: str})
        return self.async_show_form(
            step_id="reconfigure", data_schema=self.add_suggested_values_to_schema(schema, user_input or entry.data), errors=errors,
        )

    async def _async_validation_error(self, device: SihasDeviceConfig) -> str | None:
        """Communication check before an entry is created or changed; the form error key, or None on success."""
        try:
            await get_composition(self.hass).async_validate(device)
        except UpdateFailed as err:
            cause = err.__cause__
            if isinstance(cause, ModbusNotEnabledError):
                return "protocol_disabled"
            if isinstance(cause, RequestRejectedError):
                return FAMILIES[device.device_type].rejected_read_error
            if isinstance(cause, OSError):
                return "cannot_connect"
            return "invalid_response"
        except Exception:
            _LOGGER.exception("Unexpected error validating SiHAS device %s", device.ip)
            return "unknown"
        return None
