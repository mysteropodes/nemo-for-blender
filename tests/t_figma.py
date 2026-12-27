"""Import Figma : un petit cadre inventé ici, la clé d'accès, et un faux Figma sur cette machine"""
GARDE = "Planche|Carte|Rond|Photo|Titre|Fil|Voile|Cadre|Pile|Vide|Caché|Pilule|Groupe|Bouton"
import os, sys; sys.path.insert(0, os.environ["AK_TESTS"]); from commun import *
import http.server, json, stat, tempfile, threading, time
import numpy as np
from bl_ext.user_default.nemo_kit import documents, figma_lu as F, figma_web as W, import_figma, pixels, rangement
from bl_ext.user_default.nemo_kit.shapes2d import Group, bounds, shapes_of, to_linear, to_srgb

def uni(r, g, b, a=1, k=1): return {"type": "SOLID", "blendMode": "NORMAL", "opacity": k, "color": {"r": r, "g": g, "b": b, "a": a}}
def n(kind, name, x, y, w, h, *kids, ax=0, ay=0, **more):
    q = {"id": f"1:{len(IDS)}", "type": kind, "name": name, "blendMode": "PASS_THROUGH", "relativeTransform": [[1, 0, x], [0, 1, y]], "size": {"x": w, "y": h}, "absoluteBoundingBox": {"x": ax + x, "y": ay + y, "width": w, "height": h}, "fills": [], "strokes": [], "effects": [], **more}
    if kids: q["children"] = list(kids)
    IDS.append(q["id"]); return q
IDS = []
ombre = lambda x, y, r, a: {"type": "DROP_SHADOW", "visible": True, "blendMode": "NORMAL", "radius": r, "offset": {"x": x, "y": y}, "color": {"r": 0, "g": 0, "b": 0, "a": a}}
def lu(q, images=None):
    st = documents.store("essai.figma"); return import_figma.read(q, st, images or {}), st

# ---------- les liens
K = "AbCdEf0123456789xyzXYZ"
for u, want in ((f"https://www.figma.com/design/{K}/Mon-fichier?node-id=12-345&t=x", (K, "12:345")), (f"figma.com/file/{K}/x", (K, "")), (f"https://www.figma.com/design/{K}/branch/{K[::-1]}/x?node-id=1-2", (K[::-1], "1:2")), (f"https://www.figma.com/proto/{K}/x?node-id=I5%3A2%3B7%3A1", (K, "I5:2;7:1"))):
    ok("lien " + u[:44], F.link(u) == want, F.link(u))
def refuse(u):
    try: F.link(u); return False
    except ValueError: return True
ok("liens refusés", all(map(refuse, ("", "bonjour", f"https://figma.com.pirate.test/design/{K}/x", f"https://www.figma.com/board/{K}/x", "https://www.figma.com/design/", f"https://www.figma.com/design/{K[:5]}/x"))))

# ---------- couleurs : ce que Figma montre, à l'écran
for c, a, sous in (((0, 0, 0), .7, (1, 1, 1)), ((1, 1, 1), .3, (0, 0, 0)), ((0, 0, 0), .2, (.5, .5, .5))):
    k = F.matched(c, a, sous); vu = to_srgb(tuple(k * p + (1 - k) * q for p, q in zip(to_linear(c), to_linear(sous))))
    ok(f"transparence {a}", all(abs(v - (a * p + (1 - a) * q)) < .01 for v, p, q in zip(vu, c, sous)), vu)
q = F.together([(0, 4, 2, (0, 0, 0), .1), (0, 8, 6, (0, 0, 0), .1)])
ok("ombres réunies", abs(q[1] - 6) < 1e-6 and 4 < q[2] < 6 and abs(q[4] - .19) < 1e-6, q)

