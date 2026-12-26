"""Expressions d'After : calcul, dépendances, erreurs, conversion en clés, rendu."""
DIT = {"« wigle » n'existe pas": ("“wigle” does not exist", "“wigle”不存在"), "inattendue": ("unexpected", "意外"), "trop long": ("too long", "过长"), "calque introuvable : Zz": ("layer not found: Zz", "找不到图层：Zz"), "effet introuvable": ("effect not found", "找不到效果")}
GARDE = "Force"
import os, sys, time, math; sys.path.insert(0, os.environ["AK_TESTS"])
from commun import *
from bl_ext.user_default.nemo_kit import exprs, expr_commandes, units, fx, traj, links, source_text, js
T = units.T(); compo(1920, 1080); ops = bpy.ops.nemo_kit
sc.frame_start, sc.frame_end = 1, 50
def neuf(kind="RECT", nom=None):
    ops.add_layer(kind=kind); o = bpy.context.object
    if nom: o.name = nom
    bpy.context.view_layer.update(); return o
def cles(o, p, *K, interp="LINEAR"):
    for f, v in K:
        sc.frame_set(f)
        if p == "location": o.ak_x, o.ak_y = v
        elif p == "scale": o.scale = (v / 100,) * 3
        elif p == units.ROT: o.rotation_euler[2] = -math.radians(v)
        o.keyframe_insert(p, frame=f)
    for c in T.curves_for(o, p):
        for k in c.keyframe_points: k.interpolation = interp
def lu(o, champ, f): sc.frame_set(f); return round(getattr(o, champ), 2)
def E(o, p, t): e = expr_commandes.put(o, p, t); bpy.context.view_layer.update(); return e
P, S_, R_, A_ = "location", "scale", units.ROT, units.OPA
ok("moteur", js.available())
a = neuf(nom="A"); b = neuf("ELLIPSE", "B"); cles(a, P, (1, (100, 200)), (26, (600, 200)))
e = E(b, P, 'thisComp.layer("A").transform.position + [0, 300]'); ok("suivre un calque", e is None and lu(b, "ak_x", 1) == 100 and lu(b, "ak_x", 26) == 600 and lu(b, "ak_y", 13) == 500, (e, lu(b, "ak_x", 13), lu(b, "ak_y", 13)))
e = E(b, P, 'thisComp.layer("A").position.valueAtTime(time-5*thisComp.frameDuration)'); ok("retard", lu(b, "ak_x", 16) == lu(a, "ak_x", 11), (e, lu(b, "ak_x", 16)))
cles(a, P, (26, (1100, 200))); bpy.context.view_layer.update(); exprs.settle(); ok("la source change : ça suit", lu(b, "ak_x", 31) == 1100, lu(b, "ak_x", 31))
e = E(a, P, 'loopOut("cycle")'); ok("loopOut cycle", lu(a, "ak_x", 27) == lu(a, "ak_x", 2) and lu(a, "ak_x", 40) == lu(a, "ak_x", 15), (e, lu(a, "ak_x", 27), lu(a, "ak_x", 2)))
E(a, P, 'loopOut("pingpong")'); ok("loopOut pingpong", lu(a, "ak_x", 36) == lu(a, "ak_x", 16), (lu(a, "ak_x", 36), lu(a, "ak_x", 16)))
E(a, P, 'loopOut("offset")'); ok("loopOut offset", abs(lu(a, "ak_x", 36) - 1500) < 1, lu(a, "ak_x", 36))
E(a, P, 'loopOut("continue")'); ok("loopOut continue", abs(lu(a, "ak_x", 36) - 1500) < 2, lu(a, "ak_x", 36))
exprs.remove(a, P); ok("retirer rend les clés", lu(a, "ak_x", 36) == 1100 and len(T.curves_for(a, P)[0].keyframe_points) == 2, lu(a, "ak_x", 36))
c = neuf("TEXT", "C"); fx.add(bpy.context, c, "slider"); fx.set_param(c, 1, fx.FX["slider"][3][0], 40); c.keyframe_insert('["fx1_curseur"]', frame=1); fx.set_param(c, 1, fx.FX["slider"][3][0], 80); c.keyframe_insert('["fx1_curseur"]', frame=26)
for t in ('effect("Curseur")("Curseur")', 'effect("Slider Control")("Slider")', 'effect(1)(1)'):
    e = E(c, A_, t); ok("curseur : " + t, e is None and abs(lu(c, "ak_opacity", 26) - 80) < .1 and abs(lu(c, "ak_opacity", 1) - 40) < .1, (e, lu(c, "ak_opacity", 26)))
