"""Effets à la manière d'After : une pile par calque, réglages animables rangés dans le calque lui-même.
Chaque réglage est une propriété « fx<numéro>_<réglage> » de l'objet ; matières, géométrie et composite la lisent."""
import json
import bpy
from . import curves, decor_marques, fx_dosage_lu, fx_feu, fx_grains_trace, fx_grains_vie, fx_juste, fx_pile
from .fx_pile import AIM, AIMED, able, aim, aimed, carte, cast, clamp, fits, full, hold, items, label, names, needs, params, path, paths, prop, rename, spec, spoken, stack, swatch, title, unique, where
from .fx_table import C, CATS, CHOICE, CONTROL, F, FINE, FREE, FX, GEO, GRID, GROUP, GROUPED, I, ITEMS, J, L, OLD, PATHS, S, SLOTS, STEP, STILL, TITLES, WORDS, bad, editing, neuf
from .reperes import T, scenes


def put_text(o, i, q, v):
    """Un texte, ou une donnée écrite en JavaScript. Rend pourquoi elle ne va pas, ou rien : l'ancienne reste alors en place"""
    from . import expr_notes, exprs, fx_lut
    if q[0] == "fichier":
        err = fx_lut.give(o, i, str(v))
        if err is None:
            rebuild(o)
        return err
    v, k = str(v), (o.name, i)
    err = exprs.wrong(next(s[1] for s in stack(o) if s[0] == i), v) if q[2] == J else None
    if err:
        bad[k] = v, err
        return err
    bad.pop(k, None)
    if q[0] == "elements":
        v = "\n".join([t.strip() for t in v.split("\n") if t.strip()][:ITEMS]) or "1"
    o[prop(i, q[0])] = v
    if q[0] == "elements" and not expr_notes.on(o, path(i, "choix")):
        o[prop(i, "choix")] = min(o.get(prop(i, "choix"), 1), len(items(o, i)))
    decor_marques.rafraichit(o)
    return None


def set_param(o, i, q, v):
    from . import expr_notes, exprs, matiere3d
    if q[2] in {S, J}:
        return put_text(o, i, q, v)
    neuf = q[2] != L and prop(i, q[0]) not in o         # un réglage arrivé après l'effet, dans un projet d'avant : ni ses voisins ni ses nœuds n'y sont
    if neuf or matiere3d.a_nous(o):
        complete(o)
    if q[2] == L:
        if v is None:
            o.pop(prop(i, q[0]), None)
        else:
            o[prop(i, q[0])] = v
        decor_marques.rafraichit(o)
        if q[0] != "calque":                            # une carte se branche dans la matière ou la géométrie
            rebuild(o)
        return
    v = cast(q, v, o, i)
    p = path(i, q[0])
    if q[0] in {"colonnes", "rangees"}:
        from .fx_maille import resize
        resize(o, i, q[0], int(v))
    if expr_notes.on(o, p):
        v = [exprs.nudge(o, p, k, w) for k, w in enumerate(v)] if q[2] == C else cast(q, exprs.nudge(o, p, None, v), o, i)
    if q[0] == "genre" and (3 in (v, o.get(prop(i, q[0])))) and any(n == i and k == "tube" for n, k, _on in stack(o)):      # un ressort est plus serré qu'une corde : sa longueur de tour suit, si elle n'a pas été touchée
        a, b = (110.0, 45.0) if v == 3 else (45.0, 110.0)
        if o.get(prop(i, "tour")) == a:
            o[prop(i, "tour")] = b
    o[prop(i, q[0])] = v
    decor_marques.rafraichit(o)
    if neuf or any((k, q[0]) in CHOICE for n, k, _on in stack(o) if n == i):
        rebuild(o)


def complete(o):
    """Un effet posé par une version d'avant reçoit les réglages arrivés depuis"""
    for i, kind, _on in stack(o):
        if kind == "glow" and prop(i, "strength") in o:      # posée par la 0.7.0 dans un Blender anglais, sous un nom que la matière ne lisait pas
            old = o.pop(prop(i, "strength"))
            declare(o, i, next(q for q in FX[kind][3] if q[0] == "force"))
            o[prop(i, "force")] = old
        for q in FX[kind][3]:
            if q[2] != L and prop(i, q[0]) not in o:
                declare(o, i, q)


