"""Dans une vraie fenêtre : caler la pelure à la souris, peindre sous le trait, envoyer la couleur sur un autre calque ; les quatre coins et la lecture d'une compo dans les Propriétés"""
import math, os, sys
sys.path.insert(0, os.path.dirname(__file__))
from ecran import *
import numpy as np
from bl_ext.user_default.nemo_kit import anim2d, brosses, bucket, comp_layer, comp_joue, paint, panes, pelure_calage, pinceau_fond, tools, traits_pose as tp
from bpy_extras.view3d_utils import location_3d_to_region_2d
from mathutils import Vector
D = lambda: O("Marche")
def pt(x, y):
    a, r = A("VIEW_3D"), G("VIEW_3D", "WINDOW"); q = location_3d_to_region_2d(r, a.spaces.active.region_3d, Vector((x, y, 0))); return r.x + q.x, r.y + q.y
def op(nom, *a, **k):
    def f():
        with vue(): getattr(bpy.ops.nemo_kit, nom)(*a, **k)
    return f
def rond(cx, cy, r, n=40): t = np.linspace(0, 2 * math.pi, n); return np.c_[cx + r * np.cos(t), cy + r * np.sin(t)]
def bonhomme(x, pas):
    """Une tête, un corps, deux bras, deux jambes"""
    os_ = lambda *P: np.array(P, float); return [rond(x, 1.75, .62), os_((x, 1.1), (x - .05, .3), (x, -.5)), os_((x, .9), (x - .5 * pas, .3), (x - .3 * pas, -.2)), os_((x, .9), (x + .45 * pas, .35), (x + .8 * pas, 0)), os_((x, -.5), (x - .4 * pas, -1.3), (x - .95 * pas, -1.9)), os_((x, -.5), (x + .55 * pas, -1.2), (x + .6 * pas, -2.1))]
def poser():
    with vue(): bpy.ops.nemo_kit.mode2d(on=True); bpy.ops.nemo_kit.frames(do="LAYER")
    o = bpy.context.object; o.name = "Marche"; lay = o.data.layers[0]
    for f in [q.frame_number for q in lay.frames]: lay.frames.remove(f)
    for f, x, pas in ((1, -3.6, 1), (5, 0, .15), (9, 3.6, -1)):
        dr = lay.frames.new(f).drawing; L = bonhomme(x, pas); dr.add_strokes([len(q) for q in L])
        for t, P in zip(dr.strokes, L):
            t.material_index = 0
            for q, p in zip(t.points, P): q.position, q.radius, q.opacity, q.vertex_color = (*p, 0), .06, 1, (.95, .95, 1, 1)
        dr.set_types(type="CATMULL_ROM", indices=list(range(len(L)))); dr.tag_positions_changed()
    anim2d.touch(o); S().ak_onion, S().ak_onion_in, S().ak_onion_out, S().ak_onion_opacity = True, 1, 1, .8; S().frame_set(5)
def outil():
    with vue(): bpy.ops.nemo_kit.tool(tool="BRUSH")
    brosses.pick(brosses.PLAIN)                             # sans pointe : l'épaisseur se lit au premier point
def fond():
    with vue(): bpy.ops.nemo_kit.pinceau_fond()
    bpy.context.window_manager.ak_brosse.taille = 95; pinceau_fond.paints(bpy.context).color = (1, .45, .12); S().ak_onion = False
dr = lambda o=None: bucket.shown((o or D()).data.layers.active, 5)
def coup(*P):
    """Un vrai trait de pinceau, passant par ces points"""
    return [lambda: ev(*pt(*P[0])), lambda: ev(*pt(*P[0]), "LEFTMOUSE", "PRESS"), *[lambda p=p: ev(*pt(*p)) for a, b in zip(P, P[1:]) for p in ((a[0] + (b[0] - a[0]) * k / 4, a[1] + (b[1] - a[1]) * k / 4) for k in range(1, 5))], lambda: ev(*pt(*P[-1]), "LEFTMOUSE", "RELEASE"), rien, rien]
def dessous_():
    n = [round(t.points[0].radius, 2) for t in dr().strokes]; ok("les coups de pinceau passent sous le trait", len(n) == 8 and min(n[:2]) > max(n[2:]) * 3, n)
def choisir():
    for i, t in enumerate(dr().strokes): t.select = i < 2
def parti():
    N = next(o for o in S().objects if o.name.startswith("Marche 2")); ok("la couleur a son calque", len(dr().strokes) == 6 and len(dr(N).strokes) == 2, (len(dr().strokes), len(dr(N).strokes))); ok("la couleur reste sous le trait", N.ak_ordre == D().ak_ordre + 1 and N.matrix_world.translation.z < D().matrix_world.translation.z, (N.ak_ordre, D().ak_ordre)); ok("on dessine toujours sur le même", bpy.context.object == D() and bpy.context.mode == "PAINT_GREASE_PENCIL", bpy.context.mode)
def coins():
    with vue():
        if bpy.context.mode != "OBJECT": bpy.ops.object.mode_set(mode="OBJECT")
        bpy.ops.nemo_kit.mode2d(on=False); bpy.ops.nemo_kit.add_layer(kind="RECT"); bpy.context.object.name = "Onglet"; bpy.context.object.ak_round = 40; bpy.ops.nemo_kit.coins_angles()
    o = O("Onglet"); o["fx1_hg"], o["fx1_bd"] = 90.0, 0.0; o.update_tag()
def compo_():
    B = bpy.data.scenes.new("Boucle"); from bl_ext.user_default.nemo_kit import comp
    comp.setup(B, 640, 360, 25, 1, (0, 0, 0), "2D", 1); a = S(); W().scene = B
    with vue(): bpy.ops.nemo_kit.add_layer(kind="ELLIPSE")
    W().scene = a
    with vue(): k = comp_layer.place(bpy.context, B); T.pick(bpy.context, [k]); bpy.context.view_layer.objects.active = k
    k.ak_joue_mode = "1"; k.ak_joue_decale = 6; R["k"] = k.name
SCENES = [esc, rien, poser, rien, rien, rien, shot("e2_avant"), op("pelure_calage", "INVOKE_DEFAULT"), lambda: ev(*pt(-3.6, 0)), *[lambda k=k: ev(*pt(-3.6 + .45 * k, 0)) for k in range(1, 9)], rien, rien, shot("e2_cale"), lambda: ev(*pt(0, 0), "LEFTMOUSE", "PRESS"), lambda: ev(*pt(0, 0), "LEFTMOUSE", "RELEASE"),
    lambda: ok("les voisins viennent sous le dessin", abs(S().ak_calage[0] - 360) < 4 and abs(S().ak_calage[1]) < 3, tuple(S().ak_calage)), rien,
    op("pelure_calage", zero=True), outil, rien, rien, fond, rien, *coup((-.25, 1.75), (.25, 1.95), (.1, 1.5), (-.15, 1.6)), *coup((0, .95), (0, .2), (0, -.45)), rien, dessous_, shot("e2_fond"), choisir,
    op("traits_calque", to="NOUVEAU"), rien, rien, rien, parti, shot("e2_calques"), coins, rien, rien, rien, shot("e2_coins"), compo_, rien, rien, rien, rien, lambda: ok("la compo posée boucle", comp_joue.loops(O(R["k"]))), shot("e2_lecture")]
deroule(SCENES, .15)
