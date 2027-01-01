"""Le temps des vidéos et des suites d'images, comme dans After : le métrage suit son calque quand on le déplace, garde sa vraie vitesse
quelle que soit la cadence de la compo, et se règle : remappage temporel, image figée, étirement, lecture à l'envers."""
import bpy
from bpy.props import EnumProperty, FloatProperty
from . import dossier, folder_time, hors_saisie, marques_calque, modele3d_temps, physique_notes, sound, temps_lecture
from .fx_noeuds import image_node
from .reperes import T
from .temps_video import PATH, adopt, now, source, whole
from .video_branche import bind


def length(o, scene):
    """Durée de la vidéo, en images de la compo"""
    return max(1, round(whole(o) * scene.render.fps / scene.render.fps_base * o.get("ak_stretch", 100) / 100))


def film(o):
    """Ce qui défile dans ce calque : sa vidéo, ou son son"""
    return source(o) or (o if sound.pure(o) else None)


def shift(objs, delta):
    """Un calque se déplace avec ses clés : sa vidéo, son son et ses marqueurs le suivent"""
    objs = list(objs)
    marques_calque.shift(objs, delta)
    modele3d_temps.decale(objs, delta)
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


def on(o, scene, keys=None):
    """Allume le remappage. Sans clés données : une au début, une à la fin, comme After"""
    if keys is None:
        a = round(o["ak_start"])
        keys = [(a, now(o, scene, a)), (a + length(o, scene), whole(o))]
    o["ak_remap"] = 0.0
    o.id_properties_ui("ak_remap").update(min=0.0, soft_max=whole(o), description="Temps lu dans la vidéo, en secondes")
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
    inn = {x for o in objs for c in [dossier.folder(o, scene)] if c for x in c.all_objects}
    if sound.hushed(scene, {*objs, *inn}):
        op.report({"INFO"}, "Le son est coupé là où la vitesse n'est plus normale")


def spans(objs, scene):
    """Calques à étirer → image qui ne bouge pas. Un dossier s'étire par son temps, sans toucher à ce qu'il contient"""
    return {x: T().span_of(o, scene)[0] for o in objs for x in (o, source(o)) if x}


def stretch(context, objs, k):
    """Étire les calques, leurs clés et leur vidéo ; k = 2 : deux fois plus long → ce qui a été étiré"""
    t, sc = T(), context.scene
    for o in objs:
        if dossier.folder(o, sc) and "ak_remap" not in o:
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
        whole = dossier.is_ctl(o)
        marques_calque.remap(o, lambda f: z + (f - z) * k)
        physique_notes.revise(o, (lambda f: round(z + (f - z) * k), k))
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


@hors_saisie.finit()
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
        return bool(T()) and hors_saisie.libre(context) and bool(context.selected_objects)

    def execute(self, context):
        t, sc = T(), context.scene
        L = [o for o in context.selected_objects if not o.hide_select]
        homes = [k for k in L if dossier.folder(k, sc)]   # un dossier se remappe en entier, sans toucher à ce qu'il contient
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
                    on(o, sc, [(max(a, c), now(o, sc, max(a, c))), (min(b, c + length(o, sc)), now(o, sc, min(b, c + length(o, sc))))])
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
    l.operator("nemo_kit.ralenti", text="Ralenti fluide…")
    l.operator("nemo_kit.ralenti", text="Flou de mouvement d'une vidéo…").flou = 180


classes = (AK_OT_time, AK_OT_stretch, AK_MT_remap)


def register():
    for c in classes:
        bpy.utils.register_class(c)


def unregister():
    for c in reversed(classes):
        bpy.utils.unregister_class(c)
