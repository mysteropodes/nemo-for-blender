"""Ce que les scripts d'After demandent, fait sur les compositions de Blender. Appelé par scripts.py, toujours dans le fil principal."""
import os
import bpy
from mathutils import Matrix, Vector
from . import dossier, dossiers_lus, expr_commandes, expr_notes, expr_valeurs, exprs, folders, fx, fx_pile, fx_table, langue, marques, marques_calque, mattes, parents_passages, reperes, source_text, text_lu, text_prets, traj, traj_cles
from .cherche import CMDS
from .comp import PX, drop_scene
from .langue import ailleurs
from .reperes import T
from .script_calques import add, only, parent, put, read
from .script_cles import auto, curves, ease, frames, interp, key_of, pts, set_ease, set_interp, value, write
from .script_formes import content, draw_content, mask, mask_mode, pose
from .script_reperes import _known, f2t, fps, here, home, layer, note, order, paint, scene, space, spot, t2f


# ---------------------------------------------------------------- effets
def effects(o):
    """[rang, sorte, allumé, nom, nom de script, réglages, réglages que ce calque ne montre pas]"""
    return [[i, k, bool(on), fx_pile.title(o, i, k), fx_table.TITLES.get(k, (fx_table.FX[k][0],))[-1], [[q[0], q[1], [*fx_table.WORDS.get((k, q[0]), ()), *ailleurs(q[1])], q[2]] for q in fx_pile.params(k, o, i) if q[2] not in {fx_table.S, fx_table.J}], caches(o, i, k)] for i, k, on in fx_pile.stack(o) if k in fx_table.FX]



def caches(o, i, k):
    """Les réglages qu'un calque ne montre pas : [clé, nom, autres noms, genre, s'écrit quand même ?, valeur]"""
    vus = {q[0] for q in fx_pile.params(k, o, i)}
    return [] if k == "texte" else [[q[0], q[1], [*fx_table.WORDS.get((k, q[0]), ())], q[2], k in fx_pile.TABLES, q[3]] for q in fx_table.FX[k][3] if q[0] not in vus and q[2] in {fx_table.F, fx_table.C}]


def find_fx(name):
    n = name.lower().strip()
    for k, v in fx_table.FX.items():
        if n in {x.lower() for x in (v[0], *fx_pile.spoken(k))}:
            return k
    return {"adbe box blur2": "blur", "fast blur": "blur", "adbe fast blur": "blur", "gaussian blur": "blur", "adbe gaussian blur": "blur", "adbe motion blur": "dblur", "adbe brightness & contrast 2": "bright", "adbe invert": "invert", "adbe tile": "tile",
            "adbe stroke": "stroke", "adbe ramp": "ramp", "gradient ramp": "ramp", "adbe wave warp": "wave", "adbe twirl": "twirl", "adbe bulge": "bulge", "adbe mosaic": "mosaic", "adbe echo": "echo", "adbe posterize time": "poster", "adbe corner pin": "pin",
            "adbe displacement map": "disp", "adbe easy levels2": "levels", "adbe pro levels2": "levels", "adbe curvescustom": "curves", "adbe noise": "grain", "adbe slider control": "slider"}.get(n) if n else None


# ---------------------------------------------------------------- les demandes
COMPO = {"comps", "active", "medias", "newcomp", "delcomp", "open", "cget", "cput", "layers", "inside", "select", "add", "precomp", "menu", "run", "marks", "mark", "unmark", "effects", "note"}
EFFETS = {"fx", "addfx", "canfx", "fxput", "target", "settarget"}
TEXTE = {"font", "setfont"}


def host(op, *a):
    if op in COMPO:
        return _compo(op, *a)
    o = layer(a[0])
    if home(o) != bpy.context.scene:                    # une compo fermée a sa propre taille : une position s'y lit et s'y écrit d'après elle
        with here(home(o)):
            return _un(o, op, *a)
    return _un(o, op, *a)


def _un(o, op, *a):
    if op in EFFETS:
        return _effet(o, op, *a)
    if op in TEXTE:
        return _texte(o, op, *a)
    return _calque(o, op, *a)


