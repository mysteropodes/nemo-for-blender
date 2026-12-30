"""Le grand éditeur d'expression : une fenêtre de texte, appliquée pendant qu'on écrit, avec le menu du langage d'After."""
import bpy
from bpy.props import BoolProperty, EnumProperty, StringProperty
from . import comp_layer, decor_objets, expr_commandes, expr_notes, exprs, floating, fx_pile, js
from .expr_words import MODELS, WORDS, commented
from .reperes import T, in_comp


def _text(o, p):
    n = f"{o.name} · {fx_pile.label(o, p)}"
    t = next((t for t in bpy.data.texts if t.get("ak_obj") == o.name and t.get("ak_path") == p), None) or bpy.data.texts.new(n)
    t.name, t["ak_obj"], t["ak_path"] = n, o.name, p
    r = expr_notes.rec(o, p)
    s = r["t"] if r else "value"
    if t.as_string().rstrip("\n") != s.rstrip("\n"):
        t.clear()
        t.write(s)
    return t


def target(t):
    o = bpy.data.objects.get(t.get("ak_obj", "")) if t else None
    return (o, t["ak_path"]) if o else None


def window():
    return next((w for w in bpy.context.window_manager.windows if w.screen.get("ak_volet") == "EXPR"), None)


def _open(t):
    """La fenêtre de l'éditeur, à la taille de la timeline"""
    w = window()
    if w is None:
        m, old = floating.main(), {q.as_pointer() for q in bpy.context.window_manager.windows}
        a = floating.docked("TIME") or max(m.screen.areas, key=lambda a: a.width * a.height)
        with floating.ctx(m, a):
            bpy.ops.screen.area_dupli("INVOKE_DEFAULT")
        w = next(q for q in bpy.context.window_manager.windows if q.as_pointer() not in old)
        w.screen["ak_volet"], w.screen.name = "EXPR", "Expression"
    a = w.screen.areas[0]
    a.type = "TEXT_EDITOR"
    s = a.spaces.active
    s.text, s.show_line_numbers, s.show_word_wrap, s.show_syntax_highlight, s.font_size = t, True, True, False, 14
    s.top = 0
    t.cursor_set(0)
    floating.hold()


_seen, _done = {}, {}                                  # texte vu au dernier passage ; dernier texte pareil des deux côtés


def _live():
    """Applique le texte dès qu'on s'arrête d'écrire"""
    w = window()
    if w is None:
        _seen.clear()
        _done.clear()
        from . import expr_saisie
        for n, p in [q for q in expr_notes._held if not (expr_saisie.live and (expr_saisie.live.name, expr_saisie.live.path) == q)]:      # fenêtre fermée sur une faute : l'expression s'arrête, comme dans After
            expr_notes._held.discard((n, p))
            o = bpy.data.objects.get(n)
            if o and (expr_notes.rec(o, p) or {}).get("err"):
                expr_commandes.put(o, p, expr_notes.rec(o, p)["t"], comme=expr_notes.rec(o, p))
        return None
    try:
        s = w.screen.areas[0].spaces.active
        t = s.text if w.screen.areas[0].type == "TEXT_EDITOR" else None
        q = target(t)
        if q:
            now, r = t.as_string().rstrip("\n"), expr_notes.rec(*q)
            if r and now == _seen.get(t.name) and now != r["t"].rstrip("\n") and now == _done.get(t.name):          # changée depuis la timeline : même texte ici
                _text(*q)
                now = t.as_string().rstrip("\n")
            if now == _seen.get(t.name) and now.strip() and now != (r["t"].rstrip("\n") if r else None) and (r or now != "value"):
                expr_commandes.put(*q, now, hold=True)
                comp_layer.fold()
                bpy.ops.ed.undo_push(message="Expression")
                for a in w.screen.areas:
                    a.tag_redraw()
                T().redraw()
            _seen[t.name] = now
            if r and now == expr_notes.rec(*q)["t"].rstrip("\n"):
                _done[t.name] = now
    except (ReferenceError, AttributeError, RuntimeError):
        pass
    return .25


def path_of(context, p):
    return p or context.window_manager.ak_expr_path or "location"


class AK_OT_expr_editor(bpy.types.Operator):
    "Écrire l'expression dans une grande fenêtre, appliquée au fur et à mesure"
    bl_idname = "nemo_kit.expr_editor"
    bl_label = "Grand éditeur d'expression…"
    path: StringProperty()

    @classmethod
    def poll(cls, context):
        return decor_objets.vise(context) is not None and bool(T())

    def execute(self, context):
        if not js.available():
            self.report({"WARNING"}, "Le moteur des expressions JavaScript manque à cette installation : remettre Nemo Kit depuis son fichier .zip")
            return {"CANCELLED"}
        o, p = decor_objets.vise(context), path_of(context, self.path)
        if p == expr_notes.TEXT and o.type != "FONT":
            return {"CANCELLED"}
        name, key = o.name, p
        floating._do(lambda: _open(_text(bpy.data.objects[name], key)))
        if not bpy.app.timers.is_registered(_live):
            bpy.app.timers.register(_live, first_interval=.5)
        return {"FINISHED"}


