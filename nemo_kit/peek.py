"""Où sont les volets à l'écran : Blender ne le dit pas à Python. On lit, sans jamais écrire, la liste que la zone garde elle-même.
La place de chaque champ vient de la description que Blender met dans chacun de ses fichiers : elle est juste quelle que soit la version. Au moindre doute, on ne lit rien."""
import os
import re
import struct
import tempfile
import bpy
from .natif import C as ctypes, LA

ACTIVE = 4                                              # le volet est affiché en ce moment
_map = None                                             # structure : {champ : place}, ou False si la lecture n'est pas sûre


def _dna(names):
    """{structure : {champ : place}} d'après le bloc DNA1 d'un petit fichier écrit par ce Blender"""
    with tempfile.TemporaryDirectory() as t:
        p = os.path.join(t, "plan.blend")
        bpy.data.libraries.write(p, set(), compress=False)
        with open(p, "rb") as f:
            d = f.read()
    at = d.index(b"SDNANAME")
    num = lambda o: struct.unpack_from("<i", d, o)[0]
    up = lambda o: at + ((o - at + 3) & ~3)

    def words(o, tag):
        if d[o:o + 4] != tag:
            raise ValueError(tag)
        L, n, o = [], num(o + 4), o + 8
        for _ in range(n):
            e = d.index(b"\0", o)
            L.append(d[o:e].decode())
            o = e + 1
        return L, up(o)
    fields, o = words(at + 4, b"NAME")
    types, o = words(o, b"TYPE")
    if d[o:o + 4] != b"TLEN":
        raise ValueError("TLEN")
    size = struct.unpack_from(f"<{len(types)}H", d, o + 4)
    o = up(o + 4 + 2 * len(types))
    if d[o:o + 4] != b"STRC":
        raise ValueError("STRC")
    n, o, out = num(o + 4), o + 8, {}
    for _ in range(n):
        t, k = struct.unpack_from("<2H", d, o)
        q = struct.unpack_from(f"<{2 * k}H", d, o + 4)
        o += 4 + 4 * k
        if types[t] in names:
            here, F = 0, {}
            for ty, f in zip(q[::2], q[1::2]):
                w = fields[f]
                b = ctypes.sizeof(ctypes.c_void_p) if w[0] in "*(" else size[ty]
                for m in re.findall(r"\[(\d+)\]", w):
                    b *= int(m)
                F[re.sub(r"[*()]|\[.*", "", w)] = here
                here += b
            if here != size[t]:
                raise ValueError(types[t])
            out[types[t]] = F
    return out


def ready():
    global _map
    if _map is None and not LA:
        _map = False
    if _map is None:
        try:
            _map = _dna({"ARegion", "Panel", "bScreen"})
            for s, F in (("ARegion", ("winx", "winy", "sizex", "panels")), ("bScreen", ("active_region",)), ("Panel", ("next", "type", "panelname", "ofsx", "ofsy", "sizex", "sizey", "flag", "runtime_flag", "sortorder"))):
                if not set(F) <= set(_map[s]):
                    raise ValueError(s)
        except (OSError, ValueError, KeyError, IndexError, struct.error, RuntimeError):
            _map = False
    return bool(_map)


def fields(struct_):
    """{champ : place} d'une structure ; seulement après ready()"""
    return _map[struct_]


def _read(kind, at):
    return kind.from_address(at).value


def panels(region):
    """[(identifiant, x0, y0, x1, y1, haut du titre, replié)] des volets dessinés, de haut en bas, en pixels de la région ; [] si on ne sait pas"""
    if not ready():
        return []
    R, P, g = _map["ARegion"], _map["Panel"], region.as_pointer()
    if (_read(ctypes.c_short, g + R["winx"]), _read(ctypes.c_short, g + R["winy"])) != (region.width, region.height):
        return []                                       # ce n'est pas ce qu'on croit : on n'y touche pas
    out, at, v = [], _read(ctypes.c_void_p, g + R["panels"]), region.view2d
    bar = 1.25 * 20 * bpy.context.preferences.system.ui_scale
    for _ in range(4000):
        if not at:
            break
        if _read(ctypes.c_void_p, at + P["type"]) and _read(ctypes.c_short, at + P["runtime_flag"]) & ACTIVE:
            name = ctypes.string_at(at + P["panelname"], 64).split(b"\0")[0].decode("utf-8", "replace")
            x, y, w, h = (_read(ctypes.c_int, at + P[k]) for k in ("ofsx", "ofsy", "sizex", "sizey"))
            shut = bool(_read(ctypes.c_short, at + P["flag"]) & 4)
            top = y + h
            x0, y0 = v.view_to_region(x, top if shut else y, clip=False)
            x1, y1 = v.view_to_region(x + w, top + bar, clip=False)
            out.append((name, x0, y0, x1, y1, v.view_to_region(x, top, clip=False)[1], shut))
        at = _read(ctypes.c_void_p, at + P["next"])
    return sorted(out, key=lambda q: -q[4])


def panel(region, name):
    """La place d'un volet dans cette région, None s'il n'y est pas. Son identifiant porte la marque de la disposition, et son onglet peut avoir changé : le début du nom suffit"""
    return next((q for q in panels(region) if q[0].startswith(name)), None)
