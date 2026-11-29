"""Dégradé de couleur de la fenêtre (comme Zen Browser) : couleurs et feuille de style, sans GTK.

Le choix des couleurs suit celui de Zen (idée reprise, pas le code) : un disque où l'angle donne la
teinte et la distance au centre la clarté ; un point principal, jusqu'à deux autres placés d'après
lui selon une harmonie (mêmes angles que Zen), au même rayon.

Rien de fixe dans la feuille de style : le fond reste celui du thème, mêlé aux couleurs choisies
(clair et sombre suivent d'eux-mêmes). Les fonds ne visent que les fenêtres « odysseus-tinted » ;
les dialogues gardent celui du thème. L'accentuation, elle, ne peut pas être limitée à une fenêtre.
"""

from __future__ import annotations

import colorsys
import math

STRENGTH_MIN, STRENGTH_MAX = 5, 40

# harmonie → angles des points secondaires par rapport au principal (ordre : celui des cycles)
HARMONIES = {
    "floating": (),
    "complementary": (180,),
    "single_analogous": (310,),
    "split_complementary": (150, 210),
    "analogous": (50, 310),
    "triadic": (120, 240),
}
DEFAULT_ANGLE, DEFAULT_RADIUS, DEFAULT_HARMONY = 255.0, 0.6, "analogous"

WINDOW = "window.odysseus-tinted"


# ----------------------------------------------------------------------
# Les points sur le disque : angle en degrés (sens horaire, 0 à droite), rayon de 0 (centre) à 1
# ----------------------------------------------------------------------
def _clean(angle, radius) -> tuple:
    """Valeurs des réglages remises d'aplomb (json accepte NaN et Infinity)."""
    angle = float(angle) if math.isfinite(angle) else DEFAULT_ANGLE
    radius = float(radius) if math.isfinite(radius) else DEFAULT_RADIUS
    return angle % 360, max(0.0, min(1.0, radius))


def _harmony(name: str) -> str:
    return name if name in HARMONIES else DEFAULT_HARMONY


def dots(angle: float, radius: float, harmony: str) -> list:
    """(angle, rayon) de chaque point, le principal d'abord."""
    angle, radius = _clean(angle, radius)
    return [((angle + offset) % 360, radius) for offset in (0,) + HARMONIES[_harmony(harmony)]]


def position(angle: float, radius: float, size: float) -> tuple:
    """Point du disque inscrit dans un carré de côté size."""
    half = size / 2
    rad = math.radians(angle)
    return half + math.cos(rad) * radius * half, half + math.sin(rad) * radius * half


def polar(x: float, y: float, size: float) -> tuple:
    """Inverse de position() ; hors du disque : ramené sur son bord, au même angle."""
    half = size / 2
    if half <= 0:
        return DEFAULT_ANGLE, DEFAULT_RADIUS
    dx, dy = x - half, y - half
    return math.degrees(math.atan2(dy, dx)) % 360, min(1.0, math.hypot(dx, dy) / half)


def color_at(angle: float, radius: float) -> str:
    """Comme Zen : teinte = angle, couleurs vives, plus claires vers le bord. La clarté reste entre
    20 et 90 % (Zen va du noir au blanc : illisible mêlé au fond d'un thème)."""
    angle, radius = _clean(angle, radius)
    rgb = colorsys.hls_to_rgb(angle / 360, 0.2 + 0.7 * radius, 0.9 + 0.1 * radius)
    return "#" + "".join(f"{round(v * 255):02x}" for v in rgb)


def colors(angle: float, radius: float, harmony: str) -> list:
    return [color_at(a, r) for a, r in dots(angle, radius, harmony)]


def add_dot(harmony: str) -> str:
    return _with_count(len(HARMONIES[_harmony(harmony)]) + 1, harmony)


def remove_dot(harmony: str) -> str:
    return _with_count(len(HARMONIES[_harmony(harmony)]) - 1, harmony)


def _with_count(secondaries: int, current: str) -> str:
    """Première harmonie de ce nombre de points secondaires ; aucune (0 ou 3 déjà) : inchangée."""
    return next((name for name, offsets in HARMONIES.items() if len(offsets) == secondaries),
                _harmony(current))


def next_harmony(harmony: str) -> str:
    """Harmonie suivante au même nombre de points."""
    harmony = _harmony(harmony)
    same = [n for n, offsets in HARMONIES.items() if len(offsets) == len(HARMONIES[harmony])]
    return same[(same.index(harmony) + 1) % len(same)]


