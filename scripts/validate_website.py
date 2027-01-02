#!/usr/bin/env python3
"""Static quality checks for the LIFTELY marketing site."""
from __future__ import annotations

from html.parser import HTMLParser
from pathlib import Path
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
SITE = ROOT / "website"
INDEX = SITE / "index.html"


class SiteParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.ids: list[str] = []
        self.images: list[dict[str, str]] = []
        self.links: list[dict[str, str]] = []
        self.buttons: list[dict[str, str]] = []
        self.dialogs: list[str] = []
        self.videos: list[dict[str, str]] = []
        self.gallery_pairs: list[tuple[str, str]] = []
        self._active_gallery_button: dict[str, str] | None = None

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        data = {key: value or "" for key, value in attrs}
        if data.get("id"):
            self.ids.append(data["id"])
        if tag == "img":
            self.images.append(data)
            if self._active_gallery_button is not None:
                self.gallery_pairs.append((self._active_gallery_button.get("data-lightbox-src", ""), data.get("src", "")))
        if tag == "a":
            self.links.append(data)
        if tag == "button":
            self.buttons.append(data)
            if data.get("data-lightbox-src"):
                self._active_gallery_button = data
        if tag == "dialog":
            self.dialogs.append(data.get("id", ""))
        if tag == "video":
            self.videos.append(data)

    def handle_endtag(self, tag: str) -> None:
        if tag == "button":
            self._active_gallery_button = None


def fail(message: str) -> None:
    print(f"[FAIL] {message}")
    raise SystemExit(1)


if not INDEX.is_file():
    fail("website/index.html is missing")

source = INDEX.read_text(encoding="utf-8")
parser = SiteParser()
parser.feed(source)

duplicates = sorted({item for item in parser.ids if parser.ids.count(item) > 1})
if duplicates:
    fail(f"Duplicate HTML id(s): {', '.join(duplicates)}")

for image in parser.images:
    src = image.get("src", "")
    if not src or src.startswith(("https://", "http://", "data:")):
        continue
    target = (SITE / src).resolve()
    if not target.is_relative_to(SITE.resolve()) or not target.is_file():
        fail(f"Broken image reference: {src}")
    if target.suffix.lower() == ".svg":
        try:
            root = ET.parse(target).getroot()
        except ET.ParseError as error:
            fail(f"Invalid SVG {src}: {error}")
        if not root.attrib.get("viewBox"):
            fail(f"SVG has no viewBox: {src}")
        if root.attrib.get("width") != "1080" or root.attrib.get("height") != "1920":
            fail(f"Unexpected SVG dimensions: {src}")

gallery_buttons = [button for button in parser.buttons if button.get("data-lightbox-src")]
if len(gallery_buttons) != 3:
    fail(f"Expected 3 screenshot lightbox buttons, found {len(gallery_buttons)}")
if len(parser.dialogs) != 1 or parser.dialogs[0] != "screen-lightbox":
    fail("The accessible screenshot dialog is missing")
if "dialog.showModal()" not in source or "data-lightbox-src" not in source:
    fail("The screenshot lightbox interaction is missing")
if 'id="mobile-nav-toggle"' not in source or 'id="mobile-nav"' not in source or 'aria-expanded="false"' not in source:
    fail("The accessible mobile navigation is missing")
if "closeMenu" not in source or "event.key === 'Escape'" not in source:
    fail("The mobile navigation close handlers are missing")
if "/* Mobile navigation */" not in source:
    fail("The mobile navigation responsive styles are missing")
if False:
    fail("The screenshot lightbox interaction is missing")
if any(name in source for name in ("liftely-screen-login.webp", "liftely-screen-dashboard.webp", "liftely-screen-workout.webp")):
    fail("The gallery still references legacy WebP screenshots")
if any(source_path != image_path for source_path, image_path in parser.gallery_pairs):
    fail("A screenshot lightbox button does not match its image source")
if len(parser.videos) != 1 or not all(key in parser.videos[0] for key in ("autoplay", "muted", "loop", "playsinline", "controls")):
    fail("The hero video must have autoplay, muted, loop, playsinline and manual controls")

print(f"[OK] {len(parser.images)} image(s) checked")
print(f"[OK] {len(gallery_buttons)} screenshot lightbox buttons checked")
print("[OK] SVG validity, dimensions, references, dialog, video and HTML IDs checked")