# ---------- géométrie
r = n("RECTANGLE", "Carte", 10, 20, 100, 60, fills=[uni(1, 0, 0)], strokes=[uni(0, 0, 1)], strokeWeight=8, strokeAlign="INSIDE", rectangleCornerRadii=[20, 0, 0, 20])
d, _ = lu(n("FRAME", "Planche", 5, 5, 200, 100, r))
s = next(shapes_of(d.root)); ok("contour intérieur : un seul calque, rentré de moitié", s.line and s.fill and [round(v) for v in bounds(s.subs)] == [14, 24, 106, 76], bounds(s.subs))
d, _ = lu(n("FRAME", "Planche", 0, 0, 200, 100, n("ELLIPSE", "Rond", 0, 0, 50, 50, fills=[uni(1, 0, 0)], fillGeometry=[{"path": "M0 0L50 0L50 50L0 50Z", "windingRule": "NONZERO"}], arcData={"startingAngle": 0, "endingAngle": 6.2831853, "innerRadius": 0})))
ok("ellipse : quatre points", len(next(shapes_of(d.root)).subs[0][1]) == 4)
net = {"vertices": [{"position": {"x": 0, "y": 0}}, {"position": {"x": 40, "y": 0}}, {"position": {"x": 40, "y": 40}}], "segments": [{"start": a, "end": b, "startTangent": {"x": 0, "y": 0}, "endTangent": {"x": 0, "y": 0}} for a, b in ((0, 1), (1, 2))]}
fil = n("VECTOR", "Fil", 30, 30, 40, 40, strokes=[uni(0, 0, 0)], strokeWeight=4, strokeAlign="CENTER", strokeCap="ROUND", strokeJoin="ROUND", vectorNetwork=net, strokeGeometry=[{"path": "M-2 -2L42 -2L42 42L38 42L38 2L-2 2Z", "windingRule": "NONZERO"}])
d, _ = lu(n("FRAME", "Planche", 0, 0, 200, 100, fil)); s = next(shapes_of(d.root))
ok("trait ouvert : un vrai contour", s.fill is None and s.width == 4 and s.cap == 0 and not s.subs[0][0] and len(s.subs[0][1]) == 3 and [round(v) for v in bounds(s.subs)] == [30, 30, 70, 70], (s.width, bounds(s.subs)))

q = n("FRAME", "Planche", 0, 0, 200, 100, n("RECTANGLE", "Carte", 150, 0, 100, 60, fills=[uni(1, 0, 0)]), fills=[uni(1, 1, 1)], clipsContent=True); st = documents.store("essai.figma")
ok("dans sa propre compo : pas de dossier de plus ; dans une autre : coupé au bord", [[k.name for k in import_figma.read(q, st, {}, a).root.kids] for a in (True, False)] == [["Fond", "Carte"], ["Fond", "Planche"]])

q = lambda x: [k.shadow is not None for k in lu(n("FRAME", "Cadre", 0, 0, 200, 100, n("FRAME", "Bouton", 0, 0, 100, 40, n("RECTANGLE", "Carte", x, 5, 50, 20, fills=[uni(1, 0, 0)]), fills=[uni(1, 1, 1)], effects=[ombre(0, 4, 8, .3)])))[0].root.kids[0].kids] + [lu(n("FRAME", "Cadre", 0, 0, 200, 100, n("FRAME", "Bouton", 0, 0, 100, 40, n("RECTANGLE", "Carte", x, 5, 50, 20, fills=[uni(1, 0, 0)]), fills=[uni(1, 1, 1)], effects=[ombre(0, 4, 8, .3)])))[0].root.kids[0].shadow is not None]
ok("ombre d'un cadre plein : sur son fond ; si quelque chose dépasse : sur le dossier", q(10) == [True, False, False] and q(80) == [False, False, True], (q(10), q(80)))

# ---------- images : remplir, contenir, tourner
for how, W_, H_, want in (("FILL", 200, 100, [-50, 0, 150, 100]), ("FIT", 200, 100, [0, 25, 100, 75])):
    m, _t = F.laid({"scaleMode": how}, {"size": {"x": 100, "y": 100}}, W_, H_); ok("image " + how, [round(v) for v in (m[4], m[5], m[4] + m[0], m[5] + m[3])] == want, m)
ok("mur de planches", [f["name"] for f in F.sheets({"type": "DOCUMENT", "children": [{"type": "CANVAS", "children": [n("FRAME", "Cadre", 0, 0, 90000, 900, n("FRAME", "Cadre a", 0, 0, 10, 10), n("FRAME", "Cadre b", 0, 0, 10, 10)), n("FRAME", "Cadre c", 0, 0, 10, 10), n("TEXT", "Titre", 0, 0, 9, 9)]}]})] == ["Cadre a", "Cadre b", "Cadre c"])

