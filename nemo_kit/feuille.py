"""La feuille d'exposition : une colonne par calque de dessin, une ligne par image, et dans chaque case le numéro du dessin montré.
Ici : quel numéro a chaque dessin, et ce qu'écrire un numéro dans une case change au calque. Le même numéro à deux endroits, c'est le même dessin : le corriger une fois suffit."""
import json
from . import anim2d, couleur, feuille_numeros as N, jumeaux, liens, planche, tween, tween_lu
from .reperes import T

NOTES = "ak_feuille_notes"                              # sur la compo : {image: note}
LOIN = 500_000                                          # rangement provisoire pendant qu'une colonne se refait


# ---------------------------------------------------------------- lire
def colonnes(context):
    """Les calques de dessin, de dessous à dessus : à gauche, ce qui est au fond"""
    return [o for o in reversed(anim2d.drawings(context)) if couleur.line_of(o) is None]


def numeros(o):
    """{image clé: numéro} : les dessins faits, et les cases vides qui attendent le leur. Pas les intermédiaires calculés"""
    d, ks, W = o.data, anim2d.keys(o), liens.who(o)
    vu = d.get(N.BOOK), d.get(planche.NAMES), tuple(ks.items()), tuple(W.items())
    deja = N.memo.get(d.name_full)
    if deja and deja[0] == vu:
        return deja[1]
    P, noms = N.notes(d), planche.names(d)
    L = []
    for f, v in ks.items():
        if v != "TWEEN":
            t, nom = P.get(f, ""), planche.name_of(d, planche.at(d, f)) if noms and v == "FULL" else ""
            L.append((f, W.get(f, f), nom if nom and t.rstrip("'") != nom else t, v == "FULL"))
    out = N.range_(L, noms.values())
    N.memo[d.name_full] = vu, out
    return out


def affiche(o, f, ks=None):
    """(image clé, sorte, numéro) de ce que le calque montre à l'image f"""
    ks = anim2d.keys(o) if ks is None else ks
    k = anim2d.holder(ks, f)
    return (None, "", "") if k is None else (k, ks[k], numeros(o).get(k, ""))


def fige(o, plus=None):
    """Les numéros d'aujourd'hui restent à leurs dessins, quoi qu'on déplace ensuite"""
    N.note(o.data, {**{f: None for f in N.notes(o.data)}, **numeros(o), **(plus or {})})


def refait(o):
    """Renumérote dans l'ordre d'apparition. Les cases qui attendent un dessin gardent le leur, sauf s'il est repris"""
    ks = anim2d.keys(o)
    N.note(o.data, {f: None for f in N.notes(o.data) if ks.get(f) != "EMPTY"})
    fige(o)


# ---------------------------------------------------------------- écrire dans les cases
def _source(o, t):
    """La carte du dessin numéro t : sur la feuille, ou mis de côté. None s'il n'existe pas"""
    F = [f for f, v in numeros(o).items() if v == t]
    if F:
        return planche.Card(0, F, name=planche.name_of(o.data, planche.at(o.data, F[0])))
    return next((c for c in planche.cards(o) if c.aside is not None and c.name == t), None) if planche.shelf(o) else None


def _de_cote(o, F):
    """Ces dessins vont être remplacés : ceux qui ne sont nulle part ailleurs partent sur la planche, avec leur numéro pour nom"""
    G, L = liens.groups(o), numeros(o)
    for f in F:
        if set(G.get(f, (f,))) <= set(F):
            drs = planche.at(o.data, f)
            if not planche.name_of(o.data, drs):
                planche.entitle(o.data, drs, L.get(f, ""))
        planche.put_aside(o, f, F)


def _garde_suite(o, b):
    """Ce qu'on voyait après l'image b y reste : le dessin tenu repart de b + 1, le même et non une copie"""
    ks = anim2d.keys(o)
    k = anim2d.holder(ks, b)
    if k is None or b + 1 in ks or anim2d.after(ks, b) is None:      # après le dernier dessin, rien à garder : le nouveau est tenu jusqu'au bout
        return
    if ks[k] == "TWEEN" or tween_lu.read(o, k)["step"]:
        tween.cut_in(o, b + 1)
    else:
        liens.put(o, k, b + 1)


