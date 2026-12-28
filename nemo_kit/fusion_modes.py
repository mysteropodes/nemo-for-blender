"""Les modes de fusion d'After. Chaque formule est écrite une seule fois, dans ce qui est commun à Python et au langage des cartes graphiques :
la vue la compile telle quelle, le rendu la transforme en nœuds. Ce qu'on voit est donc ce qu'on rend.
b : l'image du dessous, s : le calque, tous deux tels qu'à l'écran (sRGB, de 0 à 1), comme dans After par défaut.
Sources : « Compositing and Blending » du W3C ; documentation publique d'Adobe pour ceux que le W3C ne décrit pas."""
import re

HARD = "mix(2.0*{0}*{1},1.0-2.0*(1.0-{0})*(1.0-{1}),step(0.5,{1}))"
ADD = "min(b+s,1.0)"
# (identifiant, nom, formule), None = séparateur ; dans l'ordre du menu d'After
TABLE = [
    ("NORMAL", "Normal", "s"), ("DISSOLVE", "Dissoudre", "s"), None,
    ("DARKEN", "Obscurcir", "min(b,s)"), ("MULTIPLY", "Produit", "b*s"), ("COLOR_BURN", "Densité couleur +", "1.0-min((1.0-b)/max(s,0.00001),1.0)"),
    ("LINEAR_BURN", "Densité linéaire +", "max(b+s-1.0,0.0)"), ("DARKER_COLOR", "Couleur plus sombre", "mix(s,b,step(lum(b),lum(s)))"), None,
    ("ADD", "Addition", ADD), ("LIGHTEN", "Éclaircir", "max(b,s)"), ("SCREEN", "Superposition", "b+s-b*s"), ("COLOR_DODGE", "Densité couleur -", "min(b/max(1.0-s,0.00001),1.0)"),
    ("LINEAR_DODGE", "Densité linéaire -", ADD), ("LIGHTER_COLOR", "Couleur plus claire", "mix(b,s,step(lum(b),lum(s)))"), None,
    ("OVERLAY", "Incrustation", HARD.format("s", "b")), ("SOFT_LIGHT", "Lumière tamisée", "mix(b-(1.0-2.0*s)*b*(1.0-b),b+(2.0*s-1.0)*(mix(((16.0*b-12.0)*b+4.0)*b,sqrt(b),step(0.25,b))-b),step(0.5,s))"),
    ("HARD_LIGHT", "Lumière crue", HARD.format("b", "s")), ("LINEAR_LIGHT", "Lumière linéaire", "min(max(b+2.0*s-1.0,0.0),1.0)"),
    ("VIVID_LIGHT", "Lumière vive", "mix(1.0-min((1.0-b)/max(2.0*s,0.00001),1.0),min(b/max(2.0-2.0*s,0.00001),1.0),step(0.5,s))"),
    ("PIN_LIGHT", "Lumière ponctuelle", "mix(min(b,2.0*s),max(b,2.0*s-1.0),step(0.5,s))"), ("HARD_MIX", "Mélange maximal", "step(0.999,b+s)"), None,
    ("DIFFERENCE", "Différence", "abs(b-s)"), ("EXCLUSION", "Exclusion", "b+s-2.0*b*s"), ("SUBTRACT", "Soustraction", "max(b-s,0.0)"), ("DIVIDE", "Division", "min(b/max(s,0.00001),1.0)"), None,
    ("HUE", "Teinte", "setlum(setsat(s,top(b)-low(b)),lum(b))"), ("SATURATION", "Saturation", "setlum(setsat(b,top(s)-low(s)),lum(b))"), ("COLOR", "Couleur", "setlum(s,lum(b))"), ("LUMINOSITY", "Luminosité", "setlum(b,lum(s))"), None,
    # ceux-ci ne changent pas les couleurs du dessous mais sa transparence : la formule est ce qu'il en reste
    ("STENCIL_ALPHA", "Alpha métrique", "k"), ("STENCIL_LUMA", "Luminance métrique", "k*lum(s)"), ("SILHOUETTE_ALPHA", "Silhouette alpha", "1.0-k"), ("SILHOUETTE_LUMA", "Silhouette luminance", "1.0-k*lum(s)")]
FORMULAS = {q[0]: q[2] for q in TABLE if q}
NAMES = {q[0]: q[1] for q in TABLE if q}
ORDER = [q[0] for q in TABLE if q]

FUNCS = [("float", "lum", "vec3 c", "dot(c,vec3(0.3,0.59,0.11))"), ("float", "low", "vec3 c", "min(c.r,min(c.g,c.b))"), ("float", "top", "vec3 c", "max(c.r,max(c.g,c.b))"),
         ("vec3", "setsat", "vec3 c, float k", "(c-low(c))*(k/max(top(c)-low(c),0.00001))"),
         ("vec3", "clipl", "vec3 c, float l", "l+(c-l)*mix(1.0,l/max(l-low(c),0.00001),step(low(c),0.0))"),
         ("vec3", "cliph", "vec3 c, float l", "l+(c-l)*mix(1.0,(1.0-l)/max(top(c)-l,0.00001),step(1.0,top(c)))"),
         ("vec3", "setlum", "vec3 c, float l", "cliph(clipl(c+(l-lum(c)),l),l)"),
         ("vec3", "enc", "vec3 c", "mix(c*12.92,1.055*pow(max(c,0.000001),vec3(0.4166667))-0.055,step(0.0031308,c))"),
         ("vec3", "dec", "vec3 c", "mix(c/12.92,pow((max(c,0.0)+0.055)/1.055,vec3(2.4)),step(0.04045,c))"),
         ("float", "hash", "vec3 q", "fract((q.r+q.g+2.0*dot(q,vec3(q.g,q.b,q.r)+33.33))*(q.b+dot(q,vec3(q.g,q.b,q.r)+33.33)))")]
