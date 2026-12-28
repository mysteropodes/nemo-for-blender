"""Les boutons et les champs du panneau des effets : poser, viser, ranger, choisir, écrire une valeur."""
import json
import math
import bpy
from bpy.props import BoolProperty, EnumProperty, FloatProperty, FloatVectorProperty, IntProperty, StringProperty
from . import curves, decor_marques, decor_objets, fx_choisis
from .fx import add, adjust_layer, drop, put_text, rebuild, save, set_param, zone
from .fx_pile import AIM, able, fits, items, label, path, prop, rename, stack, title, where
from .fx_table import C, CATS, CHOICE, CONTROL, FIELDS, FX, GRID, I, ITEMS, J, L, S, SLOTS, W, WIDE, bad, editing
from .fx_unites import FAMILIES, RANKS
from .panes import show_controls
from .reperes import T


def kinds_enum(self, context):
    return _ENUM


_ENUM = [(k, v[0], v[1]) for k, v in sorted(FX.items(), key=lambda x: (CATS.index(x[1][1]), x[1][0]))]


class AK_OT_fx_add(bpy.types.Operator):
    "Appliquer cet effet aux calques sélectionnés"
    bl_idname = "nemo_kit.fx_add"
    bl_label = "Appliquer un effet"
    bl_options = {"REGISTER", "UNDO"}
    kind: EnumProperty(items=_ENUM)

    @classmethod
    def description(cls, context, p):
        label, cat, on, _q = FX[p.kind]
        return f"{label} ({cat})" + (". Agit sur tout ce qui est dessous, par un calque d'effets" if on == "A" else "")

    @classmethod
    def poll(cls, context):
        return context.mode == "OBJECT" and bool(context.scene.get("ak_compo"))

    def execute(self, context):
        label, _cat, on, _q = FX[self.kind]
        objs = [o for o in decor_objets.vises(context) if where(o) or self.kind in CONTROL | {"follow"}]
        if on == "A" and not any(o.get("ak_adjust") for o in objs):
            if any(map(decor_marques.ailleurs, objs)):
                self.report({"INFO"}, f"{label} agit sur toute l'image, pas sur un objet 3D seul : posé sur un calque d'effets")
            objs = [next((o for o in context.scene.objects if o.get("ak_adjust")), None) or adjust_layer(context)]
        good = [o for o in objs if fits(o, self.kind)]
        if self.kind in {"blur", "stroke"} and any(o.type == "GREASEPENCIL" for o in good):
            self.report({"WARNING"}, "Pas de flou sur un calque de peinture. Utiliser un calque d'effets" if self.kind == "blur" else "Pas de contour sur un calque de peinture : il suivrait chaque coup de pinceau")
            good = [o for o in good if o.type != "GREASEPENCIL"]
            if not good:
                return {"CANCELLED"}
        if not good:
            self.report({"WARNING"}, f"{label} ne s'applique pas à un dossier entier : le poser sur un de ses calques" if any(where(o) == "D" for o in objs) else f"{label} ne s'applique pas à ce type de calque" + (" : le poser sur un calque d'effets (Cmd+Alt+Y)" if "A" in on else "") if objs else "Sélectionner d'abord un calque")
            return {"CANCELLED"}
        made = {}
        for o in good:
            made[o] = add(context, o, self.kind)
            if made[o] is None:
                self.report({"WARNING"}, f"{o.name} a déjà {SLOTS} effets")
        if self.kind == "effector" and any(made.values()):
            zone(context, good, {o: i for o, i in made.items() if i})
            T().pick(context, good)
            context.view_layer.objects.active = good[0]
        if decor_objets.vise(context) not in good and not decor_marques.ailleurs(good[0]):
            context.view_layer.objects.active = good[0]
            good[0].select_set(True)
        context.window_manager["ak_fx_last"] = self.kind
        fx_choisis.used(self.kind)
        show_controls(context)
        return {"FINISHED"}


