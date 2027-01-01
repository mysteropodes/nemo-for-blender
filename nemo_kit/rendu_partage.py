"""Un rendu à plusieurs machines, chez celui qui partage le projet : la copie du projet part chez ceux qui prêtent leur ordinateur, chacun reçoit des images qui se suivent, et le fichier se fait ici avec tout ce qui revient.
Jamais deux machines pour une même image (rendu_partage_plan.py). Quelqu'un s'en va : ce qu'il a rendu reste, ce qui manquait est confié à une autre. Tous partis, cette machine finit seule."""
import os
import shutil
import time
import zlib
from concurrent.futures import ThreadPoolExecutor
import bpy
from . import export, export_images, partage_adresses, partage_messages as P, partage_session as PS, renders, rendu_fond as fond, rendu_partage_images as I, rendu_partage_pret, updates
from .partage_medias import Lecture, tout_en_voyage
from .rendu_fond_fils import LISTE, lit
from .rendu_partage_atelier import Atelier
from .rendu_partage_fils import COLIS, IMAGES
from .rendu_partage_plan import Plan

MOI = 0                                                 # cette machine, parmi celles qui rendent : le numéro de l'hôte dans un partage
MUET = 180.0                                            # secondes sans nouvelles d'une machine avant de confier ses images à une autre ; elle en donne toutes les vingt secondes
LENT, FOIS = 600.0, 10                                  # elle est là mais ne rend rien : secondes au moins, et fois le temps d'une image chez la plus lente, avant d'en faire autant
POIDS = 2 ** 29                                         # octets au plus pour une image reçue
DIT = {"seul": "", "bilan": ""}                         # pourquoi le dernier rendu est resté ici ; qui a rendu combien d'images


def prets(s):
    """Ceux qui prêtent leur ordinateur → {numéro: nom}. Il faut le droit de modifier, et le même Nemo Kit"""
    if s is None or not s.hote:
        return {}
    return {n: s.gens[n]["nom"] for n, kit in s.prets.items() if n in s.gens and s.gens[n]["role"] == "modifier" and kit == updates.mine()}


def voulu():
    return getattr(bpy.context.window_manager, "ak_rendu_partage", False)


def passage(c):
    """Les choix d'un fichier, tels que les images voyagent : une suite d'images dans son format, un film en PNG, avec ou sans le fond de la compo"""
    q = {k: c[k] for k in ("span", "size", "width", "finesse", "moteur")}
    return {**q, "kind": "PNG", "image": c["image"] if c["kind"] == "PNG" else "PNG8" if export.clear(c["kind"], _Choix(c)) else "FOND8"}


class _Choix:
    def __init__(self, c):
        self.__dict__.update(c)


def _taille(s, c):
    w, h = export.target(s, c)
    k = s.render.resolution_percentage if c.size == "100" else 100
    return w * k // 100, h * k // 100


def commence(d, t):
    """Un rendu vient d'être confié à ce dossier. Le partage-t-on ? → le travail, ou None s'il se fait ici, seul"""
    s = PS.ouverte()
    DIT.update(seul="", bilan="")
    if not voulu() or not prets(s) or all(q["choix"]["kind"] == "SOUND" for q in t["liste"]):
        return None
    scenes = [bpy.data.scenes[q["scene"]] for q in t["liste"] if q["choix"]["kind"] != "SOUND"]
    L, chemins = s.medias.liste()
    DIT["seul"] = "des fichiers du partage arrivent encore" if s.manque or s.cours else rendu_partage_pret.raison(scenes, s.medias, chemins)
    if DIT["seul"]:
        return None
    p = os.path.join(d, "voyage.blend")
    with tout_en_voyage(chemins):
        fond.copie(p, compress=False, relative_remap=False)
    partage_adresses.efface(p, s.dossier)
    for q in t["liste"]:
        c = _Choix(q["choix"])
        k = bpy.data.scenes[q["scene"]]
        q.update(plage=list(renders.span(k, c)), taille=list(_taille(k, c)), passage=passage(q["choix"]))
    t["partage"] = True
    return Commun(d, t, L, p)


