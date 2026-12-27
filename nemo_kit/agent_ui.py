"""Le panneau « Agent » : écrire à l'IA de son choix, lui joindre des images et des vidéos, la regarder travailler dans le projet"""
import os
import time
import bpy
from bpy.props import BoolProperty, CollectionProperty, EnumProperty, IntProperty, StringProperty
from . import agent_fil as fil, agent_medias as medias, agent_outils, agent_services as A, agent_web as W, docking
from .film import Echec
from .lignes_texte import lignes
from .reperes import in_comp

F = fil.F
E = {"travail": None, "mal": ""}                        # la demande des modèles en cours, et ce qui a manqué


# ---------------------------------------------------------------- choisir l'IA
def _attend_modeles():
    t = E["travail"]
    if t is None:
        return None
    if t.occupe:
        return .2
    E["travail"], E["mal"] = None, t.mal
    if not t.mal:
        W.retient(t.service, t.out)
        if t.service == W.service() and W.pret():
            bpy.context.window_manager.ak_agent_regle = False
    fil.redessine()
    return None


def cherche(s):
    """Demande au service ses modèles : c'est aussi l'essai de la clé"""
    E.update(mal="", travail=W.Travail(s, W.liste))
    if not bpy.app.timers.is_registered(_attend_modeles):
        bpy.app.timers.register(_attend_modeles, first_interval=.1)


CHOIX = ["aucun", *A.SERVICES]


def _service_change(_wm, k):
    s = CHOIX[k] if k else ""
    if s != W.service():
        fil.arrete()
        E.update(mal="", travail=None)
        W.REGLAGES.put("service", s)
    _verifie(s)


def _verifie(s):
    """Un service prêt à répondre, dont on n'a pas encore les modèles : les demander"""
    if s and W.base(s) and W.permis(s) and not W.connus(s) and (W.cle(s) or W.local(s)):
        cherche(s)


def _adresse_change(_wm, t):
    t = t.strip()
    bon = A.adresse(t)
    if bon != W.REGLAGES.all()["adresse"]:
        W.garde("autre", "")                            # la clé d'un serveur ne part pas chez un autre
        W.prend("autre", "")
        W.REGLAGES.put("adresse", bon)
    E["mal"] = "" if bon or not t else "Cette adresse ne va pas : l'écrire comme https://mon-serveur.com/v1. En http, seulement sur cette machine"


class AK_OT_agent_cle(bpy.types.Operator):
    "La clé qui permet de se servir de cette IA. Elle reste sur cette machine, dans un fichier à part : jamais dans un projet"
    bl_idname = "nemo_kit.agent_cle"
    bl_label = "Clé de l'IA"
    bl_options = {"INTERNAL"}
    cle: StringProperty(name="Clé", subtype="PASSWORD", options={"SKIP_SAVE", "HIDDEN"})
    oublie: BoolProperty(name="Oublier la clé enregistrée ici", options={"SKIP_SAVE"})

    @classmethod
    def poll(cls, _context):
        return bool(W.service())

    def invoke(self, context, _event):
        self.cle = ""
        return context.window_manager.invoke_props_dialog(self, width=440, title=f"Clé pour {W.nom(W.service())}", confirm_text="Enregistrer")

    def draw(self, _context):
        l, s = self.layout, W.service()
        c = l.column(align=True)
        c.label(text="1. Créer une clé sur le site du service, avec son propre compte")
        c.label(text="2. La coller ici. Elle reste sur cette machine, jamais dans un projet")
        c.label(text="Le service fait payer ce que l'agent utilise. Un plafond de dépense se règle sur son site.", icon="INFO")
        if A.SERVICES[s][3]:
            l.operator("wm.url_open", text="Ouvrir la page des clés", icon="URL").url = A.SERVICES[s][3]
        l.prop(self, "cle")
        if W.cle(s):
            l.prop(self, "oublie")

    def execute(self, _context):
        k, self.cle, s = self.cle.strip(), "", W.service()
        try:
            if k or self.oublie:
                fil.arrete()
                W.garde(s, "" if self.oublie else k)
        except W.Refus as e:
            self.report({"WARNING"}, str(e))
            return {"CANCELLED"}
        except OSError:
            self.report({"WARNING"}, "La clé n'a pas pu être enregistrée")
            return {"CANCELLED"}
        if W.cle(s) and W.permis(s):
            cherche(s)
        return {"FINISHED"}

    def cancel(self, _context):
        self.cle = ""


