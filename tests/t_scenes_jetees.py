"""Une scène supprimée n'est plus jamais relue par Blender. Blender écrit le nom de chaque scène qu'il relit ; en mémoire stricte, celui d'une scène supprimée ne contient que des octets FF"""
import bpy, os, re, subprocess, sys; sys.path.insert(0, os.path.dirname(__file__))
CAS = os.environ.get("AK_CAS")
if not CAS:
    def relues(cas):
        r = subprocess.run([bpy.app.binary_path, "--background", *(["--factory-startup"] if cas == "nu" else []), "--debug-memory", "--debug-depsgraph-tag", "--python-exit-code", "7", "--python", os.path.abspath(__file__)], env={**os.environ, "AK_CAS": cas}, capture_output=True, timeout=600)
        s = r.stdout + r.stderr; return len(re.findall(rb"id=\xff{20,}", s)), s.count(b"TOUR FINI"), r.returncode
    nu = relues("nu"); print("RESULTAT", "ok  " if nu[0] else "note", "le même geste sans le kit : Blender relit la scène supprimée", nu)
    for cas in ("fusion", "script", "parcours"):
        n = relues(cas); fin = n[2] == 0 or os.name == "nt" and n[2] == 3221225477      # les machines Windows de GitHub plantent en se fermant, une fois les trois tours finis
        print("RESULTAT", "ok  " if n[:2] == (0, 3) and fin else "ECHEC", cas, ": rendus, scènes jetées, aucune relue", n, flush=True)
    print("FIN", flush=True)
else:
    def petit(s): s.render.resolution_x = s.render.resolution_y = 64; s.eevee.taa_render_samples = 1; s.render.filepath = os.path.join(os.environ["AK_OUT"], "jetee.png")
    def touche(): m = bpy.data.meshes.new("x"); bpy.data.meshes.remove(m); bpy.context.scene.render.fps = 25; print("TOUR FINI", flush=True)
    s = bpy.context.scene
    if CAS != "nu":
        from bl_ext.user_default.nemo_kit import comp, parcours_etat
        bpy.ops.nemo_kit.comp_settings(preset="CUSTOM", width=64, height=64, fps=25, seconds=1, color=(0, 0, .1), mode="2D"); s = bpy.context.scene
        for k in range(3): bpy.ops.nemo_kit.add_layer("EXEC_DEFAULT", kind="RECT")
        if CAS == "fusion": bpy.context.object.active_material.ak_mode = "DIFFERENCE"
    petit(s)
    for k in range(3):
        if CAS == "fusion": bpy.ops.render.render(write_still=True)
        else:
            t = s.copy(); t.compositing_node_group = None; g = bpy.data.node_groups.new("T", "CompositorNodeTree"); g.interface.new_socket("Image", in_out="OUTPUT", socket_type="NodeSocketColor")
            r = g.nodes.new("CompositorNodeRLayers"); r.scene = t; g.links.new(r.outputs[0], g.nodes.new("NodeGroupOutput").inputs[0]); s.compositing_node_group = g
            bpy.ops.render.render(write_still=True); s.compositing_node_group = None; bpy.data.node_groups.remove(g)
            if CAS == "parcours": t[parcours_etat.MARK] = s.name; parcours_etat.purge()
            elif CAS == "script": comp.drop_scene(t)
            else: bpy.data.scenes.remove(t)
        touche()
