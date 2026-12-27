"""L'agent, sans fenêtre : les trois façons de parler, ce qu'il fait dans le projet, ce qu'il n'a pas le droit de faire, la clé qui ne sort pas"""
import os, sys; sys.path.insert(0, os.environ["AK_TESTS"]); from commun import *
import json, stat, time
import faux_ia as X
from bl_ext.user_default.nemo_kit import agent_fil as fil, agent_medias as M, agent_outils as O, agent_services as A, agent_web as W, finder, fx_pile, rangement
GARDE = "Titre|Fond"
DIT = {"renvoie vers une autre adresse": ("redirects to another address", "重定向到另一个地址"), "refuse la clé": ("refuses the key", "拒绝了密钥"), "pas permise": ("not allowed", "不可使用"), "coupée": ("cut off", "截断"), "refusé": ("refused", "拒绝")}
A_PART = os.path.join(OUT, "agent_reglages"); os.makedirs(A_PART, exist_ok=True)      # deux essais lancés ensemble ne partagent ni clé ni choix
rangement.dossier = lambda path="": os.makedirs(os.path.join(A_PART, path), exist_ok=True) or os.path.join(A_PART, path); W.REGLAGES.forget()
F, N = fil.F, {k: v for k, v in A.SERVICES.items()}
CLE = "sk-essai-0123456789abcdef"
def branche(s, genre=None):
    """Le service s, à l'adresse du faux"""
    A.SERVICES[s] = (N[s][0], X.ICI, genre or N[s][2], *N[s][3:]); W.REGLAGES.put("service", s); W.garde(s, CLE)
    if not W.modele(s): W.prend(s, "modele-1")
    X.RECU.clear(); X.SUITE.clear(); fil.neuf()
def tourne(max=60):
    t = time.time()
    while fil.occupe() and time.time() - t < max: fil.tourne(); time.sleep(.01)
def dernier(): return X.RECU[-1][2]
def outil(n, **a): return O.lance(n, a)

# ---------- les adresses et les modèles
ok("adresses", [A.adresse(u) for u in ("https://a.b/v1/", "http://127.0.0.1:1234/v1", "http://localhost:1/v1/chat/completions", "http://a.b/v1", "ftp://a.b", "https://x:y@a.b/v1", "file:///etc", "a.b", "http://127.0.0.1.pirate.test/v1", "http://[::1]:8/v1")]
   == ["https://a.b/v1", "http://127.0.0.1:1234/v1", "http://localhost:1/v1", "", "", "", "", "", "", "http://[::1]:8/v1"])
ok("le modèle pris d'office", [A.choisit(*q) for q in (("claude", ["claude-haiku-5-5", "claude-opus-5-5", "claude-opus-5-6"]), ("claude", ["claude-opus-6-1", "claude-opus-6"]), ("openai", ["gpt-6-luna", "gpt-6-sol", "gpt-6.2-sol", "gpt-6.3-astra"]), ("gemini", ["gemini-2.5-flash", "gemini-3.8-flash", "gemini-3-pro"]), ("ollama", ["llama3:8b", "qwen3:8b", "qwen3-vl:8b"]), ("ollama", ["phi"]), ("ollama", []))]
   == ["claude-opus-5-6", "claude-opus-6-1", "gpt-6.2-sol", "gemini-3.8-flash", "qwen3-vl:8b", "phi", ""])
ok("ceux qui ne servent pas sont écartés", A.modeles({"data": [{"id": "models/gemini-3.8-flash"}, {"id": "text-embedding-3"}, {"id": "x", "supported_parameters": ["temperature"]}, {"id": "y", "supported_parameters": ["tools"]}, {"id": "z", "capabilities": {"function_calling": False}}, None]}) == ["gemini-3.8-flash", "y"])

# ---------- la clé
branche("claude"); p = W.fichier("claude")
ok("la clé est lisible par soi seul", W.cle("claude") == CLE and (sys.platform == "win32" or stat.S_IMODE(os.stat(p).st_mode) == 0o600), oct(os.stat(p).st_mode))
def refuse(k):
    try: W.garde("claude", k); return False
    except W.Refus: return W.cle("claude") == CLE
