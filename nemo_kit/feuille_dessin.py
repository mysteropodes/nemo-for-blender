"""Dessiner la feuille d'exposition dans son volet : les images de haut en bas, le son, une colonne par calque, les notes. Et dire ce qu'il y a sous la souris.
Le volet garde la place, on dessine dedans, avec un défilement à nous : les noms des calques restent en haut."""
import bpy
from . import anim2d, cases, cells, feuille, peek, son_ralenti, sound, tc
from .gfx import Pen, clip, fit, text
from .project import room
from .reperes import T, in_comp
from .style import ACCENT, ACCENT_HI, BG, DIM, FAINT, PANEL, PANEL2, PANEL3, TEXT, rgb

VOLET = "AK_PT_feuille"
NUM, SON, NOTE, COL, TITRE, BOUTONS = 34, 20, 56, (28, 62), 24, 31      # en points : numéros d'image, son, notes au moins, colonne au moins et au plus, noms des calques, boutons au-dessus
PAS = [16, 9, 30]                                       # hauteur d'une ligne, et ses bornes
vues, haut, besoin = {}, {}, {}                         # par région : ce qui est dessiné, la première image montrée, la hauteur à garder
decale = {}                                             # par région : colonnes passées à gauche
saisie = {"o": "", "f": 0, "t": None}                   # ce qu'on tape, et dans quelle case
_vu = {}


