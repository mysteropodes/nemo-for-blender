"""L'animation d'un modèle 3D : ses clés sont celles du fichier, lues depuis le début de son calque, à la vitesse et en boucle si on le veut.
Chaque objet du modèle porte ses animations dans l'éditeur NLA de Blender, une piste par animation : une seule joue, les autres se taisent. Tout reste natif."""
import bpy
from . import temps_lecture
from .decor_marques import modele
from .modele3d_copie import dossier, seul

DEBUT, VITESSE, BOUCLE, CLIP = "ak_modele3d_debut", "ak_modele3d_vitesse", "ak_modele3d_boucle", "ak_modele3d_clip"       # sur le calque
IPS, PISTE = "ak_modele3d_ips", "NK "                   # sur le dossier : la cadence de ses clés. Le nom de nos pistes commence ainsi


def porteurs(c):
    """Tout ce qui peut porter des clés dans ce dossier"""
    out = []
    for o in c.objects:
        out += [o, *([k] if (k := getattr(o.data, "shape_keys", None)) else [])]
    for m in {m for o in c.objects if o.type == "MESH" for m in o.data.materials if m and m.node_tree}:
        out += [m, m.node_tree]
    return [x for x in out if x.animation_data and (x.animation_data.action or x.animation_data.nla_tracks)]


def _pistes(x):
    """Ses animations, une par piste, sous leur nom dans le fichier"""
    ad, L = x.animation_data, {}
    for t in reversed(list(ad.nla_tracks)):             # la première du fichier est au-dessus des autres
        if t.strips and t.strips[0].action:
            L.setdefault(t.name, (t.strips[0].action, t.strips[0].action_slot))
        ad.nla_tracks.remove(t)
    if ad.action:
        if ad.action not in {a for a, _s in L.values()}:
            L[ad.action.name.rpartition("|")[2]] = ad.action, ad.action_slot
        ad.action = None
    for nom, (a, s) in L.items():
        t = ad.nla_tracks.new()
        t.name = PISTE + nom
        q = t.strips.new(nom, 0, a)
        if s is not None:
            q.action_slot = s
        q.extrapolation = "HOLD"
        t.mute = True


def clips(c):
    """{nom d'une animation: (sa première image, sa dernière)}, la même pour tous les objets qu'elle bouge"""
    out = {}
    for x in porteurs(c) if c else ():
        for t in x.animation_data.nla_tracks:
            if t.name.startswith(PISTE) and t.strips:
                a, b = t.strips[0].action.frame_range
                n = t.name[len(PISTE):]
                q = out.get(n, (a, b))
                out[n] = min(a, q[0]), max(b, q[1])
    return {n: q for n, q in out.items() if q[1] - q[0] > .01}


def commence(o, c, scene, ips, debut=None):
    """Range les animations du fichier et fait jouer la première, depuis le début du calque"""
    c[IPS] = float(ips)
    for x in porteurs(c):
        _pistes(x)
    L = clips(c)
    if not L:
        for k in (DEBUT, VITESSE, BOUCLE, CLIP):
            o.pop(k, None)
        return
    o[DEBUT] = float(debut if debut is not None else (o.ak_entree if o.ak_duree else scene.frame_start))
    o[VITESSE], o[BOUCLE], o[CLIP] = o.get(VITESSE, 100.0), o.get(BOUCLE, 1), next(iter(L))
    place(o, scene)


# ---------------------------------------------------------------- mettre à l'heure
def _heure(o, scene):
    """L'image du calque à chaque image de la compo : ailleurs que dans une compo posée, la même"""
    if temps_lecture.FLAG not in scene:
        return None
    return lambda f: temps_lecture.clock(scene, f)(o)


