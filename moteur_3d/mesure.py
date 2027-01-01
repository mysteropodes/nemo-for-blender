"""Un personnage animé entre deux calques, de plus en plus lourd : ce que met l'aperçu du kit par Blender, puis par le moteur 3D. Le kit doit être installé ; une fenêtre s'ouvre et se ferme seule.
    blender --python moteur_3d/mesure.py -- <dossier où mettre les images> [20,200,1000]      des milliers de triangles"""
import importlib
import math
import os
import sys
import time
import traceback
import bpy
import numpy as np

A = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
OU, LOURDS = os.path.abspath(A[0]) if A else "", [int(x) for x in (A[1] if len(A) > 1 else "20,200,1000").split(",")]
K = next(k for k in bpy.context.preferences.addons.keys() if k.endswith("nemo_kit"))
D, IMAGES = bpy.data, range(2, 8)


def kit(n):
    return importlib.import_module(f"{K}.{n}")


def dit(*a):
    print("MESURE", *a, flush=True)


def forme(triangles):
    """Une boule allongée et bosselée"""
    n = max(4, int(math.sqrt(triangles / 4)))
    m = n * 2
    u, v = np.meshgrid(np.linspace(0, 2 * math.pi, m), np.linspace(.01, math.pi - .01, n + 1))
    r = 1 + .05 * np.sin(8 * u) * np.sin(7 * v)
    P = np.stack([.5 * r * np.sin(v) * np.cos(u), .5 * r * np.sin(v) * np.sin(u), r * np.cos(v)], -1).reshape(-1, 3).astype(np.float32)
    i = (np.arange(n)[:, None] * m + np.arange(m - 1)).ravel()
    F = np.stack([i, i + m, i + m + 1, i + 1], 1).astype(np.int32)
    me = D.meshes.new("Personnage")
    me.vertices.add(len(P))
    me.vertices.foreach_set("co", P.ravel())
    me.loops.add(F.size)
    me.loops.foreach_set("vertex_index", F.ravel())
    me.polygons.add(len(F))
    me.polygons.foreach_set("loop_start", np.arange(len(F), dtype=np.int32) * 4)
    me.update(calc_edges=True)
    me.shade_smooth()
    m = D.materials.new("Peau")
    b = next(q for q in m.node_tree.nodes if q.type == "BSDF_PRINCIPLED")
    b.inputs["Base Color"].default_value, b.inputs["Roughness"].default_value = (.7, .25, .08, 1), .3
    me.materials.append(m)
    return D.objects.new("Personnage", me), P[:, 2]


def personnage(triangles, scene):
    """Vingt os, tous animés"""
    o, z = forme(triangles)
    scene.collection.objects.link(o)
    d = D.armatures.new("Os")
    s = D.objects.new("Os", d)
    scene.collection.objects.link(s)
    vl = scene.view_layers[0]
    with bpy.context.temp_override(scene=scene, view_layer=vl, active_object=s, object=s, selected_objects=[s]):
        vl.objects.active = s
        bpy.ops.object.mode_set(mode="EDIT")
        avant = None
        for i in range(20):
            b = d.edit_bones.new(f"os{i}")
            b.head, b.tail, b.parent = (0, 0, -1 + i * .1), (0, 0, -.9 + i * .1), avant
            avant = b
        bpy.ops.object.mode_set(mode="OBJECT")
    q = np.clip(((z + 1) * 10).astype(int), 0, 19)
    for i in range(20):
        o.vertex_groups.new(name=f"os{i}").add(np.flatnonzero(np.abs(q - i) <= 1).tolist(), .5, "REPLACE")
    o.modifiers.new("Os", "ARMATURE").object = s
    o.parent = s
    for b in s.pose.bones:
        b.rotation_mode = "XYZ"
        for f, x in ((1, -.05), (30, .05)):
            b.rotation_euler = x, 0, 0
            b.keyframe_insert("rotation_euler", frame=f)
    return [s, o]


def importe(milliers):
    """Par le chemin d'un vrai import, sans fichier"""
    m3 = kit("modele3d")

    def lis(_chemin, _scene):
        t, w = D.scenes.new("Essai"), bpy.context.window
        avant, w.scene = w.scene, t
        L = personnage(milliers * 1000, t)
        t.view_layers[0].update()
        c = m3._range("Personnage", L)
        w.scene = avant
        kit("comp").drop_scene(t)
        return c, 25
    vrai, m3.lis = m3.lis, lis
    try:
        return m3.ajoute(bpy.context, "personnage.glb")[0]
    finally:
        m3.lis = vrai


