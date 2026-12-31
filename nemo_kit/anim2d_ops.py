"""Mode dessin : passer d'un mode à l'autre, et ce que font les touches F5, F6, F7…"""
import bpy
from bpy.props import BoolProperty, IntProperty, StringProperty
from . import edit_mode, jumeaux, liens, paint, pelure, repetes, reperes
from .anim2d import after, blank, copy_key, drawn, drop, holder, keys, pack, remap, shift, sync, targets, touch, unpack, view, zoom_cells
from .reperes import T, in_comp
from .tween import cut_in, soon
from .tween_coupe import held, turned, whole

clip = []                                              # copie : [(décalage, [dessin de chaque sous-calque])]
clip_len = 0


class AK_OT_mode2d(bpy.types.Operator):
    "Passer de la timeline de Motion à celle d'Animation 2D. Ce sont les mêmes calques, vus autrement"
    bl_idname = "nemo_kit.mode2d"
    bl_label = "Animation 2D"
    on: BoolProperty(default=True)

    def execute(self, context):
        s, ts = context.scene, context.scene.tool_settings
        if self.on:
            edit_mode.quitte(context)
        if not in_comp(s):
            w = reperes.space()
            if w:
                context.window.workspace = w
            c = next((q for q in bpy.data.scenes if in_comp(q)), None)
            if c is None:
                return {"CANCELLED"}
            context.window.scene = s = c
            ts = s.tool_settings
        if s.ak_2d == self.on:
            return {"FINISHED"}
        from .tools import leave
        from . import cases
        leave(self, context)
        cases.span = None
        if self.on:
            s["ak_avant_2d"] = [ts.use_keyframe_insert_auto, s.ak_frames]
            ts.use_keyframe_insert_auto = s.ak_frames = True
            ts.use_gpencil_draw_additive = False        # dessiner sur une image tenue y crée un dessin neuf
        else:
            ts.use_keyframe_insert_auto, s.ak_frames = (bool(q) for q in s.get("ak_avant_2d", (False, False)))
        s.ak_2d = self.on
        zoom_cells(context, 20 if self.on else 0)
        bpy.ops.nemo_kit.tool(tool="SELECT") if context.area and context.area.type == "VIEW_3D" else None
        sync()
        for a in reperes.partout(context):
            a.tag_redraw()
        return {"FINISHED"}


