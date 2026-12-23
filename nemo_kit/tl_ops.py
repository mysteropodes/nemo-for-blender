"""Commandes de la timeline : clés, calques, propriétés affichées, parent, marqueurs, zone de travail."""
import bpy
from bpy.props import BoolProperty, EnumProperty, FloatProperty, FloatVectorProperty, IntProperty, StringProperty
from . import drawings, folders, gestures, machine, precomp, skin, tl_data, tl_keys, traj
from .units import T

UNDO = {"REGISTER", "UNDO"}
CMD = machine.words("Cmd")


# ---------------------------------------------------------------- réglages, et d'où vient l'appel
def prefs():
    a = bpy.context.preferences.addons.get(__package__)
    return a.preferences if a else None


def influence():
    p = prefs()
    return p.tl_influence if p else 33.33


def foreign(context, event):
    """Touche pressée là où notre timeline n'est pas : Blender garde la sienne. Un menu, un bouton ou un script passent toujours"""
    s = context.space_data
    if T().is_open(context) or s and s.type == "GRAPH_EDITOR" and context.scene.ak_timeline:
        return False
    return event.value == "PRESS" and event.type not in {"LEFTMOUSE", "NONE", "TIMER", "WINDOW_DEACTIVATE"}


def say(self, kind, text):
    """Un script peut appeler nos fonctions sans commande : alors rien à dire"""
    if self is not None:
        self.report({kind}, text)


class _Keyed:
    """Une commande qui a sa touche"""

    def invoke(self, context, event):
        return {"PASS_THROUGH"} if foreign(context, event) else self.ask(context, event)

    def ask(self, context, event):
        return self.execute(context)


def free(context, objs):
    return [o for o in objs if not o.hide_select]


def tops(context, objs):
    """Sans les calques dont le dossier est choisi aussi : il les emporte déjà"""
    scene = context.scene
    inside = {o for c in (precomp.folder(o, scene) for o in objs if precomp.is_ctl(o)) if c for o in c.all_objects}
    return [o for o in objs if o not in inside]


# ---------------------------------------------------------------- copier, scinder, effacer
def _above(scene, pairs):
    """Place chaque copie juste au-dessus de son modèle"""
    nodes, twins = folders.tree(scene), {o: n for o, n in pairs}
    new = set(twins.values())

    def walk(L):
        out = []
        for n in L:
            if n[0] == "COLL":
                n[2] = walk(n[2])
            elif n[1] in new:
                continue
            elif n[1] in twins:
                out.append(["OBJ", twins[n[1]]])
            out.append(n)
        return out
    folders.commit(scene, walk(nodes))
    folders.settle(scene)


def _copies(context, objs, own_data):
    pairs = [(o, tl_data.twin(o, own_data)) for o in objs]
    for o, n in pairs:
        for c in o.users_collection:
            c.objects.link(n)
    _above(context.scene, pairs)
    return pairs


def copy_layers(self, context):
    """Copies des calques choisis, avec leur forme et leur animation à elles ; ce sont elles qui restent choisies. Les rend"""
    t = T()
    pairs = _copies(context, [o for o in free(context, t.picked_layers(context)) if not precomp.inner(o)], True)
    t.pick(context, [n for _o, n in pairs])
    return [n for _o, n in pairs]


def split_layers(self, context):
    """Coupe à la tête de lecture : l'original finit à l'image d'avant, la copie prend la suite"""
    t, scene, f = T(), context.scene, context.scene.frame_current
    cut = []
    for o in free(context, t.picked_or_active(context)):
        a, b = t.span_of(o, scene)
        if not precomp.inner(o) and a < f <= b:
            cut.append((o, a, b))
    if not cut:
        say(self, "WARNING", "Placer la tête de lecture à l'intérieur du calque")
        return {"CANCELLED"}
    for o, _a, _b in cut:
        t.give_span(o, scene)
    pairs = _copies(context, [q[0] for q in cut], False)
    for (o, n), (_o, a, b) in zip(pairs, cut):
        t.set_span(o, a, f - 1)
        t.set_span(n, f, b)
    t.pick(context, [n for _o, n in pairs])
    t.redraw()
    return {"FINISHED"}


def erase_layers(self, context):
    """Les clés choisies d'abord ; sinon les calques"""
    t, scene = T(), context.scene
    K = folders.live_keys(context)
    if K:
        traj.guard({o for o, _fc, _k in K})
        n = tl_keys.erase(context, K)
        say(self, "INFO", f"{n} clés effacées" if n > 1 else "1 clé effacée")
    else:
        L = [o for o in free(context, t.picked_layers(context)) if not precomp.inner(o)]
        if not L:
            return {"CANCELLED"}
        n = len(L)
        for o in L:
            bpy.data.objects.remove(o, do_unlink=True)
        folders.settle(scene)
        say(self, "INFO", f"{n} calques supprimés" if n > 1 else "1 calque supprimé")
    t.refresh_visibility(scene)
    t.redraw()
    return {"FINISHED"}


