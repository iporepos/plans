# SPDX-License-Identifier: GPL-3.0-or-later
#
# Copyright (C) 2025 The Project Authors
# See pyproject.toml for authors/maintainers.
# See LICENSE for license details.
"""
Unit tests for the ``project`` module.

Features
--------
The test suite verifies that:

* ``load_project()`` on a folder without a project file creates the file,
  keeps existing files and returns a usable project.
* ``get_basins()`` lists only basin folders holding a basin map.

Projects are built in one temporary folder per test class.

"""
# IMPORTS
# ***********************************************************************
# import modules from other libs

# Native imports
# =======================================================================
import unittest
import shutil, tempfile
from pathlib import Path

# ... {develop}

# Project-level imports
# =======================================================================
from plans.project import load_project

# ... {develop}


# CLASSES
# ***********************************************************************


class TestLoadProject(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.folder_base = Path(tempfile.mkdtemp(prefix="plans_test_project_"))

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.folder_base, ignore_errors=True)

    def test_without_project_file(self):
        # a bare folder holding one user file
        folder = self.folder_base / "bare"
        (folder / "data").mkdir(parents=True)
        file_user = folder / "data" / "notes.txt"
        file_user.write_text("keep me")

        p = load_project(project_folder=folder)

        self.assertTrue((folder / "data" / "project_info.csv").is_file())
        self.assertEqual(file_user.read_text(), "keep me")
        self.assertEqual(p.name, "bare")
        self.assertEqual(Path(p.folder_root).resolve(), folder.resolve())

        # loads again from the new file
        p = load_project(project_folder=folder)
        self.assertEqual(p.name, "bare")

    def test_get_basins(self):
        folder = self.folder_base / "basins"
        folder_basins = folder / "data" / "basins"
        for name in ["main", "upper", "empty"]:
            (folder_basins / name).mkdir(parents=True)
        (folder_basins / "main" / "basin.tif").write_bytes(b"")
        (folder_basins / "upper" / "basin.tif").write_bytes(b"")
        (folder_basins / "notes.txt").write_text("stray file")

        p = load_project(project_folder=folder)

        self.assertEqual(p.get_basins(), ["main", "upper"])


# SCRIPT
# ***********************************************************************

if __name__ == "__main__":
    unittest.main()
