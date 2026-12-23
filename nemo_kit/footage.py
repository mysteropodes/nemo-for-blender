"""Importer images, vidéos, séquences et sons comme des calques (fichier ou glisser-déposer)."""
import os
import bpy
from bpy.props import BoolProperty, CollectionProperty, EnumProperty, IntProperty, StringProperty
from . import convert, documents, sound
from .comp import PX
from .layers import add_layer, flat_material, plane_mesh
from .units import in_comp

IMG = (".png", ".jpg", ".jpeg", ".tif", ".tiff", ".exr", ".webp", ".tga", ".bmp", ".hdr", ".dpx", ".cin", ".jp2", ".j2c") + convert.STILL
MOV = (".mov", ".mp4", ".m4v", ".webm", ".mkv", ".avi", ".gif", ".mxf", ".mpg", ".mpeg", ".m2v", ".ts", ".mts", ".m2ts", ".wmv", ".flv", ".ogv", ".dv", ".vob") + convert.FILM
SND = (".wav", ".mp3", ".aif", ".aiff", ".flac", ".ogg", ".m4a", ".aac", ".opus", ".wma", ".ac3", ".caf", ".mp2", ".oga")
ALL = IMG + MOV + SND + documents.DOCS


def image_material(name, img):
    """Matière plate qui montre une image et sa transparence → (matière, nœud de l'image)"""
    m = flat_material(name)
    nt = m.node_tree
    b = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    t = nt.nodes.new("ShaderNodeTexImage")
    t.image, t.extension, t.location = img, "CLIP", (-700, 200)
    nt.links.new(t.outputs["Color"], b.inputs["Emission Color"])
    nt.links.new(t.outputs["Alpha"], b.inputs["Alpha"])
    return m, t


def logarithmic(path):
    """Un DPX dont les valeurs suivent la pellicule : Blender le convertit lui-même"""
    with open(path, "rb") as f:
        f.seek(801)
        return f.read(1) == b"\3"


def load(path, sequence=False):
    """Ouvre une image ou une vidéo, convertie si Blender ne sait pas la lire → (image, chemin lu)"""
    base, ext = os.path.basename(path), os.path.splitext(path)[1].lower()
    if not os.path.isfile(path):
        raise RuntimeError(f"Fichier introuvable : {base}")
    if convert.needed(path):
        if sequence:
            raise RuntimeError(f"Une séquence {ext} ne se lit pas ici : l'exporter en PNG")
        path = convert.convert(path)
    for again in (False, True):
        img = bpy.data.images.load(path, check_existing=not sequence and os.path.splitext(path)[1].lower() not in MOV)   # deux vidéos lues à deux moments : deux images
        if img.size[0] and img.size[1]:
            if path.lower().endswith(".dpx") and not logarithmic(path):
                img.colorspace_settings.name = "sRGB"   # Blender le croit linéaire : trop clair
            if img.source == "FILE" and img.packed_file is None and path.startswith(bpy.app.tempdir):
                img.pack()                              # convertie, dans un projet pas encore enregistré
            return img, path
        if not img.users:
            bpy.data.images.remove(img)
        if again or sequence or path.endswith(".png"):
            break
        path = convert.convert(path, ext in MOV)        # abîmé, ou codec inconnu de Blender : ffmpeg essaie
    raise RuntimeError(f"Image illisible : {base}")


def add_image(context, path, sequence=False):
    name = os.path.splitext(os.path.basename(path))[0]
    img, path = load(path, sequence)
    w, h = img.size
    m, t = image_material(name, img)
    if sequence:
        img.source = "SEQUENCE"
        base = name.rstrip("0123456789")
        ext = os.path.splitext(path)[1].lower()
        nums = sorted(int(f[len(base):-len(ext)]) for f in os.listdir(os.path.dirname(path))
                      if f.startswith(base) and f.lower().endswith(ext) and f[len(base):-len(ext)].isdigit())
        t.image_user.frame_duration = nums[-1] - nums[0] + 1
        t.image_user.frame_offset = nums[0] - 1
    elif img.source == "MOVIE":
        t.image_user.frame_duration = max(1, img.frame_duration)
    if img.source in {"MOVIE", "SEQUENCE"}:
        t.image_user.frame_start = context.scene.frame_current
        t.image_user.use_auto_refresh = True
    o = add_layer(context, bpy.data.objects.new(name, plane_mesh(name, w / PX, h / PX)), m)
    if img.source in {"MOVIE", "SEQUENCE"}:
        from . import remap
        remap.bind(o, context.scene)
        remap.fit(o, context.scene)
        if img.source == "MOVIE" and context.scene.get("ak_compo") and sound.readable(bpy.path.abspath(path)):       # une vidéo vient avec son son
            sound.give(o, path, context.scene.frame_current)
            sound.settle(context.scene)
            context.scene.sync_mode = "FRAME_DROP"
    return o