class AK_OT_erase(_Keyed, bpy.types.Operator):
    "Effacer les clés choisies, ou à défaut les calques et les dossiers choisis"
    bl_idname, bl_label, bl_options = "nemo_kit.erase", "Supprimer", UNDO

    def execute(self, context):
        return folders.delete(self, context)


class AK_OT_layer_split(_Keyed, bpy.types.Operator):
    "Couper le calque en deux à la tête de lecture"
    bl_idname, bl_label, bl_options = "nemo_kit.layer_split", "Scinder le calque", UNDO

    def execute(self, context):
        return folders.split(self, context)


# ---------------------------------------------------------------- clés
class AK_OT_ease(_Keyed, bpy.types.Operator):
    "Lissage de vitesse : arrêt en douceur sur les clés choisies, ou sur toutes celles du calque"
    bl_idname, bl_label, bl_options = "nemo_kit.ease", "Lissage de vitesse", UNDO
    mode: EnumProperty(items=[("BOTH", "Lissage de vitesse", ""), ("IN", "Lissage à l'approche", ""), ("OUT", "Lissage à l'éloignement", "")])

    def execute(self, context):
        q = influence()
        return self.smooth(context, self.mode, q, q)

    def smooth(self, context, mode, a, b):
        n = T().smooth(tl_keys.owners(context), mode, a, b)
        T().redraw()
        if not n:
            self.report({"WARNING"}, "Aucune clé à lisser")
            return {"CANCELLED"}
        self.report({"INFO"}, f"Lissage : {n} clés")
        return {"FINISHED"}


class AK_OT_keys_speed(_Keyed, bpy.types.Operator):
    "Influence de l'arrivée et du départ des clés choisies"
    bl_idname, bl_label, bl_options = "nemo_kit.keys_speed", "Vitesse d'image clé", UNDO
    infl_in: FloatProperty(name="Influence entrante (%)", default=33.33, min=.1, max=100)
    infl_out: FloatProperty(name="Influence sortante (%)", default=33.33, min=.1, max=100)

    def ask(self, context, event):
        return context.window_manager.invoke_props_dialog(self, width=280)

    def execute(self, context):
        return AK_OT_ease.smooth(self, context, "BOTH", self.infl_in, self.infl_out)


KINDS = [("LINEAR", "Linéaire", "Vitesse constante d'une clé à l'autre"), ("AUTO", "Bézier automatique", "Courbe douce, réglée toute seule"), ("CONT", "Bézier continu", "Les deux poignées restent alignées"),
         ("BEZIER", "Bézier", "Les deux poignées sont libres"), ("HOLD", "Maintien", "La valeur reste jusqu'à la clé suivante"), ("TOGGLE_HOLD", "Activer/désactiver le maintien", "")]


class AK_OT_keys_kind(_Keyed, bpy.types.Operator):
    "Interpolation des clés choisies, ou de toutes celles du calque"
    bl_idname, bl_label, bl_options = "nemo_kit.keys_kind", "Interpolation d'image clé", UNDO
    kind: EnumProperty(items=KINDS)

    @classmethod
    def description(cls, context, p):
        return next(k[2] for k in KINDS if k[0] == p.kind) or cls.__doc__

    def execute(self, context):
        K = tl_keys.aimed(context, tl_keys.owners(context))
        if not K:
            self.report({"WARNING"}, "Aucune clé à changer")
            return {"CANCELLED"}
        T().set_shape(K, self.kind)
        T().redraw()
        return {"FINISHED"}


class AK_MT_keys_kind(bpy.types.Menu):
    bl_idname, bl_label = "AK_MT_keys_kind", "Image clé"

    def draw(self, context):
        l = self.layout
        for k, n, _d in KINDS[:-1]:
            l.operator("nemo_kit.keys_kind", text=n).kind = k
        l.separator()
        for k, n in (("BOTH", "Lissage de vitesse"), ("IN", "Lissage à l'approche"), ("OUT", "Lissage à l'éloignement")):
            l.operator("nemo_kit.ease", text=n).mode = k
        l.operator("nemo_kit.keys_speed", text="Vitesse d'image clé…")
        l.separator()
        l.operator("nemo_kit.press", text="Copier").do = "COPY"
        l.operator("nemo_kit.erase", text="Supprimer")


class AK_OT_keys_menu(_Keyed, bpy.types.Operator):
    "Ouvrir le menu des images clés"
    bl_idname, bl_label = "nemo_kit.keys_menu", "Interpolation d'image clé"

    def execute(self, context):
        bpy.ops.wm.call_menu(name="AK_MT_keys_kind")
        return {"FINISHED"}


