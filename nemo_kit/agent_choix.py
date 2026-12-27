"""Relier l'agent à une IA : le moins de gestes possible. ChatGPT et OpenRouter s'acceptent dans le navigateur ; les autres demandent une clé, à copier puis à coller d'un clic ; une IA de cette machine se trouve toute seule"""
import bpy
from bpy.props import BoolProperty, EnumProperty, StringProperty
from . import agent_connexion as C, agent_fil as fil, agent_services as A, agent_web as W
from .lignes_texte import lignes

E = {"travail": None, "mal": "", "etape": "", "qui": "", "url": "", "range": None}      # la demande en cours, ce qui a manqué, et où en est la connexion


# ---------------------------------------------------------------- choisir l'IA
def _attend():
    t = E["travail"]
    if t is None:
        return None
    if t.occupe:
        return .2
    range_ = E["range"] or _connu
    E.update(travail=None, mal=t.mal, range=None)
    if not t.mal:
        range_(t)
    elif E["etape"] == "page":
        W.REGLAGES.put("client", "")                    # la prochaine fois, tout reprendre de zéro
    if not t.mal:
        E["etape"] = ""
    elif E["etape"] in ("page", "local"):
        E["etape"] = "accueil"
    fil.redessine()
    return None


def _connu(t):
    W.retient(t.service, t.out)
    if t.service == W.service() and W.pret():
        bpy.context.window_manager.ak_agent_regle = False


def lance(s, fait, range_=None):
    """Une demande à un service. range_ reçoit la réponse, si elle est bonne"""
    if E["travail"]:
        E["travail"].stop = True
    E.update(mal="", travail=W.Travail(s, fait), range=range_)
    if not bpy.app.timers.is_registered(_attend):
        bpy.app.timers.register(_attend, first_interval=.1)


def cherche(s):
    """Demande au service ses modèles : c'est aussi l'essai de la clé"""
    lance(s, W.liste)


def relie_a(s, L):
    """C'est relié : ce service répond désormais"""
    if s != W.service():
        fil.arrete()
        W.REGLAGES.put("service", s)
    W.retient(s, L)
    bpy.context.window_manager.ak_agent_regle = False


CHOIX = ["aucun", *A.SERVICES]


def service_change(_wm, k):
    s = CHOIX[k] if k else ""
    if s != W.service():
        fil.arrete()
        E.update(mal="", travail=None)
        W.REGLAGES.put("service", s)
    verifie(s)


def verifie(s):
    """Un service prêt à répondre, dont on n'a pas encore les modèles : les demander"""
    if s and W.base(s) and W.permis(s) and not W.connus(s) and (W.cle(s) or W.local(s)):
        cherche(s)


def adresse_change(_wm, t):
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


# ---------------------------------------------------------------- relier en un clic
ONLINE = {"CHATGPT": "chatgpt", "OPENROUTER": "openrouter", "CLAUDE": "claude", "GEMINI": "gemini"}


def _ici(t):
    """Une IA ouverte sur cette machine ? La première qui a un modèle"""
    for s in ("ollama", "lmstudio"):
        t.nom, t.base = A.SERVICES[s][0], W.base(s)
        try:
            return s, W.liste(t)
        except W.Refus:
            if t.stop:
                raise
    raise W.Refus("Aucune IA ouverte sur cette machine : ouvrir Ollama ou LM Studio, y charger un modèle, puis recommencer")


