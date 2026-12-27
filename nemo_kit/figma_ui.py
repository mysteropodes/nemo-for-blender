"""« Importer de Figma » : coller un lien, choisir les cadres, et les retrouver en calques. La première fois, demander la clé d'accès."""
import os
import bpy
from bpy.props import BoolProperty, CollectionProperty, EnumProperty, IntProperty, StringProperty
from . import documents, figma_lu, figma_web as W, import_figma, svg2d
from .pixels import poids, safe

FIND = [("Importer de Figma…", "Figma, lien, link, import, maquette, planche, storyboard, design", "nemo_kit.import_figma", {}, 0),
        ("Clé d'accès Figma…", "Figma token, API, jeton, access token", "nemo_kit.figma_key", {}, 0)]
TOKENS = "https://www.figma.com/settings"
WHERE = [("OPEN", "Compo ouverte", "Un dossier au nom du cadre, dans la compo ouverte. Plusieurs cadres font toujours une compo chacun"), ("NEW", "Nouvelle compo", "Une nouvelle compo, à la taille du cadre")]
LONG = 60                                               # cadres importés d'un coup, au plus
S = {"job": None, "what": None, "again": None}          # le travail en cours, ce qu'il a trouvé, l'import qui attend la clé


def lying(context):
    """Le lien de Figma qui se trouve dans le presse-papiers, ou « »"""
    s = context.window_manager.clipboard.strip()
    try:
        return s if len(s) < 2000 and "\n" not in s and "figma.com/" in s and figma_lu.link(s) else ""
    except ValueError:
        return ""


def online():
    return bpy.app.online_access


def start(context, job, where):
    S["job"] = job
    return bpy.ops.nemo_kit.figma_wait("INVOKE_DEFAULT", where=where)


class AK_OT_import_figma(bpy.types.Operator):
    "Coller le lien d'un cadre Figma : ses formes, ses textes et ses images arrivent en calques. Le chemin d'un figma.json déjà téléchargé marche aussi"
    bl_idname = "nemo_kit.import_figma"
    bl_label = "Importer de Figma"
    link: StringProperty(name="Lien", description="Dans Figma : clic droit sur un cadre, Copier en tant que, Copier le lien vers la sélection. Ou le chemin d'un figma.json", options={"SKIP_SAVE"})
    where: EnumProperty(name="Placer dans", items=WHERE, default="NEW")

    def invoke(self, context, _event):
        self.link = self.link or lying(context)
        return context.window_manager.invoke_props_dialog(self, width=440, confirm_text="Importer")

    def draw(self, _context):
        l = self.layout
        l.use_property_split, l.use_property_decorate = True, False
        l.prop(self, "link", placeholder="https://www.figma.com/design/…")
        l.row().prop(self, "where", expand=True)
        r = l.row()
        r.label(text="Clé d'accès enregistrée" if W.key() else "Pas encore de clé d'accès", icon="CHECKMARK" if W.key() else "INFO")
        r.operator("nemo_kit.figma_key", text="Changer…" if W.key() else "Entrer la clé…")

    def execute(self, context):
        s = self.link.strip().strip("\"'")
        path = bpy.path.abspath(os.path.expanduser(s))
        if S["job"] and S["job"].busy:
            self.report({"INFO"}, "Un import de Figma est déjà en cours")
            return {"CANCELLED"}
        if s.lower().endswith(".fig"):
            self.report({"WARNING"}, "Un fichier .fig ne se lit qu'avec Figma : l'ouvrir là-bas, puis coller ici le lien d'un cadre")
            return {"CANCELLED"}
        if s and os.path.isfile(path):
            start(context, W.Job(W.load(path)), self.where)
            return {"FINISHED"}
        try:
            key, node = figma_lu.link(s)
        except ValueError as e:
            self.report({"WARNING"}, str(e) if s else "Coller d'abord un lien de Figma")
            return {"CANCELLED"}
        if not online():
            self.report({"WARNING"}, "Blender n'a pas accès à Internet : l'autoriser dans Préférences › Système › Accès en ligne")
            return {"CANCELLED"}
        if not W.key():
            S["again"] = s, self.where
            bpy.ops.nemo_kit.figma_key("INVOKE_DEFAULT")
            return {"FINISHED"}
        start(context, W.Job(W.look(key, node), W.key()), self.where)
        return {"FINISHED"}


