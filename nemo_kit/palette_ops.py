"""Ranger les palettes : dans des dossiers du projet, dans la bibliothèque commune à tous les projets, dans un fichier à envoyer.
Une palette prise dans la bibliothèque est copiée : le projet la garde, même sur une machine qui n'a ni la bibliothèque ni le kit."""
import os
import bpy
from bpy.props import BoolProperty, CollectionProperty, EnumProperty, StringProperty
from . import bench, palette, palette_biblio as biblio, palette_fichiers as fichiers
from .teintes import close

FORMATS = [(".ase", ".ase", "Pour la plupart des logiciels de dessin. Garde les noms et les dossiers"), (".gpl", ".gpl", "Pour Krita, GIMP et Inkscape"), (".css", ".css", "Des variables de couleur, pour un site"), (".txt", ".txt", "Un code couleur par ligne")]
ouverts = {}                                            # (lieu, dossier) : ouvert ou fermé, si on y a touché


# ---------------------------------------------------------------- entre le projet et la bibliothèque
def teintes(p):
    return [(w.name, tuple(w.color)) for w in p.swatches]


def pareilles(A, B):
    return len(A) == len(B) and all(a[0] == b[0] and close(a[1], b[1]) for a, b in zip(A, B))


def montre(lieu, dossier=""):
    """L'onglet du volet, le dossier déplié jusqu'à la palette"""
    bpy.context.window_manager.ak_pal_lieu = lieu
    Q = dossier.split("/") if dossier else []
    for n in range(len(Q)):
        ouverts[lieu, "/".join(Q[:n + 1])] = True
    bench.redraw()


def prendre(d):
    """La palette de la bibliothèque dans ce projet : celle qui y est déjà si rien n'a changé, sinon une copie"""
    for i, p in enumerate(palette.every()):
        if p.biblio == d["chemin"] and pareilles(teintes(p), d["teintes"]):
            palette.store().ak_palette_i = i
            return p
    p = palette.new(d["nom"], d["teintes"], d["dossier"])
    p.biblio = d["chemin"]
    return p


def ecart(p):
    """La palette de la bibliothèque dont celle-ci vient, si elles ne sont plus pareilles"""
    d = biblio.fiche(p.biblio) if p.biblio else None
    return d if d and not pareilles(teintes(p), d["teintes"]) else None


def suivre(p, d):
    """Donne à la palette les teintes de la bibliothèque, dans l'ordre ; les calques reliés suivent. Celles en plus dans le projet restent"""
    for i, (n, c) in enumerate(d["teintes"]):
        if i < len(p.swatches):
            p.swatches[i].name, p.swatches[i].color = n, c
        else:
            palette.swatch(p, n, c)


def _propose(L, texte):
    """Les dossiers qui contiennent ce texte, et ce texte : un nouveau dossier est permis"""
    out = [d for d in L if texte.casefold() in d.casefold()]
    return out if not texte or texte in out else [*out, texte]


def _dossiers_projet(_self, _context, texte):
    return _propose(sorted({p.dossier for p in palette.every() if p.dossier}, key=str.casefold), texte)


def _dossiers_biblio(_self, _context, texte):
    return _propose(biblio.dossiers(), texte)


DIT = "Vide : hors de tout dossier. Un nouveau nom crée le dossier ; « Client/Affiche » en fait un dans un autre"


class AK_OT_palette_ranger(bench.Op, bpy.types.Operator):
    "Renommer cette palette ou la mettre dans un dossier du projet"
    bl_idname = "nemo_kit.palette_ranger"
    bl_label = "Ranger la palette"
    name: StringProperty(name="Nom", options={"SKIP_SAVE"})
    dossier: StringProperty(name="Dossier", description=DIT, search=_dossiers_projet, search_options={"SUGGESTION"}, options={"SKIP_SAVE"})

    def invoke(self, context, _e):
        p = palette.current()
        if p is None:
            return self.no("Aucune palette dans ce projet")
        self.name, self.dossier = p.name, p.dossier
        return context.window_manager.invoke_props_dialog(self, width=320, confirm_text="Ranger")

    def draw(self, _c):
        l = self.layout
        l.prop(self, "name")
        l.activate_init = True                          # on vient pour lui : on peut l'écrire tout de suite
        l.prop(self, "dossier", icon="FILE_FOLDER", placeholder="Aucun")

    def execute(self, _c):
        p = palette.current()
        if p is None:
            return {"CANCELLED"}
        p.name, p.dossier = self.name.strip() or p.name, fichiers.propre(self.dossier)
        montre("PROJET", p.dossier)
        return {"FINISHED"}


