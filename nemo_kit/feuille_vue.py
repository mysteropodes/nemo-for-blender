"""Le volet « Feuille d'expo » : la feuille d'exposition des dessinateurs. Les images descendent, chaque calque a sa colonne, et un numéro tapé dans une case y montre ce dessin."""
import os
import bpy
from bpy.props import EnumProperty, IntProperty, StringProperty
from . import anim2d, cases, docking, feuille, feuille_dessin as D, feuille_numeros, feuille_xdts, machine, paint
from .feuille_main import accord, dessine, ecrit, visees
from .reperes import in_comp


class AK_PT_feuille(bpy.types.Panel):
    bl_label = "Feuille d'exposition"
    bl_space_type, bl_region_type, bl_category = "NLA_EDITOR", "UI", "Feuille d'expo"

    @classmethod
    def poll(cls, context):
        return docking.here(cls, context) and in_comp(context.scene)

    def draw(self, context):
        l, s, k = self.layout, context.scene, context.region.as_pointer()
        if not s.ak_2d:
            D.vues.pop(k, None)
            l.label(text="La feuille montre les dessins image par image.")
            l.operator("nemo_kit.mode2d", text="Passer en Animation 2D", icon="GREASEPENCIL").on = True
            return
        r = l.row(align=True)
        r.operator("nemo_kit.frames", text="Nouveau dessin", icon="ADD").do = "LAYER"
        r.menu("AK_MT_step", text="Tenir")
        r.menu("AK_MT_feuille", text="", icon="THREE_DOTS")
        if not feuille.colonnes(context):
            D.vues.pop(k, None)
            l.label(text="Pas encore de calque de dessin ici")
            return
        D.reserve(l, context)


# ---------------------------------------------------------------- les commandes
class AK_OT_feuille_pose(bpy.types.Operator):
    "Montrer ce dessin dans les cases choisies. Le même numéro à plusieurs endroits, c'est le même dessin"
    bl_idname = "nemo_kit.feuille_pose"
    bl_label = "Numéro de dessin"
    bl_options = {"REGISTER", "UNDO"}
    dessin: StringProperty(name="Dessin", description="Son numéro ou son nom. Vide : rien à montrer")
    image: IntProperty(name="De l'image", description="-1 : les cases choisies", default=-1, min=-1, options={"SKIP_SAVE"})
    fin: IntProperty(name="À l'image", description="-1 : la même", default=-1, min=-1, options={"SKIP_SAVE"})

    @classmethod
    def poll(cls, context):
        return dessine(context) and bool(anim2d.targets(context))

    def invoke(self, context, _event):
        os, a, _b = visees(context)
        self.dessin = feuille.affiche(os[0], a)[2] if os else ""
        return context.window_manager.invoke_props_dialog(self, width=240, confirm_text="Poser")

    def draw(self, _context):
        c = self.layout.column()
        c.activate_init = True
        c.prop(self, "dessin")

    def execute(self, context):
        if self.image >= 0:
            z = context.scene.frame_start
            context.scene.frame_set(z + self.image)
            cases.span = tuple(o.name for o in anim2d.targets(context)), z + self.image, z + max(self.image, self.fin)
        return {"FINISHED"} if ecrit(self, context, self.dessin.strip()) else {"CANCELLED"}


class AK_OT_feuille_note(bpy.types.Operator):
    "Écrire une note en face de cette image : une action, un dialogue, un mouvement de caméra. Vide : l'enlever"
    bl_idname = "nemo_kit.feuille_note"
    bl_label = "Note de la feuille"
    bl_options = {"REGISTER", "UNDO"}
    texte: StringProperty(name="Note", options={"SKIP_SAVE"})
    image: IntProperty(default=-1, min=-1, options={"HIDDEN", "SKIP_SAVE"})

    @classmethod
    def poll(cls, context):
        return in_comp(context.scene)

    def ou(self, context):
        return context.scene.frame_current if self.image < 0 else context.scene.frame_start + self.image

    def invoke(self, context, event):
        if event.type == "LEFTMOUSE" and event.value == "DOUBLE_CLICK":
            h = D.sous(context, event)
            if h is None or h[0] != "NOTE":
                return {"PASS_THROUGH"}
            self.image = h[1] - context.scene.frame_start
        self.texte = feuille.notes(context.scene).get(self.ou(context), "")
        return context.window_manager.invoke_props_dialog(self, width=340, confirm_text="Écrire")

    def draw(self, _context):
        c = self.layout.column()
        c.activate_init = True
        c.prop(self, "texte", text="")

    def execute(self, context):
        feuille.annote(context.scene, self.ou(context), self.texte)
        D.redessine()
        return {"FINISHED"}


