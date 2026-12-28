"""Cadences et timecode : 23,976, 29,97 et 59,94 exacts (24000/1001…), drop frame, timecode de départ. Le départ ne change que l'affichage, comme dans After."""
import bpy
from bpy.props import BoolProperty, IntProperty

RATES = [("8", "8", ""), ("12", "12", ""), ("15", "15", ""), ("23.976", "23,976", "24000/1001"), ("24", "24", ""), ("25", "25", ""), ("29.97", "29,97", "30000/1001"), ("30", "30", ""), ("50", "50", ""), ("59.94", "59,94", "60000/1001"), ("60", "60", ""),
         ("CUSTOM", "Personnalisée", "")]


def rate(v):
    """Une cadence tapée → (images, diviseur) de Blender. 29,97 veut dire 30000/1001"""
    for n in (24, 30, 48, 60, 120):
        if abs(v - n / 1.001) < .006:
            return n, 1.001
    n = max(1, round(v))
    return (n, 1.0) if abs(v - n) < 1e-4 else (n, n / v)


def apply(s, v):
    s.render.fps, s.render.fps_base = rate(v)


def exact(v):
    n, b = rate(v)
    return n / b


def preset(v):
    return next((k for k, _n, _d in RATES[:-1] if abs(float(k) - v) < .006), "CUSTOM")


def nominal(s):
    """Images comptées dans une seconde de timecode : 30 en 29,97"""
    return max(1, round(s.render.fps / (s.render.fps_base or 1)))


def droppable(v):
    n, b = rate(v)
    return b == 1.001 and n in (30, 60, 120)


def drops(s):
    """Numéros sautés chaque minute, sauf toutes les dix minutes ; 0 = aucun"""
    return round(nominal(s) / 15) if s.ak_tc_drop and droppable(s.render.fps / s.render.fps_base) else 0


def text(s, n):
    """Un nombre d'images depuis zéro → heures, minutes, secondes, images"""
    fps, d, a = nominal(s), drops(s), abs(n)
    if d:
        ten, one = fps * 600 - 9 * d, fps * 60 - d
        q, r = divmod(a, ten)
        a += 9 * d * q + (d * ((r - d) // one) if r >= d else 0)
    c = ";" if d else ":"
    return f"{'-' if n < 0 else ''}{a // (3600 * fps)}{c}{a // (60 * fps) % 60:02d}{c}{a // fps % 60:02d}{c}{a % fps:02d}"


def show(s, f=None):
    """Le temps de cette image, comme il se lit à l'écran"""
    n = (s.frame_current if f is None else f) - s.frame_start + s.ak_tc_start
    return f"{n:05d}" if s.ak_frames else text(s, n)


def length(s, n):
    return f"{n:05d}" if s.ak_frames else text(s, n)


def parse(s, v):
    """« 0:00:02:10 », « 2:10 » ou « 210 » → images depuis zéro. ValueError si ce n'est pas un temps"""
    v = v.strip().replace(";", ":").replace(".", ":")
    if ":" not in v:
        if not v.isdigit():
            raise ValueError(v)
        v = v.zfill(8)
        v = ":".join((v[:-6], v[-6:-4], v[-4:-2], v[-2:]))
    p = [int(x or 0) for x in v.split(":")][-4:]
    h, m, sec, fr = [0] * (4 - len(p)) + p
    fps, d, m = nominal(s), drops(s), h * 60 + m
    if d and sec == 0 and m % 10 and fr < d:
        fr = d                                          # ce numéro n'existe pas : le suivant
    return (m * 60 + sec) * fps + fr - d * (m - m // 10)


def read_time(s, v, now, length=False):
    """Un temps tapé, en images depuis le début de la compo, comme dans After : 0:00:02:10, 2:10 ou 210 = 2 s 10 images ; +15 et -15 avancent et reculent. length : une durée, sans le timecode de départ"""
    v, first = v.strip(), 0 if length else s.ak_tc_start
    if v == show(s, now + s.frame_start - (s.ak_tc_start if length else 0)):       # le temps affiché, validé sans y toucher : « -0005 » n'est pas « reculer de 5 »
        return now
    if v[:1] == "-" and ":" in v:
        n = read_time(s, v[1:], now, True)
        return None if n is None else -n - first
    try:
        if s.ak_frames and v.isdigit():
            f = int(v) - first
        elif v[:1] in "+-" and v[1:].isdigit():
            f = now + int(v)
        else:
            f = parse(s, v) - first
    except ValueError:
        return None
    return f


def register():
    bpy.types.Scene.ak_tc_start = IntProperty(name="Timecode de départ")
    bpy.types.Scene.ak_tc_drop = BoolProperty(name="Drop frame")


def unregister():
    del bpy.types.Scene.ak_tc_start, bpy.types.Scene.ak_tc_drop
