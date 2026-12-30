"""Les expressions des objets d'une scène 3D : écrites depuis la compo, dans les mesures de la scène, posées en pilotes natifs. Un calque lit aussi un objet 3D et le suit à l'écran"""
import math, os, sys; sys.path.insert(0, os.path.dirname(__file__))
from commun import *
from mathutils import Vector
from bpy_extras.object_utils import world_to_camera_view
from bl_ext.user_default.nemo_kit import comp, decor, decor_marques, decor_objets as R, expr_commandes, expr_notes, expr_valeurs, exprs, liens_lus, reperes, tl_valeurs
C, D, O, A = bpy.context, bpy.data, bpy.data.objects, bpy.ops.nemo_kit; T = reperes.T
s = D.scenes[0]; s.name = "Route"
for o in list(s.objects): D.objects.remove(o)
def pose(nom, donnee=None, lieu=(0, 0, 0), parent=None): o = O.new(nom, donnee); o.location, o.parent = lieu, parent; s.collection.objects.link(o); return o
cube = D.meshes.new("Cube"); cube.from_pydata([(x, y, z) for x in (-1, 1) for y in (-1, 1) for z in (-1, 1)], [], [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)])
v = pose("Voiture"); k3 = pose("Caisse", cube, (0, 0, 1), v); l = D.lights.new("Lampe", "POINT"); l.energy = 500; lampe = pose("Lampe", l, (3, -3, 6)); cam = pose("Oeil", D.cameras.new("Oeil"), (1, -12, 2)); cam.rotation_euler = (1.5, 0, .1); s.camera = cam
for f, x in ((0, -2), (40, 2)): v.location = (x, 0, 0); v.keyframe_insert("location", frame=f)
s.frame_start, s.frame_end = 0, 49; s.render.fps = 25
c = D.scenes.new("Compo"); comp.setup(c, 240, 136, 25, 2, (.02, .02, .02), "2D"); C.window.scene = c; k = decor.poser(c, s); R.lignes(c); R.ouvre(k, True)
A.add_layer(kind="RECT"); q = C.object; q.name = "Étiquette"; C.view_layer.update()
def vu(o, sc=c): return o.evaluated_get(sc.view_layers[0].depsgraph if sc != C.scene else C.evaluated_depsgraph_get())
def a(f): C.scene.frame_set(f); C.view_layer.update()
put = expr_commandes.put; pres = lambda x, y, e=1e-3: abs(x - y) <= e

e = put(k3, "location", "[time, value[1], value[2] + 2]"); a(25); w = vu(k3).location; ok("position : en mètres, « value » est celle de l'objet", not e and pres(w.x, 1) and pres(w.z, 3), (e, tuple(w)))
ok("l'objet garde sa place à lui dans la fiche", expr_notes.rec(k3, "location")["base"] == [0, 0, 1] and expr_notes.rec(k3, "location")["c"] == "Compo", expr_notes.rec(k3, "location")); ok("rien n'est écrit dans son décalage", tuple(k3.delta_location) == (0, 0, 0))
e = put(k3, "rotation_euler", "[0, 0, time * 90]"); a(25); ok("rotation : trois angles, en degrés, dans le sens de la scène", not e and pres(vu(k3).rotation_euler.z, math.pi / 2), (e, tuple(vu(k3).rotation_euler)))
e = put(k3, "scale", "value * 2"); a(26); ok("échelle : en %", not e and pres(vu(k3).scale.x, 2), (e, tuple(vu(k3).scale)))
e = put(lampe, "data.energy", "value + time * 100"); a(25); ok("l'intensité d'une lampe, dans sa donnée", not e and pres(vu(lampe).data.energy, 600, .1) and l.animation_data and l.animation_data.drivers, (e, vu(lampe).data.energy))
e = put(cam, "data.lens", "50 + 10 * time"); a(25); ok("la focale de la caméra", not e and pres(vu(cam).data.lens, 60, .01), (e, vu(cam).data.lens)); ok("et la compo la suit", pres(c.camera.evaluated_get(C.evaluated_depsgraph_get()).data.lens, 60, .01), c.camera.evaluated_get(C.evaluated_depsgraph_get()).data.lens)
T().prepare_opacity(k3); e = put(k3, reperes.OPA, "100 - time * 50"); a(25); ok("l'opacité", not e and pres(vu(k3)["ak_opacite"], 50, .1), (e, vu(k3)["ak_opacite"]))

