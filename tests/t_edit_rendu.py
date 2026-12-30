"""Le mode Edit au rendu : chaque transition entre deux montages d'une compo, le son du plan, l'enregistrement, et les noms gardés"""
import math, os, struct, subprocess, sys, wave
sys.path.append(os.path.dirname(os.path.abspath(__file__)))
from commun import *
from bl_ext.user_default.nemo_kit import edit_clips as ec, edit_film, edit_fondu as ef, edit_place as pl, edit_range as er, edit_plan
C = bpy.context


def image(n, c):
    p = os.path.join(OUT, n + ".png")
    i = bpy.data.images.new(n, 160, 90); i.generated_color = c; i.filepath_raw, i.file_format = p, "PNG"; i.save(); bpy.data.images.remove(i)
    return bpy.data.images.load(p)


compo(160, 90)
a = C.scene; a.name = "Un"; a[ec.MONTAGE] = 1
rouge, vert = image("rouge", (1, 0, 0, 1)), image("vert", (0, 1, 0, 1))
with ef.geste(C, a): ec.pose(C, rouge, a.frame_start, 1)
b = ec.nouveau(a, "Deux"); C.window.scene = b
with ef.geste(C, b): ec.pose(C, vert, b.frame_start, 1)
A, B = er.montage(a, 50, 90), er.montage(b, 700, 90)
p = er.mesure(); z = p.englober([A, B], set()); l = p.relier(A["id"], B["id"])
q = os.path.join(OUT, "ton.wav")
with wave.open(q, "wb") as w:
    w.setnchannels(1); w.setsampwidth(2); w.setframerate(8000); w.writeframes(b"".join(struct.pack("<h", int(9000 * math.sin(i * .3))) for i in range(16000)))
er.carte(bpy.data.sounds.load(q), z["x"] + 60, z["y"] + z["h"] - 60)
er.ecris(); edit_film.accorde()
f = edit_film.scene_de(z)
ok("le film est une compo de deux montages et un son", [c.genre for c in ec.lis(f).clips].count("COMP") == 2 and any(c.son for c in ec.lis(f).clips), [(c.nom, c.genre) for c in ec.lis(f).clips])
n = len(bpy.data.scenes)
edit_film.accorde(); ok("rien ne se refait quand rien n'a changé", len(bpy.data.scenes) == n and edit_film.accorde() in (None, [], {}))
C.window.scene = f; sc = f
import commun; commun.sc = f; f.eevee.taa_render_samples = 1
deux = next(c for c in ec.lis(f).clips if c.nom.startswith("Deux") or c.genre == "COMP" and c.a > f.frame_start)
d = deux.a
def part(nom, i):
    """La part de rouge et de vert dans l'image"""
    x = rendu(nom, i); P = [x(u, v) for u in range(4, 160, 8) for v in range(4, 90, 8)]
    return sum(q[0] for q in P) / len(P) / 255, sum(q[1] for q in P) / len(P) / 255
r = part("avant", d - 3); ok("avant la transition : le premier montage", r[0] > .95 and r[1] < .05, r)
for k in edit_plan.TRANS:
    l["k"] = k; er.ecris(); edit_film.accorde()
    d = next(c.a for c in ec.lis(f).clips if c.genre == "COMP" and c.a > f.frame_start)
    r = part("t_" + k, d + 12)
    ok("au milieu, " + k, r[0] < .05 and r[1] > .95 if k == "coupe" else .15 < r[0] < .85 and .15 < r[1] < .85, r)
r = part("apres", d + 40); ok("après : le second montage", r[1] > .95 and r[0] < .05, r)
S = [s for s in f.sequence_editor.strips] if f.sequence_editor else []
ok("le son du plan est dans la compo du film", any(s.type == "SOUND" for s in S), [s.type for s in S])
nom = f.name; avant = repr(er.lis())
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT, "edit.blend")); bpy.ops.wm.open_mainfile(filepath=os.path.join(OUT, "edit.blend"))
er.oublie(); ok("le plan revient après l'enregistrement", repr(er.lis()) == avant and edit_film.scene_de(er.lis()["zones"][0]) == bpy.data.scenes[nom], er.lis())
n, i = d + 12, os.path.join(OUT, "sans")
code = f"import bpy; s = bpy.data.scenes[{nom!r}]; bpy.context.window.scene = s; s.frame_set({n}); s.render.filepath = {i + '.png'!r}; bpy.ops.render.render(write_still=True)"
r = subprocess.run([bpy.app.binary_path, "--background", "--factory-startup", "--enable-autoexec", os.path.join(OUT, "edit.blend"), "--python-expr", code], capture_output=True, text=True, timeout=120)
def pixels(p):
    x = bpy.data.images.load(p, check_existing=False); x.colorspace_settings.name = "Non-Color"; return list(x.pixels)
P, Q = (pixels(os.path.join(OUT, q + ".png")) for q in ("t_pousse", "sans"))
ok("sans l'extension, la même image", len(P) == len(Q) and max(abs(u - v) for u, v in zip(P, Q)) < .02, r.stderr[-300:])
print("FIN"); sys.stdout.flush(); os._exit(0)
