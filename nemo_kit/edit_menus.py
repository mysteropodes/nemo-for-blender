"""Les menus du clic droit et l'en-tête du mode Edit"""
import bpy
from . import edit_commandes as K, edit_faire as F, edit_mode as M, edit_outils as O, edit_raccourcis as R, edit_range as er, edit_sons as N, edit_sons_main, edit_sous, edit_souris, keybar, projet_lu as P, reperes
from .edit_film import POSE
from .edit_plan import TRANS, trouve
from .machine import words

ICONES = {"COMP": "RENDER_ANIMATION", "SCENE": "SCENE_DATA", "MOVIE": "FILE_MOVIE", "SEQUENCE": "RENDERLAYERS", "IMAGE": "IMAGE_DATA", "SOUND": "SOUND"}


def _un():
    return M.sel[0] if len(M.sel) == 1 else ("",)


# ---------------------------------------------------------------- choisir dans un menu
class AK_OT_edit_choix(bpy.types.Operator):
    "Appliquer à ce qui est choisi"
    bl_idname = "nemo_kit.edit_choix"
    bl_label = "Edit"
    bl_options = {"INTERNAL"}
    do: bpy.props.StringProperty()
    v: bpy.props.StringProperty(options={"SKIP_SAVE"})

    def execute(self, context):
        d, q, (x, y) = er.lis(), _un(), M.vue.plan(*M.E.get("clic", (0, 0)))
        o = trouve(d, q[0]) if q[0] not in {"", "clip"} else None
        if self.do in {"genre", "duree"}:
            self.passe(o, q)
        elif self.do == "montage":
            F.montage(x, y)
            F.fini("Nouveau montage")
        elif self.do == "note":
            i = F.note(x, y)
            F.fini("Note")
            bpy.ops.nemo_kit.edit_nomme("INVOKE_DEFAULT", quoi=i)
        elif self.do == "carte":
            e = P.find(self.v)
            if e:
                M.sel[:] = [(er.carte(e.ids[0], x, y)["id"],)]
                F.fini("Ajouter un élément")
        elif self.do == "place":
            s = bpy.data.scenes.get(self.v)
            if s:
                M.sel[:] = [(er.montage(s, x, y)["id"],)]
                F.fini("Ajouter un montage")
        elif self.do == "compo" and o:
            F.fait_compo(o, not o["compo"])
        elif self.do == "muet" and o:
            o["muet"] = int(not o.get("muet"))
            F.fini("Son du film")
        elif self.do == "motion":
            M.dans_motion(context, M.scene_de(q[1] if q[0] == "clip" else q[0]))
        return {"FINISHED"}

    def passe(self, l, q):
        """Le genre ou la durée d'une transition"""
        if q[0] == "clip":
            from .edit_fondu import lit
            c = M.montage(q[1]).clip(q[2])
            t = lit(c) or ("fondu", 1.0)
            F.transition({"m": q[1], "coupe": q[2]}, *((self.v, t[1]) if self.do == "genre" else (t[0], float(self.v))))
        elif l:
            l["k" if self.do == "genre" else "d"] = self.v if self.do == "genre" else float(self.v)
        F.fini("Transition")


def _choix(l, texte, do, v="", icone="NONE", **k):
    q = l.operator("nemo_kit.edit_choix", text=texte, icon=icone, **k)
    q.do, q.v = do, v


class AK_MT_edit_transition(bpy.types.Menu):
    bl_label = "Transition"

    def draw(self, _context):
        l, q, g, d = self.layout, _un(), "coupe", 1.0
        if q[0] == "clip":
            c = M.montage(q[1]).clip(q[2])
            g, d = (str(c.passage["g"]), float(c.passage["d"])) if c and c.passage else (g, d)
        elif q[0]:
            o = trouve(er.lis(), q[0])
            g, d = o["k"], o["d"]
        for k, n in TRANS.items():
            _choix(l, n, "genre", k, "RADIOBUT_ON" if k == g else "RADIOBUT_OFF")
        if g != "coupe":
            l.separator()
            for v in (.25, .5, 1.0, 1.5, 2.0, 3.0):
                _choix(l, f"{v:g} s".replace(".", ","), "duree", str(v), "RADIOBUT_ON" if abs(v - d) < .01 else "RADIOBUT_OFF")


