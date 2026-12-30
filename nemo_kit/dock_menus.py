"""Ranger les volets par les menus : le menu Fenêtre, les dispositions, tout ce qu'on peut faire d'un volet, et leurs lignes dans la recherche."""
import bpy
from bpy.props import EnumProperty, StringProperty
from . import dispo_arbre as arbre, dispo_fournies as fournies, dispo_gestes, docking, floating, kease, onglets_cote, onglets_icones, units, voir
from .dispositions import cache, find, groupe, label, ou, ouvre, put, rend, tabs

_now, _saved = docking._now, docking._saved
menu_of = [""]                                          # le volet dont on ouvre le menu
ZONES = ("VIEW", "TIME", "KEASE")


# ---------------------------------------------------------------- commandes
class AK_OT_pane(bpy.types.Operator):
    bl_idname = "nemo_kit.pane"
    bl_label = "Volet"
    pane: StringProperty()                              # une zone : la compo, la timeline, Kease ou un groupe de volets
    do: EnumProperty(items=[("SHOW", "Afficher ou fermer", ""), ("FLOAT", "Détacher dans une fenêtre", ""), ("DOCK", "Rattacher", "")])

    @classmethod
    def description(cls, context, p):
        return {"SHOW": "Afficher ou fermer ce volet", "FLOAT": "Détacher ce volet dans sa propre fenêtre", "DOCK": "Remettre ce volet à sa place dans la fenêtre principale"}[p.do]

    def execute(self, context):
        k = self.pane
        if not units.at_space(floating.main().workspace):
            self.report({"INFO"}, "Ouvrir d'abord l'onglet Motion")
            return {"CANCELLED"}
        if k == "KEASE" and not kease.there():
            self.report({"WARNING"}, "Kease n'est pas installé ou pas activé")
            return {"CANCELLED"}
        d = docking.a_jour()
        if groupe(k) and not d["G"].get(k):
            return {"CANCELLED"}
        if self.do == "FLOAT":
            d = dispo_gestes.detache(d, ("zone", k)) or d
        elif self.do == "SHOW" and ou(d, k) is not None and k not in ("VIEW", "TIME"):
            docking.ferme(d, k)
        elif k in d["retour"]:
            rend(d, k)
        else:
            ouvre(d, k)
        docking.commit(d)
        return {"FINISHED"}


class AK_OT_arrange_pane(bpy.types.Operator):
    "Ranger ce volet ailleurs. La disposition vaut pour tous les projets"
    bl_idname = "nemo_kit.arrange_pane"
    bl_label = "Ranger un volet"
    bl_options = {"INTERNAL"}
    pane: StringProperty()
    do: StringProperty()
    tab: StringProperty()

    @classmethod
    def description(cls, context, p):
        return {"DOCK": "Remettre ce volet à sa place dans la fenêtre principale", "TOGGLE": "Afficher ce volet et le mettre devant ; s'il y est déjà, le fermer", "HIDE": "Fermer ce volet. Il revient par le menu Fenêtre"}.get(p.do, cls.__doc__)

    def execute(self, context):
        k, do = self.pane, self.do
        if k not in docking._class:
            return {"CANCELLED"}
        if do == "SHOW" or do == "TOGGLE" and not docking.en_vue(k):
            if not units.at_space(floating.main().workspace):
                self.report({"INFO"}, "Ouvrir d'abord l'onglet Motion")
                return {"CANCELLED"}
            docking.montre(k)
            return {"FINISHED"}
        d = docking.a_jour()
        d = range_(d, k, do, self.tab) or d
        docking.commit(d, None if do in {"HIDE", "TOGGLE"} else k)
        return {"FINISHED"}


def range_(d, k, do, tab=""):
    """Déplace un volet dans une disposition. Rend la nouvelle, ou None si elle a changé sur place"""
    if do in {"HIDE", "TOGGLE"}:
        cache(d, k)
        return None
    q = find(d, k)
    if q is None:
        return None
    g, t, i = q
    L = d["G"][g]
    j = L.index(t)
    if do == "FLOAT":
        return dispo_gestes.detache(d, ("volet", k))
    if do == "DOCK":
        rend(d, g)
    elif do == "OWN":
        put(d, k, g)
    elif do == "INTO":
        s = next((s for s, q in tabs(d) if q[0] == tab), None)
        if s:
            put(d, k, s, tab)
    elif do in ("L", "R"):
        put(d, k, do)
        if ou(d, do) is None:
            ouvre(d, do)
    elif do in ("UP", "DOWN"):
        put(d, k, g, t[0], max(0, i - 1) if do == "UP" else min(len(t[1]), i + 2))
    elif do in ("TAB_UP", "TAB_DOWN"):
        L.insert(max(0, j + (-1 if do == "TAB_UP" else 1)), L.pop(j))
    return None


