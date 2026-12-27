"""Une image sur les traits d'un dessin : répétée ou étirée le long du trait, ou tamponnée à chaque point. Ses creux laissent voir à travers ; la couleur reste celle du trait, sauf si l'image garde les siennes.
Chaque trait porte le numéro de sa texture et sa pose. L'image est rangée dans le projet, et tout passe par des nœuds de Blender : le fichier donne le même dessin sans le kit.
Un dessin sans texture garde l'affichage d'avant (paint.py), au nœud près."""
import math
import os
import tempfile
import zlib
import bpy
import numpy as np
from . import brosse_mines as mines, brosse_motifs as motifs, fx_geo, paint, rangement
from .net import Net

NUM, POSE, SORTE = "pot_tex", "pot_tex_pose", "pot_tex_sorte"      # sur le trait : numéro de la texture (0 : aucune) ; (pas, départ, angle), en unités du dessin ; (force, 2 / la hauteur de l'image en unités du dessin, 0 : elle tient entière dans le trait et ses bouts sont francs, hauteur sur largeur)
GROUP, CLE, IMG, STAGE = "Encre et textures", "ak_tex", "Texture · ", "AK Texture "
CROISE, MINE = "Encre et mines", "ak_tex_mine"            # l'affichage d'un calque qui porte une mine : ses traits se voient l'un à travers l'autre ; sur l'image : c'est une mine
MIENNE, COTE, GRAIN = "@", 1024, 64                     # devant le nom d'une image à soi ; son plus grand côté ; hauteur d'une matière, en pixels de la compo
_lues = {}


# ---------------------------------------------------------------- les images
def reserve():
    """Le dossier des images à soi, à part des projets"""
    return rangement.dossier("textures")


def miennes():
    return sorted(os.path.splitext(n)[0] for n in os.listdir(reserve()) if n.endswith(".png"))


def _lit(path):
    """(hauteur, largeur, 4) d'un fichier d'image, ligne du bas d'abord"""
    im = bpy.data.images.load(path, check_existing=False)
    try:
        w, h = im.size
        if not w or not h:
            raise RuntimeError(path)
        k = min(1, COTE / max(w, h))
        if k < 1:
            im.scale(max(1, round(w * k)), max(1, round(h * k)))
        a = np.empty(im.size[0] * im.size[1] * 4, np.float32)
        im.pixels.foreach_get(a)
        return a.reshape(im.size[1], im.size[0], 4)
    finally:
        bpy.data.images.remove(im)


def garde(path):
    """Ajoute une image aux siennes → le nom à donner à la brosse"""
    a = _lit(path)
    n = _propre(os.path.splitext(os.path.basename(path))[0])
    k, i = n, 2
    while os.path.exists(os.path.join(reserve(), k + ".png")):
        k, i = f"{n} {i}", i + 1
    im = _image("AK garde", a)
    try:
        im.filepath_raw, im.file_format = os.path.join(reserve(), k + ".png"), "PNG"
        im.save()
    finally:
        bpy.data.images.remove(im)
    return MIENNE + k


def oublie(n):
    """Enlève une image de la réserve : les projets gardent la leur"""
    p = os.path.join(reserve(), n[1:] + ".png")
    if n[1:] in miennes():
        os.remove(p)


def donne(n):
    """Une image à soi, pour un fichier de brosses → son contenu, ou None"""
    if n[1:] not in miennes():
        return None
    with open(os.path.join(reserve(), n[1:] + ".png"), "rb") as f:
        return f.read()


def recoit(n, octets):
    """L'image d'une brosse reçue : la même est déjà là, on s'en sert ; sinon elle entre dans la réserve → son nom"""
    if octets[:8] != b"\x89PNG\r\n\x1a\n" or len(octets) > 16 << 20:
        raise ValueError(n)
    for m in miennes():
        if donne(MIENNE + m) == octets:
            return MIENNE + m
    with tempfile.TemporaryDirectory() as d:
        p = os.path.join(d, _propre(n[1:]) + ".png")
        with open(p, "wb") as f:
            f.write(octets)
        return garde(p)


def _propre(n):
    return "".join(c for c in n if c.isprintable() and c not in '\\/:*?"<>|').strip(" .")[:40] or "Image"


def _image(name, a):
    im = bpy.data.images.new(name, a.shape[1], a.shape[0], alpha=True)
    im.pixels.foreach_set(np.ascontiguousarray(a, np.float32).ravel())
    im.update()
    return im


