"""Padrón local y RUC 10: solo instalación local, solo agregados, sin personas."""
import os
import unittest
from unittest import mock

from peru_intel.analytics import companies
from peru_intel.local import people_local


class PeopleLocalTest(unittest.TestCase):
    def test_validation(self):
        with self.assertRaises(ValueError):
            people_local.streets_near(40.0, -3.0)
        with self.assertRaises(ValueError):
            people_local.district_stats("15")

    def test_suppression(self):
        self.assertEqual(people_local._sup(3), "<10")
        self.assertEqual(people_local._sup(25), 25)

    @unittest.skipUnless(people_local.available(), "sin D:\databases\people en esta máquina")
    def test_street_detail_has_no_people(self):
        r = people_local.streets_near(-12.1191, -77.0349)
        self.assertTrue(r["vias"])
        flat = repr(r).lower()
        for banned in ("dni", "residente", "nombres", "apellido"):
            self.assertNotIn(banned, flat)
        d = people_local.district_stats("150122")
        self.assertTrue(d["found"])
        self.assertTrue(d["piramide_provincia"]["por_decada_nacimiento"])


class Ruc10Test(unittest.TestCase):
    def test_blocked_online(self):
        with mock.patch.dict(os.environ, {"PI_PUBLIC_ACCESS_PASSWORD": "x"}):
            self.assertFalse(companies.natural_allowed())
            self.assertIsNone(companies.ficha("10456789012"))
            with self.assertRaises(PermissionError):
                companies.naturals_in_district("LIMA", "LIMA", "MIRAFLORES")
            r = companies.in_bbox([-77.06, -12.14, -77.0, -12.09], tipo="natural")
            self.assertFalse([i for i in r.get("items", []) if str(i["ruc"]).startswith("10")])
            self.assertIsNone(r.get("natural_geo"))


class GeocoderParseTest(unittest.TestCase):
    def setUp(self):
        import importlib.util
        from pathlib import Path
        spec = importlib.util.spec_from_file_location("geocode_ruc10", Path(__file__).resolve().parents[1] / "scripts" / "geocode_ruc10.py")
        self.g = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(self.g)

    def test_parse(self):
        a = self.g.analiza("AV. MARISCAL OSCAR R. BENAVIDES NRO. 1500 INT. 3")
        self.assertEqual((a["via"], a["numero"]), ("OSCAR R BENAVIDES", 1500))
        a = self.g.analiza("CAL. JUANA CERVANTES MZA. E LTE. 9 JOSE SANTOS ATAHUALPA P.J.")
        self.assertEqual((a["via"], a["mz"], a["lt"], a["sector"]), ("JUANA CERVANTES", "E", "9", "JOSE SANTOS ATAHUALPA"))
        self.assertEqual(self.g.analiza("AV. LOS HEROES-ZONA K NRO. 597")["via"], "")
        self.assertEqual(self.g.analiza("CAL. LORETO 255-257 NRO. 255")["via"], "LORETO")

    def test_output_is_gitignored(self):
        from pathlib import Path
        root = Path(__file__).resolve().parents[1]
        self.assertIn("data/local", (root / ".gitignore").read_text(encoding="utf-8"))
        self.assertIn("data/local", (root / ".dockerignore").read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
