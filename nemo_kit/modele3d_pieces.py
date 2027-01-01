"""Les pièces d'un modèle 3D importé, pour le moteur 3D de l'aperçu : ses maillages, leur place à chaque image, les os qui les plient. Et les calques à plat, qui peuvent lui faire de l'ombre.
Le magasin garde d'une série d'images à l'autre ce que la carte graphique a déjà."""
import numpy as np
import bpy
from . import modele3d_mailles as mailles, modele3d_matieres as matieres, refus_2d as refus


class Magasin:
    """Ce que tient le moteur 3D : formes, images, matières, ambiance. version change dès que l'une d'elles change"""

    def __init__(self):
        self.version, self._n = 0, 0
        self.formes, self.images, self.matieres, self._ciel = {}, {}, {}, None

    def numero(self):
        self._n += 1
        return self._n

    def forme(self, m3, cle, fais):
        """La forme rangée sous cette clé → (Forme, [(rang de matière, son numéro)])"""
        if cle not in self.formes:
            f = fais()
            self.formes[cle] = f, [(k, self.numero()) for k, _t in f.morceaux]
            self.envoie(m3, cle)
        return self.formes[cle]

    def envoie(self, m3, cle):
        """Chaque matière a ses triangles, et ne reçoit que leurs points"""
        f, L = self.formes[cle]
        for (_k, t), (_r, n) in zip(f.morceaux, L):
            pris, t2 = np.unique(t, return_inverse=True) if len(f.morceaux) > 1 else (slice(None), t)
            m3.maille(n, f.points[pris], t2.reshape(-1, 3))
        self.version += 1

    def jette(self, m3, cle):
        q = self.formes.pop(cle, None)
        for _k, n in q[1] if q else ():
            m3.oublie(n)

    def menage(self, m3):
        """Entre deux séries d'images, un calque ou une forme vivante a pu changer sans qu'on le voie"""
        for k in [k for k in self.formes if k[0] in ("calque", "vif")]:
            self.jette(m3, k)

    def matiere(self, m3, cle, lue):
        """cle : à qui elle est ; lue : par matieres.lis"""
        x, sources = lue
        n, avant = self.matieres.get(cle) or (self.numero(), None)
        I = [self.image(m3, s.image) if s else 0 for s in sources]
        ici = x.tobytes(), tuple(I)
        if ici != avant:
            m3.matiere(n, x, I)
            self.matieres[cle] = n, ici
            self.version += 1
        return n

    def image(self, m3, i):
        cle = matieres.signe(i)
        if cle not in self.images:
            for k in [k for k in self.images if k[0] == cle[0]]:
                m3.oublie(self.images.pop(k))
            n = self.images[cle] = self.numero()
            m3.image(n, matieres.octets(i), matieres.vraie(i))
        return self.images[cle]

    def ciel(self, m3, ambiance, seuil):
        """Le soleil de cette ambiance ; l'image ne repart que si elle change"""
        cle = ambiance.signe(), seuil
        if self._ciel is None or self._ciel[0] != cle:
            self._ciel = cle, m3.ciel(ambiance.pixels(), seuil)
            self.version += 1
        return self._ciel[1]


class Piece:
    """Un maillage du modèle"""

    def __init__(self, o, modele):
        self.o, self.modele = o, modele
        m = mailles.squelette(o)
        self.os, self.plie = m, None
        self.cle = ("os" if m else "nu", o.session_uid if m else o.data.session_uid, len(o.data.vertices), len(o.data.loops))
        self.vivante = not m and (any(x.show_viewport for x in o.modifiers) or o.data.shape_keys is not None or bool(refus.courbes(o.data)))
        if self.vivante:
            self.cle = "vif", o.session_uid
        self.poids = mailles.poids(o, m.object) if m else None
        if m and self.poids is None:
            self.os, self.vivante, self.cle = None, True, ("vif", o.session_uid)

    def endort(self):
        """Blender n'a plus à plier ce maillage : ses os suffisent"""
        if self.os:
            self.os.show_viewport = False

    def reveille(self):
        if self.os:
            self.o.modifiers[self.os.name].show_viewport = True

    def forme(self, dg, m3, magasin, sale):
        e = self.o.evaluated_get(dg)
        if self.vivante and self.cle in magasin.formes and sale:
            f = magasin.formes[self.cle][0]
            if f.bouge(e.data):
                magasin.envoie(m3, self.cle)
            else:
                magasin.jette(m3, self.cle)
        return magasin.forme(m3, self.cle, lambda: mailles.Forme(e.data if self.vivante else self.o.data, self.poids))

    def pose(self, dg, f):
        """→ (sa place dans le modèle, ses os ou None, sa boîte dans ce repère)"""
        M = np.array(self.o.evaluated_get(dg).matrix_world)
        if not self.os:
            return M, None, f.boite
        arm = self.os.object.evaluated_get(dg)
        A = np.array(arm.matrix_world)
        if self.plie is None:
            self.plie = mailles.Plie(self.os.object, f.points)
        os_, b = self.plie.pose(arm, np.linalg.inv(A) @ M)
        return A, os_, b


