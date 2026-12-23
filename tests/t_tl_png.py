"""Écriture PNG de pixels.py : relue à l'identique, en 8 et 16 bits, de 1 à 4 canaux."""
import os, struct, sys, zlib; sys.path.insert(0, os.environ["AK_TESTS"])
import numpy as np
from commun import *
from bl_ext.user_default.nemo_kit import pixels
def lu(p):
    """Lecteur minimal, écrit à part : en-tête, données, filtre « à gauche »"""
    b, i, D = open(p, "rb").read(), 8, b""
    while i < len(b):
        n, t = struct.unpack(">I4s", b[i:i + 8]); d = b[i + 8:i + 8 + n]; assert struct.unpack(">I", b[i + 8 + n:i + 12 + n])[0] == zlib.crc32(t + d); i += 12 + n
        if t == b"IHDR": w, h, deep, c = struct.unpack(">IIBB", d[:10])
        if t == b"IDAT": D += d
    ch = {0: 1, 4: 2, 2: 3, 6: 4}[c]; k = ch * deep // 8; q = np.frombuffer(zlib.decompress(D), "u1").reshape(h, 1 + w * k); assert (q[:, 0] == 1).all()
    a = np.cumsum(q[:, 1:].reshape(h, w, k), axis=1, dtype="u1").reshape(h, w * k); return a.reshape(h, w, ch) if deep == 8 else np.frombuffer(a.tobytes(), ">u2").reshape(h, w, ch)
g = np.random.default_rng(3)
for t, m in ((np.uint8, 255), (np.uint16, 65535)):
    for n in (1, 2, 3, 4):
        a = g.integers(0, m + 1, (17, 23, n)).astype(t); p = OUT + "/essai.png"; pixels.png(p, a); ok(f"{t.__name__}, {n} canaux", (lu(p) == a).all())
i = bpy.data.images.load(OUT + "/essai.png", check_existing=False); ok("et Blender l'ouvre", tuple(i.size) == (23, 17), tuple(i.size))
print("FIN")
