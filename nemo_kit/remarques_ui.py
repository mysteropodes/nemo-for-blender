"""Commenter une image : le panneau « Commentaires », poser une remarque sur l'image, y dessiner, répondre, cocher ce qui est fait"""
import textwrap
from datetime import datetime, timezone
import bpy
from bpy.props import BoolProperty, EnumProperty, FloatProperty, StringProperty
from . import docking, preferences, remarques, remarques_compo as rc, remarques_vue as vue
from .reperes import T, in_comp, partout

TEINTES = (("E5484D", "Rouge", "COLORSET_01_VEC"), ("F2C230", "Jaune", "COLORSET_09_VEC"), ("2FA36B", "Vert", "COLORSET_03_VEC"), ("3F6BF5", "Bleu", "COLORSET_04_VEC"), ("FFFFFF", "Blanc", "COLORSET_13_VEC"))
MOI = {"teinte": "3F6BF5"}                              # la couleur de mes pastilles ; un partage la change


def prefs():
    a = bpy.context.preferences.addons.get(__package__)
    return a.preferences if a else None


def nom():
    p = prefs()
    return MOI.get("commente") or (p.partage_nom.strip() if p else "") or "Moi"


def quand(date):
    """« 14:32 », « hier 14:32 » ou « 24/12 14:32 », à l'heure d'ici"""
    try:
        d = datetime.strptime(date, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc).astimezone()
    except ValueError:
        return ""
    j = (datetime.now().date() - d.date()).days
    return d.strftime("%H:%M") if j == 0 else "hier " + d.strftime("%H:%M") if j == 1 else d.strftime("%d/%m %H:%M")


def va(context, r):
    """Choisit un commentaire et va à son image"""
    s = context.scene
    vue.choisi[0] = r["id"]
    if r["image"] is not None and s.frame_current != r["image"]:
        s.frame_set(r["image"])
        T().refresh_visibility(s)
    rc.redessine()


def _garde(s, r):
    """Range un commentaire, et en fait une étape de l'historique : Annuler s'arrête là, sans défaire le dernier geste fait sur un calque. Le commentaire, lui, reste (remarques_compo.py)"""
    rc.pose(s, r)
    bpy.ops.ed.undo_push(message="Commentaire")


class AK_OT_remarque(bpy.types.Operator):
    """Commenter l'image affichée : un clic pose la remarque à cet endroit, un trait dessine par-dessus. Entrée pour écrire, Échap pour laisser"""
    bl_idname = "nemo_kit.remarque"
    bl_label = "Commenter l'image"

    @classmethod
    def poll(cls, context):
        return in_comp(context.scene) and context.mode == "OBJECT"

    def invoke(self, context, _event):
        if any(m.bl_idname == "NEMO_KIT_OT_remarque" for w in context.window_manager.windows for m in w.modal_operators):
            return {"CANCELLED"}                        # déjà en main
        a = next((a for a in partout(context) if a.type == "VIEW_3D" and a.spaces.active.region_3d.view_perspective == "CAMERA"), None)
        if a is None:
            self.report({"WARNING"}, "Ouvre la compo pour y commenter une image")
            return {"CANCELLED"}
        self.a, self.r, self.tient = a, next(r for r in a.regions if r.type == "WINDOW"), False
        if context.screen.is_animation_playing:
            bpy.ops.screen.animation_cancel(restore_frame=False)
        self.image, wm = context.scene.frame_current, context.window_manager
        wm.ak_remarques_vues, vue.choisi[0] = True, None
        vue.essai.update(traits=[], place=None, teinte=wm.ak_remarque_teinte)
        context.workspace.status_text_set("Clique pour poser la remarque, ou dessine sur l'image   ·   Entrée : écrire   ·   Retour arrière : enlever le dernier trait   ·   Échap : laisser")
        context.window.cursor_modal_set("PAINT_BRUSH")
        wm.modal_handler_add(self)
        return {"RUNNING_MODAL"}

    def _uv(self, event):
        k = vue.Cadre(bpy.context, self.r, self.a.spaces.active.region_3d)
        return k.image(event.mouse_x - self.r.x, event.mouse_y - self.r.y) if k.bon else None

    def modal(self, context, event):
        E, wm = vue.essai, context.window_manager
        dedans = self.r.x <= event.mouse_x < self.r.x + self.r.width and self.r.y <= event.mouse_y < self.r.y + self.r.height
        if event.type in {"ESC", "RIGHTMOUSE"} and event.value == "PRESS":
            return self._fin(context, False)
        if event.type in {"RET", "NUMPAD_ENTER"} and event.value == "PRESS":
            return self._fin(context, True)
        if event.type == "BACK_SPACE" and event.value == "PRESS" and E["traits"]:
            E["traits"].pop()
        elif event.type == "LEFTMOUSE" and event.value == "PRESS":
            if not dedans:
                return {"PASS_THROUGH"}
            q = self._uv(event)
            if q:
                self.tient = True
                E["traits"].append({"teinte": wm.ak_remarque_teinte, "epais": wm.ak_remarque_epais / 1000, "points": [*q]})
        elif event.type == "MOUSEMOVE" and self.tient:
            q, P = self._uv(event), E["traits"][-1]["points"]
            if q and len(P) < remarques.POINTS * 2 and max(abs(q[0] - P[-2]), abs(q[1] - P[-1])) > .0015:
                P += q
        elif event.type == "LEFTMOUSE" and event.value == "RELEASE" and self.tient:
            self.tient, P = False, E["traits"][-1]["points"]
            if max(P[::2]) - min(P[::2]) < .004 and max(P[1::2]) - min(P[1::2]) < .004:         # un clic, pas un trait
                E["traits"].pop()
                E["place"] = P[:2]
                if not E["traits"]:
                    return self._fin(context, True)
        elif event.type in {"WHEELUPMOUSE", "WHEELDOWNMOUSE", "MIDDLEMOUSE", "TRACKPADPAN", "TRACKPADZOOM", "MOUSEMOVE", "TIMER"} or not dedans:
            return {"PASS_THROUGH"}
        self.a.tag_redraw()
        return {"RUNNING_MODAL"}

    def _fin(self, context, garde):
        context.workspace.status_text_set(None)
        context.window.cursor_modal_restore()
        if garde and context.scene.frame_current != self.image:
            context.scene.frame_set(self.image)
        if garde:
            bpy.ops.nemo_kit.remarque_ecrit("INVOKE_DEFAULT")
        else:
            _efface_essai()
        self.a.tag_redraw()
        return {"FINISHED"} if garde else {"CANCELLED"}