class AK_OT_layout(bpy.types.Operator):
    "Disposition des volets"
    bl_idname = "nemo_kit.layout"
    bl_label = "Disposition"
    do: EnumProperty(items=[("LOAD", "Changer de disposition", ""), ("RESET", "Revenir à la disposition enregistrée", ""), ("SAVE", "Enregistrer les changements", ""), ("DROP", "Supprimer une disposition", ""),
                            ("SWAP", "Échanger les deux colonnes", ""), ("BAR", "Barre d'outils", "")])
    name: StringProperty()

    @classmethod
    def description(cls, context, p):
        return {"LOAD": "Passer à cette disposition. Celle qu'on quitte garde ce qu'on y a changé",
                "RESET": "Remettre les volets, leurs tailles et les fenêtres comme ils étaient au dernier enregistrement de cette disposition",
                "SAVE": "La disposition en cours sera désormais celle qu'on voit",
                "SWAP": "Projet et Effets à droite, Propriétés à gauche, et inversement"}.get(p.do, cls.__doc__)

    def execute(self, context):
        if self.do == "LOAD":
            docking.choisit(self.name)
        elif self.do == "RESET":
            docking.revient()
        elif self.do == "SAVE":
            docking.enregistre()
            self.report({"INFO"}, "Changements enregistrés dans la disposition")
        elif self.do == "DROP":
            docking.supprime(self.name)
        else:
            d = docking.a_jour()
            if self.do == "BAR":
                d["bar"] = self.name
            else:
                d["arbre"] = arbre.echange(d["arbre"], "L", "R")
            docking.commit(d)
        return {"FINISHED"}


class AK_OT_layout_save(bpy.types.Operator):
    "Enregistrer la disposition sous un nom, pour tous les projets : volets, tailles, onglets, fenêtres"
    bl_idname = "nemo_kit.layout_save"
    bl_label = "Enregistrer la disposition sous"
    name: StringProperty(name="Nom", default="Ma disposition")

    def invoke(self, context, event):
        return context.window_manager.invoke_props_dialog(self, width=280, confirm_text="Enregistrer")

    def draw(self, context):
        self.layout.prop(self, "name")

    def execute(self, context):
        n = self.name.strip().lstrip("@")               # « @ » marque les dispositions fournies
        if not n:
            return {"CANCELLED"}
        docking.enregistre(n)
        self.report({"INFO"}, f"Disposition enregistrée : {n}")
        return {"FINISHED"}


# ---------------------------------------------------------------- le menu d'un volet
def _op(l, k, do, text, icon="BLANK1", **more):
    o = l.operator("nemo_kit.arrange_pane", text=text, icon=icon)
    o.pane, o.do = k, do
    for n, v in more.items():
        setattr(o, n, v)


def _which(context):
    k = getattr(context, "ak_pane", None)
    return k if isinstance(k, str) else getattr(k, "string", "") or menu_of[0]


