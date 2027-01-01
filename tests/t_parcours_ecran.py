"""Une leçon des parcours guidés, jouée du début à la fin avec de vrais gestes, au centre des cadres qu'elle montre : si le cadre est mal placé, le geste rate et l'étape n'avance pas.
PART=<nom de la leçon>. Pour chaque étape : elle n'avance pas seule, l'élément est encadré, la bulle est dans la fenêtre et ne le couvre pas. À la fin : le projet est comme avant."""
import math, os, sys
sys.path.insert(0, os.environ["AK_TESTS"])
from parcours_aide import *


def ligne(d):
    """Le milieu de la ligne à d points du haut de l'élément encadré"""
    x0, _y0, x1, y1 = r().rects[0]; return (x0 + x1) / 2 + 20, y1 - d * bpy.context.preferences.system.ui_scale


def a_(x, d):
    """Un point du volet encadré, compté depuis son coin du haut à gauche : ce volet s'allonge avec ses réglages"""
    x0, _y0, _x1, y1 = r().rects[0]; u = bpy.context.preferences.system.ui_scale; return x0 + x * u, y1 - d * u
def clic_a(x, d): return [lambda: ev(a_(x, d)[0] - 2, a_(x, d)[1]), rien, lambda: clic(*a_(x, d))]


def du_bas(x, d):
    """Comme clic_a, compté depuis le bas : le haut du volet peut avoir défilé"""
    p = lambda: (r().rects[0][0] + x * bpy.context.preferences.system.ui_scale, r().rects[0][1] + d * bpy.context.preferences.system.ui_scale); return [lambda: ev(p()[0] - 2, p()[1]), rien, lambda: clic(*p())]
def coin_du(bas=False, marge=26):
    """Un coin du calque encadré, sans la marge du cadre : en haut à droite, ou en bas à gauche"""
    x0, y0, x1, y1 = r().rects[0]; return (x0 + marge, y0 + marge) if bas else (x1 - marge, y1 - marge)
def survole(p, **m): return [lambda: ev(*p(), **m), rien, lambda: ev(p()[0] + 1, p()[1], **m), rien]
def rond_lasso(part="TOURNE"):
    """Une poignée du lasso, ou le milieu de ce qu'il tient"""
    from bl_ext.user_default.nemo_kit import lasso_main as lm, lasso_vue as lv
    g = G("VIEW_3D", "WINDOW")
    with vue(): S = lv.ecran(bpy.context, lm.cible(bpy.context), lm.tenue(bpy.context).cadre)
    p = S.mean(0) if part is None else lv.poignees(S)[part]
    return g.x + p[0], g.y + p[1]
def milieu_lasso(): return rond_lasso(None)
def double():
    """Blender ne sait pas simuler un double-clic : sa commande, sur le calque que le premier clic a choisi"""
    with vue(): bpy.ops.nemo_kit.edit_text("INVOKE_DEFAULT")
def precompose():
    """La ligne du menu, puis OK dans la fenêtre qu'elle ouvre : un premier appui finit la saisie du nom, le suivant valide, et le bouton OK est sous la souris"""
    ev(900, 700)
    with vue(): bpy.ops.nemo_kit.comp("INVOKE_DEFAULT", do="NEW")