class AK_OT_keys_copy(_Keyed, bpy.types.Operator):
    "Copier les clés choisies"
    bl_idname, bl_label = "nemo_kit.keys_copy", "Copier les clés"

    def execute(self, context):
        return drawings.copy(self, context)


def copy_keys(self, context):
    n = tl_keys.copy(context)
    if not n:
        self.report({"WARNING"}, "Aucune clé choisie")
        return {"CANCELLED"}
    self.report({"INFO"}, f"{n} clé{'s' * (n > 1)} copiée{'s' * (n > 1)}")
    return {"FINISHED"}


class AK_OT_keys_paste(_Keyed, bpy.types.Operator):
    "Coller les clés à la tête de lecture"
    bl_idname, bl_label, bl_options = "nemo_kit.keys_paste", "Coller les clés", UNDO

    def execute(self, context):
        return drawings.paste(self, context)


def paste_keys(self, context):
    if not T().key_clipboard:
        self.report({"WARNING"}, "Aucune clé copiée")
        return {"CANCELLED"}
    n = tl_keys.paste(context)
    T().redraw()
    if not n:
        self.report({"WARNING"}, "Aucun calque ne peut recevoir ces clés")
        return {"CANCELLED"}
    self.report({"INFO"}, f"{n} clé{'s' * (n > 1)} collée{'s' * (n > 1)}")
    return {"FINISHED"}


class AK_OT_keys_nudge(_Keyed, bpy.types.Operator):
    "Décaler dans le temps les clés choisies, ou toutes celles du calque"
    bl_idname, bl_label, bl_options = "nemo_kit.keys_nudge", "Décaler les clés", UNDO
    frames: IntProperty(name="Images", default=1)

    def execute(self, context):
        K = tl_keys.aimed(context, tl_keys.owners(context))
        if not K:
            return {"CANCELLED"}
        for _fc, k in K:
            tl_keys.shift(k, self.frames)
        gestures.finish(K)
        T().redraw()
        return {"FINISHED"}


class AK_OT_keys_align(_Keyed, bpy.types.Operator):
    "Aligner dans le temps les clés choisies"
    bl_idname, bl_label, bl_options = "nemo_kit.keys_align", "Aligner les clés", UNDO
    mode: EnumProperty(items=[("LEFT", "Sur la première", ""), ("CENTER", "Au milieu", ""), ("RIGHT", "Sur la dernière", "")])

    def execute(self, context):
        K = T().picked_keys(context)
        if len(K) < 2:
            self.report({"WARNING"}, "Choisir au moins deux clés")
            return {"CANCELLED"}
        X = [k.co.x for _fc, k in K]
        goal = {"LEFT": min(X), "RIGHT": max(X), "CENTER": round((min(X) + max(X)) / 2)}[self.mode]
        rows = {}
        for fc, k in K:
            rows.setdefault(fc.as_pointer(), (fc, []))[1].append(k)
        for fc, L in rows.values():                     # une seule clé par courbe peut tenir à cette image
            k = min(L, key=lambda k: abs(k.co.x - goal))
            if not any(q != k and abs(q.co.x - goal) < tl_keys.BY_FRAME for q in fc.keyframe_points):
                tl_keys.shift(k, goal - k.co.x)
            fc.update()
        T().redraw()
        return {"FINISHED"}


class AK_OT_keys_jump(_Keyed, bpy.types.Operator):
    "Aller à la clé, au bord de calque ou au marqueur suivant ou précédent"
    bl_idname, bl_label = "nemo_kit.keys_jump", "Aller à la clé voisine"
    next: BoolProperty(default=True)

    def execute(self, context):
        t, sc = T(), context.scene
        L, f = t.picked_layers(context) or t.layers(context), sc.frame_current
        with drawings.without("HIDDEN"):                # les dessins comptent quand leur ligne est ouverte
            X = {k.co.x for fc in t.all_curves(L) for k in fc.keyframe_points}
        X |= {m.frame for m in sc.timeline_markers}
        for o in L:
            if o.ak_duree:
                X |= {o.ak_entree, o.ak_sortie}
        X = [x for x in X if (x > f + tl_keys.BY_FRAME if self.next else x < f - tl_keys.BY_FRAME)]
        if not X:
            return {"CANCELLED"}
        sc.frame_set(round(min(X) if self.next else max(X)))
        return {"FINISHED"}


