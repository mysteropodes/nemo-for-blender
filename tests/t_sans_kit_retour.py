"""Aller-retour : un projet du kit, retouché et enregistré dans un Blender nu, revient dans le kit entier. Et ce que le kit ajoute au fichier n'y reste jamais"""
import os, sys, subprocess, json, time; sys.path.insert(0, os.environ["AK_TESTS"])
from commun import *
import numpy as np
from bl_ext.user_default.nemo_kit import fusion, fusion_ordre, sans_kit, exprs, expr_commandes, source_text, lecteur
import sans_kit_cas as K
D = OUT + "/retour"; os.makedirs(D + "/vide", exist_ok=True)
def image(p): i = bpy.data.images.load(p, check_existing=False); i.colorspace_settings.name = "Non-Color"; v = np.empty(len(i.pixels), np.float32); i.pixels.foreach_get(v); bpy.data.images.remove(i); return v.reshape(-1, 4)[:, :3]
def rend(p): s = bpy.context.scene; s.frame_set(24); s.render.image_settings.file_format = "PNG"; s.render.filepath = p; bpy.ops.render.render(write_still=True); return image(p)
def restes(): return [t.name for t in bpy.data.texts if t.name.startswith(sans_kit.TEXT)] + [s.name for s in bpy.data.scenes if s.name.startswith(fusion.TEMP) or {lecteur.FLAG, lecteur.ROOT, fusion_ordre.PACKED, fusion_ordre.ASIDE} & set(s.keys()) or not all(l.use for l in s.view_layers)] + [m.name for m in bpy.data.materials if m.node_tree and any(n.name.startswith(sans_kit.NODE) for n in m.node_tree.nodes)] + [g.name for g in bpy.data.node_groups if g.name.startswith(fusion.TEMP)]
def etat():
    s = bpy.context.scene; M = {q.material for o in s.objects for q in o.material_slots if q.material and not o.name.startswith('Ajout')}; return {"modes": sorted((m.name, m.ak_mode) for m in M if fusion_ordre.KEY in m), "expressions": sorted((o.name, k, str(o[k])) for o in s.objects for k in o.keys() if "expr" in k), "noeuds": sorted((m.name, len(m.node_tree.nodes), len(m.node_tree.links)) for m in M if m.node_tree), "calques": len([o for o in s.objects if not o.name.startswith("Ajout")]), "arbre": s.compositing_node_group.name if s.compositing_node_group else None, "actif": s.render.use_compositing, "textes": [t.name for t in bpy.data.texts]}
NU = """import bpy, sys
d, n = sys.argv[-2:]
bpy.ops.wm.open_mainfile(filepath=f"{d}/{n}.blend", use_scripts=False); s = bpy.context.scene; print("AVERTIT", bpy.app.autoexec_fail)
o = next(o for o in s.objects if o.name in ("eMULTIPLY", "a")); o.location.x += .5; o.location.y += .2
bpy.ops.mesh.primitive_plane_add(size=1.2, location=(0, -.4, max(q.matrix_world.translation.z for q in s.objects if q.type != "CAMERA") + .05)); q = bpy.context.object; q.name = "Ajout"
m = bpy.data.materials.new("Ajout"); m.use_nodes = True; t = m.node_tree; t.nodes.clear(); e = t.nodes.new("ShaderNodeEmission"); e.inputs[0].default_value = (1, 0, 0, 1); t.links.new(e.outputs[0], t.nodes.new("ShaderNodeOutputMaterial").inputs[0]); q.data.materials.append(m)
s.frame_set(24); s.render.filepath = f"{d}/{n}_nu.png"; bpy.ops.render.render(write_still=True)
a, b = s.frame_start, s.frame_end; s.frame_start = s.frame_end = 24; s.render.filepath = f"{d}/{n}_anim_"; bpy.ops.render.render(animation=True); s.frame_start, s.frame_end = a, b
bpy.ops.wm.save_as_mainfile(filepath=f"{d}/{n}_nu.blend")
"""
open(D + "/nu.py", "w").write(NU)
env = {k: q for k, q in os.environ.items() if not k.startswith(("AK_", "BLENDER_USER"))}; env["BLENDER_USER_RESOURCES"] = D + "/vide"
K.CAS["melange"] = lambda: (K.CAS["modes"](), K.CAS["texte_cles"](), print("EXPR", expr_commandes.put(K.lay("RECT", "x", s=.1), "location", "wiggle(2, 60)")))
for n in ("melange", "modes_et_effets_haut", "effets_au_milieu", "ordre_anime"):
    bpy.ops.wm.read_homefile(); K.monte(n); bpy.context.scene.render.image_settings.media_type = "IMAGE"; vu = rend(f"{D}/{n}_kit.png"); avant = etat(); t = time.time(); bpy.ops.wm.save_as_mainfile(filepath=f"{D}/{n}.blend", copy=True); print(n, round(time.time() - t, 2), "s", os.path.getsize(f"{D}/{n}.blend") // 1024, "ko")
    ok(n + " : rien ne reste après l'enregistrement", not restes() and etat() == avant, restes() or [(k, v, etat()[k]) for k, v in avant.items() if etat()[k] != v]); ok(n + " : même rendu après", np.abs(rend(f"{D}/{n}_kit2.png") - vu).max() < .01)
    x = subprocess.run([bpy.app.binary_path, "--background", "--factory-startup", "--python", D + "/nu.py", "--", D, n], env=env, stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=600); open(f"{D}/{n}.log", "w").write(x.stdout + x.stderr)
    if not os.path.exists(f"{D}/{n}_nu.png"): ok(n + " : Blender nu", False, (x.stdout + x.stderr)[-500:]); continue
    nu = image(f"{D}/{n}_nu.png"); ok(n + " : l'ajout et le déplacement se rendent sans le kit", np.abs(nu - vu).max(1).mean() > .01 and (np.abs(nu - (1, 0, 0)).max(1) < .02).mean() > .02 or "effets" in n and np.abs(nu - vu).max(1).mean() > .01, round(float(np.abs(nu - vu).max(1).mean()), 3))
    ok(n + " : le rendu d'animation aussi", np.abs(image(f"{D}/{n}_anim_0024.png") - nu).max() < .01)
    bpy.ops.wm.open_mainfile(filepath=f"{D}/{n}_nu.blend"); K.S().render.image_settings.media_type = "IMAGE"; q = etat(); ok(n + " : le kit retrouve tout", not restes() and q == avant, restes() or [(k, v, q[k]) for k, v in avant.items() if q[k] != v]); d = np.abs(rend(f"{D}/{n}_re.png") - nu); ok(n + " : même rendu avec le kit que sans", d.max(1).mean() * 255 < .5, round(float(d.max(1).mean() * 255), 2)); ok(n + " : aucun avertissement avec le kit", not bpy.app.autoexec_fail or bpy.app.autoexec_fail_message.find(sans_kit.TEXT) < 0, bpy.app.autoexec_fail_message)
print("FIN")