class AK_MT_edit_vide(bpy.types.Menu):
    bl_label = "Ajouter"

    def draw(self, _context):
        l = self.layout
        l.operator_context = "INVOKE_DEFAULT"
        _choix(l, "Nouveau montage", "montage", icone="SEQUENCE")
        _choix(l, "Note", "note", icone="TEXT")
        l.separator()
        l.operator("nemo_kit.edit_importe", text="Importer un son, une image, une vidéo…", icon="IMPORT")
        la = {c for c in (er.cible(o["id"]) for n in ("edits", "cartes", "zones") for o in er.lis()[n]) if c}
        L = [x for x in P.comps() + P.media() if x.ids and not any(i in la for i in x.ids) and not reperes.backstage(x.ids[0])]
        if L:
            l.separator()
            l.label(text="Déjà dans le projet")
        for x in L[:25]:
            _choix(l, x.name, "place" if x.kind == "COMP" else "carte", x.ids[0].name if x.kind == "COMP" else x.key, ICONES.get(x.kind, "NONE"), translate=False)


class AK_MT_edit_plan(bpy.types.Menu):
    bl_label = "Retoucher"

    def draw(self, _context):
        l = self.layout
        l.operator_context = "INVOKE_DEFAULT"
        for q in (("Retirer ce qui est avant la tête de lecture", "ROGNE_A"), ("Retirer ce qui est après la tête de lecture", "ROGNE_B"), None, ("Vitesse…", "VITESSE"), ("Figer l'image à partir d'ici", "FIGE"), ("Recoller au morceau suivant", "RECOLLE"), None,
                  ("Copier", "COPIE"), ("Couper et garder", "COUPE"), ("Coller à la tête de lecture", "COLLE"), None, ("Refermer tous les trous de la piste", "REFERME")):
            if q:
                l.operator("nemo_kit.edit_fait", text=q[0]).do = q[1]
            else:
                l.separator()


class AK_MT_edit_element(bpy.types.Menu):
    bl_label = "Edit"

    def draw(self, _context):
        l, q = self.layout, _un()
        l.operator_context = "INVOKE_DEFAULT"
        f = lambda t, do, i="NONE", n="": [setattr(o, k, v) for o in [l.operator("nemo_kit.edit_fait", text=t, icon=i)] for k, v in (("do", do), ("i", n))]
        if q[0] == "clip" or any(s[0] == "clip" for s in M.sel):
            f("Couper à la tête de lecture", "COUPER", "SEQ_SPLITVIEW")
            if O.grand():
                l.menu("AK_MT_edit_plan")
            c = M.montage(q[1]).clip(q[2]) if q[0] == "clip" else None
            if c and POSE not in c.k:
                l.menu("AK_MT_edit_transition")
            if c:
                _choix(l, "Montrer dans Motion", "motion", icone="KEYFRAME")
            l.separator()
            f("Supprimer", "RETIRER", "TRASH")
            f("Supprimer et refermer le trou", "REFERMER")
            return
        o = trouve(er.lis(), q[0]) if q[0] else None
        if o:
            self.un(l, q[0], o, f)
        if any(s[0][0] in "ekn" for s in M.sel):
            f("Enfermer dans une zone", "ENGLOBER", "SELECT_SET")
        l.separator()
        f("Retirer du plan" if o is None or o["id"][0] in "ek" else "Supprimer", "RETIRER", "TRASH")

    def un(self, l, i, o, f):
        """Ce qui n'a de sens que pour un seul élément"""
        g = i[0]
        if g == "l":
            l.menu("AK_MT_edit_transition")
        if g == "e" or g == "z" and o["compo"]:
            f("Ouvrir en grand", "ENTRER", "FULLSCREEN_ENTER", i)
        if g in "ez":
            l.operator("nemo_kit.edit_nomme", text="Renommer…", icon="GREASEPENCIL").quoi = i
        if g == "n":
            l.operator("nemo_kit.edit_nomme", text="Écrire…", icon="GREASEPENCIL").quoi = i
        if g in "ez" and M.scene_de(i):
            _choix(l, "Montrer dans Motion", "motion", icone="KEYFRAME")
        if g == "z":
            _choix(l, "Cette zone fait une compo", "compo", icone="CHECKBOX_HLT" if o["compo"] else "CHECKBOX_DEHLT")
            f("Ranger ce qu'elle contient", "RANGER", "GRID")
        if g == "k" and isinstance(er.cible(i), bpy.types.Sound):
            _choix(l, "Joue sous le film de sa zone", "muet", icone="CHECKBOX_DEHLT" if o.get("muet") else "CHECKBOX_HLT")


