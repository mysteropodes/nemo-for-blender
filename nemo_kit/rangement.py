"""Le dossier où le kit range ses réglages, à part de tous les projets."""
import os
import bpy


def dossier(path=""):
    """Ce dossier, ou un dossier dedans. Deux Blender peuvent le créer au même instant : ce n'est pas une erreur"""
    p = bpy.utils.extension_path_user(__package__, path=path)
    os.makedirs(p, exist_ok=True)
    return p
