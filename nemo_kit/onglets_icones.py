"""Les onglets des volets de côté en icônes plutôt qu'en texte, au choix. Le nom de l'onglet se lit en laissant la souris dessus.
C'est un réglage de Blender : le kit donne une icône à chaque onglet et met le choix à portée de clic. Il vaut donc aussi pour les volets latéraux des autres éditeurs."""
import bpy

TETES = {"AK_PT_project": "FILE_FOLDER", "AK_PT_assets": "PACKAGE", "AK_PT_controls": "SHADERFX", "AK_PT_tools": "TOOL_SETTINGS", "AK_PT_brosses_volet": "BRUSH_DATA", "AK_PT_planche": "RENDERLAYERS", "AK_PT_feuille": "SPREADSHEET", "AK_PT_rig": "PINNED", "AK_PT_track": "TRACKER",
         "AK_PT_queue": "RENDER_ANIMATION", "AK_PT_kbar": "VIEW_ORTHO", "AK_PT_selected": "OPTIONS", "AK_PT_prereglages": "SOLO_ON", "AK_PT_modeles": "ASSET_MANAGER", "AK_PT_scripts": "CONSOLE", "AK_PT_text_presets": "FONT_DATA",
         "AK_PT_commentaires": "GREASEPENCIL", "AK_PT_kitsu": "SEQUENCE", "AK_PT_partage": "COMMUNITY"}                # le volet qui donne son nom à un onglet d'origine
SEULS = {"AK_PT_pelure": "GHOST_ENABLED", "AK_PT_bouches": "OUTLINER_OB_SPEAKER", "AK_PT_jeu": "RENDERLAYERS", "AK_PT_masques": "MOD_MASK", "AK_PT_expose": "PROPERTIES", "AK_PT_tween": "IPO_EASE_IN_OUT", "AK_PT_tremble": "FORCE_TURBULENCE",
         "AK_PT_align": "ALIGN_CENTER", "AK_PT_text": "OUTLINER_OB_FONT", "AK_PT_presets": "SHADERFX", "AK_PT_layers": "ADD", "AK_PT_comp": "FILE_MOVIE", "AK_PT_decor": "SCENE_DATA", "AK_PT_lumiere": "LIGHT",
         "AK_PT_text_path": "CURVE_DATA", "AK_PT_boite": "MOD_WIREFRAME", "AK_PT_animators": "ANIM_DATA", "AK_PT_axes": "FONT_DATA", "AK_PT_scripts_open": "TEXT",
         "AK_PT_modele3d": "MESH_MONKEY", "AK_PT_ambiance": "WORLD"}        # les autres, quand on les met seuls dans un onglet
TEXTE, ICONE = 20, 28                                   # largeur de la bande d'onglets, en points d'interface
_reglages = lambda: bpy.context.preferences.system


def actif():
    return _reglages().show_panel_tabs_compact


def bande():
    """Largeur de la bande d'onglets, en points d'interface"""
    return ICONE if actif() else TEXTE


def icone(nom, volets, origine):
    """L'icône d'un onglet : celle de son nom d'origine, sinon celle de son premier volet, sinon celle de l'onglet d'où vient ce volet. origine : {volet: son onglet d'origine}"""
    des = {origine.get(k): i for k, i in TETES.items()}
    k = volets[0] if volets else ""
    return des.get(nom) or {**TETES, **SEULS}.get(k) or des.get(origine.get(k)) or "MENU_PANEL"


def pose(onglets, classes, origine):
    """Avant l'inscription : tous les volets d'un onglet portent la même icône, car Blender prend celle du premier qu'il montre. onglets : [(groupe, [nom, volets])]"""
    for _g, (nom, volets) in onglets:
        for k in volets:
            if k in classes:
                classes[k].bl_icon = icone(nom, volets, origine)


class AK_OT_tabs_icons(bpy.types.Operator):
    "Montrer les onglets des volets en icônes, ou en texte. Le nom d'une icône se lit en laissant la souris dessus. Vaut aussi pour les volets latéraux des autres éditeurs de Blender"
    bl_idname = "nemo_kit.tabs_icons"
    bl_label = "Onglets en icônes"

    def execute(self, context):
        _reglages().show_panel_tabs_compact = not actif()
        context.preferences.is_dirty = True             # gardé pour les prochaines fois, comme la langue
        return {"FINISHED"}


FIND = [("Onglets en icônes", "Icônes, texte, onglets, volets, panneaux, barre de droite, compact, tab icons, sidebar", "nemo_kit.tabs_icons", {}, 0)]


def register():
    bpy.utils.register_class(AK_OT_tabs_icons)


def unregister():
    bpy.utils.unregister_class(AK_OT_tabs_icons)