def swap(o, path, scene):
    """Change le média d'un calque : il garde sa place, ses clés, ses effets et ses caches"""
    from . import fx, fx_audio, remap
    from .blending import image_node
    ext, stem = os.path.splitext(path)[1].lower(), os.path.splitext(os.path.basename(path))[0]
    old = o.get("ak_son") or ""
    if sound.pure(o):
        if ext not in SND + MOV or not sound.readable(path):
            return "Ce fichier ne contient pas de son"
        o["ak_son"] = path
        fx_audio.refresh(o)
    else:
        src = remap.source(o) or o
        n = image_node(src)
        if n is None or n.image is None:
            return "Ce calque n'a pas de média à remplacer"
        if ext not in IMG + MOV:
            return "Choisir une image ou une vidéo"
        try:
            img, path = load(path)
        except RuntimeError as e:
            return str(e)
        (w, h), (w0, h0), old = img.size, n.image.size, n.image.filepath
        start = src.get("ak_start", src.ak_entree if src.ak_duree else scene.frame_start)
        for s in src.material_slots:                    # la matière d'une copie n'est pas touchée
            if s.material and s.material.node_tree == n.id_data and s.material.users > 1:
                s.material = s.material.copy()
        n = image_node(src)
        n.image_user.driver_remove("frame_offset")
        n.image = img
        for k in ("ak_start", "ak_first", "ak_n", "ak_fps", "ak_stretch", "ak_remap", "ak_son", "ak_sid"):
            if k in src:
                del src[k]
        if src.type == "MESH" and w0 and h0 and (w, h) != (w0, h0):
            if src.data.users > 1:
                src.data = src.data.copy()
            for v in src.data.vertices:
                v.co.x, v.co.y = v.co.x * w / w0, v.co.y * h / h0
            src.data.update()
        if img.source == "MOVIE":
            u = n.image_user
            u.frame_start, u.frame_duration, u.frame_offset, u.use_auto_refresh = round(start), max(1, img.frame_duration), 0, True
            remap.bind(src, scene)
            if sound.readable(path):
                sound.give(src, path, start)
        for x in {src, o}:
            if x.get("ak_fx") or x.get("ak_fxs"):
                fx.rebuild(x)
    if o.name.split(".")[0] == os.path.splitext(os.path.basename(old))[0]:
        o.name = stem
    sound.settle(scene)
    return ""


class AK_OT_replace(bpy.types.Operator):
    "Remplacer l'image, la vidéo ou le son du calque. Il garde sa place, ses clés et ses effets"
    bl_idname = "nemo_kit.replace"
    bl_label = "Remplacer le média"
    bl_options = {"REGISTER", "UNDO"}
    filepath: StringProperty(subtype="FILE_PATH", options={"SKIP_SAVE"})
    filter_glob: StringProperty(default=";".join("*" + e for e in ALL), options={"HIDDEN"})
    page: IntProperty(name="Plan de travail", description="Pour un .ai ou un .pdf : numéro du plan de travail ou de la page. 0 prend le premier qui n'est pas vide", default=0, min=0, max=1000, options={"SKIP_SAVE"})

    @classmethod
    def poll(cls, context):
        from . import remap
        from .blending import image_node
        o = context.object
        return context.mode == "OBJECT" and bool(o and o.select_get()) and bool(o.get("ak_son") or remap.source(o) or image_node(o))

    def invoke(self, context, event):
        context.window_manager.fileselect_add(self)
        return {"RUNNING_MODAL"}

    def execute(self, context):
        o, said = context.object, {}
        try:
            if self.filepath.lower().endswith(documents.DOCS):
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


def add_sound(context, path):
    s = context.scene
    if s.get("ak_compo"):
        if not sound.readable(path):
            raise RuntimeError(f"Son illisible : {os.path.basename(path)}")
        return sound.new(context, path)
    se = s.sequence_editor or s.sequence_editor_create()
    used = {x.channel for x in se.strips}
    se.strips.new_sound(os.path.basename(path), path, next(c for c in range(1, 129) if c not in used), s.frame_current)
    s.sync_mode = "FRAME_DROP"          # la lecture suit le son


