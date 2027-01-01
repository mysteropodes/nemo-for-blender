"""Les dossiers de la timeline : commandes, menus, et le glisser des lignes"""
import bpy
from bpy.props import BoolProperty, EnumProperty, StringProperty
from . import attache, decor_marques, dossier, hors_saisie, marques_calque, nommer, tl_appui, tl_defile
from .dossiers_lus import branch, chosen, inner, parents, picked, tree
from .folders import focus, locks, new, put, settle
from .reperes import T, in_comp, is_3d
from .comp_lien import title

drop = None                                            # pendant un glissé : (y du trait, retrait, bande du dossier visé ou None)


def geometry(scene, c):
    """Montre ou cache la position, l'échelle, la rotation et l'opacité du dossier ; on l'ouvre pour les voir"""
    from .precomp import make
    k = make(scene, c)
    T().unfold(k)
    c.ak_ouvert = c.ak_ouvert or T().is_unfolded(k)


def live_keys(context):
    """Les images clés choisies. Celles d'un calque qui n'est plus sélectionné ne comptent plus, comme dans After"""
    t = T()
    keys = t.picked_keys_by_layer(context)
    if keys and context.selected_objects and not any(o.select_get() for o, *_q in keys):
        t.drop_keys(context)
        return []
    return keys


def delete(self, context):
    """Suppr : un dossier part avec tout ce qu'il contient"""
    from . import drawings, fx_clip, masque_vif, precomp
    from .graph_edit import widen
    t, scene = T(), context.scene
    if marques_calque.chosen(context):                  # un marqueur de calque est choisi : lui seul
        marques_calque.erase(context)
        t.redraw()
        return {"FINISHED"}
    if not live_keys(context) and (masque_vif.enleve(context) or fx_clip.delete(context)):  # un effet ou un masque est choisi : c'est lui qu'on supprime
        t.redraw()
        return {"FINISHED"}
    widen(context)
    dirs = picked(context)
    if live_keys(context) or not dirs:
        r = T().erase_layers(self, context)
        drawings.tell(self)
        return r
    rest = [o for o in t.picked_layers(context) if not inner(o)]
    gone = {o for c in dirs for o in c.all_objects}
    attache.orphans(scene, {o for o in {*rest, *gone} if not dossier.is_ctl(o)})
    for o in [o for o in rest if o not in gone]:
        bpy.data.objects.remove(o, do_unlink=True)
    for c in [c for c in dirs if not any(c in d.children_recursive for d in dirs)]:
        precomp.wipe(scene, c)
    settle(scene)
    t.refresh_visibility(scene)
    t.redraw()
    return {"FINISHED"}


def split(self, context):
    """Cmd+Maj+D : un dossier se coupe en deux dossiers"""
    from .commands import copy_whole
    from .dossier import ctl
    t, scene, f = T(), context.scene, context.scene.frame_current
    dirs = picked(context)
    if not dirs:
        return T().split_layers(self, context)
    rest, made = [o for o in t.picked_layers(context) if not inner(o)], []
    for c in dirs:
        k = ctl(c)
        a, b = t.span_of(k, scene)
        if not a < f <= b:
            continue
        t.give_span(k, scene)
        t.pick(context, [k])
        n = ctl(copy_whole(context)[0])
        t.set_span(n, f, b)
        t.set_span(k, a, f - 1)
        made.append(n)
    if rest:
        t.pick(context, rest)
        T().split_layers(self, context)
    if made:
        t.pick(context, made, extend=bool(rest))
    elif not rest:
        self.report({"WARNING"}, "Placer la tête de lecture à l'intérieur du dossier")
        return {"CANCELLED"}
    t.refresh_visibility(scene)
    t.redraw()
    return {"FINISHED"}


