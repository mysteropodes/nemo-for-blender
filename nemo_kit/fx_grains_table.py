"""L'effet Particules : ses réglages, rangés par groupes, ses listes et ses modèles prêts à l'emploi."""

C, F, L = "couleur", "nombre", "calque"                 # les mêmes genres que dans fx_table, qui lit cette table
KIND = "grains"
ALIVE = 60000                                           # grains vivants en même temps, au plus

# (clé du groupe, titre, ouvert au départ, [(réglage, nom, genre, départ, mini, maxi)])
GROUPS = (
    ("emet", "Émetteur", True, [
        ("emission", "Émission", F, 2, 0, 2), ("debit", "Grains par seconde", F, 80, 0, 20000), ("nombre", "Grains par salve", F, 150, 0, 20000), ("periode", "Répéter la salve (secondes)", F, 0, 0, None),
        ("depart", "Départ (secondes)", F, 0, None, None), ("duree", "Durée d'émission (secondes)", F, 0, 0, None),
        ("source", "Forme de l'émetteur", F, 0, 0, 5), ("emetteur", "Émettre depuis", L, None), ("ex", "Émetteur X", F, 0, None, None), ("ey", "Émetteur Y", F, 0, None, None),
        ("large", "Largeur de l'émetteur", F, 300, 0, None), ("haut", "Hauteur de l'émetteur", F, 300, 0, None), ("prof", "Profondeur de l'émetteur", F, 0, 0, None),
        ("sens", "Sens des départs", F, 0, 0, 3), ("angle", "Direction", F, 0, None, None), ("cone", "Ouverture", F, 40, 0, 360), ("relief", "Départs en profondeur", F, 0, 0, 100),
        ("elan", "Vitesse de départ", F, 300, None, None), ("helan", "Hasard de la vitesse", F, 40, 0, 100), ("herite", "Élan de l'émetteur", F, 0, -200, 200),
        ("fond", "Garder le calque", F, 0, 0, 1), ("graine", "Hasard", F, 1, 0, None)]),
    ("grain", "Grain", True, [
        ("dessin", "Dessin du grain", F, 0, 0, 7), ("carte", "Calque à semer", L, None), ("vie", "Durée de vie (secondes)", F, 2, .04, 60), ("hvie", "Hasard de la durée de vie", F, 30, 0, 100),
        ("taille", "Taille", F, 14, 0, None), ("htaille", "Hasard de la taille", F, 50, 0, 100), ("doux", "Bord doux", F, 0, 0, 100), ("opacite", "Opacité", F, 100, 0, 100), ("hopa", "Hasard de l'opacité", F, 0, 0, 100),
        ("teinte", "Couleurs", F, 0, 0, 4), ("couleur", "Couleur", C, (1, 1, 1, 1)), ("couleur2", "Deuxième couleur", C, (1, .3, .05, 1)),
        ("rot", "Angle de départ", F, 0, None, None), ("hrot", "Hasard de l'angle", F, 100, 0, 100), ("tourne", "Rotation par seconde", F, 0, None, None), ("htourne", "Hasard de la rotation", F, 100, 0, 100),
        ("voltige", "Voltige par seconde", F, 0, None, None), ("oriente", "Orientation", F, 0, 0, 1), ("etire", "Étirer avec la vitesse", F, 0, 0, 1000), ("scint", "Scintillement", F, 0, 0, 100), ("scintv", "Éclats par seconde", F, 8, 0, None)]),
    ("phys", "Physique", False, [
        ("gravite", "Gravité", F, 0, None, None), ("frein", "Frein de l'air", F, 0, 0, 100), ("ventx", "Vent X", F, 0, None, None), ("venty", "Vent Y", F, 0, None, None),
        ("choc", "Au contact", F, 0, 0, 4), ("mur", "Calque à toucher", L, None), ("sol", "Hauteur du sol", F, 0, None, None), ("rebond", "Rebond", F, 55, 0, 100), ("frotte", "Frottement", F, 15, 0, 100)]),
    ("turb", "Turbulence", False, [
        ("turb", "Force des tourbillons", F, 0, 0, None), ("turbt", "Taille des tourbillons", F, 300, 1, None), ("turbv", "Évolution des tourbillons", F, 30, 0, None), ("turba", "Arrivée des tourbillons (secondes)", F, .6, 0, None)]),
    ("orbe", "Orbite et sphère de force", False, [
        ("orbite", "Tourner autour de l'émetteur", F, 0, None, None), ("sforce", "Force de la sphère", F, 0, -100, 100), ("sx", "Sphère X", F, 0, None, None), ("sy", "Sphère Y", F, 0, None, None), ("sr", "Rayon de la sphère", F, 200, 1, None)]),
    ("enf", "Grains enfants", False, [
        ("enfants", "Naissent", F, 0, 0, 3), ("enb", "Enfants par grain", F, 12, 0, 500), ("evie", "Vie des enfants (secondes)", F, .6, .04, 60), ("etaille", "Taille des enfants", F, 45, 0, 1000),
        ("eelan", "Vitesse des enfants", F, 60, 0, None), ("egrav", "Gravité des enfants", F, 0, None, None), ("eteinte", "Couleur des enfants", F, 0, 0, 1), ("ecouleur", "Autre couleur", C, (1, .75, .2, 1))]),
    ("temps", "Temps", False, [("tempo", "Vitesse du temps", F, 100, 0, 1000), ("avance", "Avance (secondes)", F, 0, 0, 60)]),
    ("rendu", "Rendu", False, [("fusion", "Mélange des grains", F, 0, 0, 2), ("ordre", "Ordre", F, 0, 0, 2)]),
)
PARAMS = [q for _k, _t, _o, L_ in GROUPS for q in L_]
WHERE = {q[0]: g[0] for g in GROUPS for q in g[3]}      # réglage → son groupe
FIRST = {g[3][0][0]: g[0] for g in GROUPS}              # premier réglage d'un groupe → ce groupe
NAMES = {g[0]: g[1] for g in GROUPS}
SHUT = {g[0] for g in GROUPS if not g[2]} | {"cours"}   # repliés tant qu'on ne les ouvre pas ; « cours » : les courbes de la vie

