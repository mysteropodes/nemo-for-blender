"""Le panneau d'avis : ce qu'il envoie (à un faux relais sur cette machine, jamais au vrai), ce qu'il n'envoie jamais, et l'enregistrement des actions."""
import bpy, os, sys, json, threading, http.server, urllib.parse as U
sys.path.append(os.path.dirname(__file__))
import os, sys; sys.path.append(os.path.dirname(os.path.abspath(__file__))); from ecran import simule
from bl_ext.user_default.nemo_kit import actions, feedback as F, updates
W = lambda: bpy.context.window_manager.windows[0]
OUT = os.environ["AK_OUT"]; RECU = []; REP = {"code": 200, "corps": {"ok": True}}
class H(http.server.BaseHTTPRequestHandler):
    def do_POST(self):
        RECU.append((self.path, json.loads(self.rfile.read(int(self.headers["Content-Length"]))))); self.send_response(REP["code"]); self.end_headers(); self.wfile.write(json.dumps(REP["corps"]).encode())
    def log_message(self, *a): pass
SV = http.server.HTTPServer(("127.0.0.1", 0), H); threading.Thread(target=SV.serve_forever, daemon=True).start(); F.RELAY = f"http://127.0.0.1:{SV.server_port}/issue"
bpy.context.preferences.system.use_online_access = True
SECRET = "NomSecret_42"
def ok(n, c, i=""): print("RESULTAT", "ok " if c else "ECHEC", n, i, flush=True)
def ev(x, y, t="MOUSEMOVE", v="NOTHING", **m): simule(W(), type=t, value=v, x=int(x), y=int(y), **m)
def lis(u): return {k: v[0] for k, v in U.parse_qs(U.urlsplit(u).query).items()}
def vue(): return next(x for x in W().screen.areas if x.type == "VIEW_3D")
def ctx(): a = vue(); return bpy.context.temp_override(window=W(), area=a, region=next(r for r in a.regions if r.type == "WINDOW"))
def fiche(kind, title, l1="", l2="", **k):
    d = F.draft(); d.kind, d.title, d.l1, d.l2 = kind, title, l1, l2
    for a, b in k.items(): setattr(d, a, b)
    return d
def adresses():
    v = F.versions(); d = fiche("BUG", "Clé & courbe #1", "Étape 1", "Étape 2 : 50 % + ?", steps=False); q = lis(F.address(d))
    ok("web bug : modele et champs du depot", q == {"template": "bug.yml", "title": "Clé & courbe #1", "steps": "Étape 1\nÉtape 2 : 50 % + ?", "versions": v}, q)
    ok("versions", all(x in v for x in ("Nemo Kit " + updates.mine(), "Blender " + bpy.app.version_string)), v)
    perso = [os.path.basename(os.path.expanduser("~")), __import__("platform").node().split(".")[0], "/"]
    ok("versions : ni nom, ni dossier, ni machine", not any(p.lower() in v.lower() for p in perso if p))
    q = lis(F.address(fiche("IDEA", "Duplicateur", "Comme After"))); ok("web idee", q == {"template": "feature.yml", "title": "Duplicateur", "need": "Comme After"}, q)
    q = lis(F.address(fiche("OTHER", "Bravo", "Top"))); ok("web avis", "template" not in q and q["body"].startswith("Top") and v in q["body"])
    ok("idee, avis : rien de joint sans que le panneau le montre", all(not F.trail(fiche(k, "t", "x", steps=True)) and "commands" not in F.payload(fiche(k, "t", "x", steps=True))["body"] for k in ("IDEA", "OTHER")))
    actions.S["steps"] = [[i, "command", "nemo_kit.long_%d value=1" % i, 1] for i in range(200)]
    u = F.address(fiche("BUG", "Long", "é" * 400, steps=True)); s = lis(u)["steps"]; ok("web tres long : raccourci, texte et fin gardes", len(u) <= F.LONG and "é" * 400 in s and "long_199 " in s and "long_0 " not in s, len(u))
    F.empty(); ok("vide apres envoi", not F.draft().title and not actions.S["steps"])
def rouge(): ok("pas d'enregistrement au depart", not actions.S["on"]); bpy.ops.nemo_kit.record(); ok("enregistrement lance", actions.S["on"])
def forme():
    with ctx(): bpy.ops.nemo_kit.add_layer("EXEC_DEFAULT", True, kind="RECT")
    W().view_layer.objects.active.name = SECRET; W().view_layer.objects.active.select_set(True)
def bouge(): W().view_layer.objects.active.location.x += 1
def image(): W().scene.frame_set(12)
def cle():
    with ctx(): W().view_layer.objects.active.keyframe_insert("location")
