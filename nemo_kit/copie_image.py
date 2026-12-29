"""Copier l'image affichée : elle se colle telle quelle dans un message, un document ou un logiciel de dessin."""
import os
import shutil
import subprocess
import sys
import tempfile
import bpy
from bpy.props import BoolProperty
from .extras import photo

FIND = [("Copier l'image affichée", "Copy Frame, copier l'image, capture, presse-papiers, clipboard, coller dans un message", "nemo_kit.copy_frame", {}, 0),
        ("Copier l'image affichée, fond transparent", "Copy Frame with alpha, transparence, détouré, presse-papiers, clipboard", "nemo_kit.copy_frame", {"alpha": True}, 0)]


def gives(context, path):
    """Met ce fichier image dans le presse-papiers de l'ordinateur. False : cet ordinateur ne sait pas y recevoir une image"""
    return _blender(context, path) or _linux(path)


def _linux(path):
    """Blender n'y copie pas d'image avec l'ancien affichage X11 : xclip le fait, quand il est installé"""
    tool = shutil.which("xclip") if sys.platform.startswith("linux") else None
    if not tool:
        return False
    try:
        with open(path, "rb") as f:
            return subprocess.run([tool, "-selection", "clipboard", "-t", "image/png"], stdin=f, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=20).returncode == 0
    except (OSError, subprocess.SubprocessError):
        return False


def _blender(context, path):
    i = bpy.data.images.load(path, check_existing=False)
    try:
        i.pixels[0]                                     # lue tout de suite : le fichier part juste après
        with context.temp_override(edit_image=i):
            return bpy.ops.image.clipboard_copy.poll() and "FINISHED" in bpy.ops.image.clipboard_copy()
    except RuntimeError:
        return False
    finally:
        bpy.data.images.remove(i)


class AK_OT_copy_frame(bpy.types.Operator):
    "Copier l'image affichée, à la taille de la compo, pour la coller dans un autre logiciel"
    bl_idname = "nemo_kit.copy_frame"
    bl_label = "Copier l'image affichée"
    alpha: BoolProperty(name="Fond transparent", options={"SKIP_SAVE"})

    @classmethod
    def poll(cls, context):
        return bool(context.scene.get("ak_compo"))

    def execute(self, context):
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "image.png")
            photo(context.scene, path, self.alpha)
            done = os.path.exists(path) and gives(context, path)
        if not done:
            self.report({"WARNING"}, "Cet ordinateur ne reçoit pas d'image dans son presse-papiers : utiliser « Enregistrer l'image… »")
            return {"CANCELLED"}
        self.report({"INFO"}, "Image copiée : la coller où l'on veut")
        return {"FINISHED"}


def register():
    bpy.utils.register_class(AK_OT_copy_frame)


def unregister():
    bpy.utils.unregister_class(AK_OT_copy_frame)
