"""Lire les matières des modèles 3D importés, pour le moteur 3D de l'aperçu : celles que fabrique un fichier .glb, .fbx ou .obj.
Ce qui n'est pas reconnu est refusé, avec sa raison : Blender dessine alors la compo."""
import numpy as np
import bpy
from . import refus_2d as refus
from .moteur_3d import MATIERE
from .noeuds_fils import fils

ZERO = ("Transmission Weight", "Subsurface Weight", "Coat Weight", "Sheen Weight", "Thin Film Thickness", "Anisotropic")
BORDS = {"REPEAT": 0, "EXTEND": 1}
CLARTE = 4                                              # le « canal » d'un nombre tiré des trois couleurs à la fois
COULEUR, RUGUEUX, METAL, RELIEF, EMISSION, OPACITE = range(6)            # les images d'une matière, dans l'ordre du moteur


class Source:
    """Une image lue par une matière : laquelle, où, et lequel de ses canaux"""

    def __init__(self, n, canal=CLARTE):
        self.noeud, self.canal, self.image = n, canal, n.image

    def prise(self, o):
        """Huit nombres : de l'endroit du dépliage à celui de l'image, ses bords, son canal"""
        n = self.noeud
        if n.projection != "FLAT" or n.extension not in BORDS or n.interpolation not in {"Linear", "Cubic", "Smart", "Closest"}:
            refus.non("une image posée d'une façon particulière", o)
        M = _place(n.inputs[0], o)
        return [*M[0], BORDS[n.extension] + 2 * (n.interpolation == "Closest"), *M[1], self.canal]


def _place(prise, o):
    """Du dépliage à l'image, sur deux lignes"""
    M = np.eye(3)[:2]
    if not prise.is_linked:
        return M
    l = fils(prise)[0]
    n = l.from_node
    if n.type == "REROUTE":
        return _place(n.inputs[0], o)
    if n.type == "UVMAP" and not n.from_instancer and n.uv_map in ("", "UVMap") or n.type == "TEX_COORD" and l.from_socket.name == "UV":
        return M
    if n.type != "MAPPING" or n.vector_type != "POINT" or any(q.is_linked for q in n.inputs[1:]):
        refus.non("une image posée autrement que par le dépliage du modèle", o)
    (x, y, _z), r, (a, b, _c) = (n.inputs[k].default_value for k in ("Location", "Rotation", "Scale"))
    if abs(r[0]) + abs(r[1]) > 1e-6:
        refus.non("une image penchée dans sa matière", o)
    c, s = np.cos(r[2]), np.sin(r[2])
    A = np.array([[c * a, -s * b, x], [s * a, c * b, y], [0, 0, 1]])
    return (A @ np.vstack([_place(n.inputs["Vector"], o), (0, 0, 1)]))[:2]


# ---------------------------------------------------------------- une valeur : un nombre, et l'image qui le multiplie
def _amont(prise):
    """Le nœud qui entre dans cette prise, et par où il sort, ou (None, None)"""
    while prise.is_linked and not fils(prise)[0].is_muted:
        s = fils(prise)[0].from_socket
        if s.node.type != "REROUTE":
            return s.node, s
        prise = s.node.inputs[0]
    return None, None


def couleur(prise, o):
    """→ (rouge, vert, bleu), Source ou None"""
    n, s = _amont(prise)
    if n is None:
        v = prise.default_value
        return np.array(v[:3] if hasattr(v, "__len__") else [v] * 3), None
    if n.type == "TEX_IMAGE" and s.name == "Color":
        return np.ones(3), Source(n)
    if n.type == "RGB":
        return np.array(s.default_value[:3]), None
    if n.type == "MIX" and n.data_type == "RGBA" and n.blend_type == "MULTIPLY" and not n.clamp_result:
        f, L = nombre(n.inputs[0], o), [couleur(q, o) for q in n.inputs if q.enabled and q.type == "RGBA"]
        if f[1] is None and abs(f[0] - 1) < 1e-6 and sum(x is not None for _c, x in L) < 2:
            return L[0][0] * L[1][0], L[0][1] or L[1][1]
    return refus.non(f"matière particulière ({n.bl_label})", o)


