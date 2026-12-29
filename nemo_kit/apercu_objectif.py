"""L'aperçu en mémoire d'une compo qui a un flou de profondeur. La vue de Blender ne sait pas flouter des calques à demi transparents : ici, la compo est dessinée
depuis une trentaine de points de l'objectif, qui visent tous la distance nette, et l'image gardée en est la moyenne, comme au rendu."""
import math
import gpu
from gpu_extras.batch import batch_for_shader
from mathutils import Matrix
from . import fusion_ordre, profondeur

_nuanceur, _toile = [], {}
OR = math.pi * (3 - math.sqrt(5))                       # l'angle d'or : des points bien répartis dans un disque, quel que soit leur nombre


def voulu(scene):
    """Avec un mode de fusion ou un calque d'effets, la vue a déjà sa façon de faire : elle reste nette, et le flou se voit au rendu"""
    return profondeur.actif(scene) and not fusion_ordre.wanted(scene)


def oublie():
    _nuanceur.clear()
    _toile.clear()


def points(n, taille):
    """[(place dans l'objectif, dans un disque de rayon 1 ; place dans le pixel, qui lisse les bords)]"""
    out = []
    for i in range(n):
        r, a = math.sqrt((i + .5) / n), i * OR
        out.append((r * math.cos(a), r * math.sin(a), ((i * .754877666) % 1 * 2 - 1) / taille[0], ((i * .569840291) % 1 * 2 - 1) / taille[1]))
    return out


def deplace(vue, proj, x, y, loin, jx=0.0, jy=0.0):
    """La même vue, l'œil décalé de x et y : ce qui est à la distance nette ne bouge pas à l'image"""
    p = proj.copy()
    p[0][2] += proj[0][0] * -x / loin - jx
    p[1][2] += proj[1][1] * -y / loin - jy
    return Matrix.Translation((-x, -y, 0)) @ vue, p


def _ajoute(tex, part, taille):
    if not _nuanceur:
        i = gpu.types.GPUShaderCreateInfo()
        i.push_constant("FLOAT", "part")
        i.sampler(0, "FLOAT_2D", "img")
        i.vertex_in(0, "VEC2", "pos")
        i.fragment_out(0, "VEC4", "c")
        i.vertex_source("void main() { gl_Position = vec4(pos, 0.0, 1.0); }")
        # la moyenne se fait sur la lumière, pas sur les nombres de l'écran : un point clair garde sa force
        i.fragment_source("void main() { vec4 k = texelFetch(img, ivec2(gl_FragCoord.xy), 0); c = part > 0.0 ? vec4(pow(max(k.rgb, vec3(0.0)), vec3(2.2)), k.a) * part : vec4(pow(max(k.rgb, vec3(0.0)), vec3(1.0 / 2.2)), k.a); }")
        _nuanceur.append(gpu.shader.create_from_info(i))
    sh = _nuanceur[0]
    sh.bind()
    sh.uniform_float("part", part)
    sh.uniform_sampler("img", tex)
    batch_for_shader(sh, "TRI_FAN", {"pos": [(-1, -1), (1, -1), (1, 1), (-1, 1)]}).draw(sh)


def moyenne(scene, dg, n, taille, vue, proj, dessine):
    """dessine(vue, projection, échantillons) → la toile d'un seul point de vue. Rend une toile, comme elle"""
    d = scene.camera.evaluated_get(dg).data
    loin, rayon = profondeur.distance(scene.camera.data, dg), d.lens / 2000 / max(d.dof.aperture_fstop, 1e-6)
    if _toile.get("taille") != taille:
        _toile.update(taille=taille, somme=gpu.types.GPUOffScreen(*taille, format="RGBA16F"), fin=gpu.types.GPUOffScreen(*taille, format="RGBA16F"))
    P = points(max(6, min(32, 2 * n)), taille)
    for i, (x, y, jx, jy) in enumerate(P):
        t = dessine(*deplace(vue, proj, x * rayon, y * rayon, loin, jx, jy), max(1, n // 8))
        with _toile["somme"].bind():
            if not i:
                gpu.state.active_framebuffer_get().clear(color=(0, 0, 0, 0))
            gpu.state.blend_set("ADDITIVE_PREMULT")
            _ajoute(t.texture_color, 1 / len(P), taille)
            gpu.state.blend_set("NONE")
    with _toile["fin"].bind():
        _ajoute(_toile["somme"].texture_color, 0.0, taille)
    return _toile["fin"]
