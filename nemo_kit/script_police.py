"""La police et la mise en page d'un texte, dites par un script comme dans After : la taille est celle du corps.
Blender, lui, compte la hauteur entière du dessin des lettres, qui change d'une police à l'autre : 100 points d'Arial y font 128. Les textes déjà posés ne bougent pas, seul ce que lit ou écrit un script est converti."""
import struct
import bpy
from . import sysfonts
from .aplats import flat_color
from .comp import PX
from .script_reperes import note, paint

LIVREE = 1.069                                          # la police livrée avec Blender n'a pas de fichier à lire : ses capitales, mesurées
_lues = {}


def _lue(f):
    """(cadre / cadratin, nom sans espace) de cette police"""
    if f is None or f.filepath == "<builtin>":
        return LIVREE, f.name if f else ""
    chemin = bpy.path.abspath(f.filepath, library=f.library)
    cle = chemin, f.packed_file.size if f.packed_file else 0
    if cle not in _lues:
        try:
            q = sysfonts.sfnt(bytes(f.packed_file.data) if f.packed_file else chemin)
        except (OSError, struct.error, KeyError, ValueError, IndexError):
            q = None
        _lues[cle] = (q[2] or 1.2, q[3] or f.name) if q else (1.2, f.name)
    return _lues[cle]


def _trouve(nom):
    """La police de ce nom : déjà dans le projet, ou installée sur la machine"""
    k = sysfonts.key(nom)
    f = next((f for f in bpy.data.fonts if nom == f.name or k == sysfonts.key(_lue(f)[1])), None)
    q = None if f or not k else sysfonts.find(nom)
    if q and q[2]:
        try:
            return bpy.data.fonts.load(q[0], check_existing=True)
        except RuntimeError:
            return None
    return f


def texte(o, op, _calque=0, n="", v=None):
    d = o.data
    r, nom = _lue(d.font)
    if op == "font":
        return {"fontSize": d.size * PX / r, "font": nom, "fillColor": [round(c, 5) for c in flat_color(o)[:3]], "tracking": (d.space_character - 1) * 500 * r, "leading": d.space_line * d.size * PX, "justification": d.align_x}
    if n == "fontSize":
        d.size = float(v) * r / PX
    elif n == "fillColor":
        paint(o, v)
    elif n == "tracking":
        d.space_character = 1 + float(v) / 500 / r
    elif n == "leading":
        d.space_line = float(v) / PX / d.size
    elif n == "justification":
        d.align_x = v
    elif n == "font":
        f = _trouve(v)
        if f is None:
            note(f"police {v}")
        elif f != d.font:                               # le corps et l'approche restent ceux que le script a dits
            k = _lue(f)[0] / r
            d.font, d.size, d.space_character = f, d.size * k, 1 + (d.space_character - 1) / k
    return None