# ---------- un cadre entier, en calques
im = np.zeros((20, 40, 4), np.uint8); im[..., 0], im[..., 3] = 255, 255; tmp = tempfile.mkdtemp(); pixels.png(os.path.join(tmp, "abc.png"), im)
titre = n("TEXT", "Titre", 20, 200, 300, 48, characters="deux mots", fills=[uni(1, 1, 1)], characterStyleOverrides=[0] * 5 + [1] * 4, styleOverrideTable={"1": {"fills": [uni(1, 0, 0)]}},
          style={"fontFamily": "DejaVu Sans", "fontSize": 40, "fontWeight": 400, "lineHeightPx": 48, "textAlignHorizontal": "CENTER", "textAlignVertical": "TOP", "textAutoResize": "HEIGHT", "textCase": "UPPER"})
pile = [n("RECTANGLE", "Pilule", 100, 40, 300, 100, fills=[uni(1, 1, 1)], cornerRadius=50, isMask=True, maskType="ALPHA"),
        n("ELLIPSE", "Rond", 110, 50, 80, 80, fills=[uni(0, 1, 0)], effects=[ombre(0, 0, 20, .9)], fillGeometry=[{"path": "M0 0L1 0L1 1Z", "windingRule": "NONZERO"}]),
        n("RECTANGLE", "Voile", 0, 0, 600, 20, fills=[uni(1, 0, 0)])]
planche = n("FRAME", "Planche", 900, 900, 480, 270, ax=-900, ay=-900, *( n("GROUP", "Groupe", 0, 0, 480, 270, *pile), n("RECTANGLE", "Photo", 420, 0, 60, 60, fills=[{"type": "IMAGE", "scaleMode": "FILL", "imageRef": "abc"}]), titre,
            n("RECTANGLE", "Caché", 0, 0, 5, 5, fills=[uni(1, 1, 1)], visible=False), n("RECTANGLE", "Bouton", 0, 180, 60, 60, fills=[uni(1, 1, 1, k=.5)]), n("TABLE", "Vide", 0, 0, 5, 5)), fills=[uni(0, 0, 0)], clipsContent=True)
compo(); d, st = lu(planche, {"abc": os.path.join(tmp, "abc.png")})
documents.place(bpy.context, d, st); O = {o.name: o for o in bpy.data.objects}
ok("remarque pour ce qui n'existe pas ici", list({k: n for k, n in d.notes.items() if not k.startswith("police absente")}.values()) == [1] and any("d'un autre genre" in k for k in d.notes), dict(d.notes))
t = next(o for o in O.values() if o.type == "FONT")
ok("texte : casse, alignement, deux couleurs", t.data.body == "DEUX MOTS" and t.data.align_x == "CENTER" and len(t.data.materials) == 2 and {c.material_index for c in t.data.body_format[5:9]} == {1} and t.data.body_format[0].material_index == 0, [c.material_index for c in t.data.body_format])
ok("calque caché", not O["Caché"].ak_visible and O["Bouton"].ak_visible)
p = rendu("figma")
haut = lambda x, y: p(x, 269 - y)
ok("fond et image", proche(haut(300, 160), (0, 0, 0, 255)) and proche(haut(450, 30), (255, 0, 0, 255), 4), (haut(300, 160), haut(450, 30)))
ok("moitié blanche sur noir : un gris moyen, comme dans Figma", proche(haut(30, 210), (128, 128, 128, 255), 4), haut(30, 210))
ok("le masque découpe", proche(haut(20, 10), (0, 0, 0, 255)) and proche(haut(300, 10), (0, 0, 0, 255)), (haut(20, 10), haut(300, 10)))
# de longues facettes très fines : Blender y mesurait un écart, et des morceaux du rond manquaient au rendu
compo(516, 188, (1, 1, 1)); d, st = lu(n("FRAME", "Cadre", 0, 0, 515, 188, n("RECTANGLE", "Pilule", 0, 0, 515, 188, fills=[uni(1, 1, 1)], cornerRadius=600, isMask=True, maskType="ALPHA"),
    n("ELLIPSE", "Rond", 10.75, 11.38, 164, 164, fills=[uni(0, 1, 0)], effects=[ombre(0, 0, 20, .9)], fillGeometry=[{"path": "M0 0L1 0L1 1Z", "windingRule": "NONZERO"}])))
