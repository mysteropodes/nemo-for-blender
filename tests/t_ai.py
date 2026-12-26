"""Import .ai et .pdf : un petit PDF fabriqué ici, avec calques, découpes, dégradés, transparences, images et lettres"""
DIT = {"compatible PDF": ("PDF Compatible", "PDF 兼容")}
GARDE = "Fond"
import os, sys; sys.path.insert(0, os.environ["AK_TESTS"]); from commun import *
import zlib
from bl_ext.user_default.nemo_kit import build2d, icc, import_ai, pixels, precomp
from bl_ext.user_default.nemo_kit.shapes2d import to_linear, to_srgb
def pdf(objets, racine=1):
    """{numéro: texte ou (dictionnaire, octets)} → fichier PDF"""
    out, place = bytearray(b"%PDF-1.5\n"), {}
    for n, v in sorted(objets.items()):
        place[n] = len(out)
        if isinstance(v, tuple):
            z = zlib.compress(v[1]); v = b"<<%s /Filter/FlateDecode /Length %d>>\nstream\n" % (v[0].encode(), len(z)) + z + b"\nendstream"
        out += b"%d 0 obj\n" % n + (v.encode("latin-1") if isinstance(v, str) else v) + b"\nendobj\n"
    x, N = len(out), max(objets) + 1
    out += b"xref\n0 %d\n0000000000 65535 f \n" % N + b"".join(b"%010d 00000 n \n" % place[n] if n in place else b"0000000000 65535 f \n" for n in range(1, N))
    return bytes(out + b"trailer\n<</Size %d/Root %d 0 R>>\nstartxref\n%d\n%%%%EOF" % (N, racine, x))
def charge(contenu, res="", plus={}, nom="essai.ai", oc="", boite="0 0 480 270"):
    compo(480, 270, (1, 1, 1))
    for c in list(bpy.data.collections): bpy.data.collections.remove(c)
    p = os.path.join(OUT, nom)
    open(p, "wb").write(pdf({1: f"<</Type/Catalog/Pages 2 0 R {oc}>>", 2: "<</Type/Pages/Kids[3 0 R]/Count 1>>", 3: f"<</Type/Page/Parent 2 0 R/MediaBox[{boite}]/Contents 4 0 R/Resources<<{res}>>>>", 4: ("", contenu.encode("latin-1")), **plus}))
    st = pixels.Store(p); d = import_ai.read(p, st); r = build2d.build(bpy.context, d, st); return r, d
def pix(nom, h=270):
    px = rendu(nom); return lambda x, y: px(x, h - 1 - y)[:3]
def mix(a, b, k): return tuple(round(255 * v) for v in to_srgb(tuple(x * k + y * (1 - k) for x, y in zip(to_linear([v / 255 for v in a]), to_linear([v / 255 for v in b])))))
def calques(c): return [o.name for o in sorted((o for o in c.all_objects if o.get("ak_calque") and not precomp.inner(o) and not precomp.is_ctl(o)), key=lambda o: o.ak_ordre)]
# ------------- calques, formes, contours, découpes, opacités. Les y du PDF montent
r, d = charge('''/OC /A BDC q 1 0 0 rg 20 170 100 80 re f Q
q /T gs 0 .5 1 rg 100 150 60 60 re f Q
/OC /B BDC 0 0 1 RG 4 w 200 250 m 260 250 l S EMC EMC
/OC /C BDC q 0 1 0 rg 300 150 100 100 re f Q EMC
/OC /D BDC q 200 100 60 60 re W n 0 0 0 1 k 180 80 60 60 re f Q
q 20 20 m 100 20 l 100 100 l 20 100 l h 40 40 m 40 80 l 80 80 l 80 40 l h 0 0 .5 rg f* Q
1 0 0 rg 0 0 1 RG 6 w 120 20 40 60 re B
q /G Do Q EMC''', "/Properties<</A 10 0 R/B 11 0 R/C 12 0 R/D 13 0 R>>/ExtGState<</T<</ca .5>>/N<</ca 1>>/U<</ca .5/CA .5>>>>/XObject<</G 14 0 R>>",
    {10: "<</Type/OCG/Name(Fond)>>", 11: "<</Type/OCG/Name<FEFF005300E9007200690065>>>", 12: "<</Type/OCG/Name(Cach\xe9)>>", 13: "<</Type/OCG/Name(Dessus)>>",
     14: ("/Type/XObject/Subtype/Form/BBox[0 0 480 270]/Matrix[1 0 0 1 300 20]/Group<</S/Transparency>>/Resources<</ExtGState<</U<</ca .5>>>>>>", b"/U gs 1 0 0 rg 0 0 40 40 re f 0 1 0 rg 60 0 40 40 re f")}, oc="/OCProperties<</OCGs[10 0 R 11 0 R 12 0 R 13 0 R]/D<</OFF[12 0 R]>>>>")
