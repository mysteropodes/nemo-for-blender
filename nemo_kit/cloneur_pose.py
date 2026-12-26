"""Pose les réglages du Duplicateur animé sur un calque, à la mesure de son dessin : des copies qui ne se couvrent pas dès le premier clic."""
from . import cloneur_table as table
from .comp import PX, pixels
from .fx_cadre import frame
from .fx_noeuds import image_node
from .fx_pile import path, prop
from .reperes import T, scenes

SPREAD = {"pas_z", "haut3", "hz", "vz", "wz", "x", "y", "pas_y", "rayon", "pas_r", "hpos", "vx", "vy", "wy", "wlong"}      # des pixels de la compo
AIR = 1.25                                              # l'écart de départ, en largeurs de dessin


def size(o):
    """→ (largeur, hauteur) du dessin en pixels du calque, et combien ils valent de pixels de la compo"""
    x0, y0, x1, y1 = frame(o)
    k = o.matrix_world.to_scale()
    return max((x1 - x0) * PX, 1.0), max((y1 - y0) * PX, 1.0), max(abs(k.x), abs(k.y), 1e-3)


def start(o, i):
    """À la pose : un dessin trop grand pour tenir six fois est réduit, et les écarts partent de sa taille"""
    w, h, k = size(o)
    s = next(iter(scenes(o)), None)
    W, H = pixels(s) if s else (1920, 1080)
    ech = min(1.0, W * .8 / (6 * AIR * w * k), H * .8 / (4 * AIR * h * k))
    P = {"ech": ech * 100, "x": w * ech * AIR, "pas_y": h * ech * AIR, "rayon": H * .3 / k, "pas_r": max(w, h) * ech * AIR, "wlong": W * .35 / k, "pas_z": w * ech * AIR, "haut3": H * .7 / k}
    for key, v in P.items():
        o[prop(i, key)] = float(round(v))


def model(o, i, name, s):
    """Pose un modèle : ce qu'il ne dit pas revient au départ. Les réglages qui ont des clés et les calques choisis restent"""
    P = table.MODELS[name]
    w, h, k = size(o)
    to, photo = pixels(s)[1] / 1080, image_node(o) is not None
    keyed = {c.data_path for c in T().curves_of(o)}
    for q in table.PARAMS:
        if q[0] in table.LAYERS or path(i, q[0]) in keyed:
            continue
        v = P.get(q[0], q[3])
        if q[0] == "teinte" and photo:                  # une photo garde ses couleurs : une teinte la couvrirait en entier
            v = 0
        if q[0] == "ech":                               # un modèle dit la taille voulue à l'écran, quel que soit le dessin
            v = P["taille"] * to * 100 / (max(w, h) * k)
        elif q[0] in SPREAD:
            v = v * to / k
        o[prop(i, q[0])] = tuple(v) if q[2] == table.C else float(v)
    o.update_tag()
