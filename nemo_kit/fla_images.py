"""Les images rangées dans un .fla : telles quelles quand ce sont des JPEG, PNG ou GIF ; sinon dans le format sans perte du logiciel, à décoder.
Ce format : un en-tête de 26 octets, puis des morceaux comprimés, chacun précédé de sa longueur. Les couleurs y sont déjà multipliées par la transparence, il faut les diviser."""
import struct
import zlib

FULL, PALETTE = b"\x03\x05", b"\x03\x03"
MOST = 16384 * 16384


def unpack(d, at, packed, size):
    """Les morceaux mis bout à bout → exactement `size` octets"""
    out, z, room = [], zlib.decompressobj() if packed else None, size
    while True:
        n = struct.unpack_from("<H", d, at)[0]
        at += 2
        if not n or room <= 0:
            break
        b = d[at:at + n]
        b = z.decompress(b, room) if z else b[:room]
        out.append(b)
        room, at = room - len(b), at + n
    b = b"".join(out)
    if len(b) != size:
        raise ValueError("image incomplète")
    return b


def decode(d):
    """Une image au format du logiciel → tableau hauteur × largeur × 4 en 8 bits, ou None si ce n'en est pas une"""
    import numpy as np
    if d[:2] not in (FULL, PALETTE):
        return None
    try:
        step, w, h = struct.unpack_from("<HHH", d, 2)
        if not w or not h or w * h > MOST:
            raise ValueError("taille impossible")
        clear = d[24] != 0
        if d[:2] == FULL:
            a = np.frombuffer(unpack(d, 26, d[25] != 0, step * h), np.uint8).reshape(h, step)[:, :w * 4].reshape(h, w, 4)
        else:                                           # chaque pixel est un numéro dans une table de couleurs
            n = struct.unpack_from("<H", d, 25)[0]
            table = np.frombuffer(d, np.uint8, n * 4, 27).reshape(n, 4)
            at = 27 + n * 4
            i = np.frombuffer(unpack(d, at + 1, d[at] != 0, step * h), np.uint8).reshape(h, step)[:, :w]
            a = table[np.minimum(i, n - 1)]
    except (struct.error, zlib.error, IndexError, ValueError) as e:
        print(f"Import .fla : image illisible ({e})")
        return None
    al = a[..., :1].astype(np.uint16) if clear else np.full((h, w, 1), 255, np.uint16)
    rgb = np.minimum((a[..., 1:].astype(np.uint16) * 255 + al // 2) // np.maximum(al, 1), 255)
    return np.concatenate([np.where(al, rgb, 0), al], 2).astype(np.uint8)