class AK_OT_agent_relie(bpy.types.Operator):
    "Relier l'agent à une IA"
    bl_idname = "nemo_kit.agent_relie"
    bl_label = "Relier une IA"
    bl_options = {"INTERNAL"}
    do: EnumProperty(items=[("CHATGPT", "Continuer avec ChatGPT", "La page de ChatGPT s'ouvre dans le navigateur : accepter, c'est tout. L'agent se sert de l'abonnement Plus ou Pro, sans clé ni autre paiement"),
                            ("OPENROUTER", "Continuer avec OpenRouter", "La page d'OpenRouter s'ouvre dans le navigateur : accepter, c'est tout. Un seul compte, à recharger, pour les IA de tous les services, Claude compris"),
                            ("CLAUDE", "Claude", "La page des clés de Claude s'ouvre : en créer une, la copier, puis revenir ici"), ("GEMINI", "Gemini", "La page des clés de Gemini s'ouvre : en créer une, la copier, puis revenir ici"),
                            ("PRISE", "Coller la clé", "Lire la clé copiée. Le kit reconnaît son service, et ne l'envoie qu'à lui"), ("LOCAL", "Une IA sur cette machine", "Chercher Ollama ou LM Studio, ouverts sur cette machine. Rien ne la quitte"),
                            ("PAGE", "Rouvrir la page", "Ouvrir encore la page du service"), ("STOP", "Abandonner", "Revenir au choix de l'IA"), ("PLUS", "Autre service…", "Choisir dans la liste, donner une adresse ou taper une clé"),
                            ("QUITTE", "Se déconnecter", "Oublier cette connexion. Le projet et la conversation restent")], options={"SKIP_SAVE"})

    @classmethod
    def description(cls, _context, p):
        return p.bl_rna.properties["do"].enum_items[p.do].description

    def invoke(self, context, event):
        if self.do in ONLINE and not bpy.app.online_access:
            return context.window_manager.invoke_confirm(self, event, title="Autoriser Blender à aller en ligne ?", message="L'agent en a besoin pour joindre l'IA. Cela se change dans Préférences › Système.", confirm_text="Autoriser")
        return self.execute(context)

    def execute(self, context):
        do = self.do
        if do in ONLINE:
            if not bpy.app.online_access:
                context.preferences.system.use_online_access = True
                if not bpy.app.online_access:           # lancé avec --offline-mode
                    self.report({"WARNING"}, "Ce Blender a été lancé sans accès en ligne")
                    return {"CANCELLED"}
            return self._ouvre(ONLINE[do])
        if do == "PRISE":
            return self._colle(context)
        if do == "LOCAL":
            E["etape"] = "local"
            lance("ollama", _ici, lambda t: relie_a(*t.out))
        elif do == "PAGE":
            bpy.ops.wm.url_open(url=E["url"])
        elif do == "QUITTE":
            fil.arrete()
            C.quitte(W.service())
            W.REGLAGES.put("service", "")
        else:
            if E["travail"]:
                E["travail"].stop = True
            E.update(travail=None, mal="", etape="liste" if do == "PLUS" else "")
            context.window_manager.ak_agent_regle = do == "PLUS" or not W.pret()
        fil.redessine()
        return {"FINISHED"}

    def _ouvre(self, s):
        if s in ("chatgpt", "openrouter"):
            try:
                porte = C.Porte(s)
            except OSError:
                self.report({"WARNING"}, "Le navigateur ne peut pas revenir dans Blender sur cette machine : choisir une IA à clé")
                return {"CANCELLED"}

            def range_(t):
                C.range_(s, t.out[0])
                relie_a(s, t.out[1])
            lance(s, C.relie(porte), range_)
            E.update(etape="page", qui=s, url=porte.url)
        else:
            E.update(etape="cle", qui=s, url=A.SERVICES[s][3], mal="")
        bpy.ops.wm.url_open(url=E["url"])
        fil.redessine()
        return {"FINISHED"}

    def _colle(self, context):
        k = context.window_manager.clipboard.strip()
        s = A.reconnait(k, E["qui"])
        if not s:
            E["mal"] = "Ce qui est copié n'est pas une clé : la copier en entier sur la page du service"
            fil.redessine()
            return {"CANCELLED"}

        def range_(t):
            W.garde(s, k)
            relie_a(s, t.out)
        lance(s, lambda t: C.entre(t, k), range_)
        fil.redessine()
        return {"FINISHED"}


# ---------------------------------------------------------------- à l'écran
def _va(l, do, **k):
    l.operator("nemo_kit.agent_relie", **k).do = do


