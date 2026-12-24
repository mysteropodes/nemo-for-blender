"""Plusieurs calques choisis : le volet Propriétés et le volet Texte les règlent tous. Tirée, chacun garde son écart ; tapée, tous prennent la même valeur"""
import os
import sys
import bpy
sys.path.insert(0, os.environ["R"] + "/tests")
from commun import compo, ok
from bl_ext.user_default.nemo_kit import expr_commandes, exprs, geste_champ, tous_ensemble as E, units

C, NK, T = bpy.context, bpy.ops.nemo_kit, units.T()
SOURIS, CLAVIER = (lambda: True), (lambda: False)


def forme(nom, x, kind="RECT"):
    NK.add_layer(kind=kind)
    o = C.object
    o.name, o.ak_x, o.ak_y = nom, x, 400
    return o


def choisir(*Q):
    for o in C.scene.objects:
        o.select_set(False)
    for o in Q:
        o.select_set(True)
    C.view_layer.objects.active = Q[0]


def champ(o, nom, *V, par=SOURIS):
    """Ce que fait Blender quand on règle un champ : il écrit la valeur, une fois ou plusieurs"""
    geste_champ.tire = par
    for v in V:
        setattr(o, E.twin(o, nom), v)
    E._geste.clear()
    C.view_layer.update()


def vals(nom, *Q):
    return [round(getattr(o, nom), 1) for o in Q]


compo()
C.scene.tool_settings.use_keyframe_insert_auto = False
a, b, c, d = (forme(n, x) for n, x in (("A", 300), ("B", 800), ("C", 1300), ("D", 1600)))
choisir(a)
ok("un seul calque : son champ à lui", E.twin(a, "ak_x") == "ak_x" and not E.several(C))
choisir(a, b, c)
ok("trois calques : le champ commun montre le calque actif", E.twin(a, "ak_x") == "ak_ens_ak_x" and round(a.ak_ens_ak_x) == 300, a.ak_ens_ak_x)
champ(a, "ak_x", 310, 325, 340)
ok("tirer : chacun garde son écart", vals("ak_x", a, b, c, d) == [340, 840, 1340, 1600], vals("ak_x", a, b, c, d))
champ(a, "ak_x", 360, 340)
ok("revenir au départ pendant le geste : rien n'a bougé", vals("ak_x", a, b, c) == [340, 840, 1340], vals("ak_x", a, b, c))
champ(a, "ak_x", 500, par=CLAVIER)
ok("taper : tous au même endroit, Y intact", vals("ak_x", a, b, c, d) == [500, 500, 500, 1600] and vals("ak_y", a, b, c) == [400] * 3, vals("ak_x", a, b, c, d))
c.hide_select = True
champ(a, "ak_x", 510)
ok("un calque verrouillé ne bouge pas", vals("ak_x", a, b, c) == [510, 510, 500], vals("ak_x", a, b, c))
c.hide_select = False
b.ak_opacity = 20
choisir(a, b)
champ(a, "ak_opacity", 50, 70, 90)
ok("opacité tirée trop bas puis remontée : l'écart n'est pas perdu", vals("ak_opacity", a, b) == [90, 10], vals("ak_opacity", a, b))
champ(a, "ak_opacity", 60, par=CLAVIER)
ok("opacité tapée", vals("ak_opacity", a, b) == [60, 60], vals("ak_opacity", a, b))
b.scale = (.5, .25, 1)
champ(a, "ak_sx", 110)
ok("échelle liée : chacun garde ses proportions", vals("ak_sx", a, b) == [110, 60] and vals("ak_sy", a, b) == [110, 30], (vals("ak_sx", a, b), vals("ak_sy", a, b)))
champ(a, "ak_r", 45, par=CLAVIER)
ok("rotation", vals("ak_r", a, b, c) == [45, 45, 0], vals("ak_r", a, b, c))
champ(a, "ak_r", 0, par=CLAVIER)
champ(a, "ak_round", 30, par=CLAVIER)
ok("coins arrondis", vals("ak_round", a, b, c) == [30, 30, 0], vals("ak_round", a, b, c))
x = [o.ak_ax for o in (a, b)]
champ(a, "ak_ax", x[0] + 10)
ok("point d'ancrage", [round(o.ak_ax - q) for o, q in zip((a, b), x)] == [10, 10], [o.ak_ax for o in (a, b)])
# animer
choisir(a, b, c)
NK.stopwatch(path="location")
ok("le chronomètre anime les trois", all(T.curves_for(o, "location") for o in (a, b, c)) and not T.curves_for(d, "location"))
C.scene.frame_set(20)
champ(a, "ak_x", 600)
cles = [sorted({round(k.co.x) for fc in T.curves_for(o, "location") for k in fc.keyframe_points}) for o in (a, b, c)]
ok("chacun reçoit sa clé", all(20 in q and len(q) == 2 for q in cles), cles)
NK.stopwatch(path="location")
ok("et le chronomètre les retire aux trois", not any(T.curves_for(o, "location") for o in (a, b, c)))
expr_commandes.put(b, "location", "value")
avant = b.ak_x
champ(a, "ak_x", 700)
ok("un calque tenu par une expression reste à elle", round(b.ak_x) == round(avant), (avant, b.ak_x))
# textes
t, u = forme("Un", 300, "TEXT"), forme("Deux", 900, "TEXT")
u.data.size = t.data.size + 1
choisir(t, u, a)
s = t.data.size
champ(t, "ak_x", 310)
ok("textes et formes mêlés", vals("ak_x", t, u) == [310, 910] and round(a.ak_x) == 710, vals("ak_x", t, u, a))
geste_champ.tire = SOURIS
t.ak_ens_size = s + .5
ok("taille tirée", abs(u.data.size - s - 1.5) < 1e-4, u.data.size)
E._geste.clear()
geste_champ.tire = CLAVIER
t.ak_ens_size, t.ak_ens_space_line, t.ak_ens_space_character, t.ak_ens_align = 3, 1.2, 1.1, "RIGHT"
ok("taille, interligne, approche, alignement", all((round(q.size, 2), round(q.space_line, 2), round(q.space_character, 2), q.align_x) == (3, 1.2, 1.1, "RIGHT") for q in (t.data, u.data)),
   [(q.size, q.space_line, q.space_character, q.align_x) for q in (t.data, u.data)])
f = bpy.data.fonts.load(os.path.join(os.path.dirname(E.__file__), "fonts", "Manrope-Regular.ttf"), check_existing=True)
NK.text_font(name=f.name)
ok("la police va à tous", t.data.font == f and u.data.font == f)
# tiré ou tapé, d'après l'âge des derniers évènements : enfoncé, relâché, tirée, touche
for nom, ages, tire in (("on tire", (.5, 9, .01, 30), True), ("Entrée", (4, 3.9, 60, .01), False), ("cliquer ailleurs pour valider", (.01, 3.9, 60, .4), False), ("petite flèche du champ", (.1, .01, 60, 8), True), ("on relâche", (.6, .01, .05, 30), True)):
    ok(nom, geste_champ.lit(*ages) == tire)
