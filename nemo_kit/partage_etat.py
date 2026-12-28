"""Travailler à plusieurs : ce que chacun sait du projet commun. Dit ce qui vient de changer ici, et accorde le projet sur ce qui arrive.
L'hôte tient les numéros de version. Un calque changé par deux personnes à la fois n'est jamais perdu : l'hôte garde le premier arrivé et pose l'autre juste au-dessus, avec le nom de son auteur.
Annuler ne défait que son propre travail : ce qu'une autre personne a changé entre-temps est remis."""
import time
import uuid
import bpy
from . import comp_lien, partage_colis as colis, partage_empreinte as E, remarques_compo
from .comp_lu import OF
from .reperes import backstage, in_comp

CALME = 1.0                                             # secondes : après une arrivée, ce que le kit recalcule sur ces calques n'est pas une modification
HOTE = 0                                                # le numéro de l'hôte parmi les personnes


class Fiche:
    """Ce qu'on sait d'un calque : ses empreintes, sa version, qui l'a changé en dernier et depuis quelle version"""
    __slots__ = ("socle", "tout", "version", "auteur", "depuis", "colis", "valeurs", "calme", "tard", "redits", "perdu")

    def __init__(self, h, version=1, auteur=HOTE):
        self.socle, self.tout = h
        self.version, self.auteur, self.depuis, self.colis, self.valeurs, self.calme = version, auteur, version, None, None, 0.0
        self.tard, self.redits, self.perdu = False, (), False              # changé pendant le calme : à regarder après ; ce qui est déjà parti comme ça

    def monte(self, auteur):
        self.version += 1
        if auteur != self.auteur:
            self.auteur, self.depuis = auteur, self.version


class Compo:
    def __init__(self, auteur=HOTE):
        self.fiches, self.arbre, self.reglages, self.auteur_arbre, self.auteur_reglages, self.cree, self.colis = {}, [], {}, auteur, auteur, auteur, None
        self.redits = ()                                # rangements déjà redits parce qu'ils n'étaient pas ceux qu'on avait reçus


