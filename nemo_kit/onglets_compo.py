"""Les onglets des compos, au-dessus de la timeline. Ils ne prennent que la place qui leur revient : la lecture reste toujours visible, le reste des onglets est dans un menu.
Clic droit sur un onglet : le fermer, fermer les autres, ceux de droite, ou tous. Fermer un onglet n'efface rien : la compo reste dans le projet, et l'ouvrir remet son onglet."""
import bpy
from bpy.props import EnumProperty, StringProperty
from . import comp_ui, gfx, panes

FERME = "ak_onglet_ferme"                              # sur la scène : son onglet est fermé
MARGE, LARGE, MOINS = 30, 160, 200                     # en points : autour d'un nom ; un nom, quand la place manque ; la place qui reste toujours aux onglets
SUITE = 420                                            # retour, flèche, plus, temps et lecture, puis les boutons du bout
CLES, GRAPHE = 270, 330                                # les outils des clés choisies, gardés même absents pour que rien ne bouge ; les réglages du graphe
_debut = {}                                            # {zone : le premier onglet montré}


def ouverts(ici):
    """Les compos qui ont leur onglet. Celle qu'on regarde l'a toujours"""
    return [c for c in comp_ui.comps() if c == ici or not c.get(FERME)]


def fermes(ici):
    return [c for c in comp_ui.comps() if c != ici and c.get(FERME)]


def fenetre(L, ici, place, debut=0):
    """Quels onglets montrer : (premier, après le dernier). L : leurs largeurs. Celui d'« ici » est dedans, et rien ne glisse sans raison"""
    n, debut = len(L), max(0, min(debut, len(L) - 1, ici))
    while debut < ici and sum(L[debut:ici + 1]) > place:
        debut += 1
    while debut and sum(L[debut - 1:]) <= place:        # des onglets viennent de se fermer : ceux de gauche reprennent la place
        debut -= 1
    fin = debut + 1
    while fin < n and (fin <= ici or sum(L[debut:fin + 1]) <= place):
        fin += 1
    return debut, fin


def montres(context, area, dedans=()):
    """Les onglets à dessiner dans cette timeline : ([(compo, nom écrit, largeur en points)], combien n'ont pas la place). dedans : les noms des dossiers ouverts, écrits après la compo"""
    s, u = context.scene, context.preferences.system.ui_scale or 1      # 0 sans fenêtre
    mesure = lambda t: gfx.width(t, 11 * u) / u + MARGE
    Q = [(c, c.name, mesure(c.name)) for c in ouverts(s)]
    ici = next((i for i, q in enumerate(Q) if q[0] == s), 0)
    place = max(MOINS, area.width / u - SUITE - CLES - (GRAPHE if s.ak_graph else 0)) - sum(map(mesure, dedans))
    if sum(q[2] for q in Q) <= place:
        return Q, 0
    Q = [(c, t, mesure(t)) for c, t in ((c, gfx.fit(n, 11 * u, LARGE * u)) for c, n, _l in Q)]
    k = area.as_pointer()
    a, b = fenetre([q[2] for q in Q], ici, place, _debut.get(k, 0))
    _debut[k] = a
    return Q[a:b], len(Q) - (b - a)


def dessine(l, context, up):
    """La rangée d'onglets, dans l'en-tête de la timeline. up : la compo où celle-ci est posée"""
    from . import keybar
    s = context.scene
    chemin = []
    if s.ak_dans:                                       # le chemin jusqu'au dossier ouvert seul
        from .dossier import inside
        d = inside(s)
        chemin = [x for x in s.collection.children_recursive if d and (x == d or d in x.children_recursive)]
    Q, reste = montres(context, context.area, [k.name for k in chemin])
    menu = reste or fermes(s)
    r = keybar.left(l, context, 11.2, 2.7 + sum(q[2] for q in Q) / 20 + (6 if chemin else 0) + (2 if menu else 0))
    r.alignment = "LEFT"
    if up:
        r.operator("nemo_kit.comp", text="", icon="LOOP_BACK").do = "BACK"
    for c, nom, _large in Q:
        r.operator("nemo_kit.open_comp", text=nom, translate=False, depress=c == s and not s.ak_dans).name = c.name
        for k in chemin if c == s else ():
            b = r.operator("nemo_kit.folder", text=k.name, icon="RIGHTARROW", depress=k == d, translate=False)
            b.do, b.name = "ENTER", k.name
    if menu:
        r.menu("AK_MT_onglets", text=f"+{reste}" if reste else "", icon="NONE" if reste else "DOWNARROW_HLT", translate=False)
    r.operator_context = "INVOKE_DEFAULT"
    r.operator("nemo_kit.comp_new", text="", icon="ADD")


