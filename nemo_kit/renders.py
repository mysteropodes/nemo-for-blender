"""La file d'attente de rendu : plusieurs compos, plusieurs formats, rendus l'un après l'autre. Chaque compo garde ses éléments dans le projet."""
import json
import os
import struct
import time
import bpy
from bpy.props import BoolProperty, CollectionProperty, EnumProperty, IntProperty, StringProperty
from . import avant_rendu, export, export_images, finesse, fusion, machine, prores_couleurs, profondeur, rendu_2d, retard, legeres
from .export import KINDS, SPANS, configure
from .reperes import in_comp
from .viewer import before_render

STATES = {"WAIT": ("En attente", "TIME"), "RUN": ("En cours", "RENDER_ANIMATION"), "DONE": ("Terminé", "CHECKMARK"), "STOP": ("Arrêté", "CANCEL"), "FAIL": ("Échec", "ERROR"), "NEXT": ("À suivre", "TIME")}
_last = {"state": ""}                                   # comment s'est fini le dernier rendu
KEPT, _held = "ak_rendu", set()                         # sur la compo : ses réglages pendant qu'un rendu les change ; les compos dont le rendu est en cours
FOND, VOLET = [], []                                    # rempli par rendu_fond_ui : le rendu dans un second Blender, et ce qu'il montre dans la file
_now = {}                                               # le rendu en cours : compo, numéro, réglages à remettre


class AK_Render(export.Options, bpy.types.PropertyGroup):
    path: StringProperty(name="Sortie", subtype="FILE_PATH")
    kind: EnumProperty(name="Format", items=KINDS)
    span: EnumProperty(name="Durée", items=SPANS)
    on: BoolProperty(name="À rendre", default=True)
    state: StringProperty(default="WAIT")
    took: IntProperty()


def every():
    return [(s, i, q) for s in bpy.data.scenes for i, q in enumerate(s.ak_rendus)]


def free(path, kind, taken=(), opt=None):
    """Un nom libre : la file n'écrase jamais un fichier"""
    a, e = export.stem(bpy.path.abspath(path)), export.ending(kind, opt)
    p, k = a, 2
    busy = lambda p: p + e in taken or os.path.exists(p + e) or not e and any(f.startswith(os.path.basename(p) + "_") for f in (os.listdir(os.path.dirname(p)) if os.path.isdir(os.path.dirname(p)) else ()))
    while busy(p):
        p, k = f"{a} {k}", k + 1
    return p + e


def add(s, path="", kind="MP4", span="COMP"):
    if not path:
        d = os.path.dirname(bpy.data.filepath) or machine.desktop()
        last = next((q.path for q in reversed(s.ak_rendus) if q.path), "")
        path = os.path.join(os.path.dirname(last) or d, bpy.path.clean_name(s.name))
    path = free(path, kind, {q.path for _s, _i, q in every() if q.state == "WAIT"})
    q = s.ak_rendus.add()
    q.path, q.kind, q.span = path, kind, span
    like(s, q)
    return q


def like(s, q):
    """Un nouvel élément reprend les choix du précédent, comme After"""
    last = s.ak_rendus[-2] if len(s.ak_rendus) > 1 else None
    for k in export.Options.__annotations__ if last else ():
        setattr(q, k, getattr(last, k))


def span(s, q):
    a, b = s.frame_start, s.frame_end
    if q.span == "WORK" and s.use_preview_range:
        a, b = max(a, s.frame_preview_start), min(b, s.frame_preview_end)
    return a, b


# ---------------------------------------------------------------- un rendu après l'autre
SAVED = ("filepath", "film_transparent", "use_file_extension")
IMAGE = ("media_type", "file_format", "color_mode", "color_depth", *export_images.GARDE)
FILM = ("format", "codec", "audio_codec", "audio_bitrate", "ffmpeg_prores_profile", "constant_rate_factor", "video_bitrate", "minrate", "maxrate", "buffersize")


