"""L'effet Duplicateur animé : ses réglages, rangés par groupes, ses listes et ses modèles prêts à l'emploi."""

C, F, L = "couleur", "nombre", "calque"                 # les mêmes genres que dans fx_table, qui lit cette table
KIND = "cloneur"
MOST = 4000                                             # copies, au plus
LINE, GRID, RING, SPIRAL, FLOWER, PATH, FILL, SPHERE, HELIX = range(9)

# (clé du groupe, titre, ouvert au départ, [(réglage, nom, genre, départ, mini, maxi)])
GROUPS = (
    ("cldispo", "Disposition", True, [
        ("dispo", "Disposition des copies", F, GRID, 0, 8), ("trace", "Calque à suivre ou à remplir", L, None), ("n", "Copies", F, 6, 1, MOST), ("rangs", "Rangées", F, 4, 1, 500), ("ech", "Taille des copies", F, 100, 0, None),
        ("x", "Écart X", F, 150, None, None), ("y", "Écart Y", F, 0, None, None), ("pas_y", "Écart des rangées", F, 150, None, None), ("decale", "Rangées en quinconce", F, 0, 0, 100),
        ("rayon", "Rayon", F, 300, None, None), ("anneaux", "Cercles", F, 1, 1, 100), ("pas_r", "Écart des cercles", F, 120, None, None), ("tours", "Tours", F, 3, None, None),
        ("tourne", "Tourner l'ensemble", F, 0, None, None), ("arc", "Arc", F, 360, None, None), ("debut", "Début", F, 0, 0, 100), ("fin", "Fin", F, 100, 0, 100), ("glisse", "Avancer le long du tracé", F, 0, None, None),
        ("oriente", "Orienter les copies", F, 1, 0, 2), ("centre", "Départ des copies", F, 0, 0, 1), ("pile", "Au premier plan", F, 0, 0, 1)]),
    ("clespace", "Profondeur", True, [
        ("espace", "Copies en 3D", F, 0, 0, 1), ("couches", "Épaisseurs", F, 1, 1, 100), ("pas_z", "Écart en profondeur", F, 150, None, None), ("brins", "Brins", F, 1, 1, 24), ("haut3", "Hauteur de l'hélice", F, 700, None, None),
        ("gx", "Tourner l'ensemble en X", F, 0, None, None), ("gy", "Tourner l'ensemble en Y", F, 0, None, None), ("gz", "Tourner l'ensemble en Z", F, 0, None, None), ("gvit", "Tours par seconde de l'ensemble", F, 0, None, None),
        ("rx", "Rotation X de chaque copie", F, 0, None, None), ("ry", "Rotation Y de chaque copie", F, 0, None, None),
        ("brume", "Estomper au loin", F, 0, 0, 100)]),
    ("clprog", "De la première à la dernière", False, [
        ("prot", "Rotation de la dernière", F, 0, None, None), ("prx", "Rotation X de la dernière", F, 0, None, None), ("pry", "Rotation Y de la dernière", F, 0, None, None), ("pech", "Échelle de la dernière", F, 100, 0, None), ("popa", "Opacité de la dernière", F, 100, 0, 100),
        ("teinte", "Couleurs des copies", F, 0, 0, 3), ("couleur", "Couleur de départ", C, (1, .3, .05, 1)), ("couleur2", "Couleur d'arrivée", C, (.35, .2, 1, 1)), ("dose", "Quantité de couleur", F, 100, 0, 100)]),
    ("clhasard", "Hasard", False, [
        ("hpos", "Place au hasard", F, 0, 0, None), ("hz", "Profondeur au hasard", F, 0, 0, None), ("hrot", "Rotation au hasard", F, 0, None, None), ("hr3", "Rotation 3D au hasard", F, 0, None, None), ("hech", "Échelle au hasard", F, 0, 0, 100), ("hopa", "Opacité au hasard", F, 0, 0, 100), ("graine", "Tirage", F, 1, 0, None)]),
    ("clvarie", "Autres dessins", False, [
        ("carte2", "Deuxième dessin", L, None), ("carte3", "Troisième dessin", L, None), ("carte4", "Quatrième dessin", L, None), ("melange", "Répartition", F, 0, 0, 1)]),
    ("clvenue", "Arrivée des copies", True, [
        ("venue", "Avancement", F, 100, 0, 100), ("ordre", "Ordre d'arrivée", F, 0, 0, 7), ("etal", "Étalement", F, 70, 0, 98), ("rebond", "Rebond", F, 40, 0, 100),
        ("vech", "Échelle avant", F, 0, 0, None), ("vrot", "Rotation avant", F, 0, None, None), ("vx", "Position X avant", F, 0, None, None), ("vy", "Position Y avant", F, 0, None, None),
        ("vz", "Position Z avant", F, 0, None, None), ("vrx", "Rotation X avant", F, 0, None, None), ("vry", "Rotation Y avant", F, 0, None, None),
        ("vopa", "Opacité avant", F, 100, 0, 100), ("vcentre", "Partir du centre", F, 0, 0, 100)]),
    ("clvague", "Vague continue", False, [
        ("wy", "Hauteur de la vague", F, 0, None, None), ("wech", "Échelle dans la vague", F, 0, 0, 100), ("wrot", "Rotation dans la vague", F, 0, None, None),
        ("wz", "Profondeur dans la vague", F, 0, None, None), ("wry", "Rotation Y dans la vague", F, 0, None, None),
        ("wlong", "Longueur de la vague", F, 600, 10, None), ("wvit", "Vagues par seconde", F, .5, None, None), ("wsens", "Sens de la vague", F, 0, 0, 1)]),
    ("clsuite", "Mouvement du calque", False, [
        ("suite", "Les copies le font", F, 0, 0, 1), ("retard", "Retard en images", F, 2, None, None)]),
)
PARAMS = [q for _k, _t, _o, L_ in GROUPS for q in L_]
FIRST = {g[3][0][0]: g[0] for g in GROUPS}              # premier réglage d'un groupe → ce groupe
LAYERS = tuple(q[0] for q in PARAMS if q[2] == L)

