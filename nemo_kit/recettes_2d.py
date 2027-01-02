"""Une matière du kit, écrite dans le langage de la carte : elle se recalcule à chaque image sans que ses pixels passent par Blender.
Ce qui ne dépend pas de l'endroit reste lu par noeuds.py et part en nombres (V) ; seul le reste devient du code. Un nœud inconnu est refusé, jamais deviné."""
import math
import numpy as np
from . import lit_flou_image, lit_video, refus_2d as refus
from .noeuds_2d import COMBIEN, FLOU_FAIT, Lecture, Varie
from .noeuds_fils import fils

SOURCES, PLACES = 4, 12                                 # images lues, et nombres par point de la surface, au plus
TOURS = {1: 96, 2: 24, 3: 8}                            # lectures d'un flou directionnel, selon combien se suivent
UN = {"SINE": "sin({})", "COSINE": "cos({})", "ABSOLUTE": "abs({})", "SQRT": "sqrt(max({}, 0.0))", "FLOOR": "floor({})", "CEIL": "ceil({})", "FRACT": "fract({})", "ROUND": "floor({} + 0.5)",
      "RADIANS": "radians({})", "DEGREES": "degrees({})", "SIGN": "sign({})", "EXPONENT": "exp({})"}
MATHS = {**UN, "ADD": "({} + {})", "SUBTRACT": "({} - {})", "MULTIPLY": "({} * {})", "DIVIDE": "divise({}, {})", "MAXIMUM": "max({}, {})", "MINIMUM": "min({}, {})", "POWER": "puissance({}, {})",
         "GREATER_THAN": "select(0.0, 1.0, {} > {})", "LESS_THAN": "select(0.0, 1.0, {} < {})", "FLOORED_MODULO": "reste({}, {})", "PINGPONG": "aller_retour({}, {})", "ARCTAN2": "atan2({}, {})",
         "LOGARITHM": "logarithme({}, {})", "COMPARE": "select(0.0, 1.0, abs({} - {}) <= max({}, 1e-5))", "MULTIPLY_ADD": "({} * {} + {})", "TANGENT": "tan({})", "TRUNC": "trunc({})", "MODULO": "({} % {})"}
VECTEURS = {"ADD": "({} + {})", "SUBTRACT": "({} - {})", "MULTIPLY": "({} * {})", "DIVIDE": "divise3({}, {})", "MAXIMUM": "max({}, {})", "MINIMUM": "min({}, {})", "MULTIPLY_ADD": "({} * {} + {})",
            "ABSOLUTE": "abs({})", "FLOOR": "floor({})", "CEIL": "ceil({})", "FRACTION": "fract({})", "NORMALIZE": "normalize({})"}
NETS = {"FLOOR", "ROUND", "CEIL", "FRACT", "GREATER_THAN", "LESS_THAN", "FLOORED_MODULO", "PINGPONG", "COMPARE"}
BORDS = {"CLIP": 0, "EXTEND": 1, "REPEAT": 2}