def _of(k):
    """La compo du rendu en cours, même renommée entre-temps"""
    return next((s for s in bpy.data.scenes if s.session_uid == _now.get(k)), None)


def busy():
    """Un rendu du kit, ou de Blender lui-même : il n'en fait qu'un à la fois"""
    return bool(_now) or bpy.app.is_job_running("RENDER")


def _keep(s):
    r = s.render
    return {"render": [(k, getattr(r, k)) for k in SAVED], "image": [(k, getattr(r.image_settings, k)) for k in IMAGE], "ffmpeg": [(k, getattr(r.ffmpeg, k)) for k in FILM],
            "scene": [("frame_start", s.frame_start), ("frame_end", s.frame_end), ("frame_current", s.frame_current)], "eevee": [(k, getattr(s.eevee, k)) for k in ("use_shadows", "taa_render_samples")]}


def hold(s, d):
    """Un rendu change les réglages de la compo : les siens restent notés dans le projet, qui les retrouve s'il est enregistré ou annulé pendant ce temps"""
    s[KEPT] = json.dumps(d)
    _held.add(s.session_uid)


def restore():
    """Aucun rendu en cours pour cette compo, et des réglages de rendu y sont restés : elle reprend les siens"""
    for s in bpy.data.scenes:
        if s.session_uid not in _held:
            export.regrow(s)
            if KEPT in s:
                _back(s, json.loads(s[KEPT]))


def _back(s, d):
    s.pop(KEPT, None)
    _held.discard(s.session_uid)
    r = s.render
    for x, k in ((r.image_settings, "image"), (r.ffmpeg, "ffmpeg"), (r, "render"), (s, "scene"), (s.eevee, "eevee")):
        for n, v in d.get(k, ()):                       # un projet enregistré pendant un rendu, avant la 0.8.8, n'a pas le dernier
            try:
                setattr(x, n, v)
            except TypeError:                           # ce réglage n'existe pas dans ce format
                pass


def begin():
    if bpy.app.is_job_running("RENDER"):                # lancé à la main entre deux éléments de la file : elle attend son tour
        bpy.app.timers.register(begin, first_interval=1)
        return
    q = next(((s, i, q) for s, i, q in every() if q.on and q.state == "WAIT"), None)
    if q is None:
        finish()
        return
    s, i, q = q
    w = bpy.context.window_manager.windows[0]
    if w.scene != s:
        w.scene = s
    _now.update(scene=s.session_uid, i=i, t=time.time(), keep=_keep(s), seen=False)

    def out():
        q.path = free(q.path, q.kind, (), q)
        os.makedirs(os.path.dirname(q.path), exist_ok=True)
        q.state = "RUN"
        return export.stem(q.path) if q.kind != "PNG" else q.path
    _ready(s, w, q, out)


def _ready(s, w, q, out):
    """La compo prend les réglages du rendu, puis il part. Un dossier où l'on ne peut pas écrire est un rendu raté : la compo reprend les siens"""
    a, b = span(s, q)
    hold(s, _now["keep"])
    try:
        path = out()
        configure(s, q.kind, path, q)
        s.frame_start, s.frame_end = a, b
        before_render(s)
        finesse.regle(s, export.pick(q, "finesse"))
        profondeur.regle(s, export.pick(q, "finesse"))
        export.shrink(s, q)
    except (OSError, RuntimeError) as e:
        print("Nemo Kit, rendu :", e)
        done("FAIL")
        return
    _start(s, w, q, path)


def _film(s, q):
    if not rendu_2d.fait(s, q.kind, *(export.pick(q, k) for k in ("moteur", "image", "size"))):
        bpy.ops.render.render(animation=True, scene=s.name)


