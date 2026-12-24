"""Les scènes de passage d'un rendu (fusion.py, filmed.py) : les vider, et tout enlever quand il est fini"""
import bpy
from .comp import drop_scene
from .fusion_ordre import TEMP


def empty(s):
    """Une scène sans rien dedans ; ses calques restent dans la compo"""
    top = s.collection
    for c in list(top.children):
        top.children.unlink(c)
    for o in list(top.objects):
        top.objects.unlink(o)


def clean():
    """Enlève tout ce qui n'a servi qu'à un rendu"""
    for s in [s for s in bpy.data.scenes if s.name.startswith(TEMP)]:
        cam = s.camera
        drop_scene(s)
        if cam and not cam.users_scene:
            d = cam.data
            bpy.data.objects.remove(cam)
            bpy.data.cameras.remove(d)
    for g in [g for g in bpy.data.node_groups if g.name.startswith(TEMP)]:
        bpy.data.node_groups.remove(g)
    for L in (bpy.data.objects, bpy.data.meshes, bpy.data.materials):        # les repères des compos filmées
        for x in [x for x in L if x.name.startswith(TEMP)]:
            L.remove(x)
