"""Survol de la liste de la timeline : la ligne et l'icône sous la souris s'éclairent, le curseur dit ce qui se tire. Rien ne se dessine tant que la souris reste sur la même case"""
import bpy
from . import caches, caches_lecture, col_bords, columns, decor_liste, decor_marques, decor_objets, drawings, ease_strip, expr_saisie, masques_ui, precomp, skin, source_text, tl_colonnes, tl_places, tl_survol, units
from .units import T, in_timeline

rests = []                                              # f(contexte, calque ou dossier survolé, ou None), une fois la case allumée
pauses = []                                             # f(contexte, événement) → vrai si elle garde la souris pour elle (la bulle des parents)


def _box(mx, L):
    """La case de L = [(nom, centre, demi-largeur)] sous la souris, en points ou déjà en pixels"""
    return next(((k, x - r, x + r) for k, x, r in L if x is not None and abs(mx - x) <= r), None)


def _right(c, u, mx, o):
    """Colonnes de droite d'un calque ou du contrôle d'un dossier"""
    k = tl_colonnes.slot(c, mx)
    if k in columns.TIMES:
        return (k, c[k], c[k] + c["tw"][k]) if not columns.fixed(o, k) else None
    if k == "SHY":
        return "SHY", c["shy"] - u(8), c["shy"] + u(8)
    if o is None:
        return None
    if k == "PARENT":
        return ("PARENT", c["parent"], c["parent"] + u(17)) if mx < c["parent"] + u(17) else ("PARENTS", c["parent"] + u(18), c["parent"] + c["pw"] - u(4))
    if k == "MATTE":
        x, w, one = c["matte"], c["mw"], len(caches.plain(o)) == 1
        return _box(mx, [("MATTE", x + u(8), u(8))] + ([("MODE", x + w - u(28), u(8)), ("INVERT", x + w - u(12), u(8))] if one else [])) or ("MATTES", x + u(18), x + w - u(38 if one else 6))
    if k == "MODE":
        return "BLEND", c["mode"], c["mode"] + c["modew"]
    if k == "OPTIONS":
        return _box(mx, [(n, c.get(n), u(9)) for n in ("fx", "blur", "cube")])
    return None


def _left(u, mx):
    """Œil, solo, verrou, étiquette, triangle"""
    return _box(mx, [(k, u(getattr(tl_places, k)), u(8)) for k in ("EYE", "SOLO", "LOCK", "LABEL", "TWIRL")])


def _mask(context, c, u, mx, x):
    """Le badge d'un calque ou d'un dossier qui sert de cache, contre le bord droit du nom"""
    r = c["name"]
    return ("MASK", r - u(20), r) if r - u(20) <= mx < r and caches_lecture.users(context, x) else None


def _free(s, locked):
    """Un calque verrouillé ne répond qu'à gauche ; on peut encore lire ses parents et ses caches"""
    return s if not locked or s and s[0] in ("EYE", "SOLO", "LOCK", "LABEL", "TWIRL", "PARENT", "MATTE", "MASK") else None


def _prop(c, u, mx, o, p, ci):
    """La ligne d'une propriété"""
    t = T()
    S = [("WATCH", u(tl_places.WATCH), u(8))] if p != drawings.PATH else []
    if t.key_marks(o, p, ci):
        S += [(k, u(getattr(tl_places, k)), u(7)) for k in ("K_PREV", "K_KEY", "K_NEXT")]
    if p == "scale" and ci is None and units.ae(o, p):
        S.append(("LINK", u(tl_places.LINK), u(7)))
    if p != drawings.PATH and not decor_marques.ailleurs(o):
        S.append(("WHIP", c["whip"], u(8)))
    return _box(mx, S) or next((("TEXT" if p == source_text.PATH else "VALUE", a - u(3), b + u(3)) for _i, _s, a, b in t.value_boxes(o, p, ci) if a - u(3) <= mx <= b + u(3)), None)


def under(context, region, mx, my):
    """(ligne, case) sous la souris : la case dit où cliquer et ce que ça touche"""
    t, u, c = T(), T().px, tl_colonnes.cols(region)
    rows, subs, y_top, _h = t.rows(context, region)
    row, sub = t.row_at(rows, y_top, my), t.row_at(subs, y_top, my)
    if row:
        o = row[1]
        s = _left(u, mx) or _mask(context, c, u, mx, o) or _right(c, u, mx, o)
        return (o, None, None), _free(s, o.hide_select)
    if not sub:
        return None, None
    o, p, _a, _b, ci = sub
    if p == t.ROW_FOLDER:
        s = _left(u, mx) or _mask(context, c, u, mx, o) or _right(c, u, mx, precomp.ctl(o))
        return (o, p, ci), _free(s, o.ak_lock)
    if p.startswith(decor_objets.LIGNE):
        return (o, p, ci), decor_liste.cases(mx, u)
    if p == ease_strip.CV or p.startswith(expr_saisie.EX):
        return (o, p, ci), None
    fold = lambda x: _box(mx, [("TWIRL", u(tl_places.WATCH - x), u(8))])
    if p in (skin.TR_ROW, skin.MP_ROW):
        return (o, p, ci), fold(12)
    if p.startswith(skin.GP_ROW):
        return (o, p, ci), fold(0)
    if p.startswith(skin.GR_ROW):
        return (o, p, ci), fold(24)
    if p.startswith(skin.FX_ROW):
        return (o, p, ci), _box(mx, [("fx", u(tl_places.EYE), u(8))]) or fold(12)
    if p.startswith("\x00") and not p.startswith(skin.MT_ROW):
        return (o, p, ci), _box(mx, [("TWIRL", skin.bone_triangle_x(p, ci), u(8))]) if p == t.ROW_BONES or p.startswith(t.ROW_BONE) else None
    if p.startswith(skin.MT_ROW):
        i = int(p[len(skin.MT_ROW):])
        if i < len(o.ak_mattes) and o.ak_mattes[i].dessin:
            return (o, p, ci), _box(mx, masques_ui.hover(c, u))
        return (o, p, ci), _box(mx, [("WHIP", c["cache"] + u(8), u(8)), ("CROSS", c.get("matte") and c["cross"], u(8))])
    return (o, p, ci), None if o.hide_select else _prop(c, u, mx, o, p, ci)


