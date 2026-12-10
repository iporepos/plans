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

Config files are written in one temporary folder per test class.

"""
# IMPORTS
# ***********************************************************************
# import modules from other libs

# Native imports
# =======================================================================
import unittest
import json, shutil, tempfile
from pathlib import Path

# ... {develop}

# Project-level imports
# =======================================================================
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


# SCRIPT
# ***********************************************************************

if __name__ == "__main__":
    unittest.main()
