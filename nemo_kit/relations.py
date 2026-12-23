"""Ce que les traits d'un dessin sont les uns pour les autres : qui touche qui, à quel endroit et de quel côté.
Une main tient au bout de son bras, une pupille est dans son œil, les deux bords d'un bras se longent : cela reste vrai quand le bras se
lève, se plie ou passe devant le corps. Tout est mesuré dans le repère du voisin, donc rien ne change quand un membre tourne.
On cherche les paires qui gardent au mieux ces relations, toutes ensemble."""
import numpy as np

S = np.array([0, 5, 9, 14, 18, 23])                     # points d'un trait dont on regarde les voisins (sur 24)
REACH = .1                                              # jusqu'où l'on est voisin, en part de la taille du dessin
FORCE = 1.6                                             # poids des relations face à la forme et à la place
SIDE, CROSS = .0, .1                                    # et, dans les relations : la direction d'un trait à l'autre ; deux traits jumeaux qui se croisent
DOT = .06                                               # en dessous de cette part du dessin, un trait n'est qu'un point
LOST = .35                                              # ce que coûte un voisin resté sans pendant
CAND = 8                                                # pendants possibles gardés par trait, sens compris


class Web:
    """Les relations d'un dessin [i, s, k] : du point s du trait i au trait k, distance d, direction (x, y) dans le repère de k, place u le long de k"""

    def __init__(self, Z):
        P, loop = Z.own.astype(np.float32), Z.loop
        n, k = P.shape[:2]
        r = np.arange(k)
        nxt = np.where(loop[:, None], (r + 1) % k, np.minimum(r + 1, k - 1))
        far = [np.where(loop[:, None], (r + h) % k, np.clip(r + h, 0, k - 1)) for h in (3, -3)]
        at = lambda i: np.take_along_axis(P, i[..., None], 1)
        v, T = at(nxt) - P, at(far[0]) - at(far[1])     # la direction générale, sans le tremblé de la main
        T /= np.maximum(np.linalg.norm(T, axis=2), 1e-9)[..., None]
        e = np.maximum((v ** 2).sum(2), 1e-12)
        Q = P.reshape(-1, 2)
        rows = np.arange(len(Q))
        self.n, self.k, self.loop = n, k, loop
        self.size = max(float(np.linalg.norm(Q.max(0) - Q.min(0))), 1e-6)
        self.d, self.x, self.y, self.u = (np.empty((n, k, n), np.float32) for _ in range(4))
        self.dot = np.minimum(Z.l / (DOT * self.size), 1).astype(np.float32)                # un point n'a pas de sens : ses voisins ne se repèrent pas sur lui
        go = np.linalg.norm(Z.c[None] - Z.c[:, None], axis=2)
        l, w = Z.l + .03 * self.size, np.where(loop, 360, abs(Z.w)) * self.dot
        self.twin = np.exp(-(np.log(l[:, None] / l[None]) / .5) ** 2 - ((w[:, None] - w[None]) / 120) ** 2 - (go / (.15 * self.size)) ** 2)      # deux traits voisins et pareils
        np.fill_diagonal(self.twin, 0)
        for j in range(n):                              # le point de j le plus proche de chaque point du dessin
            w = Q[:, None] - P[j][None]
            t = np.clip((w * v[j]).sum(2) / e[j], 0, 1)
            g = w - t[..., None] * v[j]
            d2 = (g ** 2).sum(2)
            s = d2.argmin(1)
            g, z = g[rows, s], T[j][s]
            d = np.sqrt(d2[rows, s])
            m = np.maximum(d, 1e-9)
            for name, val in (("d", d), ("x", (z * g).sum(1) / m), ("y", (z[:, 0] * g[:, 1] - z[:, 1] * g[:, 0]) / m), ("u", (s + t[rows, s]) / (k if loop[j] else k - 1))):
                getattr(self, name)[:, :, j] = val.reshape(n, k)

    def moved(self, scale):
        """Le même dessin, tourné ou mis à l'échelle : seules les distances changent"""
        w = object.__new__(Web)
        w.__dict__.update(self.__dict__, d=self.d * scale, size=self.size * scale)
        return w

    def weights(self, reach):
        """Qui compte pour qui : les plus proches surtout"""
        g = self.d.min(1) / reach
        g = np.minimum(g, g.T)
        w = np.exp(-g ** 2) + .02 / (1 + g ** 2)
        np.fill_diagonal(w, 0)
        return w / (w.sum(1, keepdims=True) + .3)


