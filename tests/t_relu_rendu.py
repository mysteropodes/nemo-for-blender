"""Défauts trouvés en relisant la 0.8.5, partie 3 : fichiers écrasés, réglages perdus pendant un rendu, projet rassemblé, courbes et contours au rendu, Lottie"""
import os
exec(open(os.path.join(os.environ["AK_TESTS"], "t_comps_film.py")).read().split("\nfor f in ")[0])
import json
from bl_ext.user_default.nemo_kit import footage, fx_pile, jeu_dessin, projet_liens, projet_lu, renders, rive_calque as RC, rive_moteur as RM, rive_options, web, curves, nommer, workarea
R = os.environ["AK_OUT"] + "/relu_c"; os.makedirs(R, exist_ok=True)
def ici(): return bpy.context.scene
def png(p, c):
    i = D.images.new("t", 16, 16); i.pixels[:] = [*c, 1] * 256; i.filepath_raw = p; i.file_format = "PNG"; os.makedirs(os.path.dirname(p), exist_ok=True); i.save(); D.images.remove(i)
class Choix: kind, span, quality, size = "PNG", "WORK", "HIGH", "50"

def export_sans_ecraser():
    A = vide(); lay("SOLID", "Fond"); A.frame_end = 2; f = R + "/film.mp4"; open(f, "w").write("ancien"); r = bpy.ops.nemo_kit.export(filepath=R + "/film", kind="MP4")
    ok("un film du même nom n'est pas écrasé", r == {"FINISHED"} and open(f).read() == "ancien" and os.path.getsize(R + "/film 2.mp4") > 500, os.listdir(R))
    d = R + "/images"; png(d + "/a_0000.png", (1, 0, 0)); bpy.ops.nemo_kit.export(filepath=d, kind="PNG"); bpy.ops.nemo_kit.export(filepath=d, kind="PNG"); L = sorted(os.listdir(d)); ok("ni une suite d'images", len(L) == 5, L)

def reglages_pendant_un_rendu():
    A = vide(); o = lay("SOLID", "Fond"); A.use_preview_range = True; A.frame_preview_start, A.frame_preview_end = 1, 2; lit = lambda s: (s.frame_start, s.frame_end, s.render.resolution_x, s.render.film_transparent, s.render.filepath); avant = lit(A)
    part = renders._start; renders._start = lambda *a: None         # le rendu est « en cours »
    try:
        bpy.ops.ed.undo_push(message="avant"); renders.once(bpy.context, Choix(), R + "/p"); pendant = lit(ici()); f = R + "/pendant.blend"; bpy.ops.wm.save_as_mainfile(filepath=f, copy=True)
        D.objects["Fond"].location.x = 1; bpy.ops.ed.undo_push(message="un"); D.objects["Fond"].location.x = 2; bpy.ops.ed.undo_push(message="deux"); ok("le rendu a ses propres réglages", lit(ici()) != avant and lit(ici()) == pendant, pendant)
        renders.done("DONE"); ok("remis à la fin", lit(ici()) == avant, lit(ici())); bpy.ops.ed.undo(); ok("et encore après une annulation", lit(ici()) == avant and D.objects["Fond"].location.x == 1, lit(ici()))
        bpy.ops.wm.open_mainfile(filepath=f); ok("un projet enregistré pendant le rendu s'ouvre avec ceux de la compo", lit(ici()) == avant and renders.KEPT not in ici(), (lit(ici()), avant))
    finally: renders._start = part

def rassembler():
    A = vide(); d = R + "/source"
    for k, c in (("A", (1, 0, 0)), ("B", (0, 1, 0))):
        for i in (1, 2, 3): png(f"{d}/{k}/{i:04d}.png", c)
    bpy.ops.wm.save_as_mainfile(filepath=d + "/p.blend")
    for k in "AB": footage.add_image(bpy.context, f"{d}/{k}/0001.png", True).name = k
    projet_lu.stale(); to = R + "/rassemble"; os.makedirs(to); p, n, manque = projet_liens.collect(to); bpy.ops.wm.open_mainfile(filepath=p); V = {}
    for i in list(D.images):
        if i.source == "SEQUENCE": q = D.images.load(os.path.join(os.path.dirname(bpy.path.abspath(i.filepath)), "0002.png")); V[i.name] = tuple(round(v) for v in q.pixels[:3]); D.images.remove(q)
    ok("deux suites aux mêmes noms de fichiers restent deux suites", sorted(V.values()) == [(0, 1, 0), (1, 0, 0)] and not manque, V)

