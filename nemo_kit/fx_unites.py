"""L'unité de chaque réglage d'effet et son nom dans le volet : des %, des °, des px, et un curseur quand la valeur va d'un bout à l'autre.
Rien ne change dans les fichiers : la valeur rangée reste le même nombre."""
from . import fract_table, fx_feu_table, fx_table_090
from .fx_table import CHOICE, F, FX

# famille → (genre de Blender, bornes du curseur). « p » : de 0 à 100 % ; « s » : des deux côtés de zéro ; « q » : un pourcentage qui peut dépasser 100, « d » : le même des deux côtés de zéro ; « a » : un angle ; « x » : des pixels
FAMILIES = {"p": ("PERCENTAGE", (0, 100)), "s": ("PERCENTAGE", (-100, 100)), "q": ("PERCENTAGE", (0, 200)), "d": ("PERCENTAGE", (-200, 200)), "a": ("ANGLE", None), "x": ("PIXEL", None)}
SLIDERS = {"p", "s", "q", "d"}
ANGLES = set("angle direction degres lumiere rot gangle ondep phase evolution treme t_rot t_rx t_ry t_tdir saxe skew cone tourne orbite teinte voltige".split())
PIXELS = set("""rayon largeur hauteur distance lissage x y dx dy fx fy px py pz ax ay bx by ex ey sx sy t_x t_y t_z t_flou gpoint t_tire t_approche taille taille2 epais ep fil bord doux tiret vide tdecal ondel tremt trem
 ecart portee lien agit cassure tremble pas_y large haut prof sol sr turbt profondeur biseau marge bave tour c_debut c_fin ext l h quantite hgx hgy hdx hdy bgx bgy bdx bdy
 h1x h1y h2x h2y d1x d1y d2x d2y b1x b1y b2x b2y g1x g1y g2x g2y""".split())
# les exceptions : (effet, réglage) → famille, ou "" pour un simple nombre
OWN = {("ondes", "fin"): "x", ("trim", "decal"): "a", ("bend", "force"): "a", ("glow", "force"): "q", ("sweep", "force"): "q", ("flare", "force"): "q", ("bolt", "force"): "q", ("edges", "force"): "q", ("rays", "force"): "q",
       ("caustic", "force"): "q", ("relief", "force"): "q", ("bulge", "hauteur"): "d", ("rblur", "zoom"): "q", ("pucker", "quantite"): "d", ("vignette", "taille"): "q", ("tile", "l"): "q", ("tile", "h"): "q",
       ("tile", "sl"): "q", ("tile", "sh"): "q", ("transfo", "sx"): "q", ("vertical", "v_ecart"): "q", ("vertical", "v_colonne"): "q", ("transfo", "sy"): "q", ("transfo", "skew"): "a", ("repeat", "ech"): "q", ("effector", "ech"): "q", ("kaleido", "ech"): "q", ("texte", "t_ech"): "q", ("texte", "t_ex"): "q", ("texte", "t_ey"): "q",
       **{("cloneur", k): f for f, L in (("x", "pas_r hpos vx vy wy wlong pas_z haut3 hz vz wz"), ("a", "arc prot hrot vrot wrot gx gy gz rx ry prx pry hr3 vrx vry wry"), ("q", "ech pech vech")) for k in L.split()},
       ("camembert", "depart"): "a", ("camembert", "ecart"): "a", ("camembert", "rond"): "x", **{("angles", k): "x" for k in ("hg", "hd", "bd", "bg")},
       ("iris", "dedans"): "q", ("fractal", "con"): "q", ("fractal", "taille"): "q", ("rough", "taille"): "q", ("aqua", "bord"): "q", ("aqua", "nuage"): "q", ("aqua", "grain"): "q", ("rope", "rafales"): "q", ("rope", "reaction"): "q",
       **{("mixer", a + b): "d" for a in "rvb" for b in "rvb"}, **{(k, "vitesse"): "q" for k in ("crt", "vhs", "ripple", "cells", "stars", "fluide")}, ("crt", "gain"): "q", ("crt", "ligne"): "x", ("stars", "force"): "q", ("brule", "force"): "q", ("cannele", "force"): "q", ("cannele", "decal"): "x", ("fluide", "remous"): "q",
       ("etire", "longueur"): "x", ("speed", "dedans"): "x", ("speed", "n"): "", ("vhs", "ondule"): "x", ("rvb", "tremble"): "p", **{(k, "taille"): "x" for k in ("trame", "tramage", "ascii")}, ("ripple", "hauteur"): "x",
       ("haze", "vitesse"): "q", ("ondes", "vitesse"): "q", ("reseau", "vitesse"): "q", ("caustic", "vitesse"): "q", ("grains", "herite"): "d", ("grains", "etire"): "q", ("grains", "tempo"): "q", ("grains", "etaille"): "q", ("grains", "eelan"): "q",
       ("spectrum", "ligne"): "", ("mosaic", "h"): "", ("mosaic", "v"): "", ("bright", "lum"): "", ("bright", "con"): "", **{("bw", k): "d" for k in "rjvcbm"},
       ("croise", "epais"): "q", ("croise", "ondule"): "q", ("croise", "relief"): "q", ("croise", "taille"): "x", ("craie", "taille"): "x", ("craie", "traits"): "q", **{(k, "contour"): "x" for k in ("croise", "craie")}, **{(k, "tenue"): "" for k in ("croise", "craie")}, **{("pluie", k): f for f, L in (("q", "nappe refraction reflets face vitesse"), ("p", "quantite"), ("d", "vent"), ("a", "incline biais")) for k in L.split()}, ("pluie", "essuie"): "",
       ("ecrire", "suite"): "p", **{("frappe", k): "q" for k in "epais haut ecart".split()}, **{("boite", k): "x" for k in "mx my lmin rond pointe hpos trait tlong tecart ox oy oflou tremb trembt".split()}, ("boite", "hrot"): "a", ("boite", "incline"): "a", ("boite", "couvre"): "q", ("boite", "depasse"): "q", **{("souligne", k): "q" for k in "epais ecart debord tiret vide haut onde marge mini".split()}, ("ecrire", "pause"): "q", ("ecrire", "doux"): "p", **fx_table_090.UNITES, **fx_feu_table.UNITES, **fract_table.UNITES}
