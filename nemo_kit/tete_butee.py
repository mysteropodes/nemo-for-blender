"""La butée de la tête de lecture : elle ne va pas avant le début de la compo, sinon le timecode devient négatif.
Qui veut aller avant coche « Permettre les images négatives » dans les préférences de Blender : la butée s'efface."""
import bpy


def tient(s, f):
    """L'image demandée, ou le début de la compo si elle est avant"""
    return f if bpy.context.preferences.edit.use_negative_frames else max(s.frame_start, f)
