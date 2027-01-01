"""Un rendu à plusieurs machines, chez celui qui prête son ordinateur. Rien ne se calcule ici sans son accord, donné pour ce partage seulement et repris quand il veut.
Le projet reçu est celui que l'hôte a figé au lancement : il va dans un dossier de passage, s'ouvre dans un Blender à part qui le vérifie, et s'en va avec lui. Le projet ouvert ici n'est pas touché."""
import os
import re
import shutil
import time
import uuid
import bpy
from . import export_images, partage_messages as P, partage_session as PS, rangement, rendu_2d, updates
from .finesse import CHOIX as BORDS
from .partage_sur import Refuse
from .rendu_fond_fils import LISTE, note
from .rendu_partage_atelier import Atelier
from .rendu_partage_fils import COLIS

PRETE = [None]                                          # le partage pour lequel on prête cet ordinateur
ICI = []                                                # ce qu'on rend pour l'hôte : un travail au plus
SIGNE, SUITES, RANGS = 20.0, 20000, 500                 # secondes entre deux signes de vie ; images au plus dans une demande ; fichiers au plus dans un travail
ORDRES, RESTE = 20, 2 ** 30                             # demandes qui peuvent attendre ; octets à laisser libres sur le disque
VOULU = re.compile(r"[0-9a-f]{12}")


def peut(s):
    """Pourquoi prêter n'est pas possible dans ce partage, ou "" """
    if s.role != "modifier":
        return "Il faut l'invitation pour modifier"
    return "" if s.rendu == updates.mine() else "Celui qui partage n'a pas le même Nemo Kit"


def prete(s, oui):
    """Accepter de rendre des images pour l'hôte, ou arrêter"""
    if not oui:
        while ICI:
            ICI[0].ferme("rate", "ordinateur repris")
    PRETE[0] = s if oui else None
    s.vite({"t": "prete", "oui": oui, "kit": updates.mine()})
    PS.redessine()


def _tient(dossier, n):
    """Ces octets tiennent-ils sur le disque, en laissant de quoi vivre ?"""
    if shutil.disk_usage(dossier).free < n + RESTE:
        raise OSError("plus assez de place sur le disque")


def _dicible(e):
    """Ce qu'on peut dire à l'hôte d'une erreur : jamais un chemin d'ici"""
    return str(e)[:200] if isinstance(e, (Refuse, OSError)) and getattr(e, "errno", None) is None else "le projet n'a pas pu être préparé"


def _passage(q):
    """Les choix d'un fichier reçus de l'hôte : seulement ceux qu'on connaît"""
    if not q:
        return {}
    c = q["passage"]
    permis = {"image": {*export_images.SORTES, *export_images.PASSAGE}, "span": {"COMP", "WORK"}, "size": {"100", "75", "50", "25", "200", "CUSTOM"}, "finesse": {k[0] for k in BORDS}, "moteur": {k[0] for k in rendu_2d.CHOIX}}
    if any(c[k] not in v for k, v in permis.items()):
        raise ValueError("un choix de rendu inconnu")
    return {"scene": str(q["scene"])[:200], "passage": {"kind": "PNG", "width": max(16, min(16384, int(c["width"]))), **{k: c[k] for k in permis}}}


