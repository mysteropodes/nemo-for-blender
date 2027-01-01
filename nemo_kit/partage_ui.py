"""Le panneau « À plusieurs » : ouvrir le projet aux autres, copier une invitation, rejoindre, voir qui est là et le suivre. Rien ne part sur le réseau avant qu'on ait cliqué."""
import bpy
from bpy.props import EnumProperty, IntProperty, StringProperty
from . import decor_marques, partage_code, partage_entree, partage_messages, ronds_personnes, partage_session as PS, remarques_ui
from .reperes import partout

VOLETS = []                                             # ce que d'autres fichiers ajoutent sous la liste des personnes : (place, contexte, session)
ROLES = {"modifier": "Peut modifier", "commenter": "Peut commenter"}


def _hors_ligne(op):
    if bpy.app.online_access:
        return False
    op.report({"ERROR"}, "Autorisez d'abord l'accès en ligne : Préférences de Blender, Système, Réseau")
    return True


def _nom():
    p = remarques_ui.prefs()
    return p.partage_nom.strip() if p else ""


class AK_OT_partage(bpy.types.Operator):
    """Travailler à plusieurs sur ce projet"""
    bl_idname = "nemo_kit.partage"
    bl_label = "Travailler à plusieurs"
    do: EnumProperty(items=[("OUVRE", "Partager", ""), ("MODIFIER", "Modifier", ""), ("COMMENTER", "Commenter", ""), ("ARRETE", "Arrêter", ""), ("SUIT", "Suivre", ""), ("RENVOIE", "Renvoyer", ""), ("ACCEPTE", "Laisser entrer", ""), ("REFUSE", "Refuser", "")], options={"HIDDEN", "SKIP_SAVE"})
    qui: IntProperty(options={"HIDDEN", "SKIP_SAVE"})

    @classmethod
    def description(cls, _context, p):
        return {"OUVRE": "Ouvre ce projet aux personnes que vous invitez. Vos machines se parlent directement, tout est chiffré", "MODIFIER": "Copie l'invitation qui permet de tout modifier. À n'envoyer qu'à une personne de confiance",
                "COMMENTER": "Copie l'invitation qui permet de voir et de commenter, sans rien changer", "ARRETE": "Arrête le partage. Le projet reste ouvert, tel qu'il est", "SUIT": "Voir la compo et l'image que regarde cette personne",
                "RENVOIE": "Fait sortir cette personne. Son invitation ne marche plus ; ceux qui sont déjà là restent",
                "ACCEPTE": "Demandez d'abord son numéro à cette personne, par téléphone ou par message : il doit être le même", "REFUSE": "Cette personne n'entre pas, et l'invitation qu'elle a utilisée ne marche plus"}[p.do]

    def execute(self, context):
        s = PS.ouverte()
        if self.do == "OUVRE":
            if _hors_ligne(self) or s is not None:
                return {"CANCELLED"}
            try:
                PS.partage(_nom() or "Moi")
            except (OSError, ValueError) as e:
                self.report({"ERROR"}, str(e))
                return {"CANCELLED"}
        elif s is None:
            return {"CANCELLED"}
        elif self.do in {"MODIFIER", "COMMENTER"}:
            context.window_manager.clipboard = s.codes[self.do.lower()]
            self.report({"INFO"}, "Invitation copiée : envoyez-la par un message privé")
        elif self.do == "ARRETE":
            PS.arrete("Le partage est fini. Le projet reste ouvert chez vous.")
        elif self.do == "SUIT":
            s.suit = None if s.suit == self.qui else self.qui
            partage_messages.suivre(s)
        elif self.do == "ACCEPTE":
            partage_entree.accepte(s, self.qui)
        elif self.do == "REFUSE":
            partage_entree.refuse(s, self.qui)
        elif s.hote:
            s.renvoie(self.qui)
            self.report({"INFO"}, "Son invitation ne marche plus. Pour inviter quelqu'un d'autre, copiez-en une nouvelle")
        return {"FINISHED"}


class AK_OT_partage_rejoint(bpy.types.Operator):
    """Rejoindre un projet avec l'invitation reçue. Il s'ouvre à la place de celui-ci"""
    bl_idname = "nemo_kit.partage_rejoint"
    bl_label = "Rejoindre un projet"
    code: StringProperty(name="Invitation", options={"SKIP_SAVE"}, description="Le code qui commence par NEMO, tel qu'on vous l'a envoyé")

    @classmethod
    def poll(cls, _context):
        return PS.ouverte() is None

    def invoke(self, context, _event):
        t = context.window_manager.clipboard
        self.code = t.strip() if partage_code.TETE + "-" in t[:4000] else ""
        return context.window_manager.invoke_props_dialog(self, width=420, title="Rejoindre un projet", confirm_text="Rejoindre")

    def draw(self, _context):
        l = self.layout
        l.prop(self, "code")
        p = remarques_ui.prefs()
        if p:
            l.prop(p, "partage_nom")
        c = l.column(align=True)
        c.active = False
        c.label(text="N'ouvrez que l'invitation d'une personne que vous connaissez.", icon="INFO")
        c.label(text="Son projet va s'ouvrir ici.", icon="BLANK1")
        if bpy.data.is_dirty:
            c.label(text="Enregistrez d'abord votre projet : celui de l'autre va prendre sa place.", icon="ERROR")

    def execute(self, _context):
        if _hors_ligne(self):
            return {"CANCELLED"}
        if bpy.data.is_dirty:
            self.report({"ERROR"}, "Enregistrez d'abord votre projet : celui de l'autre va prendre sa place")
            return {"CANCELLED"}
        try:
            PS.entre(_nom() or "Invité", self.code)
        except partage_code.Illisible as e:
            self.report({"ERROR"}, str(e))
            return {"CANCELLED"}
        return {"FINISHED"}


