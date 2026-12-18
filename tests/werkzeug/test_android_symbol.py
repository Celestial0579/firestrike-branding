"""Android-Export des Symbols: Lage in der sicheren Zone und Abbruch bei Unbekanntem.

Das adaptive Startsymbol entsteht aus logos/firestrike-symbol.svg. Android schneidet es je nach Gerät rund, eckig
oder als Tropfen zu; sicher sichtbar ist nur ein Kreis mit 33 dp Radius um die Mitte der 108 dp großen Fläche.
Ein Symbol, das der Export nicht versteht, muss erzeugen abbrechen lassen, statt still etwas wegzulassen.
"""
import math
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from xml.etree import ElementTree

WURZEL = Path(__file__).resolve().parents[2]
VORDERGRUND = WURZEL / "exporte/android/symbol/drawable/fs_symbol_vordergrund.xml"
A = "{http://schemas.android.com/apk/res/android}"


def punkte(pfad: str) -> list[tuple[float, float]]:
    """Eckpunkte eines Pfads aus M, L, l und Z, mehr nutzt das Symbol nicht."""
    teile = re.findall(r"[MLlZz]|-?\d+(?:\.\d+)?", pfad)
    befehl, x, y, ergebnis, i = None, 0.0, 0.0, [], 0
    while i < len(teile):
        t = teile[i]
        if t in "MLlZz":
            befehl, i = t, i + 1
            continue
        if befehl is None or befehl in "Zz":
            raise AssertionError(f"Pfad nicht lesbar: {pfad}")
        dx, dy = float(teile[i]), float(teile[i + 1])
        x, y = (x + dx, y + dy) if befehl == "l" else (dx, dy)
        ergebnis.append((x, y))
        i += 2
    return ergebnis


class AndroidSymbol(unittest.TestCase):

    def test_bleibt_in_der_sicheren_zone(self):
        wurzel = ElementTree.parse(VORDERGRUND).getroot()
        self.assertEqual(wurzel.get(A + "viewportWidth"), "108")

        def gehen(knoten, matrix):
            for kind in knoten:
                if kind.tag == "group":
                    s, tx, ty = float(kind.get(A + "scaleX")), float(kind.get(A + "translateX")), \
                        float(kind.get(A + "translateY"))
                    self.assertEqual(kind.get(A + "scaleX"), kind.get(A + "scaleY"))
                    a, b, c = matrix
                    yield from gehen(kind, (a * s, a * tx + b, a * ty + c))
                elif kind.tag == "path":
                    yield kind, matrix

        anzahl = 0
        for pfad, (s, tx, ty) in gehen(wurzel, (1.0, 0.0, 0.0)):
            halb = float(pfad.get(A + "strokeWidth", "0")) / 2 * s
            for x, y in punkte(pfad.get(A + "pathData")):
                anzahl += 1
                abstand = math.hypot(s * x + tx - 54, s * y + ty - 54) + halb
                self.assertLessEqual(abstand, 33, f"Punkt {x},{y} liegt {abstand:.1f} dp von der Mitte")
        self.assertGreater(anzahl, 10)

    def erzeugen_mit(self, alt: str, neu: str) -> str:
        with tempfile.TemporaryDirectory() as tmp:
            kopie = Path(tmp) / "marke"
            shutil.copytree(WURZEL, kopie, ignore=shutil.ignore_patterns(".git", "__pycache__"))
            symbol = kopie / "logos/firestrike-symbol.svg"
            text = symbol.read_text(encoding="utf-8")
            self.assertEqual(text.count(alt), 1, alt)
            symbol.write_text(text.replace(alt, neu), encoding="utf-8")
            lauf = subprocess.run([sys.executable, "-I", str(kopie / "werkzeuge" / "marke.py"), "erzeugen"],
                                  capture_output=True, text=True, timeout=300)
        ausgabe = lauf.stdout + lauf.stderr
        self.assertNotIn("Traceback", ausgabe)
        self.assertEqual(lauf.returncode, 1, ausgabe)
        self.assertIn("Android-Export", ausgabe)
        return ausgabe

    def test_unbekanntes_im_symbol_bricht_ab(self):
        faelle = (
            ("</g>", '<circle cx="5" cy="5" r="2" fill="#E8A33D"/></g>', "<circle> in <g>"),
            ('rx="14"', 'rx="14" stroke="#E8A33D"', "Fläche mit ['stroke']"),
            ('role="img"', 'role="img" style="opacity:.5"', "<svg> mit ['style']"),
        )
        for alt, neu, meldung in faelle:
            with self.subTest(meldung=meldung):
                self.assertIn(meldung, self.erzeugen_mit(alt, neu))


if __name__ == "__main__":
    unittest.main()
