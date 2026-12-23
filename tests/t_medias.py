import sys, os; sys.path.insert(0, os.environ["AK_TESTS"])
from commun import *
from bl_ext.user_default.nemo_kit import export, theme
compo(); D = OUT + "/src/"
I = bpy.ops.nemo_kit.import_footage
I(filepath=D + "mire.png"); o = bpy.context.object; ok("image a la bonne taille", tuple(round(v, 2) for v in o.dimensions[:2]) == (2.4, 1.2), tuple(o.dimensions))
f = rendu("image"); ok("image couleurs + alpha", proche(f(150, 135), (200, 40, 10, 255), 4) and proche(f(330, 135), (0, 0, 0, 255), 4), (f(150, 135), f(330, 135)))
bpy.data.objects.remove(o); sc.frame_set(1); I(filepath=D + "film.mp4"); o = bpy.context.object
a, b = rendu("film_02", 2)(240, 135), rendu("film_40", 40)(240, 135); ok("video qui avance", a[0] > 150 and b[2] > 150, (a, b))
bpy.data.objects.remove(o); sc.frame_set(1)
bpy.ops.nemo_kit.import_footage(directory=D + "seq/", files=[{"name": "s_%04d.png" % i} for i in range(10, 20)], sequence=True); o = bpy.context.object
a, b = rendu("seq_1", 1)(240, 135), rendu("seq_9", 9)(240, 135); ok("sequence", proche(a, (20, 20, 20, 255), 4) and proche(b, (180, 180, 180, 255), 4), (a, b))
bpy.data.objects.remove(o); I(filepath=D + "son.wav"); ok("son", len(sc.sequence_editor.strips) == 1)
bpy.ops.nemo_kit.add_layer(kind="ELLIPSE", color=(1, 0, 0)); bpy.context.object.scale = (.4, .4, 1); sc.frame_end = 6
for k, p in (("MP4", "e_mp4"), ("PRORES", "e_prores"), ("PNG", "e_png")):
    export.configure(sc, k, OUT + "/" + p); bpy.ops.render.render(animation=True)
def lire():
    a, b = theme._roots(); out = {}
    for root, table in ((a, theme.VALUES), (b, theme.PREFS)):
        for k in table:
            o, n = theme._resolve(root, k); v = getattr(o, n) if o else None
            out[k] = v if isinstance(v, (int, float, str, type(None))) else tuple(v)
    return out
pareil = lambda a, b: a == b if isinstance(a, (str, type(None))) else abs(a - b) < 1e-5 if isinstance(a, (int, float)) else all(abs(x - y) < 1e-5 for x, y in zip(a, b))
theme.restore(); av = lire(); theme.apply(); mi = lire(); theme.apply(); theme.restore(); ap = lire()
ok("habillage aller-retour", mi != av and all(pareil(av[k], ap[k]) for k in av), [k for k in av if not pareil(av[k], ap[k])][:5])
ok("tous les reglages du theme existent", not [k for k, v in av.items() if v is None and not (bpy.app.version >= (5, 3, 0) and k.split(".space.")[-1] in {"header_text", "header_text_hi", "title"})], [k for k, v in av.items() if v is None])
