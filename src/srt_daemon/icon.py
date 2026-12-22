"""The application icon: one drawing shared by the tray, the windows and the EXE.

The artwork lives in :func:`draw_icon`.  Windows needs a real ``.ico`` file for
the title bar and for the executable, so ``assets/app.ico`` is generated from
that drawing and checked in.  After changing the artwork, regenerate it with:

    python -m src.srt_daemon.icon
"""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Any

#: In the packaged app this resolves inside ``_internal`` (see srt_daemon.spec).
ICON_PATH = Path(__file__).resolve().parent / "assets" / "app.ico"

#: Title bar (16-24), taskbar (24-48) and Explorer (up to 256) at common DPIs.
ICON_SIZES = (16, 20, 24, 32, 40, 48, 64, 128, 256)

_GRID = 64  # the artwork is defined on a 64x64 grid
_OVERSAMPLE = 8
_APP_USER_MODEL_ID = "srt-daemon-gui"


def draw_icon(size: int = 64) -> Any:
    """Draw the subtitle badge at ``size`` pixels with smooth edges."""
    from PIL import Image, ImageDraw

    canvas = size * _OVERSAMPLE
    scale = canvas / _GRID
    image = Image.new("RGBA", (canvas, canvas), (0, 0, 0, 0))
    draw = ImageDraw.Draw(image)

    def bar(left: int, top: int, right: int, bottom: int, radius: int, fill: str) -> None:
        # Pillow includes the right/bottom pixel, hence the -1.
        box = (left * scale, top * scale, right * scale - 1, bottom * scale - 1)
        draw.rounded_rectangle(box, radius=radius * scale, fill=fill)

    bar(4, 4, 61, 61, 14, "#1f2937")
    bar(13, 21, 52, 30, 4, "#22c55e")
    bar(13, 36, 42, 45, 4, "#9ca3af")
    return image.resize((size, size), Image.Resampling.LANCZOS)


def write_ico(path: Path = ICON_PATH) -> Path:
    """Write the multi-size ``.ico``, drawing each size instead of rescaling."""
    images = [draw_icon(size) for size in ICON_SIZES]
    path.parent.mkdir(parents=True, exist_ok=True)
    images[-1].save(
        path,
        format="ICO",
        sizes=[(size, size) for size in ICON_SIZES],
        append_images=images[:-1],
    )
    return path


def apply_window_icon(root: Any) -> None:
    """Use the application icon for ``root`` and every dialog it opens.

    Must run before the main loop: customtkinter installs its own title-bar
    icon 200 ms after start unless ``iconbitmap`` was already called.
    """
    if sys.platform != "win32":
        return
    try:
        root.iconbitmap(str(ICON_PATH))
        root.iconbitmap(default=str(ICON_PATH))
    except Exception:  # noqa: BLE001 - cosmetic only
        pass


def use_own_taskbar_icon() -> None:
    """Show our icon, not python.exe's, on the taskbar in a source checkout.

    Skipped in the packaged app: the EXE carries the icon itself, and an
    explicit ID would separate the window from a pinned shortcut.
    Call before the first window is created.
    """
    if sys.platform != "win32" or getattr(sys, "frozen", False):
        return
    try:
        import ctypes

        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(
            _APP_USER_MODEL_ID
        )
    except Exception:  # noqa: BLE001 - cosmetic only
        pass


if __name__ == "__main__":
    print(write_ico())
