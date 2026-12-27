"""Ce que l'IA a le droit de faire, et rien d'autre : lire le projet, lancer un script enfermé, poser un effet, animer un texte, poser un média joint, voir une image.
Aucun outil ne lit ni n'écrit un fichier de la personne, ne lance de programme, n'exporte, n'enregistre ni n'exécute de Python. Tout tourne dans le fil principal."""
import json
import os
import re
import tempfile
import uuid
import bpy
from . import agent_medias, export, fx, fx_pile, fx_table, js, reperes, script_reperes, scripts, viewer
from .reperes import T, in_comp
from .shapes2d import to_linear
from .text_prets import PRESETS, animate

COTE_VUE = 1024                                         # le plus grand côté de l'image rendue pour l'IA
AIDE = "function couleur(h){h=(''+h).replace('#','');if(h.length==3)h=h.replace(/(.)/g,'$1$1');return [0,2,4].map(function(i){var v=parseInt(h.substr(i,2),16)/255;return v<=.04045?v/12.92:Math.pow((v+.055)/1.055,2.4)})};"
PLACE = {}                                              # médias joints à cette conversation : nom → chemin


class Rate(Exception):
    """Ce qu'on répond à l'IA quand un outil n'aboutit pas"""


def lu():
    """La consigne et les outils, tels qu'ils partent"""
    with open(os.path.join(os.path.dirname(__file__), "agent_consigne.json"), encoding="utf-8") as f:
        d = json.load(f)
    O = d["outils"]
    s = next(o for o in O if o["nom"] == "texte_anime")
    s["recoit"]["properties"]["style"] = {"type": "string", "enum": list(PRESETS), "description": ", ".join(f"{k} : {v[0]}" for k, v in PRESETS.items())}
    return "\n".join(d["consigne"]), O


# ---------------------------------------------------------------- un script enfermé
PERMIS = {"comps", "active", "medias", "newcomp", "delcomp", "open", "cget", "cput", "layers", "select", "add", "precomp", "menu", "run", "marks", "mark", "unmark", "effects", "note",
          "fx", "addfx", "canfx", "fxput", "target", "settarget", "font", "setfont", "get", "put", "parent", "lmarks", "lmark", "lunmark", "move", "dup", "del", "rect", "mat", "matte", "pose", "content", "setcontent", "mask", "maskset",
          "val", "keys", "set", "setat", "unkey", "expr", "setexpr", "exprs", "ease", "setease", "interp", "setinterp", "auto", "tan", "settan", "smooth", "rove", "keysel", "selected", "revealed"}
MENU = {18, 19, 20, 21, 23, 2004, 2080}                 # couper, copier, coller, effacer, tout choisir, ne rien choisir, dupliquer
VIDE = {"stat": [0, 0, 0], "list": [], "setting": "", "env": None, "file": None, "home": "", "places": {}, "sleep": None}      # un script les demande parfois sans y penser : rien à y lire


def medias():
    """Ce qui peut devenir un calque : nom → chemin. Les fichiers joints, et ceux qui sont déjà dans le projet"""
    d = {}
    for i in bpy.data.images:
        if i.filepath and i.source in {"FILE", "MOVIE"} and i.type != "RENDER_RESULT":
            d.setdefault(bpy.path.basename(i.filepath.replace("\\", "/")), bpy.path.abspath(i.filepath, library=i.library))
    return {**d, **PLACE}


class Enferme(scripts.Run):
    """Un script de l'IA : ce qui n'est pas dans PERMIS est refusé, y compris ce que le kit apprendra plus tard"""

    def __init__(self, code):
        self.faites, self.connus = set(), medias()
        super().__init__("agent.jsx", False, code)

    def _host(self, op, *a):
        if self.stop:
            raise scripts.Closed("")
        if op == "path":
            return str(a[0] or "").replace("\\", "/").split("/")[-1]
        if op in VIDE:
            return False if op == "setting" and a[0] == "has" else [1, 0, 0] if op == "stat" and a[0] in self.connus else VIDE[op]
        if op not in PERMIS:
            raise ValueError(f"« {op} » n'est pas permis à l'agent : ni fichier, ni réseau, ni fenêtre, ni export")
        if op == "run" and a[0] not in MENU:
            raise ValueError("Cette commande de menu n'est pas permise à l'agent")
        if op == "delcomp" and a[0] not in self.faites:
            raise ValueError("Un script ne peut supprimer que les compositions qu'il a créées")
        if op == "add" and a[1] == "MEDIA":
            p = self.connus.get(str((a[2] or {}).get("path") or ""))
            if not p:
                raise ValueError("Ce média n'est ni joint, ni dans le projet")
            a = (a[0], a[1], {**a[2], "path": p})
        r = super()._host(op, *a)
        if op == "newcomp":
            self.faites.add(r)
        if op == "medias":
            r = [[q[0], q[1], os.path.basename(q[2].replace("\\", "/")), *q[3:]] for q in r]
        return r