# ---------------------------------------------------------------- commandes
@hors_saisie.finit()
class AK_OT_folder(bpy.types.Operator):
    "Ranger les calques dans des dossiers"
    bl_idname = "nemo_kit.folder"
    bl_label = "Dossier"
    bl_options = {"REGISTER", "UNDO"}
    do: EnumProperty(items=[("NEW", "Grouper dans un dossier", "Range les calques sélectionnés dans un nouveau dossier"), ("INTO", "Ranger dans le dossier", ""), ("OUT", "Sortir du dossier", ""),
                            ("OPEN", "Ouvrir ou fermer le dossier", ""), ("GEO", "Montrer ou cacher la géométrie du dossier", ""), ("UNGROUP", "Dégrouper le dossier", "Retire le dossier, ses calques restent"), ("DELETE", "Supprimer le dossier et ses calques", ""), ("ENTER", "Ouvrir seul, comme une précomposition", "Ne montre plus que ce dossier. Le nom de la composition, au-dessus de la timeline, ramène à tout"),
                            ("LEAVE", "Revenir à la composition", "")])
    name: StringProperty(options={"HIDDEN", "SKIP_SAVE"})

    @classmethod
    def description(cls, context, p):
        i = p.bl_rna.properties["do"].enum_items[p.do]
        return i.description or i.name

    @classmethod
    def poll(cls, context):
        return bool(T()) and hors_saisie.libre(context)

    def execute(self, context):
        t, scene = T(), context.scene
        from . import dossier, dossier_ouvert, precomp
        c = bpy.data.collections.get(self.name) or chosen(context)
        objs = dossier.items(decor_marques.sans(self, [o for o in t.layers(context) if o.select_get()]), scene)
        dirs = [x for x in objs if isinstance(x, bpy.types.Collection)]
        objs = [o for o in objs if not any(o != d and (o in set(d.all_objects) or o in d.children_recursive) for d in dirs)]      # un dossier emporte déjà son contenu
        if self.do == "NEW":
            c = new(context, objs, self.name or "Dossier")
            focus(context, c)
            self.report({"INFO"}, f"{len(objs)} calque{'s' * (len(objs) > 1)} dans « {c.name} »" if objs else f"« {c.name} » est vide : glisser des calques dessus")
        elif self.do == "OUT":
            nodes = tree(scene)
            up = parents(nodes)
            for c in {up[o] for o in objs} - {None}:    # chacun ressort juste sous son dossier
                put(scene, [o for o in objs if up[o] == c], up[c], c, True)
        elif self.do == "LEAVE":
            dossier_ouvert.enter(context, None)
        elif c is None:
            self.report({"INFO"}, "Choisir d'abord un dossier")
            return {"CANCELLED"}
        elif self.do == "INTO":
            put(scene, [o for o in objs if o != c and not (isinstance(o, bpy.types.Collection) and c in o.children_recursive)], c)
            c.ak_ouvert = True
        elif self.do == "ENTER":
            dossier_ouvert.enter(context, c)
        elif self.do == "OPEN":
            c.ak_ouvert = not c.ak_ouvert
        elif self.do == "GEO":
            geometry(scene, c)
        elif self.do == "UNGROUP":
            from . import comp_lu, unprecomp
            if comp_lu.shown(c):                        # une compo posée se défait sans changer l'image
                if not unprecomp.run(context, [dossier.ctl(c)], self.report):
                    return {"CANCELLED"}
            else:
                ungroup(scene, c)
        else:
            for c in picked(context) or [c]:
                precomp.wipe(scene, c)
            settle(scene)
        t.refresh_visibility(scene)
        t.redraw()
        return {"FINISHED"}


