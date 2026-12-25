"""Dessiner un trait de brosse dans un volet, bord lissé, d'après les nombres de brosse_trait.py. Les formes déjà calculées sont gardées : seul un réglage qui change les refait"""
import math
import gpu
import numpy as np
from gpu_extras.batch import batch_for_shader
from mathutils.geometry import tessellate_polygon
from . import brosse_texture, brosse_trait as bt

_kept, KEEP, _images = {}, 240, {}
_shader = None


def _disc(c, r, a, n):
    """Un rond : (points, opacités, triangles)"""
    t = np.linspace(0, 2 * np.pi, n, endpoint=False)
    d = np.c_[np.cos(t), np.sin(t)]
    a *= min(1.0, r / .6)
    P = np.r_[[c], c + d * max(r - .6, 0), c + d * (r + .6)]
    i, j = np.arange(n), (np.arange(n) + 1) % n
    return P, np.r_[np.full(n + 1, a), np.zeros(n)], np.r_[np.c_[i * 0, 1 + i, 1 + j], np.c_[1 + i, 1 + n + i, 1 + n + j], np.c_[1 + i, 1 + n + j, 1 + j]]


def _ribbon(Q, R, A):
    """Un ruban d'épaisseur variable, quatre points par pas : le bord fond sur un pixel, les bouts sont ronds"""
    n, N = len(Q), bt.normales(Q)
    A = A * np.minimum(1, R / .6)
    a, b = np.maximum(R - .6, 0)[:, None], (R + .6)[:, None]
    P = np.stack([Q - N * b, Q - N * a, Q + N * a, Q + N * b], 1).reshape(-1, 2)
    o = np.stack([A * 0, A, A, A * 0], 1).ravel()
    k = np.arange(n - 1)[:, None] * 4 + np.arange(3)[None]
    k = k.ravel()
    out = [(P, o, np.r_[np.c_[k, k + 1, k + 4], np.c_[k + 1, k + 5, k + 4]])]
    for e in (0, -1):
        if R[e] > 1 and A[e] > .02:
            out.append(_disc(Q[e], R[e], A[e], 14))
    return out


def shape(L, fill=False):
    """[(points, rayons, opacités)] → (points, opacités, triangles)"""
    parts = []
    for Q, R, A in L:
        if len(Q) == 1:
            if R[0] > .05:
                parts.append(_disc(Q[0], float(R[0]), float(A[0]), 10 if R[0] < 4 else 20))
            continue
        if fill and len(Q) > 2:
            parts.append((Q, np.full(len(Q), float(A[0])), np.array(tessellate_polygon([[(*q, 0) for q in Q]]), int).reshape(-1, 3)))
        parts += _ribbon(Q, np.asarray(R, float), np.asarray(A, float))
    if not parts:
        return None
    n = np.cumsum([0] + [len(q[0]) for q in parts])
    return np.concatenate([q[0] for q in parts]), np.concatenate([q[1] for q in parts]), np.concatenate([q[2] + k for q, k in zip(parts, n)])


def _carte(v):
    """L'image de la brosse sur la carte graphique, avec sa hauteur sur sa largeur ; None : elle n'en porte pas"""
    a = brosse_texture.pixels(v) if brosse_texture.porte(v) else None
    if a is None:
        return None
    k = brosse_texture.numero(v, a)
    if k not in _images:
        if len(_images) > 12:
            _images.clear()
        h, w = a.shape[:2]
        _images[k] = gpu.types.GPUTexture((w, h), format="RGBA8", data=gpu.types.Buffer("FLOAT", w * h * 4, np.ascontiguousarray(a, np.float32).ravel()))
    return _images[k], a.shape[0] / a.shape[1]


def _habit():
    global _shader
    if _shader is None:
        i, s = gpu.types.GPUShaderCreateInfo(), gpu.types.GPUStageInterfaceInfo("ak_encre_image")
        s.smooth("VEC2", "v_uv")
        s.smooth("FLOAT", "v_a")
        i.push_constant("MAT4", "ModelViewProjectionMatrix")
        i.push_constant("VEC4", "color")
        i.push_constant("VEC2", "how")
        i.sampler(0, "FLOAT_2D", "img")
        for n, (t, name) in enumerate((("VEC2", "pos"), ("VEC2", "uv"), ("FLOAT", "a"))):
            i.vertex_in(n, t, name)
        i.vertex_out(s)
        i.fragment_out(0, "VEC4", "fragColor")
        i.vertex_source("void main(){ v_uv=uv; v_a=a; gl_Position=ModelViewProjectionMatrix*vec4(pos,0.0,1.0); }")
        # how : la force, et l'image garde-t-elle ses couleurs
        i.fragment_source("void main(){ vec4 t=textureGrad(img,vec2(fract(v_uv.x),clamp(v_uv.y,0.004,0.996)),dFdx(v_uv),dFdy(v_uv));"
                          " fragColor=vec4(mix(color.rgb,t.rgb,how.y),color.a*v_a*mix(1.0,t.a,how.x)); }")
        _shader = gpu.shader.create_from_info(i)
    return _shader


