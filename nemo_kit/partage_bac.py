"""Travailler à plusieurs dans le bac à sable du mode Edit : chaque montage, carte, note, zone et flèche voyage à part, avec ce qu'il montre.
L'hôte tient l'ordre : ce qu'il redit vaut pour tous. Un invité attend sa réponse avant de prendre, pour le même élément, ce que disent les autres : tout le monde finit donc pareil.
Un message n'apporte que des places et des mots, vérifiés un par un ; l'image ou le son d'une carte passe par les fichiers du partage."""
import os
import re
import bpy
from . import edit_plan as plan, edit_range as er, partage_colis as colis, partage_empreinte as E, projet_lu, remarques

NUMERO, COMPO, FICHE = re.compile(r"[zelkn][0-9]{1,8}(_[0-9]{1,6})?"), re.compile(r"[0-9a-f]{12}"), re.compile(r"[0-9a-f]{16}")
MAXI, LOIN = 3000, 1e7                                  # éléments par message ; points du plan
SORTES = {"I": "images", "S": "sounds"}
SOURCES = {"FILE", "MOVIE", "SEQUENCE"}


class Bac:
    """Ce qu'on sait du bac à sable commun"""

    def __init__(self, moi):
        self.moi, self.vu, self.auteurs, self.dus, self.tour, self.attend, self.buts, self.scenes = moi, {}, {}, {}, 0, {}, {}, {}
        self.tenus = set()                              # ce que j'ai tenu depuis le dernier envoi : les autres l'ont vu bouger
        plan.SUITE[0] = f"_{moi}" if moi else ""        # deux personnes qui créent en même temps n'ont jamais le même numéro


# ---------------------------------------------------------------- vérifier ce qui arrive
def _x(v, a=-LOIN, b=LOIN):
    if isinstance(v, bool) or not isinstance(v, (int, float)):
        raise ValueError("nombre refusé")
    return max(a, min(b, v))


def _id(i, genres="zelkn"):
    if not isinstance(i, str) or not NUMERO.fullmatch(i) or i[0] not in genres:
        raise ValueError("numéro refusé")
    return i


def _mots(v, n):
    return remarques._mots(v, n)


def element(o):
    """Un élément du plan, avec ses seuls champs connus"""
    g = _id(o["id"])[0]
    if g == "l":
        if o["k"] not in plan.TRANS:
            raise ValueError("transition refusée")
        return {"id": o["id"], "a": _id(o["a"], "e"), "b": _id(o["b"], "e"), "k": o["k"], "d": _x(o["d"], 0, 60)}
    q = {"id": o["id"], "x": _x(o["x"]), "y": _x(o["y"])}
    if g in "zn":
        q.update(w=_x(o["w"], 20), h=_x(o["h"], 20))
    if g == "z":
        q.update(n=_mots(o["n"], 200), compo=int(bool(o["compo"])))
    elif g == "n":
        q["t"] = _mots(o["t"], 2000)
    elif g == "k" and o.get("muet"):
        q["muet"] = 1
    return q


def _but(b):
    """Ce que montre un élément : une compo, un fichier annoncé, ou un média rangé dans le projet"""
    if b is None:
        return None
    if b[0] == "c" and COMPO.fullmatch(b[1]):
        return ["c", b[1]]
    if b[0] == "m" and FICHE.fullmatch(b[1]) and b[3] in SORTES and b[4] in SOURCES:
        return ["m", b[1], str(b[2])[:255], b[3], b[4]]
    if b[0] == "p" and b[1] in SORTES:
        return ["p", b[1], str(b[2])[:255]]
    raise ValueError("média refusé")


def propre(m):
    """Le message dans la forme attendue ; lève une erreur sinon"""
    if len(m["o"]) + len(m["x"]) > MAXI:
        raise ValueError("trop d'éléments")
    out = {"t": "bac", "de": int(m.get("de", 0)), "o": [[element(o), _but(b)] for o, b in m["o"]], "x": [_id(i) for i in m["x"]], "k": int(m.get("k", 0))}
    if m.get("a"):
        out["a"] = [int(v) for v in m["a"][:2]]
    if "medias" in m:
        out["medias"] = m["medias"]
    return out


