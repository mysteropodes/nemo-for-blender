"""Ce que la timeline lit et écrit dans un calque : valeurs dans les unités d'After, noms, clés, durée et parent, dossiers et effets compris.
Les fonctions de même nom que dans tl_data et tl_keys y ajoutent les dossiers, les effets et les lignes propres au kit"""
import bpy
from . import ambiance, anchor, au_calme, autokey, axes, caches, decor_marques, decor_objets, drawings, eclairage, expose, folders, fx, fx_table_plus, index, masques, matiere3d, multiparent, pivot_place, precomp, precomp_opacite, remap, reperes, sound, source_text, temps_lecture, tl_data, tl_keys, trace, traj, units
from .units import T, in_comp

LABELS = {q[0]: q[1] for v in fx.FX.values() for q in v[3]}
SHORT = {"noir": "Noirs vers", "blanc": "Blancs vers", "melange": "Mélange", "fond": "Garder fond", "a": "Couleur début", "b": "Couleur fin", "total": "Niveau"}
LABELS.update(SHORT)


def layers(context):
    """La caméra d'une compo 2D n'est qu'un cadrage : After ne la montrerait pas."""
    out = [o for o in tl_data.layers(context) if not (caches.DRAWN in o or o.get("ak_camera") and o.data.type == "ORTHO" or precomp.inner(o) or "ak_os" in o and o.parent and not o.parent.ak_rig.listed)]
    return out + [o for o in scene_layers(context) if precomp.is_ctl(o)]       # les dossiers, eux aussi, ont des clés et une durée


def scene_layers(context):
    return [o for o in tl_data.scene_layers(context) if precomp_opacite.LOW not in o]


def span_of(o, scene):
    """Un dossier sans durée à lui va du premier début à la dernière fin de ses calques"""
    if precomp.is_ctl(o) and not o.ak_duree:
        c = precomp.folder(o, scene)
        return c and folders.span(c, scene) or (scene.frame_start, scene.frame_end)
    return tl_data.span_of(o, scene)


def prepare_opacity(o):
    """Celle d'un dossier se transmet à ses calques : pas de matière sur son contrôle"""
    if decor_marques.ailleurs(o) or decor_marques.modele(o):       # ses matières ne sont pas à nous : on les habille
        neuf = reperes.OPA[2:-2] not in o
        T().ensure_opacity(o)
        return matiere3d.refait(o) if neuf else None
    return T().ensure_opacity(o) if precomp.is_ctl(o) else tl_data.prepare_opacity(o)


def parent_name(o):
    return multiparent.words(o) if multiparent.on(o) else tl_data.parent_name(o)


def attach(child, parent, bone=""):
    if not multiparent.before_set(child, parent, bone):
        return False
    done = tl_data.attach(child, parent, bone) if not anchor.on(child) else anchor.link(child, lambda: tl_data.attach(child, parent, bone))
    if done and precomp.is_ctl(parent):
        child["ak_lien"] = 1                            # parenté voulue, et non simple rangement
    elif done and "ak_lien" in child:
        del child["ak_lien"]
    return done


# ---------------------------------------------------------------- valeurs
def read_value(o, p, i):
    if p.startswith(expose.HEAD):
        return expose.number(o, p, i)
    if p in (trace.PATH, source_text.PATH, drawings.PATH):
        return 0.0
    if p == remap.PATH:
        return float(o.get("ak_remap", 0))
    if p == sound.PATH:
        return float(o.get("ak_db", 0))
    if p == index.PATH:
        return float(index.get(o))
    if p == anchor.PATH:
        return float(anchor.now(o)[i or 0])
    if p.startswith(multiparent.HEAD):
        return multiparent.value(o, multiparent.number(p))
    if p.startswith('["fx'):
        v = o.path_resolve(p)
        return float(v) if isinstance(v, (int, float)) else 0.0
    return units.to_ae(o, p, i, getattr(o, p)[i] + units.bow(o, p, i)) if units.ae(o, p) and i is not None else tl_data.read_value(o, p, i)


def write_value(o, p, i, v):
    if p.startswith(expose.HEAD):
        expose.set_number(o, p, i, v)
        return
    if p in (trace.PATH, source_text.PATH, drawings.PATH):
        return
    if p == remap.PATH:
        o["ak_remap"] = max(0.0, v)
        return
    if p == sound.PATH:
        o["ak_db"] = max(sound.LOW, min(sound.HIGH, v))
        o.update_tag()
        return
    if p == index.PATH:
        index.put(o, v)
        return
    if p == anchor.PATH:
        anchor.put(o, i or 0, v)
        return
    if p.startswith(multiparent.HEAD):
        multiparent.set_value(o, multiparent.number(p), v)
        return
    s = fx.spec(o, p)
    if s:
        if s[2][2] in {fx.F, fx.I}:
            fx.set_param(o, s[0], s[2], v)
        return
    units.set_value(o, p, i, v) if units.ae(o, p) and i is not None else tl_data.write_value(o, p, i, v)


