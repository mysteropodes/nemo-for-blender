"""Ce qu'on montre à l'IA : une image réduite, une vidéo en quelques images. Tout est refait avant de partir : ni le chemin du fichier, ni le lieu, ni la date d'une photo ne s'en vont."""
import base64
import os
import tempfile
import uuid
import bpy
import numpy as np
from . import pixels, rangement
from .film import Echec, Film

COTE, COTE_FILM, VUES = 1280, 768, 8                    # le plus grand côté d'une image, d'une image de vidéo ; combien d'images par vidéo
MOV, IMG = tuple(bpy.path.extensions_movie), tuple(bpy.path.extensions_image)


def lisible(p):
    """Peut-on montrer ce fichier à l'IA ?"""
    return p.lower().endswith(MOV + IMG) and os.path.isfile(p)


def _octets(img, genre):
    p = os.path.join(tempfile.gettempdir(), f"nemo_agent_{uuid.uuid4().hex}" + (".png" if genre == "PNG" else ".jpg"))
    try:
        img.file_format = genre
        img.save(filepath=p, quality=20 if genre == "PNG" else 85)
        with open(p, "rb") as f:
            return "image/png" if genre == "PNG" else "image/jpeg", base64.b64encode(f.read()).decode("ascii")
    finally:
        if os.path.exists(p):
            os.remove(p)


def dessin(a):
    """Un tableau hauteur × largeur × 4, de bas en haut, de 0 à 1 → (genre, base64)"""
    h, w = a.shape[:2]
    trous = bool((a[..., 3] < .99).any())
    img = bpy.data.images.new("Nemo Kit agent", w, h, alpha=trous)
    try:
        img.pixels.foreach_set(np.ascontiguousarray(a, np.float32).ravel())
        return _octets(img, "PNG" if trous else "JPEG")
    finally:
        bpy.data.images.remove(img)


def reduit(a, cote):
    """Le même tableau, son grand côté ramené à cote : la moyenne des points réunis"""
    h, w = a.shape[:2]
    k = max(h, w) / cote
    if k <= 1:
        return a
    for axe, n in ((0, h), (1, w)):
        m = max(1, round(n / k))
        bords = np.floor(np.arange(m) * n / m).astype(int)
        a = np.add.reduceat(a, bords, axis=axe) / np.diff(np.append(bords, n)).reshape((-1, 1, 1) if axe == 0 else (1, -1, 1))
    return a


def image(p):
    img = bpy.data.images.load(p, check_existing=False)
    try:
        w, h = img.size
        if not w or not h or w * h > 200_000_000:
            raise Echec("Image illisible ou trop grande")
        if w * h > (4 * COTE) ** 2:                     # très grande : Blender la réduit d'abord, sans tout étaler en mémoire
            k = 2 * COTE / max(w, h)
            w, h = max(1, round(w * k)), max(1, round(h * k))
            img.scale(w, h)
        a = np.empty(w * h * 4, np.float32)
        img.pixels.foreach_get(a)
        a = reduit(a.reshape(h, w, 4), COTE)
        if img.is_float:                                # EXR, HDR : ses valeurs sont des lumières, pas des couleurs d'écran
            a[..., :3] = np.where(a[..., :3] <= .0031308, a[..., :3] * 12.92, 1.055 * np.maximum(a[..., :3], 0) ** (1 / 2.4) - .055)
        return dessin(np.clip(a, 0, 1))
    finally:
        bpy.data.images.remove(img)


def film(p):
    """Une vidéo → [(seconde, (genre, base64))], réparties du début à la fin"""
    img = bpy.data.images.load(p, check_existing=False)
    f = None
    try:
        img.source = "MOVIE"
        n, ips = max(1, img.frame_duration), 25.0
        try:                                            # la cadence du fichier, pour dire à quelle seconde est chaque image
            c = bpy.data.movieclips.load(p, check_existing=False)
            ips = c.fps or ips
            bpy.data.movieclips.remove(c)
        except RuntimeError:
            pass
        f = Film(img, COTE_FILM)
        L = sorted({1 + round(k * (n - 1) / max(1, min(VUES, n) - 1)) for k in range(min(VUES, n))})
        return [((k - 1) / ips, dessin(np.clip(f.lit(k), 0, 1))) for k in L]
    finally:
        if f:
            f.ferme()
        bpy.data.images.remove(img)


def joint(p):
    """Un fichier joint par la personne → {"nom", "chemin", "film", "vues": [(légende, image)]}"""
    nom = os.path.basename(p)
    if p.lower().endswith(MOV):
        V = film(p)
        return {"nom": nom, "chemin": p, "film": True, "vues": [(f"{s:.1f} s", q) for s, q in V]}
    return {"nom": nom, "chemin": p, "film": False, "vues": [("", image(p))]}


def colle():
    """L'image du presse-papiers, rangée dans un fichier du kit : elle peut devenir un calque, et doit survivre à la séance. None s'il n'y en a pas"""
    avant = set(bpy.data.images)
    try:
        bpy.ops.image.clipboard_paste()
    except RuntimeError:
        return None
    img = next((i for i in bpy.data.images if i not in avant), None)
    if img is None:
        return None
    try:
        w, h = img.size
        a = np.empty(w * h * 4, np.float32)
        img.pixels.foreach_get(a)
        p = os.path.join(rangement.dossier("agent"), f"image_collee_{uuid.uuid4().hex[:8]}.png")
        pixels.png(p, np.flipud(np.round(np.clip(a.reshape(h, w, 4), 0, 1) * 255).astype(np.uint8)))
        return p
    finally:
        bpy.data.images.remove(img)


def legende(J):
    """Ce qu'on écrit sous le message pour dire quelles images sont jointes, dans l'ordre"""
    if not J:
        return ""
    L = [f"« {j['nom']} » : vidéo sans le son, en {len(j['vues'])} images prises à {', '.join(t for t, _q in j['vues'])}" if j["film"] else f"« {j['nom']} » : une image" for j in J]
    return "\n\n[Fichiers joints, dans l'ordre des images : " + " ; ".join(L) + "]"
