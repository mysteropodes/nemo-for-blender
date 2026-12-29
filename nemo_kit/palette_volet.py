"""Le volet « Palette » : la palette ouverte et l'arbre de celles du projet ; à côté, la bibliothèque commune à tous les projets."""
import bpy
from bpy.props import EnumProperty, StringProperty
from . import bench, palette, palette_biblio as biblio
from .palette_ops import ecart, ouverts
from .palette import _do as faire

PASTILLES, PEU = 6, 12                                  # couleurs montrées par ligne ; au-delà de tant de palettes, les dossiers sont repliés


def arbre(L, dossiers=()):
    """Les palettes [(dossier, …)] en dossiers imbriqués : {"sous": {nom: arbre}, "la": [palettes]}"""
    out = {"sous": {}, "la": []}

    def trouve(d):
        a = out
        for q in d.split("/") if d else ():
            a = a["sous"].setdefault(q, {"sous": {}, "la": []})
        return a
    for d in dossiers:
        trouve(d)
    for p in L:
        trouve(p[0])["la"].append(p)
    return out


def combien(a):
    return len(a["la"]) + sum(map(combien, a["sous"].values()))


def dessine(l, a, lieu, ligne, large, ici="", cran=0, tous=False):
    """Un étage de l'arbre : ses dossiers, puis ses palettes"""
    for n in sorted(a["sous"], key=str.casefold):
        d, b = f"{ici}/{n}" if ici else n, a["sous"][n]
        on = tous or ouverts.get((lieu, d), large)
        r = l.row(align=True)
        _cran(r, cran)
        q = r.row(align=True)
        q.alignment = "LEFT"
        o = q.operator("nemo_kit.palette_plier", text=f"{n}  ({combien(b)})", icon="DOWNARROW_HLT" if on else "RIGHTARROW", emboss=False, translate=False)
        o.lieu, o.dossier, o.ouvert = lieu, d, not on
        if lieu == "BIBLIO":
            r.label(text="")
            q = r.row(align=True)
            q.context_string_set("ak_pal_ici", d)
            q.menu("AK_MT_palette_dossier", text="", icon="THREE_DOTS")
        if on:
            dessine(l, b, lieu, ligne, large, d, cran + 1, tous)
    for p in a["la"]:
        r = l.row(align=True)
        _cran(r, cran)
        ligne(r, *p)


def _cran(r, n):
    if n:
        r.separator(factor=n * 1.6)


def _pastilles(r, C):
    q = r.row(align=True)
    q.alignment = "RIGHT"
    for c in C[:PASTILLES]:
        q.label(text="", icon_value=palette.chip(c))


def _ligne_projet(r, _dossier, i, p, ouverte):
    s = r.split(factor=.5, align=True)
    s.operator("nemo_kit.palette_show", text=p.name, depress=ouverte, translate=False).i = i
    _pastilles(s, [w.color for w in p.swatches[:PASTILLES]])


def _ligne_biblio(r, _dossier, d):
    s = r.split(factor=.5, align=True)
    s.operator("nemo_kit.palette_prendre", text=d["nom"], translate=False).chemin = d["chemin"]
    q = s.row(align=True)
    _pastilles(q, [c for _n, c in d["teintes"][:PASTILLES]])
    q.context_string_set("ak_pal_ici", d["chemin"])
    q.menu("AK_MT_palette_biblio", text="", icon="THREE_DOTS")


class AK_MT_palettes(bpy.types.Menu):
    bl_label = "Palettes"

    def draw(self, _c):
        l, p = self.layout, palette.current()
        for do, icon in (("NEW", "ADD"), ("COMP", "EYEDROPPER"), ("IMAGE", "IMAGE_DATA"), ("PASTE", "PASTEDOWN")):
            faire(l, do, icon)
        l.operator_context = "INVOKE_DEFAULT"
        l.operator("nemo_kit.palette_open", text="Ouvrir une palette (.ase, .gpl, .css)…", icon="FILE_FOLDER")
        if p:
            l.separator()
            l.operator("nemo_kit.palette_ranger", text="Ranger dans un dossier…", icon="NEWFOLDER")
            l.operator("nemo_kit.palette_garder", text="Garder dans la bibliothèque…", icon="BOOKMARKS")
            if ecart(p):
                l.operator("nemo_kit.palette_suivre", icon="FILE_REFRESH")
            l.operator("nemo_kit.palette_ecrire", text="Enregistrer dans un fichier…", icon="FILE_TICK")
            l.separator()
            for do, icon in (("COPY", "COPYDOWN"), ("SWAP", "FILE_REFRESH"), ("DELETE", "TRASH")):
                faire(l, do, icon)


class AK_MT_palette_biblio(bpy.types.Menu):
    bl_label = "Palette de la bibliothèque"

    def draw(self, context):
        l, c = self.layout, context.ak_pal_ici
        l.operator("nemo_kit.palette_prendre", text="Copier dans le projet", icon="IMPORT").chemin = c
        l.operator_context = "INVOKE_DEFAULT"
        for do, text, icon in (("RENAME", "Renommer ou déplacer…", "GREASEPENCIL"), ("DELETE", "Supprimer…", "TRASH")):
            b = l.operator("nemo_kit.palette_biblio", text=text, icon=icon)
            b.do, b.chemin = do, c


