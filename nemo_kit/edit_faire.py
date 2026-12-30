"""Ce qu'on fait dans le mode Edit : poser, déplacer, couper, relier, enfermer, retirer. Chaque geste remet tout d'accord, puis fait une étape d'annulation"""
import bpy
from . import edit_clips as ec, edit_film, edit_fondu, edit_mode as M, edit_range as er, edit_rogne, folders_ops
from .edit_plan import neuf, nom_libre, trouve
from .reperes import T

ec.decoupe[:] = [folders_ops.split]
_dit = {"n": 0}


def dis(texte):
    """Un mot en bas du plan, quelques secondes"""
    _dit["n"] += 1
    n = _dit["n"]
    M.E["dit"] = texte

    def fin():
        if _dit["n"] == n:
            M.E["dit"] = ""
            M.redessine()
    bpy.app.timers.register(fin, first_interval=4)
    M.redessine()


def accorde():
    """Le plan se range, et les films suivent"""
    p = er.mesure()
    p.pousser()
    edit_film.accorde(p)
    er.ecris()


def fini(message):
    accorde()
    M.E["dernier_geste"] = message
    bpy.ops.ed.undo_push(message=message)
    M.redessine()


# ---------------------------------------------------------------- dans un montage
def poser(x, v, pousse=False, prise=None):
    """Pose ce média ou cette compo là où vise l'a dit → le nom de l'objet, ou None. prise : (première, dernière) seconde du média à garder"""
    s = M.montre(bpy.context, v["m"])
    s_f = s.frame_current
    m = ec.lis(s)
    n, son = (m.nv + 1, False) if v.get("neuve") and not isinstance(x, bpy.types.Sound) else (m.na + 1, True) if v.get("neuve") else m.piste(v["rang"])
    a, long = m.image(v["s"]), max(1, round(v["d"] * m.ips))
    try:
        with edit_fondu.geste(bpy.context, s):
            ec.fait_place(bpy.context, s, son, n, a, a + long - 1, (), pousse)
            k = x(bpy.context, a, long) if callable(x) else ec.pose(bpy.context, x, a, n)
            k[ec.PISTE] = n
            if prise:
                d = round(prise[0] * m.ips)
                if d:
                    T().move_span(k, -d, True)
                ec.borne(s, ec.lis(s).clip(k.name), a, a + long - 1)
    except RuntimeError as e:
        dis(str(e))
        return None
    if s.frame_current != s_f:
        s.frame_set(s_f)
    M.sel[:] = [("clip", v["m"], k.name)]
    return k.name


def _relie(s, vers, k):
    """Un calque simple passe d'une compo à l'autre, avec ses clés et ses effets"""
    for c in list(k.users_collection):
        c.objects.unlink(k)
    vers.collection.objects.link(k)
    ec.sale(s)
    ec.sale(vers)


def deplacer(i, cle, v, pousse=False):
    """Un plan va à sa nouvelle place, dans le même montage ou dans un autre"""
    s, c = M.scene_de(i), M.montage(i).clip(cle)
    if v["m"] != i:
        if c.genre == "COMP":
            x = c.de
            if poser(x, v, pousse) is None:
                return False
            with edit_film._sur(s), edit_fondu.geste(bpy.context, s):
                ec.ote(bpy.context, s, [ec.lis(s).clip(cle)])
            return True
        if c.x is not c.k or c.k.parent or c.k.children:
            dis("Un dossier ou un calque attaché à un autre ne change pas de montage.")
            return False
    t = M.scene_de(v["m"])
    if v["m"] != i:
        with edit_film._sur(s), edit_fondu.geste(bpy.context, s):
            edit_fondu.note(c.k, "coupe", 0)
        k = c.k
        _relie(s, t, k)
        with edit_film._sur(s), edit_fondu.geste(bpy.context, s):
            pass
    M.montre(bpy.context, v["m"])
    m = ec.lis(t)
    n, son = (m.nv + 1, c.son) if v.get("neuve") else m.piste(v["rang"])
    a, long = m.image(v["s"]), c.b - c.a
    with edit_fondu.geste(bpy.context, t):
        k = ec.lis(t).clip(cle).k
        ec.fait_place(bpy.context, t, son, n, a, a + long, [k], pousse)
        ec.glisse(t, ec.lis(t).clip(cle), a, n)
    M.sel[:] = [("clip", v["m"], cle)]
    return True


def transition(v, genre, secondes=1.0):
    """Met une transition sur une coupe ou sur une flèche"""
    if v.get("lien"):
        l = trouve(er.lis(), v["lien"])
        l["k"], l["d"] = genre, l["d"] or 1.0
        M.sel[:] = [(l["id"],)]
        return
    s = M.montre(bpy.context, v["m"])
    with edit_fondu.geste(bpy.context, s):
        c = ec.lis(s).clip(v["coupe"])
        edit_fondu.note(c.k, genre, min(secondes, c.d / 2))
    M.sel[:] = [("clip", v["m"], v["coupe"])]


