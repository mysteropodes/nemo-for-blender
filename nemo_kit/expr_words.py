"""Le menu des expressions : ce qu'on écrit le plus souvent, et ce que ça fait, en peu de mots"""

# Celles-ci remplacent toute l'expression : famille, puis (nom, bulle, code). Les réglages en tête du code reçoivent leur explication de SAYS
MODELS = {
    "Trembler": (
        ("Simple", "2 fois par seconde, de 30 au plus", "wiggle(2, 30)"),
        ("En boucle parfaite", "La fin rejoint le début", "freq = 1; amp = 40; loop = 2;\nt = time % loop;\na = wiggle(freq, amp, 1, .5, t);\nb = wiggle(freq, amp, 1, .5, t - loop);\nlinear(t, 0, loop, a, b)"),
    ),
    "Répéter": (
        ("Recommencer", "Il faut des clés", 'loopOut("cycle")'),
        ("Aller-retour", "Il faut des clés", 'loopOut("pingpong")'),
        ("Continuer tout droit", "Il faut deux clés", 'loopOut("continue")'),
    ),
    "Rebondir": (
        ("Élastique", "Il faut des clés, la dernière en linéaire", "freq = 3; decay = 5; amp = .08;\nn = 0;\nif (numKeys > 0) { n = nearestKey(time).index; if (key(n).time > time) n--; }\nif (n > 0) {\n  t = time - key(n).time;\n  v = velocityAtTime(key(n).time - thisComp.frameDuration / 10);\n  value + v * amp * Math.sin(t * freq * 2 * Math.PI) / Math.exp(t * decay);\n} else value;"),
        ("Comme une balle", "Il faut des clés, la dernière en linéaire", "e = .6; g = 6000; most = 8;\nn = 0;\nif (numKeys > 0) { n = nearestKey(time).index; if (key(n).time > time) n--; }\nif (n > 0) {\n  t = time - key(n).time;\n  v = velocityAtTime(key(n).time - .001) * -e;\n  s = length(v);\n  if (s < 1) value;\n  else {\n    d = 2 * s / g; k = 0;\n    while (t > d && k < most) { t -= d; d *= e; v = v * e; k++; }\n    k < most ? value + v / length(v) * (length(v) * t - g * t * t / 2) : value;\n  }\n} else value;"),
    ),
    "Suivre et décaler": (
        ("Suivre avec du retard", "Position. Suit le calque du dessus", "delay = 5;\nthisComp.layer(index - 1).position.valueAtTime(time - delay * thisComp.frameDuration)"),
        ("Décaler selon le rang", "Chaque calque part un peu après celui du dessus", "delay = 3;\nvalueAtTime(time - (index - 1) * delay * thisComp.frameDuration)"),
        ("Animer sur 2 images", "12 images par seconde", "posterizeTime(12);\nvalue"),
    ),
    "Rotation": (
        ("Sans fin", "90 degrés par seconde", "value + time * 90"),
        ("Balancer", "Comme un pendule", "amp = 15; every = 2;\nvalue + Math.sin(time * 2 * Math.PI / every) * amp"),
        ("Rouler", "Tourne quand le calque avance", "r = 100;\nvalue + (position[0] - position.valueAtTime(0)[0]) / (2 * Math.PI * r) * 360"),
        ("Regarder un calque", "Pointe vers le calque du dessus", "d = sub(thisComp.layer(index - 1).position, position);\nvalue + radiansToDegrees(Math.atan2(d[1], d[0]))"),
    ),
    "Position": (
        ("Flotter", "Monte et descend doucement", "amp = 20; every = 3;\nvalue + [0, Math.sin(time * 2 * Math.PI / every) * amp]"),
        ("Tourner en rond", "Fait le tour de sa place", "r = 200; every = 4;\na = time * 2 * Math.PI / every;\nvalue + [Math.cos(a) * r, Math.sin(a) * r]"),
    ),
    "Échelle": (
        ("Battre", "Grossit puis revient", "amp = 8; every = 1;\nt = time % every;\ns = Math.exp(-t * 6) * Math.sin(t * 14) * amp;\n[value[0] + s, value[1] + s]"),
        ("Écraser et étirer", "La hauteur compense la largeur", "x = value[0];\n[x, 10000 / Math.max(1, x)]"),
        ("Garder sa taille", "Même si le parent grandit", "s = parent.scale;\n[value[0] * 100 / s[0], value[1] * 100 / s[1]]"),
    ),
    "Opacité": (
        ("Fondu", "À l'entrée et à la sortie du calque", "d = .5;\nMath.min(linear(time, inPoint, inPoint + d, 0, value), linear(time, outPoint - d, outPoint, value, 0))"),
        ("Clignoter", "Allumé, éteint", "frames = 6;\nMath.floor(timeToFrames(time) / frames) % 2 ? 0 : value"),
    ),
    "Texte": (
        ("Compteur", "De 0 à 100", 'a = 0; b = 100; d = 2;\nMath.round(ease(time, 0, d, a, b)) + " %"'),
        ("Compteur, milliers", "Une espace tous les trois chiffres", 'a = 0; b = 1250000; d = 2;\nMath.round(ease(time, 0, d, a, b)).toString().replace(/\\B(?=(\\d{3})+$)/g, " ")'),
        ("Compte à rebours", "Minutes et secondes", 'from = 90;\ns = Math.max(0, Math.ceil(from - time));\nm = Math.floor(s / 60); s = s % 60;\nm + ":" + (s < 10 ? "0" : "") + s'),
        ("Machine à écrire", "Lettre par lettre", "speed = 15;\ntext.sourceText.value.toString().slice(0, Math.floor((time - inPoint) * speed))"),
    ),
}

