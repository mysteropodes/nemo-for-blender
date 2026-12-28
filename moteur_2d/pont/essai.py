"""L'essai du moteur 2D : blender -b banc.blend --python essai.py -- <bibliothèque ou -> <dossier> [scène,scène] [images] [échelle]
Une ligne « BANC {json} » par compo : durées médianes en millisecondes. Sans bibliothèque (-), seulement ce que coûte Blender. Échelle 2 : la même compo dessinée en double, donc en 4K."""
import json
import os
import struct
import sys
import time
import zlib
import numpy as np
import bpy
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import lit_compo
import moteur
import refus

MONTREES = (1, 10, 25, 50, 80)


def ecrit_png(chemin, image):
    """Un PNG 8 bits, sans autre outil"""
    h, l, c = image.shape
    lignes = np.zeros((h, 1 + l * c), np.uint8)
    lignes[:, 1:] = image.reshape(h, -1)
    bloc = lambda nom, d: struct.pack(">I", len(d)) + nom + d + struct.pack(">I", zlib.crc32(nom + d))
    with open(chemin, "wb") as f:
        f.write(b"\x89PNG\r\n\x1a\n" + bloc(b"IHDR", struct.pack(">IIBBBBB", l, h, 8, {3: 2, 4: 6}[c], 0, 0, 0)) + bloc(b"IDAT", zlib.compress(lignes.tobytes(), 3)) + bloc(b"IEND", b""))


def tour(compo, m, images, mesure=None, montre=None, echelle=1):
    """Passe les images une fois ; mesure reçoit une ligne de durées par image"""
    s, h = compo.scene, time.perf_counter
    for f in images:
        a = h()
        s.frame_set(f)
        b = h()
        calques = compo.image()
        if echelle != 1:
            calques = calques.copy()
            calques["matrice"] *= echelle
        c = h()
        sortie = m.image(calques) if m else None
        d = h()
        if mesure is not None:
            mesure.append((b - a, c - b, d - c, *(m.temps if m else (0, 0, 0, 0)), d - a))
        if montre:
            montre(f, sortie)


def passe(nom, chemin, dossier, choix, echelle=1):
    s = bpy.data.scenes[nom]
    t = time.perf_counter()
    compo = lit_compo.ouvre(s)
    ouverture = time.perf_counter() - t
    m = moteur.Moteur(chemin, compo.largeur * echelle, compo.hauteur * echelle) if chemin else None
    try:
        t = time.perf_counter()
        if m:
            m.fond(*compo.fond)
            for numero, tailles, points in compo.formes:
                m.forme(numero, tailles, points)
        envoi = time.perf_counter() - t
        toutes, mesure = range(s.frame_start, s.frame_end + 1), []
        tour(compo, m, toutes, None, None, echelle)                          # à blanc
        tour(compo, m, toutes, mesure, None, echelle)
        if m:
            montrees = [f for f in choix or MONTREES if s.frame_start <= f <= s.frame_end]
            tour(compo, m, montrees, None, lambda f, q: ecrit_png(os.path.join(dossier, f"{nom}_{f}.png"), q[:, :, :3] if compo.fond[3] == 1 else q), echelle)
        q = [round(float(v) * 1000, 3) for v in np.median(np.array(mesure), axis=0)]
        noms = ("frame_set", "lecture", "appel", *moteur.TEMPS, "image")
        d = {k: v for k, v in zip(noms, q) if m or k in ("frame_set", "lecture", "image")}
        d["image_pire"] = round(max(x[-1] for x in mesure) * 1000, 3)
        return {"logiciel": "moteur 2d" if m else "blender seul", "scene": nom, "carte": m.carte() if m else None, "echelle": echelle, "images": len(toutes), "calques": len(compo.objets), "formes": len(compo.formes),
                "points": sum(len(p) for _n, _t, p in compo.formes), "ouverture_ms": round(ouverture * 1000, 1), "envoi_formes_ms": round(envoi * 1000, 2), "ms": d}
    finally:
        if m:
            m.ferme()


def lance(args):
    chemin, dossier, *reste = args
    chemin = "" if chemin == "-" else chemin
    voulues = reste[0].split(",") if reste and reste[0] else None
    choix = [int(f) for f in reste[1].split(",")] if len(reste) > 1 and reste[1] else None
    echelle = int(reste[2]) if len(reste) > 2 and reste[2] else 1
    os.makedirs(dossier, exist_ok=True)
    bon = True
    for nom in sorted(s.name for s in bpy.data.scenes if s.get("ak_compo") and (not voulues or any(s.name.startswith(v) for v in voulues))):
        try:
            r = passe(nom, chemin, dossier, choix, echelle)
        except (refus.Refus, moteur.Erreur) as e:
            r, bon = {"scene": nom, "refus" if isinstance(e, refus.Refus) else "erreur": str(e)}, False
        print("BANC " + json.dumps(r, ensure_ascii=False), flush=True)
    return bon


if __name__ == "__main__":
    if not lance(sys.argv[sys.argv.index("--") + 1:]):
        sys.exit(1)
