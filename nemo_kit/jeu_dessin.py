"""Jeu de dessins, ce qui touche au dessin : en faire un, le défaire, choisir son image ; et le calque dessiné, dont les dessins clés deviennent ceux du jeu.
Un calque dessiné garde ses cases : elles rangent les dessins, la tête de lecture ne les choisit plus. Le modificateur natif de « Dessin au curseur » montre toujours la même image, celle
du dessin voulu. Un pilote la donne, sans formule : sa courbe porte une clé franche par dessin, du numéro à l'image."""
import bpy
from . import anim2d, couleur, dossier, fx, fx_pile, fx_turn, jeu, planche, precomp
from .reperes import T, backstage

_relire, _vus = set(), set()                            # dessins retouchés depuis la dernière lecture ; calques déjà lus


# ---------------------------------------------------------------- un calque dessiné
def cartes(o):
    """Ses dessins clés, dans l'ordre des images, une seule fois chacun"""
    return sorted((c for c in planche.cards(o) if c.frames), key=lambda c: c.frames[0])


def retrouve(was, ids):
    """Un dessin qui a changé de place se reconnaît à ses traits, un dessin retouché à son image"""
    out, left = [None] * len(was), dict(enumerate(ids, 1))
    for part in (0, 1):
        for i, x in enumerate(was):
            n = next((n for n, y in left.items() if out[i] is None and y[part] == x[part]), None)
            if n:
                out[i] = n
                del left[n]
    return out


def nomme(L):
    return [c.name or f"Dessin {n}" for n, c in enumerate(L, 1)]


def monte(o):
    """Le modificateur du calque, et celui de son calque de couleur → vrai si o est un calque de dessin qui appartient à un jeu"""
    line = couleur.line_of(o) or o
    d = jeu.lu(line) if line.type == "GREASEPENCIL" else None
    if d is None:
        return False
    for x in {line, o} if o != line else {line, couleur.mate(line)} - {None}:
        _pose(x, line, [f for _s, f in d["m"]])
    return True


def _pose(x, line, F):
    p, q = f'modifiers["{fx_turn.NAME}"].offset', jeu.chemin(line)
    m = x.modifiers.get(fx_turn.NAME)
    fc = next((d for d in x.animation_data.drivers if d.data_path == p), None) if x.animation_data else None
    if m and fc and [(k.co.x, k.co.y) for k in fc.keyframe_points] == list(enumerate(map(float, F), 1)) and fc.driver.variables[0].targets[0].data_path == q:
        return
    if m:
        x.driver_remove(p)
        x.modifiers.remove(m)
    m = x.modifiers.new(fx_turn.NAME, "GREASE_PENCIL_TIME")
    m.mode, m.show_expanded = "FIX", False
    x.modifiers.move(len(x.modifiers) - 1, 0)           # avant ce qui change la forme
    fc = jeu.pilote(x, p, "n", [("n", line, q)])
    fc.driver.type, fc.extrapolation = "SUM", "CONSTANT"
    for n, f in enumerate(F, 1):
        fc.keyframe_points.insert(n, f).interpolation = "CONSTANT"
    fx_turn.hush(x)


def relit(o):
    """Ses dessins ont peut-être changé → vrai si le jeu aussi"""
    L = cartes(o)
    if not L:                                           # plus rien de dessiné : on garde les numéros, les dessins peuvent revenir
        return False
    ids = [[c.sign, c.frames[0]] for c in L]
    done = jeu.accorde(o, ids, nomme(L), retrouve)
    monte(o)
    return done


def settle(scene):
    done = False
    for o in scene.objects:
        if o is not None and jeu.MARK in o and o.type == "GREASEPENCIL" and o.library is None and jeu.lu(o):
            if o.name not in _vus or o.data.name in _relire:
                _vus.add(o.name)
                _relire.discard(o.data.name)
                done |= relit(o)
    return done


@bpy.app.handlers.persistent
def _change(_scene, dg=None):
    for u in dg.updates if dg is not None else ():
        if isinstance(u.id, bpy.types.GreasePencil):
            _relire.add(u.id.original.name)


@bpy.app.handlers.persistent
def _oublie(*_a):
    _relire.clear()
    _vus.clear()


# ---------------------------------------------------------------- faire, défaire, choisir
def source(o, scene):
    """De quoi faire un jeu avec ce calque choisi : son dossier si c'en est un, ou lui-même s'il est dessiné ; sinon None"""
    if o is None or backstage(scene) or jeu.lu(o):
        return None
    return dossier.folder(o, scene) or (o if anim2d.drawn(o) and couleur.line_of(o) is None else None)


def faire(context, x):
    """Le dossier, ou le calque dessiné x, devient un jeu de dessins → (ce qui le commande, None), ou (None, ce qui l'empêche)"""
    scene, solo = context.scene, isinstance(x, bpy.types.Collection)
    if x.library or solo and "ak_cp" in (dossier.ctl(x) or ()):
        return None, "Ouvre d'abord cette compo : le jeu se fait dans la sienne"
    if solo:
        if len(jeu.membres(jeu.dossiers_lus.tree(scene), x)) < 2:
            return None, "Il faut au moins deux calques à montrer dans ce dossier"
        o = precomp.make(scene, x)
    else:
        o = x
        if any(k == "turn" for _i, k, _on in fx_pile.stack(o)):
            return None, "Enlève d'abord l'effet « Dessin au curseur » : il choisit déjà le dessin"
        if len(cartes(o)) < 2:
            return None, "Il faut au moins deux dessins différents sur ce calque"
    now = planche.now(o, cartes(o), scene) if not solo else None
    if jeu.marque(context, o) is None:
        return None, "Ce calque a déjà tous les effets qu'il peut porter"
    if solo:
        precomp.settle(scene)
    else:
        _vus.discard(o.name)
        settle(scene)
        if now is not None:                             # on part du dessin qu'on avait sous les yeux
            o[jeu.chemin(o)[2:-2]] = next((n for n, c in enumerate(cartes(o), 1) if c.sign == now.sign), 1)
            o.update_tag()
    T().refresh_visibility(scene)
    return o, None


def defaire(context, o):
    """Les calques, ou les cases, reprennent leur vie d'avant"""
    jeu.oublie(o)
    c = couleur.mate(o) if o.type == "GREASEPENCIL" else None
    for x in (o, c) if c else (o,) if o.type == "GREASEPENCIL" else ():
        fx_turn.build(x)
    precomp.settle(context.scene)
    T().refresh_visibility(context.scene)


def montre(context, o, n):
    """Montre le dessin n : la valeur, et une clé franche si le chronomètre est allumé"""
    p = jeu.chemin(o)
    fx.set_param(o, jeu.lu(o)["n"], fx_pile.spec(o, p)[2], n)
    return T().key_if_animated(context, o, p, None)


def register():
    jeu.APRES.append(settle)
    fx_turn.AUTRES.append(monte)
    bpy.app.handlers.depsgraph_update_post.append(_change)
    for h in ("load_post", "undo_post", "redo_post"):
        getattr(bpy.app.handlers, h).append(_oublie)


def unregister():
    jeu.APRES.clear()
    fx_turn.AUTRES.clear()
    for h, f in (("depsgraph_update_post", _change), ("load_post", _oublie), ("undo_post", _oublie), ("redo_post", _oublie)):
        L = getattr(bpy.app.handlers, h)
        if f in L:
            L.remove(f)
