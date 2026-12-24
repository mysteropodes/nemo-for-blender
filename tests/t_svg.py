"""Import SVG : calques, noms, ordre, places et pixels"""
GARDE = "Fond|Traits|Bonjour"
import os, sys; sys.path.insert(0, os.environ["AK_TESTS"]); from commun import *
import base64
from bl_ext.user_default.nemo_kit import build2d, import_svg, pixels, precomp
from bl_ext.user_default.nemo_kit.shapes2d import to_linear, to_srgb
def charge(corps, w=480, h=270, attrs=""):
    compo(w, h, (1, 1, 1))
    for c in list(bpy.data.collections): bpy.data.collections.remove(c)
    p = os.path.join(OUT, "essai.svg")
    open(p, "w").write(f'<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" viewBox="0 0 {w} {h}" {attrs}>{corps}</svg>')
    st = pixels.Store(p); d = import_svg.read(p, st); r = build2d.build(bpy.context, d, st); return r, d
def pix(nom, h=270):
    px = rendu(nom); return lambda x, y: px(x, h - 1 - y)[:3]
def mix(a, b, k):
    """Mélange de Blender, en lumière linéaire : a sur b avec l'opacité k"""
    return tuple(round(255 * v) for v in to_srgb(tuple(x * k + y * (1 - k) for x, y in zip(to_linear([v / 255 for v in a]), to_linear([v / 255 for v in b])))))
def calques(c):
    return [o.name for o in sorted((o for o in c.all_objects if o.get("ak_calque") and not precomp.inner(o) and not precomp.is_ctl(o)), key=lambda o: o.ak_ordre)]
r, d = charge('''<style>.a{fill:#ff0000} #rond{fill:rgb(0,128,255);opacity:.5}</style>
<g id="Fond"><rect class="a" id="carre" x="20" y="20" width="100" height="80"/><circle id="rond" cx="120" cy="100" r="40"/></g>
<g id="Traits" transform="translate(200 20) scale(2)"><path id="courbe" d="M0 40C20 0 40 0 60 40" fill="none" stroke="#0a0" stroke-width="6" stroke-linecap="round"/>
<line id="tirets" x1="0" y1="60" x2="60" y2="60" stroke="black" stroke-width="4" stroke-dasharray="10 5"/></g>
<path id="trou" fill-rule="evenodd" d="M20 150h80v80h-80zM40 170h40v40h-40z" fill="navy"/>
<path id="plein" d="M120 150h80v80h-80zM140 170h40v40h-40z" fill="navy"/><path id="vide" d="M220 150h80v80h-80zM240 170v40h40v-40z" fill="navy"/>
<polygon id="etoile" points="370,150 393,220 333,177 407,177 347,220" fill="orange"/>''')
ok("noms et ordre", calques(r) == ["etoile", "vide", "plein", "trou", "tirets", "courbe", "rond", "carre"], calques(r))
ok("dossiers", sorted(c.name for c in r.children) == ["Fond", "Traits"], [c.name for c in r.children])
o = bpy.data.objects["carre"]; ok("place", abs(o.location.x - (70 - 240) / 100) < 1e-4 and abs(o.location.y - (135 - 60) / 100) < 1e-4, tuple(o.location))
p = pix("svg1")
for nom, xy, c in (("rouge", (30, 30), (255, 0, 0)), ("demi sur rouge", (110, 90), mix((0, 128, 255), (255, 0, 0), .5)), ("demi sur blanc", (145, 110), mix((0, 128, 255), (255,) * 3, .5)), ("courbe", (260, 40), (0, 170, 0)), ("tiret", (210, 140), (0, 0, 0)), ("vide du tiret", (225, 140), (255, 255, 255)),
                   ("trou evenodd", (60, 190), (255, 255, 255)), ("bord evenodd", (30, 190), (0, 0, 128)), ("nonzero plein", (160, 190), (0, 0, 128)), ("nonzero vide", (260, 190), (255, 255, 255)), ("étoile, cœur plein", (370, 190), (255, 165, 0)), ("fond", (450, 250), (255, 255, 255))):
    ok(nom, proche(p(*xy), c, 3), (p(*xy), c))