class AK_OT_agent_modeles(bpy.types.Operator):
    "Demander à ce service la liste de ses modèles"
    bl_idname = "nemo_kit.agent_modeles"
    bl_label = "Se connecter"
    bl_options = {"INTERNAL"}

    @classmethod
    def poll(cls, _context):
        s = W.service()
        return bool(s and W.base(s) and W.permis(s)) and E["travail"] is None

    def execute(self, _context):
        cherche(W.service())
        return {"FINISHED"}


_items = []                                             # Blender ne garde pas les textes d'une liste calculée


def _modeles(_self, _context):
    s = W.service()
    _items[:] = [(m, m, "") for m in W.connus(s) or [W.modele(s)] if m] if s else []
    return _items


class AK_OT_agent_modele(bpy.types.Operator):
    "Choisir le modèle. Un plus gros réfléchit mieux, un plus petit va plus vite et coûte moins"
    bl_idname = "nemo_kit.agent_modele"
    bl_label = "Modèle"
    bl_options = {"INTERNAL"}
    bl_property = "nom"
    nom: EnumProperty(name="Modèle", items=_modeles)

    @classmethod
    def poll(cls, _context):
        return bool(W.connus(W.service())) and not fil.occupe()

    def invoke(self, context, _event):
        context.window_manager.invoke_search_popup(self)
        return {"RUNNING_MODAL"}

    def execute(self, _context):
        W.prend(W.service(), self.nom)
        fil.redessine()
        return {"FINISHED"}


# ---------------------------------------------------------------- joindre
def _joint(op, chemins):
    n = 0
    for p in chemins:
        if not medias.lisible(p):
            op.report({"WARNING"}, f"« {os.path.basename(p)} » : l'agent lit les images et les vidéos")
            continue
        try:
            fil.joint(p)
            n += 1
        except (Echec, RuntimeError, OSError, ValueError):
            op.report({"WARNING"}, f"« {os.path.basename(p)} » ne se lit pas")
    fil.redessine()
    return {"FINISHED"} if n else {"CANCELLED"}


class AK_OT_agent_joint(bpy.types.Operator):
    "Joindre des images ou des vidéos au message. L'agent les regarde, et peut les poser dans la compo. Une vidéo est montrée en huit images, sans le son"
    bl_idname = "nemo_kit.agent_joint"
    bl_label = "Joindre à l'agent"
    bl_options = {"INTERNAL"}
    filepath: StringProperty(subtype="FILE_PATH", options={"SKIP_SAVE"})
    directory: StringProperty(subtype="DIR_PATH", options={"SKIP_SAVE"})
    files: CollectionProperty(type=bpy.types.OperatorFileListElement, options={"SKIP_SAVE"})
    filter_folder: BoolProperty(default=True, options={"HIDDEN"})
    filter_image: BoolProperty(default=True, options={"HIDDEN"})
    filter_movie: BoolProperty(default=True, options={"HIDDEN"})

    def invoke(self, context, _event):
        if self.files or self.filepath:                 # glissé sur le panneau
            return self.execute(context)
        context.window_manager.fileselect_add(self)
        return {"RUNNING_MODAL"}

    def execute(self, _context):
        return _joint(self, [os.path.join(self.directory, f.name) for f in self.files if f.name] or [self.filepath])


class AK_FH_agent(bpy.types.FileHandler):
    bl_idname = "AK_FH_agent"
    bl_label = "Agent : joindre au message"
    bl_import_operator = "nemo_kit.agent_joint"
    bl_file_extensions = ";".join(medias.IMG + medias.MOV)

    @classmethod
    def poll_drop(cls, context):
        return context.area is not None and context.area.type == "NLA_EDITOR" and docking.here(AK_PT_agent, context) and docking.en_vue("AK_PT_agent")


