"""Petites pièces de l'export SVG : listes d'effets, nombres, couleurs, cadres."""
import re
import numpy as np
from . import fx_table, svg_trace as tr
from .shapes2d import to_linear

FLAT = {"fill", "invert", "tint", "hue", "bright", "levels", "curves", "expo", "postcol", "seuil", "tri", "bw", "vib", "swap"}      # changent une couleur unie en une autre
SHAPE = {"forme", "camembert", "angles", "boole", "corner", "offset", "pucker", "zigzag", "turb", "wave", "twirl", "bulge", "pin", "rope", "repeat", "cloneur", "effector", "echo", "texte", "chemin", "vertical", "mask", "warp", "bezier", "bend", "polar", "choke"}
STILL = fx_table.CONTROL | {"follow", "poster", "turn"}       # déjà comptés dans la place du calque, ou dans l'image courante
BLEND = {k: k.lower().replace("_", "-") for k in "MULTIPLY SCREEN OVERLAY DARKEN LIGHTEN COLOR_DODGE COLOR_BURN HARD_LIGHT SOFT_LIGHT DIFFERENCE EXCLUSION HUE SATURATION COLOR LUMINOSITY".split()}
HEAD = '<?xml version="1.0" encoding="UTF-8"?>\n'
num, S255 = tr.num, lambda c: "#" + "".join(f"{round(min(max(v, 0), 1) * 255):02x}" for v in c[:3])


def nth(name):
    """Le rang de l'effet qui a fait cette matière : « AK Contour 2 v16 » → 2. Son mot dépend de la langue où le fichier est né, pas son rang"""
    m = re.match(r"AK .+ (\d+) v\d", name or "")
    return int(m[1]) if m else 0


def lin(v):
    """Valeurs d'écran → lumière"""
    v = np.asarray(v, float)
    return np.where(v <= .04045, v / 12.92, ((np.maximum(v, 0) + .055) / 1.055) ** 2.4)


def disp(v):
    v = np.asarray(v, float)
    return np.where(v <= .0031308, v * 12.92, 1.055 * np.maximum(v, 1e-9) ** (1 / 2.4) - .055)


def luma(c):
    """Clarté d'une couleur sRVB, comme la jugent les caches (mattes.luma)"""
    r, g, b = to_linear(c[:3])
    return min(1.0, max(0.0, .2126 * r + .7152 * g + .0722 * b) ** (1 / 2.2))


def span(L):
    """Le plus petit cadre qui les contient tous"""
    L = [b for b in L if b]
    return (min(b[0] for b in L), min(b[1] for b in L), max(b[2] for b in L), max(b[3] for b in L)) if L else None


def group(inner, **k):
    a = "".join(f' {n.replace("_", "-")}="{v}"' for n, v in k.items() if v not in (None, ""))
    return f"<g{a}>{inner}</g>" if a else inner
