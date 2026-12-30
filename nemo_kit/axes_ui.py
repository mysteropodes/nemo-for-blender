"""Le volet « Police variable » : choisir les axes d'un texte, les régler, les animer. Une police de Google Fonts qui a plusieurs graisses s'y règle aussi, une fois ses graisses téléchargées."""
import re
import bpy
from bpy.props import EnumProperty, StringProperty
from . import axes, fx, panes, police_variable, polices_google as G, polices_google_ui
from .reperes import T, in_comp

S = {}                                                  # le téléchargement en cours : {"police", "calques", "ici", "travaux"}


def google(f):
    """(nom, style, graisses à demander) quand cette police vient de Google Fonts et que sa famille a plusieurs graisses"""
    if f is None:
        return None
    n = re.split(r"[/\\]", f.filepath)[-1]
    for nom, (_g, L) in G.liste().items():
        if n.startswith(nom.replace(" ", "") + "-"):
            for s in L:
                if G.fichier(nom, s) == n:
                    autres = [int(q[0]) for q in L if q[1:] == s[1:] and q != s]
                    voulues = {min(autres), max(autres), *(g for g in (4, 7) if g in autres)} if autres else ()
                    return (nom, s, sorted(voulues)) if voulues else None
    return None


def possible(f, tag="wght"):
    """Cet axe peut-il se régler sur cette police ? « google » : oui, une fois ses graisses là"""
    if tag in {a[0] for a in axes.lus(f)}:
        return True
    return "google" if tag == "wght" and google(f) else False


def textes(context):
    return [o for o in polices_google_ui.textes(context) if o.get("ak_calque")]


# ---------------------------------------------------------------- les graisses de Google Fonts
def _demande(o, suite=None):
    """Va chercher les graisses de cette police, puis règle la graisse des calques → une phrase quand c'est impossible"""
    f = o.data.font
    nom, s, L = google(f)
    if S:
        return "Un téléchargement est déjà en cours"
    if polices_google_ui.unie(f):                       # ses points ne sont plus ceux de sa famille : on repart du fichier de Google
        L = [*L, int(s[0])]
    if not polices_google_ui.en_ligne() and any(f"{g}{s[1:]}" not in G.gardees(polices_google_ui.dossier()).get(nom, ()) for g in L):
        return "L'accès au réseau est coupé dans les préférences de Blender"
    S.update(police=f.name, calques=[o.name], ici=int(s[0]) * 100, suite=suite, travaux={g * 100: G.Travail(polices_google_ui.dossier(), nom, f"{g}{s[1:]}", G.prend) for g in L}, dit="")
    bpy.app.timers.register(_attend, first_interval=.1)
    return ""


def _attend():
    if any(t.occupe for t in S["travaux"].values()):
        return .2
    f, autres = bpy.data.fonts.get(S["police"]), {}
    try:
        for g, t in S["travaux"].items():
            if t.mal:
                raise police_variable.Refus(t.mal)
            with open(t.chemin, "rb") as q:
                autres[g] = q.read()
        if f is not None:
            L = [o for o in (bpy.data.objects.get(n) for n in S["calques"]) if o is not None and o.data.font == f]
            if autres.pop(S["ici"], None):
                f = bpy.data.fonts.load(S["travaux"][S["ici"]].chemin, check_existing=True)
                if not f.packed_file:
                    f.pack()
            axes.famille(f, S["ici"], autres)
            for o in L:
                o.data.font = f
                if axes.ajoute(o, "wght"):
                    fx.rebuild(o)
                if S["suite"]:
                    S["suite"](o)
            _montre(L)
            bpy.ops.ed.undo_push(message="Régler la graisse")
        S.clear()
    except (police_variable.Refus, OSError) as e:
        dit = str(e)
        S.clear()
        mal["dit"] = dit
    for w in bpy.context.window_manager.windows:
        for a in w.screen.areas:
            a.tag_redraw()
    return None


mal = {"dit": ""}


def _montre(L):
    t = T()
    for o in L if t else ():
        t.show(o, set(t.shown(o)) | set(axes.montres(o)))
    if t:
        t.redraw()


def demande(o, tag, suite=None):
    """Rend cet axe réglable sur ce calque ; suite(o) est appelée quand il l'est. → une phrase quand c'est impossible"""
    mal["dit"] = ""
    p = possible(o.data.font, tag)
    if p == "google":
        return _demande(o, suite)
    if not p:
        return "Cette police n'a pas cet axe"
    try:
        if axes.ajoute(o, tag):
            fx.rebuild(o)
    except police_variable.Refus as e:
        return str(e)
    if suite:
        suite(o)
    _montre([o])
    return ""


