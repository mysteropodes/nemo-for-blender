"""Le volet « Réglages exposés ». Un exemplaire est choisi : ses réglages, avec chronomètre et retour à l'original, et ses variantes. Rien n'est choisi : la liste de la compo ouverte, à ranger, et ce que le kit propose d'exposer."""
import json
import time
import bpy
from . import expose, expose_choisir as choisir, expose_habit as habit, expose_propose, expose_tableau as tableau, expose_variantes as variantes, fx_cartes, panes
from .comp_lu import comp_of
from .expose_choisir import GENRES as ICONS
from .expose_ops import home, picked
from .reperes import T, in_comp

_seen = {}                                              # les propositions, relues une fois par seconde au plus : un volet se redessine sans arrêt


def proposed(s):
    """Des propositions à dessiner : [(genre, nom, de quoi les exposer)]"""
    at, L = _seen.get(s.name, (0, ()))
    if time.monotonic() - at > 1:
        L = [(k, n, json.dumps([s.name, n, [[o.name, p, -1 if i is None else i] for o, p, i in t]], ensure_ascii=False)) for k, n, t in expose_propose.proposals(s)]
        _seen.clear()
        _seen[s.name] = time.monotonic(), L
    return L


def shown(context):
    s = context.scene
    if not in_comp(s) or not T():
        return False
    return bool(picked(context)) or choisir.on() or not context.selected_objects and bool(len(s.ak_expose) or proposed(s))


# ---------------------------------------------------------------- un exemplaire
def _menu(r, e):
    r.context_pointer_set("ak_reglage", e)
    r.menu("AK_MT_expose_line", text="", icon="THREE_DOTS")


def _value(v, k, s, e):
    p = expose.path(e)
    if e.genre == "VEC":
        for i in range(len(k[expose.key(e)])):
            v.prop(k, p, index=i, text="")
        return
    v.prop(k, p, text="")
    if e.genre == "IMG":
        v.operator("nemo_kit.expose_image", text="", icon="FILE_FOLDER").num = e.num
    elif e.genre == "POL":
        v.operator("nemo_kit.expose_police", text="", icon="FILE_FOLDER").num = e.num


def _line(c, k, s, e, st, t):
    p, mod = expose.path(e), habit.changed(k, e, st)

    def lead(r):
        if expose.flat(e):
            r.label(text="", icon=ICONS[e.genre])
        else:
            fx_cartes.watch(r, k, [p], t)
    v = panes.line(c, e.nom, lead, lambda r: _menu(r, e))
    _value(v, k, s, e)
    if not expose.flat(e):
        fx_cartes.tail(v, k, [p], habit.keyed(k, e), t)
    b = v.row(align=True)
    b.enabled = mod
    q = b.operator("nemo_kit.expose_line", text="", icon="LOOP_BACK" if mod else "BLANK1", emboss=False)
    q.do, q.num = "RESET", e.num


def _variants(l, k, s):
    """Les variantes en pastilles : un clic les pose"""
    more = variantes.changes(k)
    if not len(s.ak_variantes) and not more:
        return
    g = l.row(align=True)
    if len(s.ak_variantes):
        g = g.grid_flow(row_major=True, columns=3, even_columns=True, align=True)
        plain = not any(habit.changed(k, e) for e in expose.listed(s))
        g.operator("nemo_kit.variante", text="Original", depress=plain).do = "BARE"
        for i, v in enumerate(s.ak_variantes):
            b = g.operator("nemo_kit.variante", text=v.nom, depress=variantes.active(k, v), translate=False)
            b.do, b.i = "WEAR", i
    if more:
        g.operator("nemo_kit.variante", text="Garder…" if len(s.ak_variantes) else "Garder comme variante…", icon="ADD").do = "KEEP"


def head(l, context):
    """À droite du titre : choisir dans l'image, le tableau des copies, ce que le kit propose et le menu des variantes"""
    K, r = picked(context), l.row(align=True)
    r.operator("nemo_kit.expose_choisir", text="", icon="RESTRICT_SELECT_OFF", depress=choisir.on())
    if tableau.poll(context):
        r.operator("nemo_kit.expose_tableau", text="", icon="SPREADSHEET")
    if K:
        s = comp_of(K[0])
        if len(s.ak_variantes):
            r.menu("AK_MT_variantes", text="", icon="PRESET")
        if expose.listed(s):
            r.menu("AK_MT_expose_plus", text="", icon="ADD")


def _offers(l, s):
    """Une ligne par proposition, à exposer d'un clic"""
    L = proposed(s)
    if L:
        c = l.column(align=True)
        c.label(text="Proposés")
        for kind, name, data in L:
            r = c.row(align=True)
            r.label(text=name, icon=ICONS[kind], translate=False)
            r.operator("nemo_kit.expose", text="", icon="ADD").many = data
    return L


