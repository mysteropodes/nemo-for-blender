"""Plusieurs styles dans un même texte : la couleur, la taille, la police, la hauteur et l'écart de quelques lettres.
Chaque lettre porte le numéro de son style dans sa mise en forme (là où Blender range sa matière) : il la suit quand on écrit avant, après ou au milieu.
Style 0 : celui du calque. Les autres sont rangés avec le texte : deux calques qui le partagent les partagent aussi."""
import json
import bpy
from . import lettres_noeuds, source_text

KEY, FACE, MOD, MOST = "ak_styles", "ak_style_police_", "AK Styles", 60
FIN = (0.0, 0.0, 0)                                     # la hauteur (en % de la taille du calque), l'écart avec la lettre d'après (en millièmes de cette taille), les petites majuscules
NU = (None, 100.0, None, FIN)                           # le style du calque
PETITES = .75                                           # une minuscule écrite en petite majuscule


# ---------------------------------------------------------------- ce que porte le calque
def _read(o):
    try:
        return json.loads(o.data.get(KEY, "{}")) or {}
    except (TypeError, ValueError):
        return {}


def on(o):
    return o is not None and o.type == "FONT" and KEY in o.data


def styles(o):
    """[(couleur ou None, taille en %, police ou None, (hauteur, écart, petites majuscules))] des styles 1, 2, 3…"""
    return [(tuple(q["c"]) if q.get("c") else None, float(q.get("z", 100)), o.data.get(f"{FACE}{n}"), (float(q.get("y", 0)), float(q.get("k", 0)), int(q.get("m", 0)))) for n, q in enumerate(_read(o).get("s", ()), 1)]


def marks(o):
    """Le numéro de style de chaque lettre"""
    n = len(_read(o).get("s", ()))
    return [f.material_index if f.material_index <= n else 0 for f in o.data.body_format]


def _write(o, L, M=None):
    """Range les styles, et retient ceux de ce texte : le remplacer d'un coup efface la mise en forme de Blender"""
    for n in range(len(L) + 1, MOST + 2):
        if f"{FACE}{n}" in o.data:
            del o.data[f"{FACE}{n}"]
    for n, (_c, _z, face, _x) in enumerate(L, 1):
        if face is not None:
            o.data[f"{FACE}{n}"] = face
        elif f"{FACE}{n}" in o.data:
            del o.data[f"{FACE}{n}"]
    M = marks_known(o) if M is None else M
    if not L:
        if KEY in o.data:
            del o.data[KEY]
    else:
        old, held = _read(o).get("par", {}), set(source_text.texts(o))
        par = {b: v for b, v in old.items() if b in held} | {o.data.body: M}
        o.data[KEY] = json.dumps({"s": [{"c": c and [round(v, 5) for v in c], "z": z, **{k: v for k, v in zip("ykm", x) if v}} for c, z, _f, x in L], "par": par, "de": o.data.body}, ensure_ascii=False)
    slots(o, len(L))


def strip(d):
    """Une copie de texte sans ses styles : ses lettres peuvent porter d'autres numéros"""
    if KEY in d:
        del d[KEY]
    return d


def marks_known(o):
    D = _read(o)
    return D.get("par", {}).get(D.get("de"), [])


def slots(o, n):
    """Une place de matière par style, vide hors de l'écriture : les lettres n'en gardent que le numéro"""
    M = o.data.materials
    while len(M) > n + 1:
        M.pop(index=len(M) - 1)
    while len(M) < n + 1:
        M.append(None)


def carried(old, marks_, new):
    """Les styles d'un texte retapé d'un coup : ce qui n'a pas changé au début et à la fin garde le sien, le milieu prend celui de la lettre d'avant"""
    a = 0
    while a < min(len(old), len(new)) and old[a] == new[a]:
        a += 1
    b = 0
    while b < min(len(old), len(new)) - a and old[-1 - b] == new[-1 - b]:
        b += 1
    m = [*marks_, *[0] * (len(old) - len(marks_))]
    mid = m[a] if a < len(old) - b else m[a - 1] if a else 0
    return m[:a] + [mid] * (len(new) - a - b) + (m[len(old) - b:] if b else [])


