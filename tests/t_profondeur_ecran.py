"""Le flou de profondeur dans la vue : l'aperçu en mémoire donne la même image que le rendu, la vue la montre au repos, et une force changée la refait"""
import os, sys, time; sys.path.insert(0, os.path.dirname(__file__))
from ecran import *
import numpy as np
from bl_ext.user_default.nemo_kit import apercu_cles as AC, apercu_garde as AG, apercu_image as AI, apercu_objectif as AO, profondeur as P
D, N, C = bpy.data, bpy.ops.nemo_kit, {}
def solide(nom, c, z, k):
    with vue(): N.add_layer(kind="SOLID", color=c); o = bpy.context.object; o.name = nom; T.pick(bpy.context, [o]); N.layer_3d()
    o.location.z = z; o.scale = k, k, 1; return o
def monte():
    AG.reglages().apercu = True; AG.REPOS = 1e9
    with vue(): N.comp_settings("EXEC_DEFAULT", preset="CUSTOM", width=640, height=360, fps=25, seconds=.08, color=(0, 0, 0), mode="3D")
    solide("Fond", (.8, .5, .2), -2, .9); solide("Devant", (.1, .4, .9), 1, .25); s = S(); s.eevee.taa_samples = 8
    with vue(): N.profondeur(do="HERE")
    P.camera(s).data.ak_flou = 6
def rendu():
    s = S(); s.eevee.taa_render_samples = 32; s.render.resolution_percentage = 50; s.render.filepath = OUT + "/pe.png"; s.render.image_settings.media_type = "IMAGE"; s.render.image_settings.file_format = "PNG"; bpy.ops.render.render(write_still=True); s.render.resolution_percentage = 100
    i = D.images.load(OUT + "/pe.png", check_existing=False); i.colorspace_settings.name = "Non-Color"; a = np.empty(320 * 180 * 4, np.float32); i.pixels.foreach_get(a); C["rendu"] = a.reshape(180, 320, 4)
def lue(t): b = t.read(); b.dimensions = t.width * t.height * 4; return np.array(b, dtype=np.float32).reshape(t.height, t.width, 4)
def compare():
    s = S(); at = AI.place(s); dg = at[0].view_layer.depsgraph; c = s.camera.evaluated_get(dg); m = c.calc_matrix_camera(dg, x=320, y=180); ok("la vue sait qu'il y a un flou", AO.voulu(s))
    if not AI.possible(): return ATTENDS
    import contextlib; t = AI._dessine(s, at, 8, (320, 180), c.matrix_world.normalized().inverted(), m, contextlib.nullcontext()); a = lue(t.texture_color); a = a / 255 if a.max() > 2 else a; d = np.abs(a[..., :3] - C["rendu"][..., :3]).max(2)
    ok("la même image que le rendu", d.mean() < .012 and np.percentile(d, 99) < .12, (round(float(d.mean()), 4), round(float(np.percentile(d, 99)), 3)))
    q = lambda b: int(np.abs(np.diff(b[90, 60:260, 2])).max() * 255); g = lambda b: int(np.abs(np.diff(b[90, :40, 0])).max() * 255); ok("net au point, flou derrière", q(a) > 3 * g(a), (q(a), g(a), q(C["rendu"]), g(C["rendu"])))
def demarre(): AG.REPOS = .2; C["t"] = time.time()
def garde():
    if AG.gardee(S()) is None and time.time() - C["t"] < 60: return ATTENDS
    C["cle"] = AC.derniere(S())[S().frame_current] if AG.gardee(S()) else None; ok("l'image se garde au repos", C["cle"] is not None, AG._vie["faute"]); AG.REPOS = 1e9
def change(): P.camera(S()).data.ak_flou = 2; C["t"] = time.time()
def refaite():
    k = AC.derniere(S())
    if (k is None or k.get(S().frame_current) == C["cle"]) and time.time() - C["t"] < 15: AG.plan(S(), .05); return ATTENDS
    ok("une autre force : l'image gardée ne sert plus", bool(k) and k.get(S().frame_current) != C["cle"])
def fondu():
    with vue(): N.set_mode(mode="MULTIPLY")
    ok("avec un mode de fusion, la vue garde ses modes", not AO.voulu(S()) and P.actif(S()))
deroule([monte, rien, rien, rendu, rien, rien, compare, demarre, garde, change, refaite, fondu])
