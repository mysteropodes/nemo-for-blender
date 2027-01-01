"""L'aperçu en mémoire : remontrer dans la vue une image gardée de la compo, où que la vue soit : agrandie, tirée, tournée, en miroir, une couche seule, exposée ou sur le damier"""
import traceback
import bpy
import gpu
from gpu_extras.batch import batch_for_shader
from . import apercu_cadre, apercu_garde, apercu_image, apercu_objectif, canvas, viewer, vue_figee_etat
from .units import in_comp

_nuanceur, _poignee = [], None
FILTRES = "NONE", "GRAY", "HARD", "DARK"


def _souple():
    """L'image étirée ou tournée. Réduite, chaque pixel de l'écran moyenne ce qu'il couvre : sans cela, les traits fins clignotent"""
    if not _nuanceur:
        i, s = gpu.types.GPUShaderCreateInfo(), gpu.types.GPUStageInterfaceInfo("ak_apercu_iface")
        s.smooth("VEC2", "ou")
        i.push_constant("MAT4", "ModelViewProjectionMatrix")
        i.push_constant("VEC2", "pas")
        i.push_constant("INT", "n")
        i.sampler(0, "FLOAT_2D", "img")
        i.vertex_in(0, "VEC2", "pos")
        i.vertex_in(1, "VEC2", "tex")
        i.vertex_out(s)
        i.fragment_out(0, "VEC4", "c")
        i.vertex_source("void main() { ou = tex; gl_Position = ModelViewProjectionMatrix * vec4(pos, 0.0, 1.0); }")
        i.fragment_source("""void main() {
            vec3 k = vec3(0.0);
            for (int y = 0; y < n; y++) { for (int x = 0; x < n; x++) { k += texture(img, ou + ((vec2(x, y) + 0.5) / float(n) - 0.5) * pas).rgb; } }
            c = vec4(pow(max(k / float(n * n), vec3(0.0)), vec3(2.2)), 1.0); }""")
        _nuanceur.append(gpu.shader.create_from_info(i))
    return _nuanceur[0]


def _etire(tex, b):
    """Peint l'image dans la boîte b, en coordonnées à plat"""
    x0, y0, x1, y1 = b
    r = tex.width / (x1 - x0), tex.height / (y1 - y0)   # points de l'image par pixel de l'écran
    sh = _souple()
    gpu.state.blend_set("NONE")
    sh.bind()
    sh.uniform_float("pas", (r[0] / tex.width, r[1] / tex.height))
    sh.uniform_sampler("img", tex)                      # avant l'entier : en 5.3, poser une texture l'efface
    sh.uniform_int("n", max(1, min(6, round(max(r) + .25))))
    batch_for_shader(sh, "TRI_FAN", {"pos": [(x0, y0), (x1, y0), (x1, y1), (x0, y1)], "tex": [(0, 0), (1, 0), (1, 1), (0, 1)]}).draw(sh)


def reglee(s):
    """Couche seule, exposition, damier, filtre du dessin : ce que la barre sous la compo peint par-dessus. None : la compo telle quelle"""
    f = FILTRES.index(s.ak_flot.look) if s.ak_2d else 0
    ch = [q[0] for q in viewer.CHANNELS].index(s.ak_channel)
    return [ch, 2 ** s.ak_exposure, float(s.ak_alpha), f] if ch or s.ak_exposure or s.ak_alpha or f else None


def montre(tex, scene, at):
    """L'image gardée, à la place de la compo dans la vue"""
    q = apercu_cadre.mesure(scene, at)
    if q is None:
        return
    f, b, _t = q
    tour, opt = canvas.Turn(at[3].region_3d, f), reglee(scene)
    if opt:
        with tour.draw():
            viewer._paint(tex, [(p, p) for p in ((0, 0), (1, 0), (1, 1), (0, 1))], f, opt)
    elif tour.on or (tex.width, tex.height) != (b[2] - b[0], b[3] - b[1]):
        with tour.draw():
            _etire(tex, b)
    else:                                               # au même zoom, pixel pour pixel
        apercu_image.montre(tex, (b[0], b[1], b[2] - b[0], b[3] - b[1]))


def couvre(tex, scene, at):
    """L'image de la vue elle-même (apercu_image.prend_vue), découpée au cadre de la compo"""
    f = apercu_cadre.mesure(scene, at)[0]
    tour = canvas.Turn(at[3].region_3d, f)
    apercu_image.montre_dans(tex, [tour.screen(x, y) for x, y in ((f[0], f[1]), (f[2], f[1]), (f[2], f[3]), (f[0], f[3]))])


def ici(c):
    """La vue où l'on dessine, comme apercu_image.place la rend"""
    return c.window, c.area, c.region, c.space_data


def _dessous():
    """Avant les poignées du kit : l'image gardée couvre la vue pendant le remplissage"""
    c = bpy.context
    try:
        if in_comp(c.scene):
            apercu_image.vue_dessinee()
            if vue_figee_etat.figee(c.area):            # elle a son image à elle
                return
            t = apercu_garde.couverture()
            if t and not reglee(c.scene):
                couvre(t, c.scene, ici(c))
            elif apercu_objectif.voulu(c.scene) and not reglee(c.scene):       # au repos, la vue de Blender est nette partout : l'image gardée a le flou
                t = apercu_garde.gardee(c.scene)
                if t:
                    montre(t, c.scene, ici(c))
    except Exception:
        apercu_garde._vie["couvre"] = None
        traceback.print_exc()


def register():
    """Inscrit tôt : ce que les autres dessinent dans la vue passe par-dessus"""
    global _poignee
    if not bpy.app.background:
        _poignee = bpy.types.SpaceView3D.draw_handler_add(_dessous, (), "WINDOW", "POST_PIXEL")


def unregister():
    global _poignee
    if _poignee:
        bpy.types.SpaceView3D.draw_handler_remove(_poignee, "WINDOW")
        _poignee = None
    _nuanceur.clear()
