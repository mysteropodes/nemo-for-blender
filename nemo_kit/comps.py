"""Régler plusieurs compos à la fois (taille, cadence, durée, fond), en faire une copie vraiment indépendante, la recadrer sur son contenu."""
import math
import bpy
from bpy.props import BoolProperty, EnumProperty, FloatProperty, FloatVectorProperty, IntProperty, PointerProperty
from . import bench, comp, comp_layer, exprs, folder_time, fx, mattes_image, multiparent, names, remap, tc, temps_lecture, traj, units
from mathutils import Matrix
from .comp import PX
from .units import T, in_comp

SIZES = [("1920x1080", "16:9 – 1920×1080", ""), ("1080x1920", "9:16 – 1080×1920", "Reels, TikTok, Shorts, stories"), ("1080x1080", "1:1 – 1080×1080", ""), ("1080x1350", "4:5 – 1080×1350", "Fil Instagram et LinkedIn"), ("3840x2160", "4K – 3840×2160", ""), ("CUSTOM", "Personnalisé", "")]


class AK_CompSet(bpy.types.PropertyGroup):
    use_size: BoolProperty(name="Taille")
    size: EnumProperty(name="Format", items=SIZES)
    w: IntProperty(name="Largeur", default=1920, min=16, max=16384)
    h: IntProperty(name="Hauteur", default=1080, min=16, max=16384)
    fit: EnumProperty(name="Contenu", items=[("KEEP", "Même taille", "Les calques restent centrés, sans changer de taille"), ("FIT", "Ajuster dedans", "Tout l'ancien cadre reste visible"), ("FILL", "Remplir", "L'ancien cadre couvre tout le nouveau, quitte à dépasser")])
    use_fps: BoolProperty(name="Cadence")
    fps: FloatProperty(name="Images/s", default=25, min=1, max=120, precision=3)
    use_time: BoolProperty(name="Durée")
    seconds: FloatProperty(name="Secondes", default=10, min=.04, max=3600, precision=2)
    use_color: BoolProperty(name="Fond")
    color: FloatVectorProperty(name="Couleur du fond", subtype="COLOR", size=3, min=0, max=1)
    margin: IntProperty(name="Marge", description="Espace gardé autour du contenu, en pixels", default=0, min=0, max=2000)


def curves(s):
    """Toutes les courbes qui servent à cette compo : calques, tracés, matières, réglages de la scène"""
    seen, out = set(), []
    for o in s.objects:
        if o and "ak_cp_de" in o:                       # le contenu d'une compo posée a ses clés dans la sienne
            continue
        for x in (o, o.data, *[m.material for m in o.material_slots], *[m.material.node_tree for m in o.material_slots if m.material]) if o else ():
            if x and x not in seen and x.animation_data and x.animation_data.action:
                seen.add(x)
                out += list(T().curves_of(x))
    return out + (list(T().curves_of(s)) if s.animation_data and s.animation_data.action else [])


def set_fps(s, fps):
    """Change la cadence sans changer la vitesse : clés, barres, marqueurs et zone de travail gardent leur place en secondes"""
    old, fps = bench.fps(s), tc.exact(fps)
    k, a = fps / old, s.frame_start
    if abs(k - 1) < 1e-6:
        return
    if tc.rate(old)[0] == tc.rate(fps)[0]:              # 24 et 23,976 : mêmes images, lues à peine plus lentement
        k = 1.0
    remap.scale(curves(s), a, k)
    at = lambda f: round(a + (f - a) * k)
    for o in s.objects:
        if "ak_cp_de" in o:
            continue
        if o.ak_duree:
            T().set_span(o, at(o.ak_entree), max(at(o.ak_entree), at(o.ak_sortie + 1) - 1))
        if "ak_start" in o:
            o["ak_start"] = a + (o["ak_start"] - a) * k
    for g in {o.data for o in s.objects if o.type == "GREASEPENCIL" and "ak_cp_de" not in o}:       # les dessins 2D changent d'image
        for lay in g.layers:
            F, seen = sorted((f.frame_number for f in lay.frames), reverse=k > 1), set()
            for f in F:
                n = at(f)
                if n in seen:
                    lay.frames.remove(f)                # deux dessins sur la même image : le premier traité reste
                elif n != f:
                    lay.frames.move(f, n)
                seen.add(n)
    for m in s.timeline_markers:
        m.frame = at(m.frame)
    if s.use_preview_range:
        s.frame_preview_start, s.frame_preview_end = at(s.frame_preview_start), at(s.frame_preview_end + 1) - 1
    now = at(s.frame_current)
    s.frame_end = max(a, at(s.frame_end + 1) - 1)
    tc.apply(s, fps)
    s.ak_tc_start = round(s.ak_tc_start * k)
    s.frame_set(now)
    for o in s.objects:                                 # les expressions sont écrites image par image
        if exprs.KEY in o:
            for p, r in exprs.recs(o).items():
                if r.get("on"):
                    exprs.put(o, p, r["t"])


