"""Ce que l'export Rive relève dans une compo : les clés d'une propriété telles quelles quand elles suffisent, sinon sa valeur image par image ; la place des calques ; quand on les voit.
La compo est lue deux fois. Au premier passage, chaque calque est regardé à la première image où on le voit, et demande ce qu'il faut relever ; puis toutes les images utiles défilent une seule fois."""
import math
import numpy as np
from mathutils import Matrix
from . import ancre, caches, comp, dossier, dossiers_lus, export_rive_cles as cles, expr_notes, jeu, mattes_image, parents_lus, precomp, tl_vue
from .comp import PX
from .export_svg import Svg
from .reperes import OPA, ROT, T, is_3d

FLIP = np.diag([PX, -PX, 1.0])
SOFT = {"x": .05, "y": .05, "rotation": .0006, "scaleX": .0008, "scaleY": .0008}


def split(M):
    """Matrice 2D → (x, y, angle, échelle x, échelle y, biais)"""
    a, c, b, d = M[0][0], M[1][0], M[0][1], M[1][1]
    sx = math.hypot(a, c)
    if sx < 1e-9:
        return M[0][2], M[1][2], math.atan2(-b, d), 0.0, math.hypot(b, d), 0.0
    sy = (a * d - b * c) / sx
    return M[0][2], M[1][2], math.atan2(c, a), sx, sy, (a * b + c * d) / sx / max(sx, abs(sy), 1e-9)


def twice(L):
    """Des matrices avec un biais → deux boîtes l'une dans l'autre : la première tourne et étire, la seconde tourne. Les angles se suivent d'une image à l'autre"""
    out, last = [], None
    for M in L:
        U, S, V = np.linalg.svd(np.array(M)[:2, :2])
        if np.linalg.det(U) < 0:
            U, S = U @ np.diag((1, -1)), S * (1, -1)
        if np.linalg.det(V) < 0:
            V, S = np.diag((1, -1)) @ V, S * (1, -1)
        u, v = math.atan2(U[1, 0], U[0, 0]), math.atan2(V[1, 0], V[0, 0])
        C = [(u + k, S[i], S[1 - i], v - k) for i, k in ((0, 0), (0, math.pi), (1, math.pi / 2), (1, -math.pi / 2))]
        if last:
            C = [(cles.near(a, last[0]), p, q, cles.near(b, last[3])) for a, p, q, b in C]
        last = min(C, key=lambda c: abs(c[0] - last[0]) + abs(c[3] - last[3])) if last else C[0]
        out.append((M[0][2], M[1][2], *last))
    return out


class Ask:
    """Un relevé : ce qu'il faut lire, à quelles images, et ce qu'on y a lu"""

    def __init__(self, o, get, frames):
        self.o, self.get, self.frames, self.got = o, get, frames, {}


