"""Importer de Figma, dans la fenêtre : coller un lien, donner la clé, choisir les cadres, annuler. Le faux Figma est sur cette machine, le contenu est inventé ici"""
GARDE = "Accueil|Contact|Équipe|Fond|Titre"
import http.server, json, os, sys, tempfile, threading; sys.path.insert(0, os.environ["R"] + "/tests")
from ecran import *; import bpy
from bl_ext.user_default.nemo_kit import figma_ui as U, figma_web as F, rangement
CLE, LIEN, Z = "figd_" + "essai" * 8, "https://www.figma.com/design/AbCdEf0123456789xyzXYZ/Fichier", {}
U.online = lambda: True                                  # l'accès de Blender à Internet reste fermé : ouvert, il irait chercher ses propres fichiers
Z["dossier"] = tempfile.mkdtemp(); rangement.dossier, F.SHARED, F.VARS = (lambda path="": Z["dossier"]), os.path.join(Z["dossier"], "rien"), ()

def n(ident, kind, name, w, h, *kids, **more):
    return {"id": ident, "type": kind, "name": name, "relativeTransform": [[1, 0, 0], [0, 1, 0]], "size": {"x": w, "y": h}, "absoluteBoundingBox": {"x": 0, "y": 0, "width": w, "height": h}, "fills": [], "strokes": [], "effects": [], **({"children": list(kids)} if kids else {}), **more}
uni = lambda r, g, b: [{"type": "SOLID", "color": {"r": r, "g": g, "b": b, "a": 1}}]
CADRES = [n(f"1:{i}", "FRAME", nom, 640, 360, n(f"2:{i}", "RECTANGLE", "Fond", 300, 200, fills=uni(1, .3, .1)), n(f"3:{i}", "TEXT", "Titre", 300, 60, characters=nom, fills=uni(1, 1, 1), style={"fontFamily": "Bfont", "fontSize": 40, "lineHeightPx": 48}), fills=uni(.1, .1, .2)) for i, nom in enumerate(("Accueil", "Contact", "Équipe"))]
class Faux(http.server.BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def do_GET(self):
        Z.setdefault("vus", []).append((self.path, self.headers.get("X-Figma-Token")))
        if "/nodes" in self.path: q = {"name": "Fichier", "nodes": {c["id"]: {"document": c} for c in CADRES if c["id"].replace(":", "%3A") in self.path or c["id"] in self.path}}
        elif "/images" in self.path: q = {"meta": {"images": {}}}
        else: q = {"name": "Fichier", "document": {"type": "DOCUMENT", "id": "0:0", "children": [{"type": "CANVAS", "id": "0:1", "children": [{k: v for k, v in c.items() if k != "children"} for c in CADRES]}]}}
        c = json.dumps(q).encode(); self.send_response(200); self.send_header("Content-Length", str(len(c))); self.end_headers(); self.wfile.write(c)
srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Faux); threading.Thread(target=srv.serve_forever, daemon=True).start(); F.API = f"http://127.0.0.1:{srv.server_port}/v1/"

compos = lambda: sorted(s.name for s in bpy.data.scenes)
milieu = lambda: (lambda r: (r.x + r.width // 2, r.y + r.height // 2))(G("VIEW_3D", "WINDOW"))
def tape(t): ev(*milieu(), t, "PRESS"); ev(*milieu(), t, "RELEASE")
def copie(s): bpy.context.window_manager.clipboard = s
libre = lambda: U.S["job"] is None
deroule([esc, lambda: Z.update(avant=compos()), lambda: copie(LIEN), lambda: touche("V", oskey=True), *[rien] * 4, shot("1_lien"), lambda: ok("coller un lien : rien n'est encore parti", "vus" not in Z and libre()),
    lambda: tape("RET"), *[rien] * 4, shot("2_cle"), lambda: ok("sans clé, l'import attend", U.S["again"] and U.S["again"][0] == LIEN, U.S["again"]),
    lambda: tape("ESC"), rien, rien, lambda: ok("Échap : tout est oublié", U.S["again"] is None and not F.key()),
    lambda: F.keep(CLE), lambda: touche("V", oskey=True), *[rien] * 4, lambda: tape("RET"), quand(lambda: U.S["what"], 3), *[rien] * 3, shot("3_cadres"),
    lambda: ok("les cadres du fichier, une seule demande", U.S["what"] and [c["name"] for c in U.S["what"]["frames"]] == [c["name"] for c in CADRES] and all(v[1] == CLE for v in Z["vus"]), [v[0] for v in Z["vus"]]),
    lambda: tape("RET"), rien, rien, quand(libre, 3), *[rien] * 3, shot("4_poses"), lambda: ok("trois cadres, trois compos", len(compos()) == len(Z["avant"]) + 3, compos()),
    lambda: ok("les calques sont là", sum(o.type == "FONT" for o in bpy.data.objects) == 3), lambda: touche("Z", oskey=True), *[rien] * 4, lambda: ok("Cmd+Z les retire", compos() == Z["avant"], compos()),
    lambda: ok("la clé n'est nulle part dans le projet", CLE not in str([dict(s.items()) for s in bpy.data.scenes]) + str(bpy.context.window_manager.operator_properties_last("nemo_kit.figma_key").key))])
