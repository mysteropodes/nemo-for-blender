"""Précomposer en laissant les attributs dehors : tout ce qui est réglé ou animé sur un calque passe sur le contrôle de la compo posée à sa place.
Rien n'est recalculé : les mêmes courbes, pilotes, contraintes et expressions, portés par un autre objet. Le choix, la taille et le temps de la compo sont dans precomp_choix.py."""
import json
import re
import bpy
from mathutils import Matrix
from . import dossier, dossiers_lus, expr_commandes, expr_notes, fx, fx_pile, masques, matieres_copie, parents_lus, temps_lecture, tl_durees
from .dossier_effets import SPREAD
from .fx_color import COLORS
from .fx_table import CONTROL, FX, GEO, HOLES, L as LAYER
from .reperes import T

PLACE = ("location", "rotation_mode", "rotation_euler", "rotation_quaternion", "rotation_axis_angle", "scale", "delta_location", "delta_rotation_euler", "delta_rotation_quaternion", "delta_scale")
LOCKS = ("lock_location", "lock_rotation", "lock_scale")
WHOLE = {"ak_opacite", "ak_anc", "ak_anc0", "ak_3d", "ak_index", "ak_marques_calque", "ak_rove", "ak_traj", "ak_lien", "ak_mp", "ak_note"}
STATES = ("ak_flou", "ak_masse", "ak_scale_free", "ak_entree", "ak_sortie", "ak_teinte", "ak_teinte_choisie", "ak_duree", "ak_separe", "ak_plis")
REST = {"rotation_mode": "XYZ", "scale": (1, 1, 1), "delta_scale": (1, 1, 1), "rotation_quaternion": (1, 0, 0, 0), "delta_rotation_quaternion": (1, 0, 0, 0), "rotation_axis_angle": (0, 0, 1, 0)}
SHAPED = {"FOLLOW_PATH", "SHRINKWRAP", "CLAMP_TO"}      # contraintes qui lisent le dessin de leur cible, pas seulement sa place
LEAVES = {*SPREAD, "shadow", "glow"} - {"gwipe"}        # effets qui donnent la même image une fois sur la compo posée : mesuré un à un dans tests/t_precomp_choix.py
SPREADS, CORNERS = {"ramp", "quatre", "wipe", "radial", "hatch"}, {"pin", "bezier", "warp"}      # ils se placent d'après le contour final du calque ; d'après son contour avant déformation
FLAT = COLORS | HOLES | CONTROL                         # ils ne touchent pas au contour
EFFECT = r"effect\s*\(\s*(?:([\"'])((?:\\.|(?!\1).)*)\1|(\d+))\s*\)"
OWN = r"(?:text|content|mask|sourceRectAtTime|sampleImage)\b(?=\s*[.(])"      # ce qu'une expression lit du dessin lui-même


# ---------------------------------------------------------------- ce qui sort
def leaving(o):
    """Les effets qui passent sur la compo posée → (leurs numéros, les noms de ceux qui restent sur le contenu). Un effet ne sort que si aucun autre, resté dedans, ne vient après lui"""
    S, out, stay, free = fx_pile.stack(o), set(), [], True
    vif, before = o.type != "MESH" and alive(o), lambda a, b: a not in FLAT and (a not in GEO or GEO.index(a) < GEO.index(b))

    def may(i, kind):
        if kind not in LEAVES or fx_pile.aim(o, i, kind) or vif and kind in SPREADS | CORNERS:
            return False
        if kind in CORNERS and (o.type == "FONT" or any(on and n != i and before(q, kind) for n, q, on in S)):
            return False
        return kind != "warp" or not any(o.get(fx_pile.prop(i, p), 0) for p in ("style", "axe"))
    for i, kind, on in reversed(S):
        if kind in CONTROL or kind == "follow" or free and may(i, kind):
            out.add(i)
        elif on:
            free = False
            stay.insert(0, fx_pile.title(o, i, kind))
    held = _read_inside(o, out)                         # un curseur que lit encore un effet du contenu reste avec lui
    return out - held, stay


