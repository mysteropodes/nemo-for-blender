"""Dans « Propriétés », quand un objet de la scène 3D est choisi : son opacité, douze aspects en images et les quelques réglages de sa matière, chacun avec son chronomètre.
Les images de icons/matieres sont faites avec les mêmes matières."""
import os
import bpy
import bpy.utils.previews
from bpy.props import EnumProperty, StringProperty
from . import compo_objet_ui, decor_objets, fx, fx_cartes as cartes, fx_pile, fx_table_3d as table, matiere3d, matiere3d_aspects as aspects, matiere3d_projet as projet
from .decor_marques import modele
from .reperes import OPA, T

DOSSIER = os.path.join(os.path.dirname(__file__), "icons", "matieres")
_pics = [None]
PAR_LIGNE = 4


def _pris(context):
    """Les objets de la scène 3D qu'on a choisis, sinon les modèles importés parmi les calques choisis"""
    return decor_objets.pris(context.scene) or sorted((o for o in context.selected_objects if modele(o)), key=lambda o: o == context.object)


class AK_OT_matiere(bpy.types.Operator):
    "Changer la matière des objets 3D choisis"
    bl_idname = "nemo_kit.matiere"
    bl_label = "Matière d'un objet 3D"
    bl_options = {"REGISTER", "UNDO"}
    do: EnumProperty(items=[("ASPECT", "Donner cet aspect. Si la matière est animée, des clés se posent ici : on passe en douceur d'un aspect à l'autre", ""), ("ORIGINE", "Retirer nos réglages : l'objet reprend sa matière", ""),
                            ("PROJET", "Donner cette matière faite dans Blender, avec tous ses nœuds", ""), ("NOEUDS", "Ouvrir sa matière dans l'éditeur de nœuds de Blender, à côté de la compo. L'image suit", ""),
                            ("OPACITE", "Régler l'opacité de l'objet, et de ce qu'il porte", "")])
    cle: StringProperty()

    @classmethod
    def description(cls, context, p):
        return p.bl_rna.properties["do"].enum_items[p.do].name

    @classmethod
    def poll(cls, context):
        return context.mode == "OBJECT" and bool(_pris(context))

    def execute(self, context):
        if self.do == "NOEUDS":
            return self.noeuds(context)
        m = bpy.data.materials.get(self.cle) if self.do == "PROJET" else None
        for o in _pris(context):
            if self.do == "PROJET":
                if m is None:
                    return {"CANCELLED"}
                projet.pose(o, m)
                p = matiere3d.porteur(o)
                if p is not None and aspects.numero(p) is not None:
                    self.report({"INFO"}, f"« {p.name} » donne sa matière à ce qu'il porte : elle passe devant celle-ci")
            elif self.do == "OPACITE":
                T().prepare_opacity(o)
            elif self.do == "ASPECT":
                if self.cle not in table.ASPECTS:
                    return {"CANCELLED"}
                aspects.aspect(context, o, self.cle)
            else:
                aspects.retire(o)
                projet.reprend(o)
        T().redraw()
        return {"FINISHED"}

    def noeuds(self, context):
        """Une fenêtre à part, sur les nœuds de cette matière. Elle reste sur elle : le calque qu'on choisit ensuite n'y change rien"""
        L = projet.portees(_pris(context)[-1])
        if not L or bpy.app.background:
            self.report({"INFO"}, "Cet objet n'a pas encore de matière de Blender")
            return {"CANCELLED"}
        W = context.window_manager.windows
        la = {w.as_pointer() for w in W}
        bpy.ops.wm.window_new()
        w = next((w for w in W if w.as_pointer() not in la), None)
        if w is None:
            return {"CANCELLED"}
        a = max(w.screen.areas, key=lambda a: a.width * a.height)
        a.ui_type = "ShaderNodeTree"
        e = a.spaces.active
        e.shader_type, e.pin = "OBJECT", True
        e.node_tree = next((m for m in L if m.name == self.cle), L[0]).node_tree
        return {"FINISHED"}


def _opacite(c, o, t):
    r = c.row(align=True)
    on = cartes.watch(r, o, [OPA], t)
    s = r.split(factor=cartes.NAME, align=True)
    s.label(text="Opacité")
    s.prop(o, "ak_opacity", text="", slider=True)
    cartes.tail(r, o, [OPA], on, t)


