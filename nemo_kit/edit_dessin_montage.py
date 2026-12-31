"""Dessiner un montage : ses pistes, ses plans et leurs images, sa règle, sa tête de lecture. Le même dessin sert petit dans le plan et ouvert en grand"""
import bpy
from . import edit_aide, edit_clips, edit_mode as M, edit_son, edit_vignettes as vig, sound
from .edit_clips import longueur
from .edit_place import mix, pas_de_regle, port
from .edit_plume import seconde
from .style import ACCENT, ACCENT_HI, BG, DIM, PANEL, PANEL2, PANEL3, TEXT

FONDS = {"MOVIE": "7E9BEF", "IMAGE": "6FC3AE", "SOUND": "E88BAE", "COMP": "A898EF", "FOLDER": "A898EF"}      # la couleur d'un plan sans image, et celle de sa bordure de titre
ENCRE, OR = "1B1922", "FFD37A"


def couleur(c):
    return FONDS.get(c.genre) or c.teinte


def onde(q, path, r, t0, pps, c, a=.5):
    """La forme d'onde d'un son, de la seconde t0 au bord gauche"""
    v = sound.peaks(path)
    x, y, w, h = r
    if not v or not len(v[1]):
        q.trait([(max(x, 0), y + h / 2), (min(x + w, q.W), y + h / 2)], c, 1, a=a)
        return
    par_s, d = v
    haut, pas = float(d.max()) or 1.0, 2.6
    X = max(x + 1, x + pas * int(-x / pas)) if x < 0 else x + 1
    while X < min(x + w - 1, q.W):
        i = int((t0 + (X - x) / pps) * par_s)
        j = max(i + 1, int((t0 + (X - x + pas) / pps) * par_s))
        k = float(d[max(0, i):j].max()) / haut if 0 <= j and i < len(d) else 0
        e = max(.4, k * h * .42)
        q.rect((X, y + h / 2 - e, 1.5, 2 * e), c, a)
        X += pas


def _depart(c, m):
    """À quelle seconde de son média commence ce plan"""
    s = c.k.get("ak_start") if c.k else None
    return (c.a - c.z - s) / m.ips if s is not None else 0.0


def _images(q, c, m, b, haut):
    """Le plan se remplit des images de sa vidéo, ou de sa vignette répétée"""
    x, y, w, h = b[0], b[1] + haut, b[2], b[3] - haut
    if h < 9 or w < 5 or c.de is None:
        return
    x0, x1 = max(x, 0), min(x + w, q.W)
    film = vig.bande(c.de) if c.genre == "MOVIE" and c.de.source == "MOVIE" else None
    tex = None if film else vig.seule(c.de) if c.genre in {"COMP", "IMAGE"} or c.genre == "MOVIE" else None
    if not film and not tex:
        return
    l = h * (film.w / film.h if film else tex[1] / max(1, tex[2]))
    d0, long = _depart(c, m), max(.04, longueur(c.de)) if film else 1
    i = int((x0 - x) / l)
    while x + i * l < x1:
        X, W = x + i * l, min(l, x + w - (x + i * l))
        ou = film.ou((d0 + (X + l / 2 - x) / w * c.d) / long) if film else (0, 0, 1, 1)
        q.image(film.texture() if film else tex[0], (ou[0], ou[1], ou[2] * W / l, ou[3]), (X, y, min(W + 1, x + w - X), h))
        i += 1


def _titre(b):
    """La hauteur du bandeau où s'écrit le nom d'un plan"""
    return 15 if b[3] >= 34 else 0


def plans(q, i, m, L, geste):
    """Les plans d'un montage, en trois couches : fonds, images, puis cadres et noms"""
    V = [(c, b) for c in m.clips for b in [L.boite(c)] if b[0] < q.W and b[0] + b[2] > 0 and b[1] < q.H and b[1] + b[3] > 0]
    tenu = geste and geste.get("tient") == (i,) and geste.get("cles", ())
    for c, b in V:
        if tenu and c.k and c.k.name in tenu:
            continue
        q.rect((b[0] + .5, b[1], b[2] - 1, b[3]), couleur(c), .45 if c.cache else 1, min(4, b[3] * .14))
        if c.son and isinstance(c.de, str):
            onde(q, bpy.path.abspath(c.de), (b[0], b[1] + (8 if b[3] > 30 else 0), b[2], b[3] - (8 if b[3] > 30 else 0)), _depart(c, m), L.pps, "000000", .45)
        elif not c.cache:
            _images(q, c, m, (b[0] + 1, b[1], b[2] - 2, b[3] - 1), _titre(b))
    q.couche()
    bord = L.x + L.g * L.e
    for c, b in V:
        if tenu and c.k and c.k.name in tenu:
            continue
        on = c.k is not None and ("clip", i, c.k.name) in M.sel
        if c.passage:
            w, t = min(b[2], float(c.passage["d"]) * L.pps), min(15, b[3] * .4)
            y = b[1] + b[3]
            q.rect((b[0], y - t, w, t), BG, .75)
            q.tri((b[0], y), (b[0] + w, y), (b[0] + w, y - t), ACCENT_HI)
        if on:
            q.rect((b[0] + .5, b[1], b[2] - 1, b[3]), None, 0, 4, "FFFFFF", 1.8)
        if c.son and L.e > .9:
            s = M.E["survol"]
            edit_son.dessine(q, c, b, L, m, on or bool(s and s[0] == "clip" and c.k and s[2] == c.k.name))
        if b[3] >= 20:
            x = max(b[0], bord) + 6
            t = _titre(b)
            q.mot(c.nom, x, b[1] + (8 if t or c.son and b[3] > 30 else b[3] / 2), b[0] + b[2] - x - 5, ENCRE if t or c.son or c.genre not in {"MOVIE", "IMAGE", "COMP"} else "FFFFFF", 10.5)
    q.couche()


