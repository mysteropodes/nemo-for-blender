"""Écrit nemo_kit/moteurs/LICENCES_3D.txt : la licence de tout ce que contient la bibliothèque nemo_3d, sur chaque système.
python3 licences.py            : à relancer après chaque changement de Cargo.lock
python3 licences.py verifie    : le fichier est-il à jour ?"""
import importlib.util
import os
import sys

ICI = os.path.dirname(os.path.abspath(__file__))
s = importlib.util.spec_from_file_location("licences_2d", os.path.join(ICI, "..", "moteur_2d", "licences.py"))
L = importlib.util.module_from_spec(s)
s.loader.exec_module(L)
L.ICI, L.VERS = ICI, os.path.join(ICI, "..", "nemo_kit", "moteurs", "LICENCES_3D.txt")
L.TETE = """Nemo Kit previews imported 3D models with its own engine (moteur_3d/ in Nemo Kit's repository, GPL-3.0-or-later): nemo_3d_macos_arm64.dylib, nemo_3d_linux_x64.so and nemo_3d_windows_x64.dll. An edition without the library of a system lets Blender draw them there.
Its lighting follows EEVEE, Blender's own engine (Blender Foundation, GPL-2.0-or-later): formulas in moteur_3d/src/modele.wgsl, table of highlights in moteur_3d/src/reflets.bin, after "Real-Time Polygonal-Light Shading with Linearly Transformed Cosines" (Heitz, Dupuy, Hill and Neubelt, 2016).
The library contains the projects below, written in Rust. When a project offers several licences, all its texts are here."""

if __name__ == "__main__":
    t = L.page()
    if sys.argv[1:] == ["verifie"]:
        with open(L.VERS, encoding="utf-8") as f:
            sys.exit(f.read() != t and "LICENCES_3D.txt n'est pas à jour")
    with open(L.VERS, "w", encoding="utf-8", newline="\n") as f:
        f.write(t)
