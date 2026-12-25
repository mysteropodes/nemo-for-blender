# Modes de fusion et calques d'effets dans le fichier enregistré : rendu juste dans un Blender nu, et rien ne reste avec le kit
import sys, os, subprocess, time; sys.path.insert(0, os.environ["AK_TESTS"])
import numpy as np
from commun import *
from bl_ext.user_default.nemo_kit import comp, fusion, fusion_ordre, fx, fx_comp, index, layers, precomp
A = bpy.ops.nemo_kit.add_layer; D = OUT + "/fusion_f"; os.makedirs(D + "/vide", exist_ok=True)
def calque(q, k, x=0, y=0): A(kind="SOLID", color=q); o = bpy.context.object; o.scale = (k, k, 1); o.location.x, o.location.y = x, y; return o
def seul(*L):
    for x in sc.objects: x.select_set(x in L)
    bpy.context.view_layer.objects.active = L[0]
def monte(q):
    global sc
    if not bpy.context.scene.get("ak_compo"): compo(color=(0, 0, 0))
    else: bpy.ops.nemo_kit.comp_new("EXEC_DEFAULT", preset="CUSTOM", width=480, height=270, fps=25, seconds=2, color=(0, 0, 0), mode="2D")
    sc = bpy.context.scene; sc.eevee.taa_render_samples = 8; comp.set_background(sc, (.1, .1, .2)); a = calque((.2, .5, .8), 1); b = calque((.6, .3, .1), .5, -1); b.active_material.ak_mode = q
    b.keyframe_insert("location", frame=1); b.location.x = 1.5; b.keyframe_insert("location", frame=20); c = calque((.9, .8, .1), .25, .5, .6); A(kind="ADJUST"); e = bpy.context.object; bpy.ops.nemo_kit.fx_add(kind="invert"); d = calque((.3, .9, .4), .2, -.8, -.6)
    d.active_material.ak_mode = "SCREEN"; layers.sync_stack(sc); bpy.context.view_layer.update(); return sc.name
def etat(): return sorted(s.name for s in bpy.data.scenes), sorted(g.name for g in bpy.data.node_groups if g.name.startswith("Nemo Kit – tr")), [(s.name, s.compositing_node_group.name if s.compositing_node_group else None, s.render.use_compositing, fusion_ordre.PACKED in s) for s in bpy.data.scenes], len(bpy.data.cameras), len(bpy.data.objects)
def lit(p): i = bpy.data.images.load(p, check_existing=False); i.colorspace_settings.name = "Non-Color"; w, h = i.size; q = np.empty(w * h * 4, np.float32); i.pixels.foreach_get(q); bpy.data.images.remove(i); return q.reshape(h, w, 4)[..., :3] * 255
def image(n, f, p): s = bpy.data.scenes[n]; s.frame_set(f); s.render.filepath = p; bpy.ops.render.render(write_still=True, scene=n)
F = (1, 12, 20); noms = [monte("DIFFERENCE"), monte("OVERLAY")]
o = next(o for o in sc.objects if o.type == "MESH" and "ak_adjust" not in o and o.scale.x == .5); index.key(o, 1, 1); index.key(o, 12, 4); sc.frame_set(12); sc.frame_set(1); ok("l'ordre change en route", index.used(sc))
for n in noms:
    bpy.context.window.scene = bpy.data.scenes[n]
    for f in F: image(n, f, f"{D}/kit_{n}_{f}.png")
s = bpy.data.scenes[noms[1]]; s.frame_set(1); s.frame_start, s.frame_end, s.render.filepath = 1, 20, D + "/anim_####"; bpy.ops.render.render(animation=True, scene=s.name); s.frame_start, s.frame_end = 0, 49
for f in F: d = np.abs(lit(f"{D}/kit_{s.name}_{f}.png") - lit(f"{D}/anim_{f:04d}.png")).max(); ok(f"rendu de l'animation, l'ordre change : image {f}", d <= 1.01, float(d))
s = bpy.data.scenes[noms[0]]; bpy.context.window.scene = s; av = etat(); p = D + "/f.blend"
t0 = time.time(); bpy.ops.wm.save_as_mainfile(filepath=p); t1 = time.time() - t0; ok("après l'enregistrement : rien ne reste", etat() == av, (av, etat()))
bpy.ops.wm.save_mainfile(); ok("deux fois de suite : pareil", etat() == av); ok("le projet n'est pas marqué modifié", not bpy.data.is_dirty)
nu = f"""import bpy
bpy.ops.wm.open_mainfile(filepath={p!r}, use_scripts=False)
for n in {noms!r}:
    s = bpy.data.scenes[n]; bpy.context.window.scene = s
    for f in {F!r}: s.frame_set(f); s.render.filepath = {D!r} + f"/nu_{{n}}_{{f}}.png"; bpy.ops.render.render(write_still=True, scene=n)
print("FAIT", flush=True)
"""
open(D + "/nu.py", "w").write(nu); env = {k: q for k, q in os.environ.items() if not k.startswith(("AK_", "BLENDER_USER"))}; env["BLENDER_USER_RESOURCES"] = D + "/vide"
x = subprocess.run([bpy.app.binary_path, "--background", "--factory-startup", "--python", D + "/nu.py"], env=env, stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=120 * 2 * float(os.environ.get("LENT", 1))); fait = "FAIT" in x.stdout and "Traceback" not in x.stdout + x.stderr
ok("Blender nu : rend", fait, "" if fait else (x.returncode, (x.stdout + x.stderr)[-400:]))             # scripts interdits exprès : Blender signale le lecteur bloqué, ce n'est pas un échec
for n in noms:
    for f in F: d = np.abs(lit(f"{D}/kit_{n}_{f}.png") - lit(f"{D}/nu_{n}_{f}.png")).max(); ok(f"sans le kit, {n} image {f}", d <= 1.01, float(d))
bpy.ops.wm.open_mainfile(filepath=p); ok("rouvert avec le kit : rien ne reste", etat()[0] == av[0] and not etat()[1] and etat()[2] == av[2], (av, etat()))
for n in noms: image(n, 12, D + "/re.png"); d = np.abs(lit(D + "/re.png") - lit(f"{D}/kit_{n}_12.png")).max(); ok(f"rouvert : même rendu, {n}", d <= 1.01, float(d))
sc = bpy.data.scenes[noms[0]]; bpy.context.window.scene = sc
for o in sc.objects:
    for m in (q.material for q in o.material_slots):
        if m and m.ak_mode != "NORMAL": m.ak_mode = "NORMAL"
    if "ak_adjust" in o: o["ak_vis"] = o.get("ak_vis", 1)
print("PREVU " + os.path.join("interdit", "f.blend"))      # Windows l'écrit avec sa propre barre
try: bpy.ops.wm.save_as_mainfile(filepath=D + "/interdit/f.blend")
except RuntimeError as e: print("échec attendu", str(e).strip()[-90:])
ok("enregistrement raté : rien ne reste", not [q for q in bpy.data.scenes if fusion_ordre.PACKED in q or q.name.startswith(fusion.TEMP)])
print("TEMPS enregistrer", round(t1, 3)); print("FIN")