def _galerie(l, context, porte):
    large = context.region.width / (20 * context.preferences.system.ui_scale)
    haut, c, K = min(6.0, max(2.0, (large - 2.4) / PAR_LIGNE)), l.column(align=True), list(table.ASPECTS)
    for a in range(0, len(K), PAR_LIGNE):
        r = c.row(align=True)
        for k in K[a:a + PAR_LIGNE]:
            q, pic = r.column(align=True), _pics[0].get(k) if _pics[0] else None
            q.template_icon(pic.icon_id if pic else 0, scale=haut)
            b = q.operator("nemo_kit.matiere", text=table.ASPECTS[k][0], depress=k == porte)
            b.do, b.cle = "ASPECT", k


class AK_MT_matieres(bpy.types.Menu):
    "Poser sur l'objet une matière du projet, faite avec les nœuds de Blender"
    bl_label = "Matières du projet"

    def draw(self, context):
        for m in projet.liste():
            b = self.layout.operator("nemo_kit.matiere", text=m.name, icon_value=self.layout.icon(m), translate=False)
            b.do, b.cle = "PROJET", m.name


def _projet(l, o, nue):
    """Les matières faites dans Blender : en poser une, ou ouvrir la sienne dans ses nœuds"""
    L, r = projet.portees(o), l.row(align=True)
    m = L[0] if len(L) == 1 and nue else None
    r.menu("AK_MT_matieres", text=m.name if m else "Matières du projet", translate=m is None, **({"icon_value": l.icon(m)} if m else {"icon": "MATERIAL"}))
    if L:
        b = r.operator("nemo_kit.matiere", text="", icon="NODETREE")
        b.do, b.cle = "NOEUDS", L[0].name


def dessine(l, context, P):
    """P : les objets 3D choisis. On règle le dernier ; un aspect va à tous"""
    o, t = P[-1], T()
    if not modele(o):
        l.label(text=o.name if len(P) == 1 else f"{len(P)} objets 3D", icon="OBJECT_DATA", translate=False)
    if not matiere3d.corps(o):                          # une lumière, une caméra, un vide qui ne porte rien
        c = l.column()
        c.active = False
        c.label(text="Ses réglages sont dans la timeline")
        return
    l.context_pointer_set("object", o)                  # le chronomètre et les flèches règlent cet objet, pas le calque
    if not modele(o):                                   # celle d'un calque est déjà au-dessus, avec sa place
        _opacite(l.column(align=True), o, t)
        l.separator(factor=.5)
    i, p = aspects.numero(o), matiere3d.porteur(o)
    r = l.row(align=True)
    if i is not None:                                   # un seul chronomètre pour toute la matière : c'est elle qu'on anime, pas neuf réglages
        P = [q for q in fx_pile.paths(o) if q.startswith(f'["fx{i}_')]
        on = cartes.watch(r, o, P, t)
    r.label(text="Matière")
    if i is not None:
        cartes.tail(r, o, P, on, t)
    _galerie(l, context, aspects.porte(o))
    _projet(l, o, i is None)
    if not modele(o):
        compo_objet_ui.ligne(l, o)
    if i is None:
        c = l.column()
        c.active = False
        c.label(text=f"Suit celle de « {p.name} »" if p is not None else "Une matière de Blender" if projet.posee(o) else "Sa matière d'origine", translate=p is None)
        if projet.posee(o):
            l.operator("nemo_kit.matiere", text="Reprendre sa matière d'origine", icon="LOOP_BACK").do = "ORIGINE"
        return
    c, muets = l.column(align=True), aspects.muets(o, i)
    for n, q in enumerate(table.FX["matiere"][3]):
        if q[0] in muets:
            continue
        if q[0] in {"rendu", "sens"}:
            cartes.choice(c, o, i, "matiere", q)
        else:
            cartes.line(c, o, i, "matiere", q, n, t)
    b = l.operator("nemo_kit.matiere", text="Reprendre sa matière d'origine", icon="LOOP_BACK")
    b.do = "ORIGINE"


classes = AK_OT_matiere, AK_MT_matieres


def register():
    _pics[0] = bpy.utils.previews.new()
    for k in table.ASPECTS:
        f = os.path.join(DOSSIER, k + ".webp")
        if os.path.exists(f):
            _pics[0].load(k, f, "IMAGE")
    for c in classes:
        bpy.utils.register_class(c)


def unregister():
    for c in reversed(classes):
        bpy.utils.unregister_class(c)
    bpy.utils.previews.remove(_pics[0])
    _pics[0] = None