def keep(o):
    """Hors de l'écriture : le texte a pu changer d'un coup (champ, clé, expression, script). Ses lettres retrouvent leur style"""
    rest(o)
    D = _read(o)
    body, was, now = o.data.body, D.get("de", ""), marks(o)
    known = D.get("par", {})
    if body == was and now == known.get(was):
        return
    if any(now) or not any(known.get(body, known.get(was, ()))):
        M = now
    else:
        M = known.get(body) or carried(was, known.get(was, []), body)
        put(o, M)
    _write(o, styles(o), M)


def rest(o):
    """L'écriture est finie : la matière du calque redevient la seule"""
    if o.active_material_index:
        o.active_material_index = 0
    for n in range(1, len(o.data.materials)):
        if o.data.materials[n] is not None:
            o.data.materials[n] = None


def put(o, M):
    """Écrit le style de chaque lettre ; le calque doit être hors de l'écriture"""
    for f, k in zip(o.data.body_format, M):
        if f.material_index != k:
            f.material_index = k


# ---------------------------------------------------------------- changer
def found(L, q):
    """Le numéro du style q dans la liste L, ajouté s'il n'y est pas"""
    if q[0] is None and abs(q[1] - 100) < .01 and q[2] is None and not any(q[3]):
        return 0
    same = lambda a, b: a[2] == b[2] and max(abs(x - y) for x, y in zip(a[3], b[3])) < .01 and abs(a[1] - b[1]) < .01 and (a[0] is None) == (b[0] is None) and (a[0] is None or max(abs(x - y) for x, y in zip(a[0], b[0])) < 1e-4)
    n = next((i for i, v in enumerate(L, 1) if same(v, q)), 0)
    if not n:
        L.append(q)
        n = len(L)
    return n


def changed(q, color=0, size=None, face=0, up=None, gap=None, caps=None):
    """Le style q avec une nouvelle couleur, taille, police, hauteur ou un nouvel écart ; None pour la couleur ou la police : celle du calque"""
    c, z, f, (y, k, m) = q
    fin = y if up is None else float(up), k if gap is None else float(gap), m if caps is None else int(caps)
    return (tuple(color[:3]) if color else None) if color != 0 else c, z if size is None else float(size), f if face == 0 else face, fin


def tidy(L, M):
    """Oublie les styles que plus aucune lettre ne porte"""
    used = sorted({k for k in M if k})
    where = {k: i for i, k in enumerate(used, 1)} | {0: 0}
    return [L[k - 1] for k in used], [where[k] for k in M]


def dress(o, which, **new):
    """Change le style de ces lettres (rangs), hors de l'écriture. Rend faux s'il y a trop de styles. Refaire ensuite les nœuds du calque"""
    L, M = styles(o), marks(o) if on(o) else [0] * len(o.data.body)
    for i in which:
        if 0 <= i < len(M):
            M[i] = found(L, changed(L[M[i] - 1] if M[i] else NU, **new)) if new else 0
    return replace(o, L, M)


def replace(o, L, M):
    """Ces styles, et le numéro de chaque lettre, à la place des anciens ; hors de l'écriture"""
    L, M = tidy([changed(q) for q in L], M)
    plain = [k for k, q in enumerate(L, 1) if found([], q) == 0]         # un style devenu celui du calque n'en est plus un
    if plain:
        L, M = tidy(L, [0 if k in plain else k for k in M])
    if len(L) > MOST:
        return False
    slots(o, max(len(styles(o)), len(L)))
    put(o, M)
    _write(o, L, M)
    o.active_material_index = 0
    return True


def petite(L, k, c):
    """Cette lettre s'écrit-elle en petite majuscule ? Une lettre dont la majuscule en fait deux (ß) reste telle quelle"""
    return bool(0 < k <= len(L) and L[k - 1][3][2]) and c.islower() and len(c.upper()) == 1