def alive(o):
    """Le contour de ce calque change-t-il d'une image à l'autre : ses points, sa taille, un effet animé qui le déforme ?"""
    if o.type == "GREASEPENCIL":
        return any(len(l.frames) > 1 for l in o.data.layers)
    own = lambda x: [c.data_path for c in T().curves_of(x)] + [d.data_path for d in (x.animation_data.drivers if x.animation_data else ())]
    kinds = {str(i): k for i, k, on in fx_pile.stack(o) if on}
    return any(own(x) for x in (o.data, getattr(o.data, "shape_keys", None)) if x) or any(kinds.get(m[1], "fill") not in FLAT for m in (re.match(r'\["fx(\d+)_', p) for p in own(o)) if m)


def _parts(o):
    """Le calque, son dessin et ses matières : tout ce qui part dans la compo"""
    L = [o, o.data, getattr(o.data, "shape_keys", None)]
    for s in getattr(o, "material_slots", ()):
        L += [s.material, s.material.node_tree] if s.material else []
    return [x for x in L if x is not None]


def _read_inside(o, out):
    kinds, names, held = {i: k for i, k, _on in fx_pile.stack(o)}, {}, set()
    for i in out:
        if kinds[i] in CONTROL:
            names.update({n: i for n in fx_pile.names(o, i, kinds[i])})
    go = goes(out)
    for x in _parts(o):
        for d in x.animation_data.drivers if x.animation_data else ():
            if x == o and go(d.data_path):
                continue
            for p in [t.data_path for v in d.driver.variables for t in v.targets if t.id == o]:
                m = re.match(r'\["fx(\d+)_', p)
                if m and int(m[1]) in out and kinds[int(m[1])] in CONTROL:
                    held.add(int(m[1]))
    for p, r in expr_notes.recs(o).items():
        if not go(p):
            held |= {names[m[2]] for m in re.finditer(EFFECT, r["t"]) if m[2] in names}
    return held


def goes(out, time=False):
    """Fonction chemin → ce réglage passe-t-il sur la compo posée ? out : les effets qui sortent ; time : la vitesse aussi"""
    def go(p):
        n = p[2:].partition('"')[0] if p.startswith('["') else ""
        if n:
            m = re.match(r"(?:fx(\d+)_|ak_crb(\d+)$)", n)
            return int(m[1] or m[2]) in out if m else n in WHOLE or n.startswith(parents_lus.INF) or time and n == "ak_remap"
        return p in PLACE or p.startswith("constraints[") and not p.startswith('constraints["AK Suivre')
    return go


# ---------------------------------------------------------------- d'un objet à l'autre
def _curves(who, act, slot, keep):
    ad = who.animation_data or who.animation_data_create()
    ad.action = act
    ad.action_slot = act.slots.get(slot)
    from .courbes import _drop
    for p, i in [(c.data_path, c.array_index) for c in T().curves_of(who)]:
        if not keep(p):
            _drop(who, p, i)
    if not T().curves_of(who):
        ad.action = None
        if not act.users:
            bpy.data.actions.remove(act)


def _props(k, x, go):
    for n in list(x.keys()):
        if go(f'["{n}"]'):
            v = x[n]
            k[n] = v.to_list() if hasattr(v, "to_list") else v.to_dict() if hasattr(v, "to_dict") else v
            try:
                k.id_properties_ui(n).update_from(x.id_properties_ui(n))
            except TypeError:                           # un texte, un objet : rien à en dire
                pass


def _drivers(k, x, o, go):
    """Les pilotes du calque, posés tels quels ; ce qu'ils lisaient de lui, ils le lisent sur la compo posée"""
    for d in x.animation_data.drivers if x.animation_data else ():
        if go(d.data_path) and not temps_lecture.ghost(d) and (d.data_path, d.array_index) != ("delta_location", 2):
            k.animation_data_create() if k.animation_data is None else None
            aim(k.animation_data.drivers.from_existing(src_driver=d), o, k, go, x)
    for d in [d for d in o.animation_data.drivers if go(d.data_path) and (d.data_path, d.array_index) != ("delta_location", 2)] if o.animation_data else ():
        o.animation_data.drivers.remove(d)


def aim(d, o, k, go, x=None):
    """Ce pilote lisait le calque : il lit la compo posée pour ce qui est sorti, le calque pour ce qui est resté dedans"""
    for v in d.driver.variables:
        for t in v.targets:
            if t.id is not None and t.id in (o, x):
                t.id = k if v.type != "SINGLE_PROP" or go(t.data_path) else o