# ---------------------------------------------------------------- lire le plan d'ici
def _montre(s, i):
    """Ce que montre cet élément, tel qu'il voyage. False : pas encore dicible"""
    x = er.cible(i)
    if x is None:
        return None if i[0] in "lnz" else False
    if isinstance(x, bpy.types.Scene):
        s.bac.scenes[i] = x.session_uid
        return ["c", x[E.PART]] if E.PART in x else False
    k = x.session_uid, x.filepath, bool(x.packed_file)
    if k not in s.bac.buts:
        sorte = "S" if isinstance(x, bpy.types.Sound) else "I"
        if x.packed_file or not x.filepath:
            s.bac.buts[k] = ["p", sorte, x.name]
        else:
            p = er.chemin(x)
            s.bac.buts[k] = ["m", s.medias.numero(p), os.path.basename(p), sorte, x.source if sorte == "I" and x.source in SOURCES else "FILE"]
    return s.bac.buts[k]


def _lis(s):
    """{numéro: (élément, ce qu'il montre)}"""
    out = {}
    for L in plan.GENRES.values():
        for o in er.lis()[L]:
            b = _montre(s, o["id"])
            if b is not False:
                out[o["id"]] = dict(o), b
    return out


def note(s):
    """Le plan qui est là est commun : au début du partage, ou à l'arrivée"""
    s.bac = Bac(s.moi)
    if er.groupe():
        er.oublie()
        s.bac.vu = _lis(s)


# ---------------------------------------------------------------- dire
def _part(s, ids, vu, a=None, de=None):
    """Ces éléments partent, tels qu'ils sont dans vu ; ceux qui n'y sont plus sont dits enlevés"""
    m = {"t": "bac", "o": [list(vu[i]) for i in ids if i in vu], "x": [i for i in ids if i not in vu]}
    if any(b and b[0] == "m" for _o, b in m["o"]):
        L, _chemins = s.medias.liste(s.annonces)
        if L:
            m["medias"] = L
            s.annonces |= {q["id"] for q in L}
    if a:
        m["a"] = a
    if de is not None:
        m["de"] = de
    if not s.hote:
        s.bac.tour += 1
        m["k"] = s.bac.tour
        s.bac.attend.update(dict.fromkeys(ids, s.bac.tour))
    s.envoie(m)


def dit(s):
    """Ce qui a changé dans le plan d'ici part vers les autres"""
    if s.bac is None or s.role != "modifier" or er.groupe() is None and not s.bac.vu:
        return
    _rattache(s)
    q, vu = _lis(s), s.bac.vu
    L = [i for i in q if q[i] != vu.get(i) or i in s.bac.tenus] + [i for i in vu if i not in q]      # tenu puis remis à sa place : à dire aussi
    s.bac.tenus.clear()
    for k in range(0, len(L), MAXI):
        _part(s, L[k:k + MAXI], q)
    s.bac.auteurs.update(dict.fromkeys(L, s.moi))
    s.bac.vu = q


def _rattache(s):
    """Une compo redite en entier est un bloc neuf : ses montages y retournent au lieu de disparaître"""
    C, d, perdus = colis.compos(), er.lis(), False
    ici = {o["id"] for L in plan.GENRES.values() for o in d[L]}
    for i, (o, b) in s.bac.vu.items():
        x = C.get(b[1]) if b and b[0] == "c" else None
        if x is not None and s.bac.scenes.get(i) not in {None, x.session_uid} and er.cible(i) is None:
            er.lie(i, x)
            if i not in ici:
                d[plan.GENRES[i[0]]].append(dict(o))
            perdus = True
    if perdus:
        er.ecris()


# ---------------------------------------------------------------- recevoir
def _trouve(s, b):
    """La compo, l'image ou le son que montre un élément reçu, ou None s'il n'est pas encore là"""
    if b[0] == "c":
        return colis.compos().get(b[1])
    L = getattr(bpy.data, SORTES[b[1] if b[0] == "p" else b[3]])
    if b[0] == "p":
        x = L.get(b[2])
        return x if x is not None and x.packed_file else None
    p = s.medias.fichiers.get(b[1], {}).get(b[2])       # seulement ce qui a été annoncé
    if p is None:
        return None
    x = next((x for x in L if x.library is None and x.filepath and projet_lu.full(x.filepath, None) == p), None)
    if x is None and os.path.isfile(p):
        try:
            x = L.load(p, check_existing=True)
        except RuntimeError:                            # ce n'est pas une image, ou pas un son
            return None
        if b[3] == "I" and b[4] == "SEQUENCE":
            x.source = "SEQUENCE"
    return x


