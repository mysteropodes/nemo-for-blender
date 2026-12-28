"""La barre sous la compo, comme dans le viewer d'After : zoom, résolution, transparence, zone cible, repères, couches, exposition, instantané.
Couches, exposition et damier ne changent que l'affichage : rien ne passe dans les rendus."""
import math
import traceback
import bpy
import gpu
from bpy.props import BoolProperty, EnumProperty, FloatProperty, StringProperty
from gpu_extras.batch import batch_for_shader
from . import apercu_lecture, blur, canvas, fx_echelle, ombres, reperes, sound, units, vues3d
from .comp import PX, comp_camera, frame, size_units
from .units import T, in_comp
from .vue_prise import adapte, grandeur, milieu, scaled

CHANNELS = (("RGB", "RVB", "v_rgb"), ("R", "Rouge", "v_r"), ("G", "Vert", "v_g"), ("B", "Bleu", "v_b"), ("A", "Alpha", "v_alpha"))
RES = (("AUTO", "Automatique"), ("1", "Pleine"), ("2", "Demi"), ("4", "Quart"), ("8", "Un huitième"))
GUIDES = (("safe", "Zones de sécurité titre et action"), ("thirds", "Tiers"), ("center", "Centre"), ("grid", "Grille"))
_shader, _handle, _shot, _take, _last, _busy, _off = None, None, None, False, None, False, {}


def _get():
    global _shader
    if _shader is None:
        i, s = gpu.types.GPUShaderCreateInfo(), gpu.types.GPUStageInterfaceInfo("ak_view_iface")
        s.smooth("VEC2", "uv")
        s.smooth("VEC2", "at")
        i.push_constant("MAT4", "ModelViewProjectionMatrix")
        i.push_constant("VEC4", "rect")
        i.push_constant("VEC4", "opt")                  # couche, gain, damier, filtre de la barre flottante (flybar.py)
        i.push_constant("FLOAT", "cell")
        i.sampler(0, "FLOAT_2D", "img")
        i.vertex_in(0, "VEC2", "pos")
        i.vertex_in(1, "VEC2", "tex")                   # sa place dans l'image, de 0 à 1
        i.vertex_out(s)
        i.fragment_out(0, "VEC4", "fragColor")
        i.vertex_source("void main(){ uv=pos; at=tex; gl_Position=ModelViewProjectionMatrix*vec4(pos,0.0,1.0); }")
        i.fragment_source("""vec3 lin(vec3 c) { return mix(c / 12.92, pow((max(c, vec3(0.0)) + 0.055) / 1.055, vec3(2.4)), step(vec3(0.04045), c)); }
            void main(){
            vec4 c = texture(img, at);
            float a = clamp(c.a, 0.0, 1.0);
            int m = int(opt.x + 0.5);
            if (m == 4) { fragColor = vec4(lin(vec3(a)), 1.0); return; }
            vec3 k = c.rgb;
            if (opt.z > 0.5) {
                vec2 q = floor((uv - rect.xy) / cell);
                k += (1.0 - a) * vec3(mod(q.x + q.y, 2.0) < 0.5 ? 0.34 : 0.22);
            }
            k = pow(pow(max(k, vec3(0.0)), vec3(2.2)) * opt.y, vec3(1.0 / 2.2));
            if (m > 0) k = vec3(m == 1 ? k.r : m == 2 ? k.g : k.b);
            int q = int(opt.w + 0.5);
            float g = dot(k, vec3(0.2126, 0.7152, 0.0722));
            if (q == 1) k = vec3(g);
            if (q == 2) k = clamp((mix(vec3(g), k, 1.1) - 0.5) * 1.6 + 0.5, 0.0, 1.0);
            if (q == 3) k *= 0.55;
            fragColor = vec4(lin(k), 1.0); }""")
        _shader = gpu.shader.create_from_info(i)
    return _shader


def percent(context, region=None, r3=None):
    f = frame(context, region, r3)
    return (f[2] - f[0]) / context.scene.render.resolution_x * 100 if f else 0.0


def window(context):
    """(aire, région, région 3D) de la vue de la compo"""
    q = reperes.voisine(context, "VIEW_3D")
    return (q["area"], q["region"], q["area"].spaces.active.region_3d) if q else (None, None, None)


