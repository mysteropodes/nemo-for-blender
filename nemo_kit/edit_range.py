"""Le plan du mode Edit, écrit dans le projet : un groupe de nœuds caché porte les places en texte, et un lien vers chaque compo, image ou son.
Il suit donc l'annulation et le fichier, même sans Nemo Kit. Un élément dont la compo ou le média a disparu s'en va du plan."""
import json
import os
import bpy
from . import edit_clips, edit_plan as plan, projet_lu as P, reperes

STORE, TEXTE = ".Nemo Edit", "ak_plan"
FILM = "ak_edit_film"                                   # sur la compo d'une zone : son numéro dans le plan
_lu = {"texte": None, "d": None}


def groupe(cree=False):
    t = bpy.data.node_groups.get(STORE)
    if t is None and cree:
        t = bpy.data.node_groups.new(STORE, "ShaderNodeTree")
        t.use_fake_user = True
    return t


def lis():
    """Le plan. Tant que rien ne change dans le projet, c'est le même : un geste peut le modifier, puis l'écrire"""
    t = groupe()
    s = t.get(TEXTE, "") if t else ""
    if s != _lu["texte"] or _lu["d"] is None:
        try:
            d = json.loads(s) if s else plan.vide()
        except ValueError:
            d = plan.vide()
        _lu.update(texte=s, d={**plan.vide(), **d})
    return _lu["d"]


def ecris(d=None):
    d, t = d or lis(), groupe(True)
    s = json.dumps(d, ensure_ascii=False)
    t[TEXTE] = s
    _lu.update(texte=s, d=d)
    vus = {o["id"] for L in plan.GENRES.values() for o in d[L]}
    for k in [k for k in t.keys() if k.startswith("p_") and k[2:] not in vus]:
        del t[k]


def garde():
    """Avant l'enregistrement : le ménage fait en dessinant n'est encore qu'en mémoire, il passe dans le projet"""
    if groupe() and lis()["n"] and (propre() or json.dumps(lis(), ensure_ascii=False) != _lu["texte"]):
        ecris()


def oublie():
    _lu.update(texte=None, d=None)


# ---------------------------------------------------------------- à quoi chaque élément renvoie
def lie(i, x):
    groupe(True)["p_" + i] = x


def cible(i):
    """La compo, l'image ou le son de cet élément, ou None"""
    t = groupe()
    x = t.get("p_" + i) if t else None
    return x if isinstance(x, bpy.types.ID) else None


def genre(x):
    if isinstance(x, bpy.types.Scene):
        return "COMP" if x.get("ak_compo") else "SCENE"
    return "SOUND" if isinstance(x, bpy.types.Sound) else P.SOURCE.get(getattr(x, "source", ""), "IMAGE")


def chemin(x):
    return P.full(x.filepath, x.library)


def nom(x):
    return x.name if isinstance(x, bpy.types.Scene) else os.path.basename(chemin(x)) or x.name


def seconde(s):
    return s.render.fps / s.render.fps_base


def duree(x):
    """Durée de ce que montre cet élément, en secondes"""
    if isinstance(x, bpy.types.Scene):
        return (x.frame_end - x.frame_start + 1) / seconde(x)
    if isinstance(x, bpy.types.Sound):
        return edit_clips.longueur_son(chemin(x))
    return edit_clips.longueur(x)


def propre():
    """Enlève ce qui ne montre plus rien, et range les compos supprimées de leur zone"""
    d, bouge = lis(), False
    for L in ("edits", "cartes"):
        for o in list(d[L]):
            x = cible(o["id"])
            if x is None or L == "edits" and not isinstance(x, bpy.types.Scene):
                plan.Plan(d, {}, {}, {}).retire(o["id"])
                bouge = True
    return bouge


def mesure():
    """Le plan, avec ce qu'il faut savoir de chaque élément pour le placer"""
    d = lis()
    if propre():
        d = lis()
    tailles = {}
    for e in d["edits"]:
        m = edit_clips.lis(cible(e["id"]))
        tailles[e["id"]] = m.duree, m.nv, m.na
    G = {k["id"]: genre(cible(k["id"])) for k in d["cartes"]}
    return plan.Plan(d, tailles, G, {})


# ---------------------------------------------------------------- ajouter
def montage(s, x, y):
    """Pose une compo dans le plan comme montage → l'élément"""
    d = lis()
    old = next((e for e in d["edits"] if cible(e["id"]) == s), None)
    if old:
        return old
    e = {"id": plan.neuf(d, "e"), "x": round(x), "y": round(y)}
    d["edits"].append(e)
    lie(e["id"], s)
    return e


def carte(x, px, py):
    """Pose une image, une vidéo, un son ou une compo dans le plan"""
    d = lis()
    k = {"id": plan.neuf(d, "k"), "x": round(px), "y": round(py)}
    d["cartes"].append(k)
    lie(k["id"], x)
    return k


def noms():
    return {s.name for s in bpy.data.scenes}


def depart(context):
    """Un projet qui n'a pas encore de plan : ses compos deviennent des montages dans une zone, ses médias des cartes à côté"""
    d = lis()
    if d["n"]:
        return d
    compos = [s for s in bpy.data.scenes if s.get("ak_compo") and not reperes.backstage(s)]
    compos.sort(key=lambda s: s != context.scene)
    x = 50
    for s in compos:
        e = montage(s, x, 90)
        x += plan.Plan(d, {e["id"]: (edit_clips.lis(s).duree, 2, 2)}, {}, {}).rect(e)[2] + 110
    x, L = max(x, 700) + 60, []
    for q in P.media():
        ids = [i for i in q.ids if isinstance(i, (bpy.types.Image, bpy.types.Sound))]
        if ids:
            L.append(carte(ids[0], x, 45))
    p = mesure()
    if L:
        p.ranger(L, {k["id"]: nom(cible(k["id"])) for k in L})
        z = p.englober(L, set())
        z["n"] = "Rushes"
    ecris(d)
    return d