class AK_MT_palette_dossier(bpy.types.Menu):
    bl_label = "Dossier de palettes"

    def draw(self, context):
        l, c = self.layout, context.ak_pal_ici
        l.operator("nemo_kit.palette_prendre", text="Tout copier dans le projet", icon="IMPORT").dossier = c
        l.operator_context = "INVOKE_DEFAULT"
        for do, text, icon in (("NEW", "Nouveau dossier…", "NEWFOLDER"), ("RENAME_DIR", "Renommer le dossier…", "GREASEPENCIL"), ("DELETE_DIR", "Supprimer le dossier", "TRASH")):
            b = l.operator("nemo_kit.palette_biblio", text=text, icon=icon)
            b.do, b.chemin = do, c


class Pane(bench.Pane):
    bl_label = "Palette"

    def draw(self, context):
        l, wm = self.layout, context.window_manager
        palette.menage()
        r = l.row(align=True)
        r.prop_enum(wm, "ak_pal_lieu", "PROJET", icon="COLOR")
        r.prop_enum(wm, "ak_pal_lieu", "BIBLIO", icon="BOOKMARKS")
        if wm.ak_pal_lieu == "BIBLIO":
            self.biblio(l, wm)
        else:
            self.projet(l, context)

    def projet(self, l, context):
        q = palette.Pane()
        q.layout = l
        q.draw(context)
        P, now = palette.every(), palette.current()
        if len(P) < 2 and not any(p.dossier for p in P):
            return
        l.separator(type="LINE")
        c = l.column(align=True)
        dessine(c, arbre([(p.dossier, i, p, p == now) for i, p in enumerate(P)]), "PROJET", _ligne_projet, True)

    def biblio(self, l, wm):
        p, P = palette.current(), biblio.tout()
        l.operator_context = "INVOKE_DEFAULT"
        r = l.row(align=True)
        if p and len(p.swatches):
            r.operator("nemo_kit.palette_garder", text=bpy.app.translations.pgettext_iface("Garder « {0} »…").format(p.name), icon="ADD", translate=False)
        else:
            r.operator("nemo_kit.palette_garder", text="Garder dans la bibliothèque…", icon="ADD")
        r.operator("nemo_kit.palette_open", text="", icon="IMPORT").garder = True
        r.operator("nemo_kit.palette_biblio", text="", icon="NEWFOLDER").do = "NEW"
        r.operator("nemo_kit.palette_biblio", text="", icon="FILE_FOLDER").do = "OPEN"
        t = wm.ak_pal_cherche.strip().casefold() if len(P) > 5 else ""
        if len(P) > 5:
            l.prop(wm, "ak_pal_cherche", text="", icon="VIEWZOOM", placeholder="Chercher")
        if not P and not biblio.dossiers():
            c = l.column(align=True)
            c.active = False
            for x in ("Une palette gardée ici se retrouve", "dans tous les projets, d'un clic."):
                c.label(text=x)
            return
        L = [d for d in P if t in f"{d['dossier']}/{d['nom']} {' '.join(n for n, _c in d['teintes'])}".casefold()]
        c = l.column(align=True)
        c.operator_context = "EXEC_DEFAULT"
        dessine(c, arbre([(d["dossier"], d) for d in L], () if t else biblio.dossiers()), "BIBLIO", _ligne_biblio, len(P) <= PEU, tous=bool(t))
        if not L and t:
            c.label(text="Aucune palette à ce nom", icon="INFO")


FIND = [("Bibliothèque de palettes", "Palette, nuancier, swatches, color library, charte, couleurs communes", "nemo_kit.palette_lieu", {}, 0)]


class AK_OT_palette_lieu(bpy.types.Operator):
    "Ouvrir la bibliothèque de palettes, commune à tous les projets"
    bl_idname = "nemo_kit.palette_lieu"
    bl_label = "Bibliothèque de palettes"
    bl_options = {"INTERNAL"}

    def execute(self, context):
        context.window_manager.ak_pal_lieu = "BIBLIO"
        return bpy.ops.nemo_kit.tool_show(name="palette")


classes = (AK_MT_palettes, AK_MT_palette_biblio, AK_MT_palette_dossier, AK_OT_palette_lieu)


def register():
    for c in classes:
        bpy.utils.register_class(c)
    W = bpy.types.WindowManager
    W.ak_pal_lieu = EnumProperty(name="Palettes", items=[("PROJET", "Projet", "Les palettes enregistrées dans ce projet"), ("BIBLIO", "Bibliothèque", "Les palettes communes à tous les projets")], options={"SKIP_SAVE"})
    W.ak_pal_cherche = StringProperty(name="Chercher", description="Un nom de palette, de dossier ou de teinte", options={"SKIP_SAVE", "TEXTEDIT_UPDATE"})


def unregister():
    W = bpy.types.WindowManager
    del W.ak_pal_lieu, W.ak_pal_cherche
    for c in reversed(classes):
        bpy.utils.unregister_class(c)