def _petit(l, context, t):
    c = l.column(align=True)
    c.active = False
    phrase(c, context, t)


def reconnecte(l):
    _va(l, "CHATGPT", text="Se reconnecter", icon="URL")


def abonnement(l, s):
    """Dit que les messages se servent d'un abonnement, et où voir ce qu'il en reste"""
    if s in W.JETON:
        r = l.row()
        r.active = False
        r.label(text="Avec l'abonnement ChatGPT")
        r.operator("wm.url_open", text="Voir l'utilisation", emboss=False).url = A.SERVICES[s][3]


def part(s):
    """Ce qui quitte la machine, dit avant le premier message"""
    return f"Partent chez {W.nom(s)} : les messages, ce qui y est joint, les noms et les textes des calques, et les images de la compo que l'agent regarde. Le reste de la machine n'est pas lu."


def accueil(l, context):
    """Aucune IA encore : une ligne par façon de se relier"""
    b = l.box()
    if E["travail"] or E["etape"] == "cle":
        _attente(b, context)
        return
    phrase(b, context, "L'agent est une IA qui travaille dans le projet ouvert : on lui écrit, il pose les calques, les anime et regarde le résultat.")
    if E["mal"]:
        phrase(b, context, E["mal"], icon="ERROR")
    for do, n, t in (("CHATGPT", "Continuer avec ChatGPT", "Avec un abonnement Plus ou Pro"), ("OPENROUTER", "Continuer avec OpenRouter", "Un compte à recharger, pour toutes les IA")):
        c = b.column(align=True)
        r = c.row()
        r.scale_y = 1.5
        _va(r, do, text=n, icon="URL")
        _petit(c, context, t)
    c = b.column(align=True)
    r = c.row(align=True)
    r.scale_y = 1.2
    _va(r, "CLAUDE", text="Claude", icon="KEY_HLT")
    _va(r, "GEMINI", text="Gemini", icon="KEY_HLT")
    _petit(c, context, "Avec une clé, à créer sur leur site")
    c = b.column(align=True)
    _va(c, "LOCAL", text="Une IA sur cette machine", icon="DESKTOP")
    _petit(c, context, "Ollama ou LM Studio, gratuits")
    r = b.row()
    _va(r, "PLUS", text="Autre service…", emboss=False)
    if W.pret():
        _va(r, "STOP", text="Revenir", emboss=False)


def _attente(b, context):
    page, s = E["etape"] == "page", E["qui"]
    if E["travail"] and not page:
        b.label(text="Connexion…", icon="SORTTIME")
    elif page:
        phrase(b, context, f"{A.SERVICES[s][0]} : accepter dans le navigateur, puis revenir ici", icon="SORTTIME")
        if s in W.JETON:
            _petit(b, context, "Ce qu'on demande à l'agent se compte dans l'abonnement ChatGPT, comme une conversation.")
    else:
        phrase(b, context, f"{A.SERVICES[s][0]} : sur la page qui s'est ouverte, créer une clé et la copier", icon="KEY_HLT")
        r = b.row()
        r.scale_y = 1.5
        _va(r, "PRISE", text="Coller la clé", icon="PASTEDOWN")
        if E["mal"]:
            phrase(b, context, E["mal"], icon="ERROR")
        if s == "claude":
            _petit(b, context, "Un abonnement Max, Ultra ou Team comprend un crédit pour les clés : l'activer sur claude.ai, Réglages › Facturation. Sinon, la clé se paie à l'usage.")
    r = b.row(align=True)
    if page or not E["travail"]:
        _va(r, "PAGE", text="Rouvrir la page")
    _va(r, "STOP", text="Abandonner")


def phrase(l, context, t, **k):
    """Une phrase du kit, coupée à la largeur du panneau"""
    if hasattr(l, "label_multiline"):
        l.label_multiline(text=t, **k)
        return
    c = l.column(align=True)
    c.scale_y = .8
    for i, q in enumerate(lignes(t, max(12, int(context.region.width / context.preferences.system.ui_scale / 6.4) - 8))):
        c.label(text=q, translate=False, **(k if not i else {}))