def _efface_essai():
    vue.essai.update(traits=[], place=None)
    rc.redessine()


class AK_OT_remarque_ecrit(bpy.types.Operator):
    """Écrire un commentaire, une réponse, ou reprendre un texte"""
    bl_idname = "nemo_kit.remarque_ecrit"
    bl_label = "Écrire un commentaire"
    texte: StringProperty(name="Commentaire", options={"SKIP_SAVE"})
    qui: StringProperty(name="Votre nom", options={"SKIP_SAVE"}, description="Il est écrit à côté de vos commentaires")
    but: StringProperty(options={"HIDDEN", "SKIP_SAVE"})
    do: EnumProperty(items=[("NEUF", "Nouveau", ""), ("REPOND", "Répondre", ""), ("REPREND", "Reprendre", "")], options={"HIDDEN", "SKIP_SAVE"})

    @classmethod
    def poll(cls, context):
        return in_comp(context.scene)

    def invoke(self, context, _event):
        p = prefs()
        self.qui = p.partage_nom if p else ""
        self.demande = not self.qui
        if self.do == "REPREND":
            r = rc.trouve(context.scene, self.but)
            self.texte = r["texte"] if r else ""
        return context.window_manager.invoke_props_dialog(self, width=380, title={"NEUF": "Commentaire", "REPOND": "Répondre", "REPREND": "Reprendre le texte"}[self.do], confirm_text="Envoyer")

    def draw(self, _context):
        c = self.layout.column()
        c.activate_init = True
        c.prop(self, "texte", text="")
        if self.demande:
            self.layout.prop(self, "qui")

    def cancel(self, _context):
        _efface_essai()

    def execute(self, context):
        s, p, E = context.scene, prefs(), vue.essai
        if self.qui.strip() and p:
            p.partage_nom = self.qui.strip()
        t, r = self.texte.strip(), rc.trouve(s, self.but)
        if self.do == "NEUF":
            if not t and not E["traits"]:
                _efface_essai()
                return {"CANCELLED"}
            q = remarques.neuf(t, s.frame_current, nom(), "equipe", MOI["teinte"], E["place"], E["traits"])
            _garde(s, q)
            vue.choisi[0] = q["id"]
            context.window_manager.ak_remarques_vues = True
            _efface_essai()
        elif r is not None and t:
            _garde(s, remarques.repond(r, nom(), t) if self.do == "REPOND" else remarques.change(r, texte=t))
        return {"FINISHED"}


