"""Les lumières et le ciel d'une scène 3D posée dans une compo.
La scène y est mise à l'échelle, pas ses lumières : chacune a une copie dont la puissance suit cette échelle, et dont les réglages suivent l'original.
Les copies ne sont que dans le dossier du calque : ni dans la timeline, ni parmi les calques."""
import bpy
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


def tourne_t_il(monde):
    """Ce ciel change-t-il selon où l'on regarde ? Une couleur unie se partage telle quelle"""
    return monde is not None and monde.node_tree is not None and bool(_directions(monde.node_tree))


def ciel(monde, cam):
    """Le ciel à donner à la compo : l'original, ou une copie qui tourne avec la caméra de la scène, puisque c'est la scène qui bouge devant celle de la compo"""
    if not tourne_t_il(monde):
        return monde
    w = monde.copy()
    w.name, w[DE] = monde.name, monde
    nt = w.node_tree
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


def jeter_ciel(w):
    if w is not None and DE in w and not w.users:
        bpy.data.worlds.remove(w)


def noeuds(nt):
    """Ce que disent des nœuds, en un texte à comparer"""
    return repr([(n.type, getattr(getattr(n, "image", None), "name", ""), [getattr(q, "default_value", 0) if q.type in {"VALUE", "INT", "BOOLEAN"} else tuple(q.default_value) for q in n.inputs if q.type in {"VALUE", "INT", "BOOLEAN", "RGBA", "VECTOR"}]) for n in nt.nodes]) if nt else ""


def empreinte(monde):
    """De quoi voir qu'un ciel copié n'est plus à jour"""
    if not tourne_t_il(monde):
        return monde.name if monde else ""
    return monde.name + noeuds(monde.node_tree)
