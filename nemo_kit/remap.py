"""Le temps des vidéos et des suites d'images, comme dans After : le métrage suit son calque quand on le déplace, garde sa vraie vitesse
quelle que soit la cadence de la compo, et se règle : remappage temporel, image figée, étirement, lecture à l'envers."""
import bpy
from bpy.props import EnumProperty, FloatProperty
from .blending import image_node
from . import folder_time, precomp, sound, temps_lecture
from .units import T

PATH = '["ak_remap"]'
ZERO = 10000                                            # Blender borne le compteur d'images : on part de loin, tout se règle ensuite par le décalage


def source(o):
    """Le calque qui porte la vidéo : lui-même, ou l'image cachée derrière son masque"""
    if not o or not hasattr(o, "material_slots"):
        return None
    for s in o.material_slots:
        nt = s.material and s.material.node_tree
        n = nt.nodes.get("AK_cache_coord") if nt else None
        if n:
            return n.object if n.object and n.object != o else None
    n = image_node(o)
    return o if n and n.image and n.image.source in {"MOVIE", "SEQUENCE"} else None


def _clip_fps(img):
    try:
        c = bpy.data.movieclips.load(bpy.path.abspath(img.filepath))
        v = c.fps
        bpy.data.movieclips.remove(c)
        return v
    except (RuntimeError, AttributeError):
        return 0


def adopt(o, scene):
    """Note d'où part la vidéo, sa cadence et sa longueur"""
    if "ak_start" in o:
        return
    u, img = image_node(o).image_user, image_node(o).image
    own = scene.render.fps / scene.render.fps_base
    o["ak_start"], o["ak_first"] = float(u.frame_start), int(u.frame_offset) + 1
    o["ak_n"] = max(1, img.frame_duration if img.source == "MOVIE" else u.frame_duration)
    o["ak_fps"] = float((_clip_fps(img) if img.source == "MOVIE" else 0) or own)
    o["ak_stretch"] = 100.0


def wire(scene, src, node):
    """Le numéro de l'image lue dépend du temps, du départ du calque et des réglages"""
    u = node.image_user
    u.driver_remove("frame_offset")
    u.frame_start, u.frame_duration, u.use_cyclic, u.use_auto_refresh = -ZERO, 10 ** 6, False, True
    d = u.driver_add("frame_offset").driver
    d.type = "SCRIPTED"

    def var(name, ident, path, kind="OBJECT"):
        v = d.variables.new()
        v.name, v.targets[0].id_type = name, kind
        v.targets[0].id, v.targets[0].data_path = ident, path
    var("n", src, '["ak_n"]')
    var("a", src, '["ak_first"]')
    var("s", src, '["ak_fps"]')
    if "ak_remap" in src:
        var("r", src, PATH)
        at = "r*s"
    else:
        var("z", src, '["ak_start"]')
        var("e", src, '["ak_stretch"]')
        var("f", scene, "render.fps", "SCENE")
        var("b", scene, "render.fps_base", "SCENE")
        at = "(frame-z)*s*b/f*100/max(e,1)"
        k = temps_lecture.sources(scene).get(src) if temps_lecture.used(scene) else None
        if k is not None:                               # vidéo d'un dossier remappé : elle suit le temps du dossier
            var("i", k, f'["{temps_lecture.NOW}"]')
            at = at.replace("frame", "i")
    if "ak_pas" in src:                                 # postérisation temporelle : le temps avance par paliers
        var("q", src, '["ak_pas"]')
        now_ = "i" if "(i-z)" in at else "frame"
        at = at.replace(f"({now_}-z)", f"(floor(({now_}-{scene.frame_start})/max(q,1)+.001)*max(q,1)+{scene.frame_start}-z)")
    d.expression = f"a+min(max(floor({at}+.001),0),n-1)-frame-{ZERO + 1}"


def own(o):
    """Un calque dupliqué ou scindé partage la vidéo de l'autre ; pour lire un autre moment, il lui faut la sienne"""
    for s in o.material_slots:
        if s.material and s.material.node_tree and any(n.type == "TEX_IMAGE" and n.image and not n.name.startswith("AK_cache") for n in s.material.node_tree.nodes):
            if s.material.users > 1:
                s.material = s.material.copy()
            n = next(n for n in s.material.node_tree.nodes if n.type == "TEX_IMAGE" and n.image and not n.name.startswith("AK_cache"))
            if any(m != s.material and m.node_tree and any(x.type == "TEX_IMAGE" and x.image == n.image and not x.name.startswith("AK_cache") for x in m.node_tree.nodes) for m in bpy.data.materials if m.users):
                n.image = n.image.copy()
            return