def pose(o, a, b, t):
    """Montre le dessin numéro t des images a à b ; t vide : plus rien. Un numéro qui n'existe pas encore fait une case qui l'attend.
    → "" si c'est fait, "PAREIL" si rien ne change, "ATTEND" si le dessin reste à faire"""
    ks = anim2d.keys(o)
    dedans = [f for f in ks if a < f <= b]
    k, sorte, avant = affiche(o, a, ks)
    if not dedans and sorte != "TWEEN" and avant == t and (t or sorte == "EMPTY") and (b == a or k == a and (anim2d.after(ks, b) in (None, b + 1))):
        return "PAREIL"
    fige(o)
    if b > a:
        _garde_suite(o, b)
    c = _source(o, t) if t else None
    if c is not None and c.frames and set(c.frames) <= {a, *dedans} and a not in c.frames:      # son seul exemplaire est dans les cases visées
        liens.put(o, c.frames[0], LOIN)
        N.note(o.data, {LOIN: t})
        c.frames.append(LOIN)
    ks = anim2d.keys(o)
    vises = [f for f in ks if a <= f <= b and ks[f] == "FULL" and numeros(o).get(f) != t]
    _de_cote(o, vises)
    if c is not None:
        planche.put(o, a, o, c, True)
    else:
        anim2d.blank(o, a)
    anim2d.drop(o, [f for f in anim2d.keys(o) if a < f <= b or f == LOIN])
    fige(o, {a: t or None})
    _fini(o)
    return "ATTEND" if t and anim2d.keys(o).get(a) == "EMPTY" else ""


def _fini(o):
    jumeaux.align(o)
    anim2d.touch(o)
    tween.soon(o)


def remplit(o, L):
    """Refait toute la colonne : L dit [(image, numéro ou « »)]. Les dessins qui n'y sont plus partent sur la planche ; les intervalles calculés s'en vont → numéros sans dessin"""
    fige(o)
    voulus, avant = {t for _f, t in L if t}, numeros(o)
    ks = anim2d.keys(o)
    _de_cote(o, [f for f, v in ks.items() if v == "FULL" and avant.get(f) not in voulus])
    ou, sources = {}, {t: _source(o, t) for t in voulus}
    anim2d.drop(o, [f for f, v in ks.items() if v == "TWEEN" or avant.get(f) not in voulus])
    anim2d.remap(o, {f: f + LOIN for f in anim2d.keys(o)})
    for f, t in L:
        c = sources.get(t)
        if t in ou:
            liens.put(o, ou[t], f)
        elif c is not None and c.frames:
            liens.put(o, c.frames[0] + LOIN, f)
        elif c is not None:
            planche.back(o, c, f)
        else:
            anim2d.blank(o, f)
        if t:
            ou.setdefault(t, f)
            N.note(o.data, {f: t})
    anim2d.drop(o, [f for f in anim2d.keys(o) if f >= LOIN])
    for k, v in anim2d.keys(o).items():
        if v == "FULL" and tween_lu.read(o, k)["step"]:
            tween_lu.write(o, k, {**tween_lu.read(o, k), "step": 0, "sig": 0}, "")
    _fini(o)
    ks = anim2d.keys(o)
    return sorted({t for f, t in N.notes(o.data).items() if ks.get(f) == "EMPTY"}, key=lambda t: (N.entier(t), t))


# ---------------------------------------------------------------- les notes, en marge des images
def notes(s):
    return {int(k): v for k, v in json.loads(s.get(NOTES, "{}")).items()}


def annote(s, f, texte):
    C = {str(k): v for k, v in sorted({**notes(s), f: texte.strip()}.items()) if v}
    if C:
        s[NOTES] = json.dumps(C, ensure_ascii=False)
    elif NOTES in s:
        del s[NOTES]


def cadence(s, at):
    """La compo change de cadence : chaque note garde sa place en secondes"""
    N_, s[NOTES] = notes(s), "{}"
    for f, t in N_.items():
        annote(s, at(f), " / ".join(filter(None, (notes(s).get(at(f)), t))))
    if not N_:
        del s[NOTES]


# ---------------------------------------------------------------- l'échange
def dite(context):
    """Ce qu'une feuille .xdts dit de cette compo : (durée, colonnes, notes), les images comptées depuis le début"""
    s, out = context.scene, []
    z = s.frame_start
    for o in colonnes(context):
        ks, L, (a, b) = anim2d.keys(o), numeros(o), T().span_of(o, s)
        C, avant = {}, anim2d.holder(ks, max(z, a))
        for f in sorted({*([avant] if avant is not None else ()), *(f for f in ks if a <= f <= b)}):
            C[max(f, z, round(a)) - z] = None if ks[f] == "TWEEN" else L.get(f, "")
        if b < s.frame_end:
            C[round(b) + 1 - z] = ""
        out.append((o.name, sorted(C.items())))
    return s.frame_end + 1 - z, out, {f - z: t for f, t in notes(s).items()}