def dress(k, c, x, o, go, out):
    """La compo posée prend tout ce que portait le calque. x : son cliché"""
    for p in PLACE:
        setattr(k, p, getattr(x, p))
    k.delta_location.z = 0                              # le rang dans la pile appartient au contenu
    for p in LOCKS:
        setattr(k, p, getattr(x, p))
    k.parent, k.parent_type, k.parent_bone, k.matrix_parent_inverse = x.parent, x.parent_type, x.parent_bone, x.matrix_parent_inverse
    _props(k, x, go)
    for q in x.constraints:
        if not q.name.startswith("AK Suivre"):          # refaites par l'effet
            k.constraints.copy(q)
    if x.type != "MESH" and "ak_anc0" in x:             # pour ses expressions, le zéro de l'ancrage reste celui du texte ou de la forme
        k["ak_anc_zero"] = list(x["ak_anc0"])
    k["ak_fx"] = json.dumps([q for q in fx_pile.stack(x) if q[0] in out])
    k["ak_fxn"] = {n: t for n, t in dict(x.get("ak_fxn", {})).items() if int(n) in out}
    ad = x.animation_data
    if ad and ad.action:
        slot = ad.action_slot.identifier if ad.action_slot else ""
        _curves(k, ad.action.copy(), slot, go)
        _curves(o, ad.action.copy() if ad.action.users - ad.action.use_fake_user > 2 else ad.action, slot, lambda p: not go(p))
    _drivers(k, x, o, go)
    with tl_durees.quiet():
        for p in STATES:
            setattr(k, p, getattr(x, p))
    T().show(k, [p for p in T().shown(x) if go(p)], keep=True)
    for a, b in ((x.ak_tl_in, k.ak_tl_in), (x.ak_tl_out, k.ak_tl_out)):
        for p in ("obj", "coll", "edge", "whole", "off", "last", "held"):
            setattr(b, p, getattr(a, p))
    masques.cede(x, o, k)
    if x.ak_teinte_choisie:
        c.ak_teinte, c.ak_teinte_choisie = x.ak_teinte, True
    c.ak_hide, c.ak_guide, c.ak_shy, c.ak_solo, c.ak_lock = not x.ak_visible, x.ak_guide, x.ak_shy, x.ak_solo, x.hide_select


def _flat(k):
    """À plat, l'échelle en Z d'une compo posée écarterait ses calques dans la pile : elle reste à 1"""
    if not k.get("ak_3d"):
        from .courbes import _drop
        if k.animation_data:
            if k.animation_data.action:
                _drop(k, "scale", 2)
            for d in [d for d in k.animation_data.drivers if (d.data_path, d.array_index) == ("scale", 2)]:
                k.animation_data.drivers.remove(d)
        k.scale.z, k.delta_scale.z, k.lock_scale[2] = 1, 1, True


def strip(o, k, go, out):
    """Le calque redevient un contenu brut, à sa place dans la compo posée"""
    o.constraints.clear()
    o.parent, o.parent_type, o.matrix_parent_inverse = k, "OBJECT", Matrix()
    for n in [n for n in o.keys() if go(f'["{n}"]') and n != "ak_opacite"]:
        del o[n]
    o.ak_orient = False
    for p in PLACE:
        z = o.delta_location.z
        setattr(o, p, REST.get(p, (0, 0, 0)))
        if p == "delta_location":
            o.delta_location.z = z
    for p in LOCKS:
        setattr(o, p, (False,) * 3)
    if "ak_opacite" in o:
        o["ak_opacite"] = 100.0
    o["ak_fx"] = json.dumps([q for q in fx_pile.stack(o) if q[0] not in out])
    if "ak_fxn" in o:
        o["ak_fxn"] = {n: t for n, t in dict(o["ak_fxn"]).items() if int(n) not in out}
    o.ak_mattes.clear()
    for l in (o.ak_tl_in, o.ak_tl_out):
        l.obj = l.coll = None
        l.edge, l.whole, l.held = "", False, False
    with tl_durees.quiet():
        o.ak_duree = False
        o.ak_visible, o.ak_guide, o.ak_shy, o.ak_solo, o.hide_select = True, False, False, False, False
    T().show(o, [p for p in T().shown(o) if not go(p)], keep=True)


