"""Les gestes du panneau Projet : dossiers, étiquettes, renommer, retirer, fichiers introuvables, rangement automatique"""
import os
import bpy
from bpy.props import BoolProperty, EnumProperty, IntProperty, StringProperty
from . import comp_lu, donnees, exprs, peek, projet_liens, projet_ligne as V, projet_lu as P, projet_range as R, projet_vignettes as pics, reperes
from .comp import drop_scene
from .pixels import relit
from .reperes import T

UNDO = {"REGISTER", "UNDO"}


def there(context):
    """La souris est-elle sur le panneau Projet ? Suppr et Entrée ne doivent rien lui faire depuis un autre volet"""
    return bpy.app.background or context.region is not None and context.region.type == "UI" and peek.panel(context.region, "AK_PT_project") is not None


def many(n, one, more):
    return f"{n} {one if n < 2 else more}"


class AK_OT_project(bpy.types.Operator):
    "Ranger et retrouver les éléments du projet"
    bl_idname = "nemo_kit.project"
    bl_label = "Projet"
    bl_options = UNDO
    do: EnumProperty(items=[
        ("FOLDER", "Nouveau dossier", "Un dossier, avec dedans les éléments choisis"),
        ("OUT", "Sortir du dossier", "Remonte les éléments choisis à la racine"),
        ("RELOAD", "Recharger le fichier", "Relit le fichier, s'il a changé sur le disque"),
        ("QUOTE", "Copier pour une expression", "Copie de quoi lire ce tableau de données dans une expression"),
        ("REVEAL", "Montrer le fichier", "Ouvre le dossier où est le fichier"),
        ("USERS", "Choisir les calques qui s'en servent", "Dans la compo ouverte"),
        ("OPEN", "Tout déplier", "Montre le contenu de tous les dossiers"),
        ("CLOSE", "Tout replier", "Ne montre que les dossiers"),
        ("ALL", "Tout choisir", "Choisit toutes les lignes affichées")])

    @classmethod
    def description(cls, context, p):
        return p.bl_rna.properties["do"].enum_items[p.do].description

    def execute(self, context):
        L = V.picked()
        if self.do == "FOLDER":
            home = next((x.home for x in reversed(L)), "") if len(L) != 1 or L[0].kind != "FOLDER" else L[0].key[2:]
            uid = R.new("Dossier", home)
            for x in L if len(L) != 1 or L[0].kind != "FOLDER" else ():
                R.put(x, uid)
            if home:
                R.change(home, ouvert=True)
            V.chosen[:] = ["D:" + uid]
            if not bpy.app.background:
                bpy.ops.nemo_kit.project_rename("INVOKE_DEFAULT")
        elif self.do == "OUT":
            for x in L:
                R.put(x, "")
        elif self.do in {"OPEN", "CLOSE"}:
            P.write([{**d, "ouvert": self.do == "OPEN"} for d in P.folders()])
        elif self.do == "ALL":
            V.chosen[:] = list(V.shown)
        elif self.do == "RELOAD":
            for x in V.picked(P.MEDIA):
                pics.forget(x.key)
            for x in L:
                for i in x.ids:
                    if isinstance(i, bpy.types.Image):
                        relit(i)
                    elif isinstance(i, bpy.types.Text):
                        try:
                            donnees.relit(i)
                        except (ValueError, OSError) as e:
                            self.report({"WARNING"}, str(e))
                        exprs.chez(context.scene)
        elif self.do == "QUOTE":
            context.window_manager.clipboard = "\n".join(donnees.cite(x.name) for x in L if x.kind == "DATA")
        elif self.do == "REVEAL":
            x = next((x for x in L if os.path.exists(x.path)), None)
            if x is None:
                self.report({"INFO"}, "Choisir d'abord un fichier")
                return {"CANCELLED"}
            bpy.ops.wm.path_open(filepath=os.path.dirname(x.path))
        elif self.do == "USERS":
            uses, _lost = P.known(True)
            names = {o for x in L for s, o in uses.get(x.key, ()) if s == context.scene.name}
            O = [o for o in context.scene.objects if o and o.name in names]
            if not O:
                self.report({"INFO"}, "Aucun calque de cette compo ne s'en sert")
                return {"CANCELLED"}
            T().pick(context, O)
            T().redraw()
        V.redraw()
        return {"FINISHED"}


