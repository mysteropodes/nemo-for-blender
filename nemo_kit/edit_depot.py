"""Lâcher dans le mode Edit : un élément du panneau Projet, un effet, un préréglage, ou des fichiers venus de l'ordinateur"""
import os
import bpy
from bpy.props import CollectionProperty, StringProperty
from . import edit_apercu, edit_faire as F, edit_mode as M, edit_raccourcis as R, edit_range as er, edit_sons, edit_souris, edit_sous as S, footage, formats, sous_souris


def zone(context, event):
    """(x, y) en points si la souris est sur le bac à sable, dans n'importe quelle fenêtre"""
    q = sous_souris.under(context, event.mouse_x, event.mouse_y)
    if q is None or not M.ici(q[1]) or q[2] is None or q[2].type != "WINDOW":
        return None
    return q[3] / M.u(), (q[2].height - q[4]) / M.u()


def tient(x, son=None, dessus=False):
    """Un geste qui porte ce média ou cette compo"""
    son = isinstance(x, bpy.types.Sound) if son is None else son
    return {"k": "projet", "bouge": True, "volante": True, "media": x, "son": son, "dur": er.duree(x), "nom": er.nom(x), "prise": 0, "dessus": dessus, "x0": 0, "y0": 0, "x": 0, "y": 0}


# ---------------------------------------------------------------- depuis le panneau Projet
def vise(context, event, L):
    """La souris est-elle au-dessus du plan avec ces éléments ? Montre alors où ils tomberaient"""
    q = zone(context, event)
    L = [x for x in L if x.ids and x.kind != "FOLDER"]
    if q is None or not L:
        if M.E["geste"] and M.E["geste"]["k"] == "projet":
            oublie()
        return False
    g = M.E["geste"]
    if g is None or g.get("media") != L[0].ids[0]:
        g = M.E["geste"] = tient(L[0].ids[0])
    g["x"], g["y"], g["pousse"] = *q, event.ctrl or event.oskey
    if event.alt and L[0].kind != "SCENE":              # Alt : l'élément prend la place du média de ce plan
        g["vers"] = S.vise_effet(er.mesure(), *q, False)
    else:
        g["vers"] = S.vise(er.mesure(), *q, g) if L[0].kind != "SCENE" else None
    M.redessine()
    return True


def calque(context, event):
    """Un effet au-dessus du plan → (l'objet du plan visé ou None,) ; None ailleurs que dans le mode Edit"""
    q = zone(context, event)
    if q is None:
        return None
    v = S.vise_effet(er.mesure(), *q, False)
    M.E["geste"] = {"k": "effet", "bouge": True, "nom": "", "vers": v, "x": q[0], "y": q[1]}
    M.redessine()
    return (M.montage(v["m"]).clip(v["sur"]).k if v else None,)


def essaie(o, kind):
    """La vue montre cet effet sur ce plan"""
    v = (M.E["geste"] or {}).get("vers") if o else None
    if v and v.get("sur") == o.name and kind:
        edit_apercu.effet(v["m"], o.name, kind)
    else:
        edit_apercu.retire()


def amene(o):
    """Lâché sur ce plan : sa compo s'ouvre dans la vue, sinon l'effet n'aurait pas où aller"""
    if M.on() and o.name not in bpy.context.view_layer.objects:
        i = next((e["id"] for e in er.lis()["edits"] if o.name in M.scene_de(e["id"]).objects), None)
        if i:
            M.montre(bpy.context, i)


def fini():
    """Le geste d'un effet s'arrête"""
    edit_apercu.retire()
    if M.E["geste"] and M.E["geste"]["k"] == "effet":
        oublie()


def oublie():
    M.E["geste"] = M.E["trait"] = None
    M.redessine()


def lache(context, event, L):
    """Pose ces éléments dans le montage visé, ou les étale dans le plan"""
    if not vise(context, event, L):
        return False
    g = M.E["geste"]
    x, y, v, pousse = g["x"], g["y"], g["vers"], g["pousse"]
    oublie()
    if v and v.get("sur"):
        R.remplace(v["m"], v["sur"], L[0].ids[0])
        return True
    etale([q.ids[0] for q in L if q.ids and q.kind != "FOLDER"], x, y, v, pousse)
    return True