class AK_OT_remarque_fait(bpy.types.Operator):
    """Agir sur un commentaire"""
    bl_idname = "nemo_kit.remarque_fait"
    bl_label = "Commentaire"
    but: StringProperty(options={"HIDDEN", "SKIP_SAVE"})
    do: EnumProperty(items=[("FAIT", "Fait", "Cocher ce commentaire, ou le rouvrir"), ("VA", "Aller à l'image", "Aller à l'image de ce commentaire et montrer sa note"), ("EFFACE", "Effacer", "Effacer ce commentaire pour de bon"),
                            ("AVANT", "Précédent", "Aller au commentaire précédent"), ("APRES", "Suivant", "Aller au commentaire suivant")], options={"HIDDEN", "SKIP_SAVE"})

    @classmethod
    def description(cls, _context, p):
        return {"FAIT": "Cocher ce commentaire, ou le rouvrir", "VA": "Aller à l'image de ce commentaire et montrer sa note", "EFFACE": "Effacer ce commentaire pour de bon", "AVANT": "Aller au commentaire précédent", "APRES": "Aller au commentaire suivant"}[p.do]

    def invoke(self, context, event):
        if self.do != "EFFACE":
            return self.execute(context)
        return context.window_manager.invoke_props_dialog(self, width=340, title="Effacer ce commentaire ?", confirm_text="Effacer", cancel_default=True)

    def draw(self, _context):
        self.layout.label(text="C'est définitif : Édition › Annuler ne le rendra pas.", icon="ERROR")

    def execute(self, context):
        s = context.scene
        if self.do in {"AVANT", "APRES"}:
            L = [r for r in remarques.visibles(rc.de(s), False) if r["image"] is not None]
            f = s.frame_current
            q = [r for r in L if r["image"] < f][-1:] if self.do == "AVANT" else [r for r in L if r["image"] > f][:1]
            if q:
                va(context, q[0])
            return {"FINISHED"}
        r = rc.trouve(s, self.but)
        if r is None:
            return {"CANCELLED"}
        if self.do == "VA":
            va(context, r)
        else:
            _garde(s, remarques.change(r, fait=not r["fait"]) if self.do == "FAIT" else remarques.change(r, efface=True, texte="", traits=[]))
        return {"FINISHED"}


class AK_OT_remarque_clic(bpy.types.Operator):
    """Ouvrir le commentaire dont la pastille est sous la souris"""
    bl_idname = "nemo_kit.remarque_clic"
    bl_label = "Ouvrir ce commentaire"
    bl_options = {"INTERNAL"}

    @classmethod
    def poll(cls, context):
        return vue.montre() and in_comp(context.scene)

    def invoke(self, context, event):
        r = vue.touche(context, event.mouse_region_x, event.mouse_region_y)
        if r is None:
            return {"PASS_THROUGH"}
        va(context, r)
        docking.montre("AK_PT_commentaires")
        return {"FINISHED"}


class AK_OT_remarques_ouvre(bpy.types.Operator):
    """Montrer le panneau des commentaires"""
    bl_idname = "nemo_kit.remarques_ouvre"
    bl_label = "Commentaires"

    def execute(self, context):
        context.window_manager.ak_remarques_vues = True
        docking.montre("AK_PT_commentaires")
        return {"FINISHED"}


# ---------------------------------------------------------------- le panneau
def lignes(l, context, t, dedans=0):
    n = max(12, int(context.region.width / context.preferences.system.ui_scale / 6.4) - 9 - dedans)
    c = l.column(align=True)
    c.scale_y = .75
    for q in (x for b in t.split("\n") for x in textwrap.wrap(b, n) or [""]):
        c.label(text=q, translate=False)


def carte(l, context, n, r):
    """Un commentaire : qui, quand, quoi, et ses réponses quand il est choisi"""
    on, b = r["id"] == vue.choisi[0], l.box()
    haut = b.row(align=True)
    haut.active = not r["fait"]
    act = lambda w, do, texte="", **k: _donne(w.operator("nemo_kit.remarque_fait", text=texte, **k), r["id"], do)
    if r["source"] == "equipe":
        act(haut, "FAIT", icon="CHECKBOX_HLT" if r["fait"] else "CHECKBOX_DEHLT", emboss=False)
    elif r["fait"]:
        haut.label(text="", icon="CHECKMARK")
    act(haut, "VA", f"{n}   " + (f"Image {r['image']}" if r["image"] is not None else "Toute la compo"), emboss=on)
    if r["traits"]:
        haut.label(text="", icon="GREASEPENCIL")
    d = haut.row()
    d.alignment = "RIGHT"
    d.label(text=quand(r["date"]), translate=False)
    c = b.column(align=True)
    c.active = not r["fait"]
    c.label(text=r["auteur"] or "Sans nom", icon="USER", translate=False)
    if r["texte"]:
        lignes(c, context, r["texte"])
    if not on:
        if r["reponses"]:
            c.label(text=f"Réponses : {len(r['reponses'])}", icon="DOT")
        return
    for q in r["reponses"]:
        z = c.column(align=True)
        z.separator()
        z.label(text=f"{q['auteur']}   {quand(q['date'])}", icon="FILE_PARENT", translate=False)
        lignes(z, context, q["texte"], 3)
    if r["source"] == "equipe":                         # celui d'un serveur se relit là-bas : y répondre ici serait perdu
        bas = b.row(align=True)
        _donne(bas.operator("nemo_kit.remarque_ecrit", text="Répondre"), r["id"], "REPOND")
        if not MOI.get("commente") or r["auteur"] == MOI["commente"]:       # invité à commenter : il ne reprend que ses remarques
            _donne(bas.operator("nemo_kit.remarque_ecrit", text="", icon="GREASEPENCIL"), r["id"], "REPREND")
            act(bas, "EFFACE", icon="TRASH")


