"""GIF par ffmpeg ; Lottie, dont les images de comparaison servent à la vérification dans lottie-web"""
DIT = {"Non repris": ("Not exported", "未导出")}
import sys, os, bpy, math, json, subprocess; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from commun import *
from bl_ext.user_default.nemo_kit import units, web, exprs, expr_commandes, trace, fx
S = bpy.context.scene; O = bpy.ops.nemo_kit; T = units.T()
def neuf(k="RECT", x=0, y=0, e=.2, c=(1, 1, 1), n=None):
    O.add_layer("EXEC_DEFAULT", kind=k, color=c); o = bpy.context.object; o.scale = (e, e, 1); o.location = (x, y, 0); o.name = n or o.name; bpy.context.view_layer.update(); return o
def cles(o, p, *K):
    for f, v in K: setattr(o, p, v); o.keyframe_insert(p, frame=f)
    T.smooth([o], "BOTH", 33.33, 33.33)
def choisir(*L):
    for o in S.objects: o.select_set(o in L)
    bpy.context.view_layer.objects.active = L[0]
compo(640, 480); S.frame_end = 59
from bl_ext.user_default.nemo_kit import comp; comp.set_background(S, (.02, .03, .08))
r = neuf(x=-2, y=1, c=(1, .2, .05), n="Carré"); cles(r, "location", (5, (-2, 1, 0)), (40, (2, 1.4, 0))); cles(r, "rotation_euler", (5, (0, 0, 0)), (40, (0, 0, -2)))
b = neuf("ELLIPSE", x=1.5, y=-1, e=.15, c=(.1, .6, 1), n="Bille"); b.keyframe_insert("location", frame=0); b.location.y = -2; b.keyframe_insert("location", frame=12); choisir(b); S.ak_spring.bounce, S.ak_spring.hops = 60, 3; O.spring(do="BOUNCE")
t = neuf("TEXT", x=-.2, y=-.2, e=1, c=(1, 1, 1), n="Titre"); t.data.body = "Été Rø&"; t.data.size = .9; t.data.align_x = "CENTER"; t["ak_opacite"] = 0.0; t.keyframe_insert(units.OPA, frame=10); t["ak_opacite"] = 100.0; t.keyframe_insert(units.OPA, frame=30)
g = neuf("GRADIENT", x=-2.2, y=-1.5, e=.2, n="Dégradé")
l = neuf("ELLIPSE", x=2, y=.1, e=.3, n="Cerne"); l.ak_line_on = True; l.ak_line_color = (1, .8, 0, 1); l.ak_line_width = 20; l.ak_fill_on = False; i = fx.stack(l)[0][0]; l[fx.prop(i, "fin")] = 0.0; l.keyframe_insert(fx.path(i, "fin"), frame=0); l[fx.prop(i, "fin")] = 100.0; l.keyframe_insert(fx.path(i, "fin"), frame=50)
m = neuf(x=-.4, y=1.7, e=.15, c=(.2, 1, .4), n="Morphe"); trace.key(m, 0); q = m.data.splines[0].bezier_points[1]
for v in (q.co, q.handle_left, q.handle_right): v.x -= 2; v.y += 1.5
trace.key(m, 40)
x = neuf(x=0, y=-2, e=.08, c=(1, 0, 1), n="Suiveur"); expr_commandes.put(x, "location", 'thisComp.layer("Carré").transform.position + [0, 100]')
choisir(b, r); O.connect(how="CHAIN", bend="X"); z = bpy.context.object; z.ak_line_width = 3; z.ak_line_color = (1, 1, 1, 1)
h = neuf(x=2.6, y=2, e=.1, n="Bref"); h.ak_duree = True; T.set_span(h, 20, 40)
bpy.context.view_layer.update(); S.frame_set(0)
D = os.environ.get("AK_WEB", OUT); os.makedirs(D, exist_ok=True)
ok("Lottie écrit", O.web("EXEC_DEFAULT", kind="LOTTIE", filepath=D + "/essai.json") == {"FINISHED"}, S.get("ak_web_dit")); d = json.load(open(D + "/essai.json"))
N = {L["nm"]: L for L in d["layers"]}; nk = lambda p: len(p["k"]) if p["a"] else 1
ok("taille, cadence, durée", (d["w"], d["h"], d["fr"], d["op"]) == (640, 480, S.render.fps, 60)); ok("tous les calques, fond en dernier, rien de perdu", len(d["layers"]) == 10 and d["layers"][-1]["nm"] == "Fond" and "Non repris" not in S["ak_web_dit"], (list(N), S["ak_web_dit"]))
ok("peu de clés : trajet en deux ou trois, rebonds aux chocs", nk(N["Carré"]["ks"]["p"]["x"]) <= 5 and nk(N["Bille"]["ks"]["p"]["y"]) <= 10, (nk(N["Carré"]["ks"]["p"]["x"]), nk(N["Bille"]["ks"]["p"]["y"]), nk(N["Suiveur"]["ks"]["p"]["x"])))
ok("entrée et sortie", (N["Bref"]["ip"], N["Bref"]["op"]) == (20, 41)); ok("poids", os.path.getsize(D + "/essai.json") < 60000, os.path.getsize(D + "/essai.json"))
c = {k["ty"]: k for k in N["Cerne"]["shapes"][0]["it"]}; ok("contour qui se dessine : même sens que le tracé", c["tm"]["e"]["a"] == 1 and c["sh"]["ks"]["k"]["v"][:2] == [[200, 0], [0, -200]] and len(N["Cerne"]["shapes"]) == 1, c["sh"]["ks"]["k"]["v"])
for f in (0, 6, 15, 22, 33, 45, 59): rendu(f"lot{f:02d}", f)
S.frame_set(0); k = neuf("ELLIPSE", n="Flou"); fx.add(bpy.context, k, "blur"); O.web("EXEC_DEFAULT", kind="LOTTIE", filepath=D + "/essai2.json"); ok("ce qui manque est nommé", "Flou" in S["ak_web_dit"] and "Non repris" in S["ak_web_dit"], S["ak_web_dit"]); bpy.data.objects.remove(k)
if web.machine.ffmpeg():
    w = S.ak_web; w.width, w.skip, w.clear = 320, 3, False; avant = (S.render.filepath, S.frame_step, S.render.resolution_percentage, S.render.image_settings.file_format); O.web("EXEC_DEFAULT", kind="GIF", filepath=D + "/essai.gif")
    p = subprocess.run([web.machine.ffmpeg().replace("ffmpeg", "ffprobe"), "-v", "error", "-count_frames", "-show_entries", "stream=width,height,nb_read_frames,duration", "-of", "json", D + "/essai.gif"], capture_output=True, text=True).stdout; i = json.loads(p)["streams"][0]
    ok("GIF : taille et nombre d'images", (i["width"], i["height"], i["nb_read_frames"]) == (320, 240, "20"), i); ok("GIF : même durée que la compo", abs(float(i["duration"]) - 60 / S.render.fps) < .15, i["duration"]); ok("réglages de rendu remis", avant == (S.render.filepath, S.frame_step, S.render.resolution_percentage, S.render.image_settings.file_format))
    w.clear = True; O.web("EXEC_DEFAULT", kind="GIF", filepath=D + "/clair.gif"); subprocess.run([web.machine.ffmpeg(), "-v", "error", "-y", "-i", D + "/clair.gif", "-frames:v", "1", "-pix_fmt", "rgba", D + "/clair.png"]); im = bpy.data.images.load(D + "/clair.png"); A = im.pixels[3::4]; ok("GIF transparent", min(A) == 0 and max(A) == 1, (min(A), max(A)))
else: print("ffmpeg absent : GIF non testé")
print("FIN")
