"""Rendre, puis supprimer ou modifier : Blender tombe-t-il sans le kit aussi ? Windows, 23/12 : graph_id_tag_update dans t_psd (sans fenêtre) et t_fusion_ecran2.
Le même geste répété, Blender nu puis avec le kit, mémoire ordinaire puis stricte. Ne tourne que si on le demande (--seul diag_memoire)"""
import bpy, os, subprocess, sys, time
CAS, TOURS = os.environ.get("AK_CAS"), 12
if not CAS:
    for cas in ("nu", "nu_scene", "kit", "kit_fusion"):
        for strict in (0, 1):
            for essai in (1, 2):
                a = [bpy.app.binary_path, "--background", *(["--factory-startup"] if cas.startswith("nu") else []), *(["--debug-memory"] if strict else []), *(["--gpu-backend", "opengl"] if sys.platform != "darwin" else []), "--python-exit-code", "7", "--python", os.path.abspath(__file__)]
                t = time.time()
                try:
                    r = subprocess.run(a, env={**os.environ, "AK_CAS": cas}, capture_output=True, timeout=110)
                    c, s = r.returncode, (r.stdout + r.stderr).decode("utf-8", "replace")
                except subprocess.TimeoutExpired as e:
                    c, s = "TROP LONG", ((e.stdout or b"") + (e.stderr or b"")).decode("utf-8", "replace")
                L = [l.strip() for l in s.splitlines()]
                pile = [l.split("  ")[-1].strip() for l in L if "blender::" in l][:7]
                print(f"DIAG {cas:11} {'strict' if strict else 'normal'} {essai} : {sum(l.startswith('TOUR') for l in L)}/{TOURS} tours, {'jusqu au bout' if 'TOUT FINI' in L else 'ARRETE AVANT LA FIN'}, code {c}, {time.time() - t:.0f} s", " < ".join(pile), " | ".join([l for l in L if "Error" in l][:3])[:300], flush=True)
    print("RESULTAT ok  diagnostic fait")
    print("FIN", flush=True)
else:
    def petit(s):
        s.render.resolution_x, s.render.resolution_y, s.render.resolution_percentage, s.eevee.taa_render_samples = 96, 54, 100, 1
        s.render.filepath = os.path.join(os.environ["AK_OUT"], "diag_memoire.png")
    s0 = bpy.context.scene
    for k in range(TOURS):
        if CAS.startswith("kit"):
            bpy.ops.nemo_kit.comp_new(preset="16_9", fps=25, seconds=1, comp_name=f"E{k}", color=(.1, .1, .1))
            for x in range(3):
                bpy.ops.nemo_kit.add_layer("EXEC_DEFAULT", kind="RECT")
            if CAS == "kit_fusion":
                bpy.context.object.active_material.ak_mode = "DIFFERENCE"
        else:
            if CAS == "nu_scene":
                bpy.context.window.scene = bpy.data.scenes.new(f"E{k}")
                bpy.context.scene.camera = s0.camera
                bpy.context.scene.collection.objects.link(s0.camera)
            c = bpy.data.collections.new(f"C{k}")
            bpy.context.scene.collection.children.link(c)
            for x in range(3):
                c.objects.link(bpy.data.objects.new(f"O{k}{x}", bpy.data.meshes.new(f"M{k}{x}")))
        petit(bpy.context.scene)
        bpy.ops.render.render(write_still=True)
        for c in list(bpy.data.collections):
            bpy.data.collections.remove(c)
        for o in [o for o in bpy.data.objects if o.type == "MESH"]:
            bpy.data.objects.remove(o)
        if len(bpy.data.scenes) > 2:
            bpy.data.scenes.remove(next(x for x in bpy.data.scenes if x != bpy.context.scene and x != s0))
        g = bpy.data.node_groups.new("G", "CompositorNodeTree")
        n = g.nodes.new("CompositorNodeGroup")
        n.node_tree = bpy.data.node_groups.new("H", "CompositorNodeTree")
        print("TOUR", k, flush=True)
    print("TOUT FINI", flush=True)
