"""Une expression qui lit un effet ne se recalcule que si ce qu'elle lit a changé, même quand des effets ont un nom à eux."""
import os, sys; sys.path.insert(0, os.environ["AK_TESTS"])
from commun import *
from bl_ext.user_default.nemo_kit import exprs, expr_commandes, units, fx, js
compo(1920, 1080); ops = bpy.ops.nemo_kit; sc.frame_start, sc.frame_end = 1, 50
ok("moteur", js.available())


def neuf(kind, nom):
    ops.add_layer(kind=kind); o = bpy.context.object; o.name = nom
    bpy.context.view_layer.update(); return o


def regle(o, i, v): fx.set_param(o, i, fx.FX["slider"][3][0], v)


FAITS, vrai = [], exprs.bake
exprs.bake = lambda o, p: (FAITS.append(o.name), vrai(o, p))[1]


def refaits(geste=lambda: None):
    """Les calques recalculés après ce geste"""
    FAITS.clear(); geste(); bpy.context.view_layer.update(); exprs.settle(); return sorted(set(FAITS))


def bouge(): c.location.x += 1


def lu(o): sc.frame_set(10); return round(o.ak_opacity, 1)


n = neuf("NULL", "N"); a, b, c = (neuf("RECT", x) for x in "ABC")
fx.add(bpy.context, n, "slider"); regle(n, 1, 40)
e = expr_commandes.put(a, units.OPA, 'thisComp.layer("N").effect(1)(1)'); exprs.settle()
ok("un effet sans nom à lui : rien à refaire", e is None and refaits() == [], (e, FAITS))
fx.add(bpy.context, n, "slider"); regle(n, 2, 70)
ok("le deuxième effet a son nom", bool(n.get("ak_fxn")), dict(n.get("ak_fxn", {})))
e = expr_commandes.put(b, units.OPA, 'thisComp.layer("N").effect(2)(1)'); exprs.settle()
ok("deux effets : rien à refaire", e is None and refaits() == [], (e, FAITS))
f = refaits(lambda: regle(n, 2, 20)); ok("seule l'expression qui lit la valeur est refaite", f == ["B"], f)
ok("sa valeur suit", (lu(a), lu(b)) == (40, 20), (lu(a), lu(b)))
f = refaits(bouge); ok("un autre calque bouge : rien à refaire", f == [], f)
f = refaits(lambda: fx.rename(n, 1, "Force")); ok("renommer un effet : ceux qui le lisent sont refaits", f == ["A", "B"], f)
f = refaits(); ok("puis plus rien", f == [], f)
e = expr_commandes.put(c, units.OPA, 'thisComp.layer("N").effect("Force")(1)'); ok("lu par son nom", e is None and lu(c) == 40, (e, lu(c)))
f = refaits(lambda: fx.rename(n, 1, "Autre")); ok("un nom disparu se dit", "C" in f and bool(exprs.rec(c, units.OPA).get("err")), (f, exprs.rec(c, units.OPA).get("err")))
exprs.bake = vrai
