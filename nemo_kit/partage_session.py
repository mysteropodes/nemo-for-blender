"""Travailler à plusieurs : la session. Fait le lien entre le réseau (partage_fil.py), le projet (partage_etat.py) et ce que montre l'écran (partage_ui.py, partage_vue.py).
Tout passe par une seule horloge, qui ne touche au projet que quand personne ne tient rien à la souris. Rien ne tourne tant qu'aucun partage n'est ouvert."""
import os
import threading
import time
import uuid
import bpy
from bpy.app.handlers import persistent
from . import partage_avis, partage_bac, partage_bilan, partage_box, partage_code, partage_colis as colis, partage_empreinte as E, partage_entree, partage_etat, partage_fil, partage_messages, partage_pas, partage_sur, rangement, remarques_compo
from .partage_medias import Medias, en_voyage
from .reperes import gesture

PAS, CALCUL, VIF, PATIENCE, PRESENTE = .05, .35, .08, 60.0, 15.0        # secondes : entre deux passages, entre deux recherches de changements, entre deux positions envoyées, avant de renoncer quand plus rien ne part, pour se présenter
MODES = {"OBJECT", "PAINT_GREASE_PENCIL"}
_session, VOIR = [None], []                             # VOIR : appelés quand l'écran est à redessiner
VERSION = [""]                                          # le Nemo Kit d'ici, une fois le rendu à plusieurs chargé
dernier = [""]                                          # ce qu'il reste à dire d'une session finie


def ouverte():
    return _session[0]