class AK_OT_expr_insert(bpy.types.Operator):
    "Insérer dans l'expression"
    bl_idname = "nemo_kit.expr_insert"
    bl_label = "Insérer"
    text: StringProperty(options={"HIDDEN", "SKIP_SAVE"})
    whole: BoolProperty(options={"HIDDEN", "SKIP_SAVE"})        # remplace toute l'expression
    tip: StringProperty(options={"HIDDEN", "SKIP_SAVE"})

    @classmethod
    def description(cls, context, p):
        return p.tip or cls.__doc__

    def execute(self, context):
        t = getattr(context.space_data, "text", None)
        if t is None:                                   # depuis la timeline
            from . import expr_field
            return {"FINISHED"} if expr_field.insert(context, self.text, all=self.whole) else {"CANCELLED"}
        if self.whole:
            t.clear()
        t.write(self.text)
        return {"FINISHED"}


class AK_OT_expr(bpy.types.Operator):
    bl_idname = "nemo_kit.expr"
    bl_label = "Expression"
    bl_options = {"REGISTER", "UNDO"}
    do: EnumProperty(items=[("SWITCH", "Activer ou désactiver l'expression", ""), ("FREEZE", "Convertir en images clés : une clé par image, l'expression disparaît", ""), ("REVEAL", "Montrer les propriétés qui ont une expression", ""), ("REMOVE", "Supprimer l'expression", "")])
    path: StringProperty()

    @classmethod
    def description(cls, context, p):
        return p.bl_rna.properties["do"].enum_items[p.do].name

    @classmethod
    def poll(cls, context):
        return bool(T()) and in_comp(context.scene)

    def execute(self, context):
        from . import expr_field, liens_lus
        t, n = T(), 0
        objs = decor_objets.vises(context) or ([context.object] if context.object else [])
        if self.do == "REVEAL":
            objs = objs or list(t.layers(context))
        for o in objs:
            P = list(expr_notes.recs(o)) if not self.path or self.do == "REVEAL" else [self.path] if expr_notes.rec(o, self.path) else []
            if self.do == "REVEAL":
                P += [p for p in ({d.data_path for d in o.animation_data.drivers} if o.animation_data else ()) if liens_lus.drivers(o, p) and p in t.base_props(o)]
                P = expr_field.unfold(o, P)
                t.show(o, set(P))
                n += len(P)
                continue
            for p in P:
                n += 1
                if self.do == "SWITCH":
                    expr_commandes.switch(o, p)
                elif self.do == "REMOVE":
                    exprs.remove(o, p)
                elif not expr_commandes.freeze(o, p):
                    self.report({"WARNING"}, "Un texte ne se convertit pas ainsi : poser des clés de texte source")
        t.redraw()
        if not n:
            self.report({"INFO"}, "Pas d'expression ici")
        return {"FINISHED"}


def _sub(n, title, ready):
    def draw(self, context):
        for q in MODELS[title] if ready else WORDS[title]:
            name, tip, code = q if ready else (*q, q[0])
            p = self.layout.operator("nemo_kit.expr_insert", text=name if ready else f"{name}   {tip}", translate=False)
            p.text, p.tip, p.whole = commented(code) if ready else code, tip, ready
    k = f"AK_MT_{'ready' if ready else 'words'}{n}"
    return type(k, (bpy.types.Menu,), {"bl_label": title, "bl_idname": k, "draw": draw})


_ready, _menus = [_sub(n, k, True) for n, k in enumerate(MODELS)], [_sub(n, k, False) for n, k in enumerate(WORDS)]


class AK_MT_language(bpy.types.Menu):
    """Les mots du langage, par famille"""
    bl_label = "Langage"

    def draw(self, context):
        for m in _menus:
            self.layout.menu(m.bl_idname)


class AK_MT_words(bpy.types.Menu):
    """Ce qui marche tel quel, puis les mots du langage"""
    bl_label = "Insérer une expression"

    def draw(self, context):
        for m in _ready:
            self.layout.menu(m.bl_idname)
        self.layout.separator()
        self.layout.menu("AK_MT_language")


def _header(self, context):
    t = context.space_data.text
    q = target(t)
    if not q:
        return
    l, r = self.layout, expr_notes.rec(*q)
    l.menu("AK_MT_words", text="Insérer une expression")
    if r and r.get("err"):
        l.label(text=(f"Ligne {r['line']} : " if r.get("line") else "") + r["err"], icon="ERROR")
    elif r:
        l.label(text="Appliquée à " + t.name, icon="CHECKMARK")


classes = (AK_OT_expr_editor, AK_OT_expr_insert, AK_OT_expr, *_ready, *_menus, AK_MT_language, AK_MT_words)


def register():
    for c in classes:
        bpy.utils.register_class(c)
    bpy.types.TEXT_HT_header.append(_header)


def unregister():
    bpy.types.TEXT_HT_header.remove(_header)
    if bpy.app.timers.is_registered(_live):
        bpy.app.timers.unregister(_live)
    for c in reversed(classes):
        bpy.utils.unregister_class(c)
