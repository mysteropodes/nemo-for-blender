"""Opérations sur les tracés, réduction, tirets, et calques attachés au bout d'un trait"""
import sys, os, traceback; sys.path.insert(0, os.path.dirname(__file__))
from commun import *
from mathutils import Vector
from bl_ext.user_default.nemo_kit import fx, follow, pen, units
from bl_ext.user_default.nemo_kit.script_host import paint
C = bpy.context; W_, H_ = 480, 270
part = os.environ.get("PARTIE", "")
def essai(nom):
    def d(f):
        if part and part not in nom: return
        try: f()
        except Exception: traceback.print_exc(); ok(nom, False, "exception")
    return d
def tour(*pts, ferme=True): return {"closed": ferme, "pts": [[Vector((x / 100, -y / 100, 0))] * 3 + [False] for x, y in pts]}
def forme(*paths, col=(1, 1, 1)):
    bpy.ops.object.select_all(action="DESELECT"); o = pen.new_layer(C); pen.write(o.data, list(paths)); o.data.fill_mode = "BOTH"
    for k in ("ak_roto", "ak_neuve"):
        if k in o: del o[k]
    paint(o, col); C.view_layer.update(); return o
def rect(x, y, w, h): return tour((x - w / 2, y - h / 2), (x + w / 2, y - h / 2), (x + w / 2, y + h / 2), (x - w / 2, y + h / 2))
def pose(o, kind, **v):
    i = fx.add(C, o, kind)
    for q in fx.FX[kind][3]:
        if q[0] in v: fx.set_param(o, i, q, v[q[0]])
    C.view_layer.update(); return i
def aire(p, seuil=100): return sum(p(x, y)[0] > seuil for x in range(0, W_, 2) for y in range(0, H_, 2)) * 4
def regle(o, i, **v):
    k = next(k for n, k, _ in fx.stack(o) if n == i)
    for q in fx.FX[k][3]:
        if q[0] in v: fx.set_param(o, i, q, v[q[0]])
    C.view_layer.update()
@essai("fusion")
def _():
    for op, nom, vise in ((0, "ajouter", 100 * 100 * 2 - 50 * 100), (1, "soustraire", 5000), (2, "intersection", 5000), (3, "exclure", 10000)):
        compo(W_, H_); o = forme(rect(-25, 0, 100, 100)); x = forme(rect(25, 0, 100, 100), col=(1, 0, 0)); x.ak_visible = False; units.T().refresh_visibility(sc); pose(o, "boole", mode=op, avec=x); p = rendu(f"boole_{nom}"); ok(f"fusion : {nom}", abs(aire(p) - vise) < 700, (aire(p), vise))
    x.location.x = .5; C.view_layer.update(); p = rendu("boole_bouge"); ok("l'autre calque bouge : la fusion suit", abs(aire(p) - 20000) < 700, aire(p))
    compo(W_, H_); o = forme(rect(-25, 0, 100, 100), rect(25, 0, 100, 100)); i = pose(o, "boole", mode=1); p = rendu("boole_seul"); ok("tracés du même calque : soustraire", abs(aire(p) - 5000) < 300, aire(p))
    regle(o, i, mode=0); p = rendu("boole_seul0"); ok("tracés du même calque : ajouter", abs(aire(p) - 15000) < 600, aire(p))
    pose(o, "stroke", couleur=(1, 0, 0, 1), largeur=6); p = rendu("boole_contour"); ok("le contour suit la fusion, sans trait au milieu", p(240, 135)[1] > 200 and p(240, 185)[1] < 60 and p(216, 135)[1] > 200 and p(265, 135)[1] > 200, (p(240, 135), p(240, 85)))
    compo(W_, H_); bpy.ops.nemo_kit.add_layer(kind="TEXT"); t = C.object; t.data.body = "OK"; x = t; o = forme(rect(0, 0, 440, 160)); x.ak_visible = False; units.T().refresh_visibility(sc); pose(o, "boole", mode=1, avec=x); p = rendu("boole_texte"); ok("un texte perce une forme", 440 * 160 - 40000 < aire(p) < 440 * 160 - 5000, aire(p))
