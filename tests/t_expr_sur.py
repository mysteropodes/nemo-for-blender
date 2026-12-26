"""Le garde-fou des expressions calculées en Python : ce que Nemo écrit passe, un texte piégé est refusé avant tout calcul."""
import sys, os, math, time; sys.path.insert(0, os.environ["AK_TESTS"])
from commun import *
from bl_ext.user_default.nemo_kit import expr_sur

# les noms que Nemo rend disponibles, comme dans exprs._safe
NOMS = {k: getattr(math, k) for k in dir(math) if not k.startswith("_")}
NOMS |= {"frame": 12.0, "v0": 100.0, "v1": 40.0, "w0": 7.0,
         "min": min, "max": max, "abs": abs, "round": round, "pow": pow,
         "lerp": lambda a, b, t: a + (b - a) * t, "clamp": lambda x, a=0, b=1: min(b, max(a, x)), "__builtins__": {}}


def vaut(expr, attendu):
    try:
        r = expr_sur.valeur(expr, dict(NOMS))
    except Exception as e:
        return ok("calcule : " + expr, False, repr(e))
    ok("calcule : " + expr, abs(r - attendu) < 1e-6, (r, attendu))


def refuse(expr, pourquoi):
    try:
        expr_sur.valeur(expr, dict(NOMS))
        ok("refuse : " + pourquoi, False, "a été calculée")
    except expr_sur.Refuse:
        ok("refuse : " + pourquoi, True)
    except Exception as e:
        ok("refuse : " + pourquoi, False, "mauvaise erreur : " + repr(e))


# ---- ce que Nemo produit vraiment doit passer et donner le bon nombre
vaut("(v0+w0)*1.0+0.0", 107.0)                           # un pickwhip de position (links.py)
vaut("(v0*2.0+5.0)", 205.0)
vaut("floor(frame+.5)", 12.0)                            # blur.py
vaut("frame*90/24", 45.0)
vaut("1.0 if 0<=frame<10 else 0.0", 0.0)                 # fusion.py : une fenêtre de temps
vaut("1.0 if 0<=frame<=20 else 0.0", 1.0)
vaut("v0 if v0>=0 and v0<=200 else v0-floor(v0)", 100.0)  # follow.py
vaut("max(0,min(v1,100))/max(1e-6,100)", 0.4)            # parents_pose.py
vaut("floor(min(max(frame/100,0),1)*(20-0)+.5)", 2.0)   # fx_turn.py : un bouton qui saute d'un cran à l'autre
vaut("-v0*0.5", -50.0)
vaut("clamp(v0*3)", 1.0)

# ---- un texte qui sort de ce vocabulaire est refusé, et jamais calculé
refuse("frame.__class__", "accès à un attribut")
refuse("().__class__", "accès à un attribut sur un littéral")
refuse("frame[0]", "indexation")
refuse("inconnu + 1", "nom inconnu")
refuse("__import__", "nom en double tiret-bas")
refuse("[frame]", "une liste")
refuse("{frame}", "un ensemble")
refuse("(lambda: 1)()", "une fonction anonyme")
refuse("'abc'", "un texte")
refuse("frame if True else 0", "une constante booléenne")
refuse("f'{frame}'", "un texte formaté")

# ---- un appel ne vaut que vers une fonction fournie, par son nom seul
vaut("max(v0, v1)", 100.0)
refuse("max.__call__(v0)", "appel via un attribut")
refuse("open('x')", "appel d'une fonction non fournie")

# ---- un calcul permis mais démesuré s'arrête aussitôt sur une erreur, au lieu de figer Blender
def trop_grand(expr):
    t = time.perf_counter()
    try:
        expr_sur.valeur(expr, dict(NOMS))
        ok("trop grand : " + expr, False, "a été calculée")
    except OverflowError:
        ok("trop grand : " + expr, time.perf_counter() - t < 0.5, round(time.perf_counter() - t, 3))
    except Exception as e:
        ok("trop grand : " + expr, False, "mauvaise erreur : " + repr(e))


trop_grand("9**9**9")
trop_grand("pow(9, pow(9, 9))")
trop_grand("floor(9.0)**floor(9.0)**floor(9.0)")       # floor rend un nombre entier
trop_grand("round(v0)**round(v0)**round(v0)")
trop_grand("factorial(10**6)")
trop_grand("comb(10**7, 5*10**6)")
trop_grand("perm(10**7, 10**6)")
trop_grand("perm(10**6)")
vaut("2**10 + pow(2, 3) + pow(3, 4, 5)", 1033.0)         # les puissances ordinaires gardent leur valeur
vaut("(-2)**3 + v0**0.5 + 2**-1", 2.5)
vaut("factorial(5) + comb(5, 2) + perm(5, 2) + perm(4)", 174.0)

# ---- une expression mal écrite lève une erreur de syntaxe, pas un refus
try:
    expr_sur.valeur("frame +", dict(NOMS))
    ok("mal écrite : erreur de syntaxe", False, "aucune erreur")
except SyntaxError:
    ok("mal écrite : erreur de syntaxe", True)
except Exception as e:
    ok("mal écrite : erreur de syntaxe", False, repr(e))

# ---- le résultat est le même au deuxième passage (cache)
vaut("(v0+w0)*1.0+0.0", 107.0)
ok("le cache garde les expressions vues", len(expr_sur._vus) > 10, len(expr_sur._vus))
