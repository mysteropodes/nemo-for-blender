"""Shapper, geste « Peindre » : l'influence du pin choisi, en couleurs sur le calque, se peint au pinceau. Tirer ajoute, Alt retire, Maj adoucit."""
import gpu
import numpy as np
from gpu_extras.batch import batch_for_shader
from . import rig, rig_math as rm, rig_shape, rig_zone as rz, traits_points
from .rig_choix import nearest, pick, picked, verts

RAMP = np.array([(.10, .16, .62), (.05, .62, .85), (.16, .80, .33), (.98, .84, .14), (.93, .20, .12)])      # 0 % … 100 %


def shift(W, k, w, spare):
    """Donne au pin k l'influence w ; les autres se partagent le reste comme avant, ou comme spare s'ils n'avaient rien"""
    rest = np.delete(np.arange(W.shape[1]), k)
    q = W[:, rest]
    s = q.sum(1, keepdims=True)
    q = np.where(s > 1e-4, q / np.maximum(s, 1e-9), spare[:, rest])
    out = np.empty_like(W)
    out[:, k], out[:, rest] = w, q * (1 - w)[:, None]
    return out


class Brush:
    """Un coup de pinceau. Passer deux fois au même endroit sans lâcher ne compte qu'une fois"""

    def __init__(self, context, o, c, p, how):
        wm = context.window_manager
        self.o, self.p, self.how, self.L = o, p, how, rig.pins(o)
        self.k, self.r, self.force = self.L.index(c), wm.ak_line_radius, wm.ak_rig_force
        self.x = rig_shape.cage(o)
        if self.x is None:                              # influences à distance, ou rig d'avant : la peinture a besoin de la découpe
            self.x = rig_shape.ensure(o, self.L, True)
            if self.x:
                rig.build(o)
        if self.x is None:
            return
        q = rig_shape.known(self.x)
        self.V, self.F = q["V"], q["F"]
        self.W = self.old = rig_shape.read(self.x, self.V, len(self.L))
        self.M, self.at = np.zeros(len(self.V)), p
        self.spare = rm.weights(self.V, rig_shape.rest(self.L), rig_shape.chains(self.L), 1.0)
        self.spare[:, self.k] = 0
        self.spare /= np.maximum(self.spare.sum(1, keepdims=True), 1e-12)

    def dab(self, p):
        """Un passage de la dernière place du pinceau à celle-ci"""
        P, d = rig.bent(self.o, self.V)[0], p - self.at
        t = np.clip((P - self.at) @ d / max(d @ d, 1e-9), 0, 1)
        f = traits_points.bell(np.linalg.norm(P - self.at - t[:, None] * d, axis=1) / max(self.r, 1e-6))
        self.at, self.M = p, np.maximum(self.M, f)
        if self.how == "SMOOTH":
            self.W = rz.soften(self.W, self.F, 4, f * self.force)
        else:
            w, m = self.old[:, self.k], self.M * self.force
            self.W = np.where(self.M[:, None] > 0, shift(self.old, self.k, w * (1 - m) if self.how == "LESS" else w + (1 - w) * m, self.spare), self.old)
        rig_shape.weigh(self.o, self.L, self.x, self.W)

    def move(self, d):
        self.dab(self.p + d)

    def restore(self):
        rig_shape.weigh(self.o, self.L, self.x)

    def done(self, _context):
        rig_shape.retouch(self.o, self.L, self.x, self.W)
        H = rig.hand(self.o)                            # les points réglés un par un que le pinceau a touchés suivent la peinture
        if H:
            I, S = rig_shape.spot(self.x, verts(self.o)[0])
            on = (self.M[I] * S).sum(1) > .1
            rig.keep_hand(self.o, {i: q for i, q in H.items() if not on[i]})
            rig.build(self.o)


def begin(op, context, event):
    """Le clic : sur un pin il le choisit, ailleurs il peint"""
    from . import rig_choix
    o, L = op.o, rig.pins(op.o)
    if not L:
        op.report({"INFO"}, "Poser d'abord des pins")
        return {"CANCELLED"}
    k = rig_choix.nearest(context, o, rig.now(o, L)[0], op.x, op.y)
    c = next(iter(rig_choix.picked(o)[-1:]), None)
    if k is not None and L[k] != c:
        rig_choix.pick(context, [L[k]])
        context.area.tag_redraw()
        return {"FINISHED"}
    if c is None:
        op.report({"INFO"}, "Choisir d'abord un pin : son influence se peint ensuite")
        return {"CANCELLED"}
    if len(L) < 2:
        op.report({"INFO"}, "Un seul pin tient tout le calque : en poser un deuxième")
        return {"CANCELLED"}
    op.push = Brush(context, o, c, op.p, "SMOOTH" if event.shift else "LESS" if event.alt else "MORE")
    if op.push.x is None:
        op.report({"INFO"}, "Cette forme ne se peint pas : Cmd sur un point de son tracé règle son influence")
        return {"CANCELLED"}
    op.kind = "PAINT"
    op.push.dab(op.p)
    return op.go(context)


def heat(w):
    q = np.clip(w, 0, 1) * (len(RAMP) - 1)
    i = np.minimum(q.astype(int), len(RAMP) - 2)
    return RAMP[i] + (RAMP[i + 1] - RAMP[i]) * (q - i)[:, None]


def draw(context, o, c):
    """La carte de l'influence du pin choisi. → influence sous la souris, ou None"""
    L, x = rig.pins(o), rig_shape.cage(o)
    if c not in L:
        return None
    if x:
        q = rig_shape.known(x)
        V, F = q["V"], q["F"]
        w = rig_shape.fetch(x.data, f"ak_w{L.index(c)}", 3)[:, 0]
    else:                                               # pas encore de découpe : elle se fait au premier coup de pinceau
        V, F, W = rig_shape.glimpse(o, L)
        if not len(V):
            return None
        w = W[:, L.index(c)]
    S = traits_points.project(context, o, rig.bent(o, V)[0])
    sh = gpu.shader.from_builtin("SMOOTH_COLOR")
    gpu.state.blend_set("ALPHA")
    batch_for_shader(sh, "TRIS", {"pos": S.astype(np.float32), "color": np.concatenate([heat(w), np.full((len(w), 1), .82)], 1).astype(np.float32)}, indices=F.astype(np.int32)).draw(sh)
    return S, w
