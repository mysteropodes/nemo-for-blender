"""Doublure de Pillow : écrit un PNG gris"""
import struct
import zlib


class fromarray:
    def __init__(self, a, mode): self.a = a

    def save(self, p):
        h, w = self.a.shape
        bout = lambda n, d: struct.pack(">I", len(d)) + n + d + struct.pack(">I", zlib.crc32(n + d))
        with open(p, "wb") as f:
            f.write(b"\x89PNG\r\n\x1a\n" + bout(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 0, 0, 0, 0)) + bout(b"IDAT", zlib.compress(b"".join(b"\0" + q.tobytes() for q in self.a))) + bout(b"IEND", b""))
