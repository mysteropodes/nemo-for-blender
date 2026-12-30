"""toComp et ses voisines : où tombe, dans la compo, un point d'un calque ; et, d'un objet de la scène 3D, où sa caméra le montre"""
from mathutils import Euler, Matrix, Quaternion, Vector
from . import ancre, decor_marques, decor_objets, expr_actif, parents_lus
from .comp import PX, pixels
from .expr_notes import E
from .reperes import ROT, T

FOCALE, PRES = "data.lens", 1e-4


def ou(s, o, f, inverse, quoi, qui, note):
    """Les lignes de la matrice qui répond à « quoi ». Une quatrième ligne divise les autres : c'est la perspective"""
    if decor_marques.ailleurs(o):
        return _objet(s, o, f, quoi, note)
    for q in parents_lus.line(o):
        for p in ("location", ROT, "scale", ancre.PATH, *parents_lus.paths(q)):
            note("P", q.name, p, False)
    x, y = (v / 2 + d for v, d in zip(pixels(s), expr_actif.ailleurs(o, qui, note) if qui else (0, 0)))
    k = Matrix(((PX, 0, 0, x), (0, -PX, 0, y), (0, 0, -PX, 0), (0, 0, 0, 1))) @ E().matrix(o, f) @ Matrix.Diagonal((1 / PX, -1 / PX, -1 / PX, 1))
    if ancre.on(o):
        k = k @ Matrix.Translation([a - b for a, b in zip(ancre.zero(o), o[ancre.HOME])])
    return [list(r) for r in (k.inverted_safe() if inverse else k)[:3]]


# ---------------------------------------------------------------- un objet de la scène 3D
def _objet(s, o, f, quoi, note):
    if quoi in {"fromComp", "fromCompToSurface"}:
        raise ValueError(f"{quoi} ne marche pas sur un objet 3D")
    m = place(o, f, note)
    if quoi != "toComp":
        return [list(r) for r in (m.inverted_safe() if quoi == "fromWorld" else m)[:3]]
    note("C", None, "width")
    note("C", None, "height")
    return [list(r) for r in _cadre(s, decor_objets.scene3d(s).camera, f, note) @ m]


def _cadre(s, cam, f, note):
    """Du monde de la scène 3D aux pixels de la compo, par la caméra de la scène"""
    d, (w, h) = cam.data, pixels(s)
    grand = h if d.sensor_fit == "VERTICAL" else w if d.sensor_fit == "HORIZONTAL" else max(w, h)
    x, y = w / 2 - d.shift_x * grand, h / 2 + d.shift_y * grand
    vue = place(cam, f, note).normalized().inverted_safe()
    if d.type == "ORTHO":
        k = grand / max(d.ortho_scale, PRES)
        return Matrix(((k, 0, 0, x), (0, -k, 0, y), (0, 0, 0, 0), (0, 0, 0, 1))) @ vue
    note("P", cam.name, FOCALE, False)
    k = grand * E().post(cam, FOCALE, f) / (d.sensor_height if d.sensor_fit == "VERTICAL" else d.sensor_width)
    return Matrix(((k, 0, -x, 0), (0, -k, -y, 0), (0, 0, 0, 0), (0, 0, -1, 0))) @ vue


def _tour(o, v):
    if o.rotation_mode == "QUATERNION":
        return o.delta_rotation_quaternion @ Quaternion(v).normalized()
    if o.rotation_mode == "AXIS_ANGLE":
        return Quaternion(v[1:], v[0])
    return o.delta_rotation_euler.to_quaternion() @ Euler(v, o.rotation_mode).to_quaternion()


def place(o, f, note, n=0):
    """La place d'un objet 3D dans sa scène à l'image f, parents et regard compris"""
    P = "location", T().rotation_of(o), "scale"
    for p in P:
        note("P", o.name, p, False)
    lieu, tour, taille = (E().post(o, p, f) for p in P)
    m = Matrix.LocRotScale(Vector(lieu) + o.delta_location, _tour(o, tour), Vector(a * b for a, b in zip(taille, o.delta_scale)))
    if o.parent is not None and n < 30:
        if o.parent_type != "OBJECT":
            raise ValueError(f"« {o.name} » est accroché à un os ou à un point : on ne sait pas le suivre ici")
        m = place(o.parent, f, note, n + 1) @ o.matrix_parent_inverse @ m
    for c in o.constraints:
        if not c.mute and c.influence:
            m = _regard(o, c, m, f, note, n)
    return m


def _regard(o, c, m, f, note, n):
    """Une caméra qui vise un objet : la seule contrainte qu'on sache suivre d'avance, à toutes les images"""
    if c.type not in {"TRACK_TO", "DAMPED_TRACK"} or c.target is None or c.subtarget or c.influence < 1 or n >= 30:
        raise ValueError(f"« {o.name} » suit une contrainte de Blender : on ne sait pas où il sera")
    ici, _r, taille = m.decompose()
    vers = place(c.target, f, note, n + 1).translation - ici
    if vers.length < 1e-9:
        return m
    if c.type == "TRACK_TO":
        tour = vers.to_track_quat(c.track_axis.replace("TRACK_", "").replace("NEGATIVE_", "-"), c.up_axis[-1])
    else:
        axe = Vector([float(a == c.track_axis[-1]) for a in "XYZ"]) * (-1 if "NEGATIVE" in c.track_axis else 1)
        r = m.to_quaternion()
        tour = (r @ axe).rotation_difference(vers) @ r
    return Matrix.LocRotScale(ici, tour, taille)
