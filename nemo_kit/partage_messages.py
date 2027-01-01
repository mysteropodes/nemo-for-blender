"""Travailler à plusieurs : ce que se disent les machines, et ce qu'on fait de chaque message. L'hôte vérifie, range et redit aux autres ; un invité n'écoute que l'hôte.
Celui qui n'a que le code pour commenter ne peut rien changer d'autre : l'hôte regarde son rôle à chaque message."""
import os
import re
import time
import bpy
from . import partage_adresses, partage_avis, partage_bac, partage_bac_sur, partage_bilan, partage_colis as colis, partage_empreinte as E, partage_entree, partage_etat, partage_fil, partage_sur, remarques, remarques_compo
from .partage_medias import tout_en_voyage
from .reperes import T, backstage, gesture, in_comp

PROTOCOLE = 2                                           # 2 : le bac à sable du mode Edit voyage aussi
TEINTES = ("3F6BF5", "E5484D", "2FA36B", "E08A1E", "8E5BE8", "D6409F", "1597A5", "8A6D3B")
COMMENTE = {"salut", "cle", "media", "rem", "ici", "redis"}
RECUS = {(True, "commenter"): COMMENTE, (True, "modifier"): COMMENTE | {"lot", "neuve", "sans", "bac", "vif", "fichier"},      # {(chez l'hôte, rôle de l'autre): ce qu'il a le droit de dire}
         (False, "modifier"): {"bienvenue", "porte", "bilan", "non", "gens", "ok", "lot", "neuve", "sans", "bac", "vif", "media", "fichier", "rem", "ici"}}
RECUS[False, "commenter"] = RECUS[False, "modifier"]    # chez un invité, le rôle est le sien : il écoute l'hôte dans les deux cas
LOT, COMPO = 2 ** 29, 2 ** 31                           # octets au plus, une fois ouverts : des calques, un projet
IMAGE = 1048574
PROJETS = 3                                             # envois du projet entier à la fois : chacun en garde une copie en mémoire
REDITE, REPOS = 4.0, 10                                 # secondes entre deux compos redites à une même personne ; une seconde de travail pour quelqu'un laisse ensuite dix secondes à Blender
NUMERO = re.compile(r"[0-9a-f]{12}")


def _sain(m):
    """Un nombre infini, ou qui n'en est pas un, ne serait jamais égal à lui-même : il repartirait sans fin"""
    pile = [m]
    while pile:
        v = pile.pop()
        if isinstance(v, dict):
            pile += v.values()
        elif isinstance(v, list):
            pile += v
        elif isinstance(v, float) and not abs(v) < 1e30 or isinstance(v, int) and abs(v) > 2 ** 62:
            raise ValueError("nombre refusé")


def recoit(s, n, m, b, droit):
    """Un message vient d'arriver par la liaison n. droit : prouvé par la clé de la liaison, jamais par ce que dit le message"""
    t = m.get("t")
    if t not in RECUS[s.hote, droit]:
        raise ValueError("ce code ne permet que de commenter" if s.hote and droit == "commenter" else "message inconnu")
    if s.hote and n not in s.gens and t not in ("salut", "cle"):
        raise ValueError("pas encore présenté")
    _sain(m)
    if t in {"lot", "neuve", "sans", "bac", "ok", "bienvenue", "bilan", "rem"}:
        if t == "bienvenue" and s.etat is not None:
            raise ValueError("déjà arrivé")
        if t not in {"bienvenue", "bac"} and not NUMERO.fullmatch(m["c"]):
            raise ValueError("numéro refusé")
        if t in {"lot", "neuve", "sans", "bilan"}:
            m = propre(m)                               # tout de suite : la file ne garde que des messages bien formés
        elif t == "bac":
            m = partage_bac_sur.propre(m)
        elif t == "rem":
            m = partage_avis.recu(s, n, m, droit)
            if m is None:
                return
        if len(s.attente) >= 5000 and sum(q[0] == n for q in s.attente) >= 5000:       # celui qui dépasse, pas celui qui parle après lui
            raise ValueError("trop de retard")
        s.attente.append((n, m, b, droit))              # touche au projet : quand personne ne tient rien
        return
    f = SUITE.get(t)
    if f is not None:
        f(s, n, m, b, droit) if t == "salut" else f(s, n, m, b)