def value_text(p, v):
    return units.show(p, v) if in_comp() and p in {"location", "scale", units.ROT} else units.point(tl_data.value_text(p, v)).replace("%", " %")


def value_cells(o, p):
    if p.startswith(expose.HEAD):
        return expose.words(o, p)
    if p == trace.PATH:
        return []
    if p == drawings.PATH:
        return [(None, drawings.words(o))]
    if p == source_text.PATH:
        s = o.data.body.replace("\n", " ") if o.type == "FONT" else ""
        return [(None, s if len(s) < 13 else s[:12] + "…")]
    if p == remap.PATH:
        return [(None, units.fr(o.get("ak_remap", 0), 2) + " s")]
    if p == sound.PATH:
        return [(None, units.fr(o.get("ak_db", 0)) + " dB")]
    if p == index.PATH:
        return [(None, str(index.get(o)))]
    if p == anchor.PATH:
        return [(i, units.fr(v)) for i, v in zip(units.comps(o, p), au_calme.montre(("ancre", o.session_uid), lambda: anchor.now(o)))]
    if p.startswith(multiparent.HEAD):
        return [(None, units.fr(multiparent.value(o, multiparent.number(p)), 0) + " %")]
    if decor_marques.ailleurs(o) and not p.startswith('["'):
        return [(i, decor_objets.mesure(p, read_value(o, p, i))) for i in units.comps(o, p)] if units.ae(o, p) else tl_data.value_cells(o, p)
    s = fx.spec(o, p)
    if s:
        if s[2][2] == fx.I:
            v, L = o.path_resolve(p), fx.items(o, s[0]) if s[1] == "menu" else ()
            t = L[v - 1] if 0 < v <= len(L) else str(v)
            return [(None, t if len(t) < 13 else t[:12] + "…")]
        return [] if s[2][2] in {fx.C, fx_table_plus.G} else [(None, units.fr(o.path_resolve(p)))]     # une couleur se dessine en pastille, un maillage dans la vue
    return [(i, units.show(p, read_value(o, p, i))) for i in units.comps(o, p)] if units.ae(o, p) else tl_data.value_cells(o, p)


def key_marks(o, path=None, ci=None):
    """Un calque replié garde une barre vide : ses clés ne s'y voient pas et ne s'y attrapent pas"""
    return [] if path is None else tl_keys.key_marks(o, path, ci)


def all_curves(objs):
    """Les dessins des calques 2D passent pour une courbe de plus (voir drawings.py)"""
    objs = list(objs)
    yield from tl_keys.all_curves(objs)
    yield from drawings.curves(objs)


def curves_for(o, path=None, ci=None):
    return list(drawings.curves([o])) if path == drawings.PATH else tl_keys.curves_for(o, path, ci)


def animated(o):
    if decor_marques.ailleurs(o):
        return decor_objets.animees(o)
    return tl_data.animated(o) if not drawings.has(o) else sorted([*tl_data.animated(o), drawings.PATH], key=tl_data._place)


def base_props(o):
    if decor_marques.ailleurs(o):
        return decor_objets.proprietes(o)
    if ambiance.est(o):                                 # une image tout autour : ni place, ni échelle, ni opacité
        return eclairage.montres(o) + expose.paths(o) + fx.paths(o)
    return ([drawings.PATH] if drawings.has(o) else []) + ([anchor.PATH] if in_comp() and pivot_place.able(o) else []) + tl_data.base_props(o) + eclairage.montres(o) + axes.montres(o) + ([trace.PATH] if "ak_trace" in o and o.type == "CURVE" else []) + ([remap.PATH] if "ak_remap" in o else []) + ([sound.PATH] if "ak_son" in o else []) + ([source_text.PATH] if o.type == "FONT" and "ak_texte" in o else []) + ([index.PATH] if index.KEY in o else []) + multiparent.paths(o) + expose.paths(o) + fx.paths(o)


def name_of(p, ci=None):
    if p == trace.PATH:
        return "Tracé"
    if p == drawings.PATH:
        return "Dessins"
    if p == source_text.PATH:
        return "Texte source"
    if p == remap.PATH:
        return "Remappage temporel"
    if p == sound.PATH:
        return "Niveaux audio"
    if p == index.PATH:
        return "Index"
    if p == anchor.PATH:
        return "Point d'ancrage"
    if p in eclairage.NOMS:
        return eclairage.NOMS[p]
    if p.startswith('["' + axes.TETE):
        return axes.nom(p)
    if p in decor_objets.NOMS:
        return decor_objets.NOMS[p]
    if p.startswith(multiparent.HEAD):
        return f"Influence {multiparent.number(p)}"
    if p.startswith('["fx'):
        key = p[4:-2].partition("_")[2]
        return LABELS.get(key, key)
    return tl_data.name_of(p, ci)


