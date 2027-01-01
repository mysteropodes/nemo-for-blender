"""Travailler à plusieurs : mettre des calques dans un colis, et les sortir d'un colis reçu pour qu'ils prennent la place des leurs ici.
Un colis est un petit fichier .blend écrit et lu par Blender lui-même : clés, effets, matières et dessins voyagent sans rien perdre."""
import json
import os
import zlib
import bpy
from . import comp_copie, comp_empreinte, comp_layer, decor, decor_marques, dossier, dossiers_lus, expose_habit, folders, garde_dessous, matieres_copie, partage_adresses, partage_bac_sur, partage_empreinte as E, partage_sur, precomp
from .comp import drop_scene, get_background, set_background
from .comp_cadre import ensure_frame
from .comp_lien import links, mine, scan
from .comp_lu import COMP, CROP, FRAME, KNOWN, LINKS, NAMED, PLAN, SEEN, comp_of, uses
from .empile import sync_stack
from .film_marques import SHEET
from .reperes import T, backstage
from .rive_options import CLE



# ---------------------------------------------------------------- les octets
def serre(chemin):
    with open(chemin, "rb") as f:
        return zlib.compress(f.read(), 1)


def desserre(b, chemin, gros):
    """Écrit sur le disque un fichier reçu, après l'avoir vérifié"""
    z = zlib.decompressobj()
    try:
        q = bytearray(z.decompress(b, gros))
    except zlib.error as e:
        raise partage_sur.Refuse("fichier abîmé") from e
    if z.unconsumed_tail or not z.eof:
        raise partage_sur.TropGros("fichier trop gros")
    with open(chemin, "wb") as f:
        f.write(partage_sur.octets(q))


def emballe(blocs, chemin, gros):
    """blocs : calques, ou une compo entière. gros : octets au plus"""
    bpy.data.libraries.write(chemin, set(blocs), path_remap="NONE", fake_user=False, compress=False)
    try:
        if os.path.getsize(chemin) > gros:
            raise partage_sur.TropGros("calques trop gros")
        partage_adresses.efface(chemin, os.path.dirname(chemin))
        return serre(chemin)
    finally:
        os.remove(chemin)


# ---------------------------------------------------------------- les pendants d'ici
def locaux():
    """{numéro: calque d'ici}, toutes compos comprises"""
    return {o[E.PART]: o for s in bpy.data.scenes if not backstage(s) for o in s.objects if o is not None and E.PART in o and not E.reflet(o)}


def compos():
    return {s[E.PART]: s for s in bpy.data.scenes if E.PART in s and not backstage(s)}


def _chemin(x):
    """Deux fichiers du même nom, dans deux dossiers, ne sont pas le même"""
    return os.path.normpath(bpy.path.abspath(x.filepath)) if getattr(x, "filepath", "") and not getattr(x, "packed_file", None) else ""


