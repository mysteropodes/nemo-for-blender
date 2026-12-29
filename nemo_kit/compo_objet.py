"""Une compo affichée sur un objet 3D : un texte sur une boîte, un écran allumé, un logo qui se reflète.
La compo est dessinée une fois en images, rangées à côté du projet, et l'objet les porte dans une matière de Blender : tout se rend sans Nemo Kit. Quand la compo change, on refait ses images."""
import os
import bpy
from . import comp_lu, matiere3d, matiere3d_projet as projet, pixels
from .decor_marques import scenes3d
from .matiere3d_noeuds import renvoi
from .matiere3d_projet import MONTRE
from .net import Net
from .pixels import safe
from .ralenti import dossier
from .reperes import backstage
from .temps_video import FABRIQUE

FACE, TOUR, UV, REFLET = range(4)
PLACES = (("FACE", "De face", "Entière, sur la face avant de l'objet"), ("TOUR", "Tout autour", "Enroulée autour de l'objet, comme une étiquette, et répétée s'il y a la place"),
          ("UV", "Selon son dépliage", "Comme les textures de cet objet, s'il a été déplié dans Blender"), ("REFLET", "En reflet", "Comme si l'objet la reflétait : elle glisse sur lui quand il tourne"))
CHOIX = "ak_affiche_choix"                               # sur la matière : place, taille en %, en boucle
SOUS = "ak_affiche_sous"                                 # sur la matière : celle qui était dessous
DEDANS = "ak_affiche_fond"                               # sur l'image : le fond de la compo y est-il ?
CADENCE, MESURES = "ak_affiche_cadence", "ak_affiche_mesures"        # sur l'image : combien d'images de la compo par image de la scène, et sa largeur et sa hauteur


# ---------------------------------------------------------------- quelles compos
def possibles(scene):
    """Les compos qu'un objet de cette scène 3D peut montrer. Celles qui la montrent, elle, se retrouveraient dans elles-mêmes"""
    return [c for c in bpy.data.scenes if c.get("ak_compo") and not backstage(c) and scene not in scenes3d([c, *comp_lu.parts(c)])]


def portee(o):
    """La matière par laquelle cet objet montre une compo, ou None"""
    return next((m for m in projet.portees(o) if MONTRE in m), None)


# ---------------------------------------------------------------- ses images
def heures(c, scene):
    """[(image de la compo, fraction)] : une par image de la scène 3D, qui peut tourner à une autre cadence"""
    k = (c.render.fps / c.render.fps_base) / (scene.render.fps / scene.render.fps_base)
    n = max(1, round((c.frame_end + 1 - c.frame_start) / k))
    return [(c.frame_start + int(j * k + 1e-6), max(0.0, j * k + 1e-6 - int(j * k + 1e-6)) if k % 1 else 0.0) for j in range(n)]


def _cadence(c, scene):
    """Images de la compo par image de la scène 3D"""
    return round(c.render.fps * scene.render.fps_base / (c.render.fps_base * scene.render.fps), 4)


def _suite(c, fond, scene):
    """La suite de cette compo faite pour cette cadence, avec ou sans son fond, même perdue ou plus à jour"""
    return next((i for i in bpy.data.images if i.library is None and i.get(MONTRE) == c and bool(i.get(DEDANS)) == fond and i.get(CADENCE) == _cadence(c, scene)), None)


def images(c, fond, scene):
    """La suite d'images qui sert encore telle quelle : ses fichiers sont là, la durée et les mesures de la compo n'ont pas changé"""
    i = _suite(c, fond, scene)
    bon = i is not None and i["ak_n"] == len(heures(c, scene)) and list(i[MESURES]) == _mesures(c) and os.path.exists(bpy.path.abspath(i.filepath))
    return i if bon else None


def _mesures(c):
    return [c.render.resolution_x, c.render.resolution_y]


def chantier(c):
    """Le dossier où se dessinent des images neuves"""
    return dossier(f"{safe(c.name, 'compo')} - images")


def fichier(d, j):
    return os.path.join(d, f"compo_{j + 1:05d}.png")