class Recette:
    """couleur et opacites : les prises à calculer. Après la construction : code, images (à envoyer), places (les attributs que porte chaque sommet), avant (la matière à calculer d'abord, pour un flou)"""

    def __init__(self, o, marques, couleur, opacites, sortie="couleur", doux=False, sans=None):
        self._vide(o, marques, doux, sans)
        c = self.lit(couleur, "RGBA", ())
        a = " * ".join([self.lit(p, "VALUE", ()) for p in opacites] or ["1.0"])
        if sortie == "clarte":                          # pour un cache : l'opacité seule, multipliée par la luminance
            c, a = "vec3(1.0)", f"({a}) * pow(max(dot({c}, POIDS), 0.0), 1.0 / 2.2)"
        if sortie == "brute":                           # la carte multiplie par l'opacité, or cette couleur l'est déjà
            c = f"divise3({c}, vec3({a}))"
        self._ecrit(f"vec4({c}, {a})")

    def _vide(self, o, marques=None, doux=False, sans=None):
        self.o, self.marques, self.sans, self._doux = o, marques, sans, doux
        self.images, self.places, self.avant, self.flou, self.fonctions = [], [], None, None, []
        self._ecrite = False                            # tant qu'elle s'écrit, le projet ne bouge pas : chaque nœud ne se lit qu'une fois
        self.nette, self.bruite = False, False          # un bord net, ou un tirage par échantillon : plusieurs lectures par point
        self._prises, self._lignes, self._vu, self._lectures, self._sources = [], [], {}, {}, {}

    def _ecrit(self, rend):
        self._ecrite = True
        for L in self._lectures.values():
            L._vu, L._rates = {}, None
        self.code = "\n".join([*self.fonctions, "fn recette(e: Endroit) -> vec4<f32> {", *("    " + x for x in self._lignes), f"    return {rend};", "}", ""])

    # ---------------------------------------------------------------- les nombres
    def _lecture(self, pile):
        if pile not in self._lectures:
            q = self._lectures[pile] = Lecture(self.o, self.marques, FLOU_FAIT if self._doux else None)
            q._sans_flou, q._rates = self.sans, None if self._ecrite else {}
        return self._lectures[pile]

    def _nombre(self, prend, large=1):
        """Range une suite de valeurs relues à chaque image → le rang de la première"""
        rang = sum(n for _p, n in self._prises)
        self._prises.append((prend, large))
        return rang

    def valeurs(self):
        """Ce que valent maintenant les nombres de la matière"""
        for q in self._lectures.values():
            q._vu, q.points = {}, None
        V = np.zeros((max(1, sum(n for _p, n in self._prises)), 4), np.float32)
        i = 0
        with np.errstate(all="ignore"):
            for prend, n in self._prises:
                v = np.atleast_1d(np.asarray(prend(), np.float32))
                if n == 1:
                    V[i, :v.size] = v
                else:
                    V[i:i + n, :v.shape[1]] = v
                i += n
        return V

    # ---------------------------------------------------------------- la lecture
    def lit(self, prise, sorte, pile):
        """Ce qui arrive à cette entrée, en code, converti comme le fait Blender. pile : les groupes où l'on est entré"""
        L = self._lecture(pile)
        try:
            with np.errstate(all="ignore"):
                if self._ecrite:
                    L._vu, L.points = {}, None
                L.lit(prise, sorte)
            i = self._nombre(lambda: L.lit(prise, sorte))
            return f"V[{i}].x" if sorte == "VALUE" else f"V[{i}].xyz"
        except (Varie, refus.Refus):
            if not prise.is_linked:
                raise
        q = fils(prise)[0].from_socket
        cle = pile, q.node.name, q.identifier
        if cle not in self._vu:
            f = getattr(self, "e_" + q.node.type.lower(), None)
            if f is None:
                refus.non(f"sa matière emploie un nœud que la carte ne calcule pas ({q.node.name}, {q.node.type})", self.o)
            v, s = f(q.node, q, pile)
            nom = f"x{len(self._lignes)}"
            self._lignes.append(f"let {nom} = {v};")
            self._vu[cle] = nom, s
        v, avant = self._vu[cle]
        if avant == "VALUE" and sorte != "VALUE":
            return f"vec3({v})"
        if avant != "VALUE" and sorte == "VALUE":
            return f"dot({v}, POIDS)" if avant == "RGBA" else f"(({v}.x + {v}.y + {v}.z) / 3.0)"
        return v

    # ---------------------------------------------------------------- d'où viennent les valeurs
    def e_attribute(self, n, q, pile):
        nom = n.attribute_name
        if n.attribute_type != "GEOMETRY":
            refus.non(f"attribut de sorte {n.attribute_type}", self.o)
        if nom == "ak_lieu" and self._doux:
            return "vec3(e.cadre.xy, 1.0)", "VECTOR"
        large = 1 if q.name in {"Fac", "Factor"} else 3
        if q.name == "Alpha":
            refus.non(f"opacité portée par sa surface ({nom})", self.o)
        if (nom, large) not in self.places:
            self.places.append((nom, large))
            if sum(k for _n, k in self.places) > PLACES:
                refus.non("trop de valeurs portées par sa surface", self.o)
        i = 0
        for a, k in self.places:
            if (a, k) == (nom, large):
                break
            i += k
        c = [f"e.{'abc'[j // 4]}.{'xyzw'[j % 4]}" for j in range(i, i + large)]
        return (c[0], "VALUE") if large == 1 else (f"vec3({', '.join(c)})", "RGBA" if q.type == "RGBA" else "VECTOR")

    def e_tex_coord(self, n, q, pile):
        if q.name == "Window":
            self.bruite = True
            return "e.fenetre", "VECTOR"
        v = {"UV": "e.uv", "Generated": "e.cadre", "Object": "e.ou"}.get(q.name)
        if v is None or q.name == "Object" and n.object not in {None, self.o}:
            refus.non(f"sa matière se place selon autre chose que le calque ({q.name})", self.o)
        return v, "VECTOR"

    def _source(self, cle):
        if cle not in self._sources:
            if len(self._sources) >= SOURCES:
                refus.non("trop d'images dans sa matière", self.o)
            self._sources[cle] = len(self._sources)
            self.images.append(cle)
        return self._sources[cle]

    def _vue(self, n):
        """Le nœud qui montre déjà cette image, au même moment : elle ne s'envoie qu'une fois"""
        def meme(m):
            if m.image != n.image:
                return False
            anime = f'nodes["{m.name}"].image_user.frame_offset' in L, f'nodes["{n.name}"].image_user.frame_offset' in L
            return n.image.source not in lit_video.SORTES or anime[0] == anime[1] and lit_video.numero(m) == lit_video.numero(n)
        L = refus.courbes(n.id_data)
        return next((c for c in self.images if c != "avant" and meme(n.id_data.nodes[c[1]])), (n.id_data.name, n.name, n.image))

    def e_tex_image(self, n, q, pile):
        i = n.image
        if i is None or i.is_float or i.colorspace_settings.name != "sRGB" or n.extension not in BORDS or n.projection != "FLAT":
            refus.non("image d'une sorte que la carte ne lit pas ici", self.o)
        uv = self.lit(n.inputs[0], "VECTOR", pile) if n.inputs[0].is_linked else "e.uv"
        k = self._source(self._vue(n))
        cle = pile, n.name, "lue", uv
        if cle not in self._vu:
            nom = f"x{len(self._lignes)}"
            self._lignes.append(f"let {nom} = lis({k}u, {uv}, {BORDS[n.extension]}u, {'true' if n.interpolation == 'Closest' else 'false'});")
            self._vu[cle] = nom, "RGBA"
        nom = self._vu[cle][0]
        return (f"{nom}.a", "VALUE") if q.name == "Alpha" else (f"{nom}.rgb", "RGBA")

    def e_repeat_output(self, n, q, pile):
        """Le flou fin d'une image : la matière d'avant se calcule d'abord, nette, puis se relit tout autour"""
        cle = pile, n.name, "lue"
        if cle not in self._vu:
            F = lit_flou_image.suite(self.o)
            t = lit_flou_image.lue(n)
            debut = next((x for x in n.id_data.nodes if x.type == "REPEAT_INPUT" and x.paired_output == n), None)
            if not F or t is None or debut is None or self.sans is not None or self.avant is not None:
                refus.non("boucle que l'essai ne lit pas", self.o)
            prop = refus.kit("fx_pile").prop
            sans = {prop(i, k) for i, _s in F for k in ("rayon", "rot", "zoom")}
            self.avant = Recette(self.o, self.marques, n.inputs["Couleur"], [n.inputs["Transparence"]], "brute", sans=sans)
            self.flou = [i for i, s in F if s == "blur"], t.extension != "CLIP"
            k, fois = self._source("avant"), self._nombre(lambda: debut.inputs[0].default_value)
            nom = f"x{len(self._lignes)}"
            self._lignes.append(f"let {nom} = {self._tourne(k, t, [f for f in F if f[1] != 'blur'])} * V[{fois}].x;")
            self._vu[cle] = nom, "RGBA"
        nom = self._vu[cle][0]
        return (f"{nom}.a", "VALUE") if q.name == "Transparence" else (f"{nom}.rgb", "VECTOR")

    def _tourne(self, k, t, F):
        """Les flous directionnels ou en rotation : la moyenne de lectures le long de leur chemin"""
        bord = min(1, BORDS.get(t.extension, 1))
        if not F:
            return f"lis({k}u, e.uv, {bord}u, false)"
        if len(F) not in TOURS:
            refus.non("trop de flous à la suite", self.o)
        o, prop = self.o, refus.kit("fx_pile").prop
        taille = self._nombre(lambda: (t.image.size[0] or 1920, t.image.size[1] or 1080))
        L, n = ["fn flou(depart: vec3<f32>) -> vec4<f32> {", "    var s = vec4(0.0);", f"    let t = V[{taille}].xy;", "    let u0 = depart.xy;"], TOURS[len(F)]
        for j, (i, sorte) in enumerate(F):
            pas = f"    for (var i{j} = 0; i{j} < {n}; i{j} += 1) {{ let r{j} = (f32(i{j}) + 0.5) / {n}.0 - 0.5;"
            if sorte == "dblur":
                v = self._nombre(lambda i=i: (o[prop(i, "rayon")] * 2 * math.sin(math.radians(o[prop(i, "angle")])), o[prop(i, "rayon")] * 2 * math.cos(math.radians(o[prop(i, "angle")]))))
                L.append(f"{pas} let u{j + 1} = u{j} + r{j} * V[{v}].xy / t;")
            else:
                v = self._nombre(lambda i=i: (o[prop(i, "x")], -o[prop(i, "y")], math.radians(o[prop(i, "rot")]), o[prop(i, "zoom")] * .01))
                L.append(f"{pas} let m{j} = V[{v}].xy / t + 0.5; let q{j} = (u{j} - m{j}) * t; let c{j} = cos(r{j} * V[{v}].z); let d{j} = sin(r{j} * V[{v}].z);"
                         f" let u{j + 1} = vec2(q{j}.x * c{j} - q{j}.y * d{j}, q{j}.x * d{j} + q{j}.y * c{j}) * (1.0 + r{j} * V[{v}].w) / t + m{j};")
        L += [f"    s += lis({k}u, vec3(u{len(F)}, 0.0), {bord}u, false);", "    " + "}" * len(F), f"    return s / {n ** len(F)}.0;", "}"]
        self.fonctions += L
        return "flou(e.uv)"

    def e_repeat_input(self, n, q, pile):
        return ("0.0", "VALUE") if q.type != "VECTOR" else ("vec3(0.0)", "VECTOR")

    def e_group(self, n, q, pile):
        s = next((x for x in n.node_tree.nodes if x.type == "GROUP_OUTPUT" and x.is_active_output), None)
        if s is None:
            refus.non("groupe sans sortie", self.o)
        sorte = "VECTOR" if q.type not in {"VALUE", "INT", "BOOLEAN", "RGBA"} else "RGBA" if q.type == "RGBA" else "VALUE"
        return self.lit(next(x for x in s.inputs if x.identifier == q.identifier), sorte, (*pile, n)), sorte

    def e_group_input(self, n, q, pile):
        sorte = "RGBA" if q.type == "RGBA" else "VECTOR" if q.type == "VECTOR" else "VALUE"
        return self.lit(next(x for x in pile[-1].inputs if x.identifier == q.identifier), sorte, pile[:-1]), sorte

    # ---------------------------------------------------------------- le hasard
    def e_tex_white_noise(self, n, q, pile):
        if self.sans is not None and n.inputs[0].is_linked:             # le tirage d'un flou, que la matière nette n'emploie pas
            return ("0.5", "VALUE") if q.type == "VALUE" else ("vec3(0.5)", "RGBA")
        d = int(n.noise_dimensions[0])
        self.nette = True
        p = self.lit(n.inputs[0], "VECTOR", pile) if d > 1 else ""
        w = self.lit(n.inputs[1], "VALUE", pile) if d in {1, 4} else ""
        k = {1: w, 2: f"{p}.xy", 3: p, 4: f"vec4({p}, {w})"}[d]
        return (f"h{d}({k})", "VALUE") if q.type == "VALUE" else (f"hasard{d}({k})", "RGBA")

    def e_tex_noise(self, n, q, pile):
        d = int(n.noise_dimensions[0])
        if d < 3 or n.noise_type != "FBM":
            refus.non("nuages d'une autre sorte", self.o)
        I = {s.name: s for s in n.inputs}
        v = lambda nom: self.lit(I[nom], "VALUE", pile)
        p, e = self.lit(I["Vector"], "VECTOR", pile) if I["Vector"].is_linked else "e.cadre", v("Scale")
        w = v("W") if d == 4 else "0.0"
        couleurs = q.type != "VALUE"
        c = f"nuages(vec4({p}, {w}) * {e}, {'true' if d == 4 else 'false'}, {v('Detail')}, {v('Roughness')}, {v('Lacunarity')}, {v('Distortion')}, {'true' if n.normalize else 'false'}, {'true' if couleurs else 'false'})"
        return (c, "RGBA") if couleurs else (c + ".x", "VALUE")

    def e_tex_voronoi(self, n, q, pile):
        I = {s.name: s for s in n.inputs}
        v = lambda nom: self.lit(I[nom], "VALUE", pile)
        if n.voronoi_dimensions != "3D" or n.feature not in {"F1", "DISTANCE_TO_EDGE"} or n.normalize or n.distance != "EUCLIDEAN" and n.feature == "F1" or I["Detail"].is_linked or I["Detail"].default_value:
            refus.non("cellules d'une autre sorte", self.o)
        self.nette = True
        e = v("Scale")
        p = f"{self.lit(I['Vector'], 'VECTOR', pile) if I['Vector'].is_linked else 'e.cadre'} * {e}, clamp({v('Randomness')}, 0.0, 1.0)"
        if n.feature == "DISTANCE_TO_EDGE":
            return f"bord_cellule({p})", "VALUE"
        c = f"cellule({p})"
        return {"Distance": (c + ".loin", "VALUE"), "Color": (c + ".couleur", "RGBA")}.get(q.name) or (f"divise3({c}.place, vec3({e}))", "VECTOR")

    # ---------------------------------------------------------------- ce qu'on en fait
    def e_math(self, n, q, pile):
        if n.operation not in MATHS:
            refus.non(f"calcul que la carte ne fait pas ici ({n.operation})", self.o)
        self.nette |= n.operation in NETS
        v = MATHS[n.operation].format(*(self.lit(s, "VALUE", pile) for s in n.inputs[:MATHS[n.operation].count("{}")]))
        return (f"clamp({v}, 0.0, 1.0)" if n.use_clamp else v), "VALUE"

    def e_vect_math(self, n, q, pile):
        k = n.operation
        a = self.lit(n.inputs[0], "VECTOR", pile)
        if k == "SCALE":
            return f"({a} * {self.lit(n.inputs['Scale'], 'VALUE', pile)})", "VECTOR"
        if k == "LENGTH":
            return f"length({a})", "VALUE"
        if k in {"DISTANCE", "DOT_PRODUCT"}:
            return f"{'distance' if k == 'DISTANCE' else 'dot'}({a}, {self.lit(n.inputs[1], 'VECTOR', pile)})", "VALUE"
        if k not in VECTEURS:
            refus.non(f"calcul que la carte ne fait pas ici ({k})", self.o)
        return VECTEURS[k].format(a, *(self.lit(s, "VECTOR", pile) for s in n.inputs[1:VECTEURS[k].count("{}")])), "VECTOR"

    def e_vector_rotate(self, n, q, pile):
        if n.rotation_type != "Z_AXIS" or n.invert:
            refus.non("rotation d'une autre sorte", self.o)
        p, m, t = self.lit(n.inputs["Vector"], "VECTOR", pile), self.lit(n.inputs["Center"], "VECTOR", pile), self.lit(n.inputs["Angle"], "VALUE", pile)
        return f"pivote({p}, {m}, {t})", "VECTOR"

    def e_mix(self, n, q, pile):
        a, b, sorte = {"FLOAT": (2, 3, "VALUE"), "VECTOR": (4, 5, "VECTOR"), "RGBA": (6, 7, "RGBA")}.get(n.data_type, (0, 0, ""))
        if not sorte or n.data_type == "VECTOR" and n.factor_mode != "UNIFORM" or sorte == "RGBA" and n.blend_type not in {"MIX", "ADD", "MULTIPLY"}:
            refus.non(f"mélange que la carte ne fait pas ici ({n.data_type})", self.o)
        k = n.inputs[0].default_value if not n.inputs[0].is_linked else None
        if k in (0.0, 1.0) and (sorte != "RGBA" or n.blend_type == "MIX"):
            v = self.lit(n.inputs[b if k else a], sorte, pile)
        else:
            a, b = self.lit(n.inputs[a], sorte, pile), self.lit(n.inputs[b], sorte, pile)
            if sorte == "RGBA" and n.blend_type != "MIX":
                b = f"({a} {'+' if n.blend_type == 'ADD' else '*'} {b})"
            k = self.lit(n.inputs[0], "VALUE", pile)
            v = f"mix({a}, {b}, {f'clamp({k}, 0.0, 1.0)' if n.clamp_factor else k})"
        return (f"clamp({v}, vec3(0.0), vec3(1.0))" if sorte == "RGBA" and n.clamp_result else v), sorte

    def e_clamp(self, n, q, pile):
        v, a, b = (self.lit(s, "VALUE", pile) for s in n.inputs[:3])
        return f"min(max({v}, {a}), {b})", "VALUE"

    def e_gamma(self, n, q, pile):
        return f"gamma3({self.lit(n.inputs[0], 'RGBA', pile)}, {self.lit(n.inputs[1], 'VALUE', pile)})", "RGBA"

    def e_hue_sat(self, n, q, pile):
        k = (self.lit(n.inputs[x], "VALUE", pile) for x in ("Hue", "Saturation", "Value", "Fac"))
        return f"teinte({self.lit(n.inputs['Color'], 'RGBA', pile)}, {', '.join(k)})", "RGBA"

    def e_brightcontrast(self, n, q, pile):
        c, l, k = self.lit(n.inputs[0], "RGBA", pile), self.lit(n.inputs[1], "VALUE", pile), self.lit(n.inputs[2], "VALUE", pile)
        return f"max({c} * (1.0 + {k}) + ({l} - {k} * 0.5), vec3(0.0))", "RGBA"

    def e_invert(self, n, q, pile):
        c = self.lit(n.inputs["Color"], "RGBA", pile)
        return f"mix({c}, 1.0 - {c}, {self.lit(n.inputs['Fac'], 'VALUE', pile)})", "RGBA"

    def e_rgbtobw(self, n, q, pile):
        return f"dot({self.lit(n.inputs[0], 'RGBA', pile)}, POIDS)", "VALUE"

    def e_sepxyz(self, n, q, pile):
        return f"{self.lit(n.inputs[0], 'VECTOR', pile)}.{'xyz'[list(n.outputs).index(q)]}", "VALUE"

    def e_separate_color(self, n, q, pile):
        if n.mode != "RGB":
            refus.non("couleur séparée autrement qu'en rouge, vert et bleu", self.o)
        return f"{self.lit(n.inputs[0], 'RGBA', pile)}.{'xyz'[list(n.outputs).index(q)]}", "VALUE"

    def e_combxyz(self, n, q, pile):
        return f"vec3({', '.join(self.lit(s, 'VALUE', pile) for s in n.inputs[:3])})", "VECTOR"

    def e_combine_color(self, n, q, pile):
        if n.mode != "RGB":
            refus.non("couleur composée autrement qu'en rouge, vert et bleu", self.o)
        return self.e_combxyz(n, q, pile)[0], "RGBA"

    def e_valtorgb(self, n, q, pile):
        r, t = n.color_ramp, self.lit(n.inputs[0], "VALUE", pile)
        if q.name == "Alpha":
            refus.non("dégradé dont l'opacité sert", self.o)
        if r.color_mode == "RGB" and r.interpolation in {"LINEAR", "CONSTANT"}:
            P = [e.position for e in r.elements]
            self.nette |= r.interpolation == "CONSTANT" or any(b - a < .05 for a, b in zip(P, P[1:]))
            i = self._nombre(lambda: [(*tuple(e.color)[:3], e.position) for e in r.elements], len(P)) if len(P) > 1 else self._nombre(lambda: (*tuple(r.elements[0].color)[:3], 0))
            return f"degrade({i}u, {len(P)}u, {t}, {'true' if r.interpolation == 'CONSTANT' else 'false'})", "RGBA"
        i = self._nombre(lambda: [tuple(r.evaluate(j / 255))[:3] for j in range(256)], 256)
        return f"table({i}u, 256u, {t}).rgb", "RGBA"

    def e_curve_rgb(self, n, q, pile):
        """La courbe qui vaut pour toutes les couleurs, puis celle de chacune"""
        m = n.mapping
        c, k = self.lit(n.inputs["Color"], "RGBA", pile), self.lit(n.inputs["Fac"], "VALUE", pile)

        def courbes():
            m.initialize()
            return [[m.evaluate(m.curves[j], i / 255) for j in range(4)] for i in range(256)]
        i = self._nombre(courbes, 256)
        t = f"courbes({i}u, {c})"
        return f"mix({c}, {t}, {k})", "RGBA"

    def e_map_range(self, n, q, pile):
        if n.data_type != "FLOAT" or n.interpolation_type not in {"LINEAR", "SMOOTHSTEP"}:
            refus.non("changement d'échelle que la carte ne fait pas ici", self.o)
        self.nette = True
        v, a, b, c, d = (self.lit(s, "VALUE", pile) for s in n.inputs[:5])
        k = f"divise({v} - {a}, {b} - {a})"
        k = f"clamp({k}, 0.0, 1.0)" if n.clamp or n.interpolation_type == "SMOOTHSTEP" else k
        if n.interpolation_type == "SMOOTHSTEP":
            k = f"smoothstep(0.0, 1.0, {k})"
        return f"({c} + ({d} - {c}) * {k})", "VALUE"
