"""Le volet Kitsu : se connecter à son serveur, ouvrir un plan en compo, envoyer une version, lire les retours. Éteint tant qu'on ne l'a pas demandé, dans les préférences ou par la recherche."""
import bpy
from bpy.props import BoolProperty, EnumProperty, StringProperty
from . import comp_ui, docking, kitsu_api, kitsu_plan as kp, kitsu_session as ks
from .reperes import in_comp

_garde = {}                                             # les listes montrées : Blender perd leurs textes si personne ne les tient
_tape = {}                                              # mail et mot de passe, le temps de la fenêtre : jamais dans une propriété enregistrée


def peut(cls, context):
    """Connecté, et rien en cours"""
    if ks.ouvert() and not ks.pris():
        return True
    cls.poll_message_set("Se connecter d'abord à Kitsu" if not ks.ouvert() else "Attendre la fin du travail en cours")
    return False


def relie(cls, context):
    if not peut(cls, context):
        return False
    if kp.lien(context.scene):
        return True
    cls.poll_message_set("Cette compo n'est pas reliée à un plan de Kitsu")
    return False


class AK_OT_kitsu_montre(bpy.types.Operator):
    "Montrer le volet Kitsu : ouvrir les plans de ton studio, envoyer des versions, lire les retours"
    bl_idname = "nemo_kit.kitsu_montre"
    bl_label = "Kitsu"

    def execute(self, context):
        ks.prefs().kitsu = True
        context.preferences.is_dirty = True
        ks.updates._redraw()
        bpy.app.timers.register(_devant, first_interval=.1)
        return {"FINISHED"}


def _devant():
    bpy.ops.nemo_kit.pane_show(name="Kitsu")


# ---------------------------------------------------------------- la session
class AK_OT_kitsu_entre(bpy.types.Operator):
    "Se connecter à Kitsu. Ton navigateur s'ouvre sur la page de ton serveur : Nemo Kit ne voit pas ton mot de passe, et la connexion s'oublie quand tu fermes Blender"
    bl_idname = "nemo_kit.kitsu_entre"
    bl_label = "Se connecter"
    bl_options = {"INTERNAL"}

    @classmethod
    def poll(cls, context):
        if not bpy.app.online_access:
            cls.poll_message_set("Autoriser d'abord l'accès en ligne : Préférences › Système")
            return False
        return not ks.pris()

    def invoke(self, context, event):
        try:
            clair = kitsu_api.claire(kitsu_api.adresse(ks.prefs().kitsu_serveur))
        except kitsu_api.Refus as e:
            ks.dit(rate=str(e))
            return {"CANCELLED"}
        if clair:
            return context.window_manager.invoke_confirm(self, event, title="Connexion non protégée", message="Cette adresse commence par http:// : quelqu'un sur le même réseau peut lire ce qui passe", confirm_text="Continuer quand même", icon="WARNING")
        return self.execute(context)

    def execute(self, context):
        try:
            ks.connecte(lambda u: bpy.ops.wm.url_open(url=u))
        except kitsu_api.Refus as e:
            ks.dit(rate=str(e))
        return {"FINISHED"}


class AK_OT_kitsu_mot(bpy.types.Operator):
    "Se connecter avec un mail et un mot de passe. Aucun des deux n'est gardé"
    bl_idname = "nemo_kit.kitsu_mot"
    bl_label = "Mail et mot de passe"
    bl_options = {"INTERNAL"}

    @classmethod
    def poll(cls, context):
        return bpy.app.online_access and not ks.pris()

    def invoke(self, context, event):
        _tape.clear()
        return context.window_manager.invoke_props_dialog(self, width=360, title="Se connecter à Kitsu", confirm_text="Se connecter")

    def draw(self, context):
        c, w = self.layout.column(), context.window_manager
        c.use_property_split, c.use_property_decorate = True, False
        for k in ("mail", "mot", "double"):
            c.prop(w, "ak_kitsu_" + k)
        q = self.layout.column()
        q.active = False
        q.label(text="Rien de tout ça n'est gardé.")

    def cancel(self, context):
        _tape.clear()

    def execute(self, context):
        d = dict(_tape)
        _tape.clear()
        try:
            ks.par_mot(d.get("mail", "").strip(), d.get("mot", ""), d.get("double", "").replace(" ", ""))
        except kitsu_api.Refus as e:
            ks.dit(rate=str(e))
        return {"FINISHED"}


