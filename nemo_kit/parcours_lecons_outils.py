"""Les leçons des parcours guidés, suite : outils, effets et propriétés, animation 2D"""
import bpy
from mathutils import Vector
from . import outils_familles, parcours_lieux as at
from .parcours_gestes import Course, LOC, ROT, S, SCA, Step, bigger, every, head, hold, is_picked, keys, more, off, pick, playing, pose, show, shows, take, yes
from .parcours_lieux import obj, shape, words
from .reperes import T


# ================================================================ Outils
def turned(name):
    return pose(name, ROT)


def heart(name):
    """Le point d'ancrage, dans le dessin du calque"""
    from . import anchor
    o = obj(name)
    return tuple(round(v, 3) for v in anchor.now(o)) if o else ()


def square_and_disc(s):
    shape("Carré", "RECT", 200, (440, 380), at.SKY)
    shape("Soleil", "ELLIPSE", 200, (820, 380), at.SUN)


choosing = Course("selection", "Sélection et ancrage", square_and_disc, [
    Step("Choisis dans la compo", "Clique sur le carré.",
         lambda: at.layer("Carré"), is_picked("Carré"), yes, lambda: every(pick(), take("SELECT"))),
    Step("Change sa taille", "Tire un coin du cadre. Avec ‹Maj›, il garde ses proportions.",
         lambda: at.layer("Carré"), lambda: pose("Carré", SCA), None, lambda: every(pick("Carré"), take("SELECT"))),
    Step("Prends l'outil Ancrage", "Clique ici. Sa touche : ‹Y›, la souris sur la compo.",
         lambda: at.tool("ANCHOR"), hold, lambda was, now: now == "ANCHOR" != was, lambda: every(pick("Carré"), take("SELECT"))),
    Step("Déplace l'ancrage", "Tire le point au centre vers un coin. Le calque ne bouge pas.",
         lambda: at.layer("Carré", 26), lambda: heart("Carré"), None, lambda: every(pick("Carré"), take("ANCHOR"))),
    Step("Tourne autour", "Tire la valeur de Rotation : le carré tourne autour de son ancrage.",
         lambda: at.value("Carré", ROT), lambda: turned("Carré"), None, lambda: every(show("Carré", ROT), take("SELECT"))),
], end="‹V› revient toujours à la sélection.", tip="Choisir, redimensionner et déplacer le point d'ancrage")


def nothing(s):
    pass


def a_tool():
    return take("RECT") if hold() not in outils_familles.SHAPES else False


def made():
    """Les formes dessinées"""
    return tuple(sorted(o.name for o in S().objects if o.type == "CURVE" and o.get("ak_calque")))


def a_shape():
    L = made()
    if not L:
        shape("Forme", "RECT", 240, (640, 380), at.SKY)
    return every(not L, pick(made()[-1]), take("SELECT"))


def outlined():
    from . import fx_pile
    return any(k == "stroke" and on for o in S().objects for _i, k, on in fx_pile.stack(o))


drawing = Course("formes", "Dessiner des formes", nothing, [
    Step("Prends une forme", "Clique sur l'outil Forme. Sa touche : ‹Q›, la souris sur la compo.",
         lambda: at.tool("SHAPE"), lambda: hold() in outils_familles.SHAPES, yes, lambda: take("SELECT")),
    Step("Dessine-la", "Tire dans la compo, de haut en bas.",
         lambda: at.framed(), made, more, a_tool),
    Step("Garde les proportions", "Dessine une autre forme en tenant ‹Maj›. Avec ‹Alt›, elle part du centre.",
         lambda: at.framed(), made, more, a_tool),
    Step("Change de forme", "Avec la souris sur la compo, appuie encore sur ‹Q› : rectangle, ellipse, polygone, étoile.",
         lambda: at.tool("SHAPE"), hold, lambda was, now: now != was and now in outils_familles.SHAPES, a_tool),
    Step("Ajoute un contour", "Dans Propriétés, coche Contour.",
         lambda: at.pane("Propriétés", "AK_PT_selected"), outlined, yes, a_shape),
], end="Chaque forme est un calque.", tip="Rectangle, ellipse, étoile et contour")


