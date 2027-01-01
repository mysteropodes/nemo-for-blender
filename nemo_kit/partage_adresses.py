"""Travailler à plusieurs : le fichier qui part ne dit pas où le projet est rangé sur cette machine.
Blender note des dossiers que rien ne permet de changer (celui d'un son du montage, celui d'une image rangée dans le projet, le navigateur de fichiers) : on les efface dans le fichier écrit, lettre pour lettre, sans changer sa longueur. Le nom du fichier, lui, reste."""
import mmap
import os
import re
import bpy
from . import projet_lu as P

COURT = 4                                               # plus court, ce n'est le dossier de personne


def dossiers(base):
    """Les dossiers à taire : celui de la personne, celui du projet, ceux des fichiers qu'il cite. Pas celui du partage (base) : les médias s'y retrouvent par leur numéro"""
    L = {os.path.expanduser("~"), os.path.dirname(bpy.data.filepath)}
    L |= {os.path.dirname(P.full(x.filepath, x.library)) for S in (bpy.data.images, bpy.data.sounds, bpy.data.fonts) for x in S if x.filepath and x.filepath != "<builtin>"}
    b = os.path.normpath(base) + os.sep
    return sorted({d for d in map(os.path.normpath, filter(None, L)) if len(d) >= COURT and os.path.isabs(d) and not (d + os.sep).startswith(b)}, key=len, reverse=True)


def efface(chemin, base):
    """Le fichier .blend déjà écrit, sans ces dossiers"""
    if not os.path.getsize(chemin):
        return
    with open(chemin, "r+b") as f, mmap.mmap(f.fileno(), 0) as m:
        for d in dossiers(base):
            for q in {d, d.replace("\\", "/")}:
                b = os.fsencode(q)
                par = re.sub(rb"[^/\\:]", b"_", b)
                i = m.find(b)
                while i >= 0:
                    if m[i + len(b):i + len(b) + 1] in {b"/", b"\\", b"\0"}:
                        m[i:i + len(b)] = par
                    i = m.find(b, i + len(b))