# noms raccourcis : le titre de la carte dit déjà de quoi on parle
SHORT = {**fx_feu_table.COURTS, ("tint", "noir"): "Noirs", ("tint", "blanc"): "Blancs", ("tint", "total"): "Niveau", ("disp", "x"): "Horizontal", ("disp", "y"): "Vertical", ("warp", "dh"): "Horizontale", ("warp", "dv"): "Verticale",
         **{(k, "fin"): "Avancement" for k in ("wipe", "radial", "stores", "gwipe", "blocks", "cards", "brule", "page", "encre", "poussiere")}, **{(k, "doux"): "Bord doux" for k in ("wipe", "radial", "stores", "gwipe", "blocks")},
         ("tile", "l"): "Largeur", ("tile", "h"): "Hauteur", ("tile", "sl"): "Sortie, largeur", ("tile", "sh"): "Sortie, hauteur", ("tube", "lumiere"): "Lumière", ("extrude", "lumiere"): "Lumière", ("relief", "direction"): "Lumière",
         ("rope", "reaction"): "Réaction", ("texte", "t_vitesse"): "Par seconde", ("chemin", "c_perp"): "Perpendiculaire", ("bw", "teinte_nb"): "Teinte", ("bw", "teinter"): "Force de la teinte", ("stroke", "tdecal"): "Décalage",
         ("stroke", "ondel"): "Longueur d'onde", ("stroke", "treme"): "Évolution", ("stroke", "tremt"): "Taille", ("hatch", "largeur"): "Épaisseur", ("hatch", "ecart"): "Écart", ("minmax", "melange"): "Image d'origine",
         ("grains", "periode"): "Répéter (s)", ("grains", "depart"): "Départ (s)", ("grains", "duree"): "Durée (s)", ("grains", "source"): "Forme", ("grains", "large"): "Largeur", ("grains", "haut"): "Hauteur", ("grains", "prof"): "Profondeur",
         ("grains", "relief"): "En profondeur", ("grains", "helan"): "Vitesse, hasard", ("grains", "vie"): "Vie (s)", ("grains", "hvie"): "Vie, hasard", ("grains", "htaille"): "Taille, hasard", ("grains", "hopa"): "Opacité, hasard",
         ("grains", "hrot"): "Angle, hasard", ("grains", "tourne"): "Tour par seconde", ("grains", "htourne"): "Tour, hasard", ("grains", "etire"): "Étirement", ("grains", "turb"): "Force", ("grains", "turbt"): "Taille", ("grains", "turbv"): "Évolution",
         ("grains", "turba"): "Arrivée (s)", ("grains", "orbite"): "Tourner", ("grains", "sforce"): "Sphère, force", ("grains", "sr"): "Sphère, rayon", ("grains", "enb"): "Par grain", ("grains", "evie"): "Vie (s)", ("grains", "etaille"): "Taille",
         ("grains", "eelan"): "Vitesse", ("grains", "egrav"): "Gravité", ("grains", "eteinte"): "Couleur", ("grains", "avance"): "Avance (s)", ("grains", "tempo"): "Vitesse", ("particles", "debit"): "Par seconde", ("particles", "taille"): "Taille, début",
         ("particles", "taille2"): "Taille, fin", ("particles", "couleur"): "Couleur, début", ("particles", "couleur2"): "Couleur, fin", ("shift", "maxi"): "Décalage (s)", ("shift", "inverse"): "Sens", ("shatter", "depart"): "Départ (s)",
         ("shatter", "motif"): "Forme", ("shatter", "taille"): "Taille", ("grille", "bord"): "Épaisseur", ("particles", "depart"): "Départ (s)",
         **{("boite", k): "Couleur" for k in ("couleur", "tcouleur", "ocouleur")}, **{("boite", k): "Opacité" for k in ("opacite", "topa", "oopa")}, ("boite", "couleur2"): "Couleur 2", ("boite", "couvre"): "Couvre",
         ("boite", "egal"): "Même largeur", ("boite", "reunir"): "Voisins réunis", ("boite", "pointe"): "Pointe", ("boite", "cote"): "Côté", ("boite", "place"): "Place", ("boite", "hrot"): "Angle, hasard", ("boite", "hpos"): "Place, hasard", ("boite", "gangle"): "Angle",
         ("boite", "trait"): "Épaisseur", ("boite", "tlong"): "Longueur", ("boite", "tecart"): "Écart", ("boite", "tdeb"): "Début", ("boite", "tfin"): "Fin", ("boite", "tdecal"): "Décalage", ("boite", "ox"): "Décalage X",
         ("boite", "oy"): "Décalage Y", ("boite", "oflou"): "Flou", ("boite", "main"): "À la main", ("boite", "trembt"): "Taille", ("boite", "trembi"): "Par seconde", ("boite", "lcouleur"): "Couleur dedans",
         **{("cloneur", k): v for k, v in dict(dispo="Forme", trace="Calque", pas_y="Écart Y", decale="Quinconce", pas_r="Écart", tourne="Rotation", glisse="Avancer", oriente="Orienter", centre="Placement", prot="Rotation", pech="Échelle", popa="Opacité", teinte="Couleurs", couleur="Départ", couleur2="Arrivée", dose="Quantité", hpos="Place", hrot="Rotation", hech="Échelle", hopa="Opacité", vech="Échelle", vrot="Rotation", vx="Position X", vy="Position Y", vopa="Opacité", vcentre="Du centre", ordre="Ordre", wy="Hauteur", wech="Échelle", wrot="Rotation", wlong="Longueur", wvit="Par seconde", wsens="Sens", suite="Les copies", retard="Retard (images)", espace="En 3D", pas_z="Écart Z", haut3="Hauteur", gx="Ensemble X", gy="Ensemble Y", gz="Ensemble Z", gvit="Tours/s", brume="Au loin", rx="Copie X", ry="Copie Y", prx="Rotation X", pry="Rotation Y", hz="Profondeur", hr3="Rotation 3D", vz="Position Z", vrx="Rotation X", vry="Rotation Y", wz="Profondeur", wry="Rotation Y", carte2="Dessin 2", carte3="Dessin 3", carte4="Dessin 4").items()}}


def family(kind, q):
    """La famille d'un réglage, "" pour un simple nombre"""
    k, lo, hi = q[0], q[4] if len(q) > 4 else None, q[5] if len(q) > 5 else None
    if q[2] != F or (kind, k) in CHOICE:
        return ""
    if (kind, k) in OWN:
        return OWN[kind, k]
    if (lo, hi) in ((0, 100), (-100, 100)):
        return "p" if lo == 0 else "s"
    return "a" if k in ANGLES else "x" if k in PIXELS else ""


def name(kind, q):
    return SHORT.get((kind, q[0]), q[1])


FAMILY = {(k, n): f for k, v in FX.items() for n, q in enumerate(v[3]) for f in (family(k, q),) if f}
RANKS = {f: sorted({n for (_k, n), g in FAMILY.items() if g == f}) for f in FAMILIES}       # les rangs où un effet a un réglage de cette famille : on ne crée que ces champs-là


def field(kind, i, n):
    """Le nom du champ du réglage n de l'effet i"""
    return f"ak_{FAMILY.get((kind, n), 'f')}{i}_{n}"