def couper(i=None, cle=None, t=None):
    """Coupe ce plan à cette seconde ; sinon les plans choisis, ou tous ceux du montage, à la tête de lecture"""
    L = [(i, cle, t)] if cle else [(j, c.k.name, M.tete(j)) for j, c in M.clips_choisis()]
    if not L:
        i = M.vue.ouvert or next((e["id"] for e in er.lis()["edits"] if M.scene_de(e["id"]) == bpy.context.scene), None)
        m = i and M.montage(i)
        V = ec.verrous(M.scene_de(i)) if m else ()
        L = [(i, c.k.name, M.tete(i)) for c in m.clips if c.k and ec.nom_piste(c.son, c.piste) not in V] if m else []
    n = 0
    for i, cle, t in L:
        s = M.scene_de(i)
        if t is None or s is None:
            continue
        s = M.montre(bpy.context, i)
        m = ec.lis(s)
        f, c = m.image(t), m.clip(cle)
        if c and c.a < f <= c.b:
            with edit_fondu.geste(bpy.context, s):
                n += ec.scinde(bpy.context, s, ec.lis(s).clip(cle), f) is not None
    if n:
        fini("Couper")
    else:
        dis("La tête de lecture n'est sur aucun plan.")
    return n


def piste(i, sorte):
    """Une piste d'image ou de son de plus"""
    s = M.scene_de(i)
    m = ec.lis(s)
    s[ec.PISTES] = [m.nv + (sorte == "v"), m.na + (sorte == "a")]
    ec.sale(s)
    fini("Ajouter une piste")


def eteint(i, rang):
    """Cache ou remontre tous les plans d'une piste"""
    from .edit_dessin_montage import eteinte
    s, m = M.scene_de(i), M.montage(i)
    vu = eteinte(m, rang)
    for c in m.clips:
        if c.rang == rang:
            if c.x is c.k:
                c.x.ak_visible = vu
            else:
                c.x.ak_hide = not vu
    T().refresh_visibility(s)
    ec.sale(s)
    fini("Montrer ou cacher une piste")


def verrouille(i, rang):
    """Une piste verrouillée ne bouge plus, quel que soit le geste"""
    s = M.scene_de(i)
    ec.verrouille(s, M.montage(i).nom(rang))
    fini("Verrouiller une piste")


# ---------------------------------------------------------------- dans le plan
def montage(x, y):
    """Un montage vide → son numéro"""
    e = er.montage(ec.nouveau(next((M.scene_de(e["id"]) for e in er.lis()["edits"]), bpy.context.scene)), x, y)
    M.sel[:] = [(e["id"],)]
    return e["id"]


def note(x, y, texte=""):
    d = er.lis()
    n = {"id": neuf(d, "n"), "x": round(x), "y": round(y), "w": 150, "h": 84, "t": texte}
    d["notes"].append(n)
    M.sel[:] = [(n["id"],)]
    return n["id"]


def zone(x, y, w, h):
    """Une zone tracée à la main. Elle fait une compo dès qu'elle contient un montage"""
    p = er.mesure()
    z = {"id": neuf(p.d, "z"), "n": "", "x": round(x), "y": round(y), "w": max(120, round(w)), "h": max(80, round(h)), "compo": 0}
    z["compo"] = int(any(p.dans(z, e) for e in p.d["edits"]))
    z["n"] = nom_libre("Compo" if z["compo"] else "Rangement", er.noms() | {q["n"] for q in p.d["zones"]})
    p.d["zones"].append(z)
    M.sel[:] = [(z["id"],)]


def choisis(p):
    """Les éléments du plan qui sont choisis"""
    return [o for o in (trouve(p.d, q[0]) for q in M.sel if q[0] != "clip") if o and o["id"][0] != "l"]


def englober():
    p = er.mesure()
    L = choisis(p)
    if not L:
        return dis("Choisis d'abord des éléments du plan, en les entourant à la souris.")
    M.sel[:] = [(p.englober(L, er.noms())["id"],)]
    fini("Enfermer dans une zone")


def ranger():
    p = er.mesure()
    L, z = choisis(p), None
    if len(L) == 1 and L[0]["id"][0] == "z":
        z, L = L[0], [k for k in p.d["cartes"] if p.zone_de(k) is L[0]]
    L = [k for k in L if k["id"][0] == "k"]
    if len(L) < 2:
        return dis("Choisis une zone, ou plusieurs éléments, puis Ranger.")
    p.ranger(L, {k["id"]: er.nom(er.cible(k["id"])) for k in L}, z)
    fini("Ranger")


def fait_compo(z, oui):
    """La zone fait une compo, ou ne sert qu'à ranger"""
    if not oui:
        edit_film.efface(z)
        t = er.groupe()
        t.pop("p_" + z["id"], None)
    z["compo"] = int(oui)
    fini("Zone")


def retirer(referme=False):
    """Retire ce qui est choisi. Un montage quitte le plan, sa compo reste dans le projet ; referme : la suite vient boucher le trou"""
    if not M.sel:
        return
    p, par = er.mesure(), {}
    for i, c in M.clips_choisis():
        if edit_film.POSE in c.k:
            dis("Ce montage est posé par les flèches : retire sa flèche dans le plan.")
            continue
        if ec.nom_piste(c.son, c.piste) in ec.verrous(M.scene_de(i)):
            dis("Cette piste est verrouillée.")
            continue
        par.setdefault(i, []).append(c.k.name)
    for i, L in par.items():
        s = M.montre(bpy.context, i)
        with edit_fondu.geste(bpy.context, s):
            C = [ec.lis(s).clip(n) for n in L]
            ec.ote(bpy.context, s, C)
            if referme:
                for c in sorted(C, key=lambda c: -c.a):
                    edit_rogne.decale(s, c.b, c.a - c.b - 1)
    for q in list(M.sel):
        o = trouve(p.d, q[0]) if q[0] != "clip" else None
        if o:
            if q[0][0] == "z":
                edit_film.efface(o)
            p.retire(q[0])
    M.sel.clear()
    fini("Retirer")
