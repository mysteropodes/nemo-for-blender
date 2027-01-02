"""Les effets d'un calque d'effets, écrits dans le langage de la carte. Le kit les compose avec des nœuds de compositeur : ici, les couleurs y sont multipliées par l'opacité, et chaque couleur a sa propre opacité.
L'image lue porte toujours le numéro 0 ; une autre, le numéro 1, ne sert qu'au mélange de la fin (lit_pile.py)."""
import numpy as np
import bpy
from . import refus_2d as refus
from .noeuds_2d import Lecture
from .noeuds_fils import fils
from .recettes_2d import Recette

PAS = 64                                                # lectures le long d'un flou directionnel, en rotation ou en zoom
VUE = """fn vue(k: u32, uv: vec3<f32>, bord: u32) -> vec4<f32> {
    let c = lis(k, uv, bord, false);
    return select(vec4(c.rgb * c.a, c.a), c, r.sources[k].faite > 0.5);
}
"""
PRESENT = "1.0 if u < 0.5 or a-.5<=frame<=b+.5 else 0.0"


class LectureEcran(Lecture):
    """Ces nœuds ne servent à aucune scène : Blender n'y calcule pas les pilotes, qui se lisent donc ici"""

    def __init__(self, o):
        super().__init__(o)
        self._pilotes = {}

    def propre(self, prise):
        a = prise.id_data
        if a not in self._pilotes:
            self._pilotes[a] = {(d.data_path, d.array_index): d.driver for d in (a.animation_data.drivers if a.animation_data else ())}
        P = self._pilotes[a]
        if not P:
            return prise.default_value
        nom, v = prise.path_from_id("default_value"), prise.default_value
        if hasattr(v, "__len__"):
            return [self._pilote(P[nom, i]) if (nom, i) in P else x for i, x in enumerate(v)]
        return self._pilote(P[nom, 0]) if (nom, 0) in P else v

    def _pilote(self, d):
        T = [v.targets[0] for v in d.variables]
        L = [float(t.id.path_resolve(t.data_path)) for t in T]
        if d.type == "SUM":
            return sum(L)
        if d.type == "SCRIPTED" and d.expression == PRESENT:
            return float(L[0] < .5 or L[1] - .5 <= bpy.context.scene.frame_current <= L[2] + .5)
        return refus.non(f"réglage tenu par un calcul que l'essai ne lit pas ({d.expression})", self.o)

    def n_scene_time(self, n, q):
        s = bpy.context.scene
        return s.frame_current_final if q.name == "Frame" else s.frame_current_final / (s.render.fps / s.render.fps_base)