SHAPE = {"TEXT": "TEXT", "VALUE": "SCROLL_X", **dict.fromkeys(columns.TIMES, "SCROLL_X")}


def look(context, event):
    """Lit ce qui est sous la souris ; rend la forme du curseur"""
    r, mx, my = context.region, event.mouse_region_x, event.mouse_region_y
    t, shape, o = T(), "DEFAULT", None
    was = tl_survol.row, tl_survol.spot, tl_survol.edge
    tl_survol.row = tl_survol.spot = tl_survol.edge = None
    tl_survol.scroll = context.scene.ak_defile
    tl_survol.rect = context.window.as_pointer(), r.x, r.y, r.x + r.width, r.y + r.height
    if col_bords.band(r, my):
        b = col_bords.border(r, mx)
        if b:
            tl_survol.edge, shape = b[1], "MOVE_X"
        else:
            k = columns.at(r, mx)
            tl_survol.spot = next((("TITLE", x0, x1) for q, x0, x1 in tl_colonnes.slots(r) if q == k), None)
    elif t.foot(r)[1] < my < t.marker_band(r)[0]:
        row, spot = under(context, r, mx, my)
        if row:
            o, p, ci = row
            tl_survol.row = tl_survol.key(o, p, ci)
            tl_survol.spot = spot
            shape = SHAPE.get(spot[0], "DEFAULT") if spot else "DEFAULT"
    for f in rests:
        f(context, o)
    if was != (tl_survol.row, tl_survol.spot, tl_survol.edge):
        r.tag_redraw()
    return shape


class AK_OT_list_hover(bpy.types.Operator):
    "Allume la ligne et l'icône sous la souris"
    bl_idname = "nemo_kit.list_hover"
    bl_label = "Survol de la liste"
    bl_options = {"INTERNAL"}
    shape = "DEFAULT"

    def invoke(self, context, event):
        if not in_timeline(context) or context.region.type != "CHANNELS" or tl_survol.held or tl_survol.title:
            return {"PASS_THROUGH"}
        if any([f(context, event) for f in pauses]):
            shape = "DEFAULT"
            if tl_survol.clear():
                context.region.tag_redraw()
        else:
            shape = look(context, event)
        cls = type(self)
        if shape != "DEFAULT" or cls.shape != "DEFAULT":
            context.window.cursor_set(shape)
        cls.shape = shape
        return {"PASS_THROUGH"}


class AK_OT_list_leave(bpy.types.Operator):
    "Éteint la ligne quand la souris quitte la liste"
    bl_idname = "nemo_kit.list_leave"
    bl_label = "Sortie de la liste"
    bl_options = {"INTERNAL"}

    @classmethod
    def poll(cls, context):
        return tl_survol.rect is not None               # rien d'allumé : rien à faire, à chaque mouvement de la souris

    def invoke(self, context, event):
        w, x0, y0, x1, y1 = tl_survol.rect
        if context.window.as_pointer() != w or not (x0 <= event.mouse_x < x1 and y0 <= event.mouse_y < y1):
            for f in pauses:
                f(context, None)
            tl_survol.clear()
            tl_survol.rect, AK_OT_list_hover.shape = None, "DEFAULT"
            for a in (a for q in context.window_manager.windows for a in q.screen.areas if a.type == "DOPESHEET_EDITOR"):
                for r in a.regions:
                    if r.type == "CHANNELS":
                        r.tag_redraw()
        return {"PASS_THROUGH"}


classes, _keys = (AK_OT_list_hover, AK_OT_list_leave), []


def register():
    for c in classes:
        bpy.utils.register_class(c)
    kc = bpy.context.window_manager.keyconfigs.addon
    if kc:
        for name, op in (("Animation Channels", "nemo_kit.list_hover"), ("Window", "nemo_kit.list_leave")):
            km = kc.keymaps.new(name=name, space_type="EMPTY")
            _keys.append((km, km.keymap_items.new(op, "MOUSEMOVE", "ANY", any=True)))


def unregister():
    for km, k in _keys:
        km.keymap_items.remove(k)
    _keys.clear()
    for c in reversed(classes):
        bpy.utils.unregister_class(c)