class Session:
    def __init__(self, nom, hote):
        self.nom, self.hote, self.moi, self.role = partage_messages.un_nom(nom), hote, 0 if hote else None, "modifier"
        self.dossier = os.path.join(rangement.dossier("partages"), time.strftime("%Y-%m-%d-") + uuid.uuid4().hex[:6])
        self.medias, self.fil, self.porte = Medias(self.dossier), partage_fil.Fil(), None
        self.gens = {0: {"nom": self.nom, "teinte": partage_messages.TEINTES[0], "role": "modifier"}} if hote else {}
        self.etat, self.dit, self.attente, self.gardes, self.manque, self.demandes, self.demande_a = None, "", [], {}, [], [], set()
        self.saluent, self.siennes, self.redites, self.ici, self.suit, self.annonces, self.codes, self.box = set(), {}, {}, {}, None, set(), {}, None
        self.calcul, self.vif, self.vu, self.annulee, self.pose, self.souris, self.cours, self.valeurs = 0.0, 0.0, None, False, False, None, None, {}
        self.pannes, self.ecrits, self.reprise, self.recul = 0, 0, 0.0, 0.0
        self.depart, self.depart_a = {}, None           # où étaient les calques choisis au début du geste
        self.rendu, self.prets = VERSION[0] if hote else "", {}        # rendre à plusieurs (rendu_partage.py) : le Nemo Kit de l'hôte s'il sait le faire ; {qui prête son ordinateur: son Nemo Kit}
        self.bac = None                                 # voir partage_bac.py
        self.souffle = 0.0                              # pas de message lu avant
        self.envois, self.envoye, self.bilan, self.bilans, self.redits, self.redemandes = 0, 0.0, 0.0, 0, set(), {}        # voir partage_bilan.py
        self.a_noter, self.defait, self.dus, self.borne = False, False, 0, 0         # voir partage_pas.py
        self.a_redire, self.redit_apres, self.echec, self.rates = {}, 0.0, None, 0
        self.avis, self.avis_apres, self.a_dire, self.dits, self.servis, self.jetons, self.rendus, self.vifs, self.sortis = {}, 0.0, {}, {}, {}, {}, set(), set(), set()            # commentaires : ceux qui attendent d'être rangés, ceux qu'il reste à dire à chacun
        self.frappent, self.attendent, self.connus, self.couts, self.invitation, self.tirage, self.numero = {}, {}, {}, {}, b"", b"", ""       # voir partage_entree.py ; secondes passées à lire les commentaires de chacun
        self.arrivees, self.arrivee_apres, self.prepare, self.frappes = [], 0.0, None, {}       # ceux qui arrivent ; {liaison: depuis quand elle est là sans s'être présentée}

    # ------------------------------------------------------------ ouvrir, rejoindre, finir
    def ouvre(self, port=0, box=True):
        self.secrets = {r: partage_code.secret() for r in partage_code.ROLES}       # un par rôle : du code pour commenter, on ne tire pas l'autre
        port = self.fil.ecoute({r: partage_code.cle(s, r) for r, s in self.secrets.items()}, port)
        self.etat = partage_etat.Etat(0, self.medias)
        self.etat.note()
        partage_bac.note(self)
        self._codes([(a, port) for a in partage_code.ici()] or [("127.0.0.1", port)])
        if box:
            self.dit = "Ouverture de la box…"
            self.porte = threading.Thread(target=self._box, args=(port,), daemon=True)
            self.porte.start()

    def _codes(self, adresses):
        self.adresses = adresses
        self.codes = {r: partage_code.ecrit(r, self.secrets[r], adresses) for r in partage_code.ROLES}

    def renvoie(self, n):
        """Fait sortir quelqu'un. Son invitation ne marche plus : les suivants en reçoivent une neuve, ceux qui sont là restent"""
        r = self.gens.get(n, {}).get("role")
        if r in partage_code.ROLES:
            qui = self.jetons.get(n)
            self.connus.pop(qui, None)                  # il ne revient plus sans frapper
            self.renouvelle(r)
            for k in [k for k, j in self.jetons.items() if j == qui and k != n]:
                self.chasse(k)
        self.chasse(n)

    def chasse(self, n):
        """Une liaison sort, et rien de ce qu'elle avait encore à dire ne compte"""
        for k in [k for k in self.avis if k[0] == n]:
            del self.avis[k]
        self.attente = [q for q in self.attente if q[0] != n]
        self.sortis.add(n)
        self.fil.renvoie(n)

    def renouvelle(self, r):
        """L'invitation d'un rôle ne marche plus, une autre la remplace"""
        self.secrets[r] = partage_code.secret()
        self.fil.change_cles({k: partage_code.cle(s, k) for k, s in self.secrets.items()})
        self._codes(self.adresses)
        for k in self.fil.tous(r):                      # d'autres liaisons du même code, pas encore entrées
            if k not in self.gens:
                self.fil.renvoie(k)

    def _box(self, port):
        """Hors du fil de Blender : une box met parfois des secondes à répondre. Le bail d'une heure est renouvelé"""
        garde = os.path.join(os.path.dirname(self.dossier), "box.json")
        q = None
        partage_box.reste(garde)                        # un passage qu'un arrêt brutal aurait laissé ouvert
        try:
            while not self.fil.fini:
                n = partage_box.ouvre(port)
                q = n or q                              # un renouvellement raté ne fait pas oublier le passage d'avant
                if n:
                    partage_box.note(garde, q)
                if not self.fil.fini:
                    self.box = q or False
                for _ in range(12000):
                    if self.fil.fini:
                        break
                    time.sleep(.2)
        finally:                                        # quoi qu'il arrive, ce qui a été ouvert se referme
            if q and partage_box.ferme(q):
                partage_box.note(garde, None)

    def rejoint(self, code):
        self.role, s, L = partage_code.lit(code)
        self.dit = "Liaison…"
        self.invitation = s
        self.fil.rejoint(self.role, partage_code.cle(s, self.role), L)

    def finit(self, dit=""):
        self.fil.arrete()
        partage_bac.finit()
        if self.porte is not None:                      # le temps que la box referme le passage, pas plus
            self.porte.join(3)
        for n in os.listdir(self.dossier) if os.path.isdir(self.dossier) else ():
            if n.endswith(".colis") or n in {"recu.blend", "envoi.blend"}:
                try:
                    os.remove(os.path.join(self.dossier, n))
                except OSError:                         # encore tenu : il partira avec le dossier
                    pass
        if _session[0] is self:
            _session[0] = None
            _eteint()
        dernier[0] = dit
        redessine()

    # ------------------------------------------------------------ l'horloge
    def passe(self):
        plein = sum(len(q[2] or b"") for q in self.attente) > partage_fil.PLEIN      # on n'a pas pu les poser : les autres patientent, plutôt que de remplir la mémoire
        debut = time.monotonic()                        # une avalanche de messages laisse la main à l'écran
        plein = plein or debut < self.souffle
        while not plein and (L := self.fil.ramasse(1)):
            for q in L:
                self._evenement(q)
                if _session[0] is not self:
                    return
            if (d := time.monotonic() - debut) > .03:
                self.souffle = time.monotonic() + min(1, 3 * d)
                break
        else:
            if not plein:
                self._muets()
                partage_entree.veille(self)
        if self.hote and self.box is not None and not isinstance(self.box, str):
            self._box_dite()
        if self.etat is None and not self.attente and not self.arrivees:
            return
        t = time.monotonic()
        if self.etat is not None and t - self.vif > VIF:
            self.vif = t
            partage_messages.dit_ici(self)
        if occupe() or t < self.reprise:                # un envoi vient de rater : rien n'arrive par-dessus ce qui n'est pas parti
            return
        if self.vifs:
            partage_messages.pose_vifs(self)
        if self.annulee and self.etat is not None:
            self.fait(partage_pas.finit, self)
            self.annulee = False
            remis = self.fait(self.etat.annule, self.rejoue)
            if self.fait(partage_bac.annule, self) or remis:
                partage_pas.change(self)
        if self.attente:
            if not self.flotte():
                return
            fin = t + .25                               # l'écran garde la main entre deux arrivées
            while self.attente and time.monotonic() < fin and _session[0] is self and self._peut(self.attente[0]):
                partage_messages.projet(self, *self.attente.pop(0))
            if self.etat is not None:
                partage_pas.change(self)
            redessine()
        elif t - self.calcul > CALCUL:
            self.calcul = t
            if self.etat is not None:
                partage_pas.borne(self) if self.borne else partage_pas.debut(self)
            va = self.flotte()
            if va and self.fait(partage_bac.tour, self):
                partage_pas.change(self)
            if va and self.hote:
                partage_messages.accueille(self)
                partage_messages.redit(self)
                partage_bilan.dit(self)
        if self.hote and _session[0] is self:
            partage_avis.tour(self)

    def _muets(self):
        """Une liaison ouverte qui ne se présente pas garderait la place d'un autre"""
        t = time.monotonic()
        for n, a in list(self.frappes.items()):
            if n in self.gens or n in self.saluent:
                del self.frappes[n]
            elif t - a > PRESENTE:
                del self.frappes[n]
                self.fil.renvoie(n)

    @staticmethod
    def _peut(q):
        """Le calque sur lequel on dessine n'est pas remplacé sous la main"""
        o = bpy.context.view_layer.objects.active if bpy.context.mode != "OBJECT" else None
        return o is None or o.get(E.PART) not in {**q[1].get("noms", {}), **dict.fromkeys(q[1].get("retire", ()))}

    def fait(self, f, *a):
        """Pendant qu'on accorde le projet, ce qui bouge n'est pas noté comme un geste d'ici"""
        self.pose = True
        try:
            return f(*a)
        finally:
            self.pose = False

    def flotte(self):
        """Envoie ce qui a changé ici → vrai si rien ne reste à envoyer"""
        if self.etat is None or self.role != "modifier":
            return True
        L = []
        try:
            L = self.fait(self.etat.cherche, False, bool(self.attente))
            while L:
                self.part(*L[0])
                L.pop(0)
        except Exception as e:                          # rien n'est parti : tout est à redire, un peu plus tard
            t = time.monotonic()
            self.etat.repare([q for q, _b in L])
            self.panne(e)
            self.recul, self.echec = min(10.0, self.recul * 2 or .5), self.echec or t
            self.rates += 1
            self.reprise = t + self.recul
            if t - self.echec > PATIENCE and self.rates > 7:               # ça ne passera pas : mieux vaut le savoir que de travailler dans le vide
                self.finit("Le partage s'est arrêté : vos changements ne partaient plus. Votre projet est resté ouvert.")
            return False
        self.recul, self.echec, self.rates = 0.0, None, 0
        return True

    def part(self, m, blocs, a=None):
        """Un message du projet part vers tous, ou vers a → faux s'il a fallu laisser quelque chose de trop gros"""
        entier = True
        try:
            b = self.emballe(m, blocs, a is None)
        except partage_sur.TropGros:
            entier = False
            if m["t"] == "neuve":
                self.trop_gros(blocs)
                if a is None:
                    self.etat.remet(m["c"])
                return False
            tout = {k: dict(m[k]) for k in ("v", "noms")}
            for o in blocs:                             # un par un ; ce qui ne pèse rien part à la fin, avec le rangement
                u = o[E.PART]
                q = {"t": "lot", "c": m["c"], "v": {u: m["v"].pop(u)}, "noms": {u: m["noms"].pop(u)}}
                try:
                    self.envoie(q, self.emballe(q, [o], a is None), a=a)
                except partage_sur.TropGros:            # les autres gardent la version d'avant
                    self.trop_gros([o])
                except Exception:
                    m.update(tout)                      # rien n'est tenu pour dit
                    raise
            b = b""
        self.envoie(m, b, a=a)
        if m["t"] == "neuve" and a is None:
            self.etat.remises.pop(m["c"], None)
        return entier

    def trop_gros(self, L):
        self.dit = f"Trop gros pour être partagé : {', '.join(x.name for x in L)[:80]}"

    def emballe(self, m, blocs, tous=True):
        """tous : ce message part vers tout le monde ; ses fichiers sont alors annoncés une fois pour toutes"""
        if not blocs:
            return b""
        E.numerote_blocs(self.etat.blocs)               # un dessin copié depuis la dernière recherche porte encore le numéro de l'autre
        L, chemins = self.medias.liste(self.annonces)
        if L:
            m["medias"] = L
        if tous:
            self.annonces |= {q["id"] for q in L}
        try:
            with en_voyage(chemins):
                return colis.emballe(blocs, os.path.join(self.dossier, "envoi.blend"), partage_messages.LOT)
        except Exception:                               # rien ne part : ces fichiers restent à annoncer
            if tous:
                self.annonces -= {q["id"] for q in L}
            raise

    # ------------------------------------------------------------ parler aux autres
    def envoie(self, m, b=b"", sauf=None, a=None):
        """Un message du projet part dans l'ordre, avec ou sans colis"""
        m = {"de": self.moi, **m}
        if m["t"] in {"lot", "neuve", "sans"}:
            self.envois, self.envoye = self.envois + 1, time.monotonic()
            partage_bilan.bouge(self)
        for n in self.fil.tous():
            if n != sauf and (a is None or n == a) and (not self.hote or n in self.gens):
                self.fil.envoie(n, m, b)

    def vite(self, m, cle=None, sauf=None):
        """Un petit message : il double les colis, et le suivant de la même clé le remplace"""
        for n in self.fil.tous():
            if n != sauf and (not self.hote or n in self.gens):
                self.fil.envoie(n, m, None, cle)

    def _evenement(self, q):
        quoi, n = q[0], q[1]
        if quoi == "entre" and not self.hote:
            self.dit = "Liaison…"
            self.fil.admet(n, partage_fil.FICHIER)
            self.fil.envoie(n, {"t": "salut", "nom": self.nom, "blender": list(bpy.app.version[:2]), "protocole": partage_messages.PROTOCOLE, **partage_entree.presente(self, n)})
        elif quoi == "entre":
            self.frappes[n] = time.monotonic()
        elif quoi == "rate":
            self.finit("Personne ne répond à cette invitation. Le partage est-il encore ouvert, et les deux machines peuvent-elles se joindre ?")
        elif quoi == "sort":
            self.frappes.pop(n, None)
            self.saluent.discard(n)
            self.arrivees = [q for q in self.arrivees if q[0] != n]
            partage_entree.sorti(self, n)
            if not self.hote:
                self.finit("Le partage est fini. Le projet reste ouvert chez vous." if self.etat else dernier[0] or "La liaison a été coupée.")
            else:
                try:
                    partage_messages.parti(self, n)
                except Exception as e:                  # il est parti quand même : la suite le concerne encore
                    self.panne(e)
            if self.hote and n in self.gens:
                self.dit = f"{self.gens.pop(n)['nom']} est parti"
                self.ici.pop(n, None)
                partage_messages.dit_gens(self)
        elif quoi == "message" and n not in self.sortis:
            try:
                partage_messages.recoit(self, n, q[2], q[3], q[4])
            except (OSError, RuntimeError, ReferenceError) as e:       # la faute est d'ici : disque plein, bloc effacé
                self.panne(e)
            except Exception as e:                      # un message mal formé ne casse pas Blender, et ne coûte rien aux autres
                self.refuse(n, e)
        redessine()

    def refuse(self, n, e):
        print("Nemo Kit : message de partage refusé :", type(e).__name__, e)
        self.dit = "Un message reçu a été refusé"
        if self.hote:
            self.fil.renvoie(n)

    def panne(self, e):
        import traceback
        traceback.print_exc()
        self.dit = f"Erreur : {e}"

    def _box_dite(self):
        q, self.box = self.box, "dite"
        self.dit = ""
        self.dehors = bool(q)
        if q:
            self._codes([*self.adresses[:partage_code.ADRESSES - 1], (q["adresse"], q["port"])])
            self.box = "ouverte"
        redessine()

    # ------------------------------------------------------------ garder de quoi rejouer
    def range(self, m, b):
        """Un colis reçu, gardé sur le disque le temps du partage"""
        if not b:
            return None
        n, p = len(self.gardes) + 1, os.path.join(self.dossier, f"recu_{len(self.gardes) + 1}.colis")
        with open(p, "wb") as f:
            f.write(b)
        self.gardes[n] = p, {k: m.get(k) for k in ("noms", "c", "t")}
        return n

    def rejoue(self, g):
        p, m = self.gardes[g]
        with open(p, "rb") as f:
            return self.deballe(f.read()), m

    def deballe(self, b):
        p = os.path.join(self.dossier, "recu.blend")
        colis.desserre(b, p, partage_messages.LOT)
        return p


