"""Jeu de dessins : un dossier, ou un calque dessiné, dont une seule image se montre à la fois. Laquelle : un nombre entier, animable, celui d'un contrôle « Liste déroulante » dont les
éléments portent le nom des dessins. La timeline, les clés franches, les expressions et les réglages exposés le connaissent donc déjà.
Pour un dossier, chaque calque reçoit deux pilotes simples de Blender, sur ce qui le cache dans la vue et au rendu. Ils lisent le numéro : le fichier donne la même image sans le kit, scripts
interdits compris, et un dessin caché n'est pas calculé. La timeline (tl_vue.py) n'écrit plus elle-même ces deux réglages : elle dit au pilote ce qu'elle en veut, dans VIEW et PRINT.
Pour un calque dessiné, voir jeu_dessin.py ; pour un numéro qui suit un os, jeu_os.py."""
import json
import re
import uuid
import bpy
from . import dossier, dossiers_lus, fx_pile
from .film_marques import SHEET
from .reperes import T

MARK, RANK = "ak_jeu", "ak_jeu_id"                      # sur ce qui commande le jeu : {"n": numéro du contrôle, "m": ses dessins dans l'ordre} ; sur un dessin : son identité
VIEW, PRINT = "ak_jeu_vue", "ak_jeu_rendu"              # sur un calque du jeu, ce que la timeline en veut. 0 : montré ; 1 : caché ; −1 : choisi, il reste dans la vue ; −2 : choisi, mais hors de l'image
ANGLE, PLAGE = "ak_jeu_angle", ("ak_jeu_de", "ak_jeu_a")      # l'angle suivi, en degrés, et la plage où les dessins se répartissent (jeu_os.py)
FLAGS, ACTS = ("hide_viewport", "hide_render"), '["ak_vis"]'      # ce qui cache un calque ; ce qui éteint un calque d'effets
DRAWN = {"MESH", "CURVE", "FONT", "SURFACE", "META", "GREASEPENCIL", "VOLUME", "POINTCLOUD", "CURVES"}
APRES, COMPTE = [], []                                  # ce qui se remet d'aplomb avec les jeux, f(compo) → quelque chose a changé ? (jeu_dessin.py) ; et f(jeu), quand ses dessins changent (jeu_os.py)


# ---------------------------------------------------------------- lire
def lu(o):
    """Ce que le jeu retient, ou None si ce n'en est pas un"""
    try:
        d = json.loads(o[MARK]) if o is not None and MARK in o else None
    except (TypeError, ValueError):
        return None
    return d if d and any(i == d["n"] and k == "menu" for i, k, _on in fx_pile.stack(o)) else None


def ecrit(o, d):
    s = json.dumps(d)
    if o.get(MARK) != s:
        o[MARK] = s
        return True
    return False


def chemin(o):
    """Le réglage qui choisit le dessin"""
    return fx_pile.path(lu(o)["n"], "choix")


def numero(o):
    return int(o.get(chemin(o)[2:-2], 1))


def noms(o):
    return fx_pile.items(o, lu(o)["n"])


def membres(nodes, c):
    """Les dessins d'un dossier, du dessus au dessous : [(calque ou dossier, [les calques à cacher avec lui])].
    N'en sont pas : un calque d'effets, une caméra, un nul, un cache. Un calque de couleur va avec son trait, des os et des pins avec leur calque"""
    L = dossiers_lus.branch(nodes, c) or []
    here = [n[1] for n in L if n[0] == "OBJ"]
    caches = {q.obj for o in here for q in o.ak_mattes if q.obj is not None}
    line = lambda o: o.parent if ("ak_couleur" in o or o.type == "ARMATURE" or "ak_rest" in o) and o.parent in here else None
    out = []
    for n in L:
        x = n[1]
        if n[0] == "COLL":
            k = dossier.ctl(x)
            objs = [o for o in dict.fromkeys((*x.all_objects, k and k.get(dossier.BACK), k and k.get(SHEET))) if o is not None and not dossier.is_ctl(o)]
            if any(o.type in DRAWN for o in objs):
                out.append((x, objs))
        elif x.type in DRAWN and not x.get("ak_adjust") and x not in caches and line(x) is None:
            out.append((x, [x, *(o for o in here if line(o) == x)]))
    return out


