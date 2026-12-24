"""Calque guide : dans la vue, jamais au rendu ; dossiers, œil, solo, durée, caches, fusion, calque d'effets, copie, annulation, fichier ouvert sans le kit, scripts"""
import sys, os, bpy, subprocess, json, traceback; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from commun import *
from bl_ext.user_default.nemo_kit import units, folders, precomp, dossier_ouvert, scripts, web, tl_vue, fx, mattes
O = bpy.ops.nemo_kit; T = units.T(); C = bpy.context; S = C.scene; P = (400, 300); COIN = (60, 60)
def scene():
    global S
    S = bpy.context.scene; import commun; commun.sc = S; return S
def neuf(k, nom, c, e=1): O.add_layer("EXEC_DEFAULT", kind=k, color=c); o = C.object; o.name = nom; o.scale = (e, e, 1); C.view_layer.update(); return o
def seul(*L): T.pick(C, L)
def vu(o): seul(); S.frame_set(S.frame_current); C.view_layer.update(); return bool(o.visible_get())        # choisi, un calque caché resterait en fil de fer
def px(n, f=1, at=P): return rendu(n, f)(*at)[:3]
def rouge(p): return p[0] > 200 and p[1] < 60 and p[2] < 60
def vert(p): return p[1] > 150 and p[0] < 60
def bleu(p): return p[2] > 150 and p[0] < 60
def base(): compo(800, 600); scene(); S.frame_end = 50; f = neuf("SOLID", "Fond", (0, 1, 0)); g = neuf("RECT", "Repere", (1, 0, 0), .5); return f, g
def simple():
    f, g = base(); ok("avant : rouge au rendu", rouge(px("g0")) and vu(g)); seul(g); O.switch(do="GUIDE"); ok("guide : vu dans la compo, absent du rendu", vu(g) and g.ak_guide and vert(px("g1")), px("g1"))
    g.ak_visible = False; ok("œil fermé : ni vue ni rendu", not vu(g) and vert(px("g2"))); g.ak_visible = True; ok("œil rouvert : de nouveau dans la vue seule", vu(g) and vert(px("g3")))
    T.give_span(g, S); T.set_span(g, 10, 20); seul(f); S.frame_set(5); a = vu(g); S.frame_set(15); b = vu(g); ok("sa durée compte toujours", not a and b and vert(px("g4", 15)) and vert(px("g5", 5))); T.set_span(g, 1, 50); S.frame_set(1)
    g.ak_solo = True; ok("en solo : la vue ne montre que lui, le rendu est vide de lui", vu(g) and not vu(f) and not rouge(px("g6"))); g.ak_solo = False; f.ak_solo = True; ok("solo d'un autre : caché", not vu(g) and vu(f)); f.ak_solo = False; ok("solos éteints : guide", vu(g) and vert(px("g7")))
    seul(g); O.duplicate(); d = C.object; ok("la copie est un guide", d is not g and d.ak_guide and vu(d) and vert(px("g8"))); bpy.data.objects.remove(d)
    ed = bpy.ops.ed; seul(g); ed.undo_push(message="a"); O.switch(do="GUIDE"); ed.undo_push(message="b"); ok("éteint : revient au rendu", rouge(px("g9"))); ed.undo(); scene(); g = bpy.data.objects["Repere"]; ok("annuler : guide de nouveau", g.ak_guide and vu(g) and vert(px("g10")))
    p = OUT + "/guide.blend"; bpy.ops.wm.save_as_mainfile(filepath=p, check_existing=False); ok("après l'enregistrement, rien n'a bougé", vu(g) and vert(px("g11"))); bpy.ops.wm.open_mainfile(filepath=p); scene(); tl_vue._opened(); g = bpy.data.objects["Repere"]; ok("rouvert : guide", g.ak_guide and vu(g) and vert(px("g12")))
    NU = f"""import bpy
s = bpy.context.scene; s.render.filepath = {OUT!r} + "/nu.png"; bpy.ops.render.render(write_still=True); g = bpy.data.objects["Repere"]; i = bpy.data.images.load({OUT!r} + "/nu.png"); p = list(i.pixels[(300 * 800 + 400) * 4:(300 * 800 + 400) * 4 + 3]); print("NU", hasattr(g, "ak_guide"), g.visible_get(), [round(v * 255) for v in p])"""
    open(OUT + "/nu.py", "w").write(NU); env = {k: q for k, q in os.environ.items() if not k.startswith(("AK_", "BLENDER_USER"))}; env["BLENDER_USER_RESOURCES"] = OUT + "/vide"; os.makedirs(OUT + "/vide", exist_ok=True)
    x = subprocess.run([bpy.app.binary_path, "--background", "--factory-startup", p, "--python", OUT + "/nu.py"], env=env, stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=60 * float(os.environ.get("LENT", 1))); r = [l for l in x.stdout.splitlines() if l.startswith("NU")]
    ok("Blender sans le kit : visible dans la vue, absent du rendu", r and r[0].startswith("NU False True") and vert(json.loads(r[0][r[0].index("["):])), r or x.stderr[-300:])