def save(o, st):
    o["ak_fx"] = json.dumps(st)
    rebuild(o)


def rebuild(o):
    """Reconstruit tout ce que la pile du calque demande : matière, géométrie, ou composite de la compo."""
    from . import dossier, follow, fx_build, fx_color, fx_comp, fx_shift, fx_turn, matiere3d
    complete(o)
    if matiere3d.a_nous(o):
        matiere3d.refait(o)
        return
    follow.build(o)
    fx_turn.build(o)
    if dossier.is_ctl(o):
        fx_pile.REFAIRE[0](o)
        return
    if o.get("ak_adjust"):
        decor_marques.rafraichit(o)                                  # sinon les réglages tout neufs se lisent à zéro
        for s in scenes(o):
            fx_comp.build(s)
        return
    fx_build.build(o)
    fx_color.build(o)
    fx_shift.sweep()
    decor_marques.rafraichit(o)


def declare(o, i, q):
    name = prop(i, q[0])
    o[name] = tuple(float(c) for c in q[3]) if q[2] == C else cast(q, q[3])
    ui = o.id_properties_ui(name)
    if q[2] == C:
        ui.update(subtype="COLOR", min=0.0, max=1.0, description=q[1])
    elif q[2] in {S, J}:
        ui.update(description=q[1])
    else:
        ui.update(description=q[1], **{k: type(o[name])(v) for k, v in (("min", q[4]), ("max", q[5])) if v is not None})


def add(context, o, kind, most=SLOTS):
    st = stack(o)
    i = next((n for n in range(1, most + 1) if n not in {s[0] for s in st}), None)
    if i is None:
        return None
    for q in FX[kind][3]:
        if q[2] != L:
            declare(o, i, q)
    if kind in FINE:
        o[prop(i, "qualite")] = 1.0
    fx_juste.marque(o, i, kind)
    if kind in GROUP:                                   # effect("Point")(1) est le point entier ; dans un projet d'avant la 0.8, c'était X seul
        o[prop(i, "groupe")] = 1
    if kind == "curves":
        curves.tree(o, i)
    if kind == "grains":
        fx_grains_vie.tree(o, i)
    if kind == "texte":
        from .text_range import start
        start(o, i)
    begin(o, i, kind)
    save(o, st + [[i, kind, True]])
    if kind in CONTROL:
        unique(o, i, kind)
    return i


def begin(o, i, kind):
    """Les réglages de départ que l'effet prend sur son calque : ses couleurs, sa taille, son milieu"""
    if kind == "turn":
        from .fx_turn import start
        start(o, i)
    if kind == "rough":
        from .fx_rough import start
        start(o, i)
    if kind == "boite":
        from .boite_pose import dress
        dress(o, i, "simple")
    if kind == "cloneur":
        from . import cloneur_pose
        cloneur_pose.start(o, i)
    if kind == "feu":
        fx_feu.debut(o, i)
    if kind in {"tube", "extrude"}:
        tones(o, i, kind)
    if kind == "forme":
        from . import fx_forme
        fx_forme.start(o, i)
    if kind == "degrade":
        from . import fx_degrade
        fx_degrade.start(o, i, *scenes(o)[:1])
    from .fx_plus import start
    start(o, i, kind)


def reset(o, i, kind):
    """Les réglages tels qu'à la pose de l'effet"""
    for q in sorted(FX[kind][3], key=lambda q: q[2] != S):      # la liste des éléments avant le choix, qui s'y limite
        set_param(o, i, q, neuf(kind, q))
    if kind == "curves":
        for c in range(4):
            curves.shape(o, i, [(0, 0), (1, 1)], c)
    if kind == "grains":
        fx_grains_vie.write(fx_grains_vie.tree(o, i), fx_grains_vie.START)
    forget(o, i, fx_dosage_lu.TOUT)
    if kind == "boite":                                 # son modèle repart des couleurs du calque
        o.pop(prop(i, "modele"), None)
    begin(o, i, kind)
    save(o, stack(o))


