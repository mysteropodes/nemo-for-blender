"""Trajectoire : les clés de position et leurs tangentes, lues et écrites"""
import bpy
import numpy as np
from mathutils import Vector
from .reperes import T

KEY, BASE, N = "ak_traj", 1024.0, 64


# ---------------------------------------------------------------- les clés
def curves(o):
    return {fc.array_index: fc for fc in T().curves_of(o) if fc.data_path == "location" and len(fc.keyframe_points)} if T() else {}


def on(o):
    return o is not None and KEY in o


def flat(k):
    return k.amplitude < 512


def tangent(k):
    """(entrante, sortante) d'une composante"""
    return (0.0, 0.0) if flat(k) else (k.period - BASE, k.amplitude - BASE)


def put(k, a, b):
    k.period, k.amplitude = BASE + a, BASE + b


def key_at(fc, f):
    return next((k for k in fc.keyframe_points if abs(k.co.x - f) < .02), None) if fc else None


def tangents(o, f, C=None):
    """Les deux tangentes d'une clé, en décalages [entrante, sortante]"""
    C = C or curves(o)
    out = [Vector((0, 0, 0)), Vector((0, 0, 0))]
    for i in (0, 1):
        k = key_at(C.get(i), f)
        if k:
            out[0][i], out[1][i] = tangent(k)
    return out


def set_tangents(o, f, a=None, b=None, C=None):
    C = C or curves(o)
    for i in (0, 1):
        k = key_at(C.get(i), f)
        if k:
            x, y = tangent(k)
            put(k, x if a is None else a[i], y if b is None else b[i])


ATTR = (("co", 2), ("handle_left", 2), ("handle_right", 2), ("amplitude", 1), ("period", 1), ("interpolation", 1), ("easing", 1), ("back", 1))


def read(o):
    """Photographie des courbes de position : {composante: tableau (clé, 11 valeurs)}"""
    out = {}
    for i, fc in curves(o).items():
        n, cols = len(fc.keyframe_points), []
        for a, w in ATTR:
            q = np.zeros(n * w, np.int32 if a in ("interpolation", "easing") else np.float32)
            fc.keyframe_points.foreach_get(a, q)
            cols.append(q.reshape(n, w).astype(np.float64))
        out[i] = np.concatenate(cols, 1)
    return out


def pack(o, R):
    end = bpy.context.scene.frame_end if any(m.type == "CYCLES" for fc in curves(o).values() for m in fc.modifiers) else 0
    mods = sum(hash((m.type, m.mute, getattr(m, "mode_after", ""), getattr(m, "mode_before", ""))) % 9973 for fc in curves(o).values() for m in fc.modifiers if not m.name.startswith("AK net"))
    return np.concatenate([[end, mods]] + [np.concatenate([[i, len(a)], a.ravel()]) for i, a in sorted(R.items())])


def unpack(v):
    v, out, p = np.asarray(v, np.float64), {}, 2
    while p < len(v):
        i, n = int(v[p]), int(v[p + 1])
        out[i] = v[p + 2:p + 2 + n * 11].reshape(n, 11)
        p += 2 + n * 11
    return out
