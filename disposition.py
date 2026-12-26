"""Construit l'espace de travail « Motion » et l'enregistre comme fichier de démarrage.
Lancer avec fenêtre : Blender --python disposition.py   (AK_SHOT=image.png pour une capture)"""
import bpy, os, sys, traceback
X = {}
SHOT = os.environ.get("AK_SHOT", "")
W = lambda: bpy.context.window_manager.windows[0]


def ctx(a, region="WINDOW"):
    return bpy.context.temp_override(window=W(), screen=W().screen, area=a, region=next(r for r in a.regions if r.type == region))


def split(a, direction, factor):
    before = set(W().screen.areas)
    with ctx(a):
        bpy.ops.screen.area_split(direction=direction, factor=factor)
    return next(x for x in W().screen.areas if x not in before)


def s1():
    from bl_ext.user_default.nemo_kit import theme
    bpy.app.driver_namespace["ak_chantier"] = True          # sinon le kit remet en place les zones qu'on ferme
    theme.apply()
    bpy.ops.wm.save_userpref()
    old = [w for n in ("Motion", "After") for w in [bpy.data.workspaces.get(n)] if w]
    if old:
        bpy.data.batch_remove(old)
    names = set(bpy.data.workspaces)
    bpy.ops.workspace.duplicate()
    ws = next(w for w in bpy.data.workspaces if w not in names)
    ws.name = "Motion"
    ws["ak_espace"] = True
    W().workspace = ws


def s2():
    with bpy.context.temp_override(window=W(), workspace=bpy.data.workspaces["Motion"]):
        bpy.ops.workspace.reorder_to_front()
    main = max((a for a in W().screen.areas if a.type == "VIEW_3D"), key=lambda a: a.width * a.height)
    for a in [a for a in W().screen.areas if a != main]:
        with ctx(a):
            bpy.ops.screen.area_close()


def reserve():
    """Le viewer garde en réserve un volet à la bonne largeur : une colonne rattachée en est une copie (aucune fonction ne règle cette largeur)."""
    a = W().screen.areas[0]
    a.type = "NLA_EDITOR"
    sp = a.spaces.active
    sp.show_region_ui, sp.show_region_header = True, False
    for k in ("show_region_channels", "show_region_footer"):
        if hasattr(sp, k):
            setattr(sp, k, False)


def reserve2():
    W().screen.areas[0].type = "VIEW_3D"


def s3():
    split(W().screen.areas[0], "HORIZONTAL", 0.36)


def s3b():                                      # une découpe par étape : les positions se mettent à jour entre deux
    low, top = sorted(W().screen.areas, key=lambda a: a.y)
    low.type = "DOPESHEET_EDITOR"
    split(top, "VERTICAL", 0.17)


def s3c():
    split(max((a for a in W().screen.areas if a.type == "VIEW_3D"), key=lambda a: a.width), "VERTICAL", 0.79)


def s3d():
    three = sorted((a for a in W().screen.areas if a.type == "VIEW_3D"), key=lambda a: a.x)
    three[0].type = three[2].type = "NLA_EDITOR"        # à gauche Projet et Effets, à droite Propriétés


def s4():
    old = bpy.data.scenes.get("Compo 1")
    first = W().scene
    if old:
        for o in list(old.objects):
            bpy.data.objects.remove(o)
        bpy.data.scenes.remove(old)
        first = W().scene
    X['scene3d'] = first.name
    bpy.ops.nemo_kit.comp_new(preset="16_9", fps=25, seconds=10, comp_name="Compo 1")
    s = W().scene
    s.frame_set(0)
    for a in W().screen.areas:
        sp = a.spaces.active
        if a.type == "VIEW_3D":
            sp.shading.type = "MATERIAL"            # « RENDERED » repasse en gris à chaque ouverture de fichier
            sp.shading.use_scene_world = sp.shading.use_scene_lights = True
            o = sp.overlay
            o.show_floor = o.show_axis_x = o.show_axis_y = o.show_axis_z = o.show_cursor = o.show_ortho_grid = False
            o.show_text = o.show_relationship_lines = False
            sp.show_region_ui = False
            sp.show_region_toolbar = True
            sp.show_region_tool_header = True           # la barre du viewer, en bas comme dans After
            with ctx(a, "TOOL_HEADER"):
                if bpy.context.region.alignment != "BOTTOM":
                    bpy.ops.screen.region_flip()
            sp.show_gizmo_navigate = False
            sp.region_3d.view_perspective = "CAMERA"
        elif a.type == "NLA_EDITOR":
            sp.show_region_ui = True
            sp.show_region_header = False
            for k in ("show_region_channels", "show_region_footer"):    # elles réservent la largeur dont le volet a besoin
                if hasattr(sp, k):
                    setattr(sp, k, False)
        elif a.type == "DOPESHEET_EDITOR":
            sp.mode = "DOPESHEET"
            sp.show_region_channels = True
            sp.show_region_ui = False
            sp.show_seconds = True


