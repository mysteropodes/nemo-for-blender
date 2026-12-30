"""Compo posée dans une autre : l'empreinte d'un calque, qui dit s'il a changé d'un côté ou de l'autre"""
import hashlib
import re
import bpy
from mathutils import Matrix
from . import dossier, dossier_effets, jeu, temps_lecture
from .comp_lu import COMP, CROP, FRAME, KNOWN, LINKS, OF, PLAN, TITLE
from .reperes import T
from .decor_marques import MODELE
from .film_marques import SHEET
from .modele3d_copie import NOM, NUMERO


# ---------------------------------------------------------------- l'empreinte d'un calque
PROPS = ("ak_duree", "ak_entree", "ak_sortie", "ak_teinte", "ak_teinte_choisie", "ak_visible", "ak_scale_free", "ak_flou", "ak_shy", "ak_guide", "ak_orient", "ak_masse")
RETARD = "ak_retard"                                    # retard.MARK : le temps d'un rendu, un pilote de passage tient la visibilité
OWN = {"ak_trans", dossier_effets.BACK_BLOC, "ak_fxs", "ak_mats", "ak_vis", dossier.BACK, dossier.KEY, "ak_verrou", "ak_sid", temps_lecture.NOW, temps_lecture.CASE, "ak_eclipse", "ak_aspect", "ak_flou_vu", "ak_web_dit", "ak_natif", "ak_modele", "ak_liens3d", "ak_part", "ak_part_bloc",
       RETARD, PLAN, KNOWN, FRAME, CROP, TITLE, SHEET, jeu.VIEW, jeu.PRINT, *LINKS}                       # ce qui appartient à chaque reflet, ou que le kit recalcule
_fields = {}


def _plain(v):
    if isinstance(v, float):
        return round(v, 5)
    if v is None or isinstance(v, (int, str)):
        return v
    if isinstance(v, bpy.types.ID):
        return v.name
    if hasattr(v, "to_dict"):
        return str(v.to_dict())
    try:
        return [_plain(q) for q in v]
    except TypeError:
        return str(v)


def _rna(x, skip=(), head=""):
    """Les réglages simples d'un objet de Blender, sauf ceux que des clés ou un pilote commandent"""
    t = x.bl_rna.identifier
    if t not in _fields:
        _fields[t] = [p.identifier for p in x.bl_rna.properties if not p.is_readonly and not p.is_runtime and p.identifier not in {"name", "bl_idname"} and p.type in {"BOOLEAN", "INT", "FLOAT", "STRING", "ENUM", "POINTER"}]
    out = []
    for n in _fields[t]:
        if head + n not in skip:
            v = getattr(x, n, None)
            if not isinstance(v, bpy.types.bpy_struct) or isinstance(v, bpy.types.ID):
                out.append(sorted(v) if isinstance(v, set) else _plain(v))
    return out


def _received(p):
    """Réglage d'un effet reçu d'un dossier : numéros 100 et plus"""
    n = p[2:].partition("_")[0]
    return p.startswith("fx") and n.isdigit() and int(n) >= 100


def _moving(x):
    """Ce dessin a-t-il ses propres clés ou pilotes ? Il ne peut alors pas être partagé : chaque reflet le lit à son heure"""
    for q in (x, getattr(x, "shape_keys", None)):
        ad = getattr(q, "animation_data", None)
        if ad is not None and (ad.action or len(ad.drivers)):
            return True
    return False


def _alive(x):
    """Chemins commandés par des clés ou des pilotes"""
    ad = getattr(x, "animation_data", None)
    if ad is None:
        return set()
    return {c.data_path for c in (T().curves_of(x) if ad.action else ())} | {d.data_path for d in ad.drivers}