class AK_OT_project_fold(bpy.types.Operator):
    "Déplier ou replier. Avec Alt : tout ce qu'il contient aussi"
    bl_idname = "nemo_kit.project_fold"
    bl_label = "Déplier"
    bl_options = {"INTERNAL"}
    key: StringProperty()

    def invoke(self, context, event):
        x = P.find(self.key)
        if x is None:
            return {"CANCELLED"}
        inner = {q.key[2:] for q in P.content(x.key[2:]) if q.kind == "FOLDER"} if event.alt else set()
        P.write([{**d, "ouvert": not x.open} if d["id"] in inner | {x.key[2:]} else d for d in P.folders()])
        V.redraw()
        return {"FINISHED"}


class AK_OT_project_add(bpy.types.Operator):
    "Ajouter cet élément à la compo ouverte"
    bl_idname = "nemo_kit.project_add"
    bl_label = "Ajouter à la compo"
    bl_options = UNDO
    key: StringProperty()

    @classmethod
    def poll(cls, context):
        return bool(T()) and reperes.in_comp(context.scene) and context.mode == "OBJECT"

    def execute(self, context):
        x = P.find(self.key)
        L = [x] if x else V.picked({"COMP", "SCENE", *P.MEDIA})
        s = next((q.ids[0] for q in L if q.kind == "COMP" and comp_lu.loops(context.scene, q.ids[0])), None)
        if s is not None:
            self.report({"WARNING"}, comp_lu.said_loop(s))
            return {"CANCELLED"}
        done = V.lay_all(self, context, L)
        T().redraw()
        V.redraw()
        return {"FINISHED"} if done else {"CANCELLED"}


class AK_OT_project_rename(bpy.types.Operator):
    "Renommer l'élément choisi. Pour un média, le fichier sur le disque garde son nom"
    bl_idname = "nemo_kit.project_rename"
    bl_label = "Renommer"
    bl_options = UNDO
    name: StringProperty(name="Nom", options={"SKIP_SAVE"})

    @classmethod
    def poll(cls, context):
        return there(context) and bool(V.picked({"FOLDER", "COMP", "SCENE"}))

    def invoke(self, context, event):
        self.name = V.picked({"FOLDER", "COMP", "SCENE"})[-1].name
        return context.window_manager.invoke_props_dialog(self, width=280, title="Renommer")

    def draw(self, context):
        self.layout.activate_init = True
        self.layout.prop(self, "name", text="Nom")

    def execute(self, context):
        x, n = V.picked({"FOLDER", "COMP", "SCENE"})[-1], self.name.strip()
        if not n:
            return {"CANCELLED"}
        if x.kind == "FOLDER":
            R.change(x.key[2:], nom=n)
        else:
            s = x.ids[0]
            s.name = n
            V.chosen[:] = ["C:" + s.name if k == x.key else k for k in V.chosen]
        V.redraw()
        T().redraw()
        return {"FINISHED"}


class AK_OT_project_label(bpy.types.Operator):
    "Étiquette de couleur. Les calques posés ensuite la prennent"
    bl_idname = "nemo_kit.project_label"
    bl_label = "Étiquette"
    bl_options = UNDO
    key: StringProperty(options={"SKIP_SAVE"})
    index: IntProperty(default=-2, options={"SKIP_SAVE"})      # -2 : montrer le menu ; -1 : celle de son genre

    def execute(self, context):
        if self.index == -2:
            if self.key not in V.chosen:
                V.chosen[:] = [self.key]
            bpy.ops.wm.call_menu(name="AK_MT_project_label")
            return {"FINISHED"}
        for x in V.picked():
            R.tag(x, None if self.index < 0 else self.index)
        V.redraw()
        return {"FINISHED"}


