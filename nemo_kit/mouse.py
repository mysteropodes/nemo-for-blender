"""Clics, défilement et clic droit dans la timeline et la compo, avec les gestes d'After."""
import bpy
from bpy.props import EnumProperty, IntProperty, StringProperty
from . import anchor, canvas, dims, drawings, ease_strip, expr_field, exprs, folders, fx, fx_clip, graph, graph_edit, index, links, mattes, multiparent, precomp, skin, source_text, tl_appui, tl_data, tl_defile, tl_gestes, tl_keys, tlinks, trace, traj, units
from .units import T, in_comp


def comp_view(context):
    """Dans la vue d'une compo, cadrée par sa caméra ?"""
    r = getattr(context.space_data, "region_3d", None)
    return in_comp(context.scene) and r is not None and r.view_perspective == "CAMERA"


def in_timeline(context):
    return bool(T()) and T().is_open(context)


class AK_OT_tl_click(bpy.types.Operator):
    "Colonnes de la timeline : œil, solo, verrou, étiquette, fx, 3D, mode, chronomètre"
    bl_idname = "nemo_kit.tl_click"
    bl_label = "Clic dans la timeline"
    bl_options = {"REGISTER", "UNDO"}

    @tl_appui.starts
    def invoke(self, context, event):
        from . import columns
        t = T()
        self.menu, self.paint, self.whip, self.to = "", None, None, None
        if not in_timeline(context):
            return {"PASS_THROUGH"}
        region, mx, my, u = context.region, event.mouse_region_x, event.mouse_region_y, t.px
        rows, subs, y_top, _rh = t.rows(context, region)
        if region.type == "CHANNELS" and my <= t.foot(region)[1] and columns.press(region, mx):
            return {"FINISHED"}
        if my >= t.marker_band(region)[0] or my <= t.foot(region)[1]:
            band = region.type == "CHANNELS" and t.marker_band(region)[0] <= my < t.work_band(region)[1]
            return {"FINISHED"} if band else {"PASS_THROUGH"}       # les titres des colonnes ne font rien ; la recherche, au-dessus, reste à Blender
        row, sub = t.row_at(rows, y_top, my), t.row_at(subs, y_top, my)
        if region.type == "WINDOW":                     # un calque verrouillé ne bouge pas
            o = row[1] if row else sub[0] if sub and sub[1] != t.ROW_FOLDER else None
            return {"FINISHED"} if o is not None and o.hide_select else {"PASS_THROUGH"}
        if region.type != "CHANNELS":
            return {"PASS_THROUGH"}
        from . import cells
        cells.span = None
        if row or sub and sub[1] == t.ROW_FOLDER:         # cliquer un calque ou un dossier oublie l'effet choisi
            fx_clip.clear()
        if row:
            self.layer(context, event, row, mx, skin.cols(region), u, t)
        elif sub and sub[1] == t.ROW_FOLDER:
            self.dossier(context, event, sub, mx, u, t)
        elif sub and sub[1] == ease_strip.CV:
            ease_strip.click(context, event, sub[0])
        elif sub and sub[1].startswith(expr_field.EX):
            expr_field.click(self, context, event, sub, mx)
        elif sub and sub[1] == skin.TR_ROW:
            t.unfold(sub[0])
        elif sub and sub[1] == skin.MP_ROW:             # plie ou déplie les influences
            P, was = set(multiparent.paths(sub[0])), set(t.shown(sub[0]))
            t.show(sub[0], was - P if was & P else was | P, keep=True)
        elif sub and sub[1].startswith(skin.GR_ROW):    # plie ou déplie un groupe, et avec Cmd (Ctrl) tout ce qu'il contient
            o, k = sub[0], sub[1][len(skin.GR_ROW):]
            on = k not in tl_data.plis(o)
            tl_data.plie(o, [k] + ([f"FX{q[0]}" for q in fx.stack(o)] if k == "FX" and (event.oskey or event.ctrl) else []), on)
        elif sub and sub[1].startswith(skin.MT_ROW):
            self.matte(context, sub[0], int(sub[1][len(skin.MT_ROW):]), mx, skin.cols(region), (sub[2] + sub[3]) / 2, u)
        elif sub and sub[1].startswith(skin.FX_ROW):
            self.effect(context, event, sub[0], int(sub[1][len(skin.FX_ROW):]), mx, u, t)
        elif sub and sub[1] != t.ROW_FOLDER and not sub[1].startswith("\x00"):
            self.prop(context, event, sub[0], sub[1], sub[4], mx, u, t)
        elif sub and sub[1] == t.ROW_BONES:
            sub[0].ak_os_liste = not sub[0].ak_os_liste
        elif sub and sub[1].startswith(t.ROW_BONE):
            self.bone(context, sub[0], sub[1][len(t.ROW_BONE):], sub[4], mx, u, t)
        elif not event.shift:                           # sous la dernière ligne : plus rien de choisi
            t.drop_keys(context)
            t.pick(context, [])
        t.redraw()
        if self.menu or self.paint or self.whip:                                   # ouvert au relâchement, sinon celui-ci choisirait la première ligne
            context.window_manager.modal_handler_add(self)
            return {"RUNNING_MODAL"}
        return {"FINISHED"}

    def rolled(self, d):
        """La liste a défilé sous la souris : le départ du fil, ou du glissé, reste sur sa ligne"""
        if self.whip:
            o, p, i, (x, y) = self.whip
            self.whip = o, p, i, (x, y + d)
            if self.to:
                self.to = *self.to[:3], (x, y + d)
        else:
            self.my += d

    @tl_defile.rolling(lambda self, event: bool(self.whip or self.paint))
    def modal(self, context, event):
        t = T()
        if event.type == "MOUSEMOVE" and (self.paint or self.whip):
            if self.whip:
                t.whip = (*self.whip[3], event.mouse_region_x, event.mouse_region_y)
            else:                                       # glisser sur la colonne : les calques survolés prennent la même valeur
                rows, _s, y_top, _h = t.rows(context, context.region)
                my = tl_defile.held(context, event.mouse_region_y)
                lo, hi = sorted((self.my, my))
                for _i, o, y0, y1 in rows:
                    if y0 < hi and y1 > lo and getattr(o, self.paint[0]) != self.paint[1] and not (self.paint[0] == "hide_select" and "ak_verrou" in o):
                        setattr(o, *self.paint)
                        if self.paint == ("hide_select", True):
                            o.select_set(False)
                self.my = my
            t.redraw()
            return {"RUNNING_MODAL"}
        if self.whip and (event.type in {"ESC", "RIGHTMOUSE"} or event.type == "LEFTMOUSE" and event.value == "RELEASE"):
            t.whip = None
            if self.to:
                return self.drop(context, event, t)
            q = t.row_at(t.rows(context, context.region)[1], t.marker_band(context.region)[0], event.mouse_region_y) if event.type == "LEFTMOUSE" and tl_defile.seen(context, event.mouse_region_y) else None
            if q and not q[1].startswith("\x00"):
                links.whip(self, context, *self.whip[:3], q)
            t.redraw()
            return {"FINISHED"}
        if event.type == "LEFTMOUSE" and event.value == "RELEASE":
            if self.paint:
                return {"FINISHED"}
            if self.menu == "PARENT":
                bpy.ops.nemo_kit.parent_list("INVOKE_DEFAULT", child=self.obj)
            else:
                bpy.ops.wm.call_menu(name=self.menu)
            return {"FINISHED"}
        return {"RUNNING_MODAL"}

    def drop(self, context, event, t):
        """Fin du fil : le calque ou le dossier visé devient le cache, ou le parent"""
        what, o, i, x0 = self.to
        t.redraw()
        if event.type != "LEFTMOUSE":
            return {"CANCELLED"}
        mx, my, region = event.mouse_region_x, event.mouse_region_y, context.region
        if abs(mx - x0[0]) < t.px(5) and abs(my - x0[1]) < t.px(9):          # simple clic sur la spirale : la liste
            if what == "PARENT":
                if multiparent.on(o):
                    self.pick(context, o, t)
                    bpy.ops.wm.call_menu(name="AK_MT_parents")
                else:
                    bpy.ops.nemo_kit.parent_list("INVOKE_DEFAULT", child=o.name)
            else:
                bpy.ops.wm.call_menu(name="AK_MT_matte")
            return {"FINISHED"}
        if not tl_defile.seen(context, my):                                  # lâché hors de la liste : pas de lien avec un calque qu'on ne voit pas
            return {"CANCELLED"}
        rows, subs, y_top, _h = t.rows(context, region)
        row, sub = t.row_at(rows, y_top, my), t.row_at(subs, y_top, my)
        x = row[1] if row else sub[0] if sub else None
        if isinstance(x, bpy.types.Collection):
            x = precomp.make(context.scene, x)
        if x is None or x == o:
            return {"CANCELLED"}
        if what == "PARENT":
            bone = sub[1][len(t.ROW_BONE):] if sub and sub[1].startswith(t.ROW_BONE) else (tl_data.bone_of(sub[1]) or ("",))[0] if sub else ""
            multiparent.drop(context, o, x, bone, event.shift, event.alt)
            return {"FINISHED"}
        c = precomp.folder(x, context.scene)
        bpy.ops.nemo_kit.track_matte(do="ADD" if i < 0 and len(o.ak_mattes) > 1 else "SWAP" if len(o.ak_mattes) else "SET", layer=o.name, name=(c or x).name, folder=bool(c), i=max(i, 0))
        return {"FINISHED"}

    def matte(self, context, o, i, mx, c, y, u):
        """Colonne Cache : spirale à tirer, liste, alpha ou luminance, inversé. i = -1 : la ligne du calque"""
        x, n, wm = mx - c["cache"], len(o.ak_mattes), context.window_manager
        wide = c.get("mw", u(200))
        if o.hide_select or not mattes.can(o):
            return True
        if x < 0:
            return True
        one = i if i >= 0 else 0 if n == 1 else None
        wm.ak_matte_on, wm.ak_matte_i = o.name, i
        if i >= 0 and "matte" in c and abs(mx - c["parent"] - u(8)) <= u(8):
            bpy.ops.nemo_kit.track_matte(do="REMOVE", layer=o.name, i=i)
        elif x < u(17):
            at = c["cache"] + u(8), y
            self.whip, self.to = (o, "", None, at), ("MATTE", o, i, at)
        elif one is not None and abs(x - wide + u(28)) <= u(8):
            bpy.ops.nemo_kit.track_matte(do="MODE", layer=o.name, i=one)
        elif one is not None and abs(x - wide + u(12)) <= u(8):
            bpy.ops.nemo_kit.track_matte(do="INVERT", layer=o.name, i=one)
        elif x < wide:
            self.menu = "AK_MT_matte"
        return True

    def layer(self, context, event, row, mx, c, u, t):
        from . import columns
        o = row[1]
        near = lambda x: abs(mx - u(x)) <= u(8)
        if mx < u(skin.EYE + 8):
            o.ak_visible = not o.ak_visible
            self.paint, self.my = ("ak_visible", o.ak_visible), event.mouse_region_y
        elif near(skin.SOLO):
            o.ak_solo = not o.ak_solo
            self.paint, self.my = ("ak_solo", o.ak_solo), event.mouse_region_y
        elif near(skin.LOCK) and "ak_verrou" in o:
            self.report({"INFO"}, "Verrouillé par son dossier")
        elif near(skin.LOCK):
            o.hide_select = not o.hide_select
            self.paint, self.my = ("hide_select", o.hide_select), event.mouse_region_y
            if o.hide_select:
                o.select_set(False)
        elif near(skin.LABEL):
            if not o.select_get():
                t.pick(context, [o])
            context.view_layer.objects.active = o
            self.menu = "AK_MT_label"
        elif near(skin.TWIRL):
            t.unfold(o)
        elif o.hide_select:
            return True
        elif mx >= c["end"]:
            return columns.pull(o.name, False, c, mx, event.alt)
        elif mx >= c["parent"]:
            self.link(context, event, o, mx, c, (row[2] + row[3]) / 2, u)
        elif "matte" in c and mx >= c["matte"]:
            self.pick(context, o, t)
            return self.matte(context, o, -1, mx, c, (row[2] + row[3]) / 2, u)
        elif "mode" in c and mx >= c["mode"]:
            if o.get("ak_calque") and o.active_material:
                self.pick(context, o, t)
                self.menu = "AK_MT_mode"
        elif "shy" in c and abs(mx - c["shy"]) <= u(9):
            self.hush(context, o, event)
        elif "fx" in c and abs(mx - c["cube"]) <= u(10):
            self.pick(context, o, t)
            if bpy.ops.nemo_kit.layer_3d.poll():
                bpy.ops.nemo_kit.layer_3d()
        elif "fx" in c and abs(mx - c["blur"]) <= u(9):
            on = not o.ak_flou
            for q in (T().picked_layers(context) if o.select_get() else [o]):
                q.ak_flou = on
        elif "fx" in c and abs(mx - c["fx"]) <= u(10):
            if fx.stack(o):
                bpy.ops.nemo_kit.fx_edit(do="ALL")
                return True
            on = any(m.show_viewport for m in o.modifiers)
            for m in o.modifiers:
                m.show_viewport = m.show_render = not on
        elif event.value == "DOUBLE_CLICK":
            self.pick(context, o, t)
            bpy.ops.nemo_kit.layer_rename("INVOKE_DEFAULT")
        else:
            bpy.ops.nemo_kit.row_drag("INVOKE_DEFAULT", shift=event.shift, cmd=event.ctrl or event.oskey)
        return True

    def dossier(self, context, event, sub, mx, u, t):
        from . import columns
        near = lambda x: abs(mx - u(x)) <= u(8)
        c, w = sub[0], skin.cols(context.region)
        y, k = (sub[2] + sub[3]) / 2, precomp.ctl(c)
        if mx < u(skin.EYE + 8):
            c.ak_hide = not c.ak_hide
        elif near(skin.SOLO):
            c.ak_solo = not c.ak_solo
        elif near(skin.LOCK):
            c.ak_lock = not c.ak_lock
        elif near(skin.TWIRL):
            c.ak_ouvert = not c.ak_ouvert
        elif c.ak_lock and mx >= (w["name"] if k else w["end"]):
            pass
        elif "shy" in w and abs(mx - w["shy"]) <= u(9):
            self.hush(context, c, event)
        elif mx >= w["end"]:
            return columns.pull(c.name, True, w, mx, event.alt)
        elif k and mx >= w["parent"]:
            self.link(context, event, k, mx, w, y, u, c)
        elif k and "matte" in w and mx >= w["matte"]:
            if not k.select_get():
                folders.focus(context, c)
            return self.matte(context, k, -1, mx, w, y, u)
        elif k and "mode" in w and mx >= w["mode"]:
            folders.focus(context, c)
            self.menu = "AK_MT_mode"
        elif k and "fx" in w and abs(mx - w["fx"]) <= u(10) and fx.stack(k):
            folders.focus(context, c)
            bpy.ops.nemo_kit.fx_edit(do="ALL")
        elif event.value == "DOUBLE_CLICK":
            precomp.enter(context, c)
        else:
            bpy.ops.nemo_kit.row_drag("INVOKE_DEFAULT", shift=event.shift, cmd=event.ctrl or event.oskey)
        return True

    def hush(self, context, x, event):
        """Le fantôme d'une ligne : ce calque ou ce dossier, et ceux qui sont choisis avec lui"""
        sc, on = context.scene, not x.ak_shy
        L = precomp.items(T().picked_layers(context), sc)
        for q in L if x in L else [x]:
            q.ak_shy = on
        if not sc.ak_shy_on:                            # sinon les lignes s'en vont sous la souris
            if isinstance(x, bpy.types.Object):
                self.paint, self.my = ("ak_shy", on), event.mouse_region_y
            if on:
                self.report({"INFO"}, "Timide : allumer le petit fantôme en haut de la timeline pour cacher ces calques de la liste")

    def link(self, context, event, o, mx, c, y, u, home=None):
        """Colonne Parent : la spirale se tire (Maj ajoute un parent, Alt y passe à l'image affichée), le reste ouvre la liste. home : le dossier dont o est le contrôle"""
        self.obj, at = o.name, (c["parent"] + u(8), y)
        if mx < c["parent"] + u(17):
            self.whip, self.to = (o, "", None, at), ("PARENT", o, -1, at)
        elif multiparent.on(o) or event.shift:
            folders.focus(context, home) if home else self.pick(context, o, T())
            self.menu = "AK_MT_parents"
        else:
            self.menu = "PARENT"

    def bone(self, context, o, name, depth, mx, u, t):
        if o.hide_select:
            return
        if abs(mx - skin.bone_triangle_x(t.ROW_BONE + name, depth)) <= u(8):
            t.unfold_bone(o, name)
        else:
            t.pick_bone(context, o, name)

    @staticmethod
    def pick(context, o, t):
        if not o.select_get():
            t.pick(context, [o])
        context.view_layer.objects.active = o

    def effect(self, context, event, o, i, mx, u, t):
        """Titre d'un effet : « fx » l'éteint ou l'allume, le nom le choisit et le montre dans Options d'effet."""
        self.pick(context, o, t)
        if mx < u(skin.EYE + 10):
            bpy.ops.nemo_kit.fx_edit(do="TOGGLE", i=i)
        elif abs(mx - u(skin.WATCH - 12)) <= u(8):      # triangle : ses réglages ; avec Cmd (Ctrl), ceux de tous les effets du calque
            tl_data.plie(o, [f"FX{q[0]}" for q in fx.stack(o)] if event.oskey or event.ctrl else [f"FX{i}"], f"FX{i}" not in tl_data.plis(o))
        else:
            fx_clip.pick_fx(o, i, event.shift or event.oskey or event.ctrl)
            fx.show_controls(context)
        return True

    def prop(self, context, event, o, p, ci, mx, u, t):
        near, sc = (lambda x, r=8: abs(mx - u(x)) <= u(r)), context.scene
        if o.hide_select:
            return True
        if p == drawings.PATH:
            return drawings.click(self, context, event, o, mx, u)
        frames = sorted(f for f, _s in t.key_marks(o, p, ci))
        x = skin.cols(context.region)["parent"] + u(8)
        if abs(mx - x) <= u(8):                         # pickwhip : tirer jusqu'à la propriété à suivre
            y0, y1 = next((q[2], q[3]) for q in t.rows(context, context.region)[1] if q[0] == o and q[1] == p and q[4] == ci)
            self.whip = o, p, ci, (x, (y0 + y1) / 2)
            return True
        if near(skin.K_PREV, 7):
            before = [f for f in frames if f < sc.frame_current - .5]
            if before:
                sc.frame_set(round(before[-1]))
        elif near(skin.K_NEXT, 7):
            after = [f for f in frames if f > sc.frame_current + .5]
            if after:
                sc.frame_set(round(after[0]))
        elif p == source_text.PATH and near(skin.K_KEY, 7) and frames:
            if any(abs(f - sc.frame_current) < .5 for f in frames):
                o.keyframe_delete(p, frame=sc.frame_current)
            else:
                source_text.key(o, sc.frame_current)
        elif p == trace.PATH and near(skin.K_KEY, 7) and frames:      # losange : ajoute ou retire la clé de forme
            if any(abs(f - sc.frame_current) < .5 for f in frames):
                o.keyframe_delete(p, frame=sc.frame_current)
            else:
                trace.key(o, sc.frame_current)
        elif near(skin.WATCH) and event.alt:            # Alt+clic sur le chronomètre : expression
            expr_field.stopwatch(self, context, o, p)
        elif near(skin.WATCH - 13, 5) and expr_field.has(o, p):
            expr_field.twirl(o, p)
        elif near(skin.WATCH):
            dims.stopwatch(o, p, ci) if ci is not None and dims.divided(o, p) else stopwatch(context, o, p)
        elif p == "scale" and ci is None and near(skin.LINK) and units.ae(o, p):
            o.ak_scale_free = not o.ak_scale_free
        elif mx >= u(skin.VALUE - 4) and (fx.spec(o, p) or (0, 0, (0, 0, 0)))[2][2] == fx.C:
            i, kind, q = fx.spec(o, p)
            self.pick(context, o, t)
            bpy.ops.nemo_kit.fx_color("INVOKE_DEFAULT", field=f"ak_c{i}_{[x[0] for x in fx.FX[kind][3]].index(q[0])}", label=q[1])
        elif u(skin.PROP - 2) <= mx < u(skin.LINK - 8):     # le nom de la propriété sélectionne toutes ses clés
            if not event.shift:
                t.drop_keys(context)
            t.pick(context, [o], extend=event.shift)
            on = not graph.on(context) or graph_edit.pick(context, o, p, ci, event.shift)
            for fc in t.curves_for(o, p, ci):
                for k in fc.keyframe_points:
                    tl_keys.pick_key(k, on)
            if on and fx_clip.able(o, p):                  # Cmd+C copie alors la propriété elle-même
                fx_clip.pick(("PROP", o.name, p, ci), event.shift)
            else:
                fx_clip.clear()
        elif near(skin.K_KEY):                          # losange : ajoute ou retire la clé à la tête de lecture
            tl_gestes.flip_key(context, o, p, ci)
        else:
            z = next((i for i, _s, a, b in t.value_boxes(o, p, ci) if a - u(3) <= mx <= b + u(3)), "")
            if z == "":
                self.pick(context, o, t)
            elif p == source_text.PATH:
                self.pick(context, o, t)
                tl_gestes.edit(context, o)
            else:
                bpy.ops.nemo_kit.tl_value("INVOKE_DEFAULT", True, name=o.name, path=p, index=-1 if z is None else z)
        return True