def rive():
    """Sans le moteur de Rive : seulement ce que le kit range autour"""
    garde = RM.lib, RM.marque, RM.contenu, RC.verifie, rive_options.SOURIS
    RM.lib = lambda: type("L", (), {"rvn_version": staticmethod(lambda: 2)})(); RM.marque = lambda p: "m"; RC.verifie = lambda *a: None
    RM.contenu = lambda p: [{"name": "A", "w": 200, "h": 100, "machines": [{"name": "M", "inputs": [], "mouse": True}], "animations": [], "default": "M", "values": []}]
    def calque_rive(k, **q):
        rep = RC.dossier(k); [png(f"{rep}/{i:04d}.png", (1, 0, 0)) for i in (1, 2)]; json.dump(["a", "b"], open(os.path.join(rep, RC.SUIVI), "w")); RC._suivi.clear(); o = footage.add_image(bpy.context, f"{rep}/0001.png", True); d = {"id": k, "src": "/x.riv", "board": 0, "sorte": 0, "n": 0, "taille": [200, 100], "def": 1.0, "regles": [], **q}; RC.note(o, d); return o, d
    try:
        vide(); o, d = calque_rive("0123456780", souris=True); rive_options.SOURIS = ((2, "Souris", "point"), (2, "Clic", "boolean")); RC.accorde(bpy.context, o, d); RC.note(o, d); i = d["regles"][0][0]; p = fx_pile.path(i, "px")
        for f, v in ((1, 20.), (10, 150.)): o[fx_pile.prop(i, "px")] = v; o.keyframe_insert(p, frame=f)
        rive_options.SOURIS = ((2, "Mouse", "point"), (2, "Click", "boolean")); RC.accorde(bpy.context, o, d); ok("changer la langue garde les clés de la souris", [len(c.keyframe_points) for c in T.curves_for(o, p)] == [2] and d["regles"][0][0] == i, d["regles"])
        s = R + "/rive"; os.makedirs(s); bpy.ops.wm.save_as_mainfile(filepath=s + "/p.blend"); projet_lu.stale(); to = R + "/rive_rassemble"; os.makedirs(to); p, _n, _m = projet_liens.collect(to); avant = {i.filepath for i in D.images if i.filepath}
        bpy.ops.wm.open_mainfile(filepath=p); L = [(i.filepath, os.path.exists(bpy.path.abspath(i.filepath))) for i in D.images if i.filepath]; ok("le projet rassemblé trouve les images du calque Rive", L and all(v for _f, v in L) and not projet_liens.COPY, (L, avant))
    finally: RM.lib, RM.marque, RM.contenu, RC.verifie, rive_options.SOURIS = garde

def courbes_compo_filmee():
    A = vide(); B = decor(); va(A); k = cl.place(C, B); tri(); a = px("courbe0", 12); i = fx.add(bpy.context, k, "curves"); curves.shape(k, i, [(0, 0), (.5, .7), (1, 1)]); k.update_tag(); tri(); b = px("courbe1", 12)
    ok("une compo posée par sa caméra garde son image avec des courbes", b[..., 0].max() > 100 and b[..., :3].mean() > a[..., :3].mean() * 1.02, (a[..., :3].mean(), b[..., :3].mean()))

def contour_renomme():
    vide(); a = lay("RECT", "T"); fx.add(bpy.context, a, "stroke"); a[fx_pile.prop(1, "largeur")], a[fx_pile.prop(1, "couleur")] = 60.0, (0, 1, 0, 1); fx.add(bpy.context, a, "hue"); a.scale = (.4, .4, 1); a.location.x = -1.2; fx.rebuild(a); tri(); vert = lambda q: int(((q[..., 1] > 150) & (q[..., 0] < 90)).sum())
    n = vert(px("contour0", 1)); nommer.name(a, "U"); b = lay("RECT", "T"); fx.add(bpy.context, b, "stroke"); fx.add(bpy.context, b, "hue"); b.location.x = 1.2; b.scale = (.4, .4, 1); tri(); m = vert(px("contour1", 1)); ok("un nouveau calque de l'ancien nom ne prend pas la couleur du contour", n > 200 and m >= n * .95, (n, m))