def _donne(o, i, do):
    o.but, o.do = i, do


class AK_PT_commentaires(bpy.types.Panel):
    bl_label = "Commentaires"
    bl_space_type, bl_region_type, bl_category = "NLA_EDITOR", "UI", "Commentaires"

    @classmethod
    def poll(cls, context):
        return docking.here(cls, context) and in_comp(context.scene)

    def draw(self, context):
        l, s, wm = self.layout, context.scene, context.window_manager
        r = l.row(align=True)
        r.scale_y = 1.3
        r.operator("nemo_kit.remarque", text="Commenter cette image", icon="GREASEPENCIL")
        r.prop(wm, "ak_remarques_vues", text="", icon="HIDE_OFF" if wm.ak_remarques_vues else "HIDE_ON")
        r = l.row(align=True)
        r.prop(wm, "ak_remarque_teinte", expand=True, icon_only=True)
        r.prop(wm, "ak_remarque_epais", text="Trait")
        L = vue.numeros(s)
        faits = sum(q["fait"] for _n, q in L)
        r = l.row(align=True)
        r.operator("nemo_kit.remarque_fait", text="", icon="TRIA_LEFT").do = "AVANT"
        r.operator("nemo_kit.remarque_fait", text="", icon="TRIA_RIGHT").do = "APRES"
        r.label(text=f"{len(L) - faits} à voir")
        if faits:
            r.prop(wm, "ak_remarques_faites", text=f"{faits} fait{'s' * (faits > 1)}", toggle=True)
        if not L:
            c = l.column(align=True)
            c.active = False
            c.label(text="Clique sur l'image pour poser une remarque,")
            c.label(text="ou dessine par-dessus.")
        for n, q in L[:300]:
            if not q["fait"] or wm.ak_remarques_faites or q["id"] == vue.choisi[0]:
                carte(l, context, n, q)


classes = (AK_OT_remarque, AK_OT_remarque_ecrit, AK_OT_remarque_fait, AK_OT_remarque_clic, AK_OT_remarques_ouvre, AK_PT_commentaires)
FIND = [("Commentaires", "Frame.io, notes, remarques, annotations, retours, review, comment", "nemo_kit.remarques_ouvre", {}, 0),
        ("Commenter l'image", "Annoter, dessiner une note, draw note, comment, pin, retour client", "nemo_kit.remarque", {}, 0)]
preferences.AK_Preferences.__annotations__["partage_nom"] = StringProperty(name="Votre nom", maxlen=40, update=lambda _s, _c: docking.redessine(), description="Écrit à côté de vos commentaires, et montré à ceux avec qui vous partagez un projet")


def _vues(_self, _context):
    rc.redessine()


def register():
    W = bpy.types.WindowManager
    W.ak_remarques_vues = BoolProperty(name="Montrer sur l'image", default=True, description="Les pastilles et les notes dessinées, sur l'image et dans la timeline. Elles ne sont jamais dans le rendu", update=_vues)
    W.ak_remarques_faites = BoolProperty(name="Montrer ce qui est fait", description="Garder dans la liste les commentaires cochés")
    W.ak_remarque_teinte = EnumProperty(name="Couleur du trait", items=[(k, n, n, i, j) for j, (k, n, i) in enumerate(TEINTES)])
    W.ak_remarque_epais = FloatProperty(name="Épaisseur du trait", default=5, min=1, max=40, precision=0, description="En millièmes de la hauteur de l'image")
    for c in classes:
        bpy.utils.register_class(c)


def unregister():
    for c in reversed(classes):
        bpy.utils.unregister_class(c)
    for n in ("ak_remarques_vues", "ak_remarques_faites", "ak_remarque_teinte", "ak_remarque_epais"):
        delattr(bpy.types.WindowManager, n)