class AK_OT_feuille(bpy.types.Operator):
    "Montrer la feuille d'exposition : les images de haut en bas, une colonne par calque, et le numéro du dessin dans chaque case"
    bl_idname = "nemo_kit.feuille"
    bl_label = "Feuille d'exposition"
    do: EnumProperty(items=[(k, k, "") for k in ("OUVRE", "RENUM")], options={"SKIP_SAVE"})
    bl_options = {"REGISTER", "UNDO"}
    TIPS = {"RENUM": "Donner de nouveaux numéros aux dessins de ce calque, 1, 2, 3… dans l'ordre où ils apparaissent"}

    @classmethod
    def description(cls, _c, p):
        return cls.TIPS.get(p.do, cls.__doc__)

    @classmethod
    def poll(cls, context):
        return in_comp(context.scene)

    def execute(self, context):
        if self.do == "OUVRE":
            if not context.scene.ak_2d:
                bpy.ops.nemo_kit.mode2d(on=True)
            docking.montre(D.VOLET)
            return {"FINISHED"}
        for o in anim2d.targets(context):
            feuille.refait(o)
        D.redessine()
        return {"FINISHED"}


class AK_OT_feuille_xdts(bpy.types.Operator):
    "Échanger la feuille avec un autre logiciel d'animation, au format .xdts : les numéros de dessins et leurs durées, pas les dessins eux-mêmes"
    bl_idname = "nemo_kit.feuille_xdts"
    bl_label = "Feuille .xdts"
    bl_options = {"REGISTER", "UNDO"}
    do: EnumProperty(items=[("SORT", "Exporter", ""), ("ENTRE", "Importer", "")], options={"HIDDEN", "SKIP_SAVE"})
    filepath: StringProperty(subtype="FILE_PATH", options={"SKIP_SAVE"})
    filter_glob: StringProperty(default="*.xdts", options={"HIDDEN"})
    TIPS = {"SORT": "Écrire un fichier .xdts : le numéro de dessin de chaque case, calque par calque, et les notes. Les intermédiaires calculés y sont des marques, sans numéro",
            "ENTRE": "Lire un fichier .xdts : chaque colonne règle le calque du même nom, ou en fait un nouveau. Les dessins qui n'y sont plus partent sur la planche"}

    @classmethod
    def description(cls, _c, p):
        return cls.TIPS[p.do]

    @classmethod
    def poll(cls, context):
        return dessine(context)

    def invoke(self, context, _event):
        if self.do == "SORT":
            self.filepath = os.path.join(os.path.dirname(bpy.data.filepath) or machine.desktop(), bpy.path.clean_name(context.scene.name) + ".xdts")
        context.window_manager.fileselect_add(self)
        return {"RUNNING_MODAL"}

    def execute(self, context):
        p = bpy.path.abspath(self.filepath)
        try:
            return self.sort(context, p) if self.do == "SORT" else self.entre(context, p)
        except ValueError:
            return self.non("Ce fichier n'est pas une feuille .xdts, ou il est abîmé")
        except OSError as e:
            return self.non(f"Impossible d'ouvrir le fichier : {e.strerror}")

    def non(self, dit):
        self.report({"WARNING"}, dit)
        return {"CANCELLED"}

    def sort(self, context, p):
        duree, C, N = feuille.dite(context)
        if not C:
            return self.non("Pas encore de calque de dessin ici")
        p = p if p.lower().endswith(".xdts") else p + ".xdts"
        with open(p, "w", encoding="utf-8", newline="\n") as f:
            f.write(feuille_xdts.ecrit(context.scene.name, duree, C, N))
        self.report({"INFO"}, f"{os.path.basename(p)} : {len(C)} colonne{'s' * (len(C) > 1)}, {duree} images")
        return {"FINISHED"}

    def entre(self, context, p):
        with open(p, encoding="utf-8-sig") as f:
            _nom, duree, C, N = feuille_xdts.lit(f.read())
        s, z, manque, verrou = context.scene, context.scene.frame_start, 0, []
        s.frame_end = max(s.frame_end, z + duree - 1)
        ici = {o.name: o for o in feuille.colonnes(context)}
        for nom, L in C:
            o = ici.pop(nom, None)
            if o is not None and o.hide_select:
                verrou.append(nom)
                continue
            if o is None:
                o = paint.new_layer(context, nom)
            manque += len(feuille.remplit(o, [(z + f, t) for f, t in ([] if L and L[0][0] == 0 else [(0, "")]) + L]))
        for f, t in N.items():
            feuille.annote(s, z + f, t)
        cases.span = None
        accord(context)
        said = f"{len(C)} colonne{'s' * (len(C) > 1)}, {duree} images"
        said += f". {manque} dessin{'s' * (manque > 1)} à faire : leurs cases les attendent" if manque else ""
        said += f". Verrouillé, donc laissé tel quel : {', '.join(verrou)}" if verrou else ""
        self.report({"WARNING"} if verrou else {"INFO"}, said)
        return {"FINISHED"}