def jeux(scene):
    """{dossier: son contrôle}, pour ceux qui sont des jeux"""
    return {c: k for c in scene.collection.children_recursive for k in [dossier.ctl(c)] if k is not None and MARK in k and lu(k)}


def of(o, scene):
    """Le jeu dont on parle quand ce calque est choisi : lui-même, ou le jeu qui le contient, et le rang de son dessin (0 : c'est le jeu lui-même) → (ce qui le commande, rang)"""
    if o is None:
        return None, 0
    if lu(o):
        return o, 0
    J = jeux(scene)
    chain = dossier.homes(scene).get(dossier.folder(o, scene) or o, []) if J else []
    for i, c in enumerate(chain):
        if c in J:
            inn = {dossier.folder(o, scene) or o, *chain[:i]}
            return J[c], next((n for n, (x, objs) in enumerate(membres(dossiers_lus.tree(scene), c), 1) if x in inn or o in objs), 0)
    return None, 0


# ---------------------------------------------------------------- les pilotes d'un calque du jeu
SET = re.compile(r"\bn(\d+)!=(\d+)")


def mien(d):
    """Un pilote posé ici"""
    return d.data_path in (*FLAGS, ACTS) and any(v.name == "n0" for v in d.driver.variables)


def _pilotes(o):
    ad = o.animation_data
    return {d.data_path: d for d in ad.drivers if mien(d)} if ad else {}


def maitres(o):
    """Ce qui commande les jeux dont ce calque fait partie"""
    return {v.targets[0].id for d in _pilotes(o).values() for v in d.driver.variables if v.name.startswith("n")}


def vu(o, sauf=None):
    """Ce calque fait-il partie du dessin montré ? sauf : sans compter ce jeu-là"""
    d = next(iter(_pilotes(o).values()), None)
    if d is None:
        return True
    who = {v.name: v.targets[0] for v in d.driver.variables}
    for i, n in SET.findall(d.driver.expression):
        t = who[f"n{i}"]
        if t.id is not None and t.id != sauf and int(t.id.get(t.data_path[2:-2], 0)) != int(n):
            return False
    return True


def _pose(o, conds):
    """Les pilotes de ce calque : caché si la timeline le cache, ou si l'un des jeux qui le contiennent montre un autre dessin → vrai si c'était à faire"""
    done, have = False, _pilotes(o)
    for k in (VIEW, PRINT):
        if k not in o:
            o[k], done = 0.0, True
    off = " or ".join(f"n{i}!={n}" for i, (_k, _p, n) in enumerate(conds))
    for p in (ACTS,) if o.get("ak_adjust") else FLAGS:
        d = have.pop(p, None)
        if d is None and (_autre(o, p) or p in FLAGS and getattr(o, p) and "ak_eclipse" not in o):       # déjà commandé, ou caché à la main dans Blender : on n'y touche pas
            continue
        key = "v" if p == FLAGS[0] else "r"
        e = f"0.0 if v<-.5 else 1.0 if v>.5 or {off} else 0.0" if key == "v" else f"0.0 if r>.5 or {off} else 1.0" if p == ACTS else f"1.0 if r>.5 or {off} else 0.0"
        want = [(key, o, f'["{VIEW if key == "v" else PRINT}"]'), *((f"n{i}", k, q) for i, (k, q, _n) in enumerate(conds))]
        if d is not None and d.driver.expression == e and [(v.name, v.targets[0].id, v.targets[0].data_path) for v in d.driver.variables] == want:
            continue
        lache(o, p)
        pilote(o, p, e, want)
        done = True
    for p in have:
        lache(o, p)
        done = True
    return done


