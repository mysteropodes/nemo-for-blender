"""La trace d'un effet Particules : un maillage caché, un point par image, qui dit combien de grains sont nés, où était l'émetteur et ce
que valaient les réglages à cet instant. Rien n'est simulé d'image en image : de là, les nœuds placent chaque grain à l'heure demandée."""
import bpy
import numpy as np
from . import exprs, fx_time
from .comp import PX, pixels
from .courbes import lanes
from .fx_grains_table import ALIVE, BORN, FLOW, KIND, PARAMS, PIXELS
from .fx_pile import path, prop, stack
from .reperes import scenes

TAG = "AK Grains · "
Q = {q[0]: q for q in PARAMS}
READ = tuple(dict.fromkeys((*BORN, *FLOW)))
_sig = {}


def key(i):
    return f"ak_grains{i}"


def holder(o, i):
    return fx_time.holder(o, key(i), TAG)


def forget(o, i):
    """L'effet s'en va : sa trace aussi"""
    h = o.get(key(i))
    _sig.pop((o.name, i), None)
    if h is not None:
        del o[key(i)]
        if h.get("ak_de") == o.name and h.users <= 1:
            me = h.data
            bpy.data.objects.remove(h)
            if not me.users:
                bpy.data.meshes.remove(me)


def value(o, i, k):
    return o.get(prop(i, k), Q[k][3])


def source(o, i):
    """Le calque d'où partent les grains : lui-même, ou celui qu'on a choisi"""
    x = value(o, i, "emetteur")
    return x if isinstance(x, bpy.types.Object) and x != o else o


def lead(o, i):
    """Secondes à jouer avant la première image"""
    v = float(value(o, i, "avance"))
    if int(value(o, i, "emission")) == 2:
        v += float(value(o, i, "vie")) * (max(.05, float(value(o, i, "tempo")) * .01) ** -1 if float(value(o, i, "tempo")) < 100 else 1)
    return min(v, 120.0)


def moving(o):
    return {c.data_path for c in lanes(o)} | ({d.data_path for d in o.animation_data.drivers if d.data_path.startswith('["fx')} if o.animation_data else set())


def sign(o, i, s, live):
    out = [fx_time.sign(source(o, i), s), pixels(s)[1], [str(value(o, i, k)) for k in ("emission", "periode", "depart", "duree", "avance", "hvie")]]
    for k in READ:
        p = path(i, k)
        v = value(o, i, k)
        out.append(repr(exprs._prop_sig(o, p)) if p in live or exprs.on(o, p) else tuple(v) if Q[k][2] == "couleur" else v)
    return out


def serie(o, i, k, frames, live):
    """Un réglage à chaque image"""
    p, v = path(i, k), value(o, i, k)
    n = 4 if Q[k][2] == "couleur" else 1
    if p in live or exprs.on(o, p):
        a = np.array([exprs.post(o, p, f) for f in frames], np.float32)
    else:
        a = np.broadcast_to(np.array(tuple(v) if n == 4 else v, np.float32), (len(frames), n)[:1 + (n == 4)])
    return a / PX if k in PIXELS else a


def births(o, i, V, t, dt):
    """→ (nés avant l'image, nés à la fin de l'image, 1 pour une salve). t : secondes depuis le début de la compo ; dt : secondes jouées pendant l'image"""
    e, vie = int(value(o, i, "emission")), max(.04, float(value(o, i, "vie")))
    start, last = float(value(o, i, "depart")), float(value(o, i, "duree"))
    here = np.ones(len(t), bool) if e == 2 else t >= start - 1e-4 - float(value(o, i, "avance"))
    if last > 0 and e != 2:
        here &= t < start + last - 1e-4
    if e == 1:
        every, n = float(value(o, i, "periode")), np.zeros(len(t))
        step = np.median(np.diff(t)) if len(t) > 1 else 1
        first = start - float(value(o, i, "avance"))
        at = [first + k * every for k in range(2000)] if every > 0 else [first]
        for a in at:
            if a > t[-1] + step:
                break
            k = int(np.argmin(abs(t - a)))
            if here[k]:
                n[k] = round(min(float(V["nombre"][k]), ALIVE))
        salve = n > 0
    else:
        n, salve = np.clip(V["debit"], 0, ALIVE / vie) * dt * here, np.zeros(len(t), bool)
    c = np.concatenate([[0.0], np.cumsum(n)])
    return c[:-1], c[1:], salve


