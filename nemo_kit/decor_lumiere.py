"""Les lumières et le ciel d'une scène 3D posée dans une compo.
La scène y est mise à l'échelle, pas ses lumières : chacune a une copie dont la puissance suit cette échelle, et dont les réglages suivent l'original.
Les copies ne sont que dans le dossier du calque : ni dans la timeline, ni parmi les calques."""
import bpy
from .decor_marques import NOEUD
from .decor_pose import pilote

DE = "ak_decor_de"                                      # sur une copie : la lumière, ou le ciel, d'origine
SUIVIS = ("color", "spot_size", "spot_blend", "size", "size_y", "angle", "shadow_soft_size", "temperature", "exposure", "shadow_filter_radius", "diffuse_factor", "specular_factor", "volume_factor")


def copie(o, e, V, soleil="n"):
    """La copie d'une lumière o de la scène ; e, V : l'échelle, voir decor_pose.mesures"""
    n = o.copy()
    n.animation_data_clear()
    n.data = o.data.copy()
    n.parent, n[DE] = None, o
    n.constraints.clear()
    n.constraints.new("COPY_TRANSFORMS").target = o
    d, m = n.data, o.data
    d.animation_data_clear()
    n.hide_render = False
    eteint = {"z": ("OBJECT", o, "hide_render")} if o.animation_data else {}        # une lumière qui s'allume et s'éteint
    pilote(d, "energy", -1, ("n" if m.type == "SUN" else f"n*({e})*({e})") + ("*(1-z)" if eteint else ""), {**({} if m.type == "SUN" else V), **eteint, "n": ("LIGHT", m, "energy")})
    for p in SUIVIS:
        q = d.bl_rna.properties.get(p)
        if q is None or q.is_readonly:
            continue
        for i in range(q.array_length) if q.is_array else (-1,):
            pilote(d, p, i, "n", {"n": ("LIGHT", m, p if i < 0 else f"{p}[{i}]")})
    return n


def jeter(n):
    """Enlève une copie, si plus rien ne s'en sert"""
    d = n.data
    if DE in n and not n.users_collection:
        bpy.data.objects.remove(n)
        if d is not None and not d.users:
            bpy.data.lights.remove(d)


# ---------------------------------------------------------------- le ciel
SORTIES = {"TEX_COORD": (0, 1, 3), "NEW_GEOMETRY": (0, 1)}      # leurs prises qui donnent une direction : générée, normale, objet ; position, normale


def _directions(nt):
    """Les prises qui lisent une direction du ciel : (nœud, prise d'entrée libre) ou (nœud, prise de sortie)"""
    out = []
    for n in nt.nodes:
        q = n.inputs.get("Vector") if n.type.startswith("TEX_") else None
        if q is not None and q.enabled and not q.is_linked:
            out.append(q)
        elif n.type in SORTIES:
            out += [n.outputs[i] for i in SORTIES[n.type] if n.outputs[i].is_linked]
    return out


def ciel(monde, cam, k, fond):
    """Le ciel à donner à la compo : une copie, qui tourne avec la caméra de la scène, puisque c'est la scène qui bouge devant celle de la compo, et qui laisse place au fond de la compo, de la couleur donnée, quand le calque k ne se voit pas.
    Copié d'avance, même si le calque se voit tout le temps : le couper ou le cacher n'a alors rien à accorder après coup, et un seul Annuler défait le geste"""
    if monde is None:
        w = bpy.data.worlds.new("Fond compo")
        next(n for n in w.node_tree.nodes if n.type == "BACKGROUND").inputs[0].default_value = (0, 0, 0, 1)
        w[DE] = w["ak_fond"] = 1                        # pas de ciel : les calques fondus ne se mêlent pas à ce noir
    else:
        w = monde.copy()
        w.name, w[DE] = monde.name, monde
    nt = w.node_tree
    _alterne(nt, k, fond)
    L = _directions(nt)
    for q in L:
        r = nt.nodes.new("ShaderNodeVectorRotate")
        r.rotation_type, r.hide, r.location = "EULER_XYZ", True, (q.node.location.x - 200, q.node.location.y)
        for i, a in enumerate("xyz"):
            pilote(r.inputs["Rotation"], "default_value", i, "r" + a, {"r" + a: ("PLACE", cam, "ROT_" + a.upper())})
        if q.is_output:
            suite = [l.to_socket for l in q.links]
            nt.links.new(q, r.inputs["Vector"])
            for s in suite:
                nt.links.new(r.outputs[0], s)
        else:
            g = nt.nodes.new("ShaderNodeTexCoord")
            g.hide, g.location = True, (r.location.x - 200, r.location.y)
            nt.links.new(g.outputs["Generated"], r.inputs["Vector"])
            nt.links.new(r.outputs[0], q)
    return w


def _alterne(nt, k, fond):
    """Le ciel de la scène quand son calque se voit, le fond de la compo sinon"""
    fin = nt.get_output_node("ALL") or nt.nodes.new("ShaderNodeOutputWorld")
    m, b = nt.nodes.new("ShaderNodeMixShader"), nt.nodes.new("ShaderNodeBackground")
    m.location, b.location = (fin.location.x, fin.location.y + 200), (fin.location.x - 200, fin.location.y + 300)
    b.name = NOEUD
    b.inputs[0].default_value = (*fond, 1)
    if fin.inputs[0].is_linked:
        nt.links.new(fin.inputs[0].links[0].from_socket, m.inputs[1])
    nt.links.new(b.outputs[0], m.inputs[2])
    nt.links.new(m.outputs[0], fin.inputs[0])
    pilote(m.inputs[0], "default_value", -1, "h", {"h": ("OBJECT", k, "hide_render")})


def jeter_ciel(w):
    if w is not None and DE in w and not w.users:
        bpy.data.worlds.remove(w)


NOMBRES, COULEURS = {"VALUE", "INT", "BOOLEAN"}, {"RGBA", "VECTOR"}


def _simples(x, sauf=()):
    """Les choix et les nombres d'un bloc ou d'un nœud"""
    return [(p.identifier, getattr(x, p.identifier)) for p in x.bl_rna.properties if p.type in {"BOOLEAN", "INT", "FLOAT", "ENUM"} and not p.is_readonly and not getattr(p, "is_array", False) and p.identifier not in sauf]


def _prises(L):
    return [getattr(q, "default_value", 0) if q.type in NOMBRES else tuple(q.default_value) for q in L if q.type in NOMBRES | COULEURS]


def noeuds(nt):
    """Ce que disent des nœuds, en un texte à comparer. Animés, leurs nombres changent à chaque image : seuls comptent leurs liens"""
    if not nt:
        return ""
    base, fixe = set(bpy.types.Node.bl_rna.properties.keys()), nt.animation_data is None
    L = []
    for n in nt.nodes:
        r = getattr(n, "color_ramp", None)
        L.append((n.name, n.type, getattr(getattr(n, "image", None), "name", ""), *((_simples(n, base), _prises(n.inputs), _prises(n.outputs), [(e.position, tuple(e.color)) for e in r.elements] if r else 0) if fixe else ())))
    return repr((L, [(l.from_node.name, l.from_socket.identifier, l.to_node.name, l.to_socket.identifier) for l in nt.links]))


def empreinte(monde):
    """De quoi voir que le ciel copié n'est plus à jour"""
    return monde.name + repr([] if monde.animation_data else _simples(monde)) + noeuds(monde.node_tree) if monde else ""
