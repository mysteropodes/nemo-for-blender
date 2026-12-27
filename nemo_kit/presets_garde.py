"""Garder et reposer un préréglage : des clés, des effets, l'animation d'un calque, des calques entiers ou toute une compo"""
import contextlib
import os
import bpy
import numpy as np
from . import autre_projet, comp, comp_layer, comp_lu, decor_marques, dossier, dossiers_lus, folders, precomp, presets, presets_film, presets_rayon as rayon, tl_keys
from .comp_copie import loose
from .empile import sync_stack
from .reperes import T

TEMP, HEAVY = "Nemo Kit – préréglage", 40e6             # au-delà de 40 Mo, une image reste à sa place sur le disque


# ---------------------------------------------------------------- une compo à part
def picked(context):
    """Les branches de la liste qui sont choisies, sans répéter ce qu'un dossier choisi contient déjà"""
    s = context.scene
    want = set(decor_marques.sans(None, T().picked_layers(context))) | {o for o in context.selected_objects if dossier.is_ctl(o)}

    def walk(nodes):
        out = []
        for n in nodes:
            if (dossier.ctl(n[1]) if n[0] == "COLL" else n[1]) in want:
                out.append(n)
            elif n[0] == "COLL":
                out += walk(n[2])
        return out
    return walk(dossiers_lus.tree(s))


@contextlib.contextmanager
def stage(context, nodes):
    """Une compo provisoire où il n'y a qu'une copie de ces calques → (compo, [les calques et dossiers du dessus], {original: copie})"""
    had = {k: set(getattr(bpy.data, k)) for k in autre_projet.KINDS if k != "shape_keys"}
    s = bpy.data.scenes.new(TEMP)
    try:
        comp.like(s, context.scene)
        s.render.film_transparent = False
        s.frame_set(context.scene.frame_current)
        with context.temp_override(scene=s, view_layer=s.view_layers[0]):
            made, twin = precomp.clone(nodes, s.collection)
            s.view_layers[0].update()
            loose(s, twin)
            folders.put(s, made)
            precomp.redo(s, twin)
            sync_stack(s)
            if any(isinstance(o, bpy.types.Object) and comp_lu.COMP in o for o in twin.values()):
                s[comp_layer.HERE] = 1
                s.view_layers[0].update()
                comp_layer.settle(s)
            yield s, made, twin
    finally:
        gone = [o for o in s.objects if o not in had["objects"]]
        comp.drop_scene(s)
        bpy.data.batch_remove(gone)
        for _ in range(12):                             # les dossiers, puis leurs matières, puis leurs images : ce qui n'a plus servi
            old = [x for k, was in had.items() for x in getattr(bpy.data, k) if x not in was and x.users - x.use_fake_user <= 0]
            if not old:
                break
            bpy.data.batch_remove(old)


@contextlib.contextmanager
def true_names(twin):
    """Le temps d'écrire le fichier, les copies portent les vrais noms"""
    P = [(o, n, o.name) for o, n in twin.items()]
    for k, (o, n, name) in enumerate(P):
        o.name = f"~{k}~"
        n.name = name
    try:
        yield
    finally:
        for k, (o, n, name) in enumerate(P):
            n.name = f"~{k}~"
            o.name = name


def _pictures(scenes):
    """Les images dont se servent ces compos, et les scènes 3D qu'elles montrent"""
    seen, out = set(), set()

    def walk(t):
        if t is None or t in seen:
            return
        seen.add(t)
        for n in t.nodes:
            if getattr(n, "image", None):
                out.add(n.image)
            walk(getattr(n, "node_tree", None))
    for s in {*scenes, *decor_marques.scenes3d(scenes)}:
        for o in s.objects:
            for m in o.material_slots:
                walk(m.material.node_tree if m.material else None)
            for m in o.modifiers:
                walk(getattr(m, "node_group", None))
    return out


def _painted(i):
    """La copie d'une image peinte et pas encore enregistrée : l'emballer elle-même ferait perdre la peinture"""
    A = np.empty(len(i.pixels), np.float32)
    i.pixels.foreach_get(A)
    n = bpy.data.images.new(i.name, *i.size, alpha=True, float_buffer=i.is_float)
    n.colorspace_settings.name, n.alpha_mode = i.colorspace_settings.name, i.alpha_mode
    n.pixels.foreach_set(A)
    n.pack()
    return n


def write(to, s):
    """Écrit cette compo, celles qui y sont posées et leurs images dans un seul fichier"""
    L, swap = [], []
    for i in _pictures({s, *comp_lu.parts(s)}):
        if i.is_dirty and i.source in {"FILE", "GENERATED"} and len(i.pixels):
            swap.append((i, _painted(i)))
            continue
        p = bpy.path.abspath(i.filepath) if i.source == "FILE" and i.packed_file is None else ""
        if p and os.path.isfile(p) and os.path.getsize(p) < HEAVY:
            try:
                i.pack()
                L.append(i)
            except RuntimeError:
                pass                                    # elle reste à sa place sur le disque
    for i, n in swap:
        i.user_remap(n)
    try:
        bpy.data.libraries.write(to, {s}, path_remap="ABSOLUTE", fake_user=False, compress=True)
    finally:
        for i, n in swap:
            n.user_remap(i)
            bpy.data.images.remove(n)
        for i in L:
            i.unpack(method="REMOVE")


# ---------------------------------------------------------------- garder
def fps_of(s):
    return s.render.fps / s.render.fps_base


