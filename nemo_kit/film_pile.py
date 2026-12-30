"""La pile d'une compo filmée, dans la vue : quand un calque d'effets, un mode de fusion ou un dossier composé d'un bloc s'y trouve entre d'autres calques, elle se dessine par tranches, comme au rendu.
Rien n'est écrit dans la copie de travail de Blender (5.2 en tomberait) : une compo bien à plat se coupe par la projection, une compo en volume a une scène par tranche, avec ses seuls calques."""
import json
import bpy
import gpu
from . import film_effets
from .comp import drop_scene
from .film_marques import shots
from .fusion_ecran import _aside, _asides, _drop, _set
from .fusion_menage import empty
from .fusion_ordre import ASIDE, EXACT, MUTE, OPA, _eye, drawn, level, program, straight, tranchable, world
from .fusion_tranches import _slab, pile
from .fusion_vue import _effect
from .reperes import SHOT, TRANCHE

FAITE, RANG = "ak_film_pile", "ak_film_rang"            # sur la scène qui filme : ce dont ses tranches ont été faites ; sur une tranche : son numéro
_toiles = {"tour": 0, "off": {}}


def simple(prog):
    """Des calques, puis des effets qui passent sur tout : le compositeur de la scène suffit"""
    fx = [op != "(" and op[0] == "fx" for op in prog]
    return not any(op == "(" or op[0] in {"dim", ")"} or op[0] != "fx" and isinstance(op[2], str) for op in prog) and (True not in fx or all(fx[fx.index(True):]))


def plan(t):
    """Ce qu'il y a à dessiner pour cette scène, None quand une seule image suffit"""
    if t.camera is None:
        return None
    vl, was = t.view_layers[0], _eye[0]
    _eye[0] = vl.depsgraph                              # les positions que Blender ne recopie pas dans le projet
    try:
        objs = drawn(t, lambda o: o.visible_get(view_layer=vl))
        droit = straight(world(t.camera))
        way = droit or 1
        prog = program(t, objs, way)
        if not prog or simple(prog):
            return None
        cut, z = droit if tranchable(prog, objs, way) else 0, {o: level(o) * way for o in objs}
        return dict(prog=prog, cut=cut, eye=world(t.camera).translation.z, fx=[op[1] for op in prog if op[0] == "fx"],
                    parts=[[o for o in objs if op[0] <= z[o] < op[1]] for op in prog if _dessine(op)])
    finally:
        _eye[0] = was


def _dessine(op):
    return op != "(" and op[0] not in {"fx", "dim", ")"}


def _signe(t, p):
    if p is None:
        return ""
    return json.dumps(["plat", not t.render.film_transparent] if p["cut"] else [sorted(o.session_uid for o in L) for L in p["parts"]])


def tranches(t):
    return sorted((s for s in bpy.data.scenes if s.get(TRANCHE) == t), key=lambda s: s[RANG])


def prete(t, size):
    p = plan(t)
    return t.get(FAITE) == _signe(t, p) and (p is None or all(_set(o, size) for o in p["fx"]))


def prepare(t, size):
    """Minuteur : les scènes de travail de cette compo filmée, à jour"""
    p = plan(t)
    k = _signe(t, p)
    if t.get(FAITE) != k:
        range_(t)
        if p is None:
            film_effets.habille(t)
        else:
            t[EXACT] = 1.0                              # les calques d'un bloc laissent son opacité à l'image entière
            for n, L in enumerate(p["parts"]) if not p["cut"] else [(1, None)] * (not t.render.film_transparent):
                _tranche(t, n, L)
        t[FAITE] = k
    _asides(t, size, p["fx"] if p else [])


def _tranche(t, n, L):
    """L : les calques de cette tranche ; None : tous, sans le décor derrière"""
    s = t.copy()
    s.name = f"{t.name} {n}"
    for k in (SHOT, FAITE):
        if k in s:
            del s[k]
    s[TRANCHE], s[RANG] = t, n
    s.render.film_transparent = n > 0 or t.render.film_transparent
    if L is not None:
        empty(s)
        for o in [*(o for o in t.objects if o is not None and o.type in MUTE), *L]:
            s.collection.objects.link(o)
    s.view_layers[0].update()


def range_(t):
    """À appeler avant de jeter la scène qui filme, ou de la refaire"""
    film_effets.range_(t)
    for s in tranches(t):
        drop_scene(s)
    mine = set(t.objects)
    for s in [s for s in bpy.data.scenes if s.get(ASIDE) in mine and s[ASIDE] is not None]:
        _drop(s)
    if EXACT in t:
        del t[EXACT]


def suit(t):
    """Les tranches se mettent à l'image de la scène qui filme"""
    for s in tranches(t):
        if s.frame_current != t.frame_current:
            s.frame_current = t.frame_current
        s.view_layers[0].update()


def compose(t, p, sp, region, size, proj, dessine):
    """Pendant un dessin de la vue. dessine(scène, toile, projection) → la toile de l'image entière"""
    S, n = tranches(t), [q for q, op in enumerate(p["prog"]) if _dessine(op)]

    def coupe(op, i, top):
        i = n.index(i)
        if p["cut"]:
            s, q = S[0] if i and S else t, _slab(proj, p["eye"] * p["cut"], *op[:2])
        else:
            _toiles["tour"] = _toiles["tour"] % 99 + 1  # à projection égale, Blender garderait l'image d'une autre tranche
            s, q = S[i], _slab(proj, 0, -max(1000, t.camera.data.clip_end) - _toiles["tour"], -1)
        dessine(s, top, q)
    off = _toiles["off"]
    for k in [k for k in off if k not in bpy.data.scenes]:
        del off[k]
    dg = t.view_layers[0].depsgraph
    org = 0.0, 0.0, size[0] / t.render.resolution_x
    fin = pile(p["prog"], size, org, coupe,
               lambda o, src, dst: _effect((None, None, region, sp), o, src, dst, org, off),
               lambda k: k.evaluated_get(dg)[OPA])
    while True:
        try:
            next(fin)
        except StopIteration as e:
            return e.value

