"""Les commandes des préréglages : garder, reposer, ranger, donner"""
import os
import zipfile
import bpy
from bpy.props import BoolProperty, EnumProperty, IntProperty, StringProperty
from . import presets, presets_garde as garde, presets_rayon as rayon, vitrine
from .reperes import T, in_comp

REST = [("LAST", "À la fin", "Une entrée : le calque arrive à sa place"), ("FIRST", "Au début", "Une sortie : le calque part de sa place"), ("NONE", "Valeurs exactes", "Mêmes coordonnées, où que soit le calque")]
WHAT = [("CLES", "Clés choisies", "Seulement les images clés choisies dans la timeline"), ("EFFETS", "Effets", "Les effets du calque, leurs réglages et leur animation"), ("ANIM", "Animation", "Les effets, les clés et les expressions du calque"),
        ("CALQUES", "Calques", "Les calques et les dossiers choisis, entiers, avec leurs images"), ("COMPO", "Composition", "Toute la compo ouverte")]
_homes = []                                             # Blender perd les textes d'une liste qu'on ne garde pas


def homes(_self=None, _context=None):
    _homes[:] = [("/", "Mes préréglages", "Hors des dossiers", "BOOKMARKS", 0)] + [(k, k.replace("/", " / "), "", "FILE_FOLDER", n + 1) for n, k in enumerate(rayon.dirs())]
    return _homes


class _Op:
    bl_options = {"REGISTER", "UNDO"}

    @classmethod
    def poll(cls, context):
        return bool(T()) and in_comp(context.scene)


class AK_OT_preset_save(_Op, bpy.types.Operator):
    "Garder ce qui est choisi pour le reposer ailleurs : des clés, des effets, l'animation d'un calque, des calques ou toute la compo"
    bl_idname = "nemo_kit.preset_save"
    bl_label = "Enregistrer un préréglage"
    bl_options = {"UNDO"}                               # pas de « Dernière opération » : chaque retouche écrirait un fichier de plus
    name: StringProperty(name="Nom")
    genre: EnumProperty(name="Garder", items=WHAT, default="ANIM", options={"SKIP_SAVE"})
    home: EnumProperty(name="Dossier", items=homes, options={"SKIP_SAVE"})
    rest: EnumProperty(name="Place du calque", items=REST)

    def invoke(self, context, _event):
        L = garde.picked(context)
        self.genre = garde.guess(context)
        self.name = context.scene.name if self.genre == "COMPO" else L[0][1].name if L else context.object.name if context.object else ""
        v = rayon.choix.all()["vue"]
        if v[:2] == "D:" and v[2:] in rayon.dirs():     # le dossier qu'on a sous les yeux
            homes()
            self.home = v[2:]
        return context.window_manager.invoke_props_dialog(self, width=380, title="Enregistrer un préréglage", confirm_text="Enregistrer")

    def draw(self, _context):
        l = self.layout
        l.use_property_split, l.use_property_decorate = True, False
        l.prop(self, "name")
        l.prop(self, "genre")
        l.prop(self, "home")
        if self.genre in {"CLES", "ANIM"}:
            l.row().prop(self, "rest", expand=True)

    def execute(self, context):
        if context.window:
            context.window.cursor_set("WAIT")
        try:
            key = garde.keep(context, self.name, "" if self.home in {"", "/"} else self.home, self.genre, self.rest)
        except (ValueError, OSError) as e:
            self.report({"WARNING"}, str(e))
            return {"CANCELLED"}
        finally:
            if context.window:
                context.window.cursor_set("DEFAULT")
        vitrine.redraw()
        self.report({"INFO"}, f"Préréglage « {rayon.title(key)} » enregistré")
        return {"FINISHED"}


class AK_OT_preset_apply(_Op, bpy.types.Operator):
    "Poser ce préréglage à partir de l'image courante : sur les calques choisis, ou comme de nouveaux calques"
    bl_idname = "nemo_kit.preset_apply"
    bl_label = "Appliquer le préréglage"
    name: StringProperty()
    group: StringProperty()

    def execute(self, context):
        name, group = self.name, self.group
        rayon.choix.first("rec", rayon.number(name, group) if group else name)
        if name.startswith(rayon.TEXT + "/"):
            return bpy.ops.nemo_kit.animate_text(style=rayon.split(name)[1])
        if name[:1] == rayon.HERE:
            name, group = rayon.source(name)
        try:
            d = presets.get(name, group)
            if d.get("genre") in {"CALQUES", "COMPO"}:
                n = len(garde.back(context, name, d))
                self.report({"INFO"}, f"« {rayon.title(name)} » posé" if n == 1 else f"« {rayon.title(name)} » : {n} calques posés")
                return {"FINISHED"}
        except (OSError, ValueError, KeyError, RuntimeError):
            self.report({"ERROR"}, f"Préréglage « {name} » illisible")
            return {"CANCELLED"}
        t = T()
        L = [o for o in t.layers(context) if o.select_get() and not o.hide_select] or [o for o in t.picked_layers(context) if not o.hide_select]
        if not L:
            self.report({"INFO"}, "Sélectionner d'abord un calque")
            return {"CANCELLED"}
        lost = garde.on_layers(context, d, L, context.window_manager.ak_pre_step)
        if lost:
            self.report({"WARNING"}, "Non posé : " + ", ".join(dict.fromkeys(lost)))
        return {"FINISHED"}


