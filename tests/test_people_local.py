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


if __name__ == "__main__":
    unittest.main()