# Les réglages : (nom, ce qu'il fait), dans les codes ci-dessus
SAYS = {
    "freq": "fois par seconde", "amp": "force de l'effet", "loop": "durée de la boucle, en secondes", "decay": "plus grand : plus vite calmé", "e": "élasticité, de 0 à 1", "g": "force de la chute", "most": "rebonds au plus",
    "delay": "nombre d'images", "frames": "nombre d'images", "r": "rayon, en pixels", "every": "en secondes", "d": "durée, en secondes", "a": "départ", "b": "arrivée", "from": "départ, en secondes", "speed": "lettres par seconde",
}

WORDS = {
    "Global": (("time", "Le temps, en secondes"), ("value", "La valeur des clés"), ("thisComp", "La compo"), ("thisLayer", "Ce calque"), ("thisProperty", "Cette propriété"), ('comp("Compo")', "Une autre compo"), ("posterizeTime(12);", "12 images par seconde"), ("timeToFrames(time)", "Le numéro de l'image"), ("framesToTime(12)", "12 images, en secondes"), ("timeToTimecode(time)", "Le timecode")),
    "Boucles": (('loopOut("cycle")', "Recommence"), ('loopOut("pingpong")', "Aller-retour"), ('loopOut("offset")', "Recommence plus loin"), ('loopOut("continue")', "Garde la vitesse"), ('loopIn("cycle")', "Avant la première clé"), ('loopOutDuration("cycle", 1)', "La dernière seconde")),
    "Tremblement et hasard": (("wiggle(2, 30)", "2 fois par seconde, de 30"), ("wiggle(2, 30, 2, .5)", "Avec plus de détail"), ("temporalWiggle(2, .5)", "Décale les clés dans le temps"), ("smooth(.2, 5)", "Adoucit"), ("seedRandom(1, true);", "Même hasard à chaque image"), ("random(0, 100)", "Un nombre au hasard"), ("gaussRandom(0, 100)", "Plutôt au milieu"), ("noise(time)", "Un hasard qui glisse")),
    "Interpolation": (("linear(time, 0, 1, 0, 100)", "De 0 à 100 en 1 seconde"), ("ease(time, 0, 1, 0, 100)", "Départ et arrivée doux"), ("easeIn(time, 0, 1, 0, 100)", "Départ doux"), ("easeOut(time, 0, 1, 0, 100)", "Arrivée douce"), ("clamp(value, 0, 100)", "Reste entre 0 et 100")),
    "Compo": (('thisComp.layer("Calque")', "Un calque, par son nom"), ("thisComp.layer(index - 1)", "Le calque du dessus"), ("thisComp.width", "Largeur"), ("thisComp.height", "Hauteur"), ("thisComp.duration", "Durée, en secondes"), ("thisComp.frameDuration", "Durée d'une image"), ("thisComp.numLayers", "Nombre de calques"), ("thisComp.marker.key(1).time", "Le premier marqueur")),
    "Calque": (("index", "Son numéro"), ("name", "Son nom"), ("width", "Sa largeur"), ("height", "Sa hauteur"), ("inPoint", "Son point d'entrée"), ("outPoint", "Son point de sortie"), ("hasParent", "A-t-il un parent ?"), ("parent", "Son parent"), ("sourceRectAtTime(time).width", "Largeur du texte"), ("text.sourceText", "Le texte écrit"), ('effect("Curseur")("Curseur")', "Un réglage d'effet"), ("toComp([0, 0])", "Du calque à la compo"), ("fromComp([960, 540])", "De la compo au calque")),
    "Transformer": (("transform.position", "Position"), ("transform.scale", "Échelle"), ("transform.rotation", "Rotation"), ("transform.opacity", "Opacité"), ("transform.position.valueAtTime(time - .1)", "Il y a 0,1 seconde")),
    "Clés et vitesse": (("numKeys", "Nombre de clés"), ("key(1).value", "Valeur de la clé 1"), ("key(1).time", "Moment de la clé 1"), ("nearestKey(time).index", "La clé la plus proche"), ("valueAtTime(time - .1)", "Il y a 0,1 seconde"), ("velocity", "Vitesse et direction"), ("speed", "Vitesse seule"), ("velocityAtTime(time)", "Vitesse à ce moment"), ("speedAtTime(time)", "Vitesse seule, à ce moment")),
    "Tableaux de données": (('footage("tableau.csv").sourceData[0]["Nom"]', "CSV : la première ligne, colonne Nom"), ('footage("tableau.csv").sourceData.length', "Nombre de lignes"), ('footage("tableau.csv").dataValue([0, 1])', "Première colonne, deuxième ligne"), ('footage("infos.json").sourceData', "Ce que contient un fichier JSON"), ('footage("infos.json").sourceText', "Le texte du fichier")),
    "Vecteurs et angles": (("length(a, b)", "Distance"), ("normalize(a)", "Direction seule"), ("dot(a, b)", "Même direction ?"), ("lookAt(a, b)", "Regarder b depuis a"), ("degreesToRadians(45)", "Degrés en radians"), ("radiansToDegrees(1)", "Radians en degrés"), ("Math.sin(time * 3) * 50", "Une vague"), ("Math.cos(time * 3) * 50", "Une vague décalée"), ("Math.atan2(y, x)", "Angle d'une direction"), ("Math.round(value)", "Arrondir")),
}


def commented(code):
    """Le code, un réglage par ligne avec son explication à côté"""
    out, head = [], True
    for l in code.split("\n"):
        parts = [q.strip() for q in l.split(";") if q.strip()]
        head = head and l.endswith(";") and all(" = " in q and q.split(" = ")[0] in SAYS and q.split(" = ")[1].lstrip("-.").replace(".", "").isdigit() for q in parts)
        out += [f"{q};  // {SAYS[q.split(' = ')[0]]}" for q in parts] if head and parts else [l]
    return "\n".join(out)