class AK_OT_axe(bpy.types.Operator):
    "Régler un axe de la police sur les textes choisis"
    bl_idname = "nemo_kit.axe"
    bl_label = "Axe de la police"
    bl_options = {"REGISTER", "UNDO"}
    do: EnumProperty(items=[("ADD", "Régler cet axe", "Il a ensuite sa ligne et son chronomètre dans la timeline"), ("REMOVE", "Ne plus régler cet axe", "Le texte reprend le dessin de départ de la police")])
    tag: StringProperty(default="wght")

    @classmethod
    def description(cls, context, p):
        return p.bl_rna.properties["do"].enum_items[p.do].description

    @classmethod
    def poll(cls, context):
        return context.mode == "OBJECT" and context.object is not None and context.object.type == "FONT" and bool(context.object.get("ak_calque"))

    def execute(self, context):
        dit = ""
        for o in textes(context):
            if self.do == "ADD":
                dit = demande(o, self.tag) or dit
            elif self.tag in axes.choix(o):
                axes.regle(o, [t for t in axes.choix(o) if t != self.tag])
                fx.rebuild(o)
        if dit:
            self.report({"WARNING"}, dit)
        if T():
            T().redraw()
        return {"FINISHED"}


class _Axes:
    bl_space_type, bl_region_type, bl_category = "NLA_EDITOR", "UI", "Texte"
    bl_label = "Police variable"
    bl_order = 19

    @classmethod
    def poll(cls, context):
        from . import docking
        return (context.area.type == "VIEW_3D" or docking.here(cls, context)) and in_comp(context.scene)

    def draw(self, context):
        o, l = context.object, self.layout
        if o is None or o.type != "FONT" or not o.select_get():
            l.label(text="Sélectionner un calque texte")
            return
        f, L = o.data.font, axes.choix(o)
        c = l.column(align=True)
        for t in L:
            self.ligne(c, o, t)
        reste = [a for a in axes.lus(f) if a[0] not in L]
        if reste:
            g = l.grid_flow(columns=2, even_columns=True, align=True)
            for a in reste:
                b = g.operator("nemo_kit.axe", text=a[1], icon="ADD")
                b.do, b.tag = "ADD", a[0]
        elif not L:
            if S:
                l.label(text="Téléchargement…", icon="SORTTIME")
            elif google(f):
                b = l.operator("nemo_kit.axe", text="Régler la graisse", icon="ADD")
                b.do, b.tag = "ADD", "wght"
            else:
                c.active = False
                c.label(text="Cette police n'a qu'un dessin.")
                c.label(text="Une police variable a des axes à régler.")
        if mal["dit"]:
            l.label(text=mal["dit"], icon="ERROR")

    @staticmethod
    def ligne(c, o, t):
        p = f'["{axes.TETE}{t}"]'
        on = bool(T().curves_for(o, p))

        def montre(r):
            r.operator("nemo_kit.stopwatch", text="", icon="PREVIEW_RANGE", emboss=on, depress=on).path = p
        r = panes.line(c, axes.nom(p), montre)
        r.prop(o, p, text="", slider=True)
        b = r.operator("nemo_kit.axe", text="", icon="X", emboss=False)
        b.do, b.tag = "REMOVE", t


class AK_PT_axes(_Axes, bpy.types.Panel):
    bl_idname = "AK_PT_axes"


class AK_PT_axes_3d(_Axes, bpy.types.Panel):
    bl_idname, bl_space_type = "AK_PT_axes_3d", "VIEW_3D"


FIND = [("Régler la graisse", "Variable font, weight axis, police variable, gras, épaisseur des lettres", "nemo_kit.axe", {"do": "ADD", "tag": "wght"}, 0),
        ("Régler la largeur des lettres", "Variable font, width axis, police variable, condensé, étendu", "nemo_kit.axe", {"do": "ADD", "tag": "wdth"}, 0)]
classes = AK_OT_axe, AK_PT_axes, AK_PT_axes_3d


def register():
    for c in classes:
        bpy.utils.register_class(c)


def unregister():
    if bpy.app.timers.is_registered(_attend):
        bpy.app.timers.unregister(_attend)
    for t in S.get("travaux", {}).values():
        t.stop = True
    S.clear()
    for c in reversed(classes):
        bpy.utils.unregister_class(c)
