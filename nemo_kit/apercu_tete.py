"""Une seule tête de lecture, celle de Blender, sur l'image que l'aperçu montre. La compo, elle, n'a pas bougé : on ne change le numéro que le temps d'un dessin,
et il revient au passage suivant, avant que Blender ne recalcule quoi que ce soit."""
import bpy

_ici = {}                                               # pendant un dessin : la compo, sa vraie image, celle qu'on montre


def _ecrit(scene, f):
    """Change le numéro sans prévenir personne : par « frame_current », Blender recalculerait toute la compo"""
    S = bpy.data.scenes
    L = [0] * len(S)
    S.foreach_get("frame_current", L)
    L[S.find(scene.name)] = f
    S.foreach_set("frame_current", L)


def montre(scene, f):
    """À la fin du dessin d'une zone : Blender pose sa tête après toutes les autres"""
    if f is None or scene.frame_current == f:
        return
    if _ici.get("scene") != scene.session_uid or scene.frame_current != _ici["f"]:
        rend()
        _ici.update(scene=scene.session_uid, vraie=scene.frame_current)
    _ici["f"] = f
    _ecrit(scene, f)
    if not bpy.app.timers.is_registered(rend):
        bpy.app.timers.register(rend, first_interval=0)


def rend():
    """La compo retrouve son numéro. Si elle est partie ailleurs entre-temps, il est déjà le bon"""
    q = dict(_ici)
    _ici.clear()
    s = next((s for s in bpy.data.scenes if s.session_uid == q.get("scene")), None)
    if s is not None and s.frame_current == q["f"]:
        _ecrit(s, q["vraie"])