def _compo(op, *a):
    """Une demande qui vise la composition ou le projet"""
    s0 = bpy.context.scene
    if op == "comps":
        return [s.session_uid for s in sorted(bpy.data.scenes, key=lambda s: s.name) if reperes.in_comp(s)]
    if op == "active":
        return s0.session_uid if reperes.in_comp(s0) else None
    if op == "medias":
        return [[i.session_uid, i.name, bpy.path.abspath(i.filepath), i.size[0], i.size[1], i.source == "MOVIE", i.frame_duration if i.source == "MOVIE" else 0] for i in bpy.data.images if i.filepath and i.source in {"FILE", "MOVIE", "SEQUENCE"} and i.type != "RENDER_RESULT"]
    if op == "newcomp":
        from . import comp
        n, w, h, dur, f = a
        if None in (w, h, dur, f):                          # dit avant de créer la scène : elle resterait, vide
            raise ValueError("addComp : il manque la taille, la durée ou la cadence")
        s = bpy.data.scenes.new(n)
        comp.setup(s, int(w), int(h), max(1.0, float(f)), dur, (0, 0, 0), "2D")
        if hasattr(s, "ak_timeline"):
            s.ak_timeline = True
        return s.session_uid
    if op == "delcomp":
        s = scene(a[0])
        for o in list(s.objects):
            if len(o.users_scene) == 1:
                bpy.data.objects.remove(o)
        drop_scene(s)
        return None
    if op == "open":
        if bpy.context.window:
            bpy.context.window.scene = scene(a[0])
        return None
    if op in {"cget", "cput", "layers", "select"}:
        s = scene(a[0])
        if op == "layers":
            return [o.session_uid for o in order(s)]
        if op == "select":
            for o in order(s):
                if o.select_get() != (o.session_uid in a[1]) and not o.hide_select:
                    o.select_set(o.session_uid in a[1])
            return None
        return comp_get(s, a[1]) if op == "cget" else comp_put(s, *a[1:])
    if op == "inside":                                  # le contenu d'un dossier fait par precompose()
        c = dossier.folder_any(layer(a[1]))
        return [o.session_uid for o in order(scene(a[0])) if c and o.name in c.all_objects and o != layer(a[1])]
    if op == "add":
        return add(scene(a[0]), a[1], a[2])
    if op == "precomp":
        s = scene(a[0])
        L = [o for o in (layer(i) for i in a[1])]
        with here(s):                                   # la compo du script, pas celle qu'on voit
            c = folders.new(bpy.context, L, a[2] or "Précomp")
        k = dossier.ctl(c)
        if a[2] and a[2] not in bpy.data.collections:
            c.name = a[2]
        return k.session_uid if k else None
    if op == "menu":
        return menu(a[0])
    if op == "run":
        return run_menu(a[0])
    if op == "marks":
        return [[f2t(s0, m.frame), m.name] for m in sorted(s0.timeline_markers, key=lambda m: m.frame)]
    if op == "mark":
        f = round(t2f(s0, a[0]))
        marques.sweep(s0)
        m = next((m for m in s0.timeline_markers if m.frame == f), None) or s0.timeline_markers.new(a[1], frame=f)
        m.name = a[1]
        return None
    if op == "unmark":
        for m in [m for m in s0.timeline_markers if abs(f2t(s0, m.frame) - a[0]) < .5 / fps(s0)]:
            s0.timeline_markers.remove(m)
        return None
    if op == "effects":
        return [[v[0], fx_table.TITLES.get(k, (v[0],))[-1], v[1]] for k, v in fx_table.FX.items()]
    if op == "note":
        return note(a[0])