def bind(o, scene=None):
    """Branche la vidéo du calque, et ses copies dans les masques"""
    scene = scene or bpy.context.scene
    adopt(o, scene)
    o.update_tag()                                      # un calque caché derrière son masque ne serait pas relu
    own(o)
    wire(scene, o, image_node(o))
    main = image_node(o)
    for n in [n for n in main.id_data.nodes if n.name.startswith("AK_fx_cache_soi")]:      # un effet qui relit la vidéo, au même moment
        n.image = main.image
        wire(scene, o, n)
    from . import fx_shift
    fx_shift.wire(o, scene, main)
    for m in bpy.data.materials:
        nt = m.node_tree
        c, t = (nt.nodes.get("AK_cache_coord"), nt.nodes.get("AK_cache_image")) if nt else (None, None)
        if c and t and c.object == o:
            t.image = image_node(o).image
            wire(scene, o, t)


def length(o, scene):
    """Durée de la vidéo, en images de la compo"""
    return max(1, round(o["ak_n"] / o["ak_fps"] * scene.render.fps / scene.render.fps_base * o.get("ak_stretch", 100) / 100))


def film(o):
    """Ce qui défile dans ce calque : sa vidéo, ou son son"""
    return source(o) or (o if sound.pure(o) else None)


def shift(objs, delta):
    """Un calque se déplace avec ses clés : sa vidéo et son son le suivent"""
    for s in {film(o) for o in objs} - {None}:
        place(s, (s["ak_start"] if "ak_start" in s else image_node(s).image_user.frame_start) + delta)


def place(s, start):
    """Fait démarrer la vidéo à cette image"""
    if sound.pure(s):
        s["ak_start"] = float(start)
        return
    if "ak_start" not in s or image_node(s).id_data.animation_data is None or next(m for m in s.material_slots if m.material and m.material.node_tree == image_node(s).id_data).material.users > 1:
        bind(s)
    s["ak_start"] = float(start)
    s.update_tag()


def fit(o, scene):
    """La barre d'une vidéo importée va de sa première à sa dernière image"""
    t = T()
    if t:
        t.give_span(o, scene)
        a = round(o["ak_start"])
        t.set_span(o, a, a + length(o, scene) - 1)


def now(o, scene, f=None):
    """Temps lu dans la vidéo à l'image f, en secondes"""
    f = temps_lecture.clock(scene, scene.frame_current)(o) if f is None else f
    if "ak_remap" in o:
        fc = next(iter(T().curves_for(o, PATH)), None) if T() else None
        return fc.evaluate(f) if fc else o["ak_remap"]
    v = (f - o["ak_start"]) * scene.render.fps_base / scene.render.fps * 100 / max(1, o.get("ak_stretch", 100))
    return max(0.0, min(v, o["ak_n"] / o["ak_fps"]))


def on(o, scene, keys=None):
    """Allume le remappage. Sans clés données : une au début, une à la fin, comme After"""
    if keys is None:
        a = round(o["ak_start"])
        keys = [(a, now(o, scene, a)), (a + length(o, scene), o["ak_n"] / o["ak_fps"])]
    o["ak_remap"] = 0.0
    o.id_properties_ui("ak_remap").update(min=0.0, soft_max=o["ak_n"] / o["ak_fps"], description="Temps lu dans la vidéo, en secondes")
    for f, v in keys:
        o["ak_remap"] = float(v)
        o.keyframe_insert(PATH, frame=f)
    for fc in T().curves_for(o, PATH) if T() else ():
        for k in fc.keyframe_points:
            k.interpolation = "LINEAR" if len(keys) > 1 else "CONSTANT"
        fc.update()
    bind(o, scene)


def off(o, scene):
    from .courbes import _drop
    if T().curves_for(o, PATH):
        _drop(o, PATH)
    if "ak_remap" in o:
        del o["ak_remap"]
    T().show(o, set(T().shown(o)) - {PATH})
    bind(o, scene)


