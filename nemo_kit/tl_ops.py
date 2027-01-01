"""Commandes de la timeline : calques, propriétés affichées, parent, marqueurs, zone de travail. Les clés sont dans tl_ops_cles.py"""
import bpy
from bpy.props import BoolProperty, EnumProperty, FloatVectorProperty, IntProperty, StringProperty
from . import attache, caches, decor_marques, dossier, folders, folders_ops, hors_saisie, machine, marques, nommer, precomp, reperes, son_fondu, temps_contenu, tl_data, tl_keys, traj, decor_objets
from .comp_lien import title
from .tl_ops_base import UNDO, _Keyed, free, opaque, prefs, say, tops
from .tl_ops_cles import (AK_MT_keys_kind, AK_OT_divide, AK_OT_ease, AK_OT_key_here, AK_OT_keys_align, AK_OT_keys_copy, AK_OT_keys_jump, AK_OT_keys_kind, AK_OT_keys_menu, AK_OT_keys_nudge, AK_OT_keys_paste, AK_OT_keys_speed,
                          AK_OT_tl_go)
from .units import T

CMD = machine.words("Cmd")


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
        one = n.data is not None and n.data.users > 1  # la matière tient à la forme : partagée avec elle
        alive = lambda x: x is not None and (x.users > 1 or one) and any(map(temps_contenu.animated, (x, getattr(x, "node_tree", None), getattr(x, "shape_keys", None))))
        M = [m for m in temps_contenu._mats(n) if alive(m)]      # des clés sur la forme ou la couleur : chacun les siennes, sinon elles bougeraient ensemble
        for x in ([n.data] if one and (M or alive(n.data)) else []) + M:
            temps_contenu._apart(n, x)
    _above(context.scene, pairs)
    return pairs


def copy_layers(self, context):
    """Copies des calques choisis, avec leur forme et leur animation à elles ; ce sont elles qui restent choisies. Les rend"""
    t = T()
    pairs = _copies(context, [o for o in decor_marques.sans(self, free(context, t.picked_layers(context))) if not precomp.inner(o)], True)
    t.pick(context, [n for _o, n in pairs])
    return [n for _o, n in pairs]


def split_layers(self, context):
    """Coupe à la tête de lecture : l'original finit à l'image d'avant, la copie prend la suite"""
    t, scene = T(), context.scene
    cut = []
    for o in decor_marques.sans(self, free(context, t.picked_or_active(context))):
        a, b = t.span_of(o, scene)
        g = t.here(context, o)                          # la coupe, au temps du calque
        if not precomp.inner(o) and a < g <= b:
            cut.append((o, a, b, g))
    if not cut:
        say(self, "WARNING", "Placer la tête de lecture à l'intérieur du calque")
        return {"CANCELLED"}
    for o, *_q in cut:
        t.give_span(o, scene)
    pairs = _copies(context, [q[0] for q in cut], False)
    for (o, n), (_o, a, b, g) in zip(pairs, cut):
        t.set_span(o, a, g - 1)
        t.set_span(n, g, b)
        son_fondu.met(o, son_fondu.FIN, 0)              # la coupe reste franche : chaque moitié garde le fondu de son bout
        son_fondu.met(n, son_fondu.DEBUT, 0)
    t.pick(context, [n for _o, n in pairs])
    t.redraw()
    return {"FINISHED"}


def erase_layers(self, context):
    """Les clés choisies d'abord ; sinon les calques"""
    t, scene = T(), context.scene
    K = folders_ops.live_keys(context)
    if K:
        traj.guard({o for o, _fc, _k in K})
        n = tl_keys.erase(context, K)
        say(self, "INFO", f"{n} clés effacées" if n > 1 else "1 clé effacée")
    else:
        L = [o for o in free(context, t.picked_layers(context)) if not precomp.inner(o)]
        if not L:
            return {"CANCELLED"}
        n = len(L)
        attache.orphans(scene, L)
        for o in L:
            bpy.data.objects.remove(o, do_unlink=True)
        folders.settle(scene)
        say(self, "INFO", f"{n} calques supprimés" if n > 1 else "1 calque supprimé")
    t.refresh_visibility(scene)
    t.redraw()
    return {"FINISHED"}


@hors_saisie.finit(dessin=False)
class AK_OT_erase(_Keyed, bpy.types.Operator):
    "Effacer les clés choisies, ou à défaut les calques et les dossiers choisis"
    bl_idname, bl_label, bl_options = "nemo_kit.erase", "Supprimer", UNDO

    def execute(self, context):
        return folders_ops.delete(self, context)


