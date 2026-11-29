"""Dégradé de couleur (tint.py) : le disque des couleurs et la feuille de style, sans GTK."""

import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from odysseus import tint  # noqa: E402

NAN = float("nan")


def css(harmony="analogous", strength=18, variables=False, angle=0.0, radius=0.5):
    return tint.make_css(angle, radius, harmony, strength, variables)


class DotsTest(unittest.TestCase):
    def test_secondary_dots_follow_the_main_one(self):
        self.assertEqual(tint.dots(10, 0.5, "floating"), [(10, 0.5)])
        self.assertEqual(tint.dots(10, 0.5, "complementary"), [(10, 0.5), (190, 0.5)])
        self.assertEqual(tint.dots(100, 0.8, "analogous"), [(100, 0.8), (150, 0.8), (50, 0.8)])
        self.assertEqual([a for a, _r in tint.dots(300, 1, "triadic")], [300, 60, 180])

    def test_position_and_back(self):
        for angle, radius in ((0, 1), (90, 0.5), (255, 0.6), (359, 0.1)):
            a, r = tint.polar(*tint.position(angle, radius, 240), 240)
            self.assertAlmostEqual(a, angle, places=6)
            self.assertAlmostEqual(r, radius, places=6)
        self.assertEqual(tint.polar(1000, 120, 240), (0.0, 1.0))    # dehors : ramené sur le bord

    def test_colors(self):
        self.assertEqual(tint.color_at(0, 0.5), tint.color_at(360, 0.5))
        r, g, b = (int(tint.color_at(120, 0.5)[i:i + 2], 16) for i in (1, 3, 5))
        self.assertGreater(g, max(r, b))                            # 120° : vert
        light = lambda radius: sum(bytes.fromhex(tint.color_at(200, radius)[1:]))
        self.assertLess(light(0), light(0.5))
        self.assertLess(light(0.5), light(1))                       # plus clair vers le bord
        self.assertEqual(tint.color_at(NAN, NAN), tint.color_at(tint.DEFAULT_ANGLE, tint.DEFAULT_RADIUS))
        self.assertEqual(tint.color_at(0, 7), tint.color_at(0, 1))

    def test_add_remove_cycle(self):
        h = "floating"
        counts = [len(tint.HARMONIES[h := tint.add_dot(h)]) for _ in range(3)]
        self.assertEqual(counts, [1, 2, 2])                         # trois points au plus
        self.assertEqual(tint.remove_dot("triadic"), "complementary")
        self.assertEqual(tint.remove_dot("complementary"), "floating")
        self.assertEqual(tint.remove_dot("floating"), "floating")
        self.assertEqual(tint.next_harmony("floating"), "floating")
        self.assertEqual(tint.next_harmony("single_analogous"), "complementary")
        three = [h := "split_complementary"] + [h := tint.next_harmony(h) for _ in range(3)]
        self.assertEqual(three, ["split_complementary", "analogous", "triadic", "split_complementary"])
        self.assertEqual(tint.dots(0, 1, "inconnue"), tint.dots(0, 1, tint.DEFAULT_HARMONY))


class CssTest(unittest.TestCase):
    def test_one_two_three_colors(self):
        for harmony, radials, count in (("floating", 0, 1), ("complementary", 0, 2), ("triadic", 2, 3)):
            sheet = css(harmony)
            window = next(l for l in sheet.splitlines() if l.startswith(tint.WINDOW + ".background"))
            self.assertEqual(window.count("radial-gradient"), radials, harmony)
            for color in tint.colors(0, 0.5, harmony):
                self.assertIn(color, window)
            self.assertEqual(len(set(tint.colors(0, 0.5, harmony))), count)

    def test_accent_stays_usable(self):
        """Point au bord (très clair) ou au centre (très sombre) : l'accentuation reste lisible."""
        for radius in (0, 1):
            sheet = css(radius=radius)
            self.assertIn(f"@define-color accent_bg_color {tint.accent(tint.color_at(0, radius))};", sheet)
        self.assertEqual(tint.accent("#ffffff"), "#a6a6a6")
        self.assertEqual(tint.accent("#000000"), "#595959")

    def test_readable_text_on_accent(self):
        self.assertEqual(tint.foreground("#ffee00"), "#1e1e1e")
        self.assertEqual(tint.foreground("#ffffff"), "#1e1e1e")
        self.assertEqual(tint.foreground("#001f5b"), "#ffffff")
        self.assertEqual(tint.foreground("#7b5cff"), "#ffffff")

    def test_strength_is_clamped(self):
        self.assertIn(", 0.40)", css(strength=500))
        self.assertIn(", 0.05)", css(strength=-3))
        self.assertIn("var(--window-bg-color) 82%, ", css(strength=18, variables=True))

    def test_variables_only_for_recent_libadwaita(self):
        old = css()
        for new_syntax in (":root", "var(--", "color-mix("):
            self.assertNotIn(new_syntax, old)
        new = css(variables=True)
        self.assertIn(":root { --accent-bg-color: #", new)
        self.assertIn("@define-color accent_bg_color #", new)       # base.css s'en sert

    def test_sidebar_shows_the_gradient(self):
        """La barre latérale n'a plus de fond à elle (retour : à demi grise, elle semblait oubliée) ;
        par-dessus les fichiers (fenêtre étroite), fond opaque et même dégradé."""
        for variables in (False, True):
            sheet = css(variables=variables)
            self.assertIn(".sidebar-pane { background-color: transparent; }", sheet)
            self.assertNotIn("sidebar_bg_color", sheet)
            self.assertNotIn("--sidebar-bg-color", sheet)
            self.assertIn("overlay-split-view > widget.background { background-image: linear-gradient(", sheet)

    def test_backgrounds_only_on_our_windows(self):
        """Les dialogues gardent le fond du thème : chaque règle de fond vise « odysseus-tinted »."""
        for variables in (False, True):
            for line in css("floating", variables=variables).splitlines():
                if line.startswith(("@define-color", ":root")):
                    continue
                selectors = line.split("{")[0].split(",")
                for selector in selectors:
                    self.assertTrue(selector.strip().startswith(tint.WINDOW), line)


if __name__ == "__main__":
    unittest.main()
