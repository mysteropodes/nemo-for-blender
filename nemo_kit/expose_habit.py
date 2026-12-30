"""Un exemplaire porte ses réglages exposés (expose.py) : ses valeurs vont dans les reflets de ses calques, et ne remontent jamais à l'original.
Une valeur fixe est écrite telle quelle dans le reflet ; une valeur animée, ou qui remplace des clés, y arrive par un pilote ordinaire de Blender. Le fichier donne donc la même image sans le kit.
Avant d'accorder un reflet avec son origine, comp_layer.py lui retire ses réglages ; il les lui remet ensuite. Ce qu'on a changé sur place dans un réglage exposé devient le réglage de l'exemplaire."""
import json
import math
import re
import bpy
from . import expose, expose_video as video, fx_noeuds, source_text, temps_lecture
from .comp_empreinte import _moving, _rna, sign
from .comp_lien import links, scan
from .comp_lu import HABIT, SEEN, comp_of
from .courbes import _drop
from .expose import IMG, NUS, POL, TXT, key, listed, live, path, put, raw, same
from .reperes import T
from .temps_contenu import _copy, _pack

STATE, NAME = "ak_cp_etat", "reglage"                   # sur l'exemplaire : {numéro: [changé ici ?, valeur de l'original vue la dernière fois]} ; la variable de nos pilotes
FOLLOW, FIXED, DRIVEN = 0, 1, 2
OWN_KEY = re.compile(r"ak_rg\d+$")


# ---------------------------------------------------------------- les valeurs de l'exemplaire
def plain(v):
    """De quoi comparer et ranger une valeur"""
    return v.name if isinstance(v, bpy.types.ID) else [float(x) for x in v] if hasattr(v, "__len__") and not isinstance(v, str) else v


def state(k):
    try:
        return {int(n): v for n, v in json.loads(k.get(STATE, "{}")).items()}
    except (TypeError, ValueError):
        return {}


def keyed(k, e):
    return not expose.flat(e) and bool(expose.tracks(k, path(e)))


def held(k, e):
    """La valeur de l'exemplaire"""
    v = k.get(key(e))
    return v if isinstance(v, (bpy.types.ID, str)) or not hasattr(v, "__len__") else list(v)


def changed(k, e, st=None):
    """Ce réglage a-t-il été changé sur cet exemplaire ?"""
    if key(e) not in k:
        return False
    mod, last = (state(k) if st is None else st).get(e.num, (0, None))
    return bool(mod) or keyed(k, e) or last is not None and not same(plain(held(k, e)), last)


def _ui(e, s, v):
    """Ce que le champ de Blender doit savoir : limites, unité, menu, valeur de l'original"""
    d = {"description": e.nom}
    if e.genre in ("NUM", "VEC"):
        lim, u = 3.4e38, math.radians if e.unite == "a" else float      # un angle se borne en degrés, son champ compte en radians
        d |= {"min": u(e.bas) if e.borne else -lim, "max": u(e.haut) if e.borne else lim, "subtype": "ANGLE" if e.unite == "a" else "NONE", "default": v}
        d |= {"soft_min": d["min"], "soft_max": d["max"]}
    elif e.genre == "COL":
        d |= {"min": 0.0, "max": 1.0, "soft_min": 0.0, "soft_max": 1.0, "subtype": "COLOR", "default": v}
    elif e.genre == "MENU":
        d |= {"items": [(str(i), t, "", 0, i) for i, t in expose.choices(s, e)], "default": v}
    elif e.genre == "IMG":
        d["id_type"] = "IMAGE"
    elif e.genre == "POL":
        d["id_type"] = "FONT"
    elif e.genre in ("CASE", "TXT"):
        d["default"] = v
    return d


def _decimal(k, e):
    """Un script écrit volontiers 40 ou (1, 0, 0, 1) : Blender en ferait un réglage entier, qui n'accepte plus ses limites"""
    x = k[key(e)]
    if e.genre in ("NUM", "VEC", "COL"):
        if isinstance(x, int):
            k[key(e)] = float(x)
        elif getattr(x, "typecode", "") == "i":
            k[key(e)] = [float(q) for q in x]


