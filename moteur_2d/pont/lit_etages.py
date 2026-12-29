"""Les effets d'un calque d'effets qui passent par des images plus petites : la lueur, faite d'images de moins en moins fines puis remises ensemble, et la mosaïque.
Mêmes calculs que les nœuds Glare (Bloom) et Pixelate du compositeur de Blender (GPL-2.0-or-later, Blender Authors)."""
import math
import numpy as np
try:
    from . import refus
    from .lit_calculs import carre
    from .noeuds_ecran import VUE
except ImportError:                                     # lancé par un script, hors d'un paquet
    import refus
    from lit_calculs import carre
    from noeuds_ecran import VUE

DROITE = 1, 0, 0, 1, 0, 0
BASE = VUE + "fn pres(k: u32, uv: vec2<f32>) -> vec3<f32> { let c = lis1(k, uv, 1u, false); return select(c.rgb * c.a, c.rgb, r.sources[k].faite > 0.5); }\n"
TEINTES = """fn claire(c: vec3<f32>, seuil: f32) -> vec3<f32> {
    let h = max(max(c.r, c.g), c.b);
    let m = min(0.1, seuil);
    let q = select(0.0, max(m - abs(h - seuil), 0.0) / max(m, 1e-9), m > 0.0);
    let v = max(h, seuil) + q * q * m * 0.25 - seuil;
    return select(vec3(0.0), c * (v / max(h, 1e-9)), h > 0.0);
}
"""
CLAIR = BASE + TEINTES + """fn recette(e: Endroit) -> vec4<f32> { return vec4(claire(pres(0u, e.uv.xy), V[0].x), 1.0); }
"""
QUATRE = """fn quatre(a: vec3<f32>, b: vec3<f32>, c: vec3<f32>, d: vec3<f32>) -> vec3<f32> {
    let p = 1.0 / (1.0 + vec4(max(max(a.r, a.g), a.b), max(max(b.r, b.g), b.b), max(max(c.r, c.g), c.b), max(max(d.r, d.g), d.b)));
    return (a * p.x + b * p.y + c * p.z + d * p.w) / (p.x + p.y + p.z + p.w);
}
"""
DESCEND = BASE + QUATRE + """fn recette(e: Endroit) -> vec4<f32> {
    let t = 1.0 / r.sources[0].taille;
    var c: array<vec3<f32>, 9>;
    for (var i = 0; i < 9; i += 1) { c[i] = pres(0u, e.uv.xy + t * 2.0 * vec2(f32(i % 3) - 1.0, f32(i / 3) - 1.0)); }
    let a = pres(0u, e.uv.xy - t); let b = pres(0u, e.uv.xy + t * vec2(1.0, -1.0)); let g = pres(0u, e.uv.xy + t * vec2(-1.0, 1.0)); let d = pres(0u, e.uv.xy + t);
    if V[0].x > 0.5 {
        let s = quatre(c[0], c[1], c[4], c[3]) + quatre(c[1], c[2], c[5], c[4]) + quatre(c[4], c[5], c[8], c[7]) + quatre(c[3], c[4], c[7], c[6]);
        return vec4(quatre(a, b, g, d) * 0.5 + s * 0.125, 1.0);
    }
    return vec4((c[4] + a + b + g + d) * 0.125 + (c[1] + c[3] + c[5] + c[7]) * 0.0625 + (c[0] + c[2] + c[6] + c[8]) * 0.03125, 1.0);
}
"""
REMONTE = BASE + """fn recette(e: Endroit) -> vec4<f32> {
    let t = 1.0 / r.taille;
    var s = vec3(0.0);
    for (var i = 0; i < 9; i += 1) {
        let d = vec2(f32(i % 3) - 1.0, f32(i / 3) - 1.0);
        s += pres(1u, e.uv.xy + t * d) * (2.0 - abs(d.x)) * (2.0 - abs(d.y)) / 16.0;
    }
    return vec4(pres(0u, e.uv.xy) * V[0].x + s * V[0].y, 1.0);
}
"""
POSE = BASE + """fn recette(e: Endroit) -> vec4<f32> {
    let c = max(vue(0u, e.uv, 1u), vec4(0.0));
    let z = mix(vue(2u, e.uv, 1u), vec4(c.rgb + pres(1u, e.uv.xy) * V[0].x, c.a), V[0].y);
    return vec4(divise3(z.rgb, vec3(z.a)), z.a);
}
"""
CASES = VUE + """fn recette(e: Endroit) -> vec4<f32> {
    let t = r.sources[0].taille;
    let a = floor(e.uv.xy * r.taille) * V[0].x;
    let b = min(a + V[0].x, t);
    var s = vec4(0.0);
    for (var y = a.y; y < b.y; y += 1.0) { for (var x = a.x; x < b.x; x += 1.0) { s += vue(0u, vec3((vec2(x, y) + 0.5) / t, 0.0), 1u); } }
    s /= (b.x - a.x) * (b.y - a.y);
    return vec4(divise3(s.rgb, vec3(s.a)), s.a);
}
"""
CARREAUX = VUE + """fn recette(e: Endroit) -> vec4<f32> {
    let k = floor(e.uv.xy * r.taille / V[0].x);
    let z = mix(vue(1u, e.uv, 1u), vue(0u, vec3((k + 0.5) / r.sources[0].taille, 0.0), 1u), V[0].y);
    return vec4(divise3(z.rgb, vec3(z.a)), z.a);
}
"""


