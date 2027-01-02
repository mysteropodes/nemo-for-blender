"""L'aperçu en mémoire : la clé de chaque image. Deux images de même clé sont la même image ; un changement ne change que les clés des images qu'il touche, et l'annuler les rend.
Dans le doute (Blender signale un changement que les fiches ne voient pas), la clé change : une image fausse est pire qu'une image à refaire."""
import itertools
import time
import bpy
import numpy as np
from . import apercu_fiche, apercu_lus, apercu_yeux, dossier, film_marques, fusion_ordre, precomp, temps_lecture, tl_vue
from .apercu_fiche import bref
from .units import T, backstage, gesture, in_comp

_fiches, _sales, _leves, _doutes = {}, set(), {}, {}
_legeres = {}                                           # {matière, décor ou arbre de nœuds: ce qui peut y changer sans que Blender signale un nœud}
NOEUDS = bpy.types.Material, bpy.types.NodeTree, bpy.types.World
_passagers = {}                                         # {élément: ce dont on doutait avant} : un calque animé déplacé sans clé. Changer d'image le remet en place, et le doute s'en va
_suspects = []                                          # ce que Blender a signalé juste après un changement d'image, paquet par paquet : sans doute rien, mais une retouche a pu s'y glisser
_numeros = itertools.count(1)                           # un doute n'a jamais le numéro d'un autre : ses images ne servent qu'à lui
_etat = {"muet": 0, "version": 0, "tout": True, "image": None, "plage": None, "ombre": True, "arbres": True, "yeux": None, "sauve": 0.0, "saut": 0, "quand": 0.0, "retouche": 0}
SUITE, ATTENTE = 2, .6                                   # passages du minuteur, une fois ces secondes passées : ce que Blender signale d'ici là après un changement d'image vient de lui
FORME, PLACE, TEINTE = 1, 2, 4                          # ce que Blender dit avoir refait d'un élément
_carte = {}                                             # la dernière rendue : {"quoi": de quoi elle dépend, "cles": {image: clé}}


def oublie():
    """Autre projet, ou kit éteint : rien ne reste"""
    for x in (_suspects, _fiches, _sales, _leves, _doutes, _passagers, _carte, _legeres):
        x.clear()
    _etat.update(version=_etat["version"] + 1, tout=True, arbres=True, image=None, muet=0, sauve=0.0)       # un calcul coupé en plein milieu laisserait tout muet : plus aucun changement ne se verrait


class muet:
    """Pendant que l'aperçu change d'image pour lui-même, rien de ce que Blender signale n'est un changement"""
    def __enter__(self):
        _etat["muet"] += 1

    def __exit__(self, *_a):
        _etat["muet"] = max(0, _etat["muet"] - 1)


def en_sourdine():
    return _etat["muet"] > 0


def version():
    return _etat["version"]


# ---------------------------------------------------------------- ce que Blender signale
def _arbres(scene, dg):
    """Un nœud retouché quelque part, même dans un calque que Blender ne suit pas : il le dit par sa sorte, sans dire lequel. Sans cela, les matières cachées n'ont pas à être relues"""
    ici = scene.session_uid, scene.frame_current
    if any(dg.id_type_updated(t) for t in ("MATERIAL", "NODETREE", "WORLD")) and (_etat.get("vu") == ici or not any(isinstance(u.id, NOEUDS) for u in dg.updates)):       # changer d'image recalcule celles qui sont animées
        _etat["arbres"] = True
    _etat["vu"] = ici