def lache(o, p):
    """Enlève le pilote de ce réglage, même si le réglage n'existe plus"""
    for d in [d for d in o.animation_data.drivers if d.data_path == p] if o.animation_data else ():
        o.animation_data.drivers.remove(d)


def pilote(o, p, expression, variables):
    """Un pilote simple, sans Python"""
    fc = o.driver_add(p)
    for m in list(fc.modifiers):
        fc.modifiers.remove(m)
    d = fc.driver
    d.type = "SCRIPTED"
    for name, who, path in variables:
        v = d.variables.new()
        v.name = name
        v.targets[0].id, v.targets[0].data_path = who, path
    d.expression = expression
    return fc


def _autre(o, p):
    ad = o.animation_data
    return ad is not None and (any(d.data_path == p for d in ad.drivers) or ad.action is not None and any(c.data_path == p for c in T().curves_of(o)))


def _ote(o):
    """Ce calque n'est plus d'aucun jeu : la timeline reprend la main"""
    for p in _pilotes(o):
        lache(o, p)
        regle(o, p, p == ACTS)
    for k in (VIEW, PRINT):
        o.pop(k, None)
    ad = o.animation_data
    if ad and not ad.action and not ad.drivers and not ad.nla_tracks:
        o.animation_data_clear()


def dit(o, on, guide, picked, aside):
    """Ce que la timeline veut de ce calque. aside : dans le fil d'un rendu, où l'on ne touche qu'à ce que le rendu regarde"""
    _ecrit(o, {PRINT: 0.0 if on and not guide else 1.0} | ({} if aside else {VIEW: (-1.0 if on else -2.0) if picked else 0.0 if on else 1.0}))


def _ecrit(o, want):
    new = {k: v for k, v in want.items() if o.get(k) != v}
    for k, v in new.items():
        o[k] = v
    if new:
        o.update_tag()


def libre(o):
    """La timeline n'en veut plus rien : seul le numéro décide"""
    if VIEW in o:
        _ecrit(o, {VIEW: 0.0, PRINT: 0.0})


def montre(o):
    """Tout de suite dans la vue, quel que soit le numéro : Blender refuse de choisir un calque caché"""
    _ecrit(o, {VIEW: -1.0, PRINT: 0.0})
    if o.hide_viewport and FLAGS[0] in _pilotes(o):
        o.hide_viewport = False


def tenu(o):
    """Dans la vue parce qu'il est choisi, et pour cela seulement ?"""
    v = o.get(VIEW, 0.0)
    return v < -1.5 or v < -.5 and not vu(o)


def regle(o, p, on):
    """Un oui ou un non : dans une propriété de Blender, ou dans une des nôtres"""
    if p.startswith("["):
        o[p[2:-2]] = float(on)
    else:
        setattr(o, p, on)


# ---------------------------------------------------------------- tenir le jeu à jour
def renumerote(o, sort):
    """sort : {ancien numéro: nouveau}. Chaque clé montre toujours le même dessin"""
    p = chemin(o)
    if all(a == b for a, b in sort.items()):
        return
    to = lambda v: float(sort.get(round(v), 1))
    for fc in T().curves_for(o, p):
        for q in fc.keyframe_points:
            y = to(q.co.y)
            q.handle_left.y, q.handle_right.y, q.co.y = y, y, y
        fc.update()
    o[p[2:-2]] = int(to(o.get(p[2:-2], 1)))
    o.update_tag()


def _egaux(was, ids):
    return [ids.index(x) + 1 if x in ids else None for x in was]


