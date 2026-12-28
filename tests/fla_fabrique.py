"""Fabrique de petits .fla inventés (du XML dans une archive zip), écrits à la main d'après le format : de quoi essayer import_fla.py sans aucun vrai fichier"""
import math, struct, zipfile, zlib
T = 20  # 1 px = 20 twips dans le langage des bords

def tw(v): return str(int(round(v * T)))
def rect_edges(x, y, w, h):
    p = [(x, y), (x + w, y), (x + w, y + h), (x, y + h), (x, y)]
    return "!" + tw(p[0][0]) + " " + tw(p[0][1]) + "".join("|" + tw(a) + " " + tw(b) for a, b in p[1:])
def circle_edges(cx, cy, r, n=8):
    pts = [(cx + r * math.cos(2 * math.pi * k / n), cy + r * math.sin(2 * math.pi * k / n)) for k in range(n + 1)]
    s = "!" + tw(pts[0][0]) + " " + tw(pts[0][1])
    rc = r / math.cos(math.pi / n)
    for k in range(1, n + 1):
        a = 2 * math.pi * (k - .5) / n
        s += "[" + tw(cx + rc * math.cos(a)) + " " + tw(cy + rc * math.sin(a)) + " " + tw(pts[k][0]) + " " + tw(pts[k][1])
    return s
def shape(edges, fill, stroke=None, width=4):
    st = f'<strokes><StrokeStyle index="1"><SolidStroke weight="{width}"><fill><SolidColor color="{stroke}"/></fill></SolidStroke></StrokeStyle></strokes>' if stroke else ""
    sk = ' strokeStyle="1"' if stroke else ""
    fi = f'<fills><FillStyle index="1"><SolidColor color="{fill}"/></FillStyle></fills>' if fill else ""
    fs = ' fillStyle1="1"' if fill else ""
    return f'<DOMShape>{fi}{st}<edges><Edge{fs}{sk} edges="{edges}"/></edges></DOMShape>'
def mat(tx, ty, s=1.0, rot=0.0):
    c, n = math.cos(math.radians(rot)) * s, math.sin(math.radians(rot)) * s
    return f'<matrix><Matrix a="{c:.6f}" b="{n:.6f}" c="{-n:.6f}" d="{c:.6f}" tx="{tx}" ty="{ty}"/></matrix>'
def inst(name, tx, ty, s=1.0, rot=0.0, alpha=None, loop="loop", first=0, pivot=(0, 0)):
    col = f'<color><Color alphaMultiplier="{alpha}"/></color>' if alpha is not None else ""
    return (f'<DOMSymbolInstance libraryItemName="{name}" symbolType="graphic" loop="{loop}" firstFrame="{first}">{mat(tx, ty, s, rot)}'
            f'<transformationPoint><Point x="{pivot[0]}" y="{pivot[1]}"/></transformationPoint>{col}</DOMSymbolInstance>')
def frame(i, d, elems, extra="", body=""):
    return f'<DOMFrame index="{i}" duration="{d}" keyMode="{22017 if "motion" in extra else 17922 if "shape" in extra else 9728}" {extra}>{body}<elements>{elems}</elements></DOMFrame>'
def layer(name, frames, extra=""):
    return f'<DOMLayer name="{name}" {extra}><frames>{"".join(frames)}</frames></DOMLayer>'

def image(px, palette=None, morceau=40):
    """px : lignes de pixels ARVB (ou de numéros, avec une palette) → le format sans perte du logiciel, en petits morceaux"""
    h, w = len(px), len(px[0]); lignes = b"".join(bytes(p) if palette else b"".join(bytes(q) for q in p) for p in px); pas = w * (1 if palette else 4)
    z = zlib.compress(lignes); bouts = b"".join(struct.pack("<H", len(z[i:i + morceau])) + z[i:i + morceau] for i in range(0, len(z), morceau)) + b"\0\0"
    tete = struct.pack("<HHHIIII", pas, w, h, 0, w * 20, 0, h * 20) + b"\1"
    return (b"\3\3" + tete + struct.pack("<H", len(palette)) + b"".join(bytes(c) for c in palette) + b"\1" if palette else b"\3\5" + tete + b"\1") + bouts
def symbole(nom, *calques):
    return f'<DOMSymbolItem xmlns="http://ns.adobe.com/xfl/2008/" name="{nom}" symbolType="graphic"><timeline><DOMTimeline name="{nom}"><layers>{"".join(calques)}</layers></DOMTimeline></timeline></DOMSymbolItem>'
