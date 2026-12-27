"""La session ouverte sur Kitsu et ce qu'on en a lu : projets, plans, états. Le réseau tourne dans un fil à part, Blender n'attend jamais.
Tout est en mémoire : rien de la session ne va dans le projet ni dans les préférences. Aucun fil ne touche à Blender, c'est un minuteur qui rapporte ses réponses."""
import os
import shutil
import tempfile
import threading
import bpy
from . import kitsu_api, kitsu_lu, kitsu_plan, remarques_compo, renders, updates
from .kitsu_api import Refus

VIDE = {"serveur": None, "mot": False, "projets": [], "projet": "", "taches": [], "etats": [], "genres": {}, "gens": {}}
S = dict(VIDE)                                          # mot : ce serveur est trop ancien pour le navigateur, il faut un mot de passe
J = {"fil": None, "dit": "", "rate": "", "part": None, "rendu": None, "suite": None, "porte": None}     # le travail en cours, et ce qu'on en dit


# Ce que demande un export direct : la compo entière, en MP4, à sa taille
class _Choix:
    kind, span, quality, size = "MP4", "COMP", "HIGH", "100"


def prefs():
    return bpy.context.preferences.addons[__package__].preferences


def ouvert():
    return S["serveur"] is not None and bool(S["serveur"].cle)


def pris():
    return J["fil"] is not None or J["rendu"] is not None


def dit(texte="", rate=""):
    J["dit"], J["rate"], J["part"] = texte, rate, None
    updates._redraw()


def oublie():
    S.update({k: type(v)(v) if isinstance(v, (list, dict)) else v for k, v in VIDE.items()})


# ---------------------------------------------------------------- un travail à la fois, hors de Blender
def lance(texte, travail, suite):
    """travail() dans un fil, sans toucher à Blender ; suite(sa réponse) dans Blender"""
    if pris():
        return False
    sac = {}

    def fait():
        try:
            sac["ok"] = travail()
        except Refus as e:
            sac["non"], sac["code"] = str(e), e.code
        except Exception as e:                          # une réponse d'une forme inattendue ne laisse pas le volet bloqué
            sac["non"], sac["code"] = f"Réponse inattendue du serveur ({type(e).__name__})", 0
    dit(texte)
    J["suite"] = (sac, suite)
    J["fil"] = threading.Thread(target=fait, name="nemo-kit-kitsu", daemon=True)
    J["fil"].start()
    bpy.app.timers.register(_poll, first_interval=.1, persistent=True)
    return True


def _poll():
    if J["fil"] is None:
        return None
    if J["fil"].is_alive():
        if J["part"] is not None:
            updates._tag()
        return .2
    (sac, suite), J["fil"], J["suite"], J["porte"] = J["suite"], None, None, None
    if "non" in sac:
        if sac["code"] == 401:
            oublie()
        dit(rate=sac["non"])
    else:
        dit()
        suite(sac["ok"])
    return None


# ---------------------------------------------------------------- entrer, sortir
def connecte(ouvre):
    """Demande au serveur s'il sait passer par le navigateur, puis y ouvre sa page. ouvre(adresse) : ce qui montre la page"""
    s = kitsu_api.Serveur(kitsu_api.adresse(prefs().kitsu_serveur))

    def suite(oui):
        if not oui:
            S["mot"] = True
            dit("Ce serveur demande un mail et un mot de passe")
            return
        p = kitsu_api.Porte(s)
        if lance("Réponds dans le navigateur, puis reviens ici", p.attend, _dedans):
            J["porte"] = p
            ouvre(p.page())
    S["mot"] = False
    return lance("Je cherche le serveur…", s.par_navigateur, suite)


def renonce():
    if J["porte"]:
        J["porte"].ferme = True


def par_mot(mail, mot, double):
    s = kitsu_api.Serveur(kitsu_api.adresse(prefs().kitsu_serveur))
    return lance("Connexion…", lambda: s.mot_de_passe(mail, mot, double), _dedans)


def _dedans(s):
    oublie()
    S["serveur"] = s
    relit()


def sort():
    s = S["serveur"]
    oublie()
    dit()
    if s is not None:
        threading.Thread(target=s.sort, name="nemo-kit-kitsu-sort", daemon=True).start()