def _regle(q, m, L):
    q.rect((L.x, L.y, L.w, L.regle), PANEL3)
    if L.regle <= 9:
        return
    pas = pas_de_regle(L.pps)
    n = max(0, int(L.t0 / pas))
    while L.X(n * pas) < min(L.x + L.w - 20, q.W):
        x = L.X(n * pas)
        if x >= L.x + L.g - 1 and x > -60:
            q.rect((x, L.y + L.regle - 4, 1, 4), "5D6267")
            q.mot(seconde(n * pas, pas), x + 3, L.y + L.regle / 2, 0, "B9B8BC", 10)
        n += 1


def _tetes(q, m, L):
    """En grand : le nom de chaque piste, avec son œil ou son haut-parleur, et de quoi en ajouter"""
    G = L.g
    a0, q.a = q.a, q.a * L.e
    q.rect((L.x, L.y + L.regle, G, L.h), PANEL2)
    V = edit_clips.verrous(bpy.data.scenes[m.scene])
    for r in range(len(m.pistes)):
        y, h, off = L.y + L.Y[r], L.A[r], eteinte(m, r)
        q.rect((L.x + 4, y, G - 10, h), PANEL, 1, 4)
        q.mot(m.nom(r), L.x + 14, y + h / 2, 40, DIM if off else TEXT, 12.5)
        pris = m.nom(r) in V
        q.icone("LOCK", L.x + G - 51, y + h / 2, 6, OR if pris else "4A4F54")
        q.icone("SOUND" if m.pistes[r] == "a" else "EYE", L.x + G - 26, y + h / 2, 6.5, "5D6267" if off else "C8C8D4")
        if off:
            q.trait([(L.x + G - 33, y + h / 2 + 6), (L.x + G - 19, y + h / 2 - 6)], OR, 1.4)
    q.mot("+ image", L.x + 14, L.bas + 10, 50, ACCENT_HI, 11)
    q.mot("+ son", L.x + 72, L.bas + 10, 50, ACCENT_HI, 11)
    q.rect((L.x, L.y, G, L.regle), PANEL3)
    q.mot("Pistes", L.x + 14, L.y + L.regle / 2, G - 20, DIM, 11)
    q.a = a0


def eteinte(m, r):
    """Tous les plans de cette piste sont-ils cachés ?"""
    C = [c for c in m.clips if c.rang == r]
    return bool(C) and all(c.cache for c in C)


def onglet(q, nom, r, fond, choisi, plus="", t=11):
    """L'étiquette au-dessus d'un montage ou d'une zone → son rectangle"""
    b = boite_onglet(q, nom, r, t)
    q.rect((b[0], b[1], b[2], b[3] + 3), ACCENT if choisi else fond, 1, 4)
    q.mot(nom, r[0] + 9, r[1] - b[3] / 2, b[2] - 14, "FFFFFF", t)
    if plus and r[2] - b[2] > 60:
        q.mot(plus, r[0] + b[2] + 8, r[1] - b[3] / 2, r[2] - b[2] - 34, "A3A2A6", t - .5)
    return b


def boite_onglet(q, nom, r, t=11):
    h = t + 9
    return r[0], r[1] - h, min(max(q.large(nom, t) + 18, 30), max(60, r[2] - 26)), h


def boite_ouvrir(r, t=11):
    h = t + 7
    return r[0] + r[2] - h, r[1] - h - 1, h, h