e = E(c, A_, 'thisComp.layer("C")("Effects")("Curseur")(1) + thisLayer("ADBE Transform Group")("Position").numKeys'); ok("calque appelé comme une fonction", e is None and abs(lu(c, "ak_opacity", 26) - 80) < .1, (e, lu(c, "ak_opacity", 26)))
fx.rename(c, 1, "Force"); e = E(c, R_, 'effect("Force")("Curseur") * 2 + time'); ok("effet renommé", e is None and abs(lu(c, "ak_r", 26) - 161) < .1, (e, lu(c, "ak_r", 26)))
E(c, S_, "s = 50; [s, s * 2]"); ok("variables sans var, vecteur", lu(c, "ak_sx", 5) == 50 and lu(c, "ak_sy", 5) == 100, (lu(c, "ak_sx", 5), lu(c, "ak_sy", 5)))
E(c, S_, "wiggle(3, 20)"); V = [lu(c, "ak_sx", f) for f in range(1, 50)]; ok("wiggle", max(V) - min(V) > 10 and max(abs(v - 100) for v in V) < 32, (min(V), max(V)))
W2 = [lu(c, "ak_sx", f) for f in range(1, 50)]; E(c, S_, "wiggle(3, 20)"); ok("wiggle stable", V == W2 == [lu(c, "ak_sx", f) for f in range(1, 50)])
for t, v in (("linear(time, 0, 1, 0, 100)", 50), ("ease(time, 0, 1, 0, 100)", 50), ("clamp(150, 0, 60)", 60), ("Math.round(thisComp.duration * 10)", 20), ("index", None), ("var x = 3; if (time > 0.2) { x * 10 } else { 0 }", 30), ("a = [1, 2] * 3 + [1, 1]; a[1] * 10 - -2", 72),
             ("posterizeTime(2); time * 100", 0), ("time > .4 ? 10 : 90", 10), ("function f(x) { return x * 2 }\nf(4) /* + rien */ + 1", 9), ("s = 0; for (i = 1; i <= 4; i++) s += i; s", 10), ("[3, 4].length + length([3, 4])", 7), ("thisComp.layer(1).index", 1), ("timeToFrames(time)", 12), ("parseInt('12px') + Number('3')", 15), ("degreesToRadians(180) / Math.PI * 7", 7), ("`${2 + 3}` * 4", 20), ("thisProperty.value * .5", 40)):
    e = E(c, A_, t) if t != "thisProperty.value * .5" else (exprs.remove(c, A_), setattr(c, "ak_opacity", 80), E(c, A_, t))[2]; x = lu(c, "ak_opacity", 13); sc.frame_set(13); ok("calcul : " + t.replace("\n", " ")[:46], e is None and (v is None or abs(x - v) < (4 if "linear" in t or "ease" in t else .6)), (e, x))
for t, m in (("wigle(2, 3)", "« wigle » n'existe pas"), ("[1, 2", "inattendue"), ('thisComp.layer("Zz").position', "calque introuvable : Zz"), ("while (true) {}", "trop long"), ('effect("Rien")(1)', "effet introuvable")):
    t0 = time.time(); e = E(c, A_, t) or ""; ok("erreur dite : " + t[:24], m in e and abs(lu(c, "ak_opacity", 13) - 80) < .1 and time.time() - t0 < 6, (e, lu(c, "ak_opacity", 13), round(time.time() - t0, 1)))