class AK_MT_pane(bpy.types.Menu):
    """Tout ce qu'on peut faire d'un volet"""
    bl_label = "Volet"

    def draw(self, context):
        k = _which(context)
        l, q = self.layout, find(_now, k)
        if k not in docking._class:
            return
        l.label(text=label(k))
        l.separator()
        if q is None:
            _op(l, k, "SHOW", "Afficher")
            return
        g, t, i = q
        if ou(_now, g):
            _op(l, k, "DOCK", "Rattacher", "FULLSCREEN_EXIT")
        else:
            _op(l, k, "FLOAT", "Détacher dans une fenêtre", "WINDOW")
        for s, n in (("L", "Passer dans la colonne de gauche"), ("R", "Passer dans la colonne de droite")):
            if s != g:
                _op(l, k, s, n)
        if len(t[1]) > 1:
            _op(l, k, "OWN", "Mettre dans son propre onglet")
        l.context_string_set("ak_pane", k)
        l.menu("AK_MT_pane_into", icon="BLANK1")
        L, j = _now["G"][g], _now["G"][g].index(t)
        for do, n, icon, on in (("UP", "Monter", "TRIA_UP", i > 0), ("DOWN", "Descendre", "TRIA_DOWN", i < len(t[1]) - 1)) if len(t[1]) > 1 else ():
            c = l.column()
            c.enabled = on
            _op(c, k, do, n, icon)
        for do, n, on in (("TAB_UP", "Monter l'onglet", j > 0), ("TAB_DOWN", "Descendre l'onglet", j < len(L) - 1)) if len(L) > 1 else ():
            c = l.column()
            c.enabled = on
            _op(c, k, do, n)
        l.separator()
        _op(l, k, "HIDE", "Fermer", "X")
        l.menu("AK_MT_layout", icon="BLANK1")


class AK_MT_pane_into(bpy.types.Menu):
    bl_label = "Ranger avec"

    def draw(self, context):
        k, last = _which(context), None
        for s, t in tabs(_now):
            if k not in t[1]:
                if last and last != s:
                    self.layout.separator()
                last = s
                _op(self.layout, k, "INTO", t[0], tab=t[0])


class AK_MT_pane_move(bpy.types.Menu):
    bl_label = "Déplacer un volet"

    def draw(self, context):
        for s, t in tabs(_now):
            for k in t[1]:
                r = self.layout.row()
                r.context_string_set("ak_pane", k)
                r.menu("AK_MT_pane", text=label(k), icon="BLANK1")


# ---------------------------------------------------------------- les dispositions
def _nom(l, n, **k):
    """Une ligne pour une disposition ; le nom choisi par l'utilisateur ne se traduit pas"""
    o = l.operator("nemo_kit.layout", text=fournies.titre(n), translate=n in fournies.FOURNIES, **k)
    o.do, o.name = "LOAD", n


class AK_MT_layout(bpy.types.Menu):
    bl_label = "Disposition"

    def draw(self, context):
        l, n = self.layout, docking._nom[0]
        l.operator_context = "INVOKE_DEFAULT"

        def line(do, name, text, icon="BLANK1", on=True):
            r = l.row()
            r.enabled = on
            o = r.operator("nemo_kit.layout", text=text, icon=icon)
            o.do, o.name = do, name
        for q in fournies.noms_de(_saved):
            _nom(l, q, icon="CHECKMARK" if q == n else "BLANK1")
        l.separator()
        line("RESET", "", "Revenir à la disposition enregistrée", "LOOP_BACK", docking.changee(n))
        line("SAVE", "", "Enregistrer les changements", on=docking.changee(n))
        l.operator("nemo_kit.layout_save", text="Enregistrer sous…", icon="ADD")
        if n not in fournies.FOURNIES:
            line("DROP", n, "Supprimer cette disposition", "TRASH")
        elif "garde" in _saved.get(n, ()):
            line("DROP", n, "Remettre celle d'origine", "TRASH")
        l.separator()
        line("SWAP", "", "Échanger les deux colonnes", on={"L", "R"} <= set(arbre.feuilles(_now["arbre"] or "")))
        l.menu("AK_MT_pane_move", icon="BLANK1")
        for k, t in (("LEFT", "Barre d'outils à gauche"), ("TOP", "Barre d'outils en haut"), ("RIGHT", "Barre d'outils à droite")):
            line("BAR", k, t, "CHECKMARK" if _now["bar"] == k else "BLANK1")
        l.separator()
        l.operator("nemo_kit.tabs_icons", icon="CHECKMARK" if onglets_icones.actif() else "BLANK1")
        l.operator("nemo_kit.tabs_left", icon="CHECKMARK" if onglets_cote.actif() else "BLANK1")


def barre(l, context):
    """En haut à droite de la fenêtre : le nom des dispositions, un clic en change ; la flèche ouvre leur menu"""
    if not units.at_space(context.workspace) or not _now:
        return
    L, n = fournies.noms_de(_saved), docking._nom[0]
    place = int((context.window.width / context.preferences.system.ui_scale - 1080) / 78)
    r = l.row(align=True)
    vus = L[:max(1, place)]
    for q in vus if n in vus else [*vus[:-1], n]:
        _nom(r, q, depress=q == n)
    r.menu("AK_MT_layout", text="", icon="DOWNARROW_HLT")


