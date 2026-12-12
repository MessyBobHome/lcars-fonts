"""LCARS Fonts, in a real Home Assistant: the folder, the config flow, and the list and read commands."""

from __future__ import annotations

import base64
import json
import os
from pathlib import Path

import pytest
from homeassistant import config_entries
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.lcars_fonts.const import DOMAIN, MAX_BYTES, MAX_FONTS, PIECE_BYTES


def font_bytes(size: int, tag: bytes = b"OTTO", seed: int = 1) -> bytes:
    """A stand-in font: a real font's first four bytes, then bytes that differ by seed."""
    body = bytes((i * 31 + seed * 7) % 251 for i in range(size - 4))
    return tag + body


@pytest.fixture(autouse=True)
def own_config_folder(hass: HomeAssistant, tmp_path: Path) -> None:
    """Each test gets a config folder of its own: the harness shares one between tests."""
    hass.config.config_dir = str(tmp_path)


@pytest.fixture
def folder(hass: HomeAssistant, own_config_folder: None) -> Path:
    return Path(hass.config.path("lcars_fonts"))


async def add(hass: HomeAssistant) -> MockConfigEntry:
    entry = MockConfigEntry(domain=DOMAIN, title="LCARS Fonts", data={})
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    return entry


async def call(client, message: dict) -> dict:
    await client.send_json_auto_id(message)
    return await client.receive_json()


async def read_all(client, file: str) -> tuple[bytes, set[str], int]:
    """A font read piece by piece, as LCARS does: its bytes, the stamps seen and how many pieces it took."""
    data, stamps, pieces, offset = b"", set(), 0, 0
    while True:
        reply = await call(client, {"type": "lcars_fonts/read", "file": file, "offset": offset})
        assert reply["success"], reply
        result = reply["result"]
        assert result["offset"] == offset and result["file"] == file
        piece = base64.b64decode(result["data"])
        data += piece
        stamps.add(result["stamp"])
        pieces += 1
        offset += len(piece)
        if offset >= result["size"] or not piece:
            return data, stamps, pieces


async def test_flow_adds_one_entry(hass: HomeAssistant) -> None:
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": config_entries.SOURCE_USER})
    assert result["type"] is FlowResultType.FORM
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {})
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["title"] == "LCARS Fonts"
    await hass.async_block_till_done()
    again = await hass.config_entries.flow.async_init(DOMAIN, context={"source": config_entries.SOURCE_USER})
    assert again["type"] is FlowResultType.ABORT
    assert again["reason"] == "single_instance_allowed"


async def test_setup_makes_the_folder(hass: HomeAssistant, folder: Path) -> None:
    assert not folder.exists()
    await add(hass)
    assert folder.is_dir()


async def test_commands_wait_for_the_entry(hass: HomeAssistant, hass_ws_client) -> None:
    from homeassistant.setup import async_setup_component

    assert await async_setup_component(hass, DOMAIN, {})
    client = await hass_ws_client(hass)
    reply = await call(client, {"type": "lcars_fonts/list"})
    assert not reply["success"] and reply["error"]["code"] == "not_set_up"
    entry = await add(hass)
    reply = await call(client, {"type": "lcars_fonts/list"})
    assert reply["success"] and reply["result"] == {"folder": "lcars_fonts", "fonts": [], "skipped": []}
    assert await hass.config_entries.async_unload(entry.entry_id)
    reply = await call(client, {"type": "lcars_fonts/read", "file": "a.otf"})
    assert not reply["success"] and reply["error"]["code"] == "not_set_up"


async def test_list(hass: HomeAssistant, hass_ws_client, folder: Path) -> None:
    await add(hass)
    (folder / "Helvetica Ultra Compressed.otf").write_bytes(font_bytes(17000))
    (folder / "antonio.TTF").write_bytes(font_bytes(5000, b"\x00\x01\x00\x00"))
    (folder / "small.woff2").write_bytes(font_bytes(900, b"wOF2"))
    (folder / "old.woff").write_bytes(font_bytes(900, b"wOFF"))
    (folder / "apple.ttf").write_bytes(font_bytes(900, b"true"))
    (folder / "photo.otf").write_bytes(b"\x89PNG" + b"x" * 100)
    (folder / "huge.otf").write_bytes(font_bytes(MAX_BYTES + 1))
    (folder / "notes.txt").write_text("not a font")
    (folder / ".hidden.otf").write_bytes(font_bytes(100))
    (folder / "sub.otf").mkdir()
    client = await hass_ws_client(hass)
    reply = await call(client, {"type": "lcars_fonts/list"})
    assert reply["success"], reply
    result = reply["result"]
    assert [f["file"] for f in result["fonts"]] == [
        "antonio.TTF", "apple.ttf", "Helvetica Ultra Compressed.otf", "old.woff", "small.woff2"]
    helvetica = result["fonts"][2]
    assert helvetica["name"] == "Helvetica Ultra Compressed"
    assert helvetica["size"] == 17000
    assert len(helvetica["stamp"]) == 16
    assert len({f["stamp"] for f in result["fonts"]}) == 5
    assert result["skipped"] == [
        {"file": "huge.otf", "reason": "too_big"}, {"file": "photo.otf", "reason": "not_a_font"}]


async def test_stamp_follows_the_contents(hass: HomeAssistant, hass_ws_client, folder: Path) -> None:
    await add(hass)
    font = folder / "a.otf"
    font.write_bytes(font_bytes(3000, seed=1))
    client = await hass_ws_client(hass)
    first = (await call(client, {"type": "lcars_fonts/list"}))["result"]["fonts"][0]["stamp"]
    assert (await call(client, {"type": "lcars_fonts/list"}))["result"]["fonts"][0]["stamp"] == first
    font.write_bytes(font_bytes(3000, seed=2))
    os.utime(font, ns=(1, 2_000_000_000))
    changed = (await call(client, {"type": "lcars_fonts/list"}))["result"]["fonts"][0]["stamp"]
    assert changed != first
    # The same bytes under another name have the same stamp, so LCARS doesn't download them again.
    font.rename(folder / "b.otf")
    moved = (await call(client, {"type": "lcars_fonts/list"}))["result"]["fonts"]
    assert [f["file"] for f in moved] == ["b.otf"] and moved[0]["stamp"] == changed