def drag_step(p, o=None):
    if o is not None and p == "location" and decor_marques.ailleurs(o):
        return decor_objets.pas(bpy.context.scene)
    if p.startswith('["fx'):
        return .5
    if p == remap.PATH:
        return .04
    if p in (sound.PATH, index.PATH):
        return .1
    return {"location": 1.0, anchor.PATH: 1.0, "scale": 0.5}.get(p, 0.5) if in_comp() and not p.startswith("pose") else tl_data.drag_step(p)


def splits(o, p):
    return p not in (trace.PATH, remap.PATH, sound.PATH, source_text.PATH, index.PATH, anchor.PATH, drawings.PATH) and not p.startswith(('["fx', multiparent.HEAD, expose.HEAD)) and not (units.ae(o, p) and len(units.comps(o, p)) < 2) and tl_data.splits(o, p)


def key_apart(context, o, p, i, f=None):
    """Dans un dossier remappé : la clé va à l'heure du dossier, ou à l'image f du calque. None : ce calque est à l'heure de la compo"""
    s = context.scene
    if not isinstance(o, bpy.types.Object) or not temps_lecture.chain(s, o):
        return None
    if f is None:
        f = temps_lecture.case(temps_lecture.clock(s, s.frame_current)(o))
        if f == s.frame_current:
            return None
    old = T().curves_for(o, p)
    if not old and not autokey.every(s):
        return False
    for q in sorted({c.array_index for c in old}) if i is None and old and p in T().split_of(o) else [i]:
        o.keyframe_insert(p, frame=f) if q is None or units.ae(o, p) and p not in T().split_of(o) else o.keyframe_insert(p, index=q, frame=f)
    fx.hold(o, p, f)
    return True


def key_if_animated(context, o, p, i):
    """After pose une clé sur toute la propriété, sauf si ses dimensions sont séparées."""
    if p == drawings.PATH:
        return False
    if decor_marques.ailleurs(o):                       # un objet 3D suit l'image de la compo, et ses axes se tiennent
        return bool(T().curves_for(o, p) or autokey.every(context.scene)) and tl_data.add_key(o, p, None, context.scene.frame_current)
    r = key_apart(context, o, p, i)
    if r is not None:
        return r
    if units.in_comp() and not autokey.every(context.scene) and not any(fc.data_path == p for fc in T().curves_of(o)):
        return False                                    # ni chronomètre, ni « Tout animer »
    if units.ae(o, p) and p in T().split_of(o) and not autokey.every(context.scene):      # chaque axe a son chronomètre
        P = [q for q in units.comps(o, p) if i in (None, q) and T().curves_for(o, p, q)]
        for q in P:
            tl_data.key_if_animated(context, o, p, q)
        return bool(P)
    if p == anchor.PATH:
        anchor.ensure(o)
        i = None
    r = tl_data.key_if_animated(context, o, p, None if units.ae(o, p) and p not in T().split_of(o) else i)
    if r and p == "location" and traj.on(o):
        traj.settle(o)
    return r


def smooth(objs, *a):
    traj.guard(objs)
    return tl_keys.smooth(objs, *a)


def _held(pairs):
    """Le garde peut refaire les clés d'un chemin courbe, et celles qu'on tenait ne valent plus rien : les reprendre à leur image"""
    at = [(fc, k.co.x) for fc, k in pairs]
    traj.guard(T().picked_layers(bpy.context))
    return [(fc, k) for fc, x in at for k in fc.keyframe_points if abs(k.co.x - x) < tl_keys.BY_FRAME]


def set_shape(pairs, kind):
    return tl_keys.set_shape(_held(pairs), kind)


def flip_shape(pairs):
    return tl_keys.flip_shape(_held(pairs))


def give_span(o, scene):
    if precomp.is_ctl(o) and not o.ak_duree:
        T().set_span(o, *span_of(o, scene))
        o.ak_duree = True
        return
    tl_data.give_span(o, scene)


def move_span(o, delta, with_keys):
    """Un dossier se déplace dans le temps avec tout ce qu'il contient"""
    s = bpy.context.scene
    for x in precomp.spread([o], s) if precomp.is_ctl(o) else [o]:
        if precomp.is_ctl(x) and not x.ak_duree:
            if with_keys:
                T().move_keys([x], delta)
            continue
        give_span(x, s)
        tl_data.move_span(x, delta, with_keys)


def move_keys(objs, delta):
    """Quand un calque se déplace avec ses clés, sa vidéo suit"""
    objs = list(objs)
    tl_keys.move_keys(objs, delta)
    if delta:
        remap.shift(objs, delta)


def pick(context, objs, extend=False):
    objs = list(objs)
    loin = [o for o in objs if decor_marques.ailleurs(o)]
    if loin:                                            # un objet 3D : aucun calque ne reste choisi, sauf à en ajouter
        decor_objets.choisir(context.scene, loin, extend)
        objs = [o for o in objs if o not in loin]
    elif not extend:
        decor_objets.lache(context.scene)
    return tl_data.pick(context, list(dict.fromkeys(masques.aim(o) for o in objs if not o.hide_select)), extend)       # un masque se choisit avec son calque
