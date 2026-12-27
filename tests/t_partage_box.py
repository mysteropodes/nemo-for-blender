"""Travailler à plusieurs : la box. N'importe quel appareil du réseau peut se dire une box ; ce qu'il répond ne fige rien, n'envoie pas ailleurs, et un passage ouvert se referme toujours"""
import http.client, os, sys, time; sys.path.insert(0, os.path.dirname(__file__))
from commun import *
from bl_ext.user_default.nemo_kit import partage_box as B, partage_session as PS
URL = "http://192.168.1.1:5000/fiche.xml"
fiche = lambda t="urn:schemas-upnp-org:service:WANIPConnection:1", c="/ctl", base="": f"{base}<service>\n<serviceType>{t}</serviceType><controlURL> {c} </controlURL></service>"
ok("une vraie fiche se lit", B._services(URL, fiche()) == [("http://192.168.1.1:5000/ctl", "urn:schemas-upnp-org:service:WANIPConnection:1")], B._services(URL, fiche()))
ok("avec son adresse de base", B._services(URL, fiche(base="<URLBase>http://192.168.1.1:80/</URLBase>"))[0][0] == "http://192.168.1.1:80/ctl")
for c in ("http://8.8.8.8/x", "http://192.168.1.2/x", "file:///etc/passwd", "http://127.0.0.1/x", "//evil/x"): ok("une commande ailleurs est refusée : " + c, B._services(URL, fiche(c=c)) == [])
for nom, t in (("services ouverts", "<service>"), ("adresses de base", "<URLBase>"), ("services vides", "<service></service>"), ("espaces", "<service><serviceType>" + " " * 200)):
    d = time.time(); B._services(URL, (t * 300000)[:300000]); ok("une fiche sans fin ne fige rien : " + nom, time.time() - d < .5, time.time() - d)
class Goutte:
    def __init__(self, n): self.n = n
    def read1(self, _k): time.sleep(.05); self.n -= 1; return b"x" if self.n > 0 else b""
vrai, B.LONG = B.LONG, .5; d = time.time(); B._lit(Goutte(999)); ok("une réponse au compte-gouttes a une fin", time.time() - d < 1.5); B.LONG = vrai
class Gros:
    def read1(self, k): return b"x" * k
ok("une réponse énorme est coupée", len(B._lit(Gros())) == B.MAX)
def casse(*_a, **_k): raise http.client.BadStatusLine("n'importe quoi")
vrais = B._web, B._cherche, B._pmp, B._ma; B._web = type("W", (), {"open": staticmethod(casse)}); B._cherche = lambda _a: [URL]; B._pmp = lambda *_a: None
ok("une réponse qui n'en est pas une : pas de passage, pas d'erreur", B.ouvre(1234) is None); ok("ni en fermant", B.ferme({"genre": "upnp", "url": URL, "service": "x", "port": 1}) is False); B._web, B._cherche, B._pmp, B._ma = vrais
# le passage se referme même si le renouvellement casse
fermes = []; vo, vf, vn, vr = B.ouvre, B.ferme, B.note, B.reste; coups = []
def ouvre(p): coups.append(p); return {"genre": "upnp", "adresse": "9.9.9.9", "port": p} if len(coups) == 1 else casse()
B.ouvre, B.ferme, B.note, B.reste = ouvre, lambda q: fermes.append(q) or True, lambda *_a: None, lambda *_a: None
class S_:
    dossier = OUT; box = None
    class fil: fini = False
vs, PS.time.sleep = PS.time.sleep, lambda _t: None
try: PS.Session._box(S_, 1234)
except http.client.HTTPException: pass
PS.time.sleep = vs; B.ouvre, B.ferme, B.note, B.reste = vo, vf, vn, vr; ok("quoi qu'il arrive, le passage se referme", len(coups) == 2 and len(fermes) == 1, (coups, fermes))
