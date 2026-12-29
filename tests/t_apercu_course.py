"""Le moteur 2D ou Blender : qui garde l'aperçu d'une compo. Du calcul pur, avec une fausse montre : se joue aussi sans Blender (python3 tests/t_apercu_course.py)"""
import os
try: from bl_ext.user_default.nemo_kit import apercu_course as K
except ImportError:
    import importlib.util; q = importlib.util.spec_from_file_location("apercu_course", os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "nemo_kit", "apercu_course.py")); K = importlib.util.module_from_spec(q); q.loader.exec_module(K)
def ok(n, c, i=""): print("RESULTAT", "ok " if c else "ECHEC", n, i, flush=True)
class Montre: t = 0.0; perf_counter = classmethod(lambda c: c.t)
vraie, K.time = K.time, Montre
def blender(n, s, q=1, compo="a"):
    for _ in range(n): K.blender(compo, q); Montre.t += s
def moteur(n, s, compo="a"):
    for _ in range(n): K.commence(compo, True); Montre.t += s
def neuf(): K.oublie(); Montre.t += 5
def pres(a, b): return a is not None and abs(a - b) < 1e-6
try:
    neuf(); blender(3, .1); ok("trois images de Blender ne disent rien", K.temps("a", False) is None and not K.lent("a")); blender(3, .1); ok("six, si", pres(K.temps("a", False), .1), K.temps("a", False))
    moteur(8, .3); ok("le moteur a le temps de s'y mettre", not K.lent("a")); moteur(6, .3); ok("plus lent, il laisse la place", K.lent("a"))
    blender(6, .12); ok("et n'y revient pas pour si peu", K.lent("a")); blender(24, .5); ok("la compo s'est alourdie : il a de nouveau sa chance", not K.lent("a")); moteur(12, .3); ok("et la garde", not K.lent("a"), K._temps)
    neuf(); blender(6, .1); moteur(12, .05); ok("plus rapide, il reste", not K.lent("a")); neuf(); blender(6, .1); moteur(12, .105); ok("à si peu près, il reste aussi", not K.lent("a"))
    neuf(); blender(2, 5, 16); blender(6, .1, 1); ok("une image fine du début ne compte pas contre une première passe", pres(K.temps("a", False), .1), K.temps("a", False)); blender(6, 3, 16); K.coupe(); ok("ni celles qu'on affine ensuite", pres(K.temps("a", False), .1), K.temps("a", False))
    neuf(); blender(5, .1); K.coupe(); Montre.t += 60; blender(5, .1); ok("une pause ne compte pas", pres(K.temps("a", False), .1), K.temps("a", False)); blender(6, .1, compo="b"); ok("une compo ne dit rien d'une autre", K.temps("b", True) is None and pres(K.temps("b", False), .1))
finally: K.oublie(); K.time = vraie