def tones(o, i, kind):
    """Tube et extrusion partent des couleurs du calque : celle du trait, sinon celle de la forme"""
    from .aplats import flat_color
    s = next((n for n, k, on in stack(o) if k == "stroke" and on), None)
    c = flat_color(o)
    if kind == "tube" and s:
        c = tuple(o.get(prop(s, "couleur"), c))[:3]
        o[prop(i, "largeur")] = max(36.0, o.get(prop(s, "largeur"), 8.0) * 1.5)
        o[prop(i, "fond")] = float(o.get(prop(s, "fond"), 0.0))
    dark = tuple(v * k + a for v, k, a in zip(c, (.24, .16, .3), (.006, 0, .02)))      # une ombre un peu violette, jamais grise
    o[prop(i, "couleur")] = (*(c if kind == "tube" else (v * .7 + .3 for v in c)), 1.0)
    o[prop(i, "ombre")] = (*dark, 1.0)


def zone(context, L, i_of):
    """La zone de l'effecteur : le nul choisi avec les calques, sinon un nouveau, posé sur eux. Un seul nul pour tous"""
    from . import cadres
    from .empile import add_layer
    z = next((o for o in context.selected_objects if o.type == "EMPTY" and "ak_ctl" not in o and not o.get("ak_adjust")), None)
    if z is None:
        z = bpy.data.objects.new("Zone", None)
        z.empty_display_type, z.empty_display_size = "PLAIN_AXES", .25
        at = sum((cadres.center(o) for o in L[1:]), cadres.center(L[0])) / len(L)
        add_layer(context, z)
        z.location = (at.x, at.y, 0)
    for o in L:
        if o in i_of and able(o, "effector", z):
            set_param(o, i_of[o], FX["effector"][3][0], z)


def forget(o, i, only=()):
    """Retire du calque les réglages de cet effet, ou seulement ceux-là, avec leurs expressions et leurs clés"""
    from . import expr_notes, exprs
    from .courbes import _drop
    mine = lambda k: k.startswith(f"fx{i}_") and (not only or k.partition("_")[2] in only)
    for p in [p for p in expr_notes.recs(o) if mine(p[2:-2])]:
        exprs.remove(o, p)
    for k in [k for k in o.keys() if mine(k)]:
        if o.animation_data and o.animation_data.action:
            _drop(o, f'["{k}"]')
        del o[k]


def drop(o, i):
    from .tl_data import plie
    if str(i) in o.get("ak_fxn", {}):
        rename(o, i, "") if any(n == i for n, _k, _on in stack(o)) else o["ak_fxn"].pop(str(i))
    bad.pop((o.name, i), None)
    if o.ak_plis:                                       # le prochain effet qui prendra ce numéro s'ouvre
        plie(o, [f"FX{i}", f"V{i}"], False)
    forget(o, i)
    links = json.loads(o.get("ak_teintes", "{}"))       # ses liens avec la palette partent aussi : l'effet qui prendra ce numéro n'en hérite pas
    if any(k.startswith(f"fx{i}_") for k in links):
        o["ak_teintes"] = json.dumps({k: v for k, v in links.items() if not k.startswith(f"fx{i}_")})
    curves.drop(o, i)
    fx_grains_vie.drop(o, i)
    fx_grains_trace.forget(o, i)
    fx_feu.oublie(o, i)


def adjust_layer(context):
    """Calque d'effets : un nul invisible dont les effets touchent ce qui est dessous."""
    from .empile import add_layer
    o = bpy.data.objects.new("Calque d'effets", None)
    o.empty_display_type, o.empty_display_size = "PLAIN_AXES", .0001
    o["ak_adjust"], o["ak_vis"] = True, 1.0
    add_layer(context, o)
    if T():
        T().ensure_opacity(o)
    else:
        o["ak_opacite"] = 100.0
    return o
