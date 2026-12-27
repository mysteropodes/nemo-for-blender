"""Relier l'agent, sans fenêtre : ChatGPT et OpenRouter par le navigateur, la clé copiée qui trouve son service, une IA de cette machine, et ce qu'on refuse"""
import os, sys; sys.path.insert(0, os.environ["AK_TESTS"]); from commun import *
import json, stat, time, urllib.parse
import faux_ia as X
from bl_ext.user_default.nemo_kit import agent_choix as H, agent_connexion as C, agent_fil as fil, agent_services as A, agent_web as W, rangement
DIT = {"accepté dans": ("accepted in", "同意"), "refusée dans": ("refused in", "拒绝"), "n'a pas abouti": ("did not go through", "未完成"), "sans le droit": ("without the right", "没有获得"), "épuisé": ("used up", "用完"), "Plus ou Pro": ("Plus or Pro", "Plus 或 Pro"), "Aucune IA ouverte": ("No AI is running", "没有正在运行")}
A_PART = os.path.join(OUT, "relie_reglages"); os.makedirs(A_PART, exist_ok=True)      # deux essais lancés ensemble ne partagent ni clé ni choix
rangement.dossier = lambda path="": os.makedirs(os.path.join(A_PART, path), exist_ok=True) or os.path.join(A_PART, path); W.REGLAGES.forget()
F, LA, WM = fil.F, X.ICI.replace("/v1", ""), bpy.context.window_manager
for s in A.SERVICES: W.garde(s, "")
for k in ("service", "client", "hote"): W.REGLAGES.put(k, "")
W.REGLAGES.put("modeles", {}); H.arrete()
for s, u in (("chatgpt", "/abo"), ("openrouter", "/v1"), ("claude", "/v1"), ("lmstudio", "/v1")): A.SERVICES[s] = (A.SERVICES[s][0], LA + u, *A.SERVICES[s][2:])
A.SERVICES["ollama"] = (A.SERVICES["ollama"][0], "http://127.0.0.1:9/v1", *A.SERVICES["ollama"][2:])      # rien n'y écoute
C.ADRESSES.update(jeton=LA + "/jeton")
def finit(t=20):
    d = time.time()
    while H.E["travail"] and time.time() - d < t: H._attend(); time.sleep(.02)
def ouvre(s):
    """Le bouton, sans ouvrir de navigateur"""
    p = C.Porte(s)
    def range_(t): C.range_(s, t.out[0]); H.relie_a(s, t.out[1])
    H.lance(s, C.relie(p), range_); H.E.update(etape="page", qui=s, url=p.url)
    return p, {k: v[0] for k, v in urllib.parse.parse_qs(urllib.parse.urlsplit(p.url).query).items()}
def rend(p, **k):
    d = {"access_token": "entre-1", "refresh_token": "renouvelle-1", "expires_in": 3600, "scope": "openid " + C.DROIT, "id_token": X.carte(iss=C.CHEZ, aud="oaiapp_1", nonce=p.nonce, exp=time.time() + 600)}
    return {**d, **k}

# ---------- ChatGPT
p, q = ouvre("chatgpt")
ok("la page demande ce qu'il faut", q["client_id"] == "dynamic_agent_client" and q["agent_name_hint"] == "Nemo Kit" and q["redirect_uri"].startswith("http://127.0.0.1:") and C.DROIT in q["scope"].split() and q["code_challenge_method"] == "S256" and q["ext_agent_host_id"].startswith("urn:uuid:") and p.preuve not in p.url, q)
ok("écoute sur cette machine seulement", p.serveur.server_address[0] == "127.0.0.1")
ok("un inconnu ne passe pas", [X.va(p.retour + "?" + x) for x in ("code=vole", "code=vole&state=faux", "state=" + p.etat)] == [404] * 3 and X.va(p.retour.replace("callback", "autre") + f"?code=x&state={p.etat}") == 404 and not p.recu, p.recu)
X.SUITE[:] = [rend(p)]; X.RECU.clear(); ok("le navigateur revient", X.va(p.retour + f"?code=le-code&client_id=oaiapp_1&state={p.etat}") == 200); finit()
d = X.RECU[0][2]
ok("le code s'échange avec sa preuve", d["code"] == "le-code" and d["code_verifier"] == p.preuve and d["client_id"] == "oaiapp_1" and d["redirect_uri"] == p.retour, d)
ok("relié : le modèle est pris, tout est prêt", W.service() == "chatgpt" and W.pret() and W.modele("chatgpt") == "gpt-6.2-sol" and W.connus("chatgpt") == ["gpt-6.3-astra", "gpt-6.2-sol"] and not H.E["etape"], (W.service(), W.connus("chatgpt"), H.E))
f = W.fichier("chatgpt"); ok("rangé pour soi seul, hors des réglages", (sys.platform == "win32" or stat.S_IMODE(os.stat(f).st_mode) == 0o600) and "entre-1" not in json.dumps(W.REGLAGES.all()) and "renouvelle-1" not in json.dumps(W.REGLAGES.all()))
ok("la porte est refermée", X.va.__class__ and not H.E["travail"] and p.serveur.socket.fileno() == -1)
def parle(t="bonjour"):
    fil.ecrit(t) if t else fil.reprend(); d = time.time()
    while fil.occupe() and time.time() - d < 40: fil.tourne(); time.sleep(.01)
