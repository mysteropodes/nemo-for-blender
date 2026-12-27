"""La place d'une scène 3D dans une compo : ce n'est pas la caméra de la compo qui va dans la scène, c'est la scène qui vient devant elle.
Le calque de la scène reçoit l'inverse de sa caméra, à l'échelle où le plan de la compo (Z = 0) remplit le cadre à la profondeur choisie.
Tout passe par des pilotes simples : la caméra de la scène bouge, la compo suit, et le fichier se lit sans le kit."""
from .decor_marques import PROF

GRAND = "ak_grand"                                      # sur le calque : le côté du cadre que mesure l'objectif, en unités de la compo
COPIES = ("sensor_width", "sensor_height", "sensor_fit", "type")
ECHELLE = {"PERSP": "g*l/max(b*p,.0001)", "ORTHO": "g/max(o,.0001)"}
# l'inverse d'une rotation donnée par son quaternion, ligne par ligne
TOURNE = (("(1-2*(y*y+z*z))", "2*(x*y+w*z)", "2*(x*z-w*y)"), ("2*(x*y-w*z)", "(1-2*(x*x+z*z))", "2*(y*z+w*x)"), ("2*(x*z+w*y)", "2*(y*z-w*x)", "(1-2*(x*x+y*y))"))


def pilote(x, chemin, i, texte, V):
    """Pose un pilote : V = {nom: (sorte de bloc, bloc, chemin)}, ou ("PLACE", objet, canal), ou ("ECART", objet, objet)"""
    x.driver_remove(chemin, *(() if i < 0 else (i,)))
    d = x.driver_add(chemin, *(() if i < 0 else (i,))).driver
    d.type = "SCRIPTED"
    for nom, (sorte, bloc, ou) in V.items():
        v = d.variables.new()
        v.name = nom
        if sorte == "PLACE":
            v.type = "TRANSFORMS"
            t = v.targets[0]
            t.id, t.transform_type, t.transform_space, t.rotation_mode = bloc, ou, "WORLD_SPACE", "XYZ" if ou.startswith("ROT") and nom in {"rx", "ry", "rz"} else "QUATERNION"
        elif sorte == "ECART":
            v.type = "LOC_DIFF"
            v.targets[0].id, v.targets[1].id = bloc, ou
        else:
            v.targets[0].id_type = sorte
            v.targets[0].id, v.targets[0].data_path = bloc, ou
    d.expression = texte


def cote(scene, cam):
    """Le côté du cadre que mesure l'objectif, en unités de la compo, et le réglage de capteur qui va avec"""
    from .comp import size_units
    w, h = size_units(scene)
    fit = cam.data.sensor_fit
    return (h, "sensor_height") if fit == "VERTICAL" else (w if fit == "HORIZONTAL" else max(w, h), "sensor_width")


def sorte(cam):
    """Une caméra panoramique ne se ramène pas à un plan : elle est lue comme une perspective"""
    return "ORTHO" if cam.data.type == "ORTHO" else "PERSP"


def mesures(k, cam, capteur):
    """→ (l'échelle de la scène dans la compo, en texte ; les variables qu'elle lit)"""
    t = sorte(cam)
    V = {"g": ("OBJECT", k, f'["{GRAND}"]')}
    if t == "PERSP":
        V.update(l=("CAMERA", cam.data, "lens"), b=("CAMERA", cam.data, capteur), p=("OBJECT", k, f'["{PROF}"]'))
    else:
        V["o"] = ("CAMERA", cam.data, "ortho_scale")
    return ECHELLE[t], V


def placer(scene, k, cam):
    """Règle le calque de la scène d'après sa caméra"""
    k[GRAND], capteur = cote(scene, cam)
    e, V = mesures(k, cam, capteur)
    k.rotation_mode = "QUATERNION"
    for i in range(3):
        pilote(k, "scale", i, e, V)
    tour = {n: ("PLACE", cam, "ROT_" + n.upper()) for n in "wxyz"}
    for i, n in enumerate("wxyz"):
        pilote(k, "rotation_quaternion", i, n if n == "w" else "-" + n, {n: tour[n]})
    ici = {"a": ("PLACE", cam, "LOC_X"), "d": ("PLACE", cam, "LOC_Y"), "c": ("PLACE", cam, "LOC_Z")}
    for i, (q, r, s) in enumerate(TOURNE):
        loin = {"p": ("OBJECT", k, f'["{PROF}"]')} if i == 2 else {"s": ("CAMERA", cam.data, "shift_" + "xy"[i])}
        pilote(k, "location", i, f"-({e})*({q}*a+{r}*d+{s}*c)" + (f"+({e})*p" if i == 2 else "-s*g"), {**V, **tour, **ici, **loin})
    return e, V


