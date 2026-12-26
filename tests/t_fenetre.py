"""Vérifie les raccourcis dans une vraie fenêtre, avec le démarrage enregistré."""
GARDE = "Couleur"
import bpy, os, sys, traceback; sys.path.append(os.path.dirname(os.path.abspath(__file__))); from functools import partial; from ecran import simule
OUT = os.environ["AK_OUT"]; W = lambda: bpy.context.window_manager.windows[0]; S = lambda: W().scene
def ok(n, c, i=""): print("RESULTAT", "ok " if c else "ECHEC", n, i, flush=True)
def A(t): return next(a for a in W().screen.areas if a.type == t)
def pos(t):
    r = next(r for r in A(t).regions if r.type == "WINDOW"); return r.x + r.width // 2, r.y + r.height // 2
def touche(k, t="VIEW_3D", **m):
    x, y = pos(t); e = partial(simule, W()); e(type="MOUSEMOVE", value="NOTHING", x=x, y=y); e(type=k, value="PRESS", x=x, y=y, **m); e(type=k, value="RELEASE", x=x, y=y)
def noms(): return [o.name for o in S().objects]
def debut(): touche("ESC")      # écran d'accueil, puis éventuelle fenêtre d'un autre add-on
def a0():
    ch = next(r for r in A("DOPESHEET_EDITOR").regions if r.type == "CHANNELS")
    ok("demarrage Motion", W().workspace.name == "Motion" and S().get("ak_compo") and S().ak_timeline and ch.width > 420, (W().workspace.name, S().name, ch.width))
    sh = A("VIEW_3D").spaces.active.shading; ok("apercu en couleurs", sh.type == "MATERIAL" and sh.use_scene_world, sh.type)
    touche("Y", oskey=True)
def a1(): ok("Cmd+Y solide", "Solide" in noms(), noms()); touche("Y", oskey=True, alt=True, shift=True)
def a2(): ok("Cmd+Alt+Maj+Y nul", "Nul" in noms()); touche("T", "DOPESHEET_EDITOR", oskey=True, alt=True, shift=True)
def a3(): ok("Cmd+Alt+Maj+T texte depuis la timeline", "Texte" in noms()); touche("K", oskey=True)
def a4(): touche("ESC")
def a5():
    bpy.data.objects["Solide"].active_material.node_tree.nodes["Couleur"].outputs[0].default_value = (0.02, 0.09, 0.5, 1)
    t = bpy.data.objects["Texte"]; t.data.body = "AFTER KIT"
    with bpy.context.temp_override(window=W(), area=A("VIEW_3D"), region=next(r for r in A("VIEW_3D").regions if r.type == "WINDOW")):
        bpy.ops.nemo_kit.animate_text(style="UP"); bpy.ops.nemo_kit.add_layer(kind="ELLIPSE", color=(1, .35, .1))
    e = bpy.context.object; e.location = (5, -2, 0)
    e.keyframe_insert("location", frame=1); e.location.x = -5; e.keyframe_insert("location", frame=60)
    X["z"] = e.delta_location.z; so = bpy.data.objects["Solide"]; e.ak_ordre, so.ak_ordre = so.ak_ordre, e.ak_ordre
def a6():
    e, so = bpy.data.objects["Ellipse"], bpy.data.objects["Solide"]; ok("glisser l'ordre change la pile tout seul", e.delta_location.z < so.delta_location.z, (X["z"], e.delta_location.z, so.delta_location.z))
    e.ak_ordre, so.ak_ordre = so.ak_ordre, e.ak_ordre; S().frame_set(18)
def a7(): bpy.ops.screen.screenshot(filepath=OUT + "/fenetre.png"); W().workspace = __import__("bl_ext.user_default.nemo_kit.reperes", fromlist=["x"]).space3d()
def a8(): ok("onglet Layout = scene 3D", not S().get("ak_compo") and "Cube" in noms(), (S().name, noms())); bpy.ops.screen.screenshot(filepath=OUT + "/layout.png"); W().workspace = bpy.data.workspaces["Motion"]
def a9(): ok("retour Motion = compo", S().get("ak_compo") and "Ellipse" in noms(), S().name)
X, STEPS = {}, [debut, debut, debut, a0, a1, a2, a3, a4, a5, a6, a7, a8, a9]
def run():
    try:
        if STEPS: STEPS.pop(0)(); return 1.0
    except Exception: traceback.print_exc()
    print('FIN'); sys.stdout.flush(); os._exit(0)
bpy.app.timers.register(run, first_interval=2, persistent=True)