class AK_OT_tl_go(_Keyed, bpy.types.Operator):
    "Avancer ou reculer la tête de lecture"
    bl_idname, bl_label = "nemo_kit.tl_go", "Déplacer la tête de lecture"
    by: IntProperty(name="Images", options={"SKIP_SAVE"})
    end: EnumProperty(items=[("NO", "Relatif", ""), ("START", "Au début", ""), ("END", "À la fin", "")], options={"SKIP_SAVE"})

    def execute(self, context):
        sc = context.scene
        sc.frame_set({"NO": sc.frame_current + self.by, "START": sc.frame_start, "END": sc.frame_end}[self.end])
        return {"FINISHED"}


class AK_OT_key_here(_Keyed, bpy.types.Operator):
    "Poser une clé à la tête de lecture"
    bl_idname, bl_label, bl_options = "nemo_kit.key_here", "Poser une clé", UNDO
    prop: EnumProperty(items=[("P", "Position", ""), ("S", "Échelle", ""), ("R", "Rotation", ""), ("T", "Opacité", "")])

    def execute(self, context):
        t, done = T(), False
        for o in free(context, t.picked_or_active(context)):
            if self.prop == "T" and not opaque(o):
                continue
            if self.prop == "T":
                t.prepare_opacity(o)
            p = t.path_of(o, self.prop)
            done |= tl_data.add_key(o, p, None, context.scene.frame_current)
            t.show(o, t.shown(o) + [p])
            if p == "location" and traj.on(o):
                traj.settle(o)
        t.redraw()
        return {"FINISHED"} if done else {"CANCELLED"}


# ---------------------------------------------------------------- calques
def opaque(o):
    """Ce calque a-t-il une opacité à montrer ?"""
    return precomp.is_ctl(o) or o.type in tl_data.SOLID or tl_data.KEY in o


class AK_OT_layer_edge(_Keyed, bpy.types.Operator):
    "Amener l'entrée ou la sortie du calque à la tête de lecture, ou le couper là"
    bl_idname, bl_label, bl_options = "nemo_kit.layer_edge", "Points d'entrée et de sortie", UNDO
    mode: EnumProperty(items=[("MOVE_IN", "Amener l'entrée ici", ""), ("MOVE_OUT", "Amener la sortie ici", ""), ("TRIM_IN", "Couper avant", ""), ("TRIM_OUT", "Couper après", "")])

    def execute(self, context):
        t, sc, f, p = T(), context.scene, context.scene.frame_current, prefs()
        L = tops(context, free(context, t.picked_or_active(context)))
        if not L:
            self.report({"INFO"}, "Choisir d'abord un calque")
            return {"CANCELLED"}
        for o in L:
            a, b = t.span_of(o, sc)
            if self.mode.startswith("MOVE"):
                t.move_span(o, f - (a if self.mode == "MOVE_IN" else b), p.tl_follow if p else True)
            else:
                t.give_span(o, sc)
                t.set_span(o, *((min(f, b), b) if self.mode == "TRIM_IN" else (a, max(f, a))))
        t.refresh_visibility(sc)
        t.redraw()
        return {"FINISHED"}


class AK_OT_layer_order(_Keyed, bpy.types.Operator):
    "Changer l'ordre des calques"
    bl_idname, bl_label, bl_options = "nemo_kit.layer_order", "Ordre des calques", UNDO
    direction: EnumProperty(items=[("UP", "Vers l'avant", ""), ("DOWN", "Vers l'arrière", ""), ("TOP", "Au premier plan", ""), ("BOTTOM", "À l'arrière-plan", "")])

    def execute(self, context):
        from . import tl_ordre
        return tl_ordre.step(self, context)


class AK_OT_cascade(_Keyed, bpy.types.Operator):
    "Décaler chaque calque choisi un peu plus que le précédent"
    bl_idname, bl_label, bl_options = "nemo_kit.cascade", "Décaler les calques en cascade", UNDO
    step: IntProperty(name="Pas, en images", default=3)
    order: EnumProperty(name="Dans l'ordre", items=[("LAYER", "Des calques", ""), ("NAME", "Des noms", ""), ("X", "De gauche à droite", ""), ("Y", "De bas en haut", ""), ("Z", "De la profondeur", "")])

    def ask(self, context, event):
        return context.window_manager.invoke_props_dialog(self, width=280)

    def execute(self, context):
        t = T()
        L = tops(context, free(context, t.picked_layers(context)))
        if len(L) < 2:
            self.report({"WARNING"}, "Choisir au moins deux calques")
            return {"CANCELLED"}
        if self.order == "NAME":
            L.sort(key=lambda o: o.name.lower())
        elif self.order != "LAYER":
            L.sort(key=lambda o: o.matrix_world.translation["XYZ".index(self.order)])
        with tl_data.quiet():
            for i, o in enumerate(L):
                (t.move_span if precomp.is_ctl(o) else tl_data.move_span)(o, i * self.step, True)
        t.refresh_visibility(context.scene)
        t.redraw()
        return {"FINISHED"}


