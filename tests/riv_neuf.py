"""Fabrique un petit .riv pour les essais, d'après la description publique du format (signature, table des propriétés, objets). Rien n'y vient d'un fichier d'ailleurs.
Artboard « Bouton », 200 × 100, fond gris : à gauche un carré à la couleur du ViewModel, à droite une zone jaune qui réagit à la souris (dessus : bleue ; enfoncée : un repère rouge apparaît en haut).
ViewModel « Fiche » : une couleur, treize nombres, une fiche dans la fiche ; deux instances, « Rouge » et « Bleu ». Animation « Traverse » : le carré va de x=20 à x=180 en une seconde, une seule fois"""
import struct

U, S, F, C, B = range(5)                                # entier, texte, nombre, couleur, oui ou non
GENRE = {4: S, 5: U, 7: F, 8: F, 13: F, 14: F, 18: F, 20: F, 21: F, 37: C, 47: F, 51: U, 53: U, 55: S, 59: U, 67: U, 68: U, 70: F, 88: C, 138: S, 149: U, 151: U, 155: U, 156: U, 196: B, 224: U, 225: U, 227: U, 228: U, 236: U, 494: U,
         554: U, 555: C, 557: S, 565: U, 566: U, 575: F, 577: U, 583: U, 586: U, 588: S}


def entier(n):
    out = bytearray()
    while True:
        n, b = n >> 7, n & 127
        out.append(b | (128 if n else 0))
        if not n:
            return bytes(out)


def ecrit(objets):
    """[(genre d'objet, {propriété: valeur})] → les octets du fichier"""
    vues = sorted({k for _t, d in objets for k in d})
    table = b"".join(entier(k) for k in vues) + b"\0"
    code = {U: 0, B: 0, S: 1, F: 2, C: 3}
    for a in range(0, len(vues), 4):                    # quatre par mot, deux bits chacune
        table += struct.pack("<I", sum(code[GENRE[k]] << 2 * n for n, k in enumerate(vues[a:a + 4])))
    out = b"RIVE" + entier(7) + entier(0) + entier(0) + table
    for t, d in objets:
        out += entier(t)
        for k, v in d.items():
            g = GENRE[k]
            v = v.encode() if isinstance(v, str) else v
            out += entier(k) + (entier(int(v)) if g in (U, B) else entier(len(v)) + v if g == S else struct.pack("<f", v) if g == F else struct.pack("<I", v))
        out += b"\0"
    return out


def instance(nom, couleur):
    return [(437, {566: 0, 4: nom}), (426, {555: couleur, 554: 0})] + [(442, {575: float(n), 554: n}) for n in range(1, 14)] + [(444, {554: 14, 577: 0})]


def forme(x, y, w, h, couleur, rang):
    """Un rectangle plein : quatre objets de l'artboard, le premier au rang donné"""
    return [(3, {5: 0, 13: x, 14: y}), (7, {5: rang, 20: w, 21: h}), (20, {5: rang}), (18, {5: rang + 2, 37: couleur})]


def anime(nom, cible, propriete, *cles, genre=30, champ=70, boucle=0):
    return [(31, {55: nom, 59: boucle}), (25, {51: cible}), (26, {53: propriete})] + [(genre, {67: f, 68: 1, champ: v}) for f, v in cles]


def bouton(fond=0xff404040):
    vm = [(435, {557: "Fiche"}), (440, {557: "teinte"})] + [(431, {557: f"n{n:02d}"}) for n in range(1, 14)] + [(436, {557: "Bloc", 565: 1})]
    enfant = [(435, {557: "Bloc"}), (431, {557: "taille"}), (437, {566: 1, 4: "Bloc"}), (442, {575: 5.0, 554: 0})]
    carre = forme(50.0, 50.0, 40.0, 40.0, 0xff00ff00, 3)
    planche = [(1, {196: 0, 236: 0, 583: 0, 7: 200.0, 8: 100.0, 4: "Bouton"}), (20, {5: 0}), (18, {5: 1, 37: fond})] + carre + [(447, {588: b"\0\0", 586: 37})]
    planche += forme(150.0, 50.0, 60.0, 60.0, 0xffffff00, 7) + forme(150.0, 10.0, 10.0, 10.0, 0xffff0000, 11)      # rangs 7 (zone, couleur 10) et 11 (repère)
    clips = anime("Repos", 10, 37, (0, 0xffffff00), genre=37, champ=88) + anime("Dessus", 10, 37, (0, 0xff0000ff), genre=37, champ=88) + anime("Cache", 11, 18, (0, 0.0)) + anime("Montre", 11, 18, (0, 1.0)) \
        + anime("Traverse", 3, 13, (0, 20.0), (60, 180.0))

    def couche(entree, a, b):                           # état a, puis b quand l'entrée est vraie, et retour
        return [(57, {}), (62, {}), (64, {}), (63, {}), (65, {151: 3}), (61, {149: a}), (65, {151: 4}), (71, {155: entree}), (61, {149: b}), (65, {151: 3}), (71, {155: entree, 156: 1})]
    machine = [(53, {55: "Souris"}), (59, {138: "dessus"}), (59, {138: "enfonce"})] + couche(0, 0, 1) + couche(1, 2, 3)
    ecoute = lambda quand, entree, v: [(114, {224: 7, 225: quand}), (117, {227: entree, 228: v})]      # 0 entre, 1 sort, 2 s'enfonce, 3 se relève ; valeur 0 non, 1 oui
    machine += ecoute(0, 0, 1) + ecoute(1, 0, 0) + ecoute(2, 1, 1) + ecoute(3, 1, 0)
    return ecrit([(23, {})] + vm + instance("Rouge", 0xffff0000) + instance("Bleu", 0xff0000ff) + enfant + planche + clips + machine)