documents.place(bpy.context, d, st); p = rendu("figma_rond"); rond = [p(round(92.7 + r * np.cos(a)), round(94.6 + r * np.sin(a))) for r in range(0, 80, 2) for a in np.arange(0, 6.28, .05)]
ok("une forme sous un masque est entière, et devant son ombre", all(proche(q, (0, 255, 0, 255), 4) for q in rond), (sum(not proche(q, (0, 255, 0, 255), 4) for q in rond), len(rond)))

# ---------- la clé d'accès
CLE = "figd_" + "essai" * 8; dossier, vraies = tempfile.mkdtemp(), (rangement.dossier, W.VARS)
rangement.dossier, W.VARS = (lambda path="": dossier), ()
ok("pas de clé", W.key() == "" and not W.mine())
W.keep("  " + CLE + "\n"); f = os.path.join(dossier, "figma.cle")
ok("clé gardée, pour cette personne seulement", W.key() == CLE and W.mine() and (os.name == "nt" or stat.S_IMODE(os.stat(f).st_mode) == 0o600))
try: W.keep("trop court"); faux = False
except W.Refused as e: faux = "court" not in str(e)
ok("clé mal formée : refusée, l'ancienne reste, rien n'est répété", faux and W.key() == CLE)
blend = os.path.join(tmp, "essai.blend"); bpy.ops.wm.save_as_mainfile(filepath=blend, compress=False, copy=True)
ok("la clé n'est pas dans le projet enregistré", CLE.encode() not in open(blend, "rb").read())

# ---------- un faux Figma
VU = []
class Faux(http.server.BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def do_GET(self):
        VU.append((self.path, self.headers.get("X-Figma-Token")))
        code, corps, plus = 200, b"{}", {}
        if self.path.startswith("/v1/files/PERDU"): code = 404
        elif self.path.startswith("/v1/files/TROP"): code, plus = 429, {"Retry-After": "30"}
        elif self.path.startswith("/v1/files/AILLEURS"): code, plus = 302, {"Location": f"http://127.0.0.1:{PORT}/vole"}
        elif "/images" in self.path: corps = json.dumps({"meta": {"images": {"abc": "https://exemple.test/abc.png"}}}).encode()
        elif "/nodes" in self.path: corps = json.dumps({"name": "Fichier", "nodes": {"1:2": {"document": planche}}}).encode()
        self.send_response(code); [self.send_header(*q) for q in {**plus, "Content-Length": str(len(corps))}.items()]; self.end_headers(); self.wfile.write(corps)
srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Faux); PORT = srv.server_port; threading.Thread(target=srv.serve_forever, daemon=True).start()
W.API, W.picture = f"http://127.0.0.1:{PORT}/v1/", lambda url, job: open(os.path.join(tmp, "abc.png"), "rb").read()
def fait(work):
    j = W.Job(work, CLE); j.thread.join(20); return j
j = fait(W.look("FICHIER", "1:2")); ok("un lien vers un cadre", j.out and [f["name"] for f in j.out["frames"]] == ["Planche"] and VU[-1][1] == CLE, j.bad)
k = fait(W.bring(j.out, [planche["id"]])); ok("ses images", k.out and list(k.out["images"]) == ["abc"], k.bad)
avant = len(VU); fait(W.look("FICHIER", "1:2")); ok("rien n'est redemandé deux fois", len(VU) == avant)
bad = {q: fait(W.look(q, "1:2")).bad for q in ("PERDU", "TROP", "AILLEURS")}
ok("refus dits simplement", all(bad.values()) and "30" in bad["TROP"] and len(set(bad.values())) == 3 and CLE not in str(bad), bad)
ok("la clé ne suit pas un renvoi", not any(q[0] == "/vole" for q in VU))
srv.shutdown(); W.keep(""); ok("clé oubliée", W.key() == "" and not os.path.exists(f)); rangement.dossier, W.VARS = vraies
json.dump({"document": {"type": "DOCUMENT", "id": "0:0", "children": [{"type": "CANVAS", "id": "0:1", "children": [planche]}]}, "name": "Fichier"}, open(os.path.join(tmp, "figma.json"), "w"))
j = fait(W.load(os.path.join(tmp, "figma.json"))); k = fait(W.bring(j.out, [planche["id"]])); ok("un figma.json déjà là, avec ses images à côté", k.out and k.out["images"]["abc"].endswith("abc.png"), j.bad or k.bad)