def stopwatch(context, o, p):
    """Chronomètre : pose une première clé, ou efface toutes les clés en gardant la valeur du moment."""
    t = T()
    if p == trace.PATH:
        _drop(o, p) if t.curves_for(o, p) else trace.key(o, context.scene.frame_current)
        return
    if p == source_text.PATH:
        source_text.clear(o) if t.curves_for(o, p) else source_text.key(o, context.scene.frame_current)
        return
    if p == index.PATH:
        index.watch(o, context.scene.frame_current)
        return
    if p == anchor.PATH:
        anchor.watch(context, o)
        return
    if t.curves_for(o, p):
        if exprs.on(o, p) and p != "location":          # la valeur d'avant l'expression reste
            v = exprs.raw(o, p, context.scene.frame_current)
            _drop(o, p)
            for i, w in enumerate(v if isinstance(v, list) else [v]):
                R = exprs.recs(o)
                if isinstance(v, list):
                    R[p]["base"][i] = w
                else:
                    R[p]["base"] = w
                exprs._save(o, R)
            o.update_tag()
            return
        v = o.path_resolve(p)
        v = v.copy() if hasattr(v, "copy") else v
        if traj.on(o) and p == "location":
            _drop(o, p)
            traj.forget(o)
            return
        _drop(o, p)
        try:
            setattr(o, p, v)
        except (AttributeError, TypeError):
            o[p[2:-2]] = v
            o.update_tag()
        return
    if p == units.OPA:
        t.prepare_opacity(o)
    f = context.scene.frame_current
    v = exprs.raw(o, p, f) if exprs.on(o, p) and p != "location" else None
    o.keyframe_insert(p, frame=f)
    fx.hold(o, p, f)
    if v is not None:                                  # la clé porte la valeur d'avant l'expression, pas son résultat
        for fc in t.curves_for(o, p):
            for k in fc.keyframe_points:
                k.co.y = v[fc.array_index] if isinstance(v, list) else v
            fc.update()


