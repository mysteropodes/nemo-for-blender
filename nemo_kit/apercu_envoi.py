"""Donner à Blender une image du moteur 2D : RGBA 8 bits, première ligne en haut, opacité non multipliée.
Blender n'accepte que des nombres flottants pour remplir une texture. On lui donne donc les quatre octets de chaque point tels quels, comme s'ils formaient un flottant : rien n'est converti ni recopié
par Python, et un petit nuanceur les sépare sur la carte. pose() rend une texture RGBA8 ordinaire, première ligne en bas comme toutes celles de Blender.
À n'appeler que si Blender a une fenêtre : sans carte graphique, il refuse ou il tombe."""
import numpy as np
import gpu
from gpu_extras.batch import batch_for_shader

# façon -> (format de la texture d'envoi, lecture dans le nuanceur, éléments par point)
FACONS = {
    "R32F": ("R32F", "FLOAT_2D", "uint u = floatBitsToUint(texelFetch(img, p, 0).r);", 1),
    "R32UI": ("R32UI", "UINT_2D", "uint u = texelFetch(img, p, 0).r;", 1),                                      # refusé en OpenGL et en Vulkan ; Metal, d'après son code, recopie les octets
    "RG32F": ("RG32F", "FLOAT_2D", "uvec2 d = uvec2(texelFetch(img, p, 0).rg + 0.5); uint u = d.x | (d.y << 16);", 2),      # deux entiers de 16 bits en vrais flottants : juste sur toutes les cartes, un peu plus lent
}
_garde = {}                                             # nuanceurs, et la façon retenue pour cette carte


def _nuanceur(facon):
    if facon not in _garde:
        i = gpu.types.GPUShaderCreateInfo()
        i.push_constant("FLOAT", "haut")                 # pas un entier : en 5.3, Blender l'oublie quand une texture se pose après lui
        i.sampler(0, FACONS[facon][1], "img")
        i.vertex_in(0, "VEC2", "pos")
        i.fragment_out(0, "VEC4", "c")
        i.vertex_source("void main() { gl_Position = vec4(pos, 0.0, 1.0); }")
        i.fragment_source("void main() { ivec2 p = ivec2(gl_FragCoord.xy); p.y = int(haut) - 1 - p.y; " + FACONS[facon][2]
                          + " c = vec4(float(u & 255u), float((u >> 8) & 255u), float((u >> 16) & 255u), float(u >> 24)) / 255.0; }")
        sh = gpu.shader.create_from_info(i)
        _garde[facon] = sh, batch_for_shader(sh, "TRIS", {"pos": [(-1, -1), (3, -1), (-1, 3)]})
    return _garde[facon]


def envoie(pixels, facon):
    """Les octets, dans une texture de passage. Ils sont recopiés pendant l'appel : le tableau peut resservir aussitôt"""
    h, w = pixels.shape[:2]
    fmt, _s, _l, n = FACONS[facon]
    plat = pixels.reshape(-1)
    d = plat.view(np.uint32) if n == 1 else plat.view(np.uint16).astype(np.float32)
    return gpu.types.GPUTexture((w, h), format=fmt, data=gpu.types.Buffer("FLOAT", d.size, d))      # autant d'éléments de 4 octets que Buffer en attend : il compte les éléments, pas les octets


def separe(passage, facon, tex=None):
    """La texture de passage devient une image RGBA8, la première ligne en bas"""
    taille = passage.width, passage.height
    if tex is None or (tex.width, tex.height) != taille:
        tex = gpu.types.GPUTexture(taille, format="RGBA8")
    sh, tri = _nuanceur(facon)
    fondu = gpu.state.blend_get()
    with gpu.types.GPUFrameBuffer(color_slots=[tex]).bind():
        gpu.state.blend_set("NONE")
        sh.bind()
        sh.uniform_float("haut", float(taille[1]))
        sh.uniform_sampler("img", passage)
        tri.draw(sh)
    gpu.state.blend_set(fondu)
    return tex


