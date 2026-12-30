"""Importer et remplacer un métrage : les commandes, et le glisser-déposer"""
import os
import bpy
from bpy.props import BoolProperty, CollectionProperty, EnumProperty, IntProperty, StringProperty
from . import convert, decor_marques, documents, donnees, fichiers_choisis, formats, modele3d, rive_calque, rive_vignettes, rive_volet
from .footage import ALL, IMG, MOV, SND, add_image, add_sound, keep, swap
from .reperes import in_comp


CONNUES = bpy.path.extensions_image | bpy.path.extensions_movie | bpy.path.extensions_audio


class _Fichiers:
    # Ce que la fenêtre de fichiers montre. Blender coupe filter_glob à 255 caractères : ses propres familles d'abord, et là seulement ce qu'il ne connaît pas
    filter_folder: BoolProperty(default=True, options={"HIDDEN"})
    filter_image: BoolProperty(default=True, options={"HIDDEN"})
    filter_movie: BoolProperty(default=True, options={"HIDDEN"})
    filter_sound: BoolProperty(default=True, options={"HIDDEN"})
    filter_glob: StringProperty(default=";".join("*" + e for e in ALL if e not in CONNUES), options={"HIDDEN"})


class AK_OT_replace(_Fichiers, bpy.types.Operator):
    "Remplacer l'image, la vidéo ou le son du calque. Il garde sa place, ses clés et ses effets"
    bl_idname = "nemo_kit.replace"
    bl_label = "Remplacer le média"
    bl_options = {"REGISTER", "UNDO"}
    filepath: StringProperty(subtype="FILE_PATH", options={"SKIP_SAVE"})
    page: IntProperty(name="Plan de travail", description="Pour un .ai ou un .pdf : numéro du plan de travail ou de la page. 0 prend le premier qui n'est pas vide", default=0, min=0, max=1000, options={"SKIP_SAVE"})

    @classmethod
    def poll(cls, context):
        from . import temps_video
        from .fx_noeuds import image_node
        o = context.object
        return context.mode == "OBJECT" and bool(o and o.select_get()) and bool(o.get("ak_son") or decor_marques.modele(o) or temps_video.source(o) or image_node(o))

    def invoke(self, context, event):
        context.window_manager.fileselect_add(self)
        return {"RUNNING_MODAL"}

    def execute(self, context):
        o, said = context.object, {}
        try:
            if self.filepath.lower().endswith(formats.PLAYED):
                bad = "" if rive_calque.CLE in o else "Seul un calque Rive se remplace par un .riv"
                if not bad:
                    rive_volet.dit(self, rive_calque.change(context, o, src=self.filepath))
            elif self.filepath.lower().endswith(formats.MODELS):
                bad = "" if decor_marques.modele(o) else "Seul un modèle 3D se remplace par un autre modèle 3D"
                if not bad:
                    modele3d.change(o, self.filepath, context.scene)
            elif decor_marques.modele(o):
                bad = "Choisir un modèle 3D : .glb, .gltf, .fbx ou .obj"
            elif self.filepath.lower().endswith(formats.TIMED):
                bad = "Un .fla devient des compos : il s'importe, il ne remplace pas un calque"
            elif self.filepath.lower().endswith(formats.DOCS):
                bad, said = documents.swap(context, o, self.filepath, self.page)
            else:
                bad = swap(o, self.filepath, context.scene)
                if not bad:
                    documents.forget(o)
        except (ValueError, RuntimeError, OSError) as e:
            bad = str(e)
        if bad:
            self.report({"WARNING"}, bad)
            return {"CANCELLED"}
        if said:
            self.report({"INFO"}, documents.notes(said))
        return {"FINISHED"}