class AK_OT_fx_aim(bpy.types.Operator):
    "Sur quoi cet effet agit : toute la forme, son fond ou son contour"
    bl_idname = "nemo_kit.fx_aim"
    bl_label = "Agit sur"
    bl_options = {"UNDO"}
    i: IntProperty()
    to: EnumProperty(items=[(str(n), t, "") for n, t in enumerate(AIM)])

    def invoke(self, context, event):
        def draw(m, _c):
            for n, t in enumerate(AIM):
                q = m.layout.operator("nemo_kit.fx_aim", text=t)
                q.i, q.to = self.i, str(n)
        context.window_manager.popup_menu(draw, title="Agit sur")
        return {"INTERFACE"}

    def execute(self, context):
        o = decor_objets.vise(context)
        o[f"fx{self.i}_vise"] = int(self.to)
        rebuild(o)
        return {"FINISHED"}


class AK_OT_fx_edit(bpy.types.Operator):
    "Effet du calque"
    bl_idname = "nemo_kit.fx_edit"
    bl_label = "Modifier un effet"
    bl_options = {"REGISTER", "UNDO"}
    do: EnumProperty(items=[("TOGGLE", "Activer ou désactiver l'effet", ""), ("REMOVE", "Supprimer l'effet", ""), ("RESET", "Réinitialiser", ""),
                            ("UP", "Monter", ""), ("DOWN", "Descendre", ""), ("ALL", "Activer ou désactiver tous les effets", ""), ("CLEAR", "Supprimer tous les effets", "")])
    i: IntProperty()

    @classmethod
    def description(cls, context, p):
        return p.bl_rna.properties["do"].enum_items[p.do].name

    @classmethod
    def poll(cls, context):
        return decor_objets.vise(context) is not None and bool(stack(decor_objets.vise(context)))

    def execute(self, context):
        o = decor_objets.vise(context)
        st = stack(o)
        n = next((k for k, s in enumerate(st) if s[0] == self.i), None)
        if self.do == "ALL":
            on = not any(s[2] for s in st)
            st = [[a, b, on] for a, b, _ in st]
        elif self.do == "CLEAR":
            for s in st:
                drop(o, s[0])
            st = []
        elif n is None:
            return {"CANCELLED"}
        elif self.do == "TOGGLE":
            st[n][2] = not st[n][2]
        elif self.do == "REMOVE":
            save(o, st[:n] + st[n + 1:])                # d'abord ce qui lit les réglages, puis les réglages
            drop(o, self.i)
            return {"FINISHED"}
        elif self.do == "RESET":
            for q in FX[st[n][1]][3]:
                set_param(o, self.i, q, q[3])
            if st[n][1] == "curves":
                for c in range(4):
                    curves.shape(o, self.i, [(0, 0), (1, 1)], c)
            return {"FINISHED"}
        else:
            m = n + (-1 if self.do == "UP" else 1)
            if 0 <= m < len(st):
                st[n], st[m] = st[m], st[n]
        save(o, st)
        return {"FINISHED"}


# ------------------------------------------------ champs du panneau : écrire une valeur animée pose une clé
def _find(o, i, j):
    for n, kind, _on in stack(o):
        if n == i:
            qs = FX[kind][3]
            return qs[j] if j < len(qs) else None
    return None


def _key(o, p):
    if T():
        T().key_if_animated(bpy.context, o, p, None)


def _field(i, j, color, turn=None):
    """turn : ce que Blender attend à la place de nos degrés"""
    def get(o):
        q = _find(o, i, j)
        if not q or (q[2] == C) != color:
            return W if color else 0.0
        v = o.get(prop(i, q[0]), q[3])
        return tuple(v) if color else turn(v) if turn else v

    def put(o, v):
        q = _find(o, i, j)
        if q and (q[2] == C) == color:
            set_param(o, i, q, round(math.degrees(v), 4) if turn else v)
            _key(o, path(i, q[0]))
    return dict(get=get, set=put, options={"SKIP_SAVE"})


