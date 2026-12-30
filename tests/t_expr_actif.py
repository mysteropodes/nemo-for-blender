"""« active » et « enabled » d'un calque lus par une expression, et une compo qui n'existe pas. Une expression d'avant la 0.8.8 garde ses réponses."""
import sys, os; sys.path.insert(0, os.path.dirname(__file__))
from commun import *
from bl_ext.user_default.nemo_kit import expr_commandes, expr_notes, exprs, folders, tl_data
A = bpy.ops.nemo_kit; S = bpy.context.scene
compo(320, 180)


def calque(nom, a=None, b=None):
    A.add_layer(kind="RECT"); o = bpy.context.object; o.name = nom
    if a is not None: o.ak_duree = True; tl_data.set_span(o, a, b)
    return o


lu, x = calque("Lu", 5, 10), calque("X")
bouge = calque("Bouge"); P = "location"


def ecrit(t, comme=None): return expr_commandes.put(bouge, P, t, comme=comme)
def vaut(f): return round(exprs.out(bouge, P, exprs.post(bouge, P, f))[0])
def suite(): return [vaut(f) for f in (4, 5, 10, 11)]
def tete(f): S.frame_set(f); exprs._memo.clear(); exprs.ensure(bouge, P)


T_ = 'thisComp.layer("Lu").active ? [100, 0] : [0, 0]'
S.frame_set(20); e = ecrit(T_)
ok("active suit la durée du calque, tête de lecture ailleurs", not e and suite() == [0, 100, 100, 0], (e, suite()))
tete(7); ok("la même réponse, tête de lecture sur le calque", suite() == [0, 100, 100, 0], suite())
tl_data.set_span(lu, 8, 20); tete(1); ok("la durée change : recalculée", suite() == [0, 0, 100, 100], suite()); tl_data.set_span(lu, 5, 10)
lu.ak_visible = False; tete(1); ok("œil fermé : jamais actif", suite() == [0] * 4, suite())
ecrit('thisComp.layer("Lu").enabled ? [100, 0] : [0, 0]'); ok("enabled : œil fermé", suite() == [0] * 4, suite())
lu.ak_visible = True; tete(1); ok("enabled ne regarde que l'œil", suite() == [100] * 4, suite())
c = folders.new(bpy.context, [lu], "Boite"); c.ak_hide = True; tete(2); ok("enabled : dossier masqué", suite() == [0] * 4, suite()); c.ak_hide = False
r = dict(expr_notes.rec(bouge, P)); ok("marque des expressions d'aujourd'hui", r.get("v") == 3, r.get("v"))

S.frame_set(20); e = ecrit(T_, comme={"v": 1, "t": T_})
ok("une expression de la 0.8.7 garde sa réponse et sa marque", not e and suite() == [0] * 4 and expr_notes.rec(bouge, P)["v"] == 1, (e, suite()))
e = ecrit(T_, comme={"t": T_}); ok("une plus vieille aussi", not e and suite() == [0] * 4 and "v" not in expr_notes.rec(bouge, P), (e, suite()))

F = 'comp("Pas là").layer("X").transform.position'
e = ecrit(F); ok("compo inconnue : l'expression le dit", e and "Pas là" in e, e)
e = ecrit(F, comme={"v": 1, "t": F}); ok("compo inconnue, expression de la 0.8.7 : comme avant", not e, e)
e = ecrit(f'comp("{S.name}").layer("X").transform.position'); ok("une compo qui existe se lit", not e, e)
