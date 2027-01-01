"""Export SVG : l'image courante en dessin vectoriel, pour Illustrator, Figma ou une page web. Un groupe par calque, un groupe par dossier, dans l'ordre de la pile.
Trois chemins, du plus propre au plus sûr : la source elle-même (courbes, contour, dégradé), la forme telle que les effets l'ont changée, ou une image PNG du calque
quand un SVG simple ne sait pas dire l'effet. Ce qui passe en image ou ne passe pas est dit à la fin, jamais perdu en silence."""
import html
import math
import os
import re
import shutil
import bpy
import numpy as np
from bpy.props import BoolProperty, EnumProperty, StringProperty
from mathutils import Matrix
from . import bench, caches, comp, comp_lien, comp_lu, dossier, dossiers_lus, film_marques, fx_pile, fx_table, hors_saisie, index, jeu, machine, mattes_image, pen_points, pixels, precomp, svg2d, svg_trace as tr, tl_vue
from .couleurs import hexa, srgb
from .comp import PX
from .fusion_modes import NAMES
from .fusion_ordre import special
from .reperes import T, in_comp
from .svg_bits import BLEND, HEAD, disp, group, lin, num, span
from .svg_look import Look
from .svg_read import pieces
from .svg_shape import Shape
from .svg_shot import Shot


