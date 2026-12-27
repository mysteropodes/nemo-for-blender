"""Travailler à plusieurs : l'option éteinte ne charge rien et n'ouvre rien ; l'invitation ne suffit pas pour entrer ; qui n'est pas accepté ne reçoit rien, ne garde rien chez l'hôte ; revenir sans cesse ne remplit pas la mémoire"""
import os, sys, threading, time; sys.path.insert(0, os.path.dirname(__file__))
from commun import *
NK = "bl_ext.user_default.nemo_kit."
charges = lambda: sorted(k[len(NK):] for k in sys.modules if k.startswith(NK + "partage_") and k != NK + "partage_option")
from bl_ext.user_default.nemo_kit import docking, partage_option as PO, remarques_ui
p = remarques_ui.prefs(); fils = lambda: [t.name for t in threading.enumerate() if "partage" in t.name]
ok("à l'installation, l'option est éteinte", p.partage is False and not PO._charges); ok("éteinte, aucun fichier du réseau n'est chargé", charges() == [], charges())
ok("ni commande, ni horloge, ni fil", not hasattr(bpy.types, "NEMO_KIT_OT_partage") and not hasattr(bpy.types, "NEMO_KIT_OT_partage_rejoint") and not fils(), fils())
ok("le volet est là, pour la proposer", "AK_PT_partage" in docking._class)
class Faux:
    """Une mise en page qui retient ce qu'on y écrit"""
    def __init__(self, T=None): self.T = [] if T is None else T
    def __getattr__(self, k):
        def f(*a, **q): self.T.append(q.get("text", "")); return Faux(self.T)
        return f
    def __setattr__(self, k, v): object.__setattr__(self, k, v)
f = Faux(); PO.AK_OT_partage_option.draw(type("O", (), {"layout": f})(), bpy.context); dit = " ".join(f.T); tr = bpy.app.translations.pgettext_iface
ok("les risques sont écrits avant d'accepter", all(tr(r) in dit for r in PO.RISQUES), dit)
import ast, json
SOURCE = next(ast.literal_eval(n.value) for n in ast.parse(open(PO.__file__, encoding="utf-8").read()).body if isinstance(n, ast.Assign) and n.targets[0].id == "RISQUES")         # en français, quelle que soit la langue de l'essai
for l in ("en", "zh"):
    d = json.load(open(os.path.join(os.path.dirname(PO.__file__), l + ".json"), encoding="utf-8"))["py"]; ok("les risques se lisent en " + l, len(SOURCE) == 5 and all(d.get(r, r) != r for r in SOURCE))
bpy.ops.nemo_kit.partage_option(allume=True); ok("allumée, le partage se propose", hasattr(bpy.types, "NEMO_KIT_OT_partage") and not fils() and len(PO._charges) == 2, fils())
from bl_ext.user_default.nemo_kit import partage_code as K, partage_empreinte as E, partage_entree as D, partage_fil as F, partage_messages as P, partage_session as PS
compo(320, 180); bpy.ops.nemo_kit.add_layer(kind="RECT"); ses = PS.partage("Ana", box=False); bpy.app.timers.unregister(PS._horloge); port = ses.fil.port; c = bpy.context.scene[E.PART]
def attend(f, t=6):
    t += time.time()
    while time.time() < t:
        PS._horloge()
        if f(): return True
        time.sleep(.01)
    return bool(f())
secret = lambda r="commenter": K.lit(ses.codes[r])[1]
def invite(nom="Zoé", role="commenter", moi=None, salue=True):
    s = secret(role); x = F.Fil(); x.rejoint(role, K.cle(s, role), [("127.0.0.1", port)]); q = []; attend(lambda: q.extend(x.ramasse()) or q); x.admet(1, F.FICHIER); x.moi = moi or os.urandom(16); x.jeton = K.jeton(x.moi, s); x.vus = q
    if salue: x.envoie(1, {"t": "salut", "nom": nom, "blender": list(bpy.app.version[:2]), "protocole": P.PROTOCOLE, "jeton": x.jeton})
    return x