class Net:
    """Les paires possibles entre deux dessins, et ce que chacune coûte aux autres"""

    def __init__(self, A, B, ca, cb, unary, turns, *must):
        """ca, cb : milieu des traits, une fois A posé sur B ; unary [2, n, m] : coût de chaque paire, dans un sens et dans l'autre ; turns [2, n, m] : départ des boucles ;
        must : des réponses {i: j} dont les paires sont gardées quoi qu'il arrive"""
        self.A, self.B, self.n, self.m = A, B, A.n, B.n
        n, m, K = A.n, B.n, A.k
        reach = REACH * (A.size * B.size) ** .5
        wa, wb = A.weights(reach), B.weights(reach)
        C = min(CAND, 2 * m)
        flat = unary.transpose(1, 0, 2).reshape(n, -1)
        slot = np.argsort(flat, 1)[:, :C]
        # chaque trait de B garde aussi ses meilleurs prétendants
        best = unary.min(0)
        for j in range(m):
            for i in np.argsort(best[:, j])[:3]:
                b = int(unary[1, i, j] < unary[0, i, j])
                if b * m + j not in slot[i]:
                    free = [q for q in range(C - 1, 1, -1) if (slot[i, q] % m) != j and slot[i, q] >= 0 and q > C // 2]
                    if free:
                        slot[i, free[0]] = b * m + j
        for i in range(n):
            for k, j in enumerate(dict.fromkeys(g[i] for g in must if i in g)):
                if j not in slot[i] % m:
                    slot[i, C - 1 - k] = int(unary[1, i, j] < unary[0, i, j]) * m + j
        self.back, self.J = slot // m, slot % m
        self.U = np.take_along_axis(flat, slot, 1)
        r = np.arange(n)[:, None]
        roll = turns[self.back, r, self.J]
        both = A.loop[:, None] & B.loop[self.J]
        s = S[None, None]
        self.I = np.where(both[..., None], np.where(self.back[..., None] == 1, -s, s) + np.rint(roll * K).astype(int)[..., None], np.where(self.back[..., None] == 1, K - 1 - s, s)) % K
        # les couples de traits qui comptent
        if n <= 40:
            i, k = np.nonzero(~np.eye(n, dtype=bool))
        else:
            near = np.argsort(-wa, 1)[:, :10]
            pick = np.zeros((n, n), bool)
            pick[np.arange(n)[:, None], near] = True
            to = self.J[:, 0]
            pick |= (wb[to][:, to] >= np.sort(wb, 1)[:, -8][to][:, None]) & (wb[to][:, to] > .02)
            np.fill_diagonal(pick, False)
            i, k = np.nonzero(pick)
        self.i, self.k = i, k
        ja, lc = self.J[i][:, :, None], self.J[k][:, None, :]
        Ia = self.I[i][:, :, None]
        bl = 1 - 2 * self.back[k][:, None, :, None]
        cyc = both[k][:, None, :, None]
        a4 = lambda T: T[i[:, None], S[None], k[:, None]][:, None, None]
        b4 = lambda T: T[ja[..., None], Ia, lc[..., None]]
        fa, fb = np.minimum(a4(A.d) / reach, 1), np.minimum(b4(B.d) / reach, 1)
        ua, ub = a4(A.u), b4(B.u)
        ub = np.where(cyc, (ub - roll[k][:, None, :, None]) * bl % 1, np.where(bl < 0, 1 - ub, ub))
        du = abs(ua - ub)
        du = np.where(cyc, 2 * np.minimum(du, 1 - du), du)
        sure = np.minimum(A.dot[k][:, None, None, None], B.dot[lc][..., None])
        turn = sure * np.sqrt((fa * a4(A.x) - fb * b4(B.x) * bl) ** 2 + (fa * a4(A.y) - fb * b4(B.y) * bl) ** 2) / 2
        close = np.maximum(1 - fa, 1 - fb)
        rho = .15 + close
        pen = (rho * (.6 * turn + .4 * abs(fa - fb)) + .5 * np.minimum(1 - fa, 1 - fb) * np.minimum(2 * du, 1)).sum(3) / rho.sum(3)
        u, v = (ca[k] - ca[i])[:, None, None], cb[lc] - cb[ja]                                # de l'un à l'autre
        lu, lv, e = np.linalg.norm(u, axis=3), np.linalg.norm(v, axis=3), .1 * reach
        pen += (SIDE + .6 * (1 - sure[..., 0])) * np.linalg.norm(u - v, axis=3) / (lu + lv + e)
        w = .5 * (wa[i, k][:, None, None] + wb[ja, lc])
        over = np.maximum(-(u * v).sum(3) / (lu * lv + e * e), 0) * np.sqrt(A.twin[i, k][:, None, None] * B.twin[ja, lc])                              # deux jumeaux qui échangent leurs places
        self.W = (FORCE * w * (pen - LOST) + CROSS * over).astype(np.float32)
        self.W[np.broadcast_to(ja == lc, self.W.shape)] = 0

    def pull(self, p):
        """Ce que les autres paires, telles que p les croit, font payer à chacune"""
        M = np.zeros_like(p)
        np.add.at(M, self.i, np.einsum("eac,ec->ea", self.W, p[self.k]))
        np.add.at(M, self.k, np.einsum("eac,ea->ec", self.W, p[self.i]))
        return M

    def energy(self, a):
        """a [n] : place choisie dans la liste de chaque trait, -1 pour « seul »"""
        r = np.flatnonzero(a >= 0)
        return float(self.U[r, a[r]].sum()) + self.links(a)

    def links(self, a):
        """La part des relations seules"""
        e = np.flatnonzero((a[self.i] >= 0) & (a[self.k] >= 0))
        return float(self.W[e, a[self.i[e]], a[self.k[e]]].sum())

    def solve(self, fade, assign, rounds=24):
        """Toutes les paires ensemble : on part d'un avis flou, qui se précise à mesure qu'il devient cohérent"""
        n, m, C = self.n, self.m, self.J.shape[1]
        out = 2 * fade
        cost = self.U.copy()
        p = None
        col = self.J.ravel()
        for q in range(rounds):
            beta = 4 * 1.17 ** q
            x = np.exp(-beta * np.clip(cost - out, -3, 3))
            for _k in range(4):
                x = x / (1 + x.sum(1, keepdims=True))
                s = np.bincount(col, x.ravel(), m)
                x = x / np.maximum(1, s)[self.J]
            p = x if p is None else .5 * p + .5 * x
            cost = self.U + self.pull(p)
        a = self.settle(cost, fade, assign)
        return self.improve(a, fade, assign)

    def dense(self, cost):
        D = np.full((self.n, self.m), 9.0)
        r = np.arange(self.n)
        for c in range(self.J.shape[1] - 1, -1, -1):
            D[r, self.J[:, c]] = np.minimum(D[r, self.J[:, c]], cost[:, c])
        return D

    def settle(self, cost, fade, assign):
        got = assign(self.dense(cost), fade)
        a = np.full(self.n, -1)
        for i, j in got.items():
            c = np.flatnonzero(self.J[i] == j)
            if len(c):
                a[i] = c[cost[i, c].argmin()]
        return a

    def improve(self, a, fade, assign):
        """Des petits pas qui font baisser le coût de l'ensemble : tout réaffecter, puis échanger deux traits"""
        r = np.arange(self.n)
        score = lambda a: self.energy(a) - 2 * fade * (a >= 0).sum()
        e, fresh = score(a), True
        for _r in range(90):
            p = np.zeros_like(self.U)
            on = a >= 0
            p[r[on], a[on]] = 1
            G = self.U + self.pull(p)
            if fresh:
                new = self.settle(G, fade, assign)
                f = score(new)
                if f < e - 1e-4:
                    a, e = new, f
                    continue
            now = np.where(on, G[r, np.maximum(a, 0)], 2 * fade)
            at = np.where(on, self.J[r, np.maximum(a, 0)], -1)
            own = {int(j): int(i) for i, j in zip(r, at) if j >= 0}
            gain = G - now[:, None]
            tries = []
            for i, c in zip(*np.nonzero(gain < .9)):    # i prend la place d'un autre, qui prend la sienne ou reste seul
                j = int(self.J[i, c])
                if j == at[i] and c == a[i]:
                    continue
                k = own.get(j)
                if k is None or k == i:
                    tries.append((gain[i, c], i, c, -1, -1))
                    continue
                d = np.flatnonzero(self.J[k] == at[i]) if at[i] >= 0 else ()
                for q in d:
                    tries.append((gain[i, c] + gain[k, q], i, c, k, q))
                tries.append((gain[i, c] + 2 * fade - now[k], i, c, k, -1))
            tries.sort(key=lambda t: t[0])
            for _g, i, c, k, q in tries[:80]:
                new = a.copy()
                new[i] = c
                if k >= 0:
                    new[k] = q
                f = score(new)
                if f < e - 1e-4:
                    a, e, fresh = new, f, False
                    break
            else:
                if fresh:
                    break
                fresh = True                            # plus aucun échange utile : une dernière fois, tous ensemble
        return a

    def at(self, got):
        """Le contraire de got : la place de chaque paire dans la liste"""
        a = np.full(self.n, -1)
        for i, j in got.items():
            c = np.flatnonzero(self.J[i] == j)
            if len(c):
                a[i] = c[self.U[i, c].argmin()]
        return a

    def got(self, a):
        return {int(i): int(self.J[i, a[i]]) for i in np.flatnonzero(a >= 0)}
