"""Google Fonts : la liste, le téléchargement depuis un faux Google sur cette machine, la police dans le projet, le projet rouvert sans le fichier. Les polices d'essai sont celles de Blender, renommées"""
GARDE = "Mot|Autre"
import os, sys; sys.path.insert(0, os.environ["AK_TESTS"]); from commun import *
import glob, http.server, shutil, tempfile, threading, time
from bl_ext.user_default.nemo_kit import polices_google as G, polices_google_ui as U, rangement, sysfonts, text_prets
from bl_ext.user_default.nemo_kit.text_noeuds import inputs

# ---------- la liste
L = G.liste()
ok("la liste", len(L) > 1800 and all(n.isascii() and s and set("".join(s)) <= set("123456789i") for n, (_g, s) in L.items()), len(L))
ok("les genres", {g for g, _s in L.values()} <= {"", *G.GENRES})
ok("les styles", [G.nom_style(s) for s in ("4", "4i", "7", "7i", "3")] == ["Regular", "Italic", "Bold", "Bold Italic", "Light"])
ok("chercher", G.trouve("playfair dis")[0] == "Playfair Display" and G.trouve("mono jet")[0] == "JetBrains Mono" and G.trouve("ROBOTO")[0] == "Roboto" and not G.trouve("zzzz"), G.trouve("mono jet"))
ok("chercher dans un genre", all(L[n][0] == "m" for n in G.trouve("", "m")) and len(G.trouve("", "m")) > 200)
ok("le style le plus proche", G.proche("Lobster", "7i") == "4" and G.proche("Inter", "7i") == "7i" and G.proche("Playfair Display", "1") == "4", G.proche("Playfair Display", "1"))
def refuse(f):
    try: f(); return ""
    except G.Refus as e: return str(e) or "arrêt"
ok("un nom fabriqué est refusé", refuse(lambda: G.fichier("../../etc/x", "4")) and refuse(lambda: G.fichier("Lobster", "9")))

# ---------- un faux Google
VRAIES = sorted(glob.glob(os.path.join(bpy.utils.system_resource("DATAFILES"), "fonts", "*.*tf*")), key=os.path.getsize)
def ttf():
    for p in VRAIES:
        with open(p, "rb") as f: b = f.read()
        if b[:4] in G.DEBUTS: yield b
POLICE = next(ttf(), None)
if POLICE is None:                                      # Blender ne livre que des .woff2 : on les rouvre avec un vrai .ttf du système (sur Mac, Arial : Helvetica est un .ttc)
    q = sysfonts.find("dejavusans, arial")
    with open(q[0], "rb") as f: POLICE = f.read()
Z = {"mode": "", "vus": []}
class Faux(http.server.BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def do_GET(self):
        Z["vus"].append(self.path); b = POLICE
        if "/css2" in self.path:
            if Z["mode"] == "inconnue": self.send_error(400); return
            b = f"@font-face {{ src: url({'https://pirate.test/' if Z['mode'] == 'ailleurs' else G.FICHIERS}s/x.ttf) format('truetype'); }}".encode()
        elif Z["mode"] == "page": b = b"<html>connectez-vous au wifi</html>"
        elif Z["mode"] == "lente": time.sleep(1)
        self.send_response(200); self.send_header("Content-Length", str(len(b))); self.end_headers(); self.wfile.write(b)
srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Faux); threading.Thread(target=srv.serve_forever, daemon=True).start()
G.FEUILLE, G.FICHIERS = f"http://127.0.0.1:{srv.server_port}/css2", f"http://127.0.0.1:{srv.server_port}/f/"
D = tempfile.mkdtemp(); rangement.dossier = lambda path="": (os.makedirs(os.path.join(D, path), exist_ok=True), os.path.join(D, path))[1]
for mode, mot in (("inconnue", "ne donne pas"), ("ailleurs", "illisible"), ("page", "illisible")):
    Z["mode"] = mode; e = refuse(lambda: G.prend(U.dossier(), "Lobster", "4")); ok(f"réponse {mode} : refusée, rien n'est gardé", mot in e and not os.listdir(U.dossier()), e)
Z.update(mode="", vus=[])
p = G.prend(U.dossier(), "Playfair Display", "7i"); ok("une police téléchargée", os.path.basename(p) == "PlayfairDisplay-BoldItalic.ttf" and os.path.getsize(p) == len(POLICE), p)
ok("ce qui est demandé", Z["vus"][0].endswith("?family=Playfair+Display:ital,wght@1,700"), Z["vus"])
G.prend(U.dossier(), "Playfair Display", "7i"); ok("la deuxième fois, rien n'est demandé", len(Z["vus"]) == 2)
ok("celles qui sont là", G.gardees(U.dossier()) == {"Playfair Display": ["7i"]}, G.gardees(U.dossier()))

