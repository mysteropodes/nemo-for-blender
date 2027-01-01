"""Dessiner le bac à sable : les zones, les cartes, les notes, les flèches et leurs ronds de transition, puis le montage ouvert en grand par-dessus"""
import math
import bpy
from . import edit_aide, edit_dessin_montage as dm, edit_mode as M, edit_range as er, edit_sons, edit_vignettes as vig
from .edit_place import Courbe, borne, port
from .edit_plan import trouve
from .edit_plume import Plume, seconde
from .style import ACCENT, ACCENT_HI, BG

_handle, PAR_DESSUS = None, []                          # PAR_DESSUS : de quoi dessiner les autres, à plusieurs


def courbe(p, q):
    a, b = (trouve(p.d, q[k]) for k in "ab")
    return Courbe(M.vue.ecran(p.rect(a)), M.vue.ecran(p.rect(b)), M.vue.k)


def _grille(q):
    v = M.vue
    pas = 30 * v.k * (4 if v.k < .4 else 2 if v.k < .8 else 1)
    x = -v.x * v.k % pas
    while x < q.W:
        y = -v.y * v.k % pas
        while y < q.H:
            q.rect((x, y, 1.3, 1.3), "2B2930")
            y += pas
        x += pas


def _zones(q, p, g):
    s, noms = M.E["survol"], M.vue.zones(p)
    for z in p.d["zones"]:
        r, on = M.vue.ecran(p.rect(z)), (z["id"],) in M.sel
        if r[0] > q.W or r[1] - 30 > q.H or r[0] + r[2] < 0 or r[1] + r[3] < 0:
            continue
        vif = on or g and g.get("zone") == z["id"]
        c = ACCENT_HI if vif else ACCENT if z["compo"] else "5A5863"
        if z["compo"]:
            q.rect(r, ACCENT, .08, 4, c, 2.2 if vif else 1.4)
        else:
            q.rect(r, "FFFFFF", .03, 4)
            q.tiret(r, c, 2 if vif else 1.4)
        plus = "Compo, " + seconde(p.film(z)[1]) if z["compo"] else "Rangement"
        nom = noms[z["id"]]
        dm.onglet(q, z["n"], nom, "2F4FB5" if z["compo"] else "34323A", on, plus)
        if z["compo"]:
            dm.ouvrir(q, nom, s == ("agr", z["id"]))
        if on or s == ("coin", z["id"]):
            x, y = r[0] + r[2] - 4, r[1] + r[3] - 4
            q.trait([(x, y - 10), (x, y), (x - 10, y)], ACCENT_HI, 2)
    q.couche()


def lignes(q, texte, t, large):
    """Coupe un texte en lignes"""
    out = []
    for brut in texte.split("\n"):
        ici = ""
        for mot in brut.split(" "):
            if ici and q.large(ici + " " + mot, t) > large:
                out.append(ici)
                ici = mot
            else:
                ici = f"{ici} {mot}" if ici else mot
        out.append(ici)
    return out


def _notes(q, p):
    k = M.vue.k
    for n in p.d["notes"]:
        r = M.vue.ecran(p.rect(n))
        on = (n["id"],) in M.sel
        q.rect(r, "F2D778", 1, 3, "FFFFFF" if on else None, 2)
        t = borne(13 * k, 0, 30)
        if t >= 6:
            y = r[1] + 8 * k + t * .6
            for s in lignes(q, n["t"] or "Double-clic pour écrire", t, r[2] - 16 * k):
                if y + t * .5 > r[1] + r[3]:
                    break
                q.mot(s, r[0] + 8 * k, y, r[2] - 12 * k, "26210F", t, 1 if n["t"] else .5)
                y += t * 1.35
    q.couche()


def carte(q, x, genre, r, on=False, part=None, a=1.0):
    """Une carte : une image, une vidéo, un son ou une compo, avec son nom"""
    if r[0] > q.W or r[1] - 20 > q.H or r[0] + r[2] < 0 or r[1] + r[3] < 0:
        return
    a0, q.a = q.a, q.a * a
    c = dm.FONDS.get("MOVIE" if genre == "SEQUENCE" else "COMP" if genre == "SCENE" else genre, "7E9BEF")
    if r[2] > 44:
        n = er.nom(x)
        w = min(q.large(n, 10) + 14, r[2])
        q.rect((r[0], r[1] - 16, w, 19), c, 1, 4)
        q.mot(n, r[0] + 7, r[1] - 8, w - 10, dm.ENCRE, 10)
    q.rect(r, c, 1, 3)
    if genre == "SOUND":
        dm.onde(q, er.chemin(x), r, 0, r[2] / max(er.duree(x), .1), "000000", .45)
    elif genre == "MOVIE":
        b = vig.bande(x)
        if b:
            _entiere(q, b.texture(), b.ou(.1 if part is None else part), b.w / b.h, r)
            if part is not None:
                q.couche()
                q.rect((r[0] + r[2] * part - .75, r[1], 1.5, r[3]), "FFFFFF")
    elif genre != "SCENE":
        t = vig.seule(x)
        if t:
            _entiere(q, t[0], (0, 0, 1, 1), t[1] / max(1, t[2]), r)
    q.couche()
    q.rect(r, None, 0, 3, "FFFFFF" if on else c, 2 if on else 1)
    q.a = a0