class RecetteEcran(Recette):
    """sortie : la prise qui donne l'image finale. droite : les couleurs se calculent sans leur opacité, remise ensuite. part : ce qu'il faut garder du résultat (une fonction), le reste montrant l'image du numéro 1 (0 si c'est la même).
    dose : l'entrée qui dit, en chaque point, combien compte un effet déjà calculé ; le numéro 1 est alors l'image d'avant lui"""

    def __init__(self, o, sortie, droite=False, part=None, avant=0, dose=None):
        self._vide(o)
        self.droite = droite
        self.fonctions.append(VUE)
        self._lignes.append("let image = vue(0u, e.uv, 1u);")
        c, a = self.lit(sortie, "RGBA", ()), self.alpha(sortie, ())
        z = f"vec4({c} * image.a, image.a)" if droite else f"vec4({c}, {a})"
        if dose:
            z = f"mix(vue(1u, e.uv, 1u), {z}, clamp({self.lit(dose, 'VALUE', ())}, 0.0, 1.0))"
        if part:
            z = f"mix(vue({avant}u, e.uv, 1u), {z}, V[{self._nombre(part)}].x)"
        self._lignes.append(f"let fin = {z};")
        self._ecrit("vec4(divise3(fin.rgb, vec3(fin.a)), fin.a)")

    def _lecture(self, pile):
        if pile not in self._lectures:
            self._lectures[pile] = LectureEcran(self.o)
        return self._lectures[pile]

    # ---------------------------------------------------------------- les opacités
    def alpha(self, prise, pile):
        """L'opacité de la couleur qui arrive à cette entrée"""
        if not prise.is_linked:
            v = prise.default_value
            return str(float(v[3])) if hasattr(v, "__len__") and len(v) > 3 else "1.0"
        q = fils(prise)[0].from_socket
        n, k = q.node, q.node.type
        I = n.inputs
        if k == "IMAGE":
            return "1.0" if self.droite else "image.a"
        if k in {"MAP_UV", "DBLUR", "FILTER", "LENSDIST"}:
            self.lit(prise, "RGBA", pile)
            return f"{self._vu[pile, n.name, 'lue'][0]}.a"
        if k == "SETALPHA":
            a = self.lit(I["Alpha"], "VALUE", pile)
            return a if I["Type"].default_value == "Replace Alpha" else f"({self.alpha(I[0], pile)} * {a})"
        if k == "ALPHAOVER":
            a, b, f = self.alpha(I["Background"], pile), self.alpha(I["Foreground"], pile), self.lit(I["Factor"], "VALUE", pile)
            return f"mix({a}, {b} + {a} * (1.0 - {b}), {f})"
        if k == "MIX" and n.data_type == "RGBA":
            a, b, f = self.alpha(I[6], pile), self.alpha(I[7], pile), self.lit(I[0], "VALUE", pile)
            return f"mix({a}, {b}, clamp({f}, 0.0, 1.0))" if n.blend_type == "MIX" and a != b else a
        if k == "COMBINE_COLOR":
            return self.lit(I["Alpha"], "VALUE", pile) if "Alpha" in I else "1.0"
        if k == "GROUP":
            s = next(x for x in n.node_tree.nodes if x.type == "GROUP_OUTPUT" and x.is_active_output)
            return self.alpha(next(x for x in s.inputs if x.identifier == q.identifier), (*pile, n))
        if k == "GROUP_INPUT":
            return self.alpha(next(x for x in pile[-1].inputs if x.identifier == q.identifier), pile[:-1])
        couleur = next((s for s in I if s.type == "RGBA"), None)
        return self.alpha(couleur, pile) if q.type == "RGBA" and couleur is not None and k in {"GAMMA", "CURVE_RGB", "HUE_SAT", "BRIGHTCONTRAST", "INVERT", "PREMULKEY"} else "1.0"

    # ---------------------------------------------------------------- lire l'image
    def _image_seule(self, prise):
        if not prise.is_linked or fils(prise)[0].from_node.type != "IMAGE":
            refus.non("effet qui relit autour de lui une image déjà changée", self.o)

    def e_image(self, n, q, pile):
        if q.name == "Alpha":
            return "1.0" if self.droite else "image.a", "VALUE"
        return "divise3(image.rgb, vec3(image.a))" if self.droite else "image.rgb", "RGBA"

    def _garde(self, n, pile, dit):
        """Une lecture, écrite une seule fois → son nom"""
        cle = pile, n.name, "lue"
        if cle not in self._vu:
            code = dit()                                # il ajoute lui-même des lignes, qui prennent leur nom avant
            nom = f"x{len(self._lignes)}"
            self._lignes.append(f"let {nom} = {code};")
            self._vu[cle] = nom, "RGBA"
        return self._vu[cle][0]

    def e_map_uv(self, n, q, pile):
        I = n.inputs
        self._image_seule(I["Image"])
        bord = {"Clip": 0, "Extend": 1}.get(I["Extension X"].default_value)
        if bord is None or I["Extension Y"].default_value != I["Extension X"].default_value:
            refus.non("image répétée par un effet", self.o)
        return self._garde(n, pile, lambda: f"vue(0u, {self.lit(I['UV'], 'VECTOR', pile)}, {bord}u)") + ".rgb", "RGBA"

    def e_dblur(self, n, q, pile):
        """La moyenne de l'image tout au long d'un déplacement, d'une rotation et d'un zoom"""
        I = {s.name: s for s in n.inputs}
        self._image_seule(I["Image"])
        if "fn file(" not in self.fonctions[-1]:
            self.fonctions.append(f"""fn file(uv: vec3<f32>, centre: vec3<f32>, tour: f32, zoom: f32, loin: f32, vers: f32) -> vec4<f32> {{
    var s = vec4(0.0);
    let t = r.sources[0].taille;
    let d = vec2(cos(vers), -sin(vers)) * loin * length(t);
    for (var i = 0; i < {PAS}; i += 1) {{
        let k = (f32(i) + 0.5) / {PAS}.0;
        let q = (uv.xy - centre.xy) * t / (1.0 + (zoom - 1.0) * k) + d * k;
        let a = -tour * k;
        s += vue(0u, vec3(vec2(q.x * cos(a) - q.y * sin(a), q.x * sin(a) + q.y * cos(a)) / t + centre.xy, 0.0), 0u);
    }}
    return s / {PAS}.0;
}}
""")
        v = lambda k, s="VALUE": self.lit(I[k], s, pile)
        return self._garde(n, pile, lambda: f"file(e.uv, {v('Center', 'VECTOR')}, {v('Rotation')}, {v('Scale')}, {v('Amount')}, {v('Direction')})") + ".rgb", "RGBA"

    def e_filter(self, n, q, pile):
        """Chaque point, renforcé contre ses quatre voisins"""
        I = {s.name: s for s in n.inputs}
        self._image_seule(I["Image"])
        if I["Type"].default_value != "Diamond Sharpen":
            refus.non("filtre d'une autre sorte", self.o)
        self.fonctions.append("""fn pointe(uv: vec3<f32>, k: f32) -> vec4<f32> {
    let t = vec3(1.0 / r.sources[0].taille, 0.0);
    let c = vue(0u, uv, 1u);
    return max(c + k * (4.0 * c - vue(0u, uv + t.xzz, 1u) - vue(0u, uv - t.xzz, 1u) - vue(0u, uv + t.zyz, 1u) - vue(0u, uv - t.zyz, 1u)), vec4(0.0));
}
""")
        return self._garde(n, pile, lambda: f"pointe(e.uv, {self.lit(I.get('Fac') or I['Factor'], 'VALUE', pile)})") + ".rgb", "RGBA"

    def e_lensdist(self, n, q, pile):
        """Rouge, vert et bleu s'écartent du milieu, chacun à sa façon, en passant par toutes les places entre deux"""
        I = {s.name: s for s in n.inputs}
        self._image_seule(I["Image"])
        if I["Type"].default_value != "Radial" or I["Distortion"].default_value or I["Jitter"].default_value or I["Fit"].default_value:
            refus.non("déformation d'objectif d'une autre sorte", self.o)
        self.fonctions.append("""fn ecarte(k: f32, d: f32) -> f32 { return 1.0 / (1.0 + sqrt(max(0.0, 1.0 - k * d))); }
fn irise(uv: vec3<f32>, force: f32) -> vec4<f32> {
    let k = clamp(force, 0.0, 1.0);
    if k == 0.0 { return vue(0u, uv, 1u); }
    let t = r.sources[0].taille;
    let p = (uv.xy * 2.0 - 1.0) / (1.0 + k * 0.25);
    let d = dot(p, p);
    if k * d > 1.0 { return vec4(0.0); }
    var s = vec4(0.0);
    var total = 0.0;
    for (var j = 0; j < 2; j += 1) {
        let de = select(0.0, k, j == 0);
        let a = select(-k, 0.0, j == 0);
        let n = floor(distance(p * ecarte(de, d) * t, p * ecarte(a, d) * t) + 1.0);
        for (var i = 0.0; i < n; i += 1.0) {
            let m = (i + 0.5) / n;
            let c = vue(0u, vec3(p * ecarte(mix(de, a, m), d) + 0.5, 0.0), 0u);
            s += vec4(select(0.0, (1.0 - m) * c.r * 2.0 / n, j == 0), c.g * select(1.0 - m, m, j == 0) * 2.0, select(m * c.b * 2.0 / n, 0.0, j == 0), c.a);
        }
        total += n;
    }
    return vec4(s.r, s.g / total, s.b, s.a / total);
}
""")
        return self._garde(n, pile, lambda: f"irise(e.uv, {self.lit(I['Dispersion'], 'VALUE', pile)})") + ".rgb", "RGBA"

    def e_compositornodeimagecoordinates(self, n, q, pile):
        if q.name == "Uniform":
            refus.non("effet placé d'une façon que l'essai ne lit pas", self.o)
        return "e.uv" if q.name == "Normalized" else "vec3(floor(e.uv.xy * r.taille), 0.0)", "VECTOR"

    # ---------------------------------------------------------------- en faire autre chose
    def e_setalpha(self, n, q, pile):
        c = self.lit(n.inputs[0], "RGBA", pile)
        return c if n.inputs["Type"].default_value == "Replace Alpha" else f"({c} * {self.lit(n.inputs['Alpha'], 'VALUE', pile)})", "RGBA"

    def e_premulkey(self, n, q, pile):
        c, a = self.lit(n.inputs[0], "RGBA", pile), self.alpha(n.inputs[0], pile)
        return f"divise3({c}, vec3({a}))" if n.inputs["Type"].default_value == "To Straight" else f"({c} * {a})", "RGBA"

    def e_alphaover(self, n, q, pile):
        I = n.inputs
        if I["Straight Alpha"].default_value or I["Type"].default_value != "Over":
            refus.non("superposition d'une autre sorte", self.o)
        a, b = self.lit(I["Background"], "RGBA", pile), self.lit(I["Foreground"], "RGBA", pile)
        return f"mix({a}, {b} + {a} * (1.0 - clamp({self.alpha(I['Foreground'], pile)}, 0.0, 1.0)), {self.lit(I['Factor'], 'VALUE', pile)})", "RGBA"

    def e_separate_color(self, n, q, pile):
        return (self.alpha(n.inputs[0], pile), "VALUE") if q.name == "Alpha" else super().e_separate_color(n, q, pile)

    def e_hue_sat(self, n, q, pile):
        k = (self.lit(n.inputs[x], "VALUE", pile) for x in ("Hue", "Saturation", "Value", "Factor"))
        return f"teinte({self.lit(n.inputs[0], 'RGBA', pile)}, {', '.join(k)})", "RGBA"

    def e_brightcontrast(self, n, q, pile):
        """Le compositeur compte ses deux réglages sur 100, une matière sur 1"""
        c, l, k = self.lit(n.inputs[0], "RGBA", pile), self.lit(n.inputs[1], "VALUE", pile), self.lit(n.inputs[2], "VALUE", pile)
        plus, moins = f"((({l}) / 100.0 - {k} / 200.0 + {c}) / max(1.0 - {k} / 100.0, 1e-7))", f"(({c} + ({l}) / 100.0) * max(1.0 + {k} / 100.0, 0.0) - {k} / 200.0)"
        return f"select({moins}, {plus}, {k} > 0.0)", "RGBA"

    def e_invert(self, n, q, pile):
        if not n.inputs["Invert Color"].default_value or n.inputs["Invert Alpha"].default_value:
            refus.non("inversion d'une autre sorte", self.o)
        c = self.lit(n.inputs[0], "RGBA", pile)
        return f"mix({c}, 1.0 - {c}, {self.lit(n.inputs['Factor'], 'VALUE', pile)})", "RGBA"

    def e_curve_rgb(self, n, q, pile):
        if "Fac" not in n.inputs:
            refus.non("courbes d'une autre sorte", self.o)
        return super().e_curve_rgb(n, q, pile)


def vaut(o):
    """Une fonction : la part d'un calque d'effets qui se voit maintenant (son opacité, son œil, son entrée et sa sortie)"""
    def part():
        image = refus.kit("lit_posees").case(o)
        dedans = o.get("ak_duree", 0) < .5 or o.get("ak_entree", 0) - .5 <= image <= o.get("ak_sortie", 0) + .5
        return float(np.clip(o.get("ak_vis", 1.0) * dedans * o.get("ak_opacite", 100.0) * .01, 0, 1))
    return part