class AK_OT_folder_rename(bpy.types.Operator):
    "Renommer le dossier"
    bl_idname = "nemo_kit.folder_rename"
    bl_label = "Renommer le dossier"
    bl_options = {"REGISTER", "UNDO"}
    name: StringProperty(name="Nom")
    old: StringProperty(options={"HIDDEN"})

    def invoke(self, context, event):
        c = chosen(context)
        if c is None or nommer.ask(c):     # la saisie en place posera sa propre étape d'annulation
            return {"CANCELLED"}
        self.old, self.name = c.name, title(c)
        return context.window_manager.invoke_props_dialog(self)

    def execute(self, context):
        c = bpy.data.collections.get(self.old)
        if c is None or not nommer.name(c, self.name):
            return {"CANCELLED"}
        self.old = c.name
        T().redraw()
        return {"FINISHED"}


class AK_OT_folder_key(bpy.types.Operator):
    "Entrée renomme le dossier choisi, Suppr l'efface avec ses calques ; sans dossier choisi, la touche garde son rôle"
    bl_idname = "nemo_kit.folder_key"
    bl_label = "Touche sur un dossier"
    bl_options = {"INTERNAL"}
    do: EnumProperty(items=[("RENAME", "", ""), ("DELETE", "", "")])

    def invoke(self, context, event):
        t = T()
        if not t or not in_comp(context.scene) or context.mode != "OBJECT" or chosen(context) is None:
            return {"PASS_THROUGH"}
        if self.do == "RENAME":                         # ouverte pendant l'appui, la fenêtre se validerait aussitôt
            where = {"window": context.window, "area": context.area, "region": context.region}

            def later():
                with bpy.context.temp_override(**where):
                    bpy.ops.nemo_kit.folder_rename("INVOKE_DEFAULT")
            bpy.app.timers.register(later, first_interval=.01)
            return {"FINISHED"}
        if any(k.select_control_point for fc in t.all_curves(t.picked_layers(context)) for k in fc.keyframe_points):
            return {"PASS_THROUGH"}                     # des clés choisies s'effacent avant les calques
        bpy.ops.nemo_kit.folder("EXEC_DEFAULT", True, do="DELETE")     # True : une étape d'annulation à elle
        return {"FINISHED"}


# ---------------------------------------------------------------- glisser une ligne
def blocks(context):
    """[(haut, bas, calque ou dossier)] des lignes visibles, propriétés comprises"""
    t = T()
    rows, subs, _y, _h = t.rows(context, context.region)
    q = sorted([(y1, o) for _i, o, _y0, y1 in rows] + [(s[3], s[0]) for s in subs if s[1] == t.ROW_FOLDER], key=lambda q: -q[0])
    end = min([r[2] for r in rows] + [s[2] for s in subs], default=0)
    return [(y, q[i + 1][0] if i + 1 < len(q) else end, o) for i, (y, o) in enumerate(q)]


def target(context, my, items):
    """Où tomberait ce qu'on glisse : (dossier, voisin, après ?, y du trait, retrait, bande du dossier visé)"""
    B, up, my = blocks(context), parents(tree(context.scene)), tl_defile.held(context, my)
    if not B:
        return None
    is_dir = lambda o: isinstance(o, bpy.types.Collection)
    hit = next((b for b in B if b[1] <= my < b[0]), None)
    if hit is None:
        return (None, None, False, B[-1][1], 0, None) if my < B[-1][1] else (None, next(b[2] for b in B if up[b[2]] is None), False, B[0][0], 0, None)
    y1, y0, o = hit
    if any(is_dir(i) and (o == i or i in _ups(o, up)) for i in items):       # un dossier ne se range pas dans lui-même
        return None
    from .comp_lu import refused
    if refused(context.scene, items, o if is_dir(o) else up[o]):
        return None
    depth = len(_ups(o, up))
    if is_dir(o):
        k = (y1 - my) / max(1, y1 - y0)
        if k < .25:
            return up[o], o, False, y1, depth, None
        if k > .75 and not o.ak_ouvert:
            return up[o], o, True, y0, depth, None
        first = next((n[1] for n in branch(tree(context.scene), o)), None)
        return o, first, False, None, depth + 1, (y0, y1)
    after = my < (y1 + y0) / 2
    return up[o], o, after, y0 if after else y1, depth, None