def _picture(c, keep=False):
    """La compo recalculée à part, avec sa transparence : la vue ne laisse lire que sa surcouche"""
    reg, v = c.region, c.space_data
    size, r3, back = (reg.width, reg.height), v.region_3d, gpu.state.active_framebuffer_get()
    if keep or _off.get("size") != size:
        off = gpu.types.GPUOffScreen(*size, format="RGBA16F")
        if not keep:
            _off.update(size=size, off=off)
    off = off if keep else _off["off"]
    off.draw_view3d(c.scene, c.view_layer, v, reg, r3.view_matrix, r3.window_matrix, do_color_management=True, draw_background=False)
    if gpu.state.active_framebuffer_get() != back:      # le premier calcul fait perdre la vue en cours, grille et barre avec : on la redessine aussitôt
        bpy.app.timers.register(lambda a=c.area: _bar(a, "WINDOW"), first_interval=0)
    return off


def _seen(f, t, size):
    """[(point du cadre, de 0 à 1 ; place dans l'image prise, de 0 à 1)] : la partie du cadre que l'image prise montre"""
    w, h = f[2] - f[0], f[3] - f[1]
    P = [((x - f[0]) / w, (y - f[1]) / h) for x, y in (t.flat(*q) for q in ((0, 0), (size[0], 0), size, (0, size[1])))]
    for i, edge, side in ((0, 0, 1), (0, 1, -1), (1, 0, 1), (1, 1, -1)):         # rogne au cadre, côté par côté
        Q, P = P, []
        for a, b in zip(Q[-1:] + Q[:-1], Q):
            u, v = (a[i] - edge) * side, (b[i] - edge) * side
            if u * v < 0:
                P.append(tuple(p + (q - p) * u / (u - v) for p, q in zip(a, b)))
            if v >= 0:
                P.append(b)
    at = [t.screen(f[0] + x * w, f[1] + y * h) for x, y in P]
    return [(p, (x / size[0], y / size[1])) for p, (x, y) in zip(P, at)]


def _paint(tex, seen, f, opt):
    if len(seen) < 3:
        return
    sh = _get()
    b = batch_for_shader(sh, "TRI_FAN", {"pos": [(f[0] + x * (f[2] - f[0]), f[1] + y * (f[3] - f[1])) for (x, y), _t in seen], "tex": [t for _p, t in seen]})
    gpu.state.blend_set("NONE")
    sh.bind()
    sh.uniform_float("rect", f)
    sh.uniform_float("opt", opt)
    sh.uniform_float("cell", 10.0 * bpy.context.preferences.system.ui_scale)
    sh.uniform_sampler("img", tex)
    b.draw(sh)


def _bar(a, kind="TOOL_HEADER"):
    """Redessine la barre du viewer, ou la vue. Un minuteur ne doit rendre que None ; la zone a pu être fermée entre-temps"""
    try:
        for r in a.regions:
            if r.type == kind:
                r.tag_redraw()
    except ReferenceError:
        pass


def _draw():
    global _shot, _take, _last, _busy
    c = bpy.context
    if _busy or not in_comp(c.scene) or c.window_manager.ak_native:
        return
    _busy = True                                        # recalculer la vue rappelle cette fonction
    try:
        f = frame(c)
        if not f:
            return
        s, reg, turn = c.scene, c.region, canvas.Turn(c.region_data, f)
        z = round(percent(c), 1), turn.f, round(turn.c, 3), round(turn.s, 3)
        if z != _last:                                  # le pourcentage de la barre suit la vue
            _last = z
            bpy.app.timers.register(lambda a=c.area: _bar(a), first_interval=0)
        fx_echelle.seen(s, z[0] / 100, f[0] < -1 or f[1] < -1 or f[2] > reg.width + 1 or f[3] > reg.height + 1)
        if apercu_lecture.montre_ici(reg):              # l'image gardée passe par-dessus : recalculer la vue dessous ralentirait la lecture
            return
        box = f if turn.on else (max(0, int(f[0])), max(0, int(f[1])), min(reg.width, math.ceil(f[2])), min(reg.height, math.ceil(f[3])))
        size = reg.width, reg.height
        if box[2] <= box[0] or box[3] <= box[1]:
            return
        if _take:
            _take = False
            _shot = _picture(c, True), _seen(f, turn, size)
        ch = [q[0] for q in CHANNELS].index(s.ak_channel)
        opt = [ch, 2 ** s.ak_exposure, float(s.ak_alpha), ("NONE", "GRAY", "HARD", "DARK").index(s.ak_flot.look) if s.ak_2d else 0]
        old = s.ak_see_shot and _shot
        pic = _shot if old else (_picture(c), _seen(f, turn, size)) if ch or s.ak_exposure or s.ak_alpha or opt[3] else None
        with turn.draw():
            if pic:
                _paint(pic[0].texture_color, pic[1], f, opt[:2] + [0 if old else opt[2], opt[3]])
            elif floor(c.space_data) and s.camera.data.type == "ORTHO":
                _flat_floor(c, f, box, turn)
            if s.ak_grid:
                _grid(s, f, box, turn, z[0])
        gpu.state.blend_set("NONE")
    except Exception:
        traceback.print_exc()
    finally:
        _busy = False


