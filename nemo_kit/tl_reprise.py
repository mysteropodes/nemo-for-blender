"""Reprise des projets d'avant la 0.7, dont la timeline venait du module AE Timeline.   (renomme : laisser)
Leurs données prennent nos noms à l'ouverture, une seule fois. Les anciennes valeurs restent en place : un retour vers la 0.6 reste possible."""
import re
import bpy
from bpy.app.handlers import persistent
from . import tl_data, tl_vue
from .units import T

OLD = "ae_timeline_"
DATA = dict(q.split(":") for q in """
use_range:ak_duree in:ak_entree out:ak_sortie order:ak_ordre color:ak_teinte color_set:ak_teinte_choisie enabled:ak_visible reveal:ak_montre split:ak_separe
bones_open:ak_os_ouvert bones_list:ak_os_liste open:ak_ouvert show_bars:ak_timeline scroll:ak_defile opacity:ak_opacite m:ak_eclipse disp:ak_aspect""".split())
OPS = dict(q.split(":") for q in """
easy_ease:ease key_velocity:keys_speed set_interp:keys_kind interp_menu:keys_menu layer_to_cti:layer_edge reorder:layer_order split_layer:layer_split stagger:cascade
reveal:reveal set_color:layer_label parent_menu:parent_list parent_pick:parent_set marker_add:marker work_set:work_area tl_copy:keys_copy tl_paste:keys_paste
tl_delete:erase tl_rename:layer_rename tl_select_all:layers_all toggle_graph:graph_switch show_shortcuts:help_keys jump_key:keys_jump nudge:keys_nudge
add_prop_key:key_here work_area:work_fit align_keys:keys_align edit_value:value_type edit_color:label_color marker_rename:marker_name tl_duplicate:duplicate""".split())
NODE = "AE_Timeline_Opacity"
MARK = "ak_repris"
_WORD = re.compile(r"\bae_timeline(?:\.([a-z_]+)|_([a-z_]+))")


def words(s):
    """Un texte d'avant (chemin, expression, bouton, préréglage) avec les noms d'aujourd'hui"""
    if "ae_timeline" not in s and NODE not in s:
        return s
    s = _WORD.sub(lambda m: "nemo_kit." + OPS[m[1]] if m[1] in OPS else DATA.get(m[2], m[0]) if m[2] else m[0], s)
    return s.replace(NODE, tl_data.OPACITY_NODE)


# ---------------------------------------------------------------- les blocs de données
def _old(block):
    """{nom sans préfixe: valeur} de ce qu'AE Timeline avait écrit. Ses propriétés, plus déclarées par personne, restent dans les données internes de Blender"""
    out = {}
    system = getattr(block, "bl_system_properties_get", None)
    for box in (system() if system else None, block):
        if box is not None:
            for k in box.keys():
                if k.startswith(OLD):
                    out.setdefault(k[len(OLD):], box[k])
    return out


def _paths(s):
    """Liste de propriétés : une par ligne ; tout premier format, séparée par des virgules"""
    L = s.split("\n") if "\n" in s else s.split(",")
    return "".join(words(p) + "\n" for p in L if p)


def _block(b, names):
    """Reprend les propriétés déclarées ; une valeur déjà posée chez nous l'emporte"""
    was = _old(b)
    if not was or MARK in b:
        return False
    for k, v in was.items():
        new = DATA.get(k)
        if new in names and new not in b and not (new not in tl_data.READ and b.is_property_set(new)):
            if new in ("ak_montre", "ak_separe"):
                v = _paths(v)
            elif new == "ak_teinte":
                v = tuple(v)[:3]
            else:
                v = type(getattr(b, new))(v)
            setattr(b, new, v)
    b[MARK] = 1
    return was


def _object(o):
    was = _block(o, tl_data.OBJECT)
    if not was:
        return
    if "opacity" in was and tl_data.KEY not in o:
        tl_data.ensure_opacity(o)
        o[tl_data.KEY] = float(was["opacity"])
    if "m" in was and tl_vue.HID not in o:              # sans elle, un calque enregistré hors de sa durée resterait caché pour toujours
        o[tl_vue.HID] = 1
    if "disp" in was and tl_vue.LOOK not in o:
        o[tl_vue.LOOK] = str(was["disp"])


def _scene(s):
    if not _block(s, tl_data.SCENE):
        return
    system = getattr(s, "bl_system_properties_get", None)
    for box in (system() if system else None, s):       # si AE Timeline est encore là, elle ne se dessine pas par-dessus la nôtre
        if box is not None and OLD + "show_bars" in box.keys():
            box[OLD + "show_bars"] = False


