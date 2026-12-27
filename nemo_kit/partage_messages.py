"""Travailler à plusieurs : ce que se disent les machines, et ce qu'on fait de chaque message. L'hôte vérifie, range et redit aux autres ; un invité n'écoute que l'hôte.
Celui qui n'a que le code pour commenter ne peut rien changer d'autre : l'hôte regarde son rôle à chaque message."""
import json
import os
import re
import time
import bpy
from . import partage_colis as colis, partage_empreinte as E, partage_etat, partage_fil, partage_sur, remarques, remarques_compo
from .partage_medias import en_voyage
from .reperes import T, backstage, gesture, in_comp

PROTOCOLE = 1
TEINTES = ("3F6BF5", "E5484D", "2FA36B", "E08A1E", "8E5BE8", "D6409F", "1597A5", "8A6D3B")
COMMENTE = {"salut", "media", "rem", "ici", "redis"}
RECUS = {(True, "commenter"): COMMENTE, (True, "modifier"): COMMENTE | {"lot", "neuve", "sans", "vif", "fichier"},      # {(chez l'hôte, rôle de l'autre): ce qu'il a le droit de dire}
         (False, "modifier"): {"bienvenue", "non", "gens", "ok", "lot", "neuve", "sans", "vif", "media", "fichier", "rem", "ici"}}
RECUS[False, "commenter"] = RECUS[False, "modifier"]    # chez un invité, le rôle est le sien : il écoute l'hôte dans les deux cas
LOT, COMPO = 2 ** 29, 2 ** 31                           # octets au plus, une fois ouverts : des calques, un projet
IMAGE = 1048574
AVIS, AVIS_TOUS = (200, 2 ** 23), (2000, 2 ** 26)       # commentaires en attente, en nombre et en octets : ceux d'une personne qui ne fait que commenter, et de toutes ensemble
ECRITS, PAQUET = 8 * 2 ** 20, 4 * 2 ** 20                 # octets : tout ce qu'ajoutent pendant un partage ceux qui ne font que commenter ; des commentaires, dans un seul message
ECHO, REDITE = (8 * 2 ** 20, 2 ** 19), 4.0                # ce que leurs commentaires font renvoyer aux autres : octets d'avance, octets par seconde ; secondes entre deux compos redites à une même personne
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
    if s.hote and n not in s.gens and t != "salut":
        raise ValueError("pas encore présenté")
    _sain(m)
    if t in {"lot", "neuve", "sans", "ok", "bienvenue", "rem"}:
        if t == "bienvenue" and s.etat is not None:
            raise ValueError("déjà arrivé")
        if t != "bienvenue" and not NUMERO.fullmatch(m["c"]):
            raise ValueError("numéro refusé")
        if t in {"lot", "neuve", "sans"}:
            m = propre(m)                               # tout de suite : la file ne garde que des messages bien formés
        elif t == "rem":
            m = _avis(s, n, m, droit)
        if len(s.attente) >= 5000 and sum(q[0] == n for q in s.attente) >= 5000:       # celui qui dépasse, pas celui qui parle après lui
            raise ValueError("trop de retard")
        s.attente.append((n, m, b, droit))              # touche au projet : quand personne ne tient rien
        return
    f = SUITE.get(t)
    if f is not None:
        f(s, n, m, b, droit) if t == "salut" else f(s, n, m, b)


def _avis(s, n, m, droit):
    """Des commentaires, dans leur forme et avec le nom de qui parle : il sera peut-être parti quand on les rangera. Leur place en attente est comptée"""
    if not isinstance(m["L"], list):
        raise ValueError("commentaires illisibles")
    L = [r for r in map(remarques.propre, m["L"][:2000]) if r]
    m = {"t": "rem", "c": m["c"], "L": L, "nom": s.gens[n]["nom"] if s.hote else "", "poids": len(json.dumps(L))}
    if s.hote and droit != "modifier":
        tous = [(k, q["poids"]) for k, q, _b, d in s.attente if q["t"] == "rem" and d != "modifier"]
        for P, (nombre, place) in (([p for k, p in tous if k == n], AVIS), ([p for _k, p in tous], AVIS_TOUS)):
            if len(P) >= nombre or sum(P) + m["poids"] > place:
                raise ValueError("trop de commentaires d'un coup")
    return m