# ---------------------------------------------------------------- le menu Fenêtre
def viewers():
    """Les viewers en plus, où qu'ils soient ouverts"""
    return [k for n in (_now["arbre"], *(f["a"] for f in _now["fen"])) if n is not None for k in arbre.feuilles(n) if voir.est(k)]


class AK_MT_detach(bpy.types.Menu):
    bl_label = "Détacher dans une fenêtre"

    def draw(self, context):
        for k in (*ZONES, *viewers(), *(g for g, L in _now["G"].items() if L)):
            if k != "KEASE" or kease.there():
                on = bool(any(k in arbre.feuilles(f["a"]) for f in _now["fen"]))
                n = docking.nomme(k)
                o = self.layout.operator("nemo_kit.pane", text=f"Rattacher : {n}" if on else n, icon="WINDOW", translate=False)
                o.pane, o.do = k, "DOCK" if on else "FLOAT"


def menu(l):
    """Lignes du menu Fenêtre : la disposition, puis tous les volets. Coché : ouvert ; un clic le met devant, un deuxième le ferme"""
    l.menu("AK_MT_layout")
    l.menu("AK_MT_detach")
    l.separator()
    l.operator("nemo_kit.voir", text="Nouveau viewer", icon="BLANK1").do = "NEW"
    for k in viewers():
        o = l.operator("nemo_kit.pane", text=docking.nomme(k), icon="CHECKMARK", translate=False)
        o.pane, o.do = k, "SHOW"
    l.separator()
    if kease.there():
        o = l.operator("nemo_kit.pane", text="Kease", icon="CHECKMARK" if ou(_now, "KEASE") is not None else "BLANK1")
        o.pane, o.do = "KEASE", "SHOW"
    for k in sorted((k for k, c in docking._class.items() if not getattr(c, "eteint", bool)()), key=lambda k: label(k).lower()):
        q = find(_now, k)
        coche = "CHECKMARK" if q and ou(_now, q[0]) is not None else "BLANK1"
        if k == "AK_PT_controls" and not docking.en_vue(k):         # cette commande-là a une touche, que le menu montre
            l.operator("nemo_kit.show_effects", text=label(k), icon=coche)
        else:
            _op(l, k, "TOGGLE", label(k), coche)


FIND = [(n, "Workspace, disposition, panneaux, volets, ranger, colonnes, " + e, "nemo_kit.layout", {"do": do, "name": v}, 0) for do, v, n, e in (
    ("RESET", "", "Revenir à la disposition enregistrée", "reset workspace, reset layout, réinitialiser"), ("SAVE", "", "Enregistrer les changements de la disposition", "save changes to this workspace"), ("SWAP", "", "Échanger les deux colonnes", "swap columns, gauche, droite"),
    ("BAR", "TOP", "Barre d'outils en haut", "toolbar top"), ("BAR", "LEFT", "Barre d'outils à gauche", "toolbar left"), ("BAR", "RIGHT", "Barre d'outils à droite", "toolbar right"))]
FIND += [(f"Disposition : {t}", "workspace, layout, espace de travail, " + e, "nemo_kit.layout", {"do": "LOAD", "name": k}, 0) for (k, (t, _f)), e in zip(fournies.FOURNIES.items(), ("default, essentials", "timeline, easing", "text, typography", "paint, draw, dessin", "small screen, laptop, portable"))]
FIND.append(("Enregistrer la disposition sous…", "save as new workspace, save layout, panneaux, volets", "nemo_kit.layout_save", {}, 0))
FIND += onglets_icones.FIND + onglets_cote.FIND


classes = (AK_OT_pane, AK_OT_arrange_pane, AK_OT_layout, AK_OT_layout_save, AK_MT_pane, AK_MT_pane_into, AK_MT_pane_move, AK_MT_layout, AK_MT_detach)


def register():
    for c in classes:
        bpy.utils.register_class(c)


def unregister():
    for c in reversed(classes):
        bpy.utils.unregister_class(c)
