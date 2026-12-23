"""Étape 2 : dans un Blender nu avec sa fenêtre. Ouvre chaque fichier comme quelqu'un le ferait, et mesure la vue, la lecture et le rendu.
SCRIPTS=1 : comme après « Autoriser l'exécution »."""
import bpy, os, sys, time, json, traceback
from bpy_extras.view3d_utils import location_3d_to_region_2d as vers
import numpy as np
D, L, F = os.environ["AK_SK"] + "/", os.environ["CAS"].split(","), (3, 24, 47); OUI = os.environ.get("SCRIPTS") == "1"; X = "oui" if OUI else "nu"; R = {}
W = lambda: bpy.context.window_manager.windows[0]
def coin():
    a = max((a for a in W().screen.areas if a.type == "VIEW_3D"), key=lambda a: a.width * a.height); return a, next(r for r in a.regions if r.type == "WINDOW")
def dessine(n):
    with bpy.context.temp_override(window=W()): bpy.ops.wm.redraw_timer(type="DRAW_WIN_SWAP", iterations=n)
def ouvre(n):
    bpy.ops.wm.open_mainfile(filepath=D + n + ".blend", use_scripts=OUI, load_ui=True)
def etat(n):
    s = W().scene; a, r = coin(); sp = a.spaces.active; R[n] = q = {"vue": sp.shading.type, "camera": sp.region_3d.view_perspective, "kit": hasattr(s, "ak_compo") or "nemo_kit" in str(list(bpy.context.preferences.addons.keys()))}
    bad = []
    for b in (bpy.data.objects, bpy.data.materials, bpy.data.node_groups, bpy.data.cameras, bpy.data.scenes, bpy.data.meshes, bpy.data.curves):
        for i in b:
            for h in (i, getattr(i, "node_tree", None)):
                for d in h.animation_data.drivers if h is not None and h.animation_data else ():
                    if d.driver.type == "SCRIPTED" and not d.driver.is_simple_expression: bad.append(d.driver.expression[:60])
                    if not d.driver.is_valid or not d.is_valid: bad.append("CASSÉ " + d.data_path)
    q["pilotes"] = bad[:3]; q["autoexec_fail"] = bpy.app.autoexec_fail; q["message"] = bpy.app.autoexec_fail_message
    sp.overlay.show_overlays = sp.show_gizmo = False
    for k in ('toolbar', 'tool_header', 'header', 'ui', 'hud'): setattr(sp, 'show_region_' + k, False)
    if not OUI and hasattr(W(), 'event_simulate'):              # « Continue Safely » : la touche Échap ferme l'avertissement
        for v in ('PRESS', 'RELEASE'): W().event_simulate(type='ESC', value=v, x=W().width // 2, y=W().height // 2)
    if not sp.region_3d.view_perspective == "CAMERA": sp.region_3d.view_perspective = "CAMERA"
def photo(n, f):
    s = W().scene; dessine(3); p = f"{D}{n}_{X}_ecran.png"
    with bpy.context.temp_override(window=W()): bpy.ops.screen.screenshot(filepath=p)
    i = bpy.data.images.load(p, check_existing=False); i.colorspace_settings.name = "Non-Color"; w_, h_ = i.size; v = np.empty(w_ * h_ * 4, np.float32); i.pixels.foreach_get(v); bpy.data.images.remove(i); v = v.reshape(h_, w_, 4)
    a, r = coin(); r3 = a.spaces.active.region_3d; c = s.camera; P = [vers(r, r3, c.matrix_world @ q) for q in c.data.view_frame(scene=s)]; x0, x1, y0, y1 = min(q.x for q in P), max(q.x for q in P), min(q.y for q in P), max(q.y for q in P)
    w, h, k = s.render.resolution_x, s.render.resolution_y, w_ / W().width; xs = ((r.x + x0 + (np.arange(w) + .5) / w * (x1 - x0)) * k).astype(int).clip(0, w_ - 1); ys = ((r.y + y0 + (np.arange(h) + .5) / h * (y1 - y0)) * k).astype(int).clip(0, h_ - 1)
    np.save(f"{D}{n}_{X}_vue_{f}.npy", v[np.ix_(ys, xs)][..., :3])
def va(f): W().scene.frame_set(f)
nb, FPS = [0, 0], []
def compte(*a): nb[0] += 1
def joue():
    s = W().scene; FPS.append(s.render.fps); s.render.fps = 240; bpy.app.handlers.frame_change_post.append(compte); a, r = coin()
    with bpy.context.temp_override(window=W(), area=a, region=r): bpy.ops.screen.animation_play()
    nb[:] = [0, time.time()]
def stop(n):
    d = time.time() - nb[1]; R[n]["ips"] = round(nb[0] / d, 1); W().scene.render.fps = FPS.pop(); a, r = coin()
    with bpy.context.temp_override(window=W(), area=a, region=r): bpy.ops.screen.animation_cancel(restore_frame=False)
    bpy.app.handlers.frame_change_post[:] = [f for f in bpy.app.handlers.frame_change_post if f is not compte]
def rend(n):
    s = W().scene
    for f in F: s.frame_set(f); s.render.filepath = f"{D}{n}_{X}_rendu_{f}.png"; bpy.ops.render.render(write_still=True, scene=s.name)
def retouche(n):
    """Quelqu'un déplace un calque, en ajoute un tout en haut, enregistre et rouvre : la vue doit encore montrer ce qui se rend"""
    s = W().scene; s.frame_set(24); o = next((o for o in s.objects if o.type == "MESH" and "ak_adjust" not in o and any("ak_fusion" in q.material for q in o.material_slots if q.material)), None) or next(o for o in s.objects if o.type == "MESH" and not {"ak_adjust", "ak_ecran"} & set(o.keys()))
    o.location.x += .4; o.location.y += .2; m = bpy.data.meshes.new("Ajout"); m.from_pydata([(-.5, -.3, 0), (.5, -.3, 0), (.5, .3, 0), (-.5, .3, 0)], [], [(0, 1, 2, 3)]); q = bpy.data.objects.new("Ajout", m); s.collection.objects.link(q); q.location = (0, -.7, max(o.matrix_world.translation.z for o in s.objects if o.type != "CAMERA") + .05)
    a = bpy.data.materials.new("Ajout"); a.use_nodes = True; t = a.node_tree; t.nodes.clear(); e = t.nodes.new("ShaderNodeEmission"); e.inputs[0].default_value = (1, 0, 0, 1); t.links.new(e.outputs[0], t.nodes.new("ShaderNodeOutputMaterial").inputs[0]); m.materials.append(a)
def garde(n):
    s = W().scene; s.render.filepath = f"{D}{n}_{X}_apres.png"; bpy.ops.render.render(write_still=True, scene=s.name)
    with bpy.context.temp_override(window=W()): bpy.ops.wm.save_as_mainfile(filepath=f"{D}{n}_{X}.blend")
rien = lambda: None
Q = []
for n in L:
    Q += [lambda n=n: ouvre(n), rien, rien, lambda n=n: etat(n), rien]
    for f in F: Q += [lambda f=f: va(f), *[rien] * (6 if OUI else 2), lambda n=n, f=f: photo(n, f)]
    if os.environ.get("JOUE", "1") == "1": Q += [joue, *[rien] * 6, lambda n=n: stop(n)]
    Q += [lambda n=n: rend(n)]
    if os.environ.get("RETOUCHE"): Q += [lambda n=n: retouche(n), *[rien] * 6, lambda n=n: photo(n, "retouche"), lambda n=n: garde(n), rien, lambda n=n: ouvre(n + "_" + X), rien, lambda n=n: etat(n + "_" + X), *[rien] * 8, lambda n=n: photo(n, "rouvert")]
def run():
    if not Q: json.dump(R, open(f"{D}{X}.json", "w"), ensure_ascii=False, indent=1); print("FIN"); sys.stdout.flush(); os._exit(0)
    try: Q.pop(0)()
    except Exception: print("RATÉ"); traceback.print_exc()
    return .25
bpy.app.timers.register(run, first_interval=1.5, persistent=True)