def ouvrir(q, r, on, t=11):
    """Le petit bouton à quatre coins, qui ouvre en grand"""
    if r[2] < 90:
        return
    x, y, w, h = boite_ouvrir(r, t)
    q.rect((x, y, w, h), ACCENT if on else "34323A", 1, 4)
    m, s = w * .28, w * .16
    for a, b, i, j in ((x + m, y + m, 1, 1), (x + w - m, y + m, -1, 1), (x + m, y + h - m, 1, -1), (x + w - m, y + h - m, -1, -1)):
        q.trait([(a + i * s, b), (a, b), (a, b + j * s)], "FFFFFF", 1.3)


def tombe(q, i, m, L, g):
    """Là où tomberait ce qu'on tient"""
    v = g and g.get("vers")
    if not v or v.get("m") != i:
        return
    if v.get("sur"):
        c = m.clip(v["sur"])
        if c:
            q.rect(L.boite(c), ACCENT, .35, 4, ACCENT_HI, 2.5)
        return
    if v.get("coupe"):
        c = m.clip(v["coupe"])
        if c:
            b = L.boite(c)
            q.rect((b[0], b[1], min(c.d, v.get("d", 1)) * L.pps, b[3]), ACCENT, .5)
            q.rect((b[0] - 3, b[1] - 4, 6, b[3] + 8), ACCENT_HI)
        return
    y, h = L.y + L.Y[v["rang"]], L.A[v["rang"]]
    if v.get("neuve"):
        y, h = L.y + L.regle, max(8, h * .4)
    r = L.X(v["s"]), y, v["d"] * L.pps, h
    q.rect(r, ACCENT, .45, 4, ACCENT_HI, 1.6)
    q.mot(g["nom"] + (", en poussant la suite" if g.get("pousse") else ""), r[0] + 6, y + min(9, h / 2), r[2] - 8, "FFFFFF", 10.5)


def dessine(q, p, o, g, numero=""):
    """Un montage entier. p : le plan ; o : son élément ; g : le geste en cours"""
    i = o["id"]
    m, L = M.montage(i), M.place(p, i)
    if L is None or L.x > q.W or L.y - 30 > q.H or L.x + L.w < 0 or L.y + L.h < 0:
        return
    e, on, s = L.e, (i,) in M.sel, M.E["survol"]
    q.rect(L.r, "1B1A20", 1, mix(3, 0, e))
    if e < 1 and i[0] == "e":
        a0, q.a = q.a, q.a * (1 - e)
        onglet(q, m.scene, L.r, "4A4853", on, ", ".join(filter(None, (numero, seconde(m.duree)))))
        ouvrir(q, L.r, s == ("agr", i))
        q.rect(L.r, None, 0, 3, ACCENT_HI if on or g and s and s[-1] == i else "4A4853", 2 if on else 1)
        q.a = a0
    with q.dedans(L.r):
        for r, t in enumerate(m.pistes):
            if L.A[r] > 3:
                q.rect((L.x + L.g, L.y + L.Y[r], L.w - L.g - 3, L.A[r]), "232229" if t == "v" else "1F1E24")
            if t == "a" and r and m.pistes[r - 1] == "v":
                q.rect((L.x, L.y + L.Y[r] - mix(3 * L.k + 3, 7, e), L.w, 1), "4A4853")
        plans(q, i, m, L, g)
        if not m.clips and L.w > 120:
            q.mot("Glisse un élément ici", L.x + L.g + 10, L.y + L.Y[m.nv - 1] + L.A[m.nv - 1] / 2, L.w - L.g - 20, "A3A2A6", 11)
        tombe(q, i, m, L, g)
        if e > .5:
            edit_aide.dessus(q, i, m, L, g)
            q.couche()
        _regle(q, m, L)
        if e > .5:
            edit_aide.sur_la_regle(q, i, m, L)
        q.couche()
        t = M.tete(i)
        if t is not None and L.X(t) >= L.x + L.g - 1:
            q.rect((L.X(t) - .75, L.y, 1.5, L.h), ACCENT)
            q.rect((L.X(t) - 5, L.y, 10, max(6, L.regle * .6)), ACCENT, 1, 3)
        if M.E["trait"] and M.E["trait"][0] == i:
            q.rect((L.X(M.E["trait"][1]) - .75, L.y, 1.5, L.h), OR)
        if e > .05:
            _tetes(q, m, L)
    if e < .02 and i[0] == "e" and (on or s and len(s) > 1 and s[1] == i or g and g["k"] == "lien"):
        x, y = port(L.r)
        vif = s == ("port", i)
        q.rond(x, y, 8, "FFFFFF" if vif else ACCENT)
        q.trait([(x - 3, y), (x + 3, y)], ACCENT if vif else "FFFFFF", 1.6)
        q.trait([(x, y - 3), (x, y + 3)], ACCENT if vif else "FFFFFF", 1.6)
