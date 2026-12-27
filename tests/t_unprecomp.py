"""Sans fenêtre : « Défaire la précomposition ». Même image avant et après, au même moment ; ce que les calques ne peuvent pas porter garde un dossier."""
import os, sys, time, traceback; sys.path.insert(0, os.environ["AK_TESTS"])
import commun
from commun import *
import numpy as np
from bl_ext.user_default.nemo_kit import comp, comp_layer as cl, folders, dossier, dossiers_lus, folder_time as ft, fx, layers, mattes, precomp, units, expr_commandes, expr_notes, caches, groupes_3d
T = units.T(); C = bpy.context; D = bpy.data; O = D.objects; op = bpy.ops.nemo_kit
def va(s): C.window.scene = s; commun.sc = s
def tri(s=None): s = s or C.scene; folders.settle(s); layers.sync_stack(s); cl.settle(s); T.refresh_visibility(s); C.view_layer.update()
def neuve(nom, w=480, h=270, n=50, fps=25):
    s = D.scenes.new(nom); comp.setup(s, w, h, fps, n / fps, (0, 0, 0), "2D", 1); s.eevee.taa_render_samples = 1; va(s); return s
def vide():
    for s in list(D.scenes)[1:]: comp.drop_scene(s)
    va(D.scenes[0]); compo(); s = C.scene; [D.collections.remove(c) for c in list(s.collection.children_recursive)]; s.name = "Hote"; s.eevee.taa_render_samples = 1; s.frame_start, s.frame_end = 1, 50; return s
def lay(k, name, color=(1, 1, 1), x=0, y=0, s=.2):
    op.add_layer(kind=k, color=color); o = C.object; o.name = name; o.ak_scale_free = True; o.scale = (s, s, 1); o.location.x, o.location.y = x, y; return o
def lin(o, path, *k, i=-1):
    for f, v in k:
        if i < 0: setattr(o, path, v)
        else: getattr(o, path)[i] = v
        o.keyframe_insert(path, index=i, frame=f)
    for fc in T.curves_of(o):
        for q in fc.keyframe_points: q.interpolation = "LINEAR"
def px(f):
    tri(); s = C.scene; s.frame_set(f); T.refresh_visibility(s); im = s.render.image_settings; im.media_type = "IMAGE"; im.file_format = "PNG"; im.color_mode = "RGBA"
    s.render.filepath = os.path.join(OUT, "un.png"); bpy.ops.render.render(write_still=True)
    i = D.images.load(s.render.filepath, check_existing=False); i.colorspace_settings.name = "Non-Color"; a = np.empty(len(i.pixels), "f4"); i.pixels.foreach_get(a); a = np.round(a.reshape(i.size[1], i.size[0], 4) * 255); D.images.remove(i); return a
def ecart(a, b): d = np.abs(a - b).max(axis=2); return int(d.max()), int((d > 3).sum())
def logo():
    s = neuve("Logo"); a = lay("RECT", "Carré", (1, 0, 0), -1, 0, .15); lin(a, "location", (1, -1.5), (50, 1.5), i=0); b = lay("ELLIPSE", "Rond", (0, .5, 1), 1, .6, .15); t = lay("TEXT", "Mot", (1, 1, 0), 0, -.4, .2); lin(t, "rotation_euler", (1, 0), (50, 1), i=2); T.give_span(b, s); T.set_span(b, 10, 30); tri(); return s
def scene(frame=None):
    A = vide(); B = logo(); va(A); lay("SOLID", "Fond", (.1, .1, .3), s=1); k = cl.place(C, B, frame=frame); lay("RECT", "Dessus", (0, 1, 0), .4, 0, .06); tri(); return A, B, k
noms = lambda s, c=None: [n[1].name.split(".")[0] for n in dossiers_lus.branch(dossiers_lus.tree(s), c) if n[1].name != "Comp Camera"]
def defait(nom, A, k, frames=(1, 9, 12, 40), seuil=0, geste=op.unprecompose):
    ref = {f: px(f) for f in frames}; vus = int(max(r[..., :3].max() for r in ref.values())); T.pick(C, [k]); r = geste(); tri(); d = {f: ecart(px(f), ref[f]) for f in frames}
    ok(nom + " : même image", r == {"FINISHED"} and vus > 100 and all(v[1] <= seuil for v in d.values()), d); return cl.uses(A), [c.name for c in A.collection.children_recursive]