def _dress_field(k, e, s, v):
    _decimal(k, e)
    ui = k.id_properties_ui(key(e))
    was, d = ui.as_dict(), _ui(e, s, v)
    if any(not same(was.get(n), x) if n != "items" else [q[4] for q in was.get(n) or ()] != [q[4] for q in x] for n, x in d.items()):
        ui.update(**d)


def _tune(k, s, dry=False):
    """Fait suivre à l'exemplaire ce qui a changé dans l'original, sauf ce qu'on a réglé sur lui → ({numéro: changé ici ?}, quelque chose a bougé ?)"""
    was, out, done = state(k), {}, False
    for e in s.ak_expose:
        n, v0 = key(e), expose.value(s, e)
        mod, last = was.get(e.num, (0, None))
        if v0 is None:                                  # le calque n'est plus là, ou l'original est commandé d'ailleurs : on garde ce qu'on savait
            if n not in k and live(s, e):
                c = live(s, e)[0]
                v0 = expose.to_view(e, c.calque, c.chemin, c.axes, raw(c.calque, c.chemin, c.axes))
            elif e.num in was:
                out[e.num] = [int(changed(k, e, was)), last]
                continue
            else:
                continue
        if n not in k:
            mod, done = 0, True
            if not dry:
                k[n] = v0
        elif mod or keyed(k, e):
            mod = 1
        elif not same(plain(held(k, e)), plain(v0)):
            mod = int(last is not None and not same(plain(held(k, e)), last))
            if not mod:
                done = True
                if not dry:
                    give(k, e, v0)
        out[e.num] = [int(mod), plain(v0)]
        if not dry:
            _dress_field(k, e, s, v0)
    known = {key(e) for e in s.ak_expose}
    for n in [n for n in k.keys() if OWN_KEY.match(n) and n not in known]:
        done = True
        if not dry:
            forget(k, n)
    text = json.dumps(out, ensure_ascii=False) if out else ""
    if text != k.get(STATE, ""):
        done = True
        if not dry:
            if text:
                k[STATE] = text
            else:
                del k[STATE]
    return {n: bool(q[0]) for n, q in out.items()}, done


def give(k, e, v):
    """Écrit la valeur d'un exemplaire, en gardant son genre"""
    n = key(e)
    if isinstance(v, (list, tuple)) and n in k:
        for i, x in enumerate(v):
            k[n][i] = x
    else:
        k[n] = v
    k.update_tag()


def forget(k, n):
    """Retire une valeur de l'exemplaire, clés comprises"""
    if expose.tracks(k, f'["{n}"]'):
        _drop(k, f'["{n}"]')
    del k[n]


def reset(k, e):
    """Retour à l'original : la valeur, et plus de clés"""
    st, s = state(k), comp_of(k)
    v = expose.value(s, e)
    if keyed(k, e):
        _drop(k, path(e))
    if v is not None:
        give(k, e, v)
        st[e.num] = [0, plain(v)]
        k[STATE] = json.dumps(st, ensure_ascii=False)


def push(scene, k, e):
    """La valeur de l'exemplaire devient celle de l'original : tous ceux qui ne l'ont pas changée la prennent → pourquoi c'est refusé, ou une phrase vide"""
    s = comp_of(k)
    L = live(s, e)
    if keyed(k, e):
        return "Ce réglage a des clés sur cet exemplaire : une seule valeur s'envoie"
    if any(expose.moving(c.calque, c.chemin) for c in L):
        return "L'original a des clés sur ce réglage : ouvrir la compo pour les changer"
    v, back = held(k, e), {x: m for m, x in links(s, scan(scene, k)).items()}
    for c in L:
        x, p = c.calque, c.chemin
        if p != IMG:
            put(x, p, c.axes, expose.from_view(e, x, p, c.axes, v))
        elif v is not None and x in back:
            a, b = back[x].data, x.data                 # la place de l'image, telle qu'on la voit ici
            if video.concerne(x, v):
                video.envoie(x, v)
            else:
                fx_noeuds.image_node(x).image = v
            if a != b and x.type == "MESH":
                for q, r in zip(a.vertices, b.vertices):
                    r.co = q.co
                if a.uv_layers.active and b.uv_layers.active:
                    for q, r in zip(a.uv_layers.active.uv, b.uv_layers.active.uv):
                        r.vector = q.vector
                b.update()
        x.update_tag()
    st = state(k)
    st[e.num] = [0, plain(v)]
    k[STATE] = json.dumps(st, ensure_ascii=False)
    return ""


