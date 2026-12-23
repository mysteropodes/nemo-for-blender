"""Blender tombe-t-il quand on rend une scène puis qu'on la supprime, encore et encore ? Sans le kit, puis avec (modes de fusion), sans fenêtre.
Windows, 23/12 : t_psd et t_fusion_ecran2 tombent tous deux dans DEG_graph_tag_relations_update, à la première modification qui suit. Ne tourne que si on le demande (--seul diag_scenes)"""
import bpy, os, sys, subprocess, time
CAS, D = os.environ.get("AK_CAS"), os.environ["AK_OUT"]
if not CAS:
    for cas in ("nu", "kit"):
        for tour in (1, 2, 3):
            t = time.time(); a = [bpy.app.binary_path, "--background", *(["--factory-startup"] if cas == "nu" else []), "--python", os.path.abspath(__file__)]
            try: r = subprocess.run(a, env={**os.environ, "AK_CAS": cas}, capture_output=True, timeout=240); c, s = r.returncode, (r.stdout + r.stderr).decode("utf-8", "replace")
            except subprocess.TimeoutExpired as e: c, s = "TROP LONG", (e.stdout or b"").decode("utf-8", "replace")
            L = [l.strip() for l in s.splitlines()]; print(f"DIAG {cas} tour {tour} : {sum(l.startswith('TOUR') for l in L)} rendus, {'jusqu au bout' if 'TOUT FINI' in L else 'ARRETE AVANT LA FIN'}, code {c}, {time.time() - t:.0f} s", " | ".join([l for l in L if "blender::" in l or "Error" in l][:5])[:400], flush=True)
    print("RESULTAT ok  diagnostic fait")
else:
    s = bpy.context.scene
    if CAS == "nu":
        def tour():
            t = bpy.data.node_groups.new("T", "CompositorNodeTree"); t.interface.new_socket("Image", in_out="OUTPUT", socket_type="NodeSocketColor"); o, Q = t.nodes.new("NodeGroupOutput"), []
            for i in range(3): q = s.copy(); q.compositing_node_group = None; Q.append(q); r = t.nodes.new("CompositorNodeRLayers"); r.scene = q; t.links.new(r.outputs[0], o.inputs[0])
            s.compositing_node_group = t; bpy.ops.render.render(write_still=True); s.compositing_node_group = None; bpy.data.node_groups.remove(t)
            for q in Q: bpy.data.scenes.remove(q)
    else:
        bpy.ops.nemo_kit.comp_settings(preset="CUSTOM", width=64, height=64, fps=25, seconds=1, color=(0, 0, .1), mode="2D"); s = bpy.context.scene
        for k in range(3): bpy.ops.nemo_kit.add_layer("EXEC_DEFAULT", kind="RECT")
        bpy.context.object.active_material.ak_mode = "DIFFERENCE"
        def tour(): bpy.ops.render.render(write_still=True)
    s.render.resolution_x = s.render.resolution_y = 64; s.eevee.taa_render_samples = 1; s.render.filepath = os.path.join(D, "s_" + CAS)
    for k in range(25):
        tour()
        for _ in range(5): i = bpy.data.images.new("x", 8, 8); bpy.data.images.remove(i)
        print("TOUR", k + 1, flush=True)
    print("TOUT FINI", flush=True)