def juste(facon):
    """Cette carte rend-elle tous les octets, même ceux qui forment un flottant interdit ou presque nul ?"""
    hauts, bas = np.arange(65536, dtype=np.uint32) << 16, np.array([0, 1, 0x5AA5, 0xFFFF], np.uint32)
    a = (hauts[None] | bas[:, None]).reshape(1024, 256).view(np.uint8).reshape(1024, 256, 4)
    try:
        lu = np.asarray(separe(envoie(a, facon), facon).read(), dtype=np.uint8).reshape(a.shape)
    except Exception:
        return False
    return bool((lu[::-1] == a).all())


def facon():
    """La façon la plus rapide qui soit juste sur cette carte ; essayée une fois"""
    if "facon" not in _garde:
        _garde["facon"] = next((f for f in FACONS if juste(f)), None)
    if _garde["facon"] is None:
        raise RuntimeError("cette carte graphique ne rend pas les images qu'on lui donne")
    return _garde["facon"]


def pose(pixels, tex=None):
    """Tableau (hauteur, largeur, 4) d'octets, d'un seul tenant -> texture RGBA8. tex : une texture à réemployer, si elle a la bonne taille"""
    if pixels.dtype != np.uint8 or pixels.ndim != 3 or pixels.shape[2] != 4:
        raise ValueError("il faut un tableau (hauteur, largeur, 4) d'octets")
    f = facon()
    return separe(envoie(np.ascontiguousarray(pixels), f), f, tex)


def reduit(tex, vers, pas=None, coin=(0.0, 0.0)):
    """La même image, plus petite, dans la texture « vers ». pas, coin : combien de ses points en tient un, et où commence le premier (apercu_cadre.part) ; hors de l'image, son bord continue. Chaque point est la moyenne de ceux qu'il recouvre, en lumière linéaire comme le lissage de Blender"""
    if "reduit" not in _garde:
        i = gpu.types.GPUShaderCreateInfo()
        i.push_constant("VEC2", "pas")
        i.push_constant("VEC2", "coin")
        i.sampler(0, "FLOAT_2D", "img")
        i.vertex_in(0, "VEC2", "pos")
        i.fragment_out(0, "VEC4", "c")
        i.vertex_source("void main() { gl_Position = vec4(pos, 0.0, 1.0); }")
        i.fragment_source("""
vec3 dec(vec3 k) { return mix(k / 12.92, pow((k + 0.055) / 1.055, vec3(2.4)), step(vec3(0.04045), k)); }
vec3 enc(vec3 k) { return mix(k * 12.92, 1.055 * pow(max(k, vec3(1e-9)), vec3(1.0 / 2.4)) - 0.055, step(vec3(0.0031308), k)); }
void main() {
  vec2 a = floor(gl_FragCoord.xy) * pas + coin, b = a + pas;
  vec4 s = vec4(0.0);
  float n = 0.0;
  for (int y = int(floor(a.y)); y < int(ceil(b.y - 1e-3)); y++) for (int x = int(floor(a.x)); x < int(ceil(b.x - 1e-3)); x++) {
    vec2 p = vec2(x, y), q = min(p + 1.0, b) - max(p, a);
    float k = max(q.x, 0.0) * max(q.y, 0.0);
    vec4 t = texelFetch(img, clamp(ivec2(x, y), ivec2(0), textureSize(img, 0) - 1), 0);
    s += k * vec4(dec(t.rgb), t.a);
    n += k;
  }
  c = vec4(enc(s.rgb / n), s.a / n);
}""")
        sh = gpu.shader.create_from_info(i)
        _garde["reduit"] = sh, batch_for_shader(sh, "TRIS", {"pos": [(-1, -1), (3, -1), (-1, 3)]})
    sh, tri = _garde["reduit"]
    fondu = gpu.state.blend_get()
    with gpu.types.GPUFrameBuffer(color_slots=[vers]).bind():
        gpu.state.blend_set("NONE")
        sh.bind()
        sh.uniform_float("pas", pas or (tex.width / vers.width, tex.height / vers.height))
        sh.uniform_float("coin", coin)
        sh.uniform_sampler("img", tex)
        tri.draw(sh)
    gpu.state.blend_set(fondu)


def oublie():
    """Kit éteint, ou autre projet. Un nuanceur encore branché quand on le libère fait tomber Blender au dessin suivant (vu en OpenGL) : on le débranche d'abord"""
    if _garde:
        gpu.shader.unbind()
    _garde.clear()