ok("une clé mal copiée est refusée, l'ancienne reste", all(map(refuse, ("abc", "sk-avec espace 123", "clé-accentuée-é123", "x" * 700))))
t = W.Travail("claude", W.liste); t.fil.join(10); W.retient("claude", t.out or [])
ok("la connexion donne les modèles, le bon est pris", t.out and W.modele("claude") == "modele-1" or W.modele("claude") == "claude-opus-5-6", (t.mal, t.out, W.modele("claude")))
W.prend("claude", "claude-opus-5-6")
t = W.Travail("claude", lambda q: W._demande(q, X.ICI.replace("/v1", "/renvoi"))); t.fil.join(10)
ok("la clé ne suit aucun renvoi", "renvoie vers une autre adresse" in t.mal and not any(q[0] == "/vole" for q in X.RECU), (t.mal, [q[0] for q in X.RECU]))
X.SUITE[:] = [(401, {"error": {"message": f"invalid x-api-key {CLE}"}})]; fil.ecrit("bonjour"); tourne()
ok("clé refusée : dit simplement, sans la clé", "refuse la clé" in F["mal"] and CLE not in F["mal"] and fil.peut_reprendre(), F["mal"])
X.SUITE[:] = [(400, {"error": {"message": f"bizarre {CLE}"}})]; fil.reprend(); tourne()
ok("une erreur du service ne montre jamais la clé", "bizarre" in F["mal"] and CLE not in F["mal"], F["mal"])

# ---------- une conversation entière, dans chaque façon de parler
CODE = 'app.beginUndoGroup("x"); var c = app.project.items.addComp("Essai", 480, 270, 1, 2, 25); c.openInViewer(); var f = c.layers.addSolid(couleur("#3F6BF5"), "Fond", 480, 270, 1); var t = c.layers.addText("Bonjour"); t.name = "Titre"; t.property("Position").setValueAtTime(0, [100, 135]); t.property("Position").setValueAtTime(1, [240, 135]); $.writeln("fait " + c.numLayers); app.endUndoGroup();'
def efface():
    from bl_ext.user_default.nemo_kit import comp
    for s in [s for s in bpy.data.scenes if s.name.startswith("Essai")]: comp.drop_scene(s) if len(bpy.data.scenes) > 1 else None
for s, dit, ou in (("claude", X.claude, "/v1/messages"), ("openai", X.reponses, "/v1/responses"), ("mistral", X.chat, "/v1/chat/completions")):
    branche(s); efface(); bpy.context.window_manager.windows[0].scene = sc
    X.SUITE[:] = [lambda _d: dit("Je regarde.", ("projet", {})), lambda _d: dit("", ("script", {"titre": "Le titre", "code": CODE}), ("effet", {"sur": "Titre", "sorte": "blur", "reglages": {"rayon": [{"image": 1, "valeur": 40}, {"image": 20, "valeur": 0}]}})), lambda _d: dit("**Voilà.**")]
    fil.ecrit("Fais un titre"); tourne(); n = bpy.data.scenes.get("Essai"); H = X.RECU[-1][1]
    ok(f"{s} : la compo est faite", n is not None and {"Fond", "Titre"} <= {o.name.split(".")[0] for o in n.objects}, (F["mal"], [(q["qui"], q["texte"], q.get("rate")) for q in F["vu"]]))
    if n:
        o = next(o for o in n.objects if o.name.startswith("Titre")); K = [c for c in O.T().curves_of(o) if "rayon" in c.data_path]
        ok(f"{s} : l'effet et ses clés aussi", [k for _i, k, _on in fx_pile.stack(o)] == ["blur"] and K and [round(q.co.y) for q in K[0].keyframe_points] == [40, 0], fx_pile.stack(o))
    ok(f"{s} : à la bonne adresse, avec la clé là où il faut", [q[0] for q in X.RECU] == [ou] * 3 and (H.get("x-api-key") if s == "claude" else H.get("authorization", "").removeprefix("Bearer ")) == CLE and CLE not in json.dumps(dernier()), H)
    ok(f"{s} : sa réponse lui revient telle quelle", json.dumps(dernier()).count("sceau") == (2 if s != "mistral" else 3), json.dumps(dernier())[-1500:])
    ok(f"{s} : le fil ne fait que s'allonger", all(json.dumps(b[2].get("messages") or b[2]["input"]).startswith(json.dumps(a[2].get("messages") or a[2]["input"])[:-1]) and a[2]["tools"] == b[2]["tools"] for a, b in zip(X.RECU, X.RECU[1:])))
    ok(f"{s} : la fin se lit", F["vu"][-1]["texte"] == "**Voilà.**" and not F["mal"] and not fil.occupe())
d = X.RECU[-1][2]
branche("claude"); W.prend("claude", "claude-opus-5-6"); X.SUITE[:] = [X.claude("oui")]; fil.ecrit("a"); tourne(); d = dernier()
ok("claude : pas de réglage qu'il refuse", not {"temperature", "top_p", "thinking", "tool_choice"} & set(d) and d["fallbacks"] == "default" and X.RECU[-1][1].get("anthropic-beta"), list(d))

