"""Les versions réduites d'une image que le kit dessine sur la carte graphique. Affiché en petit, un calque est lu dans ces versions-là :
Blender ne les refait pas quand on dessine dans l'image, et une compo filmée posée à 20 % disparaissait de la vue."""
import gpu
from gpu_extras.batch import batch_for_shader
from .fusion_tranches import _pass

HALF = """void main() {
  ivec2 t = ivec2(gl_FragCoord.xy) * 2, m = textureSize(ds, 0) - 1;
  ak_out = 0.25 * (texelFetch(ds, min(t, m), 0) + texelFetch(ds, min(t + ivec2(1, 0), m), 0) + texelFetch(ds, min(t + ivec2(0, 1), m), 0) + texelFetch(ds, min(t + ivec2(1, 1), m), 0));
}"""
_sh = []


def sizes(w, h):
    """La taille de chaque version réduite, jusqu'à un seul point"""
    out = []
    while max(w, h) > 1:
        w, h = max(1, w // 2), max(1, h // 2)
        out.append((w, h))
    return out


def _program():
    if not _sh:
        i = gpu.types.GPUShaderCreateInfo()
        i.sampler(0, "FLOAT_2D", "ds")
        i.vertex_in(0, "VEC2", "pos")
        i.fragment_out(0, "VEC4", "ak_out")
        i.vertex_source("void main() { gl_Position = vec4(pos, 0.0, 1.0); }")
        i.fragment_source(HALF)
        _sh.append(gpu.shader.create_from_info(i))
    return _sh[0]


def fill(tex, src, kept):
    """Refait les versions réduites de tex d'après src, la même image multipliée par sa transparence. kept : les images de travail, gardées d'un dessin à l'autre par celui qui appelle"""
    sh, small = _program(), sizes(src.width, src.height)
    gpu.state.blend_set("NONE")
    for n, size in enumerate(small, 1):
        off = kept.get(("mip", size)) or gpu.types.GPUOffScreen(*size, format="RGBA16F")
        kept["mip", size] = off
        with off.bind():
            sh.uniform_sampler("ds", src)
            batch_for_shader(sh, "TRI_STRIP", {"pos": [(-1, -1), (1, -1), (-1, 1), (1, 1)]}).draw(sh)
        src = off.texture_color
        with gpu.types.GPUFrameBuffer(color_slots=[{"texture": tex, "mip": n}]).bind():
            _pass("SHOW", src, src, (0.0, 0.0, 1.0), (0, 0, 0, 0))
