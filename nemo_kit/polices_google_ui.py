"""« Google Fonts… », dans le volet Texte : choisir une police sans l'installer. Cliquer un nom l'essaie tout de suite dans la vue ; Annuler remet celle d'avant.
La police gardée est mise dans le projet : il s'ouvre et se rend sans le kit et sans réseau, sur n'importe quelle machine."""
import os
import re
import bpy
from bpy.props import BoolProperty, CollectionProperty, EnumProperty, IntProperty, StringProperty
from . import lettres_choisies as choisies, polices_google as G, rangement, tous_ensemble
from .reperes import T

FIND = [("Google Fonts…", "police, typo, typographie, font, typeface, web font, télécharger une police", "nemo_kit.google_font", {}, 0)]
S = {}                                                  # la fenêtre ouverte, ou la police qu'on attend encore après l'avoir fermée
HORS_LIGNE = "Blender n'a pas accès à Internet : l'autoriser dans Préférences › Système › Accès en ligne"
_styles = {"nom": None, "L": [("4", "Regular", "")]}    # Blender relit ces textes : on les garde


def en_ligne():
    return bpy.app.online_access


def dossier():
    return rangement.dossier("polices")


# ---------------------------------------------------------------- la police dans le projet
def _base(p):
    return re.split(r"[/\\]", p)[-1]


def unie(f):
    """Ses lettres ont-elles été refaites d'un seul tenant ? Celles posées avant la version qui les refait sont restées comme Google les donne"""
    return re.split(r"[/\\]", f.filepath)[-2:-1] == [G.UNIES]


def dans_le_projet(nom, s, brute=False):
    """La même, déjà dans le projet : elle sert même sans réseau, même venue d'une autre machine. brute : telle que Google la donne"""
    n = G.fichier(nom, s)
    return next((f for f in bpy.data.fonts if f.packed_file and f.library is None and _base(f.filepath) == n and unie(f) != brute), None)


def charge(chemin):
    la = {f.name for f in bpy.data.fonts}
    f = bpy.data.fonts.load(chemin, check_existing=True)
    if not f.packed_file:
        f.pack()
    if f.name not in la:
        S.setdefault("miennes", set()).add(f.name)
    return f


def textes(context):
    """Les textes à changer : tous ceux qui sont choisis, sinon celui dont on voit les réglages"""
    o = context.object
    return tous_ensemble.texts(context) or ([o] if o is not None and o.type == "FONT" and o.library is None else [])


# ---------------------------------------------------------------- essayer, garder, remettre
def _redessine():
    for w in bpy.context.window_manager.windows:
        for a in w.screen.areas:
            a.tag_redraw()
    if S.get("cadre") and not S.get("fermee"):          # la fenêtre de choix elle-même
        S["cadre"].tag_refresh_ui()


def veut(nom, s):
    """Le choix a changé : essayer cette police, dès qu'elle est là"""
    S["voulu"], S["dit"] = (nom, s), ""
    f = dans_le_projet(nom, s)
    if f is None:
        p = os.path.join(dossier(), G.UNIES, G.fichier(nom, s))
        if os.path.isfile(p):
            try:
                f = charge(p)
            except RuntimeError:
                G.jette(dossier(), nom, s)
                S["dit"] = "Cette police est illisible : la choisir à nouveau"
                return
    if f is None and not en_ligne() and not os.path.isfile(os.path.join(dossier(), G.fichier(nom, s))):
        f = dans_le_projet(nom, s, brute=True)
        if f is None:
            S["dit"] = HORS_LIGNE
            return
    if f is not None:
        return _pose(f)
    t = S.get("travail")
    if t is None or not t.occupe:
        S["travail"] = G.Travail(dossier(), nom, s)     # sinon il partira quand celui-là aura fini
    elif t.voulu != S["voulu"]:
        t.stop = True
    if not bpy.app.timers.is_registered(_attend):
        bpy.app.timers.register(_attend, first_interval=.1)      # ouvrir un autre projet l'arrête


def _attend():
    t = S.get("travail")
    if t is None:
        return None
    if t.occupe:
        return .1
    S["travail"] = None
    if t.voulu != S.get("voulu"):                       # un autre nom a été cliqué entre-temps
        if S.get("voulu"):
            veut(*S["voulu"])
        return .1 if S.get("travail") else None
    f = dans_le_projet(*t.voulu, brute=True) if t.mal else None
    if f is not None:                                   # pas de réseau : celle qui est déjà dans le projet
        _pose(f)
    elif t.mal:
        S["dit"] = t.mal
        if S.get("fermee"):
            _dit(t.mal)
            _fini()
    else:
        S.pop("ici", None)
        veut(*t.voulu)
    _redessine()
    return None