def script(a):
    code = str(a.get("code") or "")
    if not code.strip():
        raise Rate("Le script est vide")
    if not js.available():                              # charge aussi le moteur, avant le fil du script
        raise Rate("Le moteur JavaScript du kit manque sur cette machine")
    script_reperes.notes.clear()
    r = Enferme(AIDE + code)
    try:
        r.start()
        d = {"erreur": r.err or None, "journal": [str(x)[:500] for x in r.log], "sans_equivalent": list(script_reperes.notes)[:12]}
        if r.ui or r.wait:
            d["erreur"] = d["erreur"] or "Un script de l'agent ne peut pas ouvrir de fenêtre"
    finally:
        r.close()
        _range()
    if d["erreur"]:
        raise Rate(json.dumps(d, ensure_ascii=False))
    return d


def _range():
    from . import script_host
    script_host.tidy()


# ---------------------------------------------------------------- lire
def compos():
    return [s for s in bpy.data.scenes if in_comp(s) and not reperes.backstage(s)]


def compo(a):
    """La compo demandée, ouverte : les commandes du kit agissent sur celle qu'on voit"""
    n, L, w = a.get("compo"), compos(), bpy.context.window_manager.windows[0]
    s = next((s for s in L if s.name == n), None) if n else w.scene if w.scene in L else None
    if s is None:
        raise Rate((f"Pas de compo « {n} »" if n else "Aucune compo n'est ouverte") + f". Il y a : {', '.join(s.name for s in L) or 'aucune'}")
    if w.scene != s:
        w.scene = s
    return s


def calque(a, s):
    n, L = str(a.get("sur") or ""), script_reperes.order(s)
    o = next((o for o in L if o.name == n), None)
    if o is None and n:                                 # Blender numérote un nom déjà pris ailleurs : « Titre » devient « Titre.001 »
        P = [q for q in L if re.fullmatch(re.escape(n) + r"\.\d{3}", q.name)]
        o = P[0] if len(P) == 1 else None
    if o is None:
        raise Rate(f"Pas de calque « {n} » dans « {s.name} ». Il y a : {', '.join(o.name for o in L[:60]) or 'aucun'}")
    if o.hide_select:
        raise Rate(f"« {n} » est verrouillé : la personne l'a protégé")
    return o


def _calque(o, s):
    t = T()
    d = {"nom": o.name, "type": "TEXTE" if o.type == "FONT" else "CALQUE D'EFFETS" if o.get("ak_adjust") else o.type, "images": list(t.span_of(o, s)), "position": [round(o.ak_x, 1), round(o.ak_y, 1)],
         "echelle": [round(o.ak_sx, 1), round(o.ak_sy, 1)], "rotation": round(o.ak_r, 1), "opacite": round(o.get("ak_opacite", 100.0), 1)}
    if o.parent:
        d["parent"] = o.parent.name
    if o.type == "FONT":
        d["texte"] = o.data.body[:300]
    if o.hide_select:
        d["verrouille"] = True
    E = [{"numero": i, "sorte": k, "nom": fx_table.FX[k][0], **({} if on else {"eteint": True})} for i, k, on in fx_pile.stack(o) if k in fx_table.FX]
    K = {}
    for c in t.curves_of(o):
        K.setdefault(c.data_path, set()).update(round(q.co.x) for q in c.keyframe_points)
    return {**d, **({"effets": E} if E else {}), **({"cles": {p: sorted(v)[:40] for p, v in K.items()}} if K else {})}


def projet(a):
    w, L = bpy.context.window_manager.windows[0], compos()
    n, avant, out = a.get("compo"), w.scene, []
    try:
        for s in L:
            if n and s.name != n:
                continue
            w.scene = s                                 # les positions se lisent dans la compo ouverte
            C = script_reperes.order(s)
            out.append({"compo": s.name, "taille": [s.render.resolution_x, s.render.resolution_y], "images_par_seconde": round(s.render.fps / s.render.fps_base, 3), "images": [s.frame_start, s.frame_end], "calques": [_calque(o, s) for o in C[:120]],
                        **({"calques_non_montres": len(C) - 120} if len(C) > 120 else {})})
    finally:
        w.scene = avant
    if n and not out:
        raise Rate(f"Pas de compo « {n} ». Il y a : {', '.join(s.name for s in L) or 'aucune'}")
    return {"compo_ouverte": avant.name if avant in L else None, "image_affichee": avant.frame_current, "calques_choisis": [o.name for o in script_reperes.order(avant) if o.select_get()] if avant in L else [], "medias": sorted(medias())[:80], "compos": out}


