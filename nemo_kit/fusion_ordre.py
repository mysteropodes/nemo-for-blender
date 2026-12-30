"""Les modes de fusion d'After : qui est fondu, et dans quel ordre. La vue et le rendu lisent la même pile ; le principe est dit dans fusion.py"""
import bpy
from . import dossiers_lus as folders, fx_table_090, index
from .fx_pile import stack as effects
from .film_marques import FILM, SHEET, shots
from . import decor_marques as decor
from .reperes import SHOT

PLAN = "ak_ecran_plan"                                  # sur la matière de l'écran : elle lit l'image sur lui, et non dans la fenêtre
KEY, SCREEN, NAME, TEMP, VIEW, ASIDE, TURN, PACKED = "ak_fusion", "ak_ecran", "Nemo Kit – fusion", "Nemo Kit – tranche ", "ak_vue", "ak_effets", "ak_tour", "ak_montage"
E, UNDER, FAR = .0045, .0065, 1e4                       # demi-épaisseur d'un calque dans la pile (pas de .01) ; l'ombre d'un dossier est à .005 sous lui
BLOC, EXACT, OPA = "ak_bloc", "ak_exact", "ak_opacite"  # sur le contrôle d'un dossier ou d'une compo posée : composé d'un bloc ; sur la compo : 1 pendant qu'une tranche se dessine
GARDE = "ak_garde"                                      # sur la matière ou le dossier : il garde la transparence de ce qui est dessous. Son mode se lit alors suivi d'un « + »
GROUPED = {"blur", "dblur", "mosaic", "sharp", "aberration", "croise", "craie", "pluie"} | fx_table_090.ENTIERS                   # effets qu'un bloc reçoit sur son image entière
MUTE = {"CAMERA", "LIGHT", "ARMATURE", "LATTICE", "SPEAKER", "LIGHT_PROBE"}


# ---------------------------------------------------------------- qui est fondu, et dans quel ordre
def wanted(scene):
    return any(KEY in m for m in bpy.data.materials) or any(KEY in c for c in bpy.data.collections) or bool(cuts(scene)) or bool(blocks(scene))


def solid(x):
    """Le contrôle d'un dossier ou d'une compo posée à composer d'un bloc, None pour le reste"""
    k = x.get("ak_ctl") if isinstance(x, bpy.types.Collection) else None
    return k if isinstance(k, bpy.types.Object) and k.get(BLOC) else None


def fades(k):
    """L'opacité de ce bloc compte-t-elle ? Elle n'est pas à 100, ou elle bouge"""
    if OPA not in k:
        return False
    ad, p = k.animation_data, f'["{OPA}"]'
    return k[OPA] < 99.999 or ad is not None and (any(d.data_path == p for d in ad.drivers) or ad.action is not None and any(c.data_path == p for l in ad.action.layers for s in l.strips for b in s.channelbags for c in b.fcurves))


def kinds(o):
    """Les effets à passer sur l'image : tous ceux d'un calque d'effets, ceux d'un bloc qui mélangent les pixels voisins"""
    if FILM in o:
        return [s for s in effects(o) if s[2] and s[1] in GROUPED | {"shadow", "glow"}]
    return [s for s in effects(o) if s[2] and ("ak_adjust" in o or LIVE and (s[1] in GROUPED or not s[1]))]


def blocks(scene):
    """Les blocs qui ont quelque chose à faire de leur image entière. Un bloc porte aussi l'opacité des dossiers ordinaires où il est rangé"""
    out = []

    def walk(c, up):
        for q in c.children:
            k, x = solid(q), q.get("ak_ctl")
            L = [x, *up] if x else up
            if k and (kinds(k) or any(map(fades, L))):
                out.append(k)
            if x is None or FILM not in x:              # une compo filmée se compose chez elle
                walk(q, [] if k else L)
    walk(scene.collection, [])
    return out


