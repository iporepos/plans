# SPDX-License-Identifier: GPL-3.0-or-later
#
# Copyright (C) 2025 The Project Authors
# See pyproject.toml for authors/maintainers.
# See LICENSE for license details.
"""
Tests for areas of categorical rasters.
"""
import unittest

import numpy as np
from plans.datasets.spatial import AOI


class FakeCRS:
    """
    A CRS, without the need of the database of PROJ.
    """

    def __init__(self, is_geographic=False):
        self.is_geographic = is_geographic
        self.is_projected = not is_geographic
        # rasterio reports "unknown" for geographic CRS
        self.linear_units = "unknown" if is_geographic else "metre"


def make_aoi(cellsize, is_geographic=False):
    aoi = AOI()
    aoi.set_raster_metadata(
        metadata={
            "ncols": 3,
            "nrows": 2,
            "xllcorner": 0.0,
            "yllcorner": 0.0,
            "cellsize": cellsize,
            "NODATA_value": 0,
            "crs": FakeCRS(is_geographic=is_geographic),
        }
    )
    # three AOI cells; 2 is not a valid AOI value, so it counts as outside
    aoi.set_data(grid=np.array([[1, 1, 1], [2, 0, 0]]))
    aoi.update()
    return aoi


class TestAOIArea(unittest.TestCase):

    def test_projected(self):
        self.assertAlmostEqual(make_aoi(cellsize=30.0).area, 3 * 900.0)

    def test_geographic(self):
        expected = 3 * (0.001 * 111111) ** 2
        self.assertAlmostEqual(
            make_aoi(cellsize=0.001, is_geographic=True).area, expected
        )

    def test_matches_get_areas(self):
        aoi = make_aoi(cellsize=30.0)
        df = aoi.get_areas()
        self.assertAlmostEqual(df.loc[df["id"] == 1, "area_m2"].iloc[0], aoi.area)


if __name__ == "__main__":
    unittest.main()