# ---------------------------------------------------------------- un reflet
def worn(m):
    """Ce que porte ce reflet : {s: son empreinte habillée, e: [[numéro, propriété, axes, valeur, façon, valeur d'origine]], t: le style du texte d'origine}"""
    try:
        return json.loads(m[HABIT]) if HABIT in m else None
    except ValueError:
        return None


APART = {"name", "body", "active_textbox", "texspace_location", "texspace_size", "use_fake_user", "use_extra_user", "tag"}      # les mots, et ce que Blender recalcule d'après eux


def _own_text(L):
    """Ce que ce reflet a de son texte à lui : ses mots, sa police, ou les deux. Une phrase vide : rien, il partage celui de l'original"""
    return "".join(p for p in (TXT, POL) if any(q[1] == p for q in L))


def _style(d, own=TXT):
    """L'allure d'un texte, sans ce que le reflet a en propre"""
    boxes = [(b.x, b.y, b.width, b.height) for b in d.text_boxes]
    marks = [(f.material_index, f.kerning, f.use_bold, f.use_italic, f.use_underline, f.use_small_caps) for f in d.body_format]
    return repr((_rna(d, APART | ({"font"} if POL in own else set())), *(() if TXT in own else (d.body,)), boxes, [m.name if m else "" for m in d.materials], marks if any(q[0] or q[1] or any(q[2:]) for q in marks) else 0))


def _mark(m, h):
    """L'empreinte d'un reflet habillé. Son texte est à lui seul : il compte aussi"""
    own = _own_text(h["e"])
    return sign(m, True) + (repr((m.data.body, _style(m.data, own), *((plain(m.data.font),) if POL in own else ()))) if own else "")


def seen(o, here):
    """L'empreinte d'un calque pour l'accord : un reflet dont l'habit n'a pas bougé vaut ce qu'il valait sans"""
    h = worn(o) if here else None
    return o[SEEN][1] if h and SEEN in o and _mark(o, h) == h["s"] else sign(o, here)


def _restyle(a, b, own=TXT):
    """Donne au texte b l'allure du texte a, sauf ce que celui-ci a en propre"""
    if TXT not in own and a.body != b.body:
        b.body = a.body
    for p in a.bl_rna.properties:
        if not p.is_readonly and not p.is_runtime and p.identifier not in APART and not (POL in own and p.identifier == "font") and p.type in {"BOOLEAN", "INT", "FLOAT", "STRING", "ENUM", "POINTER"}:
            v = getattr(a, p.identifier)
            if not same(getattr(b, p.identifier), v):
                setattr(b, p.identifier, v)
    while len(b.text_boxes) < len(a.text_boxes):
        b.text_boxes.new()
    for q, r in zip(a.text_boxes, b.text_boxes):
        r.x, r.y, r.width, r.height = q.x, q.y, q.width, q.height
    if a.body == b.body:
        for q, r in zip(a.body_format, b.body_format):
            for n in ("material_index", "kerning", "use_bold", "use_italic", "use_underline", "use_small_caps"):
                setattr(r, n, getattr(q, n))


def _share(m, x):
    """Le reflet reprend le dessin partagé avec son origine"""
    d = m.data
    if d is not None and d != x.data and not _moving(x.data):
        m.data = x.data
        if not d.users:
            bpy.data.batch_remove([d])
        return True
    return False