def _calque(o, op, *a):
    """Une demande qui vise un calque ; ce qui n'est pas nommé ici est une propriété"""
    s0 = bpy.context.scene
    if op == "get":
        return read(o, a[1])
    if op == "put":
        return put(o, a[1], a[2])
    if op == "parent":
        return parent(o, layer(a[1]) if a[1] else None, a[2])
    if op == "lmarks":
        return [list(m) for m in marques_calque.told(o, s0)]
    if op in ("lmark", "lunmark"):
        f = round(t2f(s0, a[1]))
        rest = [m for m in marques_calque.of(o) if m["f"] != f]
        marques_calque.put(o, rest + ([{"f": f, "d": round(float(a[3]) * fps(s0)), "t": str(a[2]), "c": None}] if op == "lmark" else []))
        return None
    if op == "move":
        s = home(o)
        up = dossiers_lus.parents(dossiers_lus.tree(s))
        x = layer(a[1]) if a[1] else None
        L = [q for q in order(s) if q != o]
        if x is None:
            if not L:
                return None
            x = L[0] if not a[2] else L[-1]
        folders.put(s, [o], up.get(x), x, bool(a[2]))
        T().renumber(bpy.context, dossiers_lus.ordered(s)) if s == s0 else None
        return None
    if op == "dup":
        return only(o, lambda: bpy.ops.nemo_kit.duplicate(calque=True))[0].session_uid
    if op == "del":
        _known.pop(a[0], None)
        from . import precomp
        if dossier.is_ctl(o):
            precomp.wipe(home(o), dossier.folder(o))
        else:
            parents_passages.leave(home(o), o)
            for c in [c for c in o.children if "passages" not in c]:
                parent(c, None)
            bpy.data.objects.remove(o)
        return None
    if op == "rect":
        f = home(o).frame_current
        if o.type == "FONT" and o.data.body != "" and len(a) > 1:
            bpy.context.view_layer.update()
        x, y, w, h = expr_valeurs.rect(o)
        A = space(o)
        return {"left": x + A[0], "top": y + A[1], "width": w, "height": h} if f is not None else None
    if op == "mat":
        s = home(o)
        x, y = s.render.resolution_x / 2, s.render.resolution_y / 2
        A = space(o)
        m = Matrix(((PX, 0, 0, x), (0, -PX, 0, y), (0, 0, -PX, 0), (0, 0, 0, 1))) @ exprs.matrix(o, t2f(s, a[1])) @ Matrix.Diagonal((1 / PX, -1 / PX, -1 / PX, 1)) @ Matrix.Translation((-A[0], -A[1], 0))
        return [list(r) for r in (m.inverted_safe() if a[2] else m)[:3]]
    if op == "matte":
        if a[1] is None:
            return mattes.free(o) and None
        err = mattes.give(bpy.context, o, layer(a[1]), a[2], a[3])
        if err:
            raise ValueError(err)
        return None
    if op == "pose":
        return pose(layer(a[0]), *a[1:])
    if op == "content":
        return content(o)
    if op == "setcontent":
        return draw_content(o, a[1])
    if op == "mask":
        return mask(o, *a[1:])
    if op == "maskset":
        return mask_mode(o, *a[1:])
    return props(o, op, *a[1:])


def _effet(o, op, *a):
    """Les effets d'un calque"""
    if op == "fx":
        return effects(o)
    if op == "addfx":
        k = find_fx(a[1])
        if k is None or not (k in fx_table.CONTROL or fx_pile.fits(o, k)):
            raise ValueError(f"L'effet « {a[1]} » n'existe pas ici" if k is None else f"« {fx_table.FX[k][0]} » ne se pose pas sur ce calque")
        return fx.add(bpy.context, o, k)
    if op == "canfx":
        k = find_fx(a[1])
        return bool(k and (k in fx_table.CONTROL or fx_pile.fits(o, k)))
    if op == "fxput":
        st = fx_pile.stack(o)
        if a[2] == "name":
            return fx_pile.rename(o, a[1], str(a[3]))
        if a[2] == "enabled":
            return fx.save(o, [[i, k, bool(a[3]) if i == a[1] else on] for i, k, on in st])
        if a[2] == "items":
            return fx.put_text(o, a[1], fx_table.FX["menu"][3][1], "\n".join(str(t).replace("\n", " ") for t in a[3]))
        if a[2] == "use":                               # la propriété d'un animateur de texte : sans elle dans sa liste, ses clés ne font rien
            text_prets.set_use(o, a[1], [*text_lu.used(o, a[1]), *a[3]])
            return fx.save(o, st)
        if a[2] == "remove":
            fx.drop(o, a[1])
            return fx.save(o, [x for x in st if x[0] != a[1]])
        if a[2] == "move":
            x = next(x for x in st if x[0] == a[1])
            st.remove(x)
            st.insert(max(0, a[3] - 1), x)
            return fx.save(o, st)
    if op == "target":
        q = o.get(a[1])
        return read(q, "index") if isinstance(q, bpy.types.Object) else 0
    if op == "settarget":
        z = fx_pile.spec(o, f'["{a[1]}"]')
        L = order(home(o))
        return fx.set_param(o, z[0], z[2], L[a[2] - 1] if 1 <= a[2] <= len(L) else None)
    return props(o, op, *a[1:])


