"""Les objets d'une scène 3D dans la vraie fenêtre : leurs lignes au clic, et l'objet que l'on choisit et que l'on tire dans l'image"""
import os, sys; sys.path.insert(0, os.path.dirname(__file__))
from ecran import *
from mathutils import Vector
from bpy_extras.view3d_utils import location_3d_to_region_2d as ou
from bl_ext.user_default.nemo_kit import decor, decor_marques, decor_objets as Q, decor_vise, expr_saisie, tl_places
D, N, V = bpy.data, bpy.ops.nemo_kit, {}
def vue():
    a = A("VIEW_3D"); return bpy.context.temp_override(window=W(), area=a, region=next(r for r in a.regions if r.type == "WINDOW"))
def pas(n):
    with vue(): bpy.ops.ed.undo_push(message=n)
def boite(s, nom, lieu, taille, c, parent=None):
    import bmesh; me = D.meshes.new(nom); b = bmesh.new(); bmesh.ops.create_cube(b, size=1); bmesh.ops.scale(b, vec=taille, verts=b.verts); b.to_mesh(me); b.free(); m = D.materials.new(nom); next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED").inputs["Base Color"].default_value = (*c, 1); me.materials.append(m)
    o = D.objects.new(nom, me); o.location, o.parent = lieu, parent; s.collection.objects.link(o); return o
def monte():
    s = D.scenes.new("Plateau"); s.eevee.taa_render_samples = 4; s.view_settings.view_transform = "Standard"; s.render.resolution_x, s.render.resolution_y = 960, 540; s.world = D.worlds.new("Air")
    boite(s, "Sol", (0, 0, -.05), (30, 30, .1), (.4, .45, .5)); g = D.objects.new("Grue", None); s.collection.objects.link(g); boite(s, "Mat", (0, 0, 1), (.8, .8, 2), (.9, .03, .03), g); boite(s, "Bras", (0, 0, 2.3), (2, .5, .5), (.9, .8, .03), g); boite(s, "Caisse", (3, 0, .5), (1, 1, 1), (.1, .2, .9))
    l = D.lights.new("Cle", "SUN"); l.energy = 3; q = D.objects.new("Cle", l); q.rotation_euler = (.6, .3, 0); s.collection.objects.link(q); c = D.objects.new("Oeil", D.cameras.new("Oeil")); c.location, c.rotation_euler = (0, -9, 2), (1.5, 0, 0); s.collection.objects.link(c); s.camera = c
    V["s"], V["c"] = s, S(); S().eevee.taa_samples = 1; pas("scène")
def ajoute():
    with vue(): N.project_add(key="C:Plateau")
    pas("ajout")
def ligne3d(nom):
    a, r = A("DOPESHEET_EDITOR"), G("DOPESHEET_EDITOR", "CHANNELS")
    with bpy.context.temp_override(window=W(), area=a, region=r): _r, subs, *_ = T.rows(bpy.context, r)
    q = next((s for s in subs if s[0].name == nom and s[1].startswith(Q.LIGNE)), None); return (r.x, r.y + (q[2] + q[3]) / 2) if q else None
def clic3d(nom, x, **m): x0, y = ligne3d(nom); clic(x0 + T.px(x), y, **m)
def ouvre(): k = decor_marques.du(S()); ok("replié au départ", ligne3d("Grue") is None); col(k.name, tl_places.TWIRL)
def ouvert(): ok("le triangle du calque montre les objets", all(ligne3d(n) for n in ("Grue", "Sol", "Cle", "Oeil")) and ligne3d("Mat") is None); clic3d("Grue", tl_places.TWIRL)
def deplie(): g = O("Grue"); ok("le triangle d'un objet : ses propriétés et ses enfants", set(T.shown(g)) == {"location", "rotation_euler", "scale"} and ligne3d("Mat"), T.shown(g)); clic3d("Mat", tl_places.NAME + 30)
def nomme(): ok("un clic sur le nom choisit l'objet", Q.pris(S()) == [O("Mat")], Q.pris(S())); clic3d("Mat", tl_places.EYE)
def cache(): ok("l'œil le cache", O("Mat").hide_render); clic3d("Mat", tl_places.EYE)
def chrono(): ok("et le remontre", not O("Mat").hide_render); col("Grue", tl_places.WATCH, "location")
def ecran(p):
    k = decor_marques.du(S()); r = G("VIEW_3D", "WINDOW"); q = ou(r, A("VIEW_3D").spaces.active.region_3d, k.matrix_world @ Vector(p)); return r.x + q.x, r.y + q.y