class AK_OT_agent_prend(bpy.types.Operator):
    "Joindre une image au message"
    bl_idname = "nemo_kit.agent_prend"
    bl_label = "Joindre une image"
    bl_options = {"INTERNAL"}
    do: EnumProperty(items=[("COLLE", "Coller", "Joindre l'image copiée"), ("VUE", "L'image affichée", "Joindre l'image de la compo où est la tête de lecture"), ("ENLEVE", "Enlever", "Ne plus joindre")], options={"SKIP_SAVE"})
    k: IntProperty(options={"HIDDEN", "SKIP_SAVE"})

    @classmethod
    def description(cls, _context, p):
        return p.bl_rna.properties["do"].enum_items[p.do].description

    def execute(self, context):
        if self.do == "ENLEVE":
            fil.enleve(self.k)
        elif self.do == "COLLE":
            p = medias.colle()
            if p is None:
                self.report({"INFO"}, "Il n'y a pas d'image à coller")
                return {"CANCELLED"}
            return _joint(self, [p])
        else:
            s = context.scene
            if not in_comp(s):
                self.report({"INFO"}, "Ouvrir d'abord une compo")
                return {"CANCELLED"}
            try:
                fil.joint_vue(f"{s.name}, image {s.frame_current}", agent_outils.rend(s, s.frame_current))
            except agent_outils.Rate as e:
                self.report({"WARNING"}, str(e))
                return {"CANCELLED"}
        fil.redessine()
        return {"FINISHED"}


# ---------------------------------------------------------------- parler
class AK_OT_agent(bpy.types.Operator):
    "Parler à l'agent"
    bl_idname = "nemo_kit.agent"
    bl_label = "Agent"
    bl_options = {"INTERNAL"}
    do: EnumProperty(items=[("OUVRE", "Agent", "Montrer le panneau de l'agent : une IA qui travaille dans le projet"), ("ENVOIE", "Envoyer", "Envoyer le message et ce qui y est joint"), ("ARRETE", "Arrêter", "Arrêter l'agent tout de suite. Ce qu'il a déjà fait reste, et s'annule avec Édition › Annuler"),
                            ("REPREND", "Reprendre", "Redemander la suite à l'agent"), ("NEUF", "Nouvelle conversation", "Repartir de zéro : l'agent oublie cette conversation. Le projet ne change pas"), ("REGLE", "Choisir l'IA", "Changer de service, de clé ou de modèle")], options={"SKIP_SAVE"})

    @classmethod
    def description(cls, _context, p):
        return p.bl_rna.properties["do"].enum_items[p.do].description

    def execute(self, context):
        wm, do = context.window_manager, self.do
        if do == "OUVRE":
            docking.montre("AK_PT_agent")
        elif do == "ARRETE":
            fil.arrete()
        elif do == "NEUF":
            fil.neuf()
        elif do == "REGLE":
            wm.ak_agent_regle = not wm.ak_agent_regle
            _verifie(W.service())
        elif not W.pret() or fil.occupe():
            return {"CANCELLED"}
        elif not W.permis(W.service()):
            self.report({"WARNING"}, "Autoriser d'abord l'accès en ligne : Préférences › Système")
            return {"CANCELLED"}
        elif do == "REPREND":
            fil.reprend()
        else:
            t = wm.ak_agent_texte.strip()
            if not t and not F["joints"]:
                return {"CANCELLED"}
            wm.ak_agent_texte = ""
            fil.ecrit(t)
        fil.redessine()
        return {"FINISHED"}


# ---------------------------------------------------------------- le panneau
def _bouton(l, do, texte="", **k):
    l.operator("nemo_kit.agent", text=texte, **k).do = do


def _texte(l, context, t, retrait=0):
    """Un texte de la conversation, jamais traduit. Blender 5.3 sait couper les lignes et montrer le gras et les listes"""
    if hasattr(l, "label_markdown"):
        l.label_markdown(text=t, translate=False)
        return
    n = max(12, int(context.region.width / context.preferences.system.ui_scale / 6.4) - 8 - retrait)
    c = l.column(align=True)
    c.scale_y = .8
    for q in (x for b in t.replace("**", "").split("\n") for x in lignes(b, n) or [""]):
        c.label(text=q, translate=False)


def _phrase(l, context, t, **k):
    """Une phrase du kit, coupée à la largeur du panneau"""
    if hasattr(l, "label_multiline"):
        l.label_multiline(text=t, **k)
        return
    c = l.column(align=True)
    c.scale_y = .8
    for i, q in enumerate(lignes(t, max(12, int(context.region.width / context.preferences.system.ui_scale / 6.4) - 8))):
        c.label(text=q, translate=False, **(k if not i else {}))


