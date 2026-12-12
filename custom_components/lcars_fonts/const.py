"""Constants for LCARS Fonts."""

DOMAIN = "lcars_fonts"

# The folder in the Home Assistant config folder that fonts are read from.
FOLDER = "lcars_fonts"

# File names that count as fonts, in lower case.
EXTENSIONS = (".otf", ".ttf", ".woff2", ".woff")

# A font bigger than this is left out, so a wrong file can't fill a display.
MAX_BYTES = 2 * 1024 * 1024

# At most this many fonts are listed, so the list fits in one small reply.
MAX_FONTS = 100

# Bytes per read: base64 makes this 30,040 characters, so a piece fits in a 32 KB reply with room to spare.
PIECE_BYTES = 22528

# The first four bytes of TrueType, OpenType (CFF), Apple TrueType, WOFF and WOFF2 fonts.
FONT_TAGS = (b"\x00\x01\x00\x00", b"OTTO", b"true", b"wOFF", b"wOF2")