@bpy.app.handlers.persistent
def _change(scene, dg=None):
    if _etat["muet"] or dg is None or not _fiches:
        return
    _ailleurs(scene)
    _arbres(scene, dg)
    if not in_comp(scene) or backstage(scene):
        return
    yeux, sur = [scene.render.preview_pixel_size, scene.ak_channel, scene.ak_exposure, scene.ak_see_shot, scene.ak_flot.look, *(o.hide_viewport for o in scene.objects)], False
    doute = yeux == _etat["yeux"] and time.perf_counter() > _etat["sauve"]       # montrer ou cacher un calque, régler la barre sous la compo, fait tout recalculer à Blender : une raison connue
    _etat["yeux"] = yeux
    seule = len(dg.updates) == 1                        # une scène est signalée avec chacun de ses calques : le doute, s'il y en a un, porte sur eux
    dits = set()
    for u in dg.updates:
        x = u.id.original
        if x.name.startswith((fusion_ordre.NAME, film_marques.PRISE)):       # l'écran des modes de fusion, l'image d'une compo filmée : ils montrent, ils ne changent rien
            continue
        if x.is_embedded_data:
            p = x.as_pointer()
            dits.update(k for k, f in _fiches.items() if p in f.greffes)
        elif isinstance(x, bpy.types.Action):
            _sales.update(k for k, f in _fiches.items() if f.table is not None)
            dits.add(x.session_uid)
        else:
            dits.add(x.session_uid)
            # une scène ou un calque sans rien de recalculé : une sélection, un œil, un réglage d'interface. Sa fiche se relit, et décidera seule
            if u.is_updated_geometry or u.is_updated_transform or u.is_updated_shading and not isinstance(x, bpy.types.Object):
                if doute and (seule or not isinstance(x, bpy.types.Scene)) and not isinstance(x, bpy.types.GreasePencil) and getattr(x, "type", "") != "GREASEPENCIL":      # un dessin se lit en entier : rien n'y échappe
                    _leves[x.session_uid] = _leves.get(x.session_uid, 0) | FORME * u.is_updated_geometry | PLACE * u.is_updated_transform | TEINTE * u.is_updated_shading
            elif isinstance(x, (bpy.types.Object, bpy.types.Scene)):
                continue
        sur = True
    _sales.update(dits)
    if sur:
        _etat["version"] += 1
        _etat["retouche"] += not _etat["saut"]
        _suspects.append(dits)


@bpy.app.handlers.persistent
def _saute(scene, _dg=None):
    """La compo est allée à une autre image : des calques s'y montrent ou s'y cachent, et Blender dit alors presque tout refait. Tout sera relu au repos, mais rien n'a été retouché"""
    if not _etat["muet"]:
        _ailleurs(scene)


def _ailleurs(scene):
    """Par la timeline, Blender signale ses calques avant de dire qu'il a changé d'image"""
    ici = scene.session_uid, scene.frame_current
    if _etat.get("ici") != ici:
        _etat["ici"] = ici
        revient()


def revient():
    """La compo vient de changer d'image, ou de revenir à la sienne"""
    _etat.update(saut=SUITE, quand=time.perf_counter())


def touche():
    """Un clic ailleurs que sur la tête de lecture : ce qui suit peut être une retouche"""
    _etat["saut"] = 0


def passe():
    """Un passage du minuteur : Blender a eu la main, et dit ce qu'il avait à dire"""
    if time.perf_counter() - _etat["quand"] > ATTENTE:
        _etat["saut"] = max(0, _etat["saut"] - 1)


@bpy.app.handlers.persistent
def _annule(*_a):
    """Après une annulation tout est relu : ce qui n'a pas changé retrouve ses images. Ce dont on doutait reste douteux"""
    for L in (_doutes, _passagers):
        L.update({k: next(_numeros) for k, n in L.items() if n})
    _leves.clear()
    _etat.update(version=_etat["version"] + 1, tout=True)


@bpy.app.handlers.persistent
def _enregistre(*_a):
    """Enregistrer fait tout recalculer à Blender, un peu après aussi : une raison connue. Tout est relu, et ce qui n'a pas changé garde ses images"""
    _etat.update(version=_etat["version"] + 1, tout=True, sauve=time.perf_counter() + 2)


