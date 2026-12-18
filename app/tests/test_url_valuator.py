from __future__ import annotations

import sys
import unittest
from pathlib import Path
from unittest.mock import patch

import joblib
import pandas as pd

APP_DIR = Path(__file__).resolve().parents[1]
PROJECT_ROOT = APP_DIR.parent
MODEL_DIR = PROJECT_ROOT / "model_gia_thue"
sys.path.insert(0, str(APP_DIR))
sys.path.insert(0, str(MODEL_DIR))

import rental_models  # noqa: E402
from dashboard import _verdict_for_ratio  # noqa: E402
from url_valuator import CafeLandError, fetch_cafeland_listing, parse_listing_html  # noqa: E402


class CafeLandValuatorTests(unittest.TestCase):
    def test_rejects_non_cafeland_urls_before_dns_or_http(self) -> None:
        invalid_urls = (
            "http://nhadat.cafeland.vn/tin.html",
            "https://cafeland.vn/tin.html",
            "https://nhadat.cafeland.vn.evil.example/tin.html",
            "https://user@nhadat.cafeland.vn/tin.html",
            "https://nhadat.cafeland.vn:8443/tin.html",
        )
        with (
            patch("url_valuator._public_addresses") as resolve,
            patch("requests.Session.get") as get,
        ):
            for url in invalid_urls:
                with self.subTest(url=url), self.assertRaises(CafeLandError):
                    fetch_cafeland_listing(url)
            resolve.assert_not_called()
            get.assert_not_called()

    def test_fixture_provenance_prediction_and_verdict(self) -> None:
        fixture_path = APP_DIR / "tests" / "fixtures" / "cafeland_listing.html"
        result = parse_listing_html(fixture_path.read_text(encoding="utf-8"))
        serialized = repr(result)

        self.assertNotIn("Người đăng bí mật", serialized)
        self.assertNotIn("0901234567", serialized)
        self.assertNotIn("private@example.test", serialized)
        self.assertTrue(result["auto_valuation_ready"])
        self.assertEqual(result["gia_rao"], 4.5)
        self.assertEqual(result["features"]["dien_tich_m2"], 25.0)
        self.assertEqual(result["features"]["quan_huyen"], "Quận 7")
        self.assertEqual(
            result["provenance"]["has_gac_lung"]["status"], "extracted"
        )
        self.assertEqual(
            result["provenance"]["has_may_lanh"]["status"], "extracted"
        )
        self.assertEqual(
            result["provenance"]["has_wc_rieng"]["status"], "extracted"
        )
        self.assertEqual(
            result["provenance"]["so_toilet"]["status"], "default_imputed"
        )

        features = result["features"]
        frame = pd.DataFrame([features])
        validated = rental_models.validate(frame)
        for bundle_name in ("lightgbm_existing", "extratrees_new"):
            bundle = joblib.load(MODEL_DIR / "models" / f"{bundle_name}.joblib")
            prediction = rental_models.predict(bundle, validated).iloc[0]
            self.assertLessEqual(prediction["lower_90"], prediction["prediction"])
            self.assertLessEqual(prediction["prediction"], prediction["upper_90"])
            ratio = result["gia_rao"] / prediction["prediction"]
            verdict = _verdict_for_ratio(ratio)
            self.assertIn(
                verdict,
                {"Thấp hơn dự báo", "Quanh mức dự báo", "Cao hơn dự báo"},
            )

    def test_dashboard_verdict_ratio_boundaries(self) -> None:
        self.assertEqual(_verdict_for_ratio(0.80), "Thấp hơn dự báo")
        self.assertEqual(_verdict_for_ratio(0.81), "Quanh mức dự báo")
        self.assertEqual(_verdict_for_ratio(1.24), "Quanh mức dự báo")
        self.assertEqual(_verdict_for_ratio(1.25), "Cao hơn dự báo")

    def test_out_of_scope_price_and_area_block_auto_valuation(self) -> None:
        fixture_path = APP_DIR / "tests" / "fixtures" / "cafeland_listing.html"
        markup = fixture_path.read_text(encoding="utf-8")
        markup = markup.replace("4.5 triệu/tháng", "45 triệu/tháng")
        markup = markup.replace("25 m²", "400 m²")
        result = parse_listing_html(markup)
        warning_codes = {item["code"] for item in result["warnings"]}
        self.assertIn("price_out_of_range", warning_codes)
        self.assertIn("area_out_of_range", warning_codes)
        self.assertFalse(result["auto_valuation_ready"])

    def test_ambiguous_ac_regex_is_marked_in_provenance(self) -> None:
        fixture_path = APP_DIR / "tests" / "fixtures" / "cafeland_listing.html"
        markup = fixture_path.read_text(encoding="utf-8").replace("máy lạnh", "AC")
        result = parse_listing_html(markup)
        note = result["provenance"]["has_may_lanh"]["note"]
        self.assertIn("chuỗi con 'ac'", note)

    def test_private_dns_address_is_rejected(self) -> None:
        with patch(
            "url_valuator.socket.getaddrinfo",
            return_value=[(None, None, None, None, ("127.0.0.1", 443))],
        ):
            with self.assertRaises(CafeLandError):
                fetch_cafeland_listing("https://nhadat.cafeland.vn/tin.html")


if __name__ == "__main__":
    unittest.main()
