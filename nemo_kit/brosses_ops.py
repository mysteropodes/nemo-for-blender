"""Les commandes du rangement des brosses : en créer une, la copier, la renommer, la ranger, la donner"""
import os
import bpy
from bpy.props import EnumProperty, StringProperty
from . import brosse_trait as bt, brosses, brosses_atelier as at, brosses_rayon as rayon, panes, vitrine

DO = [("EDIT", "Modifier la brosse", "Ouvrir l'atelier : une feuille pour essayer, et tous les réglages"), ("CLOSE", "Retour", "Revenir à la liste des brosses"), ("ALL", "Toutes les brosses", "Ouvrir le volet des brosses"), ("WRITE", "Enregistrer", "Garder ces réglages dans cette brosse"),
    ("NEW", "Nouvelle brosse", "Partir d'un trait simple et le régler dans l'atelier"), ("COPY", "Dupliquer", "Une copie à soi, à modifier librement"), ("RENAME", "Renommer", "Changer le nom de cette brosse"), ("MOVE", "Ranger dans", "Mettre cette brosse dans ce dossier"),
    ("DROP", "Supprimer", "Enlever cette brosse de la liste. Les traits déjà dessinés restent"), ("STAR", "Favori", "Garder cette brosse sous l'étoile, et dans le petit panneau"), ("VIEW", "Montrer", "Ce que montre la liste"), ("NEW_DIR", "Nouveau dossier", "Un dossier de plus pour ranger ses brosses"), ("NAME_DIR", "Renommer le dossier", "Changer le nom de ce dossier"),
    ("DROP_DIR", "Supprimer le dossier", "Enlever ce dossier ; ses brosses restent dans la liste")]
ASK = {"RENAME": "Renommer la brosse", "NEW_DIR": "Nouveau dossier", "NAME_DIR": "Renommer le dossier"}


class AK_OT_brosse_range(bpy.types.Operator):
    "Ranger les brosses du dessin"
    bl_idname = "nemo_kit.brosse_range"
    bl_label = "Brosses"
    bl_options = {"INTERNAL"}
    do: EnumProperty(items=DO)
    name: StringProperty(options={"SKIP_SAVE"})
    to: StringProperty(name="Nom", options={"SKIP_SAVE"})

    @classmethod
    def description(cls, _context, p):
        return next(q[2] for q in DO if q[0] == p.do)

    def invoke(self, context, event):
        wm = context.window_manager
        if self.do == "DROP":
            return wm.invoke_confirm(self, event, title="Supprimer la brosse", message=f"« {self.name} » sera supprimée. Les traits déjà dessinés restent.", confirm_text="Supprimer")
        if self.do in ASK:
            self.to = "Dossier" if self.do == "NEW_DIR" else self.name
            return wm.invoke_props_dialog(self, width=300, title=ASK[self.do])
        return self.execute(context)

    def draw(self, _context):
        self.layout.activate_init = True
        self.layout.prop(self, "to", text="")

    def execute(self, context):
        n = self.name or brosses.held().nom
        if self.do == "EDIT":
            use(n)
            at.ici.update(edit=True)
            panes.show(context, "Brosses", "R")
        elif self.do in {"CLOSE", "ALL"}:
            at.ici.update(edit=False, traits=[])
            panes.show(context, "Brosses", "R")
        elif self.do == "WRITE":
            brosses.write()
        elif self.do in {"NEW", "COPY"}:
            v = bt.DE_BASE if self.do == "NEW" else brosses.values() if n == brosses.held().nom else brosses.every().get(n, bt.DE_BASE)
            home = rayon.home(n) if self.do == "COPY" and brosses.mine(n) else shelf_dir()
            use(brosses.add("Ma brosse" if self.do == "NEW" else n, v, home))
            at.ici.update(edit=True)
            panes.show(context, "Brosses", "R")
        elif self.do == "RENAME":
            brosses.rename(n, self.to)
        elif self.do == "MOVE":
            rayon.move(n, self.to)
        elif self.do == "DROP":
            brosses.drop(n)
            at.ici.update(edit=False)
        elif self.do == "STAR":
            brosses.choix.turn("fav", n)
        elif self.do == "VIEW":
            brosses.choix.put("vue", self.name)
        elif self.do == "NEW_DIR":
            rayon.new_dir(self.to)
        elif self.do == "NAME_DIR":
            if not rayon.name_dir(self.name, self.to):
                self.report({"INFO"}, "Un dossier porte déjà ce nom")
        elif self.do == "DROP_DIR":
            rayon.drop_dir(self.name)
        vitrine.redraw()
        return {"CANCELLED"}                            # rien n'a changé dans le projet : pas d'étape à annuler


def use(n):
    """Prend cette brosse, et la note parmi les dernières prises"""
    if brosses.held().nom != n:
        brosses.pick(n)
    brosses.choix.first("rec", n)


def shelf_dir():
    """Le dossier qu'on a sous les yeux"""
    v = brosses.choix.all()["vue"]
    return v[2:] if v[:2] == "D:" and v[2:] in rayon.dirs() else ""


class AK_OT_brosse_share(bpy.types.Operator):
    "Donner des brosses dans un fichier, ou en recevoir"
    bl_idname = "nemo_kit.brosse_share"
    bl_label = "Brosses à partager"
    bl_options = {"INTERNAL"}
    do: EnumProperty(items=[("OUT", "Exporter", "Réunir des brosses dans un seul fichier"), ("IN", "Importer", "Ajouter les brosses d'un fichier reçu")])
    name: StringProperty(options={"SKIP_SAVE"})         # une brosse, un dossier, ou rien : toutes les miennes
    filepath: StringProperty(subtype="FILE_PATH", options={"SKIP_SAVE"})
    filter_glob: StringProperty(default="*" + rayon.PACK, options={"HIDDEN"})
    check_existing: bpy.props.BoolProperty(default=True, options={"HIDDEN"})

    def names(self):
        return [self.name] if rayon.exists(self.name) else rayon.inside(self.name) if self.name else list(brosses.store())

    def invoke(self, context, _event):
        if self.do == "OUT":
            if not self.names():
                self.report({"INFO"}, "Aucune brosse à soi pour le moment")
                return {"CANCELLED"}
            self.filepath = os.path.join(os.path.expanduser("~"), "".join(c for c in self.name if c not in '\\/:*?"<>|') or "Mes brosses") + rayon.PACK
        self.check_existing = self.do == "OUT"
        context.window_manager.fileselect_add(self)
        return {"RUNNING_MODAL"}

    def execute(self, _context):
        file = os.path.basename(self.filepath)
        try:
            if self.do == "OUT":
                n = rayon.pack(self.filepath if self.filepath.endswith(rayon.PACK) else self.filepath + rayon.PACK, self.names())
                self.report({"INFO"}, f"{n} brosses réunies dans {file}" if n != 1 else f"Brosse écrite dans {file}")
            else:
                n = len(rayon.unpack(self.filepath))
                self.report({"INFO"}, f"{n} brosses ajoutées" if n != 1 else "Brosse ajoutée")
        except (OSError, ValueError):
            self.report({"ERROR"}, f"Fichier illisible : {file}")
            return {"CANCELLED"}
        vitrine.redraw()
        return {"FINISHED"}


classes = (AK_OT_brosse_range, AK_OT_brosse_share)


def register():
    for c in classes:
        bpy.utils.register_class(c)


def unregister():
    for c in reversed(classes):
        bpy.utils.unregister_class(c)