class AK_OT_frames(bpy.types.Operator):
    "Images du calque de dessin"
    bl_idname = "nemo_kit.frames"
    bl_label = "Images"
    bl_options = {"REGISTER", "UNDO"}
    do: StringProperty()
    n: IntProperty(default=0, options={"SKIP_SAVE"})
    TIPS = {"INSERT": "Insérer une image : le dessin est tenu plus longtemps, la suite recule (F5)", "KEY": "Image clé : reprend le dessin affiché pour le modifier (F6)",
            "BLANK": "Image clé vide : un nouveau dessin (F7)", "REMOVE": "Supprimer l'image : la suite avance (Maj+F5)", "CLEAR": "Effacer l'image clé : le dessin d'avant est tenu (Maj+F6)",
            "DUP": "Dupliquer le dessin à la suite (D)", "TWEEN": "Calculer les dessins intermédiaires jusqu'à l'image clé suivante ; ils se refont tout seuls quand on retouche un dessin (T)", "LAYER": "Nouveau calque de dessin",
            "ONION": "Pelure d'oignon : voir les dessins d'avant et d'après (O)", "PREV": "Pose clé précédente, sans s'arrêter sur les intermédiaires calculés (J)", "NEXT": "Pose clé suivante, sans s'arrêter sur les intermédiaires calculés (K)", "PLAY": "Lire ou arrêter (Entrée)",
            "PINGPONG": "Aller-retour : les dessins choisis reviennent à l'envers, 1-2-3 devient 1-2-3-2-1", "FREE": "Rendre indépendant : le dessin ne change plus avec ceux auxquels il est lié"}

    @classmethod
    def description(cls, context, p):
        return cls.TIPS.get(p.do, cls.__doc__)

    @classmethod
    def poll(cls, context):
        return bool(T()) and in_comp(context.scene) and context.scene.ak_2d

    def invoke(self, context, event):
        if self.do in ("ERASE", "COPY", "CUT", "PASTE") and event.value == "PRESS" and event.type != "LEFTMOUSE" and context.area and context.area.type in {"NLA_EDITOR", "GRAPH_EDITOR"}:
            return {"PASS_THROUGH"}                     # la souris est sur le volet Effets ou sur un graphe : la touche est pour eux
        return self.execute(context)

    def execute(self, context):
        s, do = context.scene, self.do
        if do == "LAYER":
            from .outil_actif import focus
            focus(context, paint.new_layer(context, "Dessin"))
            sync()
            return bpy.ops.nemo_kit.tool(tool="BRUSH") if context.area.type == "VIEW_3D" else self.brush(context)
        if do == "ONION":
            s.ak_onion = not s.ak_onion
            return {"FINISHED"}
        if do == "PLAY":
            return bpy.ops.nemo_kit.apercu_joue()
        if do in ("BACK", "FORWARD"):
            s.frame_set(max(s.frame_start, s.frame_current + (1 if do == "FORWARD" else -1)))
            return {"FINISHED"}
        if do in ("ERASE", "COPY", "PASTE"):            # la souris sur une courbe d'intervalle : ces touches sont pour elle
            from . import ease_strip
            if ease_strip.key(context, do):
                return {"CANCELLED" if do == "COPY" else "FINISHED"}
        if do == "PASTE":                               # un SVG copié ailleurs devient des traits
            from . import svg2d
            try:
                said = svg2d.paste(context, context.window_manager.clipboard, True)
            except (ValueError, RuntimeError, OSError) as e:
                self.report({"WARNING"}, str(e))
                return {"CANCELLED"}
            if said:
                self.report({"INFO"}, said)
                sync()
                return {"FINISHED"}
        os = targets(context)
        if not os:
            if do in ("PREV", "NEXT", "COPY", "CUT", "PASTE", "DUP", "TWEEN"):
                return {"PASS_THROUGH"}
            self.report({"INFO"}, "Choisir un calque de dessin, ou en créer un avec « Nouveau dessin »")
            return {"CANCELLED"}
        from . import cases
        if do == "ERASE":                               # Suppr : les cases choisies ; sans elles, la touche garde son rôle
            if cases.span is None:
                return {"PASS_THROUGH"}
            do = "CLEAR"
        a, b = cases.range_of(context)
        done = getattr(self, do.lower())(context, os, a, b)
        s.frame_set(s.frame_current)
        if do not in ("COPY", "PREV", "NEXT", "TWEEN", "UNTWEEN"):
            for o in os:                                # frame_set vient d'avaler l'annonce du changement : les intervalles directs ne l'entendraient pas
                soon(o)
        for q in reperes.partout(context):
            q.tag_redraw()
        return done or {"FINISHED"}

    def brush(self, context):
        vue = reperes.voisine(context, "VIEW_3D")
        if vue is None:
            return {"CANCELLED"}
        with context.temp_override(**vue):
            return bpy.ops.nemo_kit.tool(tool="BRUSH")

    # -------------------------------------------------- une fonction par commande
    def insert(self, context, os, a, b):
        for o in os:
            shift(o, a + 1, b - a + 1)
            if o.ak_duree:
                T().set_span(o, o.ak_entree, o.ak_sortie + b - a + 1)
        if a == b:
            context.scene.frame_set(a + 1)

    def remove(self, context, os, a, b):
        n = b - a + 1
        for o in os:
            ks = keys(o)
            inside, nxt = [k for k in ks if a <= k <= b], after(ks, b)
            keep = inside.pop() if inside and nxt != b + 1 else None      # encore tenu au-delà : le dessin reste, plus court
            drop(o, inside)
            move = {k: k - n for k in ks if k > b}
            if keep is not None:
                move[keep] = a
            remap(o, move)

    def key(self, context, os, a, b):
        if not sum([cut_in(o, a) for o in os]):
            self.report({"INFO"}, "Il y a déjà une image clé ici")

    def blank(self, context, os, a, b):
        for o in os:
            blank(o, a)

    def clear(self, context, os, a, b):
        n = 0
        for o in os:
            ks = [k for k in keys(o) if a <= k <= b]
            n += len(ks)
            drop(o, ks)
        if not n:
            self.report({"INFO"}, "Pas d'image clé ici : se placer sur un carré plein ou vide")

    def dup(self, context, os, a, b):
        to = None
        for o in os:
            ks = keys(o)
            k = holder(ks, a)
            if k is None:
                continue
            if ks[k] == "TWEEN":
                cut_in(o, k)
            e = after(ks, k)
            if e is None:
                e = max(a, k) + 1
            else:
                shift(o, e, e - k)
            copy_key(o, k, e)
            to = e
        if to is not None:
            context.scene.frame_set(to)
            cells_reset()

    def convert(self, context, os, a, b):
        for o in os:
            for f in range(a, b + 1):
                cut_in(o, f)

    def step(self, context, os, a, b):
        """Tient chaque dessin n images : tout le calque, ou les images choisies"""
        for o in os:
            ks = list(keys(o))
            mine = [k for k in ks if a <= k <= b] if a != b else ks
            if not mine:
                continue
            move = {k: mine[0] + i * self.n for i, k in enumerate(mine)}
            nxt, L = after(ks, mine[-1]), whole(o, mine)
            if nxt is not None:
                d = mine[0] + len(mine) * self.n - nxt
                move.update({k: k + d for k in ks if k >= nxt})
            remap(o, move)
            held(o, L, move, self.n)

    def reverse(self, context, os, a, b):
        for o in os:
            ks = list(keys(o))
            mine = [k for k in ks if a <= k <= b] if a != b else ks
            if len(mine) < 2:
                self.report({"INFO"}, "Choisir au moins deux dessins à inverser")
                continue
            end = after(ks, mine[-1])
            if end is None:
                end = mine[-1] + mine[-1] - mine[-2]
            hold = {k: e - k for k, e in zip(mine, mine[1:] + [end])}
            pos, move = mine[0], {}
            for k in reversed(mine):
                move[k] = pos
                pos += hold[k]
            L, real = whole(o, mine), [k for k, v in keys(o).items() if v == "FULL" and k in move]
            remap(o, move)
            turned(o, L, move, real)

    def repeat(self, context, os, a, b):
        if a == b:
            self.report({"INFO"}, "Choisir d'abord les images à répéter en glissant sur les cases")
            return
        for o in os:
            repetes.repeat(o, a, b, self.n, context.scene.ak_lies)

    def pingpong(self, context, os, a, b):
        if a == b or not sum([repetes.back(o, a, b, context.scene.ak_lies, max(self.n, 1)) for o in os]):
            self.report({"INFO"}, "Choisir d'abord les dessins de l'aller, au moins deux, en glissant sur les cases")

    def free(self, context, os, a, b):
        n = sum(repetes.free(o, a, b) for o in os)
        self.report({"INFO"}, f"{n} dessin{'s' * (n > 1)} rendu{'s' * (n > 1)} indépendant{'s' * (n > 1)}" if n else "Pas de dessin lié ici")

    def copy(self, context, os, a, b):
        global clip_len
        clip.clear()
        from .svg2d import copied
        copied(context)
        clip_len = b - a + 1
        o = context.object if context.object in os else os[0]
        ks = keys(o)
        for k in ([holder(ks, a)] if holder(ks, a) not in (None, a) else []) + [k for k in ks if a <= k <= b]:
            clip.append((max(0, k - a), [pack(next((f.drawing for f in lay.frames if f.frame_number == k), None)) for lay in o.data.layers], liens.notes(o.data).get(k, {}).get("q")))
        self.report({"INFO"}, f"{len(clip)} dessin{'s' * (len(clip) > 1)} copié{'s' * (len(clip) > 1)}")

    def cut(self, context, os, a, b):
        self.copy(context, os, a, b)
        for o in os:
            drop(o, [k for k in keys(o) if a <= k <= b])

    def paste(self, context, os, a, b):
        if not clip:
            return {"PASS_THROUGH"}
        o = context.object if context.object in os else os[0]
        drop(o, [k for k in keys(o) if a <= k < a + clip_len])
        for d, parts, q in clip:
            for lay, src in zip(o.data.layers, parts):
                if src is not None:
                    unpack(lay.frames.new(a + d).drawing, src)
            liens.note(o.data, {a + d: q and {"q": {**q, "sig": 0}}})
        touch(o)

    def prev(self, context, os, a, b):
        self.hop(context, os, -1)

    def next(self, context, os, a, b):
        self.hop(context, os, 1)

    def hop(self, context, os, way):
        s = context.scene
        ks = {k for o in os for k in pelure.real(keys(o))}
        f = after(ks, s.frame_current) if way > 0 else max((k for k in ks if k < s.frame_current), default=None)
        if f is not None:
            s.frame_set(f)
            cells_reset()

    def tween(self, context, os, a, b):
        from . import tween, tween_lu
        done, near = [], 0
        for o in os:
            ks = keys(o)
            real = [k for k, v in ks.items() if v != "TWEEN"]
            k, e = holder(real, a), after(real, a)
            if k is None or e is None or "EMPTY" in (ks[k], ks[e]):
                continue
            if e - k < 2 and b <= a:
                near += 1
                continue
            some = [(k, e)] if b <= a else [(x, y) for x, y in zip(real, real[1:]) if x <= b and y > a and y - x > 1 and "EMPTY" not in (ks[x], ks[y])]
            some = list(dict.fromkeys(jumeaux.lead(o, x, y)[:2] for x, y in some))      # un jumeau se calcule chez celui qu'il suit
            for x, y in some:                           # plusieurs d'un coup : ils s'enchaînent, sauf ceux déjà réglés
                q = tween_lu.read(o, x)
                if not q["step"] and len(some) > 1:
                    q.update(curve=tween.FLOW, pts=None)
                tween_lu.write(o, x, {**q, "step": self.n or max(1, q["step"]), "live": True, "sig": 0})
            done += [tween.compute(o, x, y, tween_lu.read(o, x)) for x, y in some]
        if not done:
            self.report({"INFO"}, "Les deux dessins se suivent : insérer des images avec F5 d'abord" if near else "Se placer entre deux dessins pour calculer les intermédiaires")
            return {"CANCELLED"}
        context.scene.frame_set(context.scene.frame_current)
        alone = sum(q[1] for q in done)
        if alone:
            self.report({"INFO"}, f"{alone} trait{'s' * (alone > 1)} sans pendant : tracé{'s' * (alone > 1)} au fil du mouvement. Bouton Intervalles › Paires de traits pour choisir")

    def untween(self, context, os, a, b):
        from . import tween_lu
        for o in os:
            ks = keys(o)
            real = [k for k, v in ks.items() if v != "TWEEN"]
            some = [(holder(real, a), after(real, a))] if b <= a else [(x, y) for x, y in zip([None, *real], [*real, None]) if (x is None or x <= b) and (y is None or y > a)]
            for k, e in dict.fromkeys((k, e) if k is None else jumeaux.lead(o, k, e)[:2] for k, e in some):
                if k is not None:
                    tween_lu.write(o, k, {**tween_lu.read(o, k), "step": 0, "sig": 0})
                drop(o, [q for q, v in ks.items() if v == "TWEEN" and (k is None or q > k) and (e is None or q < e)])
            jumeaux.align(o)


