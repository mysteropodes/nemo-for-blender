"""Colonnes de droite de la timeline : leur place, leur largeur, leur ordre. Le calcul seul, sans Blender.
Les largeurs se comptent en points ; « u » les met à l'échelle de l'interface. Une colonne est « visible » ou non selon la seule largeur de la liste :
une largeur choisie à la main serre les autres colonnes, elle n'en fait jamais disparaître une."""

TIMES = ("IN", "OUT", "DUR", "STRETCH")
ORDER = ("SHY", "OPTIONS", "MODE", "MATTE", "PARENT", *TIMES)
FIXED = {"SHY": 18, "OPTIONS": 62}                      # des icônes : leur taille ne change pas
WIDE = {"MODE": 82, "MATTE": 132, "PARENT": 104, **dict.fromkeys(TIMES, 60)}
TIGHT = {**WIDE, "MODE": 64, "MATTE": 110, "PARENT": 84}                  # tout y est, en plus serré
LEAST = {"MODE": 52, "MATTE": 92, "PARENT": 62, **dict.fromkeys(TIMES, 40)}       # en dessous, le titre ne se lit plus
MOST = 600
NAME = 60                                               # ce que le nom garde toujours
GONE = 10 ** 6                                          # place d'une colonne qui n'est pas là


def shown(w, u, hidden, at, name):
    """(colonnes que la liste a la place de montrer, plus serré ?). at : place de base du nom ; name : sa place, plus à gauche si le numéro ou l'étiquette sont masqués.
    Liste étroite : les caches partent d'abord, puis les modes et les options, puis le parent, puis les temps. Le nom reste toujours : une timeline toute neuve n'a que 200 points"""
    on = lambda k: k not in hidden
    times, least = [k for k in TIMES if on(k)], u(name + NAME)
    while times and w - u(WIDE["IN"]) * len(times) < least:
        times.pop()
    end = w - u(WIDE["IN"]) * len(times)
    parent = on("PARENT") and end - u(WIDE["PARENT"]) >= least
    room = lambda matte, mode, par: end - u((matte if on("MATTE") else 0) + (mode if on("MODE") else 0) + (FIXED["OPTIONS"] if on("OPTIONS") else 0) + (par if parent else 0) - name + at)
    matte = on("MATTE") and room(TIGHT["MATTE"], TIGHT["MODE"], TIGHT["PARENT"]) >= u(at + NAME + 1)
    tight = matte and room(WIDE["MATTE"], WIDE["MODE"], WIDE["PARENT"]) < u(at + NAME + 71)
    modes = matte or room(0, WIDE["MODE"], WIDE["PARENT"]) >= u(at + 23)
    out = {k for k in ("MODE", "OPTIONS") if modes and on(k)} | set(times) | ({"MATTE"} if matte else set()) | ({"PARENT"} if parent else set())
    if modes and on("SHY") and end - sum(u((TIGHT if tight else WIDE).get(k) or FIXED[k]) for k in out if k not in TIMES) - u(FIXED["SHY"]) >= least:
        out.add("SHY")                                  # il ne prend de place qu'au nom
    return out, tight


def sort(order):
    """Un ordre complet : ce qui est inconnu s'en va, ce qui manque reprend sa place d'origine"""
    out = [k for n, k in enumerate(order) if k in ORDER and k not in order[:n]]
    for n, k in enumerate(ORDER):
        if k not in out:
            before = next((out.index(q) + 1 for q in reversed(ORDER[:n]) if q in out), 0)
            out.insert(before, k)
    return out


def tidy(widths):
    """Des largeurs lues dans un fichier : seulement des nombres possibles"""
    out = {}
    for k, v in widths.items() if isinstance(widths, dict) else ():
        if k in LEAST and isinstance(v, (int, float)) and not isinstance(v, bool) and v == v and 0 < v:
            out[k] = max(LEAST[k], min(MOST, v))
    return out


