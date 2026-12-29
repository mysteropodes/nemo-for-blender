"""Les calques, tels qu'un script d'After les lit, les règle et les crée"""
import bpy
from mathutils import Matrix
from . import ancre, attache, expr_valeurs, exprs, legeres, parents_lus, parents_pose, reperes
from .comp import PX
from .dossier import folder, is_ctl
from .fusion_modes import ORDER
from .reperes import T
from .script_cles import num, value, write
from .script_reperes import f2t, here, home, kind, note, order, paint, scene, t2f


def read(o, n):
    s, t = home(o), T()
    if n in {"inPoint", "outPoint", "startTime"}:
        r = t.span_of(o, s)
        if n == "startTime" and "ak_start" in o:
            return f2t(s, o["ak_start"])
        return f2t(s, r[1] + 1 if n == "outPoint" else r[0])
    if n in {"width", "height"}:
        if kind(o) in {"TEXT", "SHAPE"}:                # comme dans After : la taille de la compo
            return getattr(s.render, "resolution_" + ("x" if n == "width" else "y"))
        return round(expr_valeurs.rect(o)[2 if n == "width" else 3], 2)
    if n == "index":
        L = order(s)
        return L.index(o) + 1 if o in L else 0
    if n == "blend":
        x = folder(o, s) if is_ctl(o) else o.active_material
        return x.ak_mode.replace("SILHOUETTE_ALPHA", "SILHOUETE_ALPHA") if x else "NORMAL"      # une faute de frappe d'After, que les scripts gardent
    if n == "matte":
        m = next((q for q in getattr(o, "ak_mattes", ()) if q.obj and not q.dessin), None)
        return [m.obj.session_uid, m.mode, bool(m.invert)] if m else None
    if n == "zoom":
        return round(o.data.lens / o.data.sensor_width * s.render.resolution_x, 3)
    if n == "focus":
        return round(o.data.dof.focus_distance * PX, 3)
    if n == "color":
        from .aplats import flat_color
        return [round(c, 5) for c in flat_color(o)[:3]]
    if n == "file":
        from .fx_noeuds import image_node
        q = image_node(o)
        return bpy.path.abspath(legeres.chemin(q.image)) if q and q.image else o.get("ak_son") or None
    return {"name": lambda: o.name, "selected": lambda: o.select_get() if s == bpy.context.scene else False, "locked": lambda: o.hide_select, "enabled": lambda: bool(o.ak_visible), "shy": lambda: bool(getattr(o, "ak_shy", False)),
            "threeDLayer": lambda: reperes.is_3d(o), "nullLayer": lambda: o.type == "EMPTY", "adjustmentLayer": lambda: bool(o.get("ak_adjust")), "label": lambda: int(o.get("ak_label", 0) or 0),
            "comment": lambda: o.get("ak_note", ""), "autoOrient": lambda: bool(getattr(o, "ak_orient", False)), "hasAudio": lambda: o.type == "SPEAKER" or bool(o.get("ak_son")), "hasVideo": lambda: o.type != "SPEAKER",
            "parent": lambda: getattr(parents_lus.main(o), "session_uid", None), "comp": lambda: s.session_uid, "kind": lambda: kind(o), "solid": lambda: bool(o.type == "MESH" and not read(o, "file")),
            "stretch": lambda: 100.0 / (o.get("ak_vitesse", 1) or 1), "time": lambda: f2t(s, s.frame_current), "guideLayer": lambda: bool(o.ak_guide), "solo": lambda: False, "motionBlur": lambda: bool(o.ak_flou)}[n]()


def put(o, n, v):
    s, t = home(o), T()
    r = t.span_of(o, s)
    if n == "name":
        from . import nommer
        nommer.name(nommer.shown(o), str(v))            # les expressions qui le citent suivent
    elif n == "selected":
        if not o.hide_select:
            o.select_set(bool(v))
            if v:
                bpy.context.view_layer.objects.active = o
    elif n == "locked":
        o.hide_select = bool(v)
    elif n == "enabled":
        o.ak_visible = bool(v)
    elif n == "inPoint":
        t.give_span(o, s)
        t.set_span(o, min(r[1], round(t2f(s, v))), r[1])
    elif n == "outPoint":
        v = num(v)
        t.give_span(o, s)
        t.set_span(o, r[0], max(r[0], round(t2f(s, v)) - 1))
    elif n == "startTime":
        v = num(v)
        t.give_span(o, s)
        t.move_span(o, round(t2f(s, v)) - round(t2f(s, read(o, "startTime"))), True)
    elif n == "threeDLayer":
        if bool(v) != reperes.is_3d(o):
            from .layers import set_3d
            set_3d(s, [o], bool(v), True)
    elif n == "shy":
        o.ak_shy = bool(v)
    elif n == "autoOrient":
        o.ak_orient = bool(v)
    elif n == "comment":
        o["ak_note"] = str(v)
    elif n == "blend":
        x, k = folder(o, s) if is_ctl(o) else o.active_material, str(v).replace("SILHOUETE", "SILHOUETTE")
        if x:
            if k in ORDER:
                x.ak_mode = k
            else:
                note(f"mode de fusion {v}")
    elif n == "color":
        paint(o, v)
    elif n == "zoom":
        o.data.lens = max(1.0, float(v) / s.render.resolution_x * o.data.sensor_width)
    elif n == "focus":
        o.data.dof.focus_distance = float(v) / PX
    elif n == "label":
        o["ak_label"] = int(v)
    elif n == "motionBlur":
        o.ak_flou = bool(v)
    elif n == "guideLayer":
        o.ak_guide = bool(v)
    elif n not in {"solo", "quality", "stretch"}:
        raise ValueError(f"« {n} » ne se change pas")
    else:
        note(n)