def mode(k):
    """Ouvre la liste des modes et clique sur celui-là, là où le menu dit qu'il est"""
    from bl_ext.user_default.nemo_kit import modes_survol as MS
    la = []
    def vise():
        if not MS._m.get("rect"): ok("la liste des modes dit où elle est", False, MS._m); return
        x, y, w, h = MS._m["rect"]; m = MS.mesures(); L = [j for j in range(y, y + h) if (MS.ligne(MS._m["rect"], MS._m["cols"], x + w * .3, j, m) or ("",))[0] == k]
        la[:] = [x + w * .3, L[len(L) // 2]]; ev(la[0], la[1] - 1)
    return [*cl(), rien, rien, rien, vise, lambda: la and ev(*la), rien, rien, shot(f"{N}_liste_{k}"), lambda: la and clic(*la)]
def nom_montage(n, **m):
    """Le nom d'un montage de la leçon, juste au-dessus de lui dans le bac à sable"""
    from bl_ext.user_default.nemo_kit import edit_mode as M, parcours_lecons_edit as LE
    def p(): x, y, _w, _h = LE._rect(LE.montages()[n]); g, u = G("NODE_EDITOR", "WINDOW"), M.u(); return g.x + (x + 14) * u, g.y + g.height - (y - 10) * u
    return [lambda: ev(*p(), **m), rien, lambda: clic(*p(), **m)]
def range_effets():
    """Tire l'effet du bas au-dessus de l'autre, par son titre : la place des titres se lit au dessin suivant, quand la souris est dans le volet"""
    from bl_ext.user_default.nemo_kit import fx_pile, fx_tire as D, panes
    pan = lambda: next(q for a in W().screen.areas if panes.side_of(a) == "L" for q in a.regions if q.type == "UI")
    entre = lambda d: lambda: ev(pan().x + pan().width // 2 + d, pan().y + pan().height // 2)
    def tirer():
        u, q, L = bpy.context.preferences.system.ui_scale, pan(), D._vu["cartes"]; b, a = [e[0] for e in fx_pile.stack(at.obj("Soleil"))]
        x, y, z = q.x + 70 * u, q.y + L[a][1], q.y + L[b][1] + 9 * u
        return [lambda: ev(x - 2, y), rien, lambda: ev(x, y), rien, lambda: ev(x, y, "LEFTMOUSE", "PRESS"), *[(lambda k=k: ev(x + 4 * k, y + (z - y) * k / 5)) for k in range(1, 6)], rien, rien, lambda: ev(x + 20, z, "LEFTMOUSE", "RELEASE")]
    return [entre(0), rien, entre(3), rien, rien, geste(tirer)]

def entoure():
    """Un rectangle autour des clés des deux lignes encadrées, tiré depuis un endroit vide, au-dessus à droite"""
    def tirer():
        (a, _b, c, d), (e, f, g, _h) = r().rects[:2]; c = max(c, g); bas, haut = min(f, r().rects[0][1]), max(d, r().rects[1][3])
        return tire(c + 60, haut - 4, min(a, e) - 6 - c - 60, bas + 4 - haut)
    return [geste(tirer)]
def entoure_dessous():
    """Le même rectangle, tiré depuis le vide sous la dernière ligne : à droite, la bulle prend la place"""
    def tirer():
        R = r().rects; a, bas, c, haut = min(q[0] for q in R), min(q[1] for q in R), max(q[2] for q in R), max(q[3] for q in R)
        return tire(c + 2, bas - 24, a - 4 - c, haut - bas + 20)
    return [geste(tirer)]
def garde():
    with vue(): bpy.ops.nemo_kit.keep_alpha()
def dessous_():
    """La ligne du menu « Choisir un calque ici », sous la souris qui vient de cliquer"""
    with vue(): bpy.ops.nemo_kit.layer_under(name=at.obj("Bonjour").name)
def retourne():
    with vue(): bpy.ops.nemo_kit.layer_flip()
def eclaire_():
    """La ligne du menu « Nouveau », sous-menu Lumière"""
    with vue(): bpy.ops.nemo_kit.lumiere("EXEC_DEFAULT", genre="SPOT")
def tire_flou(k):
    """De la case de l'effet, dans la liste, jusqu'au deuxième élément encadré"""
    from bl_ext.user_default.nemo_kit import fx_vitrine as X, panes
    def tirer():
        q = next(r for a in W().screen.areas if panes.side_of(a) == "R" for r in a.regions if r.type == "UI"); z = next(z for z in X.shelf.zones[q.as_pointer()] if z[4:] == ("TILE", "blur"))
        a, b, (x, y) = q.x + (z[0] + z[2]) / 2, q.y + (z[1] + z[3]) / 2, milieu(k)
        return [lambda: ev(a - 3, b), lambda: ev(a, b), rien, lambda: ev(a, b, "LEFTMOUSE", "PRESS"), *[(lambda i=i: ev(a + (x - a) * i / 5, b + (y - b) * i / 5)) for i in range(1, 6)], rien, *([shot(f"{N}_tire")] if k else []), lambda: ev(x, y, "LEFTMOUSE", "RELEASE")]
    return [rien, rien, geste(tirer)]
def titre():
    """Le nom du dernier effet : sa commande, là où un clic la lance"""
    from bl_ext.user_default.nemo_kit import fx_clip, fx_pile
    o = at.obj("Soleil"); fx_clip.pick_fx(o, fx_pile.stack(o)[-1][0])

def menu(fx, fy, d):
    """Ouvre un menu du volet encadré et choisit la ligne à d pixels sous son bouton"""
    la = lambda y=0: (milieu(0, fx, fy)[0], milieu(0, fx, fy)[1] - y)
    return [*cl(fx=fx, fy=fy), rien, rien, rien, lambda: ev(*la(d - 2)), rien, lambda: ev(*la(d)), rien, shot(f"{N}_menu"), lambda: clic(*la(d))]

def flotte():
    """Passe sur le bouton de la barre flottante : ses réglages s'ouvrent, le cadre va sur celui qu'on attend, et on y clique"""
    return [lambda: ev(milieu()[0] - 2, milieu()[1]), rien, lambda: ev(*milieu()), rien, rien, rien, rien, shot(f"{N}_menu"), lambda: ev(*milieu()), rien, lambda: clic(*milieu())]

def commande(op, **k):
    """La ligne d'un menu : le clic droit montre le menu, sa commande part comme elle partirait de là"""
    def joue():
        with vue(): getattr(bpy.ops.nemo_kit, op)("INVOKE_DEFAULT", **k)
    return joue
def nouveau(op, **k):
    """Clic droit dans le vide, menu Nouveau"""
    return [lambda: clic(420, 860, "RIGHTMOUSE"), rien, rien, rien, shot(f"{N}_menu"), lambda: touche("ESC"), rien, commande(op, **k)]
def deroulant(x, d, y, dx=0):
    """Ouvre un menu du volet encadré, puis clique sur la ligne à y pixels sous la souris"""
    ici = lambda k=0: (a_(x, d)[0] + dx, a_(x, d)[1] - k)
    return [*clic_a(x, d), rien, rien, rien, lambda: ev(ici()[0], ici()[1] - y + 2), rien, lambda: ev(*ici(y)), rien, shot(f"{N}_menu"), lambda: clic(*ici(y))]
def ecrit(x, d, mot): return [*clic_a(x, d), rien, rien, *tape(mot), rien, rien, lambda: touche("RET")]
def style_radio():
    """Dans la fenêtre « Régler le son », sous la souris : le menu Style, puis Voix de radio"""
    u, M, h = bpy.context.preferences.system.ui_scale, {}, 0 if bpy.app.version >= (5, 3, 0) else -95      # Blender 5.2 ouvre cette fenêtre plus bas
    def ici(x, y): return lambda: (ev(M["x"] + x * u - 1, M["y"] + y * u), ev(M["x"] + x * u, M["y"] + y * u))
    def la(x, y): return lambda: clic(M["x"] + x * u, M["y"] + y * u)
    def note_(): M.update(zip("xy", a_(172, 123)))
    return [note_, ici(-91, 89 + h), rien, la(-91, 89 + h), rien, rien, rien, shot(f"{N}_liste"), ici(-91, 49 + h), rien, shot(f"{N}_vise"), la(-91, 49 + h), rien, rien]
def formule(mot):
    """Le texte d'une expression remplacé puis validé, au clavier"""
    return [*t("A", **CLE), rien, *tape(mot), rien, *t("RET", **CLE), rien]
def cherche(mot, anglais):
    """La console, ouverte, remplie et validée au clavier. La souris attend hors de sa liste : la ligne survolée serait choisie"""
    mot = mot if bpy.context.preferences.view.language.startswith("fr") else anglais
    return [lambda: touche("SPACE", ctrl=True), rien, rien, *tape(mot), rien, shot(f"{N}_{mot}"), lambda: simule(W(), type="RET", value="PRESS", x=900, y=700), lambda: simule(W(), type="RET", value="RELEASE", x=900, y=700)]


JEU = {
    "tour": [cl(), gl(40, 0, 0, .55, .46), gl(90, -60), cl(fx=.6), cl(), t("Z", **CLE)],
    "cles": [cl(), t("P"), cl(), cl(), gl(420), cl(), t("F9"), cl()],
    "touches": [t("P"), t("S"), t("R", shift=True), t("T"), t("U"), vers(0, 1), t("U")],
    "copier_cles": [entoure(), t("C", 0, **CLE), [*cl(0), rien, *cl(1, shift=True)], t("V", 0, **CLE)],
    "sortie": [entoure_dessous(), [*cl(), rien, rien, lambda: ev(milieu()[0] + 40, 600), rien, lambda: ev(milieu()[0] + 100, 600), rien, shot(f"{N}_cascade"), lambda: clic(milieu()[0] + 100, 600)], cl(), cl(), cl()],
    "lumiere": [[lambda: clic(420, 860, "RIGHTMOUSE"), rien, rien, rien, shot("lumiere_menu"), lambda: touche("ESC"), rien, eclaire_], [geste(lambda: tire(*a_(177, 61), -60, 0))], [geste(lambda: tire(*a_(177, 162), 60, 0))], cl(), [geste(lambda: tire(*a_(177, 60), 40, 0))], clic_a(121, 80)],
    "bornes": [gl(-300), gl(120), t("I", shift=True), t("O", alt=True), t("D", shift=True, **CLE)],
    "parents": [vers(0, 1), gl(150, -40), gl(60), [*cl(fx=.7), rien, rien, rien, lambda: touche("RET")]],
    "dossiers": [[*cl(0), rien, *cl(1, shift=True)], t("G", **CLE), cl(), gl(100, -40, fx=.25), [deux], cl()],
    "graphe": [cl(), t("F3", shift=True), t("F9"), cl(fx=.75), t("F3", shift=True)],
    "vue": [t("PERIOD"), t("COMMA"), [*t("H"), rien, *gl(120, 60)], choix(83), choix(151)],
    "affichage": [choix(150, dx=40), cl(), choix(63), [*cl(), rien, rien, *gl(200, -200, 1, .3, .7)], cl()],
    "selection": [cl(), coin(), cl(), gl(60, 60), gl(80)],
    "formes": [cl(), gl(200, -160, fx=.2, fy=.7), gl(200, -160, fx=.6, fy=.7, shift=True), [lambda: clic(1000, 600, "Q")], cl(fx=.05, fy=.242)],
    "plume": [cl(), [*ou(400, 500), rien, *ou(700, 200), rien, *ou(900, 520)], ou(400, 500), cl()],
    "texte": [cl(), [*ou(500, 360), rien, *tape("Salut")], cl(), [geste(lambda: tire(*ligne(122), 40, 0))], [geste(lambda: presse(*ligne(95))), *police()]],     # la Taille est à 122 points du haut du volet ; son milieu dépend de ce qui tient dans la fenêtre
    "frappe": [cl(fx=.19, fy=.4), menu(.73, .63, 40), gl(-240, alt=True), cl()],
    "ecrire": [cl(fy=.19), menu(.73, .115, 40), gl(60, fx=.72, fy=.36), cl()],
    "palette": [clic_a(130, 75), clic_a(96, 127), [*clic_a(20, 100), rien, rien, rien, shot("palette_roue"), geste(lambda: presse(*a_(60, 200))), rien, lambda: ev(700, 900), rien], [*clic_a(16, 75), rien, rien, rien, lambda: ev(*a_(60, 200)), rien, lambda: ev(*a_(60, 203)), rien, shot("palette_menu"), lambda: clic(*a_(60, 203)), rien, rien, rien, *tape("Film"), rien, shot("palette_dossier"), lambda: touche("RET"), rien, rien, lambda: touche("RET")]],
    "souligner": [cl(fy=.4), [*cl(fx=.73, fy=.69), rien, rien, *tape("2"), rien, rien, lambda: touche("RET")], menu(.73, .83, 80), cl(fx=.3, fy=.8), cl()],
    "effet": [cl(fx=.25, fy=.46), gl(40, fx=.72, fy=.317), cl(fx=.18, fy=.482), t("E"), cl(fx=.166), range_effets()],
    "effet_cles": [t("E"), cl(), gl(60), cl()],
    "dessin": [cl(), trait(P1), [*t("F5"), rien, *t("F5"), rien, *t("F5")], t("F7"), cl(fx=.3), trait([(x + 160, y) for x, y in P1])],
    "lasso": [t("L"), trait([(830 + 150 * math.cos(q), 210 + 140 * math.sin(q)) for q in [i / 3 for i in range(19)]]), trait([(830, 220), (880, 260), (930, 300)]), [geste(lambda: tire(*rond_lasso(), 90, -30))], [geste(lambda: tire(*milieu_lasso(), 0, -160, alt=True))]],
    "intervalles": [cl(), t("T"), t("K"), t("RET")],
    "couleur": [cl(), clic_a(18, 200), ou(300, 500), t("RET")],
    "coloriage": [ou(131, 396), clic_a(130, 363), clic_a(130, 385), ou(931, 290)],
    "precomp": [[*cl(0), rien, *cl(1, shift=True)], [precompose, rien, rien, rien, shot("precomp_fenetre"), lambda: touche("RET"), rien, rien, lambda: ev(880, 700), rien, rien, lambda: ev(882, 700), rien, rien, lambda: r().i == 1 and clic(882, 700)], gl(100, -40, fx=.25), t("G", shift=True, **CLE)],
    "points": [[*cl(), rien, double], [*survole(coin_du), geste(lambda: tire(*coin_du(), 60, 40))], [*survole(lambda: coin_du(True), alt=True), lambda: clic(*coin_du(True), alt=True)],
               [geste(lambda: tire(*coin_du(True, 8), 90, r().rects[0][3] - r().rects[0][1] - 16))], cl(fx=.04, fy=.08)],
    "masque": [cl(), cl(), cl(fx=.62), gl(160, -160, fx=.42, fy=.62), cl(fx=.25)],
    "fusion": [cl(), mode("MULTIPLY"), gl(-40), [garde], mode("NORMAL")],
    "gestes": [[lambda: clic(*milieu(), "RIGHTMOUSE"), rien, rien, rien, shot("gestes_menu"), lambda: touche("ESC"), rien, dessous_], [lambda: clic(*milieu(), "RIGHTMOUSE"), rien, rien, rien, shot("gestes_retourne"), lambda: touche("ESC"), rien, retourne],
               t("PAGE_DOWN", alt=True), t("HOME", alt=True), cl(alt=True)],
    "effets_vite": [tire_flou(1), [titre, rien, rien, *t("D", **CLE)], [titre, rien, rien, *t("DEL")], tire_flou(1)],
    "matiere3d": [cl(), clic_a(165, 194), clic_a(12, 105), clic_a(102, 278), [geste(lambda: tire(*a_(198, 72), -60, 0))]],
    "rendu": [clic_a(120, 40), clic_a(120, 40), [*clic_a(60, 136), rien, rien, rien, lambda: ev(a_(60, 178)[0], a_(60, 178)[1]), rien, lambda: ev(*a_(60, 181)), rien, shot(f"{N}_menu"), lambda: clic(*a_(60, 181))], clic_a(20, 96)],
    "modele3d": [cl(), deroulant(177, 42, 72), [geste(lambda: tire(*a_(177, 62), 40, 0))], cl(), cl(), du_bas(165, 48), gl(60)],
    "objets3d": [cl(), cl(), gl(90, 20), cl(), gl(-160, 40)],
    "cycle": [gl(330, 0, 0, .03), [*cl(t="RIGHTMOUSE"), rien, rien, rien, shot("cycle_menu"), lambda: ev(900, 700, "A", "PRESS")], trait([(560, 300), (640, 260), (720, 300)]), t("RET")],
    "feuille": [cl(), cl(), [lambda: simule(W(), type="ONE", value="PRESS", unicode="1", x=int(milieu()[0]), y=int(milieu()[1])), lambda: ev(*milieu(), "ONE", "RELEASE"), rien, *t("RET")], [lambda: ev(milieu()[0], r().rects[0][1] + 3), rien, geste(lambda: tire(milieu()[0], r().rects[0][1] + 3, 0, -2 * (r().rects[0][3] - r().rects[0][1])))], t("RET")],
    "edit": [cl(), [*survole(milieu), *t("C"), *cl()], t("ESC"), vers(0, 1), [*nom_montage(0), rien, rien, rien, rien, *nom_montage(1, shift=True), *t("G", **CLE)], [*cl(), rien, rien, *t("SPACE")]],
    "decor": [flotte(), gl(0, -60), trait([(900, 250), (1000, 262)]), gl(-50, 30), flotte(), flotte()],
    "cadres": [cl(), flotte(), gl(-80, 0), gl(60, -40)],
    "cache": [menu(.4, .5, 28), gl(60, fx=.25), menu(.4, .5, 94), menu(.4, .5, -121)],
    "calque_effets": [nouveau("add_layer", kind="ADJUST"), clic_a(47, 98), [geste(lambda: tire(*milieu(0), 0, -40))], gl(-500), gl(-40)],
    "autour": [cl(), gl(160, 40), [commande("vue_figee", do="ON")], cl(fx=.7), [commande("vue_figee", do="OFF")]],
    "dosage": [clic_a(224, 73), deroulant(192, 160, 20), [geste(lambda: tire(*a_(194, 200), 60, 0))], [geste(lambda: tire(*a_(194, 140), -40, 0))], clic_a(244, 159)],
    "gouttes": [clic_a(47, 98), gl(-150), [geste(lambda: tire(*a_(189, 90), 60, 0))], cl()],
    "texte_anime": [clic_a(74, 120), cl(), [*t("SPACE"), *cl()], clic_a(201, 45), clic_a(74, 142), cl()],
    "prereglages": [clic_a(51, 124), cl(), clic_a(51, 124), cl(), t("U")],
    "expression": [[*cl(alt=True), rien, rien, *formule("wiggle(2, 60)")], cl(), [*cl(fx=.6), rien, rien, *formule("wiggle(2, 200)")], cl()],
    "trajectoire": [[commande("traj_hand"), rien, *trait([(200 + 45 * i, 480 - 160 * math.sin(i / 3)) for i in range(18)])], cl(), [commande("trajectory", do="ROVE")], [commande("trajectory", do="REVERSE")]],
    "duplicateur": [clic_a(47, 98), deroulant(198, 94, 58), [geste(lambda: tire(*a_(189, 157), 60, 0))], cl()],
    "degrade": [deroulant(231, 236, 20), clic_a(191, 155), clic_a(238, 155), clic_a(22, 94)],
    "exposes": [cl(), clic_a(253, 152), ecrit(168, 41, "Salut"), cl(), ecrit(168, 41, "Merci")],
    "camera": [nouveau("camera"), cl(), gl(80, fx=.85), cl(), gl(150, 30, fx=.3, fy=.6)],
    "shapper": [clic_a(135, 39), [*ou(400, 360), rien, *ou(640, 360), rien, *ou(880, 360)], clic_a(218, 39), cl(), [geste(lambda: tire(*pt(880, 360), -60, 120))], cl()],
    "voix": [cl(), [*clic_a(172, 103), rien, rien, rien, shot(f"{N}_fenetre"), lambda: touche("RET")], [*clic_a(172, 123), rien, rien, rien, shot(f"{N}_timbre"), *style_radio(), shot(f"{N}_style"), lambda: touche("RET")], cl(), clic_a(227, 123)],
    "chercher": [cherche("flou", "blur"), cherche("lune", "moon"), cherche("nul", "null"), cherche("dupliquer", "duplicate")],
}


if N == "texte": faux_google()
L = [travail, rien, rien, note, ouvre]
for i in range(len(C.steps)):
    L += [pret(i), *montre(i), lambda i=i: cadre(i), shot(f"{N}_{i + 1:02d}"), rien, rien, rien, lambda i=i: seule(i), *JEU[N][i], quand(lambda i=i: r() is None or r().i > i, 1, 40), lambda i=i: faite(i)]
L += [pret(len(C.steps)), lambda: ok(f"{N} terminée", r() and r().ended), lambda: ok(f"{N} cochée", N in P.finished()), shot(f"{N}_fin"),
      lambda: clic(*[(b[0] + b[2]) / 2 if n == 0 else (b[1] + b[3]) / 2 for b in [r().buttons["QUIT"]] for n in (0, 1)]), quand(lambda: r() is None, 1, 60), rien, rien, rien,
      lambda: ok(f"{N} fermée", r() is None and not P._handles and not P.lessons()),
      lambda: ok(f"{N} projet comme avant", not ecarts(avant, empreinte()), str(ecarts(avant, empreinte()))[:600]),
      lambda: ok(f"{N} plus rien ne tourne", not bpy.app.timers.is_registered(P._beat) and not [m for w in bpy.context.window_manager.windows for m in w.modal_operators], [m.bl_idname for w in bpy.context.window_manager.windows for m in w.modal_operators]), shot(f"{N}_apres")]
deroule(L)
