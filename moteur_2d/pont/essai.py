"""L'essai du moteur 2D : blender -b banc.blend --python essai.py -- <bibliothèque ou -> <dossier> [scène,scène] [images] [échelle] [finesse 3D]
Une ligne « BANC {json} » par compo : durées médianes en millisecondes. Sans bibliothèque (-), seulement ce que coûte Blender. Échelle 2 : la même compo dessinée en double, donc en 4K. Finesse 3D : les passages de Blender par image de la scène 3D."""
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
import lit_instants
import moteur
import refus
import tranches_3d

MONTREES = (1, 10, 25, 50, 80)
SERRES = int(os.environ.get("SERRES", tranches_3d.SERRES))       # 0 : une image 3D entre tous les calques, comme le kit
PAS = int(os.environ.get("PAS", 1))                        # sans carte graphique : ne chronométrer qu'une image sur PAS


def ecrit_png(chemin, image):
    """Un PNG 8 bits, sans autre outil"""
    h, l, c = image.shape
    lignes = np.zeros((h, 1 + l * c), np.uint8)
    lignes[:, 1:] = image.reshape(h, -1)
    bloc = lambda nom, d: struct.pack(">I", len(d)) + nom + d + struct.pack(">I", zlib.crc32(nom + d))
    with open(chemin, "wb") as f:
        f.write(b"\x89PNG\r\n\x1a\n" + bloc(b"IHDR", struct.pack(">IIBBBBB", l, h, 8, {3: 2, 4: 6}[c], 0, 0, 0)) + bloc(b"IDAT", zlib.compress(lignes.tobytes(), 3)) + bloc(b"IEND", b""))


def tour(compo, m, images, mesure=None, montre=None, echelle=1, decor=None):
    """Passe les images une fois ; mesure reçoit une ligne de durées par image"""
    s, h = compo.scene, time.perf_counter
    for f in images:
        a = h()
        if m and compo.instants.actif and echelle == 1:             # plusieurs instants par image : tout compte dans « appel »
            sortie = lit_instants.dessine(compo, m, f)
            d = h()
            if mesure is not None:
                mesure.append((0, 0, d - a, *m.temps, d - a))
            if montre:
                montre(f, sortie)
            continue
        s.frame_set(f)
        b = h()
        calques = compo.image()
        if m:
            compo.envoie(m)
        if echelle != 1:
            calques = calques.copy()
            calques["matrice"] *= echelle
        if decor:
            calques = decor.image(m, calques, compo.hauteurs)
        c = h()
        sortie = m.image(calques) if m else None
        d = h()
        if mesure is not None:
            mesure.append((b - a, c - b, d - c, *(m.temps if m else (0, 0, 0, 0)), d - a, *(decor.temps.values() if decor else ())))
        if montre:
            montre(f, sortie)


def enchaine(compo, m, images, decor=None):
    """Le même tour, sans attendre chaque image avant de préparer la suivante, comme dans un film → secondes par image"""
    s, a, vers = compo.scene, time.perf_counter(), m.sortie.copy()
    for f in images:
        if decor:
            s.frame_set(f)
            calques = compo.image()
            compo.envoie(m)
            m.image(decor.image(m, calques, compo.hauteurs), False)
        else:
            lit_instants.dessine(compo, m, f, False)
        m.part()
        while m.en_route > 2:
            m.arrive(vers)
    while m.en_route:
        m.arrive(vers)
    return (time.perf_counter() - a) / len(images)


def passe(nom, chemin, dossier, choix, echelle=1, finesse=16):
    s = bpy.data.scenes[nom]
    t = time.perf_counter()
    compo = lit_compo.ouvre(s)
    ouverture = time.perf_counter() - t
    m = moteur.Moteur(chemin, compo.largeur * echelle, compo.hauteur * echelle) if chemin else None
    decor = tranches_3d.Tranches(compo, finesse, echelle, SERRES) if m and compo.decor else None
    try:
        t, formes = time.perf_counter(), 0
        if m:
            m.fond(*compo.fond)
            formes = compo.envoie(m)
        envoi = time.perf_counter() - t
        toutes, mesure = range(s.frame_start, s.frame_end + 1, PAS), []
        tour(compo, m, toutes, None, None, echelle, decor)                          # à blanc
        tour(compo, m, toutes, mesure, None, echelle, decor)
        if m:
            montrees = [f for f in choix or MONTREES if s.frame_start <= f <= s.frame_end]
            tour(compo, m, montrees, None, lambda f, q: ecrit_png(os.path.join(dossier, f"{nom}_{f}.png"), q[:, :, :3] if compo.fond[3] == 1 else q), echelle, decor)
        q = [round(float(v) * 1000, 3) for v in np.median(np.array(mesure), axis=0)]
        noms = ("frame_set", "lecture", "appel", *moteur.TEMPS, "image", *("3d_" + k for k in (decor.temps if decor else ())))
        d = {k: v for k, v in zip(noms, q) if m or k in ("frame_set", "lecture", "image")}
        if decor:
            d["3d_passages"] = round(d["3d_passages"] / 1000, 3)
        if m and echelle == 1:
            d["enchainees"] = round(enchaine(compo, m, toutes, decor) * 1000, 3)
        d["image_pire"] = round(max(x[7] for x in mesure) * 1000, 3)
        return {"logiciel": "moteur 2d" if m else "blender seul", "scene": nom, "carte": m.carte() if m else None, "echelle": echelle, "images": len(toutes), "calques": len(compo.objets), "envois": formes,
                "points": compo.points(), "lignes": len(compo.tout), "ouverture_ms": round(ouverture * 1000, 1), "envoi_formes_ms": round(envoi * 1000, 2), "ms": d}
    finally:
        if decor:
            decor.ferme()
        compo.ferme()
        if m:
            m.ferme()


def lance(args):
    chemin, dossier, *reste = args
    chemin = "" if chemin == "-" else chemin
    voulues = reste[0].split(",") if reste and reste[0] else None
    choix = [int(f) for f in reste[1].split(",")] if len(reste) > 1 and reste[1] else None
    echelle = int(reste[2]) if len(reste) > 2 and reste[2] else 1
    finesse = int(reste[3]) if len(reste) > 3 and reste[3] else 16
    os.makedirs(dossier, exist_ok=True)
    bon = True
    for nom in sorted(s.name for s in bpy.data.scenes if s.get("ak_compo") and (not voulues or any(s.name.startswith(v) for v in voulues))):
        try:
            r = passe(nom, chemin, dossier, choix, echelle, finesse)
        except (refus.Refus, moteur.Erreur) as e:
            r, bon = {"scene": nom, "refus" if isinstance(e, refus.Refus) else "erreur": str(e)}, False
        print("BANC " + json.dumps(r, ensure_ascii=False), flush=True)
    return bon


if __name__ == "__main__":
    if not lance(sys.argv[sys.argv.index("--") + 1:]):
        sys.exit(1)