def coloree(b):
    """L'image garde-t-elle ses couleurs ? Celles du kit n'en ont pas"""
    return bool(b["image_couleur"]) and b["image"][:1] == MIENNE


def pixels(b):
    """(hauteur, largeur, 4), ligne du bas d'abord : l'encre est dans la transparence. None : cette image n'est plus là"""
    n = b["image"]
    if n[:1] != MIENNE:
        e = motifs.encre(n)
        if e is None:
            return None
        e = e[::-1]
        return np.dstack([np.ones_like(e)] * 3 + [1 - e if b["image_inverse"] else e])
    p = os.path.join(reserve(), n[1:] + ".png")
    try:
        k = p, os.stat(p).st_mtime_ns
        if k not in _lues:
            _lues.clear() if len(_lues) > 8 else None
            _lues[k] = _lit(p)
    except (OSError, RuntimeError):
        return None
    a = _lues[k]
    if coloree(b):
        return a
    e = a[..., 3] if a[..., 3].min() < .98 else 1 - a[..., :3] @ np.array((.2126, .7152, .0722), np.float32)      # une image pleine : le noir est l'encre
    return np.dstack([np.ones_like(e)] * 3 + [1 - e if b["image_inverse"] else e])


def numero(b, a):
    """Un numéro qui dit l'image et comment elle se lit : le même dans tous les projets"""
    return zlib.crc32(np.ascontiguousarray(a * 255 + .5).astype(np.uint8).tobytes(), int(coloree(b))) & 0x3FFFFF | 1


def dans_projet(b):
    """L'image de cette brosse, dans le projet → (image, numéro, hauteur sur largeur), ou None"""
    a = pixels(b) if porte(b) else None
    if a is None:
        return None
    k = numero(b, a)
    im = next((i for i in bpy.data.images if i.get(CLE) == k), None)
    if im is None:
        im = _image(IMG + motifs.titre(b["image"]).lstrip(MIENNE), a)
        im[CLE], im["ak_tex_c"] = k, int(coloree(b))
        if b["image"] in motifs.MINES:
            im[MINE] = 1
        im.pack()
    return im, k, a.shape[0] / a.shape[1]


def apercu(b):
    """De quoi montrer la texture dans l'aperçu d'une brosse (brosse_trait.apercu), ou None"""
    a = pixels(b) if porte(b) else None
    return None if a is None else (a[..., 3], b["image_force"] / 100, lambda L: poses(L, b, a.shape[0] / a.shape[1], 5), a.shape[0] / a.shape[1])


# ---------------------------------------------------------------- les traits
def porte(b):
    return bool(b.get("image")) and b["sorte"] != "FILL"


def droits(b):
    """Le motif va jusqu'au bout du trait, sans arrondi : un dessin répété ne se coupe pas"""
    return b["image"] in motifs.MOTIFS or mines.grenue(b) or coloree(b)


def _pose_ligne(P, R, b, h, g, haut):
    """(pas, départ) d'une image le long de ce trait. haut : la hauteur de l'image. Rien n'y dépend de la longueur du trait, sauf une image étirée : le motif déjà tracé glisserait"""
    L, bouts = float(np.linalg.norm(np.diff(P, axis=0), axis=1).sum()), (0.0, 0.0) if droits(b) else (float(R[0]), float(R[-1]))
    tout = max(L + sum(bouts), 1e-6)
    if b["image_etire"]:
        return tout, bouts[0]
    if mines.grenue(b):
        haut = 2 ** (round(2 * math.log2(max(haut, 1e-6))) / 2)      # par paliers : le grain ne glisse pas pendant que la main appuie
        pas = max(haut / h * b["image_long"] / 100, 1e-6)
        return pas, g.random() * pas                    # le grain ne recommence pas au même endroit à chaque trait
    if droits(b):
        pas = max(haut / h * b["image_long"] / 100, 1e-6)
        return tout / max(1, round(tout / pas)) if np.allclose(P[0], P[-1]) else pas, 0.0      # sur un tracé fermé, un motif tient un nombre entier de fois
    return max(haut / h, 1e-6), bouts[0] + g.random() * haut / h      # une matière ne recommence pas au même endroit à chaque trait