class Arrivage:
    """Un colis ouvert à côté du projet, le temps d'y prendre ce qui a changé"""

    def __init__(self, chemin, medias, scenes=False):
        self.eus = {k: set(getattr(bpy.data, k)) for k in partage_sur.SORTES if hasattr(bpy.data, k)}
        self.libs = set(bpy.data.libraries)
        self.ici, self.sc = locaux(), compos()          # avant l'arrivée : ce que le colis apporte porte les mêmes numéros
        try:
            with partage_sur.muet(), bpy.data.libraries.load(chemin) as (la, ici):
                if scenes:
                    ici.scenes = list(la.scenes)
                else:
                    ici.objects = list(la.objects)
            L = self.neufs()
            medias.pose(L)
            self.refuses = partage_sur.nettoie(L, medias)
            partage_bac_sur.desarme(L)
        except Exception as e:                          # à moitié nettoyé, rien n'en reste
            self.jette()
            raise partage_sur.Refuse("colis refusé") from e

    def jette(self):
        for s in self.neufs("scenes"):
            drop_scene(s)
        bpy.data.batch_remove([x for x in self.neufs() if not isinstance(x, (bpy.types.Key, bpy.types.Scene))])
        for q in [q for q in bpy.data.libraries if q not in self.libs]:
            bpy.data.libraries.remove(q)

    def neufs(self, sorte=None):
        return [x for k in ([sorte] if sorte else self.eus) for x in getattr(bpy.data, k) if x not in self.eus[k]]

    def accorde(self, garde, gardees=()):
        """Tout ce que le colis cite et qui existe déjà ici est remplacé par ce qui est ici. garde : les calques neufs à prendre ; gardees : les compos neuves"""
        ici, sc, paires = self.ici, self.sc, {}
        for o in self.neufs("objects"):
            u = o.get(E.PART)
            if o not in garde and not (set(o.users_scene) & set(gardees)):
                if E.reflet(o):
                    q = self._jumeau(o)
                else:
                    q = ici.get(u) or self._jumeau(o)
                if q is not None:
                    paires[o] = q
        for s in self.neufs("scenes"):
            q = sc.get(s.get(E.PART))
            if s not in gardees and q is not None:
                paires[s] = q
        par_ctl = {k[E.PART]: c for c in bpy.data.collections if c in self.eus["collections"] and (k := dossier.ctl(c)) is not None and E.PART in k and not E.reflet(k)}
        for c in self.neufs("collections"):
            k = dossier.ctl(c)
            q = par_ctl.get(k.get(E.PART)) if k is not None else None
            if q is not None and not any(c in list(s.collection.children_recursive) for s in gardees):
                paires[c] = q
        for a, b in paires.items():
            a.user_remap(b)
        self._pareils()

    def _jumeau(self, o):
        """Un objet de travail, sans numéro : celui d'ici qui porte son nom et fait la même chose"""
        q = bpy.data.objects.get(E.nom(o))
        L = [q] if q in self.eus["objects"] else []
        L += [x for x in self.eus["objects"] if E.nom(x) == E.nom(o) and x is not q] if not L else []
        return next((x for x in L if x.type == o.type), None)

    def _pareils(self):
        """Dessins, matières, images : s'il y en a déjà un pareil ici, on garde celui d'ici. Du plus simple au plus composé"""
        for k in ("images", "sounds", "fonts", "texts", "node_groups", "materials", "actions", "meshes", "curves", "grease_pencils", "worlds", "cameras", "lights", "linestyles"):
            noms, qui = {}, lambda x: k in E.BLOCS and x.get(E.PART_BLOC) or E.nom(x)      # deux rectangles neufs se ressemblent : partagés ici, en changer un changerait l'autre
            for x in self.eus[k]:
                noms.setdefault(qui(x), []).append(x)
            for x in self.neufs(k):
                L = noms.get(qui(x))
                if L:
                    h = E.lu(x)
                    q = next((y for y in L if y.bl_rna == x.bl_rna and E.lu(y) == h and _chemin(y) == _chemin(x)), None)
                    if q is not None:
                        x.user_remap(q)

    def ferme(self, gardees=()):
        """Retire tout ce qui n'a pas servi"""
        for s in [s for s in self.neufs("scenes") if s not in gardees]:
            objs = [o for o in s.objects if o not in self.eus["objects"] and len(o.users_scene) == 1]
            drop_scene(s)
            bpy.data.batch_remove(objs)
        for _ in range(12):
            vieux = [x for x in self.neufs() if not isinstance(x, (bpy.types.Key, bpy.types.Scene)) and (x.users - x.use_fake_user <= 0 or isinstance(x, bpy.types.Object) and not x.users_scene and not self._sert(x))]
            if not vieux:
                break
            bpy.data.batch_remove(vieux)
        for q in [q for q in bpy.data.libraries if q not in self.libs]:
            bpy.data.libraries.remove(q)                # le souvenir du fichier d'arrivée

    @staticmethod
    def _sert(o):
        return any(not isinstance(u, bpy.types.Collection) and u != o for u in bpy.data.user_map(subset=[o])[o])


# ---------------------------------------------------------------- poser dans une compo
def libre(nom, u=None):
    """Ce nom peut aller à un calque : personne ne le porte, sauf un reflet, un objet jeté ou le calque u lui-même"""
    q = bpy.data.objects.get(nom)
    return q is None or E.reflet(q) or not q.users_scene or u is not None and q.get(E.PART) == u


def _numerote(n, u, nom):
    n[E.PART] = u
    if n.name != nom:
        n.rename(nom, mode="ALWAYS" if libre(nom, u) else "NEVER")


def _a_lui(n):
    """La version d'un autre, posée à côté : changer l'une ne change pas l'autre"""
    if n.data is not None and n.data.users > 1:
        n.data = n.data.copy()
    ad = n.animation_data
    if ad is not None and ad.action is not None and ad.action.users > 1:
        q, ad.action = ad.action_slot, ad.action.copy()
        if q is not None:
            ad.action_slot = next((s for s in ad.action.slots if s.identifier == q.identifier), None)
    for m in n.material_slots:
        if m.material is not None and m.material.users > 1 and "ak_interne" not in m.material:
            avant, m.material = m.material, m.material.copy()
            matieres_copie.suit(n, {avant: m.material})