LISTS = {"emission": ("En continu", "D'un coup", "Toujours là"),
         "source": ("Un point", "Une boîte", "Un disque", "Un anneau", "La surface du calque", "Le contour du calque"),
         "sens": ("En éventail", "Dans tous les sens", "Vers l'extérieur", "Vers le centre"), "fond": ("Non", "Oui"),
         "dessin": ("Rond", "Boule lumineuse", "Nuage", "Étoile", "Carré", "Trait", "Un calque", "Bulle"),
         "teinte": ("Une couleur", "Au hasard entre deux", "Selon la vie", "Au hasard dans le dégradé", "Celles du calque"), "oriente": ("Libre", "Dans le sens du mouvement"),
         "choc": ("Rien", "Rebondir", "Glisser", "Rester collé", "Disparaître"), "enfants": ("Aucun", "En traînée", "Au contact", "À la fin de la vie"), "eteinte": ("Celle du parent", "Une autre"),
         "fusion": ("Normal", "Addition", "Écran"), "ordre": ("Les plus jeunes devant", "Les plus vieux devant", "Selon la profondeur")}
FIXED = {"depart", "duree", "avance", "hvie"}           # sans clé : ils disent combien d'images la trace doit couvrir
# relevés à la naissance de chaque grain : les animer ne change que les grains à naître
BORN = ("ex", "ey", "large", "haut", "prof", "angle", "cone", "relief", "elan", "herite", "taille", "opacite", "couleur", "couleur2", "ecouleur", "vie")
SPREAD = {"ex", "ey", "large", "haut", "prof", "elan", "taille", "gravite", "ventx", "venty", "turb", "turbt", "eelan", "egrav"}      # à l'échelle de la compo quand on pose un modèle
PIXELS = {"ex", "ey", "large", "haut", "prof", "elan", "taille"}         # parmi eux, ceux qui se comptent en pixels
FLOW = ("debit", "nombre", "tempo", "gravite", "ventx", "venty")         # comptés d'image en image par la trace