@hors_saisie.finit(dessin=False)
class AK_OT_layer_split(_Keyed, bpy.types.Operator):
    "Couper le calque en deux à la tête de lecture"
    bl_idname, bl_label, bl_options = "nemo_kit.layer_split", "Scinder le calque", UNDO

    def execute(self, context):
        return folders_ops.split(self, context)


# ---------------------------------------------------------------- calques
class AK_OT_layer_edge(_Keyed, bpy.types.Operator):
    "Amener l'entrée ou la sortie du calque à la tête de lecture, ou le couper là"
    bl_idname, bl_label, bl_options = "nemo_kit.layer_edge", "Points d'entrée et de sortie", UNDO
    mode: EnumProperty(items=[("MOVE_IN", "Amener l'entrée ici", ""), ("MOVE_OUT", "Amener la sortie ici", ""), ("TRIM_IN", "Couper avant", ""), ("TRIM_OUT", "Couper après", "")])

    def execute(self, context):
        t, sc, p = T(), context.scene, prefs()
        if decor_objets.pris(sc):
            return bpy.ops.nemo_kit.decor_duree(do=self.mode)
        L = tops(context, free(context, t.picked_or_active(context)))
        if not L:
            self.report({"INFO"}, "Choisir d'abord un calque")
            return {"CANCELLED"}
        for o in L:
            (a, b), f = t.span_of(o, sc), t.here(context, o, t.BAR)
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
        if o is None or nommer.ask(nommer.shown(o)):       # la saisie en place posera sa propre étape d'annulation
            return {"CANCELLED"}
        self.new_name = title(o)
        return context.window_manager.invoke_props_dialog(self, width=280)

    def draw(self, context):
        self.layout.activate_init = True
        self.layout.prop(self, "new_name", text="")

    def execute(self, context):
        o = context.view_layer.objects.active
        if o is None or not nommer.name(nommer.shown(o), self.new_name):
            return {"CANCELLED"}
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
    x = precomp.folder(o, context.scene) or o           # le contrôle d'un dossier : c'est le dossier qui prend la couleur
    L = dossier.items(T().picked_layers(context), context.scene)
    for q in L if x in L else [x]:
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
        c = precomp.folder(o, context.scene)
        self.color = T().folder_tint(c, (.6, .6, .7)) if c else T().tint_of(o)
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
        L = [o for o in decor_objets.choisis(context) or t.layers(context) if k != "T" or opaque(o)]
        decor = k == "U" and any(decor_marques.est(o) for o in L)
        if decor:                                       # la scène 3D : ses objets qui bougent
            decor_objets.revele(context.scene)
            L = [o for o in L if not decor_marques.est(o)]
        if not L:
            t.redraw()
            return {"FINISHED" if decor else "CANCELLED"}
        if k == "U":
            want = {o: t.animated(o) for o in caches.family(L)}
            if all(set(t.shown(o)) == set(P) for o, P in want.items()):
                want = dict.fromkeys(want, ())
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

    def ask(self, context, event):
        """Au clavier, comme dans After : un calque est choisi, le marqueur est pour lui ; sinon, pour la compo"""
        if T().picked_layers(context) and not context.scene.ak_2d and event.type not in {"LEFTMOUSE", "RET", "NONE"}:
            return bpy.ops.nemo_kit.layer_marker()
        return self.execute(context)

    def execute(self, context):
        sc = context.scene
        f, M = self.frame if self.properties.is_property_set("frame") else sc.frame_current, sc.timeline_markers
        m = marques.new(sc, f"F_{f:02d}", f)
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
        marques.rename(context.scene, m, s)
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
        L = [[f + context.scene.frame_current - T().here(context, o, T().BAR) for f in T().span_of(o, context.scene)] for o in T().picked_or_active(context)]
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


class AK_OT_dopesheet(bpy.types.Operator):
    "Passer de la timeline de Nemo Kit à la Dope Sheet de Blender, dans cette zone seulement. Le projet s'en souvient"
    bl_idname, bl_label = "nemo_kit.dopesheet", "Dope Sheet de Blender, ici"

    @classmethod
    def poll(cls, context):
        return context.space_data is not None and context.space_data.type == "DOPESHEET_EDITOR"

    def execute(self, context):
        from . import keybar, skin
        d = context.space_data.dopesheet
        setattr(d, reperes.LAISSEE, not getattr(d, reperes.LAISSEE))
        skin.native_rows()
        keybar.footer()
        context.area.tag_redraw()
        return {"FINISHED"}