def grow(s, k):
    """Agrandit tout le contenu autour du centre de la compo"""
    from .copies import nudge
    for o in s.objects:
        multiparent.world(o, Matrix.Diagonal((k, k, 1, 1)))
        if o.parent or o.type in {"CAMERA", "LIGHT"} or "ak_dessous" in o:
            continue
        for i in (0, 1):
            nudge(o, "location", i, lambda v: v * k)
            nudge(o, "scale", i, lambda v: v * k)
        if traj.on(o):                                  # le chemin courbe grandit avec
            for fc in traj.curves(o).values():
                for q in fc.keyframe_points:
                    if not traj.flat(q):
                        traj.put(q, *(v * k for v in traj.tangent(q)))
            traj.settle(o, True)


def resize(s, w, h, fit="KEEP"):
    ow, oh = s.render.resolution_x, s.render.resolution_y
    cam = comp.comp_camera(s)
    s.render.resolution_x, s.render.resolution_y, s.render.resolution_percentage = w, h, 100
    if cam and not (cam.animation_data and cam.animation_data.action):
        comp.place_camera(s, "3D" if cam.data.type == "PERSP" else "2D")
    if fit != "KEEP":
        k = (min if fit == "FIT" else max)(w / ow, h / oh)
        if abs(k - 1) > 1e-6:
            grow(s, k)


def chosen(context):
    L = [s for s in bpy.data.scenes if in_comp(s) and s.ak_pris]
    return L or [context.scene]


def drawn(o):
    from . import precomp
    return o.type in {"CURVE", "FONT", "MESH", "GREASEPENCIL"} and o.get("ak_calque") and o.ak_visible and not precomp.inner(o)


def extent(context, s, steps=24):
    """Cadre occupé par les calques visibles sur toute la durée : (gauche, bas, droite, haut) en unités"""
    now, n = s.frame_current, s.frame_end - s.frame_start
    F = sorted({s.frame_start + round(n * i / steps) for i in range(steps + 1)} | {round(k.co.x) for o in s.objects if drawn(o) for fc in T().curves_of(o) for k in fc.keyframe_points if s.frame_start <= k.co.x <= s.frame_end})
    F = F if len(F) < 200 else F[::math.ceil(len(F) / 200)]
    R = [1e9, 1e9, -1e9, -1e9]
    for f in F:
        s.frame_set(f)
        for o in s.objects:
            a, b = T().span_of(o, s) if drawn(o) else (1, 0)
            if a <= f <= b:
                for c in units.box(o):
                    p = o.matrix_world @ c
                    R = [min(R[0], p.x), min(R[1], p.y), max(R[2], p.x), max(R[3], p.y)]
    s.frame_set(now)
    return R if R[0] < R[2] and R[1] < R[3] else None