BLACK = (0, 0, 0, 1)
FIRE = [(0, (1, .9, .55, 1)), (.3, (1, .45, .08, 1)), (.75, (.75, .08, .02, 1)), (1, (.15, .02, .01, 1))]
FLASH = [(0, (1, 1, 1, 1)), (.25, (1, .8, .3, 1)), (1, (1, .15, .05, 1))]
GREY = [(0, (.75, .75, .78, 1)), (1, (.35, .35, .38, 1))]
IN_OUT = [(0, 0), (.12, 1), (.7, 1), (1, 0)]
# nom → (réglages, {"taille": courbe, "opacite": courbe, "couleur": dégradé})
MODELS = {
    "Confettis": (dict(emission=1, nombre=260, dessin=4, taille=26, htaille=55, vie=5, hvie=20, sens=0, cone=95, elan=2700, helan=70, gravite=700, frein=38, teinte=3, voltige=420, tourne=160, turb=60, turbt=260), {"couleur": [(0, (.9, .04, .07, 1)), (.25, (1, .45, .01, 1)), (.5, (.01, .48, .2, 1)), (.75, (.02, .16, .95, 1)), (1, (.455, .25, 1, 1))], "opacite": [(0, 1), (.9, 1), (1, 0)]}),
    "Neige": (dict(emission=2, debit=90, source=1, ey=-600, large=2300, haut=20, dessin=0, doux=45, taille=17, htaille=75, vie=8, elan=200, helan=45, angle=180, cone=14, turb=70, turbt=420, turbv=18, opacite=95, hopa=55), {"opacite": [(0, 0), (.05, 1), (.95, 1), (1, 0)]}),
    "Pluie": (dict(emission=2, debit=700, source=1, ey=-620, large=2500, haut=20, dessin=5, taille=16, htaille=40, vie=.9, hvie=10, elan=1800, helan=20, angle=188, cone=1, oriente=1, etire=30, opacite=45, hopa=60, couleur=(.6, .75, 1, 1)), {"opacite": [(0, 1), (1, 1)]}),
    "Étincelles": (dict(emission=0, debit=420, dessin=5, taille=22, htaille=60, vie=1.1, hvie=60, cone=80, elan=1500, helan=70, gravite=1500, frein=12, oriente=1, etire=60, teinte=2, fusion=1), {"couleur": FLASH, "opacite": [(0, 1), (.6, 1), (1, 0)]}),
    "Feu": (dict(emission=2, debit=130, source=2, large=170, haut=40, dessin=2, taille=240, htaille=40, vie=1.3, hvie=45, cone=22, elan=760, helan=40, frein=10, tourne=60, turb=45, turbt=230, turbv=70, teinte=2, fusion=1, opacite=30), {"taille": [(0, .35), (.3, 1), (1, .15)], "couleur": FIRE, "opacite": [(0, 0), (.15, 1), (1, 0)]}),
    "Fumée": (dict(emission=2, debit=30, source=2, large=90, haut=30, dessin=2, taille=480, htaille=35, vie=5, hvie=25, cone=20, elan=380, helan=35, frein=12, tourne=22, turb=90, turbt=420, turbv=20, teinte=2, opacite=50), {"taille": [(0, .25), (1, 1)], "couleur": GREY, "opacite": [(0, 0), (.15, 1), (1, 0)]}),
    "Feu d'artifice": (dict(emission=1, nombre=140, periode=1.6, sens=1, dessin=1, taille=26, htaille=25, vie=1.7, hvie=20, elan=1250, helan=22, gravite=260, frein=42, teinte=2, fusion=1, enfants=1, enb=45, evie=.7, etaille=45, eelan=12, egrav=60), {"couleur": FLASH, "taille": [(0, 1), (.7, .8), (1, 0)], "opacite": [(0, 1), (.6, 1), (1, 0)]}),
    "Poussière": (dict(emission=2, debit=45, source=1, large=2100, haut=1200, dessin=1, taille=24, htaille=80, vie=6, sens=1, elan=22, turb=110, turbt=500, turbv=12, opacite=85, hopa=70, scint=35, scintv=1.2, couleur=(1, .86, .62, 1), fusion=1), {"opacite": [(0, 0), (.25, 1), (.75, 1), (1, 0)]}),
    "Bulles": (dict(emission=2, debit=14, source=1, ey=560, large=1700, haut=20, dessin=7, taille=90, htaille=75, vie=6, hrot=0, elan=190, helan=45, cone=12, turb=50, turbt=300, opacite=90, couleur=(.75, .9, 1, 1), enfants=3, enb=7, evie=.35, etaille=16, eelan=140), {"taille": [(0, .3), (.2, 1), (1, 1)], "opacite": [(0, 0), (.1, 1), (1, 1)]}),
    "Magie": (dict(emission=0, debit=170, dessin=3, taille=46, htaille=75, vie=1.4, hvie=50, sens=1, elan=420, helan=70, gravite=90, frein=20, turb=60, turbt=200, scint=60, scintv=9, teinte=2, fusion=1), {"couleur": [(0, (1, 1, 1, 1)), (.35, (1, .8, .35, 1)), (1, (.75, .25, 1, 1))], "taille": [(0, .2), (.15, 1), (1, 0)], "opacite": [(0, 1), (.7, 1), (1, 0)]}),
}


