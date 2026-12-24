"""Un intervalle ouvert dans « Paires de traits » : qui va avec qui, ce qu'on impose à la main, et ce que cela donne.
Rien n'est écrit dans le projet avant apply()."""
import numpy as np
from . import anim2d, bow, inbetween, jumeaux, ties, tint, tween
from .flow import Flow, is_flow
from .pairing import pairs

DOUBT = -.05                                               # au-delà, la paire mérite un coup d'œil (ties.doubts)


class Sheet:
    """Les deux dessins d'un même sous-calque"""

    def __init__(self, no, m, A, B):
        self.no, self.m, self.A, self.B = no, m, A, B
        self.marks = [np.array([ties.mark(q, ties.LINK) for q in A], int), np.array([ties.mark(q, ties.FROM if ties.FROM in q["at"] else ties.LINK) for q in B], int),
                      np.array([ties.mark(q, ties.SENSE) for q in A], int), np.array([bow.read(q) for q in A]).reshape(-1, 2, 2)]
        ink = [[not tint.poured(q) for q in L] for L in (A, B)]
        both = all(any(k) for k in ink)                 # les couleurs du pot suivent les traits : seuls les traits se choisissent
        self.shown = [[i for i, k in enumerate(L) if k or not both] for L in ink]
        self.solve()

    def solve(self):
        a, b, s, v = self.marks
        A = [bow.marked(ties.marked(q, **{ties.LINK: a[i], ties.SENSE: s[i]}), v[i]) for i, q in enumerate(self.A)]
        B = [ties.marked(q, **{ties.FROM: b[j]}) for j, q in enumerate(self.B)]
        self.todo = inbetween.plan(A, B)
        self.pairs, self.back = {}, {}                  # {trait de départ: [traits d'arrivée]} : un trait peut se séparer en deux
        for q in self.todo[0]:
            i, j = (z.get("no", z.get("of")) for z in (q.a, q.b))
            self.pairs.setdefault(i, []).append(j)
            self.back[i] = float(np.median(np.diff(q.ib))) < 0
        self.doubt = {i: A[i].get("doubt", 0.0) for i in self.pairs}

    def mates(self, side, i):
        return list(self.pairs.get(i, ())) if side == 0 else [a for a, L in self.pairs.items() if i in L]

    def forced(self, i):
        a, b = self.marks[:2]
        return a[i] > 0 and any(b[j] == a[i] for j in self.pairs.get(i, ()))

    def doubts(self):
        return [i for i, L in self.pairs.items() if i in self.shown[0] and self.doubt[i] > DOUBT and not self.forced(i)]

    def singles(self, side):
        return [i for i in self.shown[side] if not self.mates(side, i)]

    # ---- ce qu'on impose
    def free(self, side, i, to=0):
        """Ce trait n'est plus tenu par personne, ni son pendant par lui"""
        m = self.marks[side]
        if m[i] > 0:
            other = self.marks[1 - side]
            if side:
                self.marks[2][other == m[i]] = 0
            other[other == m[i]] = 0
        m[i] = to
        if side == 0:
            self.marks[2][i] = 0

    def link(self, i, j):
        self.free(0, i)
        self.free(1, j)
        self.marks[0][i] = self.marks[1][j] = max(self.marks[0].max(), self.marks[1].max(), 0) + 1

    def join(self, I, J):
        got = ties.together(self.A, self.B, I, J, pairs)
        for i, j in got.items():
            self.link(i, j)
        return len(got)

    def flip(self, i):
        """Le trait se lit de l'autre bout. La paire est tenue : ce sens n'a de sens que pour elle"""
        back = self.back[i]
        if not self.forced(i):
            self.link(i, self.pairs[i][0])
        self.marks[2][i] = 1 if back else 2

    # ---- la trajectoire
    def parts(self, i):
        """Ce trait et son pendant, prêts à calculer ; deux s'il se coupe en deux"""
        return [q for q in self.todo[0] if q.a.get("no", q.a.get("of")) == i]

    def grips(self, i, arc):
        """Les poignées de ce trait, réglées ou venues de l'arc de l'intervalle"""
        L, v = self.parts(i), self.marks[3][i]
        return v.copy() if v.any() or not L else bow.of_arc(np.mean([q.cq - q.cp for q in L], 0), arc)

    def bend(self, i, v):
        """Donne ces poignées au trait, sans refaire les paires"""
        self.marks[3][i] = v
        for q in self.parts(i):
            q.a = bow.marked(q.a, v)
            q.bow = bow.of(q.a, q.cq - q.cp, np.linalg.norm(np.ptp(q.P, axis=0)))

    def at(self, t, arc, flow):
        """[(trait de départ ou rien, trait d'arrivée ou rien, points, fermé)] à cet instant"""
        L, alone, _coats = self.todo
        alone = [q for q in alone if not tint.poured(q[1])]
        keys = [(q.rank, (q.a.get("no", q.a.get("of")), q.b.get("no", q.b.get("of")))) for q in L]
        keys += [(r, (None, q.get("no")) if end else (q.get("no"), None)) for r, q, _n, end in alone]
        keys = [k for _r, k in sorted(keys, key=lambda x: x[0])]
        return [(*k, q["xy"], q["loop"]) for k, q in zip(keys, inbetween.between((L, alone, []), t, arc, flow))]