# ---------------------------------------------------------------- arriver
def un_nom(v):
    return remarques._mots(v, 40).replace("\n", " ").strip() or "Invité"


def _salut(s, n, m, _b, droit):
    if n in s.gens or n in s.saluent:
        raise ValueError("déjà présenté")
    if m["protocole"] != PROTOCOLE or list(m["blender"]) != list(bpy.app.version[:2]):
        s.fil.envoie(n, {"t": "non", "r": "version", "blender": list(bpy.app.version[:2])})
        return
    s.saluent.add(n)
    s.attente.append((n, {"t": "accueil", "nom": un_nom(m["nom"])}, None, droit))


def _accueil(s, n, m, droit):
    """Envoie tout le projet à celui qui arrive, sans enregistrer celui d'ici"""
    s.saluent.discard(n)
    if n not in s.fil.tous():
        return
    L, chemins = s.medias.liste()
    p = os.path.join(s.dossier, f"projet_{n}.blend")
    with en_voyage(chemins):
        bpy.ops.wm.save_as_mainfile(filepath=p, copy=True, compress=False, relative_remap=False, check_existing=False)

    def serre():                                        # le plus long se fait à côté : Blender garde la main
        try:
            return colis.serre(p)
        finally:
            os.remove(p)
    pris = {g["teinte"] for g in s.gens.values()}
    s.gens[n] = {"nom": m["nom"], "teinte": next((t for t in TEINTES if t not in pris), TEINTES[n % len(TEINTES)]), "role": droit}
    s.fil.admet(n, partage_fil.FICHIER if droit == "modifier" else 0)
    s.dit = f"{s.gens[n]['nom']} est arrivé"
    s.fil.envoie(n, {"t": "bienvenue", "toi": n, "v": s.etat.versions(), "medias": L, "nom": os.path.basename(bpy.data.filepath) or "Projet.blend"}, partage_fil.Attente(serre))
    dit_gens(s)


def _bienvenue(s, _n, m, b):
    """Ouvre le projet reçu : vérifié avant, nettoyé juste après, sans jamais lancer ses scripts"""
    nom = re.sub(r'[\x00-\x1f<>:"/\\|?*%]', "_", str(m["nom"]))[:80].removesuffix(".blend").strip(". ") or "Projet"
    p = os.path.join(s.dossier, nom + ".blend")
    q = os.path.join(s.dossier, "arrivee.blend")
    colis.desserre(b, q, COMPO)
    s.moi = int(m["toi"])
    garde = os.path.join(s.dossier, "Avant de rejoindre.blend") if bpy.data.is_dirty and not bpy.app.background else ""

    def ouvre():
        if garde:                                       # il a encore travaillé chez lui pendant que le projet arrivait
            bpy.ops.wm.save_as_mainfile(filepath=garde, copy=True)
        s.manque += s.medias.annonce(m["medias"])       # avant : une police attendue se reconnaît à ce qu'il a annoncé
        with partage_sur.muet(True) as reprend:         # rien du kit ne lit ce projet avant qu'il soit nettoyé
            try:
                bpy.ops.wm.open_mainfile(filepath=q, load_ui=False, use_scripts=False)
                L = partage_sur.tout()
                s.medias.pose(L)
                s.refuses = partage_sur.nettoie(L, s.medias)
                s.medias.polices()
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
    v = ".".join(str(int(x)) for x in m.get("blender", ())[:2])
    s.finit(f"Celui qui partage utilise Blender {v} : il faut la même version de Blender et de Nemo Kit des deux côtés.")


def dit_gens(s):
    for n in s.fil.tous():
        if n in s.gens:
            s.fil.envoie(n, {"t": "gens", "L": {str(k): v for k, v in s.gens.items()}})


def _gens(s, _n, m, _b):
    if not s.hote:
        s.gens = {int(k): {"nom": un_nom(v["nom"]), "teinte": v["teinte"] if re.fullmatch(r"[0-9A-F]{6}", v["teinte"]) else "3F6BF5", "role": str(v["role"])} for k, v in m["L"].items()}
        s.ici = {k: v for k, v in s.ici.items() if k in s.gens}