def write(me, name, kind, a):
    slot = {"FLOAT": "value", "FLOAT4X4": "value", "FLOAT_COLOR": "color", "FLOAT_VECTOR": "vector"}[kind]
    me.attributes.new(name, kind, "POINT").data.foreach_set(slot, np.ascontiguousarray(a, np.float32).ravel())


def trace(o, i, s, live=None):
    live = moving(o) if live is None else live
    h, k = holder(o, i), sign(o, i, s, live)
    if _sig.get((o.name, i)) == k and len(h.data.vertices):
        return
    fps = s.render.fps / s.render.fps_base
    pre = int(np.ceil(lead(o, i) * fps))
    frames = np.arange(s.frame_start - pre, s.frame_end + 3)
    src = source(o, i)
    M = np.array([exprs.matrix(src, int(f)).transposed() for f in frames], np.float32)
    V = {k_: serie(o, i, k_, frames.tolist(), live) for k_ in READ}
    frames = frames[:-1]                                # la dernière image ne sert qu'à clore la précédente
    n = len(frames)
    dt = np.clip(V["tempo"][:n], 0, None) * .01 / fps
    t0 = np.concatenate([[0.0], np.cumsum(dt)])
    t = (frames - s.frame_start) / fps
    n0, n1, salve = births(o, i, {k_: v[:n] for k_, v in V.items()}, t, dt)
    me = h.data
    me.clear_geometry()
    me.vertices.add(n)
    write(me, "g_cadre", "FLOAT", np.full(n, pixels(s)[1] / PX / 2))
    for name, a in (("g_img", frames), ("g_n0", n0), ("g_n1", n1), ("g_t0", t0[:-1]), ("g_t1", t0[1:]), ("g_salve", salve)):
        write(me, name, "FLOAT", a)
    write(me, "g_m0", "FLOAT4X4", M[:n])
    write(me, "g_m1", "FLOAT4X4", M[1:n + 1])
    # gravité et vent s'additionnent image après image : les animer agit sur les grains déjà en l'air
    g = -V["gravite"][:n] / PX
    A = np.concatenate([[0.0], np.cumsum(g * dt)])
    B = np.concatenate([[0.0], np.cumsum(A[:-1] * dt + g * dt * dt / 2)])
    wind = np.stack([np.concatenate([[0.0], np.cumsum(q[:n] * dt / PX * d)]) for q, d in ((V["ventx"], 1), (V["venty"], -1))], 1)
    for name, a in (("g_a", A), ("g_b", B)):
        write(me, name + "0", "FLOAT", a[:-1])
        write(me, name + "1", "FLOAT", a[1:])
    for k_, a in (("0", wind[:-1]), ("1", wind[1:])):
        write(me, "g_w" + k_, "FLOAT_VECTOR", np.column_stack([a, np.zeros(n)]))
    for k_ in BORN:
        write(me, "g_" + k_, "FLOAT_COLOR" if Q[k_][2] == "couleur" else "FLOAT", V[k_][:n])
    me.update()
    h.update_tag()
    _sig[o.name, i] = k


def settle(o, s):
    L = [i for i, k, on in stack(o) if k == KIND and on]
    if L:
        live = moving(o)
        for i in L:
            trace(o, i, s, live)


def now(o, i):
    """La trace à jour, sans attendre que Blender redessine"""
    s = next(iter(scenes(o)), bpy.context.scene)
    trace(o, i, s)


def clear():
    _sig.clear()


fx_time.TRACES[KIND] = settle, clear