def drawn():
    """(nombre de points, tracé fermé) du tracé le plus riche"""
    out = (0, False)
    for o in S().objects:
        if o.type == "CURVE":
            for p in o.data.splines:
                out = max(out, (len(p.bezier_points), p.use_cyclic_u))
    return out


pen = Course("plume", "La plume", nothing, [
    Step("Prends la plume", "Clique sur la plume. Sa touche : ‹G›, la souris sur la compo.",
         lambda: at.tool("PEN"), hold, lambda was, now: now == "PEN" != was, lambda: take("SELECT")),
    Step("Pose trois points", "Clique à trois endroits. Tire en cliquant pour faire une courbe.",
         lambda: at.framed(), drawn, lambda was, now: now[0] >= 3 and now != was, lambda: take("PEN")),
    Step("Ferme le tracé", "Clique sur le premier point.",
         lambda: at.framed(), drawn, lambda was, now: now[1] and not was[1], lambda: open_path()),
    Step("Termine", "Reprends la Sélection, avec ce bouton ou ‹V›. Le tracé est un calque comme un autre.",
         lambda: at.tool("SELECT"), hold, lambda was, now: now == "SELECT" != was, lambda: open_path()),
], end="Reprends la plume sur un tracé pour ajouter ou tirer des points.", tip="Tracer point par point et fermer un tracé")


def open_path():
    """Un tracé en cours et la plume en main, si on ne les a pas"""
    from . import pen as tool
    if drawn()[0] >= 3:
        return take("PEN")
    o = shape("Tracé", "RECT", 260, (640, 380), at.LEAF)
    o.data.splines[0].use_cyclic_u = False
    pick(o.name)
    take("PEN")
    tool.cur.update(o=o.name, s=0)
    return True


def written():
    return tuple(sorted(o.data.body for o in S().objects if o.type == "FONT"))


def a_word(t):
    """Trois lettres, ou deux caractères chinois : un mot de deux caractères est déjà un mot"""
    return sum(2 if c > "\u2e7f" else 1 for c in t) > 2


def a_text():
    if any(written()):
        L = [o for o in S().objects if o.type == "FONT"]
        return every(pick(L[-1].name), take("SELECT"))
    words("Bonjour", 130, (640, 380))
    return every(True, pick("Bonjour"), take("SELECT"))


def letters_size():
    return tuple(sorted((round(o.data.size, 3), *(round(v, 3) for v in o.scale)) for o in S().objects if o.type == "FONT"))


def letters_font():
    """Les polices des textes, et si la fenêtre des polices est encore ouverte : tant qu'elle l'est, on ne fait qu'essayer"""
    from . import polices_google_ui as U
    return tuple(sorted((o.name, o.data.font.name if o.data.font else "") for o in S().objects if o.type == "FONT")), bool(U.S)


def underlined():
    from . import fx_pile, souligne_table
    return sum(q[1] == souligne_table.KIND for o in S().objects if o.type == "FONT" for q in fx_pile.stack(o))


def font_words():
    from . import polices_google_ui as U
    return "Clique sur Google Fonts…, choisis un nom pour l'essayer, puis Garder." if U.en_ligne() or U.G.gardees(U.dossier()) else "Google Fonts… demande l'accès en ligne, dans Préférences › Système. Sans lui, clique sur Passer."