# ---------------------------------------------------------------- arriver
def un_nom(v):
    return partage_entree.lisible(remarques._mots(v, 40).replace("\n", " ")) or "Invité"


def _salut(s, n, m, _b, droit):
    if n in s.gens or n in s.saluent:
        raise ValueError("déjà présenté")
    if m["protocole"] != PROTOCOLE or list(m["blender"]) != list(bpy.app.version[:2]):
        s.fil.envoie(n, {"t": "non", "r": "version", "blender": list(bpy.app.version[:2])})
        return
    partage_entree.frappe(s, n, m, un_nom(m["nom"]), droit)


def accueille(s):
    """Une arrivée à la fois : le projet entier s'enregistre pour chacune"""
    t = time.monotonic()
    if not s.arrivees or s.prepare is not None and not s.prepare.pret or t < s.arrivee_apres or s.fil.projets() >= PROJETS:
        return
    n, nom, droit = s.arrivees.pop(0)
    try:
        _accueil(s, n, {"nom": nom}, droit)
    except Exception as e:                              # disque plein, projet qui ne s'enregistre pas : il n'attend pas pour rien
        s.panne(e)
        s.fil.renvoie(n)
    s.arrivee_apres = time.monotonic() + min(60, (time.monotonic() - t) * REPOS)


def _accueil(s, n, m, droit):
    """Envoie tout le projet à celui qui arrive, sans enregistrer celui d'ici"""
    s.saluent.discard(n)
    if n not in s.fil.tous():
        return
    L, chemins = s.medias.liste()
    p = os.path.join(s.dossier, f"projet_{n}.blend")
    with tout_en_voyage(chemins):
        bpy.ops.wm.save_as_mainfile(filepath=p, copy=True, compress=False, relative_remap=False, check_existing=False)
    partage_adresses.efface(p, s.dossier)

    def serre():                                        # le plus long se fait à côté : Blender garde la main
        try:
            return colis.serre(p)
        finally:
            os.remove(p)
    pris = {g["teinte"] for g in s.gens.values()}
    s.gens[n] = {"nom": m["nom"], "teinte": next((t for t in TEINTES if t not in pris), TEINTES[n % len(TEINTES)]), "role": droit}
    s.fil.admet(n, partage_fil.FICHIER if droit == "modifier" else 0)
    s.dit = f"{s.gens[n]['nom']} est arrivé"
    s.prepare = partage_fil.Attente(serre)
    s.fil.envoie(n, {"t": "bienvenue", "toi": n, "v": s.etat.versions(), "medias": L, "passe": partage_entree.passe(s, n), "rendu": s.rendu, "nom": os.path.basename(bpy.data.filepath) or "Projet.blend"}, s.prepare)
    dit_gens(s)


