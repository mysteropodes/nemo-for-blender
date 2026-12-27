"""Écrire des PNG, connaître la taille d'une image sans l'ouvrir, et ranger les images tirées d'un document (SVG, .ai, PSD).
Les fichiers ne vont que dans le dossier d'extraction, avec un nom assaini."""
import os
import re
import struct
import zlib
import bpy


def safe(name, default="image"):
    s = re.sub(r"[^\w \-()]", "_", str(name or ""), flags=re.UNICODE).strip(" ._")[:60]
    return s if s and s.upper() not in {"CON", "PRN", "AUX", "NUL"} else default


def poids(n):
    """Un poids de fichier qui se lit : 84.2 Ko, 1.1 Mo. n : en octets"""
    return f"{n / 1e6:.1f} Mo" if n >= 999500 else f"{n / 1000:.3g} Ko"


def relit(img):
    """Relire l'image sur le disque. Blender oublie alors où en est une suite d'images et cherche « 0000.png », en rose, jusqu'au changement d'image : la signaler comme changée la recale"""
    img.reload()
    img.update_tag()


def png(path, a, icc=None):
    """a : tableau numpy hauteur × largeur × (1 à 4), en 8 ou 16 bits"""
    import numpy as np
    deep = a.dtype == np.uint16
    h, w, n = a.shape
    px = n * (2 if deep else 1)                         # octets par pixel
    octets = np.frombuffer(a.astype(">u2" if deep else "u1").tobytes(), "u1").reshape(h, w * px)
    left = np.pad(octets, ((0, 0), (px, 0)))[:, :-px]
    lines = np.insert(octets - left, 0, 1, axis=1)      # chaque ligne annonce son filtre ; 1 = écart avec le pixel de gauche, léger et rapide
    color = {1: 0, 2: 4, 3: 2, 4: 6}[n]                 # gris, gris et alpha, couleurs, couleurs et alpha
    parts = (b"IHDR", struct.pack(">2I5B", w, h, 16 if deep else 8, color, 0, 0, 0)), (b"IDAT", zlib.compress(lines.tobytes(), 3)), (b"IEND", b"")
    with open(path, "wb") as f:
        f.write(b"\x89PNG\r\n\x1a\n")
        for name, data in parts:
            f.write(struct.pack(">I", len(data)) + name + data + struct.pack(">I", zlib.crc32(name + data)))


def read_png(path):
    """Image relue par Blender, sans conversion de couleur → tableau hauteur × largeur × 4, de 0 à 1, première ligne en haut"""
    import numpy as np
    img = bpy.data.images.load(path, check_existing=False)
    try:
        img.colorspace_settings.name, img.alpha_mode = "Non-Color", "CHANNEL_PACKED"
        w, h = img.size
        a = np.empty(w * h * 4, np.float32)
        img.pixels.foreach_get(a)
        return a.reshape(h, w, 4)[::-1].copy()
    finally:
        bpy.data.images.remove(img)


def kind(d):
    """Extension d'une image d'après ses premiers octets"""
    for sign, ext in ((b"\x89PNG", ".png"), (b"\xff\xd8", ".jpg"), (b"GIF8", ".gif"), (b"II*\0", ".tif"), (b"MM\0*", ".tif"), (b"BM", ".bmp"), (b"\0\0\0\x0cjP", ".jp2")):
        if d.startswith(sign):
            return ext
    return ".webp" if d[:4] == b"RIFF" and d[8:12] == b"WEBP" else ""


def size(d):
    """(largeur, hauteur) lue dans l'en-tête, ou None"""
    k = kind(d)
    try:
        if k == ".png":
            return struct.unpack(">II", d[16:24])
        if k == ".gif":
            return struct.unpack("<HH", d[6:10])
        if k == ".bmp":
            w, h = struct.unpack("<ii", d[18:26])
            return w, abs(h)
        if k == ".jpg":
            i = 2
            while i < len(d) - 9:
                if d[i] != 0xFF:
                    i += 1
                    continue
                m = d[i + 1]
                if 0xC0 <= m <= 0xCF and m not in (0xC4, 0xC8, 0xCC):
                    h, w = struct.unpack(">HH", d[i + 5:i + 9])
                    return w, h
                i += 2 if m in (0xFF, 1) or 0xD0 <= m <= 0xD9 else 2 + struct.unpack(">H", d[i + 2:i + 4])[0]
        if k == ".webp":
            if d[12:16] == b"VP8X":
                return 1 + int.from_bytes(d[24:27], "little"), 1 + int.from_bytes(d[27:30], "little")
            if d[12:16] == b"VP8L":
                v = int.from_bytes(d[21:25], "little")
                return 1 + (v & 0x3FFF), 1 + (v >> 14 & 0x3FFF)
            return struct.unpack("<H", d[26:28])[0] & 0x3FFF, struct.unpack("<H", d[28:30])[0] & 0x3FFF
    except (struct.error, IndexError):
        pass
    return None


def size_of(path):
    with open(path, "rb") as f:
        s = size(f.read(1 << 20))
    if s:
        return s
    try:
        img = bpy.data.images.load(path, check_existing=True)
        s = tuple(img.size)
        if not img.users:
            bpy.data.images.remove(img)
        return s if s[0] and s[1] else None
    except RuntimeError:
        return None


class Store:
    """Dossier où vont les images tirées d'un document : « <fichier> - éléments » à côté du projet Blender, ou un dossier temporaire et l'image est alors incluse dans le projet"""

    def __init__(self, path):
        stem = safe(os.path.splitext(os.path.basename(path))[0], "document")
        self.pack = not bpy.data.filepath
        root = bpy.app.tempdir if self.pack else os.path.dirname(bpy.data.filepath)
        self.stem, self.root, self._dir, self.used = stem, root, None, set()

    @property
    def dir(self):
        if self._dir is None:
            for i in range(1, 1000):                    # jamais dans un dossier qui existe déjà
                d = os.path.join(self.root, f"{self.stem} - éléments" + (f" {i}" if i > 1 else ""))
                try:
                    os.makedirs(d)
                    self._dir = d
                    break
                except FileExistsError:
                    continue
                except OSError:                         # projet dans un dossier protégé
                    self.root, self.pack = bpy.app.tempdir, True
        return self._dir

    def file(self, name, ext=".png"):
        base = safe(name)
        n, i = base, 2
        while (n + ext).lower() in self.used:
            n, i = f"{base} {i}", i + 1
        self.used.add((n + ext).lower())
        return os.path.join(self.dir, n + ext)

    def bytes(self, data, name):
        """Range un fichier image tel quel → (chemin, taille) ; (vide, None) si ce n'est pas une image"""
        ext, s = kind(data[:16]), size(data)
        if not ext or not s and ext != ".tif" and ext != ".jp2":
            return "", None
        p = self.file(name, ext)
        with open(p, "wb") as f:
            f.write(data)
        return p, s or size_of(p)

    def array(self, a, name):
        p = self.file(name)
        png(p, a)
        return p, (a.shape[1], a.shape[0])

    def keep(self, images):
        """Projet pas encore enregistré : les images y sont incluses, le dossier temporaire peut disparaître"""
        if self.pack and self._dir:
            for i in images:
                if i.packed_file is None and bpy.path.abspath(i.filepath).startswith(self._dir):
                    i.pack()
