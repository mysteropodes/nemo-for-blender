"""Les fondus du son : ce qu'on entend dans l'aperçu et dans le fichier écrit, le passage d'un son à l'autre, la coupe, les dossiers, un projet sans fondu, et le projet lu sans l'extension"""
import os, sys, wave; sys.path.insert(0, os.path.dirname(__file__))
import bpy, numpy as np
from bl_ext.user_default.nemo_kit import apercu_son, cadence, export, folders_ops, footage, fx, son_fondu, sound, sound_keys
from bl_ext.user_default.nemo_kit.units import T as T_
T = T_()
OUT = os.environ.get("AK_OUT") or bpy.app.tempdir
def ok(n, c, i=""): print("RESULTAT", "ok " if c else "ECHEC", n, i, flush=True)
os.makedirs(OUT, exist_ok=True); P = os.path.join(OUT, "plat.wav")
with wave.open(P, "wb") as w: w.setnchannels(1); w.setsampwidth(2); w.setframerate(48000); w.writeframes((np.full(48000 * 4, .5) * 32767).astype("<i2").tobytes())
bpy.ops.nemo_kit.comp_new("EXEC_DEFAULT"); s = bpy.context.scene; bpy.ops.nemo_kit.comp_settings(preset="CUSTOM", width=640, height=360, fps=25, seconds=8, color=(0, 0, 0), mode="2D"); s.frame_set(0)
def ajoute(f=0): s.frame_set(f); o = footage.add_sound(bpy.context, P); s.frame_set(0); return o
def pose(): sound.settle(s); bpy.context.view_layer.update()
def lu(a): return [round(float(np.abs(a[int(f * 1920) + 2]).max()) / .35355, 3) for f in range(len(a) // 1920)]
def apercu():
    pose(); p = apercu_son.monte(s, s.frame_start, s.frame_end); return lu(np.asarray(p.data())) if p else [0] * 200
def fichier(n="f"):
    pose(); export.mix(s, os.path.join(OUT, n), {"codec": "WAV"})
    with wave.open(os.path.join(OUT, n + ".wav")) as w: return lu(np.frombuffer(w.readframes(w.getnframes()), "<i2").reshape(-1, 2) / 32767)
def proches(V, W, e=.02):                                  # le son se mélange par petits paquets : à une image près
    return len(V) >= len(W) and all(min(W[max(0, i - 1):i + 2]) - e <= v <= max(W[max(0, i - 1):i + 2]) + e for i, v in enumerate(V[:len(W)]))
def onde(a, b, n, m): return [0 if not a <= f < b else (np.sin(np.pi / 2 * min(1, (f - a) / n)) if n else 1) * (np.sin(np.pi / 2 * min(1, (b - f) / m)) if m else 1) for f in range(190)]
def pilote(o): return next(d.driver.expression for d in s.animation_data.drivers if o["ak_sid"] in d.data_path)
o = ajoute(); x = lambda o=o: s.sequence_editor.strips_all[o["ak_sid"]]
AVANT = "pow(10,d/20) if d>-95.95 else 0"
# ---- sans fondu : rien ne change dans le projet
pose(); ok("sans fondu, le pilote est celui d'avant", pilote(o) == AVANT and "ak_fondu" not in x() and not {"ak_fondu_a", "ak_fondu_z"} & set(o.keys()), pilote(o))
V = apercu(); ok("sans fondu, le même son", proches(V, onde(0, 100, 0, 0)), V[::20]); ok("et dans le fichier", proches(fichier(), onde(0, 100, 0, 0)))
ok("écrire le son ne laisse rien dans la compo", s.animation_data.action is None)
# ---- début et fin
T.pick(bpy.context, [o]); bpy.ops.nemo_kit.sound_fade(do="IN", frames=20); bpy.ops.nemo_kit.sound_fade(do="OUT", frames=30); W = onde(0, 100, 20, 30)
V = apercu(); ok("fondus, dans l'aperçu", proches(V, W), (V[:22:4], V[68:100:6]))
s.frame_set(50); V = fichier(); ok("fondus, dans le fichier écrit", proches(V, W), (V[:22:4], V[68:100:6])); s.frame_set(0)
ok("rien ne reste après l'écriture", s.animation_data.action is None and len([d for d in s.animation_data.drivers if "volume" in d.data_path]) == 1)
def direct(f): s.frame_set(f); return x().evaluated_get(bpy.context.evaluated_depsgraph_get()).volume if hasattr(x(), "evaluated_get") else s.evaluated_get(bpy.context.evaluated_depsgraph_get()).sequence_editor.strips_all[o["ak_sid"]].volume
V = [round(direct(f), 3) for f in (0, 10, 20, 50, 85, 99)]; s.frame_set(0); ok("le volume que Blender joue lui-même", max(abs(v - W[f]) for v, f in zip(V, (0, 10, 20, 50, 85, 99))) < .002, V)
o["ak_db"] = -6.0206; o.update_tag(); V = apercu(); ok("le niveau compte toujours", proches(V, [v / 2 for v in W]), V[::25]); o["ak_db"] = 0.0
# ---- un niveau animé s'entend aussi dans le fichier
for f, v in ((0, 0.0), (99, -40.0)): o["ak_db"] = v; o.keyframe_insert(sound.PATH, frame=f)
V, U = apercu(), fichier(); ok("niveau animé et fondus : le fichier dit ce que dit l'aperçu", proches(U, V[:190], .03) and U[50] < .3, (V[::20], U[::20]))
bpy.ops.nemo_kit.sound_fade(do="NONE"); V, U = apercu(), fichier(); ok("niveau animé seul : pareil", proches(U, V[:190], .03) and U[95] < .02, (V[::20], U[::20]))
ok("sans fondu de nouveau, le pilote d'avant", pilote(o) == AVANT and "ak_fondu" not in x() and "ak_fondu_a" not in o)
o.animation_data_clear(); o["ak_db"] = 0.0
# ---- le calque raccourci, déplacé, coupé
o.ak_fondu_debut, o.ak_fondu_fin = 10, 10; T.set_span(o, 20, 59); ok("il suit les bords du calque", proches(apercu(), onde(20, 60, 10, 10)))
T.move_span(o, 15, True); V = apercu(); ok("et le calque déplacé", proches(V, onde(35, 75, 10, 10)), V[30:80:5])
s.frame_set(55); T.pick(bpy.context, [o]); bpy.ops.nemo_kit.layer_split(); s.frame_set(0); n = [q for q in s.objects if q.get("ak_son") and q != o][0]
V = apercu(); ok("coupé en deux, la coupe reste franche", proches(V, onde(35, 75, 10, 10)), ((o.ak_fondu_debut, o.ak_fondu_fin), (n.ak_fondu_debut, n.ak_fondu_fin)))
bpy.data.objects.remove(n); T.set_span(o, 0, 99); o["ak_start"] = 0.0
o.ak_fondu_debut = 500; ok("jamais plus long que le son", o.ak_fondu_debut == 100, o.ak_fondu_debut); o.ak_fondu_debut = 0; o.ak_fondu_fin = 0
# ---- d'un son à l'autre
p = ajoute(70); T.pick(bpy.context, [o, p]); r = bpy.ops.nemo_kit.sound_fade(do="CROSS"); ok("fondu enchaîné sur ce qui se recouvre", r == {"FINISHED"} and (o.ak_fondu_fin, p.ak_fondu_debut) == (30, 30), (o.ak_fondu_fin, p.ak_fondu_debut))
A, B = onde(0, 100, 0, 30), onde(70, 170, 30, 0); ok("à puissance égale", max(abs(a * a + b * b - 1) for a, b in zip(A[:170], B[:170])) < 1e-6)
V = apercu(); ok("les deux s'entendent", proches(V, [a + b for a, b in zip(A, B)], .03), V[60:110:5]); bpy.ops.nemo_kit.sound_fade(do="NONE")
T.set_span(o, 0, 79); T.set_span(p, 80, 169); T.pick(bpy.context, [o, p]); pose(); r = bpy.ops.nemo_kit.sound_fade(do="CROSS", frames=20)
ok("bout à bout, chacun est prolongé", r == {"FINISHED"} and T.span_of(o, s)[1] - T.span_of(p, s)[0] == 19 and o.ak_fondu_fin == p.ak_fondu_debut == 20, (T.span_of(o, s), T.span_of(p, s), o.ak_fondu_fin, p.ak_fondu_debut))
bpy.ops.nemo_kit.sound_fade(do="NONE"); T.set_span(o, 0, 49); T.set_span(p, 80, 169); pose(); r = bpy.ops.nemo_kit.sound_fade(do="CROSS"); ok("trop loin l'un de l'autre : rien ne bouge", r == {"CANCELLED"} and T.span_of(o, s) == (0, 49) and not son_fondu.a(o), r)
bpy.data.objects.remove(p); T.set_span(o, 0, 99); pose()
# ---- ceux qui écoutent ce son
o.ak_fondu_debut = 40; T.pick(bpy.context, [o]); m, _k = sound_keys.convert(bpy.context, [o], 0, False)
c = T.curves_of(m)[0]; ok("l'audio en images clés suit le fondu", c.evaluate(10) < c.evaluate(60) * .6 and c.evaluate(60) > 1, (c.evaluate(10), c.evaluate(60)))
bpy.data.objects.remove(m)
bpy.ops.nemo_kit.add_layer(kind="RECT"); e = bpy.context.object; i = fx.add(bpy.context, e, "spectrum"); e[fx.prop(i, "carte") if hasattr(fx, "prop") else f"fx{i}_carte"] = o; fx.rebuild(e)
def ecoute(): return next((d for d in e.animation_data.drivers if "pow(" in d.driver.expression), None)
D = ecoute(); ok("l'effet Spectre suit le fondu", D and "sin(" in D.driver.expression and D.driver.is_valid, D and D.driver.expression)
o.ak_fondu_debut = 0; D = ecoute(); ok("et plus rien une fois retiré", D and "sin(" not in D.driver.expression and D.driver.is_valid, D and D.driver.expression); bpy.data.objects.remove(e)
# ---- cadence, enregistrement, sans l'extension
o.ak_fondu_debut, o.ak_fondu_fin = 25, 50; cadence.set_fps(s, 50); ok("à 50 images par seconde, la même durée", (o.ak_fondu_debut, o.ak_fondu_fin) == (50, 100), (o.ak_fondu_debut, o.ak_fondu_fin)); cadence.set_fps(s, 25)
pose(); F, sid, scn = os.path.join(OUT, "fondu.blend"), o["ak_sid"], s.name; bpy.ops.wm.save_as_mainfile(filepath=F)
import subprocess
r = subprocess.run([bpy.app.binary_path, "--background", "--factory-startup", "--enable-autoexec", F, "--python-expr", f"import bpy; s = bpy.data.scenes[{scn!r}]\nfor f in (0, 12, 25, 60, 75, 99): s.frame_set(f); print('VOLUME', f, round(s.evaluated_get(bpy.context.evaluated_depsgraph_get()).sequence_editor.strips_all[{sid!r}].volume, 3))"], capture_output=True, text=True, timeout=120)
V = [float(l.split()[2]) for l in r.stdout.splitlines() if l.startswith("VOLUME")]; W = onde(0, 100, 25, 50); ok("sans l'extension, le même fondu", len(V) == 6 and max(abs(v - W[f]) for v, f in zip(V, (0, 12, 25, 60, 75, 99))) < .002, (V, r.stderr[-200:]))
print("FIN", flush=True)