class AK_OT_edit_menu(bpy.types.Operator):
    "Le menu de ce qui est sous la souris"
    bl_idname = "nemo_kit.edit_menu"
    bl_label = "Menu"
    bl_options = {"INTERNAL"}

    @classmethod
    def poll(cls, context):
        return M.ici(context.area)

    def invoke(self, context, event):
        x, y = M.E["clic"] = edit_souris.pos(context, event)
        if edit_sons_main.menu(x, y):
            return {"FINISHED"}
        q = edit_sous.sous(er.mesure(), x, y)
        if q[0] == "vide":
            bpy.ops.wm.call_menu(name="AK_MT_edit_vide")
            return {"FINISHED"}
        cle = ("clip", q[1], q[2]) if q[0] == "clip" else (q[1],) if len(q) > 1 else None
        if cle is None or M.vue.ouvert and q[0] != "clip":
            return {"FINISHED"}
        if cle not in M.sel:
            M.sel[:] = [cle]
        M.redessine()
        bpy.ops.wm.call_menu(name="AK_MT_edit_element")
        return {"FINISHED"}


class AK_PT_edit_touches(bpy.types.Panel):
    "Les outils et les touches du montage"
    bl_label = "Touches du montage"
    bl_space_type, bl_region_type = "NODE_EDITOR", "HEADER"
    bl_options = {"INSTANCED"}
    bl_ui_units_x = 24

    def draw(self, _context):
        for k, n, i in O.GRAND:
            self.ligne(k, n, i)
        self.layout.separator()
        for k, n in R.LISTE:
            self.ligne(k, n)

    def ligne(self, k, n, i="BLANK1"):
        s = self.layout.split(factor=.26)
        s.label(text=words(k), icon=i)
        s.label(text=n)


# ---------------------------------------------------------------- l'en-tête
def tete(self, context):
    l, s, v = self.layout, context.scene, M.vue
    r = l.row(align=True)
    grand = v.ouvert and M.scene_de(v.ouvert)
    r.operator("nemo_kit.edit_fait", text="Bac à sable", depress=not grand).do = "SORTIR"
    if grand:
        p = er.mesure()
        z = p.zone_de(trouve(p.d, v.ouvert), True) if v.ouvert[0] == "e" else None
        if z and M.scene_de(z["id"]):
            q = r.operator("nemo_kit.edit_fait", text=z["n"], translate=False)
            q.do, q.i = "ENTRER", z["id"]
        r.operator("nemo_kit.edit_fait", text=grand.name, translate=False, depress=True).do = "V"
    r = l.row()
    r.ui_units_x = 4.4
    r.prop(s, "ak_timecode", text="")
    keybar.play(l, context)
    r = l.row(align=True)
    for k, n, i in (O.GRAND if grand else K.OUTILS):
        on = M.E["outil"] == k
        r.operator("nemo_kit.edit_fait", text=n.split(" : ")[0] if on and grand else "", icon=i, depress=on).do = k
    r = l.row(align=True)
    r.operator("nemo_kit.edit_fait", text="", icon="SNAP_ON" if M.E["aimant"] else "SNAP_OFF", depress=M.E["aimant"]).do = "AIMANT"
    if not grand:
        r.operator("nemo_kit.edit_fait", text="", icon="GRID").do = "RANGER"
    if grand:
        l.popover("AK_PT_edit_touches", text="", icon="QUESTION")
    l.operator("nemo_kit.edit_fait", text="Sons", icon="PLAY_SOUND", depress=N.P["ouvert"]).do = "SONS"
    l.separator_spacer()
    if grand and v.ouvert[0] == "e":
        l.operator("nemo_kit.edit_fait", text="Piocher dans le plan").do = "PIOCHER"
    if any(z["compo"] for z in er.lis()["zones"]):
        l.operator("nemo_kit.edit_fait", text="Voir le film", icon="HIDE_OFF" if s.get(er.FILM) else "HIDE_ON", depress=bool(s.get(er.FILM))).do = "FILM"
    r = l.row(align=True)
    for do, i in (("MOINS", "REMOVE"), ("PLUS", "ADD"), ("TOUT", "FULLSCREEN_ENTER")):
        r.operator("nemo_kit.edit_fait", text="", icon=i).do = do


CLS = (AK_OT_edit_choix, AK_MT_edit_transition, AK_MT_edit_vide, AK_MT_edit_plan, AK_MT_edit_element, AK_PT_edit_touches, AK_OT_edit_menu)


def register():
    for c in CLS:
        bpy.utils.register_class(c)


def unregister():
    for c in reversed(CLS):
        bpy.utils.unregister_class(c)
