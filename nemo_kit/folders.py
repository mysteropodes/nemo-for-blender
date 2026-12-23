"""Dossiers de calques (Cmd+G). Un dossier est une collection de Blender :
il suit donc le projet partout, même sans Nemo Kit. L'ordre de la liste reste celui de l'empilement à l'image."""
import bpy
from bpy.props import BoolProperty, EnumProperty, StringProperty
from . import tl_appui, tl_defile
from .units import T, in_comp

inner = lambda o: "ak_ctl" in o or "ak_dessous" in o or "ak_cadre" in o       # objets de travail d'un dossier (voir precomp.py), jamais dans la liste
drop = None                                            # pendant un glissé : (y du trait, retrait, bande du dossier visé ou None)


# ---------------------------------------------------------------- lecture
def tree(scene):
    """Arbre des calques, du dessus au dessous : ["OBJ", calque] ou ["COLL", dossier, [contenu]]. Un dossier se place là où est son premier calque."""
    objs = sorted((o for o in scene.objects if o is not None and not inner(o)), key=lambda o: (getattr(o, "ak_ordre", 0), o.name))
    rank, seen = {o: (getattr(o, "ak_ordre", 0), i) for i, o in enumerate(objs)}, set()

    def walk(c):
        out = []
        for ch in c.children:
            kids, r = walk(ch)
            if r is None:
                if not ch.get("ak_dossier"):           # collection vide venue d'ailleurs : rien à montrer
                    continue
                r = ch.get("ak_rang", -1e6), -1
            out.append((r, ["COLL", ch, kids]))
        for o in c.objects:
            if o in rank and o not in seen:
                seen.add(o)
                out.append((rank[o], ["OBJ", o]))
        out.sort(key=lambda q: q[0])
        return [n for _r, n in out], out[0][0] if out else None
    return walk(scene.collection)[0]


def flat(nodes):
    return [o for n in nodes for o in ([n[1]] if n[0] == "OBJ" else flat(n[2]))]


def commit(scene, nodes):
    """Écrit les numéros d'ordre d'après l'arbre"""
    i = 0

    def walk(ns):
        nonlocal i
        for n in ns:
            if n[0] == "COLL":
                if n[1].get("ak_dossier"):
                    n[1]["ak_rang"] = i - .5
                walk(n[2])
            else:
                if n[1].ak_ordre != i:
                    n[1].ak_ordre = i
                i += 1
    walk(nodes)


def ordered(scene):
    """Les calques dans l'ordre de la liste ; remet les numéros d'aplomb si un calque s'est glissé au milieu d'un dossier"""
    nodes = tree(scene)
    out = flat(nodes)
    q = [getattr(o, "ak_ordre", 0) for o in out]
    if any(b < a for a, b in zip(q, q[1:])):
        commit(scene, nodes)
    return out


def ordered_layers(context):
    here = set(T().scene_layers(context))
    return [o for o in flat(tree(context.scene)) if o in here]


def parents(nodes, up=None, out=None):
    """{calque ou dossier: dossier qui le contient, ou None}"""
    out = {} if out is None else out
    for n in nodes:
        out[n[1]] = up
        if n[0] == "COLL":
            parents(n[2], n[1], out)
    return out


def branch(nodes, c):
    """Contenu du dossier c dans l'arbre ; la racine pour None"""
    if c is None:
        return nodes
    for n in nodes:
        if n[0] == "COLL":
            r = n[2] if n[1] == c else branch(n[2], c)
            if r is not None:
                return r
    return None


def marked(scene, prop):
    """Calques rangés dans un dossier masqué, isolé ou verrouillé"""
    out = set()
    for c in scene.collection.children_recursive:
        if getattr(c, prop):
            out.update(c.all_objects)
    return out


def content(context, c):
    return T().folder_layers(context, c)


def span(c, scene):
    """Entrée et sortie d'un dossier : celles de ses calques"""
    k = c.get("ak_ctl")
    if k and k.ak_duree:
        return k.ak_entree, k.ak_sortie
    r = [T().span_of(o, scene) for o in c.all_objects if o.name in scene.objects and not o.get("ak_camera") and not inner(o)]
    return (min(a for a, _ in r), max(b for _, b in r)) if r else None