class AK_OT_palette_garder(bpy.types.Operator):
    "Garder cette palette dans la bibliothèque, pour la retrouver dans tous les projets"
    bl_idname = "nemo_kit.palette_garder"
    bl_label = "Garder dans la bibliothèque"
    bl_options = {"INTERNAL"}
    name: StringProperty(name="Nom", options={"SKIP_SAVE"})
    dossier: StringProperty(name="Dossier", description=DIT, search=_dossiers_biblio, search_options={"SUGGESTION"}, options={"SKIP_SAVE"})

    @classmethod
    def poll(cls, _c):
        p = palette.current()
        return p is not None and len(p.swatches) > 0

    def invoke(self, context, _e):
        p = palette.current()
        d = biblio.fiche(p.biblio) if p.biblio else None
        self.name, self.dossier = (d["nom"], d["dossier"]) if d else (p.name, p.dossier)
        return context.window_manager.invoke_props_dialog(self, width=340, confirm_text="Garder")

    def draw(self, _c):
        l = self.layout
        l.prop(self, "name")
        l.prop(self, "dossier", icon="FILE_FOLDER", placeholder="Aucun")
        if self.name.strip() and biblio.prise(self.dossier, self.name.strip()):
            l.label(text="Une palette porte déjà ce nom : elle sera remplacée", icon="INFO")

    def execute(self, _c):
        p = palette.current()
        try:
            p.biblio = biblio.garder(self.dossier, self.name.strip() or p.name, teintes(p))
        except OSError as e:
            self.report({"ERROR"}, str(e))
            return {"CANCELLED"}
        montre("BIBLIO", os.path.dirname(p.biblio))
        self.report({"INFO"}, f"« {self.name.strip() or p.name} » est dans la bibliothèque")
        return {"FINISHED"}


class AK_OT_palette_prendre(bpy.types.Operator):
    "Copier cette palette dans le projet et la montrer"
    bl_idname = "nemo_kit.palette_prendre"
    bl_label = "Prendre dans la bibliothèque"
    bl_options = {"REGISTER", "UNDO"}
    chemin: StringProperty(options={"HIDDEN"})
    dossier: StringProperty(options={"HIDDEN"})         # toutes celles de ce dossier

    @classmethod
    def description(cls, _c, p):
        d = biblio.fiche(p.chemin) if p.chemin else None
        t = bpy.app.translations.pgettext_iface(cls.__doc__)
        return f"{d['nom']} · {t}" if d else t

    def execute(self, _c):
        biblio.relire()
        L = [d for d in biblio.tout() if (d["chemin"] == self.chemin if self.chemin else (d["dossier"] + "/").startswith(self.dossier + "/"))]
        if not L:
            self.report({"WARNING"}, "Cette palette n'est plus dans la bibliothèque")
            return {"CANCELLED"}
        for d in L:
            prendre(d)
        montre("PROJET", palette.current().dossier)
        return {"FINISHED"}


class AK_OT_palette_suivre(bpy.types.Operator):
    "Donner à cette palette les couleurs qu'elle a maintenant dans la bibliothèque ; les calques reliés suivent"
    bl_idname = "nemo_kit.palette_suivre"
    bl_label = "Reprendre les couleurs de la bibliothèque"
    bl_options = {"REGISTER", "UNDO"}

    def execute(self, _c):
        biblio.relire()
        p = palette.current()
        d = ecart(p) if p else None
        if d is None:
            self.report({"INFO"}, "Cette palette est déjà comme dans la bibliothèque")
            return {"CANCELLED"}
        suivre(p, d)
        bench.redraw()
        return {"FINISHED"}