class Chantier:
    """Ce qu'on rend pour l'hôte"""

    def __init__(self, s, m, b):
        self.s, self.r, self.vu, self.a, self.dit, self.donnees = s, m["r"], 0.0, None, False, 0
        self.d = os.path.join(rangement.dossier("rendus"), uuid.uuid4().hex[:12])
        self.t = {"maitre": os.getpid(), "pid": 0, "racine": "", "pilotes": False, "partage": True, "recu": True, "base": s.dossier, "liste": [_passage(q) for q in m["liste"][:RANGS]]}
        self.peintes = [(str(nom), os.path.join(self.d, f"image_{k}" + (".exr" if fin == ".exr" else ".png"))) for k, (nom, fin) in enumerate(m["peintes"][:RANGS])]
        self.manque = set(range(len(self.peintes)))
        P.demande(s, m["medias"])
        self.medias = [(q["id"], [n for n in s.medias.fiches[q["id"]]["noms"] if n not in set(map(str, q.get("sans", ())))]) for q in m["medias"] if q["id"] in s.medias.fiches]
        _tient(s.dossier, len(b) + P.COMPO)             # serré, puis ouvert
        os.makedirs(self.d)
        note(os.path.join(self.d, "travail.json"), self.t)
        with open(os.path.join(self.d, COLIS), "wb") as f:
            f.write(b)

    def _dit(self, quoi, pourquoi=""):
        self.s.vite({"t": "rendu_etat", "r": self.r, "quoi": quoi, "pourquoi": pourquoi})
        self.vu = time.monotonic()

    def ferme(self, quoi="", pourquoi=""):
        if quoi and self.s is PS.ouverte():
            self._dit(quoi, pourquoi)
        if self in ICI:
            ICI.remove(self)
        if self.a:
            self.a.ferme()
        shutil.rmtree(self.d, ignore_errors=True)
        PS.redessine()

    def _fichiers(self):
        """Tout ce que cite le projet est-il arrivé ? Lève Refuse si quelque chose ne viendra pas"""
        s, attendus = self.s, False
        for i, noms in self.medias:
            for n in noms:
                if not os.path.isfile(s.medias.fichiers[i][n]):
                    if s.cours != (i, n) and (i, n) not in s.manque:
                        raise Refuse("il manque ici un fichier du projet")
                    attendus = True
        return not attendus and not self.manque

    def pas(self):
        if self.s is not PS.ouverte():                  # le partage est fini
            return self.ferme()
        if time.monotonic() - self.vu > SIGNE:
            self._dit("la")
        if self.a is None:
            if self._fichiers():
                note(os.path.join(self.d, LISTE), self.peintes)
                self.t["fichiers"] = self.s.medias.fichiers
                self.a = Atelier(self.d, self.t)
                self.a.lance()
            return None
        self.a.lit()
        if self.a.pret() and not self.dit:
            self.dit = True
            self._dit("pret")
        n = next(iter(self.s.fil.tous()), None)
        for i, f, p in self.a.images():
            if n is None or self.s.fil.retard(n) > 1:   # une ou deux à la fois : les changements du projet passent entre elles
                break
            with open(p, "rb") as x:
                self.s.envoie({"t": "image", "r": self.r, "i": i, "n": f}, x.read())
            self.a.prise(p)
            self.donnees += 1
        if not self.a.tourne():
            self.a.lit()
            return self.ferme("rate", self.a.e.get("rate") or "Blender s'est arrêté")
        return None


# ---------------------------------------------------------------- ce que demande l'hôte
def _rendu(s, _n, m, b):
    r = str(m["r"])
    if not VOULU.fullmatch(r):
        raise ValueError("numéro refusé")
    if PRETE[0] is not s or not b:
        return s.vite({"t": "rendu_etat", "r": r, "quoi": "rate", "pourquoi": "ordinateur repris"})
    while ICI:                                          # l'hôte n'en a qu'un à la fois : l'ancien ne sert plus
        ICI[0].ferme()
    try:
        ICI.append(Chantier(s, m, b))
    except (OSError, ValueError, KeyError, TypeError) as e:
        s.vite({"t": "rendu_etat", "r": r, "quoi": "rate", "pourquoi": _dicible(e)})
        raise
    veille()
    return PS.redessine()


def _peinte(_s, _n, m, b):
    c = next((c for c in ICI if c.r == m["r"]), None)
    if c is not None and m["k"] in c.manque and b:
        try:
            _tient(c.d, len(b))
            with open(c.peintes[m["k"]][1], "wb") as f:
                f.write(b)
        except OSError as e:
            return c.ferme("rate", _dicible(e))
        c.manque.discard(m["k"])
    return None


def _suite(_s, _n, m, _b):
    c = next((c for c in ICI if c.r == m["r"] and c.a), None)
    i, de, a = int(m["i"]), int(m["de"]), int(m["a"])
    if c is not None:
        if not (0 <= i < len(c.t["liste"]) and c.t["liste"][i] and 0 <= a - de < SUITES and abs(de) < 2 ** 20):
            raise ValueError("demande refusée")
        if c.a.k - c.a.e.get("fait", 0) >= ORDRES:
            return c.ferme("rate", "trop de demandes à la fois")
        c.a.demande(quoi="images", i=i, de=de, a=a)
    return None


def _fin(_s, _n, m, _b):
    for c in [c for c in ICI if c.r == m["r"]]:
        c.ferme()


def _tic():
    for c in list(ICI):
        try:
            c.pas()
        except (Refuse, OSError) as e:
            print("Nemo Kit, rendu pour un autre :", e)
            c.ferme("rate", _dicible(e))
    if PRETE[0] is not None and PRETE[0] is not PS.ouverte():       # l'accord ne valait que pour ce partage
        PRETE[0] = None
    PS.redessine()
    return .25 if ICI else None


def veille():
    if not bpy.app.timers.is_registered(_tic):
        bpy.app.timers.register(_tic, first_interval=.1, persistent=True)


def register():
    PS.VERSION[0] = updates.mine()
    P.RECUS[False, "modifier"].update({"rendu", "peinte", "suite", "rendu_fin"})
    P.SUITE.update(rendu=_rendu, peinte=_peinte, suite=_suite, rendu_fin=_fin)


def unregister():
    for c in list(ICI):
        c.ferme("rate", "ordinateur repris")
    if bpy.app.timers.is_registered(_tic):
        bpy.app.timers.unregister(_tic)
    PRETE[0] = None