class AK_OT_kitsu(bpy.types.Operator):
    bl_idname = "nemo_kit.kitsu"
    bl_label = "Kitsu"
    bl_options = {"INTERNAL"}
    do: EnumProperty(items=[(k, k, "") for k in ("RELIT", "SORT", "RENONCE", "DELIE", "PAGE")])

    @classmethod
    def description(cls, context, p):
        return {"RELIT": "Relire les projets et les plans", "SORT": "Se déconnecter de Kitsu", "RENONCE": "Ne plus attendre le navigateur", "DELIE": "Cette compo ne sera plus reliée au plan. Rien ne change dans Kitsu",
                "PAGE": "Voir la tâche sur la page de Kitsu"}[p.do]

    def execute(self, context):
        l = kp.lien(context.scene)
        if self.do == "RELIT" and ks.ouvert():
            ks.relit()
        elif self.do == "SORT":
            ks.sort()
        elif self.do == "RENONCE":
            ks.renonce()
        elif self.do == "DELIE":
            kp.delie(context.scene)
            bpy.ops.ed.undo_push(message="Délier de Kitsu")
        elif self.do == "PAGE" and ks.ouvert() and l:
            return bpy.ops.wm.url_open(url=f"{ks.S['serveur'].ou}/productions/{l['projet']}/shots/tasks/{l['tache']}")
        return {"FINISHED"}


# ---------------------------------------------------------------- les plans
def _projets(self, context):
    _garde["projets"] = [(p["id"], p.get("name") or "?", "") for p in ks.S["projets"]] or [("", "", "")]
    return _garde["projets"]


def _taches(self, context):
    _garde["taches"] = [(t["id"], n, "") for t, _p, n in ks.taches()] if ks.ouvert() else []
    return _garde["taches"] or [("", "", "")]


def _etats(self, context):
    _garde["etats"] = [(e["id"], e.get("name") or "?", "") for e in ks.etats()] or [("", "", "")]
    return _garde["etats"]


class AK_OT_kitsu_projet(bpy.types.Operator):
    "Choisir le projet de Kitsu"
    bl_idname = "nemo_kit.kitsu_projet"
    bl_label = "Projet"
    bl_options = {"INTERNAL"}
    bl_property = "i"
    i: EnumProperty(items=_projets)

    @classmethod
    def poll(cls, context):
        return peut(cls, context)

    def invoke(self, context, event):
        context.window_manager.invoke_search_popup(self)
        return {"FINISHED"}

    def execute(self, context):
        ks.relit(self.i)
        return {"FINISHED"}


class AK_OT_kitsu_plan(bpy.types.Operator):
    bl_idname = "nemo_kit.kitsu_plan"
    bl_label = "Ouvrir un plan"
    bl_options = {"REGISTER", "UNDO"}
    bl_property = "i"
    i: EnumProperty(items=_taches, options={"SKIP_SAVE"})
    ici: BoolProperty(options={"SKIP_SAVE", "HIDDEN"})

    @classmethod
    def description(cls, context, p):
        return "Relier la compo ouverte à un plan de Kitsu. Ses réglages ne changent pas" if p.ici else "Une compo à la taille, à la cadence et à la durée du plan. Si le projet l'a déjà, elle s'ouvre"

    @classmethod
    def poll(cls, context):
        return peut(cls, context)

    def invoke(self, context, event):
        if not ks.taches():
            self.report({"INFO"}, "Aucune tâche à ton nom dans ce projet : décoche « Seulement mes tâches »" if ks.prefs().kitsu_miennes else "Aucune tâche de plan dans ce projet")
            return {"CANCELLED"}
        context.window_manager.invoke_search_popup(self)
        return {"FINISHED"}

    def execute(self, context):
        q = ks.plan(self.i)
        if q is None:
            return {"CANCELLED"}
        (t, p, nom), pr = q, ks.projet()
        s = context.scene if self.ici else kp.deja(t["id"])
        neuve = s is None
        if neuve:
            s = kp.cree(p, pr)
        kp.relie(s, t, p, nom, pr)
        if s != context.scene:
            comp_ui.go(context, s)
        ks.retours(s)
        if neuve:
            self.report({"INFO"}, f"Compo « {s.name} » prête : {s.frame_end - s.frame_start + 1} images")
        return {"FINISHED"}