# ---------------------------------------------------------------- lire
def relit(projet=""):
    """Les projets, puis les plans de celui qu'on a choisi"""
    s, voulu = S["serveur"], projet or S["projet"] or (kitsu_plan.lien(bpy.context.scene) or {}).get("projet", "")

    def travail():
        P = sorted(s.liste("projects/open"), key=lambda p: (p.get("name") or "").lower())
        ici = voulu if any(p["id"] == voulu for p in P) else P[0]["id"] if P else ""
        try:
            gens = {p["id"]: kitsu_lu.nom(p) for p in s.liste("persons")}
        except Refus as e:                              # certains comptes ne voient pas l'équipe : il manquera des noms, pas des remarques
            if e.code != 403:
                raise
            gens = {}
        return {"projets": P, "projet": ici, "gens": gens, "genres": {t["id"]: t.get("name") or "?" for t in s.liste("task-types")}, "etats": s.liste("task-status"),
                "taches": s.liste("shots/with-tasks", project_id=ici) if ici else []}

    def suite(d):
        S.update(d)
        updates._redraw()
    return lance("Lecture des plans…", travail, suite)


def projet(i=""):
    return next((p for p in S["projets"] if p["id"] == (i or S["projet"])), {})


def taches():
    """Ce que la recherche propose"""
    return kitsu_lu.taches(S["taches"], S["genres"], S["serveur"].qui.get("id", "") if prefs().kitsu_miennes else None)


def plan(i):
    """La tâche et son plan → (tâche, plan, nom), ou None"""
    return next((q for q in kitsu_lu.taches(S["taches"], S["genres"]) if q[0]["id"] == i), None)


def etats():
    return kitsu_lu.etats(S["etats"], S["serveur"].qui.get("role") in {"admin", "manager", "supervisor"}) if ouvert() else []


def retours(scene, apres=""):
    """Lit tout ce qu'on a dit de cette tâche et le range dans la compo"""
    s, l, nom = S["serveur"], kitsu_plan.lien(scene), scene.name
    if not l:
        return False

    def travail():
        t = "tasks/" + l["tache"]
        return s.liste(t + "/comments"), s.liste(t + "/previews")

    def suite(d):
        c = bpy.data.scenes.get(nom)
        if c is None or (kitsu_plan.lien(c) or {}).get("tache") != l["tache"]:
            return
        L = kitsu_lu.remarques(*d, S["gens"], l["cadence"], c.frame_start)
        remarques_compo.remplace(c, "kitsu", L)
        n = len(L)
        dit(apres or ("Aucun retour pour l'instant" if not n else "Un retour" if n == 1 else f"{n} retours"))
    return lance("Lecture des retours…", travail, suite)


# ---------------------------------------------------------------- envoyer
def envoie(context, etat, texte):
    """Rend la compo, puis l'envoie avec son état et son mot. False si le rendu n'a pas pu partir"""
    if pris() or renders._now:
        return False
    sc = context.scene
    l, d = kitsu_plan.lien(sc), tempfile.mkdtemp(prefix="nemo_kit_kitsu_")
    f = os.path.join(d, bpy.path.clean_name(sc.name) or "plan")
    J["rendu"] = {"scene": sc.name, "lien": l, "dossier": d, "fichier": f + ".mp4", "etat": etat, "texte": texte}
    dit("Rendu de la version…")
    if not renders.once(context, _Choix(), f):
        _jette("Le rendu n'a pas pu partir")
        return False
    bpy.app.timers.register(_attend_rendu, first_interval=.3, persistent=True)
    return True


def _jette(rate=""):
    r, J["rendu"] = J["rendu"], None
    shutil.rmtree(r["dossier"], ignore_errors=True)
    if rate:
        dit(rate=rate)


def _attend_rendu():
    r = J["rendu"]
    if r is None:
        return None
    if renders._now:
        return .3
    f = r["fichier"]
    if renders._last["state"] != "DONE" or not os.path.exists(f) or not os.path.getsize(f):
        _jette("Le rendu s'est arrêté : rien n'est parti")
        return None
    if not ouvert():
        _jette("La connexion à Kitsu s'est fermée : rien n'est parti")
        return None
    s = S["serveur"]

    def avance(x):
        J["part"] = x

    def travail():
        try:
            return s.envoie(r["lien"]["tache"], r["etat"], r["texte"], f, avance)
        finally:
            shutil.rmtree(r["dossier"], ignore_errors=True)

    def suite(n):
        bien, sc = f"Version {n} envoyée", bpy.data.scenes.get(r["scene"])
        if sc is None or not retours(sc, bien):
            dit(bien)
    J["rendu"] = None
    if not lance("Envoi de la vidéo…", travail, suite):
        shutil.rmtree(r["dossier"], ignore_errors=True)
    return None


def ferme():
    """L'extension s'éteint : plus de minuteur, plus de clé"""
    renonce()
    for f in (_poll, _attend_rendu):
        if bpy.app.timers.is_registered(f):
            bpy.app.timers.unregister(f)
    if J["rendu"]:
        _jette()
    J.update(fil=None, suite=None, porte=None, dit="", rate="", part=None)
    oublie()