def accorde(o, ids, names, retrouve=_egaux):
    """Les dessins du jeu, tels qu'ils sont maintenant → vrai si quelque chose a changé. retrouve : pour chaque dessin d'avant, son numéro d'à présent, ou None"""
    d = lu(o)
    was, done = d["m"], d["m"] != ids
    if done and "ak_cp_de" not in o:                    # un reflet a les clés de son origine, qui les a déjà renumérotées
        sort, last = {}, None
        for n, x in enumerate(retrouve(was, ids), 1):
            sort[n] = last = x or last
        first = next((v for v in sort.values() if v), 1)
        renumerote(o, {a: b or first for a, b in sort.items()})      # un dessin supprimé : ses clés montrent celui d'avant
    ecrit(o, {**d, "m": ids})
    text, k = "\n".join(q.replace("\n", " ").strip() or "–" for q in names) or "–", fx_pile.prop(d["n"], "elements")
    if o.get(k) != text:
        o[k] = text
        o.id_properties_ui(chemin(o)[2:-2]).update(min=1, max=max(1, len(names)), soft_min=1, soft_max=max(1, len(names)))
        done = True
    for fc in T().curves_for(o, chemin(o)):
        for q in fc.keyframe_points:
            if q.interpolation != "CONSTANT":           # d'un dessin à l'autre, rien entre les deux
                q.interpolation, done = "CONSTANT", True
    for f in COMPTE if done else ():
        f(o)
    return done


def _identites(L):
    """Un dessin copié porte l'identité de l'original : le plus ancien la garde"""
    seen = {}
    for x, _objs in L:
        k = x.get(RANK)
        if k and (k not in seen or x.session_uid < seen[k].session_uid):
            seen[k] = x
    for x, _objs in L:
        if seen.get(x.get(RANK)) != x:
            x[RANK] = uuid.uuid4().hex[:8]
    return [x[RANK] for x, _objs in L]


def settle(scene):
    """Remet d'aplomb les jeux de la compo : un dessin ajouté, supprimé, renommé ou changé de place → vrai si quelque chose a changé"""
    J, was = jeux(scene), [o for o in scene.objects if o is not None and VIEW in o]
    for o in scene.objects:
        if o is not None and MARK in o and o.library is None and lu(o) is None:       # son contrôle a été effacé
            _nettoie(o)
    done = any([f(scene) for f in APRES])
    if not J and not was:
        return done
    nodes, want, ranks = dossiers_lus.tree(scene), {}, set()
    for c, k in J.items():
        L, p = membres(nodes, c), chemin(k)
        done |= accorde(k, _identites(L), [x.name for x, _objs in L])
        ranks |= {x for x, _objs in L}
        for n, (_x, objs) in enumerate(L, 1):
            for o in objs:
                want.setdefault(o, []).append((k, p, n))
    for o, conds in want.items():
        if o.library is None:
            done |= _pose(o, conds)
    for o in was:
        if o not in want and o.library is None:
            _ote(o)
            done = True
    for x in (*scene.objects, *scene.collection.children_recursive):
        if x is not None and RANK in x and x not in ranks and x.library is None:
            del x[RANK]
    return done


# ---------------------------------------------------------------- faire, défaire
def marque(context, o, name="Dessin"):
    """Pose sur o le contrôle du jeu → son numéro, ou None quand le calque a déjà tous les effets qu'il peut porter"""
    from . import fx
    i = fx.add(context, o, "menu")
    if i is None:
        return None
    fx_pile.rename(o, i, name)
    o[MARK] = json.dumps({"n": i, "m": []})
    o[fx_pile.prop(i, "elements")], o[fx_pile.prop(i, "choix")] = "–", 1
    T().show(o, [*T().shown(o), fx_pile.path(i, "choix")])
    return i


def _nettoie(o):
    n = json.loads(o.pop(MARK))["n"]
    for p in (f'["{ANGLE}"]', fx_pile.path(n, "choix")):
        lache(o, p)
    for k in (ANGLE, *PLAGE):
        o.pop(k, None)
    return n


def oublie(o):
    """Ce n'est plus un jeu : son contrôle s'en va, avec ses clés"""
    from . import fx
    n = _nettoie(o)
    fx.drop(o, n)
    fx.save(o, [s for s in fx_pile.stack(o) if s[0] != n])
