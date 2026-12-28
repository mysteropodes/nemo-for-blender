"""Point d'entrée de la timeline : tout ce que le reste du kit lui demande passe par ici, sous un seul nom (units.T()).
Une fonction qui existe à deux étages est prise à l'étage du dessus : skin et folders connaissent les dossiers et les effets, tl_data et tl_keys un calque tout nu."""
import sys
from . import marques_calque, reperes, tl_bords, tl_keys
from .dossiers_lus import ordered_layers
from .folders_ops import delete as erase, split
from .reperes import OPACITY_NODE
from .skin import draw_bars, draw_list, foot, type_tint
from .teinte_dossier import FOLDER_TINTS, folder_tag, folder_tint, same_tint        # noqa
from .tl_data import (OPACITY, PROP_NAMES, ROW_BONE, ROW_BONES, ROW_FOLDER, bone_shown, bones, ensure_opacity, flip_split, folder_layers, in_degrees, is_unfolded, label_icon, path_of, pick_bone, picked_layers,
                      picked_or_active, renumber, rotation_of, show, shown, split_of, tint_of, unfold, unfold_bone, value_boxes)
from .tl_durees import set_span, work_span
from .tl_gestes import pick_in_box
from .tl_keys import around, curves_of, drop_curve, is_key_picked, key_shapes, picked_keys, picked_keys_by_layer
from .tl_ops import copy_layers, erase_layers, native_graph, split_layers
from .tl_ops_cles import run_tool
from .tl_rows import BAR, EDGE_GRAB, KEY_GRAB, frames_per_pixel, here, is_open, key_at, late, marker_band, px, redraw, row_at, rows, scroll, tree_rows, ui_scale, work_band, x_of
from .tl_valeurs import (all_curves, animated, attach, base_props, curves_for, drag_step, flip_shape, give_span, key_apart, key_if_animated, key_marks, layers, move_keys, move_span, name_of, parent_name, pick, prepare_opacity, read_value,
                         scene_layers, set_shape, smooth, span_of, splits, value_cells, value_text, write_value)
from .tl_vue import refresh_visibility, show_again

frame_box = None                                        # rectangle de sélection en cours : (gauche, bas, droite, haut)
whip = None                                             # fil du fouet en cours : (départ, souris)
key_clipboard = []                                      # clés copiées


def drop_keys(context):
    """Plus rien de choisi dans la zone des barres : ni clé, ni point d'entrée ou de sortie, ni marqueur de calque"""
    marques_calque.picked.clear()
    tl_bords.drop()
    tl_keys.drop_keys(context)


reperes._T[:] = [sys.modules[__name__]]
