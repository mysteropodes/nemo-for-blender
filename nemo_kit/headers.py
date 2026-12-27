"""En-têtes et barre d'outils d'After dans une compo. Menu Affichage pour retrouver ceux de Blender."""
import bpy
from . import apercu_lecture, cells_ui, comp_ui, dock_menus, feedback, graph, kbar, keybar, pen_choix_ui, reperes, snap, tc, updates, viewer, voir, voir_barre, voir_vue, vue_timeline
from .reperes import in_comp
from .skin import timecode

_old, _tools = {}, None


def _frames(s, context):
    """La règle de la timeline suit le même choix"""
    for w in bpy.context.window_manager.windows:
        for a in w.screen.areas:
            if a.type == "DOPESHEET_EDITOR":
                a.spaces.active.show_seconds = not s.ak_frames
                a.tag_redraw()


def _tc_get(s):
    return timecode(s, apercu_lecture.tete(s))


def _tc_set(s, v):
    f = tc.read_time(s, v, s.frame_current - s.frame_start)
    if f is not None:
        s.frame_set(s.frame_start + max(0, f))


def on(context):
    return in_comp(context.scene) and not context.window_manager.ak_native


def head_timeline(self, context):
    if getattr(context.space_data, "mode", "") == "TIMELINE" or reperes.a_blender(context.space_data):
        if getattr(context.space_data, "mode", "") != "TIMELINE":      # en premier : dans une zone étroite, la fin de l'en-tête ne se voit pas
            self.layout.operator("nemo_kit.dopesheet", text="Timeline de Nemo Kit", icon="LOOP_BACK")
        return _old["DOPESHEET_HT_header"](self, context)
    s, l = context.scene, self.layout
    if s.ak_2d:
        return cells_ui.head(self, context)
    tabs = [c for c in bpy.data.scenes if c.get("ak_compo")]
    r = keybar.left(l, context, 11.2, 1.5 + sum(1.2 + .42 * len(c.name) for c in tabs) + (6 if s.ak_dans else 0) + 1.2)
    r.alignment = "LEFT"
    up = comp_ui.back(s)
    if up:                                              # la compo où celle-ci est posée
        r.operator("nemo_kit.comp", text="", icon="LOOP_BACK").do = "BACK"
    for c in bpy.data.scenes:
        if c.get("ak_compo"):
            r.operator("nemo_kit.open_comp", text=c.name, depress=c == s and not s.ak_dans).name = c.name
            if c == s and s.ak_dans:                    # le chemin jusqu'au dossier ouvert seul
                from .dossier import inside
                d = inside(s)
                for k in [x for x in s.collection.children_recursive if d and (x == d or d in x.children_recursive)]:
                    b = r.operator("nemo_kit.folder", text=k.name, icon="RIGHTARROW", depress=k == d, translate=False)
                    b.do, b.name = "ENTER", k.name
    r.operator_context = "INVOKE_DEFAULT"
    r.operator("nemo_kit.comp_new", text="", icon="ADD")
    r = l.row()
    r.ui_units_x = 4.4
    r.prop(s, "ak_timecode", text="")
    keybar.play(l, context)
    l.operator("nemo_kit.graph_switch", text="", icon="GRAPH", depress=s.ak_graph)
    l.separator_spacer()
    if s.ak_graph:
        graph.head(l, s)
    keybar.keys(l, context)
    r = l.row(align=True)
    r.prop(s, "ak_key_all", text="", icon="RECORD_ON" if s.ak_key_all else "RECORD_OFF")
    r.prop(s, "ak_shy_on", text="", icon="GHOST_DISABLED" if s.ak_shy_on else "GHOST_ENABLED")
    r.prop(s.render, "use_motion_blur", text="", icon="ONIONSKIN_ON")
    r = l.row(align=True)
    r.operator("nemo_kit.find", text="", icon="VIEWZOOM")
    r.operator("nemo_kit.help_keys", text="", icon="QUESTION")
    r.operator("nemo_kit.dopesheet", text="", icon="ACTION")


def head_comp(self, context):
    s, l = context.scene, self.layout
    from . import docking, pastilles, toolbar
    top = docking.on_top()
    if not top:
        l.label(text=f"Composition : {s.name}")
    else:                                               # la barre d'outils rangée en haut
        pastilles.head(l, context)
        toolbar.bar(l.row(align=True), context)
        pastilles.strip(l, context)
    large = (900 if top else 420) + pen_choix_ui.boutons(l, context)
    l.separator_spacer()
    kbar.strip(l, max(4, int((context.region.width / context.preferences.system.ui_scale - large) / 30)))
    l.separator_spacer()
    l.label(text=f"{s.render.resolution_x}×{s.render.resolution_y}")
    voir_vue.bouton(l)
    snap.button(l)
    vue_timeline.bouton(l, context)


