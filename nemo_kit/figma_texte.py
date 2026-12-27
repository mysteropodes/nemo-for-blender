"""Un texte de Figma → un vrai texte de Blender : cadre, interligne, alignements, un deuxième style et des couleurs dans la même phrase.
Blender n'écarte pas les lettres deux à deux comme Figma : l'approche est réglée pour que la phrase prenne la même place et passe à la ligne au même endroit."""
import bpy
from dataclasses import dataclass, field
from . import figma_lu as F, sysfonts
from .aplats import flat_material
from .comp import PX
from .shapes2d import Grad, Words, at, to_linear

TRIES = (0.0, -.004, -.008, -.012, -.018, -.026, .006)  # approches essayées pour un paragraphe, en cadratins


@dataclass
class Paragraph(Words):
    box: tuple = (0.0, 0.0)
    lead: float = 0.0
    rows: int = 1
    down: str = "TOP"
    wraps: bool = False
    align: str = "LEFT"
    blur: float = 0.0
    ink: tuple = None                                   # largeur et hauteur de l'encre chez Figma
    ratio: float = 1.2
    marks: list = field(default_factory=list)           # [(début, fin, l'autre police ?, couleur ou None)]
    other: tuple = None                                 # l'autre police : (noms, grasse, italique)

    def pose(self, o, got):
        """Règle le texte une fois sa police trouvée : (fichier, cadre / cadratin, exacte ?) ou None → son point d'accroche, dans le document"""
        cu, (w, h) = o.data, self.box
        up, down = F.heights(got[0]) if got else (.95, .25)
        self.ratio = got[1] if got else 1.2
        k = cu.size / (self.size * self.ratio)          # un pixel du document, dans le repère du texte
        lead = self.lead or (up + down) * self.size
        y = {"CENTER": .5, "BOTTOM": 1.0}.get(self.down, 0.0) * (h - lead * self.rows) + (lead - (up + down) * self.size) / 2 + up * self.size
        cu.align_x, cu.space_line = self.align, lead / (self.size * self.ratio)
        self.space(cu, 0.0)
        self.dress(cu)
        q, x = cu.text_boxes[0], {"RIGHT": w, "CENTER": w / 2}.get(self.align, 0.0)
        if self.wraps:
            slack = .004 * w                            # un arrondi ne doit pas renvoyer un mot à la ligne
            q.x, q.width, q.height, x = {"RIGHT": -slack, "CENTER": -slack / 2}.get(self.align, 0.0) * k, (w + slack) * k, h * k, 0.0
        return at(self.m, x, y)

    def settle(self, context, pairs):
        """Tous les textes sont posés : on règle leur approche ensemble"""
        fit(context, pairs)

    def space(self, cu, more):
        cu.space_character = max(0.0, 1 + (self.track / self.size + more) / (self.ratio * .5))

    def dress(self, cu):
        """L'autre police va dans la case « gras » du texte, les autres couleurs dans ses matières"""
        got = sysfonts.find(*self.other) if self.other else None
        if got:
            try:
                cu.font_bold = bpy.data.fonts.load(got[0], check_existing=True)
            except RuntimeError:
                got = None
        inks = {}
        for a, b, bold, color in self.marks:
            if color is not None and color not in inks and len(inks) < 16:
                cu.materials.append(flat_material(cu.name, to_linear(color)))
                inks[color] = len(cu.materials) - 1
            for i in range(a, min(b, len(cu.body_format))):
                cu.body_format[i].use_bold, cu.body_format[i].material_index = bool(bold and got), inks.get(color, 0)


