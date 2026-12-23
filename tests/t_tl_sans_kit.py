"""Un projet enregistré par le kit, ouvert dans un Blender nu (ni kit ni scripts) : mêmes images, mêmes calques visibles. PARTIE = un ou plusieurs cas, séparés par des virgules.
Et l'enregistrement ne laisse aucune trace dans la séance : ni pilote, ni sélection perdue, ni projet marqué modifié."""
import os, sys, subprocess, time, traceback; sys.path.insert(0, os.environ["AK_TESTS"])
from commun import *
import numpy as np
from bl_ext.user_default.nemo_kit import folders, precomp, fx, layers, units, tl_natif, tl_vue
C, A = bpy.context, bpy.ops.nemo_kit; F = (0, 9, 10, 14, 20, 21, 30); D = OUT + "/tl_sans_kit"; os.makedirs(D, exist_ok=True); T = units.T(); cas = {}
def tri(): folders.settle(sc); layers.sync_stack(sc); T.refresh_visibility(sc); C.view_layer.update()
def lay(k, name, color=(1, 1, 1), x=0, y=0, s=1):
    bpy.ops.object.select_all(action="DESELECT"); A.add_layer(kind=k, color=color); o = C.object; o.name = name; o.location.x += x; o.location.y += y; o.scale = (s, s, 1); return o
def cles(o, p, *K):
    for f, v in K: setattr(o, p, v); o.keyframe_insert(p, frame=f)
def plage(o, a, b): o.ak_entree, o.ak_sortie, o.ak_duree = a, b, True; return o
def essai(f): cas[f.__name__] = f; return f
@essai
def entree_sortie(): plage(lay("RECT", "a", (1, 0, 0), s=.3), 10, 20); plage(lay("RECT", "b", (0, 1, 0), x=1, s=.2), 21, 40); lay("RECT", "c", (0, 0, 1), x=-1, s=.2)
@essai
def cache_matte(): b = lay("SOLID", "b", (0, 1, 0)); a = plage(lay("ELLIPSE", "a", s=.4), 10, 20); cles(a, "location", (0, (-1, 0, 0)), (30, (1, 0, 0))); tri(); T.pick(C, [b]); print("MATTE", A.track_matte(do="ABOVE"))
@essai
def calque_effets(): lay("RECT", "a", (1, .4, 0), s=.3); q = lay("ADJUST", "e"); fx.add(C, q, "blur"); fx.add(C, q, "vignette"); plage(q, 10, 20)
@essai
def oeil_solo():
    lay("RECT", "a", (1, 0, 0), s=.3).ak_visible = False; b = lay("RECT", "b", (0, 1, 0), x=1, s=.2); lay("RECT", "c", (0, 0, 1), x=-1, s=.2); b.ak_solo = True; plage(b, 0, 20)
@essai
def dossiers():
    a = plage(lay("RECT", "a", (1, 0, 0), x=-1, s=.2), 0, 14); b = lay("ELLIPSE", "b", (0, 0, 1), x=1, s=.2); c = folders.new(C, [a, b]); k = precomp.ctl(c); d = lay("RECT", "d", (0, 1, 0), y=.6, s=.1)
    g = folders.new(C, [k, d]); fx.add(C, k, "shadow"); plage(precomp.ctl(g), 10, 20)
@essai
def dossier_effets(): a = lay("RECT", "a", (1, .4, 0), s=.3); q = lay("ADJUST", "e"); fx.add(C, q, "blur"); c = folders.new(C, [a, q]); plage(precomp.ctl(c), 10, 20); lay("RECT", "f", (0, 1, 0), x=1, s=.2)
@essai
def dossier_masque(): a = lay("RECT", "a", (1, 0, 0), s=.3); folders.new(C, [a]).ak_hide = True; lay("RECT", "f", (0, 1, 0), x=1, s=.2)
@essai
def flou_bord(): o = plage(lay("RECT", "a", (1, 0, 0), s=.2), 10, 20); cles(o, "location", (0, (-1.5, 0, 0)), (30, (1.5, 0, 0))); o.ak_flou = True; sc.render.use_motion_blur = True
try: from bl_ext.user_default.nemo_kit import folder_time
except ImportError: folder_time = None                 # le temps des dossiers arrive avec la réunion
if folder_time:
    @essai
    def dossier_remappe():
        a = plage(lay("RECT", "a", (1, 0, 0), x=-1, s=.2), 5, 9); b = lay("RECT", "b", (0, 1, 0), x=1, s=.2); c = folders.new(C, [a, b]); k = precomp.ctl(c); plage(k, 0, 25); tri(); folder_time.on(k, sc, [(0, 0), (30, 15)])
    @essai
    def cache_remappe():
        b = lay("SOLID", "b", (0, 1, 0)); a = plage(lay("ELLIPSE", "a", s=.4), 5, 9); tri(); T.pick(C, [b]); print("MATTE", A.track_matte(do="ABOVE")); c = folders.new(C, [a, b]); k = precomp.ctl(c); tri(); folder_time.on(k, sc, [(0, 0), (30, 15)])
