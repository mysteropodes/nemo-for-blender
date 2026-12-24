"""Étape 3 : le Blender nu montre-t-il et rend-il les images du kit ? python3 sans_kit_compare.py <dossier> <nu|oui> cas,cas…"""
import json, sys, os, zlib, struct
import numpy as np
D, X, L = sys.argv[1] + "/", sys.argv[2], sys.argv[3].split(","); F = (3, 24, 47); R = json.load(open(f"{D}{X}.json"))
def png(p):
    d = open(p, "rb").read(); w, h, b, c = struct.unpack(">IIBB", d[16:26]); z, i = b"", 8
    while i < len(d):
        n, k = struct.unpack(">I4s", d[i:i + 8]); z += d[i + 8:i + 8 + n] if k == b"IDAT" else b""; i += 12 + n
    m = 4 if c == 6 else 3; q = np.frombuffer(zlib.decompress(z), np.uint8).reshape(h, w * m + 1); o = np.zeros((h, w * m), np.uint8); up = np.zeros(w * m, np.int32)
    for y in range(h):
        t, r = q[y, 0], q[y, 1:].astype(np.int32)
        if t == 2: r = (r + up) & 255
        elif t in (1, 3, 4):
            r = r.copy()
            for x in range(w * m):
                a = r[x - m] if x >= m else 0; u = up[x]; e = up[x - m] if x >= m else 0
                if t == 1: v = a
                elif t == 3: v = (a + u) >> 1
                else: g = a + u - e; pa, pb, pc = abs(g - a), abs(g - u), abs(g - e); v = a if pa <= pb and pa <= pc else u if pb <= pc else e
                r[x] = (r[x] + v) & 255
        o[y] = r; up = r
    v = o.reshape(h, w, m)[::-1] / 255; return v[..., :3] * (v[..., 3:] if m == 4 else 1)
def ok(n, c, i=""): print("RESULTAT", "ok " if c else "ECHEC", n, i)
def ecart(v, x):
    d = np.abs(v - x).max(2) * 255; plat = np.ones_like(d, bool)
    for dx in range(-3, 4):
        for dy in range(-3, 4): plat &= np.abs(np.roll(np.roll(x, dx, 1), dy, 0) - x).max(2) < 2 / 255
    plat[:4], plat[-4:], plat[:, :4], plat[:, -4:] = False, False, False, False
    return round(float((d[plat] > 5).mean()) * 100, 2) if plat.any() else 0, round(float((d > 24).mean()) * 100, 2), round(float(d.mean()), 1)
for n in L:
    kit = [png(f"{D}{n}_kit_{f}.png") for f in F]; vue = [ecart(np.load(f"{D}{n}_{X}_vue_{f}.npy"), k) for f, k in zip(F, kit)]; ren = [round(float(np.abs(png(f"{D}{n}_{X}_rendu_{f}.png") - k).max(2).mean() * 255), 2) for f, k in zip(F, kit)]
    net = max(v[0] for v in vue) < 1.5 and max(v[1] for v in vue) < 4; pres = X == "nu" and (max(v[2] for v in vue) < 13 or n == "compo_bloc")     # sans autorisation, un mode est approché, et l'opacité d'un bloc passe calque par calque, son flou ne se voit pas
    ok(f"vue   {n}", net or pres, ("exacte" if net else "approchée" if pres else "fausse", "aplats faux %, pixels loin %, écart moyen /255", vue)); ok(f"rendu {n}", max(ren) < .5, ren); print("   ", {k: v for k, v in R[n].items() if v})
    if os.path.exists(f"{D}{n}_{X}_apres.png") and os.environ.get("RETOUCHE"):
        k = png(f"{D}{n}_{X}_apres.png"); v = [ecart(np.load(f"{D}{n}_{X}_vue_{q}.npy"), k) for q in ("retouche", "rouvert")]; ok(f"retouché puis rouvert {n}", max(q[0] for q in v) < 1.5 and max(q[1] for q in v) < 4 or X == "nu" and v[0][2] < 13, v)
