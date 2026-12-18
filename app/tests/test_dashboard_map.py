from __future__ import annotations

import sys
import unittest
from pathlib import Path

APP_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(APP_DIR))

from dashboard import _geojson_for_plotly  # noqa: E402


def _signed_area(ring: list[list[float]]) -> float:
    return sum(
        point[0] * next_point[1] - next_point[0] * point[1]
        for point, next_point in zip(ring, ring[1:])
    ) / 2


class PlotlyGeoJSONTests(unittest.TestCase):
    def test_normalizes_outer_and_hole_winding_without_mutating_source(self) -> None:
        outer_clockwise = [[0, 0], [0, 4], [4, 4], [4, 0], [0, 0]]
        hole_counterclockwise = [[1, 1], [3, 1], [3, 3], [1, 3], [1, 1]]
        source = {
            "type": "FeatureCollection",
            "features": [
                {
                    "type": "Feature",
                    "properties": {"name": "sample"},
                    "geometry": {
                        "type": "Polygon",
                        "coordinates": [outer_clockwise, hole_counterclockwise],
                    },
                }
            ],
        }

        normalized = _geojson_for_plotly(source)
        rings = normalized["features"][0]["geometry"]["coordinates"]

        self.assertLess(_signed_area(rings[0]), 0)
        self.assertGreater(_signed_area(rings[1]), 0)
        self.assertLess(_signed_area(outer_clockwise), 0)
        self.assertGreater(_signed_area(hole_counterclockwise), 0)
