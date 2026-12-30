"""Ce que partagent les essais des réglages exposés, une partie par Blender (AK_Q)"""
import os, sys, time, traceback; sys.path.insert(0, os.environ["AK_TESTS"])
import commun
from commun import *
import numpy as np
from bl_ext.user_default.nemo_kit import langue, comp, comp_layer as cl, comp_lien, comps, expose as ex, expose_habit as eh, folder_time as ft, folders, footage, fx, layers, precomp, comp_lu, source_text, temps_lecture, units
T = units.T(); C = bpy.context; D = bpy.data; O = D.objects
def essai(f):
    try: t = time.time(); f(); print("RESULTAT ok  duree", f.__name__, "%.1f s" % (time.time() - t), flush=True)
    except Exception: traceback.print_exc(); ok(f.__name__, False)
def va(s): C.window.scene = s; commun.sc = s; globals()["sc"] = s
def tri(s=None): s = s or C.scene; folders.settle(s); layers.sync_stack(s); cl.settle(s); T.refresh_visibility(s); C.view_layer.update()
def neuve(nom, w=480, h=270, n=50, fps=25, color=(0, 0, 0)):
    s = D.scenes.new(nom); comp.setup(s, w, h, fps, n / fps, color, "2D", 1); s.eevee.taa_render_samples = 8; va(s); return s
def vide():
    for s in list(D.scenes)[1:]: D.scenes.remove(s)
    va(D.scenes[0]); compo(); C.scene.name = "Hote"; C.scene.eevee.taa_render_samples = 8; C.scene.frame_start, C.scene.frame_end = 1, 50; return C.scene
def lay(k, name, color=(1, 1, 1), x=0, y=0, s=.2):
    bpy.ops.nemo_kit.add_layer(kind=k, color=color); o = C.object; o.name = name; o.ak_scale_free = True; o.scale = (s, s, 1); o.location.x, o.location.y = x, y; return o
def lin(o, path, *k, i=-1):
    for f, v in k:
        if i < 0: setattr(o, path, v) if not path.startswith("[") else o.__setitem__(path[2:-2], v)
        else: getattr(o, path)[i] = v
        o.keyframe_insert(path, index=i, frame=f)
    for fc in T.curves_of(o):
        for q in fc.keyframe_points: q.interpolation = "LINEAR"
def px(nom, f):
    tri(); s = C.scene; s.frame_set(f); T.refresh_visibility(s); im = s.render.image_settings; im.media_type = "IMAGE"; im.file_format = "PNG"; im.color_mode = "RGBA"
    s.render.filepath = os.path.join(OUT, "ex_" + nom + ".png"); bpy.ops.render.render(write_still=True)
    i = D.images.load(s.render.filepath, check_existing=False); i.colorspace_settings.name = "Non-Color"; a = np.empty(len(i.pixels), "f4"); i.pixels.foreach_get(a); a = np.round(a.reshape(i.size[1], i.size[0], 4) * 255); D.images.remove(i); return a
def ecart(a, b): d = np.abs(a - b).max(axis=2); return int(d.max()), int((d > 3).sum())
def membres(k, s=None): return {comp_lien.title(x): x for x in cl.every(cl.scan(s or C.scene, k))}
def rgb(o): return tuple(round(v, 3) for v in ex.raw(o, ex.COL)[:3])
def num(o, p, ax=""): v = ex.raw(o, p, ax); return round(v[0], 4) if isinstance(v, list) else round(v, 4)
def expo(s, *L, nom=""): e, why = ex.add(s, [(o, p, i) for o, p, i in L], nom); return e if not why else print("REFUS", why) or e
def met(k, e, v): eh.give(k, e, v); C.view_layer.update(); tri()
def lance(g, tous):
    AK_Q = os.environ.get("AK_Q") or os.environ.get("PARTIE")
    for f in ([g[q] for q in AK_Q.split(",")] if AK_Q else tous): essai(f)
