"""La conversation avec l'IA : ce qu'on lui écrit part à côté, ce qu'elle demande de faire se fait dans le fil principal, une action à la fois, chacune avec son étape d'annulation.
Elle reste en mémoire seulement : ni dans le projet, ni sur le disque. Un autre projet ouvert la termine."""
import os
import time
import bpy
from . import agent_medias, agent_outils as O, agent_services as A, agent_web as W, reperes

PAS = 40                                                # tours d'affilée sans que la personne n'écrive : au-delà, on lui demande
PERTE = {"coupe": "La réponse était trop longue, elle est coupée. Demander la suite, ou une chose à la fois", "plein": "La conversation est devenue trop longue pour ce modèle : en commencer une nouvelle",
         "refus": "Le service a refusé de répondre à cette demande", "vide": "L'IA n'a rien répondu", "illisible": "La réponse du service est illisible"}
F = {}


def neuf():
    """Une conversation vide"""
    arrete()
    F.update(fil=[], vu=[], joints=[], travail=None, appels=[], rend=[], tours=0, etat="", mal="", pret=None)
    O.PLACE.clear()


# ---------------------------------------------------------------- l'état
def occupe():
    return bool(F.get("etat"))


def peut_reprendre():
    """La dernière demande est restée sans réponse : la renvoyer telle quelle"""
    return not occupe() and bool(F["fil"]) and F["fil"][-1]["qui"] != "ia" and bool(F["mal"])


def redessine():
    wm = bpy.context.window_manager
    for a in (a for w in wm.windows for a in w.screen.areas if a.type == "NLA_EDITOR"):
        a.tag_redraw()


def montre(qui, texte, **k):
    F["vu"].append({"qui": qui, "texte": texte, **k})


# ---------------------------------------------------------------- écrire à l'IA
def joint(chemin):
    """Joint un fichier au prochain message"""
    j = agent_medias.joint(chemin)
    n, k = j["nom"], 2
    while O.PLACE.get(j["nom"], chemin) != chemin:      # deux fichiers du même nom, pris dans deux dossiers
        r, e = os.path.splitext(n)
        j["nom"], k = f"{r} {k}{e}", k + 1
    if any(q["nom"] == j["nom"] for q in F["joints"]):
        return j
    O.PLACE[j["nom"]] = chemin
    F["joints"].append(j)
    return j


def joint_vue(nom, vue):
    """Joint une image de la compo, déjà rendue. Elle n'a pas de fichier : elle ne devient pas un calque"""
    F["joints"] = [j for j in F["joints"] if j["nom"] != nom] + [{"nom": nom, "chemin": "", "film": False, "vues": [("", vue)]}]


def enleve(k):
    if 0 <= k < len(F["joints"]):
        j = F["joints"].pop(k)
        if not any(j["nom"] == n for q in F["vu"] for n, _film in q.get("noms", ())):
            O.PLACE.pop(j["nom"], None)


def ecrit(texte):
    """Envoie un message et ce qui y est joint"""
    J = F["joints"]
    F["fil"].append({"qui": "moi", "texte": (texte or "Regarde ce que j'ai joint.") + agent_medias.legende(J), "images": [q for j in J for _t, q in j["vues"]]})
    montre("moi", texte, noms=[(j["nom"], j["film"]) for j in J])
    F.update(joints=[], tours=0)
    demande()


def reprend():
    F["tours"] = 0
    demande()


def demande():
    """Demande la suite à l'IA. Le fil part tel qu'il est : à côté, il ne bouge plus"""
    if F["pret"] is None:                               # la consigne et les outils ne changent pas en cours de conversation
        F["pret"] = O.lu()
    F.update(etat="attend", mal="", tours=F["tours"] + 1)
    F["travail"] = W.Travail(W.service(), W.suite(*F["pret"], list(F["fil"])))
    if not bpy.app.timers.is_registered(tourne):
        bpy.app.timers.register(tourne, first_interval=.1)
    redessine()


def arrete():
    """Tout de suite, même au milieu d'une réponse ou d'une suite d'actions"""
    if not F.get("etat"):
        return
    if F["travail"]:
        F["travail"].stop = True
    if F["appels"] or F["rend"]:                        # chaque action demandée attend une réponse, même celles qui n'ont pas eu lieu
        F["rend"] += [_rendu(a, "Pas fait : la personne a arrêté", [], True) for a in F["appels"]]
        _ferme()
    F.update(etat="", travail=None, appels=[], rend=[])
    montre("avis", "Arrêté")
    redessine()


# ---------------------------------------------------------------- la suite
def _rendu(a, texte, vues, rate):
    return {"id": a["id"], "nom": a["nom"], "texte": A.propre(texte, os.path.expanduser("~")), "images": vues, "rate": rate}


def _ferme():
    F["fil"].append({"qui": "outils", "rend": F["rend"], "par": F["fil"][-1].get("par")})
    F["rend"] = []


def _finit(mal=""):
    F.update(etat="", travail=None, mal=mal)


def _pris():
    """La personne a-t-elle un geste en cours, un texte ouvert, un rendu ? L'agent attend"""
    return reperes.gesture() or bpy.context.mode != "OBJECT" or bpy.app.is_job_running("RENDER")


def _recoit(t):
    if t.mal:
        return _finit(t.mal)
    tour, fin = t.out
    if tour:
        F["fil"].append(tour)
        if tour["texte"].strip():
            montre("ia", tour["texte"].strip())
        if tour["appels"]:
            F.update(etat="fait", travail=None, appels=list(tour["appels"]), rend=[])
            return None
    return _finit(PERTE.get(fin, ""))


def _agit():
    """Une action. Son étape d'annulation porte son nom"""
    a = F["appels"].pop(0)
    quoi, t = O.dit(a["nom"], a["args"]), time.time()
    texte, vues, rate = O.lance(a["nom"], a["args"])
    if a["nom"] not in O.LIRE:
        bpy.ops.ed.undo_push(message="Agent : " + quoi)
    if not F["etat"]:                                   # arrêté, ou un autre projet, pendant l'action
        return
    F["rend"].append(_rendu(a, texte, vues, rate))
    montre("fait", quoi, rate=rate, lit=a["nom"] in O.LIRE, duree=time.time() - t)
    if F["appels"]:
        return
    _ferme()
    if F["tours"] >= PAS:
        montre("avis", f"L'agent a fait {PAS} tours d'affilée")
        _finit("Lui dire de continuer ?")
    else:
        demande()


def tourne():
    if not F.get("etat"):
        return None
    w = bpy.context.window_manager.windows
    with bpy.context.temp_override(window=w[0]) if w else bpy.context.temp_override():
        if F["etat"] == "attend":
            if F["travail"].occupe:
                redessine()                             # le temps qui passe se voit
                return .25
            _recoit(F["travail"])
        elif _pris():
            F["pause"] = True
            redessine()
            return .5
        else:
            F["pause"] = False
            _agit()
        redessine()
    return .05 if F["etat"] else None


@bpy.app.handlers.persistent
def _autre_projet(*_a):
    neuf()


def register():
    neuf()
    bpy.app.handlers.load_pre.append(_autre_projet)


def unregister():
    neuf()
    if _autre_projet in bpy.app.handlers.load_pre:
        bpy.app.handlers.load_pre.remove(_autre_projet)
    if bpy.app.timers.is_registered(tourne):
        bpy.app.timers.unregister(tourne)


neuf()
