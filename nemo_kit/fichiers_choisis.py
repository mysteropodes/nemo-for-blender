"""Les fichiers qu'on vient de choisir dans la fenêtre de Blender, ou de lâcher sur la compo"""
import os


def chemins(op):
    return [os.path.join(op.directory, f.name) for f in op.files if f.name] or ([op.filepath] if op.filepath else [])