def range_(c, fond, d, scene):
    """Les images dessinées dans d deviennent celles de cette compo : tous les objets qui la montrent suivent.
    Les anciennes restent sur le disque : une annulation ou une copie du projet peut encore les lire. « Supprimer les ralentis inutilisés » les propose"""
    img, chemin = _suite(c, fond, scene), fichier(d, 0)
    if bpy.data.filepath:                               # le projet et ses images se déplacent ensemble
        try:
            chemin = bpy.path.relpath(chemin)
        except ValueError:                              # sur un autre disque, sous Windows
            pass
    if img is None:
        img = bpy.data.images.load(chemin, check_existing=False)
        img.source, img.name = "SEQUENCE", c.name
        img[MONTRE], img[DEDANS], img[FABRIQUE], img[CADENCE] = c, fond, True, _cadence(c, scene)
    else:
        img.filepath = chemin
        pixels.relit(img)
    avant, img[MESURES], img["ak_n"] = list(img.get(MESURES, ())), _mesures(c), len(heures(c, scene))
    L = [m for m in bpy.data.materials if MONTRE in m and _tient(m, img)]
    for m in L:                                         # la durée a pu changer
        for t in m.node_tree.nodes:
            if t.type == "TEX_IMAGE" and t.image == img:
                t.image_user.frame_duration = img["ak_n"]
    if avant and avant != _mesures(c):
        _remesure(c, img, L)
    return img


def _tient(m, img):
    return any(t.type == "TEX_IMAGE" and t.image == img for t in m.node_tree.nodes)


def _remesure(c, img, L):
    """La compo a changé de forme : elle se replace sur chaque objet qui la montre"""
    for o in bpy.data.objects:
        if o.library is None and o.users_scene and any(projet.vraie(s) in L for s in o.material_slots):
            projet.echange(o, lambda q, m: matiere(q, m, c, img, q.users_scene[0], *m[CHOIX]) if m in L else m)
            matiere3d.refait(o)
    _jette(L)


def avec_fond(m):
    """La compo que montre cette matière y a-t-elle son fond ?"""
    return any(t.image.get(DEDANS) for t in m.node_tree.nodes if t.type == "TEX_IMAGE" and t.image is not None and MONTRE in t.image)


def _jette(L):
    for m in L:
        if not m.users:
            bpy.data.materials.remove(m)


# ---------------------------------------------------------------- où elle se pose
def _plan(o, p):
    """→ (à droite, en haut) sur l'objet, de 0 à 1, ses deux mesures, et si son dos est à cacher. Un objet plat montre sa face, où qu'elle regarde"""
    d, (x, y, z) = [max(v, 1e-6) for v in o.dimensions], p
    mince = max(d) * .01
    if d[2] < mince:
        return x, y, d[0], d[1], False
    if d[0] < mince:
        return y, z, d[1], d[2], False
    return x, z, d[0], d[2], d[1] >= mince


def _coin(net, o, place, asp, normale):
    """→ (à droite, en haut) dans l'image, de 0 à 1, et ce qu'on en montre. asp : largeur de l'image pour une hauteur de 1"""
    centre = lambda v, k: net.math("ADD", net.math("MULTIPLY", net.math("SUBTRACT", v, .5), k), .5)
    coord = net("ShaderNodeTexCoord").outputs
    if place == REFLET:
        x, y = renvoi(net, normale)
        k = max(asp, 1.0)
        return centre(net.math("ADD", net.math("MULTIPLY", x, .5), .5), k / asp), centre(net.math("ADD", net.math("MULTIPLY", y, .5), .5), k), None
    if place == UV:
        p = net("ShaderNodeSeparateXYZ", {0: coord["UV"]}).outputs
        return p[0], p[1], None
    p = net("ShaderNodeSeparateXYZ", {0: coord["Generated"]}).outputs
    if place == TOUR:
        dx, dy, dz = (max(v, 1e-6) for v in o.dimensions)
        tour = 3.14159 * (dx + dy) / 2
        fois = max(1, round(tour / (dz * asp)))         # autant de fois qu'elle tient sans se déformer
        a = net.math("ARCTAN2", net.math("SUBTRACT", p[0], .5), net.math("SUBTRACT", .5, p[1]))           # 0 devant
        u = net.math("MULTIPLY", net.math("DIVIDE", a, 6.28318), float(fois))
        return net.math("FRACT", net.math("ADD", u, .5)), centre(p[2], dz * asp * fois / tour), None
    a, b, la, ha, dos = _plan(o, p)
    w = min(la, ha * asp)
    face = net.math("LESS_THAN", net("ShaderNodeSeparateXYZ", {0: net("ShaderNodeVectorTransform", {0: normale}, vector_type="NORMAL", convert_from="WORLD", convert_to="OBJECT").outputs[0]}).outputs[1], -.02) if dos else None
    return centre(a, la / w), centre(b, ha * asp / w), face