class AK_OT_layer_rename(_Keyed, bpy.types.Operator):
    "Renommer le calque actif"
    bl_idname, bl_label, bl_options = "nemo_kit.layer_rename", "Renommer le calque", UNDO
    new_name: StringProperty(name="Nom")

    def ask(self, context, event):
        o = context.view_layer.objects.active
        if o is None:
            return {"CANCELLED"}
        from .comp_layer import title
        self.new_name = title(o)
        return context.window_manager.invoke_props_dialog(self, width=280)

    def draw(self, context):
        self.layout.activate_init = True
        self.layout.prop(self, "new_name", text="")

    def execute(self, context):
        from .comp_layer import title
        o, s = context.view_layer.objects.active, self.new_name.strip()
        if o is None or not s or s == title(o):
            return {"CANCELLED"}
        o.name = s
        T().redraw()
        return {"FINISHED"}


class AK_OT_layers_all(_Keyed, bpy.types.Operator):
    "Choisir tous les calques, ou aucun"
    bl_idname, bl_label, bl_options = "nemo_kit.layers_all", "Tout sélectionner", UNDO
    deselect: BoolProperty(options={"SKIP_SAVE"})

    def execute(self, context):
        t = T()
        t.drop_keys(context)
        t.pick(context, [] if self.deselect else t.layers(context))
        t.redraw()
        return {"FINISHED"}


# ---------------------------------------------------------------- étiquette
def _label(context, name, c):
    o = context.scene.objects.get(name)
    if o is None:
        return {"CANCELLED"}
    for q in T().picked_layers(context) if o.select_get() else [o]:
        q.ak_teinte, q.ak_teinte_choisie = c, True
    T().redraw()
    return {"FINISHED"}


class AK_OT_layer_label(bpy.types.Operator):
    "Donner cette couleur au calque, et aux autres calques choisis"
    bl_idname, bl_label, bl_options = "nemo_kit.layer_label", "Étiquette", UNDO
    name: StringProperty()
    index: IntProperty(min=0, max=15)

    def execute(self, context):
        return _label(context, self.name, tl_data.tint(self.index))


class AK_OT_label_color(bpy.types.Operator):
    "Choisir librement la couleur du calque"
    bl_idname, bl_label, bl_options = "nemo_kit.label_color", "Couleur du calque", UNDO
    name: StringProperty(options={"HIDDEN"})
    color: FloatVectorProperty(name="Couleur", subtype="COLOR", size=3, min=0, max=1)

    def invoke(self, context, event):
        o = context.scene.objects.get(self.name)
        if o is None:
            return {"CANCELLED"}
        self.color = T().tint_of(o)
        return context.window_manager.invoke_props_dialog(self, width=240)

    def draw(self, context):
        self.layout.template_color_picker(self, "color", value_slider=True)
        self.layout.prop(self, "color", text="")

    def execute(self, context):
        return _label(context, self.name, tuple(self.color))


# ---------------------------------------------------------------- propriétés affichées
class AK_OT_reveal(_Keyed, bpy.types.Operator):
    "Afficher une propriété des calques choisis ; la même encore : la refermer"
    bl_idname, bl_label, bl_options = "nemo_kit.reveal", "Afficher une propriété", UNDO
    prop: EnumProperty(items=[("P", "Position", ""), ("S", "Échelle", ""), ("R", "Rotation", ""), ("T", "Opacité", ""), ("U", "Propriétés animées", "")])
    extend: BoolProperty(options={"SKIP_SAVE"})

    def execute(self, context):
        t, k = T(), self.prop
        L = [o for o in t.picked_layers(context) or t.layers(context) if k != "T" or opaque(o)]
        if not L:
            return {"CANCELLED"}
        if k == "U":
            want = {o: t.animated(o) for o in L}
            if all(set(t.shown(o)) == set(P) for o, P in want.items()):
                want = dict.fromkeys(L, ())
            for o, P in want.items():
                t.show(o, P)
                o.ak_os_ouvert = any(tl_data.bone_of(p) for p in P)
        else:
            want = {o: t.path_of(o, k) for o in L}
            if k == "T":
                for o in L:
                    t.prepare_opacity(o)
            if self.extend:
                there = all(p in t.shown(o) for o, p in want.items())
                for o, p in want.items():
                    t.show(o, [q for q in t.shown(o) if q != p] + ([] if there else [p]))
            else:
                there = all(t.shown(o) == [p] for o, p in want.items())
                for o, p in want.items():
                    t.show(o, [] if there else [p])
        t.redraw()
        return {"FINISHED"}