typing = Course("texte", "Écrire un texte", nothing, [
    Step("Prends l'outil Texte", "Clique ici, ou fais ‹Cmd+T›.",
         lambda: at.tool("TEXT"), hold, lambda was, now: now == "TEXT" != was, lambda: take("SELECT")),
    Step("Écris un mot", "Clique dans la compo, puis tape au clavier.",
         lambda: at.framed(), written, lambda was, now: now != was and any(map(a_word, now)), lambda: take("TEXT")),
    Step("Termine", "Clique sur l'outil Sélection.",
         lambda: at.tool("SELECT"), lambda: (bpy.context.mode, hold()), lambda was, now: now == ("OBJECT", "SELECT") != was, lambda: False),
    Step("Règle le texte", "Police, taille, espacement : tout est dans Propriétés. Change la taille.",
         lambda: at.pane("Propriétés", "AK_PT_text"), letters_size, None, a_text),
    Step("Change la police", font_words,
         lambda: at.pane("Propriétés", "AK_PT_text") + at.framed(), letters_font, lambda was, now: now[0] != was[0] and not now[1], a_text),
    Step("Souligne-le", "Clique sur Souligner. Le trait s'écarte des lettres qui descendent.",
         lambda: at.pane("Propriétés", "AK_PT_text"), underlined, lambda was, now: now > was, a_text),
], end="Double-clique sur un texte pour le corriger. En écrivant, ‹Cmd+Maj+haut› agrandit les lettres, ‹Alt+droite› les écarte.", tip="Écrire, terminer et régler un texte")


# ================================================================ Effets et propriétés
def effects(name="Soleil"):
    from . import fx_pile
    o = obj(name)
    return tuple(map(tuple, fx_pile.stack(o))) if o else ()


def setting(name="Soleil"):
    """Les réglages du premier effet, à la tête de lecture"""
    from . import fx_pile
    o = obj(name)
    return tuple(pose_of(o, p) for p in fx_pile.paths(o)) if o else ()


def pose_of(o, p):
    L = T().curves_for(o, p, None)
    v = [round(c.evaluate(S().frame_current), 3) for c in L] or o.get(p[2:-2])
    return tuple(v) if hasattr(v, "__iter__") else v


def blurred(name="Soleil", rows=None):
    """Le calque choisi, avec un flou, ses réglages montrés ou non"""
    from . import fx, fx_pile, panes
    o, done = obj(name), pick(name)
    if not o:
        return done
    if not fx_pile.stack(o):
        fx.add(bpy.context, o, "blur")
        done = True
    panes.show(bpy.context, "Effets")
    if rows is not None and bool(set(T().shown(o)) & set(fx_pile.paths(o))) != rows:
        T().show(o, fx_pile.paths(o) if rows else ())
        done = True
    return done


def radius():
    from . import fx_pile
    return fx_pile.paths(obj("Soleil"))[0] if effects() else '["fx1_rayon"]'


def closed_fx():
    from . import tl_data
    return any(q.startswith("FX") for q in tl_data.plis(obj("Soleil")))


def big_disc(s):
    shape("Soleil", "ELLIPSE", 260, (640, 380), at.SUN)


def find_effect(word):
    """Le volet des effets, tous repliés, le calque choisi"""
    from . import panes
    panes.show(bpy.context, "Propriétés")
    wm = bpy.context.window_manager
    if wm.ak_fx_search != word:
        wm.ak_fx_search = word
    return pick("Soleil")


effect = Course("effet", "Ajouter et régler un effet", big_disc, [
    Step("Ajoute un flou", "Dans la liste des effets, clique sur Flou. Tu peux aussi le chercher par son nom.",
         lambda: at.pane("Propriétés", "AK_PT_presets"), effects, more, lambda: find_effect("Flou")),
    Step("Règle-le", "Le volet Effets montre ses réglages. Tire le rayon.",
         lambda: at.pane("Effets", "AK_PT_controls"), setting, None, blurred),
    Step("Compare", "L'œil à gauche de son nom éteint l'effet. Clique dessus.",
         lambda: at.pane("Effets", "AK_PT_controls"), lambda: bool(effects()) and effects()[0][2], off, blurred),
    Step("Dans la timeline", "Avec la souris sur la timeline, ‹E› montre les effets du calque.",
         lambda: at.line("Soleil"), lambda: shows("Soleil", radius()), yes, lambda: blurred(rows=False)),
    Step("Replie l'effet", "Le triangle devant son nom cache ses réglages.",
         lambda: at.effect("Soleil"), closed_fx, yes, lambda: every(blurred(rows=True), unfold())),
    Step("Change l'ordre", "Tire un effet par son titre, au-dessus ou au-dessous de l'autre. Ils s'appliquent dans l'ordre de la liste.",
         lambda: at.pane("Effets", "AK_PT_controls"), lambda: [q[0] for q in effects()], lambda was, now: now != was and sorted(now) == sorted(was), lambda: two_effects()),
], end="Le volet Propriétés et le menu Effet donnent les mêmes effets.", tip="Poser, régler, éteindre, replier et ranger")


