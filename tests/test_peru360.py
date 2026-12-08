"""Perú 360: overlays, edificios PMTiles, empresas (solo RUC 20), ruta y objetivo simulado — sin red."""
import json
import re
import unittest
from pathlib import Path
from unittest import mock

from peru_intel.analytics import companies
from peru_intel.map import buildings, overlays
from peru_intel.simulation import sim_target
from peru_intel.sources.catalog import BY_ID

ROOT = Path(__file__).resolve().parents[1]
P360 = ROOT / "apps" / "web" / "data" / "peru360"


class OverlaysTest(unittest.TestCase):
    def test_catalog_has_source_and_template(self):
        c = overlays.catalog()
        items = c["items"] if isinstance(c, dict) else c
        self.assertGreaterEqual(len(items), 20)
        for it in items:
            self.assertIn(it["source_id"], BY_ID, it["id"])
            self.assertTrue(it["tiles"].endswith("/{z}/{x}/{y}.png"))

    def test_unknown_overlay_rejected(self):
        with self.assertRaises((KeyError, ValueError)):
            overlays.tile("no_existe", 5, 9, 16)


class BuildingsTest(unittest.TestCase):
    def test_hilbert_tile_ids(self):
        self.assertEqual(buildings.zxy_to_id(0, 0, 0), 0)
        self.assertEqual(buildings.zxy_to_id(1, 0, 0), 1)
        ids = {buildings.zxy_to_id(2, x, y) for x in range(4) for y in range(4)}
        self.assertEqual(ids, set(range(5, 21)))

    def test_varint(self):
        self.assertEqual(buildings._varint(bytes([0xAC, 0x02]), 0), (300, 2))


class CompaniesTest(unittest.TestCase):
    def test_only_legal_entities(self):
        for bad in ("10456789012", "1234", "20ABCDEFGHI", "15123456789"):
            self.assertIsNone(companies.ficha(bad), bad)

    def test_ssrf_guard(self):
        for url in ("http://127.0.0.1/", "http://10.0.0.5/", "http://169.254.169.254/latest", "http://localhost:8080/", "file:///etc/passwd"):
            with self.assertRaises(ValueError, msg=url):
                companies._safe_url(url)


class SimTargetTest(unittest.TestCase):
    def test_fake_person_never_looks_like_dni(self):
        for lat, lon in ((-12.05, -77.04), (-3.75, -73.25), (-13.52, -71.97)):
            p = sim_target.fake_person(lat, lon)
            self.assertTrue(p["ficticio"])
            self.assertRegex(p["documento"], r"^SIM-[A-Z2-9]{6}$")
            self.assertIsNone(re.fullmatch(r"\d{8}", p["documento"]))
            self.assertEqual(p, sim_target.fake_person(lat, lon), "determinista")

    def test_target_offline_marks_simulation(self):
        t = sim_target.target(-12.0464, -77.0428, online=False)
        self.assertEqual(t["kind"], "simulacion")
        self.assertIn("FICTICIOS", t["aviso"])
        self.assertEqual(t["direccion"]["fuente"], "Distritos INEI")

    def test_outside_peru_rejected(self):
        with self.assertRaises(ValueError):
            sim_target.target(40.0, -3.0, online=False)


class RouteTest(unittest.TestCase):
    def test_route_falls_back_to_labelled_estimate(self):
        from peru_intel.backend import api
        api._P360_ROUTE_CACHE.clear()
        with mock.patch("peru_intel.sources.harvester.http_get", side_effect=OSError("sin red")):
            r = api._p360_route("-77.03,-12.05", "-77.02,-12.06", "foot")
        self.assertEqual(r["kind"], "estimacion")
        self.assertEqual(len(r["coords"]), 2)
        self.assertGreater(r["km"], 0)
        with self.assertRaises(ValueError):
            api._p360_route("0,0", "1,1", "foot")


class DataFilesTest(unittest.TestCase):
    def test_meta_has_provenance(self):
        meta = json.loads((P360 / "meta.json").read_text(encoding="utf-8"))
        self.assertIn("licen", json.dumps(meta).lower())
        f = json.loads((P360 / "huacas.json").read_text(encoding="utf-8"))
        self.assertEqual(f["f"][:2], ["lon", "lat"])
        self.assertGreater(len(f["r"]), 1000)
        lon, lat = f["r"][0][:2]
        self.assertTrue(-82 < lon < -68 and -19 < lat < 1)


if __name__ == "__main__":
    unittest.main()
