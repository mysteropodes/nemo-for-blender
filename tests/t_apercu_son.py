"""Le son de l'aperçu, monté sans être joué : la bonne place, le bon niveau, le niveau animé, la bande coupée, et l'horloge"""
import os, sys, time, wave; sys.path.insert(0, os.path.dirname(__file__))
import bpy, numpy as np
from bl_ext.user_default.nemo_kit import apercu_son as SON, footage, sound
from bl_ext.user_default.nemo_kit.units import T
OUT = os.environ.get("AK_OUT") or bpy.app.tempdir
def ok(n, c, i=""): print("RESULTAT", "ok " if c else "ECHEC", n, i, flush=True)
P = os.path.join(OUT, "rampe.wav"); os.makedirs(OUT, exist_ok=True)
with wave.open(P, "wb") as w: w.setnchannels(1); w.setsampwidth(2); w.setframerate(48000); w.writeframes((np.concatenate([np.full(48000, v) for v in (.1, .2, .3, .4)]) * 32767).astype("<i2").tobytes())
bpy.ops.nemo_kit.comp_new("EXEC_DEFAULT"); s = bpy.context.scene; bpy.ops.nemo_kit.comp_settings(preset="CUSTOM", width=640, height=360, fps=25, seconds=4, color=(0, 0, 0), mode="2D"); s.frame_set(0)
o = footage.add_sound(bpy.context, P); bpy.context.view_layer.update()
print("INFO", s.use_audio, [(x.name, x.type, x.mute, x.sound and x.sound.factory, x.sound.evaluated_get(bpy.context.evaluated_depsgraph_get()).factory, x.left_handle, x.right_handle) for x in s.sequence_editor.strips_all], flush=True)
def niveaux(a, b):
    p = SON.monte(s, a, b)
    if p is None: return None
    d = p.data(); print("INFO", a, b, d.shape, p.specs, [(x.name, x.left_handle, x.right_handle, x.content_start, x.volume) for x in s.sequence_editor.strips_all], flush=True)
    n = p.specs[0] / 25; return [round(float(np.abs(d[int((f + .5) * n), :]).max()), 3) if int((f + .5) * n) < len(d) else 0 for f in range(b - a + 1)]
près = lambda x, y: abs(x - y * .7071) < .012              # une seule voie au milieu : 3 dB de moins de chaque côté, comme dans la lecture de Blender
V = niveaux(0, 99); C0 = V and (V[12], V[37], V[62], V[87]); ok("toute la compo", V and all(map(près, C0, (.1, .2, .3, .4))), C0)
V = niveaux(50, 74); ok("la zone seule", V and près(V[0], .3) and près(V[23], .3), V and V[::6])
o["ak_db"] = -6.0; bpy.context.view_layer.update(); V = niveaux(0, 99); ok("le niveau", V and près(V[37], .2 * 10 ** (-6 / 20)), V and V[37])
for f, v in ((0, 0.0), (99, -40.0)): o["ak_db"] = v; o.keyframe_insert('["ak_db"]', frame=f)
for c in T().curves_of(o): 
    for k in c.keyframe_points: k.interpolation = "LINEAR"
V = niveaux(0, 99); ok("le niveau animé", V and près(V[1], .1) and V[90] < .3 * 10 ** (-30 / 20), V and (V[1], V[50], V[90]))
o.ak_visible = False; sound.settle(s); bpy.context.view_layer.update(); V = niveaux(0, 99); ok("coupé", V is None or max(V) < .002, V and max(V))
o.ak_visible = True; sound.settle(s); s.use_audio = False; ok("son de la compo coupé", SON.monte(s, 0, 9) is None); s.use_audio = True
H = [100.0]; SON.time = type("Temps", (), {"perf_counter": staticmethod(lambda: H[0])}); SON.FORT[0] = 0.0         # une heure à nous : le verdict ne dépend pas de la machine
class Faux:
    status = True
    @property
    def position(self): return int((H[0] - 100) / .0213) * .0213 % 1.0      # le son avance par paquets
    def stop(self): pass
h = SON.Horloge(s, 0, 24, 0); h.stop(); h.main = Faux(); E, vus = [], []
for i in range(550):
    f = h.image(); vus.append(f); r = (H[0] - 100) * 25 % 25; E.append((f + .5 - r + 12.5) % 25 - 12.5); H[0] += .004
D = [(b - a) % 25 for a, b in zip(vus, vus[1:])]; ok("l'horloge suit le son sans sauter ni reculer", max(D) <= 1 and max(map(abs, E)) < 1.3, (max(D), round(max(map(abs, E)), 2)))
h.stop(); H[0] = 200.0; h = SON.Horloge(s, 0, 24, 10); h.stop(); V = []
for i in range(50): V.append(h.image()); H[0] += .04
ok("sans sortie son, la boucle tient l'heure", V == [(10 + i) % 25 for i in range(50)], V[:30])
print("FIN", flush=True)