def set_percent(context, pct):
    a, reg, r3 = window(context)
    r3.update()
    now = percent(context, reg, r3)
    if r3.view_perspective != "CAMERA":
        r3.view_distance *= grandeur(reg, r3) * 100 / PX / pct
    elif now:
        r3.view_camera_zoom = scaled(r3.view_camera_zoom, pct / now)
        milieu(a, reg, r3)
        a.tag_redraw()


def floor(sp, v=None):
    """La grille 3D de Blender : lit ou change. Le sol, ses deux axes, et la grille des vues de face"""
    o = sp.overlay
    if v is not None:
        o.show_floor = o.show_ortho_grid = o.show_axis_x = o.show_axis_y = v
        if v:
            o.show_overlays = True
    return o.show_floor and o.show_overlays


def _grid(s, f, box, turn, z):
    """La grille de la compo, de 100 pixels au départ ; z : zoom en %"""
    from .gfx import Pen
    p, step = Pen(), s.ak_flot.step
    k = z * step / 100
    if k > 4:
        for i in range(1, int(s.render.resolution_x / step) + 1):
            turn.bar(p, f[0] + i * k, box[1], f[0] + i * k + 1, box[3], (.4, .6, 1, .35))
        for i in range(1, int(s.render.resolution_y / step) + 1):
            turn.bar(p, box[0], f[3] - i * k, box[2], f[3] - i * k + 1, (.4, .6, 1, .35))
    p.flush()


def _flat_floor(c, f, box, turn):
    """Vue d'une compo 2D : Blender n'y dessine pas sa grille, on la reproduit au même endroit (un carreau = 100 px, axes au centre)"""
    from .gfx import Pen
    s, p = c.scene, Pen()
    k = (f[2] - f[0]) / s.render.resolution_x * PX
    k *= 10 if k < 6 else 1
    for i, (a, b) in enumerate(((box[0], box[2]), (box[1], box[3]))):
        mid = (f[i] + f[i + 2]) / 2
        for n in range(math.ceil((a - mid) / k), math.floor((b - mid) / k) + 1):
            x, col = round(mid + n * k), (.6, .6, .6, .3) if n else ((.5, .8, .1, .8), (1, .2, .32, .8))[i]
            turn.bar(p, *((x, box[1], x + 1, box[3]) if i == 0 else (box[0], x, box[2], x + 1)), col)
    p.flush()


def guide(s, k, v=None):
    """Lit ou change un repère"""
    d = comp_camera(s).data if comp_camera(s) else None
    names = {"safe": ("show_safe_areas",), "thirds": ("show_composition_thirds",), "center": ("show_composition_center",)}.get(k)
    o = d if names else s
    names = names or ("ak_grid",)
    if v is not None and o:
        for n in names:
            setattr(o, n, v)
    return bool(o and getattr(o, names[0]))