def compo(milliers):
    c = D.scenes.new(f"{milliers} 000 triangles")
    bpy.context.window_manager.windows[0].scene = c
    kit("comp").setup(c, 1920, 1080, 25, 4, (.02, .025, .03), "3D")
    importe(milliers)
    large = kit("comp").size_units(c)[0]
    for nom, couleur, x, z, e in (("Derrière", (.1, .6, .9), -.1, -.15, (.5, .4, 1)), ("Devant", (.9, .5, .1), .12, .15, (.08, .6, 1))):
        bpy.ops.nemo_kit.add_layer(kind="SOLID", color=couleur)
        o = bpy.context.object
        o.name, o.location, o.scale = nom, (x * large, 0, z * large), e
        kit("layers").set_3d(c, [o], True, True)
    c.render.preview_pixel_size = "1"
    return c


def points(t):
    b = t.read()
    b.dimensions = t.width * t.height * 4
    return np.frombuffer(b, np.uint8).reshape(t.height, t.width, 4)[..., :3].astype(int)


def serie(c):
    """(millisecondes par image, la dernière, venait-elle du moteur ?)"""
    AI, AM, T = kit("apercu_image"), kit("apercu_moteur"), []
    at = AI.permis(c)
    with AI.ailleurs(c, at[0]):
        AI.prend(c, at[0], 1, 16)                       # la première ouvre tout
        for f in IMAGES:
            t = time.perf_counter()
            r = AI.prend(c, at[0], f, 16)
            T.append(time.perf_counter() - t)
        x, par = points(r[0]), AM._la["compo"] is not None
    return round(1000 * float(np.median(T)), 1), x, par


def garde(nom, x):
    if OU:
        os.makedirs(OU, exist_ok=True)
        i = D.images.new("mesure", x.shape[1], x.shape[0])
        i.pixels.foreach_set(np.dstack([x / 255, np.ones(x.shape[:2])]).astype(np.float32).ravel())
        i.filepath_raw, i.file_format = os.path.join(OU, nom + ".png"), "PNG"
        i.save()
        D.images.remove(i)


def va():
    import gpu
    AG, AM, AMO = kit("apercu_garde"), kit("apercu_moteur"), kit("apercu_modele3d")
    AG.reglages().apercu = False
    bpy.ops.nemo_kit.start()
    yield from [.2] * 10
    dit("Blender", bpy.app.version_string, "·", gpu.platform.renderer_get(), gpu.platform.backend_type_get(), "·", AMO.bibliotheque() or "pas de moteur 3D ici")
    for n in LOURDS:
        c = compo(n)
        yield from [.2] * 10
        AG.reglages().apercu_moteur = False
        a, x, _ = serie(c)
        AG.reglages().apercu_moteur = True
        for _ in range(100):
            if AM._moteur(c) is not None and AMO.pret(c):
                break
            yield .1
        b, y, par = serie(c)
        if x.shape != y.shape:
            dit(n, "000 triangles : la fenêtre a changé de taille pendant la mesure, à relancer")
            continue
        d = np.abs(x - y).max(2)
        garde(f"{n}_blender", x)
        garde(f"{n}_moteur", y)
        dit(n, "000 triangles,", "x".join(map(str, x.shape[1::-1])), ": Blender", a, "ms par image, moteur", b, "ms" if par else f"ms PAS LE MOTEUR : {AM.raison(c)}", "· carte du moteur :", _carte(AMO), "· écart moyen", round(float(d.mean()), 2), "sur 255, points à plus de 32 :", round(float((d > 32).mean() * 100), 2), "%")
        yield .2


def _carte(AMO):
    m = AMO._la["moteur"]
    return m.carte() if m else "aucune"


def pas(g):
    def f():
        try:
            return next(g)
        except StopIteration:
            dit("FIN")
        except Exception:
            traceback.print_exc()
        sys.stdout.flush()
        os._exit(0)
    return f


bpy.app.timers.register(pas(va()), first_interval=3)
