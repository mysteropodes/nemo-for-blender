"""L'outil en cours dans la vue, et le calque sur lequel il travaille"""


DRAW = {"BRUSH": "builtin.brush", "BUCKET": "builtin_brush.Fill", "ERASER": "builtin_brush.Erase", "G_LINE": "builtin.line", "G_BOX": "builtin.box", "G_CIRCLE": "builtin.circle"}


def current(context):
    """L'outil en cours, d'après l'état réel de Blender"""
    cur = context.workspace.tools.from_space_view3d_mode(context.mode)
    cur, m, o = cur.idname if cur else "", context.mode, context.object
    if m == "PAINT_GREASE_PENCIL":
        return next((k for k, v in DRAW.items() if v == cur), "ERASER" if "rase" in cur else "BRUSH")
    if m == "EDIT_GREASE_PENCIL":
        return "STROKES"
    if m == "PAINT_TEXTURE":
        return "STAMP" if "clone" in cur else "ERASER"
    if m == "EDIT_CURVE":
        return "PEN"
    if m == "EDIT_TEXT":
        return "TEXT"
    if cur.startswith("ak."):
        return cur[3:].upper()
    return "ROTATE" if cur == "builtin.rotate" else "SELECT"


def focus(context, o):
    for x in context.selected_objects:
        x.select_set(False)
    if o:
        o.select_set(True)
        context.view_layer.objects.active = o