def _fit(m, x, img, cover):
    """L'image prend la place de l'ancienne sans se déformer : entière, ou en la remplissant"""
    old = fx_noeuds.image_node(x).image
    (w0, h0), (w, h) = video.taille(old), video.taille(img)
    if video.concerne(x, img):
        video.habille(m, x, img)
    else:
        fx_noeuds.image_node(m).image = img
    if not (w0 and h0 and w and h) or m.type != "MESH" or abs(w0 * h - w * h0) < 1e-6:
        return
    _share(m, x)
    m.data = d = x.data.copy()
    s = (max if cover else min)(w0 / w, h0 / h)
    a, b = w * s / w0, h * s / h0
    if cover:
        for uv in d.uv_layers.active.uv if d.uv_layers.active else ():
            uv.vector = (.5 + (uv.vector[0] - .5) / a, .5 + (uv.vector[1] - .5) / b)
    else:
        for v in d.vertices:
            v.co.x, v.co.y = v.co.x * a, v.co.y * b
    d.update()


def _drive(m, k, e, p, axes, C):
    """La valeur de l'exemplaire commande le reflet : a × réglage + b"""
    who, where = expose.block(m, p)
    v = who.path_resolve(where)
    many = hasattr(v, "__len__")
    for j, (a, b) in enumerate(C):
        i = int(axes[j]) if axes else j
        ad = who.animation_data
        old = ad.drivers.find(where, index=i if many else 0) if ad else None
        if old is not None:
            ad.drivers.remove(old)
        fc = temps_lecture._driver(who, where, i if many else None)
        fc.keyframe_points.clear()
        d = fc.driver
        d.type = "SCRIPTED"
        temps_lecture._var(d, NAME, k, path(e) + (f"[{j}]" if e.genre in ("VEC", "COL") else ""))
        d.expression = f"{NAME}*{a!r}+{b!r}"
    who.update_tag()


def _mine(who):
    """Nos pilotes, sur ce bloc de données"""
    ad = getattr(who, "animation_data", None)
    return [d for d in ad.drivers if len(d.driver.variables) == 1 and d.driver.variables[0].name == NAME] if ad else []


def _undrive(m, x, p, axes, to):
    """Retire nos pilotes ; si l'original en a, le reflet reprend les siens"""
    who, where = expose.block(m, p)
    for d in [d for d in _mine(who) if d.data_path == where and (not axes or str(d.array_index) in axes)]:
        who.animation_data.drivers.remove(d)
    for d in expose.pilots(x, p):
        if not axes or str(d.array_index) in axes:
            n = who.animation_data.drivers.from_existing(src_driver=d)
            for t in (t for v in n.driver.variables for t in v.targets):
                t.id = to.get(t.id, t.id)
    who.update_tag()


def _wear(m, x, k, s, L):
    """Met ses réglages à un reflet nu → faut-il refaire l'heure et les durées ?"""
    deep, E = False, {e.num: e for e in s.ak_expose}
    if _own_text(L) and m.data == x.data:
        m.data, deep = x.data.copy(), True
    for num, p, axes, v, way, _o in L:
        e = E[num]
        if way == FOLLOW:
            continue
        if p == IMG:
            if held(k, e) is not None:
                _fit(m, x, held(k, e), e.remplir)
                deep = True
        elif way == DRIVEN:
            _drive(m, k, e, p, axes, v)
            deep = True
        else:
            if p == TXT and source_text.KEY in m:
                del m[source_text.KEY]
            put(m, p, axes, held(k, e) if p == POL else v)
    if any(q[1] == TXT and q[4] == FOLLOW for q in L):
        source_text.apply(m)                            # un texte à clés, à son heure
    return deep


