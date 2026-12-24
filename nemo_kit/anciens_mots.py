"""Les noms d'avant la 0.7, dans un texte"""
import re
import bpy
from . import reperes, tl_durees

DATA = dict(q.split(":") for q in """
use_range:ak_duree in:ak_entree out:ak_sortie order:ak_ordre color:ak_teinte color_set:ak_teinte_choisie enabled:ak_visible reveal:ak_montre split:ak_separe
bones_open:ak_os_ouvert bones_list:ak_os_liste open:ak_ouvert show_bars:ak_timeline scroll:ak_defile opacity:ak_opacite m:ak_eclipse disp:ak_aspect""".split())
OPS = dict(q.split(":") for q in """
easy_ease:ease key_velocity:keys_speed set_interp:keys_kind interp_menu:keys_menu layer_to_cti:layer_edge reorder:layer_order split_layer:layer_split stagger:cascade
reveal:reveal set_color:layer_label parent_menu:parent_list parent_pick:parent_set marker_add:marker work_set:work_area tl_copy:keys_copy tl_paste:keys_paste
tl_delete:erase tl_rename:layer_rename tl_select_all:layers_all toggle_graph:graph_switch show_shortcuts:help_keys jump_key:keys_jump nudge:keys_nudge
add_prop_key:key_here work_area:work_fit align_keys:keys_align edit_value:value_type edit_color:label_color marker_rename:marker_name tl_duplicate:duplicate""".split())
NODE = "AE_Timeline_Opacity"
_WORD = re.compile(r"\bae_timeline(?:\.([a-z_]+)|_([a-z_]+))")


def words(s):
    """Un texte d'avant (chemin, expression, bouton, préréglage) avec les noms d'aujourd'hui"""
    if "ae_timeline" not in s and NODE not in s:
        return s
    s = _WORD.sub(lambda m: "nemo_kit." + OPS[m[1]] if m[1] in OPS else DATA.get(m[2], m[0]) if m[2] else m[0], s)
    return s.replace(NODE, reperes.OPACITY_NODE)


# ---------------------------------------------------------------- chemins et nœuds
def _path(s):
    """Un chemin entier : la durée et l'œil sont devenus des données personnalisées"""
    s = words(s)
    return f'["{s}"]' if s in tl_durees.READ else s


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
                    if q.data_path[2:-2] in tl_durees.READ and isinstance(q.id, bpy.types.Object):
                        tl_durees.ensure_span(q.id)       # une valeur restée à son défaut n'était écrite nulle part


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