class AK_OT_viewer(bpy.types.Operator):
    "Réglage de l'affichage de la compo"
    bl_idname = "nemo_kit.viewer"
    bl_label = "Affichage de la compo"
    do: StringProperty()
    value: StringProperty()
    TIPS = {"zoom": "Zoom de la vue", "res": "Résolution de l'aperçu : plus basse, plus fluide. Le rendu final ne change pas", "fast": "Qualité de l'aperçu", "alpha": "Grille de transparence : montrer ce qui est vide",
            "floor": "Grille 3D : afficher ou masquer le sol de repère de Blender. Un carreau = 100 pixels. N'apparaît pas dans le rendu",
            "paths": "Afficher ou masquer les tracés, cadres et points d'ancrage", "roi": "Zone cible : dessiner la partie à afficher, pour aller plus vite. Un deuxième clic l'enlève. Le rendu final reste entier",
            "guide": "Grilles et repères", "channel": "Afficher une seule couche", "expo0": "Remettre l'exposition à zéro", "shot": "Prendre un instantané de la compo (Maj+F5)",
            "see": "Comparer : afficher l'instantané, puis revenir (F5)", "wide": "Voir ce qui dépasse hors du cadre", "frames": "Passer du temps aux numéros d'image"}

    @classmethod
    def description(cls, context, p):
        return cls.TIPS.get(p.do, cls.__doc__)

    def invoke(self, context, event):
        if self.do == "roi" and not context.scene.render.use_border:
            a, reg, r3 = window(context)
            if canvas.straight(context, r3):            # Blender lit ce cadre dans la vue droite
                self.report({"INFO"}, "La vue est remise droite pour tracer la zone")
            with context.temp_override(**reperes.voisine(context, "VIEW_3D")):
                return bpy.ops.view3d.render_border("INVOKE_DEFAULT") and {"FINISHED"}
        return self.execute(context)

    def execute(self, context):
        global _take
        s, (a, _reg, _r3), v = context.scene, window(context), self.value
        sp, cam = a.spaces.active, comp_camera(s)
        if self.do == "zoom":
            if v == "FIT" and _r3.view_perspective != "CAMERA":
                adapte(a, _reg, _r3, *size_units(s))
            elif v == "FIT":
                with context.temp_override(**reperes.voisine(context, "VIEW_3D")):
                    canvas.fit(context)
            else:
                set_percent(context, float(v))
        elif self.do == "res":
            s.render.preview_pixel_size = v
        elif self.do == "fast":
            sp.shading.type = "WIREFRAME" if v == "WIRE" else "MATERIAL"
            s.eevee.taa_samples = 1 if v == "DRAFT" else 16
        elif self.do == "alpha":
            s.ak_alpha = s.render.film_transparent = not s.ak_alpha
        elif self.do == "paths":
            sp.overlay.show_overlays = not sp.overlay.show_overlays
        elif self.do == "floor":
            floor(sp, not floor(sp))
        elif self.do == "roi":
            s.render.use_border = False
        elif self.do == "guide":
            guide(s, v, not guide(s, v))
        elif self.do == "channel":
            s.ak_channel = v
            if v == "A" and not s.render.film_transparent:
                s.render.film_transparent = True        # sinon tout serait opaque : le fond compte comme une image
            elif v != "A":
                s.render.film_transparent = s.ak_alpha
        elif self.do == "expo0":
            s.ak_exposure = 0
        elif self.do == "shot":
            _take = True
            self.report({"INFO"}, "Instantané pris. F5 pour le comparer")
        elif self.do == "see":
            if _shot is None and not s.ak_see_shot:
                self.report({"INFO"}, "Prendre d'abord un instantané (Maj+F5)")
            s.ak_see_shot = not s.ak_see_shot and _shot is not None
        elif self.do == "wide" and cam:
            cam.data.show_passepartout = not cam.data.show_passepartout
        elif self.do == "frames":
            s.ak_frames = not s.ak_frames
        a.tag_redraw()
        return {"FINISHED"}


def _menu(name, title, body):
    return type(name, (bpy.types.Menu,), {"bl_idname": name, "bl_label": title, "draw": lambda self, context: body(self.layout, context)})


def _op(l, do, v="", text="", icon=None, depress=False, native="NONE"):
    from .tools import icon as mine
    o = l.operator("nemo_kit.viewer", text=text, icon_value=mine(icon), depress=depress) if icon else l.operator("nemo_kit.viewer", text=text, icon=native, depress=depress)
    o.do, o.value = do, v


def _zoom(l, context):
    _op(l, "zoom", "FIT", "Adapter à la fenêtre")
    l.separator()
    for z in (25, 33.3, 50, 100, 200, 400):
        _op(l, "zoom", str(z), units.point(f"{z:g} %"))


def _res(l, context):
    for k, n in RES:
        _op(l, "res", k, n, native="CHECKMARK" if context.scene.render.preview_pixel_size == k else "BLANK1")


def mode(context):
    sp = window(context)[0].spaces.active
    return "WIRE" if sp.shading.type == "WIREFRAME" else "DRAFT" if context.scene.eevee.taa_samples == 1 else "FULL"


def _fast(l, context):
    for k, n in (("FULL", "Qualité finale"), ("DRAFT", "Brouillon : bords non lissés, plus fluide"), ("WIRE", "Fil de fer")):
        _op(l, "fast", k, n, native="CHECKMARK" if mode(context) == k else "BLANK1")