def _bienvenue(s, _n, m, b):
    """Ouvre le projet reçu : vérifié avant, nettoyé juste après, sans jamais lancer ses scripts"""
    nom = re.sub(r'[\x00-\x1f<>:"/\\|?*%]', "_", str(m["nom"]))[:80].removesuffix(".blend").strip(". ") or "Projet"
    p = os.path.join(s.dossier, nom + ".blend")
    q = os.path.join(s.dossier, "arrivee.blend")
    colis.desserre(b, q, COMPO)
    s.moi, s.rendu = int(m["toi"]), _mots(m.get("rendu", ""))[:20]
    partage_entree.retient(s, m.get("passe"))
    garde = os.path.join(s.dossier, "Avant de rejoindre.blend") if bpy.data.is_dirty and not bpy.app.background else ""

    def desarme():
        L = partage_sur.tout()
        s.medias.pose(L)
        s.refuses = partage_sur.nettoie(L, s.medias)
        partage_bac_sur.desarme(L, True)
        s.medias.polices()

    def ouvre():
        if garde:                                       # il a encore travaillé chez lui pendant que le projet arrivait
            bpy.ops.wm.save_as_mainfile(filepath=garde, copy=True)
        s.manque += s.medias.annonce(m["medias"])       # avant : une police attendue se reconnaît à ce qu'il a annoncé
        with partage_sur.muet(True) as reprend:         # rien du kit ne lit ce projet avant qu'il soit nettoyé
            try:
                partage_sur.ouvre(q, desarme)
                bpy.ops.wm.save_as_mainfile(filepath=p, check_existing=False)       # sur le disque aussi, il n'y a que le projet nettoyé
            except Exception as e:                      # à moitié nettoyé, il ne reste pas ouvert
                bpy.ops.wm.read_homefile(use_empty=True)
                raise partage_sur.Refuse("le projet reçu n'a pas pu être vérifié") from e
            finally:
                os.remove(q)
        reprend(p)
        s.etat = partage_etat.Etat(s.moi, s.medias)
        s.etat.note()
        s.etat.reprend(m["v"])
        partage_bac.note(s)
        c = next((c for c in bpy.data.scenes if in_comp(c) and not backstage(c)), None)
        for w in bpy.context.window_manager.windows:
            if c is not None and (backstage(w.scene) or not in_comp(w.scene)):
                w.scene = c
    s.fait(ouvre)
    s.annonces |= {q["id"] for q in m["medias"]}
    _suivant(s)
    s.dit = "Votre projet d'avant est gardé dans le dossier du partage" if garde else ""
    T().refresh_visibility(bpy.context.scene)
    T().redraw()


def _non(s, _n, m, _b):
    if m.get("r") == "pleine":
        return s.finit("Trop de personnes attendent déjà d'entrer. Réessayez dans quelques minutes.")
    v = ".".join(str(int(x)) for x in m.get("blender", ())[:2])
    s.finit(f"Celui qui partage utilise Blender {v} : il faut la même version de Blender et de Nemo Kit des deux côtés.")


def dit_gens(s):
    for n in s.fil.tous():
        if n in s.gens:
            s.fil.envoie(n, {"t": "gens", "L": {str(k): v for k, v in s.gens.items()}})


def _gens(s, _n, m, _b):
    if not s.hote:
        s.gens = {int(k): {"nom": un_nom(v["nom"]), "teinte": v["teinte"] if re.fullmatch(r"[0-9A-F]{6}", v["teinte"]) else "3F6BF5", "role": str(v["role"])} for k, v in list(m["L"].items())[:partage_fil.INVITES + 1]}
        s.ici = {k: v for k, v in s.ici.items() if k in s.gens}


# ---------------------------------------------------------------- le projet
def projet(s, n, m, b, droit):
    """Un message qui touche au projet, quand le moment est bon"""
    if s.hote and n not in s.gens and m["t"] != "rem" and droit != "modifier":
        return None
    try:
        if m["t"] == "bienvenue":
            return _bienvenue(s, n, m, b)
        if m["t"] == "bilan":
            return partage_bilan.compare(s, m)
        if m["t"] == "bac":
            if m.get("medias"):
                demande(s, m["medias"])
            return partage_bac.recoit(s, n, m) if s.bac is not None else None
        if m["t"] == "ok":
            s.envois = max(0, s.envois - 1)
            if m.get("plein"):
                s.dit = "Votre dernier changement n'est pas arrivé chez l'autre : disque plein, ou fichier trop gros"
            if m.get("refus"):
                s.dit = "Votre commentaire n'a pas été pris chez l'autre : il y en a déjà trop pendant ce partage"
            c = s.etat.compos.get(m["c"])
            for u, v in m["v"].items() if c else ():
                if u in c.fiches:
                    c.fiches[u].version = int(v)
            return None
        if m["t"] == "rem":
            return partage_avis.range_(s, n, m, droit)
        if m.get("medias"):
            demande(s, m["medias"])
        chemin = s.deballe(b) if b else None
    except (OSError, partage_sur.TropGros) as e:        # disque plein, ou un envoi démesuré : personne n'est renvoyé pour ça
        if m["t"] == "bienvenue":
            return s.finit(f"Projet refusé : {e}")
        s.panne(e)
        return s.envoie({"t": "ok", "c": m["c"], "v": {}, "plein": True}, a=n) if s.hote else _demande_tout(s, m["c"])
    except Exception as e:
        if m["t"] == "bienvenue":
            s.finit(f"Projet refusé : {e}")
        else:
            s.refuse(n, e)
        return None
    try:
        _pose(s, n, m, b, chemin)
    except partage_sur.Refuse as e:
        s.refuse(n, e)
    except Exception as e:                              # la faute est peut-être d'ici : personne n'est renvoyé, on repart de l'état de l'hôte
        s.panne(e)
        try:
            _redis(s, n, m, None) if s.hote else _demande_tout(s, m["c"])
        except Exception as e:                          # elle non plus ne va pas : la prochaine modification réessaiera
            s.panne(e)
    return None


