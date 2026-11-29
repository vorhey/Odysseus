"""Choix des couleurs du dégradé, comme dans Zen Browser : un disque, un point principal qu'on
fait glisser et jusqu'à deux points qui le suivent selon une harmonie (calculs : tint.py).

Dessiné par GTK (snapshot), sans cairo."""

from __future__ import annotations

from gi.repository import Gdk, Graphene, Gsk, Gtk

from .. import tint
from ..i18n import tr

SIZE = 240              # côté du disque
MARGIN = 22             # place pour un point posé sur le bord
MAIN_DOT, OTHER_DOT = 18, 12        # rayons
GRID = 10               # trame de points du fond


def _circle(x: float, y: float, r: float) -> Gsk.RoundedRect:
    rect = Gsk.RoundedRect()
    rect.init_from_rect(Graphene.Rect().init(x - r, y - r, 2 * r, 2 * r), r)
    return rect


def _rgba(color: str, alpha: float = 1.0) -> Gdk.RGBA:
    rgba = Gdk.RGBA()
    rgba.parse(color)
    rgba.alpha = alpha
    return rgba


class ColorPad(Gtk.Widget):
    """on_change(angle, rayon, terminé) : à chaque mouvement, puis au relâchement."""
    __gtype_name__ = "OdysseusColorPad"

    def __init__(self, angle: float, radius: float, harmony: str, on_change):
        super().__init__(halign=Gtk.Align.CENTER, focusable=True,
                         tooltip_text=tr("Glisser pour choisir les couleurs (ou flèches du clavier)"))
        self.angle, self.radius, self.harmony = angle, radius, harmony
        self.on_change = on_change
        self._grabbed = 0           # point tenu pendant un glisser
        self._start = (0.0, 0.0)
        self._moved = False
        self._offset = (0.0, 0.0)
        drag = Gtk.GestureDrag()
        drag.connect("drag-begin", self._drag_begin)
        drag.connect("drag-update", self._drag_update)
        drag.connect("drag-end", self._drag_end)
        self.add_controller(drag)
        keys = Gtk.EventControllerKey()
        keys.connect("key-pressed", self._on_key)
        self.add_controller(keys)
        self.connect("state-flags-changed", lambda *_: self.queue_draw())

    def do_measure(self, _orientation, _for_size):
        side = SIZE + 2 * MARGIN
        return side, side, -1, -1

    def dot_positions(self) -> list:
        """Centres des points, dans le widget (le principal d'abord)."""
        return [tuple(v + MARGIN for v in tint.position(a, r, SIZE))
                for a, r in tint.dots(self.angle, self.radius, self.harmony)]

    def set_harmony(self, harmony: str):
        self.harmony = harmony
        self.queue_draw()

    # ------------------------------------------------------------------
    def _move(self, x: float, y: float, done: bool):
        """Le point tenu va sous le pointeur ; les autres gardent leur écart avec lui."""
        angle, radius = tint.polar(x - MARGIN, y - MARGIN, SIZE)
        offsets = (0,) + tint.HARMONIES.get(self.harmony, ())
        offset = offsets[self._grabbed] if self._grabbed < len(offsets) else 0
        self.angle, self.radius = round((angle - offset) % 360, 1), round(radius, 3)
        self.queue_draw()
        self.on_change(self.angle, self.radius, done)

    def _drag_begin(self, _gesture, x, y):
        self.grab_focus()
        self._start = (x, y)
        # sur un point : on le tient ; ailleurs : le principal y vient
        self._grabbed = next((i for i, (px, py) in enumerate(self.dot_positions())
                              if (x - px) ** 2 + (y - py) ** 2 <= (MAIN_DOT if i == 0 else OTHER_DOT) ** 2), 0)
        px, py = self.dot_positions()[self._grabbed]
        self._moved = (x - px) ** 2 + (y - py) ** 2 > MAIN_DOT ** 2
        # prise sur un point : au point près, il ne bouge qu'avec le pointeur
        self._offset = (0.0, 0.0) if self._moved else (px - x, py - y)
        if self._moved:
            self._move(x, y, False)

    def _drag_update(self, _gesture, dx, dy):
        if dx or dy:
            self._moved = True
            self._move(self._start[0] + dx + self._offset[0], self._start[1] + dy + self._offset[1], False)

    def _drag_end(self, _gesture, _dx, _dy):
        if self._moved:                     # simple clic sur un point : rien à retenir
            self.on_change(self.angle, self.radius, True)

    def _on_key(self, _c, keyval, _code, _state):
        step = {Gdk.KEY_Left: (-5, 0), Gdk.KEY_Right: (5, 0), Gdk.KEY_Up: (0, 0.05),
                Gdk.KEY_Down: (0, -0.05)}.get(keyval)
        if step is None:
            return False
        self.angle = (self.angle + step[0]) % 360
        self.radius = round(max(0.0, min(1.0, self.radius + step[1])), 3)
        self.queue_draw()
        self.on_change(self.angle, self.radius, True)
        return True

    # ------------------------------------------------------------------
    def do_snapshot(self, snapshot):
        side = SIZE + 2 * MARGIN
        text = self.get_color()                 # couleur du texte du thème : trame et contour
        sensitive = self.is_sensitive()
        snapshot.push_opacity(1.0 if sensitive else 0.35)

        # fond : disque à peine marqué et sa trame de points
        centre = side / 2
        snapshot.push_rounded_clip(_circle(centre, centre, SIZE / 2))
        bounds = Graphene.Rect().init(0, 0, side, side)
        faint, mark = text.copy(), text.copy()
        faint.alpha, mark.alpha = 0.04, 0.18
        snapshot.append_color(faint, bounds)
        snapshot.push_repeat(bounds, Graphene.Rect().init(0, 0, GRID, GRID))
        snapshot.push_rounded_clip(_circle(GRID / 2, GRID / 2, 1))
        snapshot.append_color(mark, Graphene.Rect().init(0, 0, GRID, GRID))
        snapshot.pop()
        snapshot.pop()
        snapshot.pop()

        # les points : le principal en dernier, par-dessus
        colors = tint.colors(self.angle, self.radius, self.harmony)
        for i, ((x, y), color) in reversed(list(enumerate(zip(self.dot_positions(), colors)))):
            r = MAIN_DOT if i == 0 else OTHER_DOT
            border = 4 if i == 0 else 3
            outer = _circle(x, y, r)
            snapshot.append_outset_shadow(outer, _rgba("#000000", 0.35), 0, 1, 0, 4)
            snapshot.push_rounded_clip(outer)
            snapshot.append_color(_rgba(color), outer.bounds)
            snapshot.pop()
            snapshot.append_border(outer, [border] * 4, [_rgba("#ffffff")] * 4)
        if self.has_visible_focus():
            ring = text.copy()
            ring.alpha = 0.5
            snapshot.append_border(_circle(centre, centre, SIZE / 2), [2] * 4, [ring] * 4)
        snapshot.pop()