# A, a : ce qui est déjà fondu (couleur multipliée par sa transparence) ; S, c : le calque ; p : le pixel de la compo
STEPS = [("vec3", "b", "min(max(enc(A/max(a,0.00001)),0.0),1.0)"), ("vec3", "s", "min(max(enc(S/max(c,0.00001)),0.0),1.0)"), ("float", "k", "c")]
MIX = [("vec3", "f", "{}"), ("float", "o", "a+k-a*k"),
       ("vec3", "R", "mix(A,dec((mix(s,f,a)*k+b*((1.0-k)*a))/max(o,0.00001))*o,step(0.00001,k))"), ("float", "O", "o")]
# un mode suivi d'un « + » : le calque ne se voit que là où il y a déjà une image, dont la transparence ne change pas
KEEP = [("vec3", "f", "{}"), ("vec3", "R", "mix(A,dec(mix(b,f,k))*a,step(0.00001,k))"), ("float", "O", "a")]
CUT = [("float", "f", "{}"), ("vec3", "R", "A*f"), ("float", "O", "a*f")]


def steps(mode):
    """La suite d'étapes d'un mode → [(sorte, nom, formule)], jusqu'à R (couleur) et O (opacité)"""
    mode, keep = mode.removesuffix("+"), mode.endswith("+")
    out = STEPS[:2] + [("float", "k", "step(hash(fract(vec3(p.r,p.g,p.r)*0.1031))*0.997+0.002,c)")] if mode == "DISSOLVE" else list(STEPS)
    return out + [(t, n, e.replace("{}", FORMULAS[mode])) for t, n, e in (CUT if mode.startswith(("STENCIL", "SILHOUETTE")) else KEEP if keep else MIX)]


def glsl(mode):
    """→ (fonctions, corps) : le corps attend A, a, S, c et p"""
    return "\n".join(f"{t} {n}({a}) {{ return {e}; }}" for t, n, a, e in FUNCS), "\n".join(f"{t} {n} = {e};" for t, n, e in steps(mode))


# ---------------------------------------------------------------- les mêmes formules, en nœuds ou en nombres
class X:
    """Un nombre ou trois. Chaque composante est une prise de nœud, ou un nombre déjà connu"""
    net = None

    def __init__(self, *v):
        self.v = list(v)
    r, g, b = (property(lambda self, i=i: X(self.v[i])) for i in range(3))

    def __add__(self, o): return op("ADD", self, o)
    def __sub__(self, o): return op("SUBTRACT", self, o)
    def __mul__(self, o): return op("MULTIPLY", self, o)
    def __truediv__(self, o): return op("DIVIDE", self, o)
    def __radd__(self, o): return op("ADD", o, self)
    def __rsub__(self, o): return op("SUBTRACT", o, self)
    def __rmul__(self, o): return op("MULTIPLY", o, self)
    def __rtruediv__(self, o): return op("DIVIDE", o, self)


PLAIN = {"ADD": lambda a, b: a + b, "SUBTRACT": lambda a, b: a - b, "MULTIPLY": lambda a, b: a * b, "DIVIDE": lambda a, b: a / b, "MINIMUM": min, "MAXIMUM": max, "POWER": lambda a, b: a ** b,
         "LESS_THAN": lambda a, b: float(a < b), "ABSOLUTE": abs, "SQRT": lambda a: a ** .5, "FRACT": lambda a: a % 1.0}


def op(name, *args):
    args = [a if isinstance(a, X) else X(a) for a in args]
    n = max(len(a.v) for a in args)

    def one(q):
        if all(isinstance(v, (int, float)) for v in q):
            return PLAIN[name](*q)
        return X.net.math(name, *q)
    return X(*(one([a.v[i % len(a.v)] for a in args]) for i in range(n)))


def _step(e, x):
    return 1.0 - op("LESS_THAN", x, e)


def _env():
    e = {"min": lambda a, b: op("MINIMUM", a, b), "max": lambda a, b: op("MAXIMUM", a, b), "abs": lambda a: op("ABSOLUTE", a), "sqrt": lambda a: op("SQRT", a), "pow": lambda a, b: op("POWER", a, b),
         "fract": lambda a: op("FRACT", a), "step": _step, "mix": lambda a, b, t: a + (b - a) * t, "vec3": lambda *v: X(*(w for q in v for w in (q.v if isinstance(q, X) else [q]))),
         "dot": lambda a, b: (lambda m: m.r + m.g + m.b)(a * b), "__builtins__": {}}
    for _t, n, a, body in FUNCS:
        e[n] = eval(f"lambda {re.sub('vec3 |float ', '', a)}: {body}", e)
    return e


def run(mode, A, a, S, c, p, net=None):
    """Applique un mode → (couleur, opacité). Des nombres, ou des prises de nœuds si net est donné"""
    X.net, e = net, _env()
    e.update(A=X(*A), a=X(a), S=X(*S), c=X(c), p=X(*p))
    for _t, n, body in steps(mode):
        e[n] = eval(body, e)
    return e["R"].v, e["O"].v[0]