def _drivers(x):
    out = []
    for d in x.animation_data.drivers if getattr(x, "animation_data", None) else ():
        p = d.data_path
        if temps_lecture.ghost(d) or jeu.mien(d) or p in ('["ak_trans"]', f'["{dossier_effets.BACK_BLOC}"]', f'["{temps_lecture.NOW}"]', f'["{temps_lecture.CASE}"]') or p.startswith('["fx') and _received(p[2:-2]):
            continue
        if p in {"hide_render", f'["{jeu.PRINT}"]'} and RETARD in x:      # sinon chaque rendu ferait recopier le calque de l'autre côté, et depuis le fil du rendu
            continue
        V = [(v.name, [(_plain(t.id), t.data_path) for t in v.targets]) for v in d.driver.variables if not (v.name == "frame" and v.targets[0].data_path.startswith('["ak_'))]
        out.append((p, d.array_index, d.driver.expression, V))
    return out


def _acts(x):
    ad = getattr(x, "animation_data", None)
    return (ad.action.name, ad.action_slot.identifier if ad.action_slot else "") if ad and ad.action else 0


def _paint(m):
    """La matière telle qu'on l'a réglée, sans les nœuds que le kit y ajoute"""
    if m is None:
        return 0
    m = m.get("ak_matiere_de") or m                     # une jumelle ne dit rien de plus que ses réglages, déjà lus sur le calque
    nt, out = m.node_tree, [m.ak_mode, [(k, _plain(m[k])) for k in m.keys() if k not in {"ak_interne", "ak_part_bloc"}]]
    if nt is None:
        return out
    live = _alive(nt)
    for n in nt.nodes:
        if n.name.startswith("AK"):
            continue
        q = [n.name]
        for i, s in enumerate(n.inputs):
            if not s.is_linked and hasattr(s, "default_value") and f'nodes["{n.name}"].inputs[{i}].default_value' not in live:
                q.append((i, _plain(s.default_value)))
        if n.type in {"RGB", "VALUE"} and f'nodes["{n.name}"].outputs[0].default_value' not in live:
            q.append(_plain(n.outputs[0].default_value))
        if n.type == "VALTORGB":
            q += [(round(e.position, 5), _plain(e.color)) for e in n.color_ramp.elements] + [n.color_ramp.interpolation]
        if n.type == "TEX_IMAGE":
            q += [_plain(n.image), n.interpolation]
        out.append(q)
    return out + [_acts(nt)]


def _shape(x):
    """Le dessin : par son nom s'il est partagé, par son contenu s'il a ses propres clés"""
    if x is None:
        return 0
    if not _moving(x):
        return x.name
    live, out = _alive(x), []
    out += _rna(x, live)
    if isinstance(x, bpy.types.Curve) and not isinstance(x, bpy.types.TextCurve):
        for i, s in enumerate(x.splines):
            out.append([s.use_cyclic_u, [] if any(p.startswith(f"splines[{i}]") for p in live) else [_plain(v) for q in s.bezier_points for v in (q.co, q.handle_left, q.handle_right)] + [_plain(q.co) for q in s.points]])
    elif isinstance(x, bpy.types.Mesh):
        out.append([_plain(v.co) for v in x.vertices] if len(x.vertices) < 5000 else len(x.vertices))
    return out + [_acts(x), _acts(getattr(x, "shape_keys", None))]


def _base(o):
    """Le repère d'où part un calque rangé directement dans une compo posée"""
    f = o.parent.get(FRAME) if o.parent is not None and COMP in o.parent and OF not in o.parent else None
    return f.matrix_parent_inverse if f else Matrix()


MOVES = ("location", "rotation_euler", "scale", "delta_scale", "delta_rotation_euler")


def _values(o, live):
    """Les réglages en nombres que lisent les pilotes et les matières : les écrire suffit, rien n'est à refaire. Sauf la qualité d'un flou : elle change les groupes de nœuds"""
    return [k for k in o.keys() if (k == "ak_opacite" or re.match(r"fx\d+_(?!qualite$)", k)) and isinstance(o[k], float) and f'["{k}"]' not in live]


