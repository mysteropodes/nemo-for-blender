"""Une petite vidéo fabriquée : un sujet moucheté qui se déplace, tourne et grandit sur un fond moucheté qui glisse. Sa vraie place est connue à chaque image"""
import numpy as np
L, H, N, C = 640, 360, 16, np.array((220.0, 170.0))
_a = np.random.default_rng(3); _S = [[(*_a.normal(0, .16, 2), _a.uniform(0, 6.3)) for _ in range(40)] for _ in range(2)]
X, Y = np.meshgrid(np.arange(L) + .5, np.arange(H) + .5)


def M(i):
    """De la première image à l'image i (0 à N - 1), en points de l'image, y vers le haut"""
    a, s = .025 * i, 1 + .012 * i; c, d = s * np.cos(a), s * np.sin(a); t = C + (9.0 * i, 2.0 * i) - (c * C[0] - d * C[1], d * C[0] + c * C[1])
    return np.array([[c, -d, t[0]], [d, c, t[1]], [0, 0, 1]])


def va(m, P): return np.asarray(P, float) @ m[:2, :2].T + m[:2, 2]
def mouchete(x, y, n): return np.clip(.5 + sum(np.sin(a * x + b * y + p) for a, b, p in _S[n]) / 20, 0, 1)
def chez_lui(i): return va(np.linalg.inv(M(i)), np.stack([X, Y], -1))
def forme(i): q = chez_lui(i); return ((q[..., 0] - C[0]) / 90) ** 2 + ((q[..., 1] - C[1]) / 60) ** 2 < 1
def rond(i, x, y, r): q = chez_lui(i); return np.hypot(q[..., 0] - x, q[..., 1] - y) < r


def image(i):
    q, m = chez_lui(i), forme(i)[..., None]; f, s = mouchete(X + 3 * i, Y, 0)[..., None], mouchete(q[..., 0], q[..., 1], 1)[..., None]
    return np.concatenate([f * (.35, .5, .6) * (1 - m) + (s * (.6, .45, .2) + (.3, .15, .05)) * m, np.ones((H, L, 1))], -1).astype(np.float32)


def png(bpy, a, p):
    g = bpy.data.images.new("g", a.shape[1], a.shape[0]); g.pixels.foreach_set(a.astype(np.float32).ravel()); g.filepath_raw, g.file_format = p, "PNG"; g.save(); bpy.data.images.remove(g)