def _texte(o, op, *a):
    """La police et la mise en page d'un texte"""
    if op == "font":
        d = o.data
        from .aplats import flat_color
        return {"fontSize": d.size * PX, "font": d.font.name if d.font else "", "fillColor": [round(c, 5) for c in flat_color(o)[:3]], "tracking": (d.space_character - 1) * 1000, "leading": d.space_line * d.size * PX, "justification": d.align_x}
    if op == "setfont":
        d, n, v = o.data, a[1], a[2]
        if n == "fontSize":
            d.size = float(v) / PX
        elif n == "fillColor":
            paint(o, v)
        elif n == "tracking":
            d.space_character = 1 + float(v) / 1000
        elif n == "leading":
            d.space_line = float(v) / PX / d.size
        elif n == "justification":
            d.align_x = v
        elif n == "font":
            f = next((f for f in bpy.data.fonts if f.name == v), None)
            if f:
                d.font = f
            else:
                note(f"police {v}")
        return None


def props(o, op, k, *a):
    s, (p, _i) = home(o), spot(o, k)
    if op == "val":
        return value(o, k, a[0], bool(a[1]) if len(a) > 1 else False)
    if op == "keys":
        return [f2t(s, f) for f in frames(o, k)]
    if op == "set":
        return write(o, k, a[0], a[1])
    if op == "setat":
        return write(o, k, a[1], f2t(s, key_of(o, k, a[0])))
    if op == "unkey":
        f = key_of(o, k, a[0])
        if len(frames(o, k)) == 1:
            v = value(o, k, f2t(s, f), True)
            source_text.clear(o) if k == "X" else [_wipe(o, c) for c in curves(o, k)]
            return write(o, k, v) if k != "X" else setattr(o.data, "body", v)
        for c in (curves(o, k) if k != "X" else T().curves_for(o, p)):
            for q in [q for q in c.keyframe_points if abs(q.co.x - f) < .02]:
                c.keyframe_points.remove(q)
            c.update()
        return None
    if op == "expr":
        r = expr_notes.rec(o, p)
        if r:
            return [r["t"], r["on"], r.get("err") or ""]
        from . import liens_lus, links
        t = liens_lus.notes(o).get(p) if hasattr(links, "notes") else None
        return [t["text"], True, ""] if t and t.get("text") else ["", True, ""]
    if op == "setexpr":
        if not str(a[0]).strip():
            return exprs.remove(o, p)
        err = expr_commandes.put(o, p, str(a[0]).replace("\r\n", "\n").replace("\r", "\n"))
        if err:
            note(f"expression sur « {o.name} » : {err}")
        return None
    if op == "exprs":
        return expr_commandes.switch(o, p, bool(a[0])) if expr_notes.rec(o, p) else None
    if op == "ease":
        return ease(o, k, *a)
    if op == "setease":
        return set_ease(o, k, *a) if k != "X" else None
    if op == "interp":
        return interp(o, k, *a)
    if op == "setinterp":
        return set_interp(o, k, *a) if k != "X" else None
    if op == "auto":
        return auto(o, k, a[0])
    if op == "tan":
        v = traj_cles.tangents(o, key_of(o, k, a[0])) if traj_cles.on(o) else (Vector((0, 0, 0)), Vector((0, 0, 0)))
        return [[q.x * PX, -q.y * PX, 0.0] for q in v]
    if op == "settan":
        f = key_of(o, k, a[0])
        traj.adopt(o)
        q = [Vector((v[0] / PX, -v[1] / PX, 0)) for v in a[1:3]]
        traj_cles.set_tangents(o, f, *q)
        return traj.settle(o, True)
    if op == "smooth":
        traj.adopt(o)
        return traj.smooth(o, [key_of(o, k, a[0])]) and None
    if op == "rove":
        f = key_of(o, k, a[0])
        if len(a) == 1:
            return any(traj.roving(q) for _c, q in pts(o, k, f))
        traj.adopt(o)
        for _c, q in pts(o, k, f):
            traj.set_roving(q, a[1])
        traj.rove(o, traj_cles.curves(o))
        return traj.settle(o, True)
    if op == "keysel":
        f = key_of(o, k, a[0])
        L = pts(o, k, f)
        if len(a) == 1:
            return any(q.select_control_point for _c, q in L)
        for _c, q in L:
            q.select_control_point = bool(a[1])
        return None
    if op == "selected":
        return any(q.select_control_point for c in (curves(o, k) if k != "X" else T().curves_for(o, p)) for q in c.keyframe_points)
    if op == "select":
        for c in curves(o, k):
            for q in c.keyframe_points:
                q.select_control_point = bool(a[0])
        return None
    if op == "revealed":
        return p in T().shown(o)
    raise ValueError("demande inconnue : " + op)


