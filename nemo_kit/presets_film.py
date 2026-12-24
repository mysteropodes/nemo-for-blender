"""La vignette animée d'un préréglage : douze petites images rendues d'une compo, réunies dans une planche de quatre sur trois"""
import contextlib
import os
import tempfile
import bpy
import numpy as np
from .comp import get_background

COLS, ROWS, N, W, H = 4, 3, 12, 160, 90


@contextlib.contextmanager
def small(s):
    """Des réglages de rendu tout petits, le temps de filmer"""
    r, im, e = s.render, s.render.image_settings, s.eevee
    asked = ((r, "resolution_percentage", 100), (r, "resolution_x", None), (r, "resolution_y", None), (r, "filepath", ""), (r, "use_motion_blur", False), (r, "film_transparent", False), (r, "use_compositing", False),
             (r, "use_sequencer", False), (r, "use_border", False), (e, "taa_render_samples", 8), (im, "media_type", "IMAGE"), (im, "file_format", "PNG"), (im, "color_mode", "RGB"), (im, "color_depth", "8"))
    was, now = [(x, k, getattr(x, k)) for x, k, _v in asked if hasattr(x, k)], s.frame_current
    z = min(W / r.resolution_x, H / r.resolution_y)
    size = max(4, round(r.resolution_x * z)), max(4, round(r.resolution_y * z))
    try:
        for x, k, v in asked:
            if v is not None and hasattr(x, k):
                setattr(x, k, v)
        r.resolution_x, r.resolution_y = size
        yield size
    finally:
        for x, k, v in was:
            setattr(x, k, v)
        s.frame_set(now)


def shoot(s, a, b):
    """Douze images de la compo, de l'image a à l'image b → (planche, l'image la plus remplie)"""
    ground = np.array([*[c ** (1 / 2.2) for c in get_background(s)[:3]], 1.0], np.float32)
    sheet, full = np.empty((ROWS * H, COLS * W, 4), np.float32), []
    sheet[:] = ground
    with small(s) as (w, h), tempfile.TemporaryDirectory(prefix="nemokit_vignette_") as d:
        for n in range(N):
            s.frame_set(round(a + (b - a) * n / (N - 1)))
            s.render.filepath = os.path.join(d, f"{n}.png")
            bpy.ops.render.render(write_still=True, scene=s.name)
            i = bpy.data.images.load(s.render.filepath)
            A = np.empty(w * h * 4, np.float32)
            i.pixels.foreach_get(A)
            bpy.data.images.remove(i)
            A = A.reshape(h, w, 4)
            x, y = n % COLS * W + (W - w) // 2, (ROWS - 1 - n // COLS) * H + (H - h) // 2
            sheet[y:y + h, x:x + w] = A
            full.append(int((np.abs(A[..., :3] - A[0, 0, :3]).max(axis=2) > .04).sum()))
    top = max(full)
    return sheet, max(n for n in range(N) if full[n] >= top * .97)      # presque aussi pleine, et la plus tardive : l'animation y est posée


def keep(sheet, to):
    """Écrit la planche"""
    i = bpy.data.images.new("ak_planche", COLS * W, ROWS * H, alpha=False)
    try:
        i.pixels.foreach_set(sheet.ravel())
        i.file_format = "WEBP"
        i.save(filepath=to, quality=82)
    finally:
        bpy.data.images.remove(i)
