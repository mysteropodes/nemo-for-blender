"""Flou de mouvement calque par calque, comme dans After : un interrupteur sur la compo, un sur chaque calque.
Blender floute tout ou rien. Un calque sans flou reçoit donc, sur ses courbes, deux modificateurs qui arrondissent le temps à l'image entière :
il ne bouge plus pendant l'ouverture de l'obturateur. Ils restent éteints pendant qu'on travaille et ne s'allument que pour le rendu et dans le fichier enregistré, qu'un Blender sans le kit rendra seul."""
import math
import bpy
from bpy.props import BoolProperty, FloatProperty
from . import parents_lus
from .reperes import T, in_comp

NET, STEPS = "AK net", 16
GP = "Dessin entier"                                    # sans « AK » : fx_geo refait tous ceux qui commencent ainsi
_shot = []                                              # l'image en cours de rendu


def whole(s):
    """L'image entière à montrer. Pendant l'ouverture de l'obturateur, Blender passe un peu avant et un peu après celle qu'il rend"""
    return _shot[0] if _shot else math.floor(s.frame_current_final + .5)


def hour(s, o):
    """L'instant où lire un calque : tel quel s'il est flou, à l'image entière sinon"""
    return s.frame_current_final if o.ak_flou or not s.render.use_motion_blur else whole(s)


def frozen(s):
    """Les calques à garder nets. Un parent, un dossier ou une caméra reste mobile si un calque flou en dépend"""
    free, cams = set(), False
    for o in s.objects:
        if o.ak_flou:
            cams = True
            free.update(q.name for q in parents_lus.line(o))
    return [o for o in s.objects if o.name not in free and not (cams and o.type == "CAMERA")]


def _pair(c, on):
    """Deux paliers d'une image : le premier descend à la demi-image, le second remonte à l'image entière"""
    mine = [m for m in c.modifiers if m.name.startswith(NET)]
    if not on or mine and list(c.modifiers)[-len(mine):] != mine or len(mine) == 1:
        for m in mine:
            c.modifiers.remove(m)
        mine = []
    if on and not mine:
        for start in (100000.0, -1000.5):               # Blender les applique du dernier au premier
            m = c.modifiers.new("STEPPED")
            m.name, m.frame_step, m.frame_offset, m.mute = NET, 1.0, start, True
        return True


def settle(s):
    from . import courbes
    r = s.render
    if not r.use_motion_blur:
        if s.get("ak_net"):
            for o in s.objects:
                for c in courbes.lanes(o):
                    _pair(c, False)
            del s["ak_net"]
        return
    if not s.get("ak_flou_pas"):                        # une seule étape, le réglage de Blender : aucun flou sur nos calques
        s["ak_flou_pas"] = 1
        s.eevee.motion_blur_steps = max(STEPS, s.eevee.motion_blur_steps)
    s["ak_net"] = 1
    hold = {o.name for o in frozen(s)}
    for o in s.objects:
        for c in courbes.lanes(o):
            _pair(c, o.name in hold or c.data_path == '["ak_texte_n"]')          # le numéro d'un texte ne vaut rien entre deux images, même flou


def _drawing(o, on):
    """Un dessin ne change qu'à l'image entière : sans quoi l'image de la clé montre l'ancien et le nouveau à moitié"""
    from . import fx_turn, temps_lecture
    m = o.modifiers.get(GP)
    on = on and temps_lecture.GP not in o.modifiers and fx_turn.NAME not in o.modifiers and not o.library and any(len(l.frames) > 1 for l in o.data.layers)
    if on and m is None:
        m = o.modifiers.new(GP, "GREASE_PENCIL_TIME")
        m.mode, m.show_expanded = "FIX", False
        o.modifiers.move(len(o.modifiers) - 1, 0)
        d = m.driver_add("offset").driver
        d.type, d.expression = "SCRIPTED", "floor(frame+.5)"
    elif m and not on:
        o.driver_remove(f'modifiers["{GP}"].offset')
        o.modifiers.remove(m)


def arm(s, on):
    """Juste avant et juste après le rendu ou l'enregistrement"""
    from . import courbes
    for o in s.objects:
        if o.type == "GREASEPENCIL":
            _drawing(o, on and s.render.use_motion_blur)
    if s.get("ak_net"):
        for o in s.objects:
            for c in courbes.lanes(o):
                for m in c.modifiers:
                    if m.name.startswith(NET) and m.mute == on:
                        m.mute = not on


@bpy.app.handlers.persistent
def _before(scene, *_a):
    if T() and scene.get("ak_compo"):
        arm(scene, True)


@bpy.app.handlers.persistent
def _after(scene, *_a):
    if T() and scene.get("ak_compo"):
        arm(scene, False)


@bpy.app.handlers.persistent
def _watch(scene, *_a):
    try:
        if T() and hasattr(scene, "objects") and in_comp(scene) and not bpy.app.is_job_running("RENDER"):
            settle(scene)
    except ReferenceError:
        pass


@bpy.app.handlers.persistent
def _loaded(*_a):
    """Projet d'avant l'interrupteur par calque : ce qui était flou le reste"""
    for s in bpy.data.scenes:
        if s.get("ak_compo") and "ak_flou_vu" not in s:
            s["ak_flou_vu"] = 1
            if s.render.use_motion_blur:
                for o in s.objects:
                    o.ak_flou = True
        if s.get("ak_compo"):
            arm(s, False)                               # le fichier enregistré est prêt à rendre : ici, c'est le kit qui s'en charge


def keep(on):
    """Autour d'un enregistrement ; appelé par standalone, une fois que tous les autres ont écrit leurs courbes"""
    for s in bpy.data.scenes:
        if s.get("ak_compo") and not s.library:
            if on:
                settle(s)
            arm(s, on)


@bpy.app.handlers.persistent
def _shoot(scene, *_a):
    _shot[:] = [scene.frame_current]


@bpy.app.handlers.persistent
def _shut(*_a):
    _shot.clear()


def _angle(self):
    return self.render.motion_blur_shutter * 360


def _set_angle(self, v):
    self.render.motion_blur_shutter = v / 360


def _flick(self, context):
    s = context.scene
    if self.ak_flou and s and not s.render.use_motion_blur and "ak_flou_dit" not in s:
        s["ak_flou_dit"] = 1                            # le premier calque allumé allume aussi la compo ; ensuite on n'y touche plus
        s.render.use_motion_blur = True
    if T():
        T().redraw()


HOOKS = (("depsgraph_update_post", _watch), ("load_post", _loaded), ("render_init", _before), ("render_complete", _after), ("render_cancel", _after),
         ("render_pre", _shoot), ("render_post", _shut), ("render_complete", _shut), ("render_cancel", _shut))


def register():
    bpy.types.Object.ak_flou = BoolProperty(name="Flou de mouvement", update=_flick)
    bpy.types.Scene.ak_angle = FloatProperty(name="Angle d'obturateur", get=_angle, set=_set_angle, min=1, max=360, precision=0, step=100,
                                             description="Durée du flou : 180° floute pendant une demi-image, 360° pendant une image entière")
    for h, f in HOOKS:
        getattr(bpy.app.handlers, h).append(f)


def unregister():
    for h, f in HOOKS:
        q = getattr(bpy.app.handlers, h)
        if f in q:
            q.remove(f)
    del bpy.types.Object.ak_flou, bpy.types.Scene.ak_angle