def net(A): return not any(x in o for o in A.objects for x in (*cl.LINKS, dossier.KEY, dossier.EDGE, ft.KEY)) and not A.collection.children_recursive and cl.HERE not in A and ft.FLAG not in A

def simple():
    A, B, k = scene(); n = len(B.objects); r = defait("posée telle quelle", A, k); ok("calques sortis, à leur rang, rien autour", r == ([], []) and noms(A) == ["Dessus", "Mot", "Rond", "Carré", "Fond"] and net(A), (r, noms(A)))
    ok("ils sont choisis, sans nul", {o.name.split(".")[0] for o in C.selected_objects} == {"Mot", "Rond", "Carré"} and not any(o.type == "EMPTY" for o in A.objects)); ok("la compo d'origine reste entière", B.name in D.scenes and len(B.objects) == n)
    x = next(o for o in A.objects if o.name.startswith("Carré")); T.curves_for(x, "location")[0].keyframe_points[0].co.y = -9; ok("chacun ses clés", T.curves_for(O["Carré"], "location")[0].keyframe_points[0].co.y > -2)
def decalee():
    A, B, k = scene(11); defait("posée 10 images plus tard", A, k); q = {o.name.split(".")[0]: o for o in A.objects}
    ok("clés et durées au temps de la compo, sans pilote de temps", net(A) and [round(p.co.x) for p in T.curves_for(q["Carré"], "location")[0].keyframe_points] == [11, 60] and T.span_of(q["Rond"], A) == (20, 40) and T.span_of(q["Mot"], A)[0] == 11, (T.span_of(q["Rond"], A), T.span_of(q["Mot"], A)))
def coupee():
    A, B, k = scene(6); T.set_span(k, 18, 30); tri(); defait("raccourcie", A, k, (10, 17, 18, 24, 30, 31, 40)); A, B, k = scene(); T.set_span(k, 35, 45); tri(); defait("un calque qu'elle ne montrait jamais", A, k, (20, 34, 35, 45, 46)); q = next(o for o in A.objects if o.name.startswith("Rond")); ok("il reste là, masqué", not q.ak_visible)
def fixe():
    A, B, k = scene(4); k.location.x, k.location.y, k.scale = .5, -.2, (.7, .7, 1); k.update_tag(); defait("déplacée et réduite", A, k); ok("sans nul, clés recalculées", net(A) and not any(o.type == "EMPTY" for o in A.objects))
    A, B, k = scene(); k.rotation_euler.z, k.location.x = .4, .3; k.update_tag(); defait("tournée, avec des clés de position", A, k); ok("un nul la remplace", [o.type for o in A.objects].count("EMPTY") == 1 and noms(A)[1] == "Logo", noms(A))
    A, B, k = scene(); k.scale = (1.4, .6, 1); k.update_tag(); defait("étirée", A, k)
def cadre():
    A, B, k = scene(); O["Rond"].location.x = 2.4; tri(); k.scale = (.5, .5, 1); k.update_tag(); tri(); r0 = px(20); dit = []; from bl_ext.user_default.nemo_kit import unprecomp; unprecomp.run(C, [k], lambda _t, m: dit.append(m)); ok("ce que le cadre coupait se montre, et c'est dit", ecart(px(20), r0)[1] > 50 and any("cadre" in m for m in dit), dit)