def paragraph(n, m, paint, notes):
    """paint(peintures) → (couleur, opacité) de celle du dessus, ou None"""
    st, each = F.styles(n)
    how, raw = st.get("textCase"), n.get("characters") or ""
    body = F.cased(raw, how)
    fill, line = paint(st.get("fills")), paint(n.get("strokes"))
    if not body.strip() or fill is None and line is None:
        return None
    if st.get("textDecoration", "NONE") != "NONE" or any(k != "NONE" for k in n.get("lineTypes") or []):
        notes["soulignés et listes à puces, laissés de côté"] += 1
    face = lambda s: (",".join(q for q in (s.get("fontPostScriptName"), s.get("fontFamily")) if q), s.get("fontWeight", 400) >= 600, bool(s.get("italic")))
    rows, wide = F.lines(n, st), st.get("textAutoResize", n.get("textAutoResize")) == "WIDTH_AND_HEIGHT"
    t = Paragraph(n.get("name", ""), body, m, st.get("fontSize", 12), fill[0] if fill else None, *face(st), track=st.get("letterSpacing", 0.0))
    t.opacity = (fill or line)[1]
    t.box, t.rows, t.down, t.wraps = F.size(n), rows, st.get("textAlignVertical", "TOP"), not wide and rows > body.count("\n") + 1
    t.lead = st.get("lineHeightPx") if st.get("lineHeightUnit") != "INTRINSIC_%" else 0.0
    t.align = {"RIGHT": "RIGHT", "CENTER": "CENTER"}.get(st.get("textAlignHorizontal"), "LEFT")
    if line:
        t.line, t.width = line[0], n.get("strokeWeight", 1.0)
    b = n.get("absoluteRenderBounds")
    if b and not line and not F.seen(n.get("effects")) and abs(m[1]) < 1e-3 and m[0] > 0:
        t.ink = b["width"], b["height"]
    if len(body) == len(raw) and not all(F.same(st, s) for s in each):
        marks(t, st, each, face, paint, notes)
    return t


def marks(t, st, each, face, paint, notes):
    """Les bouts de phrase d'un autre style. Blender tient deux polices et plusieurs couleurs ; la taille reste celle du plus présent"""
    faces = {}
    for s in each:
        if face(s) != face(st):
            faces[face(s)] = faces.get(face(s), 0) + 1
    t.other = max(faces, key=faces.get, default=None)
    if len(faces) > 1 or any(s.get("fontSize") != st.get("fontSize") for s in each):
        notes["textes de plusieurs tailles ou de plus de deux polices, ramenés aux plus présentes"] += 1
    for i, s in enumerate(each):
        c = None if s.get("fills") == st.get("fills") else paint(s.get("fills"))
        q = face(s) == t.other, None if c is None or isinstance(c[0], Grad) else tuple(c[0])
        if t.marks and t.marks[-1][2:] == q:
            t.marks[-1] = t.marks[-1][0], i + 1, *q
        else:
            t.marks.append((i, i + 1, *q))


def fit(context, pairs):
    """Règle l'approche de chaque texte d'après la place qu'il prend chez Figma. pairs : [(calque, paragraphe)]"""
    pairs = [(o, t, []) for o, t in pairs if t.ink]
    if not pairs:
        return

    def room(o, t):
        """Ce qui manque ou dépasse, en largeur, et les lignes en trop"""
        k = o.data.size / (t.size * t.ratio)
        b = o.bound_box
        return (b[6][0] - b[0][0]) / k - t.ink[0], round(((b[6][1] - b[0][1]) / k - t.ink[1]) / (t.lead or t.size * 1.2))
    for i, e in enumerate(TRIES):
        for o, t, seen in pairs:
            if not t.wraps and i:                       # une ligne : l'approche se calcule
                n = max(len(q) for q in t.body.split("\n")) - 1
                e = min(.15, max(-.1, seen[-1][1] - seen[-1][2] / max(n, 1) / t.size)) if i < 4 else seen[-1][1]
            t.space(o.data, e)
            seen.append([None, e, 0.0])
        context.view_layer.update()
        for o, t, seen in pairs:
            wide, rows = room(o, t)
            seen[-1][0], seen[-1][2] = (abs(rows), abs(wide)), wide
        if i == 3 and not any(t.wraps for _o, t, _s in pairs):
            break
    for o, t, seen in pairs:
        t.space(o.data, min(seen)[1])
    context.view_layer.update()