def poses(L, b, h, seed, unite=1.0, gros=None):
    """Où l'image se pose sur chacun de ces traits → [((pas, départ, angle), part)]. L : [(points, épaisseurs)], y vers le bas ; h : hauteur de l'image sur sa largeur ; unite : pixels de la compo par unité de L ; gros : l'épaisseur du pinceau, sans elle celle du trait.
    part : 2 / la hauteur de l'image, 0 si elle tient entière dans le trait. Le grain d'un papier ne change ni avec la taille du pinceau, ni là où le trait s'affine : un trait fin en montre une bande"""
    g, out = np.random.default_rng(seed + 90), []
    for i, (P, R) in enumerate(L):
        epais = gros if gros and len(P) > 1 else 2 * float(np.max(R))
        haut = epais if droits(b) else max(epais, GRAIN * b["image_long"] / 100 / unite)
        part = 0.0 if droits(b) else max(2 / max(epais if b["image_etire"] else haut, 1e-9), .002)
        if len(P) > 1:
            out.append(((*_pose_ligne(np.asarray(P, float), np.asarray(R, float), b, h, g, haut), 0.0), part))
        else:                                           # un tampon suit le trait, plus ou moins
            d = L[min(i + 1, len(L) - 1)][0][0] - L[max(i - 1, 0)][0][0]
            out.append(((1.0, 0.0 if droits(b) else g.random(), math.atan2(-d[1], d[0]) + g.uniform(-1, 1) * math.pi * b["image_tourne"] / 100), part))
    return out


def pose(dr, n, L, b, seed, unite, gros=None):
    """Donne aux traits qui commencent au rang n la texture de la brosse. L : [(points, épaisseurs)] de chacun, à l'échelle du dessin, y vers le bas ; unite : pixels de la compo par unité du dessin"""
    t = dans_projet(b) if L else None
    if t is None:
        return
    _im, k, h = t
    A = [(dr.attributes.get(m) or dr.attributes.new(m, genre, "CURVE")).data for m, genre in ((NUM, "INT"), (POSE, "FLOAT_VECTOR"), (SORTE, "FLOAT_VECTOR"))]
    for i, (q, part) in enumerate(poses(L, b, h, seed, unite, gros)):
        A[0][n + i].value, A[1][n + i].vector, A[2][n + i].vector = k, q, (b["image_force"] / 100, part, h)


def portees(o):
    """Les numéros des textures que portent les dessins de ce calque"""
    out = set()
    for lay in o.data.layers:
        for f in lay.frames:
            a = f.drawing.attributes.get(NUM)
            if a is not None and len(a.data):
                v = np.empty(len(a.data), np.int32)
                a.data.foreach_get("value", v)
                out |= set(np.unique(v).tolist())
    return out - {0}


# ---------------------------------------------------------------- l'affichage
def body(net, geo, I):
    return paint.body(net, geo, I, _textures)


def body_mines(net, geo, I):
    return paint.body(net, geo, I, lambda n, lines: _textures(n, lines, True))


