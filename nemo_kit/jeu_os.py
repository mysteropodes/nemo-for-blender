"""Jeu de dessins, le numéro qui suit un os : la main se ferme quand le poignet tourne, la tête passe du profil à la face.
Deux pilotes simples de Blender, sans espace de noms : l'un lit l'angle, l'autre range la plage d'angles en autant de parts qu'il y a de dessins. Le fichier se rend sans le kit, scripts interdits.
Pas de marge contre le tremblement sur une frontière : il faudrait se souvenir du dessin d'avant, et un pilote n'a pas de mémoire. L'image 40 ne serait plus la même selon qu'on y arrive
en lisant ou en sautant dessus, ni d'une machine de rendu à l'autre."""
import math
import bpy
from . import dossier, fx_pile, jeu, rig, rig_math
from .rig_shape import chains
from .reperes import T

DE, A = jeu.PLAGE
DEPART = -60.0, 60.0


# ---------------------------------------------------------------- ce qu'on peut suivre
def _paires(o):
    """Les os de Shapper : d'un pin au suivant de sa chaîne"""
    L = rig.pins(o)
    return [(L[k], L[b]) for k, (_a, b) in enumerate(rig_math.spans(chains(L))) if b != k]


def cibles(scene, o):
    """[(clé, nom, calque)] de tout ce que ce jeu peut suivre : les os de maillage et d'armature, ceux de Shapper, puis la rotation des calques.
    Ce que le jeu cache lui-même n'en est pas : un os ne peut pas décider s'il existe"""
    L = [x for x in scene.objects if x is not None and not x.library and dossier.LOW not in x and (x == o or o not in jeu.maitres(x))]
    L.sort(key=lambda x: (x != o, x.ak_ordre, x.name))
    os_ = [(f"OS\n{x.name}\n{b.name}", b.name, x.parent or x) for x in L if x.type == "ARMATURE" for b in x.pose.bones]
    pins = [(f"PIN\n{p.name}\n{q.name}", f"{p.name.split(' – ')[0]} → {q.name.split(' – ')[0]}", x) for x in L if x.type in rig.KINDS for p, q in _paires(x)]
    turn = [(f"ROT\n{x.name}\n", "Rotation", x) for x in L if x.type not in {"ARMATURE", "CAMERA", "LIGHT", "SPEAKER"} and rig.AT not in x and x.rotation_mode in {"XYZ", "XZY", "YXZ", "YZX", "ZXY", "ZYX"}]
    return os_ + pins + turn


def _axe(x, nom):
    """L'axe de l'os qui regarde la caméra, et son sens : tourner autour de lui, c'est tourner dans l'image"""
    M = x.matrix_world.to_3x3() @ x.data.bones[nom].matrix_local.to_3x3()
    j = max(range(3), key=lambda j: abs(M[2][j]) + (.01 if j == 2 else 0))
    return j, 1 if M[2][j] >= 0 else -1


# ---------------------------------------------------------------- suivre, lâcher
def branche(o, p, cle):
    """Le réglage p de cet objet lit, en degrés, l'angle de cet os, de ces deux pins ou de ce calque. Faux si l'os a disparu"""
    genre, nom, plus = cle.split("\n")
    x = bpy.data.objects.get(nom)
    if x is None:
        return False
    jeu.lache(o, p)
    if genre == "OS":
        j, s = _axe(x, plus)
        fc = jeu.pilote(o, p, "degrees(r)" if s > 0 else "-degrees(r)", [("r", x, "")])
        v = fc.driver.variables[0]
        v.type = "TRANSFORMS"
        t = v.targets[0]
        t.id, t.bone_target, t.transform_type, t.transform_space, t.rotation_mode = x, plus, "ROT_" + "XYZ"[j], "LOCAL_SPACE", "XYZ"
    elif genre == "PIN":
        y = bpy.data.objects.get(plus)
        (a, b), (c, d) = x["ak_rest"][:2], y["ak_rest"][:2]
        rest = math.degrees(math.atan2(d - b, c - a))
        jeu.pilote(o, p, f"{rest:.4f}-degrees(atan2(d-b,c-a))", [("a", x, "location[0]"), ("b", x, "location[1]"), ("c", y, "location[0]"), ("d", y, "location[1]")])
    else:
        jeu.pilote(o, p, "-degrees(r)", [("r", x, "rotation_euler[2]")])       # positif : dans le sens des aiguilles d'une montre, comme dans la timeline
    return True


def suivre(o, cle):
    """Le numéro du jeu suit cet os, ou la rotation de ce calque. Les clés du numéro restent dessous : elles reviennent si on ne suit plus"""
    if bpy.data.objects.get(cle.split("\n")[1]) is None:
        return False
    for k, v in zip((DE, A), DEPART):
        if k not in o:
            o[k] = v
            o.id_properties_ui(k).update(min=-360.0, max=360.0, soft_min=-180.0, soft_max=180.0, precision=0, description="Angle où commence le premier dessin" if k == DE else "Angle où finit le dernier dessin")
    o[jeu.ANGLE] = 0.0
    branche(o, f'["{jeu.ANGLE}"]', cle)
    range_(o)
    return True


def lacher(o):
    """Le numéro ne suit plus rien, et garde le dessin du moment"""
    n = jeu.numero(o)
    for p in (f'["{jeu.ANGLE}"]', jeu.chemin(o)):
        jeu.lache(o, p)
    o.pop(jeu.ANGLE, None)
    if not T().curves_for(o, jeu.chemin(o)):
        o[jeu.chemin(o)[2:-2]] = n
    o.update_tag()


def suit(o):
    return jeu.ANGLE in o


def range_(o):
    """Le pilote du numéro : la plage en parts égales. L'angle se lit au plus près du milieu de la plage, un tour de plus ou de moins ne change rien"""
    if not suit(o):
        return
    n = max(1, len(jeu.lu(o)["m"]))
    jeu.lache(o, jeu.chemin(o))
    jeu.pilote(o, jeu.chemin(o), f"min(max(floor((x-360*floor((x-(a+b)/2+180)/360)-a)/(b-a or 1)*{n}+.00001),0),{n - 1})+1", [(k, o, f'["{q}"]') for k, q in (("x", jeu.ANGLE), ("a", DE), ("b", A))])
    o.update_tag()


def qui(o, p):
    """Le nom de ce que lit ce réglage branché, ou None s'il a disparu"""
    fc = next((d for d in o.animation_data.drivers if d.data_path == p), None) if o.animation_data else None
    V = [(v.targets[0].id, v.targets[0].bone_target) for v in fc.driver.variables] if fc else []
    if not V or any(i is None for i, _b in V):
        return None
    i, bone = V[0]
    return f"{bone} · {(i.parent or i).name}" if bone and bone in i.pose.bones else None if bone else f"{V[0][0].name.split(' – ')[0]} → {V[2][0].name.split(' – ')[0]} · {i.parent.name if i.parent else ''}" if len(V) == 4 else f"Rotation · {i.name}"


def lu(o):
    """(ce qu'on suit, ou None s'il a disparu ; l'angle ramené près de la plage ; son début ; sa fin)"""
    a, b = o[DE], o[A]
    x = o[jeu.ANGLE]
    return qui(o, f'["{jeu.ANGLE}"]'), x - 360 * math.floor((x - (a + b) / 2 + 180) / 360), a, b


def register():
    jeu.COMPTE.append(range_)


def unregister():
    jeu.COMPTE.clear()