def _pose(s, o, b, de):
    """Pose un élément reçu → vrai s'il est là, faux s'il attend ce qu'il montre"""
    i, d = o["id"], er.lis()
    x = _trouve(s, b) if b else None
    if b and x is None or not b and i[0] in "ek":
        s.bac.dus[i] = o, b, de
        return False
    s.bac.dus.pop(i, None)
    q = plan.trouve(d, i)
    if q is None:
        d[plan.GENRES[i[0]]].append(q := {})
    q.clear()
    q.update(o)
    d["n"] = max(d["n"], int(i[1:].split("_")[0]))
    if x is not None:
        er.lie(i, x)
        if isinstance(x, bpy.types.Scene):
            s.bac.scenes[i] = x.session_uid
    s.bac.vu[i], s.bac.auteurs[i] = (dict(o), b), de
    return True


def recoit(s, n, m):
    """Un message sur le plan, quand personne ne tient rien"""
    dit(s)                                              # d'abord ce qui a été fait ici : l'ordre est alors le même pour tous
    B, de = s.bac, n if s.hote else m["de"]
    if not s.hote and m.get("a") and m["a"][0] == s.moi:
        B.attend = {i: k for i, k in B.attend.items() if k > m["a"][1]}
    faits, d = [], er.lis()
    for o, b in m["o"]:
        if o["id"] not in B.attend and _pose(s, o, b, de):
            faits.append(o["id"])
    for i in m["x"]:
        if i not in B.attend:
            B.dus.pop(i, None)
            if plan.trouve(d, i):
                plan.Plan(d, {}, {}, {}).retire(i)
            B.vu.pop(i, None)
            B.auteurs[i] = de
            faits.append(i)
    if faits:
        er.ecris()
    if s.hote:
        _part(s, faits, B.vu, [n, m["k"]], n)


def tour(s):
    """De temps en temps : ce qui a changé ici, et ce qui attendait une compo ou un fichier arrivé depuis → vrai si le plan a changé"""
    if s.bac is None:
        return False
    dit(s)
    faits = [(i, de) for i, (o, b, de) in list(s.bac.dus.items()) if _pose(s, o, b, de)]
    if faits:
        er.ecris()
        if s.hote:
            for i, de in faits:
                _part(s, [i], s.bac.vu, de=de)
    return bool(faits)


def annule(s):
    """Une annulation remet le plan entier : ce que les autres y ont fait depuis est reposé → vrai s'il a fallu"""
    if s.bac is None or er.groupe() is None:
        return False
    er.oublie()
    q, d, B, bouge = _lis(s), er.lis(), s.bac, False
    for i in {*q, *B.vu}:
        if B.auteurs.get(i, s.moi) == s.moi or q.get(i) == B.vu.get(i):
            continue
        bouge = True
        if i in B.vu:
            _pose(s, *B.vu[i], B.auteurs[i])
        else:
            plan.Plan(d, {}, {}, {}).retire(i)
    if bouge:
        er.ecris()
    return bouge


def finit():
    plan.SUITE[0] = ""


# ---------------------------------------------------------------- la main des autres
def main(v):
    """Où est quelqu'un dans le bac à sable, tel qu'il le dit : sa souris, ce qu'il a choisi, ce qu'il tient"""
    if not isinstance(v, dict):
        return None
    out = {"s": [_id(i) for i in v.get("s", ())[:100]], "g": [[_id(i, "zekn"), _x(x), _x(y)] for i, x, y in v.get("g", ())[:200]]}
    if v.get("p"):
        out["p"] = [_x(c) for c in v["p"][:2]]
    if v.get("m"):
        i, t, r, f = v["m"]
        out["m"] = [_id(i, "ez"), _x(t, 0), _x(r, -1, 200), _x(f, -5, 5)]
    if v.get("l"):
        out["l"] = _id(v["l"], "e")
    return out


def suit(s, v):
    """Ce que quelqu'un tient bouge déjà ici ; sa vraie place arrive quand il lâche"""
    d = er.lis() if s.bac is not None and v and v["g"] and er.groupe() else None
    for i, x, y in v["g"] if d else ():
        o = plan.trouve(d, i)
        if o and i in s.bac.vu and i not in s.bac.attend and s.bac.vu[i][0] == o:
            o["x"], o["y"] = x, y
            s.bac.vu[i][0].update(x=x, y=y)
    return bool(d)