class AK_MT_feuille_case(bpy.types.Menu):
    bl_label = "Cases choisies"

    def draw(self, _context):
        l = self.layout
        l.operator_context = "INVOKE_DEFAULT"
        l.operator("nemo_kit.feuille_pose", text="Numéro de dessin…")
        l.operator("nemo_kit.feuille_note", text="Note…")
        l.separator()
        l.menu_contents("AK_MT_cells")


class AK_MT_feuille(bpy.types.Menu):
    bl_label = "Feuille d'exposition"

    def draw(self, _context):
        l = self.layout
        l.operator_context = "INVOKE_DEFAULT"
        l.operator("nemo_kit.feuille_note", text="Note à cette image…", icon="TEXT")
        l.operator("nemo_kit.feuille", text="Renuméroter les dessins du calque", icon="LINENUMBERS_ON").do = "RENUM"
        l.separator()
        l.operator("nemo_kit.feuille_xdts", text="Exporter la feuille (.xdts)…", icon="EXPORT").do = "SORT"
        l.operator("nemo_kit.feuille_xdts", text="Importer une feuille (.xdts)…", icon="IMPORT").do = "ENTRE"


# ---------------------------------------------------------------- inscription
def _peint():
    r = bpy.context.region
    if r is not None and r.as_pointer() in D.besoin:    # le volet s'y est dessiné : voir reserve
        D.peint(r)


@bpy.app.handlers.persistent
def _image(*_a):
    if D.vues:
        D.redessine()


@bpy.app.handlers.persistent
def _ouvert(*_a):
    D.oublie()
    feuille_numeros.memo.clear()


FIND = [("Feuille d'exposition", "X-sheet, exposure sheet, dope sheet, timesheet, feuille de tournage, exposition verticale, numéros de dessins", "nemo_kit.feuille", {}, 0),
        ("Exporter la feuille (.xdts)…", "XDTS, timesheet, export exposure sheet, feuille d'exposition", "nemo_kit.feuille_xdts", {"do": "SORT"}, 0),
        ("Importer une feuille (.xdts)…", "XDTS, timesheet, import exposure sheet, feuille d'exposition", "nemo_kit.feuille_xdts", {"do": "ENTRE"}, 0)]
classes = (AK_PT_feuille, AK_OT_feuille_pose, AK_OT_feuille_note, AK_OT_feuille, AK_OT_feuille_xdts, AK_MT_feuille_case, AK_MT_feuille)
_handle = []


def register():
    for c in classes:
        bpy.utils.register_class(c)
    if not bpy.app.background:
        _handle.append(bpy.types.SpaceNLA.draw_handler_add(_peint, (), "UI", "POST_PIXEL"))
        bpy.app.handlers.frame_change_post.append(_image)
        bpy.app.handlers.depsgraph_update_post.append(_image)
    bpy.app.handlers.load_post.append(_ouvert)


def unregister():
    if _handle:
        bpy.types.SpaceNLA.draw_handler_remove(_handle.pop(), "UI")
    H = bpy.app.handlers
    for L, f in ((H.frame_change_post, _image), (H.depsgraph_update_post, _image), (H.load_post, _ouvert)):
        if f in L:
            L.remove(f)
    _ouvert()
    for c in reversed(classes):
        bpy.utils.unregister_class(c)