def _ups(o, up):
    out = []
    while up.get(o) is not None:
        o = up[o]
        out.append(o)
    return out


class AK_OT_row_drag(bpy.types.Operator):
    "Clic : choisir le calque. Glisser : le changer de place, le ranger dans un dossier ou l'en sortir"
    bl_idname = "nemo_kit.row_drag"
    bl_label = "Déplacer dans la liste"
    bl_options = {"REGISTER", "UNDO"}
    shift: BoolProperty(options={"SKIP_SAVE"})         # lancé par un autre clic : les touches tenues ne passent pas toutes seules
    cmd: BoolProperty(options={"SKIP_SAVE"})

    @tl_appui.follows
    def invoke(self, context, event):
        t = T()
        my = event.mouse_region_y
        hit = next((b[2] for b in blocks(context) if b[1] <= my < b[0]), None)
        if hit is None:
            return {"CANCELLED"}
        self.y, self.moved, self.obj = my, False, None
        if isinstance(hit, bpy.types.Collection):
            from .precomp import make
            from .dossier import ctl
            k = make(context.scene, hit)
            if self.cmd and k.select_get():
                k.select_set(False)
                t.redraw()
                return {"FINISHED"}
            if not k.select_get() or self.shift:
                focus(context, hit, self.shift or self.cmd)
            context.view_layer.objects.active = ctl(hit)
            self.items = [hit]
        else:
            was = context.view_layer.objects.active
            if self.cmd:
                if hit.select_get():
                    hit.select_set(False)
                    t.refresh_visibility(context.scene)
                else:
                    t.pick(context, [hit], extend=True)
                t.redraw()
                return {"FINISHED"}
            if self.shift:                              # Maj : tout ce qui est entre les deux, comme dans After
                L = [r[1] for r in t.tree_rows(context) if r[0] == "OBJ" and r[3]]
                a = L.index(was) if was in L and was.select_get() else L.index(hit)
                b = L.index(hit)
                t.pick(context, L[min(a, b):max(a, b) + 1], extend=True)
            elif not hit.select_get():
                t.pick(context, [hit])
            else:
                self.obj = hit                          # déjà choisi avec d'autres : au relâchement seulement, il reste seul
            context.view_layer.objects.active = hit
            self.items = [o for o in t.layers(context) if o.select_get() and not o.hide_select and not inner(o)]
        context.window_manager.modal_handler_add(self)
        t.redraw()
        return {"RUNNING_MODAL"}

    def rolled(self, d):
        self.y += d

    @tl_defile.rolling(lambda self, event: self.moved)
    def modal(self, context, event):
        global drop
        t = T()
        if event.type == "MOUSEMOVE":
            self.moved = self.moved or abs(event.mouse_region_y - self.y) > t.px(5)
            if self.moved:
                q = target(context, event.mouse_region_y, self.items)
                drop = q[3:] if q else None
                context.area.header_text_set(f"Ranger dans « {q[0].name} »" if q and q[0] else "Changer l'ordre des calques")
                t.redraw()
            return {"RUNNING_MODAL"}
        done = event.type == "LEFTMOUSE" and event.value == "RELEASE"
        if not done and event.type not in {"RIGHTMOUSE", "ESC"}:
            return {"RUNNING_MODAL"}
        drop = None
        context.area.header_text_set(None)
        t.redraw()
        if done and self.moved:
            q = target(context, event.mouse_region_y, self.items)
            if q:
                put(context.scene, self.items, *q[:3])
                t.refresh_visibility(context.scene)
                from .empile import sync_stack
                sync_stack(context.scene)
        elif done and self.obj:
            t.pick(context, [self.obj])
        return {"FINISHED"} if done else {"CANCELLED"}


# ---------------------------------------------------------------- menus
EN_PLUS = []                                            # f(l, context) : ce que d'autres ajoutent au menu d'un dossier (jeu_ui.py)