def montre(o, body=None):
    """Le texte tel qu'il s'écrit : ses petites majuscules en sont vraiment"""
    body = o.data.body if body is None else body
    if not on(o) or not any(q[3][2] for q in styles(o)):
        return body
    L, D = styles(o), _read(o)
    M = marks(o) if body == o.data.body else D.get("par", {}).get(body) or carried(D.get("de", ""), marks_known(o), body)
    return "".join(c.upper() if petite(L, k, c) else c for c, k in zip(body, [*M, *[0] * (len(body) - len(M))]))


# ---------------------------------------------------------------- pose sur le calque
def table(o, texts=()):
    """(chiffres du style de chaque lettre, styles, polices en plus), puis les chiffres de ces autres textes. Le gras et l'italique de Blender comptent comme des polices"""
    d, T, faces = o.data, [], []

    def rank(q):
        c, z, face, x = q
        face = None if face == d.font else face
        if face is not None and face not in faces:
            faces.append(face)
        return min(found(T, (c, z, face, (*x[:2], 0))), 99)
    L = [NU, *styles(o)]
    bas = lambda q: (q[0], q[1] * PETITES, *q[2:])      # le même style, pour ses petites majuscules
    K, code, D = [rank(q) for q in L], [], _read(o)     # tous les styles, même ceux que ce texte-ci ne porte pas : un texte animé garde les mêmes nœuds
    P = [rank(bas(q)) if q[3][2] else 0 for q in L]
    for f, k, c in zip(d.body_format, marks(o), d.body):
        bold = d.font_bold_italic if f.use_bold and f.use_italic else d.font_bold if f.use_bold else d.font_italic if f.use_italic else None
        q, low = L[k], petite(L[1:], k, c)
        code.append(rank((*(bas(q) if low else q)[:2], bold, q[3])) if bold and q[2] is None else P[k] if low else K[k])
    line, known = lambda M: "".join(f"{k:02d}" for k in M), D.get("par", {})
    more = [line(code) if v == d.body else line([(P[k] if petite(L[1:], k, c) else K[k]) if k < len(K) else 0 for c, k in zip(v, known.get(v) or carried(D.get("de", ""), marks_known(o), v))]) for v in texts]
    return (line(code), T, faces, more) if texts else (line(code), T, faces)


def build(o, add, road, base):
    """Le modificateur des styles, juste après les lettres ; add vient de text_range.build"""
    if on(o):
        _code, L, faces = table(o)
        add(MOD, lettres_noeuds.tree(len(L), len(faces), road, base, fin(L)))


def fin(L):
    """L'un de ces styles monte-t-il, ou s'écarte-t-il ? Il faut alors d'autres nœuds"""
    return any(q[3][0] or q[3][1] for q in L)


def follow(o, facts):
    """Le modificateur reçoit le texte du moment. Rend vrai si quelque chose a changé, None s'il faut refaire les nœuds"""
    from .text_noeuds import inputs
    m = o.modifiers.get(MOD)
    if not on(o) or m is None or m.node_group is None:
        return None if on(o) else False
    code, L, faces = table(o)
    I = inputs(m)
    if f"Couleur {len(L)}" not in I and L or f"Couleur {len(L) + 1}" in I or f"Autre police {len(faces)}" not in I and faces or f"Autre police {len(faces) + 1}" in I or fin(L) != ("Montée 1" in I):
        return None
    new = {**facts, "Lettres": code, "Ancrage": {"CENTER": .5, "RIGHT": 1.0}.get(o.data.align_x, 0.0)}
    for n, (c, z, face, x) in enumerate(L, 1):
        new |= {f"Couleur {n}": (*c, 1.0) if c else (0.0,) * 4, f"Grandeur {n}": z / 100, f"Fonte {n}": faces.index(face) + 1 if face else 0, f"Montée {n}": x[0] / 100 * o.data.size, f"Écart {n}": x[1] / 1000 * o.data.size}
    new |= {f"Autre police {n}": v for n, v in enumerate(faces, 1)}
    moved = False
    for k, v in ((k, v) for k, v in new.items() if k in I):
        was = I[k].value
        if (max(abs(a - b) for a, b in zip(was, v)) > 1e-6) if isinstance(v, tuple) else abs(was - v) > 1e-6 if isinstance(v, float) else was != v:
            I[k].value, moved = v, True
    return moved