def _check(i):
    def get(o):
        return o.get(prop(i, "case"), 0) > .5

    def put(o, v):
        q = _find(o, i, 0)
        if q:
            set_param(o, i, q, float(v))
            _key(o, path(i, "case"))
    return dict(get=get, set=put, options={"SKIP_SAVE"})


def _whole(i):
    def get(o):
        q = _find(o, i, 0)
        return int(o.get(prop(i, q[0]), q[3])) if q and q[2] == I else 0

    def put(o, v):
        q = _find(o, i, 0)
        if q and q[2] == I:
            set_param(o, i, q, v)
            _key(o, path(i, q[0]))
    return dict(get=get, set=put, options={"SKIP_SAVE"})


def _written(o, i):
    """Le réglage d'un effet qui s'écrit au clavier : il n'en a qu'un, pas toujours le premier"""
    return next((q for n, k, _on in stack(o) if n == i for q in FX[k][3] if q[2] in {S, J}), None)


def _text(i):
    def get(o):
        q = _written(o, i)
        return bad.get((o.name, i), (o.get(prop(i, q[0]), ""),))[0] if q else ""

    def put(o, v):
        q = _written(o, i)
        if q:
            set_param(o, i, q, v)
    return dict(get=get, set=put, options={"SKIP_SAVE"})


def grid(o, i):
    """Les nombres d'une matrice, si elle tient dans la grille du volet"""
    from . import exprs
    M = exprs.data(o.get(prop(i, "matrice"), ""))
    return M if M and len(M) <= GRID and len(M[0]) <= GRID else None


def write_grid(o, i, M):
    set_param(o, i, _find(o, i, 0), json.dumps([[int(v) if float(v).is_integer() else v for v in r] for r in M]))


def _grid(i):
    def get(o):
        M = grid(o, i) or []
        return tuple(float(M[r][c]) if r < len(M) and c < len(M[r]) else 0.0 for r in range(GRID) for c in range(GRID))

    def put(o, v):
        M, was = grid(o, i), get(o)
        if M:                                           # seule la case touchée change : les autres gardent toute leur précision
            write_grid(o, i, [[w if abs(v[r * GRID + c] - was[r * GRID + c]) < 1e-6 * max(1, abs(w)) else round(v[r * GRID + c], 5) for c, w in enumerate(row)] for r, row in enumerate(M)])
    return dict(get=get, set=put, options={"SKIP_SAVE"})


def _item(j):
    """Un élément de la liste en cours de modification"""
    def get(o):
        L = items(o, editing[1]) if editing[0] == o.name else []
        return L[j] if j < len(L) else ""

    def put(o, v):
        L = items(o, editing[1]) if editing[0] == o.name else []
        if j < len(L) and v.strip():
            L[j] = v.replace("\n", " ").strip()
            put_text(o, editing[1], FX["menu"][3][1], "\n".join(L))
    return dict(get=get, set=put, options={"SKIP_SAVE"})


def _name(i):
    def get(o):
        return next((title(o, n, k) for n, k, _on in stack(o) if n == i), "")
    return dict(get=get, set=lambda o, v: rename(o, i, v) if any(q[0] == i for q in stack(o)) else None, options={"SKIP_SAVE"})


def _layers(self, context):
    global _kept
    me = decor_objets.vise(context)
    kind = next((k for n, k, _on in stack(me) if n == self.i), "layer") if me else "layer"
    _kept = [("", "Aucun", "")] + [(o.name, o.name, "") for o in (T().layers(context) if T() else ()) if able(me, kind, o)]
    return _kept


class AK_OT_fx_layer(bpy.types.Operator):
    "Choisir le calque visé"
    bl_idname = "nemo_kit.fx_layer"
    bl_label = "Calque"
    bl_options = {"REGISTER", "UNDO"}
    bl_property = "to"
    i: IntProperty()
    key: StringProperty()
    to: EnumProperty(items=_layers)

    def invoke(self, context, event):
        context.window_manager.invoke_search_popup(self)
        return {"FINISHED"}

    def execute(self, context):
        kind, q = next((k, q) for n, k, _on in stack(decor_objets.vise(context)) if n == self.i for q in FX[k][3] if q[0] == self.key)
        x = bpy.data.objects.get(self.to)
        set_param(decor_objets.vise(context), self.i, q, x)
        if kind == "boole" and x:                       # le calque fondu dans l'autre ne se voit plus seul
            from .mattes import hide
            hide(x)
            T().refresh_visibility(context.scene)
        return {"FINISHED"}