def effets(a):
    mot = str(a.get("mot") or "").lower().strip()
    if not mot:
        return {v[1]: [q[0] for q in fx_table.FX.values() if q[1] == v[1]] for v in fx_table.FX.values()}
    L = [{"sorte": k, "nom": v[0], "famille": v[1], "calque_d_effets_seulement": v[2] == "A", "reglages": [{"cle": q[0], "nom": q[1], "depart": q[3] if len(q) > 3 else None, "bornes": list(q[4:6])} for q in v[3]]}
         for k, v in fx_table.FX.items() if mot in " ".join((k, v[0], v[1], *fx_pile.spoken(k))).lower()]
    if not L:
        raise Rate("Aucun effet ne porte ce mot. Essayer un mot plus court, ou vide pour la liste des noms")
    return L[:12] if len(L) <= 12 else {"trop_d_effets": [(q["sorte"], q["nom"]) for q in L]}


# ---------------------------------------------------------------- faire
def _seul(s, o):
    for x in s.objects:
        if x.select_get() != (x == o):
            x.select_set(x == o)
    bpy.context.view_layer.objects.active = o


def _valeur(q, v):
    if q[2] == fx_table.C:
        if not isinstance(v, str):
            raise Rate(f"« {q[0]} » est une couleur : l'écrire \"#3F6BF5\"")
        h = v.strip().lstrip("#")
        h = "".join(c * 2 for c in h) if len(h) == 3 else h
        try:
            return (*to_linear([int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]), 1.0)
        except ValueError:
            raise Rate(f"« {v} » n'est pas une couleur : l'écrire \"#3F6BF5\"") from None
    return v


def effet(a):
    s = compo(a)
    o, i, k = calque(a, s), a.get("numero"), str(a.get("sorte") or "")
    if i is None:
        k = k if k in fx_table.FX else next((n for n, v in fx_table.FX.items() if v[0].lower() == k.lower()), "")
        if not k:
            raise Rate("Cette sorte d'effet n'existe pas : la chercher avec « effets »")
        if not fx_pile.fits(o, k) and k not in fx_table.CONTROL:
            raise Rate(f"« {fx_table.FX[k][0]} » ne se pose pas sur ce calque" + (". Il va sur un calque d'effets : comp.layers.addSolid puis adjustmentLayer = true" if "A" in fx_table.FX[k][2] else ""))
        _seul(s, o)
        i = fx.add(bpy.context, o, k)
        if i is None:
            raise Rate(f"Ce calque a déjà {fx.SLOTS} effets")
    k = next((n for j, n, _on in fx_pile.stack(o) if j == i), "")
    if not k:
        raise Rate(f"Pas d'effet numéro {i} sur ce calque")
    Q, ici, la = {q[0]: q for q in fx_table.FX[k][3]}, s.frame_current, a.get("reglages") or {}
    if set(la) - set(Q):
        raise Rate(f"Réglages inconnus : {', '.join(sorted(set(la) - set(Q)))}. Il y a : {', '.join(f'{c} ({q[1]})' for c, q in Q.items())}")
    try:
        for c, v in la.items():
            q = Q[c]
            if q[2] == fx_table.L:                      # le nom d'un autre calque
                fx.set_param(o, i, q, calque({"sur": v}, s) if v else None)
            elif isinstance(v, list) and v and all(isinstance(x, dict) and {"image", "valeur"} <= set(x) for x in v):
                for x in v:
                    s.frame_set(int(x["image"]))
                    fx.set_param(o, i, q, _valeur(q, x["valeur"]))
                    o.keyframe_insert(fx_pile.path(i, c), frame=int(x["image"]))
            else:
                fx.set_param(o, i, q, _valeur(q, v))
    except (TypeError, ValueError):
        raise Rate("Une valeur de réglage ne va pas : un nombre, une couleur \"#3F6BF5\", ou des clés {\"image\", \"valeur\"}") from None
    finally:
        s.frame_set(ici)
        T().redraw()
    return {"nom": o.name, "numero": i, "effet": fx_table.FX[k][0]}


def texte_anime(a):
    s = compo(a)
    o, ici = calque(a, s), s.frame_current
    if o.type != "FONT":
        raise Rate("Ce calque n'est pas un texte")
    if a.get("style") not in PRESETS:
        raise Rate(f"Ce style n'existe pas. Il y a : {', '.join(PRESETS)}")
    _seul(s, o)
    try:
        if a.get("image") is not None:
            s.frame_set(int(a["image"]))
        i = animate(bpy.context, o, a["style"], {"mot": 1, "ligne": 2}.get(a.get("par"), 0), a.get("sens") == "disparition")
    finally:
        s.frame_set(ici)
    if i is None:
        raise Rate("Ce calque a déjà trop d'effets pour cette animation")
    return {"nom": o.name, "animation": PRESETS[a["style"]][0]}