def squeeze(sizes, least, room):
    """Rentre ces largeurs dans la place qu'il y a, chacune selon ce qu'elle peut perdre"""
    over = sum(sizes.values()) - room
    slack = {k: max(0, v - least[k]) for k, v in sizes.items()}
    total = sum(slack.values())
    if over <= 0 or not total:
        return dict(sizes)
    out = {k: v - int(slack[k] * min(1, over / total)) for k, v in sizes.items()}
    for k in sorted(slack, key=slack.get, reverse=True) * 2:              # les pixels perdus dans les arrondis
        if sum(out.values()) > room and out[k] > least[k]:
            out[k] -= 1
    return out


def slots(w, u, hidden, chosen, order, at, name):
    """[(colonne, gauche, droite)] de gauche à droite, en pixels : « NAME » d'abord, qui prend ce qui reste"""
    seen, tight = shown(w, u, hidden, at, name)
    L = [k for k in order if k in seen]
    usual = {k: u(FIXED.get(k) or (TIGHT if tight else WIDE)[k]) for k in L}
    size = {k: u(chosen[k]) if k in chosen and k not in FIXED else v for k, v in usual.items()}
    left = w - sum(usual.values())
    if sum(size.values()) > w - min(left, u(name + NAME)):
        least = {k: usual[k] if k in FIXED else min(usual[k], u(LEAST[k])) for k in L}
        size = squeeze(size, least, w - min(left, u(name + NAME)))
    out, x = [], w
    for k in reversed(L):
        out.append((k, x - size[k], x))
        x -= size[k]
    return [("NAME", 0, x), *reversed(out)]


def borders(S):
    """[(rang de la colonne à gauche du bord, place)] des bords qui se tirent : il faut une colonne qui change de taille à droite, et une contre le bord"""
    free = lambda k: k not in FIXED
    return [(n, x1) for n, (k, _x0, x1) in enumerate(S[:-1]) if any(free(q[0]) for q in S[n + 1:]) and (free(k) or free(S[n + 1][0]))]


def pull(S, n, d, least):
    """Le bord à droite de la colonne n bouge de d pixels, et la souris reste dessus : les colonnes d'un côté rendent la place, la plus proche d'abord, celle de l'autre côté la prend.
    least : {colonne: plus petite largeur en pixels}. Rend {colonne: largeur}"""
    size = {k: x1 - x0 for k, x0, x1 in S}
    free = [(i, q[0]) for i, q in enumerate(S) if q[0] not in FIXED]
    before, after = [k for i, k in reversed(free) if i <= n], [k for i, k in free if i > n]
    give, take = (after, before) if d > 0 else (before, after)
    left = abs(d)
    for k in give:
        got = min(left, max(0, size[k] - least[k]))
        size[k] -= got
        left -= got
    if take:
        size[take[0]] += abs(d) - left
    return size


def fit(S, k, want, least):
    """La colonne k prend la largeur « want ». Le nom donne ou reprend la différence ; s'il ne suffit pas, les autres donnent aussi"""
    size = {q: x1 - x0 for q, x0, x1 in S}
    want = max(least[k], want)
    if k == "NAME" and want <= size[k]:                 # le nom prend toujours ce qui reste
        return size
    near = [q[0] for q in S if q[0] not in FIXED and q[0] != k]
    if want < size[k]:
        size["NAME"] += size[k] - want
        size[k] = want
        return size
    need = want - size[k]
    for q in near:
        got = min(need, max(0, size[q] - least[q]))
        size[q] -= got
        size[k] += got
        need -= got
    return size


def moved(order, S, k, x):
    """(nouvel ordre, place du trait) quand le titre de k est lâché en x"""
    L = [q for q in S if q[0] != "NAME"]
    n = sum((x0 + x1) / 2 < x for _q, x0, x1 in L)
    line = L[n][1] if n < len(L) else L[-1][2]
    keys = [q[0] for q in L]
    i = keys.index(k)
    if n in (i, i + 1):
        return list(order), None                        # à sa place
    out = [q for q in order if q != k]
    out.insert(out.index(keys[n]) if n < len(keys) else out.index(keys[-1]) + 1, k)
    return out, line
