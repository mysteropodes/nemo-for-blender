"""Les éléments du panneau Projet : cliquer choisit, double-cliquer ouvre, glisser range dans un dossier ou pose dans la compo."""
import time
import bpy
from bpy.props import BoolProperty, StringProperty
from bpy_extras.view3d_utils import region_2d_to_origin_3d, region_2d_to_vector_3d
from . import comp_layer as cl, comp_lu, decor, donnees, edit_depot, filmed, folders, folders_ops, peek, projet_lu as P, projet_range, projet_remplace, projet_zones as Z, reperes, tire_calque, legeres
from .reperes import T, a_blender, in_comp
from .shortcuts import prefs
from .sous_souris import under

chosen = []                                             # clés choisies ; la dernière est celle que montre le haut du panneau
shown = []                                              # clés des lignes affichées, de haut en bas
_hold = {"key": "", "over": None, "clic": ("", 0.0)}        # ce que la souris tient, le dossier visé, le dernier clic


def rows(wm):
    return P.rows(wm.ak_search, wm.ak_projet_vue, wm.ak_projet_tri)


def picked(kinds=None):
    """Les éléments choisis"""
    L = {x.key: x for x in P.everything()}
    return [L[k] for k in chosen if k in L and (kinds is None or L[k].kind in kinds)]


def into():
    """Le dossier où créer et importer : celui qui est choisi, ou celui de l'élément choisi"""
    L = picked()
    return "" if not L else L[-1].key[2:] if L[-1].kind == "FOLDER" else L[-1].home


def redraw():
    P.stale()
    for a in reperes.partout(bpy.context):
        if a.type == "NLA_EDITOR":
            a.tag_redraw()


# ---------------------------------------------------------------- où est la souris
def spot(context, x, y):
    """(région du panneau Projet, x, y dedans) sous la souris, dans n'importe quelle fenêtre"""
    ici = under(context, x, y)
    if ici is None or ici[1].type != "NLA_EDITOR" or ici[2].type != "UI" or peek.panel(ici[2], "AK_PT_project") is None:
        return None
    return ici[2], ici[3], ici[4]


def aimed(context, x, y, L):
    """Le dossier visé : (id,) ; None hors du panneau"""
    q = spot(context, x, y)
    if q is None:
        return None
    kind, arg = Z.hit(*q, {"ROW", "HOME", "UP"})
    if kind in {"HOME", "UP"}:
        return (arg,)
    d = P.find(arg, L) if kind else None
    return (context.window_manager.ak_projet_ici,) if d is None else (d.key[2:],) if d.kind == "FOLDER" else (d.home,)


# ---------------------------------------------------------------- poser dans la compo
def aim(context, event, s):
    """Où tomberait ce qu'on tire → {dossier, voisin, image, place}, None si ce n'est pas un endroit pour lui. s : la compo tirée, None pour un média"""
    scene = context.scene
    folders_ops.drop = None
    if not in_comp(scene) or context.mode != "OBJECT":
        return None
    ici = under(context, event.mouse_x, event.mouse_y)
    if ici is None:
        return None
    w, a, r, x, y = ici
    loops = lambda host: s is not None and comp_lu.loops(host, s)
    if a.type == "DOPESHEET_EDITOR" and r.type in {"WINDOW", "CHANNELS"} and scene.ak_timeline and not scene.ak_2d and not a_blender(a.spaces.active):
        with context.temp_override(window=w, screen=w.screen, area=a, region=r):
            q = folders_ops.target(bpy.context, y, [])
            if q is None and folders_ops.blocks(bpy.context):
                return None
        f = round(r.view2d.region_to_view(x, 0)[0]) if r.type == "WINDOW" else None
        if q is None:
            return None if loops(scene) else {}
        if loops(comp_lu.host(scene, q[0])):
            return None
        folders_ops.drop = q[3:]
        return {"dest": q[0], "anchor": q[1], "after": q[2], "frame": f}
    if a.type == "VIEW_3D" and r.type == "WINDOW" and not loops(scene):
        v = a.spaces.active.region_3d
        p, d = region_2d_to_origin_3d(r, v, (x, y)), region_2d_to_vector_3d(r, v, (x, y))
        if abs(d.z) < 1e-6:
            return {}
        h = p - d * (p.z / d.z)
        near = abs(h.x) < .15 and abs(h.y) < .15        # tout près du centre : au centre
        return {"at": (0, 0) if near else (h.x, h.y)}
    return None