LISTS = {"dispo": ("Ligne", "Grille", "Cercle", "Spirale", "Tournesol", "Le long d'un tracé", "Dans une forme", "Sphère", "Hélice"), "espace": ("Non", "Oui"), "oriente": ("Non", "Oui", "Vers la caméra"), "centre": ("Centrées sur le calque", "À partir du calque"), "pile": ("Les premières", "Les dernières"),
         "teinte": ("Celles du calque", "De la première à la dernière", "Du centre vers les bords", "Au hasard"), "melange": ("Chacun son tour", "Au hasard"),
         "ordre": ("De la première à la dernière", "De la dernière à la première", "Du centre vers les bords", "Des bords vers le centre", "De gauche à droite", "De haut en bas", "Au hasard", "De l'avant vers l'arrière"),
         "wsens": ("De gauche à droite", "Du centre vers les bords"), "suite": ("Toutes ensemble", "L'une après l'autre")}
PALE = dict(teinte=1, couleur=(1, .3, .05, 1), couleur2=(.35, .2, 1, 1))
# nom → réglages ; ce qu'un modèle ne dit pas revient au départ. Écrits pour 1920 × 1080 ; « taille » : celle d'une copie à l'écran, en pixels
MODELS = {
    "Grille qui éclot": dict(taille=110, dispo=GRID, n=9, rangs=5, x=170, pas_y=170, ordre=2, etal=70, rebond=55, vrot=-90, teinte=2, couleur=(1, .55, .05, 1), couleur2=(1, .1, .3, 1)),
    "Nid d'abeilles": dict(taille=110, dispo=GRID, n=11, rangs=7, x=150, pas_y=130, decale=50, ordre=4, etal=60, rebond=20, vy=200),
    "Champ qui ondule": dict(taille=56, dispo=GRID, n=24, rangs=11, x=78, pas_y=84, wy=34, wech=55, wlong=700, **PALE),
    "Horloge": dict(taille=120, dispo=RING, n=12, rayon=340, ordre=0, etal=85, rebond=45),
    "Cercles qui respirent": dict(taille=70, dispo=RING, n=16, anneaux=4, rayon=140, pas_r=105, wech=70, wlong=420, wsens=1, wvit=.6, teinte=2),
    "Galaxie": dict(taille=60, dispo=SPIRAL, n=90, rayon=460, tours=3, pech=30, prot=360, vcentre=100, vrot=-200, etal=40, rebond=0, **PALE),
    "Tournesol": dict(taille=34, dispo=FLOWER, n=240, rayon=460, pech=170, ordre=2, etal=80, rebond=35, teinte=2, couleur=(.6, .12, .02, 1), couleur2=(1, .7, .05, 1)),
    "Éclatement": dict(taille=90, dispo=RING, n=14, anneaux=2, rayon=260, pas_r=130, vcentre=100, vrot=180, ordre=6, etal=45, rebond=60),
    "Pluie de copies": dict(taille=110, dispo=GRID, n=12, rangs=6, x=150, pas_y=160, hpos=70, hrot=40, hech=50, vy=-900, vech=100, ordre=6, etal=75, rebond=25),
}
MODELS |= {                                             # en 3D : le calque passe en 3D avec eux
    "Globe": dict(brume=75, taille=46, espace=1, dispo=SPHERE, n=260, rayon=370, gvit=.12, gx=18, ordre=5, etal=70, rebond=40, vech=0, teinte=1, couleur=(1, .55, .05, 1), couleur2=(1, .1, .45, 1)),
    "Double hélice": dict(brume=70, taille=54, espace=1, dispo=HELIX, n=120, brins=2, tours=2, oriente=2, rayon=220, haut3=860, gvit=.15, gz=14, ordre=0, etal=75, rebond=35, teinte=1, couleur=(.05, .6, 1, 1), couleur2=(.6, .15, 1, 1)),
    "Grille en volume": dict(brume=80, oriente=2, taille=48, espace=1, dispo=GRID, n=6, rangs=6, couches=6, x=125, pas_y=125, pas_z=125, gx=24, gy=35, gvit=.08, ordre=2, etal=65, rebond=45, teinte=2, couleur=(1, .75, .1, 1), couleur2=(.95, .08, .35, 1)),
    "Tunnel": dict(brume=70, taille=90, espace=1, dispo=RING, n=14, rayon=460, couches=9, pas_z=230, gvit=0, gz=0, ordre=7, etal=80, rebond=25, wech=45, wlong=700, wvit=.5, teinte=1, couleur=(.1, .9, .8, 1), couleur2=(.35, .1, 1, 1)),
    "Cartes qui se retournent": dict(taille=150, espace=1, dispo=GRID, n=8, rangs=5, x=175, pas_y=175, vech=100, vry=-180, vopa=0, ordre=4, etal=65, rebond=30, teinte=1, couleur=(1, .55, .05, 1), couleur2=(1, .1, .3, 1)),
    "Nuage en profondeur": dict(brume=75, taille=80, espace=1, dispo=GRID, n=8, rangs=5, couches=4, x=230, pas_y=210, pas_z=420, hpos=150, hz=260, hr3=70, hrot=60, hech=60, gvit=.03, vopa=0, vz=-900, ordre=6, etal=70, rebond=0),
}


