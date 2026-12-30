"""Un rendu à plusieurs machines : vérifier une image reçue sans l'ouvrir. Sa sorte, sa taille et sa forme doivent être celles qu'on attendait ; un PNG est relu en entier et réécrit sans rien d'autre que ses points et ses couleurs."""
import struct
import zlib

SIGNE = b"\x89PNG\r\n\x1a\n"
COULEURS = {b"cICP": 4, b"iCCP": 8192, b"sRGB": 1, b"gAMA": 4, b"cHRM": 32, b"pHYs": 9}        # ce qu'on garde en plus des points, et sa taille au plus
TOURS = {2: 3, 6: 4}                                    # sorte de couleur d'un PNG : nombres par point


class Mauvaise(ValueError):
    pass


def png(b, w, h, bits, alpha, nu=False):
    """Un PNG de cette taille → le même, sans texte ni restes. nu : sans ses couleurs non plus"""
    if b[:8] != SIGNE:
        raise Mauvaise("ce n'est pas un PNG")
    i, garde, points, tete = 8, [], [], None
    while i + 12 <= len(b):
        n, t = struct.unpack_from(">I4s", b, i)
        d = b[i + 8:i + 8 + n]
        if len(d) != n or i + 12 + n > len(b) or struct.unpack_from(">I", b, i + 8 + n)[0] != zlib.crc32(t + d):
            raise Mauvaise("image abîmée")
        i += 12 + n
        if (tete is None) != (t == b"IHDR"):
            raise Mauvaise("image abîmée")
        if t == b"IHDR":
            tete = d
        elif t == b"IDAT":
            points.append(d)
        elif t == b"IEND":
            break
        elif t in COULEURS and not nu and n <= COULEURS[t] and not points and t not in {k for k, _d in garde}:
            garde.append((t, d))
    else:
        raise Mauvaise("image coupée")
    sorte = 6 if alpha else 2
    if tete != struct.pack(">IIBBBBB", w, h, bits, sorte, 0, 0, 0):
        raise Mauvaise("une image d'une autre taille")
    ligne = 1 + w * TOURS[sorte] * bits // 8
    try:
        z = zlib.decompressobj()
        p = z.decompress(b"".join(points), ligne * h + 1)
    except zlib.error as e:
        raise Mauvaise("image abîmée") from e
    if len(p) != ligne * h or not z.eof or z.unused_data or any(x > 4 for x in p[::ligne]):
        raise Mauvaise("image abîmée")
    return SIGNE + b"".join(struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d)) for t, d in ((b"IHDR", tete), *garde, (b"IDAT", b"".join(points)), (b"IEND", b"")))


def _exr(b):
    """Largeur et hauteur écrites dans l'en-tête d'un EXR"""
    if b[:4] != b"\x76\x2f\x31\x01":
        raise Mauvaise("ce n'est pas un EXR")
    i = 8
    while b[i:i + 1] not in (b"\0", b""):
        j = b.index(b"\0", i)
        k = b.index(b"\0", j + 1)
        n = struct.unpack_from("<I", b, k + 1)[0]
        if b[i:j] == b"dataWindow" and n == 16:
            x0, y0, x1, y1 = struct.unpack_from("<4i", b, k + 5)
            return x1 - x0 + 1, y1 - y0 + 1
        i = k + 5 + n
    raise Mauvaise("image abîmée")


def _tiff(b):
    if b[:4] not in (b"II*\0", b"MM\0*"):
        raise Mauvaise("ce n'est pas un TIFF")
    o = "<" if b[:1] == b"I" else ">"
    i, taille = struct.unpack_from(o + "I", b, 4)[0], {}
    for k in range(struct.unpack_from(o + "H", b, i)[0]):
        quoi, sorte = struct.unpack_from(o + "HH", b, i + 2 + 12 * k)
        if quoi in (256, 257) and sorte in (3, 4):
            taille[quoi] = struct.unpack_from(o + ("H" if sorte == 3 else "I"), b, i + 10 + 12 * k)[0]
    return taille.get(256), taille.get(257)


def _jpeg(b):
    if b[:3] != b"\xff\xd8\xff" or b[-2:] != b"\xff\xd9":
        raise Mauvaise("ce n'est pas un JPEG entier")
    i = 2
    while b[i] == 0xff:
        if b[i + 1] in (0xc0, 0xc1, 0xc2):
            return struct.unpack_from(">HH", b, i + 5)[::-1]
        i += 2 + struct.unpack_from(">H", b, i + 2)[0]
    raise Mauvaise("image abîmée")


AUTRES = {"EXR16": _exr, "EXR32": _exr, "TIFF16": _tiff, "JPEG": _jpeg}


def verifie(b, genre, w, h, film=False):
    """genre : une clé d'export_images. film : l'image ne sert qu'à faire un film → les octets à garder. Lève Mauvaise"""
    if genre in ("PNG8", "PNG16", "FOND8"):
        return png(b, w, h, 16 if genre == "PNG16" else 8, genre != "FOND8", film)
    try:
        taille = AUTRES[genre](b)
    except (struct.error, IndexError, ValueError) as e:
        raise e if isinstance(e, Mauvaise) else Mauvaise("image abîmée") from e
    if tuple(taille) != (w, h):
        raise Mauvaise("une image d'une autre taille")
    return b


def numero(n):
    """Le numéro d'une image, écrit comme Blender dans un nom de fichier"""
    return f"{'-' if n < 0 else ''}{abs(n):04d}"