# ---------------------------------------------------------------- chemins et nœuds
def _path(s):
    """Un chemin entier : la durée et l'œil sont devenus des données personnalisées"""
    s = words(s)
    return f'["{s}"]' if s in tl_data.READ else s


def _set(owner, name, s, to=words):
    new = to(s)
    if new != s:
        setattr(owner, name, new)


def _drivers(b):
    ad = getattr(b, "animation_data", None)
    for d in ad.drivers if ad else ():
        _set(d, "data_path", d.data_path, _path)
        _set(d.driver, "expression", d.driver.expression)
        for v in d.driver.variables:
            for q in v.targets:
                if q.id is None or q.id.library is None:      # un bloc lié garde ses anciens noms
                    _set(q, "data_path", q.data_path, _path)
                    if q.data_path[2:-2] in tl_data.READ and isinstance(q.id, bpy.types.Object):
                        tl_data.ensure_span(q.id)       # une valeur restée à son défaut n'était écrite nulle part


def _action(a):
    for lay in a.layers:
        for s in lay.strips:
            for bag in getattr(s, "channelbags", ()):
                for fc in bag.fcurves:
                    _set(fc, "data_path", fc.data_path, _path)


def nodes(tree):
    """Noms des nœuds de l'opacité, et nom de la donnée qu'ils lisent"""
    if tree is None:
        return
    for n in tree.nodes:
        if NODE in n.name:
            n.name = words(n.name)
        if NODE in n.label:
            n.label = words(n.label)
        if isinstance(getattr(n, "attribute_name", None), str):
            _set(n, "attribute_name", n.attribute_name)
        for i in n.inputs:
            if i.type == "STRING":
                _set(i, "default_value", i.default_value)
    _drivers(tree)


def material(m):
    nodes(m.node_tree)
    _drivers(m)


def _texts(box, depth=0):
    """Expressions, tangentes, étiquettes : ce que le kit range par chemin de propriété"""
    for k in list(box.keys()):
        if depth == 0 and not k.startswith("ak_"):
            continue
        v = box[k]
        if isinstance(v, str):
            if words(v) != v:
                box[k] = words(v)
        elif hasattr(v, "keys") and not isinstance(v, bpy.types.ID):
            _texts(v, depth + 1)
            for q in [q for q in v.keys() if words(q) != q]:
                v[words(q)] = v[q]
                del v[q]


BLOCKS = ("objects", "meshes", "curves", "metaballs", "armatures", "cameras", "lights", "lattices", "worlds", "materials", "node_groups", "scenes", "collections", "shape_keys",
          "grease_pencils", "grease_pencils_v3", "texts", "images", "sounds", "speakers", "textures", "lightprobes", "volumes", "pointclouds", "hair_curves", "movieclips", "masks", "linestyles", "brushes")


def run():
    """Tout le projet. Ce qui est déjà repris n'est pas retouché, un bloc lié à un autre fichier jamais"""
    D = bpy.data
    with tl_data.quiet():                               # pas de calcul de visibilité tant que tout n'est pas là
        for o in D.objects:
            if o.library is None:
                _object(o)
        for c in D.collections:
            if c.library is None:
                _block(c, tl_data.COLLECTION)
        for s in D.scenes:
            if s.library is None:
                _scene(s)
    for a in D.actions:
        if a.library is None:
            _action(a)
    for kind in BLOCKS:
        for b in getattr(D, kind, ()):
            if b.library is not None:
                continue
            _drivers(b)
            _texts(b)
            if kind == "node_groups":
                nodes(b)
            else:
                nodes(getattr(b, "node_tree", None) if kind != "scenes" or bpy.app.version < (5, 0, 0) else None)


@persistent
def _opened(*_a):
    run()


@persistent
def _joined(*_a):
    """Des blocs viennent d'un autre fichier"""
    run()
    for s in bpy.data.scenes:
        T().refresh_visibility(s)


def _late():
    run()
    return None


def _hooks():
    L = [(bpy.app.handlers.load_post, _opened)]
    if hasattr(bpy.app.handlers, "blend_import_post"):
        L.append((bpy.app.handlers.blend_import_post, _joined))
    return L


def register():
    for L, f in _hooks():
        L.insert(0, f)                                  # avant la visibilité, qui lirait des données à leur défaut
    bpy.app.timers.register(_late, first_interval=.05)  # et avant la sienne


def unregister():
    for L, f in _hooks():
        if f in L:
            L.remove(f)
    if bpy.app.timers.is_registered(_late):
        bpy.app.timers.unregister(_late)