def ombre():
    """Un calque caché à l'image où l'on est, Blender ne le suit pas : le retoucher ne signale rien. Une image relue ou peinte non plus. Après chaque geste, ces fiches-là sont à relire"""
    _etat["ombre"] = True


# le temps d'une relecture pressée : seulement ce que Blender a signalé. Ce qu'il ne dit pas se relira juste après
class au_plus_court:
    def __enter__(self):
        _etat["ombre"] = False

    def __exit__(self, *_a):
        _etat["ombre"] = True


def _dans_l_ombre(vl):
    suivis = {x.original.session_uid for x in vl.depsgraph.ids}
    apercu_fiche.recharge()
    K = {k for k in _fiches if k not in suivis} | {x.session_uid for x in bpy.data.images}
    if not _etat["arbres"] and not _etat["tout"]:       # les plus longues à lire : seulement ce qui peut y changer sans un mot
        K -= {x.session_uid for L in (bpy.data.materials, bpy.data.node_groups, bpy.data.worlds) for x in L if x.session_uid in K and _legeres.get(x.session_uid) == apercu_fiche.legere(x)}
    _etat["arbres"] = False
    return K


# ---------------------------------------------------------------- les fiches
def _a_jour(scene, vl, plage, fin):
    """Refait les fiches qui ont pu changer. False : le temps imparti est passé, la suite au prochain appel"""
    if _etat["ombre"]:
        _etat["ombre"] = False
        _sales.update(_dans_l_ombre(vl))
    if _etat["plage"] != plage or _etat["tout"]:
        _sales.update(_fiches)
        _etat.update(plage=plage, tout=False)
        _etat["change"] = True
    _rassure(scene)
    neuf, vus, lus, todo = _etat.setdefault("neuf", set()), {}, 0, [scene, *scene.objects, *film_marques.mondes(scene)]
    while todo:
        x = todo.pop()
        k = x.session_uid
        if k in vus or isinstance(x, bpy.types.Scene) and x != scene or x.name.startswith(fusion_ordre.NAME):
            continue
        vus[k] = x
        f = _fiches.get(k)
        if f is None or k in _sales:
            if fin is not None and lus >= 3 and time.perf_counter() > fin:       # toujours un peu : sur une très grosse compo, retrouver où l'on en était prend déjà tout ce temps
                return False
            lus += 1
            g = apercu_fiche.fiche(x, *plage)
            if isinstance(x, NOEUDS):
                _legeres[k] = apercu_fiche.legere(x)
            if f is None or (f.fixe, f.entier) != (g.fixe, g.entier):
                neuf.add(k)
            f = _fiches[k] = g
            _sales.discard(k)
        todo.extend(f.refs)
        if not todo and _etat.get("lus") != apercu_lus.combien():       # un pilote ou une matière lit une propriété de plus : la compo dira si elle l'a
            _etat["lus"] = apercu_lus.combien()
            _sales.add(scene.session_uid)
            vus.pop(scene.session_uid, None)
            todo.append(scene)
    for k in [k for k in _fiches if k not in vus]:
        del _fiches[k]
        _legeres.pop(k, None)
        neuf.add(k)
    if _leves and not neuf and not _etat.pop("change", False) and _etat["image"] == scene.frame_current:
        L = [k for k in _leves.keys() & vus.keys() if not _filme(vus[k], _leves[k])]      # Blender a refait quelque chose, et rien de ce qu'on sait lire n'a changé
        passe = all(_leves[k] & PLACE and not _leves[k] & TEINTE for k in L) and any(_decale(scene, vus[k]) for k in L)
        for k in L:
            if passe:
                _passagers.setdefault(k, _doutes.get(k, 0))
            else:
                _passagers.pop(k, None)
            _doutes[k] = next(_numeros)
    if neuf:
        _etat["version"] += 1
    _etat.pop("change", None)
    _etat["image"] = scene.frame_current
    _leves.clear()
    _sales.clear()
    neuf.clear()
    return True


