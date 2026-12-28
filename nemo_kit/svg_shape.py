"""Le dessin d'un calque en SVG : tracés nus, forme changée par les effets, dessin d'animation, texte, image du disque."""
import base64
import html
import math
import os
import bpy
import numpy as np
from mathutils import Matrix
from . import fx_table, mattes_image, paint, pixels, svg_trace as tr, sysfonts
from .couleurs import srgb
from .comp import PX
from .shapes2d import bounds, to_linear, to_srgb
from .svg_bits import FLAT, group, nth, num
from .svg_read import plane


class Shape:
    # ------------------------------------------------------------ dessiner
    def body(self, o, tint=None, halo=True, fade=1.0):
        """Ce que montre le calque, dans le repère du document, sans son opacité → morceaux de SVG. fade : l'opacité, quand une ombre ou une lueur se voit au travers"""
        P, A = self.plan(o), self.grid(o)
        if A is None:                                   # derrière la caméra
            return ""
        out = ""
        if halo and P["how"] != "IMAGE":
            for i, k in sorted(P["halo"], key=lambda q: q[1] != "shadow"):
                self.pic(o, fx_table.FX[k][0].lower())
                out += group(self.shoot(o, (i, k), tint), opacity=num(self.seen(fade), 3) if fade < .9995 else None)
        if fade < .9995:
            return out + group(self.body(o, tint, False), opacity=num(self.seen(fade, self.main(o)), 3))
        if P["how"] == "IMAGE":
            if tint is None:
                self.pic(o, P["why"])
            return out + self.shoot(o, None, tint)
        if P["how"] == "PICTURE":
            return out + self.picture(o, P["node"], A, tint)
        if P["how"] == "DRAW":
            return out + self.drawing(o, A, tint)
        if P["how"] == "SHAPE":
            return out + self.evaluated(o, P, A, tint)
        if self.text and o.type == "FONT" and tint is None and self.straight(A) and not P["K"] - FLAT - {"shadow", "glow"} and "grad" not in P:
            t = self.words(o, A)
            if t:
                return out + t
        return out + self.plain(o, P, A, tint)

    def filled(self, o):
        """La source a-t-elle un fond ? C'est la géométrie qui le dit : un tracé ouvert n'en a pas toujours"""
        own = {s.material.name for s in o.material_slots if s.material}
        return any(m in own for p in self.parts(o) if not p.halo for m in p.mat)

    def plain(self, o, P, A, tint):
        """La source telle quelle : mêmes points, mêmes poignées"""
        S, cut, full = self.source(o), next((i for i, k, _h in P["E"] if k == "trim"), None), self.filled(o)
        if cut is not None:
            v = lambda k: self.fxv(o, cut, "trim", k)
            args = v("debut") / 100, v("fin") / 100, v("decal") / 360, v("suite") > .5
            S = [(m, tr.trim(q, *args)) for m, q in S]
        L = [(i, v) for i, v in P["line"] if v["largeur"] > .001 and v["fin"] - v["debut"] > .001]
        every = [s for _m, q in S for s in q]
        if not every:
            return ""
        one = len(L) == 1 and len(S) == 1 and L[0][1]["debut"] < .001 and L[0][1]["fin"] > 99.999      # fond et contour dans le même tracé : plus simple à retoucher

        def draw(d, _warp):
            out, line = "", [self.stroke(o, i, v, tint) for i, v in L]
            for m, q in S if full else ():
                out += f'<path d="{d(q)}" {self.paint(self.color(o, m), tint)} fill-rule="evenodd"' + (f" {line[0]}" if one else "") + "/>"
            if not (one and full):
                for (i, v), a in zip(L, line):
                    q = every if v["debut"] < .001 and v["fin"] > 99.999 else tr.trim(every, v["debut"] / 100, v["fin"] / 100)
                    out += f'<path d="{d(q)}" fill="none" {a}/>'
            return out
        b = bounds(every)
        if not self.straight(A) and "grad" in P:
            self.miss(o, "dégradé vu en perspective (approché)")
        return self.lay(A, draw, ((b[0] + b[2]) / 2, (b[1] + b[3]) / 2))

    def stroke(self, o, i, v, tint):
        """Les attributs d'un contour simple"""
        a = self.paint(self.ink(o, i, v), tint, "stroke") + f' stroke-width="{num(v["largeur"], 3)}"'
        cap, join = round(v["bout"]), round(v["joint"])
        a += ' stroke-linecap="%s"' % ("round", "butt", "square")[cap] if cap != 1 else ""
        a += ' stroke-linejoin="%s"' % ("round", "miter", "bevel")[join] if join != 1 else ""
        if v["tiret"] > .01:
            g = v["vide"] if v["vide"] > .01 else v["tiret"]
            a += f' stroke-dasharray="{num(max(v["tiret"], .2), 3)} {num(g, 3)}"' + (f' stroke-dashoffset="{num(v["tdecal"], 3)}"' if abs(v["tdecal"]) > .001 else "")
        return a

    def evaluated(self, o, P, A, tint):
        """La forme telle que les effets l'ont faite, avec des courbes retrouvées dans ses contours"""
        own, L = {s.material.name: n for n, s in enumerate(o.material_slots) if s.material}, dict(P["line"])
        todo = []
        for n, p in enumerate(self.parts(o)):
            if p.halo:
                continue
            fade, zones = 1.0 - p.tags.get("ak_echo", 0.0), []
            for i, k, _h in P["E"]:
                if k == "effector":
                    w = next((v for q, v in p.tags.items() if q.startswith("ak_") and q.endswith(str(i)) and q not in ("ak_echo", "ak_halo")), 0.0)
                    fade *= 1 - w * (1 - self.fxv(o, i, k, "opacite") / 100)
                    zones.append((w * self.fxv(o, i, k, "dose") / 100, tuple(self.fxv(o, i, k, "couleur"))[:3]))
            sets = {}
            for f, m in zip(p.faces, p.mat):
                if m is None:
                    continue
                k = m,
                if "ak_lettre" in p.at and m in own:                   # lettre par lettre : chacune a sa couleur et son opacité
                    v = f[0]
                    k = m, round(float(p.at["ak_lettre"][v, 0]), 3), tuple(np.round(p.at["ak_lcoul"][v], 3).tolist()) if "ak_lcoul" in p.at else (0, 0, 0, 0)
                sets.setdefault(k, []).append(f)
            for k, F in sets.items():
                z = float(np.mean([p.co[f[0], 2] for f in F[:50]]))
                todo.append((round(z, 4), k[0] not in own, p, k, F, fade, zones))
        todo.sort(key=lambda q: q[:2])
        deep = any(np.ptp(p.co[:, 2]) > .05 for *_z, p, _k, _F, _a, _b in todo)

        def draw(_d, warp):
            out = ""
            for _z, _o, p, k, F, fade, zones in todo:
                Q = self.see(o, p.co) if warp or deep else np.c_[p.co[:, 0] * PX, -p.co[:, 1] * PX]
                R = tr.loops(Q, F)
                if not R:
                    continue
                if k[0] in own:
                    c = self.color(o, own[k[0]])
                elif nth(k[0]) in L:
                    c = self.ink(o, nth(k[0]), L[nth(k[0])])
                else:
                    continue
                if not isinstance(c, dict):
                    c, a = c
                    if len(k) > 1 and k[2][3] > 0:      # la couleur d'une lettre, déjà multipliée par sa part
                        c = to_srgb(tuple(u * (1 - k[2][3]) + v for u, v in zip(to_linear(c), k[2])))
                    for w, z in zones:
                        c = to_srgb(tuple(u + (v - u) * w for u, v in zip(to_linear(c), z)))
                    c, fade = (c, a * fade * (k[1] if len(k) > 1 else 1.0)), 1.0 if a * fade > .0005 else 0.0
                q = f'<path d="{tr.d([tr.fit(r) for r in R])}" {self.paint(c, tint)}/>'
                out += group(q, opacity=num(self.seen(fade), 3) if fade < .9995 else None) if fade > .0005 else ""
            return out
        if deep:                                        # une forme qui a du relief se projette point par point
            return draw(None, True)
        return self.lay(A, draw)

    def drawing(self, o, A, tint):
        """Un dessin de l'Animation 2D : aplats, et traits dont l'épaisseur suit le stylet"""
        own, m = tuple(srgb(v) for v in tuple(next(n for n in o.active_material.node_tree.nodes if n.type == "RGB").outputs[0].default_value)[:3]), Matrix()
        mods = [q for q in o.modifiers if q.name in (paint.MOD, mattes_image.MOD)]
        data = o.data
        if len(mods) < len(o.modifiers):                # des os ou une déformation : on lit les traits juste avant l'encre
            for q in mods:
                self.set(q, "show_viewport", False)
            self.c.view_layer.update()
            data = o.evaluated_get(self.c.evaluated_depsgraph_get()).data
        rows = []
        for lay in data.layers:
            f = max((q for q in lay.frames if q.frame_number <= self.s.frame_current), key=lambda q: q.frame_number, default=None)
            if f is None or lay.hide:
                continue
            holes = {}
            A_ = f.drawing.attributes
            for i, s in enumerate(f.drawing.strokes):
                P = np.array([p.position for p in s.points], float).reshape(-1, 3)
                Q = np.c_[P[:, 0] * PX, -P[:, 1] * PX]
                fill = s.material_index == 1 or s.fill_id != 0
                if fill:
                    c, a = tuple(s.fill_color), s.fill_opacity
                    look = own if c[3] <= 0 else to_srgb(tuple(u + (v - u) * c[3] for u, v in zip(to_linear(own), c[:3]))), a
                    if "pot_couleur2" in A_ and "pot_debut" in A_ and A_["pot_debut"].data[i].vector[2] > .5:
                        look = self.bucket(A_, i, *look)
                    if s.fill_id and s.fill_id in holes:
                        holes[s.fill_id].append(tr.fit(Q))
                    else:
                        S = [tr.fit(Q)]
                        if s.fill_id:
                            holes[s.fill_id] = S
                        rows.append((S, look, "evenodd", 1.0))
                        if len(rows) > 1 and not isinstance(look, dict) and look[1] < .9995:
                            self.miss(o, "aplats transparents (ils laissent voir le reste du dessin)")
                if s.material_index == 0 and not s.hide_stroke:
                    R = np.array([p.radius for p in s.points]) * PX
                    V = np.array([(*p.vertex_color, p.opacity) for p in s.points])
                    c = V[:, :4].mean(0)
                    look = to_srgb(tuple(u + (v - u) * c[3] for u, v in zip(to_linear(own), c[:3]))) if c[3] > 0 else own
                    if np.ptp(V[:, 4]) > .05 or np.ptp(V[:, :3], 0).max() > .05:
                        self.miss(o, "traits dont l'opacité ou la couleur change en route (moyenne à la place)")
                    if np.ptp(R) < .02 * max(R.max(), .1) and len(Q) > 1:      # même épaisseur partout : un vrai trait
                        rows.append(([tr.fit(Q, s.cyclic)], (look, float(V[:, 4].mean())), "line", float(R.mean() * 2)))
                    else:
                        rows.append((tr.brush(Q, R, s.cyclic), (look, float(V[:, 4].mean())), "nonzero", 1.0))

        def draw(d, _warp):
            out = ""
            for S, look, rule, w in rows:
                if rule == "line":
                    out += f'<path d="{d(S)}" fill="none" {self.paint(look, tint, "stroke")} stroke-width="{num(w, 3)}" stroke-linecap="round" stroke-linejoin="round"/>'
                else:
                    out += f'<path d="{d(S)}" {self.paint(look, tint)}' + (' fill-rule="evenodd"' if rule == "evenodd" and len(S) > 1 else "") + "/>"
            return out
        return self.lay(A, draw) if rows else ""

    def bucket(self, A, i, c, a):
        """Dégradé du pot de peinture (paint.gradient) : les couleurs se mélangent déjà comme on les voit"""
        e, p, q = tuple(A["pot_couleur2"].data[i].color), A["pot_debut"].data[i].vector, A["pot_fin"].data[i].vector
        x, y, w, h = p[0], p[1], q[0] - p[0], q[1] - p[1]
        ln = max(w * w + h * h, 1e-9)
        z = [[v ** (1 / 2.2) for v in to_linear(q)] for q in (c, to_srgb(e[:3]))]
        g = {"f": lambda t: (*to_srgb(tuple(max(u + (v - u) * t, 0) ** 2.2 for u, v in zip(*z))), a * (1 + (e[3] - 1) * t)), "knots": [], "spread": "pad", "focal": (0, 0), "inner": 0.0}
        if p[2] > 1.5:
            r = math.sqrt(ln)
            return {**g, "uv": [plane(lambda q: (q[0] - x) / r), plane(lambda q: (q[1] - y) / r)]}
        return {**g, "axis": plane(lambda q: ((q[0] - x) * w + (q[1] - y) * h) / ln)}

    def words(self, o, A):
        """Le texte en vrai texte : il se modifie, mais ne sera juste que si la police est installée là où on l'ouvre"""
        cu, path = o.data, bpy.path.abspath(o.data.font.filepath) if o.data.font else ""
        try:
            fam, style, ratio, *_ = sysfonts.sfnt(bytes(cu.font.packed_file.data) if cu.font and cu.font.packed_file else path) or ("",) * 4
        except (OSError, KeyError, ValueError, TypeError, IndexError):
            fam = ""
        if not fam:
            self.miss(o, "texte modifiable (police inconnue, tracés à la place)")
            return ""
        size, low = cu.size * PX / ratio, style.lower()
        a = f'font-family="{html.escape(fam)}" font-size="{num(size, 3)}" {self.paint(self.color(o), None)}'
        a += ' font-weight="bold"' if "bold" in low else ""
        a += ' font-style="italic"' if "italic" in low or "oblique" in low else ""
        L = [(t, at) for t, _f, at, _s in self.rows(o)]
        t = "".join(f'<tspan x="{num(p[0] * PX)}" y="{num(-p[1] * PX)}">{html.escape(t)}</tspan>' for t, p in L)
        return self.lay(A, lambda _d, _w: f'<text xml:space="preserve" {a}>{t}</text>')

    # ------------------------------------------------------------ images
    def picture(self, o, node, A, tint):
        """Une image du disque, à sa place"""
        img, b = node.image, self._local(o)
        path = bpy.path.abspath(img.filepath_from_user()) if img.source == "FILE" else ""
        data = bytes(img.packed_file.data) if img.packed_file else open(path, "rb").read() if path and os.path.isfile(path) else b""
        kind = pixels.kind(data)
        if tint or not self.straight(A) or kind not in (".png", ".jpg"):
            if not data and img.source == "FILE" and not img.has_data:
                self.miss(o, "image introuvable")
                return ""
            return self.shoot(o, None, tint)
        ref = "data:image/%s;base64,%s" % ("png" if kind == ".png" else "jpeg", base64.b64encode(data).decode())
        if self.link and path and not img.packed_file:
            try:
                ref = html.escape(os.path.relpath(path, os.path.dirname(self.link)).replace(os.sep, "/"))
            except ValueError:                          # sur un autre disque, sous Windows
                pass
        w, h = (b[2] - b[0]) * PX, (b[3] - b[1]) * PX
        return self.lay(A, lambda _d, _w: f'<image x="{num(b[0] * PX)}" y="{num(-b[3] * PX)}" width="{num(w)}" height="{num(h)}" preserveAspectRatio="none" xlink:href="{ref}"/>')