q.location = (.5, 0, 0); e = put(lampe, "location", 'thisComp.layer("Étiquette").transform.opacity / 100 * [1, 2, 3]'); a(10); ok("un objet 3D lit un calque de la compo", not e and pres(vu(lampe).location.y, 2), (e, tuple(vu(lampe).location)))
q["ak_opacite"] = 50.0; q.update_tag(); C.view_layer.update(); exprs.settle(c); a(11); ok("il change : l'objet suit", pres(vu(lampe).location.y, 1), tuple(vu(lampe).location))
e = put(q, reperes.OPA, 'thisComp.layer("Voiture").transform.position[0] * 10 + 50'); a(20); ok("un calque lit un objet 3D", not e and pres(vu(q)["ak_opacite"], 50, 2), (e, vu(q)["ak_opacite"]))

def ecran(o, f):
    """Où la caméra de la scène montre le centre de l'objet, d'après Blender"""
    a(f); g = C.evaluated_depsgraph_get(); x = o.evaluated_get(g).matrix_world.translation; m = vu(cam); u = world_to_camera_view(c, m, x); return u.x * 240, (1 - u.y) * 136
def suit(titre, o=k3):
    e = put(q, "location", f'thisComp.layer("{o.name}").toComp([0, 0, 0])'); L = []
    for f in (1, 17, 40): x, y = ecran(o, f); g = vu(q); p = g.matrix_world.translation; L.append((round(p.x * comp.PX + 120 - x, 2), round(68 - p.y * comp.PX - y, 2)))
    ok(titre, not e and all(abs(d) < .3 for p in L for d in p), (e, L))
suit("toComp : le calque se pose sur l'objet, dans l'image de la caméra"); cam.data.shift_x, cam.data.sensor_fit = .1, "VERTICAL"; exprs._sig.clear(); suit("objectif décentré, capteur vertical")
x = cam.constraints.new("TRACK_TO"); x.target, x.track_axis, x.up_axis = k3, "TRACK_NEGATIVE_Z", "UP_Y"; exprs._sig.clear(); suit("une caméra qui vise un objet : on suit celui qu'elle ne vise pas", lampe); x.type; x.mute = True
y = k3.constraints.new("COPY_LOCATION"); y.target = lampe; exprs._sig.clear(); e = put(q, "location", 'thisComp.layer("Caisse").toComp([0, 0, 0])'); ok("une contrainte qu'on ne sait pas suivre se dit", e and "contrainte" in e, e); k3.constraints.remove(y)
e = put(q, "location", 'thisComp.layer("Caisse").fromComp([0, 0, 0])'); ok("fromComp aussi", e and "objet 3D" in e, e); e = put(q, "location", 'thisComp.layer("Caisse").toWorld([0, 0, 0]) * 10'); a(25); p = vu(k3).matrix_world.translation; ok("toWorld : en mètres dans la scène", not e and pres(vu(q).matrix_world.translation.x * comp.PX + 120, p.x * 10, .05), (e, tuple(p), tuple(vu(q).matrix_world.translation)))
put(q, "location", "value")

b = cube.copy(); r = pose("Piloté", b, (5, 5, 5)); d = r.driver_add("location", 0).driver; d.expression = "frame * 2"; R.lignes(c); e = put(r, "location", "[0, 0, 0]"); ok("un pilote posé par l'utilisateur n'est jamais remplacé", e and "pilote" in e and r.animation_data.drivers[0].driver.expression == "frame * 2" and "ak_exprs" not in r, e)
tl_valeurs.pick(C, [k3]); ok("la commande vise l'objet choisi, pas le calque de la scène", R.vise(C) == k3)