class AK_OT_import_footage(bpy.types.Operator):
    "Importer des images, vidéos, sons, ou des documents Illustrator, Photoshop et SVG avec leurs calques. Glisser un fichier depuis son dossier marche aussi"
    bl_idname = "nemo_kit.import_footage"
    bl_label = "Importer"
    bl_options = {"REGISTER", "UNDO"}
    filepath: StringProperty(subtype="FILE_PATH", options={"SKIP_SAVE"})
    directory: StringProperty(subtype="DIR_PATH", options={"SKIP_SAVE"})
    files: CollectionProperty(type=bpy.types.OperatorFileListElement, options={"SKIP_SAVE"})
    filter_glob: StringProperty(default=";".join("*" + e for e in ALL), options={"HIDDEN"})
    sequence: BoolProperty(name="Séquence d'images", description="Lire les fichiers numérotés à la suite", default=False)
    how: EnumProperty(name="Importer sous", description="Pour les documents Illustrator, Photoshop, PDF et SVG", default="COMP", items=[
        ("COMP", "Composition", "Tous les calques du document, à leur place, avec leurs noms et leurs groupes"), ("FOOTAGE", "Métrage", "Le document entier dans un seul calque"),
        ("DRAWING", "Dessin 2D", "SVG, Illustrator et PDF : des traits et des aplats à retoucher au pinceau, dans le dessin affiché du calque de dessin choisi, sinon dans un nouveau")])
    where: EnumProperty(name="Placer dans", description="Où vont les calques du document", default="OPEN", items=[
        ("OPEN", "Compo ouverte", "Un dossier au nom du fichier, dans la compo ouverte"), ("NEW", "Nouvelle compo", "Une nouvelle compo, à la taille du document")])
    page: IntProperty(name="Plan de travail", description="Pour un .ai ou un .pdf : numéro du plan de travail ou de la page. 0 prend le premier qui n'est pas vide", default=0, min=0, max=1000, options={"SKIP_SAVE"})

    @classmethod
    def poll(cls, context):
        return context.mode == "OBJECT" or bool(context.scene.get("ak_compo"))      # pinceau, plume ou texte en main : on les pose d'abord

    def paths(self):
        return [os.path.join(self.directory, f.name) for f in self.files if f.name] or ([self.filepath] if self.filepath else [])

    def invoke(self, context, event):
        P = self.paths()
        if context.scene.ak_2d:                         # dans Animation 2D, un SVG arrive en traits
            self.how = "DRAWING"
        elif self.how == "DRAWING":
            self.how = "COMP"
        if P:                                           # glisser-déposer
            if any(p.lower().endswith(documents.VECTOR + documents.LAYERED) for p in P):
                return context.window_manager.invoke_props_dialog(self, width=340, title="Importer le document", confirm_text="Importer")
            return self.execute(context)
        context.window_manager.fileselect_add(self)
        return {"RUNNING_MODAL"}

    def draw(self, context):
        l, P = self.layout, self.paths()
        l.use_property_split, l.use_property_decorate = True, False
        browse = context.space_data is not None and context.space_data.type == "FILE_BROWSER"
        has = lambda e: browse or any(p.lower().endswith(e) for p in P)
        if has(documents.VECTOR + documents.LAYERED):
            c = l.column()
            if browse:
                c.label(text="Documents SVG, AI, PSD, PDF")
            c.prop(self, "how", expand=True)
            r = c.column()
            r.active = self.how == "COMP"
            r.prop(self, "where", expand=True)
            if has((".ai", ".ait", ".pdf")):
                c.prop(self, "page")
        if has(IMG):
            l.prop(self, "sequence")

    def document(self, context, p):
        """Un document avec des calques"""
        if self.how == "DRAWING" and p.lower().endswith(documents.VECTOR):
            from . import svg2d
            o, n, said = svg2d.draw(context, p, self.page)
            if not n:
                raise ValueError(f"Rien à dessiner dans {os.path.basename(p)}")
            self.report({"INFO"}, f"{n} tracé{'s' * (n > 1)} dans « {o.name} »")
        elif self.how != "FOOTAGE":
            _c, said = documents.comp(context, p, self.where == "NEW", self.page)
        else:
            _o, said = documents.footage(context, p, self.page)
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
                if ext in documents.DOCS:
                    self.document(context, p)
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
