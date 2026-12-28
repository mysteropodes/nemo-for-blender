"""Un .riv comme calque : il joue calé sur la timeline, ses entrées et son ViewModel sont des contrôles du calque, avec leurs clés.
Le calque lit une suite d'images que le moteur de Rive calcule pour lui (rive_atelier). Vue, rendu final et Blender sans Nemo Kit lisent donc exactement les mêmes."""
import hashlib
import json
import math
import os
import re
import shutil
import sys
import time
import uuid
import bpy
from . import footage, fx, fx_pile, projet_liens, rangement, remap, rive_atelier, rive_moteur, rive_options
from .comp import PX
from .couleurs import linear, srgb
from .fx_noeuds import image_node
from .fx_table import WIDE
from .pixels import relit
from .reperes import T, in_comp, scenes
from .rive_options import CLE
from .video_branche import bind

SUIVI, MAX, GARDE = "empreintes.json", 10000, 30        # ce que montre chaque image du dossier ; images par calque ; jours où l'atelier garde un calque
GENRES = {"number": ("slider", "curseur"), "boolean": ("check", "case"), "trigger": ("check", "case"), "color": ("color", "teinte_c"), "enum": ("menu", "choix"), "string": ("string", "chaine"), "point": ("point", "px"), "px": ("point", "px"), "py": ("point", "py")}
_suivi, _vues, _pris, _lus = {}, {}, [False], {}        # {numéro: [empreinte de chaque image du dossier]} ; {numéro: empreintes demandées} ; nos propres écritures ; {numéro: marque du .riv vu la dernière fois}


# ---------------------------------------------------------------- la fiche
def fiche(o):
    try:
        return json.loads(o[CLE]) if CLE in o else None
    except (TypeError, ValueError):
        return None


def note(o, d):
    o[CLE] = json.dumps(d, ensure_ascii=False)


def calques():
    return [o for o in bpy.data.objects if CLE in o and o.type == "MESH" and scenes(o)]


def reglages(d, planche):
    """[(où, nom, genre, valeur de départ, éléments)] de ce que joue le calque : les entrées de la state machine, le ViewModel, et la souris si on l'a demandée"""
    sorte, n = d["sorte"], d["n"]
    vm = rive_moteur.valeurs(d["src"], d["board"], d["inst"]) if d.get("inst", -1) >= 0 else {}
    m = next((x for i, x in enumerate(planche["machines"]) if (i == n if sorte == 2 else sorte == 0 and x["name"] == planche["default"])), None)
    return [(0, q["path"], q["type"], q["value"], []) for q in (m["inputs"] if m else ())] + [(1, q["path"], q["type"], vm.get(q["path"], q["value"]), q.get("items", [])) for q in planche["values"]] \
        + ([(ou, nom, genre, [x / 2 for x in d["taille"]] if genre == "point" else 0, []) for ou, nom, genre in rive_options.SOURIS] if d.get("souris") else [])


def controle(o, i, genre, v, elements):
    """Donne au contrôle i la valeur de départ du fichier"""
    kind, key = GENRES[genre]
    p = fx_pile.prop(i, key)
    if genre == "color":
        c = int(v)
        o[p] = (*(linear((c >> k & 255) / 255) for k in (16, 8, 0)), (c >> 24 & 255) / 255)
    elif genre == "point":
        o[p], o[fx_pile.prop(i, "py")] = map(float, v)
    elif genre == "enum":
        o[fx_pile.prop(i, "elements")] = "\n".join(elements)
        o[p] = int(v) + 1
    else:
        o[p] = str(v) if genre == "string" else float(v)


def intact(o, i, genre, depart):
    """Ce contrôle est-il encore comme le fichier l'a donné ?"""
    p = fx_pile.path(i, GENRES[genre][1])
    if p[2:-2] not in o or T().curves_for(o, p) or o.animation_data and any(c.data_path == p for c in o.animation_data.drivers):
        return False
    v = o[p[2:-2]]
    if genre == "point":
        return [round(v, 3), round(o[fx_pile.prop(i, "py")], 3)] == [round(x, 3) for x in depart]
    return valeur(genre, list(v) if genre == "color" else [v]) == (str(depart) if genre == "string" else round(depart, 5) if genre == "number" else int(depart))


def cle(ou, nom, genre):
    """Ce qui reconnaît un contrôle. Ceux de la souris ne viennent pas du fichier : leur nom change avec la langue de l'interface"""
    return ou, None if ou == 2 else nom, genre


