"""Import .psd et .psb : de petits documents fabriqués ici, toutes compressions et profondeurs"""
GARDE = "Fond|Forme|Dossier|Copie|Produit|Base|Niveaux|Dedans"
DIT = {"réglage": ("adjustment", "调整"), "(masque)": ("(mask)", "（蒙版）"), "Groupe masqué (masque)": ("Groupe masqué (mask)", "Groupe masqué （蒙版）")}
import os, sys; sys.path.insert(0, os.environ["AK_TESTS"]); from commun import *
import struct, zlib, random, time
import numpy as np
from bl_ext.user_default.nemo_kit import build2d, icc, import_psd, pixels, precomp
from bl_ext.user_default.nemo_kit.shapes2d import to_linear, to_srgb
W, H = 480, 270
P = struct.pack
def rle(ligne):
    out, i, n = bytearray(), 0, len(ligne)
    while i < n:
        j = i
        while j < n and ligne[j] == ligne[i] and j - i < 128: j += 1
        if j - i > 2: out += bytes([257 - (j - i), ligne[i]]); i = j; continue
        j = i + 1
        while j < n and j - i < 128 and not (j + 2 < n and ligne[j] == ligne[j + 1] == ligne[j + 2]): j += 1
        out += bytes([j - i - 1]) + ligne[i:j]; i = j
    return bytes(out)
def canal(a, how, depth, big):
    """a : h × w en 8 bits → octets du canal, compression comprise"""
    if depth == 16: a = a.astype(np.uint16) * 257
    if depth == 32: a = (a / 255).astype(np.float32)
    h, w = a.shape; brut = a.astype({8: "u1", 16: ">u2", 32: ">f4"}[depth])
    if how == 0: return P(">H", 0) + brut.tobytes()
    if how == 1: L = [rle(brut[i].tobytes()) for i in range(h)]; return P(">H", 1) + b"".join(P(">I" if big else ">H", len(l)) for l in L) + b"".join(L)
    if how == 3:
        if depth == 32: b = np.frombuffer(brut.tobytes(), np.uint8).reshape(h, w, 4).transpose(0, 2, 1).reshape(h, -1)
        else: b = a
        b = np.concatenate([b[:, :1], b[:, 1:] - b[:, :-1]], 1); brut = b if depth != 16 else b.astype(">u2")
    return P(">H", how) + zlib.compress(brut.tobytes())
def bloc(k, d, big=False): return b"8BIM" + k + P(">Q" if big and k in import_psd.LONG else ">I", len(d) + len(d) % 2) + d + b"\0" * (len(d) % 2)
def calque(nom, box=(0, 0, 0, 0), planes=None, alpha=None, key=b"norm", op=255, clip=0, cache=False, masque=None, tags=b"", how=1):
    return dict(nom=nom, box=box, planes=planes or [], alpha=alpha, key=key, op=op, clip=clip, cache=cache, masque=masque, tags=tags, how=how)