def two_effects():
    """Le flou allumé et une ombre : l'ordre change l'image"""
    from . import fx
    o, done = obj("Soleil"), blurred()
    if len(effects()) == 1:
        fx.add(bpy.context, o, "shadow")
        done = True
    if not all(q[2] for q in effects()):
        fx.save(o, [[*q[:2], True] for q in effects()])
        done = True
    return done


def unfold():
    from . import tl_data
    o = obj("Soleil")
    if not closed_fx():
        return False
    tl_data.plie(o, [q for q in tl_data.plis(o) if q.startswith("FX")], False)
    return True


def fx_key(f, v):
    o, p = obj("Soleil"), radius()
    if f in keys("Soleil", p):
        return False
    o[p[2:-2]] = float(v)
    o.keyframe_insert(p, frame=f)
    return True


def one_blur_key():
    return every(blurred(rows=True), fx_key(0, 60) if not keys("Soleil", radius()) else False, len(keys("Soleil", radius())) < 2 and head(25))


effect_keys = Course("effet_cles", "Animer un effet", big_disc, [
    Step("Montre ses réglages", "Ce calque a un flou. Avec la souris sur la timeline, appuie sur ‹E›.",
         lambda: at.line("Soleil"), lambda: shows("Soleil", radius()), yes, lambda: blurred(rows=False)),
    Step("Pose une clé", "Chaque réglage a son chronomètre, comme la position. Clique dessus.",
         lambda: at.spot("Soleil", "WATCH", radius()), lambda: keys("Soleil", radius()), more, lambda: every(blurred(rows=True), not keys("Soleil", radius()) and head(0))),
    Step("Change le rayon plus tard", "La tête de lecture a avancé d'une seconde. Tire la valeur.",
         lambda: at.value("Soleil", radius()), lambda: keys("Soleil", radius()), more, one_blur_key),
    Step("Regarde", "Lance la lecture.",
         lambda: at.play(), playing, yes, lambda: every(one_blur_key(), fx_key(25, 0))),
], end="Tout ce qui a un chronomètre s'anime de la même façon.", tip="Des clés sur le réglage d'un effet")


# ================================================================ Animation 2D
def flat(s):
    bpy.ops.nemo_kit.mode2d(on=True)


def sheets():
    """Les calques de dessin"""
    return [o for o in S().objects if o.type == "GREASEPENCIL"]


def cells():
    """{image: sorte} des dessins du calque"""
    from . import anim2d
    L = sheets()
    return anim2d.keys(L[0]) if L else {}


def filled():
    return tuple(f for f, k in cells().items() if k == "FULL")


def sheet(*marks):
    """Un calque de dessin choisi, avec au moins ces dessins : (image, points)"""
    from . import anim2d, paint
    L, done = sheets(), False
    if not L:
        o, done = paint.new_layer(bpy.context, "Dessin"), True
    else:
        o = L[0]
    have = cells()
    for f, pts in marks:
        if have.get(f) != "FULL":
            scribble(o, f, pts)
            done = True
    if bpy.context.view_layer.objects.active != o or not o.select_get():
        pick(o.name)
        done = True
    return done


def blind():
    """Sans pelure d'oignon : l'étape la rallume"""
    if not S().ak_onion:
        return False
    S().ak_onion = False
    return True