def mirror(fcs, a, b):
    """Retourne des courbes entre les images a et b, vitesses comprises"""
    from .drawings import mine
    for fc in fcs:
        if mine(fc):
            fc.reverse(a, b)
            continue
        K = [(k.co.x, k.co.y, k.handle_left.copy(), k.handle_right.copy(), k.interpolation) for k in fc.keyframe_points]
        for k, (x, y, l, r, _i) in zip(fc.keyframe_points, K):
            k.handle_left_type = k.handle_right_type = "FREE"
            k.co = a + b - x, y
            k.handle_left, k.handle_right = (a + b - r.x, r.y), (a + b - l.x, l.y)
        for i, k in enumerate(fc.keyframe_points):      # le type de courbe tient au segment qui suit la clé
            k.interpolation = K[i - 1][4] if i else K[-1][4]
        fc.keyframe_points.sort()
        fc.update()


def scale(fcs, a, k):
    for fc in fcs:
        for p in fc.keyframe_points:
            x, l, r = p.co.x, p.handle_left.x, p.handle_right.x
            n = round(a + (x - a) * k)
            p.co.x, p.handle_left.x, p.handle_right.x = n, n + (l - x) * k, n + (r - x) * k
        fc.update()


def quiet(op, scene, objs):
    """Prévient quand un son se tait : Blender ne sait pas le ralentir ni le retourner ici"""
    inn = {x for o in objs for c in [precomp.folder(o, scene)] if c for x in c.all_objects}
    if sound.hushed(scene, {*objs, *inn}):
        op.report({"INFO"}, "Le son est coupé là où la vitesse n'est plus normale")


def spans(objs, scene):
    """Calques à étirer → image qui ne bouge pas. Un dossier s'étire par son temps, sans toucher à ce qu'il contient"""
    return {x: T().span_of(o, scene)[0] for o in objs for x in (o, source(o)) if x}


def stretch(context, objs, k):
    """Étire les calques, leurs clés et leur vidéo ; k = 2 : deux fois plus long → ce qui a été étiré"""
    t, sc = T(), context.scene
    for o in objs:
        if precomp.folder(o, sc) and "ak_remap" not in o:
            folder_time.on(o, sc)
    todo = spans(objs, sc)
    old = {o: t.span_of(o, sc) for o in todo}
    for o, z in todo.items():
        a, b = old[o]
        if source(o) == o:
            adopt(o, sc)
            o["ak_start"], o["ak_stretch"] = z + (o["ak_start"] - z) * k, o["ak_stretch"] * k
            bind(o, sc)
        elif sound.pure(o):
            o["ak_start"] = z + (o["ak_start"] - z) * k
        else:
            o["ak_etire"] = float(o.get("ak_etire", 100)) * k      # total affiché dans la colonne Étirement
        whole = precomp.is_ctl(o)
        scale([c for c in t.curves_for(o) if not (whole and c.data_path == PATH)], z, k)
        if whole:
            folder_time.stretch(o, z, k)
        if not whole or o.ak_duree:
            t.give_span(o, sc)
            n = round(z + (a - z) * k)
            t.set_span(o, n, n + (b - a if sound.pure(o) else max(1, round((b - a + 1) * k)) - 1))
    folder_time.sync(sc)
    t.refresh_visibility(sc)
    sc.frame_set(sc.frame_current)
    t.redraw()
    return todo


DO = [("REMAP", "Activer le remappage temporel", "Animer le temps lu dans la vidéo ou dans le dossier, avec des clés (Cmd+Alt+T)"), ("REVERSE", "Inverser le calque dans le temps", "Lire à l'envers : la vidéo ou le dossier, et les clés du calque (Cmd+Alt+R)"),
      ("FREEZE", "Figer l'image", "Garder l'image affichée pendant toute la durée du calque ou du dossier")]