def groupe(nom, dedans, **k): return [calque("</Layer group>", tags=bloc(b"lsct", P(">I", 3)))] + dedans + [calque(nom, tags=bloc(b"lsct", P(">I", 1)), **k)]
def psd(L, fond, mode=3, depth=8, big=False, how=1, alpha=False):
    rec, px = b"", b""
    for y in L:
        l, t, r, b = y["box"]; ch = [(i, p) for i, p in enumerate(y["planes"])]
        if y["planes"]: ch.insert(0, (-1, y["alpha"] if y["alpha"] is not None else np.full((b - t, r - l), 255, np.uint8)))
        D = [(i, canal(p, y["how"], depth, big)) for i, p in ch]; m = b""
        if y["masque"]:
            (ml, mt, mr, mb), defaut, a = y["masque"]; D.append((-2, canal(a, y["how"], depth, big))); m = P(">4iBBH", mt, ml, mb, mr, defaut, 0, 0)
        nom = y["nom"].encode("ascii", "replace")[:200]; nom = bytes([len(nom)]) + nom; nom += b"\0" * (-len(nom) % 4); u = y["nom"].encode("utf-16-be")
        extra = P(">I", len(m)) + m + P(">I", 0) + nom + bloc(b"luni", P(">I", len(u) // 2) + u) + y["tags"]
        rec += P(">4iH", t, l, b, r, len(D)) + b"".join(P(">hQ" if big else ">hI", i, len(d)) for i, d in D) + b"8BIM" + y["key"] + bytes([y["op"], y["clip"], 2 if y["cache"] else 0, 0]) + P(">I", len(extra)) + extra
        px += b"".join(d for _i, d in D)
    info = P(">h", -len(L) if alpha else len(L)) + rec + px; info += b"\0" * (-len(info) % 4); N = ">Q" if big else ">I"
    sect = P(N, len(info)) + info + P(">I", 0) if depth == 8 else P(N, 0) + P(">I", 0) + bloc(b"Lr16" if depth == 16 else b"Lr32", info, big)
    if not L: sect = b""
    C = [canal(p, how, depth, big) for p in fond]; n = len(fond)
    if how == 1: s = 4 if big else 2; fin = P(">H", 1) + b"".join(c[2:2 + s * H] for c in C) + b"".join(c[2 + s * H:] for c in C)
    else: fin = P(">H", 0) + b"".join(c[2:] for c in C)
    return b"8BPS" + P(">H6xHIIHH", 2 if big else 1, n, H, W, depth, mode) + P(">I", 0) * 2 + P(N, len(sect)) + sect + fin
def uni(box, *c): return [np.full((box[3] - box[1], box[2] - box[0]), v, np.uint8) for v in c]
def charge(octets, nom="essai.psd", plat=False):
    compo(W, H, (1, 1, 1))
    for c in list(bpy.data.collections): bpy.data.collections.remove(c)
    p = os.path.join(OUT, nom); open(p, "wb").write(octets); st = pixels.Store(p)
    if plat: return import_psd.flat(p, st)
    d = import_psd.read(p, st); return build2d.build(bpy.context, d, st), d
def pix(nom): px = rendu(nom); return lambda x, y: px(x, H - 1 - y)[:3]
def mix(a, b, k): return tuple(round(255 * v) for v in to_srgb(tuple(x * k + y * (1 - k) for x, y in zip(to_linear([v / 255 for v in a]), to_linear([v / 255 for v in b])))))
def calques(c): return [o.name for o in sorted((o for o in c.all_objects if o.get("ak_calque") and not precomp.inner(o) and not precomp.is_ctl(o)), key=lambda o: o.ak_ordre)]
# ------------- calques, groupes, masques, écrêtage, modes ; du bas vers le haut
grad = np.tile(np.linspace(0, 255, 100).astype(np.uint8), (80, 1)); moitie = np.zeros((80, 100), np.uint8); moitie[:, :50] = 255
rond = (np.hypot(*(np.mgrid[:80, :80] - 39.5)) < 39).astype(np.uint8) * 255
A, B, G1, E, F, M, Q = (20, 20, 120, 100), (100, 60, 200, 120), (220, 20, 320, 100), (350, 20, 430, 100), (330, 40, 480, 80), (20, 160, 120, 240), (420, 150, 500, 300)
txt = lambda s: P(">I", len(s) + 1) + (s + "\0").encode("utf-16-be"); cle = lambda s: P(">I", 0) + s
rouge = txt("") + cle(b"null") + P(">I", 1) + cle(b"Clr ") + b"Objc" + txt("") + cle(b"RGBC") + P(">I", 3) + b"".join(cle(k) + b"doub" + P(">d", v) for k, v in ((b"Rd  ", 255), (b"Grn ", 128), (b"Bl  ", 0)))
pt = lambda x, y: P(">H", 2) + b"".join(P(">ii", int(y / H * (1 << 24)), int(x / W * (1 << 24))) for _ in range(3))
trace = P(">II", 3, 0) + P(">H24x", 6) + P(">HHh20x", 0, 4, 1) + pt(240, 160) + pt(320, 160) + pt(320, 240) + pt(240, 240)
L = [calque("Fond", A, uni(A, 255, 0, 0), how=0), calque("Été « demi »", B, uni(B, 0, 128, 255), op=128, how=1)]
L += groupe("Dossier", [calque("Masqué par son masque", G1, uni(G1, 0, 160, 0), masque=((220, 20, 320, 100), 0, moitie), how=2)]) + [calque("Base", E, uni(E, 255, 220, 0), alpha=rond), calque("Écrêté", F, uni(F, 0, 0, 200), clip=1, how=3)]
L += [calque("Produit", M, uni(M, 255, 255, 0)), calque("Produit 2", M, uni(M, 0, 255, 255), key=b"mul "), calque("Éteint", A, uni(A, 0, 0, 0), cache=True), calque("Niveaux", tags=bloc(b"levl", b"\0\2")), calque("Forme", tags=bloc(b"SoCo", P(">I", 16) + rouge) + bloc(b"vmsk", trace)), calque("Dépasse", Q, uni(Q, 128, 0, 128))]
L += groupe("Groupe masqué", [calque("Dedans", (140, 160, 220, 240), uni((140, 160, 220, 240), 90, 90, 90))], masque=((140, 160, 220, 200), 0, np.full((40, 80), 255, np.uint8)))
fond = uni((0, 0, W, H), 255, 255, 255)
r, d = charge(psd(L, fond))
att = ["Dedans", "Groupe masqué (masque)", "Dépasse", "Forme", "Éteint", "Produit 2", "Produit", "Écrêté", "Base", "Masqué par son masque", "Été « demi »", "Fond"]
ok("noms et ordre", sorted(calques(r)) == sorted(att) and [n for n in calques(r) if "(masque)" not in n] == [n for n in att if "(masque)" not in n], calques(r)); ok("dossiers", {"Dossier", "Groupe masqué"} <= {c.name for c in r.children}, [c.name for c in r.children])
o = bpy.data.objects["Fond"]; ok("place et taille du calque", abs(o.location.x - (70 - 240) / 100) < 1e-4 and abs(o.location.y - (135 - 60) / 100) < 1e-4 and abs(o.dimensions.x - 1) < 1e-4, (tuple(o.location), tuple(o.dimensions)))
ok("opacité", abs(bpy.data.objects["Été « demi »"]["ak_opacite"] - 50.2) < .1); ok("œil coupé", not bpy.data.objects["Éteint"].ak_visible); ok("base visible", bpy.data.objects["Base"].ak_visible); ok("mode", bpy.data.objects["Produit 2"].active_material.ak_mode == "MULTIPLY")
ok("remarque : réglage", any("réglage" in k for k in d.notes), dict(d.notes)); ok("Forme : un vrai tracé", bpy.data.objects["Forme"].type == "CURVE")
p = pix("psd1")
for nom, xy, c in (("brut", (30, 30), (255, 0, 0)), ("demi sur blanc", (180, 110), mix((0, 128, 255), (255,) * 3, 128 / 255)), ("masque clair", (240, 60), (0, 160, 0)), ("masque noir", (300, 60), (255, 255, 255)), ("base ronde", (390, 30), (255, 220, 0)), ("écrêté dans la base", (390, 60), (0, 0, 200)), ("écrêté hors de la base", (460, 60), (255, 255, 255)),
                   ("produit", (70, 200), (0, 255, 0)), ("aplat vectoriel", (280, 200), (255, 128, 0)), ("calque qui dépasse", (450, 200), (128, 0, 128)), ("masque de groupe clair", (180, 180), (90, 90, 90)), ("masque de groupe noir", (180, 220), (255, 255, 255))):
    ok(nom, proche(p(*xy), c, 3), (p(*xy), c))
# ------------- toutes les compressions, profondeurs et modes : le même dégradé, calque et image aplatie
g = np.tile(np.linspace(0, 255, W).astype(np.uint8), (H, 1)); g[::3] = 255 - g[::3]; plein = (0, 0, W, H); lire = lambda f: np.round(pixels.read_png(f) * 255).astype(int)
def premier(d): return next(k for k in d.root.kids).path
for mode, n, vrai in ((3, 3, lambda: np.dstack([g, 255 - g, g // 2])), (1, 1, lambda: np.repeat(g[..., None], 3, 2)), (4, 4, lambda: np.round(icc.cmyk(1 - np.stack([g, 255 - g, g // 2, np.full_like(g, 255)], 2).reshape(-1, 4) / 255) * 255).reshape(H, W, 3))):
    v = vrai().astype(int); src = [g, 255 - g, g // 2, np.full_like(g, 255)][:n]
    for depth in (8, 16) + ((32,) if mode == 3 else ()):
        for big in (False, True):
            for how in (0, 1, 2, 3):
                oct = psd([calque("a", plein, src, how=how)], src, mode, depth, big, how % 2)
                f = os.path.join(OUT, "m.psb" if big else "m.psd"); open(f, "wb").write(oct); st = pixels.Store(f); a = lire(premier(import_psd.read(f, st)))[..., :3]; b = lire(import_psd.flat(f, st)[0])[..., :3]
                if depth == 32: v = np.round(icc.encode(np.dstack(src[:3]) / 255) * 255).astype(int)
                if abs(a - v).max() > 1 or abs(b - v).max() > 1 or not how and not big: ok(f"mode {mode}, {depth} bits", abs(a - v).max() <= 1 and abs(b - v).max() <= 1, (big, how, abs(a - v).max(), abs(b - v).max()))
r, d = charge(psd([], uni(plein, 10, 120, 30))); ok("fichier sans calque : l'image", len(calques(r)) == 1 and proche(pix("psd2")(200, 100), (10, 120, 30), 2), calques(r))
x, taille, _n = charge(psd(L, [*uni(plein, 128, 128, 255), np.full((H, W), 128, np.uint8)], alpha=True), plat=True); a = lire(x)[10, 10]; ok("image aplatie transparente, sans son fond blanc", abs(a - [0, 0, 255, 128]).max() <= 2, a)
# ------------- fichiers abîmés
def essai(b):
    f = os.path.join(OUT, "abime.psd"); open(f, "wb").write(b); st = pixels.Store(f)
    for lire1 in (import_psd.read, import_psd.flat):
        try: lire1(f, st)
        except ValueError as e: pass
bon = psd(L, fond); random.seed(5); rate = []; t = time.time()
for i in range(80):
    b = bytearray(bon)
    for _ in range(random.randint(1, 12)): b[random.randrange(14, len(b) if i % 2 else 4000)] = random.randrange(256)
    try: essai(bytes(b[:random.randrange(30, len(b))]) if i % 4 == 0 else bytes(b))
    except Exception as e: rate.append(f"{type(e).__name__} {e}")
    if time.time() - t > 25: print("ARRET", i); break
ok("fichiers abîmés : jamais d'erreur imprévue", not rate, rate[:4])
