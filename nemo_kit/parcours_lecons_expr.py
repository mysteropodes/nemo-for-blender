"""Les leçons des parcours guidés, suite : une expression, et un chemin dessiné à la souris"""
import bpy
from . import expr_commandes, expr_dessin, expr_notes, expr_saisie, parcours_lieux as at, tl_places, traj, traj_cles
from .parcours_gestes import LOC, Course, S, Step, every, head, keys, more, off, pick, playing, show, take, yes
from .parcours_lieux import obj, shape
from .reperes import T

SQUARE, SUN, TEXT = "Carré", "Soleil", "wiggle(2, 60)"


# ================================================================ Une expression
def one_square(s):
    shape(SQUARE, "RECT", 400, (640, 370), at.SKY)


def note():
    return expr_notes.rec(obj(SQUARE), LOC) if obj(SQUARE) else None


def shaking():
    """wiggle est écrit, validé, et il commande"""
    r = note()
    return bool(r and r["on"] and not r.get("err") and "wiggle(" in r["t"] and not expr_saisie.editing(obj(SQUARE), LOC))


def opened():
    return bool(obj(SQUARE)) and expr_saisie.is_open(obj(SQUARE), LOC)


def closed():
    """La position montrée, sans expression"""
    done = show(SQUARE, LOC)
    if expr_saisie.live is not None:
        expr_saisie.close(False)
    if note():
        expr_commandes.restore(obj(SQUARE), LOC, None)
        done = True
    return done


def written():
    """L'expression en place, son texte montré"""
    done, o = show(SQUARE, LOC), obj(SQUARE)
    if o and not shaking():
        if expr_saisie.live is not None:
            expr_saisie.close(False)
        expr_commandes.put(o, LOC, TEXT)
        done = True
    if o and not opened():
        expr_saisie.fold(o, LOC)
        done = True
    return done


def formula():
    """Ce qui est écrit et validé, ou rien"""
    return note()["t"] if shaking() else ""


def field():
    return at.line(SQUARE, expr_saisie.EX + LOC)


def entry():
    """Le chronomètre, puis la ligne qu'il ouvre"""
    return field() if opened() else at.spot(SQUARE, "WATCH", LOC)


def switch():
    """Le bouton = de la ligne de l'expression"""
    w, _a, r, y0, y1 = at.row(SQUARE, expr_saisie.EX + LOC)
    x, u = tl_places.VALUE + expr_dessin.ICONS["ON"], T().px
    return at.place(w, r, u(x - 11), y0, u(x + 11), y1)


writing = Course("expression", "Une expression", one_square, [
    Step("Écris wiggle", "‹Alt›+clic sur le chronomètre de Position, tape wiggle(2, 60), puis ‹Cmd+Entrée› : deux secousses par seconde, de 60 pixels.",
         entry, shaking, yes, closed),
    Step("Regarde", "Lance la lecture : le carré tremble, sans une seule clé.",
         lambda: at.play(), playing, yes, lambda: every(written(), head(0))),
    Step("Change la force", "Clique dans le texte, remplace 60 par 200, puis ‹Cmd+Entrée› : le carré saute plus loin.",
         field, formula, lambda was, now: now not in ("", was), written),
    Step("Éteins-la", "Clique sur le signe = : l'expression reste écrite, mais ne commande plus.",
         switch, shaking, off, written),
], end="Le menu du champ range les mots à essayer. ‹Alt›+clic sur le chronomètre enlève l'expression. Un tableau CSV ou JSON importé se lit ici aussi.", tip="Écrire une formule à la place des clés")


# ================================================================ Un chemin dessiné à la souris
def far_sun(s):
    shape(SUN, "ELLIPSE", 260, (260, 480), at.SUN)


def path():
    """Un chemin tout fait, si l'étape d'avant a été passée"""
    done, o = every(show(SUN, LOC), take("SELECT")), obj(SUN)
    if o and len(keys(SUN, LOC)) < 2:
        x, y = o.location.x, o.location.y
        for f, dx, dy in ((0, 0, 0), (12, 2.6, 2.2), (20, 4.4, -.4), (45, 7.2, 1.4)):
            o.location.x, o.location.y = x + dx, y + dy
            o.keyframe_insert(LOC, frame=f)
        S().frame_set(0)                                # la compo montre la première clé
        done = True
    return done


def even():
    """Combien de clés glissent dans le temps pour garder la même vitesse"""
    return sum(bool(traj.roving(k)) for fc in traj_cles.curves(obj(SUN)).values() for k in fc.keyframe_points) if obj(SUN) else 0


def uneven():
    done = path()
    if even():
        bpy.ops.nemo_kit.trajectory(do="FIX")
        return True
    return done


def first():
    """La place du soleil sur sa première clé"""
    L = T().curves_for(obj(SUN), LOC, None) if obj(SUN) else ()
    return tuple(round(c.keyframe_points[0].co.y, 2) for c in L if c.keyframe_points)


tracing = Course("trajectoire", "Dessiner un chemin", far_sun, [
    Step("Dessine-le", "Menu Animation, Trajectoire, Dessiner à la souris. Puis appuie dans la compo, bouge, et relâche.",
         lambda: at.framed(), lambda: keys(SUN, LOC), more, lambda: every(show(SUN, LOC), take("SELECT"), head(0))),
    Step("Regarde", "Lance la lecture : le soleil refait ton geste, à ta vitesse.",
         lambda: at.play(), playing, yes, lambda: every(path(), head(0))),
    Step("Garde la même vitesse", "Même menu, Clés flottantes dans le temps : le chemin ne change pas, l'allure devient régulière.",
         lambda: at.line(SUN, LOC), even, yes, uneven),
    Step("Parcours-le à l'envers", "Même menu, Parcourir à l'envers : le soleil part de la fin.",
         lambda: at.framed(), first, None, path),
], end="Les points du chemin se tirent dans la compo. Suivre un tracé fait passer un calque sur une forme.", tip="Bouger la souris, et le calque refait le geste")