def _strip(m, x, h, to, now=False):
    """Remet au reflet les valeurs de l'original, telles qu'on les avait vues. now : telles qu'elles sont maintenant"""
    deep = False
    for _n, p, axes, _v, way, was in h["e"]:
        if p == TXT:
            if source_text.KEY in x and source_text.KEY not in m:
                m[source_text.KEY] = x[source_text.KEY]
            deep |= _share(m, x)
            if m.data != x.data:
                m.data.body = x.data.body if now or was is None else was
        elif p == POL:
            deep |= _share(m, x)
            if m.data != x.data:
                m.data.font = x.data.font if now else bpy.data.fonts.get(was or "") or x.data.font
        elif p == IMG and video.autre(m, x):
            deep = video.rend(m, x, now) | _share(m, x) or deep
        elif p == IMG:
            n, img = fx_noeuds.image_node(m), bpy.data.images.get(was or "") if not now else None
            img = img or fx_noeuds.image_node(x).image
            if n is not None and not video.pareil(n.image, img):
                n.image = img
                deep |= _share(m, x)
        else:
            if way == DRIVEN:
                _undrive(m, x, p, axes, to)
                deep = True
            v = raw(x, p, axes) if now else was
            if v is not None and raw(m, p, axes) is not None:
                put(m, p, axes, v)
    if HABIT in m:
        del m[HABIT]
    return deep


def _wants(s, k, link, mods):
    """{reflet: ce qu'il doit porter}"""
    back, out = {x: m for m, x in link.items()}, {}
    for e in listed(s):
        for c in live(s, e):
            x, p, axes, m = c.calque, c.chemin, c.axes, back.get(c.calque)
            if m is None:
                continue
            moves = expose.moving(x, p)
            was = None if moves else plain(raw(x, p, axes))
            if not mods.get(e.num):
                q = [was, FOLLOW]
            elif p not in NUS and (moves or keyed(k, e)):
                n = len(raw(x, p, axes)) if isinstance(raw(x, p, axes), list) else 1
                q = [[list(expose.coef(x, p, int(axes[j]) if axes else j, e.unite)) for j in range(n)], DRIVEN]
            else:
                v = held(k, e)
                q = [plain(v) if p in (IMG, POL) else plain(expose.from_view(e, x, p, axes, v)), FIXED] if v is not None else [was, FOLLOW]
                if p == IMG and e.remplir:
                    q[0] = [q[0], 1]
            out.setdefault(m, []).append([e.num, p, axes, *q, was])
    return out


# ---------------------------------------------------------------- pendant l'accord (comp_layer.py)
def before(k, link, nodes=()):
    """Avant de remonter : ce qu'on a changé sur place dans un réglage exposé devient celui de l'exemplaire, et le reflet le retire → un réglage a-t-il changé ?"""
    s, done = comp_of(k), False
    for o in nodes:                                     # un calque de plus, copié d'un reflet : il n'obéit pas à l'exemplaire
        if o not in link and HABIT not in o:
            loosen(o)
    E = {e.num: e for e in s.ak_expose}
    to = {x: m for m, x in link.items()}
    for m, x in link.items():
        h = worn(m)
        if h is None or _mark(m, h) == h["s"]:
            continue
        for num, p, axes, v, way, _was in h["e"]:
            now, e = raw(m, p, axes), E.get(num)
            if e is None or way == DRIVEN or now is None or way == FOLLOW and expose.moving(x, p):
                continue
            v = v[0] if p == IMG and isinstance(v, list) else v
            if not (video.inchangee(now, v) if p == IMG else same(plain(now), v)):
                give(k, e, now if p in NUS else expose.to_view(e, x, p, axes, now))
                done = True
        own = _own_text(h["e"])
        if own and m.data != x.data and not _moving(x.data) and _style(m.data, own) != json.loads(h["t"]):
            _restyle(m.data, x.data, own)                   # le style, lui, est commun
            done = True
        _strip(m, x, h, to)
        if SEEN in m and sign(m, True) != m[SEEN][1]:   # autre chose a changé aussi, et va remonter : que l'original ne perde pas ce qu'il vient de recevoir
            _strip(m, x, h, to, True)
    return done


def bare(link, which=None):
    """Retire leurs réglages à ces reflets, le temps de les accorder"""
    to = {x: m for m, x in link.items()}
    for m, x in link.items():
        h = worn(m) if which is None or m in which else None
        if h:
            _strip(m, x, h, to)


