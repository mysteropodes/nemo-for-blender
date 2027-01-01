"""Travailler à plusieurs : les ronds en haut à droite. Le sien, à sa couleur, avec l'initiale de son nom, puis ceux des personnes présentes. Un clic ouvre le panneau « À plusieurs ».
Ne charge rien du réseau : c'est le partage, une fois allumé, qui dit ici qui est là (suit)."""
import blf
import bpy
import bpy.utils.previews
import imbuf
import numpy as np
from bpy.props import IntProperty
from . import docking, remarques_ui
from .style import rgb

COTE, MONTRES = 64, 4                                   # la taille d'une image, en pixels ; combien de ronds au plus, le sien compris
SEUL = -1                                               # qui : soi-même
ATTEND = "E5484D"                                       # la pastille : quelqu'un demande à entrer
_session, _vu, _images = [None], [None], [None]


def initiale(nom):
    return next((c for c in nom.upper() if c.isalnum()), "")


def _lettre(t):
    """Combien chaque pixel du carré est couvert par cette lettre, de 0 à 1, au milieu du carré"""
    b = imbuf.new((COTE, COTE))
    blf.size(0, COTE * (.6 if len(t) == 1 else .46))
    large, haut = blf.dimensions(0, t)
    blf.color(0, 1, 1, 1, 1)
    blf.position(0, (COTE - large) / 2, (COTE - haut) / 2, 0)
    with blf.bind_imbuf(0, b):
        blf.draw_buffer(0, t)
    with b.with_buffer() as m:
        a = np.array(m)[..., 3].astype(np.float32)
    b.free()
    return a / max(1.0, float(a.max()))


def _disque(x, y, r):
    """Un rond aux bords doux"""
    v, u = np.mgrid[:COTE, :COTE] + .5
    return np.clip(r + .5 - np.hypot(u - x, v - y), 0, 1)


def pixels(teinte, t, attend=False):
    """Le rond : (COTE, COTE, 4), du bas vers le haut"""
    c, p = np.array(rgb(teinte)[:3]), np.zeros((COTE, COTE, 4), np.float32)
    encre = 1.0 if c @ (.299, .587, .114) < .72 else .08            # une lettre sombre sur une couleur claire
    k = _lettre(t)[..., None] if t else 0
    p[..., :3], p[..., 3] = c * (1 - k) + encre * k, _disque(COTE / 2, COTE / 2, COTE / 2 - 1)
    if attend:
        x, r = COTE * .8, COTE * .19
        p[..., 3] *= 1 - _disque(x, x, r + 4)
        q = _disque(x, x, r)
        p[q > 0, :3] = rgb(ATTEND)[:3]
        p[..., 3] = np.maximum(p[..., 3], q)
    p[..., :3] *= p[..., 3:]                            # Blender attend des couleurs déjà multipliées par leur transparence : sinon le rond sort carré
    return p


def image(teinte, t, attend=False):
    """Le numéro de l'image à donner à un bouton ; 0 si elle n'a pas pu se faire"""
    if _images[0] is None:
        return 0
    k = f"{teinte} {t} {attend}"
    try:
        if k not in _images[0]:
            p = pixels(teinte, t, attend).ravel()
            q = _images[0].new(k)
            q.icon_size = q.image_size = COTE, COTE
            q.icon_pixels_float = q.image_pixels_float = p
        return _images[0][k].icon_id
    except (RuntimeError, ValueError, TypeError, AttributeError):
        return 0


def personnes():
    """[(numéro, nom, couleur)], soi-même en premier"""
    s, moi = _session[0], remarques_ui.prefs()
    if s is None or s.moi not in s.gens:
        return [(SEUL, moi.partage_nom.strip() if moi else "", remarques_ui.MOI["teinte"])]
    return [(SEUL if n == s.moi else n, g["nom"], g["teinte"]) for n, g in sorted(s.gens.items(), key=lambda q: (q[0] != s.moi, q[0]))]


def suit(s):
    """Le partage a bougé : s, la session ouverte, ou None. La barre du haut ne se redessine que si les ronds changent"""
    _session[0] = s
    v = personnes(), bool(s and s.attendent)
    if v != _vu[0]:
        _vu[0] = v
        docking.redessine()
        wm = bpy.context.window_manager
        if not hasattr(wm.windows[0] if wm.windows else None, "global_areas"):
            wm.ak_remarques_vues = wm.ak_remarques_vues         # Blender 5.2 ne donne pas la barre du haut : changer un réglage du kit, même pour la même valeur, redessine toute la fenêtre


def boutons(l):
    """Au bout de la barre du haut"""
    L, s = personnes(), _session[0]
    reste = len(L) - MONTRES if len(L) > MONTRES else 0
    r = l.row(align=True)
    for n, nom, teinte in L[:MONTRES]:
        t = initiale(nom)
        i = image(teinte, t, n == SEUL and bool(s and s.attendent)) if t or s else 0
        r.operator("nemo_kit.partage_rond", text="", emboss=False, **({"icon_value": i} if i else {"icon": "USER"})).qui = n
    if reste:
        r.operator("nemo_kit.partage_rond", text=f"+{reste}", emboss=False, translate=False).qui = SEUL


class AK_OT_partage_rond(bpy.types.Operator):
    """Ouvre le panneau « À plusieurs » : partager ce projet, ou rejoindre celui d'un autre"""
    bl_idname = "nemo_kit.partage_rond"
    bl_label = "À plusieurs"
    bl_options = {"INTERNAL"}
    qui: IntProperty(default=SEUL, options={"HIDDEN", "SKIP_SAVE"})

    @classmethod
    def description(cls, _context, p):
        s = _session[0]
        if s is None:
            return "Ouvre le panneau « À plusieurs » : partager ce projet, ou rejoindre celui d'un autre"
        if p.qui in s.gens and p.qui != s.moi:
            return f"{s.gens[p.qui]['nom']} travaille avec vous. Ouvre le panneau « À plusieurs »"
        return "Quelqu'un demande à entrer. Ouvre le panneau « À plusieurs »" if s.attendent else "Vous partagez ce projet. Ouvre le panneau « À plusieurs »"

    def execute(self, _context):
        return bpy.ops.nemo_kit.partage_ouvre()


def register():
    bpy.utils.register_class(AK_OT_partage_rond)
    if not bpy.app.background:
        _images[0] = bpy.utils.previews.new()


def unregister():
    if _images[0] is not None:
        bpy.utils.previews.remove(_images[0])
    _images[0] = _session[0] = _vu[0] = None
    bpy.utils.unregister_class(AK_OT_partage_rond)
