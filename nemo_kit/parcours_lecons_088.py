"""Les leçons des parcours guidés, suite : une entrée et sa sortie, puis des calques éclairés"""
import bpy
from . import comp, eclairage, eclairage_ui, lampes, panes, parcours_lieux as at
from .parcours_gestes import LOC, Course, S, Step, bigger, every, head, keys, is_picked, pick, playing, take, yes
from .parcours_lieux import obj, shape
from .reperes import T

RONDS = "Rouge", "Jaune", "Bleu"


# ---------------------------------------------------------------- une entrée, puis sa sortie
def montent(s):
    """Trois ronds montent ensemble, sur une demi-seconde"""
    for n, x, c in reversed(tuple(zip(RONDS, (380, 640, 900), ((.9, .16, .1), at.SUN, (.2, .42, .9))))):
        shape(n, "ELLIPSE", 200, (x, 360), c)
        o = obj(n)
        y = o.location.y
        for f, d in ((0, 3.4), (14, 0)):
            o.location.y = y - d
            o.keyframe_insert(LOC, frame=f)
    T().drop_keys(bpy.context)


def marques(n):
    return T().key_marks(obj(n), LOC, None) if obj(n) else ()


def prises():
    """Combien de ronds ont toutes leurs clés choisies"""
    return sum(bool(K) and all(on for _f, on in K) for K in map(marques, RONDS))


def departs():
    return tuple(keys(n, LOC)[0] for n in RONDS if keys(n, LOC))


def etales():
    return len(set(departs())) == 3


def ouvertes():
    return every(*[bool(obj(n)) and LOC not in T().shown(obj(n)) and (T().show(obj(n), [LOC]) or True) for n in RONDS])


def libres():
    """Les trois lignes ouvertes, aucune clé choisie"""
    fait = bool(T().picked_keys(bpy.context))
    T().drop_keys(bpy.context)
    return every(ouvertes(), head(0), fait)


def choisies():
    if prises() == 3:
        return ouvertes()
    pick(*RONDS)
    ouvertes()
    for fc in T().all_curves([obj(n) for n in RONDS if obj(n)]):
        for k in fc.keyframe_points:
            k.select_control_point = True
    return True


def decalees():
    """Les départs déjà étalés, même si l'étape a été passée"""
    fait = choisies()
    if etales():
        return fait
    for i, n in enumerate(RONDS):
        for fc in T().curves_for(obj(n), LOC, None) if obj(n) else ():
            for k in fc.keyframe_points:
                k.co.x += 6 * i
                k.handle_left.x += 6 * i
                k.handle_right.x += 6 * i
            fc.update()
    return True


def combien():
    return sum(len(keys(n, LOC)) for n in RONDS)


leaving = Course("sortie", "Une entrée, puis sa sortie", montent, [
    Step("Choisis toutes les clés", "Tire un rectangle autour des clés des trois ronds, dans la timeline.",
         lambda: at.key(RONDS[0], LOC) + at.key(RONDS[-1], LOC), prises, lambda was, now: now == 3 and was < 3, libres),
    Step("Étale-les en cascade", "Clique sur ce bouton, bouge la souris vers la droite, puis clique : chaque rond part après l'autre.",
         lambda: at.key_tool("WAVE"), etales, yes, choisies),
    Step("Va plus loin", "Clique dans la règle, vers 2 secondes : c'est là que la sortie va commencer.",
         lambda: at.ruler(50), lambda: S().frame_current, lambda was, now: now != was and now >= 40, lambda: every(decalees(), head(30))),
    Step("Crée la sortie", "Ce bouton recopie l'entrée à l'envers. Le dernier arrivé part en premier.",
         lambda: at.key_tool("EXIT"), combien, bigger, lambda: every(decalees(), S().frame_current < 40 and head(50))),
    Step("Regarde", "Lance la lecture.",
         lambda: at.play(), playing, yes, lambda: head(0)),
], end="Les boutons voisins calent les clés sur la tête de lecture ou les jouent à l'envers. ‹Maj› et ‹Alt› changent ce qu'ils font.", tip="Étaler des clés en cascade et recopier l'entrée à l'envers")


# ---------------------------------------------------------------- lumière et ombre
FOND, LUNE = "Ciel", "Lune"


def scene_plate(s):
    """Une lune devant un grand ciel clair, tous deux en 3D"""
    shape(FOND, "RECT", 1500, (640, 360), (.85, .82, .75))
    shape(LUNE, "ELLIPSE", 260, (560, 380), (.95, .25, .12))
    comp.deepen(s)
    for n, z in ((FOND, 0), (LUNE, 1.6)):
        obj(n)["ak_3d"] = True
        obj(n).location.z = z
    T().pick(bpy.context, [])


def lampe():
    L = lampes.lampes(S())
    return L[0] if L else None


def eclairee():
    """Une lumière dans la compo, choisie, ses réglages en vue"""
    fait = take("SELECT")
    if lampe() is None:
        T().pick(bpy.context, [])
        bpy.ops.nemo_kit.lumiere(genre="SPOT")
        fait = True
    panes.show(bpy.context, PROPS)
    return every(fait, pick(lampe().name)) if lampe() else fait


def lune_choisie():
    return every(eclairee(), pick(LUNE))


PROPS = "Propriétés"
volet = lambda: at.pane(PROPS, eclairage_ui.AK_PT_lumiere.__name__)


def ombre():
    return round(lampe().data.shadow_soft_size, 3) if lampe() else 0


def sur_lune(cle, vide=0):
    return round(obj(LUNE).get(cle, vide), 1) if obj(LUNE) else vide


lighting = Course("lumiere", "Éclairer ses calques", scene_plate, [
    Step("Ajoute une lumière", "Clic droit dans un endroit vide de la compo : Nouveau, Lumière, Projecteur.",
         lambda: at.canvas(), lambda: len(lampes.lampes(S())), bigger, lambda: every(take("SELECT"), pick())),
    Step("Règle sa force", "Tire le nombre Intensité. À 100 %, un calque en face d'elle montre sa vraie couleur.",
         volet, lambda: round(lampe().get(eclairage.FORCE, 0), 1) if lampe() else 0, None, eclairee),
    Step("Adoucis l'ombre", "Tire Ombres floues vers la droite : le bord de l'ombre devient doux.",
         volet, ombre, bigger, eclairee),
    Step("Choisis la lune", "Clique sur Lune, dans la liste des calques.",
         lambda: at.label(LUNE), is_picked(LUNE), yes, eclairee),
    Step("Garde-la visible dans le noir", "Tire Ambiance : c'est ce qui reste du calque quand rien ne l'éclaire.",
         volet, lambda: sur_lune(eclairage.AMB), None, lune_choisie),
    Step("Enlève son ombre", "Clique sur « Porte une ombre » : elle est éclairée, mais n'assombrit plus le ciel.",
         volet, lambda: bool(obj(LUNE)) and not obj(LUNE).visible_shadow, yes, lune_choisie),
], end="Intensité et Ambiance s'animent avec leur chronomètre. La caméra a un flou de profondeur, dans le même volet.", tip="Une lumière, son ombre, et ce que chaque calque en reçoit")
