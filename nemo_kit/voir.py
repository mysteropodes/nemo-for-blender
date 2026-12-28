"""Les viewers en plus : ce que chacun montre. « V1 », « V2 »… sont des zones comme les autres (zones.py) : elles se rangent, se détachent et se ferment avec elles.
Le cadenas fermé, un viewer reste sur sa compo pendant qu'on en ouvre une autre ; ouvert, il suit la compo ouverte."""
import json
import bpy
from mathutils import Quaternion
from . import vue_prise, vues3d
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
        self.vue, self.tours = "CAMERA", {}             # la vue 3D (vues3d.py), et comment on a tourné chaque vue libre
        self.res, self.couche, self.expo, self.damier, self.reperes = "AUTO", "RGB", 0.0, False, set()      # sa barre du bas
        self.oublie()

    def angle(self):
        return self.tours.get(self.vue) or vues3d.angle(self.vue)

    def vide(self):
        """Le damier et la couche Alpha ont besoin de ce qui est transparent"""
        return self.damier or self.couche == "A"

    def regles(self):
        """Ce qui n'est pas comme au départ, pour l'écrire dans le projet"""
        d = {k: getattr(self, k) for k, v in DEPART.items() if getattr(self, k) != v}
        if self.zoom:
            d["zoom"] = [round(x, 5) for x in (self.zoom, *self.centre)]
        if self.reperes:
            d["reperes"] = sorted(self.reperes)
        if self.tours:
            d["tours"] = {k: [round(x, 5) for x in q] for k, q in self.tours.items()}
        return d

    def regle(self, d):
        for k, v in DEPART.items():
            if type(d.get(k, v)) in {type(v), int if type(v) is float else type(v)}:
                setattr(self, k, d.get(k, v))
        if self.vue not in vues3d.NOMS:
            self.vue = "CAMERA"
        z = d.get("zoom")
        if isinstance(z, list) and len(z) == 3 and z[0] > 0:
            self.zoom, self.centre = max(ZOOMS[0], min(ZOOMS[1], z[0])), (z[1], z[2])
        self.reperes = set(d.get("reperes", ()))
        self.tours = {k: Quaternion(q) for k, q in d.get("tours", {}).items() if vues3d.libre(k) and len(q) == 4}

    def oublie(self):
        self.tex, self.fait, self.fin = None, None, False      # l'image, ce qu'elle montre, et si elle est lissée
        self.vieux, self.calques = True, []            # calques : leurs contours, au moment de l'image


DEPART = {"vue": "CAMERA", "res": "AUTO", "couche": "RGB", "expo": 0.0, "damier": False}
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
    sp.show_region_header = sp.show_region_tool_header = True
    for n in ("toolbar", "ui", "asset_shelf", "hud"):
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
    """Écrit dans le projet quelle compo tient chaque cadenas, et les réglages de chaque barre"""
    E, d = bpy.context.window_manager.windows[0].screen, {}
    for k, v in etat.items():
        s, q = compo(k) if v.tient else None, v.regles()
        if s is not None:
            q["compo"] = s.name
        if q:
            d[k] = q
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
    for k, q in d.items():
        if est(k) and isinstance(q, dict):
            s, v = bpy.data.scenes.get(q.get("compo", "")), viewer(k)
            v.regle(q)
            v.tient = s.session_uid if s is not None else 0


# ---------------------------------------------------------------- le cadrage
def vu(r):
    """Ce qu'on voit du viewer entre ses deux barres : (x du milieu, y du milieu, largeur, hauteur)"""
    a = next((a for a in r.id_data.areas if any(q == r for q in a.regions)), None)
    x0, y0, x1, y1 = vue_prise.libre(a) if a else (0, 0, r.width, r.height)
    return (x0 + x1) / 2, (y0 + y1) / 2, x1 - x0, y1 - y0


def echelle(v, s, r):
    """Pixels de l'écran pour un point de la compo"""
    if v.zoom:
        return v.zoom
    m, x, (_x, _y, w, h) = 2 * MARGE * bpy.context.preferences.system.ui_scale, s.render, vu(r)
    return max(ZOOMS[0], min((w - m) / x.resolution_x, (h - m) / x.resolution_y))


def cadre(v, s, r):
    """La compo dans le viewer, en pixels entiers : (x, y, largeur, hauteur)"""
    k, x = echelle(v, s, r), s.render
    w, h = max(4, round(x.resolution_x * k)), max(4, round(x.resolution_y * k))
    cx, cy = v.centre if v.zoom else (0, 0)
    mx, my, _w, _h = vu(r)
    return round(mx - w / 2 + cx), round(my - h / 2 + cy), w, h


def zoome(v, s, r, z, x=None, y=None):
    """Change le zoom ; le point (x, y) de l'écran ne bouge pas"""
    mx, my, _w, _h = vu(r)
    x, y = mx if x is None else x, my if y is None else y
    k, z = echelle(v, s, r), max(ZOOMS[0], min(ZOOMS[1], z))
    cx, cy = v.centre if v.zoom else (0, 0)
    dx, dy = x - mx, y - my
    v.zoom, v.centre = z, (dx - (dx - cx) * z / k, dy - (dy - cy) * z / k)


def taille(v, s, r, pas):
    """La taille à laquelle calculer : celle de l'écran, au plus celle de la compo. Une vue 3D remplit tout le viewer : la scène dépasse du cadre"""
    if v.vue != "CAMERA":
        return max(8, r.width // pas), max(8, r.height // pas)
    x, k = s.render, min(1.0, echelle(v, s, r)) / pas
    return max(8, round(x.resolution_x * k)), max(8, round(x.resolution_y * k))


def regard(v, s, r):
    """(vue, projection) d'une vue 3D dans ce viewer ; None : la caméra de la compo"""
    if v.vue == "CAMERA":
        return None
    x, (cx, cy), (mx, my, _w, _h) = s.render, v.centre if v.zoom else (0, 0), vu(r)
    return vues3d.regard(v.vue, v.angle(), echelle(v, s, r), max(x.resolution_x, x.resolution_y), cx + mx - r.width / 2, cy + my - r.height / 2, (r.width, r.height))