def _hors_ligne(l, context):
    b = l.box()
    _phrase(b, context, "Blender n'a pas le droit d'aller en ligne", icon="INTERNET_OFFLINE")
    b.prop(context.preferences.system, "use_online_access", text="Autoriser l'accès en ligne")


def _reglage(l, context):
    """Trois choses au plus : le service, la clé, le modèle"""
    wm, s = context.window_manager, W.service()
    b = l.box()
    r = b.row()
    r.label(text="Choisir l'IA")
    if W.pret():
        _bouton(r, "REGLE", icon="CHECKMARK", emboss=False)
    b.prop(wm, "ak_agent_service", text="")
    if not s:
        _phrase(b, context, "L'agent est une IA qui travaille dans le projet ouvert : on lui écrit, elle pose les calques, les anime et regarde le résultat. Choisir d'abord laquelle.")
        return
    if s == "autre":
        b.prop(wm, "ak_agent_adresse", text="", placeholder="https://mon-serveur.com/v1")
    if W.base(s) and not W.permis(s):
        _hors_ligne(b, context)
        return
    if W.local(s) and s != "autre":
        r = b.row(align=True)
        r.operator("nemo_kit.agent_modeles", text="Chercher ses modèles", icon="FILE_REFRESH")
        r.operator("wm.url_open", text="", icon="URL").url = A.SERVICES[s][3]
        _phrase(b, context, "Rien ne quitte cette machine. L'IA doit être ouverte, avec un modèle qui sait se servir d'outils et lire les images.")
    elif W.base(s):
        r = b.row(align=True)
        r.operator("nemo_kit.agent_cle", text="Changer la clé…" if W.cle(s) else "Entrer la clé…", icon="KEY_HLT")
        if W.cle(s) or s == "autre":
            r.operator("nemo_kit.agent_modeles", text="", icon="FILE_REFRESH")
        _phrase(b, context, f"Partent chez {W.nom(s)} : les messages, ce qui y est joint, les noms et les textes des calques, et les images de la compo que l'agent regarde. Le reste de la machine n'est pas lu.")
    if E["travail"]:
        b.label(text="Connexion…", icon="SORTTIME")
    elif E["mal"]:
        _phrase(b, context, E["mal"], icon="ERROR")
    elif W.modele(s):
        b.operator_menu_enum("nemo_kit.agent_modele", "nom", text=W.modele(s)) if len(W.connus(s)) in range(1, 25) else b.operator("nemo_kit.agent_modele", text=W.modele(s) + "…")


def _message(l, context):
    """Écrire, joindre, envoyer"""
    wm = context.window_manager
    c = l.column(align=True)
    if hasattr(c, "textbox"):
        c.textbox(wm, "ak_agent_texte", initial_visible_lines=4, placeholder="Demander quelque chose à l'agent…")
    else:
        c.prop(wm, "ak_agent_texte", text="", placeholder="Demander quelque chose à l'agent…")
    for k, j in enumerate(F["joints"]):
        r = c.row(align=True)
        r.label(text=j["nom"] + (f"   ({len(j['vues'])} images)" if j["film"] else ""), icon="FILE_MOVIE" if j["film"] else "FILE_IMAGE", translate=False)
        o = r.operator("nemo_kit.agent_prend", text="", icon="X", emboss=False)
        o.do, o.k = "ENLEVE", k
    r = c.row(align=True)
    r.scale_y = 1.2
    r.operator("nemo_kit.agent_joint", text="", icon="FILE_FOLDER")
    r.operator("nemo_kit.agent_prend", text="", icon="PASTEDOWN").do = "COLLE"
    r.operator("nemo_kit.agent_prend", text="", icon="RESTRICT_RENDER_OFF").do = "VUE"
    if fil.occupe():
        _bouton(r, "ARRETE", "Arrêter", icon="CANCEL")
    else:
        _bouton(r, "ENVOIE", "Envoyer", icon="PLAY")


def _etat(l, context):
    if fil.occupe():
        t = F["travail"]
        l.label(text="J'attends la fin du geste en cours" if F.get("pause") and F["etat"] == "fait" else "L'agent travaille" if F["etat"] == "fait" or t is None else f"L'agent réfléchit… {int(time.time() - t.depuis)} s", icon="SORTTIME")
    elif F["mal"]:
        b = l.box()
        _phrase(b, context, F["mal"], icon="INFO")
        if fil.peut_reprendre():
            _bouton(b, "REPREND", "Reprendre")