def _pose(f):
    S["police"] = f.name
    if S.get("lettres"):                                # pendant l'écriture, elle ne se pose qu'à la fin
        if S.get("fermee"):
            _aux_lettres(f)
    else:
        for n, _avant in S["avant"]:
            o = bpy.data.objects.get(n)
            if o is not None and o.type == "FONT":
                o.data.font = f
    if S.get("fermee"):
        _fini()
        bpy.ops.ed.undo_push(message="Google Fonts")


def tout_de_suite(L, nom, style):
    """Sans fenêtre, depuis un script : cette police sur ces textes. Lève G.Refus, avec la raison"""
    vrai = next((n for n in G.liste() if n.lower() == nom.strip().lower()), None)
    if vrai is None:
        raise G.Refus(f"Cette police n'est pas dans Google Fonts : {nom}")
    s = next((s for s in G.liste()[vrai][1] if G.nom_style(s).lower() == style.strip().lower()), None)
    if s is None:
        raise G.Refus(f"Styles de cette police : {', '.join(map(G.nom_style, G.liste()[vrai][1]))}")
    f = dans_le_projet(vrai, s)
    if f is None:
        if not en_ligne() and s not in G.gardees(dossier()).get(vrai, ()):
            f = dans_le_projet(vrai, s, brute=True)
            if f is None:
                raise G.Refus(HORS_LIGNE)
    if f is None:
        p = G.unie(dossier(), vrai, s)
        try:
            f = charge(p)
        except RuntimeError:
            G.jette(dossier(), vrai, s)
            raise G.Refus("Cette police est illisible : la choisir à nouveau") from None
        S.clear()
    for o in L:
        o.data.font = f


def _aux_lettres(f):
    w = bpy.context.window_manager.windows[0]
    with bpy.context.temp_override(window=w):
        o = choisies.editing(bpy.context)
        if o is not None:
            choisies.change(bpy.context, o, face=None if f == o.data.font else f)


def _remet():
    for n, avant in S.get("avant", ()):
        o, f = bpy.data.objects.get(n), bpy.data.fonts.get(avant)
        if o is not None and o.type == "FONT" and f is not None:
            o.data.font = f


def _fini():
    """Les polices essayées et pas gardées s'en vont du projet ; leurs fichiers restent sur la machine"""
    if S.get("travail"):
        S["travail"].stop = True
    L = {f for f in bpy.data.fonts if f.name in S.get("miennes", ())}
    for f, servie in bpy.data.user_map(subset=L).items() if L else ():        # pas f.users : Blender en compte un de trop après l'avoir ouverte
        if not servie:
            bpy.data.fonts.remove(f)
    S.clear()


def _dit(phrase):
    with bpy.context.temp_override(window=bpy.context.window_manager.windows[0]):
        bpy.context.window_manager.popup_menu(lambda m, _c: m.layout.label(text=phrase), title="Google Fonts", icon="ERROR")


# ---------------------------------------------------------------- la fenêtre
def _nom(self):
    return self.noms[self.rang].name if 0 <= self.rang < len(self.noms) else ""


def _choisi(self, _context):
    n = _nom(self)
    if n and "avant" in S and not S.get("fermee"):
        s = G.proche(n, S.get("style", "4"))
        S["muet"] = True                                # passer par une police qui n'a qu'un style ne fait pas oublier celui qu'on voulait
        self.style = s
        S["muet"] = False
        veut(n, s)


def _style(self, _context):
    if not S.get("muet") and _nom(self) and "avant" in S:
        S["style"] = self.style
        veut(_nom(self), self.style)


def _liste_styles(self, _context):
    n = _nom(self)
    if n and n != _styles["nom"]:
        _styles.update(nom=n, L=[(s, G.nom_style(s), "") for s in G.liste()[n][1]])
    return _styles["L"]


class AK_PoliceGoogle(bpy.types.PropertyGroup):
    pass


class AK_UL_google(bpy.types.UIList):
    def draw_item(self, _context, layout, data, x, _icon, _active, _prop, _index):
        r = layout.row(align=True)
        r.label(text=x.name, translate=False, icon="CHECKMARK" if x.name in S.get("ici", ()) else "BLANK1")
        r = r.row()
        r.alignment, r.active = "RIGHT", False
        n = len(G.liste()[x.name][1])
        r.label(text=f"{n} styles" if n > 1 else "1 style")

    def filter_items(self, _context, data, prop):
        L = getattr(data, prop)
        if "ici" not in S:
            S["ici"] = set(G.gardees(dossier()))
        rang = {n: i for i, n in enumerate(G.trouve(data.cherche, "" if data.genre == "TOUT" else data.genre, S["ici"] if data.ici else None))}
        n = len(rang)
        ordre = []
        for x in L:
            i = rang.get(x.name)
            if i is None:
                i, n = n, n + 1
            ordre.append(i)
        return [self.bitflag_filter_item if x.name in rang else 0 for x in L], ordre


