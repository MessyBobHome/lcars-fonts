"""The fonts folder: what is in it, and reading a font a piece at a time. Blocking; run in the executor."""

from __future__ import annotations

import hashlib
import os
from dataclasses import dataclass
from pathlib import Path

from .const import EXTENSIONS, FONT_TAGS, MAX_BYTES, MAX_FONTS, PIECE_BYTES


@dataclass(frozen=True)
class Font:
    """A font in the folder."""

    file: str
    name: str
    size: int
    stamp: str

    def as_dict(self) -> dict[str, object]:
        """What the list command sends for it."""
        return {"file": self.file, "name": self.name, "size": self.size, "stamp": self.stamp}


class FontFolder:
    """One folder of fonts. Hashes are kept until a file changes, so listing again is cheap."""

    def __init__(self, path: Path) -> None:
        self.path = path
        self._stamps: dict[str, tuple[int, int, str]] = {}

    def make(self) -> None:
        """Create the folder if it isn't there yet."""
        self.path.mkdir(parents=True, exist_ok=True)

    def scan(self) -> tuple[list[Font], list[dict[str, str]]]:
        """The fonts, sorted by name, and the files left out with why: too_big, not_a_font or too_many."""
        fonts: list[Font] = []
        skipped: list[dict[str, str]] = []
        try:
            entries = sorted(os.scandir(self.path), key=lambda e: (e.name.casefold(), e.name))
        except FileNotFoundError:
            return fonts, skipped
        seen: set[str] = set()
        for entry in entries:
            if not _named_like_font(entry.name) or not entry.is_file(follow_symlinks=False):
                continue
            seen.add(entry.name)
            stat = entry.stat(follow_symlinks=False)
            if stat.st_size > MAX_BYTES:
                skipped.append({"file": entry.name, "reason": "too_big"})
                continue
            stamp = self._stamp(entry.name, stat.st_size, stat.st_mtime_ns)
            if stamp is None:
                skipped.append({"file": entry.name, "reason": "not_a_font"})
                continue
            if len(fonts) >= MAX_FONTS:
                skipped.append({"file": entry.name, "reason": "too_many"})
                continue
            fonts.append(Font(entry.name, _display_name(entry.name), stat.st_size, stamp))
        for gone in set(self._stamps) - seen:
            self._stamps.pop(gone, None)
        return fonts, skipped

    def read(self, file: str, offset: int) -> tuple[Font, bytes] | None:
        """A piece of a listed font from offset, or None if it isn't one."""
        if not _named_like_font(file) or "/" in file or "\\" in file or file in (".", ".."):
            return None
        target = self.path / file
        try:
            if target.is_symlink() or not target.is_file():
                return None
            with target.open("rb") as handle:
                stat = os.fstat(handle.fileno())
                if stat.st_size > MAX_BYTES:
                    return None
                stamp = self._stamp(file, stat.st_size, stat.st_mtime_ns)
                if stamp is None:
                    return None
                handle.seek(offset)
                piece = handle.read(PIECE_BYTES)
        except OSError:
            return None
        return Font(file, _display_name(file), stat.st_size, stamp), piece

    def _stamp(self, file: str, size: int, mtime_ns: int) -> str | None:
        """A short hash of the file's contents, or None if it doesn't start like a font."""
        known = self._stamps.get(file)
        if known and known[0] == size and known[1] == mtime_ns:
            return known[2]
        try:
            data = (self.path / file).read_bytes()
        except OSError:
            return None
        if len(data) > MAX_BYTES or data[:4] not in FONT_TAGS:
            self._stamps.pop(file, None)
            return None
        stamp = hashlib.sha256(data).hexdigest()[:16]
        self._stamps[file] = (size, mtime_ns, stamp)
        return stamp


def _named_like_font(file: str) -> bool:
    return not file.startswith(".") and file.lower().endswith(EXTENSIONS)


def _display_name(file: str) -> str:
    """The file name without its extension, such as Helvetica Ultra Compressed."""
    return file.rsplit(".", 1)[0].strip() or file