def ecrit(path, scenes, symboles=None, images=None, decale=0, w=1920, h=1080, fond="#FFFFFF"):
    """scenes : [(nom, calques)]. decale : de combien le sommaire de l'archive ment sur sa taille, comme dans les vrais fichiers"""
    S, M = symboles or {}, images or {}
    doc = (f'<?xml version="1.0" encoding="UTF-8"?>\n<DOMDocument xmlns="http://ns.adobe.com/xfl/2008/" width="{w}" height="{h}" frameRate="24" backgroundColor="{fond}" xflVersion="2.971">'
           f'<media>{"".join(f'<DOMBitmapItem name="{n}" bitmapDataHRef="M {i}.dat"/>' for i, n in enumerate(M))}</media><symbols>{"".join(f'<Include href="{n}.xml"/>' for n in S)}</symbols>'
           f'<timelines>{"".join(f'<DOMTimeline name="{n}"><layers>{"".join(L)}</layers></DOMTimeline>' for n, L in scenes)}</timelines></DOMDocument>')
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("mimetype", "application/vnd.adobe.xfl"); z.writestr("DOMDocument.xml", doc)
        for n, x in S.items(): z.writestr(f"LIBRARY/{n}.xml", x)
        for i, d in enumerate(M.values()): z.writestr(f"bin/M {i}.dat", d)
    if decale:
        b = bytearray(open(path, "rb").read()); i = b.rfind(b"PK\x05\x06"); n = struct.unpack("<I", b[i + 12:i + 16])[0]; b[i + 12:i + 16] = struct.pack("<I", n + decale); open(path, "wb").write(b)
    return path
def essai(path, **k):
    """Une scène qui montre chaque genre d'interpolation"""
    N = 48
    balle = symbole("Balle", layer("Dessin", [frame(0, 1, shape(circle_edges(0, 0, 60), "#E8513A", "#202020"))]))
    # Symbole graphique de 4 images, joué en boucle : un carré qui change de couleur
    marche_frames = [frame(k, 1, shape(rect_edges(-40, -40 + 10 * k, 80, 80 - 10 * k), c)) for k, c in enumerate(["#2F80ED", "#27AE60", "#F2C94C", "#9B51E0"])]
    marche = symbole("Boucle", layer("Dessin", marche_frames))

    ease = ('<tweens><CustomEase target="all"><Point x="0" y="0"/><Point x="0.42" y="0"/>'
            '<Point x="0.58" y="1"/><Point x="1" y="1"/></CustomEase></tweens>')
    guide_edges = "!" + tw(200) + " " + tw(900) + "[" + tw(960) + " " + tw(300) + " " + tw(1720) + " " + tw(900)
    layers = [
        # du haut vers le bas, comme dans Animate
        layer("Masque", [frame(0, N, shape(circle_edges(1500, 260, 180), "#000000"))], 'layerType="mask" locked="true"'),
        layer("Sous le masque", [frame(0, 24, inst("Balle", 1250, 260, 1.4), 'tweenType="motion" acceleration="0"'),
                                 frame(24, N - 24, inst("Balle", 1750, 260, 1.4))], 'parentLayerIndex="0"'),
        layer("Classique, accélération", [frame(0, 24, inst("Balle", 200, 200), 'tweenType="motion" acceleration="-100" motionTweenRotate="cw" motionTweenRotateTimes="1"'),
                                         frame(24, N - 24, inst("Balle", 1000, 200, 1.5, 0, 0.5))]),
        layer("Classique, courbe perso", [frame(0, 24, inst("Balle", 200, 450, 0.6), 'tweenType="motion" hasCustomEase="true"', ease),
                                          frame(24, N - 24, inst("Balle", 1000, 450, 0.6, 45))]),
        layer("Guide de mouvement", [frame(0, N, shape(guide_edges, None, "#999999", 2))], 'layerType="guide"'),
        layer("Sur le guide", [frame(0, 36, inst("Balle", 200, 900, 0.4), 'tweenType="motion" motionTweenSnap="true" motionTweenOrientToPath="true"'),
                               frame(36, N - 36, inst("Balle", 1720, 900, 0.4))], 'parentLayerIndex="4"'),
        layer("Interpolation de forme", [frame(0, 24, shape(rect_edges(200, 620, 200, 200), "#6FCF97"), 'tweenType="shape"'),
                                         frame(24, N - 24, shape(circle_edges(700, 720, 110), "#BB6BD9"))]),
        layer("Symbole en boucle", [frame(0, N, inst("Boucle", 1500, 700, loop="loop"))]),
        layer("Image par image", [frame(k * 4, 4, shape(rect_edges(1300 + 40 * k, 950, 60, 60), "#333333")) for k in range(N // 4)]),
    ]
    return ecrit(path, [("Essai", layers)], {"Balle": balle, "Boucle": marche}, **k)