R = {}; cas = {k: v for k, v in cas.items() if k in os.environ.get("PARTIE", k).split(",")}
def etat(): return {o.name: (o.hide_render, o.hide_viewport, o.display_type, o.select_get(), round(o.get("ak_vis", -1), 2), len(o.animation_data.drivers) if o.animation_data else -1) for o in sc.objects}
for n, f in cas.items():
    try:
        compo(320, 180, (.02, .02, .02)); sc.render.use_motion_blur = False; f(); tri()
        im = sc.render.image_settings; im.media_type = "IMAGE"; im.file_format = "PNG"; im.color_mode = "RGBA"; sc.render.resolution_percentage = 100; vus = {}
        T.pick(C, [])
        for q in F: sc.frame_set(q); vus[q] = sorted(o.name for o in sc.objects if o.visible_get() and not precomp.is_ctl(o)); sc.render.filepath = f"{D}/{n}_kit_{q}.png"; bpy.ops.render.render(write_still=True)
        T.pick(C, [o for o in sc.objects if o.name in "ab"]); tri(); v = etat(); p = f"{D}/{n}.blend"; bpy.ops.wm.save_as_mainfile(filepath=p, copy=True); w = etat(); ok(n + " : la séance est intacte", v == w and not any(tl_natif.MARK in o for o in sc.objects), {k: (v[k], w[k]) for k in v if v[k] != w[k]}); R[n] = p, vus
    except Exception: traceback.print_exc(); print("RESULTAT ECHEC", n, "montage")
nu = f"""import bpy
for n in {list(R)!r}:
    bpy.ops.wm.open_mainfile(filepath='{D}/'+n+'.blend', use_scripts=False); s = next(s for s in bpy.data.scenes if s.name == {sc.name!r}); bpy.context.window.scene = s
    for q in {F!r}:
        s.frame_set(q); print('VU', n, q, sorted(o.name for o in s.objects if o.visible_get()))
        s.render.filepath = '{D}/'+n+'_nu_'+str(q)+'.png'; bpy.ops.render.render(write_still=True, scene=s.name)
"""
env = {k: q for k, q in os.environ.items() if not k.startswith(("AK_", "BLENDER_USER"))}; env["BLENDER_USER_RESOURCES"] = D + "/vide"; os.makedirs(D + "/vide", exist_ok=True); open(D + "/nu.py", "w").write(nu)
x = subprocess.run([bpy.app.binary_path, "--background", "--factory-startup", "--python", D + "/nu.py"], env=env, stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=140 * 2 * float(os.environ.get("LENT", 1))); open(D + "/nu.log", "w").write(x.stdout + x.stderr)
def lu(p): i = bpy.data.images.load(p, check_existing=False); i.colorspace_settings.name = "Non-Color"; v = np.array(i.pixels[:]).reshape(-1, 4); bpy.data.images.remove(i); return v[:, :3] * v[:, 3:]
for n in R:
    a = [lu(f"{D}/{n}_kit_{q}.png") for q in F]; b = [lu(f"{D}/{n}_nu_{q}.png") for q in F]; e = [round(float(np.abs(u - v).max(1).mean() * 255), 2) for u, v in zip(a, b)]
    ok(n + " : mêmes images", max(e) < .05, (e, "différentes entre elles", len({u.tobytes() for u in a})))
    V = {int(l.split()[2]): l.split(" ", 3)[3] for l in x.stdout.splitlines() if l.startswith(f"VU {n} ")}; m = {q: (R[n][1][q], V.get(q)) for q in F if str([o for o in eval(V.get(q, "[]")) if o in R[n][1][q] or len(o) == 1]) != str([o for o in R[n][1][q]])}
    ok(n + " : mêmes calques dans la vue", not m, m)
# le fichier rouvert avec le kit : la main revient à la timeline
if "entree_sortie" in R:
    bpy.ops.wm.open_mainfile(filepath=R["entree_sortie"][0]); s = bpy.context.scene; O = s.objects; ok("rouvert avec le kit : plus de pilote", not any(tl_natif.MARK in o or o.animation_data and len(o.animation_data.drivers) for o in O)); ok("rouvert : durée et sélection", T.span_of(O["a"], s) == (10, 20) and O["a"].select_get(), [o.name for o in O if o.select_get()])
    s.frame_set(5); x_ = O["a"].hide_render; s.frame_set(15); ok("rouvert : la timeline cache et montre", x_ and not O["a"].hide_render); O["a"].ak_visible = False; ok("rouvert : l'œil", O["a"].hide_render); O["a"].ak_visible = True
print("FIN")