def lottie():
    A = vide(); A.frame_start, A.frame_end = 0, 50; a, b = lay("RECT", "A"), lay("RECT", "B")
    for f, x in ((0, -2), (50, 2)): a.location.x = x; a.keyframe_insert("location", index=0, frame=f)
    T.pick(bpy.context, [a, b]); c = folders.new(bpy.context, [a, b], "Main"); tri(); k = precomp.ctl(c); T.pick(bpy.context, [k]); bpy.ops.nemo_kit.time(do="REVERSE"); tri()
    lot = lambda: web.Lottie(bpy.context, ici().ak_web); vrai = lambda f: (A.frame_set(f), bpy.context.view_layer.update(), A.render.resolution_x / 2 + a.matrix_world.translation.x * 100)[2]
    E = lot(); L = E.build()["layers"]; K = next(q for q in L if q["nm"] == "A")["ks"]["p"]["x"]["k"]; val = lambda f: [q for q in K if q["t"] <= f][-1]["s"][0]; ok("Lottie : un dossier à l'envers se lit à l'envers", abs(val(0) - vrai(0)) < 1 and abs(val(50) - vrai(50)) < 1 and vrai(0) > vrai(49) and not E.lost, (K[0], K[-1], E.lost))
    T.pick(bpy.context, [k]); bpy.ops.nemo_kit.time(do="REMAP"); jeu_dessin.faire(bpy.context, c); tri(); A.frame_set(0); L = [q["nm"] for q in lot().build()["layers"]]; vus = [o.name for o in (a, b) if not o.hide_render]; ok("un jeu de dessins : seul le dessin choisi", [n for n in L if n in "AB"] == vus and len(vus) == 1, (L, vus))
    B = vide(); B.frame_start, B.frame_end = 0, 74; n = lay("RECT", "Fixe"); q = lay("RECT", "Seul"); q.ak_solo = True; T.refresh_visibility(B); L = [q["nm"] for q in lot().build()["layers"]]; ok("un calque en solo est seul", "Seul" in L and "Fixe" not in L, L); q.ak_solo = False
    s = neuve("Src", 480, 270); va(s); s.frame_start, s.frame_end = 0, 20; m = lay("RECT", "Mobile")
    for f, x in ((0, -2), (20, 2)): m.location.x = x; m.keyframe_insert("location", index=0, frame=f)
    va(B); cl.place(bpy.context, s, frame=30); tri(); L = [(q["ip"], q["op"]) for q in lot().build()["layers"] if q["nm"].startswith("Mobile")]; ok("une compo posée à l'image 30 s'y trouve", L == [(30, 51)], L)

def dossier_ferme():
    """Un dossier où l'on ne peut pas écrire : le rendu rate, la compo garde ses réglages"""
    A = vide(); lay("SOLID", "Fond"); A.frame_end = 2; f = R + "/fichier"; open(f, "w").write("x"); lit = lambda s: (s.frame_end, s.render.resolution_x, s.render.film_transparent, s.render.filepath); avant = lit(A); q = renders.add(A, f + "/dedans/film.mp4"); renders.run(bpy.context)
    ok("un dossier impossible : raté, et la compo garde ses réglages", q.state == "FAIL" and lit(ici()) == avant and renders.KEPT not in ici() and not renders._now, (q.state, lit(ici()), avant, dict(renders._now))); ici().ak_rendus.clear()

def suite_au_nom_de_la_compo():
    A = vide(); lay("SOLID", "Fond"); A.frame_end = 2; d = R + "/suite"; n = bpy.path.clean_name(A.name); png(d + "/autre_0000.png", (1, 0, 0)); png(f"{d}/{n}/0000.png", (0, 0, 1)); v = open(f"{d}/{n}/0000.png", "rb").read(); bpy.ops.nemo_kit.export(filepath=d, kind="PNG")
    ok("un sous-dossier au nom de la compo garde ses images", open(f"{d}/{n}/0000.png", "rb").read() == v and os.listdir(f"{d}/{n}") == ["0000.png"], sorted(os.listdir(d)))