class AK_OT_project_same(bpy.types.Operator):
    "Choisir tous les éléments qui ont cette étiquette"
    bl_idname = "nemo_kit.project_same"
    bl_label = "Choisir ceux de même étiquette"

    def execute(self, context):
        n = {x.label for x in V.picked()}
        V.chosen[:] = [x.key for x in P.everything() if x.label in n]
        V.redraw()
        return {"FINISHED"}


class AK_OT_project_delete(bpy.types.Operator):
    "Retirer du projet. Un dossier rend ce qu'il contient, un élément utilisé reste, et aucun fichier n'est effacé du disque"
    bl_idname = "nemo_kit.project_delete"
    bl_label = "Retirer du projet"
    bl_options = UNDO

    @classmethod
    def poll(cls, context):
        return there(context) and bool(V.chosen)

    def execute(self, context):
        uses, _lost = P.known(True)
        kept, n = [], 0
        for x in V.picked():
            alone = x.kind in {"COMP", "SCENE"} and len(P.comps()) < 2
            if x.kind == "FOLDER":
                R.drop(x.key[2:])
            elif uses.get(x.key) or alone or any(i.library for i in x.ids):
                kept.append(x)
                continue
            elif x.kind in P.MEDIA:
                projet_liens.remove(x)
            else:
                s = x.ids[0]
                for w in context.window_manager.windows:
                    if w.scene == s:
                        w.scene = next(q.ids[0] for q in P.comps() if q.ids[0] != s)
                drop_scene(s)
            n += 1
        V.chosen[:] = [x.key for x in kept]
        if kept:
            where = uses.get(kept[0].key)
            self.report({"WARNING"}, f"« {kept[0].name} » sert encore dans « {where[0][0]} » : il reste" if where else f"« {kept[0].name} » reste : il en faut au moins une")
        V.redraw()
        return {"FINISHED"} if n else {"CANCELLED"}


# ---------------------------------------------------------------- fichiers
class AK_OT_project_find(bpy.types.Operator):
    "Choisir un dossier : tous les fichiers introuvables y sont cherchés par leur nom, sous-dossiers compris"
    bl_idname = "nemo_kit.project_find"
    bl_label = "Retrouver les fichiers"
    bl_options = UNDO
    directory: StringProperty(subtype="DIR_PATH", options={"SKIP_SAVE"})
    filter_folder: BoolProperty(default=True, options={"HIDDEN"})

    def invoke(self, context, event):
        if bpy.data.filepath:
            self.directory = os.path.dirname(bpy.data.filepath)
        context.window_manager.fileselect_add(self)
        return {"RUNNING_MODAL"}

    def execute(self, context):
        n, left, short = projet_liens.recover(self.directory)
        say = f"{many(n, 'fichier retrouvé', 'fichiers retrouvés')}, {many(left, 'toujours introuvable', 'toujours introuvables')}" if left else many(n, "fichier retrouvé", "fichiers retrouvés")
        self.report({"WARNING" if left else "INFO"}, say + (". Recherche arrêtée, ce dossier est trop grand" if short else ""))
        V.redraw()
        return {"FINISHED"}


class AK_OT_project_replace(bpy.types.Operator):
    "Choisir un autre fichier, partout où celui-ci sert. Chaque calque garde sa place, ses clés et ses effets"
    bl_idname = "nemo_kit.project_replace"
    bl_label = "Remplacer le fichier"
    bl_options = UNDO
    filepath: StringProperty(subtype="FILE_PATH", options={"SKIP_SAVE"})

    @classmethod
    def poll(cls, context):
        return bool(V.picked(P.MEDIA)) and context.mode == "OBJECT"

    def invoke(self, context, event):
        self.filepath = V.picked(P.MEDIA)[-1].path
        context.window_manager.fileselect_add(self)
        return {"RUNNING_MODAL"}

    def execute(self, context):
        x = V.picked(P.MEDIA)[-1]
        if x.key in P.known(True)[1]:                   # introuvable : le nouveau chemin suffit
            projet_liens.point(x, self.filepath)
            n, said = 1, ""
        else:
            n, said = projet_liens.replace(x, self.filepath)
        if said or not n:
            self.report({"WARNING"}, said or "Aucun calque ne se sert de ce fichier")
        if n:
            V.chosen[:] = ["M:" + P.full(self.filepath)]
        V.redraw()
        return {"FINISHED"} if n else {"CANCELLED"}