def _nombres(*v):
    return np.array([[*v, 0, 0, 0, 0][:4]], np.float32)


def etages(taille, grandeur):
    """Les tailles des images d'une lueur, de la plus fine à la plus petite"""
    T = [tuple(max(1, math.ceil(x / 2)) for x in taille)]
    n = int(math.log2(max(1.0, min(T[0]) * grandeur)))
    while len(T) < n:
        T.append(tuple(max(1, x // 2) for x in T[-1]))
    return T


class Etages:
    """sorte : glow ou mosaic. part : ce qu'il faut garder du résultat, ou None"""

    def __init__(self, compo, o, i, sorte, part):
        self.compo, self.o, self.sorte, self.part = compo, o, sorte, part
        prop = refus.kit("fx_pile").prop
        self.lu = lambda k: float(o[prop(i, k)])

    def ordres(self, nom, ici, calcule, plat):
        """nom(j) → le numéro d'une image de travail. ici : l'image à changer ; plat : celle d'avant tous les effets → (numéro de l'image finie, ordres)"""
        c, out = self.compo, []
        taille, f = (c.largeur, c.hauteur), self.part() if self.part else 1.0

        def calcule_(j, t, code, V, lues):
            out.append(("calcul", nom(j), t, DROITE, code, _nombres(*V), lues, carre(t), 1, False, False, False))
            return nom(j), 1
        if self.sorte == "mosaic":
            q = max(1, int(max(1.0, taille[0] / max(1.0, self.lu("h")) + .01)))
            petite = calcule_(0, tuple(math.ceil(x / q) for x in taille), CASES, [q], [(ici, calcule)])
            return calcule_(1, taille, CARREAUX, [q, f], [petite, (plat, 0)])[0], out
        T = etages(taille, min(1.0, self.lu("rayon") * 4 / max(taille)))
        n = len(T)
        L = [calcule_(0, T[0], CLAIR, [max(0.0, self.lu("seuil") * .01)], [(ici, calcule)])]
        for j in range(1, n):
            L.append(calcule_(j, T[j], DESCEND, [j == 1], [L[-1]]))
        haut, force = L[-1], 1 / n                      # tout reste divisé par le nombre d'étages : la somme ne dépasse pas le blanc
        for j in range(n - 2, -1, -1):
            haut, force = calcule_(n + j, T[j], REMONTE, [1 / n, force], [L[j], haut]), 1.0
        return calcule_(2 * n, taille, POSE, [max(0.0, self.lu("force") * .01) * force, f], [(ici, calcule), haut, (plat, 0)])[0], out