noms = [c.name for c in r.children]
ok("calques d'Illustrator → dossiers", {"Fond", "Caché", "Dessus"} <= set(noms) and "Série" in [c.name for c in bpy.data.collections["Fond"].children], noms)
ok("dossier racine au nom du fichier", r.name == "essai", r.name); ok("calque masqué", bpy.data.collections["Caché"].ak_hide)
o = next(o for o in bpy.data.collections["Fond"].objects if o.type == "CURVE" and abs(o.dimensions.x - 1) < .01); ok("place", abs(o.location.x - (70 - 240) / 100) < 1e-4 and abs(o.location.y - (210 - 135) / 100) < 1e-4, tuple(o.location))
L = calques(r); ok("ordre : le dernier dessiné au-dessus", bpy.data.objects[L[-1]].users_collection[0].name == "Fond" and bpy.data.objects[L[0]].users_collection[0].name != "Fond", L)
p = pix("ai1"); noir = tuple(round(255 * v) for v in icc.cmyk([[0, 0, 0, 1]])[0])
for nom, xy, c in (("rouge", (30, 30), (255, 0, 0)), ("demi sur rouge", (110, 90), mix((0, 128, 255), (255, 0, 0), .5)), ("trait bleu", (230, 20), (0, 0, 255)), ("calque masqué invisible", (350, 60), (255, 255, 255)), ("CMJN découpé", (220, 150), noir), ("hors découpe", (190, 180), (255, 255, 255)), ("trou pair-impair", (60, 210), (255, 255, 255)),
                   ("plein pair-impair", (30, 210), (0, 0, 128)), ("fond et contour", (140, 220), (255, 0, 0)), ("contour", (120, 220), (0, 0, 255)), ("groupe à 50 %", (320, 230), mix((255, 0, 0), (255,) * 3, .5)), ("groupe à 50 %, 2", (380, 230), mix((0, 255, 0), (255,) * 3, .5))):
    ok(nom, proche(p(*xy), c, 3), (p(*xy), c))
B = [o for o in bpy.data.collections["Dessus"].all_objects if o.type == "CURVE" and '"stroke"' in o.get("ak_fx", "")]; ok("fond et contour dans un seul calque", len(B) == 1, [o.name for o in B])
# ------------- dégradés, masque, images
import numpy as np
gros = lambda a: np.array(a, np.uint8).reshape(2, 2, -1).repeat(20, 0).repeat(20, 1).tobytes()
img = gros([255, 0, 0, 0, 255, 0, 0, 0, 255, 255, 255, 0])
r, d = charge('''q 20 150 200 100 re W n 200 0 0 200 20 150 cm /H sh Q
q /Pattern cs /P scn 260 150 100 100 re f Q
q 100 0 0 100 20 20 cm /I Do Q q 100 0 0 100 140 20 cm /J Do Q
q /M gs 1 0 0 rg 260 20 200 100 re f Q
q /Cs cs .5 scn 400 200 40 40 re f Q''', "/ColorSpace<</Cs[/Separation/Orange/DeviceRGB 21 0 R]>>/Shading<</H 20 0 R>>/Pattern<</P 22 0 R>>/XObject<</I 24 0 R/J 25 0 R>>/ExtGState<</M<</SMask<</S/Luminosity/G 27 0 R>>>>>>",
    {20: "<</ShadingType 2/ColorSpace/DeviceRGB/Coords[0 0 1 0]/Function<</FunctionType 2/Domain[0 1]/C0[1 0 0]/C1[0 0 1]/N 1>>/Extend[true true]>>", 21: "<</FunctionType 2/Domain[0 1]/C0[1 1 1]/C1[1 .5 0]/N 1>>",
     22: "<</PatternType 2/Shading<</ShadingType 3/ColorSpace/DeviceRGB/Coords[310 200 0 310 200 50]/Function 23 0 R/Extend[true true]>>>>", 23: "<</FunctionType 3/Domain[0 1]/Bounds[.5]/Encode[0 1 0 1]/Functions[<</FunctionType 2/Domain[0 1]/C0[1 1 1]/C1[0 1 0]/N 1>><</FunctionType 2/Domain[0 1]/C0[0 1 0]/C1[0 0 0]/N 1>>]>>",
     24: ("/Type/XObject/Subtype/Image/Width 40/Height 40/BitsPerComponent 8/ColorSpace/DeviceRGB", img), 25: ("/Type/XObject/Subtype/Image/Width 40/Height 40/BitsPerComponent 8/ColorSpace/DeviceRGB/SMask 26 0 R", img), 26: ("/Type/XObject/Subtype/Image/Width 40/Height 40/BitsPerComponent 8/ColorSpace/DeviceGray", gros([255, 0, 0, 255])),
     27: ("/Type/XObject/Subtype/Form/BBox[0 0 480 270]/Group<</S/Transparency/CS/DeviceGray>>", b"1 g 260 20 100 100 re f")})