def cells_reset():
    from . import cases
    cases.span = None


class AK_OT_flip(bpy.types.Operator):
    "Garder F enfoncé pour revoir la pose clé précédente, relâcher pour revenir : la feuille qu'on soulève"
    bl_idname = "nemo_kit.flip"
    bl_label = "Comparer au dessin précédent"
    poll = AK_OT_frames.poll

    def invoke(self, context, event):
        o, s = context.object, context.scene
        if not drawn(o):
            return {"PASS_THROUGH"}
        self.at, self.key = s.frame_current, event.type
        p = max(pelure.before(keys(o), self.at), default=None)
        if p is None:
            return {"CANCELLED"}
        self.onion, s.ak_onion = s.ak_onion, False
        s.frame_set(p)
        context.window_manager.modal_handler_add(self)
        return {"RUNNING_MODAL"}

    def modal(self, context, event):
        if event.type == self.key and event.value == "RELEASE" or event.type in {"ESC", "WINDOW_DEACTIVATE"}:
            context.scene.frame_set(self.at)
            context.scene.ak_onion = self.onion
            return {"FINISHED"}
        return {"RUNNING_MODAL"}


classes = (AK_OT_mode2d, AK_OT_frames, AK_OT_flip)


def register():
    for c in classes:
        bpy.utils.register_class(c)


def unregister():
    for c in reversed(classes):
        bpy.utils.unregister_class(c)