# ---------------------------------------------------------------- Blender
def occupe():
    c = bpy.context
    return c.mode not in MODES or gesture() or bpy.app.is_job_running("RENDER") or any(w.screen.is_animation_playing for w in c.window_manager.windows)


def redessine():
    for f in VOIR:
        f()


def _horloge():
    s = _session[0]
    if s is None:
        return None
    try:
        c = bpy.context
        if c.window is None and c.window_manager.windows:
            with c.temp_override(window=c.window_manager.windows[0]):
                s.passe()
        else:
            s.passe()
        s.pannes = 0
    except Exception as e:                              # une erreur ne doit pas couper les autres : on la dit, et l'horloge continue
        import traceback
        traceback.print_exc()
        s.dit = f"Erreur : {e}"
        s.pannes += 1
        if s.pannes > 20:
            s.finit("Le partage s'est arrêté après trop d'erreurs. Votre projet est resté ouvert.")
    return PAS if _session[0] is not None else None


@persistent
def _change(_s, depsgraph=None):
    s = _session[0]
    if s is not None and s.etat is not None and depsgraph is not None:
        s.etat.sali(depsgraph)


@persistent
def _avant(*_a):
    s = _session[0]
    if s is not None and s.etat is not None:
        partage_pas.avant(s)


def _apres(annule):
    s = _session[0]
    if s is not None and s.etat is not None:
        s.annulee = True
        partage_pas.apres(s, annule)