class Commun(fond.Lot):
    """Un travail de rendu dont les images se font sur plusieurs machines. Pour la file et l'écran, c'est un travail comme un autre"""

    def __init__(self, d, t, medias, voyage):
        super().__init__(d, t)
        self.r, self.medias, self.voyage = os.path.basename(d), medias, voyage
        self.a, self.plan, self.gens, self.noms = None, None, {}, {}       # gens : {numéro: {"etat", "vu"}}, les autres machines
        self.cote, self.examen, self.fin, self.mort = ThreadPoolExecutor(1), {}, 0, False       # examen : {image reçue: (de qui, quand, sa vérification)}
        self.s = PS.ouverte()
        self.serre = self.cote.submit(self._serre)

    def _serre(self):
        """À côté : Blender garde la main"""
        z = zlib.compressobj(1)
        with open(self.voyage, "rb") as a, open(os.path.join(self.d, COLIS), "wb") as b:
            while q := a.read(2 ** 22):
                b.write(z.compress(q))
            b.write(z.flush())
        os.remove(self.voyage)

    # ------------------------------------------------------------ ce que la file attend d'un travail
    def part(self):
        os.makedirs(os.path.join(self.d, IMAGES), exist_ok=True)
        self.a = Atelier(self.d, self.t)
        self.a.lance()
        self.p = self.a.p
        self.t["pid"] = self.p.pid
        self._rang(0)

    def tourne(self):
        return not self.e["fini"] and not self.mort

    def repart(self):
        return False

    def lit(self):
        if self.tourne():
            self._pas()

    def ferme(self):
        self.mort = True
        for n in list(self.gens):
            self._renvoie(n, "fini")
        self.cote.shutdown(wait=True, cancel_futures=True)
        if self.a:
            self.a.ferme()
        super().ferme()

    def lignes(self):
        """Pour l'écran : qui rend, et combien d'images chacun a déjà données"""
        if self.plan is None:
            return []
        F = self.plan.compte()
        return [(self.noms.get(n, "?"), F.get(n, 0)) for n in sorted({MOI, *F, *(n for n, g in self.gens.items() if g["etat"] == "pret")})]

    # ------------------------------------------------------------ un fichier après l'autre
    def _rang(self, i):
        q, e = self.t["liste"][i], self.e
        c, f = _Choix(q["choix"]), q["fichier"]
        if not (c.kind == "PNG" and os.path.isdir(f)):
            f = e["fichiers"][i] = renders.free(f, c.kind, (), c)
            os.makedirs(os.path.dirname(f), exist_ok=True)
        a, b = q["plage"] if c.kind != "SOUND" else (0, -1)
        self.plan, self.fin, self.examen = Plan(a, b), 0, {}
        e["etats"][i] = "RUN"
        e.update(rang=i, faites=0, images=self.plan.total, debut=time.time())

    def ou(self, f):
        """Où va l'image f du fichier en cours"""
        q = self.ici()[1]
        if q["choix"]["kind"] != "PNG":
            return os.path.join(self.d, IMAGES, I.numero(f) + ".png")
        p = self.e["fichiers"][self.e["rang"]]
        return (os.path.join(p, "") if os.path.isdir(p) else p + "_") + I.numero(f) + export_images.SORTES[q["choix"]["image"]][5]

    def _pas(self):
        """Toutes les demi-secondes : qui est là, ce qui est arrivé, ce qu'il reste à confier"""
        s = PS.ouverte()
        self.noms[MOI] = s.nom if s else self.noms.get(MOI, "")
        self.a.lit()
        self._presents(s)
        self._d_ici()
        self._examinees()
        if not self.a.tourne():
            self.a.lit()
            return self._rate(self.a.e.get("rate") or "Blender s'est arrêté")
        self.p = self.a.p
        if not self.plan.fini():
            self._distribue()
        elif not self.examen:
            self._finit()
        self.e["faites"] = len(self.plan.par)
        return None

    def _rate(self, pourquoi):
        print("Nemo Kit, rendu à plusieurs :", pourquoi)
        self.mort = True

    def _finit(self):
        """Toutes les images sont là : le film, avec le son"""
        i, q = self.ici()
        if q["choix"]["kind"] != "PNG":
            if not self.fin:
                self.fin = self.a.demande(quoi="fin", i=i, fichier=self.e["fichiers"][i])
            if not self.a.fait(self.fin):
                return
        self.e["etats"][i], self.e["durees"][i] = "DONE", round(time.time() - self.e["debut"])
        if len(self.plan.compte()) > 1:
            DIT["bilan"] = ", ".join(f"{n} {k}" for n, k in self.lignes())
        for f in os.listdir(os.path.join(self.d, IMAGES)):
            os.remove(os.path.join(self.d, IMAGES, f))
        if i + 1 < len(self.t["liste"]):
            self._rang(i + 1)
        else:
            self.e["fini"] = True

    # ------------------------------------------------------------ cette machine
    def _d_ici(self):
        for i, f, p in self.a.images():
            if i == self.e["rang"] and self.plan.attendue(MOI, f):
                q = self.ou(f)
                try:
                    shutil.copyfile(p, q + ".part")
                    os.replace(q + ".part", q)
                except OSError as e:
                    return self._rate(e)
                self.plan.recue(MOI, f)
            self.a.prise(p)
        return None

    # ------------------------------------------------------------ les autres
    def _presents(self, s):
        if s is not self.s:                             # un autre partage : les numéros n'y désignent plus les mêmes personnes
            for n in list(self.gens):
                self._renvoie(n, "parti", tout=True)
            self.gens, self.s = {}, s
        P_ = prets(s)
        for n in [n for n, g in self.gens.items() if n not in P_ and g["etat"] in {"envoi", "pret"}]:
            self._renvoie(n, "parti")
        for n, g in self.gens.items():
            if g["etat"] == "pret" and (time.monotonic() - g["vu"] > MUET or self._cale(n, g)):
                self._renvoie(n, "muet")
        if self.serre.done() and not self.serre.exception():
            for n in P_:
                if n not in self.gens and self.plan.reste():
                    self._envoie(s, n, P_[n])

    def _cale(self, n, g):
        """Elle donne des nouvelles, mais plus d'images. On ne le dit qu'en sachant combien de temps une image demande"""
        T = self.plan.temps.values()
        if not T or not self.plan.attend(n) or "rend" not in g:
            g["rend"] = time.monotonic()
        return time.monotonic() - g["rend"] > max(LENT, FOIS * max(T, default=0))

    def _envoie(self, s, n, nom):
        """Le projet, tel qu'il était au lancement, chez quelqu'un qui prête son ordinateur"""
        L = [(nom_i, os.path.splitext(f)[1]) for nom_i, f in lit(os.path.join(self.d, LISTE)) or ()]
        self.gens[n], self.noms[n] = {"etat": "envoi", "vu": time.monotonic()}, nom
        s.envoie({"t": "rendu", "r": self.r, "liste": [{"scene": q["scene"], "passage": q["passage"]} if "passage" in q else {} for q in self.t["liste"]], "medias": self.medias, "peintes": L}, Lecture(os.path.join(self.d, COLIS)), a=n)
        for k, (_nom, f) in enumerate(lit(os.path.join(self.d, LISTE)) or ()):
            s.envoie({"t": "peinte", "r": self.r, "k": k}, Lecture(f), a=n)

    def _renvoie(self, n, etat, tout=False):
        """On n'attend plus rien de cette machine. Ses images arrivées seront encore vérifiées, sauf « tout » : elles sont jetées aussi"""
        g, s = self.gens.get(n, {"etat": ""}), self.s
        if g["etat"] in {"envoi", "pret"}:
            if s is not None and s is PS.ouverte() and n in s.gens:
                s.fil.envoie(n, {"t": "rendu_fin", "r": self.r})
            g["etat"] = etat
        elif not tout:
            return
        if tout:
            self.examen = {f: q for f, q in self.examen.items() if q[0] != n}
        if self.plan:
            self.plan.lache(n, [f for f, q in self.examen.items() if q[0] == n])

    def _distribue(self):
        s, L = PS.ouverte(), [n for n, g in self.gens.items() if g["etat"] == "pret"]
        for n in ([MOI] if self.a.pret() else []) + L:
            if not self.plan.faim(n):
                continue
            a, b = self.plan.confie(n, len(L) + 1)
            if n == MOI:
                self.a.demande(quoi="images", i=self.e["rang"], de=a, a=b)
            else:
                s.fil.envoie(n, {"t": "suite", "r": self.r, "i": self.e["rang"], "de": a, "a": b})

    def recoit(self, n, m, b):
        """Une image rendue ailleurs. Si on ne l'attendait pas de cette machine, elle ne compte pas"""
        i, f, g = int(m["i"]), int(m["n"]), self.gens.get(n)
        if g is None or g["etat"] != "pret" or i != self.e["rang"] or not self.plan.attendue(n, f) or f in self.examen:
            return
        g["vu"] = g["rend"] = time.monotonic()
        if not b or len(b) > POIDS:
            return self._renvoie(n, "rate")
        q, ou = self.ici()[1], self.ou(f)

        def juge():
            c = I.verifie(b, q["passage"]["image"], *q["taille"], q["choix"]["kind"] != "PNG")
            with open(ou + ".part", "wb") as x:
                x.write(c)
            os.replace(ou + ".part", ou)
        self.examen[f] = n, time.monotonic(), self.cote.submit(juge)

    def _examinees(self):
        for f, (n, t, q) in [(f, x) for f, x in self.examen.items() if x[2].done()]:
            if self.examen.pop(f, None) is None:        # jetée à l'instant, avec une autre image refusée de la même machine
                continue
            e = q.exception()
            if e is None:
                self.plan.recue(n, f, t)
            elif isinstance(e, OSError):                # le disque d'ici
                self._rate(e)
            else:
                print("Nemo Kit, rendu à plusieurs : image refusée :", e)
                self._renvoie(n, "refus", tout=True)