def _source(vieux, n):
    """Le fichier Rive d'un calque ne voyage pas : chacun garde le chemin du sien"""
    a, b = (json.loads(o[CLE]) if CLE in o else None for o in (vieux, n))
    if a and b and a.get("id") == b.get("id"):
        n[CLE] = json.dumps({**b, "src": a.get("src", "")}, ensure_ascii=False)


def pose(s, chemin, medias, noms, arbre=None, retire=(), autres=None):
    """Range dans la compo s les calques d'un colis. noms : {numéro: nom} de ceux à prendre ; arbre : le rangement voulu ; retire : numéros à effacer ;
    autres : {numéro: (numéro, nom)} pour ceux qui viennent en plus au lieu de remplacer → numéros posés"""
    autres, poses, choisis, anciens = autres or {}, {}, [], E.suivis(s)
    a = Arrivage(chemin, medias) if chemin else None
    if a:
        neufs = {o[E.PART]: o for o in a.neufs("objects") if o.get(E.PART) in noms and not E.reflet(o)}
        a.accorde(set(neufs.values()))
        for u, n in neufs.items():
            v, nom = autres.get(u, (u, noms[u]))
            if u in autres:
                _a_lui(n)
            vieux = anciens.get(v)
            if vieux is not None:
                _source(vieux, n)
            cadre = n.get(FRAME) if COMP in n else None
            poses[v] = n, cadre.matrix_parent_inverse.copy() if cadre is not None else None
            for k in (*LINKS, SHEET, FRAME, CROP, dossier.BACK, PLAN, KNOWN, "ak_sid", "ak_verrou", decor_marques.MARQUE):
                if k in n:
                    del n[k]
            for c in list(n.users_collection):
                c.objects.unlink(n)
            if vieux is not None:
                choisis.append((n, *comp_copie._swap(vieux, n)))
            else:
                s.collection.objects.link(n)
                n.hide_select = False
            _numerote(n, v, nom)
            if not dossier.is_ctl(n):
                n["ak_fxs"] = "?"                       # à refaire : les dossiers d'ici
    if arbre is not None or retire or autres:
        range_(s, arbre, set(retire), {v: u for u, (v, _n) in autres.items()})
    if a:
        a.ferme()
        medias.polices()
    apres(s, poses, choisis)
    return set(poses)


def apres(s, poses, choisis=()):
    """Les calculs du kit après un changement : piles, dossiers, compos posées, visibilité"""
    dirs = {dossier.ctl(c): c for c in s.collection.children_recursive}
    for n, repere in poses.values():
        if COMP in n:
            f = ensure_frame(s, n, dirs.get(n))
            if repere is not None:
                f.matrix_parent_inverse = repere
            s[comp_layer.HERE] = 1
    for vl in s.view_layers:
        vl.update()
    precomp.redo(s, {n: n for n, _r in poses.values()})
    sync_stack(s)
    for n, was, act in choisis:
        for _s, vl in was:
            if n.name in vl.objects:
                n.select_set(True, view_layer=vl)
        for vl in act:
            if n.name in vl.objects:
                vl.objects.active = n
    for q in {s, bpy.context.scene}:
        comp_layer.settle(q)
    T().refresh_visibility(s)
    T().redraw()


# ---------------------------------------------------------------- le rangement
def feuille(s):
    """Le rangement d'une compo, prêt à partir : [numéro], ou [numéro, nom, réglages, contenu] pour un dossier"""
    def walk(ns):
        out = []
        for n in ns:
            if n[0] == "OBJ":
                if E.PART in n[1] and not E.reflet(n[1]):
                    out.append([n[1][E.PART]])
                continue
            c, k = n[1], dossier.ctl(n[1])
            if k is not None and E.PART in k:
                out.append([k[E.PART], c.name, [c.ak_hide, c.ak_guide, c.ak_mode, c.color_tag, [round(v, 5) for v in c.ak_teinte], c.ak_teinte_choisie, garde_dessous.on(c)], [] if COMP in k else walk(n[2])])
        return out
    return walk(dossiers_lus.tree(s))


def _tous(arbre, out=None):
    out = set() if out is None else out
    for n in arbre:
        out.add(n[0])
        if len(n) > 3:
            _tous(n[3], out)
    return out