# ---------------------------------------------------------------- les versions
class AK_OT_kitsu_envoie(bpy.types.Operator):
    "Rendre la compo en vidéo et l'envoyer dans Kitsu, sur la tâche reliée, avec un état et un mot"
    bl_idname = "nemo_kit.kitsu_envoie"
    bl_label = "Envoyer une version"
    bl_options = {"INTERNAL"}
    etat: EnumProperty(name="État", items=_etats, options={"SKIP_SAVE"})
    texte: StringProperty(name="Un mot", description="Ce qui a changé, ce que tu veux qu'on regarde", maxlen=2000, options={"SKIP_SAVE"})

    @classmethod
    def poll(cls, context):
        return relie(cls, context)

    def invoke(self, context, event):
        return context.window_manager.invoke_props_dialog(self, width=420, title="Envoyer une version dans Kitsu", confirm_text="Rendre et envoyer")

    def draw(self, context):
        s, l = context.scene, self.layout
        l.label(text=kp.lien(s)["nom"], icon="SEQUENCE", translate=False)
        c = l.column()
        c.use_property_split, c.use_property_decorate = True, False
        c.prop(self, "etat")
        c.prop(self, "texte")
        _ecarts(l, s)
        q = l.column()
        q.active = False
        q.label(text=f"{s.frame_end - s.frame_start + 1} images en MP4. Ton équipe verra la version tout de suite.", translate=False)

    def execute(self, context):
        if not self.etat:
            self.report({"WARNING"}, "Ton compte ne peut donner aucun état dans ce projet")
            return {"CANCELLED"}
        if not ks.envoie(context, self.etat, self.texte.strip()):
            self.report({"WARNING"}, "Un rendu tourne déjà")
            return {"CANCELLED"}
        return {"FINISHED"}


class AK_OT_kitsu_retours(bpy.types.Operator):
    "Relire les retours de cette tâche : chaque remarque et chaque dessin à son image"
    bl_idname = "nemo_kit.kitsu_retours"
    bl_label = "Lire les retours"
    bl_options = {"INTERNAL"}

    @classmethod
    def poll(cls, context):
        return relie(cls, context)

    def execute(self, context):
        ks.retours(context.scene)
        return {"FINISHED"}


# ---------------------------------------------------------------- le volet
def _ecarts(l, s):
    q = ks.plan((kp.lien(s) or {}).get("tache")) if ks.ouvert() else None
    for t in kp.ecart(s, q[1], ks.projet()) if q else ():
        l.label(text=t, icon="ERROR", translate=False)


def _nouvelles(l):
    """Ce qui se passe, ou ce qui a raté"""
    if ks.J["part"] is not None:
        l.progress(factor=ks.J["part"], text=ks.J["dit"])
    elif ks.J["dit"]:
        l.label(text=ks.J["dit"], icon="SORTTIME" if ks.pris() else "CHECKMARK")
    if ks.J["rate"]:
        c, n = l.column(align=True), max(24, int(bpy.context.region.width / bpy.context.preferences.system.ui_scale / 7))
        mots, L = ks.J["rate"].split(), [""]
        for m in mots:
            if L[-1] and len(L[-1]) + len(m) >= n:
                L.append("")
            L[-1] += (" " if L[-1] else "") + m
        for i, t in enumerate(L):
            c.label(text=t, icon="BLANK1" if i else "ERROR", translate=False)


def _porte(l):
    """Avant d'être connecté"""
    if not bpy.app.online_access:
        l.label(text="Autoriser l'accès en ligne :", icon="INTERNET_OFFLINE")
        l.label(text="Préférences › Système", icon="BLANK1")
        return
    c = l.column(align=True)
    c.enabled = not ks.pris()
    c.label(text="Adresse du serveur")
    c.prop(ks.prefs(), "kitsu_serveur", text="", placeholder="https://kitsu.monstudio.com")
    if ks.J["porte"]:
        l.operator("nemo_kit.kitsu", text="Annuler", icon="X").do = "RENONCE"
        return
    c = l.column()
    c.scale_y = 1.3
    if ks.S["mot"]:
        c.operator("nemo_kit.kitsu_mot", text="Mail et mot de passe…", icon="USER")
    else:
        c.operator("nemo_kit.kitsu_entre", icon="URL")