class AK_OT_figma_key(bpy.types.Operator):
    "La clé qui permet de lire ses fichiers Figma. Elle reste sur cette machine, dans un fichier à part : jamais dans un projet"
    bl_idname = "nemo_kit.figma_key"
    bl_label = "Clé d'accès Figma"
    bl_options = {"INTERNAL"}
    key: StringProperty(name="Clé", subtype="PASSWORD", options={"SKIP_SAVE", "HIDDEN"})
    forget: BoolProperty(name="Oublier la clé enregistrée ici", options={"SKIP_SAVE"})

    def invoke(self, context, _event):
        return context.window_manager.invoke_props_dialog(self, width=440, confirm_text="Enregistrer")

    def draw(self, _context):
        l = self.layout
        c = l.column(align=True)
        c.label(text="1. Dans Figma : Réglages, onglet Sécurité, jetons d'accès personnels")
        c.label(text="2. Créer un jeton qui peut lire le contenu des fichiers (file_content:read)")
        c.label(text="3. Le coller ici. Il reste sur cette machine, jamais dans un projet")
        l.operator("wm.url_open", text="Ouvrir les réglages de Figma", icon="URL").url = TOKENS
        l.prop(self, "key")
        if W.mine():
            l.prop(self, "forget")

    def execute(self, context):
        k, self.key = self.key.strip(), ""
        again, S["again"] = S["again"], None
        try:
            if k or self.forget:
                W.keep(k)
        except W.Refused as e:
            self.report({"WARNING"}, str(e))
            return {"CANCELLED"}
        except OSError:
            self.report({"WARNING"}, "La clé n'a pas pu être enregistrée")
            return {"CANCELLED"}
        if k:
            self.report({"INFO"}, "Clé d'accès enregistrée sur cette machine")
        if again and W.key():
            bpy.ops.nemo_kit.import_figma("EXEC_DEFAULT", link=again[0], where=again[1])
        return {"FINISHED"}

    def cancel(self, _context):
        self.key, S["again"] = "", None


class AK_OT_figma_wait(bpy.types.Operator):
    "Attend la réponse de Figma sans bloquer Blender, puis pose les calques. Échap : arrêter"
    bl_idname = "nemo_kit.figma_wait"
    bl_label = "Importer de Figma"
    bl_options = {"UNDO", "INTERNAL"}
    where: EnumProperty(items=WHERE, options={"SKIP_SAVE"})

    def invoke(self, context, _event):
        self.job, self.todo, self.said, self.done = S["job"], None, {}, 0
        if self.job is None:
            return {"CANCELLED"}
        self.timer = context.window_manager.event_timer_add(.1, window=context.window)
        context.window_manager.modal_handler_add(self)
        self.tell(context)
        return {"RUNNING_MODAL"}

    def tell(self, context, say=""):
        got = f"  {poids(self.job.got)}" if self.job.got else ""
        context.workspace.status_text_set((say or self.job.say + "…" + got) + "    Échap : annuler")

    def end(self, context, how):
        context.window_manager.event_timer_remove(self.timer)
        context.workspace.status_text_set(None)
        S["job"] = None
        return {how}

    def modal(self, context, event):
        if event.type == "ESC" and event.value == "PRESS":
            self.job.stop = True
            return self.end(context, "FINISHED" if self.done else "CANCELLED")
        if event.type != "TIMER":
            return {"PASS_THROUGH"} if self.todo is None else {"RUNNING_MODAL"}
        if self.todo is not None:
            return self.pose(context)
        if self.job.busy:
            self.tell(context)
            return {"RUNNING_MODAL"}
        out = self.job.out
        if out is None:
            self.report({"WARNING"}, self.job.bad or "L'import de Figma a échoué")
            return self.end(context, "CANCELLED")
        if isinstance(out["frames"], list) and "images" in out:
            self.todo, self.images, self.many = list(out["frames"]), out["images"], len(out["frames"]) > 1
            self.tell(context, "Pose des calques…")
            return {"RUNNING_MODAL"}
        if not out["frames"]:
            self.report({"WARNING"}, "Aucun cadre à importer ici")
            return self.end(context, "CANCELLED")
        if len(out["frames"]) == 1:
            self.job = S["job"] = W.Job(W.bring(out, [out["frames"][0]["id"]]), W.key())
            return {"RUNNING_MODAL"}
        S["what"] = out
        self.end(context, "CANCELLED")
        bpy.ops.nemo_kit.figma_frames("INVOKE_DEFAULT", where=self.where)
        return {"CANCELLED"}

    def pose(self, context):
        """Un cadre à chaque passage : l'écran reste vivant"""
        if self.todo:
            n = self.todo.pop(0)
            if context.mode != "OBJECT":
                from .tools import leave
                leave(self, context)
            try:
                st = documents.store(safe(n.get("name"), "Figma") + ".figma")
                new = self.many or self.where == "NEW" or not context.scene.get("ak_compo")
                d = import_figma.read(n, st, self.images, new)
                if d.root.kids:
                    documents.place(context, d, st, new)
                    self.done += 1
                for k, v in d.notes.items():
                    self.said[k] = self.said.get(k, 0) + v
            except (ValueError, RuntimeError, OSError) as e:
                self.report({"WARNING"}, f"{n.get('name', '')} : {e}")
            if self.todo:
                self.tell(context, f"{self.done} sur {self.done + len(self.todo)}")
                return {"RUNNING_MODAL"}
        for k, v in self.said.items():
            print(f"Figma : {k} ({v})")
        head = f"{self.done} cadres importés, une compo chacun" if self.done > 1 else "Cadre importé" if self.done else "Rien à importer : ce cadre est vide"
        self.report({"INFO"}, ". ".join(q for q in (head, documents.notes(self.said)) if q))
        return self.end(context, "FINISHED" if self.done else "CANCELLED")