def _dossier(s, ctl, nom, r):
    """Le dossier de ce contrôle, fait s'il manque, avec ses réglages"""
    c = next((c for c in s.collection.children_recursive if dossier.ctl(c) == ctl), None)
    if c is None:
        c = bpy.data.collections.new(nom)
        c["ak_dossier"], c[dossier.KEY], c.ak_ouvert = 1, ctl, False
        s.collection.children.link(c)
    if c.name != nom:
        q = bpy.data.collections.get(nom)               # celui qui le porte dans cette compo reçoit le sien aussi ; un dossier jeté le laisse
        if q is None or q in list(s.collection.children_recursive) or not any(q in list(k.collection.children_recursive) for k in bpy.data.scenes):
            c.rename(nom, mode="ALWAYS")
    for p, v in zip(("ak_hide", "ak_guide", "ak_mode", "color_tag", "ak_teinte", "ak_teinte_choisie"), r):
        w = getattr(c, p)
        if (list(w) if p == "ak_teinte" else w) != v:
            setattr(c, p, v)
    if len(r) > 6 and r[6] != garde_dessous.on(c):      # une version d'avant ne l'envoie pas
        garde_dessous.change(c, r[6])
    return c


def range_(s, arbre, retire, jumeaux=None):
    """Met la compo dans l'ordre et les dossiers demandés. Un calque d'ici que l'autre ne connaissait pas encore reste à côté de son voisin du dessus"""
    jumeaux, ici = jumeaux or {}, E.suivis(s)
    voulu = arbre if arbre is not None else feuille(s)
    dits = _tous(voulu)

    def nodes(ns):
        out = []
        for n in ns:
            o = ici.get(n[0])
            if o is None or n[0] in retire:
                out += nodes(n[3]) if len(n) > 3 else []
            elif len(n) > 3:
                c = _dossier(s, o, n[1], n[2])
                out.append(["COLL", c, dossiers_lus.branch(dossiers_lus.tree(s), c) or [] if COMP in o else nodes(n[3])])
            else:
                out.append(["OBJ", o])
        return out
    avant, but = dossiers_lus.tree(s), nodes(voulu)
    _inconnus(but, avant, dits, retire, jumeaux)

    def lie(ns, home):
        for n in ns:
            folders._relink(s, n, home)
            if n[0] == "COLL":
                k = dossier.ctl(n[1])
                folders._relink(s, ["OBJ", k], home)
                if COMP not in k:
                    lie(n[2], n[1])
    lie(but, None)
    for u in retire:
        o = ici.get(u)
        if o is None:
            continue
        c = dossier.folder(o, s) if dossier.is_ctl(o) else None
        if c is not None:
            precomp.wipe(s, c)
        else:
            bpy.data.objects.remove(o, do_unlink=True)
    dossiers_lus.commit(s, _vivants(but))


def _vivants(ns):
    """L'arbre sans ce qu'on vient d'effacer"""
    return [n if n[0] == "OBJ" else [*n[:2], _vivants(n[2])] for n in ns if _vit(n[1])]


def _vit(x):
    try:
        return bool(x.name)
    except ReferenceError:
        return False


def _inconnus(but, avant, dits, retire, jumeaux):
    """Ajoute au rangement voulu les calques d'ici qu'il ne cite pas, à leur place"""
    def place(ns, x):
        for i, n in enumerate(ns):
            if n[1] == x:
                return ns, i
            if n[0] == "COLL" and not (dossier.ctl(n[1]) and COMP in dossier.ctl(n[1])):
                r = place(n[2], x)
                if r:
                    return r
        return None

    def walk(ns, haut):
        voisin = None
        for n in ns:
            x = n[1] if n[0] == "OBJ" else dossier.ctl(n[1])
            u = x.get(E.PART) if x is not None else None
            if u not in dits and u not in retire:
                r = place(but, voisin) if voisin is not None else None
                if u in jumeaux:                        # la version de l'autre, juste au-dessus de celle qu'on garde
                    o = next((q[1] for q in _plat(avant) if q[1].get(E.PART) == jumeaux[u]), None)
                    r = place(but, o) if o is not None else None
                    r = r and (r[0], r[1] - 1)
                L, i = r or ((place(but, haut) or [None])[0][place(but, haut)[1]][2] if haut is not None and place(but, haut) else but, -1)
                L.insert(i + 1, n)
            elif n[0] == "COLL" and x is not None and COMP not in x:
                walk(n[2], n[1])
            voisin = n[1]
    walk(avant, None)


def _plat(ns):
    return [q for n in ns for q in ([n] if n[0] == "OBJ" else [n, *_plat(n[2])])]


