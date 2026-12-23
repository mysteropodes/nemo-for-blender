"""Nemo Kit : ce qui manque à Blender pour travailler comme dans After Effects, timeline comprise."""
from . import langue
langue.install()
from . import (ancien_nom, tc, comp, blending, layers, nouveau_calque, text_anim, footage_ops, documents, export, theme, preferences, units, tl_data, tl_reprise, tl_vue, tl_natif, tl_gestes, tl_saisie, cle_valeur, tl_ops, marqueurs_numeros, tl_tete, autokey, updates, actions, feedback, depart, panes, kease, floating, fx_ops, fx_lut, text_range, text_range_ui, text_path_ui, expr, exprs, anchor, apercu_garde, anchor_vue, blur, fx_time, fx_rope, fx_turn, follow_ops, source_text, noms_texte, links, expr_ui, expr_field, scripts, script_ui, remap, folders, folders_ops, mattes, precomp, multiparent, index, index_ui, switches, sound, keylabels, traj, fx_clip, press, tlinks, graph, graph_edit, mouse, gestures, gestes_survol, arrange, puppet, rig, reshape, rig_tool, paint, bucket, trace, track, pen, loupe_zone, outils_compo, texte_cadre, texte_poignees, outils_double, tools, toolbar, motion_path, dims, fx_points, canvas, viewer, vue_main, tl_zoom, naviguer, clics_vue, petites_touches, touches_muettes, touches_volets, pivot, shape_look, peinture, pastilles, presets, sound_keys, renders, rulers, cage, snap, extras, kbar, workshop, anim2d, anim2d_ops, tween, tween_ui, drawings, keybar, cells, cells_ui, guides2d, strokes2d, flybar, ease_strip, commands, align, workarea, fx_ui, finder, menus, columns, col_bords, liste_survol, bulle, parents_bulle, caches_bulle, skin, nom_saisie, headers,
               folder_time, comp_layer, comp_ui, standalone, project, tous_ensemble, ui, etapes, docking, dock_menus, dock_dessin, dock_geste, agrandit, shortcuts, keymap, fusion_suivi, sans_kit, export_svg, parcours, apercu_barre, timeline)

MODULES = (ancien_nom, tc, comp, blending, layers, nouveau_calque, text_anim, footage_ops, documents, export, theme, preferences, units, tl_data, tl_reprise, tl_vue, tl_natif, tl_gestes, tl_saisie, cle_valeur, tl_ops, marqueurs_numeros, tl_tete, autokey, updates, actions, feedback, depart, panes, kease, floating, fx_ops, fx_lut, text_range, text_range_ui, text_path_ui, expr, exprs, anchor, apercu_garde, anchor_vue, blur, fx_time, fx_rope, fx_turn, follow_ops, source_text, noms_texte, links, expr_ui, expr_field, scripts, script_ui, remap, folders, folders_ops, mattes, precomp, multiparent, index, index_ui, switches, sound, keylabels, traj, fx_clip, press, tlinks, graph, graph_edit, mouse, gestures, gestes_survol, arrange, puppet, rig, reshape, rig_tool, paint, bucket, trace, track, pen, loupe_zone, outils_compo, texte_cadre, texte_poignees, outils_double, tools, toolbar, motion_path, dims, fx_points, canvas, viewer, vue_main, tl_zoom, naviguer, clics_vue, petites_touches, touches_muettes, touches_volets, pivot, shape_look, peinture, pastilles, presets, sound_keys, renders, rulers, cage, snap, extras, kbar, workshop, anim2d, anim2d_ops, tween, tween_ui, drawings, keybar, cells, cells_ui, guides2d, strokes2d, flybar, ease_strip, commands, align, workarea, fx_ui, finder, menus, columns, col_bords, liste_survol, bulle, parents_bulle, caches_bulle, skin, nom_saisie, headers,
           folder_time, comp_layer, comp_ui, standalone, project, tous_ensemble, ui, etapes, docking, dock_menus, dock_dessin, dock_geste, agrandit, shortcuts, keymap, fusion_suivi, sans_kit, export_svg, parcours, apercu_barre)


def register():
    for m in MODULES:
        m.register()


def unregister():
    for m in reversed(MODULES):
        m.unregister()