def _entiere(q, tex, ou, forme, r):
    """L'image entière au milieu de la carte, sur du noir si elle n'a pas la même forme"""
    w, h = (r[2], r[2] / forme) if forme > r[2] / r[3] else (r[3] * forme, r[3])
    if w < r[2] - 1 or h < r[3] - 1:
        q.rect((r[0] + 1, r[1] + 1, r[2] - 2, r[3] - 2), "0B0A0D")
    q.image(tex, ou, (r[0] + (r[2] - w) / 2, r[1] + (r[3] - h) / 2, w, h))


def _cartes(q, p, g):
    s = M.E["survol"]
    for k in p.d["cartes"]:
        if g and g.get("cachee") == k["id"]:
            continue
        r, x = M.vue.ecran(p.rect(k)), er.cible(k["id"])
        part = s[2] if s and s[0] == "carte" and s[1] == k["id"] and not g else None
        carte(q, x, p.genres[k["id"]], r, (k["id"],) in M.sel, part)
        if p.genres[k["id"]] == "SOUND" and r[2] > 70:
            z = p.zone_de(k)
            if z and z["compo"]:
                q.mot("coupé" if k.get("muet") else "sous tout le film", r[0] + r[2] + 8, r[1] + r[3] / 2, 0, "B9B8BC", 11)
    q.couche()


def signe(q, k, x, y, r, c="FFFFFF"):
    """Le petit dessin d'une transition"""
    s = r * .5
    if k == "coupe":
        q.trait([(x, y - s), (x, y + s)], c, 1.6)
    elif k == "fondu":
        q.tri((x - s, y + s * .8), (x + s, y + s * .8), (x + s, y - s * .8), c)
    elif k == "volet":
        q.trait([(x - s, y - s * .8), (x + s, y - s * .8), (x + s, y + s * .8), (x - s, y + s * .8)], c, 1.4, True)
        q.rect((x - s, y - s * .8, s, s * 1.6), c)
    elif k == "iris":
        q.rond(x, y, s, BG, c, 1.4, 0)
        q.rond(x, y, s * .4, c)
    elif k == "lames":
        for i in (-1, 0, 1):
            q.rect((x + i * s * .8 - s * .2, y - s, s * .4, 2 * s), c)
    elif k == "eventail":
        q.trait([(x + s * math.cos(a), y + s * math.sin(a)) for a in (i * math.pi / 8 for i in range(17))], c, 1.4)
        q.tri((x, y), (x, y - s), (x + s, y), c)
    elif k == "paves":
        for i, j in ((-1, -1), (0, 0), (1, -1), (-1, 1), (1, 1)):
            q.rect((x + i * s * .65 - s * .25, y + j * s * .65 - s * .25, s * .5, s * .5), c)
    else:
        q.trait([(x - s, y), (x + s, y)], c, 1.5)
        q.trait([(x + s * .3, y - s * .6), (x + s, y), (x + s * .3, y + s * .6)], c, 1.5)


def _fleche(q, P, c, gros, plein=True):
    for i, (a, b) in enumerate(zip(P, P[1:])):
        if plein or i % 2 == 0:
            q.trait([a, b], c, gros)
    (ax, ay), (bx, by) = P[-3], P[-1]
    n = math.atan2(by - ay, bx - ax)
    q.tri((bx + 2 * math.cos(n), by + 2 * math.sin(n)), *((bx - 9 * math.cos(n + d), by - 9 * math.sin(n + d)) for d in (-.45, .45)), c)