# ---------- dans la compo
compo(); bpy.ops.nemo_kit.add_layer(kind="TEXT", color=(1, 1, 1)); o = bpy.context.object; o.name = "Mot"; o.data.body = "Mot"; avant = o.data.font
def ouvre(lettres=False): U.S.clear(); U.S.update(avant=[(o.name, o.data.font.name)], lettres=lettres, style="4", dit="")
def attends():
    for _ in range(3000):
        if not U.S.get("travail"): return
        U._attend(); time.sleep(.02)
U.en_ligne = lambda: False
ouvre(); U.veut("Lobster", "4"); ok("sans accès en ligne : rien ne part, c'est dit", len(Z["vus"]) == 2 and "accès à Internet" in U.S["dit"] and o.data.font == avant)
U.veut("Playfair Display", "7i"); attends(); ok("sans accès en ligne : une police gardée sert", o.data.font != avant and o.data.font.packed_file and not U.S["dit"])
U._remet(); U._fini(); ok("annuler remet celle d'avant et enlève l'essai du projet", o.data.font == avant and len(bpy.data.fonts) == 1, list(bpy.data.fonts))
U.en_ligne = lambda: True; Z["mode"] = "lente"
ouvre(); U.veut("Lobster", "4"); U.veut("Pacifico", "4"); attends()
ok("deux clics de suite : la dernière gagne", "Pacifico" in o.data.font.filepath and U.S.get("voulu") == ("Pacifico", "4"), o.data.font.filepath)
U.veut("Anton", "4"); U.S["fermee"] = True; attends(); ok("fenêtre fermée avant l'arrivée : elle se pose quand même", "Anton" in o.data.font.filepath and not U.S, o.data.font.filepath)
ok("il ne reste que la police gardée", len([f for f in bpy.data.fonts if f.filepath != "<builtin>"]) == 1, [f.filepath for f in bpy.data.fonts])

# ---------- depuis un script : une seule commande, sans fenêtre
Z["mode"] = ""
def refuse_op(police, forme="Regular"):
    try: bpy.ops.nemo_kit.google_font(police=police, forme=forme); return ""
    except RuntimeError as e: return str(e)
def refuse_net(): U.en_ligne = lambda: False; Z["vus"].clear(); e = refuse_op("Roboto"); U.en_ligne = lambda: True; return e
ok("script : la police demandée est posée et mise dans le projet", not refuse_op("playfair display", "bold italic") and "PlayfairDisplay-BoldItalic" in o.data.font.filepath and o.data.font.packed_file and not U.S, o.data.font.filepath)
ok("script : la même encore ne l'ajoute pas deux fois", not refuse_op("Playfair Display", "Bold Italic") and len([f for f in bpy.data.fonts if "Playfair" in f.filepath]) == 1)
garde = o.data.font; e = refuse_op("Police Inventée"), refuse_op("Lobster", "Bold"), refuse_net()
ok("script : nom, style ou réseau qui manquent, la raison est dite et rien ne change", "Google Fonts" in e[0] and "Regular" in e[1] and "accès à Internet" in e[2] and not Z["vus"] and o.data.font == garde, e)

# ---------- animé lettre par lettre, puis rouvert sans le fichier
Z["mode"] = ""; bpy.ops.nemo_kit.animate_text(style=next(iter(text_prets.PRESETS)))
ouvre(); U.veut("Lobster", "4"); attends(); U._fini(); bpy.context.view_layer.update()
M = [inputs(m)["Police"].value for m in o.modifiers if m.type == "NODES" and "Police" in inputs(m)]
ok("le texte animé a la même police", M and all(f == o.data.font for f in M), M)
fam = sysfonts.sfnt(POLICE)[0]; ok("la police se lit aussi depuis le projet", fam and sysfonts.sfnt(bytes(o.data.font.packed_file.data))[0] == fam, fam)
n = o.data.font.name; q = os.path.join(OUT, "polices.blend"); bpy.context.scene.frame_set(40); w = tuple(o.dimensions)
bpy.ops.wm.save_as_mainfile(filepath=q); shutil.rmtree(D); bpy.ops.wm.open_mainfile(filepath=q); o = bpy.data.objects["Mot"]; bpy.context.view_layer.update()
ok("rouvert sans le fichier : même police, même place", o.data.font.name == n and o.data.font.packed_file and all(abs(a - b) < 1e-4 for a, b in zip(o.dimensions, w)), (tuple(o.dimensions), w))
Z["vus"].clear(); U.en_ligne = lambda: False; ouvre(); U.veut("Lobster", "4"); ok("elle resert depuis le projet, sans réseau ni fichier", not U.S["dit"] and not Z["vus"] and len([f for f in bpy.data.fonts if "Lobster" in f.filepath]) == 1)
