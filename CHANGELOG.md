# Changelog

## 1.0.0

- The `lcars_fonts` folder in the Home Assistant config folder, made when the integration is added.
- `lcars_fonts/list` and `lcars_fonts/read` WebSocket commands for signed-in users: the fonts in the folder, by name, and each font in pieces that fit Kiosk Satellite's 32 KB replies.
- Only real fonts up to 2 MB are listed and read, checked by their first bytes. Files left out are listed with why.