class AK_OT_fx_choice(bpy.types.Operator):
    "Choisir dans la liste"
    bl_idname = "nemo_kit.fx_choice"
    bl_label = "Choisir"
    bl_options = {"REGISTER", "UNDO"}
    i: IntProperty()
    key: StringProperty()
    v: IntProperty(default=-1)

    def _q(self, context):
        return next((k, q) for n, k, _on in stack(decor_objets.vise(context)) if n == self.i for q in FX[k][3] if q[0] == self.key)

    def invoke(self, context, event):
        if self.v >= 0:
            return self.execute(context)
        kind, q = self._q(context)
        i, key = self.i, self.key

        def draw(menu, _context):
            for n, name in enumerate(items(decor_objets.vise(context), i), 1) if kind == "menu" else enumerate(CHOICE[kind, key]):
                b = menu.layout.operator("nemo_kit.fx_choice", text=name, translate=False)
                b.i, b.key, b.v = i, key, n
        context.window_manager.popup_menu(draw, title=q[1])
        return {"FINISHED"}

    def execute(self, context):
        q = self._q(context)[1]
        set_param(decor_objets.vise(context), self.i, q, self.v)
        if q[2] == I:
            _key(decor_objets.vise(context), path(self.i, self.key))
        return {"FINISHED"}


class AK_OT_fx_items(bpy.types.Operator):
    "Modifier les éléments de la liste"
    bl_idname = "nemo_kit.fx_items"
    bl_label = "Éléments de la liste"
    bl_options = {"REGISTER", "UNDO"}
    do: EnumProperty(items=[("OPEN", "Modifier les éléments", ""), ("ADD", "Ajouter un élément", ""), ("REMOVE", "Supprimer cet élément", ""), ("UP", "Monter", "")])
    i: IntProperty()
    j: IntProperty()

    @classmethod
    def description(cls, context, p):
        return p.bl_rna.properties["do"].enum_items[p.do].name

    def execute(self, context):
        o, i, j = decor_objets.vise(context), self.i, self.j
        L = items(o, i)
        if self.do == "OPEN":
            editing[:] = [None, 0] if editing == [o.name, i] else [o.name, i]
            return {"FINISHED"}
        if self.do == "ADD" and len(L) < ITEMS:
            L.append(f"Élément {len(L) + 1}")
        elif self.do == "REMOVE" and len(L) > 1:
            del L[j]
        elif self.do == "UP" and j:
            L[j - 1], L[j] = L[j], L[j - 1]
        put_text(o, i, FX["menu"][3][1], "\n".join(L))
        return {"FINISHED"}


class AK_OT_fx_matrix(bpy.types.Operator):
    "Taille de la matrice"
    bl_idname = "nemo_kit.fx_matrix"
    bl_label = "Taille de la matrice"
    bl_options = {"REGISTER", "UNDO"}
    i: IntProperty()
    rows: IntProperty()                                 # lignes et colonnes en plus ou en moins
    cols: IntProperty()

    @classmethod
    def description(cls, context, p):
        return ("Ajouter une ligne" if p.rows > 0 else "Enlever une ligne") if p.rows else "Ajouter une colonne" if p.cols > 0 else "Enlever une colonne"

    def execute(self, context):
        o = decor_objets.vise(context)
        M = grid(o, self.i)
        if not M:
            return {"CANCELLED"}
        h, w = max(1, min(GRID, len(M) + self.rows)), max(1, min(GRID, len(M[0]) + self.cols))
        write_grid(o, self.i, [[M[r][c] if r < len(M) and c < len(M[0]) else 0 for c in range(w)] for r in range(h)])
        return {"FINISHED"}


