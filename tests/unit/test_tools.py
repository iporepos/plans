# SPDX-License-Identifier: GPL-3.0-or-later
#
# Copyright (C) 2025 The Project Authors
# See pyproject.toml for authors/maintainers.
# See LICENSE for license details.
"""
Unit tests for the ``tools`` subpackage.

Features
--------
The test suite verifies that:

* Standalone tools read TOML and JSON config files into the same dictionary.
* ``load_config()`` of the template validates a TOML config and fills defaults.
* ``analysis_sav`` computes the cell area from the DEM when it is not given.
* On a copy of the toy project, ``demo``, ``analysis_dto`` and
  ``analysis_lulc_series`` run through ``Project.run_*()``, exit cleanly and
  keep their key output values. This is a safety net for refactoring the tools.

Config files and the toy copy live in one temporary folder per test class.
The toy tools run in parallel, without views, to keep the suite fast.

"""
# IMPORTS
# ***********************************************************************
# import modules from other libs

# Native imports
# =======================================================================
import unittest
import json, logging, shutil, tempfile
from pathlib import Path

# ... {develop}

# External imports
# =======================================================================
import numpy as np
import pandas as pd
import rasterio

# ... {develop}

# Project-level imports
# =======================================================================
from plans.config import TOY_PROJECT
from plans.project import load_project
from plans.tools import analysis_sav, analysis_spatial_normals, template

# ... {develop}

# CONSTANTS
# ***********************************************************************

CONFIG_TOML = """# comments are allowed in TOML
output = "C:/data/run1"
label = "catchment_v1"
climate = "era5.csv"
views = true
stages = [1.0, 2.5]
"""

CONFIG_DICT = {
    "output": "C:/data/run1",
    "label": "catchment_v1",
    "climate": "era5.csv",
    "views": True,
    "stages": [1.0, 2.5],
}

# CLASSES
# ***********************************************************************


class TestStandaloneConfig(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.folder = Path(tempfile.mkdtemp(prefix="plans_test_tools_"))
        cls.file_toml = cls.folder / "config.toml"
        cls.file_toml.write_text(CONFIG_TOML)
        cls.file_json = cls.folder / "config.json"
        cls.file_json.write_text(json.dumps(CONFIG_DICT))

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.folder, ignore_errors=True)

    def test_toml_and_json_match(self):
        for module in [template, analysis_sav, analysis_spatial_normals]:
            with self.subTest(tool=module.__name__):
                self.assertEqual(
                    module.read_config_file(file_config=self.file_toml), CONFIG_DICT
                )
                self.assertEqual(
                    module.read_config_file(file_config=self.file_json), CONFIG_DICT
                )

    def test_template_load_config(self):
        cfg_toml = template.load_config(file_config=self.file_toml)
        cfg_json = template.load_config(file_config=self.file_json)
        self.assertEqual(cfg_toml, cfg_json)
        # defaults filled for omitted keys
        self.assertIsNone(cfg_toml["lulc"])
        self.assertFalse(cfg_toml["verbose"])


class TestSAVCellArea(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.folder = Path(tempfile.mkdtemp(prefix="plans_test_sav_"))
        file_dem = Path(TOY_PROJECT) / "data" / "topo" / "dem.tif"
        file_aoi = Path(TOY_PROJECT) / "data" / "basins" / "main" / "basin.tif"
        with rasterio.open(file_dem) as r:
            z_min = float(np.nanmin(r.read(1, masked=True)))
        cls.cfg_base = {
            "output": str(cls.folder),
            "label": "toy",
            "dem": str(file_dem),
            "aoi": str(file_aoi),
            "stage_min": z_min + 1.0,
            "stage_max": z_min + 4.0,
            "stage_step": 1.0,
            "views": False,
            "export_rasters": False,
            "make_gif": False,
        }
        cls.logger = logging.getLogger("test_sav")

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.folder, ignore_errors=True)

    def run_sav(self, extra):
        file_config = self.folder / "config.json"
        file_config.write_text(json.dumps({**self.cfg_base, **extra}))
        cfg = analysis_sav.load_config(file_config=file_config)
        loaded = analysis_sav.load_data(cfg, self.logger)
        return analysis_sav.process_data(loaded, cfg, self.logger)["df"]

    def test_cell_area_from_dem(self):
        # toy DEM has 30 m cells
        df_auto = self.run_sav(extra={})
        df_given = self.run_sav(extra={"cell_area_m2": 900.0})
        self.assertGreater(df_auto["Area_m2"].max(), 0)
        pd.testing.assert_frame_equal(df_auto, df_given)


class TestToyTools(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.folder = Path(tempfile.mkdtemp(prefix="plans_test_toy_"))
        shutil.copytree(TOY_PROJECT, cls.folder / "toy")
        cls.project = load_project(project_folder=cls.folder / "toy")
        cls.project.verbose = False
        # start all tools, then wait
        cls.runs = {
            "demo": cls.project.run_demo(),
            "dto": cls.project.run_analysis_dto(include_views=False, use_basin="main"),
            "lulc_series": cls.project.run_analysis_lulc_series(
                lulc_scenario="observed", include_views=False, use_basin="main"
            ),
        }
        cls.exit_codes = {k: v[0].wait(timeout=600) for k, v in cls.runs.items()}
        cls.folders_run = {k: Path(v[1]) for k, v in cls.runs.items()}

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.folder, ignore_errors=True)

    def test_exit_codes(self):
        for k, code in self.exit_codes.items():
            with self.subTest(tool=k):
                self.assertEqual(code, 0)
                self.assertTrue((self.folders_run[k] / "logs.txt").is_file())

    def test_demo(self):
        df = pd.read_csv(self.folders_run["demo"] / "demo_output.csv", sep=";")
        self.assertGreater(len(df), 0)

    def test_dto(self):
        with rasterio.open(self.folders_run["dto"] / "dto.tif") as r:
            grid = r.read(1).astype(float)
            grid[grid == r.nodata] = np.nan
        # cells of the main catchment
        self.assertEqual(int(np.isfinite(grid).sum()), 3383)
        self.assertAlmostEqual(float(np.nanmax(grid)), 4301.03, delta=0.01)
        self.assertAlmostEqual(float(np.nanmean(grid)), 2638.98, delta=0.01)

    def test_lulc_series(self):
        df = pd.read_csv(self.folders_run["lulc_series"] / "lulc_series.csv", sep=";")
        df_area = df.groupby("datetime")["area_m2"].sum()
        self.assertEqual(
            list(df_area.index), ["1985-01-01", "2020-01-01", "2021-01-01"]
        )
        # every map covers the whole main catchment
        for v in df_area.values:
            self.assertAlmostEqual(v, 3044700.0)


# SCRIPT
# ***********************************************************************

if __name__ == "__main__":
    unittest.main()
