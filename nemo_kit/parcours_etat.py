"""Parcours guidés : ce qui entoure une leçon. Les leçons finies, les fenêtres, la vue à remettre comme avant, et le ménage de la compo d'exemple"""
import bpy
from . import comp, edit_mode, fichiers, pen_choix, vue_figee, vue_figee_etat

FILE = "parcours.json"                                  # les leçons finies
MARK = "ak_parcours"                                    # marque la compo d'exemple ; sa valeur : la compo d'où l'on vient
CHILD = "ak_parcours_dedans"                            # marque une compo que la leçon a fait précomposer


# ---------------------------------------------------------------- leçons finies
def finished():
    d = fichiers.store(FILE, None)[1]
    return set(d.get("faites", ())) if isinstance(d, dict) else set()


def tick(name=None):
    """Coche une leçon ; sans nom, efface toutes les coches"""
    try:
        fichiers.keep(FILE, {"faites": sorted(finished() | {name}) if name else []})
    except OSError:                                     # dossier en lecture seule
        pass


# ---------------------------------------------------------------- fenêtres
def windows():
    return list(bpy.context.window_manager.windows)


def by(ptr):
    return next((w for w in windows() if w.as_pointer() == ptr), None)


def redraw():
    for w in windows():
        for a in w.screen.areas:
            for r in a.regions:
                r.tag_redraw()


def over(w, kind="VIEW_3D"):
    """Un contexte dans la vue (ou une autre zone) de cette fenêtre"""
    w, a = next(((q, a) for q in sorted(windows(), key=lambda q: q != w) for a in q.screen.areas if a.type == kind), (w, w.screen.areas[0]))
    return bpy.context.temp_override(window=w, screen=w.screen, area=a, region=next(r for r in a.regions if r.type == "WINDOW"))


# ---------------------------------------------------------------- ce que l'annulation ne remet pas : la vue, les onglets, l'outil
LOOKS = ("show_overlays", "show_floor", "show_ortho_grid", "show_axis_x", "show_axis_y", "show_outline_selected")


def keep_look(w):
    """Ce qu'il faut remettre après la leçon. Le mode Edit se ferme d'abord : les leçons ont besoin de la timeline"""
    edit = edit_mode.on()
    edit_mode.quitte()
    out = {"edit": edit, "main": vue_figee.demandee(), "views": {}, "tabs": {}, "plume": dict(pen_choix._dit), "wm": {k: getattr(bpy.context.window_manager, k) for k in ("ak_shape", "ak_solid", "ak_fx_search", "ak_pre_search", "ak_txt_out", "ak_txt_by", "ak_txt_rayon", "ak_rig_mode") if hasattr(bpy.context.window_manager, k)}}
    for q in windows():
        for a in q.screen.areas:
            if a.type == "VIEW_3D":
                s, r3 = a.spaces.active, a.spaces.active.region_3d
                out["views"][a.as_pointer()] = dict(persp=r3.view_perspective, zoom=r3.view_camera_zoom, off=tuple(r3.view_camera_offset), roll=getattr(r3, "view_camera_roll", None), rot=r3.view_rotation.copy(),
                                                    at=r3.view_location.copy(), far=r3.view_distance, shade=vue_figee_etat.genre(a), looks={k: getattr(s.overlay, k) for k in LOOKS if hasattr(s.overlay, k)})
            elif a.type == "DOPESHEET_EDITOR":
                r = next(x for x in a.regions if x.type == "WINDOW")
                if r.width > 1:
                    out["span"] = r.view2d.region_to_view(0, 0)[0], r.view2d.region_to_view(r.width, 0)[0]
                    out["find"] = a.spaces.active.dopesheet.filter_text
            for r in a.regions:
                if r.type == "UI" and a.type in {"NLA_EDITOR", "VIEW_3D"}:
                    try:
                        out["tabs"][a.as_pointer()] = r.active_panel_category
                    except (AttributeError, TypeError):
                        pass
    return out