class AK_PT_kitsu(bpy.types.Panel):
    bl_label = "Kitsu"
    bl_space_type, bl_region_type, bl_category = "NLA_EDITOR", "UI", "Kitsu"

    @staticmethod
    def eteint():
        """Le menu Fenêtre ne propose pas un volet que les préférences éteignent"""
        return not ks.prefs().kitsu

    @classmethod
    def poll(cls, context):
        return not cls.eteint() and docking.here(cls, context)

    def draw(self, context):
        l = self.layout
        if not ks.ouvert():
            _porte(l)
            _nouvelles(l)
            return
        r = l.row(align=True)
        r.label(text=ks.S["serveur"].qui.get("full_name") or ks.S["serveur"].ou.split("//")[1], icon="USER", translate=False)
        r.operator("nemo_kit.kitsu", text="", icon="FILE_REFRESH").do = "RELIT"
        r.operator("nemo_kit.kitsu", text="", icon="PANEL_CLOSE").do = "SORT"
        c = l.column(align=True)
        c.operator("nemo_kit.kitsu_projet", text=ks.projet().get("name") or "Choisir un projet", icon="DOWNARROW_HLT", translate=False)
        c.prop(ks.prefs(), "kitsu_miennes")
        c = l.column()
        c.scale_y = 1.3
        c.operator_context = "INVOKE_DEFAULT"
        c.operator("nemo_kit.kitsu_plan", text="Ouvrir un plan…", icon="SEQUENCE").ici = False
        if in_comp(context.scene):
            l.separator()
            self.compo(l, context.scene)
        _nouvelles(l)

    def compo(self, l, s):
        q = kp.lien(s)
        if not q:
            l.operator_context = "INVOKE_DEFAULT"
            l.operator("nemo_kit.kitsu_plan", text="Relier cette compo à un plan…", icon="LINKED").ici = True
            return
        b = l.box()
        r = b.row(align=True)
        r.label(text=q["nom"], icon="LINKED", translate=False)
        r.operator("nemo_kit.kitsu", text="", icon="URL", emboss=False).do = "PAGE"
        r.operator("nemo_kit.kitsu", text="", icon="UNLINKED", emboss=False).do = "DELIE"
        _ecarts(b, s)
        c = b.column(align=True)
        c.operator("nemo_kit.kitsu_envoie", text="Envoyer une version…", icon="EXPORT")
        c.operator("nemo_kit.kitsu_retours", icon="COMMUNITY")


def in_menu(l):
    """Menu Fichier, seulement quand Kitsu est allumé"""
    if ks.prefs().kitsu:
        l.operator("nemo_kit.kitsu_montre", text="Kitsu", icon="COMMUNITY")


FIND = [("Kitsu", "shotgrid, ftrack, suivi de production, production tracking, studio, plan, version, review, retours, playblast", "nemo_kit.kitsu_montre", {}, 0)]
classes = (AK_OT_kitsu_montre, AK_OT_kitsu_entre, AK_OT_kitsu_mot, AK_OT_kitsu, AK_OT_kitsu_projet, AK_OT_kitsu_plan, AK_OT_kitsu_envoie, AK_OT_kitsu_retours, AK_PT_kitsu)
CHAMPS = (("mail", "Mail", "NONE"), ("mot", "Mot de passe", "PASSWORD"), ("double", "Code à 6 chiffres", "NONE"))


def _champ(k, nom, genre):
    return StringProperty(name=nom, subtype=genre, get=lambda _s: _tape.get(k, ""), set=lambda _s, v: _tape.__setitem__(k, v), options={"SKIP_SAVE"},
                          description="Seulement si ton compte demande un code à chaque connexion" if k == "double" else "")


def register():
    for c in classes:
        bpy.utils.register_class(c)
    for k, nom, genre in CHAMPS:
        setattr(bpy.types.WindowManager, "ak_kitsu_" + k, _champ(k, nom, genre))


def unregister():
    ks.ferme()
    _tape.clear()
    for k, _n, _g in CHAMPS:
        delattr(bpy.types.WindowManager, "ak_kitsu_" + k)
    for c in reversed(classes):
        bpy.utils.unregister_class(c)
