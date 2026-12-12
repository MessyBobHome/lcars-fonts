<p align="center"><img src="custom_components/lcars_fonts/brand/logo@2x.png" alt="LCARS Fonts" width="420"></p>

# LCARS Fonts

A small Home Assistant integration that shares the fonts in one folder with [LCARS Voice Skin](https://github.com/MessyBobHome/lcars-voice-skin), so your kiosks can use your own fonts without building anything. Drop a font into the folder and it shows in LCARS's Font picker by name.

> **🤖 AI disclosure:** This integration was developed with substantial help from AI (Anthropic's Claude), which wrote most of the code, documentation and artwork under my direction. Please review it before installing, and report any issues you find.

The fonts stay private. Home Assistant's `www` folder is served to anyone who knows the address, including through Nabu Casa. This folder isn't served on the web at all. Only signed-in Home Assistant users can get the fonts, over Home Assistant's own WebSocket connection, which LCARS already reaches through Kiosk Satellite.

> **⚠️ Only use fonts you have the rights to.** This integration shares them only with your own Home Assistant users, but check that each font's license allows using it this way.

## Requirements

- Home Assistant 2026.10 or newer.
- [LCARS Voice Skin](https://github.com/MessyBobHome/lcars-voice-skin) in [Kiosk Satellite](https://kiosksatellite.com) 2026.12.1 or newer, to use the fonts.

## Installation

### HACS (recommended)

[![Open your Home Assistant instance and open this repository in the Home Assistant Community Store.](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=MessyBobHome&repository=lcars-fonts&category=integration)

1. Use the button above, or in HACS open **⋮ > Custom repositories**, add `https://github.com/MessyBobHome/lcars-fonts` with the type **Integration**, and open it.
2. Choose **Download**, then restart Home Assistant.

### Manual

1. Download the latest release and copy `custom_components/lcars_fonts` into your Home Assistant `config/custom_components` folder. Create `custom_components` next to `configuration.yaml` if it isn't there yet.
2. Restart Home Assistant.

### Set it up

[![Open your Home Assistant instance and start setting up LCARS Fonts.](https://my.home-assistant.io/badges/config_flow_start.svg)](https://my.home-assistant.io/redirect/config_flow_start/?domain=lcars_fonts)

Use the button, or go to **Settings > Devices & services > Add integration** and choose **LCARS Fonts**. There is nothing to configure, and it can only be added once. It makes the `lcars_fonts` folder in your config folder, next to `configuration.yaml`, if it isn't there yet.

## Adding fonts

1. **Open Home Assistant's config folder.** On Home Assistant OS, the [Samba share](https://github.com/home-assistant/addons/tree/master/samba) add-on shows it on your network as `config`, and the File editor and Studio Code Server add-ons open it in the browser. On a Container install, it's the folder you mapped to `/config`.
2. **Copy fonts into `lcars_fonts`.** They can be `.otf`, `.ttf`, `.woff2` or `.woff`, up to 2 MB each, with any names. There's no need to restart anything.
3. **Pick one in LCARS.** In Kiosk Satellite, open **Settings > Plugin Manager > LCARS Voice Skin**, and under **Text**, open the **Font** picker. Your fonts are listed under **From Home Assistant**, named by their file names without the extension: `Helvetica Ultra Compressed.otf` shows as **Helvetica Ultra Compressed**. If they aren't there yet, press **Refresh** in the picker.

To remove a font, delete it from the folder. Removing the integration leaves the folder and its fonts where they are.

### What counts as a font

- Only files directly in `lcars_fonts`, not in folders inside it. Files whose names start with a dot are skipped, and so are links.
- Only names ending in `.otf`, `.ttf`, `.woff2` or `.woff`, in any capitals. Other files, such as notes, are ignored.
- The file must really be a font: it's checked by its first bytes, not its name. A file named like a font that isn't one, or is over 2 MB, is left out and listed with why. When LCARS finds no fonts it can use, its plugin page names those files.
- At most 100 fonts are listed, sorted by name.

## Privacy

It reads files in the `lcars_fonts` folder only when asked, and never writes to them. It reads nothing else, sends nothing anywhere, and adds no entities. Any signed-in Home Assistant user can list and read the fonts, including users who aren't administrators, since a kiosk often signs in as one. Nobody can reach them without signing in.

## For developers

The integration adds two WebSocket commands. Both need a signed-in user, and both answer `not_set_up` while the integration is installed but not added. An install without the integration answers `unknown_command`.

**`lcars_fonts/list`** lists the fonts:

```json
{
  "folder": "lcars_fonts",
  "fonts": [
    {"file": "Helvetica Ultra Compressed.otf", "name": "Helvetica Ultra Compressed", "size": 17234, "stamp": "3f2a9c0b1d7e4a56"}
  ],
  "skipped": [
    {"file": "photo.otf", "reason": "not_a_font"}
  ]
}
```

`stamp` is the first 16 hex digits of the file's SHA-256, so it changes whenever the font does and stays the same when it's only renamed. `reason` is `not_a_font`, `too_big` or `too_many`.

**`lcars_fonts/read`** with `file` (a name from the list) and `offset` (default 0) returns one piece of up to 22,528 bytes, base64 encoded, so each reply stays under 32 KB, Kiosk Satellite's limit for plugins:

```json
{"file": "Helvetica Ultra Compressed.otf", "size": 17234, "stamp": "3f2a9c0b1d7e4a56", "offset": 0, "data": "T1RUTwAL…"}
```

Read from offset 0, adding each piece's length, until you have `size` bytes. If `stamp` changes between pieces, the file changed: start again. A name that isn't a listed font answers `not_found`.

## Development

The tests run in a real Home Assistant with [pytest-homeassistant-custom-component](https://github.com/MatthewFlamm/pytest-homeassistant-custom-component).

```sh
pip install -r requirements_test.txt
pytest
```

The artwork sources are in `art/`. Changes are listed in [CHANGELOG.md](CHANGELOG.md).

## Credits and license

The logo is in the style of LCARS, the Star Trek computer screens created by Michael Okuda, and its lettering is set in [Antonio](https://github.com/googlefonts/antonioFont) (SIL Open Font License).

**Trademarks:** STAR TREK and related marks are trademarks of CBS Studios Inc. This is a fan project, not affiliated with or endorsed by CBS Studios Inc., Paramount, TheLCARS.com, Home Assistant, the Open Home Foundation or Kiosk Satellite.

[Apache-2.0](LICENSE).
