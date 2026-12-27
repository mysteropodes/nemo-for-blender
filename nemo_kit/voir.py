"""Les viewers en plus : ce que chacun montre. « V1 », « V2 »… sont des zones comme les autres (zones.py) : elles se rangent, se détachent et se ferment avec elles.
Le cadenas fermé, un viewer reste sur sa compo pendant qu'on en ouvre une autre ; ouvert, il suit la compo ouverte."""
import json
import bpy
from .reperes import backstage, in_comp

SIGNE = 4217                                            # écrit dans un réglage de la zone qui ne sert à rien d'autre : elle garde ainsi son nom dans le projet, même après une annulation
CLE = "ak_viewers"                                      # sur l'écran principal : {viewer: compo tenue par son cadenas}
MAX = 6
MARGE = 14                                              # autour de la compo entière, en points d'interface
ZOOMS = .02, 32.0


class Viewer:
    def __init__(self):
        self.tient = 0                                  # la compo du cadenas (son numéro dans cette séance), 0 : cadenas ouvert
        self.zoom, self.centre = None, (0.0, 0.0)       # None : la compo entière ; sinon pixels de l'écran pour un point de la compo, et le décalage de son milieu
        self.oublie()

    def oublie(self):
        self.tex, self.fait, self.fin = None, None, False      # l'image, ce qu'elle montre, et si elle est lissée
        self.vieux = True


etat = {}


# ---------------------------------------------------------------- les zones
def est(k):
    """Ce nom est-il celui d'un viewer en plus ?"""
    return k[:1] == "V" and k[1:].isdigit()


def nom_de(a):
    """Le nom du viewer que montre cette zone, ou « »"""
    if a is None or a.type != "IMAGE_EDITOR":
        return ""
    s, n = a.spaces.active.uv_editor.custom_grid_subdivisions
    return f"V{n}" if s == SIGNE else ""


def habille(a, k):
    a.ui_type = "IMAGE_EDITOR"
    sp = a.spaces.active
    sp.uv_editor.custom_grid_subdivisions = SIGNE, int(k[1:])
    sp.image, sp.mode = None, "VIEW"
    sp.show_region_header = True
    for n in ("toolbar", "ui", "tool_header", "asset_shelf", "hud"):
        if getattr(sp, "show_region_" + n, False):
            setattr(sp, "show_region_" + n, False)


def zones():
    """(nom, fenêtre, aire, région) des viewers ouverts"""
    for w in bpy.context.window_manager.windows:
        for a in w.screen.areas:
            k = nom_de(a)
            r = k and next((r for r in a.regions if r.type == "WINDOW"), None)
            if r and r.width > 8 and r.height > 8:
                yield k, w, a, r


def libre(pris):
    return next((f"V{i}" for i in range(1, MAX + 1) if f"V{i}" not in pris), None)


# ---------------------------------------------------------------- ce qu'ils montrent
def viewer(k):
    if k not in etat:
        etat[k] = Viewer()
    return etat[k]


def ouverte():
    """La compo ouverte, ou None ailleurs que dans une compo"""
    s = bpy.context.window_manager.windows[0].scene
    return s if in_comp(s) and not backstage(s) else None


def compos():
    return [s for s in bpy.data.scenes if s.get("ak_compo") and not backstage(s)]


def compo(k):
    v = viewer(k)
    return next((s for s in bpy.data.scenes if s.session_uid == v.tient), None) if v.tient else ouverte()


def tient(k, s):
    """Ferme le cadenas sur cette compo ; None : l'ouvre"""
    v = viewer(k)
    v.tient, v.vieux = s.session_uid if s else 0, True
    note()


def note():
    """Écrit dans le projet quelle compo tient chaque cadenas"""
    E, d = bpy.context.window_manager.windows[0].screen, {k: s.name for k, v in etat.items() if v.tient and (s := compo(k))}
    t = json.dumps(d, sort_keys=True) if d else ""
    if E.get(CLE, "") != t:
        if t:
            E[CLE] = t
        else:
            del E[CLE]


def relit():
    """Un projet s'ouvre : chaque cadenas retrouve sa compo"""
    etat.clear()
    try:
        d = json.loads(bpy.context.window_manager.windows[0].screen.get(CLE, "") or "{}")
    except (ValueError, IndexError, TypeError):
        d = {}
    for k, n in d.items():
        s = bpy.data.scenes.get(n)
        if est(k) and s is not None:
            viewer(k).tient = s.session_uid


# ---------------------------------------------------------------- le cadrage
def echelle(v, s, r):
    """Pixels de l'écran pour un point de la compo"""
    if v.zoom:
        return v.zoom
    m, x = 2 * MARGE * bpy.context.preferences.system.ui_scale, s.render
    return max(ZOOMS[0], min((r.width - m) / x.resolution_x, (r.height - m) / x.resolution_y))


def cadre(v, s, r):
    """La compo dans le viewer, en pixels entiers : (x, y, largeur, hauteur)"""
    k, x = echelle(v, s, r), s.render
    w, h = max(4, round(x.resolution_x * k)), max(4, round(x.resolution_y * k))
    cx, cy = v.centre if v.zoom else (0, 0)
    return round((r.width - w) / 2 + cx), round((r.height - h) / 2 + cy), w, h


def zoome(v, s, r, z, x=None, y=None):
    """Change le zoom ; le point (x, y) de l'écran ne bouge pas"""
    x, y = r.width / 2 if x is None else x, r.height / 2 if y is None else y
    k, z = echelle(v, s, r), max(ZOOMS[0], min(ZOOMS[1], z))
    cx, cy = v.centre if v.zoom else (0, 0)
    dx, dy = x - r.width / 2, y - r.height / 2
    v.zoom, v.centre = z, (dx - (dx - cx) * z / k, dy - (dy - cy) * z / k)


def taille(v, s, r, pas):
    """La taille à laquelle calculer : celle de l'écran, au plus celle de la compo"""
    x, k = s.render, min(1.0, echelle(v, s, r)) / pas
    return max(8, round(x.resolution_x * k)), max(8, round(x.resolution_y * k))