def accorde(context, o, d):
    """Les contrôles du calque suivent ce que joue le fichier. Ceux qui existent encore gardent leur valeur, leurs clés et leur nom ; ceux qu'on n'a pas touchés suivent le fichier → combien n'ont pas trouvé de place"""
    veut = reglages(d, rive_moteur.contenu(d["src"])[d["board"]])
    vierges = {i for i, _ou, _nom, genre, v in d["regles"] if any(n == i for n, _k, _on in fx_pile.stack(o)) and intact(o, i, genre, v)}
    a = {cle(ou, nom, genre): i for i, ou, nom, genre, _v in d["regles"] if any(n == i for n, _k, _on in fx_pile.stack(o))}
    for k, i in a.items():
        if k not in {cle(*q[:3]) for q in veut}:
            fx.drop(o, i)
            fx.save(o, [s for s in fx_pile.stack(o) if s[0] != i])
    d["regles"], reste = [], 0
    for ou, nom, genre, v, elements in veut:
        i = a.get(cle(ou, nom, genre))
        if i is None:
            i = fx.add(context, o, GENRES[genre][0], WIDE)
            if i is None:
                reste += 1
                continue
            fx_pile.rename(o, i, nom)
            controle(o, i, genre, v, elements)
        elif i in vierges:
            controle(o, i, genre, v, elements)
        d["regles"].append([i, ou, nom, genre, v])
    o.update_tag()
    return reste


# ---------------------------------------------------------------- le temps et les valeurs
def longueur(o, scene):
    """Combien d'images il faut : jusqu'au bout de la compo, ou jusqu'où va le remappage"""
    if "ak_remap" in o:
        K = [k.co.y for c in T().curves_for(o, remap.PATH) for k in c.keyframe_points] or [o["ak_remap"]]
        n = max(K) * o["ak_fps"] + 1
    else:
        n = (scene.frame_end + 1 - o["ak_start"]) * 100 / max(1, o.get("ak_stretch", 100))
    return max(1, min(MAX, math.ceil(n - .001)))


def valeur(genre, L):
    if genre == "color":
        r, g, b = (round(srgb(x) * 255) for x in L[:3])
        return round(min(1, max(0, L[3])) * 255) << 24 | r << 16 | g << 8 | b
    if genre == "string":
        return str(L[0])
    return round(float(L[0]), 5) if genre in {"number", "px", "py"} else int(L[0] >= .5) if genre in {"boolean", "trigger"} else max(0, round(L[0]) - 1)


def colonne(o, i, genre, depart, frames):
    """Un réglage à chacune de ces images de la compo. Une expression n'est pas encore suivie : le réglage garde sa valeur de départ"""
    p = fx_pile.path(i, GENRES[genre][1])
    if genre == "point":
        return list(zip(colonne(o, i, "px", depart[0], frames), colonne(o, i, "py", depart[1], frames)))
    v = o.get(p[2:-2])
    if v is None or o.animation_data and any(c.data_path == p for c in o.animation_data.drivers):
        return [depart if genre in {"number", "string", "px", "py"} else int(depart)] * len(frames)
    L = list(v) if genre == "color" else [v]
    C = {} if genre == "string" else {c.array_index: c for c in T().curves_for(o, p)}
    if not C:
        return [valeur(genre, L)] * len(frames)
    return [valeur(genre, [C[k].evaluate(f) if k in C else x for k, x in enumerate(L)]) for f in frames]


def partie(o, d, scene, n):
    """Tout ce qu'il faut pour calculer les n images, sans Blender"""
    ips, pas = scene.render.fps / scene.render.fps_base, o.get("ak_stretch", 100) / 100
    frames = [o["ak_start"] + i * pas for i in range(n)]
    R = d["regles"]
    table = list(zip(*(colonne(o, i, genre, v, frames) for i, _ou, _nom, genre, v in R))) if R else [()] * n
    t = [max(1, round(x * d["def"])) for x in d["taille"]]
    depart = [(ou, nom, genre, None if genre == "point" else v if genre in {"number", "string"} else int(v)) for _i, ou, nom, genre, v in R]
    joue, facon = (d["board"], d["sorte"], d["n"]), rive_options.facon(d, rive_moteur.contenu(d["src"])[d["board"]])
    base = repr((rive_moteur.marque(d["src"]), joue, t, round(ips, 4), depart)) + ("" if facon == (None, -1, -1) else repr(facon))
    return rive_moteur.Partie(d["id"], d["src"], joue, t, ips, depart, table, base, dossier(d["id"]), facon)