QUOI = (("CLOSE", "Fermer l'onglet", "Ferme cet onglet. La compo reste dans le projet"),
        ("OTHERS", "Fermer les autres onglets", "Ne garde que cet onglet. Les compos restent dans le projet"),
        ("RIGHT", "Fermer les onglets à droite", "Ferme les onglets qui suivent celui-ci. Les compos restent dans le projet"),
        ("ALL", "Fermer tous les onglets", "Ne garde que la compo affichée : la timeline en montre toujours une. Les compos restent dans le projet"))


def vises(do, s, ici):
    """Les compos dont l'onglet se ferme, quand on demande « do » sur celui de s"""
    L = ouverts(ici)
    if s not in L:
        return []
    return {"CLOSE": [s] if len(L) > 1 else [], "OTHERS": [c for c in L if c != s], "RIGHT": L[L.index(s) + 1:], "ALL": [c for c in L if c != ici]}[do]


class AK_OT_comp_tabs(bpy.types.Operator):
    "Fermer des onglets de compos, sans rien effacer"
    bl_idname = "nemo_kit.comp_tabs"
    bl_label = "Fermer des onglets"
    bl_options = {"UNDO"}
    do: EnumProperty(items=QUOI, options={"SKIP_SAVE"})
    name: StringProperty(description="La compo de l'onglet visé ; vide : celle qui est ouverte", options={"SKIP_SAVE"})

    @classmethod
    def description(cls, context, p):
        return p.bl_rna.properties["do"].enum_items[p.do].description

    @classmethod
    def poll(cls, context):
        return bool(context.scene and context.scene.get("ak_compo"))

    def execute(self, context):
        ici = context.scene
        s = bpy.data.scenes.get(self.name) if self.name else ici
        V, L = vises(self.do, s, ici), ouverts(ici)
        if not V:
            self.report({"INFO"}, "Aucun autre onglet à fermer")
            return {"CANCELLED"}
        if ici in V:                                    # l'onglet affiché se ferme : son voisin prend la place
            i = L.index(ici)
            va = s if s not in V else (L[i + 1:] or L[:i][::-1])[0]
            bpy.ops.nemo_kit.open_comp(name=va.name)
        for c in V:
            c[FERME] = True
        for w in context.window_manager.windows:
            for a in w.screen.areas:
                if a.type == "DOPESHEET_EDITOR":
                    a.tag_redraw()
        return {"FINISHED"}


def lignes(l, context, s):
    """Les quatre façons de fermer, pour l'onglet de s"""
    for k, nom, _d in QUOI:
        r = l.row()
        r.enabled = bool(vises(k, s, context.scene))
        o = r.operator("nemo_kit.comp_tabs", text=nom, icon="X" if k == "CLOSE" else "NONE")
        o.do, o.name = k, s.name


class AK_MT_onglets(bpy.types.Menu):
    "Toutes les compos ouvertes, et celles dont l'onglet est fermé"
    bl_label = "Onglets des compos"

    def draw(self, context):
        l, s = self.layout, context.scene
        for titre, L in (("Onglets ouverts", ouverts(s)), ("Onglets fermés", fermes(s))):
            if L:
                l.label(text=titre)
                q = l.column_flow(columns=1 + (len(L) - 1) // 25)
                for c in L:
                    q.operator("nemo_kit.open_comp", text=c.name, icon="CHECKMARK" if c == s else "SEQUENCE", translate=False).name = c.name
                l.separator()
        r = l.row()
        r.enabled = bool(vises("ALL", s, s))
        r.operator("nemo_kit.comp_tabs", text="Fermer tous les onglets").do = "ALL"


def _droit(self, context):
    """Clic droit sur un onglet : à la suite des lignes que Blender met toujours"""
    o = getattr(context, "button_operator", None)
    if o is None or o.bl_rna.identifier != "NEMO_KIT_OT_open_comp" or not context.area or context.area.type != "DOPESHEET_EDITOR":
        return
    s = bpy.data.scenes.get(o.name)
    if s:
        self.layout.separator()
        lignes(self.layout, context, s)


def rouvre():
    """Une compo ouverte, d'où que ce soit, retrouve son onglet pour de bon"""
    for w in bpy.context.window_manager.windows:
        if w.scene.get(FERME):
            del w.scene[FERME]


FIND = [(n, "Close tab, close other tabs, close tabs to the right, close all, onglet, compo, trop de compos", "nemo_kit.comp_tabs", {"do": k}, 0) for k, n, _d in QUOI]
classes = (AK_OT_comp_tabs, AK_MT_onglets)


def register():
    for c in classes:
        bpy.utils.register_class(c)
    panes.veille.append(rouvre)
    if hasattr(bpy.types, "UI_MT_button_context_menu"):
        bpy.types.UI_MT_button_context_menu.prepend(_droit)


def unregister():
    if hasattr(bpy.types, "UI_MT_button_context_menu"):
        bpy.types.UI_MT_button_context_menu.remove(_droit)
    panes.veille.remove(rouvre)
    _debut.clear()
    for c in reversed(classes):
        bpy.utils.unregister_class(c)