class AK_OT_project_unused(bpy.types.Operator):
    "Retire les médias qu'aucun calque ne montre. Les compos et les fichiers sur le disque ne sont pas touchés"
    bl_idname = "nemo_kit.project_unused"
    bl_label = "Retirer les médias inutilisés"
    bl_options = UNDO

    def invoke(self, context, event):
        P.known(True)
        self.names = [x.name for x in projet_liens.leftovers()]
        if not self.names:
            self.report({"INFO"}, "Tous les médias servent")
            return {"CANCELLED"}
        return context.window_manager.invoke_props_dialog(self, width=320, title="Retirer les médias inutilisés", confirm_text="Retirer")

    def draw(self, context):
        c = self.layout.column(align=True)
        for n in self.names[:12]:
            c.label(text=n, translate=False)
        if len(self.names) > 12:
            c.label(text=f"et {len(self.names) - 12} de plus")

    def execute(self, context):
        P.known(True)
        L = projet_liens.leftovers()
        for x in L:
            projet_liens.remove(x)
        self.report({"INFO"}, many(len(L), "média retiré", "médias retirés"))
        V.redraw()
        return {"FINISHED"}


class AK_OT_project_collect(bpy.types.Operator):
    "Copie le projet et tous ses fichiers dans un dossier, à donner ou à archiver. Le projet ouvert n'est pas touché"
    bl_idname = "nemo_kit.project_collect"
    bl_label = "Rassembler les fichiers"
    directory: StringProperty(subtype="DIR_PATH", options={"SKIP_SAVE"})
    filter_folder: BoolProperty(default=True, options={"HIDDEN"})
    used: BoolProperty(name="Seulement les médias utilisés", default=True)

    def invoke(self, context, event):
        if not bpy.data.filepath:
            self.report({"WARNING"}, "Enregistrer d'abord le projet")
            return {"CANCELLED"}
        self.directory = os.path.dirname(bpy.data.filepath)
        context.window_manager.fileselect_add(self)
        return {"RUNNING_MODAL"}

    def execute(self, context):
        if not bpy.data.filepath:
            self.report({"WARNING"}, "Enregistrer d'abord le projet")
            return {"CANCELLED"}
        stem = os.path.splitext(os.path.basename(bpy.data.filepath))[0] + " (rassemblé)"
        to, i = os.path.join(self.directory, stem), 2
        while os.path.exists(to):                       # on n'écrit jamais par-dessus
            to, i = os.path.join(self.directory, f"{stem} {i}"), i + 1
        try:
            os.makedirs(to)
            _out, n, missing = projet_liens.collect(to, self.used)
        except OSError as e:
            self.report({"WARNING"}, f"Copie impossible : {e.strerror or e}")
            return {"CANCELLED"}
        say = f"« {os.path.basename(to)} » : le projet et {many(n, 'fichier copié', 'fichiers copiés')}"
        self.report({"WARNING" if missing else "INFO"}, say + (f". {many(missing, 'fichier introuvable', 'fichiers introuvables')}" if missing else ""))
        return {"FINISHED"}


