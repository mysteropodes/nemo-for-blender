"""Une valeur changée sur un calque choisi change sur tous les calques choisis : tirée, chacun garde son écart ; tapée, tous prennent la même"""
from . import anchor, drawings, exprs, fx, fx_pile, index, multiparent, remap, source_text, tl_data, trace
from .chrono import stopwatch
from .comp_lu import comp_of
from .units import T

OWN = {drawings.PATH, index.PATH, remap.PATH, source_text.PATH, trace.PATH}      # propres à un calque : rien à partager


def _has(o, p, kind):
    """Ce calque a-t-il la même propriété ? Pour un effet : le même effet à la même place dans la pile"""
    if p == tl_data.OPACITY:
        return o.type in tl_data.SOLID or tl_data.KEY in o
    if p == anchor.PATH:
        return True
    if p.startswith('["fx'):
        q = fx.spec(o, p)
        return bool(q) and (q[1], q[2][0]) == kind
    v = tl_data.value(o, p)
    return isinstance(v, (int, float)) or tl_data.many(v)


def mates(context, o, p):
    """Les autres calques choisis à changer avec celui-ci. Aucun si lui n'est pas choisi, ni pour ce qui n'a de sens que sur un calque"""
    L = T().picked_layers(context)
    if o not in L or p in OWN or p.startswith(("\x00", "pose", multiparent.HEAD)):
        return []
    q = fx.spec(o, p)
    kind = q and (q[1], q[2][0])
    if p.startswith(fx_pile.EXPO):                      # deux exemplaires de la même compo ; ailleurs, le même numéro dit autre chose
        L = [m for m in L if comp_of(m) == comp_of(o)]
    return [m for m in L if m != o and not m.hide_select and _has(m, p, kind) and not exprs.on(m, p)]


class Lot:                                              # les compagnons d'un geste, avec leur valeur d'avant
    def __init__(self, context, o, p, i):
        self.p, self.i, self.L = p, i, []
        for m in mates(context, o, p):
            v = tl_data.value(m, p)
            self.L.append((m, T().read_value(m, p, i), tuple(v) if tl_data.many(v) else None))

    def words(self):
        return f"et {len(self.L)} autres calques   " if len(self.L) > 1 else "et 1 autre calque   " if self.L else ""

    def shift(self, d):
        for m, was, _all in self.L:
            T().write_value(m, self.p, self.i, was + d)

    def put(self, v):
        for m, _was, _all in self.L:
            T().write_value(m, self.p, self.i, v)

    def back(self):
        """Comme avant : une échelle liée avait entraîné les autres axes"""
        for m, was, full in self.L:
            T().write_value(m, self.p, self.i, was)
            v = tl_data.value(m, self.p)
            if full and tl_data.many(v):
                v[:] = full
                m.update_tag()

    def key(self, context):
        for m, *_ in self.L:
            T().key_if_animated(context, m, self.p, self.i)


def chrono(context, o, p):
    """Le chronomètre des Propriétés : tous les calques choisis s'animent, ou plus aucun, selon ce que fait celui-ci"""
    was, L = bool(T().curves_for(o, p)), mates(context, o, p)
    stopwatch(context, o, p)
    for m in L:
        if bool(T().curves_for(m, p)) == was:
            stopwatch(context, m, p)