def _guides(l, context):
    for k, n in GUIDES:
        _op(l, "guide", k, n, native="CHECKBOX_HLT" if guide(context.scene, k) else "CHECKBOX_DEHLT")
    _op(l, "floor", "", "Grille 3D de Blender", native="CHECKBOX_HLT" if floor(window(context)[0].spaces.active) else "CHECKBOX_DEHLT")
    from .rulers import menu
    l.separator()
    menu(l, context.scene)


def _channels(l, context):
    for k, n, i in CHANNELS:
        _op(l, "channel", k, n, icon=i)


def largeur(context):
    """La place d'une barre, en largeurs de bouton"""
    return context.region.width / (20 * context.preferences.system.ui_scale)


def menu_res(r, menu, v, large, serre):
    r.ui_units_x = 2.6 if serre else large
    r.menu(menu, text={"AUTO": "Auto", "1": "1/1"}.get(v, "1/" + v) if serre else dict(RES)[v])


def menu_vue(r, vue, serre):
    if serre:
        r.menu("AK_MT_vues3d", text="", icon="CAMERA_DATA" if vue == "CAMERA" else "VIEW3D")
    else:
        r.ui_units_x = 5.8
        r.menu("AK_MT_vues3d", text=vues3d.NOMS.get(vue, "Vue libre"))


def _plus(l, context):
    """Ce qui ne tient pas dans une barre étroite"""
    s, sp, cam = context.scene, window(context)[0].spaces.active, comp_camera(context.scene)
    l.menu("AK_MT_v_fast")
    for do, t, on in (("alpha", "Grille de transparence", s.ak_alpha), ("floor", "Sol 3D", floor(sp)), ("paths", "Trajectoires et poignées", sp.overlay.show_overlays), ("roi", "Zone cible", s.render.use_border)):
        _op(l, do, "", t, native="CHECKBOX_HLT" if on else "CHECKBOX_DEHLT")
    l.menu("AK_MT_v_guides")
    l.menu("AK_MT_v_channel")
    l.menu("AK_MT_turn")
    l.separator()
    _op(l, "shot", "", "Prendre un instantané")
    _op(l, "see", "", "Montrer l'instantané", native="CHECKBOX_HLT" if s.ak_see_shot else "CHECKBOX_DEHLT")
    _op(l, "wide", "", "Voir autour de la compo", native="CHECKBOX_HLT" if cam and not cam.data.show_passepartout else "CHECKBOX_DEHLT")
    l.separator()
    l.prop(s, "ak_exposure", text="Exposition")
    _op(l, "expo0", "", "Remettre l'exposition à zéro")
    _op(l, "frames", "", "Compter en images", native="CHECKBOX_HLT" if s.ak_frames else "CHECKBOX_DEHLT")


MENUS = [_menu("AK_MT_v_zoom", "Zoom", _zoom), _menu("AK_MT_v_res", "Résolution", _res), _menu("AK_MT_v_fast", "Aperçus rapides", _fast),
         _menu("AK_MT_v_guides", "Grilles et repères", _guides), _menu("AK_MT_v_channel", "Couches", _channels), _menu("AK_MT_v_plus", "Autres réglages", _plus)]


def bar(self, context):
    """De gauche à droite, comme sous la compo d'After"""
    from .tools import icon
    s, l = context.scene, self.layout
    a, reg, r3 = window(context)
    place = largeur(context)
    r = l.row()
    r.ui_units_x = 4 if place >= 19 else 3
    r.menu("AK_MT_v_zoom", text=f"{percent(context, reg, r3) or grandeur(reg, r3) * 100 / PX:.0f} %")
    r = l.row()
    menu_res(r, "AK_MT_v_res", s.render.preview_pixel_size, 6, place < 50)
    r = l.row()
    vue = "CAMERA" if r3.view_perspective == "CAMERA" else vues3d.nom(r3.view_rotation, r3.view_perspective == "PERSP")
    menu_vue(r, vue, place < 50)
    if place >= 19:
        canvas.bar(l, context, r3)
    if place < 34:                                      # à l'étroit, le reste passe dans un menu : l'exposition et le temps restent entiers
        l.menu("AK_MT_v_plus", text="", icon="THREE_DOTS")
    else:
        _affichage(l, s, a, icon)
    l.separator(factor=.5)
    r = l.row(align=True)
    if place >= 24:
        r.menu("AK_MT_v_channel", text="", icon_value=icon(next(q[2] for q in CHANNELS if q[0] == s.ak_channel)))
    if place >= 19:
        _op(r, "expo0", icon="v_expo", depress=bool(s.ak_exposure))
        q = r.row()
        q.ui_units_x = 3
        q.prop(s, "ak_exposure", text="")
    if place >= 34:
        l.separator(factor=.5)
        r = l.row(align=True)
        _op(r, "shot", icon="v_shot")
        _op(r, "see", icon="v_see", depress=s.ak_see_shot)
        cam = comp_camera(s)
        _op(r, "wide", icon="v_wide", depress=bool(cam and not cam.data.show_passepartout))
    l.separator_spacer()
    r = l.row(align=True)
    q = r.row()
    q.ui_units_x = 5 if place >= 19 else 4.2
    q.prop(s, "ak_timecode", text="")
    if place >= 24:
        _op(r, "frames", native="LINENUMBERS_ON", depress=s.ak_frames)


