"""Un ProRes dit ses couleurs à deux endroits : une fois pour le fichier, une fois dans chaque image. Blender ne remplit que le premier, et les lecteurs qui regardent le second se trompent de teintes.
Ici : recopier dans chaque image ce que dit le fichier. Rien d'autre ne bouge, ni les pixels, ni la taille du fichier."""
import struct

DANS = {b"moov", b"trak", b"mdia", b"minf", b"stbl"}


def _boites(f, a, b):
    """[(sorte, début du contenu, fin)] entre deux places du fichier"""
    while a + 8 <= b:
        f.seek(a)
        n, k = struct.unpack(">I4s", f.read(8))
        tete = 8
        if n == 1:
            n, tete = struct.unpack(">Q", f.read(8))[0], 16
        n = n or b - a
        if n < tete or a + n > b:
            return
        yield k, a + tete, a + n
        a += n


def _pistes(f, fin):
    """Pour chaque piste, ses boîtes utiles : {sorte: contenu}"""
    def cherche(a, b, d):
        for k, x, y in _boites(f, a, b):
            if k == b"trak":
                e = {}
                cherche(x, y, e)
                out.append(e)
            elif k in DANS:
                cherche(x, y, d)
            elif k in {b"stsd", b"stco", b"co64", b"stsz", b"stsc"}:
                f.seek(x)
                d[k] = f.read(y - x)
    out = []
    cherche(0, fin, {})
    return out


def _places(d):
    """Où commence chaque image dans le fichier"""
    k, forme = (b"co64", "Q") if b"co64" in d else (b"stco", "I")
    n = struct.unpack(">I", d[k][4:8])[0]
    blocs = struct.unpack(f">{n}{forme}", d[k][8:8 + n * struct.calcsize(forme)])
    pareil, m = struct.unpack(">II", d[b"stsz"][4:12])
    tailles = [pareil] * m if pareil else struct.unpack(f">{m}I", d[b"stsz"][12:12 + 4 * m])
    n = struct.unpack(">I", d[b"stsc"][4:8])[0]
    parts = [struct.unpack(">III", d[b"stsc"][8 + 12 * i:20 + 12 * i])[:2] for i in range(n)]
    i = 0
    for p, (premier, par) in enumerate(parts):
        for c in range(premier - 1, parts[p + 1][0] - 1 if p + 1 < n else len(blocs)):
            a = blocs[c]
            for t in tailles[i:i + par]:
                yield a
                a += t
            i += par


def annonce(chemin):
    """→ le nombre d'images complétées. Une image qui dit déjà ses couleurs reste telle quelle"""
    fait = 0
    with open(chemin, "r+b") as f:
        fin = f.seek(0, 2)
        for d in _pistes(f, fin):
            q = d.get(b"stsd", b"")
            i = q.find(b"colrnclc")
            if q[12:14] != b"ap" or i < 0 or not {b"stsz", b"stsc"} <= d.keys() or not d.keys() & {b"stco", b"co64"}:
                continue
            dit = bytes(min(v, 255) for v in struct.unpack(">3H", q[i + 8:i + 14]))
            for a in _places(d):
                f.seek(a)
                t = f.read(8 + 17)
                if t[4:8] == b"icpf" and len(t) == 25 and set(t[22:25]) <= {0, 2}:      # 2 : non précisé
                    f.seek(a + 22)
                    f.write(dit)
                    fait += 1
    return fait