def _hint(l, text):
    r = l.column(align=True)
    r.active = False
    for q in text.split("\n"):
        r.label(text=q)


def draw(l, context):
    K, t = picked(context), T()
    s = home(context)
    G = expose.groups(s)
    if not K:
        return _list(l, s, G)
    k = K[0]
    if not G:
        l.operator("nemo_kit.expose_choisir", icon="RESTRICT_SELECT_OFF", depress=choisir.on())
        _hint(l, "Rien d'exposé dans cette compo.\nCliquer un calque dans l'image, ou clic droit\nsur un réglage › Exposer ce réglage.")
        _offers(l, s)
        return None
    st = habit.state(k)
    _variants(l, k, s)
    for name, L in G:
        c = l.column(align=True)
        if name:
            c.label(text=name, translate=False)
        for e in L:
            if expose.key(e) in k:                      # tout juste exposé : l'accord va lui donner sa valeur
                _line(c, k, s, e, st, t)
    return None


# ---------------------------------------------------------------- la compo ouverte
def _list(l, s, G):
    """Ce que cette compo expose, à nommer et à ranger"""
    l.operator("nemo_kit.expose_choisir", icon="RESTRICT_SELECT_OFF", depress=choisir.on())
    for name, L in G:
        c = l.column(align=True)
        if name:
            c.label(text=name, translate=False)
        for e in L:
            r = c.row(align=True)
            r.label(text="", icon=ICONS[e.genre])
            r.prop(e, "nom", text="")
            for do, icon in (("UP", "TRIA_UP"), ("DOWN", "TRIA_DOWN")):
                b = r.operator("nemo_kit.expose_line", text="", icon=icon)
                b.do, b.num = do, e.num
            _menu(r, e)
    if G:
        _hint(l, "Chaque exemplaire posé ailleurs règle les siens.")
    _offers(l, s)


# ---------------------------------------------------------------- les menus
class AK_MT_expose_line(bpy.types.Menu):
    bl_idname = "AK_MT_expose_line"
    bl_label = "Réglage exposé"

    def draw(self, context):
        e, l, K = context.ak_reglage, self.layout, picked(context)
        l.operator_context = "INVOKE_DEFAULT"

        def b(do, text, icon="NONE"):
            q = l.operator("nemo_kit.expose_line", text=text, icon=icon)
            q.do, q.num = do, e.num
        if K:
            b("RESET", "Revenir à l'original", "LOOP_BACK")
            b("PUSH", "Envoyer vers l'original", "EXPORT")
            q = l.operator("nemo_kit.expose", text="Exposer aussi dans cette compo", icon="ADD")
            q.layer, q.path = K[0].name, expose.path(e)
            l.separator()
        l.operator("nemo_kit.expose_edit", text="Nom, groupe, limites…").num = e.num
        b("UP", "Monter", "TRIA_UP")
        b("DOWN", "Descendre", "TRIA_DOWN")
        l.separator()
        b("DROP", "Ne plus exposer", "REMOVE")


class AK_MT_expose_plus(bpy.types.Menu):
    bl_idname = "AK_MT_expose_plus"
    bl_label = "Exposer un réglage de plus"

    def draw(self, context):
        l = self.layout
        L = proposed(home(context))
        for kind, name, data in L:
            l.operator("nemo_kit.expose", text=name, icon=ICONS[kind], translate=False).many = data
        if L:
            l.separator()
        l.label(text="Pour tout autre réglage : clic droit dessus")


class AK_MT_variantes(bpy.types.Menu):
    bl_idname = "AK_MT_variantes"
    bl_label = "Variantes"

    def draw(self, context):
        for v in home(context).ak_variantes:
            r = self.layout.row()
            r.context_pointer_set("ak_variante", v)
            r.menu("AK_MT_variante", text=v.nom, translate=False)


class AK_MT_variante(bpy.types.Menu):
    bl_idname = "AK_MT_variante"
    bl_label = "Variante"

    def draw(self, context):
        l, v = self.layout, context.ak_variante
        l.operator_context = "INVOKE_DEFAULT"
        i = next((i for i, q in enumerate(home(context).ak_variantes) if q == v), 0)
        for do, text in (("UPDATE", "Mettre à jour d'après cet exemplaire"), ("RENAME", "Renommer…"), ("DROP", "Supprimer")):
            b = l.operator("nemo_kit.variante", text=text)
            b.do, b.i = do, i


classes = (AK_MT_expose_line, AK_MT_expose_plus, AK_MT_variantes, AK_MT_variante)


def register():
    for c in classes:
        bpy.utils.register_class(c)


def unregister():
    for c in reversed(classes):
        bpy.utils.unregister_class(c)