def only(o, fn):
    """Une commande qui travaille sur la sélection, pour ce seul calque"""
    vl = bpy.context.view_layer
    old, act = [q for q in vl.objects if q.select_get()], vl.objects.active
    for q in old:
        q.select_set(False)
    o.select_set(True)
    vl.objects.active = o
    with bpy.context.temp_override(selected_objects=[o], object=o, active_object=o):      # dans une compo fermée, Blender lirait la sélection de celle qu'on voit
        fn()
    new = [q for q in vl.objects if q.select_get()]
    for q in vl.objects:
        if q.select_get():
            q.select_set(False)
    for q in old:
        try:
            q.select_set(True)
        except (ReferenceError, RuntimeError):
            pass
    try:
        vl.objects.active = act
    except ReferenceError:
        pass
    return new


def parent(o, p, jump=False):
    s = home(o)
    if o.parent == p:
        return
    if p is not None:
        if parents_lus.reaches(p, o):
            raise ValueError("Un calque ne peut pas être son propre parent")
    f = s.frame_current
    if parents_lus.on(o):
        parents_pose.free(o)
    w = exprs.matrix(o, f)
    was = value(o, "P")
    if p is None and not jump and T().curves_of(o):     # ses clés prennent à leur compte la place que lui donnait son parent
        attache.leave(o, exprs.matrix(o.parent, f) @ o.matrix_parent_inverse, w @ Matrix.Translation(ancre.point(o)))
        bpy.context.view_layer.update()
        return
    o.parent = p
    if p:
        o.parent_type = "OBJECT"
        o.matrix_parent_inverse = Matrix() if jump else exprs.matrix(p, f).inverted_safe()
    elif not jump:
        z = o.delta_location.z
        o.matrix_basis = w @ Matrix.Translation(ancre.point(o))
        o.location.z -= z
    o["ak_js_pos"] = 0
    if jump:
        write(o, "P", was)
    del o["ak_js_pos"]
    bpy.context.view_layer.update()


def add(s, what, a):
    with here(s):
        if what == "CAMERA":
            bpy.ops.nemo_kit.camera()
        elif what == "COMP":
            from . import comp_layer
            src = scene(a["comp"])
            k = comp_layer.place(bpy.context, src)
            if k is None:
                raise ValueError(f"« {src.name} » ne se pose pas ici : elle se retrouverait dans elle-même")
            return k.session_uid
        elif what == "MEDIA":
            if bpy.ops.nemo_kit.place(path=a["path"]) != {"FINISHED"}:
                raise ValueError("Fichier illisible : " + a["path"])
        else:
            kw = {"color": [max(0.0, min(1.0, float(c))) for c in a["color"][:3]]} if a.get("color") else {}
            bpy.ops.nemo_kit.add_layer(kind="RECT" if what == "SHAPE" else what, **kw)
        o = s.view_layers[0].objects.active             # context.object resterait celui de la compo qu'on voit
        if what == "SOLID" and a.get("w"):
            w, h = expr_valeurs.rect(o)[2:]
            if w and h and (abs(w - a["w"]) > .5 or abs(h - a["h"]) > .5):
                o.data.transform(Matrix.Diagonal((a["w"] / w, a["h"] / h, 1, 1)))
                o.data.update()
                bpy.context.view_layer.update()
        if what == "SHAPE":
            o["ak_contenu"] = "[]"
            o.data.splines.clear()
            o["ak_trace"] = 0.0
        if what == "TEXT":
            o.data.body = a.get("text", "")
            o.data.align_y = "TOP_BASELINE"             # comme dans After : la position du calque est sur la première ligne d'écriture, pas au milieu des lettres
        if a.get("name"):
            o.name = a["name"]
        T().give_span(o, s)
    return o.session_uid