def dessine(l, context):
    """Le volet, une fois l'option allumée (partage_option.py)"""
    s, p = PS.ouverte(), remarques_ui.prefs()
    if s is None:
        c = l.column()
        if p:
            c.prop(p, "partage_nom")
        c = l.column(align=True)
        c.scale_y = 1.3
        c.operator("nemo_kit.partage", text="Partager ce projet", icon="COMMUNITY").do = "OUVRE"
        c.operator("nemo_kit.partage_rejoint", text="Rejoindre avec une invitation…", icon="IMPORT")
        if PS.dernier[0]:
            remarques_ui.lignes(l.box(), context, bpy.app.translations.pgettext_iface(PS.dernier[0]))
        return
    if s.hote:
        c = l.column(align=True)
        c.label(text="Copier une invitation")
        c.operator("nemo_kit.partage", text="Pour modifier", icon="COPYDOWN").do = "MODIFIER"
        c.operator("nemo_kit.partage", text="Pour commenter", icon="COPYDOWN").do = "COMMENTER"
        c = l.column(align=True)
        c.active = False
        if s.box == "ouverte":
            c.label(text="Joignable par Internet", icon="WORLD")
        elif s.box == "dite":
            c.label(text="Même réseau seulement, ou IPv6 : la box", icon="INFO")
            c.label(text="n'a pas ouvert de passage")
    _attendent(l, s)
    _personnes(l, s)
    for f in VOLETS:
        f(l, context, s)
    if s.dit:
        l.label(text=s.dit)
    n = len(s.manque) + (s.cours is not None)
    if n:
        l.label(text=f"{n} fichier{'s' * (n > 1)} à recevoir", icon="SORTTIME")
    if s.medias.trop:
        l.label(text=f"Fichiers qui ne viendront pas : {len(s.medias.trop)}", icon="ERROR")
    if decor_marques.MARQUE in context.scene:
        l.label(text="Scène 3D : ses changements restent chez vous", icon="INFO")
    l.operator("nemo_kit.partage", text="Arrêter le partage" if s.hote else "Quitter le partage", icon="X").do = "ARRETE"


def _attendent(l, s):
    """Ceux qui frappent. Le numéro se compare avec le leur, par un autre moyen que ce partage"""
    for n, q in sorted(s.attendent.items()):
        b = l.box()
        r = b.row()
        r.alert = True
        r.label(text=f"« {q['nom']} » veut entrer", icon="USER")
        b.label(text=f"{bpy.app.translations.pgettext_iface(ROLES[q['role']])} · n° {q['numero']}", translate=False)
        b.label(text="Voit-elle le même numéro ? Demandez-lui.")
        r = b.row(align=True)
        for do, t, i in (("ACCEPTE", "Laisser entrer", "CHECKMARK"), ("REFUSE", "Refuser", "X")):
            o = r.operator("nemo_kit.partage", text=t, icon=i)
            o.do, o.qui = do, n


def _personnes(l, s):
    for n, g in sorted(s.gens.items()):
        r = l.box().row(align=True)
        r.label(text=g["nom"] + (" (vous)" if n == s.moi else ""), icon="USER", translate=False)
        d = r.row(align=True)
        d.alignment = "RIGHT"
        d.label(text=ROLES.get(g["role"], ""))
        if n == s.moi:
            continue
        o = d.operator("nemo_kit.partage", text="", icon="HIDE_OFF", depress=s.suit == n)
        o.do, o.qui = "SUIT", n
        if s.hote:
            o = d.operator("nemo_kit.partage", text="", icon="X", emboss=False)
            o.do, o.qui = "RENVOIE", n


def _redessine():
    s = PS.ouverte()
    if s is not None and s.moi in s.gens:
        remarques_ui.MOI["teinte"] = s.gens[s.moi]["teinte"]
    ronds_personnes.suit(s)
    remarques_ui.MOI["commente"] = s.gens.get(s.moi, {}).get("nom", s.nom) if s is not None and s.role == "commenter" else ""
    if bpy.context.window_manager.windows:
        for a in partout(bpy.context):
            if a.type in {"NLA_EDITOR", "VIEW_3D"}:
                a.tag_redraw()


def _ronds():
    """Une arrivée ou un départ ne passe pas toujours par _redessine : les ronds se vérifient aussi au rythme du partage"""
    ronds_personnes.suit(PS.ouverte())


classes = (AK_OT_partage, AK_OT_partage_rejoint)


def register():
    for c in classes:
        bpy.utils.register_class(c)
    PS.VOIR.append(_redessine)
    partage_messages.REGARDE.append(_ronds)


def unregister():
    PS.arrete()
    PS.VOIR.remove(_redessine)
    partage_messages.REGARDE.remove(_ronds)
    ronds_personnes.suit(None)
    for c in reversed(classes):
        bpy.utils.unregister_class(c)