def _all(self, _context):
    for x in self.frames:
        x.on = self.every


class AK_FigmaFrame(bpy.types.PropertyGroup):
    on: BoolProperty(name="Importer", default=False)
    ident: StringProperty()
    size: StringProperty()


class AK_UL_figma(bpy.types.UIList):
    def draw_item(self, _context, layout, _data, x, _icon, _active, _prop, _index):
        r = layout.row(align=True)
        r.prop(x, "on", text="")
        r.label(text=x.name, translate=False)
        r.label(text=x.size, translate=False)


class AK_OT_figma_frames(bpy.types.Operator):
    "Choisir les cadres à importer : chacun devient une compo"
    bl_idname = "nemo_kit.figma_frames"
    bl_label = "Choisir les cadres"
    bl_options = {"INTERNAL"}
    where: EnumProperty(name="Placer dans", items=WHERE, options={"SKIP_SAVE"})
    every: BoolProperty(name="Tout cocher", update=_all, options={"SKIP_SAVE"})
    frames: CollectionProperty(type=AK_FigmaFrame, options={"SKIP_SAVE"})
    index: IntProperty(options={"SKIP_SAVE"})

    def invoke(self, context, _event):
        if not S["what"]:
            return {"CANCELLED"}
        L = S["what"]["frames"]
        for f in L:
            x, (w, h) = self.frames.add(), figma_lu.size(f)
            x.name, x.ident, x.size, x.on = f.get("name") or "Cadre", f["id"], f"{round(w)} × {round(h)}", len(L) <= 6
        return context.window_manager.invoke_props_dialog(self, width=420, confirm_text="Importer")

    def draw(self, _context):
        l = self.layout
        l.label(text=S["what"]["name"] if S["what"] else "", translate=False)
        l.template_list("AK_UL_figma", "", self, "frames", self, "index", rows=min(12, max(4, len(self.frames))), maxrows=12)
        l.prop(self, "every")
        if sum(x.on for x in self.frames) == 1:
            r = l.row()
            r.use_property_split, r.use_property_decorate = True, False
            r.prop(self, "where", expand=True)

    def execute(self, context):
        what, S["what"] = S["what"], None
        ids = [x.ident for x in self.frames if x.on]
        if not ids or not what:
            self.report({"INFO"}, "Cocher au moins un cadre")
            return {"CANCELLED"}
        if len(ids) > LONG:
            self.report({"INFO"}, f"{LONG} cadres à la fois, au plus : les premiers sont importés")
        start(context, W.Job(W.bring(what, ids[:LONG]), W.key()), self.where)
        return {"FINISHED"}

    def cancel(self, _context):
        S["what"] = None


def pasted(context):
    """Coller un lien de Figma dans la compo : la fenêtre d'import s'ouvre, déjà remplie"""
    if not lying(context) or not svg2d.fresh(context.window_manager.clipboard):
        return False
    bpy.ops.nemo_kit.import_figma("INVOKE_DEFAULT")
    return True


def in_menu(l):
    l.operator("nemo_kit.import_figma", text="Importer de Figma (lien)…", icon="URL")


classes = (AK_FigmaFrame, AK_UL_figma, AK_OT_import_figma, AK_OT_figma_key, AK_OT_figma_wait, AK_OT_figma_frames)


def register():
    for c in classes:
        bpy.utils.register_class(c)


def unregister():
    for c in reversed(classes):
        bpy.utils.unregister_class(c)
