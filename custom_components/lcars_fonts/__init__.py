"""LCARS Fonts: hands the fonts in one folder to signed-in Home Assistant users, for LCARS Voice Skin."""

from __future__ import annotations

import base64
from pathlib import Path
from typing import Any

import voluptuous as vol
from homeassistant.components import websocket_api
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.typing import ConfigType

from .const import DOMAIN, FOLDER, MAX_BYTES
from .fonts import FontFolder

CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)

NOT_SET_UP = "not_set_up"


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    """Add the commands. They answer once the integration has been added."""
    websocket_api.async_register_command(hass, ws_list)
    websocket_api.async_register_command(hass, ws_read)
    return True


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Make the folder if it isn't there yet, and start answering."""
    folder = FontFolder(Path(hass.config.path(FOLDER)))
    await hass.async_add_executor_job(folder.make)
    entry.runtime_data = folder
    return True


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Stop answering. The folder and its fonts stay."""
    return True


@callback
def _folder(hass: HomeAssistant) -> FontFolder | None:
    for entry in hass.config_entries.async_loaded_entries(DOMAIN):
        return entry.runtime_data
    return None


@websocket_api.websocket_command({vol.Required("type"): "lcars_fonts/list"})
@websocket_api.async_response
async def ws_list(hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]) -> None:
    """The fonts in the folder, by name, and the files left out."""
    folder = _folder(hass)
    if folder is None:
        connection.send_error(msg["id"], NOT_SET_UP, "LCARS Fonts is installed but not added yet")
        return
    fonts, skipped = await hass.async_add_executor_job(folder.scan)
    connection.send_result(
        msg["id"],
        {"folder": FOLDER, "fonts": [font.as_dict() for font in fonts], "skipped": skipped},
    )


@websocket_api.websocket_command(
    {
        vol.Required("type"): "lcars_fonts/read",
        vol.Required("file"): vol.All(str, vol.Length(min=1, max=255)),
        vol.Optional("offset", default=0): vol.All(int, vol.Range(min=0, max=MAX_BYTES)),
    }
)
@websocket_api.async_response
async def ws_read(hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]) -> None:
    """A piece of one font, base64, from offset. Read pieces until offset plus the piece reaches size."""
    folder = _folder(hass)
    if folder is None:
        connection.send_error(msg["id"], NOT_SET_UP, "LCARS Fonts is installed but not added yet")
        return
    found = await hass.async_add_executor_job(folder.read, msg["file"], msg["offset"])
    if found is None:
        connection.send_error(msg["id"], websocket_api.ERR_NOT_FOUND, "No such font in the lcars_fonts folder")
        return
    font, piece = found
    connection.send_result(
        msg["id"],
        {
            "file": font.file,
            "size": font.size,
            "stamp": font.stamp,
            "offset": msg["offset"],
            "data": base64.b64encode(piece).decode("ascii"),
        },
    )
