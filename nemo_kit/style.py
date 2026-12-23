"""Les couleurs de l'interface : les mêmes que dans Nemo."""
import os


def rgb(h, a=1.0):
    return tuple(int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)) + (a,)


GUTTER, BG, PANEL, PANEL2, PANEL3 = "0B0A0D", "131215", "201F25", "17161A", "26242A"
TEXT, DIM, FAINT = "ECEAE7", "8F8E90", "5D6267"
ACCENT, ACCENT_HI, KEY, VIOLET = "3F6BF5", "7EA0FA", "C8C8D4", "8B6BF5"
# barres par défaut, une par type de calque (comme les étiquettes d'After)
BARS = {"MESH": "A898EF", "FONT": "F0A48C", "CURVE": "7FC8B4", "EMPTY": "E88BAE", "CAMERA": "E7C74C", "LIGHT": "E7C74C"}
BAR = "9FB4F5"


FONT = os.path.join(os.path.dirname(__file__), "fonts", "Manrope-Regular.ttf")