def hors_ligne(l, context):
    b = l.box()
    phrase(b, context, "Blender n'a pas le droit d'aller en ligne", icon="INTERNET_OFFLINE")
    b.prop(context.preferences.system, "use_online_access", text="Autoriser l'accès en ligne")


def reglage(l, context):
    """Trois choses au plus : le service, la clé, le modèle"""
    wm, s = context.window_manager, W.service()
    b = l.box()
    r = b.row()
    r.label(text="Choisir l'IA")
    if W.pret():
        r.operator("nemo_kit.agent", text="", icon="CHECKMARK", emboss=False).do = "REGLE"
    b.prop(wm, "ak_agent_service", text="")
    if not s:
        _va(b, "STOP", text="Revenir", icon="BACK")
        return
    if s == "autre":
        b.prop(wm, "ak_agent_adresse", text="", placeholder="https://mon-serveur.com/v1")
    if W.base(s) and not W.permis(s):
        hors_ligne(b, context)
        return
    if W.local(s) and s != "autre":
        r = b.row(align=True)
        r.operator("nemo_kit.agent_modeles", text="Chercher ses modèles", icon="FILE_REFRESH")
        r.operator("wm.url_open", text="", icon="URL").url = A.SERVICES[s][3]
        phrase(b, context, "Rien ne quitte cette machine. L'IA doit être ouverte, avec un modèle qui sait se servir d'outils et lire les images.")
    elif s in W.JETON:
        r = b.row(align=True)
        _va(r, "CHATGPT", text="Se reconnecter" if W.cle(s) else "Continuer avec ChatGPT", icon="URL")
        phrase(b, context, part(s))
    elif W.base(s):
        r = b.row(align=True)
        r.operator("nemo_kit.agent_cle", text="Changer la clé…" if W.cle(s) else "Entrer la clé…", icon="KEY_HLT")
        if W.cle(s) or s == "autre":
            r.operator("nemo_kit.agent_modeles", text="", icon="FILE_REFRESH")
        phrase(b, context, part(s))
    if E["travail"]:
        b.label(text="Connexion…", icon="SORTTIME")
    elif E["mal"]:
        phrase(b, context, E["mal"], icon="ERROR")
    elif W.modele(s):
        b.operator_menu_enum("nemo_kit.agent_modele", "nom", text=W.modele(s)) if len(W.connus(s)) in range(1, 25) else b.operator("nemo_kit.agent_modele", text=W.modele(s) + "…")
    r = b.row(align=True)
    if W.cle(s):
        _va(r, "QUITTE", text="Se déconnecter")
    if W.pret() or not W.cle(s):
        r.operator("nemo_kit.agent_autre", text="Relier une autre IA")


class AK_OT_agent_autre(bpy.types.Operator):
    "Relier l'agent à une autre IA. Celle-ci reste reliée, et la conversation continue"
    bl_idname = "nemo_kit.agent_autre"
    bl_label = "Relier une autre IA"
    bl_options = {"INTERNAL"}

    def execute(self, context):
        E.update(etape="accueil", mal="")
        context.window_manager.ak_agent_regle = True
        fil.redessine()
        return {"FINISHED"}


def dessine(l, context):
    """Le choix de l'IA, tant qu'il est ouvert"""
    s = W.service()
    if E["etape"] == "liste" or s and not E["etape"] and (W.pret() or W.cle(s)):
        reglage(l, context)
    else:
        accueil(l, context)


classes = (AK_OT_agent_cle, AK_OT_agent_modeles, AK_OT_agent_modele, AK_OT_agent_relie, AK_OT_agent_autre)


def arrete():
    if E["travail"]:
        E["travail"].stop = True
    E.update(travail=None, mal="", etape="", range=None)
    if bpy.app.timers.is_registered(_attend):
        bpy.app.timers.unregister(_attend)