# ---------------------------------------------------------------- le document
class Svg(Look, Shape, Shot):
    """L'image courante d'une compo en SVG. only : ces calques seulement (None : tous)"""

    def __init__(self, context, only=None, fit=False, back=True, text=False, link="", scale=1, exact=False):
        self.c, self.s, self.only, self.fit, self.back, self.text, self.link, self.scale, self.exact = context, context.scene, only, fit, back, text, link, scale, exact
        r = self.s.render
        self.W, self.H = r.resolution_x, r.resolution_y
        self.defs, self.ids, self.lost, self.drawn, self.boxes, self.asked = [], {}, {}, {}, [], []
        self.bg, self.iso, self.warp, self.under = np.array([srgb(v) for v in comp.get_background(self.s)[:3]]), 0, None, None
        self.undo, self.tmp, self.stage, self.tone, self.cache = [], None, None, {}, {}

    # ------------------------------------------------------------ petites choses
    def points_of(self, o):
        """Les points d'un tracé, tels que ses points reliés les tiennent"""
        return pen_points.shown(o)

    def rows(self, o):
        """Un texte, ligne par ligne"""
        from . import formes_coupe
        return formes_coupe.cut(self.c, o, "LINE")

    def miss(self, o, what):
        self.lost.setdefault(what, []).append(o.name)

    def pic(self, o, why):
        self.drawn.setdefault(why, []).append(o.name)

    def seen(self, a, c=None):
        """L'opacité à écrire. Blender mélange de la lumière, Illustrator, Figma et les navigateurs des valeurs d'écran : à opacité égale, leur fondu serait plus appuyé.
        On la revoit pour que la couleur c, posée sur le fond de la compo, donne la même image"""
        a = np.asarray(a, float)
        if self.exact:
            return a
        b, a_ = self.bg, a[..., None]
        c = np.broadcast_to((0.0,) * 3 if c is None and b.mean() > .5 else (1.0,) * 3 if c is None else c, a.shape + (3,))
        e = b - c
        e = np.where(np.abs(e).max(-1, keepdims=True) < .15, np.where(c.mean(-1, keepdims=True) < .5, 1, 0) - c, e)
        w = c + e - disp(lin(c) * a_ + lin(c + e) * (1 - a_))
        return np.clip((w * e).sum(-1) / np.maximum((e * e).sum(-1), 1e-6), 0, 1)

    def name(self, text, default="calque"):
        """Un identifiant valide et unique"""
        s = re.sub(r"[^\w.\-]+", "_", str(text), flags=re.UNICODE).strip("_.-") or default
        s = s if s[0].isalpha() else "_" + s
        n = self.ids[s] = self.ids.get(s, 0) + 1
        return s if n == 1 else self.name(f"{s}_{n}") if f"{s}_{n}" in self.ids else self._own(f"{s}_{n}")

    def _own(self, s):
        self.ids[s] = 1
        return s

    def label(self, text):
        """id, et le vrai nom à côté quand l'id a dû le changer : Illustrator écrit la même chose, et l'import du kit le relit"""
        i = self.name(text)
        return {"id": i} | ({"data_name": html.escape(text)} if i != text else {})

    def define(self, kind, body, base="", **k):
        i = self.name(base or {"clipPath": "decoupe", "mask": "cache"}.get(kind, "degrade"))
        self.defs.append(f'<{kind} id="{i}"' + "".join(f' {n}="{v}"' for n, v in k.items() if v not in (None, "")) + f">{body}</{kind}>")
        return f"url(#{i})"

    def set(self, x, k, v):
        """Change un réglage le temps de l'export"""
        was = getattr(x, k)
        if was != v:
            self.undo.append((x, k, was))
            setattr(x, k, v)

    # ------------------------------------------------------------ préparer, remettre
    def __enter__(self):
        try:
            return self.ready()
        except BaseException:                           # la sortie n'est pas appelée quand l'entrée échoue : la compo est remise ici
            self.__exit__()
            raise

    def ready(self):
        s = self.s
        self.nodes = index.arranged(s)
        self.up = dossiers_lus.parents(dossiers_lus.tree(s))
        say, f, out, seen = tl_vue.judge(s), s.frame_current, precomp.outside(s, s.frame_current), []
        from .temps_lecture import case, clock
        at = clock(s, f)
        self.show = {o for o in dossiers_lus.flat(self.nodes) if self._shown(o, say, out, case(at(o)))}
        L = [o for o in self.show if self.only is None or o in self.only]
        todo, src = list(L), set()
        while todo:                                     # ceux qui servent de cache se lisent même l'œil fermé
            for q in caches.live(todo.pop()):
                for x in mattes_image.sources(q):
                    if x not in src:
                        src.add(x)
                        todo.append(x)
        for x in src - set(L):
            self.set(x, "hide_viewport", False)
        for o in {*L, *src}:
            for m in o.modifiers:
                if m.name == mattes_image.MOD:
                    self.set(m, "show_viewport", False)
        self.c.view_layer.update()
        self.dg = self.c.evaluated_depsgraph_get()
        cam = s.camera or comp.comp_camera(s)
        if cam:
            eye = cam.evaluated_get(self.dg)
            self.eye = eye.calc_matrix_camera(self.dg, x=self.W, y=self.H) @ eye.matrix_world.normalized().inverted()
        else:
            self.eye = Matrix.Diagonal((2 * PX / self.W, 2 * PX / self.H, -.001, 1))
        self.sample([o for o in {*L, *src} if self.plan(o)["how"] != "IMAGE"])
        return self

    def _shown(self, o, say, out, f):
        on, (a, b) = say(o)
        return on and a <= f <= b and o not in out and jeu.vu(o)

    def __exit__(self, *_e):
        for x, k, v in reversed(self.undo):
            try:
                setattr(x, k, v)
            except ReferenceError:
                pass
        if self.stage:
            self.strike(self.stage)
        if self.tmp:
            shutil.rmtree(self.tmp, ignore_errors=True)
        self.c.view_layer.update()

    # ------------------------------------------------------------ où est le calque
    def val(self, o, k, d=0.0):
        """Un réglage du calque à l'image courante. Blender y recopie ses clés et ses expressions, et une valeur posée par un script s'y voit tout de suite"""
        return o.get(k, d)

    def fxv(self, o, i, kind, k):
        return self.val(o, fx_pile.prop(i, k), next(q[3] for q in fx_table.FX[kind][3] if q[0] == k))

    def grid(self, o):
        """3 × 3 : pixels du calque → document. Le reste de la division dit s'il y a une perspective"""
        M = self.eye @ o.evaluated_get(self.dg).matrix_world
        A = np.array([[M[i][0], M[i][1], M[i][3]] for i in (0, 1, 3)])
        A = np.array([[self.W / 2, 0, self.W / 2], [0, -self.H / 2, self.H / 2], [0, 0, 1]]) @ A @ np.diag([1 / PX, -1 / PX, 1])
        return A / A[2, 2] if A[2, 2] > 1e-9 else None

    def straight(self, A):
        return abs(A[2, :2]).max() * 2000 < 1e-3

    def see(self, o, co):
        """Points 3D du calque → document"""
        M = np.array(self.eye @ o.evaluated_get(self.dg).matrix_world)
        q = np.c_[co, np.ones(len(co))] @ M.T
        w = np.maximum(q[:, 3], 1e-6)
        return np.c_[(q[:, 0] / w + 1) * self.W / 2, (1 - q[:, 1] / w) * self.H / 2]

    def lay(self, A, f, mid=(0, 0)):
        """Dessine dans le repère du calque (f(tracés → d, décimales)) si une matrice suffit, sinon points déjà projetés. → f(warp, décimales) dans son groupe"""
        if self.straight(A):
            a, b, c, d, e, g = A[0, 0], A[1, 0], A[0, 1], A[1, 1], A[0, 2], A[1, 2]
            k = max(math.hypot(a, b), math.hypot(c, d), 1e-6)
            n = min(5, 2 + max(0, math.ceil(math.log10(k) - .3)))
            if max(abs(a - 1), abs(b), abs(c), abs(d - 1)) < 1e-6:
                t = f"translate({num(e, 3)} {num(g, 3)})" if abs(e) + abs(g) > 5e-4 else ""
            else:
                t = self.mat(A)
            return group(f(lambda S: tr.d(S, n), None), transform=t)

        def warp(P):
            q = np.c_[P, np.ones(len(P))] @ A.T
            return q[:, :2] / np.maximum(q[:, 2:], 1e-6)
        p, u, v = warp(np.array([mid, (mid[0] + 1, mid[1]), (mid[0], mid[1] + 1)], float))
        J = np.array([[*(q[i] - p[i] for q in (u, v)), 0] for i in (0, 1)] + [[0, 0, 1]])        # un dégradé ne sait pas fuir : le biais au milieu du calque
        J[:2, 2] = p - J[:2, :2] @ np.array(mid, float)
        self.warp = J
        try:
            return f(lambda S: tr.d(tr.moved(tr.finer(S), warp), 2), warp)
        finally:
            self.warp = None

    def parts(self, o):
        if o not in self.cache:
            self.cache[o] = pieces(o, self.dg)
        return self.cache[o]

    def box(self, o, halo=None):
        """Cadre de ce que dessine le calque, dans le document"""
        P = [self.see(o, p.co) for p in self.parts(o) if halo is None or p.halo == halo]
        P = np.concatenate(P) if P else None
        return (*P.min(0), *P.max(0)) if P is not None and len(P) else None


    # ------------------------------------------------------------ la pile
    def leaves(self, nodes):
        return [o for o in dossiers_lus.flat(nodes) if self.wanted(o)]

    def wanted(self, o):
        return o in self.show and (self.only is None or o in self.only) and (bool(o.get("ak_calque")) or o.type in {"MESH", "CURVE", "FONT", "GREASEPENCIL"}) and not dossier.inner(o) and o.type not in {"CAMERA", "LIGHT", "EMPTY", "ARMATURE", "LATTICE"}

    def apart(self, L):
        """Ces calques se touchent-ils ? L'opacité d'un dossier s'applique calque par calque : sur le groupe entier, l'image ne serait la même que s'ils ne se recouvrent pas"""
        if len(L) > 60 or any(special(o) or self.own(o) < .9995 for o in L):
            return False
        B = [self.box(o) for o in L]
        B = [b for b in B if b]
        return all(a[2] <= b[0] or b[2] <= a[0] or a[3] <= b[1] or b[3] <= a[1] for i, a in enumerate(B) for b in B[i + 1:])

    def blend(self, x):
        m = special(x)
        if m and m.endswith("+"):
            m = m[:-1]
            self.miss(x, "transparence du dessous gardée")
        if m in (None, "NORMAL"):
            return None
        if m in BLEND:
            return f"mix-blend-mode:{BLEND[m]}"
        if m in ("ADD", "LINEAR_DODGE"):                # n'existe pas en SVG : Écran est le plus proche
            self.miss(x, "mode de fusion Addition, remplacé par Écran")
            return "mix-blend-mode:screen"
        self.miss(x, f"mode de fusion {NAMES.get(m, m)}")
        return None

    def far(self, n):
        o = n[1] if n[0] == "OBJ" else dossier.ctl(n[1])
        return (self.eye @ o.evaluated_get(self.dg).matrix_world).translation.z if o else 0.0

    def line(self, o):
        """Un calque et les dossiers qui le contiennent"""
        while o is not None:
            yield o
            o = self.up.get(o)

    def walk(self, nodes, veil=1.0):
        """Une liste de la timeline → SVG, du bas vers le haut"""
        out, L = "", list(nodes)
        three = [i for i, n in enumerate(L) if n[0] == "OBJ" and n[1].get("ak_3d")]
        if len(three) > 1 and self.s.camera and self.s.camera.data.type == "PERSP":       # entre eux, les calques 3D se rangent par distance
            for i, n in zip(three, sorted((L[i] for i in three), key=self.far)):
                L[i] = n
        for n in reversed(L):
            out += self.folder(n[1], n[2], veil) if n[0] == "COLL" else self.layer(n[1], veil) if self.wanted(n[1]) else ""
        return out

    def main(self, o):
        """La couleur qui compte le plus dans un calque, pour juger ses opacités"""
        if self.plan(o)["how"] in ("IMAGE", "PICTURE", "DRAW"):
            return None
        c = self.color(o)
        return tuple(c["f"](.5)[:3]) if isinstance(c, dict) else c[0]

    def layer(self, o, veil):
        P = self.plan(o)
        a, style, masked = self.own(o) * veil * P["alpha"], self.blend(o), any(caches.on(q) for q in o.ak_mattes)
        if a < .0005:
            return ""
        shut = a < .9995 or bool(style) or masked
        self.iso += shut
        through = a < .9995 and bool(P["halo"]) and P["how"] != "IMAGE"
        t = self.body(o, fade=a if through else 1.0)
        self.iso -= shut
        if not t:
            return ""
        self.boxes.append(self.box(o))
        self.step()
        look = dict(opacity=num(self.seen(a, self.main(o)), 3) if a < .9995 and not through else None, style=style)
        if masked:
            self.under = self.main(o)
            look |= self.veil(o)
            self.under = None
        return group(t, **self.label(comp_lien.title(o)), **look) + "\n"

    def folder(self, c, nodes, veil):
        k, a = precomp.ctl(c), 1.0
        sheet = k.get(film_marques.SHEET) if k and film_marques.FILM in k else None
        L = [sheet] * (not sheet.hide_render) if sheet else self.leaves(nodes)
        if not L:
            return ""
        mode = self.blend(c)
        if k:
            a = max(0.0, min(1.0, self.val(k, "ak_opacite", 100.0) / 100))
        own, masked = veil * a < .9995 and bool(mode or sheet or self.apart(L)), bool(k) and any(caches.on(q) for q in k.ak_mattes)
        shut = own or masked or bool(mode)
        self.iso += shut
        if sheet:                                       # une compo montrée par sa caméra : son image
            from . import film_rendu
            film_rendu.develop(k, self.s)
            t = self.shoot(sheet)
            self.pic(k, "compo montrée par sa caméra")
            self.boxes.append(self.box(sheet))
        else:
            t = self.walk(nodes, 1.0 if own else veil * a)
        self.iso -= shut
        low = k.get(dossier.BACK) if k else None
        if low is not None and self.only is None and any(on for _i, _k, on in fx_pile.stack(k)):
            t = self.shoot(low) + t
            self.pic(k, "effets d'un dossier")
            self.boxes.append(self.box(low))
        if not t:
            return ""
        size, f = (list(k.get(comp_lu.CROP, ())), k.get(comp_lu.FRAME)) if k else ((), None)
        if size and f:                                  # une compo posée, plus petite que l'image : rognée à son cadre, comme au rendu
            x, y = size[0] / 2, size[1] / 2
            P = self.see(f, [(-x, -y, 0), (x, -y, 0), (x, y, 0), (-x, y, 0)])
            t = group(t, clip_path=self.define("clipPath", '<path d="M' + "L".join(f"{num(u, 2)} {num(v, 2)}" for u, v in P) + 'Z"/>')) + "\n"
        return group("\n" + t, **self.label(comp_lien.title(c)), **(self.veil(k) if masked else {}), opacity=num(self.seen(veil * a, self.main(L[0]) if len(L) == 1 else None), 3) if own else None, style=mode) + "\n"

    def step(self):
        self.done = getattr(self, "done", 0) + 1
        if self.total > 20:
            self.c.window_manager.progress_update(self.done / self.total * 100)

    def build(self):
        s = self.s
        L = self.leaves(self.nodes)
        self.total = len(L)
        for o in dossiers_lus.flat(self.nodes):
            if o.get("ak_adjust") and o in self.show and self.only is None and any(on for _i, _k, on in fx_pile.stack(o)):
                self.miss(o, "calque d'effets")
        if s.render.use_motion_blur and L:
            self.lost.setdefault("flou de mouvement", [])
        mixed = any(special(x) for o in L for x in self.line(o))
        self.iso = int(mixed)
        self.c.window_manager.progress_begin(0, 100)
        try:
            t = self.walk(self.nodes)
        finally:
            self.c.window_manager.progress_end()
        b = span(self.boxes) if self.fit else None
        if b:
            lo, hi = [math.floor(v + .01) for v in b[:2]], [math.ceil(v - .01) for v in b[2:]]
        x, y, w, h = (*lo, max(hi[0] - lo[0], 1), max(hi[1] - lo[1], 1)) if b else (0, 0, self.W, self.H)
        if mixed:                                       # comme dans la compo, les modes de fusion voient les calques du dessous, pas la couleur du fond
            t = f'<g style="isolation:isolate">\n{t}</g>\n'
        if self.back:
            t = f'<rect id="{self.name("Arrière-plan")}" x="{x}" y="{y}" width="{w}" height="{h}" fill="#{hexa(comp.get_background(s))}"/>\n' + t
        d = "<defs>\n" + "\n".join(self.defs) + "\n</defs>\n" if self.defs else ""
        link = ' xmlns:xlink="http://www.w3.org/1999/xlink"' if "xlink:" in t or "xlink:" in d else ""
        self.count = len(L)
        return f'{HEAD}<svg xmlns="http://www.w3.org/2000/svg"{link} version="1.1" width="{w}" height="{h}" viewBox="{x} {y} {w} {h}">\n{d}{t}</svg>\n'


