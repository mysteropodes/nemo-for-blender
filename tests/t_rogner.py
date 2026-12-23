"""Rogner la compo à ses calques : clés et sons reculent du même nombre d'images, une seule fois."""
import bpy, os, wave
from bl_ext.user_default.nemo_kit import footage, remap, units
D = os.environ["AK_OUT"]; ok = lambda n, c, d="": print("RESULTAT", "ok   " if c else "ECHEC", n, "" if c else d)
f = wave.open(D + "/rogne.wav", "wb"); f.setnchannels(1); f.setsampwidth(2); f.setframerate(8000); f.writeframes(b"\0\0" * 16000); f.close()
bpy.ops.nemo_kit.comp_new(preset="16_9", fps=25, seconds=4, comp_name="E", color=(0, 0, 0)); sc = bpy.context.scene; t = units.T()
bpy.ops.nemo_kit.add_layer(kind="RECT"); a = bpy.context.object
for x, i in ((0, 20), (1, 40)): a.location.x = x; a.keyframe_insert("location", index=0, frame=i)
s = footage.add_sound(bpy.context, D + "/rogne.wav") or bpy.context.object; ok("un son est posé", "ak_son" in s, s.name)
remap.place(s, 20)
for o in (a, s): o.ak_duree = True; t.set_span(o, 20, 45)
print("AVANT", [(o.name, t.span_of(o, sc), o.ak_duree) for o in sc.objects], sc.frame_start)
debut = s["ak_start"]; d = sc.frame_start - 20
bpy.ops.nemo_kit.comps(do="TIME")
ok("la compo commence au premier calque", t.span_of(a, sc)[0] == sc.frame_start, t.span_of(a, sc)); ok("clés décalées", [k.co.x for k in t.curves_for(a, "location")[0].keyframe_points] == [20 + d, 40 + d], [k.co.x for k in t.curves_for(a, "location")[0].keyframe_points]); ok("le son recule une seule fois", s["ak_start"] == debut + d, (debut, d, s["ak_start"]))
print("FIN")