# ---------------------------------------------------------------- une compo entière, ses réglages, des valeurs
def _scene_3d(s, a):
    """La scène 3D que montre une compo qui arrive : celle d'ici si on l'a déjà, sinon on garde la sienne"""
    d, k = s.get(decor_marques.MARQUE), decor_marques.du(s)
    if not isinstance(d, bpy.types.Scene) or k is None:
        return []
    q = next((q for q in a.eus["scenes"] if E.PART_3D in d and q.get(E.PART_3D) == d[E.PART_3D]), None)
    if q is None or decor.refus(q) is not None:
        return [d]
    s[decor_marques.MARQUE] = q
    k.pop(decor.SIGNE, None)                            # à accorder de nouveau, avec les objets d'ici
    return []


def _en_paix(s):
    """Les compos posées dans celle qui arrive montrent les calques d'ici : personne n'y a rien changé, rien ne remonte vers eux. Leurs reflets se refont d'après ici"""
    for k in uses(s):
        c = comp_of(k)
        if c is None or PLAN not in k:
            continue
        A = scan(s, k)
        for m, x in links(c, A).items():
            m[NAMED] = [(dossier.folder_any(q) if dossier.is_ctl(q) else q).name for q in (m, x)]
            m[SEEN] = ["", expose_habit.seen(m, True)]
        k[PLAN] = mine(A)


def ajoute(chemin, medias, u, noms):
    """Une compo neuve arrive"""
    a = Arrivage(chemin, medias, True)
    L = [s for s in a.neufs("scenes") if s.get(E.PART) == u]
    if L and u not in a.sc:
        garde = [L[0], *(q for q in a.neufs("scenes") if backstage(q) and q.get(E.PART) is None), *_scene_3d(L[0], a)]
        a.accorde(set(), garde)
        decor.accorder(L[0])
        a.ferme(garde)
        for v, o in E.suivis(L[0]).items():
            if v in noms:
                _numerote(o, v, noms[v])
        _en_paix(L[0])
        apres(L[0], {})
        return L[0]
    a.ferme()
    return None


def retire(s):
    """Une compo s'en va, avec ses calques"""
    objs = [o for o in s.objects if len(o.users_scene) == 1]
    reste = next((q for q in bpy.data.scenes if q != s and not backstage(q)), None)
    if reste is None:
        return False
    for w in bpy.context.window_manager.windows:
        if w.scene == s:
            w.scene = reste
    drop_scene(s)
    bpy.data.batch_remove(objs)
    T().redraw()
    return True


def valeurs(o):
    """Position, rotation, taille et réglages en nombres : ce qui peut voyager sans colis, pendant qu'on tire un calque"""
    live = comp_empreinte._alive(o)
    return {"m": {p: [round(v, 6) for v in getattr(o, p)] for p in comp_empreinte.MOVES}, "d": [round(v, 6) for v in o.delta_location[:2]], "n": {k: o[k] for k in comp_empreinte._values(o, live)}}


def ecrit(o, q):
    """Pose ces valeurs, sauf là où des clés ou un pilote commandent ici"""
    live = comp_empreinte._alive(o)
    for p in comp_empreinte.MOVES:
        on = {c.array_index for c in [*T().curves_of(o), *o.animation_data.drivers] if c.data_path == p} if p in live else ()
        b = getattr(o, p)
        for i, v in enumerate(q["m"].get(p, ())[:3]):
            if i not in on and b[i] != v:
                b[i] = float(v)
    for i, v in enumerate(q["d"][:2]):
        o.delta_location[i] = float(v)
    for k in comp_empreinte._values(o, live):
        if isinstance(q["n"].get(k), (int, float)):
            o[k] = float(q["n"][k])
    o.update_tag()


def regle(s, r):
    """Les réglages d'une compo"""
    for n, v in r["r"].items():
        if n in E.REGLAGES and getattr(s.render, n) != v:
            setattr(s.render, n, v)
    a, b = r["duree"]
    if (s.frame_start, s.frame_end) != (a, b):
        s.frame_start, s.frame_end = a, b
    if [round(c, 5) for c in get_background(s)] != r["fond"]:
        set_background(s, r["fond"])
    if s.name != r["nom"] and r["nom"] not in bpy.data.scenes:
        s.name = r["nom"]
    M = s.timeline_markers
    if sorted([m.name, m.frame] for m in M) != r["marqueurs"]:
        M.clear()
        for nom, f in r["marqueurs"][:5000]:
            M.new(nom, frame=f)
        T().redraw()