def nombre(prise, o):
    """→ (nombre, Source ou None, seuil ou None) ; avec un seuil, c'est tout ou rien de part et d'autre"""
    n, s = _amont(prise)
    if n is None:
        v = prise.default_value
        return (float(np.dot(v[:3], (.2126, .7152, .0722))) if hasattr(v, "__len__") else float(v)), None, None
    if n.type == "TEX_IMAGE":
        return 1.0, Source(n, 3 if s.name == "Alpha" else CLARTE), None
    if n.type == "VALUE":
        return float(s.default_value), None, None
    if n.type == "SEPARATE_COLOR" and n.mode == "RGB":
        c, x = couleur(n.inputs[0], o)
        k = list(n.outputs).index(s)
        return float(c[k]), x and Source(x.noeud, k), None
    if n.type == "ATTRIBUTE" and n.attribute_type == "OBJECT" and n.attribute_name in o:
        return float(o[n.attribute_name]), None, None
    if n.type == "MATH":
        out = _calcul(n, o)
        if out and not n.use_clamp:
            return out
        if out and 0 <= out[0] and (out[0] <= 1 or out[1] is None):       # ce qui multiplie une image de 0 à 1 y reste
            return min(1.0, out[0]), *out[1:]
    return refus.non(f"matière particulière ({n.bl_label})", o)


def _calcul(n, o):
    """Un calcul simple, ou un arrondi, qui fait un tout ou rien"""
    (a, x, u), (b, y, v) = (nombre(q, o) for q in n.inputs[:2])
    if u is not None or v is not None:
        return None
    if n.operation == "MULTIPLY" and not (x and y):
        return a * b, x or y, None
    if n.operation == "ROUND":
        return a, x, .5
    if n.operation == "GREATER_THAN" and y is None:
        return a, x, b
    if x is None and y is None and n.operation in refus.CALCULS:
        return refus.CALCULS[n.operation](a, b), None, None
    return None


def _opacite(prise, o):
    """Avec le tout ou rien que le format .glb appelle « MASK »"""
    n, _s = _amont(prise)
    if n is not None and n.type == "MATH" and n.operation == "SUBTRACT":                     # 1 - (opacité < seuil)
        q, _t = _amont(n.inputs[1])
        un = nombre(n.inputs[0], o) if not n.inputs[0].is_linked else (0,)
        if q is not None and q.type == "MATH" and q.operation == "LESS_THAN" and un[0] == 1 and not q.inputs[1].is_linked:
            a, x, _u = nombre(q.inputs[0], o)
            return a, x, float(q.inputs[1].default_value)
    return nombre(prise, o)


# ---------------------------------------------------------------- une matière
def principale(m, o):
    """Le nœud qui fait toute la matière"""
    s = m.node_tree.get_output_node("EEVEE") if m.node_tree else None
    if s is None or s.inputs["Displacement"].is_linked or s.inputs["Volume"].is_linked:
        refus.non("matière sans surface, ou qui la déplace", o)
    n, _s = _amont(s.inputs["Surface"])
    if n is None or n.type != "BSDF_PRINCIPLED":
        refus.non("matière faite d'autres nœuds que ceux d'un fichier importé", o)
    return n


def _relief(n, o):
    q, _s = _amont(n.inputs["Normal"])
    if q is None:
        return 0.0, None
    if q.type != "NORMAL_MAP" or q.space != "TANGENT" or q.uv_map not in ("", "UVMap") or getattr(q, "convention", "OPENGL") != "OPENGL":
        refus.non("relief particulier", o)
    (f, a, _u), (c, x) = nombre(q.inputs["Strength"], o), couleur(q.inputs["Color"], o)
    if a or x is None or abs(c - 1).max() > 1e-6:
        refus.non("relief particulier", o)
    return f, x


def _face(n, o):
    """Ce que la matière reflète quand on la regarde de face"""
    (i, a, _u), (l, b, _v), (t, c) = nombre(n.inputs["IOR"], o), nombre(n.inputs["Specular IOR Level"], o), couleur(n.inputs["Specular Tint"], o)
    if a or b or c or abs(t - 1).max() > 1e-3:
        refus.non("reflet teinté, ou réglé par une image", o)
    return min(1.0, ((i - 1) / (i + 1)) ** 2 * 2 * max(l, 0.0))