def animee():
    A, B, k = scene(6); lin(k, "location", (6, (-1, 0, 0)), (40, (1, .4, 0))); lin(k, "scale", (6, (.4, .4, 1)), (40, (1.2, 1.2, 1))); lin(k, "rotation_euler", (6, 0), (40, 2), i=2); tri(); defait("animée", A, k, (6, 15, 30, 45)); n = next(o for o in A.objects if o.type == "EMPTY"); ok("ses clés sont sur le nul, au même moment", {round(p.co.x) for c in T.curves_of(n) for p in c.keyframe_points} == {6, 40} and n.select_get() and n.name.startswith("Logo"))
    A, B, k = scene(); from bl_ext.user_default.nemo_kit import anchor; anchor.ensure(k); lin(k, "scale", (1, (.4, .4, 1)), (40, (1.2, 1.2, 1))); k["ak_anc"] = [100.0, 50.0, 0.0]; k.keyframe_insert('["ak_anc"]', frame=1); k["ak_anc"] = [300.0, 200.0, 0.0]; k.keyframe_insert('["ak_anc"]', frame=40); tri(); defait("ancrage animé", A, k, (1, 20, 40))
    A, B, k = scene(); p = lay("RECT", "Parent", (1, 0, 1), 0, .8, .05); T.attach(k, p); lin(p, "location", (1, -1), (50, 1), i=0); tri(); defait("attachée à un calque", A, k, (1, 20, 50)); ok("le nul suit ce calque", next(o for o in A.objects if o.type == "EMPTY").parent == p)
    A, B, k = scene(); e = lay("RECT", "Suit", (1, 1, 1), 1, -.5, .05); T.attach(e, k); lin(k, "location", (1, -1), (50, 1), i=0); tri(); defait("un calque la suivait", A, k, (1, 20, 50)); ok("il suit le nul", e.parent is not None and e.parent.type == "EMPTY")
    A, B, k = scene(); T.pick(C, [k]); op.layer_3d(); k.rotation_euler.y = .6; k.update_tag(); tri(); defait("tournée en 3D", A, k, (1, 25), 30)
def garde():
    for nom, f in (("opacité", lambda A, k: k.__setitem__("ak_opacite", 50.0)), ("effets", lambda A, k: fx.add(C, k, "fill")), ("mode de fusion", lambda A, k: setattr(precomp.folder(k, A), "ak_mode", "ADD")), ("vitesse", lambda A, k: (T.pick(C, [k]), op.stretch(k=200))), ("un autre calque", lambda A, k: mattes.give(C, O["Dessus"], precomp.folder(k, A)))):
        A, B, k = scene(6); O["Dessus"].scale = (.5, .5, 1); f(A, k); k.update_tag(); tri(); r = defait("gardé, " + nom, A, k, (6, 20, 40)); ok("un dossier reste, " + nom, r[0] == [] and len(r[1]) == 1, r)
    T.pick(C, [precomp.ctl(A.collection.children[0])]); op.folder(do="UNGROUP"); tri(); ok("dégroupé ensuite : plus de dossier", not A.collection.children_recursive)
    A, B, k = scene(6); x = O["Mot"]; va(B); expr_commandes.put(x, "location", "[value[0]+time*50, value[1]]"); tri(); va(A); tri(); r = defait("expression qui lit le temps", A, k, (6, 20, 40)); ok("un dossier garde son temps", len(r[1]) == 1, r)
def niveaux():
    A, B, k = scene(); va(M := neuve("Milieu")); m = cl.place(C, B, frame=4); lay("RECT", "Haut", (1, 1, 1), -1, -.5, .05); g = folders.new(C, [lay("RECT", "G1", (1, .5, 0), 1.2, -.6, .05)], "Groupe"); lin(O["G1"], "location", (1, 1.2), (30, .2), i=0); tri(); va(A); u = cl.place(C, M, frame=8); u.location.x = .3; tri()
    v = next(x for x in precomp.folder(u, A).all_objects if precomp.is_ctl(x) and cl.comp_of(x) == B); T.pick(C, [v]); r = op.unprecompose(); ok("dans une autre compo posée : refusé, rien ne bouge", r == {"CANCELLED"} and len(cl.uses(A)) == 2, r)
    r = defait("deux niveaux", A, u); ok("la compo du dessous reste une compo posée, le dossier un dossier", len(r[0]) == 2 and all(cl.comp_of(x) == B for x in r[0]) and any(c.startswith("Groupe") for c in r[1]), r)
    for x in list(r[0]): r2 = defait("niveau suivant", A, x)
    ok("tout est à plat", r2[0] == [] and len(r2[1]) == 1, r2)