def _filme(x, refait):
    """Une matière qui montre une vidéo : Blender la dit refaite à tout propos (vue recentrée, calque choisi). Sa fiche la lit en entier, et fait foi"""
    if isinstance(x.get(film_marques.SHEET), int):                       # la feuille d'une compo filmée : elle est signalée chaque fois que son image est refaite
        return True
    if isinstance(x, bpy.types.Object):
        M, su = [s.material for s in x.material_slots], not refait & PLACE
    else:
        M, su = [x] if isinstance(x, bpy.types.Material) else getattr(x, "materials", ()), refait == TEINTE
    return su and any(_fiches[k].film for m in M if m for k in _suite(m.session_uid))


def _rassure(scene):
    """L'image a changé : ce qui avait été déplacé sans clé est revenu à sa place"""
    if _passagers and _etat["image"] != scene.frame_current:
        for k, n in _passagers.items():
            _doutes.pop(k, None)
            if n:
                _doutes[k] = n
        _passagers.clear()
        _etat["version"] += 1


def _suite(k):
    """Un élément et tout ce qu'il utilise, de proche en proche"""
    out, todo = set(), [k]
    while todo:
        k = todo.pop()
        if k not in out and k in _fiches:
            out.add(k)
            todo.extend(r.session_uid for r in _fiches[k].refs)
    return out


# ---------------------------------------------------------------- qui se voit, et quand
def visibles(scene, a, b, vl):
    """{calque: à chaque image, se voit-il ?}. Mêmes règles que tl_vue.refresh_visibility"""
    F, say, out = np.arange(a, b + 1), tl_vue.judge(scene), {}
    dehors = {}
    for c in scene.collection.children_recursive:
        k = precomp.ctl(c)
        if k and k.ak_duree:
            m = (F < k.ak_entree) | (F > k.ak_sortie)
            for o in {*c.all_objects, k, k.get(precomp.BACK)} - {None}:
                dehors[o] = dehors[o] | m if o in dehors else m
    remap = temps_lecture.used(scene)
    if remap:                                           # un dossier remappé a sa propre heure
        horloges, loin = [temps_lecture.clock(scene, int(f)) for f in F], [precomp.outside(scene, int(f)) for f in F]
    for o in scene.objects:
        if o.name.startswith(fusion_ordre.NAME):
            continue
        pas = apercu_fiche.cache(o) or o.hide_get(view_layer=vl)
        if pas:
            out[o] = np.zeros(len(F), bool)
        elif precomp.is_ctl(o) or o.library:
            out[o] = np.ones(len(F), bool)
        else:
            on, (x, y) = say(o)
            if not on:
                out[o] = np.zeros(len(F), bool)
            elif remap:
                ombre = dossier.LOW in o
                out[o] = np.array([x <= (int(f) if ombre else temps_lecture.case(h(o))) <= y and o not in l for f, h, l in zip(F, horloges, loin)])
            else:
                out[o] = (F >= x) & (F <= y) & ~dehors.get(o, False)
    return out


def fiche(k):
    return _fiches.get(k)


def doute(k):
    return _doutes.get(k, 0)


def relus():
    """Combien de fois on a demandé de relire des fichiers"""
    return apercu_fiche.relus()


def _mot(k, lent):
    """Ce qu'un élément met dans la clé"""
    return k, _fiches[k].fixe, _doutes.get(k, 0), _fiches[k].entier if lent else 0