def _demande_tout(s, c):
    """La compo n'est plus sûrement la même ici : l'hôte la redit en entier, au plus une fois toutes les cinq secondes"""
    t = time.monotonic()
    if t - s.redites.get(c, -9) > 5:
        s.redites[c] = t
        s.envoie({"t": "redis", "c": c, "neuve": c not in colis.compos()})


def _redis(s, n, m, _b):
    """Quelqu'un n'est plus sûr d'une compo : noté, et redit quand il aura lu ce qui est déjà parti vers lui"""
    if s.hote and m["c"] in s.etat.compos:
        U = [str(u) for u in m["U"][:1000] if NUMERO.fullmatch(str(u))] if "U" in m else None       # ces calques seulement
        s.a_redire[n, m["c"]] = bool(m.get("neuve")) or (U if (n, m["c"]) not in s.a_redire else False)


def redit(s):
    """Une compo à la fois, et pas plus d'une toutes les quatre secondes par personne : chacune s'écrit en entier. Plus c'est long, plus Blender se repose ensuite"""
    if time.monotonic() < s.redit_apres:
        return
    for n, c in list(s.a_redire):
        if n not in s.gens or c not in s.etat.compos:
            del s.a_redire[n, c]
        elif not s.fil.retard(n) and time.monotonic() - s.redites.get(n, -9) > REDITE:
            t = time.monotonic()
            _redit(s, n, {"c": c, "neuve": s.a_redire.pop((n, c))})
            s.redites[n] = time.monotonic()
            s.redit_apres = s.redites[n] + min(60, (s.redites[n] - t) * REPOS)
            return


def _redit(s, n, m):
    q = colis.compos().get(m["c"])
    if q is None:
        return
    if not s.flotte():                                  # rien ne part en ce moment : on y reviendra
        s.a_redire.setdefault((n, m["c"]), m["neuve"])
        return
    if m["neuve"] is True:
        r = {"t": "neuve", "c": m["c"], "noms": {u: o.name for u, o in E.suivis(q).items()}}
        _repond(s, n, r, (q,))
    else:
        _rend(s, n, m["c"], m["neuve"] or list(E.suivis(q)))


