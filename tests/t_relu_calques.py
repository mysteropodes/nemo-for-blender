"""Défauts trouvés en relisant la 0.8.5, partie 6 : les calques, les dossiers et les compos"""
import os, sys, time, types; sys.path.insert(0, os.path.dirname(__file__))
from commun import *
from mathutils import Matrix, Vector
from bl_ext.user_default.nemo_kit import cadres, camera_monde, comp, dossier, dossiers_lus, footage, fx, fx_pile, modeles, nul_suit, nuls_points as N, precomp, rig, rive_calque, tools, units
from bl_ext.user_default.nemo_kit.fx_noeuds import image_node
T = units.T(); A = bpy.ops.nemo_kit; D = bpy.data; C = bpy.context
def calque(kind, nom, **k): A.add_layer(kind=kind, **k); o = C.object; o.name = nom; C.view_layer.update(); return o
def seul(*L): T.pick(C, list(L)); C.view_layer.update()
def va(f): C.scene.frame_set(f); C.view_layer.update()
def lieu(o): return tuple(round(v, 3) for v in o.matrix_world.translation.xy)
def milieu(o): b = [o.matrix_world @ p for p in cadres.box(o)]; return tuple(round((min(p[k] for p in b) + max(p[k] for p in b)) / 2, 3) for k in (0, 1))
def ou(e): return e.evaluated_get(C.evaluated_depsgraph_get()).matrix_world.translation.xy.copy()
def dossier_de(*L): seul(*L); A.folder(do="NEW"); return next(o for o in C.scene.objects if dossier.is_ctl(o) and L[0].name in dossier.folder(o, C.scene).all_objects)

# ---- 1. les réglages de la compo ne touchent ni au moteur ni aux couleurs choisis
compo(); s = C.scene; s.render.engine, s.view_settings.view_transform = "BLENDER_WORKBENCH", "AgX"; comp.setup(s, 640, 360, 25, 2, (0, 0, 0), "2D")
ok("réglages de la compo : moteur et couleurs restent", (s.render.engine, s.view_settings.view_transform, s.render.resolution_x) == ("BLENDER_WORKBENCH", "AgX", 640), (s.render.engine, s.view_settings.view_transform))
n = D.scenes.new("Neuve"); comp.setup(n, 640, 360, 25, 2, (0, 0, 0), "2D"); ok("une compo neuve part sur les nôtres", (n.render.engine, n.view_settings.view_transform) == ("BLENDER_EEVEE", "Standard")); comp.drop_scene(n)
s.render.engine, s.view_settings.view_transform = "BLENDER_EEVEE", "Standard"

# ---- 2. supprimer un parent
def famille():
    compo(); p, o = calque("SOLID", "Parent"), calque("SOLID", "Enfant"); p.location.x, p.rotation_euler.z, p.scale = 1, .5, (2, 2, 1); C.view_layer.update()
    T.attach(o, p); C.view_layer.update(); p.location.y = .7; o.location.x = .4; C.view_layer.update(); return p, o
p, o = famille(); la = lieu(o); seul(p); A.erase(); C.view_layer.update(); ok("supprimer un parent laisse l'enfant en place", lieu(o) == la and o.parent is None and "Parent" not in D.objects, (la, lieu(o)))
p, o = famille(); autre = calque("SOLID", "Autre"); la = lieu(o); k = dossier_de(autre); seul(p, k); A.erase(); C.view_layer.update(); ok("avec un dossier aussi", lieu(o) == la and o.parent is None and "Autre" not in D.objects, (la, lieu(o)))
p, o = famille(); q = calque("SOLID", "Petit-fils"); T.attach(q, o); la = lieu(q); seul(p, o); A.erase(); C.view_layer.update(); ok("parent et enfant ensemble", lieu(q) == la and len([x for x in C.scene.objects if x.get("ak_calque")]) == 1, (la, lieu(q)))

# ---- 3. un dossier dupliqué : effets et nuls visent les copies
compo(); a, b = calque("SOLID", "A"), calque("RECT", "B"); i = fx.add(C, a, "layer"); a[fx_pile.prop(i, "calque")] = b; tire = N.drive(C, b, [2])[0]; suit = N.follow(C, b, [0])[0]; k = dossier_de(a, b, tire, suit); seul(k); avant = set(C.scene.objects)
from bl_ext.user_default.nemo_kit.commands import copy_whole
copy_whole(C); C.view_layer.update(); neufs = set(C.scene.objects) - avant; a2, b2 = (next(o for o in neufs if o.name.startswith(n + ".")) for n in "AB"); m = next(m for m in b2.modifiers if m.type == "HOOK"); s2 = next(o for o in neufs if nul_suit.WHICH in o)
ok("dossier dupliqué : l'effet vise le calque copié", a2[fx_pile.prop(i, "calque")] == b2, a2[fx_pile.prop(i, "calque")]); ok("le tracé copié est tiré par le nul copié", m.object in neufs and next(m for m in b.modifiers if m.type == "HOOK").object == tire, m.object)
la, ici = ou(suit), ou(s2); b2.location.x += 1; C.view_layer.update(); ok("et le nul suiveur copié suit la copie", (ou(suit) - la).length < 1e-5 and abs((ou(s2) - ici).x - 1) < 1e-4, (ou(s2), ici))