@pytest.mark.parametrize("size", [10, PIECE_BYTES, PIECE_BYTES + 1, 1024 * 1024, MAX_BYTES])
async def test_read_in_pieces(hass: HomeAssistant, hass_ws_client, folder: Path, size: int) -> None:
    await add(hass)
    original = font_bytes(size)
    (folder / "f.otf").write_bytes(original)
    client = await hass_ws_client(hass)
    stamp = (await call(client, {"type": "lcars_fonts/list"}))["result"]["fonts"][0]["stamp"]
    data, stamps, pieces = await read_all(client, "f.otf")
    assert data == original
    assert stamps == {stamp}
    assert pieces == -(-size // PIECE_BYTES)


async def test_a_piece_fits_kiosk_satellites_limit(hass: HomeAssistant, hass_ws_client, folder: Path) -> None:
    """Kiosk Satellite refuses results over 32,768 bytes of JSON, so a whole piece must stay under it."""
    await add(hass)
    (folder / "f.otf").write_bytes(font_bytes(PIECE_BYTES * 2))
    client = await hass_ws_client(hass)
    reply = await call(client, {"type": "lcars_fonts/read", "file": "f.otf", "offset": 0})
    assert len(base64.b64decode(reply["result"]["data"])) == PIECE_BYTES
    assert len(json.dumps(reply["result"]).encode()) < 32768


async def test_list_fits_too(hass: HomeAssistant, hass_ws_client, folder: Path) -> None:
    await add(hass)
    name = "A font with a long name, as long as a file name may be in most folders"
    for i in range(MAX_FONTS + 3):
        (folder / f"{name} {i:03}.woff2").write_bytes(font_bytes(64, b"wOF2", seed=i))
    client = await hass_ws_client(hass)
    result = (await call(client, {"type": "lcars_fonts/list"}))["result"]
    assert len(result["fonts"]) == MAX_FONTS
    assert [s["reason"] for s in result["skipped"]] == ["too_many"] * 3
    assert len(json.dumps(result).encode()) < 32768


async def test_past_the_end(hass: HomeAssistant, hass_ws_client, folder: Path) -> None:
    await add(hass)
    (folder / "f.otf").write_bytes(font_bytes(100))
    client = await hass_ws_client(hass)
    reply = await call(client, {"type": "lcars_fonts/read", "file": "f.otf", "offset": 100})
    assert reply["success"] and reply["result"]["data"] == "" and reply["result"]["size"] == 100


@pytest.mark.parametrize(
    "file",
    ["missing.otf", "../configuration.yaml", "../secret.otf", "sub/inner.otf", "notes.txt", "photo.otf",
     "huge.otf", "link.otf", ".hidden.otf", "..", "sub"],
)
async def test_read_only_reads_listed_fonts(hass: HomeAssistant, hass_ws_client, folder: Path, file: str) -> None:
    await add(hass)
    Path(hass.config.path("secret.otf")).write_bytes(font_bytes(100))
    (folder / "sub").mkdir()
    (folder / "sub" / "inner.otf").write_bytes(font_bytes(100))
    (folder / "notes.txt").write_text("hello")
    (folder / "photo.otf").write_bytes(b"\x89PNG1234")
    (folder / "huge.otf").write_bytes(font_bytes(MAX_BYTES + 1))
    (folder / ".hidden.otf").write_bytes(font_bytes(100))
    (folder / "link.otf").symlink_to(hass.config.path("secret.otf"))
    client = await hass_ws_client(hass)
    reply = await call(client, {"type": "lcars_fonts/read", "file": file, "offset": 0})
    assert not reply["success"]
    assert reply["error"]["code"] == "not_found"
    listed = (await call(client, {"type": "lcars_fonts/list"}))["result"]["fonts"]
    assert listed == []


async def test_bad_requests(hass: HomeAssistant, hass_ws_client, folder: Path) -> None:
    await add(hass)
    client = await hass_ws_client(hass)
    for message in ({"type": "lcars_fonts/read"}, {"type": "lcars_fonts/read", "file": ""},
                    {"type": "lcars_fonts/read", "file": "a.otf", "offset": -1},
                    {"type": "lcars_fonts/read", "file": "a.otf", "offset": MAX_BYTES + 1}):
        reply = await call(client, message)
        assert not reply["success"] and reply["error"]["code"] == "invalid_format", message


async def test_any_signed_in_user(
    hass: HomeAssistant, hass_ws_client, hass_read_only_access_token, folder: Path
) -> None:
    """Fonts aren't secret from the household, so a user who isn't an admin, as a kiosk's often is, can read them."""
    await add(hass)
    (folder / "f.otf").write_bytes(font_bytes(500))
    client = await hass_ws_client(hass, hass_read_only_access_token)
    assert (await call(client, {"type": "lcars_fonts/list"}))["result"]["fonts"][0]["file"] == "f.otf"
    data, _, _ = await read_all(client, "f.otf")
    assert data == font_bytes(500)


async def test_unload_keeps_the_fonts(hass: HomeAssistant, folder: Path) -> None:
    entry = await add(hass)
    (folder / "f.otf").write_bytes(font_bytes(500))
    assert await hass.config_entries.async_unload(entry.entry_id)
    assert (folder / "f.otf").is_file()