def _pose(s, n, m, b, chemin):
    if s.etat is None:
        return
    auteur = n if s.hote else m["de"]
    garde, c = s.range(m, b), s.etat.compos.get(m["c"])
    avant = {"arbre": c.auteur_arbre, "reg": c.auteur_reglages} if c else {}
    v, rendre = s.fait(s.etat.recoit, m, chemin, garde, auteur, s.gens.get(n, {}).get("nom", "un invité"))
    if not s.hote:
        return
    s.envoie({"t": "ok", "c": m["c"], "v": v}, a=n)
    q = {**m, "de": n, "v": v}
    if m["t"] == "lot":
        q["noms"], q["val"] = ({u: x for u, x in m[k].items() if u in v} for k in ("noms", "val"))
        q["retire"] = [u for u in m["retire"] if u not in rendre]
        if "arbre" in m and m["c"] in colis.compos():   # tel qu'il est ici, avec ce que lui n'avait pas encore
            q["arbre"] = colis.feuille(colis.compos()[m["c"]])
    s.envoie(q, b if m["t"] == "neuve" or q.get("noms") else b"", sauf=n)
    r = {k: q[k] for k in avant if k in q and k in m and (avant[k] != n or q[k] != m[k])}
    if r:                                               # quelqu'un d'autre l'avait changé avant : dans quel ordre l'a-t-il vu ? Le dernier mot lui est redit, sous son nom pour qu'il puisse l'annuler
        s.envoie({"t": "lot", "c": m["c"], "de": n, "v": {}, "noms": {}, "val": {}, "retire": [], **r}, a=n)
    if rendre:                                          # il avait travaillé sur une version dépassée : on lui rend celle de tous
        _rend(s, n, m["c"], rendre)


def _rend(s, n, c, U):
    q, F = colis.compos().get(c), s.etat.compos[c].fiches
    S = E.suivis(q)
    L = [S[u] for u in U if u in S]
    if L:
        r = {"t": "lot", "c": c, "v": {u: F[u].version for u in U if u in S}, "noms": {o[E.PART]: o.name for o in L}, "val": {}, "retire": [], "arbre": colis.feuille(q)}
        _repond(s, n, r, L)


def _repond(s, n, r, blocs):
    """Si ça ne peut pas partir, la faute est d'ici : personne n'est renvoyé"""
    try:
        if not s.part(r, blocs, n):
            s.envoie({"t": "ok", "c": r["c"], "v": {}, "plein": True}, a=n)
    except Exception as e:
        s.panne(e)


def _nombre(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool) and abs(v) < 1e30


def _valeurs(q):
    """Des nombres, et rien d'autre"""
    return {"m": {str(k): [float(x) for x in v[:4] if _nombre(x)] for k, v in q["m"].items()}, "d": [float(x) for x in q["d"][:2] if _nombre(x)], "n": {str(k): x for k, x in q["n"].items() if _nombre(x)}}


def _mots(v):
    return remarques._mots(v, 200)


def _rangement(L, prof=0):
    if prof > 60:
        raise ValueError("rangement refusé")
    return [[str(n[0])] if len(n) == 1 else [str(n[0]), _mots(n[1]), n[2], _rangement(n[3], prof + 1)] for n in L]


def propre(m):
    """Le message dans la forme attendue ; lève une erreur sinon"""
    out = {"t": m["t"], "c": m["c"], "de": int(m.get("de", 0)), "v": {str(u): int(v) for u, v in m.get("v", {}).items()}}
    if "medias" in m:
        out["medias"] = m["medias"]
    if m["t"] in {"lot", "neuve", "bilan"}:
        out["noms"] = {str(u): _mots(n) or "Calque" for u, n in m.get("noms", {}).items()}
    if "arbre" in m:
        out["arbre"] = _rangement(m["arbre"])
    if m["t"] == "bilan":
        out.update(place={str(u): str(h) for u, h in m["place"].items()}, de_reg=int(m["de_reg"]))
    if m["t"] == "lot":
        out.update(val={str(u): _valeurs(q) for u, q in m.get("val", {}).items()}, retire=[str(u) for u in m.get("retire", ())],
                   rv={str(u): int(v) for u, v in m.get("rv", {}).items()})
        for u in (*out["noms"], *out["val"]):
            if not NUMERO.fullmatch(u):
                raise ValueError("numéro refusé")
    if m["t"] in {"lot", "bilan"}:
        if "reg" in m:
            r = m["reg"]
            out["reg"] = {**r, "nom": _mots(r["nom"]) or "Compo", "marqueurs": [[_mots(a), max(-IMAGE, min(IMAGE, int(f)))] for a, f in r["marqueurs"][:5000]], "duree": [max(0, min(IMAGE, int(f))) for f in r["duree"][:2]]}
    return out