# ---------------------------------------------------------------- ranger la bibliothèque
class AK_OT_palette_biblio(bpy.types.Operator):
    "Bibliothèque de palettes"
    bl_idname = "nemo_kit.palette_biblio"
    bl_label = "Bibliothèque de palettes"
    bl_options = {"INTERNAL"}
    do: EnumProperty(items=[("RENAME", "Renommer ou déplacer…", "Un autre nom ou un autre dossier, dans la bibliothèque seulement"), ("DELETE", "Supprimer…", "Retire la palette de la bibliothèque. Les projets qui s'en servent gardent la leur"),
                            ("NEW", "Nouveau dossier…", "Un dossier de plus dans la bibliothèque"), ("RENAME_DIR", "Renommer le dossier…", "Un autre nom pour ce dossier"), ("DELETE_DIR", "Supprimer le dossier", "Seulement s'il est vide"),
                            ("OPEN", "Ouvrir le dossier", "Là où sont les fichiers. Une palette .ase qu'on y dépose apparaît dans la bibliothèque")])
    chemin: StringProperty(options={"HIDDEN"})
    name: StringProperty(name="Nom", options={"SKIP_SAVE"})
    dossier: StringProperty(name="Dossier", description=DIT, search=_dossiers_biblio, search_options={"SUGGESTION"}, options={"SKIP_SAVE"})

    @classmethod
    def description(cls, _c, p):
        return p.bl_rna.properties["do"].enum_items[p.do].description

    def invoke(self, context, event):
        wm, d = context.window_manager, biblio.fiche(self.chemin)
        if self.do == "RENAME" and d:
            self.name, self.dossier = d["nom"], d["dossier"]
            return wm.invoke_props_dialog(self, width=320, title="Renommer ou déplacer")
        if self.do in {"NEW", "RENAME_DIR"}:
            self.name = self.chemin if self.do == "RENAME_DIR" else self.chemin + "/" if self.chemin else ""
            return wm.invoke_props_dialog(self, width=320, title="Nouveau dossier" if self.do == "NEW" else "Renommer le dossier")
        if self.do == "DELETE" and d:
            return wm.invoke_confirm(self, event, title=f"{bpy.app.translations.pgettext_iface('Supprimer')} « {d['nom']} » ?", message="Le fichier de la palette est effacé. Les projets qui s'en servent gardent la leur.", confirm_text="Supprimer")
        return self.execute(context)

    def draw(self, _c):
        l = self.layout
        l.activate_init = True
        l.prop(self, "name")
        if self.do == "RENAME":
            l.prop(self, "dossier", icon="FILE_FOLDER", placeholder="Aucun")

    def execute(self, _c):
        nom = self.name.strip()
        try:
            if self.do == "OPEN":
                bpy.ops.wm.path_open(filepath=biblio.racine())
            elif self.do == "RENAME" and nom:
                n = biblio.deplacer(self.chemin, self.dossier, nom)
                for p in palette.every():
                    if p.biblio == self.chemin:
                        p.biblio = n
                montre("BIBLIO", os.path.dirname(n))
            elif self.do == "DELETE":
                biblio.enlever(self.chemin)
            elif self.do == "NEW" and nom:
                montre("BIBLIO", biblio.creer_dossier(nom))
            elif self.do == "RENAME_DIR" and nom:
                n = biblio.renommer_dossier(self.chemin, nom)
                for p in palette.every():
                    if p.biblio.startswith(self.chemin + "/"):
                        p.biblio = n + p.biblio[len(self.chemin):]
                montre("BIBLIO", n)
            elif self.do == "DELETE_DIR":
                biblio.enlever_dossier(self.chemin)
        except (OSError, ValueError) as e:
            self.report({"WARNING"}, str(e))
            return {"CANCELLED"}
        bench.redraw()
        return {"FINISHED"}


class AK_OT_palette_plier(bpy.types.Operator):
    "Déplier ou replier ce dossier"
    bl_idname = "nemo_kit.palette_plier"
    bl_label = "Déplier le dossier"
    bl_options = {"INTERNAL"}
    lieu: StringProperty()
    dossier: StringProperty()
    ouvert: BoolProperty()

    def execute(self, _c):
        ouverts[self.lieu, self.dossier] = self.ouvert
        return {"FINISHED"}