def chosen(context):
    """Le dossier sélectionné, s'il est seul"""
    from .precomp import folder
    L = context.selected_objects
    return folder(L[0], context.scene) if len(L) == 1 else None


def picked(context):
    """Tous les dossiers sélectionnés"""
    from .precomp import folder
    return [c for c in (folder(o, context.scene) for o in context.selected_objects) if c]


# ---------------------------------------------------------------- écriture
def _relink(scene, n, dest):
    to, here = dest or scene.collection, [scene.collection, *scene.collection.children_recursive]
    kind = "objects" if n[0] == "OBJ" else "children"
    if n[1].name not in getattr(to, kind):
        getattr(to, kind).link(n[1])
    for c in here:
        if c != to and n[1].name in getattr(c, kind):
            getattr(c, kind).unlink(n[1])


def _take(nodes, items):
    out = []
    for n in list(nodes):
        if n[1] in items:
            nodes.remove(n)
            out.append(n)
        elif n[0] == "COLL":
            out += _take(n[2], items)
    return out


def put(scene, items, dest=None, anchor=None, after=False):
    """Range des calques ou des dossiers dans `dest` (la racine pour None), avant ou après `anchor` (à la fin pour None)"""
    from .comp_layer import refused
    if refused(scene, items, dest):                     # une compo ne se range pas dans elle-même
        return
    nodes = tree(scene)
    line = branch(nodes, dest)
    i = next((k + after for k, n in enumerate(line) if n[1] == anchor), len(line))
    stay = next((n for n in line[i:] if n[1] not in items), None)
    moved = _take(nodes, items)
    i = line.index(stay) if stay else len(line)
    line[i:i] = moved
    for n in moved:
        _relink(scene, n, dest)
    commit(scene, nodes)
    locks(scene)
    settle(scene)


def settle(scene):
    from . import mattes, precomp
    precomp.settle(scene)
    mattes.settle(scene)


def locks(scene):
    """Un dossier verrouillé verrouille ses calques ; en l'ouvrant, ceux qui l'étaient déjà le restent"""
    shut = marked(scene, "ak_lock")
    for o in scene.objects:
        if o in shut and not o.hide_select:
            o.select_set(False)
            o.hide_select = True
            o["ak_verrou"] = 1
        elif o not in shut and "ak_verrou" in o:
            o.hide_select = False
            del o["ak_verrou"]


def focus(context, c, extend=False):
    """Choisit le dossier : ses propriétés et ses effets sont alors ceux de tout son contenu"""
    from .precomp import make
    k = make(context.scene, c)
    k.hide_select = c.ak_lock
    T().pick(context, [] if c.ak_lock else [k], extend=extend)


def new(context, objs, name="Dossier"):
    """Nouveau dossier autour de ces calques ou dossiers"""
    from .precomp import make
    scene, i = context.scene, 1
    while f"{name} {i}" in bpy.data.collections:
        i += 1
    c = bpy.data.collections.new(f"{name} {i}")
    c["ak_dossier"] = 1
    scene.collection.children.link(c)
    nodes = tree(scene)
    up = parents(nodes)
    homes = {up.get(o) for o in objs}
    dest = homes.pop() if len(homes) == 1 else None     # tous du même dossier : le nouveau s'y range
    line = [n for n in branch(nodes, dest) if n[1] != c]
    first = next((n[1] for n in line if n[1] in objs or n[0] == "COLL" and any(o in objs for o in flat(n[2]))), line[0][1] if line else None)
    put(scene, [c], dest, first)
    put(scene, objs, c)
    make(scene, c)
    settle(scene)
    return c