def twin(context, s):
    """Copie entière de la compo : calques, tracés, couleurs, clés, expressions. Rien n'est partagé avec l'original"""
    w = context.window
    w.scene = s
    A = list(s.objects)
    before, mats = set(bpy.data.objects), set(bpy.data.materials)
    bpy.ops.scene.new(type="FULL_COPY")
    n = context.window.scene
    base, k = s.name, 2
    while f"{base} {k}" in bpy.data.scenes:
        k += 1
    n.name = f"{base} {k}"
    fresh = [o for o in n.objects if o not in before]
    copies = {}
    for o in A:                                         # Blender numérote ses copies d'après l'original
        stem = o.name.rsplit(".", 1)[0] if o.name.rsplit(".", 1)[-1].isdigit() else o.name
        same = [c for c in fresh if c.type == o.type and c not in copies.values() and (c.name.rsplit(".", 1)[0] == stem) and getattr(c, "ak_ordre", 0) == getattr(o, "ak_ordre", 0)]
        if same:
            copies[o] = same[0]
    multiparent.moved_in(copies)
    for c in fresh:                                     # les compos posées dans la copie montrent toujours la leur
        comp_layer.fresh(c)
    own = {}
    for c in fresh:                                     # chaque compo a ses propres couleurs
        for m in c.material_slots:
            if m.material and not m.material.get("ak_interne"):
                if m.material in mats and m.material not in own:
                    own[m.material] = m.material.copy()
                m.material = own.get(m.material, m.material)
        if "ak_start" in c and remap.source(c) == c:
            remap.bind(c, n)
        if temps_lecture.on_(c):
            folder_time.wire(c, n)
        if c.get("ak_fx") or c.get("ak_fxs") or mattes_image.live(c):
            fx.rebuild(c)
    names.follow({o.name: c.name for o, c in copies.items()}, fresh)
    return n


DO = [("SET", "Appliquer aux compos cochées", "Seuls les réglages cochés changent. Sans compo cochée : la compo ouverte"), ("COPY", "Dupliquer la compo", "Copie complète et indépendante : changer l'une ne change jamais l'autre"),
      ("CROP", "Rogner sur le contenu", "La compo prend la taille de ce qu'on y voit, sur toute sa durée"), ("TIME", "Rogner la durée", "La compo commence et finit avec ses calques")]


class AK_OT_comps(bench.Op, bpy.types.Operator):
    "Plusieurs compos à la fois"
    bl_idname = "nemo_kit.comps"
    bl_label = "Compos"
    do: EnumProperty(items=DO)

    @classmethod
    def description(cls, _c, p):
        return p.bl_rna.properties["do"].enum_items[p.do].description

    def execute(self, context):
        q, home, do = context.window_manager.ak_comps, context.scene, self.do
        if do == "SET":
            if not (q.use_size or q.use_fps or q.use_time or q.use_color):
                return self.no("Cocher d'abord au moins un réglage")
            L = chosen(context)
            for s in L:
                context.window.scene = s                # certaines fonctions travaillent sur la compo ouverte
                if q.use_size:
                    resize(s, *((q.w, q.h) if q.size == "CUSTOM" else map(int, q.size.split("x"))), q.fit)
                if q.use_fps:
                    set_fps(s, q.fps)
                if q.use_time:
                    s.frame_end = s.frame_start + max(1, round(q.seconds * bench.fps(s))) - 1
                if q.use_color:
                    if s.world and s.world.users - s.world.use_fake_user > 1:
                        s.world = s.world.copy()
                    comp.set_background(s, q.color)
            context.window.scene = home
            self.report({"INFO"}, f"{len(L)} compo{'s' * (len(L) > 1)} réglée{'s' * (len(L) > 1)}")
        elif do == "COPY":
            self.report({"INFO"}, f"« {twin(context, home).name} » est ouverte")
        elif do == "CROP":
            R = extent(context, home)
            if R is None:
                return self.no("Rien de visible dans cette compo")
            cam = comp.comp_camera(home)
            if cam and cam.animation_data and cam.animation_data.action:
                return self.no("La caméra est animée : le cadre changerait en cours de route")
            w, h = (max(16, math.ceil((R[i + 2] - R[i]) * PX - .01) + 2 * q.margin) for i in (0, 1))
            c = (R[0] + R[2]) / 2, (R[1] + R[3]) / 2
            for o in home.objects:
                if not o.parent and o.type not in {"CAMERA", "LIGHT"} and "ak_dessous" not in o:
                    bench.shift(o, (-c[0], -c[1]))
                multiparent.world(o, Matrix.Translation((-c[0], -c[1], 0)))
            resize(home, w + w % 2, h + h % 2)          # nombres pairs : la vidéo H.264 l'exige
            self.report({"INFO"}, f"{w + w % 2} × {h + h % 2} px")
        else:
            L = [T().span_of(o, home) for o in home.objects if drawn(o) and o.ak_duree]
            full = any(drawn(o) and not o.ak_duree for o in home.objects)
            if full or not L:
                return self.no("Un calque dure toute la compo : il n'y a rien à rogner" if full else "Aucun calque dans cette compo")
            a, b = min(x for x, _y in L), max(y for _x, y in L)
            d = home.frame_start - a
            if d:
                fixe = temps_lecture.sealed(home)         # le contenu d'un dossier remappé reste à son heure
                K = [o for o in home.objects if o.type not in {"LIGHT"} and "ak_dessous" not in o and o not in fixe]
                T().move_keys(K, d)                    # emmène aussi vidéos, sons et dessins
                for o in K:
                    if o.ak_duree:
                        T().set_span(o, o.ak_entree + d, o.ak_sortie + d)
                for m in home.timeline_markers:
                    m.frame += d
            home.frame_end = b + d
            home.use_preview_range = False
            self.report({"INFO"}, f"{b - a + 1} images")
        bench.redraw()
        return {"FINISHED"}