def _wipe(o, c):
    from .courbes import _drop
    if c.data_path in {x.data_path for x in T().curves_of(o)}:
        _drop(o, c.data_path)


def comp_get(s, n):
    r, f = s.render, fps(s)
    wa = (s.frame_preview_start, s.frame_preview_end) if s.use_preview_range else (s.frame_start, s.frame_end)
    if n == "bgColor":
        from .comp import get_background
        return list(get_background(s))[:3]
    return {"name": s.name, "width": r.resolution_x, "height": r.resolution_y, "frameRate": f, "frameDuration": 1 / f, "duration": (s.frame_end - s.frame_start + 1) / f, "time": f2t(s, s.frame_current_final), "workAreaStart": f2t(s, wa[0]),
            "workAreaDuration": (wa[1] - wa[0] + 1) / f, "motionBlur": r.use_motion_blur, "hideShyLayers": bool(getattr(s, "ak_shy_on", False)), "shutterAngle": round(r.motion_blur_shutter * 360)}[n]


def comp_put(s, n, v):
    r, f = s.render, fps(s)
    if n == "name":
        s.name = str(v)
    elif n in {"width", "height"}:
        setattr(r, "resolution_" + ("x" if n == "width" else "y"), int(v))
        from .comp import comp_camera, place_camera
        cam = comp_camera(s)
        place_camera(s, "3D" if cam and cam.data.type == "PERSP" else "2D")
    elif n == "time":
        s.frame_set(round(t2f(s, max(0, v))))
    elif n == "duration":
        s.frame_end = s.frame_start + max(1, round(v * f)) - 1
    elif n == "frameRate":
        from . import tc
        tc.apply(s, v)
    elif n in {"workAreaStart", "workAreaDuration"}:
        a, d = comp_get(s, "workAreaStart"), comp_get(s, "workAreaDuration")
        a, d = (v, d) if n == "workAreaStart" else (a, v)
        s.use_preview_range = True
        s.frame_preview_start, s.frame_preview_end = round(t2f(s, a)), round(t2f(s, a + d)) - 1
    elif n == "motionBlur":
        r.use_motion_blur = bool(v)
    elif n == "hideShyLayers":
        s.ak_shy_on = bool(v)
    elif n == "shutterAngle":
        r.motion_blur_shutter = v / 360
    elif n == "bgColor":
        from .comp import set_background
        set_background(s, [float(x) for x in v[:3]])


# ---------------------------------------------------------------- commandes de menu
IDS = {16: ("ed.undo", {}, 0), 18: ("nemo_kit.press", {"do": "CUT"}, 0), 19: ("nemo_kit.press", {"do": "COPY"}, 0), 20: ("nemo_kit.press", {"do": "PASTE"}, 0), 21: ("nemo_kit.erase", {}, 1),
       23: ("ALL", {}, 0), 2004: ("NONE", {}, 0), 2080: ("nemo_kit.duplicate", {}, 0)}


def menu(name):
    n = name.lower().replace("...", "").replace("…", "").strip()
    for i, (a, b, *_r) in enumerate(CMDS):
        if n in {x.lower().rstrip("… ") for x in (a, langue.anglais(a)) if x} | {x.strip().lower() for t in (b, langue.anglais(b)) for x in t.split(",")}:
            return 900000 + i
    return {"copy": 19, "paste": 20, "cut": 18, "select all": 23, "deselect all": 2004, "duplicate": 2080, "undo": 16}.get(n, 0)


def run_menu(i):
    if i >= 900000:
        _a, _b, op, args, tl = CMDS[i - 900000]
    elif i in IDS:
        op, args, tl = IDS[i]
    else:
        note(f"commande de menu nº {i}")
        return None
    if op in {"ALL", "NONE"}:
        for o in order(bpy.context.scene):
            if not o.hide_select:
                o.select_set(op == "ALL")
        return None
    m, n = op.split(".")
    try:
        getattr(getattr(bpy.ops, m), n)("EXEC_DEFAULT", **args)
    except (RuntimeError, TypeError) as e:
        note(str(e).strip().splitlines()[-1][:120])
    return None


def tidy():
    """Après le script : tout recalculer et redessiner"""
    s = bpy.context.scene
    for o in s.objects:
        if traj_cles.on(o):
            traj.settle(o)
    if T():
        T().refresh_visibility(s)
    s.frame_set(s.frame_current)
    exprs.settle()
    if T():
        T().redraw()


def exists(path):
    return os.path.exists(path)