# ---------------------------------------------------------------- des fichiers
class AK_OT_palette_open(bpy.types.Operator):
    "Lire des palettes .ase ou .gpl, ou un fichier de codes couleur (.txt, .css, .json, .hex)"
    bl_idname = "nemo_kit.palette_open"
    bl_label = "Ouvrir une palette"
    bl_options = {"REGISTER", "UNDO"}
    filepath: StringProperty(subtype="FILE_PATH")
    directory: StringProperty(subtype="DIR_PATH", options={"HIDDEN", "SKIP_SAVE"})
    files: CollectionProperty(type=bpy.types.OperatorFileListElement, options={"HIDDEN", "SKIP_SAVE"})
    filter_glob: StringProperty(default="*.ase;*.gpl;*.txt;*.css;*.json;*.hex;*.svg", options={"HIDDEN"})
    garder: BoolProperty(name="Dans la bibliothèque", description="Pour tous les projets, au lieu de celui-ci", options={"SKIP_SAVE"})

    def invoke(self, context, _e):
        context.window_manager.fileselect_add(self)
        return {"RUNNING_MODAL"}

    def execute(self, _c):
        L = [os.path.join(self.directory, f.name) for f in self.files if f.name] if self.directory else []
        P = []
        for f in L or [self.filepath]:
            try:
                P += fichiers.lire(f)
            except Exception as e:                      # un fichier abîmé n'arrête pas les autres
                self.report({"WARNING"}, f"Palette illisible : {e}")
        if not P:
            self.report({"WARNING"}, "Aucune couleur dans ce fichier")
            return {"CANCELLED"}
        d = ""
        try:
            for d, n, W in P:
                if self.garder:
                    d = os.path.dirname(biblio.garder(d, n, W, remplace=False))
                else:
                    palette.new(n, W[:128], d)
        except OSError as e:
            self.report({"ERROR"}, str(e))
            return {"CANCELLED"}
        montre("BIBLIO" if self.garder else "PROJET", d)
        return {"FINISHED"}


class AK_OT_palette_ecrire(bpy.types.Operator):
    "Enregistrer la palette dans un fichier, pour l'envoyer ou l'ouvrir dans un autre logiciel"
    bl_idname = "nemo_kit.palette_ecrire"
    bl_label = "Enregistrer la palette"
    bl_options = {"INTERNAL"}
    filepath: StringProperty(subtype="FILE_PATH", options={"SKIP_SAVE"})
    filter_glob: StringProperty(default="*.ase;*.gpl;*.css;*.txt", options={"HIDDEN"})
    check_existing: BoolProperty(default=True, options={"HIDDEN"})
    fin: EnumProperty(name="Format", items=FORMATS)
    tout: BoolProperty(name="Toutes les palettes du projet", description="Avec leurs dossiers, dans un seul fichier", options={"SKIP_SAVE"})

    @classmethod
    def poll(cls, _c):
        return any(len(p.swatches) for p in palette.every())

    def _chemin(self):
        a, f = os.path.splitext(self.filepath)
        return (a if f.lower() in fichiers.ECRITS else self.filepath) + self.fin

    def invoke(self, context, _e):
        p = palette.current()
        self.filepath = biblio.sain(p.name if len(p.swatches) else "Palettes") + self.fin
        context.window_manager.fileselect_add(self)
        return {"RUNNING_MODAL"}

    def check(self, _c):
        n, self.filepath = self.filepath, self._chemin()
        return n != self.filepath

    def draw(self, _c):
        l = self.layout
        l.prop(self, "fin", expand=True)
        l.prop(self, "tout")

    def execute(self, _c):
        f = os.path.splitext(self.filepath)[1].lower()
        if bpy.app.background and f in fichiers.ECRITS:                                 # depuis un script, c'est le nom demandé qui compte
            self.fin = f
        P = [(p.dossier, p.name, teintes(p)) for p in (palette.every() if self.tout else [palette.current()]) if len(p.swatches)]
        if not P:
            self.report({"WARNING"}, "Cette palette est vide")
            return {"CANCELLED"}
        c = self._chemin()
        try:
            fichiers.write(c, P if self.tout else [("", *P[0][1:])])
        except OSError as e:
            self.report({"ERROR"}, str(e))
            return {"CANCELLED"}
        self.report({"INFO"}, f"Enregistré : {os.path.basename(c)}")
        return {"FINISHED"}


FIND = [("Ouvrir une palette…", "Adobe Swatch Exchange, ase, gpl, nuancier", "nemo_kit.palette_open", {}, 0), ("Enregistrer la palette…", "Export swatches, ase, gpl, css, nuancier, partager des couleurs", "nemo_kit.palette_ecrire", {}, 0),
        ("Garder la palette dans la bibliothèque…", "Save swatches, color library, nuancier, charte", "nemo_kit.palette_garder", {}, 0), ("Ranger la palette dans un dossier…", "Color group, swatch folder, renommer la palette", "nemo_kit.palette_ranger", {}, 0)]
classes = (AK_OT_palette_ranger, AK_OT_palette_garder, AK_OT_palette_prendre, AK_OT_palette_suivre, AK_OT_palette_biblio, AK_OT_palette_plier, AK_OT_palette_open, AK_OT_palette_ecrire)


def register():
    for c in classes:
        bpy.utils.register_class(c)


def unregister():
    for c in reversed(classes):
        bpy.utils.unregister_class(c)