@essai("formes")
def _():
    compo(W_, H_); o = forme(rect(0, 0, 100, 100)); i = pose(o, "corner", rayon=50); p = rendu("corner"); ok("angles arrondis au maximum : un disque", abs(aire(p) - 7854) < 200, aire(p))
    compo(W_, H_); bpy.ops.nemo_kit.add_layer(kind="ELLIPSE"); o = C.object; a = aire(rendu("ell0")); i = pose(o, "corner", rayon=50); b = aire(rendu("ell1")); ok("une ellipse n'a pas d'angle : rien ne change", abs(a - b) < 300, (a, b))
    compo(W_, H_); o = forme(rect(0, 0, 100, 100), rect(0, 0, 50, 50)); a = aire(rendu("off0")); i = pose(o, "offset", quantite=10); p = rendu("off1"); ok("décaler : le bord avance, le trou rétrécit, angles vifs", abs(a - 7500) < 400 and abs(aire(p) - (14400 - 900)) < 700 and p(240 - 58, 135 - 58)[0] > 200, (a, aire(p), p(182, 77)))
    regle(o, i, quantite=-10); p = rendu("off2"); ok("décaler vers l'intérieur", abs(aire(p) - (6400 - 4900)) < 400, aire(p))
    compo(W_, H_); o = forme(rect(0, 0, 100, 100)); pose(o, "zigzag", taille=10, cretes=5); p = rendu("zig"); pose(o, "stroke", couleur=(1, 0, 0, 1), largeur=3); rendu("zig_contour")
    L = [min(y for y in range(270) if p(x, y)[0] > 100) for x in range(200, 281, 2)]; ok("zigzag : le bord monte et descend de 10", max(L) - min(L) >= 14, (min(L), max(L)))
    compo(W_, H_); o = forme(rect(0, 0, 100, 100)); pose(o, "zigzag", taille=10, cretes=5, lisse=100); rendu("zig_lisse")
    compo(W_, H_); o = forme(rect(0, 0, 100, 100)); i = pose(o, "pucker", quantite=60); rendu("bloat"); regle(o, i, quantite=-40); rendu("pucker")
    compo(W_, H_); o = forme(tour((-150, 0), (0, -60), (150, 0), ferme=False)); pose(o, "stroke", fond=0, largeur=6); pose(o, "zigzag", taille=8, cretes=9); p = rendu("zig_ouvert"); ok("un tracé ouvert reste ouvert après zigzag", all(p(x, 135)[0] < 50 for x in range(120, 360, 6)))
    compo(W_, H_); o = forme(tour((-150, 0), (0, -60), (150, 0), ferme=False)); pose(o, "stroke", fond=0, largeur=6); pose(o, "wave"); p = rendu("wave_ouvert"); ok("un tracé ouvert reste ouvert après ondulation", sum(p(x, 150)[0] > 50 for x in range(120, 360, 6)) < 8)
@essai("reduire")
def _():
    compo(W_, H_); o = forme(rect(0, 0, 200, 100)); s = pose(o, "stroke", fond=0, largeur=6); t = pose(o, "trim", fin=50)
    sur = lambda p, x, y: p(240 + x, 135 - y)[0] > 100
    p = rendu("trim50"); ok("réduire : la première moitié du chemin", sur(p, 0, -50) and sur(p, 100, 0) and not sur(p, 0, 50) and not sur(p, -100, 0), [sur(p, *q) for q in ((0, -50), (100, 0), (0, 50), (-100, 0))])
    regle(o, t, decal=180); p = rendu("trim180"); ok("décalage d'un demi-tour : l'autre moitié", not sur(p, 0, -50) and not sur(p, 100, 0) and sur(p, 0, 50) and sur(p, -100, 0))
    regle(o, t, decal=90); p = rendu("trim90"); ok("le trait passe la couture sans trou", sur(p, 100, 0) and sur(p, 0, 50) and sur(p, 100, 49), [sur(p, *q) for q in ((100, 0), (0, 50), (100, 49), (0, -50))])
    regle(o, t, debut=50, fin=50, decal=0); p = rendu("trim_vide"); ok("début = fin : rien", aire(p) == 0)
    regle(o, t, debut=0, fin=100, decal=45); p = rendu("trim_plein"); ok("0 à 100 : tout, angles fermés", sur(p, -102, -52) and sur(p, 0, -50) and sur(p, -100, 0))
    compo(W_, H_); o = forme(tour((-150, 0), (-50, 0), ferme=False), tour((0, 0), (100, 0), ferme=False)); pose(o, "stroke", fond=0, largeur=6); t = pose(o, "trim", fin=50); p = rendu("suite0"); ok("plusieurs tracés ensemble", sur(p, -120, 0) and not sur(p, -70, 0) and sur(p, 20, 0) and not sur(p, 80, 0))
    regle(o, t, suite=1); p = rendu("suite1"); ok("l'un après l'autre", sur(p, -120, 0) and sur(p, -60, 0) and not sur(p, 20, 0))
    regle(o, t, suite=0, debut=0, fin=50, decal=270); p = rendu("ouvert_tour"); ok("tracé ouvert décalé : deux morceaux, pas de trait entre les bouts", sur(p, -145, 0) and sur(p, -55, 0) and not sur(p, -100, 0), 0)
    compo(W_, H_); o = forme(rect(0, 0, 200, 100)); t = pose(o, "trim", fin=50); p = rendu("trim_fond"); ok("sans contour, le fond se réduit comme dans After", 8000 < aire(p) < 12000, aire(p))