def anime(): F = T.curves_for(O("Grue"), "location"); ok("le chronomètre pose une clé", len(F) == 3 and all(len(f.keyframe_points) == 1 for f in F), F); S().frame_set(S().frame_current + 12); clic(*ecran((0, -.4, 1)))
def image(): ok("un clic dans l'image prend le groupe entier", Q.pris(S()) == [O("Grue")], Q.pris(S())); V["p"] = O("Grue").location.copy(); V["d"] = ecran((0, -.4, 1))
def bouge(): p, q = V["p"], O("Grue").location; ok("le tirer le déplace, sans l'éloigner ni l'approcher", q.x - p.x > .3 and q.z - p.z > .05 and abs(q.y - p.y) < .1, (tuple(p), tuple(q))); ok("et pose une clé à cette image", len(T.curves_for(O("Grue"), "location")[0].keyframe_points) == 2)
def recule():
    with vue(): bpy.ops.ed.undo()
def annule(): ok("Annuler le remet, clé comprise", len(T.curves_for(O("Grue"), "location")[0].keyframe_points) == 1 and Q.pris(S()) == [O("Grue")], tuple(O("Grue").location)); V["q"] = O("Caisse").location.copy(); V["d"] = ecran((3, -.5, .5))
def intact(): ok("un objet qui n'est pas choisi ne se tire pas", (O("Caisse").location - V["q"]).length < 1e-6)
def choisit(): clic(*ecran((3, -.5, .5)))
def axe():
    ok("un clic le choisit", Q.pris(S()) == [O("Caisse")], Q.pris(S()))
    with vue(): L = decor_vise.fleches(bpy.context, O("Caisse"))
    r = G("VIEW_3D", "WINDOW"); _i, a, b = next(l for l in L if l[0] == 2); q = a.lerp(b, .8); V["d"] = r.x + q.x, r.y + q.y
def droit(): p, q = V["q"], O("Caisse").location; ok("la flèche bleue : seulement en hauteur", q.z - p.z > .1 and abs(q.x - p.x) < 1e-4 and abs(q.y - p.y) < 1e-4, (tuple(p), tuple(q))); ok("sans chronomètre, pas de clé", not O("Caisse").animation_data)
def descend(): ok("sa ligne arrive sous les yeux", ligne3d("Bras") is not None); ok("un double-clic descend dans le groupe", Q.pris(S()) == [O("Bras")], Q.pris(S())); clic(*ecran((0, -.25, 2.3)))
def fin(): ok("un clic de plus garde l'objet choisi", Q.pris(S()) == [O("Bras")], Q.pris(S())); shot("objets")()
a = [rien] * 5
prend = lambda dx, dy: geste(lambda: tire(*V["d"], dx, dy))
def plat(): V["q"] = O("Caisse").location.copy(); V["d"] = ecran((3, -.5, .5 + V["q"].z - .5)); return tire(*V["d"], -60, 30, shift=True)
def pose_plat():
    p, q = V["q"], O("Caisse").location; a = ecran(Vector((3, -.5, p.z)) + q - p); d = max(abs(a[0] - V["d"][0] + 60), abs(a[1] - V["d"][1] - 30))
    ok("Maj : à la même hauteur", q.y > p.y + .3 and abs(q.z - p.z) < 1e-4, (tuple(p), tuple(q))); ok("et le point pris reste sous la souris", d < 3, round(d, 2))
def pointe(): ev(*ecran((0, -.25, 2.3)))
def deux():
    """Blender ne fabrique pas de double-clic simulé : la touche est vérifiée, puis sa commande lancée"""
    ok("le double-clic est inscrit", [k.value for _m, k in decor_vise._touches if k.properties.cran] == ["DOUBLE_CLICK"] * 3)
    with vue(): N.decor_prise("INVOKE_DEFAULT", cran=True)
    ev(*ecran((0, -.25, 2.3)), "LEFTMOUSE", "RELEASE")
def fiche(): T.show(O("Caisse"), {"location"}); T.redraw()
def ecrit(): V["q"] = O("Caisse").location.copy(); L = expr_saisie.live; ok("Alt+clic sur le chronomètre d'un objet 3D ouvre le champ", L is not None and (L.name, L.path) == ("Caisse", "location"), L and L.path); L.f.set("[value[0] - 1, value[1], value[2] + 1]")
def commande(): x = O("Caisse").evaluated_get(bpy.context.evaluated_depsgraph_get()).location; ok("validée : elle commande l'objet", expr_saisie.live is None and abs(x.z - V["q"].z - 1) < 1e-3 and abs(x.x - V["q"].x + 1) < 1e-3, (tuple(x), tuple(V["q"]))); shot("expression")()
deroule([esc, monte, rien, ajoute, *a, *a, ouvre, *a, ouvert, *a, deplie, *a, nomme, *a, cache, *a, chrono, *a, anime, *a, image, *a, prend(80, 30), *a, bouge, recule, *a, annule, *a, prend(60, 40), *a, intact, esc, *a, choisit, *a, axe, *a, prend(0, 50), *a, droit, *a, geste(plat), *a, pose_plat, *a, lambda: clic(*ecran((0, -.25, 2.3))), *a, pointe, rien, deux, *a, descend, *a, fin, *a, fiche, *a, lambda: col("Caisse", tl_places.WATCH, "location", alt=True), *a, ecrit, *a, lambda: touche("NUMPAD_ENTER", "DOPESHEET_EDITOR"), *a, commande])