ok("affichée dans la timeline", links.shown(c, A_).startswith("⚠"), links.shown(c, A_)); exprs.remove(c, A_)
# texte source
e = E(c, exprs.TEXT, 'Math.round(effect("Force")("Curseur")) + " %"'); sc.frame_set(26); ok("compteur", c.data.body == "80 %", (e, c.data.body)); sc.frame_set(1); ok("compteur au début", c.data.body == "40 %", c.data.body); exprs.remove(c, exprs.TEXT); ok("texte rendu", c.data.body == "Texte", c.data.body)
sc.frame_set(1); source_text.key(c, 1, "un"); source_text.key(c, 20, "deux"); sc.frame_set(19); u = c.data.body; sc.frame_set(20); ok("clés de texte source", (u, c.data.body) == ("un", "deux"), (u, c.data.body))
c.data.body = "trois"; bpy.context.view_layer.update(); source_text.edited(c); sc.frame_set(1); sc.frame_set(25); ok("retoucher change la clé du moment", c.data.body == "trois" and [f for f, _t in source_text.keys(c)] == [1, 20, 21][:len(source_text.keys(c))], source_text.keys(c)); source_text.clear(c)
# trajectoire courbe + expression
d = neuf("ELLIPSE", "D"); cles(d, P, (1, (200, 200)), (26, (900, 200)), (50, (900, 900))); traj.adopt(d) if not traj.on(d) else None; traj.smooth(d); traj.settle(d, True); bpy.context.view_layer.update()
V = [(lu(d, "ak_x", f), lu(d, "ak_y", f)) for f in range(1, 51)]; E(d, P, "value + [0, 50]"); W = [(lu(d, "ak_x", f), lu(d, "ak_y", f)) for f in range(1, 51)]
ok("sur un chemin courbe", max(abs(x[0] - y[0]) + abs(x[1] + 50 - y[1]) for x, y in zip(V, W)) < .1 and max(abs(v[1] - 200) for v in V[:25]) > 5, max(abs(x[0] - y[0]) + abs(x[1] + 50 - y[1]) for x, y in zip(V, W)))
exprs.remove(d, P); ok("retirée : le chemin revient", max(abs(x[0] - lu(d, "ak_x", f + 1)) + abs(x[1] - lu(d, "ak_y", f + 1)) for f, x in enumerate(V)) < .1)
# chaîne, boucle, conversion
E(b, R_, "time * 90"); E(d, R_, 'thisComp.layer("B").rotation * 2'); ok("chaîne", abs(lu(d, "ak_r", 26) - 180) < .1, lu(d, "ak_r", 26)); E(b, R_, "time * 45"); exprs.settle(); ok("chaîne recalculée", abs(lu(d, "ak_r", 26) - 90) < .1, lu(d, "ak_r", 26))
e = E(b, R_, 'thisComp.layer("D").rotation'); ok("boucle sans plantage", True, (e, lu(b, "ak_r", 26))); E(b, R_, "time * 45"); exprs.settle()
n = expr_commandes.freeze(d, R_); ok("convertie en clés", n == 50 and not exprs.rec(d, R_) and abs(lu(d, "ak_r", 26) - 90) < .1 and len(T.curves_for(d, R_)[0].keyframe_points) == 50, (n, lu(d, "ak_r", 26)))
expr_commandes.switch(b, R_); ok("éteinte", lu(b, "ak_r", 26) == 0, lu(b, "ak_r", 26)); expr_commandes.switch(b, R_); ok("rallumée", abs(lu(b, "ak_r", 26) - 45) < .1, lu(b, "ak_r", 26))
b.ak_r = 10; bpy.context.view_layer.update(); E(b, R_, "value + time * 45"); sc.frame_set(1); b.ak_r = 30; bpy.context.view_layer.update(); exprs.settle(); ok("changer la valeur d'avant", abs(lu(b, "ak_r", 26) - 75) < .2, lu(b, "ak_r", 26))
# enregistrer, relire, dupliquer
p = OUT + "/expr.blend"; bpy.ops.wm.save_as_mainfile(filepath=p, check_existing=False); bpy.ops.wm.open_mainfile(filepath=p); sc = bpy.context.scene; b = bpy.data.objects["B"]; ok("relu", abs(lu(b, "ak_r", 26) - 75) < .2, lu(b, "ak_r", 26))
T = units.T(); T.pick(bpy.context, [b]); ops.duplicate(); x = bpy.context.object; bpy.context.view_layer.update(); exprs.settle(); ok("dupliqué", x != b and exprs.on(x, R_) and abs(lu(x, "ak_r", 26) - 75) < .2, (x.name, lu(x, "ak_r", 26)))
L_ = 4 if float(os.environ.get("LENT") or 1) > 1 else 1; 
calcul = getattr(time, "thread_time", time.process_time)          # le Python de Blender sur Mac n'a pas thread_time
t, c = time.perf_counter(), calcul(); [exprs.settle() for _ in range(80)]; t, c = (time.perf_counter() - t) / 80, (calcul() - c) / 80      # son temps de calcul : à la montre, un rendu voisin sur la même machine le triplait
print("DIAG coût sans changement :", round(t * 1000, 1), "ms à la montre,", round(c * 1000, 1), "ms de calcul", flush=True); ok("coût sans changement", c < .003 * L_, "%.2f ms" % (c * 1000)); t = time.time(); expr_commandes.put(x, P, 'wiggle(2,30) + thisComp.layer("A").position'); ok("coût d'un calcul", time.time() - t < .08 * L_, "%.1f ms" % ((time.time() - t) * 1000))
E(x, P, "[time * 480, 540]"); 
import commun; commun.sc = sc
for o in list(sc.objects):
    if o not in (x,) and o.type != "CAMERA": bpy.data.objects.remove(o)
x.scale = (.3, .3, 1); bpy.context.view_layer.update(); L = rendu("expr", 26); ok("au rendu, le calque est là où l'expression le dit", max(L(480, 540)[:3]) > 60 and max(L(1500, 540)[:3]) < 20, (L(480, 540), L(1500, 540))); print("FIN")