class AK_OT_value_type(bpy.types.Operator):
    "Taper la valeur"
    bl_idname, bl_label, bl_options = "nemo_kit.value_type", "Valeur", UNDO
    name: StringProperty(options={"HIDDEN"})
    path: StringProperty(options={"HIDDEN"})
    index: IntProperty(default=-1, options={"HIDDEN"})
    value: FloatProperty(name="Valeur", precision=3)

    def invoke(self, context, event):
        o = context.scene.objects.get(self.name)
        if o is None:
            return {"CANCELLED"}
        self.value = T().read_value(o, self.path, None if self.index < 0 else self.index)
        return context.window_manager.invoke_props_dialog(self, width=220)

    def draw(self, context):
        self.layout.label(text=T().name_of(self.path, None if self.index < 0 else self.index))
        c = self.layout.column()
        c.activate_init = True
        c.prop(self, "value", text="")

    def execute(self, context):
        t, o, i = T(), context.scene.objects.get(self.name), None if self.index < 0 else self.index
        if o is None:
            return {"CANCELLED"}
        t.write_value(o, self.path, i, self.value)
        t.key_if_animated(context, o, self.path, i)
        t.redraw()
        return {"FINISHED"}


# ---------------------------------------------------------------- parent
_choices = []                                           # Blender ne garde pas les textes d'une liste calculée : à nous de les tenir


def _parents(self, context):
    child = context.scene.objects.get(self.child)
    _choices[:] = [("0", "Aucun", "", 0)]
    _ends[:] = [("", "")]
    for o in T().layers(context) if child else ():
        if tl_data.loops(child, o):
            continue
        for bone in ("", *(b.name for b, _d in T().bones(o))):
            n = len(_choices)
            _choices.append((str(n), f"{o.name} : {bone}" if bone else o.name, "", n))
            _ends.append((o.name, bone))
    return _choices


_ends = []


class AK_OT_parent_list(bpy.types.Operator):
    "Choisir le parent dans la liste"
    bl_idname, bl_label, bl_options = "nemo_kit.parent_list", "Parent et lien", UNDO
    bl_property = "pick"
    child: StringProperty(options={"HIDDEN"})
    pick: EnumProperty(items=_parents)

    def invoke(self, context, event):
        context.window_manager.invoke_search_popup(self)
        return {"RUNNING_MODAL"}

    def execute(self, context):
        t, o = T(), context.scene.objects.get(self.child)
        if o is None:
            return {"CANCELLED"}
        name, bone = _ends[int(self.pick)]
        p, done = context.scene.objects.get(name), False
        for q in free(context, t.picked_layers(context)) if o.select_get() else [o]:      # comme After : tous les calques choisis suivent
            done |= q != p and _parent(self, context, q, p, bone)
        return {"FINISHED"} if done else {"CANCELLED"}


def _parent(self, context, o, p, bone):
    if not T().attach(o, p, bone):
        self.report({"WARNING"}, "Ce lien ferait une boucle")
        return False
    T().refresh_visibility(context.scene)
    T().redraw()
    return True


class AK_OT_parent_set(bpy.types.Operator):
    "Relier un calque à un parent, sans rien changer à l'image"
    bl_idname, bl_label, bl_options = "nemo_kit.parent_set", "Relier au parent", UNDO
    child: StringProperty()
    parent: StringProperty(options={"SKIP_SAVE"})
    bone: StringProperty(options={"SKIP_SAVE"})

    def execute(self, context):
        O = context.scene.objects
        o, p = O.get(self.child), O.get(self.parent)
        if o is None or self.parent and p is None:
            return {"CANCELLED"}
        return {"FINISHED"} if _parent(self, context, o, p, self.bone) else {"CANCELLED"}


# ---------------------------------------------------------------- marqueurs, zone de travail
class AK_OT_marker(_Keyed, bpy.types.Operator):
    "Ajouter un marqueur"
    bl_idname, bl_label, bl_options = "nemo_kit.marker", "Ajouter un marqueur", UNDO
    frame: IntProperty(name="Image", options={"SKIP_SAVE"})

    def execute(self, context):
        sc = context.scene
        f, M = self.frame if self.properties.is_property_set("frame") else sc.frame_current, sc.timeline_markers
        m = next((m for m in M if m.frame == f), None) or M.new(f"F_{f:02d}", frame=f)
        for q in M:
            q.select = q == m
        T().redraw()
        return {"FINISHED"}


class AK_OT_marker_name(bpy.types.Operator):
    "Nommer le marqueur"
    bl_idname, bl_label, bl_options = "nemo_kit.marker_name", "Nommer le marqueur", UNDO
    marker: StringProperty(options={"HIDDEN"})
    new_name: StringProperty(name="Nom")

    def invoke(self, context, event):
        self.new_name = self.marker
        return context.window_manager.invoke_props_dialog(self, width=280)

    def draw(self, context):
        self.layout.activate_init = True
        self.layout.prop(self, "new_name", text="")

    def execute(self, context):
        m, s = context.scene.timeline_markers.get(self.marker), self.new_name.strip()
        if m is None or not s:
            return {"CANCELLED"}
        m.name = s
        T().redraw()
        return {"FINISHED"}