def mark(i, g):
    """Ce qu'on retient d'un groupe qui n'est pas comme au départ : « GP3:emet » replié, « GO3:phys » ouvert"""
    return f"{'GO' if g in SHUT else 'GP'}{i}:{g}"


def folded(kept, i, g):
    return (mark(i, g) in kept) != (g in SHUT)


def opens(paths):
    """→ (à oublier, à retenir) pour que ces réglages se voient. Tout l'effet demandé d'un coup : ses groupes restent comme ils sont"""
    mine = {}
    for p in paths:
        i, _, k = p[4:-2].partition("_") if p.startswith('["fx') else ("", "", "")
        if k in WHERE:
            mine.setdefault(i, []).append(WHERE[k])
    L = {(i, g) for i, G in mine.items() if len(G) < 20 for g in G}
    return {mark(i, g) for i, g in L if g not in SHUT}, {mark(i, g) for i, g in L if g in SHUT}


def idle(key, g):
    """Réglage sans effet pour l'instant : caché. g(réglage) → sa valeur"""
    e, s, d = int(g("emission")), int(g("source")), int(g("dessin"))
    if key in {"debit", "nombre", "periode"}:
        return (key == "debit") == (e == 1)
    if key in {"depart", "duree"}:
        return e == 2
    if key in {"large", "haut", "prof"}:
        return s in (0, 4, 5) if key != "prof" else s != 1
    if key in {"ex", "ey"}:
        return s in (4, 5)
    if key in {"angle", "cone"}:
        return int(g("sens")) != 0
    if key == "carte":
        return d != 6
    if key in {"doux", "etire", "voltige"} and d == 6 or key == "doux" and d in (1, 2, 3, 7):
        return True
    if key == "couleur":
        return int(g("teinte")) in (2, 3)
    if key == "couleur2":
        return int(g("teinte")) != 1
    if key in {"mur", "sol", "rebond", "frotte"}:
        c = int(g("choc"))
        return c == 0 or key == "rebond" and c != 1 or key == "frotte" and c not in (1, 2)
    if key == "orbite":                                 # un grain qui se cogne avance pas à pas : il ne tourne plus autour de rien
        return int(g("choc")) > 0
    if key in {"sx", "sy", "sr"}:
        return not g("sforce")
    if key in {"turbt", "turbv", "turba"}:
        return not g("turb")
    if key == "scintv":
        return not g("scint")
    if key in {"enb", "evie", "etaille", "eelan", "egrav", "eteinte", "ecouleur"}:
        return int(g("enfants")) == 0 or key == "ecouleur" and int(g("eteinte")) == 0
    return False