def geste():
    a = vue(); X, Y = a.x + a.width // 2, a.y + a.height // 2
    for t, v, d in (("MOUSEMOVE", "NOTHING", 0), ("LEFTMOUSE", "PRESS", 0), ("MOUSEMOVE", "NOTHING", 30), ("MOUSEMOVE", "NOTHING", 60), ("LEFTMOUSE", "RELEASE", 60)): ev(X + d, Y, t, v)
def outil():
    with ctx(): bpy.ops.wm.tool_set_by_id(name="builtin.rotate")
def rate():
    def boum(): raise ValueError("rate exprès " + os.path.expanduser("~") + "/Mon dossier/ProjetSecret.blend")
    bpy.app.timers.register(boum, first_interval=.01)
def annule():
    with ctx(): bpy.ops.ed.undo()
def shot(n):
    def f():
        with bpy.context.temp_override(window=W()): bpy.ops.wm.redraw_timer(type="DRAW_WIN_SWAP", iterations=4); bpy.ops.screen.screenshot(filepath=OUT + "/" + n + ".png")
    return f
def rien(): [a.tag_redraw() for a in W().screen.areas]
def fini():
    bpy.ops.nemo_kit.record(); L = "\n".join(actions.lines()); print(L)
    for n, x in (("creation", "add_layer kind=RECT"), ("reglage deplace", "value "), ("image", "frame 12"), ("cle", "keys "), ("outil", "tool builtin.rotate"), ("erreur du code", "ERROR ValueError"), ("annulation", "undo")): ok("enregistre : " + n, x in L)
    ok("enregistre : ni nom de calque, ni dossier, ni fichier", SECRET not in L and "ProjetSecret" not in L and "Mon dossier" not in L and os.path.expanduser("~") not in L); ok("crochet d'erreur retire", sys.excepthook is not actions._error)
def voir(): d = F.draft(); d.title, d.see = "La forme saute quand je la tourne", True; d.l1 = "Rectangle, clé, puis rotation"
def envoie(): F.draft().via = "SEND"; ok("envoi lance", "FINISHED" in bpy.ops.nemo_kit.feedback("EXEC_DEFAULT"))
def arrive():
    p, d = RECU[-1]; print(d["body"]); ok("relais : adresse, titre, etiquettes", p == "/issue" and d["title"] == "[Nemo Kit] La forme saute quand je la tourne" and d["labels"] == ["pending", "nemo-kit", "bug"], d["labels"])
    ok("relais : texte, versions, actions", all(x in d["body"] for x in ("Rectangle, clé", "Nemo Kit ", "add_layer", "ERROR"))); ok("relais : rien de prive", SECRET not in json.dumps(d) and os.path.expanduser("~") not in json.dumps(d)); ok("brouillon vide", not F.draft().title)
def refus(): REP.update(code=400, corps={"error": "rejected: too many links"}); fiche("OTHER", "Garde-moi", "texte"); bpy.ops.nemo_kit.feedback("EXEC_DEFAULT")
def garde(): ok("refus : message garde", F.draft().title == "Garde-moi" and F.draft().l1 == "texte"); ok("avis sans actions ? jamais en trop", len(RECU) == 2, len(RECU))
def hors():
    bpy.context.preferences.system.use_online_access = False
    try: r = bpy.ops.nemo_kit.feedback("EXEC_DEFAULT")
    except RuntimeError as e: r = str(e)
    ok("hors ligne : rien ne part", "FINISHED" not in r and len(RECU) == 2 and F.draft().title == "Garde-moi"); fiche("BUG", " ")
    try: r = bpy.ops.nemo_kit.feedback("EXEC_DEFAULT")
    except RuntimeError as e: r = str(e)
    ok("vide : rien ne part", "FINISHED" not in r and len(RECU) == 2)
def esc(): ev(5, 5, "ESC", "PRESS"); ev(5, 5, "ESC", "RELEASE")
def ouvre(): F._open()
def centre(): ev(900, 700)
def fin(): print("FIN", flush=True); bpy.ops.wm.quit_blender()
PAS = [rien, rien, adresses, centre, rien, ouvre, rien, rien, shot("panneau"), rouge, rien, rien, rien, rien, rien, rien, shot("enregistre"), forme, rien, bouge, rien, image, rien, cle, rien, geste, rien, rien, outil, rien, rate, rien, annule, centre, rien, voir, fini, rien, rien, rien, rien,
       shot("actions"), esc, centre, rien, envoie, rien, rien, rien, shot("merci"), arrive, esc, centre, rien, refus, rien, rien, rien, shot("refus"), garde, esc, hors, centre, rien, ouvre, rien, rien, rien, shot("horsligne"), esc, fin]
def boucle():
    f = PAS.pop(0)
    try: f()
    except Exception:
        import traceback; traceback.print_exc(); ok(getattr(f, "__name__", "?"), False)
    return .25 if PAS else None
bpy.app.timers.register(boucle, first_interval=3)
