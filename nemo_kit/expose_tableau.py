"""Le tableau des copies : une ligne par copie de la compo, une colonne par réglage exposé, et tout se règle sur place. Une liste collée depuis un tableur y pose les copies d'un coup."""
import os
import bpy
from bpy.props import BoolProperty, EnumProperty, IntProperty, StringProperty
from . import expose, expose_copies as copies, expose_habit as habit, liste_collee as liste
from .comp_layer import settle
from .comp_lu import comp_of, loops
from .expose_ops import UNDO, home
from .reperes import T, in_comp

PAGE = 14                                               # lignes d'un coup : au-delà, la fenêtre dépasserait de l'écran
_vu = {"comp": "", "page": 0}                           # la compo que montre le tableau ouvert, et sa page


def poll(context):
    """Y a-t-il de quoi faire un tableau ? Une compo qui expose quelque chose, ouverte ou choisie"""
    return bool(T()) and in_comp(context.scene) and context.mode == "OBJECT" and bool(expose.listed(home(context)))


def _compo():
    return bpy.data.scenes.get(_vu["comp"])


def _sert(context, s):
    """Peut-on poser une copie dans la compo ouverte ?"""
    return s != context.scene and not loops(context.scene, s)


# ---------------------------------------------------------------- une ligne
def _case(r, k, s, e, st):
    c = r.row(align=True)
    c.active = habit.changed(k, e, st)                  # pâle : la case suit l'original
    p = expose.path(e)
    if expose.key(e) not in k:
        c.label(text="")
    elif e.genre == "VEC":
        for i in range(len(k[expose.key(e)])):
            c.prop(k, p, index=i, text="")
    else:
        c.prop(k, p, text="")


def _fait(r, do, icon, k=None, text="", **more):
    b = r.operator("nemo_kit.expose_ligne", text=text, icon=icon, **more)
    b.do, b.copie = do, k.name if k else ""


def _ligne(c, scene, q, k, s, E):
    r = c.row(align=True)
    a = r.row(align=True)
    a.ui_units_x = 7
    ici = q == scene
    a.enabled = ici
    _fait(a, "VOIR", "RESTRICT_SELECT_OFF" if ici and k.select_get() else "RESTRICT_SELECT_ON", k, k.name if ici else q.name, translate=False, depress=ici and k.select_get())
    m, st = r.row(align=True), habit.state(k)
    for e in E:
        _case(m, k, s, e, st)
    z = r.row(align=True)
    z.ui_units_x = 2
    z.enabled = ici
    _fait(z, "NU", "LOOP_BACK", k)
    _fait(z, "OTE", "X", k)


def _titres(c, E):
    r = c.row(align=True)
    a = r.row(align=True)
    a.ui_units_x = 7
    a.label(text="Copie")
    m = r.row(align=True)
    for e in E:
        m.label(text=e.nom, translate=False)
    z = r.row(align=True)
    z.ui_units_x = 2
    z.label(text="")