class Modele:
    """Un calque qui montre un modèle 3D"""

    def __init__(self, o, scene, magasin):
        k = refus.kit("modele3d_copie")
        self.calque, self.magasin, self.sale = o, magasin, set()
        c = self.dossier = k.dossier(o)
        if c is None or c.library or len(c.children) or any(c.instance_offset):
            refus.non("le dossier du modèle a été changé", o)
        self.place = self._place(k.noeuds(o))
        self.pieces = []
        for q in c.objects:
            seule = q.instance_type == "NONE" and not len(q.particle_systems)
            if seule and q.type in {"EMPTY", "ARMATURE"}:       # cachés ou non, ils ne se voient pas
                continue
            if not seule or q.hide_render != q.hide_viewport or {"hide_render", "hide_viewport"} & refus.courbes(q):
                refus.non("une pièce qui apparaît, disparaît ou se répète", o)
            if q.hide_viewport:
                continue
            if q.type != "MESH":
                refus.non(f"une pièce de sorte {q.type}", o)
            if len(q.data.polygons) or q.modifiers:
                self.pieces.append(Piece(q, self))
        for p in self.pieces:
            p.endort()
        scene.collection.children.link(c)
        self.rangs = self._slots()
        self.vives = None

    @staticmethod
    def _place(g):
        """Ce que font les nœuds du calque : réunir le dossier, puis le mettre debout et à la bonne taille"""
        L = sorted(n.type for n in g.nodes if n.type not in {"FRAME", "REROUTE", "GROUP_INPUT"})
        n = g.nodes.get("Place")
        if L != ["COLLECTION_INFO", "GROUP_OUTPUT", "REALIZE_INSTANCES", "TRANSFORM_GEOMETRY"] or n is None or any(n.inputs[k].is_linked for k in ("Translation", "Rotation", "Scale")) or refus.courbes(g):
            refus.non("les nœuds du modèle ont été changés")
        from mathutils import Matrix
        return np.array(Matrix.LocRotScale(*(n.inputs[k].default_value for k in ("Translation", "Rotation", "Scale"))))

    def _slots(self):
        """{matière du fichier: le rang de celle du calque qui passe devant elle}"""
        return {m: i for i, m in reversed(list(enumerate(self.calque.data.materials)))}

    def regle(self, m3):
        """Ses matières du moment → l'opacité du calque"""
        L, a = matieres.du_calque(self.calque)
        if self.vives is None or any(self.vives):
            self.numeros = [self.magasin.matiere(m3, (self.calque.session_uid, i), matieres.lis(m, self.calque)) for i, m in enumerate(L)]
            self.vives = [matieres.vive(m) for m in L]
        return a

    def objets(self, dg, m3):
        """→ [(forme, matière, place dans la compo, os, boîte dans la compo, rang de la matière dans le calque)]"""
        C, out = np.array(self.calque.matrix_world) @ self.place, []
        for p in self.pieces:
            f, L = p.forme(dg, m3, self.magasin, p.o in self.sale)
            M, os_, b = p.pose(dg, f)
            M = C @ M
            b = b @ M[:3, :3].T + M[:3, 3]
            siennes = p.o.evaluated_get(dg).material_slots
            for k, n in L:
                m = siennes[min(k, len(siennes) - 1)].material if len(siennes) else None
                i = self.rangs.get(m and m.original)
                if i is None:
                    refus.non("une matière que le calque ne connaît pas", self.calque)
                out.append((n, self.numeros[i], M, os_, b, i))
        self.sale.clear()
        return out

    def ferme(self):
        for p in self.pieces:
            p.reveille()


class Ecrans:
    """Les calques à plat, tels que les lampes les voient : un modèle peut être dans leur ombre"""

    def __init__(self, compo, magasin):
        self.compo, self.magasin = compo, magasin
        self.calques = [o for o in compo.calques_kit if o.visible_shadow]

    def objets(self, m3):
        """→ [(forme, matière, place, opacité, boîte)]"""
        dg, out = bpy.context.view_layer.depsgraph, []
        for o in self.calques:
            if o.hide_render:
                continue
            cle = "calque", o.session_uid
            if o in self.compo._vivants:
                self.magasin.jette(m3, cle)
            e = o.evaluated_get(dg)
            try:
                me = e.to_mesh()
                vide = not len(me.loops)                # un texte que seuls ses effets remplissent, et que le moteur 2D remplit lui-même
                M2 = self.compo.formes_de(o) if vide else ()
                if vide and not M2:
                    continue
                f, L = self.magasin.forme(m3, cle, lambda: mailles.Rempli(M2, self.compo.niveau(o)) if vide else mailles.Forme(me))
            finally:
                e.to_mesh_clear()
            M = np.array(o.matrix_world)
            for k, n in L:
                m = o.material_slots[min(k, len(o.material_slots) - 1)].material if o.material_slots else None
                out.append((n, self.magasin.matiere(m3, (o.session_uid, k), matieres.silhouette(m, o)), M, 1.0, f.boite @ M[:3, :3].T + M[:3, 3]))
        return out