def _liens(q, p, g):
    k, pris = M.vue.k, {i for z in p.d["zones"] if z["compo"] for i in p.film(z)[2]}
    s, v = M.E["survol"], g and g.get("vers")
    for l in p.d["liens"]:
        c, ut = courbe(p, l), l["id"] in pris
        on = (l["id"],) in M.sel or v and v.get("lien") == l["id"] or s and s[0] == "lien" and s[1] == l["id"]
        _fleche(q, c.points(), ACCENT_HI if on else "D5D4D8" if ut else "7B7982", 2.6 if on else 2, ut)
        r = borne(13 * k ** .4, 9, 15)
        q.rond(*c.m, r, ACCENT if on else "3A3843", "FFFFFF" if on else "D5D4D8", 1.5)
        signe(q, l["k"], *c.m, r)
        if k > .5 and l["k"] != "coupe":
            q.rect((c.m[0] - 15, c.m[1] + r + 3, 30, 15), BG, .85, 4)
            q.mot(f"{l['d']:.1f} s", c.m[0], c.m[1] + r + 11, 0, "D5D4D8", 10, centre=True)
    if g and g["k"] == "lien":
        a, b = port(M.vue.ecran(p.rect(trouve(p.d, g["de"])))), (g["x"], g["y"])
        m = max(30, abs(b[0] - a[0]) / 2)
        _fleche(q, Courbe.points(_Libre(a, (a[0] + m, a[1]), (b[0] - m, b[1]), b)), ACCENT_HI, 2.4)
    q.couche()


class _Libre(Courbe):
    def __init__(self, p, u, v, q):
        self.p, self.u, self.v, self.q = p, u, v, q


def _geste(q, p, g):
    """Ce que la main tient : le cadre qu'on trace, les alignements, la carte qui n'est encore nulle part"""
    if g["k"] in {"cadre", "zone"}:
        x, y = min(g["x0"], g["x"]), min(g["y0"], g["y"])
        q.rect((x, y, abs(g["x"] - g["x0"]), abs(g["y"] - g["y0"])), ACCENT, .13, 0, ACCENT_HI, 1.4)
    for a, v in g.get("guides") or ():
        q.rect(((v - M.vue.x) * M.vue.k, 0, 1, q.H) if a == "x" else (0, (v - M.vue.y) * M.vue.k, q.W, 1), dm.OR)
    x = g.get("media")
    if x is not None and g.get("bouge") and not g.get("vers") and g.get("volante"):
        genre = er.genre(x)
        carte(q, x, genre, (g["x"] - 60, g["y"] - 30, 128, 38 if genre == "SOUND" else 72), a=.85)


def dessine():
    a, r = bpy.context.area, bpy.context.region
    if not M.on() or not M.ici(a):
        return
    u, v, g = M.u(), M.vue, M.E["geste"]
    v.W, v.H = r.width / u, r.height / u
    q, p = Plume(v.W, v.H, u), er.mesure()
    if not M.E["vu"]:                                   # la première fois : tout le plan
        M.E["vu"], t = True, p.tout()
        if t and v.avant is None:
            v.x, v.y, v.k = v.cadre(t, .94)
    q.rect((0, 0, q.W, q.H), BG)
    if v.e < .99:
        q.a = 1 - v.e
        _grille(q)
        _zones(q, p, g)
        _notes(q, p)
        _cartes(q, p, g)
        for e in p.d["edits"]:
            if e["id"] != v.ouvert:
                N = p.numeros(e)
                dm.dessine(q, p, e, g, "" if N is None else "n° " + " et ".join(map(str, N)) if N else "pas relié" if M.montage(e["id"]).clips else "sans plan")
        _liens(q, p, g)
        q.a = 1.0
    if v.ouvert:
        o = trouve(p.d, v.ouvert)
        if o:
            if v.ouvert[0] == "z":
                q.a = v.e
            dm.dessine(q, p, o, g)
            q.a = 1.0
    if g:
        _geste(q, p, g)
    for f in PAR_DESSUS:
        f(q, p)
    edit_aide.ecran(q, g)
    if M.E["dit"]:
        w = q.large(M.E["dit"], 11.5) + 24
        q.couche()
        q.rect((q.W / 2 - w / 2, q.H - 40, w, 26), "34323A", 1, 6)
        q.mot(M.E["dit"], q.W / 2, q.H - 27, 0, "ECEAE7", 11.5, centre=True)
    q.couche()
    edit_sons.dessine(q)


def register():
    global _handle
    if not bpy.app.background:
        _handle = bpy.types.SpaceNodeEditor.draw_handler_add(dessine, (), "WINDOW", "POST_PIXEL")


def unregister():
    global _handle
    if _handle:
        bpy.types.SpaceNodeEditor.draw_handler_remove(_handle, "WINDOW")
    _handle = None
