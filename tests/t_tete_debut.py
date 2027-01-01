"""La tête de lecture s'arrête au début de la compo, par toutes les commandes et sous la souris ; la préférence de Blender lève la butée (retour 3016 du dépôt nemo)"""
import os, sys; sys.path.insert(0, os.path.dirname(__file__))
from types import SimpleNamespace as N
from commun import *
from bl_ext.user_default.nemo_kit import apercu_tire, commands, marqueurs_numeros, tete_butee, tl_ops_cles, tl_tete

compo(320, 180); S, E = bpy.context.scene, bpy.context.preferences.edit
E.use_negative_frames = False
D = S.frame_start
bpy.ops.nemo_kit.add_layer(kind="RECT"); o = bpy.context.object
for f in (D - 8, D + 4):
    o.keyframe_insert("location", frame=f)
S.timeline_markers.new("1", frame=D - 5)


def fait(cls, **k):
    """La commande, sans passer par la souris ni par la zone qu'elle attend"""
    return cls.execute(N(report=lambda *a: None, **k), bpy.context)


def joue(depuis, cls, **k):
    S.frame_set(depuis); fait(cls, **k); return S.frame_current


def tire(x, maj=False):
    """Un point de la règle, une image par pixel → (image, la main a-t-elle été prise au geste de Blender ?)"""
    c = N(scene=S, preferences=bpy.context.preferences, region=N(view2d=N(region_to_view=lambda a, _b: (a, 0))))
    return tl_tete.AK_OT_head.snap(None, c, N(shift=maj, mouse_region_x=x)), S.frame_current


go, saut = tl_ops_cles.AK_OT_tl_go, tl_ops_cles.AK_OT_keys_jump
ok("reculer de dix s'arrête au début", joue(D + 3, go, by=-10, end="NO") == D, S.frame_current)
ok("avancer et reculer dans la compo, comme avant", joue(D + 20, go, by=-10, end="NO") == D + 10 and joue(D + 20, go, by=1, end="NO") == D + 21)
ok("la clé d'avant le début", joue(D + 2, saut, next=False) == D, S.frame_current)
S.frame_set(D); ok("déjà au début : rien", fait(saut, next=False) == {"CANCELLED"} and S.frame_current == D)
ok("la clé suivante, comme avant", joue(D, saut, next=True) == D + 4, S.frame_current)
ok("un marqueur d'avant le début", joue(D + 9, marqueurs_numeros.AK_OT_marker_n, do="GO", n=1) == D, S.frame_current)
o.ak_duree = True; o.ak_entree, o.ak_sortie = D - 6, D + 30; bpy.context.view_layer.objects.active = o
ok("l'entrée d'un calque d'avant le début", joue(D + 9, commands.AK_OT_goto, out=False) == D, S.frame_current)
S.frame_set(D + 9); ok("tirer avant le début : la butée prend la main", tire(D - 40) == (True, D), S.frame_current)
S.frame_set(D + 9); ok("tirer dans la compo : c'est le geste de Blender", tire(D + 12) == (False, D + 9), S.frame_current)
vise = lambda x: apercu_tire.AK_OT_head_apercu.vise(None, N(scene=S, preferences=bpy.context.preferences, region=N(view2d=N(region_to_view=lambda a, _b: (a, 0)))), N(shift=False, mouse_region_x=x))
ok("au-dessus des images gardées aussi", (vise(D - 40), vise(D + 12)) == (D, D + 12), (vise(D - 40), vise(D + 12)))
S.frame_start = D + 10; ok("une compo qui commence plus tard", joue(D + 12, go, by=-10, end="NO") == D + 10 and tire(D + 3) == (True, D + 10)); S.frame_start = D
E.use_negative_frames = True
ok("images négatives permises : plus de butée", joue(D + 3, go, by=-10, end="NO") == D - 7 and joue(D + 2, saut, next=False) < D and tete_butee.tient(S, D - 3) == D - 3)
E.use_negative_frames = False
print("FIN")