def _textures(net, lines, croise=False):
    """→ (les traits sans texture, [les rubans, les bouts et les tampons texturés]). Chaque point y sait sa place dans l'image
    croise : les traits se voient l'un à travers l'autre ; un trait simple à demi transparent passe alors en ruban, sans ses ronds qui s'additionneraient"""
    A = lambda n, t: net("GeometryNodeInputNamedAttribute", {"Name": n}, data_type=t).outputs["Attribute"]
    xyz = lambda v: net("ShaderNodeSeparateXYZ", {0: v}).outputs
    near = lambda a, b, op="EQUAL": net("FunctionNodeCompare", {0: a, 1: b}, data_type="FLOAT", operation=op).outputs[0]
    keep = lambda g, name, v, t="FLOAT", d="POINT": net("GeometryNodeStoreNamedAttribute", {"Geometry": g, "Name": name, "Value": v}, data_type=t, domain=d).outputs[0]
    cut = lambda g, sel: net("GeometryNodeSeparateGeometry", {0: g, 1: sel}, domain="CURVE").outputs
    both = lambda a, b: net("FunctionNodeBooleanMath", {0: a, 1: b}, operation="AND").outputs[0]
    num, rad = lambda: A(NUM, "INT"), lambda: A("radius", "FLOAT")

    def dressed(g, u, v):
        c = xyz(A(SORTE, "FLOAT_VECTOR"))
        part = net.math("ADD", net.math("MULTIPLY", c[1], A("ak_r", "FLOAT")), net.math("LESS_THAN", c[1], .001))
        g = keep(g, "ak_uv", net.xyz(u, net.math("MULTIPLY_ADD", net.math("MULTIPLY", v, part), .496, .5), num()), "FLOAT_VECTOR")
        return keep(g, "ak_uf", xyz(A(SORTE, "FLOAT_VECTOR"))[0])
    sel = near(num(), 0.0, "NOT_EQUAL")
    if croise:
        sel = net("FunctionNodeBooleanMath", {0: sel, 1: near(A("ak_ink_a", "FLOAT"), .995, "LESS_THAN")}, operation="OR").outputs[0]
    tex, plain = cut(lines, sel)
    tex = keep(tex, "ak_r", rad())                          # « radius » se perd en devenant une surface
    stamps, paths = cut(tex, near(net("GeometryNodeSplineLength").outputs["Point Count"], 1.0))
    # le ruban : la longueur parcourue, en pas de l'image
    p = xyz(A(POSE, "FLOAT_VECTOR"))
    paths = keep(paths, "ak_u", net.math("DIVIDE", net.math("ADD", net("GeometryNodeSplineParameter").outputs["Length"], p[1]), p[0]))
    flat = net("GeometryNodeSetCurveNormal", {0: paths})
    flat.inputs["Mode"].default_value = "Z Up"
    prof = net("GeometryNodeCurvePrimitiveLine", {0: (-1, 0, 0), 1: (1, 0, 0)}).outputs[0]
    prof = keep(prof, "ak_v", net.math("MULTIPLY", xyz(fx_geo.position(net))[0], 1.0))
    band = net("GeometryNodeCurveToMesh", {0: flat.outputs[0], 1: prof, "Scale": rad()}).outputs[0]
    band = dressed(band, A("ak_u", "FLOAT"), A("ak_v", "FLOAT"))
    # un demi-disque à chaque bout, tourné vers dehors, qui prolonge l'image
    first = net("GeometryNodeCurveEndpointSelection", {0: 1, 1: 0}).outputs[0]
    side = net("GeometryNodeSwitch", {0: first, 1: 1.0, 2: -1.0}, input_type="FLOAT").outputs[0]
    ends = keep(paths, "ak_s", side)
    half = net("GeometryNodeCurveArc", {"Resolution": 14, "Radius": 1.0, "Start Angle": -math.pi / 2, "Sweep Angle": math.pi, "Connect Center": True}).outputs[0]
    half = net("GeometryNodeFillCurve", {0: half}).outputs[0]
    half = keep(half, "ak_p", fx_geo.position(net), "FLOAT_VECTOR")
    way = net.vec("SCALE", net("GeometryNodeInputTangent").outputs[0])
    net.put(way.node.inputs["Scale"], A("ak_s", "FLOAT"))
    turn = net("FunctionNodeAlignRotationToVector", {"Vector": way}, axis="X", pivot_axis="Z").outputs[0]
    ronds = near(xyz(A(SORTE, "FLOAT_VECTOR"))[1], .001, "GREATER_THAN")
    if croise:
        ronds = net("FunctionNodeBooleanMath", {0: ronds, 1: near(num(), 0.0)}, operation="OR").outputs[0]
    pick = both(net("GeometryNodeCurveEndpointSelection", {0: 1, 1: 1}).outputs[0], ronds)
    caps = net("GeometryNodeInstanceOnPoints", {0: ends, 1: pick, 2: half, "Rotation": turn, "Scale": rad()}).outputs[0]
    caps = net("GeometryNodeRealizeInstances", {0: caps}).outputs[0]
    q, s = xyz(A("ak_p", "FLOAT_VECTOR")), A("ak_s", "FLOAT")
    along = net.math("DIVIDE", net.math("MULTIPLY", net.math("MULTIPLY", q[0], s), A("ak_r", "FLOAT")), xyz(A(POSE, "FLOAT_VECTOR"))[0])
    caps = dressed(caps, net.math("ADD", A("ak_u", "FLOAT"), along), net.math("MULTIPLY", net.math("MULTIPLY", q[1], s), -1.0))
    # un tampon par point : l'image entière, ou un rond plein de matière
    out = [band, caps]
    for ronde in (False, True):
        shape = net("GeometryNodeMeshCircle", {0: 32, 1: 1.0}, fill_type="NGON").outputs[0] if ronde else net("GeometryNodeMeshGrid", {0: 2.0, 1: 2.0, 2: 2, 3: 2}).outputs[0]
        shape = keep(shape, "ak_p", fx_geo.position(net), "FLOAT_VECTOR")
        c, h = xyz(A(SORTE, "FLOAT_VECTOR")), xyz(A(SORTE, "FLOAT_VECTOR"))[2]
        size = rad() if ronde else net.xyz(net.math("MULTIPLY", rad(), net.math("MINIMUM", net.math("DIVIDE", 1.0, h), 1.0)), net.math("MULTIPLY", rad(), net.math("MINIMUM", h, 1.0)), 1.0)
        spin = net("FunctionNodeEulerToRotation", {0: net.xyz(0.0, 0.0, xyz(A(POSE, "FLOAT_VECTOR"))[2])}).outputs[0]
        g = net("GeometryNodeInstanceOnPoints", {0: stamps, 1: near(c[1], .001, "GREATER_THAN" if ronde else "LESS_THAN"), 2: shape, "Rotation": spin, "Scale": size}).outputs[0]
        g = net("GeometryNodeRealizeInstances", {0: g}).outputs[0]
        x = xyz(A("ak_p", "FLOAT_VECTOR"))
        c = xyz(A(SORTE, "FLOAT_VECTOR"))
        k = net.math("MULTIPLY", net.math("MULTIPLY", c[2], net.math("MULTIPLY", c[1], A("ak_r", "FLOAT"))), .5) if ronde else .5
        out.append(dressed(g, net.math("ADD", net.math("MULTIPLY_ADD", x[0], k, .5), xyz(A(POSE, "FLOAT_VECTOR"))[1]), x[1]))
    return plain, out


