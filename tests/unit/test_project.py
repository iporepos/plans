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
* Catchments are read from ``catchments/`` and ``basins/``; on a duplicate
  name ``catchments/`` wins, with a warning, and ``get_basins()`` is an alias.
* New projects get ``catchments/``; projects with only ``basins/`` keep that layout.
* ``new_project()`` writes ``project_info.toml`` once; loading never rewrites it.
* Name and base folder come from the folder location, not from the file.
* A legacy ``project_info.csv`` loads with a deprecation warning and is not modified.
* If both files exist, the TOML file wins, with a warning.
* The toy project ships a TOML project file without local paths.

Projects are built in one temporary folder per test class.

"""
# IMPORTS
# ***********************************************************************
# import modules from other libs

# Native imports
# =======================================================================
import unittest
import shutil, tempfile, tomllib, warnings
from pathlib import Path

# ... {develop}

# Project-level imports
# =======================================================================
from plans.config import TOY_PROJECT
from plans.project import Project, load_project, new_project

# ... {develop}

# CONSTANTS
# ***********************************************************************

CSV_LEGACY = """field;value
name;oldname
alias;OL
source;old source
description;old description
folder_base;C:/somewhere/else
"""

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

        self.assertTrue((folder / "data" / "project_info.toml").is_file())
        self.assertFalse((folder / "data" / "project_info.csv").exists())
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

    def test_new_project_toml(self):
        new_project(
            specs={
                "folder_base": str(self.folder_base),
                "name": "fresh",
                "alias": "FR",
                "source": 'a "quoted" source',
                "description": "C:\\path\\like text",
            }
        )
        file_toml = self.folder_base / "fresh" / "data" / "project_info.toml"
        text_before = file_toml.read_text(encoding="utf-8")
        with open(file_toml, "rb") as f:
            dc = tomllib.load(f)
        # only user fields are stored
        self.assertEqual(set(dc), {"alias", "source", "description"})
        self.assertEqual(dc["source"], 'a "quoted" source')
        self.assertEqual(dc["description"], "C:\\path\\like text")

        p = load_project(project_folder=self.folder_base / "fresh")
        self.assertEqual(p.alias, "FR")
        self.assertEqual(p.source, 'a "quoted" source')
        self.assertEqual(file_toml.read_text(encoding="utf-8"), text_before)

    def test_moved_project(self):
        # name and base folder follow the folder, not the file
        folder = self.folder_base / "moved"
        (folder / "data").mkdir(parents=True)
        (folder / "data" / "project_info.toml").write_text('alias = "MV"\n')
        p = load_project(project_folder=folder)
        self.assertEqual(p.name, "moved")
        self.assertEqual(Path(p.folder_base).resolve(), self.folder_base.resolve())
        self.assertEqual(p.alias, "MV")
        self.assertEqual(p.source, "")

    def test_legacy_csv(self):
        folder = self.folder_base / "legacy"
        (folder / "data").mkdir(parents=True)
        file_csv = folder / "data" / "project_info.csv"
        file_csv.write_text(CSV_LEGACY)

        with self.assertWarns(DeprecationWarning):
            p = load_project(project_folder=folder)

        self.assertEqual(p.name, "legacy")
        self.assertEqual(Path(p.folder_base).resolve(), self.folder_base.resolve())
        self.assertEqual(p.alias, "OL")
        self.assertEqual(p.source, "old source")
        self.assertEqual(file_csv.read_text(), CSV_LEGACY)
        self.assertFalse((folder / "data" / "project_info.toml").exists())

    def test_toml_wins(self):
        folder = self.folder_base / "both"
        (folder / "data").mkdir(parents=True)
        (folder / "data" / "project_info.csv").write_text(CSV_LEGACY)
        (folder / "data" / "project_info.toml").write_text('alias = "TM"\n')

        with warnings.catch_warnings(record=True) as ls:
            warnings.simplefilter("always")
            p = load_project(project_folder=folder)

        self.assertEqual(p.alias, "TM")
        self.assertTrue(any(w.category is UserWarning for w in ls))
        self.assertFalse(any(w.category is DeprecationWarning for w in ls))

    def test_catchments_and_basins(self):
        folder = self.folder_base / "mixed"
        folder_data = folder / "data"
        for parent, name in [
            ("basins", "main"),
            ("basins", "old"),
            ("catchments", "main"),
            ("catchments", "new"),
        ]:
            (folder_data / parent / name).mkdir(parents=True)
            (folder_data / parent / name / "basin.tif").write_bytes(b"")

        with warnings.catch_warnings(record=True) as ls:
            warnings.simplefilter("always")
            p = load_project(project_folder=folder)
            names = p.get_catchments()
            file_main = p.get_file(title="Basin Area", extras={"basin": "main"})
            file_old = p.get_file(title="Basin Area", extras={"basin": "old"})

        self.assertEqual(names, ["main", "new", "old"])
        self.assertEqual(p.get_basins(), names)
        # duplicate: catchments wins, with a warning
        self.assertEqual(file_main.parent.parent.name, "catchments")
        self.assertTrue(any("main" in str(w.message) for w in ls))
        self.assertEqual(file_old.parent.parent.name, "basins")

    def test_default_catchments_folder(self):
        p = new_project(specs={"folder_base": str(self.folder_base), "name": "layout"})
        folder_data = self.folder_base / "layout" / "data"
        self.assertTrue((folder_data / "catchments" / "main").is_dir())
        self.assertFalse((folder_data / "basins").exists())
        file_basin = p.get_file(title="Basin Area", extras={"basin": "upper"})
        self.assertEqual(file_basin.parent.parent.name, "catchments")

    def test_basins_layout_kept(self):
        # an existing basins project gets no catchments folder
        folder = self.folder_base / "legacy_layout"
        (folder / "data" / "basins" / "main").mkdir(parents=True)
        (folder / "data" / "basins" / "main" / "basin.tif").write_bytes(b"")
        p = load_project(project_folder=folder)
        self.assertFalse((folder / "data" / "catchments").exists())
        self.assertEqual(p.get_catchments(), ["main"])
        file_basin = p.get_file(title="Basin Area", extras={"basin": "upper"})
        self.assertEqual(file_basin.parent.parent.name, "basins")

    def test_toy_project_file(self):
        # read only: loading the toy would add folders inside the package
        folder_data = Path(TOY_PROJECT) / "data"
        self.assertFalse((folder_data / "project_info.csv").exists())
        p = Project(name="toy")
        p.load_project_file(file_input=folder_data / "project_info.toml")
        self.assertEqual(p.alias, "ty")
        text = (folder_data / "project_info.toml").read_text(encoding="utf-8")
        self.assertNotIn("folder_base", text)


# SCRIPT
# ***********************************************************************

if __name__ == "__main__":
    unittest.main()