def _decale(o, live):
    """Le décalage posé à la main. Celui d'une expression ou d'un trajet courbe change à chaque image : ce n'est pas un réglage"""
    on = {d.array_index for d in o.animation_data.drivers if d.data_path == "delta_location"} if "delta_location" in live else ()
    return [0.0 if i in on else _plain(o.delta_location[i]) for i in (0, 1)]


def _modele(c):
    """Un modèle 3D : chaque reflet a sa copie du dossier, à son heure. C'est le même tant qu'il vient du même import"""
    return c.get(NUMERO, c.name) if c is not None else 0


def sign(o, here=False, bones=False):
    """Tout ce qui fait ce calque, sauf ce qui dépend de l'endroit où il sert. here : lu comme un reflet, sans l'ancrage de la compo posée qui le tient. bones : sans ce que _write sait recopier"""
    live = _alive(o)
    out, light = [o.type, _acts(o)], _values(o, live) if bones else ()
    for p in MOVES if not bones else ():
        if p not in live:
            out.append(_plain(getattr(o, p)))
        else:                                           # une dimension sur deux peut avoir des clés
            on = {c.array_index for c in [*T().curves_of(o), *o.animation_data.drivers] if c.data_path == p}
            out.append([_plain(v) for i, v in enumerate(getattr(o, p)) if i not in on])
    out += [o.rotation_mode, "" if bones else _decale(o, live), "" if o.parent is None or dossier.is_ctl(o.parent) else (o.parent.name, o.parent_bone)]
    m = (_base(o).inverted_safe() if here else Matrix()) @ o.matrix_parent_inverse if o.parent else Matrix()
    out.append([round(v, 4) + 0.0 for r in m for v in r])
    out += [_plain(getattr(o, p)) for p in PROPS if p not in live]
    out.append(sorted((k, 0 if k in light else _tree(o[k]) if k.startswith(("ak_crb", "ak_vie")) else _modele(o[k]) if k == MODELE else _plain(o[k])) for k in o.keys() if k not in OWN and k not in PROPS and k != "ak_opacity" and f'["{k}"]' not in live and not _received(k)))
    out.append([(_plain(q.obj), _plain(q.coll), q.mode, q.invert, q.op, *((q.nom, q.vu) if q.dessin else ()), *(("exact",) if q.exact else ()), *(("halos",) if q.halos else ())) for q in o.ak_mattes])
    out.append([(_plain(q.obj), _plain(q.coll), q.edge, q.whole, q.off) for q in (o.ak_tl_in, o.ak_tl_out)])
    out.append([(m.name, m.type, _rna(m, live, f'modifiers["{m.name}"].')) for m in o.modifiers if not m.name.startswith("AK ") and m.name not in (temps_lecture.GP, NOM)])
    out.append([(c.name, c.type, _rna(c, live, f'constraints["{c.name}"].')) for c in o.constraints])
    out += [_drivers(o), [_paint(s.material) for s in getattr(o, "material_slots", ())], _shape(o.data)]
    return hashlib.md5(repr(out).encode()).hexdigest()[:16]


def _write(x, n):
    """Recopie de x vers n la position, la rotation, l'échelle et les réglages en nombres qui n'ont pas de clés"""
    live = _alive(x)
    for p in MOVES:
        on = {c.array_index for c in [*T().curves_of(x), *x.animation_data.drivers] if c.data_path == p} if p in live else ()
        a, b = getattr(x, p), getattr(n, p)
        for i, v in enumerate(a):
            if i not in on and b[i] != v:
                b[i] = v
    for i in (0, 1):
        n.delta_location[i] = x.delta_location[i]
    for k in _values(x, live):
        n[k] = x[k]
    n.update_tag()


def _tree(nt):
    """Les courbes et les dégradés d'un effet"""
    ramps = [[(round(e.position, 5), _plain(e.color)) for e in n.color_ramp.elements] for n in getattr(nt, "nodes", ()) if hasattr(n, "color_ramp")]
    return ramps + [[_plain(p.location) for p in c.points] for n in getattr(nt, "nodes", ()) if hasattr(n, "mapping") and hasattr(n.mapping, "curves") for c in n.mapping.curves]