def media(a):
    s, d = compo(a), medias()
    p = d.get(str(a.get("nom") or ""))
    if not p:
        raise Rate(f"Pas de média « {a.get('nom')} ». Il y a : {', '.join(sorted(d)) or 'aucun'}")
    try:
        bon = bpy.ops.nemo_kit.place(path=p) == {"FINISHED"}
    except RuntimeError:
        bon = False
    if not bon:
        raise Rate("Ce fichier ne se lit pas")
    o = s.view_layers[0].objects.active
    return {"nom": o.name, "position": [round(o.ak_x, 1), round(o.ak_y, 1)], "echelle": [round(o.ak_sx, 1), round(o.ak_sy, 1)]}


GARDE = ("filepath", "film_transparent", "use_file_extension", "resolution_percentage", "use_border")
FORME = ("media_type", "file_format", "color_mode", "color_depth")


def rend(s, image_):
    """Une image de la compo, avec ses effets et son fond → (genre, base64). Les réglages du rendu et l'image affichée reviennent comme ils étaient"""
    r, m, ici, dans = s.render, s.render.image_settings, s.frame_current, s.ak_dans
    avant, forme = [(k, getattr(r, k)) for k in GARDE], [(k, getattr(m, k)) for k in FORME]
    p = os.path.join(tempfile.gettempdir(), f"nemo_agent_{uuid.uuid4().hex}.png")
    try:
        s.frame_set(image_)
        export.configure(s, "MP4", "")                  # avec le fond de la compo
        m.media_type, m.file_format, m.color_mode, r.filepath = "IMAGE", "PNG", "RGB", p
        r.resolution_percentage = max(1, min(100, int(COTE_VUE * 100 / max(r.resolution_x, r.resolution_y))))
        viewer.before_render(s)
        bpy.ops.render.render(write_still=True, scene=s.name)
        return agent_medias.image(p)
    except RuntimeError as e:
        raise Rate("Cette image n'a pas pu être rendue : " + str(e).strip().splitlines()[-1][:200]) from None
    finally:
        s.pop("ak_avant", None)                         # rétabli ici même, sans attendre viewer
        for q, L in ((m, forme), (r, avant)):
            for k, v in L:
                try:
                    setattr(q, k, v)
                except TypeError:                       # ce réglage n'existe pas dans ce format
                    pass
        s.frame_set(ici)
        if dans and s.ak_dans != dans:                  # le dossier ouvert le reste
            s.ak_dans = dans
            T().refresh_visibility(s)
        if os.path.exists(p):
            os.remove(p)


def image(a):
    s = compo(a)
    n = s.frame_current if a.get("image") is None else int(a["image"])
    if not s.frame_start <= n <= s.frame_end:
        raise Rate(f"La compo va de l'image {s.frame_start} à {s.frame_end}")
    return {"compo": s.name, "image": n}, [rend(s, n)]


FAIT = {"projet": projet, "effets": effets, "script": script, "effet": effet, "texte_anime": texte_anime, "media": media, "image": image}
LIRE = {"projet", "effets", "image"}                    # ne changent rien : pas d'étape d'annulation


def dit(nom, a):
    """L'action, en une ligne, pour la personne"""
    a = a if isinstance(a, dict) else {}
    c = str(a.get("sur") or a.get("nom") or "")[:40]
    if nom == "script":
        return str(a.get("titre") or "")[:90] or "Un script"
    if nom == "image":
        return f"Regarde l'image {a['image']}" if a.get("image") is not None else "Regarde l'image affichée"
    if nom == "effet":
        k = fx_table.FX.get(str(a.get("sorte")), ("Un effet",))[0]
        return f"{k} sur « {c} »" if a.get("numero") is None else f"Règle un effet de « {c} »"
    return {"projet": "Lit le projet", "effets": "Cherche un effet", "texte_anime": f"Anime le texte « {c} »", "media": f"Pose « {c} »"}.get(nom, "Un outil inconnu")


def lance(nom, a):
    """Un outil demandé par l'IA → (texte, images, raté)"""
    if nom not in FAIT:
        return f"Cet outil n'existe pas. Il y a : {', '.join(FAIT)}", [], True
    if a is None:
        return "Ce qui a été donné à l'outil est illisible, sans doute coupé : recommencer, en plus court", [], True
    try:
        r = FAIT[nom](a)
    except Rate as e:
        return str(e), [], True
    except Exception as e:                              # une surprise du kit : l'IA peut essayer autrement, la conversation continue
        print(f"Nemo Kit, agent, {nom} : {type(e).__name__} : {e}")
        return f"L'outil a échoué ({type(e).__name__} : {str(e).strip().splitlines()[-1][:200] if str(e).strip() else ''})", [], True
    r, vues = r if isinstance(r, tuple) else (r, [])
    return json.dumps(r, ensure_ascii=False, default=str)[:60000], vues, False