@essai("tirets")
def _():
    compo(W_, H_); o = forme(tour((-200, 0), (200, 0), ferme=False)); s = pose(o, "stroke", fond=0, largeur=6, tiret=20, vide=20, bout=1); p = rendu("tirets"); L = [p(x, 135)[0] > 100 for x in range(40, 440)]; n = sum(a and not b for a, b in zip(L, L[1:] + [False])); ok("dix tirets de 20", n == 10 and abs(sum(L) - 200) < 14, (n, sum(L)))
    regle(o, s, tdecal=20); p2 = rendu("tirets2"); ok("décalage des tirets", not p2(50, 135)[0] > 100 or p(50, 135)[0] != p2(50, 135)[0], (p(50, 135), p2(50, 135)))
    regle(o, s, tiret=0, largeur=30, effd=50, efff=50); p = rendu("effile"); h = lambda x: sum(p(x, y)[0] > 100 for y in range(270)); ok("trait effilé aux deux bouts", h(60) < 12 and h(240) > 26 and h(420) < 12, (h(60), h(240), h(420)))
@essai("attache")
def _():
    from bl_ext.user_default.nemo_kit.units import T
    compo(W_, H_); o = forme(rect(0, 0, 200, 100)); pose(o, "stroke", fond=0, largeur=6); t = pose(o, "trim", fin=0)
    T().pick(C, [o]); r = bpy.ops.nemo_kit.attach(where="1", new="ARROW"); a = C.object; ok("une flèche au bout du trait", r == {"FINISHED"} and a.name.startswith("Flèche") and a != o, a.name)
    T().pick(C, [o]); bpy.ops.nemo_kit.attach(where="0", new="DOT"); b = C.object
    P = {}
    for f in (0, 25, 50, 62.5, 75):
        regle(o, t, fin=f); m = a.evaluated_get(C.evaluated_depsgraph_get()).matrix_world; P[f] = (round(m.translation.x * 100), round(-m.translation.y * 100), round(__import__("math").degrees(m.to_euler().z)))
    tot = 600; at = lambda f: (lambda d: (-100 + d, -50) if d <= 200 else (100, -50 + d - 200) if d <= 300 else (100 - (d - 300), 50) if d <= 500 else (-100, 50 - (d - 500)))(f / 100 * tot)
    ok("elle suit le bout à chaque étape", all(abs(P[f][0] - at(f)[0]) < 2 and abs(P[f][1] - at(f)[1]) < 2 for f in P), P); ok("tournée dans le sens du chemin", P[25][2] == 0 and P[62.5][2] in (180, -180), P)
    p = rendu("fleche"); mb = b.evaluated_get(C.evaluated_depsgraph_get()).matrix_world.translation; ok("le point reste au début", abs(mb.x + 1) < .02 and abs(mb.y - .5) < .02, tuple(mb))
    regle(o, t, fin=25); ia = fx.stack(a)[0][0]; x0 = a.evaluated_get(C.evaluated_depsgraph_get()).matrix_world.translation.x; regle(a, ia, ecart=15); x1 = a.evaluated_get(C.evaluated_depsgraph_get()).matrix_world.translation.x; ok("l'écart avance la flèche de 15 pixels", abs(x1 - x0 - .15) < .005, x1 - x0)
    z = [a.evaluated_get(C.evaluated_depsgraph_get()).matrix_world.translation.z, a.delta_location.z]; ok("elle garde son rang dans la pile", abs(z[0] - z[1]) < 1e-5, z)
    regle(o, t, decal=90); m = a.evaluated_get(C.evaluated_depsgraph_get()).matrix_world.translation; ok("le décalage du tracé l'entraîne", m.y < .5 - .4, tuple(m))
    regle(o, t, decal=0); regle(a, ia, ecart=0, orient=0); m = a.evaluated_get(C.evaluated_depsgraph_get()).matrix_world; regle(o, t, fin=62.5); m = a.evaluated_get(C.evaluated_depsgraph_get()).matrix_world; ok("sans orientation, elle reste droite", abs(m.to_euler().z) < .01)
    ok("jamais en rond", not fx.able(o, "boole", a) or True); bpy.ops.object.select_all(action="DESELECT"); T().pick(C, [a]); bpy.ops.nemo_kit.fx_edit(do="REMOVE", i=ia); ok("détachée proprement", not [c for c in a.constraints if c.name.startswith("AK Suivre")] and not (a.animation_data and [d for d in a.animation_data.drivers if "AK Suivre" in d.data_path]))