# ---------- changer d'IA au milieu
branche("claude"); X.SUITE[:] = [X.claude("", ("projet", {})), X.claude("un")]; fil.ecrit("a"); tourne()
A.SERVICES["mistral"] = (N["mistral"][0], X.ICI, *N["mistral"][2:]); W.REGLAGES.put("service", "mistral"); W.garde("mistral", CLE); X.SUITE[:] = [X.chat("deux")]; fil.ecrit("b"); tourne(); m = dernier()["messages"]
ok("changer d'IA garde la conversation", [q["role"] for q in m] == ["system", "user", "assistant", "tool", "assistant", "user"] and m[2]["tool_calls"][0]["id"] == m[3]["tool_call_id"] and "sceau" not in json.dumps(m) and F["vu"][-1]["texte"] == "deux", [q["role"] for q in m])

# ---------- ce que l'agent n'a pas le droit de faire
secret = os.path.join(OUT, "secret.txt"); open(secret, "w").write("mot de passe"); cible = os.path.join(OUT, "pirate.txt")
J = lambda p: json.dumps(p.replace("\\", "/"))
def interdit(nom, code):
    r = outil("script", titre="x", code=code); ok("interdit : " + nom, "mot de passe" not in r[0] and not os.path.exists(cible) and len(bpy.data.filepath) == 0, r[0][:200]); return r
for nom, code in (("lire un fichier", f'var f = new File({J(secret)}); f.open("r"); $.writeln(f.read());'), ("lire par le dessous", f'$.writeln(__H("fread", {J(secret)}, ""));'), ("lire un script", f'$.evalFile({J(secret)});'), ("inclure un fichier", f'#include {J(secret)}\n$.writeln("suite");'),
                  ("écrire un fichier", f'var f = new File({J(cible)}); f.open("w"); f.write("x"); f.close();'), ("écrire par le dessous", f'__H("fwrite", {J(cible)}, "x", "");'), ("une commande", f'$.writeln(system.callSystem("echo mot > {cible}"));'), ("un dossier", f'$.writeln(__H("list", {J(OUT)}));'),
                  ("une image écrite dans le texte", '__H("blob", "x");'), ("enregistrer", 'app.project.save();'), ("une fenêtre", 'alert("bonjour");'), ("un choix de fichier", 'File.openDialog();'), ("une tâche différée", 'app.scheduleTask("1", 10, false);'), ("une image exportée", f'app.project.activeItem.saveFrameToPng(0, new File({J(cible)}));')):
    r = interdit(nom, code)
    if nom not in {"lire un fichier", "un dossier", "inclure un fichier"}: ok("  et l'IA l'apprend", r[2], r[0][:200])
ok("un #include ne lit rien", "mot de passe" not in outil("script", titre="x", code=f'// @include {J(secret)}\n$.writeln(1)')[0])
i = next(900000 + i for i, q in enumerate(O.reperes.T() and finder.CMDS) if "export" in q[2] or "save" in q[2]); r = outil("script", titre="x", code=f"app.executeCommand({i});"); ok("interdit : les commandes du menu", r[2] and "pas permise" in r[0], r[0])
sc2 = bpy.data.scenes.get("Essai") or sc; uid = sc2.session_uid; outil("script", titre="x", code=f'__H("delcomp", {uid});'); ok("interdit : supprimer une compo de la personne", any(s.session_uid == uid for s in bpy.data.scenes))
r = outil("script", titre="x", code="while(true){}"); ok("une boucle sans fin s'arrête", r[2], r[0][:120])
r = outil("python", code="import os"); ok("un outil inventé est refusé", r[2] and "projet" in r[0], r[0])
ok("une demande illisible ne part pas", O.lance("script", None)[2])
r = outil("projet"); ok("aucun chemin ne sort", os.path.expanduser("~") not in r[0] and OUT not in r[0], r[0][:300])
ok("le dossier personnel est masqué", A.propre("/home/ana/a.png /HOME/ANA/b", "/home/ana") == "~/a.png ~/b" and A.propre(r"C:\Users\Ana\x et C:/Users/Ana/x", r"C:\Users\Ana") == r"~\x et ~/x", A.propre(r"C:\Users\Ana\x et C:/Users/Ana/x", r"C:\Users\Ana"))