def dossiers():
    A, B, k = scene(3); d = folders.new(C, [precomp.folder(k, A), O["Dessus"]], "Boîte"); kd = precomp.make(A, d); kd.location.x, kd.rotation_euler.z = .3, .3; kd["ak_opacite"] = 60.0; kd.update_tag(); tri(); r = defait("rangée dans un dossier", A, k); ok("ses calques restent dans ce dossier", len(r[1]) == 1 and noms(A, d) == ["Dessus", "Mot", "Rond", "Carré"], (r, noms(A, d)))
def plusieurs():
    A, B, k = scene(); q = cl.place(C, B, frame=9); q.location.y = .5; tri(); ref = px(20); T.pick(C, [k, q]); op.unprecompose(); tri(); ok("deux à la fois", ecart(px(20), ref)[1] == 0 and not cl.uses(A) and len(noms(A)) == 8, noms(A))
    A, B, k = scene(5); defait("Cmd+Maj+G", A, k, (5, 20), 0, lambda: op.folder(do="UNGROUP")); ok("rien ne reste", net(A)); T.pick(C, [O["Fond"]]); ok("sans compo choisie : rien", op.unprecompose() == {"CANCELLED"})
def masques():
    A, B, k = scene(7); va(B); m = lay("RECT", "Cache", s=.1); ok("cache posé", not mattes.give(C, O["Rond"], m)); a = fx.add(C, O["Carré"], "glow"); O["Rond"].active_material.ak_mode = "ADD"; O["Rond"].location.x = 0; T.set_span(O["Rond"], 1, 50); tri(); va(A); tri(); defait("caches, effets et modes dans les calques", A, k)
    A, B, k = scene(7); va(B); lay("RECT", "Petit", (1, 1, 1), 0, .4, .1); T.pick(C, []); op.add_layer(kind="ADJUST"); fx.add(C, C.object, "invert"); tri(); va(A); tri(); r = defait("calque d'effets dedans", A, k); ok("un dossier le garde pour son contenu", len(r[1]) == 1, r)
    A, B, k = scene(7); x = lay("RECT", "Trou", s=.12); mattes.settle(A); groupes_3d.decoupe(type("R", (), {"report": lambda *a: None})(), C, k, x); mattes.settle(A); tri(); ok("masque dessiné sur la compo posée", len(caches.drawn(k)) == 1); r = defait("masque dessiné", A, k); ok("un dossier garde ce masque", len(r[1]) == 1 and any(len(caches.drawn(o)) == 1 for o in A.objects), r)
def annule():
    A, B, k = scene(6); r0 = px(20); bpy.ops.ed.undo_push(message="base"); T.pick(C, [k]); bpy.ops.ed.undo_push(message="choix"); op.unprecompose("EXEC_DEFAULT", True); n = len(cl.uses(C.scene)); bpy.ops.ed.undo(); a = len(cl.uses(C.scene)); e = ecart(px(20), r0); ok("annuler la remet", (n, a) == (0, 1) and e[1] == 0, (n, a, e))
def fichier():
    A, B, k = scene(6); lin(k, "location", (6, -1), (40, 1), i=0); tri(); T.pick(C, [k]); op.unprecompose(); tri(); r = px(20); p = os.path.join(OUT, "un.blend"); bpy.ops.wm.save_as_mainfile(filepath=p, copy=True); bpy.ops.wm.open_mainfile(filepath=p); globals()["O"] = D.objects; va(D.scenes["Hote"]); ok("enregistré, rouvert : même image", ecart(px(20), r)[1] == 0)
TOUT = (simple, decalee, coupee, fixe, cadre, animee, garde, niveaux, dossiers, plusieurs, masques, annule, fichier)
Q = os.environ.get("AK_Q") or os.environ.get("PARTIE")
for f in [globals()[q] for q in Q.split(",")] if Q else TOUT:
    try: t = time.time(); f(); print("RESULTAT ok  duree", f.__name__, "%.1f s" % (time.time() - t), flush=True)
    except Exception: traceback.print_exc(); ok(f.__name__, False)