def dress(scene, k):
    """Remet à chaque reflet les réglages de son exemplaire → 0 : rien n'a bougé ; 1 : des valeurs ; 2 : des pilotes ou des dessins aussi"""
    s = comp_of(k)
    if s is None or not len(s.ak_expose) and STATE not in k:
        return 0
    mods, done = _tune(k, s)
    link, deep = links(s, scan(scene, k)), False
    to, W = {x: m for m, x in link.items()}, _wants(s, k, link, mods)
    for m, x in link.items():
        h, L = worn(m), W.get(m, [])
        own = _own_text(L)
        t = json.dumps(_style(x.data, own)) if own else ""
        if (h["e"], h["t"]) == (L, t) if h else not L:
            continue
        if h:
            deep |= _strip(m, x, h, to)
        if L:
            deep |= _wear(m, x, k, s, L)
            h = {"e": L, "t": t}
            h["s"] = _mark(m, h)
            m[HABIT] = json.dumps(h, ensure_ascii=False)
        done = True
    return 2 if deep else int(done)


def due(s, k, link):
    """Reste-t-il un réglage à poser ? Lit sans rien écrire"""
    if not len(s.ak_expose) and STATE not in k:
        return False
    mods, done = _tune(k, s, True)
    if done:
        return True
    W = _wants(s, k, link, mods)
    for m, x in link.items():
        h, L = worn(m), W.get(m, [])
        if bool(h) != bool(L) or h and (h["e"] != L or _mark(m, h) != h["s"] or _own_text(L) and h["t"] != json.dumps(_style(x.data, _own_text(L)))):
            return True
    return False


# ---------------------------------------------------------------- un reflet qui redevient un calque ordinaire
def loosen(o, bake=True):
    """Il garde l'allure que son exemplaire lui donnait. bake : les clés de l'exemplaire deviennent les siennes ; sinon, il continue de les lire"""
    for who in (o, *(q.material.node_tree for q in getattr(o, "material_slots", ()) if q.material)):
        for d in _mine(who):
            t, where, i = d.driver.variables[0].targets[0], d.data_path, d.array_index
            k, src, _s, tail = t.id, *t.data_path.partition("][")
            src, j = (src + "]", int(tail[:-1])) if tail else (src, 0)
            fc = next((c for c in T().curves_of(k) if c.data_path == src and c.array_index == j), None) if k else None
            if fc is not None and not bake:
                continue
            a, _s, b = d.driver.expression.partition("*")[2].partition("+")
            who.animation_data.drivers.remove(d)
            if k is None or src[2:-2] not in k:
                continue
            v = who.path_resolve(where)
            many, x = hasattr(v, "__len__"), k[src[2:-2]]
            x = float(a) * (x[j] if hasattr(x, "__len__") else x) + float(b)
            if many:
                v[i] = x
            else:
                who[where[2:-2]] = x
            _own(who)
            if who.animation_data and who.animation_data.action:
                _drop(who, where, i if many else None)
            if fc is not None:
                who.keyframe_insert(where, index=i if many else -1, frame=fc.keyframe_points[0].co.x)
                mine = next(c for c in T().curves_of(who) if c.data_path == where and c.array_index == (i if many else 0))
                _copy(fc, mine, _pack(fc))
                for q in mine.keyframe_points:
                    q.co.y, q.handle_left.y, q.handle_right.y = (float(a) * y + float(b) for y in (q.co.y, q.handle_left.y, q.handle_right.y))
                mine.update()
            who.update_tag()


def _own(who):
    """Des clés à lui : celles qu'il partage avec son origine ne doivent pas bouger"""
    ad = who.animation_data
    if ad and ad.action and ad.action.users > 1:
        slot = ad.action_slot
        ad.action = ad.action.copy()
        if slot is not None:
            ad.action_slot = ad.action.slots.get(slot.identifier)


def leave(k, bake=True):
    """L'exemplaire redevient un dossier : ses réglages n'ont plus de sens, sauf ceux que son contenu lit encore"""
    if STATE in k:
        del k[STATE]
    for n in [n for n in k.keys() if OWN_KEY.match(n)]:
        if bake or not expose.tracks(k, f'["{n}"]'):
            forget(k, n)