class AK_OT_google_font(bpy.types.Operator):
    "Choisir une police de Google Fonts sans l'installer. Elle est mise dans le projet, qui s'ouvre ensuite partout, même sans réseau"
    bl_idname = "nemo_kit.google_font"
    bl_label = "Google Fonts"
    bl_options = {"UNDO"}
    cherche: StringProperty(name="Chercher", options={"SKIP_SAVE", "TEXTEDIT_UPDATE"})
    genre: EnumProperty(name="Genre", items=[("TOUT", "Toutes", ""), *((k, v, "") for k, v in G.GENRES.items())], options={"SKIP_SAVE"})
    ici: BoolProperty(name="Déjà sur cette machine", description="Seulement les polices déjà téléchargées : elles servent sans réseau", options={"SKIP_SAVE"})
    noms: CollectionProperty(type=AK_PoliceGoogle, options={"SKIP_SAVE", "HIDDEN"})
    rang: IntProperty(name="Police", description="Cliquer pour l'essayer dans la vue", default=-1, update=_choisi, options={"SKIP_SAVE", "HIDDEN"})
    style: EnumProperty(name="Style", items=_liste_styles, update=_style, translation_context="Styles de Google Fonts", options={"SKIP_SAVE"})

    police: StringProperty(name="Nom de la police", description="Pour un script : sans fenêtre, la met tout de suite sur les textes choisis", options={"SKIP_SAVE", "HIDDEN"})
    forme: StringProperty(name="Nom du style", description="Pour un script : Regular, Bold, Light Italic…", default="Regular", options={"SKIP_SAVE", "HIDDEN"})

    @classmethod
    def poll(cls, context):
        if context.object is None or context.object.type != "FONT":
            cls.poll_message_set("Choisir d'abord un calque de texte")
            return False
        return True

    def invoke(self, context, _event):
        L = textes(context)
        if not L:
            return {"CANCELLED"}
        if S:
            _fini() if bpy.app.timers.is_registered(_attend) else S.clear()        # une police attendue depuis la fois d'avant, ou depuis un autre projet
        S.update(avant=[(o.name, o.data.font.name if o.data.font else "") for o in L], lettres=choisies.editing(context) is not None, style="4", dit="")
        _styles["nom"] = None
        for n in G.liste():
            self.noms.add().name = n
        self.ici = not en_ligne() and bool(G.gardees(dossier()))
        return context.window_manager.invoke_props_dialog(self, width=380, confirm_text="Garder")

    def draw(self, context):
        l, S["cadre"] = self.layout, context.region_popup
        r = l.row(align=True)
        r.activate_init = True
        r.prop(self, "cherche", text="", icon="VIEWZOOM", placeholder="Chercher une police")
        r = l.row(align=True)
        r.prop(self, "genre", text="")
        r.prop(self, "ici", toggle=True)
        l.template_list("AK_UL_google", "", self, "noms", self, "rang", rows=12, maxrows=12)
        r = l.row(align=True)
        r.enabled = self.rang >= 0
        r.prop(self, "style", text="Style")
        t = S.get("travail")
        if S.get("dit"):
            l.label(text=S["dit"], icon="ERROR")
        elif t and t.occupe:
            l.label(text="Téléchargement…", icon="SORTTIME")
        elif self.rang < 0:
            l.label(text="Cliquer un nom pour l'essayer dans la vue", icon="INFO")
        elif S.get("lettres"):
            l.label(text="Les lettres choisies la prendront à la fermeture", icon="INFO")
        else:
            l.label(text="La police sera mise dans le projet", icon="CHECKMARK")

    def execute(self, context):
        if self.police:
            try:
                tout_de_suite(textes(context), self.police, self.forme)
            except G.Refus as e:
                self.report({"ERROR"}, str(e))
                return {"CANCELLED"}
            return {"FINISHED"}
        if not S.get("voulu") or S.get("dit"):
            mal = S.get("dit")
            _remet()
            _fini()
            if mal:
                self.report({"WARNING"}, mal)
            return {"CANCELLED"}
        if S.get("travail"):                            # elle arrive encore : elle se posera toute seule
            S["fermee"] = True
            self.report({"INFO"}, "Téléchargement de la police : elle se pose dès qu'elle arrive")
            return {"FINISHED"}
        f = bpy.data.fonts.get(S.get("police", ""))
        if f is not None and S.get("lettres"):
            _aux_lettres(f)
        _fini()
        if T():
            T().redraw()
        return {"FINISHED"}

    def cancel(self, _context):
        _remet()
        _fini()


def bouton(l):
    l.operator_context = "INVOKE_DEFAULT"
    l.operator("nemo_kit.google_font", text="Google Fonts…", icon="WORLD")


classes = AK_PoliceGoogle, AK_UL_google, AK_OT_google_font


def register():
    for c in classes:
        bpy.utils.register_class(c)


def unregister():
    if S.get("travail"):
        S["travail"].stop = True
    S.clear()
    if bpy.app.timers.is_registered(_attend):
        bpy.app.timers.unregister(_attend)
    for c in reversed(classes):
        bpy.utils.unregister_class(c)