def filmer(vue, k, cam, e, V):
    """Règle la caméra de la compo : même objectif, et le cadre de la compo à Z = 0"""
    d, m = vue.data, cam.data
    for n in COPIES:
        setattr(d, n, getattr(m, n) if n != "type" else sorte(cam))
    P = {"p": ("OBJECT", k, f'["{PROF}"]')}
    vue.rotation_euler = (0, 0, 0)
    pilote(vue, "location", 2, f"({e})*p", {**V, **P})
    pilote(d, "clip_start", -1, f"({e})*c", {**V, "c": ("CAMERA", m, "clip_start")})      # ce que la caméra de la scène ne voit pas, trop près ou trop loin, ne se voit pas ici non plus
    pilote(d, "clip_end", -1, f"({e})*max(c,p+1)+50", {**V, **P, "c": ("CAMERA", m, "clip_end")})
    G = {"g": V["g"]}
    for i, n in enumerate(("shift_x", "shift_y")):
        pilote(d, n, -1, "s", {"s": ("CAMERA", m, n)})
        pilote(vue, "location", i, "-s*g", {"s": ("CAMERA", m, n), **G})
    if "l" in V:
        pilote(d, "lens", -1, "l", {"l": V["l"]})
    else:
        pilote(d, "ortho_scale", -1, "g", G)
    f, h = d.dof, m.dof
    f.use_dof = h.use_dof
    for n in ("aperture_blades", "aperture_rotation", "aperture_ratio"):
        setattr(f, n, getattr(h, n))
    but = ("ECART", cam, h.focus_object) if h.focus_object else ("CAMERA", m, "dof.focus_distance")
    pilote(d, "dof.focus_distance", -1, f"({e})*q", {**V, "q": but})
    pilote(d, "dof.aperture_fstop", -1, f"f/max({e},.0001)", {**V, "f": ("CAMERA", m, "dof.aperture_fstop")})


# ---------------------------------------------------------------- la profondeur, trouvée toute seule
def _vus(scene, objets, cam):
    """[(surface à l'écran, le plus près, le plus loin)] de ce qui est dans le cadre"""
    from mathutils import Vector
    inv, d, out = cam.matrix_world.normalized().inverted(), cam.data, []
    r = scene.render
    demi = (d.ortho_scale if d.type == "ORTHO" else d.sensor_width / d.lens) / 2
    haut = demi * min(1, r.resolution_y / r.resolution_x)
    for o in objets:
        if o.type not in {"MESH", "CURVE", "SURFACE", "FONT", "META", "GREASEPENCIL"}:
            continue
        P = [inv @ o.matrix_world @ Vector(q) for q in o.bound_box]
        z = [-q.z for q in P]
        if min(z) <= d.clip_start:
            continue                                    # la caméra est dedans : un sol, un mur, un ciel
        X, Y = zip(*((q.x, q.y) if d.type == "ORTHO" else (q.x / -q.z, q.y / -q.z) for q in P))
        w, h = min(max(X), demi) - max(min(X), -demi), min(max(Y), haut) - max(min(Y), -haut)
        if w > 0 and h > 0:
            out.append((w * h / (4 * demi * haut), min(z), max(z)))
    return out


def trouver(scene, objets, cam):
    """Juste derrière le sujet : ce qui tient le plus de place dans le cadre sans être le décor, et ce qui le touche en profondeur"""
    L = _vus(scene, objets, cam)
    sujets = [q for q in L if q[0] < .6 and q[2] < 3 * q[1]]
    if not sujets:
        return max(.01, sum(L[0][1:]) / 2) if L else 10.0
    _s, a, b = max(sujets)
    for _n in range(3):                                 # un personnage est souvent en plusieurs morceaux
        jeu = (b - a) * .25
        proches = [q for q in sujets if q[1] <= b + jeu and q[2] >= a - jeu and q[2] - q[1] <= 2 * max(b - a, .01)]
        a, b = min([a, *(q[1] for q in proches)]), max([b, *(q[2] for q in proches)])
    return b + max(.02 * b, .1 * (b - a))
