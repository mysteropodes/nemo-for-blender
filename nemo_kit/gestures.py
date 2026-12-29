"""Tout ce qui se tire dans la zone des barres : clés, points d'entrée et de sortie, calques, rectangle de sélection, bandes du haut.
Et les gestes repris de Nemo : boîte de clés, boîte de calques, influence, TimeOffset."""
import math
import bpy
from . import cage, decor_duree_ui, decor_objets, expr_field, folders, gestes_dessin, precomp, skin, tl_appui, tl_bords, tl_defile, tl_durees, tl_gestes, tl_keys, tlinks
from .gestes_cles import chosen, finish, put, set_influence, store, time_offset
from .gestes_tenue import Tenue
from .gestes_zones import hit, on_label
from .reperes import T, in_timeline

CARRY = {"KEY", "SPAN", "K_FILL", "EDGE"}              # ces gestes emportent ensemble les clés et les points choisis


class AK_OT_tl_gesture(Tenue, bpy.types.Operator):
    "Clés et calques : déplacer, décaler en escalier, espacer"
    bl_idname = "nemo_kit.tl_gesture"
    bl_label = "Geste dans la timeline"
    bl_options = {"REGISTER", "UNDO"}

    @tl_appui.starts
    def invoke(self, context, event):
        t = T()
        if not in_timeline(context) or context.region.type != "WINDOW":
            return {"PASS_THROUGH"}
        region, sc = context.region, context.scene
        mx, my = event.mouse_region_x, event.mouse_region_y
        if sc.ak_2d and region.type == "WINDOW":
            from . import cells, ease_strip
            if ease_strip.press(context, event):
                return {"CANCELLED"}                    # l'annulation est celle du geste de la bande
            if cells.hit(context, mx, my):
                bpy.ops.nemo_kit.cells("INVOKE_DEFAULT", alt=event.alt, shift=event.shift, cmd=event.oskey or event.ctrl)
                return {"FINISHED"}
        if event.value == "DOUBLE_CLICK" and tl_gestes.double(context, event):
            return {"FINISHED"}
        self.x, self.y, self.moved, self.keys, self.layers, self.edges, self.last, self.folder = mx, my, False, [], [], {}, 0, None
        self.free = self.off = False                   # clic sur une chose déjà choisie : la garder seule, ou l'enlever, au relâchement
        self.add = event.shift
        self.cmd = event.ctrl or event.oskey
        if event.alt and on_label(region, sc, mx, my):
            self.kind, self.c = "OFFSET", sc.frame_current
            return self.start(context)
        if event.alt:                                  # Alt sur un point de la barre : lien dans le temps
            z = tlinks.at(context, mx, my)
            if z and not isinstance(z[0], bpy.types.Collection) and not z[0].hide_select:
                bpy.ops.nemo_kit.time_drag("INVOKE_DEFAULT")
                return {"FINISHED"}
        if not event.alt and decor_duree_ui.sous(context, mx, my):
            return {"FINISHED"} if bpy.ops.nemo_kit.decor_duree("INVOKE_DEFAULT", do="TIRE") else {"CANCELLED"}
        band = tl_gestes.on_band(context, mx, my)
        if band:
            return self.band(context, event, *band)
        z = hit(context, mx, my)
        if z is None or z[0] in ("K_FILL", "L_FILL") and event.shift:
            if my >= t.marker_band(region)[0] or my <= t.foot(region)[1]:
                return {"PASS_THROUGH"}                # la règle et la réglette restent à Blender
            self.kind = "VOID"
            return self.start(context)
        self.kind, d = z
        if self.kind == "TAG":                         # un marqueur de calque : son propre geste, avec sa propre annulation
            return {"FINISHED"} if bpy.ops.nemo_kit.layer_marker_drag("INVOKE_DEFAULT") == {"FINISHED"} else {"CANCELLED"}
        if self.kind == "FADE":                        # le bout d'un fondu de son : pareil
            return {"FINISHED"} if bpy.ops.nemo_kit.sound_fade_drag("INVOKE_DEFAULT") == {"FINISHED"} else {"CANCELLED"}
        if self.kind == "EXPR":
            t.pick(context, [d[0]])
            bpy.ops.nemo_kit.expr_open(path=d[1], ci=-1 if d[2] is None else d[2])
            return {"FINISHED"}
        if self.kind in {"FIELD", "FIELD_H"}:
            return expr_field.press(context, self.kind, d)
        done = self.take(context, event, d)
        if done:
            return done
        self.orig, self.late = store(self.keys), self.lates()
        if self.kind in CARRY and not (self.kind == "K_FILL" and self.cmd):
            self.edges = tl_bords.chosen(context)
            self.was = {o: (t.span_of(o, sc), o.ak_duree, tuple(o.ak_teinte)) for o in self.edges}
        self.alt = event.alt
        self.hold(sc)
        return self.start(context)

    def take(self, context, event, d):
        """Prend en main ce qui est sous la souris : clés, points ou calques. Rend un résultat quand le clic suffit"""
        t, sc = T(), context.scene
        if self.kind == "KEY":
            o, p, ci, self.grab = d
            self.lead = t.late(o, p)
            mine = [(fc, k) for fc in t.curves_for(o, p, ci) for k in fc.keyframe_points if abs(k.co.x - self.grab) < tl_keys.BY_FRAME]
            on = any(k.select_control_point for _f, k in mine)
            if self.cmd:                               # Cmd : linéaire ou auto, sans toucher à la sélection
                t.set_shape(mine, "TOGGLE_HOLD") if event.alt else t.flip_shape(mine)      # avec Alt : maintien
                t.redraw()
                return {"FINISHED"}
            self.mine, self.obj = mine, o
            if on:
                self.free, self.off = not event.shift, event.shift
            else:
                if not event.shift:
                    t.drop_keys(context)
                t.pick(context, [o], extend=event.shift)
            for _f, k in mine:
                tl_keys.pick_key(k)
            self.keys = chosen(t.all_curves(decor_objets.porteurs(context)))
            fr = [k.co.x for _f, k in self.keys]
            if event.alt and max(fr) - min(fr) >= 1:
                fr = [x + d for x, d in zip(fr, self.lates())]
                self.grab += t.late(o, p)
                self.kind = "STRETCH"
                self.pivot = min(fr) if self.grab - min(fr) >= max(fr) - self.grab else max(fr)
        elif self.kind == "SPAN":
            o, p, ci, a, b = d
            mine = [(fc, k) for fc in t.curves_for(o, p, ci) for k in fc.keyframe_points if a - .5 < k.co.x < b + .5]
            if not event.shift and not all(k.select_control_point for _f, k in mine):
                t.drop_keys(context)
            for _f, k in mine:
                tl_keys.pick_key(k)
            t.pick(context, [o], extend=event.shift)
            self.obj, self.lead, self.grab, self.keys = o, t.late(o, p), a, chosen(t.all_curves(decor_objets.porteurs(context)))
        elif self.kind == "EASE":
            self.side, self.v = d
            self.keys = chosen(t.all_curves(decor_objets.porteurs(context)))
            self.all = [(fc, k, k.handle_left.copy(), k.handle_right.copy(), k.handle_left_type, k.handle_right_type, k.interpolation)
                        for fc in {f.as_pointer(): f for f, _k in self.keys}.values() for k in fc.keyframe_points]
        elif self.kind.startswith("K_"):
            rows = d[4]
            self.keys = [q for r in rows for q in r[3]]
            self.rank = [n for n, r in enumerate(rows) for _q in r[3]]
            self.ranks = len(rows) - 1
        elif self.kind in ("L_LEFT", "L_RIGHT"):
            self.keys = [(fc, k) for fc in t.all_curves([r[1] for r in d[4]]) for k in fc.keyframe_points]
        elif self.kind.startswith("L_"):
            self.layers = [r[1] for r in d[4]]
        elif self.kind == "EDGE":                      # un point d'entrée ou de sortie, seul ou avec d'autres
            o, self.side = d
            if isinstance(o, bpy.types.Collection):
                o = precomp.make(sc, o)
            self.obj, on, more = o, tl_bords.is_on(o, self.side), event.shift or self.cmd
            if on:
                self.free, self.off = not more, more
            else:
                if not more:
                    t.drop_keys(context)
                t.pick(context, [o], extend=more)
                tl_bords.put(o, self.side)
            self.keys = chosen(t.all_curves(decor_objets.porteurs(context)))
            t.redraw()
        elif self.kind.startswith("F_"):               # la barre d'un dossier emporte son contenu
            more, k = event.shift or self.cmd, precomp.make(sc, d)
            if more or not k.select_get():
                t.drop_keys(context)
                folders.focus(context, d, more)
            if more:
                t.redraw()
                return {"FINISHED"}
            self.folder, self.obj, self.kind = d, k, "B_MOVE"
            self.layers = precomp.spread([o for o in t.layers(context) if o.select_get() and not o.hide_select], sc)
        else:                                          # une barre : tous les calques sélectionnés suivent, comme dans After
            if event.shift or self.cmd:
                if d.select_get():
                    d.select_set(False)
                else:
                    t.pick(context, [d], extend=True)
                t.redraw()
                return {"FINISHED"}
            elif not d.select_get():
                t.drop_keys(context)
                t.pick(context, [d])
            context.view_layer.objects.active = self.obj = d
            self.layers = precomp.spread([o for o in t.layers(context) if o.select_get() and not o.hide_select], sc)

    def lates(self):
        """Pour chaque clé tenue, ce qui sépare son temps de celui de la timeline. Une clé partagée par plusieurs utilisations d'une compo compte pour celle qu'on tire"""
        t, own, first = T(), {}, getattr(self, "obj", None)
        for o in dict.fromkeys(([first] if isinstance(first, bpy.types.Object) else []) + decor_objets.porteurs(bpy.context)):
            for fc in t.all_curves([o]):
                own.setdefault(fc.as_pointer(), t.late(o, fc.data_path))
        return [own.get(fc.as_pointer(), 0) for fc, _k in self.keys]

    def band(self, context, event, where, what):
        """Zone de travail et marqueurs. Un clic à côté ne fait rien : la tête de lecture ne doit pas bouger"""
        t, sc = T(), context.scene
        if where == "WORK":
            if what is None:
                return {"CANCELLED"}
            self.kind, self.obj, self.keep = "WORK", what, (*t.work_span(sc), sc.use_preview_range)
            return self.start(context)
        M = sc.timeline_markers
        if what is None:
            had = [m for m in M if m.select]
            for m in had if not event.shift else ():
                m.select = False
            t.redraw()
            return {"FINISHED"} if had else {"CANCELLED"}
        if self.cmd:
            M.remove(what)
            t.redraw()
            return {"FINISHED"}
        if not what.select:
            for m in M if not event.shift else ():
                m.select = False
            what.select = True
        self.kind, self.grab, self.marks = "MARK", what.frame, [(m, m.frame) for m in M if m.select]
        t.redraw()
        return self.start(context)

    def start(self, context):
        context.window_manager.modal_handler_add(self)
        context.area.tag_redraw()
        return {"RUNNING_MODAL"}

    # -------------------------------------------------- pendant le geste
    def apply(self, context, event):
        t, sc = T(), context.scene
        raw = (event.mouse_region_x - self.x) * t.frames_per_pixel(context.region)
        d, k = round(raw), self.kind
        gestes_dessin.guide = None
        if k == "OFFSET":
            n = max(sc.frame_start - self.c, d)
            gestes_dessin.offset = self.c, n
            return "Alt + glisser : ajouter ou retirer des images" if not n else f"TimeOffset : {n:+d} image{'s' * (abs(n) > 1)} à {skin.timecode(sc, self.c)}"
        if k == "EASE":
            step = .1 if event.shift else 10 if event.alt else 1
            v = max(.1, min(100, self.v + (event.mouse_region_x - self.x) * step * (-1 if self.side == "IN" else 1)))
            self.restore_ease()
            set_influence(self.keys, self.side, v, update=False)
            return f"Influence entrante : {v:.0f} %   (Maj : précis, Alt : rapide)" if self.side == "IN" else f"Influence sortante : {v:.0f} %   (Maj : précis, Alt : rapide)"
        if k == "VOID":
            mx, my = event.mouse_region_x, event.mouse_region_y
            t.frame_box = min(self.x, mx), min(self.y, my), max(self.x, mx), max(self.y, my)
            return "Choisir ce que le rectangle touche   (Maj : ajouter)"
        if k == "WORK":
            a, b, _on = self.keep
            if self.pulls(context, event):
                d = self.snap(context, {"IN": [a], "OUT": [b + 1]}.get(self.obj, [a, b + 1]), d)
            a, b = tl_gestes.work_at(self.obj, a, b, d)
            tl_durees.set_work(sc, a, b)
            return f"Zone de travail : {skin.timecode(sc, a)} à {skin.timecode(sc, b)}   (Maj : aimanter)"
        if k == "MARK":
            if self.pulls(context, event):
                d = self.snap(context, [self.grab], d)
            for m, f in self.marks:
                m.frame = f + d
            return f"Marqueur : {skin.timecode(sc, self.grab + d)}   ({d:+d})"
        if k == "STRETCH":
            x = self.grab + (self.snap(context, [self.grab], d) if self.pulls(context, event) else d)
            x = max(x, self.pivot + 1) if self.grab > self.pivot else min(x, self.pivot - 1)
            fac = (x - self.pivot) / (self.grab - self.pivot)
            for (_f, q), o, l in zip(self.keys, self.orig, self.late):
                put(q, o, round(self.pivot + (o[0] + l - self.pivot) * fac) - l, fac)
            return f"Étirer les clés : {fac * 100:.0f} %"
        if k in CARRY and not (k == "K_FILL" and self.cmd):
            if self.pulls(context, event):
                near = {q[0] + l for q, l in zip(self.orig, self.late)}
                ends = [x + t.late(self.obj, t.BAR) for x in tl_bords.grabs({self.obj: {self.side}}, {self.obj: self.was[self.obj][0]})] if k == "EDGE" else [self.grab + self.lead] if k != "K_FILL" else [min(near), max(near)]
                d = self.snap(context, ends, d)
            self.carry(context, d)
            for (_f, q), o in zip(self.keys, self.orig):
                put(q, o, o[0] + d)
            if k == "EDGE":
                f = t.span_of(self.obj, sc)[self.side == "out"] + t.late(self.obj, t.BAR)
                n = sum(map(len, self.edges.values()))
                q, at = f"   {n} points" if n > 1 else "", skin.timecode(sc, f)       # une phrase entière : c'est elle que la version anglaise reconnaît
                return f"{d:+d} image{'s' * (abs(d) > 1)}   Entrée {at}{q}   (Maj : aimanter)" if self.side == "in" else f"{d:+d} image{'s' * (abs(d) > 1)}   Sortie {at}{q}   (Maj : aimanter)"
            return f"{d:+d} image{'s' * (abs(d) > 1)}   (Maj : aimanter)"
        if k == "K_FILL":                              # Cmd : les clés proches de la souris suivent plus que les autres
            f0 = context.region.view2d.region_to_view(self.x, 0)[0]
            for (_f, q), o, l in zip(self.keys, self.orig, self.late):
                put(q, o, round(o[0] + raw * math.exp(-abs(o[0] + l - f0) / 12)))
            return f"Fluidifier : {d:+d} images"
        if k in ("K_LEFT", "K_RIGHT", "L_LEFT", "L_RIGHT"):
            fr = [o[0] + l for o, l in zip(self.orig, self.late)]
            a, b = min(fr), max(fr)
            grab, piv = (a, b) if k.endswith("LEFT") else (b, a)
            fac = max(0, (grab + raw - piv) / (grab - piv)) if grab != piv else 1
            for (_f, q), o, l in zip(self.keys, self.orig, self.late):
                put(q, o, round(piv + (o[0] + l - piv) * fac) - l, fac)
            return f"Espacer les clés : {fac * 100:.0f} %"
        if k in ("K_TOP", "K_BOTTOM"):
            for (_f, q), o, r in zip(self.keys, self.orig, self.rank):
                put(q, o, round(o[0] + raw * (self.ranks - r if k == "K_TOP" else r) / max(1, self.ranks)))
            return f"Décaler les clés en escalier : {d:+d} images"
        return self.apply_layers(context, event, raw, d)

    def rolled(self, d):
        """Le rectangle de sélection garde son coin de départ sur la même ligne"""
        self.y += d

    @tl_defile.rolling(lambda self, event: self.moved and self.kind == "VOID")
    def modal(self, context, event):
        swap = self.moved and event.type in {"LEFT_SHIFT", "RIGHT_SHIFT"}      # Maj pressée ou relâchée en route
        if event.type == "MOUSEMOVE" or swap:
            far = max(abs(event.mouse_region_x - self.x), abs(event.mouse_region_y - self.y) if self.kind == "VOID" else 0)
            if not self.moved and far < T().px(3):
                return {"RUNNING_MODAL"}
            self.moved, gestes_dessin.tire = True, self.kind in CARRY or self.kind == "STRETCH" or self.kind.startswith("K_")
            context.area.header_text_set(self.apply(context, event))
            cage.follow(context)
            context.area.tag_redraw()
            return {"RUNNING_MODAL"}
        done = event.type == "LEFTMOUSE" and event.value == "RELEASE"
        if not done and event.type not in {"RIGHTMOUSE", "ESC"}:
            return {"RUNNING_MODAL"}
        turn, gestes_dessin.offset, gestes_dessin.guide, gestes_dessin.tire = gestes_dessin.offset, None, None, False
        rect, T().frame_box = T().frame_box, None
        context.area.header_text_set(None)
        context.area.tag_redraw()
        if not done:
            if self.moved:
                self.cancel(context)
            T().refresh_visibility(context.scene)
            return {"CANCELLED"}
        if not self.moved:
            return self.click(context)
        if self.kind == "VOID":
            tl_gestes.pick_in_box(context, rect, self.add)
        elif self.kind in ("WORK", "MARK"):
            pass
        elif self.kind == "OFFSET":
            if turn and turn[1]:
                gone, still = time_offset(context, *turn)
                self.report({"INFO"}, f"{turn[1]:+d} images" + (f", {gone} clés supprimées" if gone else "") + (f", {still} calques verrouillés ou masqués laissés en place" if still else ""))
        elif self.kind == "EASE":
            for fc in {fc.as_pointer(): fc for fc, _k in self.keys}.values():
                fc.update()
        else:
            finish(self.keys + [q for r in (self.lkeys if self.layers else ()) for q in r])
            self.tidy(context)
        T().refresh_visibility(context.scene)
        cage.follow(context)
        return {"FINISHED"}

    def click(self, context):
        """Simple clic : la case d'influence se tape, une barre ne garde que son calque, le vide désélectionne"""
        t = T()
        if self.kind == "EASE":
            bpy.ops.nemo_kit.influence("INVOKE_DEFAULT", side=self.side, value=max(.1, self.v))
        elif self.kind in ("WORK", "MARK"):
            return {"CANCELLED"} if self.kind == "WORK" else {"FINISHED"}
        elif self.kind == "VOID":
            return self.void(context)
        elif self.kind in ("KEY", "STRETCH"):
            if self.off:                               # Maj sur une clé déjà choisie : elle s'enlève
                for _f, k in self.mine:
                    tl_keys.pick_key(k, False)
            elif self.free and len(self.keys) + len(self.edges) > len(self.mine):
                t.drop_keys(context)
                t.pick(context, [self.obj])
                for _f, k in self.mine:
                    tl_keys.pick_key(k)
        elif self.kind == "EDGE":
            if self.off:
                tl_bords.put(self.obj, self.side, False)
            elif self.free:
                t.drop_keys(context)
                t.pick(context, [self.obj])
                tl_bords.put(self.obj, self.side)
            t.redraw()
        elif self.folder:
            tl_bords.drop()
            folders.focus(context, self.folder)
        elif self.kind.startswith("B_"):
            tl_bords.drop()
            if sum(o.select_get() for o in self.layers) > 1:
                t.pick(context, [self.obj])
        elif self.kind in ("L_FILL", "K_FILL"):
            t.drop_keys(context)
            t.pick(context, [])
        return {"FINISHED"}

    def void(self, context):
        """Clic dans le vide : plus rien n'est choisi. Sur la ligne d'une propriété : son calque. Avec Maj, tout reste"""
        t = T()
        if self.add:
            return {"CANCELLED"}
        sub = t.row_at(t.rows(context, context.region)[1], t.marker_band(context.region)[0], self.y)
        o = sub[0] if sub and not isinstance(sub[0], bpy.types.Collection) and not sub[0].hide_select else None
        had = t.picked_layers(context) or t.picked_keys(context) or tl_bords.picked
        t.drop_keys(context)
        t.pick(context, [o] if o else [])
        t.redraw()
        return {"FINISHED"} if had or o else {"CANCELLED"}


classes = (AK_OT_tl_gesture,)


def register():
    for c in classes:
        bpy.utils.register_class(c)


def unregister():
    for c in reversed(classes):
        bpy.utils.unregister_class(c)