def blend(o, c):
    """Le mode de fusion passe à la compo posée. La matière est d'abord à lui seul : un autre calque peut s'en servir"""
    from .garde_dessous import change, on
    from .fusion_ordre import special
    mode = special(o) or next((s.material.ak_mode for s in o.material_slots if s.material and s.material.ak_mode != "NORMAL"), None)
    if mode is None:
        return
    for s in matieres_copie.cases(o):
        if s.material and (s.material.ak_mode != "NORMAL" or on(s.material)):
            m, s.link = s.material.copy(), "OBJECT"
            avant, s.material = s.material, m
            matieres_copie.suit(o, {avant: m})
            change(m, False)
            m.ak_mode = "NORMAL"
    c.ak_mode = mode.removesuffix("+")
    if mode.endswith("+"):
        change(c, True)


# ---------------------------------------------------------------- ceux qui visaient le calque
def _blocks():
    """Tout ce qui peut porter un pilote"""
    D = bpy.data
    for n in ("objects", "node_groups", "meshes", "curves", "cameras", "lights", "worlds", "scenes", "shape_keys", "materials", "grease_pencils", "armatures"):
        for x in getattr(D, n, ()):
            yield x
            t = getattr(x, "node_tree", None)
            if t is not None:
                yield t


def follow(scene, x, o, k, c, go):
    """Enfants, caches, liens de temps, contraintes, pilotes et réglages d'effets des autres calques visent maintenant la compo posée. Ceux qui lisent le dessin même gardent le calque"""
    mine, listed = {x, o, k, *_parts(o)}, set(dossiers_lus.ordered(scene))

    def under(y):                                       # à plat, la profondeur ne vient plus que du rang de l'enfant : la compo posée n'en a pas
        m = y.matrix_parent_inverse.copy()
        if not k.get("ak_3d"):
            m[2][:], m[0][2], m[1][2] = (0, 0, 1, 0), 0, 0
        y.parent, y.matrix_parent_inverse = k, m
    for y in bpy.data.objects:
        if y in mine:
            continue
        if y.parent == o and (y in listed and y.parent_type == "OBJECT" and "ak_pin" not in y):
            y["ak_lien"] = 1
            under(y)
        H = y.get(parents_lus.KEY)
        for q in [H[n] for n in H.keys() if isinstance(H[n], bpy.types.Object) and H[n].parent == o] if isinstance(H, bpy.types.Object) else ():
            under(q)
        for q in (*y.ak_mattes, y.ak_tl_in, y.ak_tl_out):
            if q.obj == o:
                q.obj, q.coll = None, c
        for q in y.constraints:
            if getattr(q, "target", None) == o and q.type not in SHAPED and not q.name.startswith("AK Suivre"):
                q.target = k
        for i, kind, _on in fx_pile.stack(y):
            for p in [fx_pile.prop(i, q[0]) for q in FX[kind][3] if q[2] == LAYER] if kind in CONTROL else ():
                if y.get(p) == o:
                    y[p] = k
    for y in _blocks():
        if y not in mine and y.animation_data:
            for d in y.animation_data.drivers:
                aim(d, o, k, go)


def _told(o, out):
    """Les noms sous lesquels une expression peut citer un effet resté dedans, et le nom de chacun d'après son rang"""
    S = fx_pile.stack(o)
    stay = {n for i, kind, _on in S if i not in out for n in fx_pile.names(o, i, kind)} - {n for i, kind, _on in S if i in out for n in fx_pile.names(o, i, kind)}
    return stay, [fx_pile.title(o, i, kind) for i, kind, _on in S]


def mine(text, at, told):
    """Une expression partie sur la compo posée : ce qu'elle lisait d'un effet resté dedans, ou du dessin, elle le lit sur le contenu. at : comp("…").layer("…")"""
    stay, rank = told

    def one(m):
        n = m[3] if m[3] is not None else rank[int(m[4]) - 1] if m[4] and 0 < int(m[4]) <= len(rank) else None
        if n is None:
            return m[0]
        return (at + "." if n in stay else m[1] or "") + f'effect("{n}")'
    text = re.sub(r"(?<![\w.])(thisLayer\s*\.\s*)?" + EFFECT.replace(r"\1", r"\2"), one, text)
    return re.sub(r"(?<![\w.\"'])(?:thisLayer\s*\.\s*)?(" + OWN + ")", lambda m: f"{at}.{m[1]}", text)


