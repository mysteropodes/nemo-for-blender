"""Une vue tournée masque les calques d'effets qui ont une direction : le compositeur travaille à plat sur l'écran"""
import bpy

READY = "view_camera_roll" in bpy.types.RegionView3D.bl_rna.properties


def turned(r3):
    return bool(READY and r3 and (abs(r3.view_camera_roll) > 1e-6 or r3.use_view_flip_x))


# le compositeur de la vue travaille à plat sur l'écran : dans une vue tournée, ces effets-là partiraient dans une mauvaise direction
FLAT_FX = {"dblur", "rblur", "mosaic", "vignette", "aberration", "transfo", "mirror", "polar", "kaleido", "rramp", "sweep", "flare", "bolt", "rays"}
HIDDEN = "ak_effets_vue"                                # sur l'écran : le réglage de Blender à remettre une fois la vue droite


def settle(a, scene=None):
    """Masque les calques d'effets d'une vue tournée quand l'un d'eux a une direction ou un centre. Le rendu ne change pas"""
    if not READY or a is None or a.type != "VIEW_3D":
        return
    from .fx_pile import stack
    from .fx_calques import adjusts, ours
    scene, sh, scr = scene or bpy.context.scene, a.spaces.active.shading, a.id_data
    hide = turned(a.spaces.active.region_3d) and ours(scene) and any(q[2] and q[1] in FLAT_FX for o in adjusts(scene) for q in stack(o))
    if hide and HIDDEN not in scr:
        scr[HIDDEN], sh.use_compositor = sh.use_compositor, "DISABLED"
    elif not hide and HIDDEN in scr:
        sh.use_compositor = scr[HIDDEN]
        del scr[HIDDEN]