def ungroup(scene, c):
    from .precomp import ctl, drop_ctl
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
    from . import drawings, fx_clip, precomp
    from .graph_edit import widen
    t, scene = T(), context.scene
    if not live_keys(context) and fx_clip.delete(context):  # un effet est choisi : c'est lui qu'on supprime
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
    from .precomp import ctl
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
class AK_OT_folder(bpy.types.Operator):
    "Ranger les calques dans des dossiers"
    bl_idname = "nemo_kit.folder"
    bl_label = "Dossier"
    bl_options = {"REGISTER", "UNDO"}
    do: EnumProperty(items=[("NEW", "Grouper dans un dossier", "Range les calques sélectionnés dans un nouveau dossier"), ("INTO", "Ranger dans le dossier", ""), ("OUT", "Sortir du dossier", ""),
                            ("OPEN", "Ouvrir ou fermer le dossier", ""), ("UNGROUP", "Dégrouper le dossier", "Retire le dossier, ses calques restent"), ("DELETE", "Supprimer le dossier et ses calques", ""), ("ENTER", "Ouvrir seul, comme une précomposition", "Ne montre plus que ce dossier. Le nom de la composition, au-dessus de la timeline, ramène à tout"),
                            ("LEAVE", "Revenir à la composition", "")])
    name: StringProperty(options={"HIDDEN", "SKIP_SAVE"})

    @classmethod
    def description(cls, context, p):
        i = p.bl_rna.properties["do"].enum_items[p.do]
        return i.description or i.name

    @classmethod
    def poll(cls, context):
        return bool(T()) and context.mode == "OBJECT"

    def execute(self, context):
        t, scene = T(), context.scene
        from . import precomp
        c = bpy.data.collections.get(self.name) or chosen(context)
        objs = precomp.items([o for o in t.layers(context) if o.select_get()], scene)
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
            precomp.enter(context, None)
        elif c is None:
            self.report({"INFO"}, "Choisir d'abord un dossier")
            return {"CANCELLED"}
        elif self.do == "INTO":
            put(scene, [o for o in objs if o != c and not (isinstance(o, bpy.types.Collection) and c in o.children_recursive)], c)
            c.ak_ouvert = True
        elif self.do == "ENTER":
            precomp.enter(context, c)
        elif self.do == "OPEN":
            c.ak_ouvert = not c.ak_ouvert
        elif self.do == "UNGROUP":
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
        if c is None:
            return {"CANCELLED"}
        from .comp_layer import title
        self.old, self.name = c.name, title(c)
        return context.window_manager.invoke_props_dialog(self)

    def execute(self, context):
        c = bpy.data.collections.get(self.old)
        from .comp_layer import title
        if c is None or not self.name.strip() or self.name.strip() == title(c):
            return {"CANCELLED"}
        c.name = self.name.strip()
        self.old = c.name
        settle(context.scene)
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
    from .comp_layer import refused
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
            from .precomp import ctl, make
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
                from .layers import sync_stack
                sync_stack(context.scene)
        elif done and self.obj:
            t.pick(context, [self.obj])
        return {"FINISHED"} if done else {"CANCELLED"}


# ---------------------------------------------------------------- menus
class AK_MT_folder(bpy.types.Menu):
    bl_idname = "AK_MT_folder"
    bl_label = "Dossier"

    def draw(self, context):
        l, c = self.layout, chosen(context)
        l.operator_context = "INVOKE_DEFAULT"
        if c is None:
            l.label(text="Aucun dossier choisi")
            return
        from .comp_layer import shown
        from .comp_ui import in_menu as as_comp
        if not shown(c):
            l.operator("nemo_kit.folder", text="Ouvrir seul").do = "ENTER"
        as_comp(l, context, c)
        l.separator()
        l.operator("nemo_kit.folder_rename", text="Renommer…")
        l.operator("nemo_kit.folder", text="Replier" if c.ak_ouvert else "Déplier").do = "OPEN"
        l.prop_menu_enum(c, "color_tag", text="Étiquette")
        from .switches import in_menu as options
        options(l, context)
        l.separator()
        l.menu("AK_MT_effects")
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


def _seen(self, context):
    if T() and context.scene:
        T().refresh_visibility(context.scene)


def _locked(self, context):
    if context.scene:
        locks(context.scene)


classes = (AK_OT_folder, AK_OT_folder_rename, AK_OT_folder_key, AK_OT_row_drag, AK_MT_folder, AK_MT_into)


def register():
    C = bpy.types.Collection
    C.ak_hide = BoolProperty(name="Masquer le dossier", update=_seen)
    C.ak_solo = BoolProperty(name="Isoler le dossier", update=_seen)
    C.ak_lock = BoolProperty(name="Verrouiller le dossier", update=_locked)
    for c in classes:
        bpy.utils.register_class(c)


def unregister():
    for c in reversed(classes):
        bpy.utils.unregister_class(c)
    for k in ("ak_hide", "ak_solo", "ak_lock"):
        delattr(bpy.types.Collection, k)
