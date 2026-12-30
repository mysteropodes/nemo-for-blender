"""Ce que l'export SVG doit rendre à part : images de secours, couleurs mesurées, caches et découpes."""
import base64
import math
import os
import re
import tempfile
import bpy
import numpy as np
from . import caches, comp, dossiers_lus, mattes_halos, mattes_image, mattes_lettres, pixels, svg_trace as tr
from .net import Net
from .svg_bits import FLAT, disp, group, lin, luma, nth, num


class Shot:
    def scene(self, name="Nemo Kit – tranche SVG"):
        """Une scène de passage, vide, avec les réglages de rendu de la compo"""
        s = bpy.data.scenes.new(name)
        r, k = s.render, self.s.render
        r.engine = k.engine
        r.resolution_x, r.resolution_y, r.resolution_percentage, r.pixel_aspect_x, r.pixel_aspect_y = k.resolution_x, k.resolution_y, 100, k.pixel_aspect_x, k.pixel_aspect_y
        r.fps, r.fps_base, r.film_transparent, r.dither_intensity = k.fps, k.fps_base, True, 0
        r.use_compositing = r.use_sequencer = r.use_file_extension = r.use_stamp = False
        s.view_settings.view_transform = self.s.view_settings.view_transform
        s.view_settings.look, s.view_settings.exposure, s.view_settings.gamma = self.s.view_settings.look, self.s.view_settings.exposure, self.s.view_settings.gamma
        s.eevee.taa_render_samples = max(16, min(64, self.s.eevee.taa_render_samples))
        im = r.image_settings
        im.media_type, im.file_format, im.color_mode, im.color_depth = "IMAGE", "PNG", "RGBA", "16"
        s.frame_start, s.frame_end = self.s.frame_start, self.s.frame_end
        s.frame_set(self.s.frame_current)
        return s

    def strike(self, s):
        for o in list(s.collection.objects):
            s.collection.objects.unlink(o)
        comp.drop_scene(s)

    def expose(self, s):
        """Rend cette scène → pixels de 0 à 1, première ligne en haut"""
        self.tmp = self.tmp or tempfile.mkdtemp(prefix="nemokit_svg_")
        p = os.path.join(self.tmp, "calque.png")
        s.render.filepath = p
        for l in s.view_layers:
            l.update()
        bpy.ops.render.render(write_still=True, scene=s.name)
        return pixels.read_png(p)

    def shoot(self, o, only=None, tint=None):
        """Le calque (ou seulement son ombre, ou sa lueur) rendu à part, en PNG. Sans son opacité : elle va sur le groupe"""
        b = self.box(o, True if only else None)
        if b is None:
            return ""
        x0, y0 = max(0, math.floor(b[0]) - 3), max(0, math.floor(b[1]) - 3)
        x1, y1 = min(self.W, math.ceil(b[2]) + 3), min(self.H, math.ceil(b[3]) + 3)
        if x1 <= x0 or y1 <= y0:
            return ""
        glow = bool(only) and only[1] == "glow"
        if self.stage is None:
            self.stage = self.scene()
            self.stage.camera = self.s.camera or comp.comp_camera(self.s)
        s, h, g = self.stage, o.copy(), None
        made = [h]
        s.collection.objects.link(h)
        h.hide_render = h.hide_viewport = False
        trous = [m for m in h.modifiers if m.name == mattes_image.MOD]
        for m in trous:
            h.modifiers.remove(m)
        entier = mattes_image.entier(o) if trous else None
        if only:
            for i, k in self.plan(o)["halo"]:
                m = next((m for m in h.modifiers if re.fullmatch(rf"AK .+ {i}", m.name)), None)
                if m and i != only[0]:
                    m.show_render = False
            g = bpy.data.node_groups.new("Nemo Kit – halo", "GeometryNodeTree")
            for way in ("INPUT", "OUTPUT"):
                g.interface.new_socket("Géométrie", in_out=way, socket_type="NodeSocketGeometry")
            net = Net(g)
            sep = net("GeometryNodeSeparateComponents", {0: net("NodeGroupInput").outputs[0]})
            mark = net("GeometryNodeInputNamedAttribute", {"Name": "ak_halo"}, data_type="BOOLEAN").outputs["Attribute"]
            net("NodeGroupOutput", {0: net("GeometryNodeSeparateGeometry", {0: sep.outputs["Instances"], 1: mark}, domain="INSTANCE").outputs[0]})
            h.modifiers.new("halo", "NODES").node_group = g
        if entier:
            h.modifiers.new("entier", "NODES").node_group = entier
        r, z = s.render, self.scale
        r.resolution_percentage = 100 * z
        r.use_border = r.use_crop_to_border = True
        r.border_min_x, r.border_max_x, r.border_min_y, r.border_max_y = x0 / self.W, x1 / self.W, 1 - y1 / self.H, 1 - y0 / self.H
        r.film_transparent = not glow                   # une lueur s'ajoute à la lumière : on la prend sur du noir
        try:
            a = self.expose(s)
        finally:
            for q in made:
                bpy.data.objects.remove(q)
            for q in filter(None, (g, entier)):
                bpy.data.node_groups.remove(q)
        own, c, b = max(self.own(o) * (1 - self.val(o, "ak_trans", 0.0)), .002), a[..., :3], self.bg
        if glow:                                        # l'écran d'un SVG et la lumière ajoutée de Blender tombent d'accord sur le fond de la compo
            b = b if self.iso else np.where(b > .9, 0, b)
            g = np.minimum(1, disp(lin(b) + lin(c) / own))
            if self.iso:                                # dans un groupe fermé, rien à éclairer dessous : un simple calque
                k = np.minimum(1, a[..., :3].max(2))
                a = np.dstack((np.clip((g - b * (1 - k[..., None])) / np.maximum(k, 1e-3)[..., None], 0, 1), k))
            else:
                c = 1 - (1 - g) / (1 - b)
                k = c.max(2)
                a = np.dstack((c / np.maximum(k, 1e-4)[..., None], k))
        else:
            k = np.minimum(1, a[..., 3] / own)
            a = np.dstack((c, k if tint else self.seen(k, c)))
        if tint:
            lum = (lin(c) @ np.array([.2126, .7152, .0722])) ** (1 / 2.2)
            k, by = tint((1.0, 1.0, 1.0), 1.0)[0], tint((0.0, 0.0, 0.0), 1.0)[1] < .5      # by : ce cache lit la clarté
            a = np.dstack((np.full(a.shape[:2] + (3,), k[0]), self.cast(a[..., 3] * (lum if by else 1), k[0])))
        a[a[..., 3] < .002] = 0
        rows, cols = np.flatnonzero(a[..., 3].any(1)), np.flatnonzero(a[..., 3].any(0))
        if not len(rows):
            return ""
        i0, i1, j0, j1 = rows[0] // z * z, rows[-1] + 1, cols[0] // z * z, cols[-1] + 1
        p = os.path.join(self.tmp, "image.png")
        pixels.png(p, np.round(np.clip(a[i0:i1, j0:j1], 0, 1) * 255).astype(np.uint8))
        with open(p, "rb") as f:
            ref = base64.b64encode(f.read()).decode()
        t = f'<image x="{num(x0 + j0 / z)}" y="{num(y0 + i0 / z)}" width="{num((j1 - j0) / z)}" height="{num((i1 - i0) / z)}" preserveAspectRatio="none" xlink:href="data:image/png;base64,{ref}"/>'
        return group(t, style="mix-blend-mode:screen") if glow and not tint and not self.iso else t

    def sample(self, L):
        """Les effets de couleur sur une couleur unie donnent une autre couleur unie : on la lit dans un seul petit rendu, un carré par calque"""
        jobs = []
        for o in L:
            P = self.plan(o)
            if not P["tint"] or "grad" in P or o.type not in {"MESH", "CURVE", "FONT"}:
                continue
            M = [q.material for q in o.material_slots if q.material]
            jobs += [(o, m) for m in M] + [(o, m) for i, _v in P["line"] for m in {m for p in self.parts(o) for m in p.mat if nth(m) == i} for m in [bpy.data.materials.get(m)] if m]
        if not jobs:
            return
        s, made = self.scene("Nemo Kit – tranche couleurs"), []
        n = math.ceil(math.sqrt(len(jobs)))
        s.render.resolution_x = s.render.resolution_y = n * 8
        cam = bpy.data.objects.new("vue", bpy.data.cameras.new("vue"))
        cam.data.type, cam.data.ortho_scale, cam.location.z = "ORTHO", n, 5
        s.collection.objects.link(cam)
        s.camera = cam
        try:
            for k, (o, m) in enumerate(jobs):
                me = bpy.data.meshes.new("carré")
                me.from_pydata([(-.5, -.5, 0), (.5, -.5, 0), (.5, .5, 0), (-.5, .5, 0)], [], [(0, 1, 2, 3)])
                me.materials.append(m)
                h = bpy.data.objects.new("carré", me)
                for q in o.keys():
                    if q.startswith(("fx", "ak_opacite", "ak_trans")):
                        h[q] = o[q]
                h["ak_opacite"], h["ak_trans"] = 100.0, 0.0
                h.location = (k % n - (n - 1) / 2, (n - 1) / 2 - k // n, 0)
                s.collection.objects.link(h)
                made.append(h)
            a = self.expose(s)
            for k, (o, m) in enumerate(jobs):
                c = a[k // n * 8 + 4, k % n * 8 + 4]
                if c[3] > .5:
                    self.tone[o, m.name] = tuple(float(v) for v in c[:3])
                else:
                    self.miss(o, "effets de couleur")
        finally:
            for h in made:
                me = h.data
                bpy.data.objects.remove(h)
                bpy.data.meshes.remove(me)
            c = cam.data
            bpy.data.objects.remove(cam)
            bpy.data.cameras.remove(c)
            comp.drop_scene(s)

    # ------------------------------------------------------------ caches
    def own(self, o):
        """Opacité propre du calque, masque compris"""
        return max(0.0, min(1.0, self.val(o, "ak_opacite", 100.0) / 100))

    def veil(self, k, deep=0):
        """Les masques, puis les caches d'un calque ou d'un dossier → les attributs à poser sur son groupe"""
        out = {}
        for L in (caches.drawn(k), caches.plain(k)):
            Q = [q for _i, q in L if caches.on(q)]
            if not Q or deep > 4:
                continue
            new = self.sheet(Q, deep)
            if set(new) & set(out):                     # deux découpes, ou deux masques : la seconde passe dans la première
                new = {"mask": self.define("mask", group(group(self.full(), **new), **out), **self.area())}
                out = {}
            out |= new
        return out

    def area(self):
        return dict(maskUnits="userSpaceOnUse", x=-self.W, y=-self.H, width=3 * self.W, height=3 * self.H)

    def full(self, ink="#fff"):
        return f'<rect x="{-self.W}" y="{-self.H}" width="{3 * self.W}" height="{3 * self.H}" fill="{ink}"/>'

    def sheet(self, Q, deep):
        """Ces caches, l'un après l'autre, en un seul attribut"""
        run, full, area = None, self.full(), self.area()
        if len(Q) == 1:
            c = self.blade(Q[0])
            if c is not None:
                return {"clip_path": self.define("clipPath", c)}
        for q in Q:
            away = q.invert != (q.op == "SUB")
            t = self.painted(q, away, deep)
            if run and q.op == "ADD":
                t = group(full, mask=run) + (t if not away else group(full, mask=self.define("mask", t, **area)))
            elif run and q.op == "DIFF":                # l'un sans l'autre, puis l'autre sans l'un
                rest = self.define("mask", full + group(self.full("#000"), mask=run), **area)
                t = group(self.painted(q, not away, deep), mask=run) + group(t, mask=rest)
            elif run:
                t = group(t, mask=run)
            run = self.define("mask", t, **area)
        return {"mask": run}

    def painted(self, q, away, deep):
        """Un cache peint en blanc, là où il montre ; away : en noir sur du blanc, là où il cache"""
        ink, t = (0.0,) * 3 if away else (1.0,) * 3, ""
        tint = lambda c, a: (ink, a * (luma(c) if q.mode == "LUMA" else 1.0))
        for x in reversed(self.stack(mattes_image.sources(q))):
            a = self.own(x) * self.plan(x)["alpha"] * (1 - self.val(x, "ak_trans", 0.0) if q.coll else 1)
            on = (not q.coll or x.ak_visible) and (not x.ak_duree or x.ak_entree <= self.s.frame_current <= x.ak_sortie)
            if on and a > .0005:
                t += group(self.body(x, tint, False), **self.veil(x, deep + 1), opacity=num(self.cast(a, ink[0]), 3) if a < .9995 else None)
        return self.full() + t if away else t

    def stack(self, L):
        rank = {o: n for n, o in enumerate(dossiers_lus.flat(self.nodes))}
        return sorted(L, key=lambda o: rank.get(o, 1e9))

    def cast(self, a, ink):
        """L'opacité à écrire pour un cache. Peint en noir (ink = 0), c'est ce qu'il laisse voir qui doit donner la même image"""
        return self.seen(a, self.under) if ink > .5 else 1 - self.seen(1 - np.asarray(a, float), self.under)

    def blade(self, q):
        """Un cache net et plein se dit par une découpe, plus simple qu'un masque. None s'il en faut un"""
        X = [x for x in mattes_image.sources(q) if not q.coll or x.ak_visible]
        if q.invert or q.op == "SUB" or q.mode != "ALPHA":
            return None
        out = []
        for x in X:
            P, A = self.plan(x), self.grid(x)
            if q.exact and mattes_lettres.on(x):        # des lettres plus ou moins transparentes : une découpe ne sait dire que tout ou rien
                return None
            if mattes_halos.porte(q, x):                # son ombre ne cache qu'à moitié
                return None
            if A is None or P["how"] not in ("SOURCE", "SHAPE") or self.own(x) * P["alpha"] < .9995 or caches.live(x) or "grad" in P and min(P["grad"]["f"](t / 8)[3] for t in range(9)) < .999 or x.ak_duree and not x.ak_entree <= self.s.frame_current <= x.ak_sortie:
                return None
            if P["how"] == "SOURCE" and not P["K"] - FLAT - {"shadow", "glow", "ramp", "degrade"}:
                S = [s for _m, q_ in self.source(x) for s in q_]
                t = self.lay(A, lambda d, _w: f'<path d="{d(S)}" clip-rule="evenodd"/>')
            else:
                F = [(p, [f for f, m in zip(p.faces, p.mat) if m]) for p in self.parts(x) if not p.halo]
                t = "".join(f'<path d="{tr.d([tr.fit(r) for r in tr.loops(self.see(x, p.co), f)])}"/>' for p, f in F if f)
            out.append(re.sub(r"<g transform=(\"[^\"]*\")><path ", r"<path transform=\1 ", t).replace("</g>", ""))       # pas de groupe dans une découpe
        return "".join(out)
