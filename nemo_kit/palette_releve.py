"""Relever les couleurs d'une compo : tous ses calques, ses dessins, et ce que contiennent les dossiers et les compos posées.
La compo retient sa palette : la relever encore ajoute les couleurs nouvelles à la même, sans toucher à ce qui est déjà relié."""
from . import dossier, palette, teintes_dessin
from .teintes import animee, close, get, slots

TROP = 64                                               # teintes ajoutées en une fois : au-delà, on ne s'y retrouve plus


# ---------------------------------------------------------------- lire
def calques(scene, L):
    """Ces calques, et tout ce que contiennent les dossiers et les compos posées parmi eux ; sans choix, toute la compo"""
    out, D = dict.fromkeys(L), [o for o in scene.objects if o and dossier.is_ctl(o) and o.select_get()]
    for o in D:
        c = dossier.folder(o, scene)
        out |= dict.fromkeys([o, *(c.all_objects if c else ())])
    if not L and not D:
        out = dict.fromkeys(o for o in scene.objects if o)
    return [o for o in out if "ak_dessous" not in o]


def gather(objs):
    """Les couleurs différentes de ces calques, de la plus à la moins utilisée : [(couleur, [(calque, endroit)])]. L'endroit d'un dessin est une encre"""
    out = []
    for o in objs:
        for s, c in [*((s, get(o, s)) for s in slots(o)), *((e, e.couleur) for e in teintes_dessin.encres(o))]:
            if c:
                q = next((q for q in out if close(q[0], c)), None)
                q[1].append((o, s)) if q else out.append((c[:3], [(o, s)]))
    return sorted(out, key=lambda q: -len(q[1]))


def _cle(s):
    return s if isinstance(s, str) else teintes_dessin.cle(s.numero)


# ---------------------------------------------------------------- la palette de la compo
def sienne(scene, objs):
    """La palette déjà relevée dans cette compo. Celles d'avant la 0.8.8 se reconnaissent à leur nom, si ces calques y sont reliés"""
    P, u = palette.every(), scene.get(palette.RELEVE)
    p = next((p for p in P if u and p.uid == u), None)
    if p is None:
        U = {v for o in objs for v in palette.links(o).values()}
        p = next((p for p in P if not p.uid and p.name == scene.name and any(w.uid in U for w in p.swatches)), None)
    return p


def _suit(o, s, c, W):
    """Cette couleur est-elle déjà celle d'une teinte, de cette palette ou d'une autre ?"""
    w = W.get(palette.links(o).get(_cle(s)))
    return w is not None and (close(w, c) or isinstance(s, str) and animee(o, s))


def _relie(o, s, uid):
    palette.link(o, s if isinstance(s, str) else teintes_dessin.marque(s, uid, palette.links(o)), uid)


def releve(context, L):
    """Relève ces calques, ou toute la compo → ce qu'il y a à en dire, ou None s'ils n'ont pas de couleur"""
    scene = context.scene
    objs = calques(scene, L)
    C = gather(objs)
    if not C:
        return None
    p = sienne(scene, objs)
    neuve = p is None
    if neuve:
        p = palette.new(scene.name)
    t = palette.store()
    i = next(i for i, q in enumerate(t.ak_palettes) if q == p)
    t.ak_palette_i, p.uid = i, p.uid or palette.identite()
    scene[palette.RELEVE] = p.uid
    W = {} if neuve else {w.uid: tuple(w.color) for q in palette.every() for w in q.swatches}
    plus, relies, trop = 0, 0, 0
    for c, U in C:
        U = [(o, s) for o, s in U if not _suit(o, s, c, W)]
        w = next((w for w in p.swatches if close(w.color, c)), None) if U else None
        if U and w is None:
            if plus == TROP:
                trop += 1
                continue
            w, plus = palette.swatch(p, "", c), plus + 1
        for o, s in U:
            _relie(o, s, w.uid)
            relies += 1
    if trop:
        return f"{plus} teintes, {relies} couleurs reliées ; {trop} couleurs moins utilisées laissées de côté"
    if neuve:
        return f"{plus} teintes, {relies} couleurs reliées"
    return f"« {p.name} » : teintes ajoutées {plus}, couleurs reliées {relies}" if relies else f"« {p.name} » est à jour"


def register():
    palette.releveurs[:] = [releve]


def unregister():
    palette.releveurs.clear()