class Etat:
    def __init__(self, moi, medias):
        self.moi, self.medias, self.compos, self.partis, self.sales, self.tout_sale, self.numeros, self.tour, self.voulus = moi, medias, {}, {}, set(), True, {}, 0, {}
        self.blocs, self.scenes_3d, self.remises = {}, {}, {}           # {scène: son numéro}, {compo trop grosse pour partir: (pas avant, attente)}

    # ------------------------------------------------------------ les numéros
    def numerote(self):
        """Chaque compo, calque et dossier porte un numéro. Une copie, ou un calque passé dans une autre compo, en reçoit un neuf ; après une annulation, un calque retrouve le sien"""
        L = [(s, x) for s in self._scenes() for x in [s, *s.objects] if x is not None and (x is s or not (E.reflet(x) or E.interne(x)))]
        chez = {u: k for k, c in self.compos.items() for u in c.fiches}
        tenus = {self.numeros[x.session_uid]: x.session_uid for _s, x in L if x.session_uid in self.numeros}
        vus = {}
        for s, x in L:
            moi = x.session_uid
            sien, u = self.numeros.get(moi), None
            for q in (sien, x.get(E.PART)):
                if q is not None and vus.get(q, moi) == moi and tenus.get(q, moi) == moi and (x is s or chez.get(q, s[E.PART]) == s[E.PART]):
                    u = q
                    break
            u = u or uuid.uuid4().hex[:12]
            if x.get(E.PART) != u:
                x[E.PART] = u
            self.numeros[moi], vus[u] = u, moi
        E.numerote_3d(self.scenes_3d)
        E.numerote_blocs(self.blocs)

    def renumerote(self, objs):
        """Ces calques viennent d'arriver avec leur numéro"""
        for x in objs:
            self.numeros = {a: b for a, b in self.numeros.items() if b != x[E.PART]}
            self.numeros[x.session_uid] = x[E.PART]

    @staticmethod
    def _scenes():
        return [s for s in bpy.data.scenes if in_comp(s) and not backstage(s) and s.library is None]

    # ------------------------------------------------------------ prendre note
    def note(self):
        """Tout ce qui est là est commun : au début d'un partage"""
        self._dossiers()
        self.numerote()
        for s in self._scenes():
            c = self.compos[s[E.PART]] = Compo()
            c.arbre, c.reglages = colis.feuille(s), E.reglages(s)
            c.fiches = {u: Fiche(E.calque(o)) for u, o in E.suivis(s).items()}
        self.sales.clear()
        self.tout_sale = False

    def versions(self):
        return {c: {u: [f.version, f.auteur, f.depuis] for u, f in q.fiches.items()} for c, q in self.compos.items()}

    def reprend(self, v):
        """Les versions de l'hôte, à l'arrivée"""
        for c, F in v.items():
            for u, (n, a, d) in F.items():
                f = self.compos[c].fiches.get(u) if c in self.compos else None
                if f is not None:
                    f.version, f.auteur, f.depuis = n, a, d

    def _dossiers(self):
        for s in self._scenes():
            comp_lien.scan(s)                           # un dossier d'avant les contrôles reçoit le sien

    def sali(self, depsgraph):
        for q in depsgraph.updates:
            self.sales.add(q.id.original.session_uid)

    # ------------------------------------------------------------ ce qui a changé ici
    def cherche(self, partout=False, presse=False):
        """Ce qui a changé ici depuis la dernière fois → [message sans ses fichiers, calques à emballer]. presse : quelque chose va être posé par-dessus, rien n'attend"""
        self._dossiers()
        self.numerote()
        out, sales, ici = [], self.sales, set()
        self.sales = set()
        partout, self.tout_sale = partout or self.tout_sale, False
        L = self._scenes()
        for s in L:
            for o in s.objects if sales else ():        # changé à travers son reflet, dans une compo posée
                if o is not None and OF in o and isinstance(o[OF], bpy.types.Object) and E.cite(o) & sales:
                    sales |= {o[OF].session_uid}
        for s in L:
            u = s[E.PART]
            ici.add(u)
            if u not in self.compos:
                out.append(self._neuve(s))
                continue
            m = self._compo(s, self.compos[u], sales, partout, presse)
            if m:
                out.append(m)
            if u in self.remises and time.monotonic() > self.remises[u][0]:
                out.append(self._neuve(s, self.compos[u]))
        for u in [u for u in self.compos if u not in ici]:
            del self.compos[u]
            self.partis[u] = self.moi
            out.append(({"t": "sans", "c": u}, ()))
        out.sort(key=lambda m: ("neuve", "lot", "sans").index(m[0]["t"]))
        return out

    def remet(self, u):
        """Cette compo neuve est trop grosse : on réessaiera, de moins en moins souvent"""
        d = min(960, self.remises.get(u, (0, 15))[1] * 2)
        self.remises[u] = time.monotonic() + d, d

    def repare(self, L):
        """Ces messages ne sont pas partis : ce qu'ils disaient est encore à dire"""
        self.tout_sale = True
        for m in L:
            c = self.compos.get(m["c"])
            if m["t"] == "neuve":
                if m["c"] not in self.remises:
                    self.compos.pop(m["c"], None)
            elif m["t"] == "sans":
                self.compos[m["c"]] = Compo(self.moi)
            elif c is not None:
                c.arbre, c.reglages = [], {}
                for u, v in m.get("rv", {}).items():
                    c.fiches[u] = Fiche(("", ""), v, self.moi)
                for u in m.get("v", ()):
                    if u in c.fiches:
                        c.fiches[u].socle = c.fiches[u].tout = ""

    def _neuve(self, s, c=None):
        """c : elle est déjà notée ici, mais n'avait pas pu partir. Elle garde ses versions : ceux qui sont arrivés depuis l'ont reçue avec le projet"""
        if c is None:
            c = self.compos[s[E.PART]] = Compo(self.moi)
            c.arbre, c.reglages = colis.feuille(s), E.reglages(s)
            c.fiches = {u: Fiche(E.calque(o), 1, self.moi) for u, o in E.suivis(s).items()}
        return {"t": "neuve", "c": s[E.PART], "v": {u: f.version for u, f in c.fiches.items()}, "noms": {u: o.name for u, o in E.suivis(s).items()}}, (s,)

    def _compo(self, s, c, sales, partout, presse):
        V, noms, val, blocs, t, neufs = {}, {}, {}, [], time.monotonic(), False
        S = E.suivis(s)
        tour = list(S)[self.tour % len(S)] if S else None           # un calque de plus à chaque passage : rien n'échappe longtemps
        for u, o in S.items():
            f = c.fiches.get(u)
            if f is not None and not partout and u != tour and not (f.tard and (presse or t >= f.calme)) and not E.cite(o) & sales:
                continue
            h = E.calque(o)
            if f is not None and h[1] == f.tout:
                f.tard = False
                continue
            if f is not None and t < f.calme and not presse:
                f.tard = True
                continue
            if f is not None and (f.tard or t < f.calme):       # un geste d'ici, ou un calcul du kit : dit une fois, sans que deux machines se répondent sans fin
                f.tard = False
                if f.redits.count(h[1]) > 5:            # au prochain bilan, tout le monde reprend ce qu'a l'hôte
                    f.socle, f.tout, f.perdu = *h, True
                    f.version += self.moi == HOTE
                    continue
                f.redits = (*f.redits[-23:], h[1])
            if f is None:
                f = c.fiches[u] = Fiche(h, 0, self.moi)
                f.socle, neufs = "", True
            f.perdu = False
            self._mienne(f)
            V[u] = f.version
            if h[0] == f.socle:
                val[u] = colis.valeurs(o)
            else:
                noms[u] = o.name
                blocs.append(o)
            f.socle, f.tout = h
            f.colis = f.valeurs = None
        self.tour += 1
        retire = [u for u in c.fiches if u not in S]
        rv = {u: c.fiches.pop(u).version for u in retire}
        self.partis.update(dict.fromkeys(retire, self.moi))
        m, a, r = {}, colis.feuille(s), E.reglages(s)
        if a != c.arbre or neufs or retire:             # un calque neuf part toujours avec sa place
            c.arbre, c.auteur_arbre, m["arbre"] = a, self.moi, a
        if r != c.reglages:
            c.reglages, c.auteur_reglages, m["reg"] = r, self.moi, r
        if V or retire:
            m.update(v=V, noms=noms, val=val, retire=retire, rv=rv)
        return ({"t": "lot", "c": s[E.PART], **m}, blocs) if m else None

    def _mienne(self, f):
        """L'hôte donne le numéro tout de suite ; un invité garde l'ancien, qui dit à l'hôte ce qu'il avait sous les yeux"""
        if self.moi == HOTE:
            f.monte(HOTE)
        else:
            f.auteur = self.moi

    # ------------------------------------------------------------ ce qui arrive
    def recoit(self, m, chemin, garde, auteur, nom_auteur=""):
        """Accorde le projet sur un message, puis redonne aux calques leur nom, s'il était pris à leur arrivée. Voir _recoit"""
        r = self._recoit(m, chemin, garde, auteur, nom_auteur)
        ici = colis.locaux()
        for u, nom in m.get("noms", {}).items():
            if u in ici and ici[u].name != nom:
                self.voulus[u] = nom, ici[u].name
        for u, (nom, eu) in list(self.voulus.items()):
            if u not in ici or ici[u].name != eu:       # effacé, ou renommé depuis
                del self.voulus[u]
            elif colis.libre(nom):
                ici[u].rename(nom, mode="ALWAYS")
                del self.voulus[u]
        return r

    def _recoit(self, m, chemin, garde, auteur, nom_auteur):
        """garde : de quoi le rejouer après une annulation. Chez l'hôte, auteur est un invité, dont les versions sont vérifiées → (versions posées, calques à lui rendre)"""
        s = colis.compos().get(m["c"])
        c = self.compos.get(m["c"])
        if m["t"] == "sans":
            if s is not None and colis.retire(s):
                self.compos.pop(m["c"], None)
                self.partis[m["c"]] = auteur
            return {}, []
        if m["t"] == "neuve":
            if s is not None and c is not None:         # on l'a déjà, avec ses versions
                return {u: f.version for u, f in c.fiches.items()}, []
            if s is None:
                s = colis.ajoute(chemin, self.medias, m["c"], m["noms"])
            if s is None:
                return {}, []
            self.partis.pop(m["c"], None)
            c = self.compos[m["c"]] = Compo(auteur)
            c.colis = garde
            self.renumerote([s, *E.suivis(s).values()])
            v = {} if self.moi == HOTE else m.get("v", {})
            c.fiches = {u: Fiche(E.calque(o), v.get(u, 1), auteur) for u, o in E.suivis(s).items()}
            c.arbre, c.reglages = colis.feuille(s), E.reglages(s)
            self._calme(c, c.fiches)
            return {u: f.version for u, f in c.fiches.items()}, []
        if s is None or c is None:
            return {}, []
        return self._lot(m, s, c, chemin, garde, auteur, nom_auteur)

    def _lot(self, m, s, c, chemin, garde, auteur, nom_auteur):
        hote, V, rendre, autres = self.moi == HOTE, m.get("v", {}), [], {}
        noms, val, retire = dict(m.get("noms", {})), dict(m.get("val", {})), list(m.get("retire", ()))
        if hote:                                        # quelqu'un d'autre l'a-t-il changé entre-temps ?
            for u in list(noms):
                if self._depasse(c.fiches.get(u), auteur, V.get(u, 0)):
                    autres[u] = uuid.uuid4().hex[:12], f"{noms[u]} (version de {nom_auteur})"
                    rendre.append(u)
                elif u not in c.fiches and self.partis.get(u, auteur) != auteur:        # effacé par un autre pendant qu'il le changeait : il reste, chez lui aussi
                    rendre.append(u)
            for u in val:                               # la dernière place donnée l'emporte ; lui aura peut-être reçu l'autre après la sienne
                if self._depasse(c.fiches.get(u), auteur, V.get(u, 0)):
                    rendre.append(u)
            for u in list(retire):
                f = c.fiches.get(u)
                if f is not None and f.auteur != auteur and f.version > m.get("rv", {}).get(u, f.version):
                    retire.remove(u)
                    rendre.append(u)
        arbre = m.get("arbre")
        poses = set()
        if noms or retire or arbre is not None:
            poses = colis.pose(s, chemin if noms else None, self.medias, noms, arbre, retire, autres)
        S = E.suivis(s)
        for u, q in val.items():
            if u in S and u not in autres:
                colis.ecrit(S[u], q)
        if "reg" in m:
            colis.regle(s, m["reg"])
            c.auteur_reglages = auteur
        self.renumerote([S[u] for u in poses if u in S])
        out = {}
        for u in {*noms, *val} - set(autres):
            if u not in S:
                continue
            f = c.fiches.get(u)
            if f is None:
                f = c.fiches[u] = Fiche(("", ""), 0, auteur)
            if hote:
                f.monte(auteur)
            else:
                f.version, f.auteur = V.get(u, f.version), auteur
                f.depuis = f.version if f.auteur != auteur else f.depuis
            f.perdu = False
            if u in noms:
                f.colis, f.valeurs = garde, None
            else:
                f.valeurs = val[u]
            self.partis.pop(u, None)
            out[u] = f.version
        for u in retire:
            c.fiches.pop(u, None)
            self.partis[u] = auteur
        for u in {*noms, *val} - set(autres):
            if u in S:
                c.fiches[u].socle, c.fiches[u].tout = E.calque(S[u])
        self._calme(c, out)
        if arbre is not None:
            c.auteur_arbre = auteur
        if not autres:
            self._arbre(s, c, arbre)
        c.reglages = E.reglages(s)
        return out, rendre

    def _arbre(self, s, c, arbre):
        """Le rangement obtenu n'est pas toujours celui qu'on a reçu : ici, il y avait peut-être autre chose. L'hôte le redit avec le message ; un invité le dira au prochain passage, une seule fois"""
        a, voulu = colis.feuille(s), c.arbre if arbre is None else arbre
        if a == voulu or a in c.redits or self.moi == HOTE and arbre is not None:
            c.arbre = a
        else:
            c.arbre, c.redits = voulu, (*c.redits[-7:], a)

    @staticmethod
    def _depasse(f, auteur, v):
        """Il est parti d'une version que quelqu'un d'autre a changée depuis"""
        return f is not None and v < (f.version if f.auteur != auteur else f.depuis - 1)

    @staticmethod
    def _calme(c, U):
        t = time.monotonic() + CALME
        for u in U:
            if u in c.fiches:
                f = c.fiches[u]
                if t - f.calme > 5:                     # plus rien depuis un moment : personne ne se répond sans fin
                    f.redits = ()
                f.calme = t

    # ------------------------------------------------------------ après Annuler ou Rétablir
    def annule(self, rejoue):
        """Remet ce que les autres avaient changé → vrai s'il a fallu y toucher. rejoue(garde) → (chemin, message) d'un colis reçu"""
        fait = False
        self._dossiers()
        self.numerote()                                 # l'état d'avant n'avait peut-être pas encore ses numéros
        ici = colis.compos()
        for u, c in list(self.compos.items()):
            s = ici.get(u)
            if s is None:
                if c.cree != self.moi and c.colis:
                    chemin, m = rejoue(c.colis)
                    colis.ajoute(chemin, self.medias, u, m["noms"])
                    fait = True
                    ici = colis.compos()
                    s = ici.get(u)
                    if s is not None:                   # avec les commentaires reçus depuis
                        remarques_compo.reprend(s, [k for k, v in self.numeros.items() if v == u])
                if s is None:
                    continue
            self.numerote()
            fait = self._refait(s, c, rejoue) or fait
        for u, a in list(self.partis.items()):          # effacé par un autre, revenu ici en annulant
            if a == self.moi:
                continue
            if u in ici and u not in self.compos:
                fait = colis.retire(ici[u]) or fait
                continue
            for s in self._scenes():
                if u in E.suivis(s) and u not in self.compos.get(s[E.PART], Compo()).fiches:
                    colis.pose(s, None, self.medias, {}, None, [u])
                    fait = True
        self.tout_sale = True
        return fait

    def _refait(self, s, c, rejoue):
        S, colis_, val, range_ = E.suivis(s), {}, [], False
        for u, f in c.fiches.items():
            o = S.get(u)
            if f.auteur == self.moi and o is not None:
                continue
            if o is None and not f.colis:
                continue
            h = E.calque(o) if o is not None else ("", "")
            if h[1] == f.tout:
                continue
            if f.colis and h[0] != f.socle:
                colis_.setdefault(f.colis, []).append(u)
            if f.valeurs:
                val.append(u)
        for g, U in colis_.items():
            chemin, m = rejoue(g)
            colis.pose(s, chemin, self.medias, {u: m["noms"][u] for u in U})
        if colis.feuille(s) != c.arbre and (c.auteur_arbre != self.moi or colis_):
            range_ = True
            colis.pose(s, None, self.medias, {}, c.arbre)
        S = E.suivis(s)
        for u in val:
            if u in S:
                colis.ecrit(S[u], c.fiches[u].valeurs)
        if c.auteur_reglages != self.moi and E.reglages(s) != c.reglages:
            range_ = True
            colis.regle(s, c.reglages)
        repris = {u for U in colis_.values() for u in U}
        faits = {*val, *repris}
        self.renumerote([S[u] for u in faits if u in S])
        for u in faits:
            h = E.calque(S[u]) if u in S else None
            if h and (u in repris or h[0] == c.fiches[u].socle):        # sinon, sa place seule vient d'un autre : le reste, annulé ici, est à dire à tous
                c.fiches[u].socle, c.fiches[u].tout = h
        self._calme(c, faits)
        return range_ or bool(faits)