class Pane(bench.Pane):
    bl_label = "Compos"

    def draw(self, context):
        l, q = self.layout, context.window_manager.ak_comps
        L = [s for s in sorted(bpy.data.scenes, key=lambda s: s.name) if in_comp(s)]
        c = l.box().column(align=True)
        for s in L[:30]:
            r = c.row(align=True)
            r.prop(s, "ak_pris", text=s.name, translate=False)
            r = r.row()
            r.alignment = "RIGHT"
            r.active = False
            r.label(text=f"{s.render.resolution_x}×{s.render.resolution_y} · {bench.fps(s):g} i/s · {(s.frame_end - s.frame_start + 1) / bench.fps(s):.3g} s")
        c = l.column(align=True)
        c.use_property_decorate = False
        for on, P in (("use_size", ("size",)), ("use_fps", ("fps",)), ("use_time", ("seconds",)), ("use_color", ("color",))):
            r = c.row(align=True).split(factor=.32, align=True)
            r.prop(q, on)
            r = r.row(align=True)
            r.active = getattr(q, on)
            for p in P:
                r.prop(q, p, text="")
            if on == "use_size" and q.use_size:
                if q.size == "CUSTOM":
                    r = c.row(align=True)
                    r.prop(q, "w")
                    r.prop(q, "h")
                c.prop(q, "fit", text="")
        n = sum(s.ak_pris for s in L)
        bench.big(l, "nemo_kit.comps", f"Appliquer à {n} compos" if n > 1 else "Appliquer", do="SET")
        c = l.column(align=True)
        c.operator("nemo_kit.comps", text="Dupliquer la compo", icon="DUPLICATE").do = "COPY"
        r = c.row(align=True)
        r.operator("nemo_kit.comps", text="Rogner sur le contenu").do = "CROP"
        r.operator("nemo_kit.comps", text="Rogner la durée").do = "TIME"
        c.prop(q, "margin")


FIND = [(n, e, "nemo_kit.comps", {"do": k}, 0) for (k, n, _d), e in zip(DO, ("Comp Setter, régler plusieurs compos, frame rate, cadence, resize", "True Comp Duplicator, copie indépendante", "Crop Comp to Region, autocrop, recadrer la compo", "Trim Comp to contents, work area"))]
classes = (AK_CompSet, AK_OT_comps)


def register():
    for c in classes:
        bpy.utils.register_class(c)
    bpy.types.WindowManager.ak_comps = PointerProperty(type=AK_CompSet)
    bpy.types.Scene.ak_pris = BoolProperty(name="Régler cette compo", options={"SKIP_SAVE"})


def unregister():
    del bpy.types.WindowManager.ak_comps, bpy.types.Scene.ak_pris
    for c in reversed(classes):
        bpy.utils.unregister_class(c)
