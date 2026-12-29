"""Beaucoup de calques, qui bougent tous : blender -b --python banc_charge.py -- <projet à écrire> [combien,combien…]. Une compo en 1920 × 1080 par nombre demandé.
À passer ensuite à essai.py, avec une échelle de 2 ou 4 pour la 4K et la 8K."""
import importlib
import random
import sys
import bpy

KIT = next(k for k in bpy.context.preferences.addons.keys() if k.split(".")[-1] == "nemo_kit")
comp = importlib.import_module(f"{KIT}.comp")
ARGS = sys.argv[sys.argv.index("--") + 1:]
hasard = random.Random(4)
for combien in map(int, (ARGS[1] if len(ARGS) > 1 else "300,1000,3000").split(",")):
    s = bpy.data.scenes.new(f"charge_{combien}")
    comp.setup(s, 1920, 1080, 25, 4, (.03, .03, .05), "2D")
    bpy.context.window.scene = s
    s.frame_start, s.frame_end = 1, 100
    modeles = []
    for sorte, couleur in (("RECT", (.9, .3, .2)), ("ELLIPSE", (.2, .6, .9)), ("TEXT", (1, 1, 1))):
        bpy.ops.nemo_kit.add_layer(kind=sorte, color=couleur)
        modeles.append(bpy.context.object)
    lieu = modeles[0].users_collection[0]
    for i in range(combien):                            # des copies, qui partagent la forme et la matière : le kit fait pareil quand on duplique
        o = modeles[i % 3]
        if i > 2:
            o = o.copy()
            if o.animation_data:                        # sinon toutes les copies suivraient les mêmes clés
                o.animation_data.action = None
            lieu.objects.link(o)
        k = hasard.uniform(.08, .3)
        o.scale = k, k, 1
        for f in (1, 100):
            o.location = hasard.uniform(-9, 9), hasard.uniform(-5, 5), 0
            o.rotation_euler.z = hasard.uniform(-3, 3)
            for chemin, k in (("location", 0), ("location", 1), ("rotation_euler", 2)):        # la hauteur est au kit : le rang dans la pile
                o.keyframe_insert(chemin, index=k, frame=f)
bpy.ops.wm.save_as_mainfile(filepath=ARGS[0])
