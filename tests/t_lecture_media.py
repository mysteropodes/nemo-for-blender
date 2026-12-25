"""Cadence et boucle d'une vidéo ou d'une suite d'images. La suite d'essai vaut 20, 40… 200 : la valeur d'un pixel dit quelle image se lit"""
import sys, os; sys.path.insert(0, os.environ["AK_TESTS"])
from commun import *
import numpy as np
from bl_ext.user_default.nemo_kit import comp, comp_layer as cl, footage, lecture_media as lm, precomp, remap, sound, temps_video as tv, track_points, units
from bl_ext.user_default.nemo_kit.fx_noeuds import image_node
T = units.T(); C, A, S = bpy.context, bpy.ops.nemo_kit, OUT + "/src/"; compo(); s = sc; s.eevee.taa_render_samples = 1
def suite():
    s.frame_set(1); A.import_footage(directory=S + "seq/", files=[{"name": "s_%04d.png" % i} for i in range(10, 20)], sequence=True); return C.object
def lu(*F, nom="lm", ou=None):
    out = []
    for f in F: out.append(round(rendu(f"{nom}_{f}", f)(240, 135)[0] / 20))
    return out
def dans(o): return image_node(o).id_data.animation_data.drivers[0].driver
o = suite(); fps = s.render.fps / s.render.fps_base; avant = dans(o).expression
ok("sans réglage : la même lecture qu'avant", avant == "a+min(max(floor((frame-z)*s*b/f*100/max(e,1)+.001),0),n-1)-frame-10001" and T.span_of(o, s) == (1, 10), (avant, T.span_of(o, s)))
A.lecture_media(cadence=fps / 2, tours=1); ok("deux fois plus lente : la barre suit", T.span_of(o, s) == (1, 20) and lu(1, 2, 3, 12, 20) == [1, 1, 2, 6, 10], (T.span_of(o, s), lu(1, 2, 3, 12, 20)))
A.lecture_media(cadence=fps, tours=3); v = lu(1, 10, 11, 25, 30); ok("lue trois fois", T.span_of(o, s) == (1, 30) and v == [1, 10, 1, 5, 10], (T.span_of(o, s), v)); ok("se calcule sans le droit aux scripts", dans(o).is_simple_expression and dans(o).is_valid)
s.frame_set(1); remap.shift([o], 4); T.set_span(o, 5, 34); ok("déplacée, elle recommence avec son calque", lu(5, 15, 16) == [1, 1, 2], lu(5, 15, 16)); remap.shift([o], -4); T.set_span(o, 3, 8); A.lecture_media(cadence=fps, tours=5); ok("une barre raccourcie à la main reste", T.span_of(o, s) == (3, 8), T.span_of(o, s))
A.lecture_media(cadence=fps, tours=1); ok("revenue à une lecture : comme au départ", dans(o).expression == avant); T.set_span(o, 1, 10); ok("23,976 veut dire 24000/1001", A.lecture_media(cadence=23.976) == {"FINISHED"} and abs(o["ak_fps"] - 24000 / 1001) < 1e-6, o["ak_fps"])
A.lecture_media(cadence=fps, tours=2); t = track_points.table(o, s); ok("le suivi lit les bonnes images", (t[1], t[10], t[11], t[20]) == (1, 10, 1, 10), t)
# remappée : ses clés décident
remap.on(o, s); k = o["ak_fps"]; ok("remappée : les clés vont au bout des deux lectures", abs(T.curves_for(o, tv.PATH)[0].keyframe_points[-1].co.y - 20 / fps) < 1e-4); w = lu(1, 11, 15); ok("et l'image est la même", w == [1, 1, 5], w); ok("la cadence ne bouge plus", A.lecture_media(cadence=5, tours=9) == {"CANCELLED"} and o["ak_fps"] == k and o["ak_tours"] == 2); remap.off(o, s)
# dans une compo posée
B = s; F = bpy.data.scenes.new("Film"); comp.setup(F, 480, 270, fps, 2, (0, 0, 0), "2D", 1); F.eevee.taa_render_samples = 1; C.window.scene = F; q = cl.place(C, B, frame=5 + B.frame_start); cl.settle(F); import commun; commun.sc = F; v = lu(6, 15, 16, 20, nom="lm_film"); commun.sc = s; ok("une compo posée la répète aussi", v == [1, 10, 1, 5], v); C.window.scene = B
# son
sound.give(o, S + "son.wav", 1); sound.settle(s); ok("à sa vitesse, on l'entend", not sound.hushed(s, [o])); A.lecture_media(cadence=fps / 2, tours=1); ok("à une autre, le son se tait", sound.hushed(s, [o])); A.lecture_media(cadence=fps, tours=1); ok("et il revient", not sound.hushed(s, [o]))
A.lecture_media(cadence=fps / 2, tours=4); footage.swap(o, S + "film.mp4", s); ok("média remplacé : sa propre cadence", "ak_tours" not in o and abs(o["ak_fps"] - 25) < .01 and "fmod" not in dans(o).expression, (o["ak_fps"], dans(o).expression))
s.frame_set(1); T.set_span(o, 1, 250); A.lecture_media(cadence=50, tours=2); ok("une vidéo aussi", T.span_of(o, s) == (1, round(50 * fps / 50 * 2)), T.span_of(o, s)); bpy.data.objects.remove(o)
# vidéo montrée dans une forme : le média est caché, la forme se règle à sa place
o = suite(); A.add_layer(kind="ELLIPSE", color=(1, 0, 0)); e = C.object; o.select_set(True); r = A.matte(); T.give_span(e, s); T.set_span(e, 1, 10); [x.select_set(x == e) for x in C.view_layer.objects]; C.view_layer.objects.active = e
A.lecture_media(cadence=fps / 2, tours=1); v = lu(1, 3, 20); ok("dans une forme : sa barre et son image suivent", tv.source(e) == o and T.span_of(e, s) == (1, 20) and v == [1, 2, 10], (r, T.span_of(e, s), v)); bpy.data.objects.remove(o)
A.add_layer(kind="ELLIPSE", color=(1, 0, 0)); ok("rien à régler sur une forme", not A.lecture_media.poll())
print("FIN")
