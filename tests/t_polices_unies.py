"""Des lettres faites de morceaux qui se recouvrent (Outfit et bien d'autres polices de Google) : refaites d'un seul tenant, elles n'ont plus de trou sous un effet, et leur graisse se règle toujours"""
import http.server, os, sys, tempfile, threading, time; sys.path.insert(0, os.environ["AK_TESTS"]); from commun import *
from bl_ext.user_default.nemo_kit import axes, axes_ui, fx, police_unie as P, police_variable as V, polices_google as G, polices_google_ui as U, rangement, text_range as tr
C, D, N = bpy.context, bpy.data, bpy.ops.nemo_kit
B = open(os.path.join(os.environ["AK_TESTS"], "police_variable.ttf"), "rb").read(); v = V.Variable(B, [])
FINE, GRASSE = v.police(None), V.Variable(B, ["wght"]).police(((0, 0.0, 1.0, 1.0),))

# ---------- le dessin
carre = lambda x, y, X, Y: ([x, x, X, X], [y, Y, Y, y])
def lettre(*L):
    X, Y, S, Z = [], [], [], []
    for x, y in L: X += x; Y += y; S += [1] * len(x); Z.append(len(X) - 1)
    return P.unit(X, Y, S, Z)
trou = lambda x, y, X, Y: tuple(q[::-1] for q in carre(x, y, X, Y))
def aire(q): A = P.arcs(*q); F = P.points(A, P.T); a, b = F[:, :-1].reshape(-1, 2), F[:, 1:].reshape(-1, 2); return round(abs((a[:, 0] * b[:, 1] - a[:, 1] * b[:, 0]).sum() / 2))
q = lettre(carre(40, 0, 60, 100), carre(0, 40, 100, 60)); ok("une croix : un seul contour de douze points", q and len(q[3]) == 1 and len(q[0]) == 12 and aire(q) == 3600, q)
ok("déjà d'un seul tenant : on n'y touche pas", lettre(carre(0, 0, 100, 100), trou(20, 20, 80, 80)) is None)
q = lettre(carre(0, 0, 100, 100), trou(20, 20, 80, 80), carre(45, -50, 55, 150)); ok("une barre qui traverse un trou le partage en deux", q and len(q[3]) == 3 and aire(q) == 100 * 100 - 60 * 60 + 60 * 10 + 10 * 100, q)
q = lettre(carre(0, 0, 100, 100), carre(20, 20, 80, 80)); ok("un morceau caché dans un autre disparaît", q and len(q[3]) == 1 and aire(q) == 10000, q)
q = lettre(carre(0, 0, 50, 100), carre(50, 0, 100, 100)); ok("deux morceaux collés n'en font qu'un", q and len(q[3]) == 1 and aire(q) == 10000, q)
r = ([0, 0, 50, 100, 100, 100, 50, 0], [50, 100, 100, 100, 50, 0, 0, 0], [1, 0] * 4, [7]); q = P.unit(r[0] + carre(40, 50, 60, 200)[0], r[1] + carre(40, 50, 60, 200)[1], r[2] + [1] * 4, [7, 11])
ok("les courbes restent des courbes", q and len(q[3]) == 1 and 0 in q[2] and abs(aire(q) - 8333 - 2040) < 60, q and (aire(q), q))
ok("ce qui n'est pas une police, ou une police variable : rien", P.police(b"rien") is None and P.police(B) is None)
u = P.police(FINE); d = V.Dessins(u); la = d.lettres(); ok("les autres lettres ne bougent pas", u and d.glyphe(la[ord("I")])[1:] == V.Dessins(FINE).glyphe(la[ord("I")])[1:] and len(d.glyphe(la[ord("T")])[4]) == 1)

# ---------- dans Blender, sous un effet
class Faux(http.server.BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def do_GET(self):
        g = "900" if "900" in self.path else "400"; b = f"src: url({G.FICHIERS}s/{g}.ttf)".encode() if "/css2" in self.path else GRASSE if g == "900" else FINE
        self.send_response(200); self.send_header("Content-Length", str(len(b))); self.end_headers(); self.wfile.write(b)
srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Faux); threading.Thread(target=srv.serve_forever, daemon=True).start()
G.FEUILLE, G.FICHIERS = f"http://127.0.0.1:{srv.server_port}/css2", f"http://127.0.0.1:{srv.server_port}/f/"
DOS = tempfile.mkdtemp(); rangement.dossier = lambda path="": (os.makedirs(os.path.join(DOS, path), exist_ok=True), os.path.join(DOS, path))[1]
G.liste()["Outfit"] = "s", ["4", "9"]; U.en_ligne = lambda: True
def pose(p): N.google_font(police="Outfit", forme="Regular") if p is None else setattr(C.object.data, "font", D.fonts.load(p))
def surface(o):
    C.view_layer.update(); e = o.evaluated_get(C.evaluated_depsgraph_get()); m = e.to_mesh(); a = sum(p.area for p in m.polygons); e.to_mesh_clear(); return a
def texte(p=None):
    N.add_layer(kind="TEXT"); o = C.object; o.data.body = "T"; pose(p); fx.rebuild(o); return o
def sous_effet(o): i = fx.add(C, o, "texte"); fx.rebuild(o); return surface(o)
compo(480, 270); brut = os.path.join(OUT, "brute.ttf"); open(brut, "wb").write(FINE)
a = texte(brut); s = surface(a); t = sous_effet(a); ok("la police telle quelle a bien un trou sous un effet", s > 0 and t < s * .97, (s, t))
o = texte(); s2 = surface(o); t = sous_effet(o); ok("posée par le kit : même lettre", abs(s2 - s) < s * 1e-3, (s, s2)); ok("et plus de trou sous un effet", abs(t - s) < s * 2e-3, (s, t))
ok("un projet d'avant garde sa police", a.data.font != o.data.font and not U.unie(a.data.font) and U.unie(o.data.font))
ok("les deux fichiers sont gardés", sorted(os.listdir(U.dossier())) == ["Outfit-Regular.ttf", G.UNIES] and open(os.path.join(U.dossier(), "Outfit-Regular.ttf"), "rb").read() == FINE, os.listdir(U.dossier()))

# ---------- régler sa graisse
o = texte(); s = surface(o); dit = axes_ui.demande(o, "wght")
for _ in range(200):
    if not axes_ui.S: break
    axes_ui._attend(); time.sleep(.02)
ok("sa graisse se règle", not dit and not axes_ui.mal["dit"] and "ak_axe_wght" in o, (dit, axes_ui.mal))
ok("au départ : la même lettre, sans trou", abs(surface(o) - s) < s * 3e-3, (s, surface(o))); o["ak_axe_wght"] = 900.0; o.update_tag(); ok("plus grasse", surface(o) > s * 1.2, surface(o))

# ---------- un projet d'avant, ouvert sans réseau ni fichier
for f in [f for f in D.fonts if U.unie(f)]: D.fonts.remove(f)
rangement.dossier = lambda path="", d=tempfile.mkdtemp(): (os.makedirs(os.path.join(d, path), exist_ok=True), os.path.join(d, path))[1]
U.en_ligne = lambda: False; vieille = next(f for f in D.fonts if f.filepath.endswith("Outfit-Regular.ttf")); o = texte(); ok("la police déjà dans le projet sert encore", o.data.font == vieille, o.data.font)