def scribble(o, f, pts):
    """Un trait à la main, par ces points de la compo en pixels"""
    lay = o.data.layers[0]
    fr = next((q for q in lay.frames if q.frame_number == f), None) or lay.frames.new(f)
    fr.drawing.add_strokes([len(pts)])
    from . import valeurs
    back = o.matrix_world.inverted_safe()
    s = fr.drawing.strokes[-1]
    s.cyclic = False
    for q, (x, y) in zip(s.points, pts):
        v = Vector((valeurs.from_ae(o, LOC, 0, x), valeurs.from_ae(o, LOC, 1, y), 0))
        q.position, q.radius, q.opacity = back @ v, .05, 1
    o.update_tag()


def wave(x, up):
    """Une tige de 24 points qui penche"""
    return [(x + (i / 23) ** 2 * up, 560 - 340 * i / 23) for i in range(24)]


def brush():
    if hold() != "BRUSH":
        bpy.ops.nemo_kit.tool(tool="BRUSH")
    return False


frames2d = Course("dessin", "Dessiner image par image", flat, [
    Step("Crée un dessin", "Clique sur Nouveau dessin : le pinceau est prêt.",
         lambda: at.cell_bar("new"), lambda: len(sheets()), bigger),
    Step("Dessine", "Trace quelque chose dans la compo.",
         lambda: at.framed(), filled, more, lambda: every(sheet(), brush())),
    Step("Tiens le dessin", "‹F5› le garde une image de plus. Appuie trois fois.",
         lambda: at.body(), lambda: S().frame_current, lambda was, now: now >= was + 3, lambda: every(sheet((0, wave(420, -90))), head(0))),
    Step("Nouveau dessin", "‹F7› ouvre une image vide à la tête de lecture.",
         lambda: at.body(), lambda: len(cells()), bigger, lambda: every(sheet((0, wave(420, -90))), S().frame_current in cells() and head(3))),
    Step("La pelure d'oignon", "Ce bouton, ou ‹O›, montre les dessins voisins : avant en rouge, après en bleu.",
         lambda: at.cell_bar("onion"), lambda: S().ak_onion, yes, lambda: every(sheet((0, wave(420, -90))), blind())),
    Step("Dessine la suite", "Trace le même dessin, un peu plus loin.",
         lambda: at.framed(), filled, more, lambda: every(sheet((0, wave(420, -90))), blank_here(), brush())),
], end="‹F6› reprend le dessin affiché pour le modifier. ‹Entrée› lance la lecture.", tip="F5, F6, F7 et la pelure d'oignon")


def blank_here():
    from . import anim2d
    f = max(3, S().frame_current)
    if cells().get(f) == "FULL":
        f = max(cells()) + 3
    done = f not in cells()
    if done:
        anim2d.blank(sheets()[0], f)
    return every(done, head(f))


def two_drawings(s):
    flat(s)
    sheet((0, wave(420, -90)), (12, wave(700, 160)))


def two():
    return sheet((0, wave(420, -90)), (12, wave(700, 160)))


def made_between():
    return sum(k == "TWEEN" for k in cells().values())


def tweened():
    done = every(two(), S().frame_current != 6 and head(6))
    if not made_between():
        bpy.ops.nemo_kit.frames(do="TWEEN")
        return True
    return done


between = Course("intervalles", "Les intervalles", two_drawings, [
    Step("Va entre les deux", "Il y a un dessin à chaque bout. Clique dans la règle, au milieu.",
         lambda: at.ruler(6), lambda: S().frame_current, lambda was, now: now != was and 0 < now < 12, lambda: every(two(), head(0))),
    Step("Calcule les intervalles", "Appuie sur ‹T› : les dessins du milieu se font tout seuls.",
         lambda: at.body(), made_between, bigger, lambda: every(two(), not 0 < S().frame_current < 12 and head(6))),
    Step("Passe-les en revue", "‹K› va à la pose suivante, ‹J› à la précédente. Ils sautent les intervalles.",
         lambda: at.framed(), lambda: S().frame_current, None, tweened),
    Step("Regarde", "‹Entrée› lance la lecture.",
         lambda: at.framed(), playing, yes, tweened),
], end="Corrige un des deux dessins : les intervalles se refont.", tip="Deux dessins, et Nemo Kit fait le milieu")