def cuts(scene):
    """Les calques d'effets qui coupent la pile : ceux qui ont un calque au-dessus d'eux ou qui sont dans un dossier. Les autres restent dans le compositeur de la compo (fx_comp.py)"""
    if not any("ak_adjust" in o for o in scene.objects if o is not None):
        return []
    out, above = [], index.moving(scene)               # l'ordre change en route : tout peut passer dessus un jour

    def walk(nodes, inside):
        nonlocal above
        for n in nodes:
            if n[0] == "COLL" and FILM in (n[1].get("ak_ctl") or ()):
                above = True
            elif n[0] == "COLL":
                walk(n[2], True)
            elif "ak_adjust" in n[1]:
                if (inside or above) and any(s[2] for s in effects(n[1])):
                    out.append(n[1])
            elif n[1].type not in MUTE and (n[1].type != "EMPTY" or n[1].instance_type == "COLLECTION"):
                above = True
    walk(folders.tree(scene), SHOT in scene)            # une compo filmée n'a plus son compositeur : tous passent par ici
    return out


def special(x, essai=None):
    """Le mode de fusion d'un calque ou d'un dossier, None s'il est normal. essai : {matière ou dossier, par son numéro : mode à montrer à la place du sien}"""
    for m in (x,) if isinstance(x, bpy.types.Collection) else (s.material for s in x.material_slots):
        if essai and m and m.session_uid in essai:
            if essai[m.session_uid] != "NORMAL" or GARDE in m:
                return essai[m.session_uid] + "+" * (GARDE in m)
            continue
        if m and KEY in m and (m.ak_mode != "NORMAL" or GARDE in m):
            return m.ak_mode + "+" * (GARDE in m)
    return None


_eye = [None]                                           # pendant le montage d'une compo filmée : ses positions, que Blender ne recopie pas dans le projet


def world(o):
    """Où est le calque. Masqué, Blender ne recalcule pas sa matrice : un calque qui commence plus tard garderait la hauteur qu'il avait en se masquant"""
    if not o.hide_viewport or o.constraints or o.parent_type != "OBJECT":
        return o.evaluated_get(_eye[0]).matrix_world if _eye[0] else o.matrix_world
    return world(o.parent) @ o.matrix_parent_inverse @ o.matrix_basis if o.parent else o.matrix_basis


def level(o):
    """Sa hauteur dans la pile. Un bloc penché reste une seule image : ses calques gardent leur rang au-dessus de lui, au lieu de passer derrière ceux d'à côté"""
    if decor.est(o):
        return decor.FOND                               # une scène 3D : dans toutes les tranches, chacune en coupe un morceau en profondeur
    m, k, q = world(o), None, o.parent
    while q is not None:
        k, q = q if q.get(BLOC) else k, q.parent
    b = world(k) if k is not None else m
    if k is None or abs(b[2][0]) + abs(b[2][1]) < 1e-5:
        return m.translation.z
    return b.translation.z + (b.inverted_safe() @ m).translation.z


def drawn(scene, on):
    """Objets qui se dessinent"""
    away = shots(scene)                                 # le contenu d'une compo filmée : c'est sa feuille qui se dessine
    return [o for o in scene.objects if o is not None and o not in away and o.type not in MUTE and SCREEN not in o and "ak_adjust" not in o and on(o)]