def dessine(l, context):
    s = _compo()
    if s is None:
        return
    E, L = copies.colonnes(s), copies.copies(s, context.scene)
    n = max(1, -(-len(L) // PAGE))
    _vu["page"] = p = min(_vu["page"], n - 1)
    c = l.column(align=True)
    _titres(c, E)
    for q, k in L[p * PAGE:(p + 1) * PAGE]:
        _ligne(c, context.scene, q, k, s, E)
    if not L:
        c.label(text="Aucune copie posée pour l'instant.")
    r = l.row()
    b = r.row(align=True)
    b.enabled = _sert(context, s)
    _fait(b, "PLUS", "ADD", text="Une copie")
    b.operator_context = "INVOKE_DEFAULT"
    b.operator("nemo_kit.expose_liste", text="Coller une liste…", icon="PASTEDOWN").do = "COLLE"
    b.operator("nemo_kit.expose_liste", text="Ouvrir un tableau…", icon="FILE_FOLDER").do = "FICHIER"
    if n > 1:
        b = r.row(align=True)
        b.alignment = "RIGHT"
        _fait(b, "AVANT", "TRIA_LEFT")
        b.label(text=f"{p + 1} / {n}")
        _fait(b, "APRES", "TRIA_RIGHT")
    q = l.row()
    q.active = False
    q.label(text="Une case pâle suit l'original. La changer ne règle que cette copie." if _sert(context, s) else "Pour en poser d'autres : ouvrir la compo qui doit les recevoir.")


class AK_OT_expose_tableau(bpy.types.Operator):
    "Toutes les copies de cette compo dans un tableau : une ligne par copie, une colonne par réglage exposé"
    bl_idname = "nemo_kit.expose_tableau"
    bl_label = "Tableau des copies"
    bl_options = {"UNDO"}

    @classmethod
    def poll(cls, context):
        return poll(context)

    def invoke(self, context, event):
        settle(context.scene)
        s = home(context)
        _vu.update(comp=s.name, page=0)
        n = sum(2 if e.genre == "VEC" else 1 for e in copies.colonnes(s))
        return context.window_manager.invoke_props_dialog(self, width=max(520, min(1100, 210 + 150 * n)), title=bpy.app.translations.pgettext_iface("Copies de « {0} »").format(s.name), confirm_text="Fermer")

    def draw(self, context):
        dessine(self.layout, context)

    def execute(self, context):
        settle(context.scene)
        T().redraw()
        return {"FINISHED"}

    def cancel(self, context):
        self.execute(context)
        bpy.ops.ed.undo_push(message="Tableau des copies")


class AK_OT_expose_ligne(bpy.types.Operator):
    "Une ligne du tableau"
    bl_idname = "nemo_kit.expose_ligne"
    bl_label = "Ligne du tableau"
    bl_options = {"UNDO", "INTERNAL"}
    do: EnumProperty(items=[
        ("VOIR", "Choisir cette copie", "La choisit, et amène la tête de lecture dessus si on ne la voit pas"), ("NU", "Revenir à l'original", "Cette copie oublie tout ce qui a été changé sur elle"),
        ("OTE", "Supprimer cette copie", "L'original et les autres copies ne changent pas"), ("PLUS", "Une copie", "Pose une copie de plus, à la suite des autres"),
        ("AVANT", "Page précédente", ""), ("APRES", "Page suivante", "")])
    copie: StringProperty(options={"HIDDEN"})

    @classmethod
    def description(cls, context, p):
        q = p.bl_rna.properties["do"].enum_items[p.do]
        return q.description or q.name

    def execute(self, context):
        t, s, k = T(), _compo(), bpy.data.objects.get(self.copie)
        if self.do in {"AVANT", "APRES"}:
            _vu["page"] = max(0, _vu["page"] + (1 if self.do == "APRES" else -1))
            return {"FINISHED"}
        if self.do == "PLUS":
            return self.plus(context, s)
        if s is None or comp_of(k) != s:
            return {"CANCELLED"}
        if self.do == "NU":
            for e in expose.listed(s):
                habit.reset(k, e)
        elif self.do == "VOIR":
            a, b = t.span_of(k, context.scene)
            if not a <= context.scene.frame_current <= b:
                context.scene.frame_set(a)
            t.pick(context, [k])
        else:
            t.pick(context, [k])
            bpy.ops.nemo_kit.erase()
        settle(context.scene)
        t.redraw()
        return {"FINISHED"}

    def plus(self, context, s):
        if s is None or not copies.pose(context, s, 1, copies.conseil(context.scene, s)):
            return {"CANCELLED"}
        _vu["page"] = 10 ** 6                           # la dernière page : celle où elle arrive
        T().redraw()
        return {"FINISHED"}


# ---------------------------------------------------------------- la liste collée
class AK_OT_expose_liste(bpy.types.Operator):
    "Une copie par ligne : la première colonne va dans le premier réglage, et ainsi de suite. Si la première ligne porte le nom des réglages, elle dit elle-même où va chaque colonne"
    bl_idname = "nemo_kit.expose_liste"
    bl_label = "Poser une liste"
    bl_options = UNDO
    do: EnumProperty(items=[("COLLE", "Coller", ""), ("FICHIER", "Ouvrir", "")], options={"HIDDEN"})
    texte: StringProperty(options={"HIDDEN", "SKIP_SAVE"})
    comp: StringProperty(options={"HIDDEN", "SKIP_SAVE"})
    place: EnumProperty(name="Placer les copies", items=copies.PLACES)
    deja: BoolProperty(name="Remplir d'abord les copies déjà posées", description="Les premières lignes vont dans les copies qui sont là ; seules celles qui manquent s'ajoutent")
    filepath: StringProperty(subtype="FILE_PATH", options={"SKIP_SAVE"})
    filter_glob: StringProperty(default="*.csv;*.tsv;*.txt", options={"HIDDEN"})

    @classmethod
    def poll(cls, context):
        return bool(T()) and in_comp(context.scene) and context.mode == "OBJECT"

    def _lignes(self):
        return liste.lignes(self.texte, bool(self.filepath))

    def invoke(self, context, event):
        s = _compo() if _compo() is not None and _sert(context, _compo()) else home(context)
        self.comp = s.name
        if not _sert(context, s) or not expose.listed(s):
            self.report({"INFO"}, "Choisir d'abord une copie de la compo à remplir")
            return {"CANCELLED"}
        self.place = copies.conseil(context.scene, s)
        K = [k for c, k in copies.copies(s, context.scene) if c == context.scene]
        self.deja = bool(K) and not any(habit.changed(k, e) for k in K for e in expose.listed(s))
        if self.do == "FICHIER":
            context.window_manager.fileselect_add(self)
            return {"RUNNING_MODAL"}
        self.texte = context.window_manager.clipboard
        if not self._lignes():
            self.report({"INFO"}, "Copier d'abord une liste, dans un tableur ou un texte")
            return {"CANCELLED"}
        return context.window_manager.invoke_props_dialog(self, width=460, title="Coller une liste", confirm_text="Poser les copies")

    def draw(self, context):
        l, s = self.layout, bpy.data.scenes.get(self.comp)
        if self.do == "FICHIER":
            l.prop(self, "place")
            l.prop(self, "deja")
            return
        E = copies.colonnes(s)
        rows, ou = copies.range_(self._lignes(), [e.nom for e in E])
        c = l.box().column(align=True)
        r = c.row()
        for i in range(len(rows[0]) if rows else 0):
            r.label(text=E[ou[i]].nom if i in ou else "—", translate=False, icon="CHECKMARK" if i in ou else "X")
        for q in rows[:5]:
            r = c.row()
            r.active = False
            for x in q:
                r.label(text=x, translate=False)
        if len(rows) > 5:
            c.label(text=bpy.app.translations.pgettext_iface("… et {0} lignes de plus").format(len(rows) - 5), translate=False)
        l.prop(self, "place")
        l.prop(self, "deja")

    def execute(self, context):
        s = bpy.data.scenes.get(self.comp) or home(context)
        if not _sert(context, s):
            self.report({"WARNING"}, "Une compo ne se pose pas dans elle-même")
            return {"CANCELLED"}
        base = os.path.dirname(self.filepath)
        if self.filepath:
            try:
                self.texte = _fichier(self.filepath)
            except OSError as e:
                self.report({"WARNING"}, str(e))
                return {"CANCELLED"}
        settle(context.scene)
        K, bad = copies.remplit(context, s, self._lignes(), self.place, self.deja, base)
        if not K:
            self.report({"WARNING"}, "Rien à poser dans cette liste")
            return {"CANCELLED"}
        T().pick(context, K)
        T().redraw()
        fin = max(T().span_of(k, context.scene)[1] for k in K)
        if bad:
            self.report({"WARNING"}, f"{len(K)} copies remplies. Cases non comprises : {', '.join(bad[:4])}{'…' if len(bad) > 4 else ''}")
        elif fin > context.scene.frame_end:
            self.report({"WARNING"}, f"{len(K)} copies remplies. La dernière finit à l'image {fin}, après la fin de la compo")
        else:
            self.report({"INFO"}, f"{len(K)} copies remplies")
        return {"FINISHED"}


def _fichier(path):
    """Le texte d'un tableau : un tableur d'ici écrit souvent en « Windows », les autres en UTF-8"""
    with open(path, "rb") as f:
        d = f.read(5_000_000)
    for code in ("utf-16",) if d[:2] in (b"\xff\xfe", b"\xfe\xff") else ("utf-8-sig", "cp1252"):
        try:
            return d.decode(code)
        except UnicodeDecodeError:
            continue
    return d.decode("latin-1")


FIND = [("Tableau des copies", "modèle, liste, tableur, csv, lot, série, réglages exposés, data-driven, spreadsheet", "nemo_kit.expose_tableau", {}, 0),
        ("Poser une liste de copies", "coller, tableur, csv, lot, série, spreadsheet, batch", "nemo_kit.expose_liste", {"do": "COLLE"}, 0)]
classes = (AK_OT_expose_tableau, AK_OT_expose_ligne, AK_OT_expose_liste)


def register():
    for c in classes:
        bpy.utils.register_class(c)


def unregister():
    for c in reversed(classes):
        bpy.utils.unregister_class(c)
