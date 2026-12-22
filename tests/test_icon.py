"""The tray, the windows and the EXE must all show the same icon."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

pytest.importorskip("PIL")

from PIL import Image, ImageChops  # noqa: E402

from src.srt_daemon.icon import ICON_PATH, ICON_SIZES, apply_window_icon, draw_icon  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]


def test_artwork_colours() -> None:
    image = draw_icon(64)
    assert image.size == (64, 64)
    assert image.getpixel((0, 0))[3] == 0  # transparent corner
    assert image.getpixel((32, 12)) == (0x1F, 0x29, 0x37, 255)
    assert image.getpixel((32, 25)) == (0x22, 0xC5, 0x5E, 255)
    assert image.getpixel((26, 40)) == (0x9C, 0xA3, 0xAF, 255)


@pytest.mark.parametrize("size", ICON_SIZES)
def test_checked_in_ico_matches_the_drawing(size: int) -> None:
    """Fails when the artwork changed but app.ico was not regenerated."""
    with Image.open(ICON_PATH) as ico:
        assert ico.info["sizes"] == {(s, s) for s in ICON_SIZES}
        frame = ico.ico.getimage((size, size)).convert("RGBA")
    difference = ImageChops.difference(frame, draw_icon(size))
    # A small tolerance: resampling may differ slightly between Pillow versions.
    assert max(high for _, high in difference.getextrema()) <= 8


def test_spec_embeds_and_ships_the_icon() -> None:
    spec = (ROOT / "srt_daemon.spec").read_text(encoding="utf-8")
    assert 'icon="src/srt_daemon/assets/app.ico"' in spec
    assert '("src/srt_daemon/assets/app.ico", "src/srt_daemon/assets")' in spec


@pytest.mark.skipif(sys.platform != "win32", reason="Windows title bar only")
def test_window_icon_covers_root_and_dialogs() -> None:
    calls: list[tuple[tuple, dict]] = []

    class FakeRoot:
        def iconbitmap(self, *args, **kwargs) -> None:
            calls.append((args, kwargs))

    apply_window_icon(FakeRoot())
    assert calls == [((str(ICON_PATH),), {}), ((), {"default": str(ICON_PATH)})]