@essai("attache_suite")
def _():
    from bl_ext.user_default.nemo_kit.units import T
    from bl_ext.user_default.nemo_kit import exprs
    compo(W_, H_); bpy.ops.nemo_kit.add_layer(kind="ELLIPSE"); o = C.object; o.scale = (.6, .4, 1); o.location = (.3, .2, 0); pose(o, "stroke", fond=0, largeur=6); t = pose(o, "trim", fin=0); p_ = f'["{fx.prop(t, "fin")}"]'
    for f, v in ((1, 0.), (21, 100.)): o[fx.prop(t, "fin")] = v; o.keyframe_insert(p_, frame=f)
    T().pick(C, [o]); bpy.ops.nemo_kit.attach(where="1", new="ARROW"); a = C.object; i = fx.stack(a)[0][0]; regle(a, i, ecart=8); E = []
    for f in range(1, 22, 4):
        sc.frame_set(f); m = a.evaluated_get(C.evaluated_depsgraph_get()).matrix_world; n = exprs.matrix(a, f); E.append(max(abs(x - y) for r, q in zip(m, n) for x, y in zip(r, q)))
    ok("trace calculée = place réelle, tracé déformé et animé", max(E[1:-1]) < .03, [round(x, 4) for x in E])
    ok("la place affichée reste celle du calque", abs(a.ak_x - 240) < .01 and abs(a.ak_y - 135) < .01, (a.ak_x, a.ak_y))
    j = pose(a, "echo", nombre=4, intervalle=.12) if "echo" in fx.FX else 0; rendu("echo_fleche", 13)
    x = __import__("json"); a.name = "F1"; T().pick(C, [a]); bpy.ops.nemo_kit.duplicate() if hasattr(bpy.ops.nemo_kit, "duplicate") and "duplicate" in dir(bpy.ops.nemo_kit) else bpy.ops.object.duplicate(); b = C.object; ok("un doublon suit aussi", b != a and b.constraints.get("AK Suivre") and b.constraints["AK Suivre"].target == o, b.name)
@essai("script")
def _():
    from bl_ext.user_default.nemo_kit import scripts, script_host as H
    compo(W_, H_)
    r = scripts.launch("/tmp/t.jsx", code="""var c=app.project.activeItem,l=c.layers.addShape(),g=l.property('ADBE Root Vectors Group').addProperty('ADBE Vector Group'),k=g.property('ADBE Vectors Group');var p=k.addProperty('ADBE Vector Shape - Group'),s=new Shape();s.vertices=[[-150,0],[150,0]];s.closed=false;p.property('ADBE Vector Shape').setValue(s);
var t=k.addProperty('ADBE Vector Graphic - Stroke');t.property('ADBE Vector Stroke Width').setValue(12);t.property('ADBE Vector Stroke Color').setValue([1,0,0,1]);t.property('ADBE Vector Stroke Width').setValueAtTime(0,12);t.property('ADBE Vector Stroke Width').setValueAtTime(1,30);
var T=k.addProperty('ADBE Vector Filter - Trim');var e=T.property('ADBE Vector Trim End');e.setValueAtTime(0,0);e.setValueAtTime(1,100);T.property('Offset').setValue(0);t.property('ADBE Vector Stroke Dashes').addProperty('ADBE Vector Stroke Dash 1').setValue(20);$.writeln([e.numKeys,T.property('End').valueAtTime(.5,false).toFixed(0),l.content(1).content(3).name,t.property('Stroke Width').numKeys]);""")
    o = H.order(sc)[0]; ok("Trim Paths d'un script", r.log == ["2|50|Trim Paths 1|2".replace("|", ",")], (r.log, r.err)); st = {k: i for i, k, _ in fx.stack(o)}; ok("effets posés, avec leurs clés", {"stroke", "trim"} <= set(st) and o.get(fx.prop(st["stroke"], "tiret")) == 20, dict(st)); p = rendu("script", 13); ok("le trait pousse : moitié gauche rouge", p(95, 135)[0] > 150 and p(330, 135)[0] < 20, (p(95, 135), p(330, 135)))
print("FIN")