def _echanges():
    """La conversation, un paquet par message de la personne, le plus récent d'abord : la réponse arrive sous le champ où l'on écrit"""
    P = []
    for q in F["vu"]:
        if q["qui"] == "moi" or not P:
            P.append([])
        P[-1].append(q)
    return P[::-1]


def _echange(l, context, P):
    b = l.box()
    for q in P:
        if q["qui"] == "moi":
            c = b.box()
            if q["texte"]:
                _texte(c, context, q["texte"], 4)
            for n, film in q["noms"]:
                c.label(text=n, icon="FILE_MOVIE" if film else "FILE_IMAGE", translate=False)
        elif q["qui"] == "ia":
            _texte(b, context, q["texte"])
        elif q["qui"] == "avis":
            b.label(text=q["texte"], icon="INFO")
        else:
            r = b.row()
            r.active = False
            r.scale_y = .7
            r.label(text=q["texte"], icon="ERROR" if q["rate"] else "HIDE_OFF" if q["lit"] else "CHECKMARK", translate=False)


class AK_PT_agent(bpy.types.Panel):
    bl_label = "Agent"
    bl_space_type, bl_region_type, bl_category = "NLA_EDITOR", "UI", "Agent"

    @classmethod
    def poll(cls, context):
        return docking.here(cls, context)

    def draw(self, context):
        l, wm, s = self.layout, context.window_manager, W.service()
        if not W.pret() or wm.ak_agent_regle:
            _reglage(l, context)
            if not W.pret():
                return
        else:
            r = l.row(align=True)
            _bouton(r, "REGLE", f"{W.nom(s)}   {W.modele(s)}", icon="PREFERENCES")
            _bouton(r, "NEUF", icon="FILE_NEW")
        if not W.permis(s):
            _hors_ligne(l, context)
            return
        _message(l, context)
        _etat(l, context)
        P = _echanges()
        for p in P[:30]:
            _echange(l, context, p)
        if not P and not wm.ak_agent_regle:
            c = l.column(align=True)
            c.active = False
            _phrase(c, context, "Par exemple : « Fais un titre qui arrive lettre par lettre, sur un fond bleu nuit. »")


classes = (AK_OT_agent_cle, AK_OT_agent_modeles, AK_OT_agent_modele, AK_OT_agent_joint, AK_OT_agent_prend, AK_OT_agent, AK_PT_agent, AK_FH_agent)
FIND = [("Agent", "IA, AI, assistant, chat, Claude, ChatGPT, Gemini, Mistral, Ollama, copilot, MCP", "nemo_kit.agent", {"do": "OUVRE"}, 0)]


def register():
    M = bpy.types.WindowManager
    M.ak_agent_service = EnumProperty(name="IA", description="Qui répond. Une clé est demandée pour les services en ligne ; Ollama et LM Studio tournent sur cette machine, sans clé et sans rien envoyer",
                                      items=[("aucun", "Choisir…", ""), *((k, v[0] + (" (sur cette machine)" if A.ici(v[1]) else ""), "") for k, v in A.SERVICES.items())],
                                      get=lambda _wm: CHOIX.index(W.service() or "aucun"), set=_service_change, options={"SKIP_SAVE"})
    M.ak_agent_adresse = StringProperty(name="Adresse", description="L'adresse d'un service qui parle comme OpenAI, avec son /v1", get=lambda _wm: W.REGLAGES.all()["adresse"], set=_adresse_change, options={"SKIP_SAVE"})
    M.ak_agent_texte = StringProperty(name="Message", description="Ce qu'on demande à l'agent", maxlen=20000, options={"SKIP_SAVE"})
    M.ak_agent_regle = BoolProperty(name="Choisir l'IA", options={"SKIP_SAVE"})
    for c in classes:
        bpy.utils.register_class(c)
    fil.register()


def unregister():
    fil.unregister()
    E["travail"] = None
    if bpy.app.timers.is_registered(_attend_modeles):
        bpy.app.timers.unregister(_attend_modeles)
    for c in reversed(classes):
        bpy.utils.unregister_class(c)
    for n in ("ak_agent_service", "ak_agent_adresse", "ak_agent_texte", "ak_agent_regle"):
        delattr(bpy.types.WindowManager, n)