# ---------------------------------------------------------------- les fichiers
def demande(s, L):
    s.manque += s.medias.annonce(L)
    _suivant(s)


def _suivant(s):
    """Un fichier à la fois : les calques et les souris passent entre deux"""
    if s.cours is None and s.manque:
        qui = {n for n in s.fil.tous() if not s.hote or n in s.gens and s.gens[n]["role"] == "modifier"}
        if not qui:                                     # celui qui les avait est parti : s'il revient, il les annoncera sous d'autres numéros
            s.medias.trop += [nom for _i, nom in s.manque]
            s.manque = []
            return _servis(s)
        s.cours, s.demande_a = s.manque.pop(0), qui
        for n in qui:
            s.fil.envoie(n, {"t": "media", "id": s.cours[0], "nom": s.cours[1]})
    return None


def _media(s, n, m, _b):
    """Quelqu'un demande un fichier : seulement parmi ceux qui ont été annoncés"""
    i, nom = str(m["id"]), str(m["nom"])
    if s.hote and s.fil.retard(n) + sum(k == n for k, _q in s.demandes) > 200:
        raise ValueError("trop de demandes")
    _donne(s, n, i, nom)


def _donne(s, n, i, nom):
    try:
        b = s.medias.ouvre(i, nom)
    except (OSError, ValueError) as e:                  # là, mais illisible : pour l'autre, c'est pareil
        s.panne(e)
        b = None
    if b is not None:
        s.fil.envoie(n, {"t": "fichier", "id": i, "nom": nom}, b)
    elif s.hote and nom in s.medias.fichiers.get(i, {}):
        if s.cours == (i, nom) or (i, nom) in s.manque:
            if (n, (i, nom)) not in s.demandes:
                s.demandes.append((n, (i, nom)))        # l'hôte l'attend lui-même d'un autre
        else:
            s.fil.envoie(n, {"t": "fichier", "id": i, "nom": nom})
    else:
        s.fil.envoie(n, {"t": "fichier", "id": i, "nom": nom})       # sans fichier : je ne l'ai pas


def parti(s, n):
    """Quelqu'un à qui on demandait un fichier n'est plus là, ou ne l'a pas"""
    s.demande_a.discard(n)
    if s.cours is not None and not s.demande_a:
        s.medias.trop.append(s.cours[1])
        s.cours = None
        _suivant(s)                                     # d'abord : ce qui vient ensuite est encore attendu
        _servis(s)


def _servis(s):
    attendus, s.demandes = s.demandes, []
    for k, q in attendus:
        _donne(s, k, *q)


def _fichier(s, n, m, b):
    if s.cours != (m["id"], m["nom"]):
        return None                                     # pas demandé
    if b is None:
        return parti(s, n)
    s.cours = None
    try:
        if s.medias.garde(m["id"], m["nom"], b):
            s.fait(s.medias.arrive, m["id"])
    except OSError as e:                                # disque plein : les suivants sont peut-être plus petits
        s.medias.trop.append(m["nom"])
        s.panne(e)
    finally:
        _suivant(s)
        _servis(s)
    return None


# ---------------------------------------------------------------- commentaires, souris, gestes en cours
def _ici(s, n, m, _b):
    qui = n if s.hote else int(m["n"])
    p = m.get("p")
    s.ici[qui] = {"c": str(m["c"])[:12], "f": max(-IMAGE, min(IMAGE, int(m["f"]))), "p": [max(-4.0, min(5.0, float(x))) for x in p[:2]] if p and len(p) > 1 else None, "s": [str(u)[:12] for u in m["s"][:200]], "b": partage_bac_sur.main(m.get("b"))}
    if not s.hote or s.gens.get(n, {}).get("role") == "modifier":
        partage_bac.suit(s, s.ici[qui]["b"])
    elif s.ici[qui]["b"]:                               # il ne fait que commenter : il montre, et ne bouge rien
        s.ici[qui]["b"]["g"] = []
    if s.hote:
        s.vite({"t": "ici", "n": n, **s.ici[qui]}, ("ici", n), n)
    if s.suit == qui:
        suivre(s)