class AK_OT_time(bpy.types.Operator):
    "Temps du calque"
    bl_idname = "nemo_kit.time"
    bl_label = "Temps du calque"
    bl_options = {"REGISTER", "UNDO"}
    do: EnumProperty(items=DO)

    @classmethod
    def description(cls, context, p):
        return p.bl_rna.properties["do"].enum_items[p.do].description

    @classmethod
    def poll(cls, context):
        return bool(T()) and context.mode == "OBJECT" and bool(context.selected_objects)

    def execute(self, context):
        t, sc = T(), context.scene
        L = [o for o in context.selected_objects if not o.hide_select]
        homes = [k for k in L if precomp.folder(k, sc)]   # un dossier se remappe en entier, sans toucher à ce qu'il contient
        films = list(dict.fromkeys(s for s in map(source, L) if s))
        for o in films:
            adopt(o, sc)
        if self.do != "REVERSE" and not films and not homes:
            self.report({"WARNING"}, "Sélectionner une vidéo, une suite d'images ou un dossier")
            return {"CANCELLED"}
        stop = False
        if self.do == "REMAP":
            stop = all("ak_remap" in o and ("ak_cp" not in o or PATH in t.shown(o)) for o in films + homes)     # une compo posée a toujours son temps : on montre ou on cache son réglage
            for o in films:
                off(o, sc) if stop else "ak_remap" in o or on(o, sc)
            for k in homes:
                folder_time.off(k, sc) if stop else "ak_remap" in k or folder_time.on(k, sc)
        elif self.do == "FREEZE":
            for o in films:
                v = now(o, sc)
                if "ak_remap" in o:
                    off(o, sc)
                on(o, sc, [(sc.frame_current, v)])
            for k in homes:
                f = temps_lecture.clock(sc, sc.frame_current)(k)
                folder_time.freeze(k, sc, f)
        else:
            for o in dict.fromkeys(L + films):
                a, b = t.span_of(o, sc)
                if o in films and "ak_remap" not in o:
                    c = round(o["ak_start"])            # la barre peut dépasser la vidéo : on ne retourne que ce qui se lit
                    on(o, sc, [(a, now(o, sc, a)), (min(b, c + length(o, sc)), now(o, sc, min(b, c + length(o, sc))))])
                if o in homes and "ak_remap" not in o:
                    folder_time.on(o, sc)
                mirror(t.curves_for(o), a, b)
            folder_time.sync(sc)
        if self.do != "REVERSE":
            for o in films + homes:
                if "ak_remap" in o and not stop:
                    t.show(o, set(t.shown(o)) | {PATH})
        sc.frame_set(sc.frame_current)
        quiet(self, sc, L + films)
        t.redraw()
        return {"FINISHED"}


class AK_OT_stretch(bpy.types.Operator):
    "Étirer ou resserrer le calque dans le temps : sa vidéo, sa barre et ses clés, à partir de son point d'entrée"
    bl_idname = "nemo_kit.stretch"
    bl_label = "Étirement temporel"
    bl_options = {"REGISTER", "UNDO"}
    k: FloatProperty(name="Durée", description="200 % : deux fois plus long, donc deux fois plus lent", default=100, min=1, soft_max=1000, subtype="PERCENTAGE", precision=1)

    @classmethod
    def poll(cls, context):
        return bool(T()) and bool(context.selected_objects)

    def invoke(self, context, event):
        return context.window_manager.invoke_props_dialog(self, width=260, confirm_text="OK")

    def draw(self, context):
        a, b = T().span_of(context.object or context.selected_objects[0], context.scene)
        self.layout.prop(self, "k")
        self.layout.label(text=f"Durée : {b - a + 1} images → {max(1, round((b - a + 1) * self.k / 100))} images")

    def execute(self, context):
        quiet(self, context.scene, stretch(context, [o for o in context.selected_objects if not o.hide_select], self.k / 100))
        return {"FINISHED"}


class AK_MT_remap(bpy.types.Menu):
    "Remappage temporel, inversion, étirement et image figée, pour une vidéo ou un dossier"
    bl_idname = "AK_MT_remap"
    bl_label = "Temps"

    def draw(self, context):
        menu(self, context)


def menu(self, context):
    l = self.layout
    l.operator_context = "INVOKE_DEFAULT"
    o = context.object
    for k, n, _d in DO:
        l.operator("nemo_kit.time", text="Couper le remappage temporel" if k == "REMAP" and o and "ak_remap" in o else n).do = k
    l.operator("nemo_kit.stretch", text="Étirement temporel…")


classes = (AK_OT_time, AK_OT_stretch, AK_MT_remap)


def register():
    for c in classes:
        bpy.utils.register_class(c)


def unregister():
    for c in reversed(classes):
        bpy.utils.unregister_class(c)
