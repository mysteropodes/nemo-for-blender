"""D'une couleur de l'écran à une couleur de calcul, et retour ; et son écriture en six chiffres"""


def linear(c):
    return c / 12.92 if c <= .04045 else ((c + .055) / 1.055) ** 2.4


def srgb(c):
    c = min(1.0, max(0.0, c))
    return c * 12.92 if c <= .0031308 else 1.055 * c ** (1 / 2.4) - .055


def hexa(c):
    return "".join(f"{round(srgb(v) * 255):02X}" for v in c[:3])


def from_hex(h):
    h = h.lstrip("#")
    h = "".join(x * 2 for x in h) if len(h) == 3 else h
    return tuple(linear(int(h[i:i + 2], 16) / 255) for i in (0, 2, 4))