X.RECU.clear(); X.SUITE[:] = [X.flux(X.reponses("", ("projet", {}))), X.flux(X.reponses("Voilà."), vide=True)]; parle()
b = X.RECU[-1][2]
ok("une conversation par morceaux, avec un outil", F["vu"][-1]["texte"] == "Voilà." and not F["mal"], (F["mal"], F["vu"]))
ok("ce que l'abonnement exige", b["stream"] is True and b["store"] is False and not {"max_output_tokens", "temperature", "previous_response_id", "metadata"} & set(b) and X.RECU[-1][1]["authorization"] == "Bearer entre-1", sorted(b))
def vieillit(): d = json.load(open(f)); d["fin"] = time.time() - 5; open(f, "w").write(json.dumps(d))
vieillit(); X.RECU.clear(); X.SUITE[:] = [{"access_token": "entre-2", "refresh_token": "renouvelle-2", "expires_in": 3600}, X.flux(X.reponses("Encore."))]; parle()
ok("une heure plus tard, il se renouvelle seul", X.RECU[0][2] == {"grant_type": "refresh_token", "client_id": "oaiapp_1", "refresh_token": "renouvelle-1", "resource": C.POUR} and X.RECU[1][1]["authorization"] == "Bearer entre-2" and json.load(open(f))["renouvelle"] == "renouvelle-2" and F["vu"][-1]["texte"] == "Encore.", (F["mal"], X.RECU[0][2]))
X.SUITE[:] = [(429, {"error": {"code": "subscription_sharing_usage_limit_exceeded", "message": "x"}})]; X.RECU.clear(); parle(); ok("abonnement épuisé : dit, sans insister", "épuisé" in F["mal"] and len(X.RECU) == 1, F["mal"])
X.SUITE[:] = [b'data: {"type": "response.failed", "response": {"error": {"code": "subscription_sharing_usage_limit_exceeded"}}}\n\n']; X.RECU.clear(); parle(None); ok("même au milieu d'une réponse", "épuisé" in F["mal"] and len(X.RECU) == 1, F["mal"])
X.SUITE[:] = [(403, {"error": {"code": "subscription_sharing_user_not_eligible"}})]; parle(None); ok("abonnement qui ne va pas", "Plus ou Pro" in F["mal"], F["mal"])
X.SUITE[:] = [X.flux(X.reponses("Je co"))[:-60]]; n = len(F["fil"]); parle(None); ok("une réponse interrompue ne compte pas", F["mal"] and len(F["fil"]) == n, F["mal"])
vieillit(); X.SUITE[:] = [(400, {"error": "invalid_grant"})]; parle(None); ok("connexion retirée : dit de se reconnecter", F["mal"] == W.PERDU, F["mal"])
ok("aucun secret dans ce qui se montre", not any(m in json.dumps([F["vu"], F["mal"], H.E["mal"]]) for m in ("entre-", "renouvelle-")))
for nom, k, dit in (("jeton d'une autre connexion", {"id_token": X.carte(iss=C.CHEZ, aud="oaiapp_1", nonce="autre", exp=time.time() + 600)}, "n'a pas abouti"), ("jeton d'un autre logiciel", {"id_token": X.carte(iss=C.CHEZ, aud="x", nonce="", exp=time.time() + 600)}, "n'a pas abouti"), ("abonnement non prêté", {"scope": "openid"}, "sans le droit")):
    W.REGLAGES.put("client", ""); a = open(f).read(); p, q = ouvre("chatgpt"); X.SUITE[:] = [rend(p, **k)]; X.va(p.retour + f"?code=c&client_id=oaiapp_1&state={p.etat}"); finit(); ok("refusé : " + nom, dit in H.E["mal"] and H.E["etape"] == "accueil" and open(f).read() == a, H.E["mal"])