p = pix("ai2")
for nom, xy, c in (("dégradé, début", (22, 70), (253, 0, 3)), ("dégradé, milieu", (120, 70), (127, 0, 127)), ("dégradé découpé", (230, 70), (255, 255, 255)), ("radial, centre", (310, 70), (250, 255, 250)), ("radial, mi-chemin", (335, 70), (0, 255, 0)), ("image, haut gauche", (45, 175), (255, 0, 0)), ("image, haut droite", (95, 175), (0, 255, 0)),
                   ("image, bas gauche", (45, 225), (0, 0, 255)), ("image, bas droite", (95, 225), (255, 255, 0)), ("transparence d'image", (215, 175), (255, 255, 255)), ("image opaque", (165, 175), (255, 0, 0)), ("masque clair", (300, 200), (255, 0, 0)), ("masque vide", (420, 200), (255, 255, 255)), ("encre directe à 50 %", (420, 50), (255, 191, 127))):
    ok(nom, proche(p(*xy), c, 6), (p(*xy), c))
# ------------- lettres : TrueType et CFF inclus
import glob
F = "/System/Library/Fonts/Supplemental/"; CFF = [f for f in glob.glob("/System/Library/Fonts/**/STIXGeneral.otf", recursive=True) + glob.glob("/Library/Fonts/*.otf") + glob.glob(os.path.expanduser("~/Library/Fonts/*.otf")) if os.path.exists(f) and open(f, "rb").read(4) == b"OTTO"]; print("POLICES", len(CFF))
if os.path.exists(F + "Arial.ttf") and CFF:
    L = " ".join(["600"] * 224)
    r, d = charge("BT /A 60 Tf 1 0 0 rg 20 180 Td (H\\351 I) Tj ET BT /B 60 Tf 0 0 1 rg 20 60 Td [(H) -500 (I)] TJ ET BT /C 20 Tf 0 g 20 20 Td (Sans police) Tj ET", "/Font<</A 30 0 R/B 33 0 R/C 36 0 R>>",
        {30: f"<</Type/Font/Subtype/TrueType/BaseFont/AAAAAA+Arial/Encoding/WinAnsiEncoding/FirstChar 32/LastChar 255/Widths[{L}]/FontDescriptor 31 0 R>>", 31: "<</FontFile2 32 0 R>>", 32: ("", open(F + "Arial.ttf", "rb").read()),
         33: f"<</Type/Font/Subtype/Type1/BaseFont/Stix/Encoding/WinAnsiEncoding/FirstChar 32/LastChar 255/Widths[{L}]/FontDescriptor 34 0 R>>", 34: "<</FontFile3 35 0 R>>", 35: ("/Subtype/OpenType", open(CFF[0], "rb").read()), 36: "<</Type/Font/Subtype/Type1/BaseFont/Helvetica/Encoding/WinAnsiEncoding>>"})
    L = calques(r); ok("un calque par bloc de texte, à son nom", L == ["Sans police", "HI" if "HI" in L else "H I", "Hé I"], L); p = pix("ai3")
    ok("lettres TrueType", proche(p(27, 65), (255, 0, 0), 30) and proche(p(45, 50), (255, 255, 255), 6), (p(27, 65), p(45, 50))); ok("lettres CFF", any(proche(p(x, 190), (0, 0, 255), 40) for x in range(22, 40)), [p(x, 190) for x in range(22, 40, 3)])
    ok("police absente du fichier → vrai texte", bpy.data.objects["Sans police"].type == "FONT")
# ------------- refus clairs, fichiers abîmés
def refus(octets, nom):
    q = os.path.join(OUT, nom); open(q, "wb").write(octets)
    try: import_ai.read(q, pixels.Store(q)); return ""
    except ValueError as e: return str(e)
ok(".ai sans PDF", "compatible PDF" in refus(b"%!PS-Adobe-3.0\n%%Creator: Adobe Illustrator", "vieux.ai"), refus(b"%!PS-Adobe-3.0", "vieux.ai")); ok("pas un PDF", "PDF" in refus(b"bonjour", "x.pdf")); bon = open(os.path.join(OUT, "essai.ai"), "rb").read()
import random; random.seed(3); n = 0
for i in range(60):
    b = bytearray(bon[:400000]);
    for _ in range(random.randint(1, 40)): b[random.randrange(9, len(b) if i % 2 else min(len(b), 3000))] = random.randrange(256)
    try: refus(bytes(b[:random.randrange(200, len(b))] if i % 3 == 0 else b), "abime.ai")
    except Exception as e: n += 1; print("ABIME", type(e).__name__, e)
ok("60 fichiers abîmés : jamais d'erreur imprévue", n == 0, n)
sans = pdf({1: "<</Type/Catalog/Pages 2 0 R>>", 2: "<</Type/Pages/Kids[2 0 R 3 0 R]/Count 1>>", 3: "<</Type/Page/Parent 2 0 R/MediaBox[0 0 100 100]/Contents 4 0 R/Resources<</XObject<</X 5 0 R>>>>>>", 4: ("", b"/X Do"), 5: ("/Type/XObject/Subtype/Form/BBox[0 0 100 100]/Resources<</XObject<</X 5 0 R>>>>", b"/X Do /X Do 0 0 10 10 re f")})
import time; t = time.time(); refus(sans, "boucle.pdf"); ok("fichier qui tourne en rond : borné", time.time() - t < 20, time.time() - t)