# ---------------------------------------------------------------- rangement automatique
class AK_OT_project_tidy(bpy.types.Operator):
    "Range tout le projet dans des dossiers. Rien ne bouge sur le disque, et Cmd+Z annule"
    bl_idname = "nemo_kit.project_tidy"
    bl_label = "Ranger le projet"
    bl_options = UNDO
    how: EnumProperty(name="Un dossier par", items=[
        ("KIND", "Genre", "Compos, précompos, images, vidéos, sons"),
        ("DISK", "Dossier du disque", "Les médias comme ils sont rangés sur le disque"),
        ("LABEL", "Étiquette", "Un dossier par couleur")])
    loose: BoolProperty(name="Garder mes dossiers", description="Ne range que ce qui n'est dans aucun dossier", default=True)
    unused: BoolProperty(name="Inutilisés à part", description="Les médias qu'aucun calque ne montre vont dans leur dossier", default=False)
    numbers: BoolProperty(name="Numéroter les dossiers", description="01 Compos, 02 Précompos…", default=False)
    auto: BoolProperty(name="Ranger aussi ce qui arrivera", description="Chaque import va tout seul dans le dossier de son genre", default=False)

    def invoke(self, context, event):
        t = P.store()
        self.auto = bool(t and t.get(R.AUTO))
        return context.window_manager.invoke_props_dialog(self, width=340, title="Ranger le projet", confirm_text="Ranger")

    def draw(self, context):
        l = self.layout
        l.use_property_split, l.use_property_decorate = True, False
        l.row().prop(self, "how", expand=True)
        c = l.column(align=True)
        for k in ("loose", "unused", "numbers", "auto"):
            c.prop(self, k)
        b = l.box().column(align=True)
        L = R.plan(self.how, self.loose, self.numbers, self.unused)
        for name, X in L[:12]:
            r = b.row()
            r.label(text=name, icon="FILE_FOLDER", translate=False)
            t = r.row()
            t.alignment = "RIGHT"
            t.label(text=many(len(X), "élément", "éléments"))
        if len(L) > 12:
            b.label(text=f"et {many(len(L) - 12, 'autre dossier', 'autres dossiers')}")
        if not L:
            b.label(text="Tout est déjà rangé", icon="CHECKMARK")

    def execute(self, context):
        n, made = R.tidy(self.how, self.loose, self.numbers, self.unused)
        if self.auto or P.store():
            P.store(True)[R.AUTO] = int(self.auto)
        self.report({"INFO"}, many(n, "élément rangé", "éléments rangés"))
        V.redraw()
        return {"FINISHED"}


class AK_OT_project_go(bpy.types.Operator):
    "Ouvrir cette compo, et y choisir le calque"
    bl_idname = "nemo_kit.project_go"
    bl_label = "Aller au calque"
    scene: StringProperty()
    layer: StringProperty()

    def execute(self, context):
        s = bpy.data.scenes.get(self.scene)
        if s is None:
            return {"CANCELLED"}
        if s != context.scene:
            bpy.ops.nemo_kit.open_comp(name=self.scene)
        o = bpy.data.objects.get(self.layer)
        if o is not None and s in o.users_scene:
            T().pick(bpy.context, [o])
        T().redraw()
        return {"FINISHED"}


class AK_OT_project_into(bpy.types.Operator):
    "Ranger les éléments choisis dans ce dossier"
    bl_idname = "nemo_kit.project_into"
    bl_label = "Ranger dans"
    bl_options = UNDO
    key: StringProperty()

    def execute(self, context):
        n = sum(R.put(x, self.key[2:]) for x in V.picked())
        V.redraw()
        return {"FINISHED"} if n else {"CANCELLED"}


classes = (AK_OT_project, AK_OT_project_fold, AK_OT_project_add, AK_OT_project_rename, AK_OT_project_label, AK_OT_project_same, AK_OT_project_delete, AK_OT_project_find,
           AK_OT_project_replace, AK_OT_project_unused, AK_OT_project_collect, AK_OT_project_tidy, AK_OT_project_go, AK_OT_project_into)


def register():
    for c in classes:
        bpy.utils.register_class(c)


def unregister():
    for c in reversed(classes):
        bpy.utils.unregister_class(c)