def deep(g):
    """Ces réglages travaillent-ils en 3D ? g(réglage) → sa valeur"""
    return bool(g("espace")) or int(g("dispo")) in (SPHERE, HELIX)


SPACE = {"couches": (GRID, RING), "pas_z": (LINE, GRID, RING, SPIRAL, FLOWER), "brins": (HELIX,), "haut3": (HELIX,)}
DEEP = {*SPACE, "gx", "gy", "gz", "gvit", "brume", "rx", "ry", "prx", "pry", "hz", "hr3", "vz", "vrx", "vry", "wz", "wry"}


def idle(key, g):
    """Réglage sans effet pour l'instant : caché. g(réglage) → sa valeur"""
    d = int(g("dispo"))
    if key in DEEP and not deep(g) or d not in SPACE.get(key, (d,)):
        return True
    if key == "espace":
        return d in (SPHERE, HELIX)
    if key == "pas_z" and d in (GRID, RING):
        return g("couches") < 1.5
    if key == "oriente" and deep(g):                    # vers la caméra : utile partout
        return False
    only = {"trace": (PATH, FILL), "rangs": (GRID,), "x": (LINE, GRID), "y": (LINE,), "pas_y": (GRID,), "decale": (GRID,), "rayon": (RING, SPIRAL, FLOWER, SPHERE, HELIX), "anneaux": (RING,), "tours": (SPIRAL, HELIX), "tourne": (RING, SPIRAL, FLOWER),
            "arc": (RING,), "debut": (PATH,), "fin": (PATH,), "glisse": (PATH,), "oriente": (RING, SPIRAL, FLOWER, PATH), "centre": (LINE, GRID)}
    if key in only:
        return d not in only[key]
    if key == "pas_r":
        return d != RING or g("anneaux") < 1.5
    if key in {"couleur", "couleur2", "dose"}:
        return not g("teinte")
    if key == "melange":
        return not any(g(k) for k in LAYERS[1:])
    if key == "retard":
        return not g("suite")
    if key in {"wlong", "wvit", "wsens"}:
        return not (g("wy") or g("wech") or g("wrot") or deep(g) and (g("wz") or g("wry")))
    return False
