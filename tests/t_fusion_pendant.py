# Modes de fusion : pendant un rendu, le kit ne touche pas au projet, que Blender lit dans un autre fil. Un projet rouvert et rendu aussitôt le faisait tomber
import os, sys, glob; sys.path.insert(0, os.path.dirname(__file__))
from fusion_vue import *
from bl_ext.user_default.nemo_kit import fusion_ecran, film_vue
V = {}
ecran = lambda: fusion_ecran._find(S())
pris = lambda: bpy.app.is_job_running("RENDER")
def pret(): C["B"].active_material.ak_mode = "DIFFERENCE"; S().frame_start, S().frame_end = 0, 2; S().render.image_settings.media_type = "IMAGE"; S().render.image_settings.file_format = "PNG"; S().render.filepath = D + "pendant_####"
def la(): ok("l'écran est posé dans la vue", ecran() is not None and not ecran().hide_viewport)
def rendu_():
    """Comme un projet qu'on vient d'ouvrir : l'écran est encore caché, et la vue demande sa préparation au moment où le rendu part"""
    ecran().hide_viewport = True; [os.remove(f) for f in glob.glob(D + "pendant_*")]; V.update(n=0, touche=0, montre=0); bpy.app.handlers.depsgraph_update_post.append(note)
    with vue(): bpy.ops.nemo_kit.render_now(animation=True)
    V["parti"] = pris()
    for f in (fusion_vue._prepare, fusion_vue._show, film_vue._shown): fusion_vue._later(f)
    bpy.app.timers.register(veille, first_interval=.01)
def note(s, d): V["touche"] += pris() and any("ak_ecran" in u.id for u in d.updates if isinstance(u.id, bpy.types.Object))
def veille():
    if not pris(): return None
    V["n"] += 1; V["montre"] += not ecran().hide_viewport; return .02
def bilan():
    bpy.app.handlers.depsgraph_update_post.remove(note); L = glob.glob(D + "pendant_*.png"); ok("le rendu lancé aussitôt va au bout", V["parti"] and len(L) == 3, (V, L)); ok("l'écran n'est pas touché pendant le rendu", V["n"] > 3 and not V["montre"] and not V["touche"], V)
def apres(): ok("il est posé juste après", not ecran().hide_viewport, V)
sans = lambda: ok("avant Blender 5.3, la vue ne fond pas : aucun écran n'y est posé", ecran() is None)
lance([debut, cadre, rien, pret, *[quand(lambda: ecran() is not None and not ecran().hide_viewport, 2, 60)], la, rendu_, quand(lambda: not pris(), 3), bilan, quand(lambda: not ecran().hide_viewport, 1, 40), apres], .4) if fusion.LIVE else lance([debut, cadre, rien, pret, *[rien] * 6, sans], .4)