def put_look(d):
    vue_figee.suspend(d["main"])
    edit_mode.quitte()
    pen_choix._dit.clear()
    pen_choix._dit.update(d["plume"])                   # Forme ou Masque
    wm = bpy.context.window_manager
    for k, v in d["wm"].items():
        if getattr(wm, k) != v:
            setattr(wm, k, v)
    for q in windows():
        for a in q.screen.areas:
            v = d["views"].get(a.as_pointer()) if a.type == "VIEW_3D" else None
            if v:
                s, r3 = a.spaces.active, a.spaces.active.region_3d
                r3.view_perspective = v["persp"]
                r3.view_rotation, r3.view_location, r3.view_distance = v["rot"], v["at"], v["far"]
                r3.view_camera_zoom, r3.view_camera_offset = v["zoom"], v["off"]
                if v["roll"] is not None:
                    r3.view_camera_roll = v["roll"]
                vue_figee_etat.regle(a, v["shade"])
                for k, x in v["looks"].items():
                    if getattr(s.overlay, k) != x:
                        setattr(s.overlay, k, x)
            elif a.type == "DOPESHEET_EDITOR" and "span" in d:
                a.spaces.active.dopesheet.filter_text = d["find"]
                stretch(q, a, *d["span"])
            for r in a.regions:
                if r.type == "UI" and a.as_pointer() in d["tabs"]:
                    try:
                        if r.active_panel_category != d["tabs"][a.as_pointer()]:
                            r.active_panel_category = d["tabs"][a.as_pointer()]
                    except (AttributeError, TypeError):
                        pass
    if d["edit"]:
        edit_mode.entre_mode(bpy.context)


def stretch(w, a, x0, x1):
    """Remet la timeline sur ces images"""
    r = next(x for x in a.regions if x.type == "WINDOW")
    if r.width < 2 or x1 <= x0:
        return
    span = lambda: (r.view2d.region_to_view(0, 0)[0], r.view2d.region_to_view(r.width, 0)[0])
    with bpy.context.temp_override(window=w, screen=w.screen, area=a, region=r):
        for _ in range(8):                              # Blender n'applique qu'une partie du zoom demandé
            a0, a1 = span()
            if abs(a1 - a0 - (x1 - x0)) < (x1 - x0) * .01:
                break
            bpy.ops.view2d.zoom("EXEC_REGION_WIN", deltax=(a1 - a0 - (x1 - x0)) / 2)
        a0, a1 = span()
        bpy.ops.view2d.pan("EXEC_REGION_WIN", deltax=round((x0 - a0) * r.width / (a1 - a0)))


# ---------------------------------------------------------------- effacer ce qu'une leçon a laissé
def lessons():
    return [s for s in bpy.data.scenes if MARK in s]


def purge():
    """Enlève les compos d'exemple et tout ce qu'elles seules utilisaient. Sert quand l'annulation ne remonte pas assez loin, et pour un fichier enregistré pendant une leçon"""
    gone = lessons()
    if not gone:
        return
    kinds = [getattr(bpy.data, k) for k in ("objects", "collections", "worlds", "curves", "meshes", "cameras", "lights", "grease_pencils", "materials", "node_groups", "actions", "images") if hasattr(bpy.data, k)]
    back = next((s[MARK] for s in gone if s[MARK] in bpy.data.scenes), "")
    gone += [s for s in bpy.data.scenes if CHILD in s and MARK not in s]
    idle = {q.as_pointer() for K in kinds for q in K if not q.users}      # déjà sans usage avant nous : à laisser
    stay = [s for s in bpy.data.scenes if s not in gone]
    if not stay:
        stay = [bpy.data.scenes.new("Compo 1")]
    back = next((s for s in stay if s.name == back), stay[0])
    for w in windows():
        if w.scene in gone:
            w.scene = back
    mine = {o for s in gone for o in s.objects} - {o for s in stay for o in s.objects}
    nests = {c for s in gone for c in s.collection.children_recursive} - {c for s in stay for c in s.collection.children_recursive}
    for s in gone:
        comp.drop_scene(s)
    for o in mine:
        bpy.data.objects.remove(o)
    for c in nests:
        bpy.data.collections.remove(c)
    for _ in range(4):                                  # un objet lâche sa forme, qui lâche sa matière, qui lâche ses images
        left = [(K, q) for K in kinds for q in K if not q.users and q.as_pointer() not in idle]
        if not left:
            break
        for K, q in left:
            K.remove(q)