def recus(x): x.vus.extend(x.ramasse()); return [e[2].get("t") for e in x.vus if e[0] == "message"]
sorti = lambda x: recus(x) is not None and any(e[0] == "sort" for e in x.vus)
def finis(*L): [x.arrete() for x in L]; attend(lambda: not ses.fil.tous() and not ses.attendent and len(ses.gens) == 1)
print("Frapper")
z = invite(); ok("il attend à la porte", attend(lambda: len(ses.attendent) == 1) and len(ses.gens) == 1); n, q = next(iter(ses.attendent.items())); ok("avec son nom et le même numéro que chez lui", (q["nom"], q["numero"], q["role"]) == ("Zoé", K.numero(z.jeton), "commenter") and len(q["numero"]) == 4, q)
attend(lambda: False, 1.5); ses.bilan = 0; ses.envoie({"t": "lot", "c": c}, b"secret"); ses.vite({"t": "ici"}, "x"); attend(lambda: False, .5); ok("tant qu'il attend, il ne reçoit rien", recus(z) == [], recus(z))
D.accepte(ses, n); ok("accepté, il reçoit le projet", attend(lambda: "bienvenue" in recus(z), 15) and len(ses.gens) == 2, recus(z)); z.arrete(); attend(lambda: len(ses.gens) == 1)
y = invite(moi=z.moi); ok("après une coupure, il revient sans redemander", attend(lambda: "bienvenue" in recus(y), 15) and not ses.attendent); y.arrete(); attend(lambda: len(ses.gens) == 1)
y = invite("Zoé"); ok("un autre qui prend son nom attend, avec un autre numéro", attend(lambda: len(ses.attendent) == 1) and len(ses.gens) == 1 and y.jeton != z.jeton); finis(y)
y = invite(role="modifier", moi=z.moi); ok("accepté pour commenter, il redemande pour modifier", attend(lambda: len(ses.attendent) == 1) and len(ses.gens) == 1); finis(y)
ok("ce qui me fait reconnaître ne sert qu'à ce partage", K.jeton(b"moi", b"a" * 20) != K.jeton(b"moi", b"b" * 20))
print("Parler sans être entré")
for nom, m, b in (("un commentaire", {"t": "rem", "c": c, "L": []}, None), ("sa souris", {"t": "ici", "c": c, "f": 1, "s": []}, None), ("une redite", {"t": "redis", "c": c}, None), ("un média", {"t": "media", "id": "a" * 16, "nom": "x"}, None), ("des calques", {"t": "lot", "c": c}, b"x"), ("un long nom", {"t": "salut", "nom": "x" * 5000}, None)):
    y = invite(role="modifier"); attend(lambda: ses.attendent); y.envoie(1, m, b); ok("dehors : " + nom, attend(lambda: sorti(y)) and not ses.attendent and len(ses.gens) == 1 and not ses.attente and not ses.avis, (y.vus, ses.gens)); finis(y)
