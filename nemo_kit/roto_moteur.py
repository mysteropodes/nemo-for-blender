"""Le détourage automatique : écrire les images de la vidéo, les confier à un modèle local dans un autre programme, et garder le même sujet d'une image à l'autre.
Deux modèles : Vision, livré avec macOS, et SAM 2, si l'utilisateur donne son Python et son fichier de modèle. Rien ne quitte l'ordinateur."""
import json
import os
import shutil
import subprocess
import tempfile
import time
import bpy
import numpy as np
from . import ipad, machine
from .film import Echec

ICI = os.path.dirname(os.path.abspath(__file__))
COTE = 1280                                             # plus grand côté des images données au modèle : au-delà, il n'y gagne rien
LOT = 40                                                # images par programme lancé : il rend sa mémoire en partant


def choisi():
    """(python, modèle) de SAM 2 si les deux sont donnés, sinon None"""
    a = bpy.context.preferences.addons.get(__package__)
    p, m = (bpy.path.abspath(a.preferences.roto_python), bpy.path.abspath(a.preferences.roto_modele)) if a else ("", "")
    return (p, m) if os.path.isfile(p) and os.path.isfile(m) else None


def pret():
    """Pourquoi le détourage ne peut pas marcher ici, ou une chaîne vide"""
    if machine.IPAD:
        return ipad.sans_programme("Le détourage")
    if choisi():
        return ""
    if not machine.MAC:
        return "Sur ce système, le détourage demande SAM 2 : donner son Python et son modèle dans les préférences de Nemo Kit"
    import platform
    return "" if int((platform.mac_ver()[0] or "0").split(".")[0]) >= 14 else "Le détourage demande macOS 14 ou plus récent, ou SAM 2 dans les préférences de Nemo Kit"


def ecrit(a, p, sorte="JPEG"):
    """Un tableau hauteur × largeur × 4 → un fichier. Posé d'un coup : l'autre programme ne le lit jamais à moitié écrit"""
    g = bpy.data.images.new("ak_roto", a.shape[1], a.shape[0], alpha=False)
    try:
        g.pixels.foreach_set(a.astype(np.float32).ravel())
        g.filepath_raw, g.file_format = p + ".tmp", sorte
        g.save(quality=92 if sorte == "JPEG" else 15)
        os.replace(p + ".tmp", p)
    finally:
        bpy.data.images.remove(g)


def relit(p):
    """Un masque → hauteur × largeur, de 0 à 1"""
    g = bpy.data.images.load(p, check_existing=False)
    try:
        a = np.empty(len(g.pixels), np.float32)
        g.pixels.foreach_get(a)
        return a.reshape(g.size[1], g.size[0], 4)[..., 0].copy()
    finally:
        bpy.data.images.remove(g)


def garde(M, avant):
    """Parmi les sujets de cette image, ceux qui continuent le sujet d'avant. M : masques ; rend leurs rangs"""
    A = avant[::4, ::4] > .5
    out = []
    for i, m in enumerate(M):
        B = m[::4, ::4] > .5
        commun = (A & B).sum()
        if commun > .5 * max(1, B.sum()) or commun > .5 * max(1, A.sum()):
            out.append(i)
    return out


def serre(m):
    """Le contour rentré d'une case : sans cela, un filet de l'ancien fond reste autour du sujet"""
    a = np.pad(m, 1, mode="edge")
    a = np.minimum.reduce([a[1:-1, 1:-1], a[:-2, 1:-1], a[2:, 1:-1], a[1:-1, :-2], a[1:-1, 2:]])
    return np.clip((a - .3) / .6, 0, 1)