class AK_OT_graph_switch(_Keyed, bpy.types.Operator):
    "Passer des barres aux courbes, et revenir"
    bl_idname, bl_label = "nemo_kit.graph_switch", "Éditeur de graphes"

    def execute(self, context):
        from . import graph_edit
        return graph_edit.toggle(self, context)


# ---------------------------------------------------------------- aide
HELP = (("Naviguer", (("J / K", "Clé, bord ou marqueur voisin"), ("0 à 9", "Aller au marqueur de ce numéro, Maj : le poser ici"), ("Page préc. / suiv.", "Une image, dix avec Maj"), ("Début / Fin", "Bouts de la compo, Maj : de la zone"), ("{cmd}+Alt+gauche / droite", "Bouts de la compo"), ("I / O", "Entrée ou sortie du calque"),
                      ("B / N", "Bornes de la zone de travail"), ("{cmd}+Alt+B", "Zone de travail sur les calques"), ("Alt ou {cmd}+molette, = -", "Zoomer dans le temps"), (";", "De près sur l'image, ou toute la composition"))),
        ("Afficher", (("P S R T", "Position, échelle, rotation, opacité"), ("Maj+P S R T", "Ajouter à l'affichage"), ("U", "Propriétés animées, deux fois : modifiées"), ("E", "Effets, deux fois : expressions"),
                      ("Maj+F3", "Barres ou courbes"))),
        ("Calques", (("[ ]  ou  Maj+I O", "Amener l'entrée ou la sortie ici"), ("Alt+[ ]  ou  Alt+I O", "Couper ici"), ("{cmd}+Maj+D", "Scinder"), ("{cmd}+D", "Dupliquer"), ("{cmd}+Alt+haut / bas", "Changer l'ordre"),
                     ("{cmd}+flèches", "Choisir le calque voisin"), ("Entrée", "Renommer"), ("Alt+Page préc. / suiv.", "Glisser d'une image, de dix avec Maj"), ("Alt+Début / Fin", "Amener au bord de la composition"), ("Suppr", "Effacer les clés choisies, sinon les calques"))),
        ("Clés", (("F9", "Lissage de vitesse"), ("Maj+F9", "Lissage à l'approche"), ("{cmd}+Maj+F9", "Lissage à l'éloignement"), ("{cmd}+Maj+K", "Vitesse d'image clé"), ("{cmd}+Alt+K", "Menu des images clés"),
                  ("{cmd}+Alt+H", "Maintien"), ("Alt+Maj+P S R T", "Poser une clé"), ("Alt+flèches", "Décaler les clés d'une image, de dix avec Maj"))),
        ("Souris sur les barres", (("Glisser une clé", "La déplacer, avec Maj : aimanter"), ("Alt+glisser une clé", "Étirer les clés choisies"), ("{cmd}+clic sur une clé", "Linéaire ou automatique, avec Alt : maintien"), ("Double-clic sur une clé", "Taper sa valeur"),
                                   ("Bord d'une barre", "Point d'entrée ou de sortie : clic pour le choisir, Maj pour en ajouter"), ("Glisser dans le vide", "Rectangle de sélection"), ("Double-clic sur une barre", "Ouvrir le dossier, la compo ou le texte"), ("Compo dans une compo", "La tirer du panneau Projet jusqu'ici. Son triangle la déplie, un double-clic l'ouvre"))),
        ("Souris en haut", (("Maj en tirant la tête", "L'accrocher aux clés, aux bords et aux marqueurs"), ("Double-clic, zone de travail", "Toute la composition"), ("Double-clic, marqueurs", "En ajouter un, ou le nommer"), ("{cmd}+clic sur un marqueur", "Le retirer"))),
        ("Texte", (("{cmd}+Maj+haut / bas", "Pendant l'écriture : taille des lettres, de dix pixels avec Alt"), ("Alt+gauche / droite", "Pendant l'écriture : écartement des lettres"), ("Alt+haut / bas", "Pendant l'écriture : interligne"), ("{cmd}+Maj+L C R", "Pendant l'écriture : aligner"))))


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
           AK_OT_parent_list, AK_OT_parent_set, AK_OT_marker, AK_OT_marker_name, AK_OT_work_area, AK_OT_work_fit, AK_OT_dopesheet, AK_OT_graph_switch, AK_OT_divide, AK_OT_help_keys)


def register():
    for c in classes:
        bpy.utils.register_class(c)


def unregister():
    for c in reversed(classes):
        bpy.utils.unregister_class(c)
