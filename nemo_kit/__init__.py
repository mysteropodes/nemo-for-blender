"""Nemo Kit : ce qui manque à Blender pour travailler comme dans After Effects, timeline comprise."""
from . import langue
langue.install()
from . import (ancien_nom, tc, comp, blending, layers, text_anim, footage, documents, export, theme, preferences, units, tl_data, tl_reprise, tl_vue, tl_natif, tl_gestes, tl_ops, autokey, updates, actions, feedback, depart, panes, kease, floating, fx_ops, fx_lut, text_range, text_path, expr, exprs, anchor, blur, fx_time, fx_rope, fx_turn, follow, source_text, links, expr_ui, expr_field, scripts, script_ui, remap, folders, mattes, precomp, multiparent, index, index_ui, switches, sound, keylabels, traj, fx_clip, press, tlinks, graph, graph_edit, mouse, gestures, gestes_survol, arrange, puppet, rig, reshape, rig_tool, paint, bucket, trace, track, pen, tools, toolbar, motion_path, dims, fx_points, canvas, viewer, pivot, shape_look, presets, sound_keys, renders, rulers, cage, snap, extras, kbar, workshop, anim2d, tween, drawings, keybar, cells, guides2d, strokes2d, flybar, ease_strip, commands, align, workarea, fx_ui, finder, menus, columns, skin, headers,
               folder_time, comp_layer, comp_ui, standalone, project, ui, docking, shortcuts, keymap, fusion_suivi, sans_kit, export_svg, parcours)

MODULES = (ancien_nom, tc, comp, blending, layers, text_anim, footage, documents, export, theme, preferences, units, tl_data, tl_reprise, tl_vue, tl_natif, tl_gestes, tl_ops, autokey, updates, actions, feedback, depart, panes, kease, floating, fx_ops, fx_lut, text_range, text_path, expr, exprs, anchor, blur, fx_time, fx_rope, fx_turn, follow, source_text, links, expr_ui, expr_field, scripts, script_ui, remap, folders, mattes, precomp, multiparent, index, index_ui, switches, sound, keylabels, traj, fx_clip, press, tlinks, graph, graph_edit, mouse, gestures, gestes_survol, arrange, puppet, rig, reshape, rig_tool, paint, bucket, trace, track, pen, tools, toolbar, motion_path, dims, fx_points, canvas, viewer, pivot, shape_look, presets, sound_keys, renders, rulers, cage, snap, extras, kbar, workshop, anim2d, tween, drawings, keybar, cells, guides2d, strokes2d, flybar, ease_strip, commands, align, workarea, fx_ui, finder, menus, columns, skin, headers,
           folder_time, comp_layer, comp_ui, standalone, project, ui, docking, shortcuts, keymap, fusion_suivi, sans_kit, export_svg, parcours)


def register():
    for m in MODULES:
        m.register()


def unregister():
    for m in reversed(MODULES):
        m.unregister()
