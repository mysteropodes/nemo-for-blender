"""Les leçons des parcours guidés, suite : un dessin répété par le Duplicateur, un dégradé, et des compos posées qui ont chacune leur texte"""
import bpy
from . import cloneur_pose, cloneur_table, comp_lu, expose, expose_propose, fx, fx_degrade, fx_pile, panes, parcours_lieux as at
from .comp_layer import settle
from .parcours_etat import CHILD
from .parcours_gestes import Course, S, Step, bigger, every, head, pick, playing, take, yes
from .parcours_lecons_outils import find_effect
from .parcours_lieux import obj, shape, words
from .reperes import T

PROPS, CARDS = "Propriétés", "Effets"


def number(name, kind):
    """Le numéro de cet effet sur ce calque"""
    return next((i for i, k, on in fx_pile.stack(obj(name)) if k == kind and on), None) if obj(name) else None


def value(name, kind, key, empty=0):
    i = number(name, kind)
    v = empty if i is None else obj(name).get(fx_pile.prop(i, key), empty)
    return round(v, 2) if isinstance(v, float) else v


def dressed(name, kind):
    """Le calque choisi, avec cet effet, ses réglages en vue"""
    done = every(pick(name), take("SELECT"))
    if obj(name) and number(name, kind) is None:
        fx.add(bpy.context, obj(name), kind)
        done = True
    panes.show(bpy.context, CARDS)
    return done


def searched(name, word):
    find_effect(word)
    return every(pick(name), True)


card = lambda: at.pane(CARDS, "AK_PT_controls")


# ================================================================ Le Duplicateur animé
DROP, CLONE = "Pastille", cloneur_table.KIND
COPIES, COMING = "n", "venue"


def one_drop(s):
    shape(DROP, "ROUND", 90, (640, 360), at.SUN)


def picture():
    """Le modèle posé : ce que ses réglages ont de particulier"""
    return tuple(value(DROP, CLONE, k) for k in ("dispo", "n", "rangs", "rayon"))


def cloned(clock=False):
    done = dressed(DROP, CLONE)
    if clock and value(DROP, CLONE, "dispo") != cloneur_table.RING:
        cloneur_pose.model(obj(DROP), number(DROP, CLONE), "Horloge", S())
        fx.rebuild(obj(DROP))
        done = True
    return done


def arriving():
    """L'avancement, à la tête de lecture"""
    i = number(DROP, CLONE)
    L = T().curves_for(obj(DROP), fx_pile.path(i, COMING), None) if i is not None else ()
    return tuple(round(k.co.y) for c in L for k in c.keyframe_points)


def arrived():
    """Deux clés sur l'avancement : les copies arrivent en une seconde et demie"""
    done, o = cloned(True), obj(DROP)
    if o and len(arriving()) < 2:
        i = number(DROP, CLONE)
        for f, v in ((0, 0.0), (36, 100.0)):
            o[fx_pile.prop(i, COMING)] = v
            o.keyframe_insert(fx_pile.path(i, COMING), frame=f)
        S().frame_set(0)                                # l'image montre la première clé
        done = True
    return every(done, head(0))


cloning = Course("duplicateur", "Un motif qui s'anime", one_drop, [
    Step("Ajoute le duplicateur", "Dans la liste des effets, clique sur Duplicateur animé : la pastille devient une grille.",
         lambda: at.pane(PROPS, "AK_PT_presets"), lambda: number(DROP, CLONE) is not None, yes, lambda: searched(DROP, "Duplicateur animé")),
    Step("Prends un modèle", "À côté de Modèle, clique sur Choisir, puis Horloge : douze copies en cercle.",
         card, picture, None, cloned),
    Step("Change le nombre", "Tire le nombre Copies : les écarts se refont tout seuls.",
         card, lambda: value(DROP, CLONE, COPIES), None, lambda: cloned(True)),
    Step("Regarde-les arriver", "Deux clés font monter Avancement de 0 à 100. Lance la lecture.",
         lambda: at.play(), playing, yes, arrived),
], end="Ordre d'arrivée, Rebond et Hasard changent tout le mouvement. Le duplicateur marche aussi sur un texte ou une image.", tip="Une grille, un cercle ou une spirale de copies qui arrivent une à une")


# ================================================================ Un dégradé
MOON, SHADE = "Lune", "degrade"


def one_moon(s):
    shape(MOON, "ROUND", 760, (640, 360), at.SKY)


def plain():
    """Une couleur unie, la ligne Fond en vue"""
    done, o = every(pick(MOON), take("SELECT")), obj(MOON)
    panes.show(bpy.context, PROPS)
    if number(MOON, SHADE) is not None:
        fx.save(o, [q for q in fx_pile.stack(o) if q[1] != SHADE])
        done = True
    return done


def shaded(ring=None):
    done = dressed(MOON, SHADE)
    if ring is not None and (value(MOON, SHADE, "genre") > .5) != ring:
        bpy.ops.nemo_kit.degrade_kind(to="RING" if ring else "LINE", part=1)
        done = True
    return done