class Read(Svg):
    def __init__(self, context, only=None, exact=False):
        super().__init__(context, only, exact=exact)
        s = self.s
        self.F, self.now, self.asks, self.made, self.near, self.cooked = list(range(s.frame_start, s.frame_end + 1)), s.frame_current, {}, False, {}, {}
        self.first, self.drop, self.images, self.inks = {}, {}, {}, None

    def cook(self, o, what):
        self.cooked.setdefault(what, []).append(o.name)

    def close(self, o, what):
        """Repris, mais pas tout à fait pareil"""
        self.near.setdefault(what, []).append(o.name)

    # ------------------------------------------------------------ préparer
    def _shown(self, o, say, out, f):
        return say(o)[0]

    def ready(self):
        """Comme pour le SVG, mais pour toute la durée : on ne trie pas selon l'image courante"""
        s = self.s
        from .temps_lecture import case, clock, sources, used
        self.nodes = index = self.arranged()
        self.up, self.say = dossiers_lus.parents(dossiers_lus.tree(s)), tl_vue.judge(s)
        self.show = {o for o in dossiers_lus.flat(index) if self._shown(o, self.say, (), 0)}
        self.slow = sources(s) if used(s) else {}
        self.span = {}
        L = [o for o in dossiers_lus.flat(index) if self.wanted(o)]
        todo, self.src = list(L), {}
        while todo:
            o = todo.pop()
            for q in caches.live(o):
                for x in mattes_image.sources(q):
                    if x not in self.src:
                        self.src[x] = o
                        todo.append(x)
        sets = [o for o in {*L, *self.src} if jeu.VIEW in o]
        for f in self.F:
            out, at = precomp.outside(s, f), clock(s, f)
            for o in {*L, *self.src}:
                a, b = self.say(o)[1]
                self.span.setdefault(o, []).append(a <= case(at(o)) <= b and o not in out)
            if sets:                                    # un dessin d'un jeu : son numéro se lit à l'image même, qu'il vienne de clés ou d'un os
                self.go(f)
                for o in sets:
                    self.span[o][-1] = self.span[o][-1] and jeu.vu(o)
        for o in {*L, *self.src}:
            for m in o.modifiers:
                if m.name == mattes_image.MOD:
                    self.set(m, "show_viewport", False)
        self.L = [o for o in L if any(self.span[o])]
        self.go(self.now)
        return self

    def arranged(self):
        from . import index
        return index.arranged(self.s)

    def seen_at(self, o):
        """Les images où ce calque se voit ; toutes, pour un contrôle ou un parent"""
        if o not in self.span:
            return self.F
        return [f for f, on in zip(self.F, self.span[o]) if on] or self.F[:1]

    def go(self, f):
        if self.s.frame_current != f or self.s.frame_subframe:
            self.s.frame_set(f)
        for x in self.src:                              # ceux qui servent de cache se lisent même l'œil fermé
            if x.hide_viewport:
                self.set(x, "hide_viewport", False)
        self.c.view_layer.update()
        self.dg = self.c.evaluated_depsgraph_get()
        cam = self.s.camera or comp.comp_camera(self.s)
        if cam:
            eye = cam.evaluated_get(self.dg)
            self.eye = eye.calc_matrix_camera(self.dg, x=self.W, y=self.H) @ eye.matrix_world.normalized().inverted()
        else:
            self.eye = Matrix.Diagonal((2 * PX / self.W, 2 * PX / self.H, -.001, 1))

    def __exit__(self, *e):
        super().__exit__(*e)
        self.s.frame_set(self.now)

    # ------------------------------------------------------------ relever
    def ask(self, o, key, get, frames=None):
        """Au premier passage, demande le relevé et rend sa valeur d'aujourd'hui ; ensuite, rend [(image, valeur)]"""
        k = (o, key)
        if k not in self.asks:
            self.asks[k] = Ask(o, get, frames or self.seen_at(o))
        q = self.asks[k]
        if not self.made:
            return [(q.frames[0], get())]
        return sorted(q.got.items())

    def run(self, step=lambda _k: None):
        """Passe une seule fois sur les images utiles"""
        todo = {}
        for q in self.asks.values():
            for f in q.frames:
                todo.setdefault(f, []).append(q)
        self.first, F = dict(self.cache), sorted(todo)
        for n, f in enumerate(F):
            self.go(f)
            self.cache = {}
            for q in todo[f]:
                q.got[f] = q.get()
            step((n + 1) / len(F))
        self.cache, self.made = self.first, True

    def curve(self, block, path, i=0):
        """La courbe de clés d'une propriété, ou None"""
        return next((c for c in T().curves_of(block) if c.data_path == path and c.array_index == i and (len(c.keyframe_points) or len(c.modifiers))), None)

    def driven(self, block, path, i=None):
        ad = block.animation_data
        return bool(ad) and any(d.data_path == path and (i is None or d.array_index == i) for d in ad.drivers)

    def moves(self, o, path, i=0, block=None):
        """None : fixe ; « keys » : ses clés suffisent ; « bake » : à relever"""
        b = block or o
        fc = self.curve(b, path, i)
        if block is None and expr_notes.on(o, path) or self.driven(b, path, i) or b.animation_data and any(not t.mute and len(t.strips) for t in b.animation_data.nla_tracks):
            return "bake"
        if fc is None:
            return None
        return "keys" if cles.plain(fc) and o not in self.slow else "bake"

    def track(self, o, path, i, get, tol, k=1.0, add=0.0, block=None, what="expressions, liens et courbes spéciales"):
        """Une propriété → un nombre fixe, ou des clés. get : la lire maintenant ; k et add la passent dans l'unité de Rive"""
        m = self.moves(o, path, i, block)
        if m is None:
            return get() * k + add
        fc = self.curve(block or o, path, i)
        if m == "keys":
            return cles.scaled(cles.from_curve(fc, self.F[0]), k, add)
        L = self.ask(o, (path, i, bool(block)), get)
        if self.made:
            self.cook(o, what)
        return self.lean(L, tol / max(abs(k), 1e-9), fc, k, add)

    def lean(self, L, tol, fc=None, k=1.0, add=0.0):
        """Des valeurs relevées → le moins de clés possible"""
        must = [q.co.x for q in fc.keyframe_points] if fc and len(fc.keyframe_points) < len(L) / 3 else ()
        return cles.scaled(cles.reduce([f - self.F[0] for f, _v in L], [v for _f, v in L], tol, [m - self.F[0] for m in must]), k, add)

    # ------------------------------------------------------------ la place d'un calque
    def deep(self, o):
        """Ce calque sort-il du plan de la compo, vu par une caméra en perspective ?"""
        cam = self.s.camera or comp.comp_camera(self.s)
        if not cam or cam.data.type != "PERSP":
            return False
        while o is not None:
            if is_3d(o) and (abs(o.location.z) > 1e-4 or abs(o.rotation_euler.x) + abs(o.rotation_euler.y) > 1e-5 or any(c.data_path in ("location", ROT) and c.array_index == (2 if c.data_path == "location" else 1) or c.data_path == ROT and c.array_index == 0 for c in T().curves_of(o))):
                return True
            o = o.parent
        return False

    def straightforward(self, o):
        """Sa place se dit-elle avec sa position, sa rotation et son échelle seules ?"""
        if o.rotation_mode not in ("XYZ", "XZY", "YXZ", "YZX", "ZXY", "ZYX") or parents_lus.on(o) or o.parent and o.parent_type != "OBJECT" or o.rigid_body or o.animation_data and any(not t.mute and len(t.strips) for t in o.animation_data.nla_tracks):
            return False
        if any(not c.mute and c.influence > 0 and not c.name.startswith(ancre.NAME) for c in o.constraints) or tuple(o.delta_rotation_euler) != (0, 0, 0) or tuple(o.delta_scale) != (1, 1, 1):
            return False
        if abs(o.rotation_euler.x) + abs(o.rotation_euler.y) > 1e-6 or any(self.moves(o, ROT, i) for i in (0, 1)):
            return False
        return not any(self.moves(o, "delta_location", i) for i in (0, 1)) and not self.driven(o, "delta_scale") and not self.driven(o, "delta_rotation_euler")

    def world(self, o):
        """Place dans la compo, en pixels de la compo comptés depuis son centre. Masqué, Blender ne recalcule pas un calque : le kit sait alors le faire"""
        if o.hide_viewport or o.hide_get():
            from .temps_lecture import clock
            f = self.s.frame_current
            M = expr_notes.E().matrix(o, clock(self.s, f)(o))
        else:
            M = o.evaluated_get(self.dg).matrix_world
        A = np.array([[M[i][0], M[i][1], M[i][3]] for i in (0, 1)] + [[0, 0, 1]])
        return FLIP @ A @ np.linalg.inv(FLIP)

    def flat3(self, o):
        """Un calque 3D vu par la caméra, à plat dans l'image"""
        A = self.grid(o)
        if A is None:
            return np.array([[0, 0, -1e4], [0, 0, -1e4], [0, 0, 1.0]])
        if not self.straight(A):
            p, u, v = (A @ q for q in np.array([(0, 0, 1), (1, 0, 1), (0, 1, 1)], float))
            p, u, v = p / p[2], u / u[2], v / v[2]
            A = np.column_stack([u - p, v - p, p])
        return A

    def lone(self, o, get, name="place", frames=None):
        """Une place relevée image par image → [réglages d'une boîte], ou deux boîtes quand il y a un biais"""
        L = self.ask(o, name, get, frames)
        F, M = [(f,) for f, _m in L], [m for _f, m in L]
        P = [split(m) for m in M]
        K = ("x", "y", "rotation", "scaleX", "scaleY")
        as_keys = lambda V, k: self.lean([(f[0], v) for f, v in zip(F, V)], SOFT[k])
        if max(abs(p[5]) for p in P) < .003:
            C = [list(q) for q in zip(*(p[:5] for p in P))]
            C[2] = cles.turn(C[2])
            return [{k: as_keys(v, k) for k, v in zip(K, C)}]
        C = list(zip(*twice(M)))
        return [{k: as_keys(v, k) for k, v in zip(K, C[:5])}, {"rotation": as_keys(C[5], "rotation")}]

    def place(self, o, up, off):
        """[réglages de boîtes, de l'extérieur vers l'intérieur] qui mettent le calque à sa place dans up (None : la compo). off : le centre de la compo"""
        if self.deep(o):
            L = self.ask(o, "tilt", lambda: (lambda A: 0.0 if A is None else float(np.abs(A[2, :2]).max()))(self.grid(o)))
            if max(v for _f, v in L) > 3e-5:            # un pixel d'écart sur un calque de 250
                self.close(o, "perspective d'un calque 3D (vue à plat)")
            if self.made:
                self.cook(o, "calques 3D vus par la caméra")
            return self.lone(o, lambda: self.flat3(o))
        frames = self.seen_at(o) if o in self.span else self.F
        if not self.straightforward(o):
            if self.made:
                self.cook(o, "place commandée par une expression, plusieurs parents, un tracé, des os ou une contrainte")

            def rel():
                M = self.world(o)
                if up is not None:
                    B = self.world(up)
                    return np.linalg.solve(B, M) if abs(np.linalg.det(B)) > 1e-9 else M * 0 + np.diag([0, 0, 1.0])
                return np.array([[1, 0, off[0]], [0, 1, off[1]], [0, 0, 1]]) @ M
            return self.lone(o, rel, frames=frames)
        out, d, dl = [], off if up is None else (0.0, 0.0), o.delta_location
        if o.parent is not None:
            I = o.matrix_parent_inverse
            B = FLIP @ np.array([[I[i][0], I[i][1], I[i][3]] for i in (0, 1)] + [[0, 0, 1]]) @ np.linalg.inv(FLIP)
            x, y, a, u, v, bias = split(B)
            if abs(bias) > 1e-5:
                X = twice([B])[0]
                out += [dict(zip(("x", "y", "rotation", "scaleX", "scaleY"), X[:5])), {"rotation": X[5]}]
            elif abs(a) > 1e-6 or abs(u - 1) + abs(v - 1) > 1e-6:
                out.append({"x": x, "y": y, "rotation": a, "scaleX": u, "scaleY": v})
            else:
                d = d[0] + x, d[1] + y
        P = {"x": self.track(o, "location", 0, lambda: o.location[0], .05, PX, d[0] + dl[0] * PX), "y": self.track(o, "location", 1, lambda: o.location[1], .05, -PX, d[1] - dl[1] * PX),
             "rotation": self.track(o, ROT, 2, lambda: o.rotation_euler[2], SOFT["rotation"], -1.0), "scaleX": self.track(o, "scale", 0, lambda: o.scale[0], SOFT["scaleX"]), "scaleY": self.track(o, "scale", 1, lambda: o.scale[1], SOFT["scaleY"])}
        out.append(P)
        if ancre.on(o):
            H, C = list(o[ancre.HOME]), lambda i: lambda: o[ancre.KEY][i]
            out.append({k: self.track(o, ancre.PATH, i, C(i), .05, -1.0, H[i]) for i, k in enumerate("xy")})
        return out

    def camera(self):
        """La caméra a-t-elle bougé du cadre de la compo ? → ses réglages, ou None"""
        cam = self.s.camera or comp.comp_camera(self.s)
        base = np.array([[1, 0, self.W / 2], [0, 1, self.H / 2], [0, 0, 1.0]])

        def look():
            M = self.eye
            A = np.array([[M[i][0], M[i][1], M[i][3]] for i in (0, 1, 3)])
            A = np.array([[self.W / 2, 0, self.W / 2], [0, -self.H / 2, self.H / 2], [0, 0, 1]]) @ A @ np.diag([1 / PX, -1 / PX, 1])
            return A / A[2, 2] if abs(A[2, 2]) > 1e-9 else base
        busy = cam and any(getattr(b, "animation_data", None) for b in (cam, cam.data, cam.parent))
        if not busy and np.abs(look() - base).max() < .01:
            return None
        if not cam:
            return None
        A = self.lone(cam, look, "camera", self.F if busy else self.F[:1])
        if self.made and busy:
            self.cook(cam, "caméra")
        return A

    # ------------------------------------------------------------ opacité, présence
    def veil_of(self, o, base=1.0):
        """L'opacité propre d'un calque ou d'un dossier"""
        if "ak_opacite" not in o:
            return base
        return self.track(o, OPA, 0, lambda: float(o["ak_opacite"]), .003, base / 100)

    def lit(self, K, color=None):
        """Une opacité telle qu'elle doit s'écrire pour que l'image reste la même (voir Svg.seen)"""
        g = lambda v: float(self.seen(min(max(v, 0.0), 1.0), color))
        if not isinstance(K, list):
            return g(K)
        return K if self.exact else cles.through(K, g, .02)

    def present(self, o, more=()):
        """Entrée et sortie : une opacité qui passe d'un coup de 0 à 1 ; None si le calque se voit d'un bout à l'autre. more : les caches sans lesquels il ne se voit pas"""
        V = [all(q) for q in zip(self.span[o], *(self.span[x] for x in more if x in self.span))]
        return None if all(V) else cles.steps([f - self.F[0] for f in self.F], [float(v) for v in V])

    def busy(self, o):
        """La forme peut-elle changer dans le temps ? Dans le doute, oui : des images pareilles ne comptent qu'une fois"""
        mine = {"location", ROT, "scale", "delta_location", OPA, ancre.PATH}
        from .fx_pile import full
        from .fx_table import FX, L
        if any(c.data_path not in mine for c in T().all_curves([o])) or set(expr_notes.recs(o)) - mine or o in self.slow:
            return True
        ad = o.animation_data
        if ad and any(d.data_path not in mine | {'["ak_trans"]'} for d in ad.drivers) or any(m.type not in {"NODES"} for m in o.modifiers) or o.type == "GREASEPENCIL" or "ak_textes" in o:
            return True
        return any(k in ("effector", "cloneur", "echo", "rope", "boole", "bend", "chemin", "vertical", "ecrire", "frappe", "bezier", "warp") or h is not None or any(q[2] == L and o.get(f"fx{i}_{q[0]}") for q in FX[k][3]) for i, k, on, h in full(o) if on and k in FX)