def lis(m, o):
    """→ (ce qu'en demande le moteur, ses six images). o : le calque, dont la matière peut lire les réglages"""
    out, L = np.zeros((), MATIERE), [None] * 6
    out["seuil"], out["prises"] = -1, [[1, 0, 0, 0, 0, 1, 0, 0]] * 6
    if m is None:
        out["couleur"], out["reste"] = (.8, .8, .8, 1), (.5, 0, 0, .04)
        return out, L
    n = principale(m, o)
    for k in ZERO:
        q = n.inputs.get(k)
        if q is not None and (q.is_linked or abs(q.default_value) > 1e-4):
            refus.non(f"matière particulière ({k})", o)
    c, L[COULEUR] = couleur(n.inputs["Base Color"], o)
    e, L[EMISSION] = couleur(n.inputs["Emission Color"], o)
    f, x, _u = nombre(n.inputs["Emission Strength"], o)
    r, L[RUGUEUX], _u = nombre(n.inputs["Roughness"], o)
    me, L[METAL], _v = nombre(n.inputs["Metallic"], o)
    a, L[OPACITE], seuil = _opacite(n.inputs["Alpha"], o)
    re, L[RELIEF] = _relief(n, o)
    if x is not None:
        refus.non("éclat réglé par une image", o)
    if f == 0 or not e.any():
        e, L[EMISSION] = e * 0, None
    out["couleur"], out["emission"], out["reste"] = (*c, a), (*(e * f), 0), (r, me, re, _face(n, o))
    out["devant"] = m.use_backface_culling
    if seuil is not None:
        out["seuil"] = seuil
        if L[OPACITE] is None:                          # la même partout
            out["couleur"][3], out["seuil"] = float(a >= seuil), -1
    for i, s in enumerate(L):
        if s is not None:
            verifie(s.image, o)
            out["prises"][i] = s.prise(o)
    return out, L


def silhouette(m, o):
    """Ce que voit une lampe d'un calque à plat : là où il est opaque"""
    out, L = lis(None, o)
    if m is not None:
        out["couleur"][3], L[OPACITE], seuil = _opacite(principale(m, o).inputs["Alpha"], o)
        out["seuil"] = -1 if seuil is None else seuil
        if L[OPACITE]:
            verifie(L[OPACITE].image, o)
            out["prises"][OPACITE] = L[OPACITE].prise(o)
    return out, L


def vive(m):
    """Cette matière change-t-elle d'une image à l'autre ?"""
    return m is not None and bool(refus.courbes(m) or refus.courbes(m.node_tree) or any(n.type == "ATTRIBUTE" for n in m.node_tree.nodes))


# ---------------------------------------------------------------- ses images
def verifie(i, o):
    if i is None or i.source not in {"FILE", "GENERATED"} or not i.size[0] or i.channels not in (3, 4, 1):
        refus.non("une image absente, ou une vidéo", o)
    if i.is_float or i.colorspace_settings.name not in {"sRGB", "Non-Color"}:
        refus.non("une image dans un espace de couleur particulier", o)


def vraie(i):
    return i.colorspace_settings.name == "sRGB"


def octets(i):
    """(hauteur, largeur, 4), première ligne en haut"""
    l, h = i.size
    p = np.empty(l * h * i.channels, np.float32)
    i.pixels.foreach_get(p)
    p = (p.reshape(h, l, i.channels)[::-1] * 255 + .5).astype(np.uint8)
    if i.channels == 4:
        return p
    out = np.full((h, l, 4), 255, np.uint8)
    out[..., :3] = p[..., :3]
    return out


def signe(i):
    """De quoi savoir si c'est encore la même image"""
    return i.session_uid, tuple(i.size), i.colorspace_settings.name, i.filepath, i.packed_file.size if i.packed_file else 0, i.is_dirty


def du_calque(o):
    """Les matières du calque d'un modèle, sous l'opacité qu'y ajoute le kit → (matières, opacité). Un effet de matière les change trop"""
    k = refus.kit("matiere3d")
    M, a = [], 1.0
    for s in o.material_slots:
        m = s.material
        if m is not None and k.RECETTE in m:
            if "+" in m[k.RECETTE] or m.get(k.DE) is None:
                refus.non("un effet change sa matière", o)
            m = m[k.DE]
        M.append(m if isinstance(m, bpy.types.Material) else None)
    if k.OPA in o:
        a = min(1.0, max(0.0, o[k.OPA] / 100))
    return M, a * (1 - o.get(k.VOILE, 0.0)) * (1 - o.get("ak_trans", 0.0))