# ---------------------------------------------------------------- commandes
def chosen(context):
    """Les calques choisis ; un dossier choisi compte pour tout ce qu'il contient"""
    out = set()
    for o in bench.picked(context, True):
        c = dossier.folder(o) if dossier.is_ctl(o) else None
        out |= set(c.all_objects) if c else {o}
    return out


def put(context, t):
    """Au presse-papiers, marqué comme venant d'ici : « Coller » dans le kit continue de rendre nos propres calques"""
    context.window_manager.clipboard = t
    svg2d.copied(context)


def told(*D):
    """Une phrase claire sur ce qui n'est pas du vecteur"""
    out = []
    for head, d in zip(("En images : ", "Non repris : "), D):
        q = " ; ".join(f"{k} ({', '.join(sorted(set(v))[:3])}{'…' if len(set(v)) > 3 else ''})" if v else k for k, v in d.items())
        out += [head + q] if q else []
    return ". ".join(out)


@hors_saisie.finit()
class AK_OT_svg(bench.Op, bpy.types.Operator):
    "Exporter l'image courante en dessin vectoriel : un groupe par calque, avec courbes, contours et dégradés"
    bl_idname = "nemo_kit.svg"
    bl_label = "Exporter en SVG"
    bl_options = {"REGISTER"}
    to: EnumProperty(items=[("FILE", "Fichier", ""), ("CLIP", "Presse-papiers", "")], options={"HIDDEN", "SKIP_SAVE"})
    what: EnumProperty(name="Calques", items=[("ALL", "Tous", "Tout ce que montre l'image courante"), ("PICKED", "Choisis", "Seulement les calques choisis")])
    frame: EnumProperty(name="Cadre", items=[("COMP", "Composition", "La taille de la composition"), ("FIT", "Ajusté au dessin", "Au plus près de ce qui est dessiné")])
    back: BoolProperty(name="Fond de la composition", description="Un rectangle de la couleur du fond, derrière tout")
    text: BoolProperty(name="Texte modifiable", description="Garde les textes simples en vrai texte. La police doit être installée là où l'on ouvre le fichier ; sinon, laisser les textes en tracés")
    link: BoolProperty(name="Lier les images", description="Le fichier renvoie aux images du disque au lieu de les contenir")
    exact: BoolProperty(name="Garder les valeurs d'opacité", description="Blender mélange de la lumière, les logiciels de dessin des couleurs d'écran : par défaut, les opacités sont revues pour que l'image reste la même. Ici, 50 % reste 50 %, et les transparences paraissent plus appuyées")
    fine: BoolProperty(name="Images deux fois plus fines", description="Pour les ombres, les flous et tout ce qui passe en image")
    suite: BoolProperty(name="Suite d'images", description="Un fichier par image de la zone de travail")
    filepath: StringProperty(subtype="FILE_PATH")
    filter_glob: StringProperty(default="*.svg", options={"HIDDEN"})
    check_existing: BoolProperty(default=True, options={"HIDDEN"})

    @classmethod
    def poll(cls, context):
        return bool(T()) and in_comp(context.scene) and hors_saisie.libre(context)

    @classmethod
    def description(cls, _c, p):
        return "Copier les calques choisis en SVG, à coller dans un logiciel de dessin comme Figma ou Inkscape" if p.to == "CLIP" else cls.__doc__

    def invoke(self, context, _event):
        if self.to == "CLIP":
            return self.execute(context)
        self.filepath = os.path.join(os.path.dirname(bpy.data.filepath) or machine.desktop(), bpy.path.clean_name(context.scene.name) + ".svg")
        context.window_manager.fileselect_add(self)
        return {"RUNNING_MODAL"}

    def draw(self, _context):
        l = self.layout
        l.use_property_split, l.use_property_decorate = True, False
        l.prop(self, "what")
        l.prop(self, "frame")
        c = l.column()
        c.use_property_split = False                    # la colonne est étroite : la case d'abord, pour lire tout le nom
        for k in ("back", "text", "link", "exact", "fine", "suite"):
            c.prop(self, k)

    def execute(self, context):
        s, clip = context.scene, self.to == "CLIP"
        only = chosen(context) if clip or self.what == "PICKED" else None
        if only is not None and not only:
            return self.no("Sélectionner d'abord un calque")
        path = "" if clip else os.path.splitext(bpy.path.abspath(self.filepath))[0] if self.filepath.lower().endswith(".svg") else bpy.path.abspath(self.filepath)
        now, many = s.frame_current, self.suite and not clip
        a, b = (T().work_span(s) if s.use_preview_range else (s.frame_start, s.frame_end)) if many else (now, now)
        drawn, lost, size, n = {}, {}, 0, 0
        try:
            for f in range(int(a), int(b) + 1):
                if many:
                    s.frame_set(f)
                file = "" if clip else f"{path}_{f:04d}.svg" if many else path + ".svg"
                with Svg(context, only, clip or self.frame == "FIT", self.back and not clip, self.text and not clip, file if self.link else "", 2 if self.fine else 1, self.exact) as e:
                    t = e.build()
                if not e.count and not many:            # dans une suite, une image vide reste une image : pas de trou
                    return self.no("Rien à exporter : aucun calque visible à cette image")
                for D, d in ((drawn, e.drawn), (lost, e.lost)):
                    for k, v in d.items():
                        D.setdefault(k, []).extend(v)
                if clip:
                    put(context, t)
                else:
                    with open(file, "w", encoding="utf-8", newline="\n") as q:
                        q.write(t)
                size, n = size + len(t.encode()), n + 1
        except OSError as x:
            return self.no(f"Impossible d'écrire le fichier : {x.strerror}")
        finally:
            if many:
                s.frame_set(now)
        if clip:
            head = f"{e.count} calque{'s' * (e.count > 1)} copié{'s' * (e.count > 1)} en SVG"
        else:
            head = (f"{n} fichiers SVG" if many else os.path.basename(path) + ".svg") + f" · {pixels.poids(size)}"
        more = told(drawn, lost)
        s["ak_web_dit"] = head + (". " + more if more else "")
        self.report({"WARNING"} if lost else {"INFO"}, s["ak_web_dit"])
        bench.redraw()
        return {"FINISHED"}


class AK_MT_export(bpy.types.Menu):
    bl_label = "Exporter"

    def draw(self, _context):
        l = self.layout
        l.operator_context = "INVOKE_DEFAULT"
        l.operator_enum("nemo_kit.export", "kind")
        l.separator()
        l.operator("nemo_kit.svg", text="SVG, image courante…").to = "FILE"


classes = (AK_OT_svg, AK_MT_export)


def register():
    for c in classes:
        bpy.utils.register_class(c)


def unregister():
    for c in reversed(classes):
        bpy.utils.unregister_class(c)