@persistent
def _annule(*_a):
    _apres(True)


@persistent
def _retablit(*_a):
    _apres(False)


@persistent
def _autre_projet(*_a):
    """On ouvre un autre projet : le partage s'arrête là"""
    s = _session[0]
    if s is not None and not s.pose:
        s.finit("Le partage s'est arrêté : un autre projet a été ouvert.")


HOOKS = (("depsgraph_update_post", _change), ("undo_pre", _avant), ("undo_post", _annule), ("redo_post", _retablit), ("load_pre", _autre_projet))


def _remarques(s, L):
    q = _session[0]
    if q is not None and q.etat is not None and E.PART in s:
        partage_avis.dit(q, s[E.PART], L)


def _allume():
    for h, f in HOOKS:
        if f not in getattr(bpy.app.handlers, h):
            getattr(bpy.app.handlers, h).append(f)
    if _remarques not in remarques_compo.CHANGE:
        remarques_compo.CHANGE.append(_remarques)
    if not bpy.app.timers.is_registered(_horloge):
        bpy.app.timers.register(_horloge, first_interval=PAS, persistent=True)


def _eteint():
    if bpy.app.timers.is_registered(_horloge):
        bpy.app.timers.unregister(_horloge)
    for h, f in HOOKS:
        if f in getattr(bpy.app.handlers, h):
            getattr(bpy.app.handlers, h).remove(f)
    if _remarques in remarques_compo.CHANGE:
        remarques_compo.CHANGE.remove(_remarques)


def partage(nom, port=0, box=True):
    """Ouvre le projet aux autres → la session"""
    if bpy.data.libraries and any(x.library for k in ("scenes", "objects", "materials", "images", "node_groups") for x in getattr(bpy.data, k)):
        raise ValueError("Ce projet lit d'autres fichiers .blend : rendez-les locaux avant de le partager")
    s = _session[0] = Session(nom, True)
    dernier[0] = ""
    try:
        s.fait(s.ouvre, port, box)
        s.fait(partage_pas.debut, s)                    # tout de suite : un geste fait juste après s'annule encore
    except Exception:
        s.finit()
        raise
    _allume()
    redessine()
    return s


def entre(nom, code):
    s = Session(nom, False)
    s.rejoint(code)                                     # lève Illisible avant de rien changer
    _session[0], dernier[0] = s, ""
    _allume()
    redessine()
    return s


def arrete(dit=""):
    if _session[0] is not None:
        _session[0].finit(dit)


def unregister():
    arrete()