# ---------------------------------------------------------------- le projet
def projet(s, n, m, b, droit):
    """Un message qui touche au projet, quand le moment est bon"""
    if s.hote and n not in s.gens and m["t"] not in {"accueil", "rem"} and droit != "modifier":
        return None
    if m["t"] == "accueil":
        try:
            return _accueil(s, n, m, droit)
        except Exception as e:                          # disque plein, projet qui ne s'enregistre pas : il n'attend pas pour rien
            s.panne(e)
            return s.fil.renvoie(n)
    try:
        if m["t"] == "bienvenue":
            return _bienvenue(s, n, m, b)
        if m["t"] == "ok":
            if m.get("plein"):
                s.dit = "Votre dernier changement n'est pas arrivé chez l'autre : disque plein, ou fichier trop gros"
            c = s.etat.compos.get(m["c"])
            for u, v in m["v"].items() if c else ():
                if u in c.fiches:
                    c.fiches[u].version = int(v)
            return None
        if m["t"] == "rem":
            return _rem(s, n, m, droit)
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
        s.a_redire[n, m["c"]] = bool(m.get("neuve"))


def redit(s):
    """Une compo à la fois, et pas plus d'une toutes les quatre secondes par personne : chacune s'écrit en entier"""
    for n, c in list(s.a_redire):
        if n not in s.gens or c not in s.etat.compos:
            del s.a_redire[n, c]
        elif not s.fil.retard(n) and time.monotonic() - s.redites.get(n, -9) > REDITE:
            s.redites[n] = time.monotonic()
            return _redit(s, n, {"c": c, "neuve": s.a_redire.pop((n, c))})
    return None


def _redit(s, n, m):
    q = colis.compos().get(m["c"])
    if q is None:
        return
    if not s.flotte():                                  # rien ne part en ce moment : on y reviendra
        s.a_redire.setdefault((n, m["c"]), m["neuve"])
        return
    if m.get("neuve"):
        r = {"t": "neuve", "c": m["c"], "noms": {u: o.name for u, o in E.suivis(q).items()}}
        _repond(s, n, r, (q,))
    else:
        _rend(s, n, m["c"], list(E.suivis(q)))


def _pose(s, n, m, b, chemin):
    if s.etat is None:
        return
    auteur = n if s.hote else m["de"]
    garde = s.range(m, b)
    v, rendre = s.fait(s.etat.recoit, m, chemin, garde, auteur, s.gens.get(n, {}).get("nom", "un invité"))
    if not s.hote:
        return
    s.envoie({"t": "ok", "c": m["c"], "v": v}, a=n)
    q = {**m, "de": n, "v": v}
    if m["t"] == "lot":
        q["noms"], q["val"] = ({u: x for u, x in m[k].items() if u in v} for k in ("noms", "val"))
        q["retire"] = [u for u in m["retire"] if u not in rendre]
    s.envoie(q, b if m["t"] == "neuve" or q.get("noms") else b"", sauf=n)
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
    if m["t"] in {"lot", "neuve"}:
        out["noms"] = {str(u): _mots(n) or "Calque" for u, n in m.get("noms", {}).items()}
    if m["t"] == "lot":
        out.update(val={str(u): _valeurs(q) for u, q in m.get("val", {}).items()}, retire=[str(u) for u in m.get("retire", ())],
                   rv={str(u): int(v) for u, v in m.get("rv", {}).items()})
        for u in (*out["noms"], *out["val"]):
            if not NUMERO.fullmatch(u):
                raise ValueError("numéro refusé")
        if "arbre" in m:
            out["arbre"] = _rangement(m["arbre"])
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
def _rem(s, n, m, droit):
    q, L = colis.compos().get(m["c"]), m["L"]
    if q is None:
        return
    if s.hote and droit != "modifier":
        ici = {r["id"]: r for r in remarques_compo.de(q)}
        plein = len(ici) > 4000                         # il en reste pour les autres
        siennes, recus, L, refus = s.siennes.setdefault(n, {}), {x["id"]: x for x in L}, [], 0      # le même deux fois : une seule réponse
        t = time.monotonic()
        s.echo, s.echo_le = min(ECHO[0], s.echo + (t - s.echo_le) * ECHO[1]), t
        for x in recus.values():
            avant = sum(siennes.values())
            r = None if plein and x["id"] not in ici else remarques.admet(ici.get(x["id"]), x, siennes, m["nom"], min(remarques.PLACE, avant + ECRITS - s.ecrits), m["c"])
            s.ecrits += sum(siennes.values()) - avant
            if r is not None and r is ici.get(x["id"]):
                continue                                # rien de neuf : rien à redire
            t = remarques.octets(r) if r is not None else 0
            if r is None or t > s.echo:
                refus += 1
                continue
            s.echo -= t
            L.append(r)
        if refus:
            s.dit = f"{m['nom']} : un commentaire a été refusé"
    remarques_compo.ecrit(q, remarques.reunis(remarques_compo.de(q), L), False)
    if s.hote:
        dit_remarques(s, m["c"], L, n)