def _affichage(l, s, a, icon):
    l.separator(factor=.5)
    r = l.row(align=True)
    r.menu("AK_MT_v_fast", text="", icon_value=icon("v_fast"))
    _op(r, "alpha", icon="v_alpha", depress=s.ak_alpha)
    _op(r, "floor", icon="v_floor", depress=floor(a.spaces.active))
    _op(r, "paths", icon="v_path", depress=a.spaces.active.overlay.show_overlays)
    _op(r, "roi", icon="v_roi", depress=s.render.use_border)
    r.menu("AK_MT_v_guides", text="", icon_value=icon("v_guides"))


# ---------------------------------------------------------------- les rendus restent entiers
def before_render(s):
    """Appelé par nos exports : ni zone cible ni fond transparent d'affichage dans le fichier"""
    if s.ak_dans:                                       # l'export montre toute la compo, pas le dossier ouvert seul
        s.ak_dans = ""
        T().refresh_visibility(s)
    sound.settle(s)
    blur.settle(s)
    blur.arm(s, True)                                   # ici plutôt que dans le fil du rendu
    s["ak_avant"] = [bool(s.render.use_border), bool(s.ak_alpha or s.ak_channel == "A")]
    s.render.use_border = False
    ombres.coupe(s)                                     # « renders » a gardé ce réglage, et le remet


@bpy.app.handlers.persistent
def _after_render(scene, *_a):
    def back(name=scene.name):
        s = bpy.data.scenes.get(name)
        if s and "ak_avant" in s:
            s.render.use_border, s.render.film_transparent = (bool(v) for v in s["ak_avant"])
            del s["ak_avant"]
    if "ak_avant" in scene:
        bpy.app.timers.register(back, first_interval=.2)


def redraw(self, context):
    a = window(context)[0]
    if a:
        a.tag_redraw()


def register():
    global _handle
    Sc = bpy.types.Scene
    Sc.ak_alpha = BoolProperty(options={"SKIP_SAVE"})
    Sc.ak_grid = BoolProperty()
    Sc.ak_see_shot = BoolProperty(options={"SKIP_SAVE"})
    Sc.ak_channel = EnumProperty(items=[q[:2] + ("",) for q in CHANNELS], options={"SKIP_SAVE"})
    Sc.ak_exposure = FloatProperty(name="Exposition", description="Éclaircir ou assombrir l'affichage, en diaphragmes. Le rendu ne change pas", min=-10, max=10, step=10, precision=1, update=redraw, options={"SKIP_SAVE"})
    bpy.utils.register_class(AK_OT_viewer)
    for m in MENUS:
        bpy.utils.register_class(m)
    if not bpy.app.background:
        _handle = bpy.types.SpaceView3D.draw_handler_add(_draw, (), "WINDOW", "POST_PIXEL")
    for h in (bpy.app.handlers.render_complete, bpy.app.handlers.render_cancel):
        h.append(_after_render)


def unregister():
    global _handle, _shot, _shader
    for h in (bpy.app.handlers.render_complete, bpy.app.handlers.render_cancel):
        if _after_render in h:
            h.remove(_after_render)
    if _handle:
        bpy.types.SpaceView3D.draw_handler_remove(_handle, "WINDOW")
    _handle = _shot = _shader = None
    _off.clear()
    for m in reversed(MENUS):
        bpy.utils.unregister_class(m)
    bpy.utils.unregister_class(AK_OT_viewer)
    for n in ("ak_alpha", "ak_grid", "ak_see_shot", "ak_channel", "ak_exposure"):
        delattr(bpy.types.Scene, n)