def _image(net, img, u, v, taille, boucle, debut):
    k = 100.0 / max(taille, 1.0)
    vers = lambda s: net.math("ADD", net.math("MULTIPLY", net.math("SUBTRACT", s, .5), k), .5)
    t = net("ShaderNodeTexImage", {0: net.xyz(vers(u), vers(v))}, image=img, extension="CLIP")
    s = t.image_user
    s.frame_start, s.frame_offset, s.frame_duration, s.use_cyclic, s.use_auto_refresh = debut, 0, int(img["ak_n"]), boucle, True
    return t.outputs


def matiere(o, sous, c, img, scene, place, taille, boucle):
    """Cette matière de l'objet, avec la compo par-dessus sa couleur. Tout le reste de la matière ne change pas"""
    if sous is not None and MONTRE in sous:             # elle en montre déjà une
        sous = sous.get(SOUS)
    m = sous.copy() if sous is not None else bpy.data.materials.new("Compo")
    m.name = f"{c.name} sur {o.name}"
    m[MONTRE], m[CHOIX], m[SOUS] = c, [place, taille, int(boucle)], sous
    nt = m.node_tree
    out = nt.get_output_node("EEVEE") or nt.nodes.new("ShaderNodeOutputMaterial")
    p = next((n for n in matiere3d._amont(nt, out.inputs["Surface"]) if n.type == "BSDF_PRINCIPLED"), None)
    net = Net(nt, at=(out.location.x - 2600, out.location.y + 900))
    if p is None:                                       # une matière sans surface ordinaire : on n'en garde que la couleur
        couleur, _relief = matiere3d.origine(m)
        p = net("ShaderNodeBsdfPrincipled", {"Roughness": .5})
        net.put(p.inputs["Base Color"], couleur)
        nt.links.new(p.outputs[0], out.inputs["Surface"])
    n = p.inputs["Normal"]
    u, v, vue = _coin(net, o, place, c.render.resolution_x / c.render.resolution_y, n.links[0].from_socket if n.is_linked else net("ShaderNodeNewGeometry").outputs["Normal"])
    t = _image(net, img, u, v, taille, bool(boucle), scene.frame_start)
    q = p.inputs["Base Color"]
    la = net.math("MULTIPLY", t[1], 1.0 if vue is None else vue)
    la.node.name = matiere3d.DESSUS
    nt.links.new(net.mix(la, q.links[0].from_socket if q.is_linked else tuple(q.default_value), t[0]), q)
    return m


def pose(o, c, img, scene, place, taille=100.0, boucle=False):
    """L'objet, ou chaque objet que porte ce groupe, montre cette compo. Son aspect reste : un chrome garde ses reflets"""
    vieilles = {m for m in projet.portees(o) if MONTRE in m}
    projet.met(o, lambda q, m: matiere(q, m, c, img, scene, UV if place == UV and _deplie(q) else FACE if place == UV else place, taille, boucle))
    _jette(vieilles)


def _deplie(o):
    return o.type != "MESH" or bool(o.data.uv_layers)


def deplies(o):
    return all(map(_deplie, matiere3d.corps(o)))
