"""Les endroits d'un calque qui portent une couleur : les lire, les changer"""
import bpy
from . import autokey, fx, matieres_copie, temps_lecture, teintes_dessin
from .couleurs import srgb
from .layers import color_source
from .units import T


def close(a, b, e=.006):
    """Même couleur à l'écran, à un pas de 8 bits près"""
    return all(abs(srgb(x) - srgb(y)) < e for x, y in zip(a[:3], b[:3]))


def unie(o):
    """Le fond du calque est-il d'une seule couleur ? Ce que dirait « fond » dans slots(o), sans lire ses effets"""
    n = color_source(o) if o.get("ak_calque") else None
    return bool(n) and n.type == "RGB"


def slots(o):
    """{endroit: nom affiché} : fond, bouts d'un dégradé, puis chaque couleur des effets"""
    out, n = {}, color_source(o) if o.get("ak_calque") else None
    if n and n.type == "RGB":
        out["fond"] = "Fond"
    elif n and n.type == "VALTORGB":
        out |= {f"d{i}": f"Dégradé {i + 1}" for i in range(len(n.color_ramp.elements))}
    for i, k, _on in fx.stack(o):
        for q in fx.params(k, o, i):
            if q[2] == fx.C:
                out[fx.prop(i, q[0])] = f"{fx.title(o, i, k)} · {q[1]}"
    return out


def get(o, s):
    if s.startswith("t"):                               # une encre d'un calque de dessin
        return teintes_dessin.get(o, s)
    if s.startswith("fx"):
        return tuple(o[s]) if s in o else None
    n = color_source(o)
    if s == "fond":
        return tuple(n.outputs[0].default_value) if n and n.type == "RGB" else None
    E = n.color_ramp.elements if n and n.type == "VALTORGB" else []
    return tuple(E[int(s[1:])].color) if s[1:].isdigit() and int(s[1:]) < len(E) else None


def animee(o, s):
    """Cette couleur a-t-elle des clés ? Elle n'est alors pas la même à chaque image"""
    if s.startswith("t"):
        return False
    if s.startswith("fx"):
        i, _, key = s[2:].partition("_")
        p = fx.path(int(i), key)
        return any(fc.data_path == p for fc in T().curves_of(o))
    n = color_source(o)
    if n is None:
        return False
    p = n.path_from_id() + (".outputs" if s == "fond" else f".color_ramp.elements[{s[1:]}]")
    return any(fc.data_path.startswith(p) for fc in T().curves_of(n.id_data))


def rekey(o, n):
    """Une clé à la tête de lecture si le fond est déjà animé, ou si « Tout animer » est allumé"""
    scene, p = bpy.context.scene, n.outputs[0].path_from_id("default_value")
    if autokey.every(scene) or any(fc.data_path == p for fc in T().curves_of(n.id_data)):
        n.id_data.keyframe_insert(p, frame=temps_lecture.case(temps_lecture.clock(scene, scene.frame_current)(o)))


def put(o, s, c):
    """Change la couleur à cet endroit, sans toucher à la transparence"""
    if s.startswith("t"):
        return teintes_dessin.put(o, s, c)
    old = get(o, s)
    if old is None:
        return False
    if close(old, c, 1e-5):
        return True
    c = (*c[:3], old[3] if len(old) > 3 else 1)
    if s.startswith("fx"):
        i, _, key = s[2:].partition("_")
        kind = next((k for n, k, _on in fx.stack(o) if str(n) == i), None)
        q = next((q for q in fx.FX[kind][3] if q[0] == key), None) if kind else None
        if q is None:
            return False
        fx.set_param(o, int(i), q, c)
        T().key_if_animated(bpy.context, o, fx.path(int(i), key), None)
        return True
    m = next((m for m in o.material_slots if m.material and m.material.node_tree == color_source(o).id_data), None)
    if m and m.material.users - m.material.use_fake_user > 1 and any(q is not o and m.material in [x.material for x in q.material_slots] for q in bpy.data.objects):
        avant, m.material = m.material, m.material.copy()      # sinon un autre calque changerait avec lui
        matieres_copie.suit(o, {avant: m.material})
    n = color_source(o)
    if s == "fond":
        n.outputs[0].default_value = c
        if m:
            m.material.diffuse_color = c
        rekey(o, n)
    else:
        n.color_ramp.elements[int(s[1:])].color = c
    o.update_tag()
    return True
