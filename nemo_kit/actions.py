"""Enregistrer ce qu'on fait, pour raconter un problème : commandes, outils, images, réglages déplacés, annulations et erreurs du kit.
Rien n'est écrit sur le disque. Ni nom de calque ou de fichier, ni texte tapé : seulement des noms de commandes et des nombres."""
import os
import re
import sys
import time
import traceback
import bpy
from . import reperes

LAST, MOST = 20, 200                                                # sans enregistrement : les 20 dernières commandes de Blender
S = {"on": False, "steps": [], "t0": 0.0, "seen": set(), "was": None, "hook": None}
SKIP = {"nemo_kit.record", "nemo_kit.feedback", "nemo_kit.feedback_list", "screen.screenshot"}


def _short(v):
    if isinstance(v, bool) or isinstance(v, int):
        return str(v)
    if isinstance(v, float):
        return "%.4g" % v
    return ""


def props(o):
    """Les réglages d'une commande : nombres, cases et choix. Jamais les textes, qui peuvent contenir un nom ou un chemin"""
    out = []
    for p in o.properties.bl_rna.properties:
        if p.identifier == "rna_type" or p.type in {"STRING", "POINTER", "COLLECTION"} or not o.properties.is_property_set(p.identifier):
            continue
        v = getattr(o.properties, p.identifier, None)
        if p.type == "ENUM":
            if not p.enum_items_static:                 # une liste faite sur place : souvent des noms de calques
                continue
            t = "+".join(sorted(v)) if isinstance(v, set) else str(v)
        elif getattr(p, "is_array", False):
            if len(v) > 4 or not isinstance(v[0], (bool, int, float)):
                continue
            t = "(" + ", ".join(_short(x) for x in v) + ")"
        else:
            t = _short(v)
        if t and len(out) < 6:
            out.append(p.identifier + "=" + t)
    return ", ".join(out)


def command(o):
    m, n = o.bl_idname.split("_OT_", 1) if "_OT_" in o.bl_idname else ("", o.bl_idname)
    return m.lower() + "." + n


def recent(n=LAST):
    """Les dernières commandes, que Blender garde de lui-même"""
    out = []
    for o in list(bpy.context.window_manager.operators)[-n:]:
        if command(o) not in SKIP:
            out.append((command(o) + " " + props(o)).strip())
    return out


def _add(kind, text=""):
    """Un pas de plus ; le même pas répété ne fait qu'une ligne, avec un compteur"""
    s = S["steps"]
    if s and s[-1][1] == kind and (s[-1][2] == text or kind in {"frame", "value"}):
        s[-1][2], s[-1][3] = text, s[-1][3] + 1
        return
    s.append([time.monotonic() - S["t0"], kind, text, 1])
    del s[:-MOST]


def lines():
    out = []
    for t, k, x, n in S["steps"]:
        out.append(("%5.1fs  " % t + k + " " + x).rstrip() + ("  x%d" % n if n > 1 else ""))
    return out


def _space(w):
    if not reperes.at_space(w.workspace):
        return "other"
    return "2D Animation" if getattr(w.scene, "ak_2d", False) else "Motion"


def _state():
    c = bpy.context
    w = c.window_manager.windows[0] if c.window_manager.windows else None
    if w is None:
        return None
    s, o = w.scene, w.view_layer.objects.active
    t = w.workspace.tools.from_space_view3d_mode(o.mode if o else "OBJECT", create=False)
    a = o.animation_data.action if o and o.animation_data else None
    keys = sum(len(f.keyframe_points) for l in a.layers for st in l.strips for b in st.channelbags for f in b.fcurves) if a else 0
    move = tuple(round(v, 4) for v in (*o.location, *o.rotation_euler, *o.scale)) if o else ()
    return {"space": _space(w), "mode": o.mode if o else "OBJECT", "tool": t.idname if t else "", "layers": len(s.objects),
            "picked": sum(x.select_get(view_layer=w.view_layer) for x in w.view_layer.objects), "active": o.type if o else "", "keys": keys, "frame": s.frame_current, "value": move, "id": o.as_pointer() if o else 0}


def _look():
    if not S["on"]:
        return None
    ops = bpy.context.window_manager.operators
    new = [o for o in ops if o.as_pointer() not in S["seen"]]
    S["seen"] = {o.as_pointer() for o in ops}
    for o in new:
        if command(o) not in SKIP:
            _add("command", (command(o) + " " + props(o)).strip())
    a, b = S["was"], _state()
    if a and b:
        for k in ("space", "mode", "tool", "layers", "active", "picked", "keys", "frame"):
            if a[k] != b[k]:
                _add(k, str(b[k]))
        if a["id"] == b["id"] and a["value"] != b["value"] and a["frame"] == b["frame"] and not new:
            _add("value", "position / rotation / scale")
    S["was"] = b
    return .15


def clean(text):
    """Une erreur sans les noms de la personne : tout ce qui ressemble à un chemin ou à un nom de calque est retiré, le reste du message est gardé"""
    text = re.sub(r"^(KeyError: )(?!'bpy_prop_collection).+", r"\1(name)", re.sub(r'"[^"\n]*"', '(name)', text), flags=re.S)
    return re.sub(r"""(?:~|[A-Za-z]:)?(?:[/\\][^/\\"'\n]+)+""", "(path)", text)


def _error(kind, value, tb):
    if S["on"]:
        f = traceback.extract_tb(tb)[-3:]
        where = " < ".join(os.path.basename(x.filename) + ":" + str(x.lineno) for x in reversed(f))
        _add("ERROR", clean(kind.__name__ + ": " + str(value))[:300] + "  @ " + where)
    (S["hook"] or sys.__excepthook__)(kind, value, tb)


@bpy.app.handlers.persistent
def _undo(*_):
    if S["on"]:
        _add("undo")


@bpy.app.handlers.persistent
def _redo(*_):
    if S["on"]:
        _add("redo")


def start():
    if S["on"]:
        return
    S.update(on=True, steps=[], t0=time.monotonic(), was=_state(), hook=sys.excepthook, seen={o.as_pointer() for o in bpy.context.window_manager.operators})
    sys.excepthook = _error
    bpy.app.handlers.undo_post.append(_undo)
    bpy.app.handlers.redo_post.append(_redo)
    bpy.app.timers.register(_look, first_interval=.15, persistent=True)


def stop():
    if not S["on"]:
        return
    _look()
    S["on"] = False
    if sys.excepthook is _error:
        sys.excepthook = S["hook"] or sys.__excepthook__
    for h, f in ((bpy.app.handlers.undo_post, _undo), (bpy.app.handlers.redo_post, _redo)):
        if f in h:
            h.remove(f)
    if bpy.app.timers.is_registered(_look):
        bpy.app.timers.unregister(_look)


def register():
    pass


def unregister():
    stop()
