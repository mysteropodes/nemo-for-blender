"""Écrit vello_shaders/shader/shared/nemo_modes.wgsl depuis nemo_kit/fusion_modes.py : les formules des modes de fusion ne sont écrites qu'une fois, dans le kit.
python3 fabrique_modes.py            : écrit le fichier
python3 fabrique_modes.py verifie    : sort avec 1 s'il n'est plus à jour"""
import importlib.util
import os
import sys

ICI = os.path.dirname(os.path.abspath(__file__))
VERS = os.path.join(ICI, "vello_shaders", "shader", "shared", "nemo_modes.wgsl")
DEUX = {"ADD": "{} + {}", "SUBTRACT": "{} - {}", "MULTIPLY": "{} * {}", "DIVIDE": "{} / {}", "MINIMUM": "min({}, {})", "MAXIMUM": "max({}, {})", "POWER": "pow({}, {})",
        "LESS_THAN": "select(0.0, 1.0, {} < {})", "ABSOLUTE": "abs({})", "SQRT": "sqrt(max({}, 0.0))", "FRACT": "fract({})"}

# les modes du moteur, après ceux du kit : ce qu'il faut pour une lueur et pour composer des masques
PLUS = (("LUMIERE", "vec4(A.rgb + S.rgb, A.a)"), ("GARDE", "A * S.a"), ("PERCE", "A * (1.0 - S.a)"), ("PLUS_GRAND", "max(A, S)"), ("UN_SEUL", "A * (1.0 - S.a) + S * (1.0 - A.a)"))


def modes():
    s = importlib.util.spec_from_file_location("fusion_modes", os.path.join(ICI, "..", "nemo_kit", "fusion_modes.py"))
    m = importlib.util.module_from_spec(s)
    s.loader.exec_module(m)
    return m


class Lignes:
    """Tient la place des nœuds du kit : chaque calcul devient une ligne de nuanceur"""

    def __init__(self):
        self.faites, self.rang = {}, []

    def math(self, nom, *valeurs):
        e = DEUX[nom].format(*(v if isinstance(v, str) else repr(float(v)) for v in valeurs))
        if e not in self.faites:                        # deux fois le même calcul : une seule ligne
            self.faites[e] = f"t{len(self.rang)}"
            self.rang.append(e)
        return self.faites[e]


def fonction(M, rang, mode):
    n = Lignes()
    dit = lambda v: v if isinstance(v, str) else repr(float(v))
    seul, garde = (f"vec4({', '.join(map(dit, [*R, O]))})" for R, O in (M.run(q, ["A.r", "A.g", "A.b"], "A.a", ["S.r", "S.g", "S.b"], "S.a", ["p.x", "p.y", 0.0], n) for q in (mode, mode + "+")))
    corps = "\n".join(f"    let t{i} = {e};" for i, e in enumerate(n.rang))
    return f"// {mode}\nfn nemo_mode_{rang}(A: vec4<f32>, S: vec4<f32>, p: vec2<f32>, garde: bool) -> vec4<f32> {{\n{corps}\n    return select({seul}, {garde}, garde);\n}}\n"


def texte():
    M = modes()
    T = ["// Fait par fabrique_modes.py depuis nemo_kit/fusion_modes.py. Ne pas corriger ici.",
         "// A : ce qui est déjà fondu, S : le calque ; tous deux linéaires et multipliés par leur opacité. p : le pixel de la compo.",
         "// garde : la transparence de ce qui est dessous ne change pas (dans le kit, un mode suivi d'un « + »).\n"]
    T += [fonction(M, i, m) for i, m in enumerate(M.ORDER)]
    T.append("fn nemo_fond(A: vec4<f32>, S: vec4<f32>, mode: u32, p: vec2<f32>, garde: bool) -> vec4<f32> {\n    if mode == 0u && garde { return nemo_mode_0(A, S, p, true); }\n    switch mode {")
    T += [f"        case {i}u: {{ return nemo_mode_{i}(A, S, p, garde); }}" for i, _m in enumerate(M.ORDER) if i]
    T += [f"        case {len(M.ORDER) + i}u: {{ return {e}; }} // {nom}" for i, (nom, e) in enumerate(PLUS)]
    T.append("        default: { return A * (1.0 - S.a) + S; }\n    }\n}\n")
    return "\n".join(T)


if __name__ == "__main__":
    t = texte()
    if "verifie" in sys.argv:
        with open(VERS, encoding="utf-8") as f:
            juste = f.read() == t
        print("à jour" if juste else "nemo_modes.wgsl n'est plus à jour : python3 fabrique_modes.py")
        sys.exit(not juste)
    with open(VERS, "w", encoding="utf-8") as f:
        f.write(t)