y = invite(salue=False); y.envoie(1, {"t": "salut", "nom": "Eve", "blender": list(bpy.app.version[:2]), "protocole": P.PROTOCOLE}); ok("sans numéro, on n'attend même pas", attend(lambda: sorti(y)) and not ses.attendent); finis(y)
print("Refuser")
avant = dict(ses.codes); y = invite("Eve"); attend(lambda: ses.attendent); D.refuse(ses, next(iter(ses.attendent))); ok("refusé, il est dehors", attend(lambda: sorti(y)) and len(ses.gens) == 1); ok("et son invitation ne marche plus, l'autre oui", ses.codes["commenter"] != avant["commenter"] and ses.codes["modifier"] == avant["modifier"])
x = F.Fil(); x.rejoint("commenter", K.cle(K.lit(avant["commenter"])[1], "commenter"), [("127.0.0.1", port)]); q = []; attend(lambda: q.extend(x.ramasse()) or q, 12); ok("il ne peut plus frapper", q and q[0][0] == "rate", q); finis(x, y)
z = invite(); attend(lambda: ses.attendent); D.accepte(ses, next(iter(ses.attendent))); attend(lambda: len(ses.gens) == 2); ses.renvoie(max(ses.gens)); attend(lambda: len(ses.gens) == 1); y = invite(moi=z.moi); ok("sorti par l'hôte, il redemande, même avec la nouvelle invitation", attend(lambda: len(ses.attendent) == 1) and len(ses.gens) == 1); finis(y, z)
vrai, D.PATIENTE = D.PATIENTE, .3; y = invite(); ok("sans réponse, il finit par repartir", attend(lambda: ses.attendent) and attend(lambda: sorti(y)) and not ses.attendent); D.PATIENTE = vrai; finis(y)
L = [invite(str(i)) for i in range(D.FRAPPENT + 2)]; attend(lambda: False, .5); ok("ils ne sont pas plus de huit à la porte", len(ses.attendent) <= D.FRAPPENT, len(ses.attendent)); finis(*L)
print("Revenir sans cesse, pendant que Blender est occupé")
z = invite(); attend(lambda: ses.attendent); D.accepte(ses, next(iter(ses.attendent))); attend(lambda: len(ses.gens) == 2); vrai = F.Fil._entre
def entre(self, *a):
    r = vrai(self, *a)
    for q in self.liens.values(): q.laisse = True
    return r
F.Fil._entre = entre; haut = 0; gros = {"t": "rem", "c": c, "L": [[]] * 100000}                    # le pire : l'hôte l'aurait déjà accepté
for i in range(30):
    x = F.Fil(); x.rejoint("commenter", K.cle(secret(), "commenter"), [("127.0.0.1", port)]); t = time.time()
    while not x.liens and time.time() - t < 5: time.sleep(.005)
    x.envoie(1, gros); time.sleep(.15); haut = max(haut, ses.fil.poids); x.arrete()
F.Fil._entre = vrai; time.sleep(.3); part = F.PLEIN // 16 + 2 * len(json.dumps(gros)) * F.OBJETS
ok("trente retours ne gardent pas plus qu'une part", 0 < haut <= 2 * part and ses.fil.poids <= part, (haut // 2 ** 20, ses.fil.poids // 2 ** 20)); ok("le compte reste juste", ses.fil.poids == sum(r[5] for r in ses.fil.recus if r[0] == "message"), ses.fil.poids); attend(lambda: not ses.fil.recus, 10); ok("et tombe à zéro", ses.fil.poids == 0 and len(ses.gens) == 2, (ses.fil.poids, ses.gens)); finis(z)
print("Ne plus rien lire")
vrai, F.BLOQUE = F.BLOQUE, 1.0; z = invite(); attend(lambda: ses.attendent); D.accepte(ses, next(iter(ses.attendent))); attend(lambda: "bienvenue" in recus(z), 15); z._plein = lambda _q: True; n = max(ses.gens); [ses.fil.envoie(n, {"t": "lot", "c": c}, b"0" * 2 ** 20) for _ in range(40)]
ok("qui ne lit plus rien est coupé, même s'il parle encore", attend(lambda: n not in ses.gens, 8), ses.gens); F.BLOQUE = vrai; finis(z)
print("Éteindre")
bpy.ops.nemo_kit.partage_option(allume=False); import socket
ok("éteindre ferme le partage et la porte", PS.ouverte() is None and socket.socket().connect_ex(("127.0.0.1", port)) != 0 and not hasattr(bpy.types, "NEMO_KIT_OT_partage") and not fils(), fils()); ok("le volet reste", "AK_PT_partage" in docking._class and p.partage is False)