def etage(m, im):
    """La matière d'encre apprend à lire cette texture, une seule fois"""
    nt, name = m.node_tree, STAGE + str(im[CLE])
    if nt.nodes.get(name):
        return
    p = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    net = Net(nt)
    color, alpha = p.inputs["Emission Color"].links[0].from_socket, p.inputs["Alpha"].links[0].from_socket
    uv = net("ShaderNodeAttribute", attribute_name="ak_uv").outputs["Vector"]
    on = net.math("COMPARE", net("ShaderNodeSeparateXYZ", {0: uv}).outputs[2], float(im[CLE]), .5)
    t = net("ShaderNodeTexImage", {0: uv})
    t.name, t.image, t.extension = name, im, "REPEAT"
    some = net.math("MULTIPLY", on, net("ShaderNodeAttribute", attribute_name="ak_uf").outputs["Fac"])
    a = net.math("MULTIPLY", alpha, net("ShaderNodeMix", {0: some, 2: 1.0, 3: t.outputs["Alpha"]}, data_type="FLOAT").outputs[0])
    if im.get("ak_tex_c"):
        nt.links.new(net.mix(on, color, t.outputs["Color"]), p.inputs["Emission Color"])
    nt.links.new(a, p.inputs["Alpha"])


def montre(o):
    """Ce calque sait-il montrer des textures ?"""
    return o.get(paint.ENCRE) in {GROUP, CROISE}


def accorde(o):
    """Le calque sait montrer toutes les textures que portent ses traits : à appeler quand ses dessins ont changé. Vrai si c'est sa première"""
    if o.type != "GREASEPENCIL" or o.modifiers.get(paint.MOD) is None:
        return False
    L = portees(o)
    if not L:
        return False
    images = {i[CLE]: i for i in bpy.data.images if CLE in i}
    M = {m for m in (*o.data.materials[:1], *(s.material for s in o.material_slots[:1])) if m and m.node_tree}
    for k in L & set(images):
        for m in M:
            etage(m, images[k])
    grenu = any(images[k].get(MINE) for k in L & set(images))
    if grenu:
        for m in M:
            m.use_transparency_overlap = True           # le papier d'un trait de crayon laisse voir celui d'en dessous
    if montre(o) and not (grenu and o[paint.ENCRE] == GROUP):
        return False
    o[paint.ENCRE] = CROISE if grenu else GROUP
    paint.fresh(o)
    return True


paint.CORPS[GROUP], paint.CORPS[CROISE] = body, body_mines