def dit_remarques(s, c, L, sauf=None):
    """Des commentaires partent, en paquets que l'autre accepte"""
    commente = not s.hote and s.role != "modifier"
    gros, lot, poids = partage_fil.PETIT - 2000 if commente else PAQUET, [], 0
    for r in L:
        if commente and remarques.octets(r) > gros and r["auteur"] != s.nom:
            r = {**r, "traits": []}                     # d'une remarque d'un autre, l'hôte ne prend que la coche et les réponses
        t = len(json.dumps(r)) + 2
        if t > gros:
            s.dit = f"Trop gros pour être partagé : {r['texte'][:40] or 'Commentaire'}"
            continue
        if lot and (poids + t > gros or len(lot) >= 2000):
            s.envoie({"t": "rem", "c": c, "L": lot}, sauf=sauf)
            lot, poids = [], 0
        lot.append(r)
        poids += t
    if lot:
        s.envoie({"t": "rem", "c": c, "L": lot}, sauf=sauf)


def _ici(s, n, m, _b):
    qui = n if s.hote else int(m["n"])
    p = m.get("p")
    s.ici[qui] = {"c": str(m["c"])[:12], "f": max(-IMAGE, min(IMAGE, int(m["f"]))), "p": [max(-4.0, min(5.0, float(x))) for x in p[:2]] if p and len(p) > 1 else None, "s": [str(u)[:12] for u in m["s"][:200]]}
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


def dit_ici(s):
    """Où l'on est, ce qu'on tient, et ce qu'on est en train de bouger"""
    c = bpy.context
    k = c.scene
    u = k.get(E.PART) if k is not None else None
    if u is None:
        return
    L = [o for o in c.view_layer.objects.selected if o is not None and E.PART in o and not E.reflet(o)][:200]
    q = {"t": "ici", "c": u, "f": k.frame_current, "p": s.souris, "s": [o[E.PART] for o in L]}
    if q != s.vu:
        s.vu = q
        s.vite({**q, "n": s.moi}, ("ici", s.moi))
    if L and s.role == "modifier" and gesture() and c.mode == "OBJECT":
        V = {o[E.PART]: colis.valeurs(o) for o in L[:40]}
        if V != s.valeurs:
            s.valeurs = V
            s.vite({"t": "vif", "c": u, "val": V}, ("vif", s.moi))


def _vif(s, n, m, _b):
    q = colis.compos().get(m["c"])
    if q is None or s.etat is None:
        return
    V = {str(u): _valeurs(v) for u, v in m["val"].items()}
    S, tenus = E.suivis(q), {o.get(E.PART) for o in bpy.context.view_layer.objects.selected} if gesture() else ()
    c = s.etat.compos.get(m["c"])
    for u, v in V.items():
        if u in S and u not in tenus and c and u in c.fiches:
            colis.ecrit(S[u], v)
            c.fiches[u].tout = E.calque(S[u])[1]
    if s.hote:
        s.vite({"t": "vif", "c": m["c"], "val": V}, ("vif", n), n)


SUITE = {"salut": _salut, "non": _non, "gens": _gens, "media": _media, "fichier": _fichier, "ici": _ici, "vif": _vif, "redis": _redis}