def _toile(L, v, h, seed):
    """Les traits et la place de l'image dessus → (points, image, opacités, triangles)"""
    out, bas = [], [(Q * (1, -1), R) for Q, R, _A in L]
    for (Q, R, A), ((pas, depart, angle), part) in zip(L, brosse_texture.poses(bas, v, h, seed)):
        A = np.asarray(A, float)
        if len(Q) == 1:
            c, s, r = math.cos(angle), math.sin(angle), float(R[0])
            if brosse_texture.droits(v):
                k = np.array(((-1, -1), (1, -1), (1, 1), (-1, 1)), float)
                d, T, o = k * (r * min(1 / h, 1), r * min(h, 1)), k * .5 + .5, np.full(4, A[0])
            else:
                t = np.linspace(0, 2 * np.pi, 20, endpoint=False)
                k = np.r_[[(0, 0)], np.c_[np.cos(t), np.sin(t)]]
                d, T, o = k * r, np.c_[k[:, 0] * h * part * r / 2 + .5 + depart, k[:, 1] * part * r / 2 + .5], np.full(21, A[0])
            i = np.arange(1, len(d) - (len(d) == 4))
            out.append((Q[0] + np.c_[d[:, 0] * c - d[:, 1] * s, d[:, 0] * s + d[:, 1] * c], T, o, np.c_[i * 0, i, i % (len(d) - 1) + 1]))
            continue
        w, N, s, n = part * R if part else R * 0 + 1, bt.normales(Q), (bt.longueurs(Q) + depart) / pas, len(Q)
        P, T = np.stack([Q - N * R[:, None], Q + N * R[:, None]], 1).reshape(-1, 2), np.stack([np.c_[s, s * 0 + .5 - w / 2], np.c_[s, s * 0 + .5 + w / 2]], 1).reshape(-1, 2)
        k = (np.arange(n - 1)[:, None] * 2 + np.arange(2)[None]).ravel()
        out.append((P, T, np.repeat(A, 2), np.c_[k, k + 1, k + 2]))
        for e, bout in () if brosse_texture.droits(v) else ((0, -1), (-1, 1)):      # les bouts ronds
            t, n_ = np.linspace(-np.pi / 2, np.pi / 2, 12), N[e]
            k = np.r_[[(0, 0)], np.c_[np.cos(t) * bout, np.sin(t)]] * R[e]
            i = np.arange(1, 12)
            out.append((Q[e] + k[:, :1] * (n_[1], -n_[0]) + k[:, 1:] * n_, np.c_[s[e] + k[:, 0] / pas, k[:, 1] * part / 2 + .5], np.full(13, A[e]), np.c_[i * 0, i, i + 1]))
    m = np.cumsum([0] + [len(q[0]) for q in out])
    return (*(np.concatenate([q[j] for q in out]) for j in range(3)), np.concatenate([q[3] + k for q, k in zip(out, m)])) if out else None


def batch(key, make, color, v=None, seed=5):
    """La forme de ce nom, calculée une seule fois : make() → ([(points, rayons, opacités)], aplat ?). Sans nom, elle n'est pas gardée. v : la brosse, si elle porte une image"""
    if key in _kept:
        return _kept[key]
    t = _carte(v) if v else None
    g, b = _toile(make()[0], v, t[1], seed) if t else shape(*make()), None
    if g is not None and t:
        P, T, a, tris = g
        b = (batch_for_shader(_habit(), "TRIS", {"pos": P.astype(np.float32), "uv": T.astype(np.float32), "a": a.astype(np.float32)}, indices=tris.astype(np.int32)),
             t[0], (*color[:3], 1.0), (v["image_force"] / 100, float(brosse_texture.coloree(v))))
    elif g is not None:
        P, o, tris = g
        col = np.empty((len(P), 4), np.float32)
        col[:, :3], col[:, 3] = color[:3], o
        b = batch_for_shader(gpu.shader.from_builtin("SMOOTH_COLOR"), "TRIS", {"pos": np.c_[P, P[:, :1] * 0].astype(np.float32), "color": col}, indices=tris.astype(np.int32))
    if key is not None:
        if len(_kept) >= KEEP:                          # la plus ancienne s'en va
            _kept.pop(next(iter(_kept)))
        _kept[key] = b
    return b


def draw(b, x, y):
    if b is None:
        return
    image = isinstance(b, tuple)
    sh = _habit() if image else gpu.shader.from_builtin("SMOOTH_COLOR")
    gpu.state.blend_set("ALPHA")
    with gpu.matrix.push_pop():
        gpu.matrix.translate((x, y))
        sh.bind()
        if image:
            sh.uniform_sampler("img", b[1])
            sh.uniform_float("color", b[2])
            sh.uniform_float("how", b[3])
        (b[0] if image else b).draw(sh)


def sample(v, w, h, r, color, seed=5):
    """L'aperçu d'une brosse dans un cadre de w par h, au rayon r. y vers le haut, comme l'écran"""
    def make():
        P, f = bt.exemple(w, h, v["sorte"] == "FILL")
        L = bt.habille(P, f, f * 0 + .3, r, 1, v, seed)
        return [(np.c_[Q[:, 0], h - Q[:, 1]], R, A) for Q, R, A in L], v["sorte"] == "FILL"
    return batch(("S", tuple(v.values()), round(w), round(h), round(r, 1), tuple(color)), make, color, v, seed)


def forget():
    _kept.clear()
    _images.clear()
