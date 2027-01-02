#!/usr/bin/env python3
"""Static quality checks for the LIFTELY marketing site."""
from __future__ import annotations

from html.parser import HTMLParser
from pathlib import Path
import re
import sys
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
        self.dialogs: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        data = {key: value or "" for key, value in attrs}
        if data.get("id"):
            self.ids.append(data["id"])
        if tag == "img":
            self.images.append(data)
        if tag == "a":
            self.links.append(data)
        if tag == "dialog":
            self.dialogs.append(data.get("id", ""))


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
        if not root.attrib.get("width") or not root.attrib.get("height"):
            fail(f"SVG has no intrinsic dimensions: {src}")

for link in parser.links:
    href = link.get("href", "")
    if link.get("data-lightbox") is not None and not href:
        fail("A lightbox link has no href")

gallery_links = [link for link in parser.links if link.get("data-lightbox") is not None]
if len(gallery_links) != 3:
    fail(f"Expected 3 lightbox links, found {len(gallery_links)}")
if len(parser.dialogs) != 1 or parser.dialogs[0] != "screen-lightbox":
    fail("The accessible screenshot dialog is missing")
if "dialog.showModal()" not in source:
    fail("The screenshot lightbox interaction is missing")
if any(name in source for name in ("liftely-screen-login.webp", "liftely-screen-dashboard.webp", "liftely-screen-workout.webp")):
    fail("The gallery still references legacy WebP screenshots")

print(f"[OK] {len(parser.images)} image(s) checked")
print(f"[OK] {len(gallery_links)} screenshot lightbox links checked")
print("[OK] SVG validity, dimensions, references, dialog and HTML IDs checked")