def etale(L, x, y, v=None, pousse=False):
    """v : où va le premier dans un montage ; les suivants viennent à la file"""
    if v:
        for q in L:
            if er.genre(q) == "SCENE" or isinstance(q, bpy.types.Sound) != isinstance(L[0], bpy.types.Sound):
                continue
            v = {**v, "d": er.duree(q)}
            if F.poser(q, v, pousse) is None:
                break
            v = {**v, "s": v["s"] + v["d"], "neuve": False, "rang": v["rang"]}
        F.fini("Poser dans un montage")
        i = M.E["piocher"]
        if i and M.sel and M.sel[0][:2] == ("clip", i):
            M.entre(bpy.context, i)
    elif not M.vue.ouvert:
        X, Y = M.vue.plan(x, y)
        M.sel.clear()
        for n, q in enumerate(L):
            M.sel.append((er.carte(q, X + n % 5 * 175 - 60, Y + n // 5 * 130 - 30)["id"],))
        F.fini("Ajouter au plan")
    else:
        F.dis("Cet élément ne va pas sur ce montage.")


# ---------------------------------------------------------------- des fichiers de l'ordinateur
def lit(chemins):
    """Fait entrer ces fichiers dans le projet → [image ou son]"""
    out = []
    for p in chemins:
        if not os.path.isfile(p):
            continue
        fin = p.lower()
        if fin.endswith(tuple(footage.SND)):
            out.append(bpy.data.sounds.load(p, check_existing=True))
        elif not fin.endswith(formats.DOCS + formats.PLAYED):
            out.append(bpy.data.images.load(p, check_existing=True))
    return out


class AK_OT_edit_importe(bpy.types.Operator):
    "Faire entrer des fichiers dans le bac à sable. Les lâcher depuis leur dossier marche aussi"
    bl_idname = "nemo_kit.edit_importe"
    bl_label = "Importer dans le plan"
    bl_options = {"INTERNAL"}
    filepath: StringProperty(subtype="FILE_PATH", options={"SKIP_SAVE"})
    directory: StringProperty(subtype="DIR_PATH", options={"SKIP_SAVE"})
    files: CollectionProperty(type=bpy.types.OperatorFileListElement, options={"SKIP_SAVE"})

    def chemins(self):
        return [os.path.join(self.directory, f.name) for f in self.files if f.name] or ([self.filepath] if self.filepath else [])

    def invoke(self, context, event):
        if self.chemins():
            M.E["clic"] = edit_souris.pos(context, event)
            return self.execute(context)
        context.window_manager.fileselect_add(self)
        return {"RUNNING_MODAL"}

    def execute(self, context):
        if edit_sons.sous(*M.E.get("clic", (-1, -1))):      # lâchés sur le panneau des sons
            edit_sons.prend(self.chemins())
            return {"FINISHED"}
        try:
            L = lit(self.chemins())
        except RuntimeError as e:
            self.report({"WARNING"}, str(e))
            return {"CANCELLED"}
        if not L:
            self.report({"INFO"}, "Les documents à calques s'importent par le panneau Projet")
            return {"CANCELLED"}
        x, y = M.E.get("clic", (60, 60))
        etale(L, x, y, S.vise(er.mesure(), x, y, tient(L[0])))
        return {"FINISHED"}


class AK_FH_edit(bpy.types.FileHandler):
    bl_idname = "AK_FH_edit"
    bl_label = "Nemo Kit : dans le bac à sable"
    bl_import_operator = "nemo_kit.edit_importe"
    bl_file_extensions = ";".join(e for e in footage.ALL if e not in formats.DOCS + formats.PLAYED)

    @classmethod
    def poll_drop(cls, context):
        return M.ici(context.area)


CLS = (AK_OT_edit_importe, AK_FH_edit)


def register():
    for c in CLS:
        bpy.utils.register_class(c)


def unregister():
    for c in reversed(CLS):
        bpy.utils.unregister_class(c)