def _start(s, w, q, out):
    try:
        if q.kind == "SOUND":
            if not export.audible(s):
                raise RuntimeError("aucun son dans cette compo")
            with bpy.context.temp_override(window=w):
                export.mix(s, out, q)
            done("DONE")
        elif bpy.app.background:
            _now.get("par", _film)(s, q)
            done("DONE")
        else:
            avant_rendu.accorde(s)
            fusion.arm(s)                               # ici plutôt que dans le fil du rendu
            retard.pose()
            legeres.vraies()
            with bpy.context.temp_override(window=w):
                if "CANCELLED" in bpy.ops.render.render("INVOKE_DEFAULT", animation=True, scene=s.name):
                    raise RuntimeError("Blender ne l'a pas lancé")
    except RuntimeError as e:
        print("Nemo Kit, rendu :", e)
        retard.leve()
        done("FAIL")


def a_part():
    """Le rendu dans un second Blender, si l'utilisateur le veut ainsi ; sinon None"""
    return FOND[0] if FOND and FOND[0].voulu() else None


def pris():
    return FOND[0].pris() if FOND else set()


def once(context, q, path, par=_film):
    """L'export direct : comme un élément de la file, sans y entrer. Les réglages de la compo reviennent à la fin. par : ce qui écrit les images, sans fenêtre (rendu_partage_fils.py)"""
    if busy():
        return False
    _last["state"] = ""
    s, w = context.scene, context.window_manager.windows[0] if bpy.app.background else context.window
    _now.update(scene=s.session_uid, once=True, par=par, t=time.time(), keep=_keep(s), seen=False)
    _ready(s, w, q, lambda: path)
    return _last["state"] != "FAIL" if not _now else True


def done(state):
    _last["state"] = state
    s = _of("scene")
    if s is not None:
        if state == "DONE" and s.render.image_settings.file_format == "FFMPEG" and s.render.ffmpeg.codec == "PRORES":
            try:
                prores_couleurs.annonce(bpy.path.abspath(s.render.filepath))
            except (OSError, ValueError, struct.error) as e:                # le film est bon sans cela
                print("Nemo Kit, couleurs du ProRes :", e)
        export.regrow(s)
    if _now.get("once"):
        if s is not None:
            _back(s, _now["keep"])
        _now.clear()
        _redraw()
        return
    if s is None or _now["i"] >= len(s.ak_rendus):
        finish()
        return
    q = s.ak_rendus[_now["i"]]
    q.state, q.took = state, round(time.time() - _now["t"])
    _back(s, _now["keep"])
    _now.pop("scene")
    if state == "STOP" or _now.get("halt"):
        finish()
    elif bpy.app.background:
        begin()
    else:
        bpy.app.timers.register(begin, first_interval=.5)


def finish():
    w = bpy.context.window_manager.windows[0]
    s = _of("home")
    if s and w.scene != s:
        w.scene = s
    if "view" in _now:
        bpy.context.preferences.view.render_display_type = _now["view"]
    _now.clear()
    _redraw()


def _redraw():
    for w in bpy.context.window_manager.windows:
        for a in w.screen.areas:
            if a.type == "NLA_EDITOR":
                a.tag_redraw()


@bpy.app.handlers.persistent
def _end(scene, *_a):
    _soon("DONE", scene)


@bpy.app.handlers.persistent
def _cancel(scene, *_a):
    _soon("STOP", scene)


def _soon(state, scene):
    if _now.get("scene") == scene.session_uid and not bpy.app.background and not _now.get("seen"):
        _now["seen"] = True                             # hors du fil du rendu
        bpy.app.timers.register(lambda: done(state), first_interval=.3)


def run(context):
    if a_part():
        return a_part().file(context)
    if busy() or not any(q.on and q.state == "WAIT" for _s, _i, q in every()):
        return False
    v = context.preferences.view
    _now.update(home=context.window_manager.windows[0].scene.session_uid, view=v.render_display_type)
    v.render_display_type = "NONE"                      # pas de fenêtre qui s'ouvre à chaque rendu : l'avancement est en bas de l'écran
    begin()
    return True