# ----------------------------------------------------------------------
# Feuille de style
# ----------------------------------------------------------------------
def _rgb(color: str) -> tuple:
    return tuple(int(color[i:i + 2], 16) / 255 for i in (1, 3, 5))


def accent(color: str) -> str:
    """Couleur d'accentuation tirée du point principal : ni trop pâle ni trop sombre, elle sert aussi
    à la sélection et aux boutons, en clair comme en sombre."""
    h, lightness, s = colorsys.rgb_to_hls(*_rgb(color))
    rgb = colorsys.hls_to_rgb(h, max(0.35, min(0.65, lightness)), s)
    return "#" + "".join(f"{round(v * 255):02x}" for v in rgb)


def foreground(color: str) -> str:
    """Texte posé sur la couleur : blanc comme libadwaita, noir seulement sur une couleur claire."""
    r, g, b = (v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4 for v in _rgb(color))
    luminance = 0.2126 * r + 0.7152 * g + 0.0722 * b
    return "#1e1e1e" if luminance > 0.3 else "#ffffff"


def _background(tinted: list) -> str:
    """Une couleur : unie. Deux : en diagonale, la seconde atteinte aux trois quarts. Trois, comme
    Zen : deux halos dans les coins du haut et un fondu depuis le bas, sur une diagonale."""
    if len(tinted) == 1:
        return f"linear-gradient(135deg, {tinted[0]}, {tinted[0]})"
    first, second = tinted[:2]
    if len(tinted) == 2:
        return f"linear-gradient(135deg, {first} 0%, {second} 75%)"
    return (f"linear-gradient(to top, {tinted[2]} 0%, transparent 75%), "
            f"radial-gradient(circle farthest-corner at 0% 0%, {first} 0%, transparent 70%), "
            f"radial-gradient(circle farthest-corner at 100% 0%, {second} 0%, transparent 70%), "
            f"linear-gradient(135deg, {first}, {second})")


def make_css(angle: float, radius: float, harmony: str, strength: int, variables: bool) -> str:
    """Feuille de style du dégradé. variables : libadwaita 1.6 et plus (GTK 4.16), dont les widgets
    lisent les variables CSS — @define-color seul n'y change plus rien ; GTK 4.14, lui, ne les
    connaît pas."""
    chosen = colors(angle, radius, harmony)
    k = max(STRENGTH_MIN, min(STRENGTH_MAX, int(strength)))
    main = accent(chosen[0])
    fg = foreground(main)

    def tinted(c: str) -> str:
        if variables:
            return f"color-mix(in srgb, var(--window-bg-color) {100 - k}%, {c})"
        return f"mix(@window_bg_color, {c}, {k / 100:.2f})"

    gradient = _background([tinted(c) for c in chosen])

    # @define-color : libadwaita 1.5, et nos propres règles (base.css) sur toutes les versions
    out = [f"@define-color accent_bg_color {main};",
           f"@define-color accent_fg_color {fg};",
           f"@define-color accent_color mix({main}, @window_fg_color, 0.25);"]
    if variables:
        out.append(f":root {{ --accent-bg-color: {main}; --accent-fg-color: {fg}; "
                   f"--accent-color: color-mix(in srgb, {main} 75%, var(--window-fg-color)); }}")
    out += [
        f"{WINDOW}.background {{ background-image: {gradient}; }}",
        # barre latérale : le même dégradé que le reste, sans son fond propre (même fenêtre en
        # arrière-plan : « :backdrop » du thème)
        f"{WINDOW} .sidebar-pane {{ background-color: transparent; }}",
        # fenêtre étroite : la barre latérale passe PAR-DESSUS les fichiers, libadwaita lui donne la
        # classe « background » à la place — fond opaque gardé, teinté lui aussi
        f"{WINDOW} overlay-split-view > widget.background {{ background-image: {gradient}; }}",
        # barres que le thème peint à plat par-dessus le dégradé
        f"{WINDOW} headerbar, {WINDOW} tabbar .box, {WINDOW} searchbar > revealer > box, "
        f"{WINDOW} actionbar > revealer > box, {WINDOW} toolbarview > .top-bar.raised, "
        f"{WINDOW} toolbarview > .bottom-bar.raised {{ background-color: transparent; }}",
    ]
    return "\n".join(out) + "\n"