def calcule(scene, vl, a, b, vue, mot=_mot, rang=int, films=None):
    """rang : le nom d'un élément, qui dit aussi son ordre. mot rend None : ces images-là n'ont pas de clé. films : où ranger aussi les clés de chaque compo filmée, seule, {son contrôle: {image: clé}}"""
    objs = visibles(scene, a, b, vl)
    L = sorted(objs, key=lambda o: rang(o.session_uid))
    M = np.stack([objs[o] for o in L]) if L else np.zeros((0, b - a + 1), bool)
    suites = {o: _suite(o.session_uid) for o in L}
    base, z = set().union(*(_suite(x.session_uid) for x in (scene, *film_marques.mondes(scene)))), a - _etat["plage"][0]
    out = _nomme(L, M, suites, base, z, a, vue, mot, rang)
    for k in film_marques.films(scene) if films is not None else ():
        D = set(dossier.folder_any(k).all_objects) - {k}
        I = [i for i, o in enumerate(L) if o in D]
        Q = M[I]
        Q[[L[i].type == "CAMERA" for i in I]] = True    # l'œil ne se voit pas, et change tout
        films[k.session_uid] = _nomme([L[i] for i in I], Q, suites, base, z, a, "filmee", mot, rang)
    return out


def _nomme(L, M, suites, base, z, a, vue, mot, rang):
    """Les clés de ce que montrent ces calques. M : à chaque image, lesquels se voient"""
    out, groupes = {}, {}
    for i in range(M.shape[1]):
        groupes.setdefault(M[:, i].tobytes(), []).append(i)
    for I in groupes.values():
        ids, vus = set(base), [rang(o.session_uid) for o, on in zip(L, M[:, I[0]]) if on]
        for o, on in zip(L, M[:, I[0]]):
            if on:
                ids |= suites[o]
        ids = sorted(ids, key=rang)
        lents = set().union(*(_suite(k) for k in ids if _fiches[k].temps))      # ce qui se calcule d'après l'heure peut lire ailleurs que sur l'image : toutes ses clés comptent
        mots = [mot(k, k in lents) for k in ids]
        if None in mots:
            continue
        tete = bref(vue, vus, mots)
        tables = [_fiches[k].table for k in ids if _fiches[k].table is not None]
        lignes = np.concatenate([t[z:] for t in tables], 1)[I] if tables else None
        for n, i in enumerate(I):
            out[a + i] = bref(tete, lignes[n].tobytes() if tables else b"", a + i if lents else 0)
    return out


def carte(scene, vl, a, b, vue, budget=None):
    """{image: clé} de a à b, vues ainsi. None : pas encore prêt (budget, en secondes, dépassé). {} : cette compo ne se garde pas"""
    quoi = scene.session_uid, vl.name, a, b, vue
    _rassure(scene)
    if _carte.get("quoi") == (*quoi, _etat["version"]) and not _sales and not _etat["ombre"]:
        return _confirme()
    plage = min(a, scene.frame_start), max(b, scene.frame_end)
    if not _a_jour(scene, vl, plage, budget and time.perf_counter() + budget):
        return None
    yeux = apercu_yeux.releve(scene, vl)
    if _carte.get("quoi") == (*quoi, _etat["version"]) and _carte["yeux"] == yeux:       # tout est relu, et rien n'a changé
        return _confirme()
    films = {}
    cles = {} if any(f.histoire for f in _fiches.values()) else calcule(scene, vl, a, b, vue, films=films)
    if cles != _carte.get("cles"):
        _etat["version"] += 1
    _carte.update(quoi=(*quoi, _etat["version"]), cles=cles, films=films, yeux=yeux)
    return _confirme()


def _confirme():
    """La carte est vraie maintenant : ce qui a été signalé avant ne compte plus"""
    _carte["retouche"] = _etat["retouche"]
    _suspects.clear()
    return _carte["cles"]


def filmee(scene, k, f):
    """La clé de ce que montre, seule, cette compo filmée à l'image f ; None si l'on n'en est plus sûr"""
    return _carte["films"].get(k.session_uid, {}).get(f) if derniere(scene) is not None else None


def connue():
    """(de quoi elle dépend, {image: clé}) : la dernière carte faite, ou None"""
    return (_carte["quoi"], _carte["cles"]) if _carte.get("cles") else None