# ---------------------------------------------------------------- ce que disent les autres machines
def _commun(r):
    return next((l for l in fond.LOTS if isinstance(l, Commun) and l.r == r and l.a), None)


def _prete(s, n, m, _b):
    """Quelqu'un prête son ordinateur, ou le reprend"""
    if m["oui"] is True:
        s.prets[n] = str(m["kit"])[:20]
        for l in fond.LOTS:                             # il l'avait repris : il peut revenir
            if isinstance(l, Commun) and l.gens.get(n, {}).get("etat") == "parti":
                del l.gens[n]
    else:
        s.prets.pop(n, None)


def _image(_s, n, m, b):
    l = _commun(m["r"])
    if l is not None:
        l.recoit(n, m, b)


def _etat(s, n, m, _b):
    """Où en est une machine : prête, toujours là, ou elle ne peut pas"""
    l, quoi = _commun(m["r"]), m["quoi"]
    g = l.gens.get(n) if l else None
    if g is None or g["etat"] not in {"envoi", "pret"}:
        if quoi != "rate":
            s.fil.envoie(n, {"t": "rendu_fin", "r": str(m["r"])[:12]})
        return
    g["vu"] = time.monotonic()
    if quoi == "pret":
        g["etat"] = "pret"
    elif quoi == "rate":
        print("Nemo Kit, rendu à plusieurs :", l.noms[n], "ne rend pas :", P.remarques._mots(m.get("pourquoi", ""), 200))
        l._renvoie(n, "rate")


def register():
    P.RECUS[True, "modifier"].update({"prete", "image", "rendu_etat"})
    P.SUITE.update(prete=_prete, image=_image, rendu_etat=_etat)
    fond.A_PLUSIEURS.append(commence)


def unregister():
    fond.A_PLUSIEURS.remove(commence)