def script(pairs):
    """La file de rendu demandée par un script d'After : [(compo, fichier ou None)]"""
    for s, f in pairs:
        e = os.path.splitext(f or "")[1].lower()
        q = add(s, f or "", "PRORES" if e in {".mov", ".avi"} else "PNG" if e in {*export_images.FINS, ".psd"} else "WEBM" if e == ".webm" else "SOUND" if e in {".wav", ".aif", ".mp3", ".aac"} else "MP4", "WORK")
        if e in {".mp3", ".aac"}:
            q.codec = e[1:].upper()
        elif q.kind == "PNG":
            q.image = export_images.d_apres(e)
    return run(bpy.context)


class AK_OT_queue(bpy.types.Operator):
    "File d'attente de rendu"
    bl_idname = "nemo_kit.queue"
    bl_label = "File d'attente de rendu"
    do: EnumProperty(items=[("ADD", "Ajouter la compo", "Ajouter cette compo à la file de rendu"), ("RUN", "Lancer le rendu", "Rendre tout ce qui est coché, dans l'ordre"), ("STOP", "Arrêter", "Finir le rendu en cours puis s'arrêter ; Échap l'arrête tout de suite"),
                            ("REMOVE", "Retirer", "Retirer de la file ; le fichier rendu reste"), ("AGAIN", "Remettre en attente", "Rendre à nouveau, dans un nouveau fichier"), ("CLEAN", "Retirer les terminés", "Les fichiers rendus restent"),
                            ("OPEN", "Montrer le fichier", "Ouvrir le dossier du rendu"), ("SHOW", "Afficher la file", "")])
    scene: StringProperty()
    i: IntProperty()

    @classmethod
    def description(cls, context, p):
        q = p.bl_rna.properties["do"].enum_items[p.do]
        return q.description or q.name

    def execute(self, context):
        from . import panes
        s = bpy.data.scenes.get(self.scene) or context.scene
        q = s.ak_rendus[self.i] if self.i < len(s.ak_rendus) else None
        if self.do in {"ADD", "SHOW"}:
            if self.do == "ADD" and in_comp(context.scene):
                add(context.scene)
            panes.show(context, "Rendu", "R")
        elif self.do == "RUN":
            if not run(context):
                self.report({"INFO"}, "Un rendu est déjà en cours" if busy() else "Le rendu n'a pas pu se faire" if any(q.on and q.state == "WAIT" for _s, _i, q in every()) else "Rien en attente dans la file")
        elif self.do == "STOP":
            _now["halt"] = True
        elif self.do == "CLEAN":
            for s in bpy.data.scenes:
                for i in reversed(range(len(s.ak_rendus))):
                    if s.ak_rendus[i].state == "DONE":
                        s.ak_rendus.remove(i)
                        if _now.get("scene") == s.session_uid and i < _now["i"]:        # celui qui se rend a remonté
                            _now["i"] -= 1
        elif q is None or q.state in {"RUN", "NEXT"}:
            return {"CANCELLED"}
        elif self.do == "REMOVE":
            if _now.get("scene") == s.session_uid and self.i < _now["i"]:
                _now["i"] -= 1
            s.ak_rendus.remove(self.i)
        elif self.do == "AGAIN":
            q.state = "WAIT"
        elif self.do == "OPEN":
            bpy.ops.wm.path_open(filepath=os.path.dirname(bpy.path.abspath(q.path)))
        _redraw()
        return {"FINISHED"}