def derniere(scene):
    """La carte telle qu'on la connaît, si rien n'a changé depuis ; sinon None"""
    q = _carte.get("quoi")
    return _carte["cles"] if q and q[0] == scene.session_uid and q[-1] == _etat["version"] else None


def probable(scene):
    """Pour la barre : la carte connue, même si Blender vient de signaler quelque chose. Pendant un geste qui change la compo, None : on ne sait plus"""
    q = _carte.get("quoi")
    if not q or q[0] != scene.session_uid:
        return None
    return _carte["cles"] if q[-1] == _etat["version"] or _etat["image"] != scene.frame_current or not gesture() else None


def sue(scene, vl, vue):
    """(première, dernière, {image: clé}) d'après la dernière carte, si rien n'a été retouché depuis ; sinon None. Pour montrer ce que la barre dit prêt sans rien relire, pendant un geste qui ne change pas la compo"""
    q = _carte.get("quoi")
    if not q or not _carte["cles"] or (q[0], q[1], q[4]) != (scene.session_uid, vl.name, vue) or _etat["tout"] or _etat.get("neuf") or _carte["retouche"] != _etat["retouche"]:
        return None
    return (*q[2:4], _carte["cles"]) if _carte["yeux"] == apercu_yeux.releve(scene, vl) and apercu_yeux.pareils(_suspects, _fiches, _etat["plage"]) else None


def en_cours():
    """Reste-t-il des fiches à lire ?"""
    return bool(_sales or _etat["tout"] or _etat["ombre"])


def en_attente(scene):
    """Un réglage animé a-t-il été changé sans poser de clé ? Changer d'image le perdrait"""
    if _etat["plage"] is None or scene.frame_subframe:
        return True
    todo, vus = [scene, *scene.objects], set()
    vl = bpy.context.view_layer if bpy.context.scene == scene else scene.view_layers[0]
    suivis = {x.original.session_uid for x in vl.depsgraph.ids}       # hors de sa durée, dans la compo d'où il vient ou dans celle qu'on filme, un calque n'est pas à l'heure d'ici : sa valeur ne dit rien
    while todo:
        x = todo.pop()
        f = _fiches.get(x.session_uid)
        if f is None or x.session_uid in vus or isinstance(x, bpy.types.Scene) and x != scene:
            continue
        vus.add(x.session_uid)
        todo.extend(f.refs)
        if x.session_uid in suivis and _decale(scene, x):
            return True
    return False


def _decale(scene, x):
    """Un réglage animé de cet élément n'a pas la valeur de sa courbe"""
    f, i = _fiches.get(x.session_uid), scene.frame_current - _etat["plage"][0]
    if f is None or f.table is None or not 0 <= i < len(f.table) or f.temps and temps_lecture.used(scene):
        return False
    pilotes = {(d.data_path, d.array_index) for d in x.animation_data.drivers} if x.animation_data else set()
    for y in [x, *([x.node_tree] if getattr(x, "node_tree", None) else [])]:
        for fc in T().curves_of(y):
            if fc.mute or (fc.data_path, fc.array_index) in pilotes:
                continue
            try:
                v = y.path_resolve(fc.data_path)
                v = v[fc.array_index] if hasattr(v, "__len__") and not isinstance(v, str) else v
            except (ValueError, IndexError, TypeError):
                continue
            if isinstance(v, float) and abs(v - fc.evaluate(scene.frame_current)) > 1e-3 * max(1, abs(v)):
                return True
    return False


HOOKS = (("depsgraph_update_post", _change), ("frame_change_post", _saute), ("undo_post", _annule), ("redo_post", _annule), ("save_pre", _enregistre), ("save_post", _enregistre), ("save_post_fail", _enregistre))


def branche(on):
    for k, f in HOOKS:
        L = getattr(bpy.app.handlers, k)
        if on and f not in L:
            L.append(f)
        elif not on and f in L:
            L.remove(f)
    oublie()