class AK_OT_import_footage(_Fichiers, bpy.types.Operator):
    "Importer des images, vidéos, sons, des documents .ai, .psd et SVG avec leurs calques, une animation .fla, un modèle 3D ou un tableau de données (CSV, JSON). Glisser un fichier depuis son dossier marche aussi"
    bl_idname = "nemo_kit.import_footage"
    bl_label = "Importer"
    bl_options = {"REGISTER", "UNDO"}
    filepath: StringProperty(subtype="FILE_PATH", options={"SKIP_SAVE"})
    directory: StringProperty(subtype="DIR_PATH", options={"SKIP_SAVE"})
    files: CollectionProperty(type=bpy.types.OperatorFileListElement, options={"SKIP_SAVE"})
    sequence: BoolProperty(name="Séquence d'images", description="Lire les fichiers numérotés à la suite", default=False)
    how: EnumProperty(name="Importer sous", description="Pour les documents .ai, .psd, PDF et SVG", default="COMP", items=[
        ("COMP", "Composition", "Tous les calques du document, à leur place, avec leurs noms et leurs groupes"), ("FOOTAGE", "Métrage", "Le document entier dans un seul calque"),
        ("DRAWING", "Dessin 2D", "SVG, .ai et PDF : des traits et des aplats à retoucher au pinceau, dans le dessin affiché du calque de dessin choisi, sinon dans un nouveau")])
    where: EnumProperty(name="Placer dans", description="Où vont les calques du document", default="OPEN", items=[
        ("OPEN", "Compo ouverte", "Un dossier au nom du fichier, dans la compo ouverte"), ("NEW", "Nouvelle compo", "Une nouvelle compo, à la taille du document")])
    page: IntProperty(name="Plan de travail", description="Pour un .ai ou un .pdf : numéro du plan de travail ou de la page. 0 prend le premier qui n'est pas vide", default=0, min=0, max=1000, options={"SKIP_SAVE"})

    alone: BoolProperty(name="Dans le projet seulement", description="Sans l'ajouter à la compo ouverte. Un document à calques devient une compo", default=False, options={"SKIP_SAVE"})

    @classmethod
    def poll(cls, context):
        return context.mode == "OBJECT" or bool(context.scene.get("ak_compo"))      # pinceau, plume ou texte en main : on les pose d'abord

    def paths(self):
        return fichiers_choisis.chemins(self)

    def invoke(self, context, event):
        P = self.paths()
        if context.scene.ak_2d:                         # dans Animation 2D, un SVG arrive en traits
            self.how = "DRAWING"
        elif self.how == "DRAWING":
            self.how = "COMP"
        if P and context.area and context.area.type == "NLA_EDITOR":        # lâché sur le panneau Projet
            self.alone = True
        if P:                                           # glisser-déposer
            if any(p.lower().endswith(formats.VECTOR + formats.LAYERED) for p in P):
                return context.window_manager.invoke_props_dialog(self, width=340, title="Importer le document", confirm_text="Importer")
            return self.execute(context)
        context.window_manager.fileselect_add(self)
        return {"RUNNING_MODAL"}

    def draw(self, context):
        l, P = self.layout, self.paths()
        l.use_property_split, l.use_property_decorate = True, False
        browse = context.space_data is not None and context.space_data.type == "FILE_BROWSER"
        has = lambda e: browse or any(p.lower().endswith(e) for p in P)
        if has(formats.VECTOR + formats.LAYERED):
            c = l.column()
            if browse:
                c.label(text="Documents SVG, AI, PSD, PDF")
            c.prop(self, "how", expand=True)
            r = c.column()
            r.active = self.how == "COMP"
            if not self.alone:
                r.prop(self, "where", expand=True)
            if has((".ai", ".ait", ".pdf")):
                c.prop(self, "page")
        name = getattr(getattr(context.space_data, "params", None), "filename", "") if browse else ""
        if name.lower().endswith(formats.TIMED):
            c = l.column(align=True)
            c.label(text="Un .fla devient de nouvelles compos :", icon="INFO")
            c.label(text="une par scène, une par symbole")
        if has(IMG):
            l.prop(self, "sequence")
        l.prop(self, "alone")

    def document(self, context, p):
        """Un document avec des calques"""
        if self.how == "DRAWING" and p.lower().endswith(formats.VECTOR):
            from . import svg2d
            o, n, said = svg2d.draw(context, p, self.page)
            if not n:
                raise ValueError(f"Rien à dessiner dans {os.path.basename(p)}")
            self.report({"INFO"}, f"{n} tracé{'s' * (n > 1)} dans « {o.name} »")
        elif self.how != "FOOTAGE":
            _c, said = documents.comp(context, p, self.alone or self.where == "NEW", self.page)
        else:
            _o, said = documents.footage(context, p, self.page)
        self.told(p, said)

    def animation(self, context, p):
        """Un .fla : ses scènes et ses symboles deviennent des compos"""
        from . import import_fla
        _L, said = import_fla.bring(context, p, not self.alone)
        self.report({"INFO"}, f"{os.path.basename(p)} : importé, ses compos sont dans le panneau Projet")
        self.told(p, said)

    def volume(self, context, p):
        """Un modèle 3D : un calque, éclairé"""
        from . import modele3d_ui
        if self.alone:
            raise ValueError("Un modèle 3D s'importe dans une compo : l'ouvrir, puis importer")
        modele3d_ui.pose(self, context, p)

    def told(self, p, said):
        if said:
            self.report({"INFO"}, documents.notes(said))
            for k, n in said.items():
                print(f"{os.path.basename(p)} : {k} ({n})")

    def execute(self, context):
        paths, mode = self.paths(), context.mode
        if mode != "OBJECT":
            from .tools import leave
            leave(self, context)
        done = self.load(context, paths)
        if mode == "PAINT_GREASE_PENCIL" and context.object and context.object.type == "GREASEPENCIL":      # on reprend le pinceau
            bpy.ops.object.mode_set(mode=mode)
        return {"FINISHED"} if done else {"CANCELLED"}

    def load(self, context, paths):
        if self.sequence:
            seen = [p for p in sorted(paths) if p.lower().endswith(IMG)]
            paths = seen[:1] + [p for p in paths if not p.lower().endswith(IMG)]
        done = 0
        for p in paths:
            ext = os.path.splitext(p)[1].lower()
            try:
                if ext in formats.DOCS:
                    self.document(context, p)
                elif ext in formats.TIMED:
                    self.animation(context, p)
                elif ext in formats.MODELS:
                    self.volume(context, p)
                elif ext in formats.PLAYED:
                    o, reste = rive_calque.ajoute(context, p)
                    rive_volet.dit(self, reste)
                    rive_vignettes.propose(context, o)
                elif ext in formats.DATA:
                    t = donnees.garde(p)
                    self.report({"INFO"}, donnees.mode(donnees.nom(t)))
                elif self.alone and ext in SND + IMG + MOV:
                    keep(p, self.sequence and ext in IMG)
                elif ext in SND:
                    add_sound(context, p)
                elif ext in IMG + MOV:
                    add_image(context, p, self.sequence and ext in IMG)
                    if convert.needed(p):
                        self.report({"INFO"}, f"{os.path.basename(p)} : converti, car Blender ne lit pas ce format")
                else:
                    self.report({"WARNING"}, f"Format non géré : {os.path.basename(p)}")
                    continue
                done += 1
            except (RuntimeError, ValueError, OSError) as e:
                self.report({"WARNING"}, str(e))
        return done


class AK_FH_footage(bpy.types.FileHandler):
    bl_idname = "AK_FH_footage"
    bl_label = "Nemo Kit : dans la compo, avec ses calques"
    bl_import_operator = "nemo_kit.import_footage"
    bl_file_extensions = ";".join(ALL)

    @classmethod
    def poll_drop(cls, context):
        return context.area is not None and context.area.type in {"VIEW_3D", "DOPESHEET_EDITOR", "NLA_EDITOR"} and in_comp(context.scene)


classes = (AK_OT_import_footage, AK_OT_replace, AK_FH_footage)


def register():
    for c in classes:
        bpy.utils.register_class(c)


def unregister():
    for c in reversed(classes):
        bpy.utils.unregister_class(c)
