"""Supprimer une scène pendant qu'on tire la tête de lecture : Blender 5.3 y cherchait la lecture en cours, n'en trouvait pas et se fermait. Les petites scènes des calques d'effets et des compos filmées s'en vont toutes seules, à ce moment-là comme à un autre"""
import os, sys; sys.path.insert(0, os.path.dirname(__file__))
from apercu_projets import *
from bl_ext.user_default.nemo_kit import apercu_garde as AG, comp, fusion_ecran as FE
def ou(f): r = G("DOPESHEET_EDITOR", "WINDOW"); return r.x + r.view2d.view_to_region(f, 0, clip=False)[0] + 1, r.y + r.height - T.px(8)
def va(f, **m): return lambda: ev(*ou(f), **m)
def tire(): return any(w.screen.is_scrubbing for w in bpy.context.window_manager.windows)
def a_cote(): return [s for s in bpy.data.scenes if FE.ASIDE in s]
def monte():
    AG.reglages().apercu = False                        # le geste de Blender : celui du kit, sur des images gardées, ne lui dit pas qu'on tire
    compo(n=60); ajoute("RECT", "Carré", color=(.9, .3, .1), s=.4); o = ajoute("ADJUST", "Réglage"); effet(o, "blur"); ajoute("ELLIPSE", "Rond", color=(.1, .8, .5), s=.2)
    effet(ajoute("ADJUST", "Toujours"), "blur"); ajoute("RECT", "Devant", color=(1, 1, 0), x=6, s=.1)
def petite():
    """Une scène du kit, avec ce qu'elle emporte d'ordinaire"""
    s = bpy.data.scenes.new("Petite"); s.compositing_node_group = bpy.data.node_groups.new("Petite", "CompositorNodeTree"); m = bpy.data.objects.new("Petite", bpy.data.meshes.new("Petite")); s.collection.objects.link(m); s.view_layers[0].update(); return s
def jette():
    n = len(bpy.data.scenes); s = petite(); ok("on tire la tête de lecture", tire()); open(OUT + "/dernier.txt", "w").write("supprimer une scène en tirant"); comp.drop_scene(s)
    ok("une scène se supprime pendant qu'on tire", len(bpy.data.scenes) == n and "Petite" not in bpy.data.scenes); ok("ce qu'elle tenait est lâché", not bpy.data.node_groups["Petite"].users and not bpy.data.objects["Petite"].users_scene)
def ouverte():
    """Celle qu'une fenêtre montre : la fenêtre passe à une autre, comme quand on ne tire pas"""
    a, s = S(), petite(); W().scene = s; open(OUT + "/dernier.txt", "w").write("supprimer la scène ouverte en tirant"); comp.drop_scene(s); ok("la scène ouverte aussi", S() is not None and "Petite" not in bpy.data.scenes); W().scene = a
def cache():
    """Ce que fait le minuteur du kit quand un calque d'effets ne se voit plus"""
    open(OUT + "/dernier.txt", "w").write("cacher un calque d'effets en tirant"); FE._asides(S(), tuple(FE._picture(a_cote()[0].collection.objects[0]).size), [O("Toujours")]); ok("un calque caché, la sienne s'en va pendant qu'on tire", tire() and [s[FE.ASIDE].name for s in a_cote()] == ["Toujours"], [s.name for s in a_cote()])
def effets(q, n): return lambda: ok(q, len(a_cote()) == n, [s.name for s in a_cote()])
def fini(): ok("relâchée, tout va bien", not tire() and S().frame_current == 50 and bpy.ops.object.select_all.poll(), S().frame_current)
lance([monte, *[rien] * 5, lambda: S().frame_set(5), quand(lambda: len(a_cote()) == 2, 1, 200), effets("les scènes des calques d'effets sont là", 2),
       va(8), lambda: ev(*ou(8), "LEFTMOUSE", "PRESS"), rien, va(12), rien, jette, rien, va(20), rien, va(50), rien, cache, rien, lambda: ok("on tirait encore", tire()),
       ouverte, rien, va(50), rien, lambda: ev(*ou(50), "LEFTMOUSE", "RELEASE"), rien, rien, rien, fini], .1)