class Vue:                                              # où est chaque chose, dans une région
    def __init__(self, r, q, cols, son, z, fin, f0):
        u = self.u = bpy.context.preferences.system.ui_scale
        self.x0, self.x1, self.y0 = q[1] + 6 * u, q[3] - 6 * u, max(4 * u, q[2] + 4 * u)
        self.top = q[5] - BOUTONS * u
        self.y1, self.h = self.top - TITRE * u, PAS[0] * u
        self.z, self.fin, self.lignes = z, fin, max(1, int((self.y1 - self.y0) / self.h))
        self.f0 = max(z, min(int(f0), fin + 1 - self.lignes))
        self.xs = self.x0 + NUM * u
        x = self.xs + (SON * u if son else 0)
        n, place = len(cols), self.x1 - x - NOTE * u
        larg = max(COL[0] * u, min(COL[1] * u, place / max(1, n)))
        tient = max(1, int(place / larg + .01))
        d = decale[r.as_pointer()] = max(0, min(decale.get(r.as_pointer(), 0), n - tient))
        self.cols = [(o, x + i * larg, x + (i + 1) * larg) for i, o in enumerate(cols[d:d + tient])]
        self.avant, self.apres = d, max(0, n - d - tient)
        self.xn = x + len(self.cols) * larg

    def y(self, f):
        """Le haut de la ligne de l'image f"""
        return self.y1 - (f - self.f0) * self.h

    def image(self, y):
        return int((self.y1 - y) // self.h) + self.f0

    def vues(self):
        return range(self.f0, min(self.fin, self.f0 + self.lignes) + 1)


def battement(fps):
    """Tous les combien d'images un trait plus marqué"""
    n = round(fps)
    return next((k for k in (6, 5, 4) if n % k == 0), 6)


def reserve(l, context):
    r = context.region
    room(l, besoin.setdefault(r.as_pointer(), 300 * context.preferences.system.ui_scale))


def _place(r):
    """La place du volet, et la hauteur qu'il lui faut pour remplir la région jusqu'en bas"""
    P = peek.panels(r)
    q = next((q for q in P if q[0].startswith(VOLET)), None)
    if q is None or q[6]:
        return None
    u = bpy.context.preferences.system.ui_scale
    h = max(160 * u, r.height - (P[0][4] - q[5]) - (BOUTONS + 22) * u)
    if abs(besoin.get(r.as_pointer(), 0) - h) > 1:
        besoin[r.as_pointer()] = h
        bpy.app.timers.register(redessine, first_interval=.01)
    return q


def redessine():
    for w in bpy.context.window_manager.windows:
        for a in w.screen.areas:
            if a.type == "NLA_EDITOR":
                a.tag_redraw()


def suit(v, r, f):
    """La tête de lecture reste sous les yeux quand elle change d'image, pas quand on fait défiler"""
    k = r.as_pointer()
    if _vu.get(k) != f:
        _vu[k] = f
        marge = min(3, v.lignes // 4)
        if f < v.f0 or f > v.f0 + 2 * v.lignes:
            v.f0 = f - marge
        elif f >= v.f0 + v.lignes:
            v.f0 = f + 1 + marge - v.lignes
        haut[k] = v.f0 = max(v.z, min(v.f0, v.fin + 1 - v.lignes))


def peint(r):
    k = r.as_pointer()
    c = bpy.context
    s = c.scene
    q = _place(r)
    if q is None or not in_comp(s) or not s.ak_2d:
        vues.pop(k, None)
        return
    cols = feuille.colonnes(c)
    if not cols:
        vues.pop(k, None)
        return
    sons = [o for o in T().layers(c) if "ak_son" in o and not o.hide_render]
    v = Vue(r, q, cols, sons, s.frame_start, s.frame_end, haut.get(k, s.frame_start))
    suit(v, r, s.frame_current)
    haut[k] = v.f0
    vues[k] = v
    p, mots = Pen(), []
    with clip(v.x0, v.y0, v.x1, v.y1):
        _fond(p, mots, v, s)
        if sons:
            _son(p, v, s, sons)
        for col in v.cols:
            _colonne(p, mots, v, c, *col)
        _notes(mots, v, s)
        _traits(p, v, s)
        p.flush()
        for m in mots:
            text(*m)
    _titres(v, c)


def _fond(p, mots, v, s):
    n, u = battement(tc.rate(s.render.fps / s.render.fps_base)[0]), v.u
    p.rect(v.x0, v.y0, v.x1, v.y1, rgb(PANEL2))
    a, b = T().work_span(s)
    for f in v.vues():
        y, i, la = v.y(f), f - v.z, f == s.frame_current
        if not a <= f <= b:
            p.rect(v.x0, y - v.h, v.x1, y, rgb(BG, .55))
        if la:
            p.rect(v.x0, y - v.h, v.x1, y, rgb(ACCENT, .3))
            p.rect(v.x0, y - v.h, v.xs - 3 * u, y, rgb(ACCENT), 3 * u)
        if la or v.h >= 13 * u or i % n == 0:
            t = min(9.5 * u, v.h * .8)
            mots.append((v.xs - 8 * u, y - v.h / 2 - t * .36, str(i), t, rgb(TEXT if la or i % n == 0 else FAINT), True))


def _traits(p, v, s):
    """Les lignes : une par image, plus marquée à chaque temps, claire à chaque seconde"""
    fps = tc.rate(s.render.fps / s.render.fps_base)[0]
    n = battement(fps)
    for f in v.vues():
        i, y = f - v.z, round(v.y(f))
        if i % fps == 0:
            p.rect(v.x0, y, v.x1, y + 1, rgb(DIM, .75))
        elif v.h >= 12 * v.u or i % n == 0:
            p.rect(v.x0, y, v.x1, y + 1, rgb(BG, .95 if i % n == 0 else .45))
    for x in (v.xs, *(c[1] for c in v.cols), v.xn):
        p.rect(round(x), v.y0, round(x) + 1, v.y1, rgb(BG, .9))


def _son(p, v, s, sons):
    """Le son de haut en bas : on y lit les syllabes en face des images"""
    P = [(o, d) for o, d in ((o, sound.peaks(o["ak_son"])) for o in sons) if d]
    sec, F = s.render.fps_base / s.render.fps, v.vues()
    if not P or not len(F):
        return
    x0, m = v.xs + 2 * v.u, (SON - 4) * v.u
    n = max(1, int(v.h / (2.5 * v.u)))
    forts = {}
    for o, (rate, d) in P:
        (a, b), plein = T().span_of(o, s), max(.05, float(d.max()))         # une voix faible se lit aussi bien qu'une forte
        L = son_ralenti.instants(o, s, F[0], F[-1]) if son_ralenti.suit(o) else [(f - o["ak_start"]) * sec for f in range(F[0], F[-1] + 2)]
        for f, t0, t1 in zip(F, L, L[1:]):
            for j in range(n) if a <= f <= b else ():
                i, e = sorted((int((t0 + (t1 - t0) * j / n) * rate), int((t0 + (t1 - t0) * (j + 1) / n) * rate)))
                if 0 <= i < len(d):
                    forts[f, j] = max(forts.get((f, j), 0), float(d[i:max(e, i + 1)].max()) / plein)
    for (f, j), w in forts.items():
        y = v.y(f) - v.h * j / n
        p.rect(x0, y - v.h / n * .7, x0 + max(.06, w) * m, y, rgb("7FC8B4", .8))


def _colonne(p, mots, v, context, o, x0, x1):
    s, u = context.scene, v.u
    ks, L = anim2d.keys(o), feuille.numeros(o)
    if cells.ghost and o.name in cells.ghost:           # pendant un glissé : les dessins sont déjà là où ils iront
        mv = cells.ghost[o.name]
        L = {**{f: t for f, t in L.items() if f not in mv and f not in mv.values()}, **{mv[f]: L[f] for f in mv if f in L}}
        ks = dict(sorted({**{f: g for f, g in ks.items() if f not in mv and f not in mv.values()}, **{mv[f]: ks[f] for f in mv if f in ks}}.items()))
    c, (a, z) = T().tint_of(o), T().span_of(o, s)
    z, vif = cells.ends.get(o.name, z), 1 if o.ak_visible else .4
    if o.select_get():
        p.rect(x0, v.y0, x1, v.y1, rgb(PANEL3, .8))
    ici, mil = L.get(anim2d.holder(ks, s.frame_current)), (x0 + x1) / 2
    for k, e, sorte in cells.holds(o, s, ks):
        if e < v.f0 - 1 or k > v.f0 + v.lignes + 1:
            continue
        y, y2, t = v.y(k), v.y(e + 1), L.get(k, "")
        if sorte == "FULL":
            p.rect(x0 + 1, y2, x1, y, c + (.2 * vif,))
            p.rect(x0 + 1, y - v.h, x1, y, c + ((.55 if t == ici else .32) * vif,))
        if sorte != "EMPTY" and e > k:                  # tenu : un trait jusqu'à sa dernière image
            p.rect(mil - .75 * u, y2 + 3 * u, mil + .75 * u, y - v.h - 1 * u, c + (.75 * vif,))
            p.rect(mil - 5 * u, y2 + 2 * u, mil + 5 * u, y2 + 3.5 * u, rgb("FFFFFF") if cells.hot == (o.name, k) else c + (.75 * vif,))
        cy = y - v.h / 2
        if sorte == "TWEEN":
            p.dot(mil, cy, min(2.4 * u, v.h * .3), c + (.9 * vif,))
        elif t:
            g = min(10.5 * u, v.h * .82)
            if sorte == "EMPTY":                        # il attend son dessin
                p.rect(x0 + 3 * u, y - v.h + 1.5 * u, x1 - 2 * u, y - 1 * u, (0, 0, 0, 0), 3 * u, c + (.7 * vif,), 1 * u)
            mots.append((mil, cy - g * .36, fit(t, g, x1 - x0 - 4 * u), g, rgb(TEXT if sorte == "FULL" else DIM, vif), False, True))
        else:
            w = min(3.2 * u, v.h * .3)
            p.line([(mil - w, cy - w), (mil + w, cy + w)], rgb(FAINT), 1.2 * u)
            p.line([(mil - w, cy + w), (mil + w, cy - w)], rgb(FAINT), 1.2 * u)
    for f0, f1 in ((v.z, a), (z + 1, v.fin + 1)):       # hors du calque
        if f1 > f0:
            p.rect(x0, v.y(f1), x1, v.y(f0), rgb(BG, .7))
    if cases.span and o.name in cases.span[0]:
        p.rect(x0 + 1, v.y(cases.span[2] + 1), x1, v.y(cases.span[1]), rgb(ACCENT, .22), 0, rgb(ACCENT_HI, .95), 1.3 * u)
    if saisie["t"] is not None and saisie["o"] == o.name:
        y, g = v.y(saisie["f"]), min(11 * u, v.h * .85)
        p.rect(x0 + 1, y - v.h, x1, y, rgb(PANEL), 2 * u, rgb(TEXT), 1.2 * u)
        mots.append((mil, y - v.h / 2 - g * .36, saisie["t"] + "|", g, rgb(TEXT), False, True))


def _notes(mots, v, s):
    N, g = feuille.notes(s), min(9.5 * v.u, v.h * .8)
    M = {}
    for m in s.timeline_markers:
        M.setdefault(m.frame, m.name)
    for f in v.vues():
        t = N.get(f) or M.get(f)
        if t:
            mots.append((v.xn + 5 * v.u, v.y(f) - v.h / 2 - g * .36, fit(t, g, v.x1 - v.xn - 8 * v.u), g, rgb(TEXT if f in N else DIM)))


def _titres(v, context):
    p, u, act = Pen(), v.u, context.view_layer.objects.active
    p.rect(v.x0, v.y1, v.x1, v.top, rgb(PANEL))
    M = [(v.xn + 5 * u, v.y1 + 8 * u, fit("Notes", 9.5 * u, v.x1 - v.xn - 8 * u), 9.5 * u, rgb(DIM))]
    for o, x0, x1 in v.cols:
        if o == act:
            p.rect(x0 + 1, v.y1, x1, v.top, rgb(ACCENT, .4))
        p.rect(x0 + 2 * u, v.y1 + 1 * u, x1 - 1 * u, v.y1 + 3 * u, T().tint_of(o) + (1,))
        t = fit(o.name, 9.5 * u, x1 - x0 - 5 * u)
        M.append(((x0 + x1) / 2, v.y1 + 9 * u, t, 9.5 * u, rgb(TEXT if o.select_get() else DIM), False, True))
    for n, x, d in ((v.avant, v.xs - 7 * u, 1), (v.apres, v.xn + 40 * u, -1)):      # des calques plus loin
        if n:
            y = v.y1 + 12 * u
            p.tri((x - 3 * u * d, y), (x + 2 * u * d, y + 4 * u), (x + 2 * u * d, y - 4 * u), rgb(TEXT))
    p.flush()
    for m in M:
        text(*m)


# ---------------------------------------------------------------- ce qu'il y a sous la souris
def ici(context):
    r = context.region
    return vues.get(r.as_pointer()) if r is not None and r.type == "UI" and context.area.type == "NLA_EDITOR" else None


def sous(context, event):
    """("CELL", calque, image), ("HOLD", calque, image clé, fin), ("HEAD", calque), ("TIME", image), ("NOTE", image), ("COIN",) ou None"""
    v, x, y = ici(context), event.mouse_region_x, event.mouse_region_y
    if v is None or not (v.x0 <= x < v.x1 and v.y0 <= y < v.top):
        return None
    o, _a, _b = next((c for c in v.cols if c[1] <= x < c[2]), (None, 0, 0))
    if y >= v.y1:
        return ("HEAD", o) if o else ("COIN",)
    f = max(v.z, min(v.fin, v.image(y)))
    if o is None:
        return ("NOTE" if x >= v.xn else "TIME"), f
    if not o.hide_select and v.h >= 11 * v.u:
        for k, e, sorte in cells.holds(o, context.scene):
            if sorte != "TWEEN" and 0 <= y - v.y(e + 1) <= 5 * v.u:
                return "HOLD", o, k, e
    return "CELL", o, f


def oublie():
    for d in (vues, haut, besoin, decale, _vu):
        d.clear()