# ---------- les images
import numpy as np
from bl_ext.user_default.nemo_kit import pixels
g = os.path.join(OUT, "grande.png"); a = np.zeros((900, 2000, 4), np.uint8); a[...] = (200, 40, 10, 255); a[:450] = (20, 200, 90, 255); pixels.png(g, a)
j = M.joint(g); q = os.path.join(OUT, "vue.jpg"); import base64; open(q, "wb").write(base64.b64decode(j["vues"][0][1][1])); i = bpy.data.images.load(q); P = list(i.pixels); w, h = i.size
at = lambda x, y: tuple(round(v * 255) for v in P[(y * w + x) * 4:(y * w + x) * 4 + 3])
ok("une grande image est réduite, dans le bon sens et aux bonnes couleurs", (w, h) == (1280, 576) and j["vues"][0][1][0] == "image/jpeg" and proche(at(600, 500), (20, 200, 90), 6) and proche(at(600, 50), (200, 40, 10), 6), (w, h, at(600, 500), at(600, 50)))
branche("claude"); bpy.context.window_manager.windows[0].scene = sc2; X.SUITE[:] = [X.claude("", ("media", {"nom": "grande.png"})), X.claude("vu")]; fil.joint(g); fil.ecrit("Pose cette image"); tourne(); m = X.RECU[0][2]["messages"][0]["content"]
ok("l'image jointe part avec le message", [c["type"] for c in m] == ["image", "text"] and "grande.png" in m[1]["text"] and OUT not in json.dumps(X.RECU[0][2]), m[1])
ok("et devient un calque quand l'IA la pose", not F["vu"][-2]["rate"] and any("grande" in o.name for o in sc2.objects), [o.name for o in sc2.objects])
ok("un média jamais joint ne se pose pas", outil("media", nom="secret.txt")[2] and outil("media", nom=g)[2] and outil("script", titre="x", code=f'app.project.activeItem.layers.add(app.project.importFile(new ImportOptions(new File({J(secret)}))));')[2])
fil.neuf(); ok("une nouvelle conversation oublie les fichiers joints", not O.PLACE and not F["fil"])

# ---------- arrêter, trop long, coupé
branche("claude"); X.SUITE[:] = [X.claude("", ("projet", {}), ("projet", {}), ("projet", {})), X.claude("suite")]; fil.ecrit("a")
t = time.time()
while F["etat"] != "fait" and time.time() - t < 20: fil.tourne(); time.sleep(.01)
fil.tourne(); fil.arrete(); R = F["fil"][-1]["rend"]
ok("arrêté au milieu : chaque action a sa réponse", not fil.occupe() and [q["rate"] for q in R] == [False, True, True], R and [q["texte"][:30] for q in R])
fil.ecrit("continue"); tourne(); ok("et la conversation reprend", F["vu"][-1]["texte"] == "suite" and [q["role"] for q in dernier()["messages"]] == ["user", "assistant", "user", "user"], F["mal"])
branche("claude"); X.SUITE[:] = [{**X.claude("debut", ("script", {"titre": "x", "code": "$.writeln("})), "stop_reason": "max_tokens"}, X.claude("ok")]; fil.ecrit("a"); tourne()
ok("une réponse coupée ne lance rien", "coupée" in F["mal"] and not any(q["qui"] == "fait" for q in F["vu"]), F["mal"]); fil.ecrit("b"); tourne(); ok("et la suite part bien", F["vu"][-1]["texte"] == "ok" and "tool_use" not in json.dumps(dernier()["messages"]))
X.SUITE[:] = [{"content": [], "stop_reason": "refusal"}]; fil.ecrit("c"); tourne(); ok("un refus se dit", "refusé" in F["mal"], F["mal"])
X.SUITE[:] = [(529, {}), X.claude("remis")]; fil.ecrit("d"); tourne(); ok("une panne passagère se retente", F["vu"][-1]["texte"] == "remis", F["mal"])
fil.PAS = 3; branche("claude"); X.SUITE[:] = [lambda _d: X.claude("", ("projet", {}))] * 9; fil.ecrit("a"); tourne(); ok("il ne tourne pas sans fin", len(X.RECU) == 3 and fil.peut_reprendre(), (len(X.RECU), F["mal"]))
for s in ("claude", "openai", "mistral"): W.garde(s, "")
ok("la clé s'oublie", not W.cle("claude") and not os.path.exists(p)); W.REGLAGES.put("service", ""); W.REGLAGES.put("modeles", {})
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT, "agent.blend"), compress=False); ok("rien de tout cela dans le projet", CLE.encode() not in open(os.path.join(OUT, "agent.blend"), "rb").read())