def guess(context):
    """Ce qu'on veut sans doute garder, d'après ce qui est choisi"""
    L, on = picked(context), set(T().picked_layers(context))
    if any(q[0] in on for q in tl_keys.picked_keys_by_layer(context)):
        return "CLES"
    if not L:
        return "COMPO"
    o = L[0][1]
    return "ANIM" if len(L) == 1 and L[0][0] == "OBJ" and any(presets.read(o).values()) else "CALQUES"


def span(s, L, data=()):
    """Du début à la fin de ce qui bouge, sinon deux secondes"""
    X = [d.get("retard", 0) + t for d in data for c in d["cles"] for t in (c["k"][0][0], c["k"][-1][0])]
    return max(max(X, default=0) - min(X, default=0), .8 if X else 2.0) * fps_of(s)


def layers_span(s, objs):
    """L'entrée et la sortie de ces calques, dans la compo"""
    R = [T().span_of(o, s) for o in objs]
    a, b = max(s.frame_start, min(r[0] for r in R)), min(s.frame_end, max(r[1] for r in R))
    return a, max(a + 1, b)


def tops(nodes):
    return [dossier.ctl(n[1]) if n[0] == "COLL" else n[1] for n in nodes]


def film(key, s, a, b):
    """Rend la vignette d'un préréglage → l'image à montrer au repos. Un rendu qui échoue ne fait pas perdre le préréglage"""
    try:
        sheet, still = presets_film.shoot(s, a, b)
        presets_film.keep(sheet, presets.path(key, ".webp"))
        return still
    except (RuntimeError, OSError):
        return 0


def keep(context, name, home, genre, rest="LAST"):
    """Range un nouveau préréglage → sa clé. ValueError : il n'y a rien à garder, et le message le dit"""
    s, nodes = context.scene, picked(context)
    name = rayon.clean(name)
    if not name:
        raise ValueError("Donner un nom")
    d, key = {"genre": genre}, rayon.free(home, name)
    if genre in {"CLES", "EFFETS", "ANIM"}:
        L = list(dict.fromkeys(q[0] for q in tl_keys.picked_keys_by_layer(context))) if genre == "CLES" else [n[1] for n in nodes if n[0] == "OBJ"] or ([context.object] if context.object else [])
        both = [(presets.read(o, rest, genre), presets.moving(o, genre)[1]) for o in L]
        first = min((t for _q, t in both if t is not None), default=0)
        data = [q | ({"retard": (t - first) / fps_of(s)} if t is not None and t > first else {}) for q, t in both if any(q.values())]      # la cascade d'un calque à l'autre
        if not data:
            raise ValueError({"CLES": "Choisir d'abord des clés dans la timeline", "EFFETS": "Rien à garder : ce calque n'a pas d'effet"}.get(genre, "Rien à garder : ce calque n'a ni effet, ni clé, ni expression"))
        d.update(data[0] if len(data) == 1 else {"calques": data})
        a = s.frame_current if all(t is None for _q, t in both) else first
        rayon.write(key, d)
        with stage(context, [["OBJ", o] for o in L]) as (t, _made, _twin):
            still, long = film(key, t, a, a + span(s, L, data)), span(s, L, data)
    elif genre == "CALQUES":
        if not nodes:
            raise ValueError("Choisir d'abord des calques")
        a, b = layers_span(s, tops(nodes))
        with stage(context, nodes) as (t, _made, twin):
            with true_names(twin):
                os.makedirs(os.path.dirname(presets.path(key)), exist_ok=True)
                write(presets.path(key, ".blend"), t)
            d.update(compo=t.name, debut=(a - s.frame_start) / fps_of(s))
            still, long = film(key, t, a, b), b - a
    else:
        os.makedirs(os.path.dirname(presets.path(key)), exist_ok=True)
        write(presets.path(key, ".blend"), s)
        d.update(compo=s.name)
        still, long = film(key, s, s.frame_start, s.frame_end), s.frame_end - s.frame_start
    rayon.write(key, {**d, "repos": still, "duree": round(long / fps_of(s), 3)})
    return key


# ---------------------------------------------------------------- reposer
def on_layers(context, d, L, step=0):
    """Les clés et les effets, sur les calques choisis, à partir de la tête de lecture → ce qui n'a pas pu se poser"""
    t, s, lost, many = T(), context.scene, [], (d.get("calques") or [d])[:len(L)]
    first = min(q.get("retard", 0) for q in many)
    for n, o in enumerate(L):
        q = many[n % len(many)]
        lost += presets.apply(context, o, q, s.frame_current + n * step + (q.get("retard", 0) - first) * fps_of(s))
        t.show(o, list(dict.fromkeys([*t.shown(o), *[c["p"] for c in q.get("cles", []) if not c["p"].startswith("[")]])))
    s.frame_set(s.frame_current)
    t.redraw()
    return lost


def back(context, key, d):
    """Des calques, ou une compo : ils reviennent dans la compo ouverte, à la tête de lecture"""
    s, src = context.scene, presets.path(key, ".blend")
    if d["genre"] == "COMPO":
        new = autre_projet.whole(context, src, d["compo"], False)
        return [comp_layer.place(context, new, frame=s.frame_current)]
    was = set(s.objects)
    autre_projet.layers(context, src, d["compo"], title=rayon.title(key))
    L = [o for o in s.objects if o not in was and not dossier.inner(o)]
    first = T().picked_layers(context) or L
    by = s.frame_current - s.frame_start - round(d.get("debut", 0) * fps_of(s))
    if by:
        for o in first:
            T().move_span(o, by, True)                  # avec ses clés, sa vidéo, et tout ce que contient un dossier
        s.frame_set(s.frame_current)
        T().refresh_visibility(s)
    return first