class AK_MT_folder(bpy.types.Menu):
    bl_idname = "AK_MT_folder"
    bl_label = "Dossier"

    def draw(self, context):
        l, c = self.layout, chosen(context)
        l.operator_context = "INVOKE_DEFAULT"
        if c is None:
            l.label(text="Aucun dossier choisi")
            return
        from .comp_lu import shown
        from .comp_ui import in_menu as as_comp
        if not shown(c):
            l.operator("nemo_kit.folder", text="Ouvrir seul").do = "ENTER"
        as_comp(l, context, c)
        for f in EN_PLUS:
            f(l, context)
        l.separator()
        l.operator("nemo_kit.folder_rename", text="Renommer…")
        l.operator("nemo_kit.folder", text="Replier" if c.ak_ouvert else "Déplier").do = "OPEN"
        l.menu("AK_MT_label")
        l.operator("nemo_kit.folder", text="Cacher sa géométrie" if T().is_unfolded(context.object) else "Montrer sa géométrie").do = "GEO"
        from .switches import in_menu as options
        options(l, context)
        l.separator()
        l.menu("AK_MT_effects")
        l.operator("nemo_kit.layer_3d", text="Dossier 3D", icon="CHECKMARK" if is_3d(context.object) else "NONE")
        l.menu("AK_MT_matte_layer")
        l.menu("AK_MT_transform")
        l.menu("AK_MT_remap")
        l.menu("AK_MT_layers_time")
        l.menu("AK_MT_index")
        l.menu("AK_MT_parents")
        for do, text in (("CUT", "Couper"), ("COPY", "Copier"), ("PASTE", "Coller")):
            l.operator("nemo_kit.press", text=text).do = do
        l.operator("nemo_kit.duplicate", text="Dupliquer")
        if not shown(c):
            l.operator("nemo_kit.folder", text="Dégrouper le dossier").do = "UNGROUP"
        l.operator("nemo_kit.folder", text="Supprimer le calque" if shown(c) else "Supprimer le dossier et ses calques").do = "DELETE"


class AK_MT_into(bpy.types.Menu):
    bl_idname = "AK_MT_into"
    bl_label = "Ranger dans"

    def draw(self, context):
        q = [c for c in context.scene.collection.children_recursive if c.get("ak_dossier") and c not in picked(context)]
        for c in q:
            o = self.layout.operator("nemo_kit.folder", text=c.name, icon="FILE_FOLDER", translate=False)
            o.do, o.name = "INTO", c.name
        if not q:
            self.layout.label(text="Pas encore de dossier")


def in_menu(l, context):
    """Dans le menu du calque"""
    l.operator("nemo_kit.folder", text="Grouper dans un dossier").do = "NEW"
    l.menu("AK_MT_into")
    up = parents(tree(context.scene))
    if any(up.get(o) for o in context.selected_objects):
        l.operator("nemo_kit.folder", text="Sortir du dossier").do = "OUT"


def ungroup(scene, c):
    from .precomp import drop_ctl
    from .dossier import ctl
    if "ak_cp" in (ctl(c) or ()):                       # une compo posée devient d'abord un dossier ordinaire
        from .comp_layer import free
        free(scene, ctl(c))
    drop_ctl(scene, c)
    nodes = tree(scene)
    up = parents(nodes).get(c)
    put(scene, [n[1] for n in branch(nodes, c)], up, c)
    bpy.data.collections.remove(c)
    locks(scene)
    settle(scene)
    T().refresh_visibility(scene)


classes = (AK_OT_folder, AK_OT_folder_rename, AK_OT_folder_key, AK_OT_row_drag, AK_MT_folder, AK_MT_into)


def register():
    for c in classes:
        bpy.utils.register_class(c)


def unregister():
    for c in reversed(classes):
        bpy.utils.unregister_class(c)