def dossier():
    f, g = base(); b = neuf("ELLIPSE", "Dedans", (0, 0, 1), .8); seul(g, b); O.folder(do="NEW", name="Precomp"); c = folders.parents(folders.tree(S))[g]; seul(g); O.switch(do="GUIDE"); order = g.ak_guide
    ok("guide dans un dossier : absent de la compo du dessus, vue et rendu", order and not vu(g) and vu(b) and bleu(px("d1")), px("d1")); dossier_ouvert.enter(C, c); ok("dossier ouvert seul : dans la vue, pas au rendu", vu(g) and vu(b) and not rouge(px("d2")), px("d2")); dossier_ouvert.enter(C, None); ok("refermé : absent de nouveau", not vu(g) and bleu(px("d3")))
    g.ak_guide = False; c.ak_guide = True; ok("le dossier entier est un guide : dans la vue, rien au rendu", vu(g) and vu(b) and vert(px("d4")), px("d4")); dossier_ouvert.enter(C, c); ok("ouvert, un dossier guide est une compo comme une autre", vu(b) and not vert(px("d5")), px("d5")); dossier_ouvert.enter(C, None); c.ak_guide = False; ok("éteint : tout revient", vu(g) and not vert(px("d6")), px("d6"))
def fusion_():
    f, g = base(); m = neuf("RECT", "Multiplie", (.2, .2, .2), .6); m.active_material.ak_mode = "MULTIPLY"; a = px("f1", at=P); g.ak_guide = True; b = px("f2"); g.ak_visible = False; r = px("f3"); ok("mode de fusion au-dessus d'un guide : le rendu est celui sans guide", b == r and a != b, (a, b, r)); g.ak_visible = True; m.ak_guide = True; g.ak_guide = False; ok("guide qui porte le mode : absent, celui d'en dessous intact", rouge(px("f4")) and vu(m), px("f4"))
    f, g = base(); k = neuf("ELLIPSE", "Cache", (1, 1, 1), .3); seul(g); r = O.track_matte(do="SET", layer=g.name, name=k.name); a, z = px("c1"), px("c1b", at=(400, 380)); k.ak_guide = True; b, y = px("c2"), px("c2b", at=(400, 380)); ok("un guide qui sert de cache découpe toujours", (a, z) == (b, y) and rouge(a) and vert(z), (r, a, z, b, y)); g.ak_guide = True; ok("un calque caché par un autre, guide : absent", vert(px("c3")) and vu(g))
def effets():
    f, g = base(); seul(g); g.ak_visible = False; O.add_layer(kind="ADJUST"); a = C.object; i = fx.add(C, a, "invert"); S.frame_set(1); n = px("e1"); a.ak_guide = True; v = a.get("ak_vis"); r = px("e2"); ok("calque d'effets guide : agit dans la vue, pas au rendu", not vert(n) and vert(r) and v == 1.0 and a.get("ak_vis") == 1.0, (n, r, v, a.get("ak_vis"))); bpy.ops.wm.save_as_mainfile(filepath=OUT + "/guide2.blend", check_existing=False); ok("enregistré : il agit encore dans la vue", a.get("ak_vis") == 1.0 and a.ak_guide, a.get("ak_vis"))
def script():
    f, g = base(); seul(g); scripts.launch(OUT + "/g.jsx", code='var l = app.project.activeItem.layer("Repere"); if (l.guideLayer) throw Error("déjà"); l.guideLayer = true; if (!l.guideLayer) throw Error("pas gardé");'); ok("script d'After : guideLayer", g.ak_guide and vert(px("s1"))); g.ak_guide = False
    f.ak_shy = True; S.ak_shy_on = True; r = px("s2"); ok("timide et masqué : l'image ne change pas", rouge(r) and vu(f) and vert(px("s3", at=COIN)))
for f in (effets, dossier, fusion_, script, simple):
    try: f()
    except Exception: print("ECHEC", f.__name__); traceback.print_exc()
print("FIN")