def suite_prise_deux_fois():
    vide(); d = R + "/double"; [png(f"{d}/s/{i:04d}.png", (1, 0, 0)) for i in (1, 2, 3)]; bpy.ops.wm.save_as_mainfile(filepath=d + "/p.blend")
    for k in (1, 2): footage.add_image(bpy.context, f"{d}/s/{k:04d}.png", True)
    projet_lu.stale(); to = R + "/double_r"; os.makedirs(to); p, _n, manque = projet_liens.collect(to); L = [f for _b, _d, F in os.walk(to) for f in F if f.endswith(".png")]; bpy.ops.wm.open_mainfile(filepath=p); I = [os.path.exists(bpy.path.abspath(i.filepath)) for i in D.images if i.source == "SEQUENCE"]
    ok("une suite prise par deux de ses images n'est copiée qu'une fois", len(L) == 3 and len(I) >= 2 and all(I) and not manque, (L, I))

def lottie_suite():
    A = vide(); A.frame_start, A.frame_end = 0, 30; a, b = lay("RECT", "A"), lay("RECT", "B"); T.pick(bpy.context, [a, b]); c = folders.new(bpy.context, [a, b], "Jeu"); tri(); jeu_dessin.faire(bpy.context, c); tri(); k = precomp.ctl(c); p = f'["{jeu_dessin.jeu.NUM}"]' if hasattr(jeu_dessin, "jeu") and hasattr(jeu_dessin.jeu, "NUM") else None
    E = web.Lottie(bpy.context, ici().ak_web); E.time.spans = lambda o, up: [(0, 4), (10, 14), (20, 30)] if o.name == "A" else None; L = [q for q in E.build()["layers"] if q["nm"] == "A"]; K = L[0]["ks"]["o"]["k"]
    ok("Lottie : un dessin vu trois fois reste un seul calque", len(L) == 1 and [(q["t"], q["s"][0] > 0, q["h"]) for q in K] == [(0, True, 1), (5, False, 1), (10, True, 1), (15, False, 1), (20, True, 1)] and (L[0]["ip"], L[0]["op"]) == (0, 31), (len(L), K))
    ici().ak_dans = c.name; T.refresh_visibility(ici()); c2 = lay("RECT", "Dehors"); T.refresh_visibility(ici()); f = R + "/seul.json"; bpy.ops.nemo_kit.web(kind="LOTTIE", filepath=f); L = [q["nm"] for q in json.load(open(f))["layers"]]; ok("Lottie : un dossier ouvert seul n'enlève pas le reste", "Dehors" in L and not ici().ak_dans, L)

def compo_raccourcie():
    A = vide(); A.frame_start, A.frame_end = 0, 50; a = lay("RECT", "A"); T.pick(bpy.context, [a]); c = folders.new(bpy.context, [a], "Main"); tri(); k = precomp.ctl(c); T.pick(bpy.context, [k]); bpy.ops.nemo_kit.time(do="REVERSE"); tri(); vu = lambda f: (A.frame_set(f), bpy.context.view_layer.update(), px(f"r{f}", f).std())[2]
    v = vu(5); A.use_preview_range = True; A.frame_preview_start, A.frame_preview_end = 0, 20; workarea.trim(bpy.context); w = vu(5); ok("raccourcir la compo n'efface pas un dossier à l'envers", v > 1 and abs(v - w) < .5 and A.frame_end == 20, (v, w, A.frame_end))

for f in (courbes_compo_filmee, contour_renomme, lottie, lottie_suite, compo_raccourcie, dossier_ferme, suite_au_nom_de_la_compo, export_sans_ecraser, reglages_pendant_un_rendu, rassembler, suite_prise_deux_fois, rive):      # ceux qui ouvrent un projet à la fin : « O » de t_comps_film ne leur survit pas
    C = bpy.context; print("=====", f.__name__)
    try: f()
    except Exception: ok(f.__name__, False, traceback.format_exc()[-900:])