class Span:
    def __init__(self, o, k, e):
        self.o, self.k, self.e = o, k, e
        self.q = tween.read(o, k)
        if not self.q["step"]:
            self.q.update(step=1, live=True)
        self.ease = (lambda t: t) if is_flow(self.q) else tween.ease_of(self.q)
        self.sheets, self.near, self.flows = {}, {}, {}
        chain = tween.around(o, k, e) if is_flow(self.q) else (None, None)
        for n, lay in enumerate(o.data.layers):
            fr = {f.frame_number: f.drawing for f in lay.frames if f.drawing}
            A, B = (inbetween.strokes(fr[f]) if f in fr else [] for f in (k, e))
            if not A and not B:
                continue
            self.sheets[n] = Sheet(n, np.array(lay.matrix_local), A, B)
            p, x = (c if c and c[0] in fr else None for c in chain)
            self.near[n] = (p and (inbetween.plan(inbetween.strokes(fr[p[0]]), A)[0], p[1], k - p[0]), x and (inbetween.plan(B, inbetween.strokes(fr[x[0]]))[0], x[1], x[0] - e))
        self.start = self.save()
        self.past, self.next = [], []

    def save(self):
        return {n: [m.copy() for m in s.marks] for n, s in self.sheets.items()}

    def load(self, state):
        for n, s in self.sheets.items():
            if any((a != b).any() for a, b in zip(s.marks, state[n])):
                s.marks = [m.copy() for m in state[n]]
                s.solve()
                self.flows.pop(n, None)

    def act(self, do):
        """Fait une correction, qu'on peut annuler → ce que rend do"""
        old = self.save()
        out = do()
        new, now = self.save(), self.sheets
        moved = [n for n in now if any((a != b).any() for a, b in zip(old[n], new[n]))]
        if moved:
            self.past.append(old)
            self.next.clear()
        for n in moved:
            now[n].solve()
            self.flows.pop(n, None)
        return out

    def bend(self, new):
        """{(sous-calque, trait): poignées}, pendant que la souris tire"""
        for (n, i), v in new.items():
            self.sheets[n].bend(i, v)
            self.flows.pop(n, None)

    def bent(self, old):
        """Le geste est fini. old : l'état d'avant → vrai si quelque chose a changé"""
        if any((a != b).any() for n, s in self.sheets.items() for a, b in zip(s.marks, old[n])):
            self.past.append(old)
            self.next.clear()
            return True

    def undo(self, back=True):
        one, two = (self.past, self.next) if back else (self.next, self.past)
        if one:
            two.append(self.save())
            self.load(one.pop())
        return bool(one) or bool(two)

    def changed(self):
        return any((a != b).any() for n, s in self.sheets.items() for a, b in zip(s.marks, self.start[n]))

    def frames(self):
        """Les images où un dessin change, clés comprises"""
        return [*range(self.k, self.e, self.q["step"]), self.e]

    def at(self, f):
        """{sous-calque: traits} à l'image f"""
        t = self.ease((f - self.k) / (self.e - self.k))
        return {n: s.at(t, self.q["arc"], self.flow(n)) for n, s in self.sheets.items()}

    def flow(self, n):
        if n not in self.flows:
            todo = self.sheets[n].todo[0]
            self.flows[n] = Flow(todo, self.q["arc"], inbetween.frame, self.e - self.k, *self.near[n]) if is_flow(self.q) and todo else None
        return self.flows[n]

    def pace(self, n, f):
        """Où en est le mouvement à l'image f, de 0 à 1"""
        t, w = self.ease((f - self.k) / (self.e - self.k)), self.flow(n)
        return w.pace(t) if w else t

    def write(self):
        """Range les marques dans les deux dessins"""
        for n, s in self.sheets.items():
            fr = {f.frame_number: f.drawing for f in self.o.data.layers[n].frames if f.drawing}
            start, end = fr.get(self.k), fr.get(self.e)
            for dr, name, v in ((start, ties.LINK, s.marks[0]), (start, ties.SENSE, s.marks[2]), (end, ties.FROM, s.marks[1])):
                if dr is None or not len(v):
                    continue
                old = dr.attributes.get(name)
                if name != ties.SENSE and dr.attributes.get(ties.FROM) is None and dr.attributes.get(ties.LINK) is not None:
                    put(dr, ties.FROM, values(dr, ties.LINK))         # ancien projet : ce que ce dessin disait en tant qu'arrivée reste vrai
                    old = dr.attributes.get(name)
                if old is not None or v.any():
                    put(dr, name, v)
            if start is not None and len(s.marks[3]):
                bow.put(start, s.marks[3])


def values(dr, name):
    v = np.zeros(len(dr.strokes), np.int32)
    dr.attributes[name].data.foreach_get("value", v)
    return v


def put(dr, name, v):
    a = dr.attributes.get(name) or dr.attributes.new(name, "INT", "CURVE")
    a.data.foreach_set("value", np.asarray(v, np.int32))


def spans(o):
    """Les intervalles qu'on peut ouvrir : deux dessins qui se suivent, avec de la place entre eux"""
    L, ks = tween.spans(o)
    return [(k, e) for k, e, _m in L if e is not None and jumeaux.lead(o, k, e)[0] == k and ks[k] == ks[e] == "FULL" and e - k > 1]


def apply(done, bare=None):
    """Écrit les corrections et refait les intervalles touchés. bare : à calculer même sans correction, s'il est encore vide"""
    todo = [s for s in done if s.changed() or s is bare and not any(s.k < f < s.e for f in anim2d.keys(s.o))]
    for s in todo:
        s.write()
    for s in todo:
        q = tween.read(s.o, s.k)
        q.update(step=max(1, q["step"]), live=q["live"] or not q["step"])
        tween.compute(s.o, s.k, s.e, q, ready={n: t.todo for n, t in s.sheets.items()})
    for o in {s.o for s in todo}:
        tween.check(o)
        o.data.update_tag()
    return len(todo)
