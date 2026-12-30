"""Les documents que le kit sait ouvrir, par extension, et ce qu'on apprend d'un fichier sans l'ouvrir dans Blender"""
import os


VECTOR = (".ai", ".ait", ".pdf", ".svg")
LAYERED = (".psd", ".psb")
OLD = (".eps",)
TIMED = (".fla",)                                       # plusieurs scènes animées : toujours de nouvelles compos (import_fla.py)
PLAYED = (".riv",)                                     # joués par leur propre moteur (rive_calque.py)
DATA = (".json", ".csv", ".tsv")                       # lus par les expressions (donnees.py)
MODELS = (".glb", ".gltf", ".fbx", ".obj")               # en volume : un calque 3D (modele3d.py)
DOCS = VECTOR + LAYERED + OLD


def numbers(path):
    """Les numéros des images de cette suite, dans l'ordre"""
    base, ext = os.path.splitext(os.path.basename(path))
    base, ext = base.rstrip("0123456789"), ext.lower()
    return sorted(int(f[len(base):-len(ext)]) for f in os.listdir(os.path.dirname(path))
                  if f.startswith(base) and f.lower().endswith(ext) and f[len(base):-len(ext)].isdigit())


def readable(path):
    """Ce fichier contient-il du son ?"""
    import aud
    try:
        return aud.Sound(path).specs[1] > 0
    except Exception:
        return False