def lay(context, x, dest=None, anchor=None, after=False, frame=None, at=None):
    """Pose un élément du projet dans la compo ouverte → le calque, None si ça ne se peut pas"""
    scene = context.scene
    if x.kind == "COMP":
        return cl.place(context, x.ids[0], dest, anchor, after, frame, at)
    if x.kind == "SCENE":                               # une scène 3D remplit la compo, vue par sa caméra : l'endroit où on la lâche ne compte pas
        return None if decor.refus(x.ids[0]) else decor.poser(scene, x.ids[0])
    if x.kind == "DATA":                               # un tableau ne se montre pas : il se lit dans une expression
        return None
    now = scene.frame_current
    if frame is not None and frame != now:
        scene.frame_set(frame)                          # une vidéo, un son commencent où est la tête de lecture
    try:
        done = bpy.ops.nemo_kit.place(path=x.path, sequence=x.kind == "SEQUENCE") == {"FINISHED"}
    finally:
        if scene.frame_current != now:
            scene.frame_set(now)
    if not done:
        return None
    o = context.object
    if x.kind == "IMAGE" and frame is not None and frame > scene.frame_start:
        T().give_span(o, scene)
        T().set_span(o, frame, frame + scene.frame_end - scene.frame_start)
    if dest is not None or anchor is not None:
        folders.put(scene, [o], dest, anchor, after)
    if at is not None:
        o.location.x, o.location.y = at
    return o


def lay_all(op, context, L, **q):
    """Pose plusieurs éléments, le premier au-dessus"""
    done, scenes = [], [x for x in L if x.kind == "SCENE"]
    for x in reversed([x for x in L if x not in scenes[1:]]):       # une compo ne montre qu'une scène 3D
        o = lay(context, x, **q)
        if o is None:
            if x.kind == "SCENE":
                op.report({"WARNING"}, decor.refus(x.ids[0]))
            elif x.kind == "DATA":
                op.report({"INFO"}, donnees.mode(x.name))
            continue
        projet_range.tint_layer(x, o)
        done.append(o)
        if x.kind == "COMP" and filmed.on(o):           # dit comment la compo se montre, quand ce n'est pas comme d'habitude
            op.report({"INFO"}, f"« {comp_lu.comp_of(o).name} » se montre par sa caméra, avec ses lumières")
    if scenes[1:]:
        op.report({"WARNING"}, "Une compo ne montre qu'une scène 3D : la première est posée")
    if done:
        T().pick(context, done)
        T().refresh_visibility(context.scene)
        cl.paid()
    return done


# ---------------------------------------------------------------- choisir et tirer
def pick(key, extend=False, upto=False):
    if upto and chosen and chosen[-1] in shown and key in shown:
        i, j = sorted((shown.index(chosen[-1]), shown.index(key)))
        last = chosen[-1]
        chosen[:] = [*(shown[i:j + 1]), last]
        chosen[:] = list(dict.fromkeys([k for k in chosen if k != last] + [last]))
    elif extend:
        chosen.remove(key) if key in chosen else chosen.append(key)
    else:
        chosen[:] = [key]


def enter(op, context, x):
    """Double-clic"""
    if x.kind == "FOLDER":
        p = prefs()
        if p and p.projet_grille:
            context.window_manager.ak_projet_ici = x.key[2:]
            chosen.clear()
        else:
            projet_range.change(x.key[2:], ouvert=not x.open)
    elif x.kind in {"COMP", "SCENE"}:
        bpy.ops.nemo_kit.open_comp(name=x.name)
    elif in_comp(context.scene):
        lay_all(op, context, [x])


