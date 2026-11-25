# orvyx/editor/sprited/exporter.py
from __future__ import annotations
import math
from pathlib import Path
from PIL import Image
import pygifsicle


def _flatten_frame(frame, width: int, height: int) -> Image.Image:
    """Aplati toutes les layers visibles d'une frame en une image RGBA."""
    result = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    for layer in frame.layers:
        if not layer.visible:
            continue
        layer_img = Image.fromarray(layer.pixels, "RGBA")
        if layer.opacity < 1.0:
            r, g, b, a = layer_img.split()
            a = a.point(lambda x: int(x * layer.opacity))
            layer_img = Image.merge("RGBA", (r, g, b, a))
        result = Image.alpha_composite(result, layer_img)
    return result


def _qimage_to_pil(qimg) -> Image.Image:
    """Convertit un QImage RGBA en PIL Image."""
    from PySide6.QtGui import QImage
    qimg = qimg.convertToFormat(QImage.Format.Format_RGBA8888)
    ptr = qimg.bits()
    ptr.setsize(qimg.sizeInBytes())
    return Image.frombytes("RGBA", (qimg.width(), qimg.height()), bytes(ptr))

def export_gif(doc, path: str | Path, loop: int = 0) -> None:
    path = Path(path)
    fps = doc.frame_rate if doc.frame_rate > 0 else 12
    duration_ms = max(10, round(1000 / fps))

    frames: list[Image.Image] = []
    for i in range(doc.frame_count):
        frames.append(_qimage_to_pil(doc.composite(i)))

    if not frames:
        raise ValueError("Aucune frame à exporter.")

    tmp_path = path.with_suffix(".tmp.gif")
    frames[0].save(
        tmp_path,
        format="GIF",
        save_all=True,
        append_images=frames[1:],
        duration=duration_ms,
        loop=loop,
        disposal=2,
        optimize=False,
    )
    pygifsicle.optimize(str(tmp_path), str(path), options=["--optimize=3", "--colors=256"])
    tmp_path.unlink(missing_ok=True)

def export_spritesheet(
    doc,
    path: str | Path,
    layout: str = "horizontal",
    columns: int | None = None,
) -> tuple[int, int]:
    path = Path(path)
    w, h = doc.width, doc.height
    n = doc.frame_count

    if n == 0:
        raise ValueError("Aucune frame à exporter.")

    if layout == "horizontal":
        cols, rows = n, 1
    else:
        cols = columns if columns and columns > 0 else math.ceil(math.sqrt(n))
        rows = math.ceil(n / cols)

    sheet = Image.new("RGBA", (cols * w, rows * h), (0, 0, 0, 0))
    for i in range(n):
        img = _qimage_to_pil(doc.composite(i))
        col = i % cols
        row = i // cols
        sheet.paste(img, (col * w, row * h))

    sheet.save(str(path), format="PNG", optimize=True)
    return cols, rows