def suivre(s):
    """Va là où est la personne suivie"""
    q = s.ici.get(s.suit)
    k = colis.compos().get(q["c"]) if q else None
    if k is None or gesture():
        return
    w = bpy.context.window or bpy.context.window_manager.windows[0]
    if w.scene != k:
        w.scene = k
    if k.frame_current != q["f"]:
        k.frame_set(q["f"])


BAC = [None]                                            # où l'on est dans le bac à sable, donné par l'interface
REGARDE = []                                            # donné par l'interface : relire la souris pendant un geste, vérifier les ronds des personnes


def dit_ici(s):
    """Où l'on est, ce qu'on tient, et ce qu'on est en train de bouger"""
    for f in REGARDE:
        f()
    c = bpy.context
    k = c.scene
    u = k.get(E.PART) if k is not None else None
    if u is None:
        return
    L = [o for o in c.view_layer.objects.selected if o is not None and E.PART in o and not E.reflet(o)][:200]
    b = BAC[0]() if BAC[0] else None
    if b and s.bac is not None:
        s.bac.tenus.update(i for i, _x, _y in b["g"])
    q = {"t": "ici", "c": u, "f": k.frame_current, "p": None if b else s.souris, "b": b, "s": [o[E.PART] for o in L]}
    if q != s.vu:
        s.vu = q
        s.vite({**q, "n": s.moi}, ("ici", s.moi))
    if not gesture() or c.screen.is_animation_playing or s.depart_a != (u, k.frame_current):
        s.depart, s.depart_a, s.valeurs = {}, (u, k.frame_current), {}
    if L and s.role == "modifier" and gesture() and c.mode == "OBJECT" and not c.screen.is_animation_playing:
        V = {o[E.PART]: colis.valeurs(o) for o in L[:40]}       # tourner la vue, choisir au cadre : un geste aussi, qui ne bouge aucun calque
        V = {i: v for i, v in V.items() if s.depart.setdefault(i, v) != v or (u, i) in s.vifs}
        if V != s.valeurs:
            s.valeurs = V
            s.vifs |= {(u, i) for i in V}
            s.vite({"t": "vif", "c": u, "val": V}, ("vif", s.moi))


def pose_vifs(s):
    """Le geste est fini : la place où il a laissé les calques se redit toujours. Abandonné, il les a remis comme avant ici, mais les autres les ont vus bouger"""
    ici = colis.locaux()
    for c, u in s.vifs:
        f = s.etat.compos[c].fiches.get(u) if c in s.etat.compos else None
        if f is not None and u in ici:
            f.tout, f.calme = "", 0.0
            s.etat.sales |= {ici[u].session_uid}
    s.vifs.clear()
    s.valeurs = {}


def _vif(s, n, m, _b):
    q = colis.compos().get(m["c"])
    if q is None or s.etat is None:
        return
    V = {str(u): _valeurs(v) for u, v in m["val"].items()}
    S, tenus = E.suivis(q), {o.get(E.PART) for o in bpy.context.view_layer.objects.selected} if gesture() else ()
    c = s.etat.compos.get(m["c"])
    for u, v in V.items():
        if u in S and u not in tenus and c and u in c.fiches:
            su = not c.fiches[u].tard and E.calque(S[u])[1] == c.fiches[u].tout      # sinon un changement d'ici attend encore de partir : il ne passe pas pour déjà dit
            colis.ecrit(S[u], v)
            if su:
                c.fiches[u].tout = E.calque(S[u])[1]
    if s.hote:
        s.vite({"t": "vif", "n": n, "c": m["c"], "val": V}, ("vif", n), n)


SUITE = {"salut": _salut, "cle": partage_entree.montre, "porte": partage_entree.repond, "non": _non, "gens": _gens, "media": _media, "fichier": _fichier, "ici": _ici, "vif": _vif, "redis": _redis}