W.REGLAGES.put("client", "oaiapp_1"); p, q = ouvre("chatgpt"); ok("la deuxième fois, le même client", q["client_id"] == "oaiapp_1" and "agent_name_hint" not in q); X.va(p.retour + f"?error=access_denied&state={p.etat}"); finit(); ok("refusé dans le navigateur", "refusée dans" in H.E["mal"], H.E["mal"])
p, q = ouvre("chatgpt"); t = H.E["travail"]; bpy.ops.nemo_kit.agent_relie(do="STOP"); t.fil.join(5); ok("annuler referme la porte", not t.occupe and p.serveur.socket.fileno() == -1 and not H.E["travail"])

# ---------- OpenRouter
p, q = ouvre("openrouter"); ok("OpenRouter : la page", q["callback_url"] == p.retour and p.retour.startswith("http://localhost:") and p.etat in p.retour and q["code_challenge_method"] == "S256", q)
ok("sans le mot de passe de l'adresse, rien", X.va(p.retour.replace(p.etat, "x") + "?code=vole") == 404)
CLE = "sk-or-v1-" + "a1" * 20; X.SUITE[:] = [{"key": CLE}]; X.RECU.clear(); X.va(p.retour.replace("localhost", "127.0.0.1") + "?code=c2"); finit()
ok("OpenRouter : la clé arrive, sans rien copier", W.service() == "openrouter" and W.cle("openrouter") == CLE and X.RECU[0][0] == "/v1/auth/keys" and X.RECU[0][2]["code_verifier"] == p.preuve, (H.E, X.RECU[:1]))
ok("changer d'IA garde l'autre reliée", bool(W.cle("chatgpt")))

# ---------- une clé copiée
ok("une clé trouve son service", [A.reconnait(k, c) for k, c in (("sk-ant-api03-" + "x" * 30, "gemini"), ("sk-or-v1-" + "x" * 30, ""), ("AIza" + "x" * 35, "claude"), ("sk-proj-" + "x" * 30, ""), ("Bonjour, voici mon mot de passe", "claude"), ("motdepassetreslongdequelquun", "claude"), ("https://exemple.com/sk-ant-aaaaaaaaaaaa", "claude"), ("a" * 32, "mistral"), ("", "claude"))] == ["claude", "openrouter", "gemini", "openai", "", "", "", "mistral", ""])
H.E.update(etape="cle", qui="claude"); X.RECU.clear(); WM.clipboard = "un texte quelconque, copié par hasard"
if WM.clipboard:                                        # sans fenêtre, Blender n'a pas toujours de presse-papiers
    bpy.ops.nemo_kit.agent_relie(do="PRISE"); ok("un texte copié ne part nulle part", not X.RECU and H.E["mal"] and not H.E["travail"], H.E)
    WM.clipboard = "  sk-ant-" + "b2" * 20 + "\n"; bpy.ops.nemo_kit.agent_relie(do="PRISE"); finit(); ok("la clé copiée relie Claude", W.service() == "claude" and W.modele("claude") == "claude-opus-5-6" and W.pret(), H.E)

# ---------- sur cette machine
bpy.ops.nemo_kit.agent_relie(do="LOCAL"); finit(); ok("une IA de cette machine se trouve seule", W.service() == "lmstudio" and W.pret(), (W.service(), H.E))
for s in ("ollama", "lmstudio"): A.SERVICES[s] = (A.SERVICES[s][0], "http://127.0.0.1:9/v1", *A.SERVICES[s][2:])
bpy.ops.nemo_kit.agent_relie(do="LOCAL"); finit(); ok("aucune : dit quoi faire", "Aucune IA ouverte" in H.E["mal"] and H.E["etape"] == "accueil", H.E)

# ---------- se déconnecter
C.ADRESSES["decouvre"] = "http://127.0.0.1:9/"; W.REGLAGES.put("service", "chatgpt"); bpy.ops.nemo_kit.agent_relie(do="QUITTE"); ok("se déconnecter efface tout ici", not os.path.exists(f) and not W.service() and not W.pret())
for s in A.SERVICES: W.garde(s, "")
print("FIN")