def _drop(o, path, i=None):
    act = o.animation_data.action
    for layer in getattr(act, "layers", ()):
        for strip in layer.strips:
            for bag in getattr(strip, "channelbags", ()):
                if bag.slot == o.animation_data.action_slot:
                    for fc in [f for f in bag.fcurves if f.data_path == path and i in (None, f.array_index)]:
                        bag.fcurves.remove(fc)


class AK_OT_stopwatch(bpy.types.Operator):
    "Chronomètre : anime la propriété à partir d'ici, ou retire toutes ses clés"
    bl_idname = "nemo_kit.stopwatch"
    bl_label = "Chronomètre"
    bl_options = {"REGISTER", "UNDO"}
    path: StringProperty()

    @classmethod
    def poll(cls, context):
        return context.object is not None and bool(T())

    def execute(self, context):
        stopwatch(context, context.object, self.path)
        T().redraw()
        return {"FINISHED"}


class AK_OT_fx_color(bpy.types.Operator):
    "Choisir la couleur"
    bl_idname = "nemo_kit.fx_color"
    bl_label = "Couleur"
    field: StringProperty()
    label: StringProperty()

    def invoke(self, context, event):
        return context.window_manager.invoke_popup(self, width=220)

    def draw(self, context):
        self.layout.label(text=self.label)
        self.layout.template_color_picker(context.object, self.field, value_slider=True)
        self.layout.prop(context.object, self.field, text="")

    def execute(self, context):
        return {"FINISHED"}