class AK_OT_work_area(_Keyed, bpy.types.Operator):
    "Début ou fin de la zone de travail à la tête de lecture"
    bl_idname, bl_label, bl_options = "nemo_kit.work_area", "Zone de travail", UNDO
    side: EnumProperty(items=[("START", "Début ici", ""), ("END", "Fin ici", ""), ("FULL", "Toute la composition", "")])

    def execute(self, context):
        sc, f = context.scene, context.scene.frame_current
        a, b = T().work_span(sc)
        if self.side == "FULL":
            tl_data.set_work(sc, sc.frame_start, sc.frame_end)
            sc.use_preview_range = False
        else:
            tl_data.set_work(sc, *((f, max(b, f)) if self.side == "START" else (min(a, f), f)))
        T().redraw()
        return {"FINISHED"}


class AK_OT_work_fit(_Keyed, bpy.types.Operator):
    "Caler la zone de travail sur les calques choisis"
    bl_idname, bl_label, bl_options = "nemo_kit.work_fit", "Zone de travail sur les calques", UNDO

    def execute(self, context):
        L = [T().span_of(o, context.scene) for o in T().picked_or_active(context)]
        if not L:
            self.report({"INFO"}, "Choisir d'abord un calque")
            return {"CANCELLED"}
        tl_data.set_work(context.scene, min(a for a, _b in L), max(b for _a, b in L))
        T().redraw()
        return {"FINISHED"}


# ---------------------------------------------------------------- graphe
def native_graph(self, context):
    """La timeline laisse la place à l'éditeur de courbes de Blender, et revient"""
    t, a = T(), context.area
    if a is None or a.type not in {"DOPESHEET_EDITOR", "GRAPH_EDITOR"}:
        return {"PASS_THROUGH"}
    back = a.type == "GRAPH_EDITOR"
    want = {o: set(t.shown(o)) for o in t.picked_layers(context) if t.shown(o)}
    for o in t.layers(context):                         # n'y montrer que ce que la liste montrait
        for fc in t.all_curves([o]):
            hide = not back and bool(want) and not (o in want and fc.data_path in want[o])
            if fc.hide != hide:
                fc.hide = hide
    a.ui_type = "DOPESHEET" if back else "FCURVES"
    if back:
        context.scene.ak_timeline = True
    t.redraw()
    return {"FINISHED"}


class AK_OT_graph_switch(_Keyed, bpy.types.Operator):
    "Passer des barres aux courbes, et revenir"
    bl_idname, bl_label = "nemo_kit.graph_switch", "Éditeur de graphes"

    def execute(self, context):
        from . import graph_edit
        return graph_edit.toggle(self, context)


# ---------------------------------------------------------------- outils de clés
def divide(context):
    """Sépare les dimensions des propriétés affichées qui le peuvent, ou les réunit si toutes le sont déjà"""
    from . import dims
    t = T()
    L = [(o, p) for o in t.picked_or_active(context) for p in t.shown(o) if t.splits(o, p)]
    if not L:                                           # rien d'affiché : montrer d'abord la position
        L = [(o, "location") for o in t.picked_or_active(context) if t.splits(o, "location")]
        for o, p in L:
            t.show(o, t.shown(o) + [p])
    on = not all(p in t.split_of(o) for o, p in L)
    for o, p in L:
        if (p in t.split_of(o)) != on:
            dims.divide(o, p, on) if dims.can(o, p) else t.flip_split(o, p)
    return bool(L)


class AK_OT_divide(bpy.types.Operator):
    "Séparer les dimensions des propriétés affichées, ou les réunir"
    bl_idname, bl_label, bl_options = "nemo_kit.divide", "Séparer les dimensions", UNDO

    def execute(self, context):
        done = divide(context)
        T().redraw()
        return {"FINISHED"} if done else {"CANCELLED"}


def run_tool(context, kind):
    """Un bouton de la barre des clés"""
    N, how = bpy.ops.nemo_kit, ("EXEC_DEFAULT", True)
    if kind == "GRAPH":
        N.graph_switch(*how)
    elif kind == "MENU":
        N.keys_menu(*how)
    elif kind in {"EASE", "IN", "OUT"}:
        N.ease(*how, mode="BOTH" if kind == "EASE" else kind)
    elif kind.startswith("ALIGN_"):
        N.keys_align(*how, mode=kind[6:])
    elif kind == "SPLIT":
        N.divide(*how)
    else:
        N.keys_kind(*how, kind=kind)
    T().redraw()