def program(scene, objs, way=1, open_top=False, essai=None):
    """La pile, du bas vers le haut ; open_top : une dernière tranche, même vide, pour un calque ajouté plus tard au-dessus de tout : (bas, haut, mode ou None). "(" ouvre un dossier composé d'un bloc, (")", mode) le referme, après ("dim", contrôles) s'il a une opacité à lui. ("fx", calque, sur le fond aussi) : ses effets, sur ce qui est dessous"""
    z = {o: level(o) * way for o in objs}
    every, fx, partout = sorted(z.values()), cuts(scene), decor.du(scene) in z       # partout : les objets d'une scène 3D peuvent être entre deux calques, ou devant tous

    def walk(nodes, up=()):                             # up : les dossiers ordinaires autour, dont le prochain bloc prend l'opacité
        out, seen, at = [], [], []                      # at : pour chaque nœud, les hauteurs de ce qui s'y dessine
        for n in nodes:
            own = []
            if n[0] == "OBJ" and n[1] in z:
                h, m = z[n[1]], special(n[1], essai)
                own = [h]
                if m:
                    out.append((h - E, h + E, m, None, None))
            elif n[0] == "COLL":
                m, k, x = special(n[1], essai), solid(n[1]), n[1].get("ak_ctl")
                L = (x, *up) if x else up
                p = x.get(SHEET) if x and FILM in x else None
                kids, own = ([], []) if x and FILM in x and p not in z else ([(z[p] - E, z[p] + E, ("film", x), None, None)], [z[p]]) if p in z else walk(n[2], () if k else L)
                k = (k, tuple(filter(fades, L))) if k and (kinds(k) or any(map(fades, L))) else None
                box = m or k or any(q[2] in fx for q in kids if not q[3]) or solid(n[1]) and kids         # un calque d'effets n'agit que dans son dossier ; les modes d'un bloc restent chez lui
                out += [(min(own) - UNDER, max(own) + E, m, kids, k)] if box and own else [] if box else kids
            at.append(own)
            seen += own
        for i, n in enumerate(nodes):                   # un calque d'effets n'a pas de hauteur à lui : juste au-dessus de son voisin du dessous, sinon juste sous celui du dessus
            if n[1] in fx:
                low, up = next((q for q in at[i + 1:] if q and q != [decor.FOND * way]), None), next((q for q in at[:i][::-1] if q), None)
                h = max(v * way for v in low) + .005 if low else min(v * way for v in up) - .0049 if up else 0
                h = (h + (len(nodes) - i) * 1e-6) * way
                out.append((h, h, n[1], None, None))
        return sorted(out, key=lambda q: q[:2]), seen

    def lay(items, lo, hi, root=False):
        out, at = [], lo

        def fill(b, force=False):
            if force or partout and at < b or any(at <= h < b for h in every):
                out.append((at, b, None))
        for a, b, m, kids, k in items:
            a = max(a, at)
            fill(a, root and m in fx)                   # même sans rien dessous, le fond de la compo prend les effets
            last = [("fx", k[0], False)] * bool(kinds(k[0])) + [("dim", k[1])] * bool(k[1]) if k else []
            out.extend(["(", *lay(kids, a, b), *last, (")", m)] if kids or k else [("fx", m, root)] if m in fx else [(a, b, m)])
            at = b
        fill(hi, root and open_top)
        return out
    items = walk(index.arranged(scene))[0]
    return lay(items, -FAR, FAR, True) if items else []


def straight(m):
    """La caméra regarde-t-elle la compo bien en face ? 1 devant, -1 derrière, 0 de biais"""
    return round(m[2][2]) if abs(m[2][2]) > 1 - 1e-9 else 0


def flat(objs):
    return all(abs(world(o)[2][0]) + abs(world(o)[2][1]) < 1e-5 for o in objs)


def tranchable(prog, objs, way):
    """Peut-on couper la pile par des plans ? Il faut des calques bien à plat. Avec une scène 3D, seuls comptent ceux qu'une tranche prend à part : les autres se coupent avec elle"""
    L = [o for o in objs if not decor.est(o)]
    if len(L) == len(objs):
        return flat(objs)
    parts = [q[:2] for q in prog if q != "(" and len(q) == 3 and q[0] != "fx" and q[2]]
    return flat([o for o in L if any(a <= level(o) * way < b for a, b in parts)])


def plain(scene):
    """Le fond de la compo est une couleur : comme dans After, les calques ne se fondent pas avec elle"""
    return scene.world is None or bool(scene.world.get("ak_fond")) and "ak_ambiance_vue" not in scene.world      # une image d'ambiance qu'on montre (ambiance.py)


LIVE = bpy.app.version >= (5, 3)                        # en 5.2, changer un réglage dans la copie de travail de la scène (_slice) fait tomber Blender au calcul suivant : la vue reste en Normal, le rendu est juste
