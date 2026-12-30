"""Trois réponses d'After : la couleur du fond, le hasard « gauss », la position d'un calque lue dans une autre compo. Une expression d'avant garde les siennes"""
import sys, os; sys.path.insert(0, os.path.dirname(__file__))
from commun import *
from bl_ext.user_default.nemo_kit import comp, expr_commandes, expr_notes, exprs, js
A = bpy.ops.nemo_kit; S = bpy.context.scene; W = bpy.context.window
compo(600, 400); A.add_layer(kind="RECT"); la = bpy.context.object; la.name = "Autre calque"; la.location = (1, 0, 0); S.name = "Grande"
A.comp_new("EXEC_DEFAULT", preset="CUSTOM", width=200, height=100, fps=25, seconds=40, color=(.2, .4, .6), comp_name="Petite"); P = bpy.context.window.scene
A.add_layer(kind="RECT"); o = bpy.context.object; o.name = "Moi"; bpy.context.view_layer.update()
def ecrit(t, v=3): e = expr_commandes.put(o, "location", t); r = expr_notes.recs(o); r["location"]["v"] = v; expr_notes._save(o, r) if v != 3 else None; exprs._memo.clear(); exprs.bake(o, "location") if v != 3 else None; return e
def suite(n=1): return [exprs.out(o, "location", exprs.post(o, "location", f)) for f in range(1, 1 + n)]
def pres(a, b, e=.6): return all(abs(x - y) <= e for x, y in zip(a, b))
ok("l'essai a le moteur JavaScript", js.available(), js.available())
J = 'var c = thisComp.bgColor; [c[0] * 100, c[2] * 100]'; e = ecrit(J); w = comp.get_background(P); ok("bgColor : la couleur du fond", not e and pres(suite()[0], (w[0] * 100, w[2] * 100)), (e, suite(), w))
comp.set_background(P, (1, 0, .5)); exprs._memo.clear(); exprs.ensure(o, "location"); ok("elle change : recalculée", pres(suite()[0], (100, 50)), suite()); ecrit(J, 2); ok("une expression d'avant : noir", pres(suite()[0], (0, 0)), suite())
J = 'comp("Grande").layer("Autre calque").position'; e = ecrit(J); ok("une position dans une autre compo compte depuis son coin à elle", not e and pres(suite()[0], (400, 200)), (e, suite())); ecrit(J, 2); ok("une expression d'avant : depuis celui de la compo ouverte", pres(suite()[0], (200, 50)), suite())
J = 'comp("Grande").layer("Autre calque").toComp([0, 0])'; e = ecrit(J); ok("toComp aussi", not e and pres(suite()[0], (400, 200)), (e, suite()))
J = 'thisLayer.position + [10, 0]'; e = ecrit(J); ok("un calque de la compo ouverte ne bouge pas", not e and pres(suite()[0], (110, 50)), (e, suite()))
J = '[gaussRandom(0, 100), gaussRandom(0, 100)]'
def part(v): e = ecrit(J, v); L = [x for q in suite(1000) for x in q]; return e, sum(0 <= x <= 100 for x in L) / len(L), sum(L) / len(L)
e, k, m = part(3); ok("gaussRandom : neuf tirages sur dix entre les bornes, autour du milieu", not e and .87 < k < .93 and abs(m - 50) < 3, (e, k, m)); e, k, _m = part(2); ok("une expression d'avant : plus serré", k > .97, k)