def head_viewer(self, context):
    (voir_vue.tete if voir.nom_de(context.area) else _old["IMAGE_HT_header"])(self, context)


def pied_viewer(self, context):
    (voir_barre.barre if voir.nom_de(context.area) else _old["IMAGE_HT_tool_header"])(self, context)


def tools(self, context):
    from . import pastilles, toolbar
    c = self.layout.column(align=True)
    c.scale_y = c.scale_x = 1.55
    toolbar.bar(c, context)
    pastilles.block(self.layout.column(align=True), context)


def topbar(self, context):
    """Les menus d'After, puis les onglets : Motion et Animation 2D pour la compo, Scène 3D pour le reste de Blender."""
    from .menus import BAR
    l = self.layout
    if context.region.alignment == "RIGHT":
        l.operator_context = "INVOKE_DEFAULT"
        dock_menus.barre(l, context)
        if not reperes.at_space(context.workspace):     # une compo ouverte dans un espace de Blender : sa liste des scènes reste là, pour en revenir
            l.template_ID(context.window, "scene", new="scene.new")
        l.operator("nemo_kit.find", text="Rechercher une commande", icon="VIEWZOOM")
        return
    r = l.row(align=True)
    for m in BAR:
        r.menu(m)
    l.separator(type="LINE")
    r = l.row(align=True)
    home, here, flat = reperes.space(), context.workspace, context.scene.ak_2d
    if home:
        r.operator("nemo_kit.open_space", text=reperes.SPACE, translate=False, depress=here == home and not flat).name = home.name
        r.operator("nemo_kit.mode2d", text="Animation 2D", translate=False, depress=here == home and flat).on = True
    else:
        r.operator("nemo_kit.start", text="Créer l'espace Motion", icon="WORKSPACE")
    vue3d = reperes.space3d()
    if vue3d:
        r.operator("nemo_kit.open_space", text="Scène 3D", depress=here == vue3d).name = vue3d.name
    updates.button(l)
    feedback.button(l)


NEW = {"TOPBAR_HT_upper_bar": topbar, "DOPESHEET_HT_header": head_timeline, "VIEW3D_HT_header": head_comp, "IMAGE_HT_header": head_viewer, "IMAGE_HT_tool_header": pied_viewer, "VIEW3D_HT_tool_header": viewer.bar, "VIEW3D_PT_tools_active": tools}


def _listed(cls, context, mode=None):
    """Les outils du kit ne se montrent dans la barre d'origine que pour une compo ; ailleurs, elle reste celle de Blender"""
    kit = in_comp(getattr(context, "scene", None))
    for t in _tools.__func__(cls, context, mode):
        if kit or not str(getattr(t, "idname", "")).startswith("ak."):
            yield t


def _patch(name, new):
    cls = getattr(bpy.types, name)
    if not hasattr(cls.draw, "_draw_funcs"):            # prépare la liste des ajouts : ceux des autres add-ons restent dans l'en-tête d'origine
        cls._dyn_ui_initialize()
    old = cls.draw

    def draw(self, context):
        (new if on(context) else old)(self, context)
    draw.ak = True
    draw._draw_funcs = old._draw_funcs
    _old[name] = old
    cls.draw = draw


def register():
    global _tools
    bpy.types.WindowManager.ak_native = bpy.props.BoolProperty(name="Commandes Blender d'origine", default=False)
    bpy.types.Scene.ak_frames = bpy.props.BoolProperty(name="Compter en images", default=False, update=_frames)
    bpy.types.Scene.ak_timecode = bpy.props.StringProperty(
        name="Temps actuel", description="Taper un temps : 210 = 2 s 10 images, +15 pour avancer", get=_tc_get, set=_tc_set, options={"SKIP_SAVE"})
    for n, f in NEW.items():
        if hasattr(bpy.types, n):
            _patch(n, f)
    c = bpy.types.VIEW3D_PT_tools_active
    if hasattr(c, "tools_from_context"):
        _tools = c.__dict__.get("tools_from_context") or classmethod(c.tools_from_context.__func__)
        c.tools_from_context = classmethod(_listed)


def unregister():
    global _tools
    if _tools:
        bpy.types.VIEW3D_PT_tools_active.tools_from_context = _tools
        _tools = None
    for n, old in _old.items():
        cls = getattr(bpy.types, n)
        if getattr(cls.draw, "ak", False):
            cls.draw = old
    _old.clear()
    del bpy.types.WindowManager.ak_native, bpy.types.Scene.ak_timecode, bpy.types.Scene.ak_frames