class Travail:
    """Un détourage en cours : son dossier de passage, et le programme lancé"""

    def __init__(self):
        self.d = tempfile.mkdtemp(prefix="nemo_roto_")
        self.images, self.masques, self.p = os.path.join(self.d, "images"), os.path.join(self.d, "masques"), None
        os.mkdir(self.images)
        os.mkdir(self.masques)

    def lance(self, args):
        self.arrete()
        with open(os.path.join(self.d, "journal.txt"), "ab") as j:
            self.p = subprocess.Popen(args, stdin=subprocess.DEVNULL, stdout=j, stderr=j, cwd=self.d, **machine.HUSH)

    def vision(self, K):
        self.lance(["/usr/bin/osascript", "-l", "JavaScript", os.path.join(ICI, "roto_vision.js"), self.images, self.masques, ",".join(f"{k:05d}" for k in K)])

    def sam(self, ici, points):
        python, modele = choisi()
        t = os.path.join(self.d, "travail.json")
        with open(t, "w", encoding="utf-8") as f:
            json.dump({"image": ici, "points": points}, f)
        self.lance([python, os.path.join(ICI, "roto_sam2.py"), modele, self.images, self.masques, t])

    def fait(self, k):
        return os.path.exists(os.path.join(self.masques, f"{k:05d}.ok"))

    def rendu(self, k):
        """Les masques de l'image k, ou None s'ils ne sont pas encore là"""
        p = os.path.join(self.masques, f"{k:05d}.ok")
        if not self.fait(k):
            if self.p and self.p.poll() is not None and not self.fait(k):      # relu après coup : il a pu finir entre les deux
                raise Echec(self.pourquoi())
            return None
        with open(p, encoding="utf-8") as f:
            return [os.path.join(self.masques, f"{k:05d}_{i + 1}.png") for i in range(int(f.read() or 0))]

    def pourquoi(self):
        for n in ("masques/erreur.txt", "journal.txt"):
            p = os.path.join(self.d, n)
            if os.path.exists(p):
                with open(p, encoding="utf-8", errors="replace") as f:
                    L = [q.strip() for q in f if q.strip()]
                if L:
                    print("Détourage :", "\n".join(L))
                    return f"Le modèle s'est arrêté : {L[-1][:160]}"
        return "Le modèle s'est arrêté sans rien dire"

    def arrete(self):
        if self.p and self.p.poll() is None:
            self.p.terminate()
            try:
                self.p.wait(3)
            except subprocess.TimeoutExpired:
                self.p.kill()
        self.p = None

    def ferme(self):
        self.arrete()
        shutil.rmtree(self.d, ignore_errors=True)       # le dossier de passage, créé ici


def detoure(travail, film, K, ici, sujet, points, sortie):
    """Détoure le sujet sur les images K et range les masques dans sortie : m_00001.png… Générateur : rend l'avancement, de 0 à 1.
    sujet : son masque à l'image ici (Vision) ; points : les clics (SAM 2)"""
    ordre = [k for k in K if k >= ici] + [k for k in reversed(K) if k < ici]
    avec_sam, n = choisi() is not None, len(ordre)
    ecrites = lancees = 0
    avant = depart = sujet
    attente = time.monotonic()
    for i, k in enumerate(ordre):
        while True:
            if ecrites < n and (avec_sam or ecrites < i + 2 * LOT):      # on prend un peu d'avance, sans remplir le disque
                p = os.path.join(travail.images, f"{ordre[ecrites]:05d}.jpg")
                if not os.path.exists(p):
                    ecrit(film.lit(ordre[ecrites]), p)
                ecrites += 1
                attente = time.monotonic()
            if avec_sam and ecrites == n and not lancees:
                travail.sam(ici, points)
                lancees = n
            elif not avec_sam and i >= lancees:
                lot = [q for q in ordre[lancees:lancees + LOT] if not travail.fait(q)]      # l'image du clic est déjà faite
                if lot:
                    travail.vision(lot)
                lancees = min(n, lancees + LOT)
            L = travail.rendu(k) if lancees > i else None
            if L is not None:
                break
            if time.monotonic() - attente > 600:
                raise Echec("Le modèle ne répond plus")
            yield (ecrites * (.4 if avec_sam else .2) + i * (.6 if avec_sam else .8)) / n
            if ecrites >= n or ecrites >= i + 2 * LOT:
                time.sleep(.004)
        attente = time.monotonic()
        if k == ici - 1:                                # on repart du clic, vers le début
            avant = depart
        M = [relit(p) for p in L]
        G = list(range(len(M))) if avec_sam else garde(M, avant)
        but = os.path.join(sortie, f"m_{k:05d}.png")
        m = np.max([M[g] for g in G], 0) if G else np.zeros((film.lh, film.lw), np.float32)      # plusieurs sujets réunis, ou aucun : il est sorti de l'image
        b = serre(m)
        ecrit(np.dstack([b, b, b, np.ones_like(b)]), but, "PNG")
        if G and m.max() > .5:
            avant = m
        for p in (*L, os.path.join(travail.images, f"{k:05d}.jpg") if not avec_sam else ""):
            if p:
                os.remove(p)
        yield (ecrites * (.4 if avec_sam else .2) + (i + 1) * (.6 if avec_sam else .8)) / n