C.window.scene = s; s.frame_set(25); g = C.evaluated_depsgraph_get(); ok("dans sa scène, l'objet bouge pareil", pres(k3.evaluated_get(g).location.x, 1) and pres(k3.evaluated_get(g).rotation_euler.z, math.pi / 2), tuple(k3.evaluated_get(g).location))
v2 = v.animation_data; put_t = 'thisComp.layer("Voiture").transform.position + [0, 0, 5]'; C.window.scene = c; R.lignes(c); e = put(lampe, "location", put_t); a(0); x0 = vu(lampe).location.x; C.window.scene = s
for fc in T().curves_of(v): [setattr(p.co, "y", p.co.y + 3) for p in fc.keyframe_points if fc.array_index == 0]; fc.update()
v.update_tag(); C.view_layer.update(); exprs._watch(s); s.frame_set(0); g = C.evaluated_depsgraph_get(); ok("un changement fait dans la scène 3D recalcule l'expression", pres(lampe.evaluated_get(g).location.x, x0 + 3), (e, x0, lampe.evaluated_get(g).location.x)); C.window.scene = c; R.lignes(c)

c2 = D.scenes.new("Autre"); comp.setup(c2, 100, 100, 25, 1, (0, 0, 0), "2D"); C.window.scene = c2; decor.poser(c2, s); R.lignes(c2); e = put(lampe, "scale", "[thisComp.width, 100, 100]"); C.window.scene = c; R.lignes(c); exprs._sig.clear(); exprs.settle(c); exprs.post(lampe, "scale", 3); ok("deux compos montrent la scène : l'expression reste chez la sienne", pres(exprs.post(lampe, "scale", 3)[0], 1) and expr_notes.rec(lampe, "scale")["c"] == "Autre", exprs.post(lampe, "scale", 3)); ok("et la liste des objets 3D reste celle de la compo ouverte", decor_marques.ailleurs(k3))
C.window.scene = c; comp.drop_scene(c2); R.lignes(c); exprs.settle(c); ok("sa compo effacée : une autre la reprend", pres(exprs.post(lampe, "scale", 3)[0], 2.4) and expr_notes.rec(lampe, "scale")["c"] == "Compo", (exprs.post(lampe, "scale", 3), expr_notes.rec(lampe, "scale")))

n = expr_commandes.freeze(lampe, "data.energy"); F = T().curves_for(lampe, "data.energy"); ok("convertie en clés, dans la lampe", n >= 50 and len(F) == 1 and pres(F[0].evaluate(25), 600, .1) and not l.animation_data.drivers, (n, F and F[0].evaluate(25)))
expr_commandes.switch(k3, "location", False); a(25); ok("éteinte : la place d'avant revient", pres(vu(k3).location.z, 1), tuple(vu(k3).location)); expr_commandes.switch(k3, "location", True); a(25); ok("rallumée", pres(vu(k3).location.z, 3))
liens_lus.remove(k3, "location"); a(25); ok("supprimée : rien ne reste", tuple(round(x, 4) for x in k3.location) == (0, 0, 1) and "location" not in expr_notes.recs(k3) and not any(d.data_path == "location" for d in k3.animation_data.drivers), tuple(k3.location))
z = os.path.join(OUT, "expr3d.blend"); bpy.ops.wm.save_as_mainfile(filepath=z); bpy.ops.wm.open_mainfile(filepath=z); k3, c = bpy.data.objects["Caisse"], bpy.data.scenes["Compo"]; k3.update_tag(); C.view_layer.update(); C.scene.frame_set(25); g = C.evaluated_depsgraph_get(); ok("fichier rouvert : même résultat", pres(k3.evaluated_get(g).rotation_euler.z, math.pi / 2) and not expr_notes.rec(k3, "rotation_euler").get("err"), (tuple(k3.evaluated_get(g).rotation_euler), expr_notes.recs(k3)))