def _voulu(o, c, scene):
    """Ce que doivent dire les pistes : (animation, début, échelle, répétitions, ses bornes), ou une liste d'images quand le temps du dossier n'est pas droit"""
    L = clips(c)
    nom = o.get(CLIP) if o.get(CLIP) in L else next(iter(L))
    a, b = L[nom]
    fps = scene.render.fps / scene.render.fps_base
    k = fps / c.get(IPS, fps) * 100 / max(1.0, o.get(VITESSE, 100.0))
    debut, h, x, y = o[DEBUT], _heure(o, scene), scene.frame_start, max(scene.frame_end, scene.frame_start + 1)
    if h:
        lu = [h(f) for f in range(x, y + 1)]
        pas = (lu[-1] - lu[0]) / (y - x)
        if pas <= .001 or any(abs(v - lu[0] - i * pas) > .01 for i, v in enumerate(lu)):
            tour = b - a
            dans = lambda v: (max(0.0, v - debut) / k)
            return nom, x, y, [round(a + (dans(v) % tour if o.get(BOUCLE) else min(dans(v), tour)), 3) for v in lu]
        debut, k = x + (debut - lu[0]) / pas, k / pas
    fois = min(1000.0, max(1.0, (y - debut) / ((b - a) * k) + 1)) if o.get(BOUCLE) else 1.0
    return nom, round(debut, 3), round(k, 6), round(fois, 3), a, b


def _regle(q, v):
    """Une piste se met à l'heure"""
    if len(v) == 4:
        _nom, x, y, lu = v
        q.use_animated_time = True
        q.repeat = q.scale = 1.0
        q.action_frame_start, q.action_frame_end = q.action.frame_range
        q.frame_start, q.frame_end = x, y               # en dernier : les réglages d'avant ramènent la piste à la longueur de l'animation
        fc = q.fcurves.find("strip_time") or q.fcurves.new("strip_time")
        fc.keyframe_points.clear()
        fc.keyframe_points.add(len(lu))
        fc.keyframe_points.foreach_set("co", [w for i, z in enumerate(lu) for w in (x + i, z)])
        for p in fc.keyframe_points:
            p.interpolation = "CONSTANT"
        fc.update()
        return
    _nom, debut, k, fois, a, b = v
    q.use_animated_time = False
    q.action_frame_start, q.action_frame_end = a, b
    q.scale, q.repeat = k, fois
    q.frame_start_ui = debut


def signe(o, scene):
    c = dossier(o)
    return str(_voulu(o, c, scene)) if DEBUT in o and clips(c) else ""


SIGNE = "ak_modele3d_signe"                             # sur le dossier : ce que disent ses pistes


def en_retard(o, scene):
    """Ses pistes disent-elles autre chose que ses réglages ?"""
    s = signe(o, scene)
    return bool(s) and dossier(o).get(SIGNE) != s


def place(o, scene):
    """Son animation part de son début → vrai si elle a changé"""
    if not modele(o) or not en_retard(o, scene):
        return False
    s = signe(o, scene)
    c = seul(o) if SIGNE in dossier(o) else dossier(o)
    v = _voulu(o, c, scene)
    for x in porteurs(c):
        for t in x.animation_data.nla_tracks:
            if t.name.startswith(PISTE):
                t.mute = t.name[len(PISTE):] != v[0]
                if not t.mute:
                    _regle(t.strips[0], v)
    c[SIGNE] = s
    return True


def decale(objs, delta):
    """Le calque glisse dans le temps avec ses clés : l'animation du modèle le suit"""
    for o in objs:
        if modele(o) and DEBUT in o:
            o[DEBUT] += delta
            for s in o.users_scene:
                place(o, s)


def cadence(scene, a, k):
    """La compo change d'images par seconde : le début garde sa place en secondes"""
    for o in scene.objects:
        if modele(o) and DEBUT in o and "ak_cp_de" not in o:
            o[DEBUT] = a + (o[DEBUT] - a) * k


def accorde(scene):
    """Remet à l'heure tous les modèles de cette compo → en a-t-on changé un ?"""
    return any([place(o, scene) for o in scene.objects if modele(o)])