# ---------------------------------------------------------------- les images
def dossier(ident):
    """Là où l'atelier écrit : le dossier du kit, à part du projet. À l'enregistrement, tout est copié à côté du projet"""
    if ident and not re.fullmatch(r"[0-9a-f]{10}", ident):      # lu dans un projet, il devient un nom de dossier
        raise ValueError("calque Rive abîmé")
    return rangement.dossier(os.path.join("rive", ident))


def lu(rep):
    try:
        with open(os.path.join(rep, SUIVI), encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return []


def ecrit(ident):
    with open(os.path.join(dossier(ident), SUIVI), "w", encoding="utf-8") as f:
        json.dump(_suivi.get(ident, []), f)


def double(a, b):
    """b devient la même image que a, sans prendre de place si le disque le permet"""
    if os.path.exists(b):
        os.remove(b)
    try:
        os.link(a, b)
    except OSError:
        shutil.copyfile(a, b)


def suivi(o, d):
    """Ce que montre chaque image de l'atelier. Projet venu d'ailleurs : elles repartent de celles rangées à côté de lui"""
    k = d["id"]
    if k not in _suivi:
        rep, img = dossier(k), image_node(o).image
        _suivi[k] = lu(rep)
        ici = os.path.dirname(bpy.path.abspath(img.filepath))
        if not _suivi[k] and os.path.isdir(ici) and not os.path.samefile(ici, rep):
            _suivi[k] = lu(ici)
            for i in range(len(_suivi[k])):
                a = os.path.join(ici, f"{i + 1:04d}.png")
                shutil.copyfile(a, os.path.join(rep, f"{i + 1:04d}.png")) if os.path.isfile(a) else _suivi[k].__setitem__(i, "")
    return _suivi[k]


def montre(o, rep, relatif=False):
    """Le calque lit les images de ce dossier. relatif : le projet et ses images peuvent changer de place ensemble"""
    img, p = image_node(o).image, os.path.join(rep, "0001.png")
    if relatif and bpy.data.filepath:                   # un projet jamais enregistré : Blender s'en charge lui-même
        try:
            p = bpy.path.relpath(p)
        except ValueError:                              # sur un autre disque (Windows)
            pass
    if img.filepath != p:
        img.filepath = p
        o.update_tag()


def verifie(o, scene, tete=None):
    """Compare ce que le calque doit montrer à ce que montrent ses images, et confie à l'atelier celles qui ont changé"""
    d = fiche(o)
    if d is None or rive_moteur.lib() is None or not rive_moteur.marque(d["src"]):
        return                                          # le fichier ou le lecteur manque : le calque garde ses images
    n = longueur(o, scene)
    p = partie(o, d, scene, max(n, int(o["ak_n"])) if n <= o["ak_n"] else n)
    if _vues.get(d["id"], (None,))[0] == p.marques:
        return
    jumeau = _vues.get(d["id"], (None, ""))[1]
    if jumeau and jumeau != o.name and jumeau in bpy.data.objects and (fiche(bpy.data.objects[jumeau]) or {}).get("id") == d["id"]:
        separe(o, d)                                    # la copie d'un calque Rive, à qui on vient de donner d'autres réglages
        p.cle, p.dossier = d["id"], dossier(d["id"])
    S = suivi(o, d)
    _vues[d["id"]] = p.marques, o.name
    faux = [i for i, m in enumerate(p.marques) if i >= len(S) or S[i] != m]
    if not faux:
        return
    for i in range(len(S), len(p.marques)):             # en attendant son tour, une image toute neuve montre la dernière connue
        if S:
            double(p.fichier(len(S) - 1), p.fichier(i))
        S.append("")
    for i in faux:
        S[i] = ""
    ecrit(d["id"])
    if len(p.marques) > o["ak_n"]:
        o["ak_n"] = len(p.marques)
    montre(o, p.dossier)
    vue = scene.frame_current if tete is None else tete
    rive_atelier.confie(p, faux, max(0, min(len(p.marques) - 1, int((vue - o["ak_start"]) * 100 / max(1, o.get("ak_stretch", 100))))))
    if not bpy.app.timers.is_registered(_releve):
        bpy.app.timers.register(_releve, first_interval=.02)


def separe(o, d):
    """Cette copie reçoit ses propres images"""
    a, d["id"] = dossier(d["id"]), uuid.uuid4().hex[:10]
    b = dossier(d["id"])
    for nom in os.listdir(a):
        if nom.endswith((".png", ".json")):
            shutil.copyfile(os.path.join(a, nom), os.path.join(b, nom))
    note(o, d)
    if o.data.users > 1:                                # une copie liée : sa matière est rangée dans la forme
        o.data = o.data.copy()
    bind(o)
    montre(o, b)


def releve():
    """Les images prêtes : on le note, et Blender les relit"""
    ids = {}
    for k, i, m in rive_atelier.releve():
        S = _suivi.setdefault(k, [])
        if i < len(S):
            S[i] = m
            ids.setdefault(k, set()).add(i)
    if not ids:
        return False
    for o in calques():
        d = fiche(o)
        if d and d["id"] in ids:
            img = image_node(o).image
            img["ak_vu"] = hashlib.md5("".join(_suivi[d["id"]]).encode()).hexdigest()       # l'aperçu en mémoire voit ainsi que les images ont changé
            relit(img)
            for w in bpy.context.window_manager.windows:
                for a in w.screen.areas:
                    a.tag_redraw()
    for k in ids:
        if not rive_atelier.occupe(k):
            ecrit(k)
    return True


def _releve():
    _pris[0] = True
    try:
        releve()
    finally:
        _pris[0] = False
    return .1 if rive_atelier.occupe() or rive_atelier._faites else None


def finit():
    """Tout calculer maintenant : avant un rendu ou un enregistrement"""
    for o in calques():
        verifie(o, scenes(o)[0])
    rive_atelier.attend()
    _pris[0] = True
    try:
        releve()
    finally:
        _pris[0] = False


# ---------------------------------------------------------------- importer, remplacer, choisir
def ajoute(context, path):
    """Un .riv devient un calque de la compo → (calque, réglages restés sans contrôle)"""
    B, scene = rive_moteur.contenu(path), context.scene
    if not B:
        raise RuntimeError(f"Rien à jouer dans {os.path.basename(path)}")
    b = next((i for i, x in enumerate(B) if x["machines"] or x["animations"] or x["default"]), 0)
    d = {"id": uuid.uuid4().hex[:10], "src": path, "board": b, "sorte": 0, "n": 0, "taille": [B[b]["w"], B[b]["h"]], "def": 1.0, "regles": [], "lie": 1}
    rep = dossier(d["id"])
    q = rive_moteur.Partie(d["id"], path, (b, 0, 0), [max(1, round(x)) for x in d["taille"]], 1, [], [()], "", rep)
    rive_moteur.a_part(rive_moteur._lit, path, lambda f: q.passe(f, [0], lambda i: None))
    n = max(1, scene.frame_end + 1 - scene.frame_current)
    for i in range(1, n):
        double(q.fichier(0), q.fichier(i))
    _suivi[d["id"]] = [""] * n
    o = footage.add_image(context, q.fichier(0), True)
    o.name = o.data.name = o.material_slots[0].material.name = image_node(o).image.name = os.path.splitext(os.path.basename(path))[0]
    reste = accorde(context, o, d)
    note(o, d)
    verifie(o, scene)
    return o, reste


def change(context, o, **neuf):
    """Autre fichier (src), autre artboard (board), autre chose à jouer (sorte, n), autre définition (def), autre façon de jouer (rive_options). Le calque garde sa place, ses clés et ses effets → réglages sans contrôle"""
    d = {k: v for k, v in {**fiche(o), **neuf}.items() if v is not None}
    if "src" in neuf or "board" in neuf:                # une instance appartient à son artboard
        d.pop("inst", None)
    if neuf.keys() & {"src", "board", "sorte", "n", "inst"}:
        d["lie"] = 1
    B = rive_moteur.contenu(d["src"])
    d["board"] = min(d["board"], len(B) - 1)
    b = B[d["board"]]
    if d["sorte"] and d["n"] >= len(b["animations" if d["sorte"] == 1 else "machines"]):
        d["sorte"] = d["n"] = 0
    w, h = d.get("boite") or (b["w"], b["h"])
    if d["taille"] != [w, h]:
        d["taille"] = [w, h]
        if o.data.users > 1:
            o.data = o.data.copy()
        X, Y = ((max(v.co[k] for v in o.data.vertices) - min(v.co[k] for v in o.data.vertices)) / 2 or 1 for k in (0, 1))      # l'ancrage n'est pas forcément au milieu
        for v in o.data.vertices:
            v.co.x, v.co.y = v.co.x / X * w / PX / 2, v.co.y / Y * h / PX / 2
        o.data.update()
    reste = accorde(context, o, d)
    note(o, d)
    verifie(o, context.scene)
    return reste


# ---------------------------------------------------------------- suivre
def guette(context):
    """Les .riv réexportés pendant qu'on travaille : leurs calques suivent tout de suite, contrôles compris → les calques refaits"""
    out = []
    for o in calques():
        d = fiche(o)
        m = rive_moteur.marque(d["src"]) if d else ""
        if not m or _lus.get(d["id"]) == m:
            continue
        try:
            veut = reglages(d, rive_moteur.contenu(d["src"])[d["board"]])
        except (RuntimeError, OSError, IndexError):     # encore en train de s'écrire, ou l'artboard n'y est plus : au prochain passage
            continue
        if d["id"] in _lus or {q[:3] for q in veut} != {tuple(q[1:4]) for q in d["regles"]}:
            change(context, o)
            out.append(o)
        _lus[d["id"]] = m
    return out


def _guette():
    if rive_moteur.lib() is None:
        return None
    if not _pris[0] and not bpy.app.is_job_running("RENDER"):
        _pris[0] = True
        try:
            guette(bpy.context)
        except ReferenceError:
            pass
        finally:
            _pris[0] = False
    return 2.0


@bpy.app.handlers.persistent
def _watch(scene, *_a):
    if _pris[0] or not hasattr(scene, "objects") or not in_comp(scene) or bpy.app.is_job_running("RENDER"):
        return
    _pris[0] = True
    try:
        for o in scene.objects:
            if CLE in o and o.type == "MESH":
                verifie(o, scene)
    except ReferenceError:
        pass
    finally:
        _pris[0] = False


@bpy.app.handlers.persistent
def _avant(*_a):
    finit()


@bpy.app.handlers.persistent
def _range(path="", *_a):
    """À l'enregistrement, les images vont à côté du projet : il s'ouvre et se rend ailleurs, avec ou sans le kit"""
    if not path or not isinstance(path, str) or projet_liens.COPY or not calques():     # « Rassembler » a déjà copié les images, et leurs chemins ne sont pas les nôtres
        return
    finit()
    la = os.path.join(os.path.dirname(path), os.path.splitext(os.path.basename(path))[0] + " - Rive")
    for o in calques():
        k = fiche(o)["id"]
        a, b, S = dossier(k), os.path.join(la, k), _suivi.get(k) or lu(dossier(k))
        if not S:
            continue
        os.makedirs(b, exist_ok=True)
        V = lu(b)
        for i, m in enumerate(S):
            nom = f"{i + 1:04d}.png"
            if i >= len(V) or V[i] != m or not m or not os.path.isfile(os.path.join(b, nom)):
                shutil.copyfile(os.path.join(a, nom), os.path.join(b, nom))
        shutil.copyfile(os.path.join(a, SUIVI), os.path.join(b, SUIVI))
        montre(o, b, True)


@bpy.app.handlers.persistent
def _ouvert(*_a):
    _suivi.clear()
    _vues.clear()
    _lus.clear()
    garde, vieux = {(fiche(o) or {}).get("id") for o in bpy.data.objects if CLE in o}, time.time() - GARDE * 86400
    rep = dossier("")
    for nom in os.listdir(rep):                         # les images d'un projet enregistré sont à côté de lui : celles d'ici peuvent partir
        p = os.path.join(rep, nom)
        if nom not in garde and os.path.isdir(p) and os.path.getmtime(p) < vieux:
            shutil.rmtree(p, ignore_errors=True)


HOOKS = (("depsgraph_update_post", _watch), ("undo_post", _watch), ("redo_post", _watch), ("render_init", _avant), ("save_pre", _range), ("load_post", _ouvert))


def register():
    if sys.platform == "win32":
        rive_moteur.a_ouvrir[0] = lambda p: rangement.copie_de("moteur", p)
    for h, f in HOOKS:
        getattr(bpy.app.handlers, h).append(f)
    bpy.app.timers.register(_guette, first_interval=2, persistent=True)


def unregister():
    for h, f in HOOKS:
        if f in getattr(bpy.app.handlers, h):
            getattr(bpy.app.handlers, h).remove(f)
    for f in (_releve, _guette):
        if bpy.app.timers.is_registered(f):
            bpy.app.timers.unregister(f)
    rive_atelier.ferme()