def _wide():
    """Les champs des contrôles au-delà du douzième (calques Rive) : un nombre, un point, une couleur, une case, un texte, un nom"""
    for i in range(SLOTS + 1, WIDE + 1):
        yield f"ak_b{i}", BoolProperty(name="Case", **_check(i))
        yield f"ak_t{i}", StringProperty(name="Valeur", **_text(i))
        yield f"ak_n{i}", StringProperty(name="Nom de l'effet", **_name(i))
        yield f"ak_f{i}_0", FloatProperty(name="Réglage", precision=1, step=100, **_field(i, 0, False))
        yield f"ak_c{i}_0", FloatVectorProperty(name="Couleur", subtype="COLOR", size=4, min=0, max=1, **_field(i, 0, True))
        for j in (0, 1):
            yield f"ak_x{i}_{j}", FloatProperty(name="Réglage", subtype="PIXEL", precision=1, step=100, **_field(i, j, False))


classes = (AK_OT_fx_add, AK_OT_fx_aim, AK_OT_fx_edit, AK_OT_fx_layer, AK_OT_fx_choice, AK_OT_fx_items, AK_OT_fx_matrix)


def register():
    for c in classes:
        bpy.utils.register_class(c)
    for i in range(1, SLOTS + 1):
        setattr(bpy.types.Object, f"ak_b{i}", BoolProperty(name="Case", **_check(i)))
        setattr(bpy.types.Object, f"ak_i{i}", IntProperty(name="Nombre entier", **_whole(i)))
        setattr(bpy.types.Object, f"ak_t{i}", StringProperty(name="Valeur", description="Texte, ou valeur écrite comme en JavaScript : [1, 2, 3], {a: 1, b: \"deux\"}", **_text(i)))
        setattr(bpy.types.Object, f"ak_m{i}", FloatVectorProperty(name="Matrice", size=GRID * GRID, precision=2, step=10, **_grid(i)))
        setattr(bpy.types.Object, f"ak_n{i}", StringProperty(name="Nom de l'effet", description="Double-cliquer pour renommer. Les expressions l'appellent par ce nom", **_name(i)))
        for j in range(FIELDS):
            setattr(bpy.types.Object, f"ak_f{i}_{j}", FloatProperty(name="Réglage", precision=1, step=100, **_field(i, j, False)))
            setattr(bpy.types.Object, f"ak_c{i}_{j}", FloatVectorProperty(name="Couleur", subtype="COLOR", size=4, min=0, max=1, **_field(i, j, True)))
        for f, (unit, ends) in FAMILIES.items():        # les mêmes réglages, écrits avec leur unité
            for j in RANKS[f]:
                setattr(bpy.types.Object, f"ak_{f}{i}_{j}", FloatProperty(name="Réglage", subtype=unit, precision=1, step=100, **({"soft_min": ends[0], "soft_max": ends[1]} if ends else {}), **_field(i, j, False, math.radians if f == "a" else None)))
    for name, p in _wide():
        setattr(bpy.types.Object, name, p)
    for j in range(ITEMS):
        setattr(bpy.types.Object, f"ak_e{j}", StringProperty(name="Élément", **_item(j)))


def unregister():
    for name, _p in _wide():
        delattr(bpy.types.Object, name)
    for j in range(ITEMS):
        delattr(bpy.types.Object, f"ak_e{j}")
    for i in range(1, SLOTS + 1):
        for k in "bnitm":
            delattr(bpy.types.Object, f"ak_{k}{i}")
        for j in range(FIELDS):
            delattr(bpy.types.Object, f"ak_f{i}_{j}")
            delattr(bpy.types.Object, f"ak_c{i}_{j}")
        for f in FAMILIES:
            for j in RANKS[f]:
                delattr(bpy.types.Object, f"ak_{f}{i}_{j}")
    for c in reversed(classes):
        bpy.utils.unregister_class(c)