import numpy as np
pixels.png(os.path.join(OUT, "deux.png"), np.array([[[255, 0, 0], [0, 255, 0]], [[0, 0, 255], [255, 255, 0]]], np.uint8).repeat(20, 0).repeat(20, 1)); IMG = base64.b64encode(open(os.path.join(OUT, "deux.png"), "rb").read()).decode()
r, d = charge('''<defs><linearGradient id="l"><stop offset="0" stop-color="red"/><stop offset="1" stop-color="blue"/></linearGradient>
<radialGradient id="r" gradientUnits="userSpaceOnUse" cx="240" cy="60" r="50"><stop offset="0" stop-color="#fff"/><stop offset="1" stop-color="#000"/></radialGradient>
<linearGradient id="t" xlink:href="#l" x1="0" x2="0" y2="1" spreadMethod="reflect" gradientTransform="scale(1 .5)"/>
<linearGradient id="m" x1="0" x2="1"><stop offset="0" stop-color="white"/><stop offset="1" stop-color="black"/></linearGradient>
<clipPath id="c"><circle cx="70" cy="200" r="40"/></clipPath><mask id="k"><rect x="180" y="150" width="100" height="100" fill="url(#m)"/></mask>
<symbol id="s" viewBox="0 0 10 10"><rect width="10" height="10" fill="teal"/></symbol></defs>
<rect id="lin" x="20" y="20" width="100" height="80" fill="url(#l)"/><rect id="rad" x="190" y="10" width="100" height="100" fill="url(#r)"/><rect id="ref" x="320" y="20" width="60" height="80" fill="url(#t)"/>
<g id="decoupe" clip-path="url(#c)"><rect x="20" y="150" width="50" height="100" fill="red"/><rect x="70" y="150" width="50" height="100" fill="green"/></g>
<rect id="masque" x="180" y="150" width="100" height="100" fill="#f00" mask="url(#k)"/><use id="copie" href="#s" x="320" y="150" width="40" height="40"/>
<g id="cache" style="display:none"><rect x="400" y="150" width="50" height="50"/></g>
<image id="img" x="400" y="20" width="40" height="40" preserveAspectRatio="none" href="data:image/png;base64,''' + IMG + '''"/>''')
p = pix("svg2")
for nom, xy, c, t in (("linéaire 1/4", (45, 60), (191, 0, 64), 4), ("linéaire 3/4", (95, 60), (64, 0, 191), 4), ("radial", (265, 60), (127, 127, 127), 5), ("miroir haut", (350, 40), (128, 0, 128), 9), ("miroir bas", (350, 98), (250, 0, 6), 14), ("découpe dedans", (60, 200), (255, 0, 0), 3),
                   ("découpe dehors", (24, 155), (255, 255, 255), 3), ("découpe vert", (90, 200), (0, 128, 0), 3), ("masque 1/4", (205, 200), mix((255, 0, 0), (255,) * 3, .75), 5), ("masque 3/4", (255, 200), mix((255, 0, 0), (255,) * 3, .25), 5), ("symbole", (340, 170), (0, 128, 128), 3), ("caché", (420, 170), (255, 255, 255), 3), ("image, haut gauche", (403, 23), (255, 0, 0), 3), ("image, bas gauche", (403, 57), (0, 0, 255), 3), ("image, haut droite", (437, 23), (0, 255, 0), 3)):
    ok(nom, proche(p(*xy), c, t), (p(*xy), c))
ok("groupe caché", any(c.name == "cache" and c.ak_hide for c in r.children), [(c.name, c.ak_hide) for c in r.children]); print(dict(d.notes), calques(r))
r, d = charge('<text id="titre" x="240" y="100" font-family="Arial" font-size="60" text-anchor="middle" fill="crimson">Bonjour</text><rect x="100" y="150" width="50" height="50" stroke="blue" stroke-width="10" fill="yellow" fill-opacity=".5"/>')
p = pix("svg3"); f = [q for q in bpy.data.objects if q.type == "FONT"]; ok("texte", len(f) == 1 and f[0].data.body == "Bonjour", [q.data.body for q in f])
ink = [x for x in range(480) if any(p(x, y)[1] < 128 for y in range(50, 120, 2))]; ok("texte centré", ink and abs((ink[0] + ink[-1]) / 2 - 240) < 4 and 195 < ink[-1] - ink[0] < 235, ink and (ink[0], ink[-1]))
ok("contour plein", proche(p(101, 170), (0, 0, 255)), p(101, 170)); ok("fond demi", proche(p(125, 175), mix((255, 255, 0), (255,) * 3, .5)), p(125, 175))
r, d = charge('''<defs><pattern id="p" width="20" height="20" patternUnits="userSpaceOnUse"><rect width="10" height="20" fill="red"/></pattern><pattern id="q" width="6" height="6" patternUnits="userSpaceOnUse"><rect width="3" height="6" fill="blue"/><rect x="3" width="3" height="6" fill="lime"/></pattern></defs>
<rect id="raies" x="20" y="20" width="100" height="100" fill="url(#p)" stroke="black" stroke-width="4"/><circle id="fin" cx="300" cy="130" r="90" fill="url(#q)"/>''')
p = pix("svg4"); ok("motif", proche(p(45, 60), (255, 0, 0)) and proche(p(55, 60), (255, 255, 255)) and proche(p(20, 60), (0, 0, 0)), (p(45, 60), p(55, 60), p(20, 60)))
ok("motif fin, en image", proche(p(301, 130), (0, 0, 255), 60) and proche(p(304, 130), (0, 255, 0), 60) and p(212, 45) == (255, 255, 255), (p(301, 130), p(304, 130), p(212, 45))); print(dict(d.notes))
r, d = charge('''<defs><clipPath id="c"><circle cx="60" cy="60" r="40"/></clipPath></defs><g clip-path="url(#c)"><path d="M20 20L100 100" fill="none" stroke="red" stroke-width="6"/></g>
<path fill="red" d="M150 20h30v80h-30zM180 20h30v80h-30z"/><path fill="none" stroke="black" stroke-opacity=".5" stroke-width="20" d="M250 30h80v60h-80z"/><path fill="green" stroke="black" stroke-width="20" stroke-linejoin="miter" d="M380 30h60v60h-60z"/>''')
p = pix("svg5"); ok("trait seul découpé, sans fond gris", p(80, 45) == (255, 255, 255) and proche(p(60, 60), (255, 0, 0)), (p(80, 45), p(60, 60))); ok("deux tracés au bord commun", proche(p(165, 60), (255, 0, 0)) and proche(p(195, 60), (255, 0, 0)))
ok("trait transparent égal aux angles", proche(p(250, 60), p(250, 30), 2) and proche(p(243, 23), p(250, 60), 2), (p(250, 60), p(250, 30), p(243, 23))); ok("angle vif", proche(p(372, 22), (0, 0, 0)), p(372, 22))