class AK_OT_tl_scroll(bpy.types.Operator):
    "Molette ou deux doigts : défile dans les calques. Avec Maj : dans le temps. Avec Alt ou Cmd : zoome dans le temps"
    bl_idname = "nemo_kit.tl_scroll"
    bl_label = "Défiler dans la timeline"
    wheel: IntProperty(default=0, options={"SKIP_SAVE"})
    zoom: IntProperty(default=0, options={"SKIP_SAVE"})

    def invoke(self, context, event):
        t = T()
        if not in_timeline(context) or context.region.type not in {"WINDOW", "CHANNELS"}:
            return {"PASS_THROUGH"}
        if self.wheel:
            dx, dy = 0, self.wheel * 2 * 20 * t.ui_scale()
            if event.shift:
                dx, dy = -dy * 1.5, 0
        elif not self.zoom:
            dx, dy = event.mouse_x - event.mouse_prev_x, event.mouse_y - event.mouse_prev_y
        win = next(r for r in context.area.regions if r.type == "WINDOW")
        curves = graph.on(context) and context.region.type == "WINDOW" and graph_edit.inside(context, event.mouse_region_y) and not self.zoom and not event.alt
        if curves and (event.ctrl or event.oskey or abs(dy) >= abs(dx)):
            graph_edit.scroll(context, event, self.wheel, dx, dy)
            return {"FINISHED"}
        with context.temp_override(region=win):
            if self.zoom or event.alt or event.ctrl or event.oskey:
                n = self.zoom or (1 if dy < 0 else -1)
                f = .12 if n > 0 else -.12
                bpy.ops.view2d.zoom_in("EXEC_REGION_WIN", zoomfacx=f, zoomfacy=0) if n > 0 else bpy.ops.view2d.zoom_out("EXEC_REGION_WIN", zoomfacx=f, zoomfacy=0)
                return {"FINISHED"}
            if abs(dx) > abs(dy):
                bpy.ops.view2d.pan("EXEC_REGION_WIN", deltax=int(-dx), deltay=0)
                return {"FINISHED"}
        t.scroll(context, context.region, context.scene.ak_defile + dy)
        t.redraw()
        return {"FINISHED"}