def cited(text, old, new, at, stay, home, here):
    """layer("ancien") devient layer("compo posée"), ou le contenu devant un effet resté dedans et devant ce qui se lit dans le dessin. home : la compo du calque ; here : l'expression y est-elle aussi ?"""
    def one(m):
        if m[5] != old or m[3] != home and (m[3] is not None or not here):
            return m[0]
        q = re.match(r"\s*\.\s*(?:" + EFFECT + "|" + OWN + ")", text[m.end():])
        return at if q and (q[2] is None and q[3] is None or q[2] in stay) else f"{m[1]}layer({_str(new)})"
    return re.sub(r"((?:\bthisComp\s*\.\s*|\bcomp\s*\(\s*([\"'])((?:\\.|(?!\2).)*)\2\s*\)\s*\.\s*)?)\blayer\s*\(\s*([\"'])((?:\\.|(?!\4).)*)\4\s*\)", one, text)


def _str(name):
    return json.dumps(name, ensure_ascii=False)


def speech(scene, x, o, k, go, told):
    """Relève les expressions tant que tout est en place → la fonction qui les remet au bon endroit une fois la compo faite, et rend les noms de celles qui n'ont pas suivi"""
    old, R, N = o.name, expr_notes.recs(x), {}
    others = [(y, expr_notes.recs(y)) for y in bpy.data.objects if y not in (o, k, x) and expr_notes.KEY in y]
    expr_notes._save(o, {p: r for p, r in R.items() if not go(p)})
    try:
        N = json.loads(x.get("ak_links", "{}"))
    except ValueError:
        pass
    for who, yes in ((k, True), (o, False)):
        L = {p: v for p, v in N.items() if go(p) is yes}
        if L or "ak_links" in who:
            who["ak_links"] = json.dumps(L)

    def play(s, inner):
        lost, at = [], f"comp({_str(s.name)}).layer({_str(inner)})"
        for p, r in R.items():
            if go(p):
                expr_commandes.restore(k, p, {**r, "t": cited(mine(r["t"], at, told), old, k.name, at, told[0], scene.name, True)})
                if expr_notes.rec(k, p).get("err") and not r.get("err"):
                    lost.append(fx_pile.label(k, p))
        for y, Q in others:
            for p, r in Q.items():
                t = cited(r["t"], old, k.name, at, told[0], scene.name, y.name in scene.objects)
                if t != r["t"]:
                    expr_commandes.restore(y, p, {**r, "t": t})
                    if expr_notes.rec(y, p).get("err") and not r.get("err"):
                        lost.append(f"{y.name}, {fx_pile.label(y, p)}")
        _flat(k)
        return lost
    return play


def inward(o):
    """Les expressions restées dans le contenu qui lisent la place du calque, son opacité ou d'autres calques : elles n'ont plus rien à lire"""
    word = re.compile(r"(?<![\w.])(?:thisLayer\s*\.\s*)?(?:transform|position|scale|rotation|opacity|anchorPoint|toComp|toWorld|fromComp|marker|parent)\b|\blayer\s*\(")
    return [fx_pile.label(o, p) for p, r in expr_notes.recs(o).items() if word.search(r["t"])]


# ---------------------------------------------------------------- tout ensemble
def take_out(scene, o, c, x, time=False):
    """Laisse dehors les attributs de o, sur le contrôle du dossier c où il vient d'être rangé. x : sa copie, prise juste avant ; time : sa vitesse sort aussi
    → (effets restés dedans, expressions du contenu à revoir, ce qu'il faudra jouer pour les autres expressions : voir speech)"""
    k, (out, stay) = dossier.ctl(c), leaving(o)
    go, told = goes(out, time), _told(o, out)
    play = speech(scene, x, o, k, go, told)
    dress(k, c, x, o, go, out)
    follow(scene, x, o, k, c, go)
    strip(o, k, go, out)
    blend(o, c)
    _flat(k)
    k.ak_orient = x.ak_orient
    bpy.context.view_layer.update()
    fx.rebuild(o)
    fx.rebuild(k)
    return stay, inward(o), play