def stops():
    """Les couleurs du dégradé et leur place"""
    i = number(MOON, SHADE)
    return tuple((round(p), *(round(v, 2) for v in c[:3])) for p, c in fx_degrade.read(obj(MOON), i)) if i is not None else ()


shading = Course("degrade", "Un dégradé", one_moon, [
    Step("Remplace l'uni", "Dans Propriétés, clique sur la flèche au bout de la ligne Fond, puis Dégradé droit.",
         lambda: at.pane(PROPS, "AK_PT_selected"), lambda: number(MOON, SHADE) is not None, yes, plain),
    Step("Passe au rond", "Dans Effets, clique sur Rond : les couleurs partent du centre.",
         card, lambda: value(MOON, SHADE, "genre") > .5, yes, lambda: shaded(False)),
    Step("Retourne-le", "La double flèche, à côté de Rond, inverse l'ordre des couleurs.",
         card, stops, lambda was, now: len(now) == len(was) and now != was, lambda: shaded(True)),
    Step("Ajoute une couleur", "Au-dessus de la bande, clique sur le + : une étape de plus. Elle se tire sur la bande.",
         card, lambda: len(stops()), bigger, lambda: shaded(True)),
], end="Chaque couleur et chaque place s'animent avec leur chronomètre. Le contour peut avoir son propre dégradé.", tip="Remplir une forme de plusieurs couleurs, droit ou rond")


# ================================================================ Une compo, plusieurs textes
CARTON, WORD = "Carton", "Bonjour"


def cards():
    """Les compos posées, de haut en bas, dans la compo comme dans la liste"""
    return sorted(comp_lu.uses(S()), key=lambda k: -k.location.y)


def two_cards(s):
    """Le même carton, posé deux fois"""
    shape(CARTON, "ROUND", 960, (640, 220), at.SKY, .36)
    words(WORD, 110, (640, 226))
    pick(CARTON, WORD)
    bpy.ops.nemo_kit.comp("EXEC_DEFAULT", do="NEW", name=CARTON)
    k = cards()[0]
    comp_lu.comp_of(k)[CHILD] = True
    T().pick(bpy.context, [k])
    bpy.ops.nemo_kit.duplicate()
    k.location.y -= 2.8                                 # la copie est au-dessus dans la liste : elle l'est aussi dans la compo
    bpy.context.view_layer.update()


def card_row(n):
    from . import dossier
    L = cards()
    if len(L) < 2:
        raise at.Away("Une des deux compos n'est plus là.", "Recommencer la leçon", at.again)
    return dossier.folder(L[n]).name


def held(n):
    L = cards()
    return len(L) == 2 and L[n].select_get()


def hold_card(n):
    L = cards()
    if len(L) < 2 or held(n) and len(bpy.context.selected_objects) == 1:
        return False
    T().pick(bpy.context, [L[n]])
    return True


def shared():
    """Le réglage exposé du carton"""
    L = cards()
    s = comp_lu.comp_of(L[0]) if L else None
    return next((e for e in expose.listed(s) if e.genre == expose.TXT), None) if s else None


def open_text(n, ready=True):
    """Cette copie choisie, le texte exposé ou non"""
    panes.show(bpy.context, PROPS)
    done = every(take("SELECT"), hold_card(n))
    if ready and shared() is None and cards():
        s = comp_lu.comp_of(cards()[0])
        kind, title, L = next(q for q in expose_propose.proposals(s) if q[0] == expose.TXT)
        expose.add(s, L, title)
        settle(S())                                     # chaque copie reçoit tout de suite sa valeur
        T().redraw()
        done = True
    return done


def said(n):
    L, e = cards(), shared()
    return L[n].get(expose.key(e), WORD) if len(L) == 2 and e else WORD


exposed = lambda: at.pane(PROPS, "AK_PT_expose")

sharing = Course("exposes", "Une compo, plusieurs textes", two_cards, [
    Step("Choisis le premier carton", "La même compo est posée deux fois. Clique sur la ligne du haut.",
         lambda: at.label(card_row(0)), lambda: held(0), yes, lambda: every(pick(), take("SELECT"))),
    Step("Expose son texte", "Dans Réglages exposés, sous Proposés, clique sur le + de Bonjour.",
         exposed, lambda: shared() is not None, yes, lambda: open_text(0, False)),
    Step("Change-le ici", "Écris un autre mot dans ce champ, puis ‹Entrée›. L'autre carton ne bouge pas.",
         exposed, lambda: said(0), None, lambda: open_text(0)),
    Step("Passe au deuxième", "Clique sur l'autre carton : il a le même réglage, avec sa propre valeur.",
         lambda: at.label(card_row(1)), lambda: held(1), yes, lambda: open_text(0)),
    Step("Donne-lui son mot", "Écris le sien. Une seule compo à dessiner, autant de textes que de copies.",
         exposed, lambda: said(1), None, lambda: open_text(1)),
], end="Une couleur, une image, une vidéo ou une position s'exposent aussi : clic droit sur le réglage, Exposer ce réglage.", tip="La même compo posée deux fois, avec un texte différent")
