"""Écrire un calcul de nœuds comme une formule"""


class N:
    """Un nombre dans les nœuds : « x * 2 + y » pose les nœuds qui le calculent"""
    __slots__ = ("net", "v")

    def __init__(self, net, v):
        self.net, self.v = net, v

    def op(self, name, *o):
        return N(self.net, self.net.math(name, self.v, *(q.v if isinstance(q, N) else float(q) for q in o)))

    def of(self, v):
        return N(self.net, float(v))

    __add__ = __radd__ = lambda s, o: s.op("ADD", o)
    __mul__ = __rmul__ = lambda s, o: s.op("MULTIPLY", o)
    __sub__ = lambda s, o: s.op("SUBTRACT", o)
    __rsub__ = lambda s, o: s.of(o).op("SUBTRACT", s)
    __truediv__ = lambda s, o: s.op("DIVIDE", o)
    __rtruediv__ = lambda s, o: s.of(o).op("DIVIDE", s)
    __pow__ = lambda s, o: s.op("POWER", o)
    __mod__ = lambda s, o: s.op("FLOORED_MODULO", o)
    __neg__ = lambda s: s * -1
    __abs__ = lambda s: s.op("ABSOLUTE")

    def least(self, o):
        return self.op("MAXIMUM", o)

    def most(self, o):
        return self.op("MINIMUM", o)

    def over(self, o):
        return self.op("GREATER_THAN", o)

    def under(self, o):
        return self.op("LESS_THAN", o)

    sin = lambda s: s.op("SINE")
    cos = lambda s: s.op("COSINE")
    rad = lambda s: s.op("RADIANS")
    floor = lambda s: s.op("FLOOR")
    round = lambda s: s.op("ROUND")
    fract = lambda s: s.op("FRACT")
    root = lambda s: s.op("SQRT")

    def span(self, a, b, soft=False):
        """0 avant a, 1 après b"""
        v = lambda q: q.v if isinstance(q, N) else float(q)
        return N(self.net, self.net("ShaderNodeMapRange", {0: self.v, 1: v(a), 2: v(b)}, interpolation_type="SMOOTHSTEP" if soft else "LINEAR").outputs[0])