class AK_PT_queue(bpy.types.Panel):
    bl_space_type, bl_region_type, bl_category = "NLA_EDITOR", "UI", "Rendu"
    bl_label = "File d'attente de rendu"

    @classmethod
    def poll(cls, context):
        from . import docking
        return in_comp(context.scene) and docking.here(cls, context)

    def draw(self, context):
        l, L = self.layout, every()
        r = l.row(align=True)
        r.operator("nemo_kit.queue", text="Ajouter la compo", icon="ADD").do = "ADD"
        if any(q.state == "DONE" for _s, _i, q in L):
            r.operator("nemo_kit.queue", text="", icon="TRASH").do = "CLEAN"
        for f in VOLET:                                 # ce qui se rend à part, puis le choix de rendre à part
            f(l)
        for s, i, q in L:
            b = l.box().column(align=True)
            r = b.row(align=True)
            r.prop(q, "on", text="")
            r.label(text=s.name)
            word, icon = STATES.get(q.state, STATES["WAIT"])

            def op(do, icon):
                o = r.operator("nemo_kit.queue", text="", icon=icon, emboss=False)
                o.do, o.scene, o.i = do, s.name, i
            if q.state == "DONE":
                op("OPEN", "FILE_FOLDER")
            if q.state in {"DONE", "STOP", "FAIL"}:
                op("AGAIN", "FILE_REFRESH")
            if q.state not in {"RUN", "NEXT"}:
                op("REMOVE", "X")
            took = f", {q.took // 60} min {q.took % 60:02d}" if q.took >= 60 else f", {q.took} s"
            b.label(text=word + took * (q.state == "DONE"), icon=icon)
            c = b.column(align=True)
            c.enabled = q.state not in {"RUN", "NEXT"}
            if q.state != "DONE":
                r = c.row(align=True)
                r.prop(q, "kind", text="")
                r.prop(q, "span", text="")
                export.draw(c, q, s, False)
            c.prop(q, "path", text="")
        if _now and not _now.get("once"):
            r = l.row()
            r.scale_y = 1.3
            r.enabled = not _now.get("halt")
            r.operator("nemo_kit.queue", text="S'arrête après ce rendu" if _now.get("halt") else "Arrêter", icon="CANCEL").do = "STOP"
        elif L:
            r = l.row()
            r.scale_y, r.enabled = 1.3, any(q.on and q.state == "WAIT" for _s, _i, q in L)
            r.operator("nemo_kit.queue", text="Lancer le rendu", icon="RENDER_ANIMATION").do = "RUN"


class AK_OT_render(bpy.types.Operator):
    "Rend l'image ou l'animation avec les modes de fusion"
    bl_idname = "nemo_kit.render_now"
    bl_label = "Rendu"
    animation: BoolProperty()

    @classmethod
    def poll(cls, context):
        return in_comp(context.scene) and not bpy.app.is_job_running("RENDER")

    def execute(self, context):
        avant_rendu.accorde(context.scene)
        fusion.arm(context.scene)
        retard.pose()
        legeres.vraies()
        bpy.ops.render.render("INVOKE_DEFAULT", animation=self.animation, use_viewport=not self.animation)
        return {"FINISHED"}


@bpy.app.handlers.persistent
def _loaded(*_a):
    _now.clear()
    _held.clear()
    _last["state"] = ""                                 # le rendu en cours est parti avec l'autre projet
    restore()
    for _s, _i, q in every():
        if q.state in {"RUN", "NEXT"}:                  # projet enregistré pendant un rendu
            q.state = "WAIT"


@bpy.app.handlers.persistent
def _undone(*_a):
    restore()                                           # l'étape retrouvée date peut-être du milieu d'un rendu


classes = (AK_Render, AK_OT_queue, AK_OT_render, AK_PT_queue)
HOOKS = (("render_complete", _end), ("render_cancel", _cancel), ("load_post", _loaded), ("undo_post", _undone), ("redo_post", _undone))


def register():
    for c in classes:
        bpy.utils.register_class(c)
    bpy.types.Scene.ak_rendus = CollectionProperty(type=AK_Render)
    for h, f in HOOKS:
        getattr(bpy.app.handlers, h).append(f)


def unregister():
    for h, f in HOOKS:
        q = getattr(bpy.app.handlers, h)
        if f in q:
            q.remove(f)
    del bpy.types.Scene.ak_rendus
    for c in reversed(classes):
        bpy.utils.unregister_class(c)
