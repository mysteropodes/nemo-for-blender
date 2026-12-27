"""Ce qu'un geste tient pendant qu'on tire : calques, clés, points d'entrée et de sortie"""
import bpy
from . import gestes_dessin, marques_calque, physique_notes, precomp, remap, tc, tempo, tl_bords, tl_data, tl_gestes, tl_keys, tlinks
from .gestes_cles import put, store
from .gestes_glisse import Glisse
from .units import T


# les retenir, les déplacer, les remettre : pour la timeline et pour les colonnes de temps
class Tenue(Glisse):
    def hold(self, sc):
        """Retient les calques du geste, leurs clés et leur vidéo : tout se calcule depuis là, et Échap y revient"""
        t = T()
        if self.layers:
            self.used = [o.ak_duree for o in self.layers]
            self.span = [t.span_of(o, sc) for o in self.layers]
            self.lkeys = [[(fc, k) for fc in t.all_curves([o]) for k in fc.keyframe_points] for o in self.layers]
            self.lorig = [store(q) for q in self.lkeys]
            self.films = [(s, s.get("ak_start", 0)) if s and "ak_start" in s else None for s in map(remap.film, self.layers)]
            self.tags = marques_calque.hold(self.layers)
            self.note(sc)

    def snap(self, context, points, d):
        """Aimante l'écart sur la tête de lecture, les marqueurs, les clés et les bords des autres calques"""
        d, gestes_dessin.guide = tl_gestes.magnet(context, points, d, {*self.layers, *self.edges}, self.full)
        return d

    def pulls(self, context, event):
        """Maj aimante à tout ; sans elle, seul le tempo montré accroche"""
        self.full = event.shift
        return event.shift or tempo.holds(context.scene)

    def carry(self, context, d):
        """Les points d'entrée et de sortie choisis suivent, chacun arrêté par l'autre bout de son calque ; puis les calques liés dans le temps"""
        if not self.edges:
            return
        t, sc = T(), context.scene
        with tl_data.quiet():
            for o, S in self.edges.items():
                if d or self.was[o][1]:
                    t.give_span(o, sc)
                    t.set_span(o, *tl_bords.pull(o, S, self.was[o][0], d))
            tlinks.sync(sc, self.slide, self.held)
        t.refresh_visibility(sc)

    def held(self, o, side):
        """Ce geste place-t-il lui-même ce bord du calque ?"""
        return side in self.edges.get(o, ()) or any(o == q for q in self.layers)

    def slide(self, o, n):
        """Un calque lié que ce geste tient aussi : ses clés suivent sans être triées, sinon celles qu'on tient n'existeraient plus"""
        i = next((i for i, q in enumerate(self.layers) if q == o), None)
        if i is None:
            return False
        a, b = T().span_of(o, bpy.context.scene)
        T().set_span(o, a + n, b + n)
        d = a + n - self.span[i][0]
        for (_f, k), old in zip(self.lkeys[i], self.lorig[i]):
            put(k, old, old[0] + d)
        if self.films[i]:
            remap.place(self.films[i][0], self.films[i][1] + d)
        self.tags(i, lambda f: f + d)
        return True

    def apply_layers(self, context, event, raw, d):
        with tl_data.quiet():
            say = self.slip(d) if self.kind == "B_SLIP" else self.place(context, event, raw, d)
        T().refresh_visibility(context.scene)
        return say

    def place(self, context, event, raw, d):
        t, sc, k, n = T(), context.scene, self.kind, max(1, len(self.layers) - 1)
        if k.startswith("B_") and self.pulls(context, event):
            a, b = (x + t.late(self.obj, t.BAR) for x in self.span[self.layers.index(self.obj)])
            d = self.snap(context, [a, b + 1], d)
        for i, o in enumerate(self.layers):
            a, b = self.span[i]
            if precomp.is_ctl(o) and k == "B_MOVE" and not self.used[i]:      # sans durée à lui, un dossier suit celle de ses calques
                for (_f, x), old in zip(self.lkeys[i], self.lorig[i]):
                    put(x, old, old[0] + d)
                self.tags(i, lambda f: f + d)
                continue
            q = d if k in ("L_FILL", "B_MOVE") else round(raw * ((n - i) / n if k == "L_TOP" else i / n))
            if q or self.used[i]:
                t.give_span(o, sc)
            if o.ak_duree:
                t.set_span(o, a + q, b + q)
            if not self.alt:
                for (_f, x), old in zip(self.lkeys[i], self.lorig[i]):
                    put(x, old, old[0] + q)
                if self.films[i]:
                    remap.place(self.films[i][0], self.films[i][1] + q)
                self.tags(i, lambda f: f + q)
        tlinks.sync(sc, self.slide, self.held)
        if k in ("L_TOP", "L_BOTTOM"):
            return f"Décaler les calques en escalier : {raw / n:+.1f} images entre deux calques"
        q = self.obj if k.startswith("B_") else self.layers[0]
        a, b = (x + t.late(q, t.BAR) for x in t.span_of(q, sc))
        return f"{d:+d} image{'s' * (abs(d) > 1)}   Entrée {tc.show(sc, a)}   Sortie {tc.show(sc, b)}   (Maj : aimanter)"

    def restore_ease(self):
        for fc, k, l, r, lt, rt, it in self.all:
            k.interpolation, k.handle_left_type, k.handle_right_type = it, lt, rt
            k.handle_left, k.handle_right = l, r

    def tidy(self, context):
        """Rien n'est trié tant que le geste tient des clés : tout l'est à la fin, calques liés compris"""
        sc = context.scene
        for i, o in enumerate(self.layers or ()):
            d = [y - x for x, y in zip(self.span[i], T().span_of(o, sc))]
            if d[0] and d[0] == d[1] and not getattr(self, "alt", False):      # la barre entière a glissé, avec ses clés
                physique_notes.revise(o, (lambda f: f + d[0], 1.0))
        linked = [o for o in sc.objects if o and tlinks.slots(o, sc)] if self.edges else []
        tl_keys.update(T().all_curves(linked))

    def cancel(self, context):
        t, sc = T(), context.scene
        if self.kind == "VOID":
            return
        if self.kind == "WORK":
            tl_data.set_work(sc, *self.keep[:2])
            sc.use_preview_range = self.keep[2]
            return
        if self.kind == "MARK":
            for m, f in self.marks:
                m.frame = f
            return
        with tl_data.quiet():
            for o, (span, own, tint) in self.was.items() if self.edges else ():
                if o.ak_duree:
                    t.set_span(o, *span)
            tlinks.sync(sc, self.slide, self.held)
            for o, (span, own, tint) in self.was.items() if self.edges else ():
                o.ak_duree, o.ak_teinte = own, tint
        if self.kind == "EASE":
            self.restore_ease()
        for (_f, k), o in zip(self.keys, self.orig if self.kind != "OFFSET" else ()):
            if self.kind != "EASE":
                put(k, o, o[0])
        for i, o in enumerate(self.layers):
            if o.ak_duree:
                t.set_span(o, *self.span[i])
            o.ak_duree = self.used[i]
            if self.films[i]:
                remap.place(*self.films[i])
            self.tags(i)
            for (_f, k), old in zip(self.lkeys[i], self.lorig[i]):
                put(k, old, old[0])
        if self.layers:
            tlinks.sync(sc, self.slide, self.held)
        tl_keys.update(fc for fc, _k in self.keys + [q for r in (self.lkeys if self.layers else ()) for q in r])
        self.tidy(context)