def s5():
    from bl_ext.user_default.nemo_kit.vue_prise import cadre
    for a in W().screen.areas:
        if a.type == "VIEW_3D":
            with ctx(a):
                cadre(bpy.context)
        elif a.type == "NLA_EDITOR":                    # il reste 2 px d'éditeur : la tête de lecture n'a pas à y passer
            with ctx(a):
                bpy.ops.view2d.pan(deltax=1000000)


def mouse(dx, kind="MOUSEMOVE", value="NOTHING"):
    if bpy.app.use_event_simulate:
        W().event_simulate(type=kind, value=value, x=X["x"] + dx, y=X["y"])


def bord(kind, region, n, y=.33):
    a = sorted((a for a in W().screen.areas if a.type == kind), key=lambda a: a.x)[n]
    r = next(r for r in a.regions if r.type == region)
    return a, r, r.y + int(r.height * y)


def glisse(kind, region, side, target, n=0):
    """Tire le bord d'une région à la souris, comme à la main : aucune fonction ne règle sa largeur."""
    def start():
        a, r, y = bord(kind, region, n)
        x = r.x + r.width if side > 0 else r.x + 2       # à gauche du bord, c'est la barre de défilement du voisin
        X.update(x=x, y=y, dx=(target(a) - r.width) * side)
        mouse(-40 * side)
        mouse(0)
    return [start, lambda: mouse(0, "LEFTMOUSE", "PRESS")] + [lambda i=i: mouse(round(X["dx"] * i / 4)) for i in range(1, 5)] + [lambda: mouse(X["dx"], "LEFTMOUSE", "RELEASE")]


def rien():
    pass


GESTE = glisse("DOPESHEET_EDITOR", "CHANNELS", 1, lambda a: 540) + glisse("NLA_EDITOR", "UI", -1, lambda a: a.width - 2, 0) + glisse("NLA_EDITOR", "UI", -1, lambda a: a.width - 2, 1)


def p1():                                       # chaque onglet retrouve sa scène : Motion = compo, Layout = 3D
    bpy.data.workspaces["Motion"].use_pin_scene = True
    from bl_ext.user_default.nemo_kit import reperes
    X["vue3d"] = reperes.space3d().name           # « Layout », ou son nom dans la langue de Blender
    W().workspace = bpy.data.workspaces[X["vue3d"]]


def p2():
    W().scene = bpy.data.scenes[X["scene3d"]]
    bpy.data.workspaces[X["vue3d"]].use_pin_scene = True


def p3():
    W().workspace = bpy.data.workspaces["Motion"]


def p4():
    from bl_ext.user_default.nemo_kit.vue_prise import cadre
    a = next(a for a in W().screen.areas if a.type == "VIEW_3D")
    with ctx(a):
        bpy.ops.nemo_kit.tool(tool="SELECT")
        cadre(bpy.context)
    a.spaces.active.region_3d.view_camera_zoom -= 1.5


def s6():
    if "--enregistrer" in sys.argv:
        print("DEMARRAGE", bpy.ops.wm.save_homefile())
    if SHOT:
        bpy.ops.screen.screenshot(filepath=SHOT)
    print("VOLETS", [(a.width, r.width) for a in W().screen.areas if a.type == "NLA_EDITOR" for r in a.regions if r.type == "UI"])
    print("AIRES", [(a.type, a.x, a.y, a.width, a.height) for a in W().screen.areas], W().scene.name, W().workspace.name)


def kease():                                    # Kease, s'il est installé, à droite de la timeline
    if any(k.endswith(".kease") for k in bpy.context.preferences.addons.keys()):
        bpy.ops.nemo_kit.pane(pane="KEASE", do="DOCK")


LARGE = glisse("NLA_EDITOR", "UI", -1, lambda a: 304, 0)
STEPS = [s1, s2, reserve, *LARGE, reserve2, s3, s3b, s3c, s3d, s4, s5, *GESTE, p1, p2, p3, kease, rien, rien, rien, p4, s6]


def run():
    try:
        if STEPS:
            STEPS.pop(0)()
            return 0.8 if len(STEPS) > len(GESTE) + 9 else 0.3
        sys.stdout.flush()
        os._exit(0)
    except Exception:
        traceback.print_exc()
        sys.stdout.flush()
        os._exit(1)


bpy.app.timers.register(run, first_interval=1.5, persistent=True)