class AK_OT_preset_do(bpy.types.Operator):
    "Gérer mes préréglages"
    bl_idname = "nemo_kit.preset_do"
    bl_label = "Préréglages"
    bl_options = {"INTERNAL"}
    do: EnumProperty(items=[("DELETE", "Supprimer", "Mettre ce préréglage à la corbeille"), ("FOLDER", "Ouvrir le dossier", "Voir les fichiers de mes préréglages"), ("RENAME", "Renommer", ""), ("MOVE", "Ranger dans", ""), ("STAR", "Favori", ""),
                            ("NEW_DIR", "Nouveau dossier", ""), ("NAME_DIR", "Renommer le dossier", ""), ("DROP_DIR", "Supprimer le dossier", "Mettre ce dossier et ce qu'il contient à la corbeille"), ("FOLD", "Plier ou déplier", ""), ("VIEW", "Montrer", "")])
    name: StringProperty()                              # le préréglage, ou le dossier
    to: StringProperty(name="Nom")

    def invoke(self, context, event):
        wm = context.window_manager
        if self.do == "DELETE":
            return wm.invoke_confirm(self, event, title="Supprimer le préréglage", message=f"« {rayon.title(self.name)} » ira à la corbeille.", confirm_text="Supprimer")
        if self.do == "DROP_DIR":
            n = sum(k.startswith(self.name + "/") for k in rayon.mine())
            return wm.invoke_confirm(self, event, title="Supprimer le dossier", message=f"« {self.name} » ira à la corbeille" + (f", avec ses {n} préréglages." if n > 1 else ", avec son préréglage." if n else "."), confirm_text="Supprimer")
        if self.do in {"RENAME", "NAME_DIR", "NEW_DIR"}:
            self.to = "Dossier" if self.do == "NEW_DIR" else rayon.split(self.name)[1]
            return wm.invoke_props_dialog(self, width=300, title={"RENAME": "Renommer le préréglage", "NAME_DIR": "Renommer le dossier", "NEW_DIR": "Nouveau dossier"}[self.do])
        return self.execute(context)

    def draw(self, _context):
        self.layout.activate_init = True
        self.layout.prop(self, "to", text="")

    def execute(self, _context):
        k, home = self.name, rayon.split(self.name)[0]
        try:
            if self.do == "FOLDER":
                bpy.ops.wm.path_open(filepath=presets.path(home, "") if home and home[:1] != rayon.HERE else presets.folder())
            elif self.do == "DELETE" and k in rayon.mine():
                rayon.drop(k)
            elif self.do == "RENAME":
                rayon.move(k, home, self.to)
            elif self.do == "MOVE":
                rayon.move(k, self.to)
            elif self.do == "STAR":
                rayon.choix.turn("fav", k)
            elif self.do == "NEW_DIR":
                rayon.new_dir(self.to, k)
            elif self.do == "NAME_DIR" and not rayon.move_dir(k, (home + "/" if home else "") + self.to):
                self.report({"INFO"}, "Un dossier porte déjà ce nom")
            elif self.do == "DROP_DIR" and k in rayon.dirs():
                rayon.drop_dir(k)
            elif self.do == "FOLD":
                rayon.choix.turn("plies", k)
            elif self.do == "VIEW":
                rayon.choix.put("vue", k)
        except OSError as e:
            self.report({"ERROR"}, e.strerror or str(e))
        rayon.stale()
        vitrine.redraw()
        return {"FINISHED"}


class AK_OT_preset_share(bpy.types.Operator):
    "Donner des préréglages dans un seul fichier, ou en recevoir"
    bl_idname = "nemo_kit.preset_share"
    bl_label = "Préréglages à partager"
    bl_options = {"INTERNAL"}
    do: EnumProperty(items=[("OUT", "Exporter", "Réunir des préréglages dans un seul fichier"), ("IN", "Importer", "Ajouter les préréglages d'un fichier reçu")])
    name: StringProperty(options={"SKIP_SAVE"})         # un préréglage, un dossier, ou rien : tout
    filepath: StringProperty(subtype="FILE_PATH", options={"SKIP_SAVE"})
    filter_glob: StringProperty(default="*" + rayon.PACK, options={"HIDDEN"})
    check_existing: BoolProperty(default=True, options={"HIDDEN"})

    def invoke(self, context, _event):
        if self.do == "OUT":
            self.filepath = os.path.join(os.path.expanduser("~"), (rayon.clean(rayon.split(self.name)[1]) or "Mes préréglages") + rayon.PACK)
        self.check_existing = self.do == "OUT"
        context.window_manager.fileselect_add(self)
        return {"RUNNING_MODAL"}

    def execute(self, _context):
        try:
            if self.do == "OUT":
                p = self.filepath if self.filepath.endswith(rayon.PACK) else self.filepath + rayon.PACK
                n = rayon.pack(p, [k for k in rayon.mine() if not self.name or k == self.name or k.startswith(self.name + "/")])
                self.report({"INFO"}, f"{n} préréglages réunis dans {os.path.basename(p)}" if n != 1 else f"Préréglage écrit dans {os.path.basename(p)}")
            else:
                n = len(rayon.unpack(self.filepath))
                self.report({"INFO"}, f"{n} préréglages ajoutés" if n != 1 else "Préréglage ajouté")
        except (OSError, ValueError, KeyError, RuntimeError, zipfile.BadZipFile):      # RuntimeError : une archive à mot de passe
            self.report({"ERROR"}, f"Fichier illisible : {os.path.basename(self.filepath)}")
            return {"CANCELLED"}
        vitrine.redraw()
        return {"FINISHED"}


classes = (AK_OT_preset_save, AK_OT_preset_apply, AK_OT_preset_do, AK_OT_preset_share)


def register():
    bpy.types.WindowManager.ak_pre_step = IntProperty(name="Cascade (images)", min=0, max=200, description="Décalage d'un calque sélectionné au suivant quand on applique un préréglage")
    for c in classes:
        bpy.utils.register_class(c)


def unregister():
    for c in reversed(classes):
        bpy.utils.unregister_class(c)
    del bpy.types.WindowManager.ak_pre_step