# ---- 4. ajuster et centrer
W, H = comp.size_units(C.scene)
for quoi in ("simple", "ancrage déplacé", "ancrage déplacé et tourné", "animé"):
    compo(); o = calque("SOLID", "S"); o.data.transform(Matrix.Scale(.25, 4)); o.data.update()
    if quoi != "simple" and quoi != "animé": o.data.transform(Matrix.Translation((.5, .3, 0))); o.data.update()
    if "tourné" in quoi: o.rotation_euler.z = 3.14159265 / 2
    if quoi == "animé":
        for f, v in ((1, 1), (20, 2)): o.location.x = v; o.scale = (v, v, 1); o.keyframe_insert("location", frame=f); o.keyframe_insert("scale", frame=f)
        va(10)
    seul(o); A.arrange(action="FIT"); va(C.scene.frame_current); ok(f"ajuster, calque {quoi} : au milieu, et il y reste", milieu(o) == (0, 0) and ("tourné" in quoi or max(abs((o.matrix_world @ p).x) for p in cadres.box(o)) >= comp.size_units(C.scene)[0] / 2 - .01), (milieu(o), tuple(o.scale)))
o.location.x = 3; seul(o); va(15); A.arrange(action="CENTER"); va(15); ok("centrer un calque animé tient", lieu(o) == (0, 0), lieu(o))

# ---- 5. un modèle remplacé par une autre compo
import tempfile; modeles.dossier = lambda d=tempfile.mkdtemp(): d
compo(); P = C.scene; P.name = "Première"; calque("SOLID", "Un"); i = modeles.garde(P, "Carton"); n = D.scenes.new("Seconde"); comp.setup(n, 640, 360, 25, 2, (0, 0, 0), "2D"); modeles.garde(n, "Carton"); ok("modèle remplacé : c'est la nouvelle compo qui se pose", modeles.ici(i) == n and modeles.ID not in P, modeles.ici(i)); comp.drop_scene(n)

# ---- 6. poser un calque animé dans le décor
compo(mode="3D"); o = calque("SOLID", "S"); m = D.objects.new("Monde", None); C.scene.collection.objects.link(m); m.location = (0, 0, 0); m.scale = (2, 2, 2); C.view_layer.update()
for f, v in ((1, 0), (20, 1)): o.location.x = v; o.keyframe_insert("location", frame=f)
va(1); M = Matrix.Translation((1, .5, -2)) @ Matrix.Rotation(.6, 4, "X"); camera_monde.accroche(C, o, m, M, .5); va(1); d = max(abs(x - y) for p, q in zip(o.matrix_world, M @ Matrix.Scale(.5, 4)) for x, y in zip(p, q)); un = o.matrix_world.translation.copy(); va(20)
ok("poser dans le décor un calque qui a des clés : il y est, et son mouvement va avec", d < 1e-4 and abs((o.matrix_world.translation - un).length - .5) < 1e-3, (d, (o.matrix_world.translation - un).length))

# ---- 7. gommer une image dupliquée
compo(); im = D.images.new("r", 8, 8); im.filepath_raw = os.path.join(OUT, "r.png"); im.file_format = "PNG"; im.save(); D.images.remove(im)
o = footage.add_image(C, os.path.join(OUT, "r.png"), False); seul(o); from bl_ext.user_default.nemo_kit import tl_ops; p = tl_ops.copy_layers(None, C)[0]
x = tools.own_image(p); ok("gommer la copie laisse l'original", image_node(o).image != x and image_node(p).image == x and not image_node(o).image.get("ak_retouche"), (image_node(o).image, x)); seul(p); q = tl_ops.copy_layers(None, C)[0]; y = tools.own_image(q)
ok("copier un calque déjà gommé aussi", y != x and image_node(p).image == x and image_node(q).image == y, (x, y)); ok("sans copie, la même image resert", tools.own_image(q) == y)

# ---- 8. un calque réduit à rien, une instance Rive à l'ancrage déplacé, beaucoup d'objets
compo(); a, b = calque("SOLID", "Fond"), calque("SOLID", "Rien"); b.scale = (0, 0, 1); C.view_layer.update(); ok("un calque à l'échelle 0 ne gêne pas la souris", tools.under(C, Vector((0, 0, 0))) == a, tools.under(C, Vector((0, 0, 0))))
compo(); o = calque("SOLID", "Riv"); me = o.data; [setattr(v, "co", ((x + 1) * .5, (y + 1) * .25, 0)) for v, (x, y) in zip(me.vertices, ((-1, -1), (1, -1), (1, 1), (-1, 1)))]; me.update()
fiche, V = {"src": "x", "board": 0, "sorte": 0, "n": 0, "taille": [100, 50], "id": "a", "regles": []}, {k: getattr(rive_calque, k) for k in ("fiche", "accorde", "note", "verifie")}; cont = rive_calque.rive_moteur.contenu
rive_calque.fiche, rive_calque.accorde, rive_calque.note, rive_calque.verifie = lambda o: fiche, lambda *a: 0, lambda *a: 0, lambda *a: 0; rive_calque.rive_moteur.contenu = lambda p: [{"w": 100, "h": 50, "animations": [], "machines": []}, {"w": 200, "h": 300, "animations": [], "machines": []}]
rive_calque.change(C, o, board=1); [setattr(rive_calque, k, f) for k, f in V.items()]; rive_calque.rive_moteur.contenu = cont; X, Y = ([v.co[k] for v in me.vertices] for k in (0, 1)); ok("changer d'artboard avec l'ancrage dans un coin : bonne taille", [round(v, 3) for v in (min(X), max(X), min(Y), max(Y))] == [0, 2, 0, 3], (min(X), max(X), min(Y), max(Y)))
compo(); L = [D.objects.new(f"n{i}", None) for i in range(1000)]; [C.scene.collection.objects.link(o) for o in L]; rig.tidy(); t = time.perf_counter(); rig.tidy(); t = (time.perf_counter() - t) * 1000; vite("la veille reste légère à 1 000 objets", t < 20, t); [D.objects.remove(o) for o in L]