# ---------------------------------------------------------------- aide
HELP = (("Naviguer", (("J / K", "Clé, bord ou marqueur voisin"), ("Page préc. / suiv.", "Une image, dix avec Maj"), ("Début / Fin", "Bouts de la composition"), ("I / O", "Entrée ou sortie du calque"),
                      ("B / N", "Bornes de la zone de travail"), ("{cmd}+Alt+B", "Zone de travail sur les calques"), ("Alt ou {cmd}+molette", "Zoomer dans le temps"))),
        ("Afficher", (("P S R T", "Position, échelle, rotation, opacité"), ("Maj+P S R T", "Ajouter à l'affichage"), ("U", "Propriétés animées, deux fois : modifiées"), ("E", "Effets, deux fois : expressions"),
                      ("Maj+F3", "Barres ou courbes"))),
        ("Calques", (("[ ]  ou  Maj+I O", "Amener l'entrée ou la sortie ici"), ("Alt+[ ]  ou  Alt+I O", "Couper ici"), ("{cmd}+Maj+D", "Scinder"), ("{cmd}+D", "Dupliquer"), ("{cmd}+Alt+flèches", "Changer l'ordre"),
                     ("{cmd}+flèches", "Choisir le calque voisin"), ("Entrée", "Renommer"), ("Suppr", "Effacer les clés choisies, sinon les calques"))),
        ("Clés", (("F9", "Lissage de vitesse"), ("Maj+F9", "Lissage à l'approche"), ("{cmd}+Maj+F9", "Lissage à l'éloignement"), ("{cmd}+Maj+K", "Vitesse d'image clé"), ("{cmd}+Alt+K", "Menu des images clés"),
                  ("{cmd}+Alt+H", "Maintien"), ("Alt+Maj+P S R T", "Poser une clé"), ("Alt+flèches", "Décaler les clés d'une image, de dix avec Maj"))),
        ("Souris sur les barres", (("Glisser une clé", "La déplacer, avec Maj : aimanter"), ("Alt+glisser une clé", "Étirer les clés choisies"), ("{cmd}+clic sur une clé", "Linéaire ou automatique"),
                                   ("Bord d'une barre", "Point d'entrée ou de sortie : clic pour le choisir, Maj pour en ajouter"), ("Glisser dans le vide", "Rectangle de sélection"), ("Double-clic sur une barre", "Ouvrir le dossier, la compo ou le texte"), ("Compo dans une compo", "La tirer du panneau Projet jusqu'ici. Son triangle la déplie, un double-clic l'ouvre"))),
        ("Souris en haut", (("Double-clic, zone de travail", "Toute la composition"), ("Double-clic, marqueurs", "En ajouter un, ou le nommer"), ("{cmd}+clic sur un marqueur", "Le retirer"))))


class AK_OT_help_keys(_Keyed, bpy.types.Operator):
    "Touches et gestes de la timeline"
    bl_idname, bl_label = "nemo_kit.help_keys", "Raccourcis de la timeline"

    def ask(self, context, event):
        return context.window_manager.invoke_popup(self, width=860)

    def execute(self, context):
        return {"FINISHED"}

    def draw(self, context):
        self.layout.label(text="Raccourcis de la timeline")
        two = self.layout.row()
        for part in (HELP[:3], HELP[3:]):
            col = two.column()
            for title, L in part:
                b = col.box()
                b.label(text=title)
                for k, what in L:
                    s = b.split(factor=.38)
                    s.label(text=bpy.app.translations.pgettext_iface(k).replace("{cmd}", CMD))
                    s.label(text=what)


classes = (AK_OT_erase, AK_OT_layer_split, AK_OT_ease, AK_OT_keys_speed, AK_OT_keys_kind, AK_MT_keys_kind, AK_OT_keys_menu, AK_OT_keys_copy, AK_OT_keys_paste, AK_OT_keys_nudge, AK_OT_keys_align,
           AK_OT_keys_jump, AK_OT_tl_go, AK_OT_key_here, AK_OT_layer_edge, AK_OT_layer_order, AK_OT_cascade, AK_OT_layer_rename, AK_OT_layers_all, AK_OT_layer_label, AK_OT_label_color, AK_OT_reveal,
           AK_OT_value_type, AK_OT_parent_list, AK_OT_parent_set, AK_OT_marker, AK_OT_marker_name, AK_OT_work_area, AK_OT_work_fit, AK_OT_graph_switch, AK_OT_divide, AK_OT_help_keys)


def register():
    for c in classes:
        bpy.utils.register_class(c)


def unregister():
    for c in reversed(classes):
        bpy.utils.unregister_class(c)