class AK_OT_comp_nav(bpy.types.Operator):
    "Compo : molette ou deux doigts pour zoomer, bouton du milieu ou H pour déplacer"
    bl_idname = "nemo_kit.comp_nav"
    bl_label = "Naviguer dans la compo"
    action: EnumProperty(items=[("ZOOM", "Zoom", ""), ("PAN", "Déplacer", ""), ("IN", "Zoom avant", ""), ("OUT", "Zoom arrière", ""), ("FIT", "Adapter", "")])

    def invoke(self, context, event):
        if not comp_view(context):
            return {"PASS_THROUGH"}
        r3 = context.space_data.region_3d
        if self.action == "PAN":
            return bpy.ops.view3d.move("INVOKE_DEFAULT") and {"FINISHED"}
        if self.action == "FIT":
            canvas.fit(context)
            return {"FINISHED"}
        d = {"IN": 5, "OUT": -5}.get(self.action)
        if d is None:
            d = (event.mouse_y - event.mouse_prev_y) * .12
        r3.view_camera_zoom = max(-30, min(600, r3.view_camera_zoom + d))
        return {"FINISHED"}


class AK_OT_context_menu(bpy.types.Operator):
    "Clic droit : menu du calque, ou Nouveau dans le vide"
    bl_idname = "nemo_kit.context_menu"
    bl_label = "Menu contextuel"

    def invoke(self, context, event):
        from . import columns
        t = T()
        if not in_timeline(context) or not in_comp(context.scene):
            return {"PASS_THROUGH"}
        region, my = context.region, event.mouse_region_y
        if columns.menu(context, event):
            return {"FINISHED"}
        if region.type == "WINDOW" and t.work_band(region)[0] <= my <= t.work_band(region)[1] and context.scene.use_preview_range:
            bpy.ops.wm.call_menu(name="AK_MT_work")
            return {"FINISHED"}
        if region.type == "WINDOW" and graph.on(context) and graph_edit.menu(context, event):
            return {"FINISHED"}
        z = tlinks.at(context, event.mouse_region_x, my) if region.type == "WINDOW" else None
        if z and not isinstance(z[0], bpy.types.Collection) and z[1] in {tlinks.dot(*q) for q in tlinks.slots(z[0], context.scene)}:
            bpy.ops.nemo_kit.time_link("EXEC_DEFAULT", True, mode="off", child=z[0].name, which=z[1])      # clic droit sur un point lié : délier
            return {"FINISHED"}
        z = t.key_at(context, event.mouse_region_x, my) if region.type == "WINDOW" else None
        if z is not None and not z[0].hide_select:      # menu des clés ; une clé pas encore choisie le devient, seule
            o, p, ci, f = z
            if not t.is_key_picked(o, f, p, ci):
                t.drop_keys(context)
                t.pick(context, [o])
                for fc in t.curves_for(o, p, ci):
                    for k in fc.keyframe_points:
                        if abs(k.co.x - f) < tl_keys.BY_FRAME:
                            tl_keys.pick_key(k)
                t.redraw()
            bpy.ops.wm.call_menu(name="AK_MT_keys_kind")
            return {"FINISHED"}
        rows, subs, _y, _h = t.rows(context, region)
        top = t.marker_band(region)[0]
        row, sub = t.row_at(rows, top, my), t.row_at(subs, top, my)
        if sub and sub[1] == drawings.PATH and not sub[0].hide_select and my < top:
            drawings.menu(context, event, sub)
            return {"FINISHED"}
        if region.type == "WINDOW" and t.key_at(context, event.mouse_region_x, my) is not None:
            return {"PASS_THROUGH"}
        if sub and sub[1] == t.ROW_FOLDER:
            if not (precomp.ctl(sub[0]) and precomp.ctl(sub[0]).select_get()):
                folders.focus(context, sub[0])
            context.window_manager.ak_matte_on = ""
            bpy.ops.wm.call_menu(name="AK_MT_folder")
            return {"FINISHED"}
        if ease_strip.menu(context, event, sub):
            return {"FINISHED"}
        if sub and str(sub[1]).startswith(expr_field.EX):
            expr_field.menu(context, sub[0], sub[1][len(expr_field.EX):])
            return {"FINISHED"}
        if sub and isinstance(sub[0], bpy.types.Object) and not sub[0].hide_select and not str(sub[1]).startswith("\x00") and hasattr(sub[0], "ak_scale_free"):
            AK_OT_tl_click.pick(context, sub[0], t)
            dims.menu(sub[0], sub[1], sub[4])
            return {"FINISHED"}
        if sub and str(sub[1]).startswith(skin.FX_ROW) and not sub[0].hide_select and region.type == "CHANNELS":
            i = int(sub[1][len(skin.FX_ROW):])
            AK_OT_tl_click.pick(context, sub[0], t)
            if not fx_clip.lit(sub[0], i):
                fx_clip.pick_fx(sub[0], i)
            bpy.ops.wm.call_menu(name="AK_MT_fx_row")
            return {"FINISHED"}
        if row and context.scene.ak_2d and region.type == "WINDOW" and row[1].type == "GREASEPENCIL" and not row[1].hide_select:
            from . import anim2d, cells
            f = cells.AK_OT_cells.at(context, event)
            if not (cells.span and row[1].name in cells.span[0] and cells.span[1] <= f <= cells.span[2]):
                anim2d.pick(context, row[1])
                cells.span = (row[1].name,), f, f
                cells.AK_OT_cells.show(context, f)
            bpy.ops.wm.call_menu(name="AK_MT_cells")
            return {"FINISHED"}
        if row and not row[1].hide_select:
            AK_OT_tl_click.pick(context, row[1], t)
        context.window_manager.ak_matte_on = ""
        if row and region.type == "CHANNELS" and not row[1].hide_select and "NUM" not in columns.hidden and t.px(skin.NUM - 4) <= event.mouse_region_x < t.px(skin.TYPE - 6):
            bpy.ops.wm.call_menu(name="AK_MT_index")    # clic droit sur le numéro : l'ordre dans le temps
            return {"FINISHED"}
        if row and region.type == "CHANNELS" and not row[1].hide_select and skin.cols(region)["parent"] <= event.mouse_region_x < skin.cols(region)["end"]:
            bpy.ops.wm.call_menu(name="AK_MT_parents")
            return {"FINISHED"}
        bpy.ops.wm.call_menu(name="AK_MT_layer" if row else "AK_MT_new")
        return {"FINISHED"}