class AK_OT_project_row(bpy.types.Operator):
    "Clic : choisir. Double-clic : ouvrir une compo, déplier un dossier, ajouter un média à la compo. Glisser : ranger dans un dossier, ou poser dans la timeline ou dans la vue. Alt+glisser sur un calque : remplacer son média"
    bl_idname = "nemo_kit.project_row"
    bl_label = "Élément du projet"
    bl_options = {"INTERNAL"}
    key: StringProperty()
    more: BoolProperty(options={"SKIP_SAVE"}, description="Ajouter à ce qui est choisi, ou l'en retirer")
    upto: BoolProperty(options={"SKIP_SAVE"}, description="Choisir jusqu'ici")

    def invoke(self, context, event):
        self.x, self.y, self.moved, self.single = event.mouse_x, event.mouse_y, False, False
        if P.find(self.key) is None:
            return {"CANCELLED"}
        if self.key in chosen and not (self.more or self.upto):
            self.single = True                          # déjà choisi avec d'autres : on les tire ensemble, un simple clic ne garde que lui
        else:
            pick(self.key, self.more, self.upto)
        context.window_manager.modal_handler_add(self)
        redraw()
        return {"RUNNING_MODAL"}

    def held(self):
        """Ce qu'on tire : tout ce qui est choisi, sans ce qu'un dossier choisi emmène déjà"""
        L = picked() if self.key in chosen else [P.find(self.key)]
        inside = {q.key for x in L if x and x.kind == "FOLDER" for q in P.content(x.key[2:])}
        return [x for x in L if x and x.key not in inside]

    def track(self, context, event):
        L = self.held()
        home = aimed(context, event.mouse_x, event.mouse_y, P.everything())
        _hold["over"] = home[0] if home else None
        put = [x for x in L if x.kind != "FOLDER"]
        if edit_depot.vise(context, event, put if home is None else ()):       # au-dessus du mode Edit : il montre lui-même où ça tombe
            folders_ops.drop = None
            tire_calque.montre(None)
            context.window.cursor_modal_set("CROSSHAIR")
            return None, None, L, put
        if home is None and projet_remplace.voulu(event, put):
            folders_ops.drop = None
            projet_remplace.suit(context, event, put[0])
            redraw()
            T().redraw()
            return None, None, L, put
        tire_calque.montre(None)
        s = next((x.ids[0] for x in put if x.kind == "COMP"), None)
        q = aim(context, event, s) if home is None and put else None
        if home is None and s is not None and in_comp(context.scene) and comp_lu.loops(context.scene, s):
            say = comp_lu.said_loop(s)
        elif home is not None:
            d = P.find("D:" + home[0])
            say = f"Ranger dans « {d.name} »" if d else "Sortir de son dossier"
        else:
            say = f"Poser « {L[0].name} » : lâcher dans la timeline ou dans la vue" if len(L) == 1 else f"Poser {len(L)} éléments : lâcher dans la timeline ou dans la vue"
        context.window.cursor_modal_set("CROSSHAIR" if q is not None or home is not None else "STOP")
        context.workspace.status_text_set(say)
        redraw()
        T().redraw()
        return home, q, L, put

    def modal(self, context, event):
        if event.type in {"MOUSEMOVE", "INBETWEEN_MOUSEMOVE"}:
            if not self.moved and max(abs(event.mouse_x - self.x), abs(event.mouse_y - self.y)) > T().px(5):
                self.moved, _hold["key"] = True, self.key
                tire_calque.commence()
            if self.moved:
                self.track(context, event)
            return {"RUNNING_MODAL"}
        done = event.type == "LEFTMOUSE" and event.value == "RELEASE"
        if not done and event.type not in {"RIGHTMOUSE", "ESC"}:
            return {"RUNNING_MODAL"}
        home, q, L, put = self.track(context, event) if done and self.moved else (None, None, (), ())
        remplace = done and self.moved and home is None and projet_remplace.voulu(event, put)
        self.cancel(context)
        context.window.cursor_modal_restore()
        context.workspace.status_text_set(None)
        if done and not self.moved:
            self.click(context)
        elif done and home is None and edit_depot.lache(context, event, put):
            pass
        elif remplace:
            projet_remplace.lache(self, context, event, put[0])
        elif home is not None:
            if sum(projet_range.put(x, home[0]) for x in L):
                if home[0]:
                    projet_range.change(home[0], ouvert=True)
                bpy.ops.ed.undo_push(message="Ranger dans le projet")
        elif q is not None and lay_all(self, context, put, **q):
            bpy.ops.ed.undo_push(message="Poser une compo" if len(put) == 1 and put[0].kind == "COMP" else "Poser dans la compo")
        redraw()
        T().redraw()
        return {"FINISHED"}

    def click(self, context):
        now, (key, at) = time.monotonic(), _hold["clic"]
        _hold["clic"] = self.key, now
        if self.single:
            pick(self.key)
        if key == self.key and now - at < context.preferences.inputs.mouse_double_click_time / 1000:
            _hold["clic"] = "", 0.0
            enter(self, context, P.find(self.key))
            bpy.ops.ed.undo_push(message="Projet")

    def cancel(self, context):
        folders_ops.drop, _hold["key"], _hold["over"] = None, "", None
        edit_depot.oublie()
        tire_calque.finit()


def size(x):
    if x.kind == "COMP":
        r = x.ids[0].render
        return f"{r.resolution_x}×{r.resolution_y}"
    i = next((i for i in x.ids if isinstance(i, bpy.types.Image)), None)
    return "{}×{}".format(*legeres.taille(i)) if i and i.has_data and i.size[0] else ""


classes = (AK_OT_project_row,)


def register():
    for c in classes:
        bpy.utils.register_class(c)


def unregister():
    for c in reversed(classes):
        bpy.utils.unregister_class(c)