class AK_OT_edit_text(bpy.types.Operator):
    "Double-clic sur un texte : le modifier. Échap pour sortir"
    bl_idname = "nemo_kit.edit_text"
    bl_label = "Modifier le texte"
    bl_options = {"REGISTER", "UNDO"}
    leave: bpy.props.BoolProperty(default=False, options={"SKIP_SAVE"})

    def invoke(self, context, event):
        o = context.object
        if in_comp(context.scene) and precomp.is_ctl(o) and o.select_get() and not self.leave:
            precomp.enter(context, precomp.folder(o, context.scene))       # double-clic sur un dossier : l'ouvrir seul
            return {"FINISHED"}
        if in_comp(context.scene) and o and o.type == "CURVE" and o.get("ak_calque") and o.select_get() and not o.hide_select and not self.leave:
            return bpy.ops.nemo_kit.tool(tool="PEN")   # double-clic sur une forme : ses points
        if not in_comp(context.scene) or not o or o.type != "FONT" or (not self.leave and not o.select_get()):
            return {"PASS_THROUGH"}
        bpy.ops.object.mode_set(mode="OBJECT" if self.leave else "EDIT")
        if not self.leave:
            bpy.ops.font.select_all()
        return {"FINISHED"}


classes = (AK_OT_tl_click, AK_OT_stopwatch, AK_OT_fx_color, AK_OT_tl_scroll, AK_OT_comp_nav, AK_OT_context_menu, AK_OT_edit_text)


def _solo(self, context):
    if T() and context.scene:
        T().refresh_visibility(context.scene)


def register():
    bpy.types.Object.ak_solo = bpy.props.BoolProperty(name="Solo", default=False, update=_solo)
    for c in classes:
        bpy.utils.register_class(c)


def unregister():
    for c in reversed(classes):
        bpy.utils.unregister_class(c)
    del bpy.types.Object.ak_solo
