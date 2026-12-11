# SPDX-License-Identifier: GPL-3.0-or-later
#
# Copyright (C) 2025 The Project Authors
# See pyproject.toml for authors/maintainers.
# See LICENSE for license details.
"""
Unit tests for the ``TimeSeries`` class.

This module validates the behavior of ``TimeSeries`` using small in-memory
series (no files are written).

Features
--------
The test suite verifies that:

* ``standardize`` builds a regular grid at day resolution, padding sub-daily
  series to whole days without spilling into the next day.
* ``interpolate_gaps`` fills small gaps without losing the edge values.
* ``get_trend`` works on yearly or coarser steps with gaps, in units per year,
  and raises on sub-yearly steps.
* ``get_coverage`` and ``get_normal`` return known values.
* ``get_anomaly`` matches calendar-month, brute-force and single normals,
  removes an hourly cycle and rejects bad windows.
* ``get_anomaly_series`` gives a plain series with the plot presets.
* ``view_anomaly`` draws the line by side, the zero line and the mean.
* ``get_standard_index`` of water balance series fits by scale, keeps and
  applies the stored fits, also through a JSON file.
* ``view_standard_index`` and the SPI and SRI wrappers.
* ``DischargeSeries.to_streamflow`` converts by interval.
* Series, histogram and CDF share the y limits, and mean lines are dashed gray.
* Threshold highlights fill exactly to the crossings, follow steps, keep gaps
  and check their specs.

"""
# IMPORTS
# ***********************************************************************
# import modules from other libs

# Native imports
# =======================================================================
import os
import tempfile
import unittest

# ... {develop}

# External imports
# =======================================================================
import matplotlib.pyplot as plt
import matplotlib.collections as mcollections
import matplotlib.colors as mcolors
import matplotlib.dates as mdates
import numpy as np
import pandas as pd

# ... {develop}

# Project-level imports
# =======================================================================
from plans import viewer
from plans.datasets import (
    AETSeries,
    DischargeSeries,
    PETSeries,
    RainSeries,
    StreamflowSeries,
    TemperatureSeries,
    TimeSeries,
)

# ... {develop}


# CONSTANTS
# ***********************************************************************
# define constants in uppercase

# ... {develop}

# FUNCTIONS
# ***********************************************************************


def make_series(dates):
    """
    Make a ``TimeSeries`` with ones on the given dates.
    """
    ts = TimeSeries(name="TestTS", alias="TS")
    df = pd.DataFrame({"datetime": dates, "v": np.ones(len(dates))})
    ts.set_data(input_df=df, input_dtfield="datetime", input_varfield="v")
    return ts


# CLASSES
# ***********************************************************************


class TestTimeSeries(unittest.TestCase):

    def get_gap_series(self, cls, dropnan):
        # daily series without values in March
        vct_dates = pd.date_range(start="2020-01-01", end="2020-06-30", freq="D")
        vct_values = np.ones(len(vct_dates))
        is_march = (vct_dates >= "2020-03-01") & (vct_dates <= "2020-03-31")
        vct_values[is_march] = np.nan
        ts = cls(name="Gap")
        ts.set_data(
            input_df=pd.DataFrame({"datetime": vct_dates, "x": vct_values}),
            input_dtfield="datetime",
            input_varfield="x",
            dropnan=dropnan,
        )
        return ts

    def test_standardize_keeps_gaps(self):
        for cls in [RainSeries, TemperatureSeries]:
            for dropnan in [True, False]:
                with self.subTest(cls=cls.__name__, dropnan=dropnan):
                    ts = self.get_gap_series(cls=cls, dropnan=dropnan)
                    ts.standardize()
                    vct = ts.data[ts.varfield]
                    self.assertEqual(vct.isna().sum(), 31)
                    self.assertEqual((vct == 0).sum(), 0)

    def test_scale_up_keeps_gaps(self):
        for dropnan in [True, False]:
            for bad_max in [0, 100]:
                with self.subTest(dropnan=dropnan, bad_max=bad_max):
                    ts = self.get_gap_series(cls=RainSeries, dropnan=dropnan)
                    ts.scale_up(freq="MS", bad_max=bad_max, inplace=True)
                    vct = ts.data[ts.varfield].values
                    self.assertTrue(np.isnan(vct[2]))
                    self.assertEqual(vct[0], 31)

    def test_gaps_stay_after_set_data(self):
        ts = self.get_gap_series(cls=TimeSeries, dropnan=False)
        ts_default = TimeSeries(name="Default")
        ts_default.set_data(
            input_df=ts.data, input_dtfield=ts.dtfield, input_varfield=ts.varfield
        )
        self.assertEqual(ts_default.data[ts.varfield].isna().sum(), 31)

    def test_reads_leave_series(self):
        # missing timestamps, and the gaps still found
        ts = self.get_gap_series(cls=TimeSeries, dropnan=True)
        ts.view_specs["color"] = "tab:green"
        df_before = ts.data.copy()
        df_epochs = ts.get_epochs()
        df_interp = ts.interpolate_gaps(inplace=False)
        ts.update_epochs_stats()
        pd.testing.assert_frame_equal(ts.data, df_before)
        self.assertFalse(ts.is_standard)
        self.assertEqual(ts.view_specs["color"], "tab:green")
        self.assertEqual((df_epochs[ts.epochs_id_field] == 0).sum(), 31)
        self.assertEqual(len(df_interp), len(df_epochs))
        self.assertEqual(ts.epochs_n, 2)

    def test_update_keeps_user_specs(self):
        ts = self.get_gap_series(cls=RainSeries, dropnan=False)
        s_title = ts.view_specs["title"]
        ts.view_specs["color"] = "tab:green"
        ts.view_specs["range"] = [0, 5]
        ts.name = "Other"
        ts.standardize()
        self.assertEqual(ts.view_specs["color"], "tab:green")
        self.assertEqual(ts.view_specs["range"], [0, 5])
        # the defaults still follow the object
        self.assertNotEqual(ts.view_specs["title"], s_title)

    def test_update_refreshes_default_limits(self):
        ts = self.get_gap_series(cls=TimeSeries, dropnan=False)
        ts.data[ts.varfield] = ts.data[ts.varfield] * 10
        ts.update()
        self.assertEqual(ts.view_specs["ymax"], 10)

    def test_interpolate_inplace_standardizes(self):
        ts = self.get_gap_series(cls=TimeSeries, dropnan=True)
        n_size = len(ts.data)
        ts.interpolate_gaps(inplace=True)
        self.assertTrue(ts.is_standard)
        self.assertEqual(len(ts.data), n_size + 31)

    def test_set_data_resets_standard(self):
        ts = self.get_gap_series(cls=TimeSeries, dropnan=False)
        ts.standardize()
        df = ts.data.copy()
        ts.set_data(input_df=df, input_dtfield=ts.dtfield, input_varfield=ts.varfield)
        self.assertFalse(ts.is_standard)

    def test_fit_rejects_gaps(self):
        ts = self.get_gap_series(cls=TimeSeries, dropnan=False)
        with self.assertRaises(ValueError):
            ts.fit()

    def get_generated(self):
        ts = TimeSeries(name="Generated")
        ts.generate(start="2015-01-01", end="2019-12-31", seed=1, inplace=True)
        return ts

    def get_fig(self, ts, layout):
        ts.view_specs["layout"] = layout
        fig = ts.view(show=False, return_fig=True)
        self.addCleanup(plt.close, fig)
        fig.canvas.draw()
        return fig

    def test_y_title_only_on_data_panel(self):
        ax_data, ax_hist, ax_cdf = self.get_fig(
            ts=self.get_generated(), layout="mini"
        ).get_axes()
        self.assertNotEqual(ax_data.get_ylabel(), "")
        self.assertEqual(ax_hist.get_ylabel(), "")
        self.assertEqual(ax_cdf.get_ylabel(), "")

    def test_side_panels_have_same_width(self):
        ts = self.get_generated()
        for layout in ["full", "mini"]:
            with self.subTest(layout=layout):
                _, ax_hist, ax_cdf = self.get_fig(ts=ts, layout=layout).get_axes()
                self.assertAlmostEqual(
                    ax_hist.get_position().width, ax_cdf.get_position().width
                )

    def test_shallow_titles_are_stacked(self):
        fig = self.get_fig(ts=self.get_generated(), layout="simple-shallow")
        box_title = fig.get_axes()[0]._left_title.get_window_extent()
        self.assertLess(box_title.y1, fig._suptitle.get_window_extent().y0)

    def test_time_axis_defaults(self):
        ts = self.get_generated()
        ax = self.get_fig(ts=ts, layout="simple").get_axes()[0]
        self.assertEqual(len(ax.get_xticks()), 5)
        vct_num = mdates.date2num([ts.start, ts.end])
        delta = 0.05 * (vct_num[1] - vct_num[0])
        np.testing.assert_allclose(
            ax.get_xlim(), [vct_num[0] - delta, vct_num[1] + delta]
        )

    def test_range_x_has_no_padding(self):
        ts = self.get_generated()
        ls_range = [pd.Timestamp("2016-01-01"), pd.Timestamp("2017-01-01")]
        ts.view_specs["range_x"] = ls_range
        ax = self.get_fig(ts=ts, layout="simple").get_axes()[0]
        np.testing.assert_allclose(ax.get_xlim(), mdates.date2num(ls_range))

    def test_epochs_layout(self):
        ts = self.get_gap_series(cls=TimeSeries, dropnan=True)
        df_before = ts.data.copy()
        fig = self.get_fig(ts=ts, layout="epochs")
        ax, ax_legend = fig.get_axes()
        # two epochs on the series panel, and the list on the side
        self.assertEqual(len(ax.get_lines()), 2)
        ls_labels = [t.get_text() for t in ax_legend.get_legend().get_texts()]
        self.assertListEqual(ls_labels, ["Gaps", "Epoch 1", "Epoch 2"])
        pd.testing.assert_frame_equal(ts.data, df_before)

    def test_decompose(self):
        ts = self.get_generated()
        df_before = ts.data.copy()
        df = ts.decompose()
        vct_sum = df["trend"] + df["cycle"] + df["remainder"]
        np.testing.assert_allclose(vct_sum, ts.data[ts.varfield])
        pd.testing.assert_frame_equal(ts.data, df_before)

    def test_decompose_rejects_gaps(self):
        ts = self.get_gap_series(cls=TimeSeries, dropnan=False)
        with self.assertRaises(ValueError):
            ts.decompose(params=self.get_generated().fit())

    def test_decompose_moves_params(self):
        # the same parts for the same dates, whatever the origin of the parameters
        ts = self.get_generated()
        params = ts.fit()
        df_new = ts.generate(start="2017-01-01", end="2017-12-31", seed=2)
        ts_new = TimeSeries(name="New")
        ts_new.set_data(
            input_df=df_new, input_dtfield=ts.dtfield, input_varfield=ts.varfield
        )
        df_all = ts.decompose(params=params).set_index(ts.dtfield)
        df = ts_new.decompose(params=params).set_index(ts.dtfield)
        np.testing.assert_allclose(
            df["trend"], df_all.loc[df.index, "trend"], atol=1e-6
        )

    def get_hourly_gaps(self):
        # small gap, large gap and a large gap at the end
        vct_dates = pd.date_range(start="2020-01-01", periods=200, freq="h")
        vct_values = np.arange(200.0)
        vct_values[50:52] = np.nan
        vct_values[100:120] = np.nan
        vct_values[180:] = np.nan
        ts = TimeSeries(name="Gaps")
        ts.set_data(
            input_df=pd.DataFrame({"datetime": vct_dates, "x": vct_values}),
            input_dtfield="datetime",
            input_varfield="x",
        )
        return ts

    def test_gap_at_the_end_is_not_filled(self):
        ts = self.get_hourly_gaps()
        df = ts.interpolate_gaps(inplace=False)
        s_filled = df[f"{ts.varfield}_interpolation"]
        self.assertTrue(s_filled.iloc[180:].isna().all())
        self.assertTrue((ts.get_epochs()[ts.epochs_id_field].iloc[180:] == 0).all())

    def test_edges_are_not_extrapolated(self):
        # last two records are missing, which is below the gap size
        ts = self.get_hourly_gaps()
        ts.data.loc[120:, ts.varfield] = np.arange(120.0, 200.0)
        ts.data.loc[198:, ts.varfield] = np.nan
        df = ts.interpolate_gaps(inplace=False)
        self.assertTrue(df[f"{ts.varfield}_interpolation"].iloc[198:].isna().all())

    def test_flag_marks_only_filled_records(self):
        ts = self.get_hourly_gaps()
        df = ts.interpolate_gaps(inplace=False)
        self.assertListEqual(list(df.index[df["is_interpolation"] == 1]), [50, 51])
        np.testing.assert_allclose(
            df[f"{ts.varfield}_interpolation"].iloc[50:52], [50, 51]
        )

    def test_epochs_layout_shows_small_gaps(self):
        ts = self.get_hourly_gaps()
        ax = self.get_fig(ts=ts, layout="epochs").get_axes()[0]
        coll = ax.collections[-1]
        self.assertGreater(coll.get_linewidth()[0], 0)
        # one area for each run of missing records
        self.assertEqual(len(coll.get_paths()), 2)

    def test_generate_returns_dataframe(self):
        ts = TemperatureSeries(name="Sim")
        df = ts.generate(start="2000-01-01", end="2000-12-31", seed=1)
        self.assertIsNone(ts.data)
        self.assertListEqual(list(df.columns), [ts.dtfield, ts.varfield])
        self.assertEqual(len(df), 366)

    def test_generate_inplace(self):
        ts = TemperatureSeries(name="Sim")
        output = ts.generate(start="2000-01-01", end="2000-12-31", seed=1, inplace=True)
        self.assertIsNone(output)
        self.assertEqual(len(ts.data), 366)
        self.assertEqual(ts.dtfreq, "D")

    def test_generate_seed(self):
        ts = TimeSeries()
        kwargs = {"start": "2000-01-01", "end": "2001-12-31"}
        a = ts.generate(seed=1, **kwargs)[ts.varfield].values
        b = ts.generate(seed=1, **kwargs)[ts.varfield].values
        c = ts.generate(seed=2, **kwargs)[ts.varfield].values
        np.testing.assert_array_equal(a, b)
        self.assertFalse(np.array_equal(a, c))

    def test_generate_specs_by_step(self):
        # the season follows the calendar at any step, and the specs can be edited
        ts = TemperatureSeries()
        ts.generator_specs.update(
            {"remainder_sd": 0.0, "peak_day": 200, "change_per_year": 0}
        )
        for freq, tolerance in [("D", 1), ("7D", 7), ("MS", 31)]:
            with self.subTest(freq=freq):
                df = ts.generate(start="2001-03-10", end="2002-03-09", freq=freq)
                peak = df.loc[df[ts.varfield].idxmax(), ts.dtfield]
                self.assertLessEqual(abs(peak.dayofyear - 200), tolerance)
                self.assertAlmostEqual(df[ts.varfield].max(), 28.0, delta=0.5)

    def test_generate_memory_by_step(self):
        ts = TimeSeries()
        for freq, step_days in [("D", 1.0), ("h", 1 / 24)]:
            with self.subTest(freq=freq):
                params = ts._get_generator_params(
                    start=pd.Timestamp("2000-01-01"), freq=freq, n=10
                )
                self.assertAlmostEqual(params["phi"], np.exp(-step_days / 5.0))

    def test_generate_sum_scales_with_step(self):
        # variables aggregated by sum are given per day
        ts = RainSeries()
        ts.generator_specs["remainder_sd"] = 0.0
        kwargs = {"start": "2000-01-01", "end": "2019-12-31"}
        daily = ts.generate(freq="D", **kwargs)[ts.varfield]
        monthly = ts.generate(freq="MS", **kwargs)[ts.varfield]
        self.assertAlmostEqual(monthly.mean() / daily.mean(), 365.2425 / 12, delta=0.1)

    def test_generate_floor(self):
        for ts in [RainSeries(), DischargeSeries()]:
            with self.subTest(name=type(ts).__name__):
                ts.generator_specs["remainder_sd"] = 50.0
                df = ts.generate(start="2000-01-01", end="2000-12-31", seed=1)
                self.assertEqual(df[ts.varfield].min(), 0.0)
        # no floor by default
        ts = TimeSeries()
        ts.generator_specs["remainder_sd"] = 50.0
        df = ts.generate(start="2000-01-01", end="2000-12-31", seed=1)
        self.assertLess(df[ts.varfield].min(), 0.0)

    def test_generate_errors(self):
        ts = TimeSeries()
        with self.assertRaises(ValueError):
            ts.generate(start="2000-01-01", end="2010-01-01", freq="YS")
        with self.assertRaises(ValueError):
            ts.generate(start="2001-01-01", end="2000-01-01")
        params = {"freq": "MS"}
        with self.assertRaises(ValueError):
            ts.generate(start="2000-01-01", end="2001-01-01", freq="D", params=params)

    def test_fit_recovery(self):
        ts = TemperatureSeries()
        ts.generate(start="2000-01-01", end="2019-12-31", seed=1, inplace=True)
        before = ts.data.copy()
        params = ts.fit()
        pd.testing.assert_frame_equal(ts.data, before)
        self.assertEqual(params["freq"], "D")
        self.assertEqual(params["origin"], "2000-01-01 00:00:00")
        self.assertAlmostEqual(params["amplitude"], 10.0, delta=0.5)
        self.assertAlmostEqual(params["phi"], np.exp(-1 / 3.0), delta=0.03)
        # peak of the season at day 15 of the year
        self.assertAlmostEqual(params["phase"], 14.0, delta=2.0)

    def test_fit_measures_step(self):
        # dtfreq labels this data as hourly, while its step is 3 hours
        ts = TimeSeries()
        ts.generate(
            start="2000-01-01", end="2003-12-31", freq="3h", seed=1, inplace=True
        )
        self.assertEqual(ts.dtfreq, "h")
        params = ts.fit()
        self.assertEqual(params["freq"], "3h")
        self.assertAlmostEqual(params["period"], 365.2425 * 8)

    def test_fit_three_years(self):
        # three non-leap years are slightly under 3 cycles of 365.2425 days
        ts = TimeSeries()
        ts.generate(start="2001-01-01", end="2003-12-31", seed=1, inplace=True)
        self.assertEqual(len(ts.data), 1095)
        self.assertEqual(ts.fit()["freq"], "D")

    def test_fit_errors(self):
        with self.assertRaises(ValueError):
            TimeSeries().fit()
        # rows dropped by set_data leave no NaN behind, only a jump in the timestamps
        for freq in ["D", "MS"]:
            with self.subTest(freq=freq):
                ts = TimeSeries()
                ts.generate(
                    start="2000-01-01",
                    end="2009-12-31",
                    freq=freq,
                    seed=1,
                    inplace=True,
                )
                ts.data = ts.data.drop(index=[20, 21, 22])
                with self.assertRaises(ValueError):
                    ts.fit()
        # too short
        ts = TimeSeries()
        ts.generate(start="2000-01-01", end="2001-12-31", seed=1, inplace=True)
        with self.assertRaises(ValueError):
            ts.fit()

    def test_fit_generate_any_start(self):
        # without noise, a later start continues the same trend and season
        ts = TimeSeries()
        ts.generator_specs["change_per_year"] = 0.5
        for freq, delta in [("D", 1e-6), ("MS", 0.5)]:
            with self.subTest(freq=freq):
                ts.generate(
                    start="2000-01-01",
                    end="2019-12-31",
                    freq=freq,
                    seed=1,
                    inplace=True,
                )
                params = dict(ts.fit(), sigma=0.0)
                long = ts.generate(start="2000-01-01", end="2039-12-31", params=params)
                late = ts.generate(start="2030-01-01", end="2039-12-31", params=params)
                df = late.merge(long, on=ts.dtfield, suffixes=("_late", "_long"))
                self.assertEqual(len(df), len(late))
                diff = df[f"{ts.varfield}_late"] - df[f"{ts.varfield}_long"]
                self.assertLess(diff.abs().max(), delta)

    def test_view_range(self):
        ts = TimeSeries(name="Outlier")
        ts.generate(start="2020-01-01", end="2021-12-31", seed=1, inplace=True)
        ts.data.loc[100, ts.varfield] = 100.0
        ts.update()

        # all panels share the y limits and show the highest value
        fig = ts.view(show=False, return_fig=True)
        axes = fig.get_axes()
        for ax in axes:
            self.assertEqual(ax.get_ylim(), axes[0].get_ylim())
            self.assertLessEqual(ax.get_ylim()[0], ts.view_specs["range"][0])
            self.assertEqual(ax.get_ylim()[1], ts.view_specs["range"][1])
            self.assertGreater(ax.get_ylim()[1], 100.0)
        plt.close(fig)

    def test_panels_share_y_limits(self):
        ts = TemperatureSeries(name="Synthetic")
        ts.generate(start="2022-01-01", end="2025-12-31", seed=5, inplace=True)
        # automatic (set by update), None and user-set
        for range_y in ["auto", None, [0.0, 40.0]]:
            with self.subTest(range_y=range_y):
                if range_y != "auto":
                    ts.view_specs["range"] = range_y
                axes = self.get_fig(ts=ts, layout="mini").get_axes()
                for ax in axes[1:]:
                    self.assertEqual(ax.get_ylim(), axes[0].get_ylim())
                y0, y1 = axes[0].get_ylim()
                self.assertLessEqual(y0, ts.var_min)
                self.assertGreaterEqual(y1, ts.var_max)
        self.assertEqual(axes[0].get_ylim(), (0.0, 40.0))

    def test_clear_xticks(self):
        def get_gap(ax):
            # distance in points of the lowest y grid line to the bottom
            y0, y1 = ax.get_ylim()
            px = ax.get_yaxis_transform().transform
            ls = [px((0, y))[1] for y in ax.get_yticks() if y0 <= y < y1]
            return (min(ls) - px((0, y0))[1]) * 72 / ax.figure.dpi

        viewer.set_style(style="wien")
        length = plt.rcParams["xtick.major.size"]

        # a grid line across the ticks moves away, the others stay
        fig, axes = plt.subplots(ncols=2)
        for ax in axes:
            ax.set_ylim(12.35, 33.6)
        self.assertLess(get_gap(ax=axes[0]), length)
        viewer.clear_xticks(axes=list(axes))
        self.assertGreaterEqual(get_gap(ax=axes[0]), length)
        self.assertEqual(axes[0].get_ylim(), axes[1].get_ylim())
        self.assertEqual(axes[0].get_ylim()[1], 33.6)
        plt.close(fig)

        # far from the bottom or right at it: limits stay
        for ylim in [(11.0, 33.6), (10.0, 35.0)]:
            fig, ax = plt.subplots()
            ax.set_ylim(ylim)
            viewer.clear_xticks(axes=[ax])
            self.assertEqual(ax.get_ylim(), ylim)
            plt.close(fig)

    def test_compare_range(self):
        low, high = TimeSeries(name="Low"), TimeSeries(name="High")
        high.generator_specs.update(baseline=30.0, topline=40.0)
        for ts in (low, high):
            ts.generate(start="2020-01-01", end="2021-12-31", seed=1, inplace=True)

        # both series fit on every panel, in either order
        for first, second in [(low, high), (high, low)]:
            fig = TimeSeries.view_compare_times_series(
                first, second, specs={"title": "Compare"}, return_fig=True
            )
            for ax in fig.get_axes():
                y0, y1 = ax.get_ylim()
                self.assertLess(y0, low.var_min)
                self.assertGreater(y1, high.var_max)
            plt.close(fig)

        # a given range wins
        fig = TimeSeries.view_compare_times_series(
            low, high, specs={"title": "Compare", "range": [0, 50]}, return_fig=True
        )
        for ax in fig.get_axes():
            self.assertEqual(ax.get_ylim(), (0.0, 50.0))
        plt.close(fig)

    def assert_mean_line(self, ax, color, dashed=True):
        # mean lines are the line collections of the side panels
        coll = ax.collections[0]
        np.testing.assert_allclose(coll.get_color()[0], mcolors.to_rgba(color))
        self.assertEqual(coll.get_linestyle()[0][1] is not None, dashed)

    def test_mean_line_default(self):
        axes = self.get_fig(ts=self.get_generated(), layout="mini").get_axes()
        for ax in axes[1:]:
            self.assert_mean_line(ax=ax, color="0.35")

    def test_compare_mean_lines(self):
        def get_side_axes(specs):
            low, high = TimeSeries(name="Low"), TimeSeries(name="High")
            low.view_specs["color_mean"] = "tab:green"
            for ts in (low, high):
                ts.generate(start="2020-01-01", end="2020-12-31", seed=1, inplace=True)
            fig = TimeSeries.view_compare_times_series(
                low, high, specs=specs, return_fig=True
            )
            self.addCleanup(plt.close, fig)
            return fig.get_axes()[1:]

        # the default, and a setting per series
        for ax in get_side_axes(specs={"title": "Compare"}):
            self.assertEqual(len(ax.collections), 2)
            self.assert_mean_line(ax=ax, color="tab:green")
            np.testing.assert_allclose(
                ax.collections[1].get_color()[0], mcolors.to_rgba("0.35")
            )
        # a setting in specs, for both
        specs = {"title": "Compare", "color_mean": "tab:red", "linestyle_mean": "solid"}
        for ax in get_side_axes(specs=specs):
            for coll in ax.collections:
                np.testing.assert_allclose(
                    coll.get_color()[0], mcolors.to_rgba("tab:red")
                )
                self.assertIsNone(coll.get_linestyle()[0][1])

    def test_standardize_grid(self):
        # frequency, data dates, expected grid start, expected grid end
        ls_cases = [
            (
                "D",
                pd.date_range(start="2021-01-01", end="2021-01-31", freq="D"),
                "2021-01-01",
                "2021-01-31",
            ),
            (
                "h",
                pd.date_range(
                    start="2021-01-01 10:00", end="2021-01-03 15:00", freq="h"
                ),
                "2021-01-01 00:00",
                "2021-01-03 23:00",
            ),
            (
                "MS",
                pd.date_range(start="2021-01-01", end="2021-12-01", freq="MS"),
                "2021-01-01",
                "2021-12-01",
            ),
        ]
        for freq, dates, start, end in ls_cases:
            with self.subTest(freq=freq):
                ts = make_series(dates=dates)
                ts.standardize()
                vct_dt = ts.data[ts.dtfield]
                self.assertEqual(vct_dt.min(), pd.Timestamp(start))
                self.assertEqual(vct_dt.max(), pd.Timestamp(end))
                # no gaps inside the data span
                s = ts.data.set_index(ts.dtfield)[ts.varfield]
                self.assertFalse(s.loc[dates[0] : dates[-1]].isna().any())

    def test_interpolate_gaps_keeps_edges(self):
        dates = pd.date_range(start="2021-01-01", periods=30, freq="D")
        ts = make_series(dates=dates)
        ts.data.loc[10:11, ts.varfield] = np.nan  # small gap
        ts.interpolate_gaps(inplace=True)
        vct = ts.data[ts.varfield].values
        # small gap filled and edges kept
        self.assertFalse(np.isnan(vct).any())
        self.assertEqual(vct[0], 1.0)
        self.assertEqual(vct[-1], 1.0)


class TestThreshold(unittest.TestCase):

    def make(self, values, n_pad=0):
        # daily series, with optional constant records to pass 500
        values = np.concatenate([values, np.full(n_pad, values[-1])])
        dates = pd.date_range(start="2020-01-01", periods=len(values), freq="D")
        ts = TimeSeries(name="Highlights")
        ts.set_data(
            input_df=pd.DataFrame({"datetime": dates, "v": values}),
            input_dtfield="datetime",
            input_varfield="v",
        )
        ts.view_specs.update({"layout": "simple", "n_dates": None})
        return ts

    def get_ax(self, ts, layout="simple", **specs):
        ts.view_specs.update(specs, layout=layout)
        fig = ts.view(show=False, return_fig=True)
        self.addCleanup(plt.close, fig)
        return fig.get_axes()[0]

    def get_fills(self, ax):
        return [c for c in ax.collections if isinstance(c, mcollections.PolyCollection)]

    def get_x(self, ts, i):
        return mdates.date2num(ts.data[ts.dtfield].iloc[i])

    def test_errors(self):
        ts = self.make(values=np.array([1.0, 3.0, 1.0]))
        for specs in [
            {"threshold": "median"},
            {"threshold": 2, "threshold_side": "up"},
            {"threshold": 2, "threshold_step": 0},
            {"threshold": 2, "threshold_step": -1},
        ]:
            with self.subTest(specs=specs):
                with self.assertRaises(ValueError):
                    self.get_ax(ts=ts, **specs)
                ts.view_specs.update(ts.view_specs_base)

    def test_fill_ends_at_crossings(self):
        ts = self.make(values=np.array([1.0, 3.0, 1.0]))
        ax = self.get_ax(ts=ts, threshold=2)
        fill_above, fill_below = self.get_fills(ax=ax)
        vct = fill_above.get_paths()[0].vertices
        x0, x1 = self.get_x(ts=ts, i=0), self.get_x(ts=ts, i=1)
        self.assertAlmostEqual(vct[:, 0].min(), (x0 + x1) / 2)
        self.assertAlmostEqual(vct[:, 1].min(), 2.0)
        self.assertAlmostEqual(vct[:, 1].max(), 3.0)
        # default colors: blue above and red below
        self.assertGreater(fill_above.get_facecolor()[0][2], 0.5)
        self.assertGreater(fill_below.get_facecolor()[0][0], 0.5)

    def test_sides_and_colors(self):
        ts = self.make(values=np.array([1.0, 3.0, 1.0]))
        ax = self.get_ax(ts=ts, threshold=2, threshold_side="below", color_below="k")
        ls_fills = self.get_fills(ax=ax)
        self.assertEqual(len(ls_fills), 1)
        np.testing.assert_allclose(ls_fills[0].get_facecolor()[0], (0, 0, 0, 1))
        # a cmap gives one shade of it
        ts = self.make(values=np.array([1.0, 3.0, 1.0]))
        ax = self.get_ax(
            ts=ts, threshold=2, threshold_side="above", cmap_above="Greens"
        )
        color = self.get_fills(ax=ax)[0].get_facecolor()[0]
        np.testing.assert_allclose(color, plt.get_cmap("Greens")(0.7))

    def test_gaps_not_bridged(self):
        ts = self.make(values=np.array([3.0, 4.0, np.nan, 3.0, 4.0]))
        ax = self.get_ax(ts=ts, threshold=2, threshold_side="above")
        self.assertEqual(len(self.get_fills(ax=ax)[0].get_paths()), 2)

    def test_fill_follows_steps(self):
        ts = self.make(values=np.array([1.0, 3.0, 1.0]))
        ax = self.get_ax(ts=ts, threshold=2, drawstyle="steps-post")
        vct = self.get_fills(ax=ax)[0].get_paths()[0].vertices
        # the step up is at the second record, and lasts to the third
        np.testing.assert_allclose(
            [vct[:, 0].min(), vct[:, 0].max()],
            [self.get_x(ts=ts, i=1), self.get_x(ts=ts, i=2)],
        )
        self.assertAlmostEqual(vct[:, 1].max(), 3.0)

    def test_lines(self):
        # custom threshold: solid black
        ts = self.make(values=np.array([1.0, 3.0, 1.0]))
        ax = self.get_ax(ts=ts, threshold=2)
        line_series, line_threshold = ax.get_lines()
        self.assertEqual(line_series.get_color(), "0.15")
        self.assertEqual(line_series.get_linewidth(), 0.9)
        self.assertEqual(line_threshold.get_color(), "black")
        self.assertEqual(line_threshold.get_linestyle(), "-")
        # mean: dashed dark gray, at the mean; thinner above 500 records
        ts = self.make(values=np.array([1.0, 3.0, 1.0]), n_pad=600)
        ax = self.get_ax(ts=ts, threshold="mean")
        line_series, line_threshold = ax.get_lines()
        self.assertEqual(line_series.get_linewidth(), 0.5)
        self.assertEqual(line_threshold.get_color(), "0.35")
        self.assertEqual(line_threshold.get_linestyle(), "--")
        self.assertAlmostEqual(line_threshold.get_ydata()[0], ts.data["v"].mean())

    def test_shades(self):
        get = TimeSeries.get_threshold_shades
        blues = plt.get_cmap("Blues")
        # nothing, color only, cmap only and both: solid and gradient
        ls_cases = [
            (None, None, blues(0.7), blues(0.25)),
            ("red", None, "red", (1.0, 0.75, 0.75, 1.0)),
            (None, "Greens", plt.get_cmap("Greens")(0.7), plt.get_cmap("Greens")(0.25)),
            ("red", "Greens", "red", plt.get_cmap("Greens")(0.25)),
        ]
        for color, cmap, solid, first in ls_cases:
            with self.subTest(color=color, cmap=cmap):
                kwargs = {"color": color, "cmap": cmap, "default_cmap": "Blues"}
                self.assertEqual(get(**kwargs), [solid])
                ls = get(n_bands=3, gradient=True, **kwargs)
                self.assertEqual(len(ls), 3)
                np.testing.assert_allclose(ls[0], first, atol=0.01)

    def test_gradient(self):
        # the farthest value is 8 below: 8 bands on each side
        ts = self.make(values=np.array([7.0, 10.0, -1.0, 7.0]))
        ax = self.get_ax(ts=ts, threshold=7, threshold_step=1)
        ls_fills = self.get_fills(ax=ax)
        self.assertEqual(len(ls_fills), 16)
        ls_above, ls_below = ls_fills[:8], ls_fills[8:]
        # lightest near the threshold, same band for the same distance
        reds = plt.get_cmap("Reds")
        vct_pos = np.linspace(0.25, 0.95, 8)
        for k in [0, 7]:
            np.testing.assert_allclose(ls_below[k].get_facecolor()[0], reds(vct_pos[k]))
        # each band between its levels: 3 bands above have area
        for k, fill in enumerate(ls_above[:3]):
            vct_y = fill.get_paths()[0].vertices[:, 1]
            self.assertGreaterEqual(vct_y.min(), 7 + k - 1e-9)
            self.assertLessEqual(vct_y.max(), 7 + k + 1 + 1e-9)

    def get_side_axes(self, ts, **specs):
        ts.view_specs.update(specs, layout="mini")
        fig = ts.view(show=False, return_fig=True)
        self.addCleanup(plt.close, fig)
        return fig.get_axes()

    def get_labels(self, ax):
        return [t for t in ax.texts if t.get_text().startswith("T =")]

    def test_side_panels(self):
        ts = self.make(values=np.arange(10.0))
        # above the mean: label above its line
        for value, va in [(7, "bottom"), (2, "top")]:
            with self.subTest(value=value):
                for ax in self.get_side_axes(ts=ts, threshold=value)[1:]:
                    line = ax.get_lines()[-1]
                    self.assertEqual(line.get_color(), "black")
                    self.assertEqual(line.get_ydata()[0], value)
                    (text,) = self.get_labels(ax=ax)
                    self.assertEqual(text.get_text(), "T = {}".format(value))
                    self.assertEqual(text.get_va(), va)
        # the mean adds nothing: no lines on the histogram, the curve on the CDF
        _, ax_hist, ax_cdf = self.get_side_axes(ts=ts, threshold="mean")
        self.assertEqual(len(ax_hist.get_lines()), 0)
        self.assertEqual(len(ax_cdf.get_lines()), 1)
        self.assertEqual(
            len(self.get_labels(ax=ax_hist) + self.get_labels(ax=ax_cdf)), 0
        )

    def test_limits_reach_threshold(self):
        ts = self.make(values=np.arange(10.0))
        # automatic and None ranges stretch, all panels alike
        for range_y in [ts.view_specs["range"], None]:
            with self.subTest(range_y=range_y):
                axes = self.get_side_axes(ts=ts, threshold=40, range=range_y)
                for ax in axes:
                    self.assertEqual(ax.get_ylim(), axes[0].get_ylim())
                    self.assertGreater(ax.get_ylim()[1], 40)
        # a range of the user stays
        axes = self.get_side_axes(ts=ts, threshold=40, range=[0, 10])
        for ax in axes:
            self.assertEqual(ax.get_ylim(), (0.0, 10.0))

    def test_layouts(self):
        ts = self.make(values=np.array([1.0, 3.0, 1.0]))
        for layout in ["full", "mini", "simple", "simple-shallow", "default"]:
            with self.subTest(layout=layout):
                ax = self.get_ax(ts=ts, layout=layout, threshold=2)
                self.assertEqual(len(self.get_fills(ax=ax)), 2)
        # ignored in the epochs layout
        ax = self.get_ax(ts=ts, layout="epochs", threshold=2)
        self.assertEqual(len(self.get_fills(ax=ax)), 0)


class TestStandardIndex(unittest.TestCase):

    def setUp(self):
        self.rain = RainSeries(name="Rain")
        self.rain.generator_specs["remainder_sd"] = 4.0
        self.rain.generate(start="1981-01-01", end="2010-12-31", seed=3, inplace=True)

    def test_class_defaults(self):
        for cls, name, distribution in [
            (RainSeries, "spi", "gamma"),
            (StreamflowSeries, "sri", "lognormal"),
            (PETSeries, "std_index", "gamma"),
            (AETSeries, "std_index", "gamma"),
        ]:
            with self.subTest(cls=cls.__name__):
                self.assertEqual(cls.index_name, name)
                self.assertEqual(cls.index_distribution, distribution)

    def test_table(self):
        self.rain.normal_period = ("1981-01-01", "2000-12-31")
        df = self.rain.get_standard_index(scale=3)
        self.assertListEqual(
            list(df.columns), ["datetime", "ppt", "ppt_acc_3", "spi_3"]
        )
        self.assertEqual(len(df), 360)
        self.assertEqual(df["datetime"].iloc[0], pd.Timestamp("1981-01-01"))
        # the scale is always the text after the last "_"
        fields = PETSeries(name="Pet").get_standard_index_fields(scale=12)
        self.assertEqual(fields[1], "std_index_12")
        self.assertEqual([f.rsplit("_", 1)[1] for f in fields], ["12", "12"])
        self.assertTrue(df["spi_3"].iloc[:2].isna().all())
        # a fit per month, on the reference years only
        params = self.rain.get_standard_index_params(scale=3)
        self.assertEqual(len(params), 12)
        self.assertEqual(params["n"].iloc[0], 19)  # no sum of 3 months in Jan 1981
        self.assertEqual(params["n"].iloc[2], 20)
        self.assertTrue((params["distribution"] == "gamma").all())
        dc_fit = self.rain.index_fits[3]
        self.assertEqual(dc_fit["normal_period"], ["1981-01-01", "2000-12-31"])
        self.assertEqual(dc_fit["units"], "mm")

    def test_refit(self):
        df_first = self.rain.get_standard_index(scale=3)
        self.rain.get_standard_index(scale=1, distribution="pearson3")
        params_first = self.rain.get_standard_index_params(scale=3)
        # refit replaces the rows of its scale only
        self.rain.normal_period = ("1981-01-01", "1990-12-31")
        self.rain.get_standard_index(scale=3)
        params = self.rain.get_standard_index_params()
        self.assertEqual(len(params), 24)
        self.assertTrue(
            (params.loc[params["scale"] == 1, "distribution"] == "pearson3").all()
        )
        self.assertFalse(
            np.allclose(
                params_first["shape"],
                self.rain.get_standard_index_params(scale=3)["shape"],
            )
        )
        # the stored fit is applied, and nothing changes
        self.rain.index_params = None
        self.rain.index_fits = {}
        self.rain.normal_period = None
        self.rain.get_standard_index(scale=3)
        params_before = self.rain.get_standard_index_params()
        df = self.rain.get_standard_index(scale=3, refit=False)
        np.testing.assert_allclose(df["spi_3"], df_first["spi_3"])
        pd.testing.assert_frame_equal(
            self.rain.get_standard_index_params(), params_before
        )
        # a copy
        params_before.loc[0, "shape"] = -1
        self.assertNotEqual(self.rain.index_params.loc[0, "shape"], -1)

    def test_refit_errors(self):
        with self.assertRaises(ValueError):
            self.rain.get_standard_index(scale=3, refit=False)
        self.rain.get_standard_index(scale=3)
        with self.assertRaises(ValueError):
            self.rain.get_standard_index(scale=3, distribution="lognormal", refit=False)
        self.rain.get_standard_index(scale=3, distribution="gamma", refit=False)

    def test_fit_stays(self):
        self.rain.get_standard_index(scale=3)
        self.rain.set_data(
            input_df=self.rain.data,
            input_dtfield=self.rain.dtfield,
            input_varfield=self.rain.varfield,
        )
        self.rain.update()
        self.assertEqual(len(self.rain.get_standard_index_params(scale=3)), 12)
        self.assertIn(3, self.rain.index_fits)

    def test_save_and_load(self):
        self.rain.normal_period = ("1981-01-01", "2000-12-31")
        self.rain.get_standard_index(scale=3)
        self.rain.get_standard_index(scale=1)
        # a month without fit: NaN goes to null and back
        self.rain.index_params.loc[0, "shape"] = np.nan
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        file = os.path.join(folder.name, "params.json")
        self.rain.save_index_params(file=file)
        with open(file, encoding="utf-8") as f:
            self.assertIn('"shape": null', f.read())

        # other scales are kept, the ones in the file replaced
        other = RainSeries(name="Other")
        other.generate(start="1991-01-01", end="2000-12-31", seed=4, inplace=True)
        other.get_standard_index(scale=6)
        other.get_standard_index(scale=3, distribution="pearson3")
        other.load_index_params(file=file)
        df = other.get_standard_index_params()
        self.assertListEqual(sorted(df["scale"].unique()), [1, 3, 6])
        pd.testing.assert_frame_equal(
            df[df["scale"] != 6].reset_index(drop=True),
            self.rain.get_standard_index_params(),
        )
        self.assertEqual(other.index_fits[3], self.rain.index_fits[3])
        # and applied as stored
        df = other.get_standard_index(scale=1, refit=False)
        self.assertEqual(df["spi_1"].notna().sum(), 110)  # no fit for January

        # another variable or units warns, without blocking
        pet = PETSeries(name="PET")
        with self.assertWarns(UserWarning):
            pet.load_index_params(file=file)
        self.assertEqual(len(pet.get_standard_index_params()), 24)

    def test_view(self):
        self.rain.normal_period = ("1981-01-01", "2000-12-31")
        fig = self.rain.view_spi(scale=3, show=False, return_fig=True)
        self.addCleanup(plt.close, fig)
        self.assertIn("SPI-3 (gamma)", fig._suptitle.get_text())
        self.assertIn("1981-01-01 to 2000-12-31", fig._suptitle.get_text())
        ax = fig.get_axes()[0]
        self.assertEqual(ax.get_ylabel(), "z-score")
        # line by side, then the zero line
        self.assertEqual(len(ax.get_lines()), 3)
        np.testing.assert_allclose(
            np.nanmax(ax.get_lines()[0].get_ydata()),
            np.nanmax(self.rain.get_spi(scale=3, refit=False)["spi_3"]),
        )

    def test_wrappers(self):
        df = self.rain.get_standard_index(scale=2)
        pd.testing.assert_frame_equal(self.rain.get_spi(scale=2, refit=False), df)
        flow = StreamflowSeries(name="Flow")
        flow.generate(start="1991-01-01", end="2000-12-31", seed=5, inplace=True)
        df = flow.get_sri(scale=1)
        self.assertListEqual(list(df.columns)[2:], ["q_acc_1", "sri_1"])
        self.assertEqual(flow.index_fits[1]["distribution"], "lognormal")
        fig = flow.view_sri(scale=1, refit=False, show=False, return_fig=True)
        self.addCleanup(plt.close, fig)
        self.assertIn("SRI-1 (lognormal)", fig._suptitle.get_text())

    def test_to_streamflow(self):
        dates = pd.date_range(start="2000-01-01", periods=4, freq="D")
        discharge = DischargeSeries(name="Gauge", alias="G")
        discharge.set_data(
            input_df=pd.DataFrame({"datetime": dates, "q": [1.0, 2.0, np.nan, 4.0]}),
            input_dtfield="datetime",
            input_varfield="q",
        )
        with self.assertRaises(ValueError):
            discharge.to_streamflow()
        discharge.upstream_area = 86.4
        discharge.normal_period = ("2000-01-01", "2000-01-03")
        flow = discharge.to_streamflow()
        self.assertIs(type(flow), StreamflowSeries)
        np.testing.assert_allclose(flow.data[flow.varfield], [1.0, 2.0, np.nan, 4.0])
        self.assertEqual((flow.name, flow.alias), ("Gauge", "G"))
        self.assertEqual(flow.normal_period, discharge.normal_period)
        # monthly means over the calendar month
        dates = pd.date_range(start="2001-01-01", periods=2, freq="MS")
        discharge.set_data(
            input_df=pd.DataFrame({"datetime": dates, "q": [1.0, 1.0]}),
            input_dtfield="datetime",
            input_varfield="q",
        )
        flow = discharge.to_streamflow()
        np.testing.assert_allclose(flow.data[flow.varfield], [31.0, 28.0])

    def test_coarse_step(self):
        self.rain.scale_up(freq="YS", bad_max=0, inplace=True)
        with self.assertRaises(ValueError):
            self.rain.get_standard_index(scale=1)


class TestTrend(unittest.TestCase):

    def make_yearly(self, dates, values):
        ts = TimeSeries(name="TestTS", alias="TS")
        df = pd.DataFrame({"datetime": dates, "v": values})
        ts.set_data(input_df=df, input_dtfield="datetime", input_varfield="v")
        return ts

    def setUp(self):
        # exact line of 2 per year, stamped on the last day of each year
        self.dates = pd.date_range(start="1951-12-31", periods=60, freq="YE")
        self.values = 100 + 2.0 * np.arange(start=0, stop=60)
        self.ts = self.make_yearly(dates=self.dates, values=self.values)

    def test_trend_with_gaps(self):
        self.ts.data = self.ts.data.drop(index=[0, 7, 8, 30]).reset_index(drop=True)
        self.ts.update()
        dc_trend = self.ts.get_trend()
        self.assertEqual(dc_trend["n"], 56)
        self.assertAlmostEqual(dc_trend["slope"], 2.0)
        self.assertAlmostEqual(dc_trend["slope_ols"], 2.0)
        self.assertAlmostEqual(dc_trend["start"], 102.0)
        self.assertEqual(dc_trend["first"], self.dates[1])

    def test_trend_window(self):
        dc_trend = self.ts.get_trend(start="1981-01-01", end="2000-12-31")
        self.assertEqual(dc_trend["n"], 20)
        self.assertAlmostEqual(dc_trend["start"], 160.0)

    def test_trend_per_year(self):
        # two-year steps keep slopes per year
        ts = self.make_yearly(dates=self.dates[::2], values=self.values[::2])
        self.assertAlmostEqual(ts.get_trend()["slope"], 2.0)

    def test_trend_hydrological_year(self):
        dates = pd.date_range(start="2000-10-01", end="2005-09-30", freq="D")
        values = np.where(dates.month >= 10, dates.year + 1, dates.year)
        ts = self.make_yearly(dates=dates, values=values.astype(float))
        ts.scale_up(freq="YS-OCT", bad_max=10, inplace=True)
        dc_trend = ts.get_trend()
        self.assertEqual(dc_trend["n"], 5)
        self.assertAlmostEqual(dc_trend["slope"], 1.0)

    def test_trend_rejects_sub_yearly(self):
        dates = pd.date_range(start="2000-01-01", periods=100, freq="D")
        ts = self.make_yearly(dates=dates, values=np.ones(shape=100))
        with self.assertRaises(ValueError):
            ts.get_trend()

    def test_coverage(self):
        self.ts.data = self.ts.data.drop(index=[0, 1, 2, 50]).reset_index(drop=True)
        self.ts.update()
        dc_cov = self.ts.get_coverage(
            start="1951-01-01", end="2010-12-31", edge_years=10
        )
        self.assertEqual(dc_cov["n"], 56)
        self.assertEqual(dc_cov["n_expected"], 60)
        self.assertEqual(dc_cov["n_head"], 7)
        self.assertEqual(dc_cov["n_tail"], 9)

    def test_normal_and_anomaly(self):
        ts = self.make_yearly(
            dates=self.dates[:4], values=np.array([1.0, 3.0, 5.0, 7.0])
        )
        dc_normal = ts.get_normal(start="1951-01-01", end="1952-12-31")
        self.assertEqual(dc_normal["mean"], 2.0)
        self.assertEqual(dc_normal["n"], 2)
        df = ts.get_anomaly(start="1951-01-01", end="1952-12-31")
        np.testing.assert_allclose(df["anomaly"], [-1.0, 1.0, 3.0, 5.0])
        np.testing.assert_allclose(df["anomaly_rel"], [-50.0, 50.0, 150.0, 250.0])
        np.testing.assert_allclose(
            df["zscore"], np.array([-1.0, 1.0, 3.0, 5.0]) / np.sqrt(2)
        )
        np.testing.assert_allclose(df["normal"], 2.0)
        np.testing.assert_allclose(df["sd"], np.sqrt(2))

    def test_anomaly_rel_of_absolute_normal(self):
        # blank only at a normal of zero
        ts = self.make_yearly(dates=self.dates[:3], values=np.array([-1.0, 0.0, 1.0]))
        self.assertTrue(ts.get_anomaly()["anomaly_rel"].isna().all())
        ts = self.make_yearly(dates=self.dates[:2], values=np.array([-1.0, -3.0]))
        np.testing.assert_allclose(ts.get_anomaly()["anomaly_rel"], [50.0, -50.0])


class TestAnomaly(unittest.TestCase):

    def make(self, freq, start="1996-01-01", end="2005-12-31", cls=TimeSeries):
        ts = cls(name="Anomaly")
        ts.generate(start=start, end=end, freq=freq, seed=11, inplace=True)
        return ts

    def test_monthly_is_calendar_month(self):
        for freq in ["MS", "ME"]:
            with self.subTest(freq=freq):
                ts = self.make(freq=freq)
                ts.normal_period = ("1996-01-01", "2002-12-31")
                df = ts.get_anomaly()
                d, v = df[ts.dtfield], df[ts.varfield]
                is_ref = (d <= "2002-12-31").to_numpy()
                g = v[is_ref].groupby(d[is_ref].dt.month)
                np.testing.assert_allclose(df["normal"], d.dt.month.map(g.mean()))
                np.testing.assert_allclose(df["sd"], d.dt.month.map(g.std()))

    def test_daily_brute_force(self):
        ts = self.make(freq="D")
        ts.normal_period = ("1996-01-01", "2002-12-31")
        df = ts.get_anomaly()
        d, v = df[ts.dtfield], df[ts.varfield]
        i = d[d == "2003-07-10"].index[0]
        # 15 days on each side of the same date, in the reference years
        is_near = (d.dt.month * 100 + d.dt.day).between(625, 725)
        is_ref = is_near & (d <= "2002-12-31")
        self.assertAlmostEqual(df["normal"][i], v[is_ref].mean())
        self.assertAlmostEqual(df["sd"][i], v[is_ref].std())

    def test_yearly_one_normal(self):
        dates = pd.date_range(start="1971-01-01", periods=30, freq="YS")
        values = np.random.default_rng(1).normal(100, 10, 30)
        ts = TimeSeries(name="Yearly")
        ts.set_data(
            input_df=pd.DataFrame({"datetime": dates, "v": values}),
            input_dtfield="datetime",
            input_varfield="v",
        )
        ts.normal_window = None
        v = ts.data[ts.varfield]
        np.testing.assert_allclose(ts.get_anomaly()["normal"], v.mean())
        # the default window does the same on stamps of the same day
        ts.normal_window = "15D"
        np.testing.assert_allclose(ts.get_anomaly()["normal"], v.mean())

    def test_hourly_cycle(self):
        dates = pd.date_range(start="2001-01-01", end="2002-12-31 23:00", freq="h")
        ts = TimeSeries(name="Hourly")
        ts.set_data(
            input_df=pd.DataFrame(
                {"datetime": dates, "v": 20 - 6 * np.cos(2 * np.pi * dates.hour / 24)}
            ),
            input_dtfield="datetime",
            input_varfield="v",
        )
        ts.normal_window_day = "0h"
        df = ts.get_anomaly()
        np.testing.assert_allclose(df["anomaly"], 0, atol=1e-9)
        # zero spread gives a blank z-score
        self.assertTrue(df["zscore"].isna().all())

    def test_bad_windows(self):
        ts = self.make(freq="MS")
        for attr, bad in [
            ("normal_window", "1MS"),
            ("normal_window", "1M"),
            ("normal_window", "1h"),
            ("normal_window_day", "1D"),
        ]:
            with self.subTest(attr=attr, bad=bad):
                ts.normal_window, ts.normal_window_day = "15D", "1h"
                setattr(ts, attr, bad)
                with self.assertRaises(ValueError):
                    ts.get_anomaly()

    def test_period(self):
        dates = pd.date_range(start="2001-01-01", periods=72, freq="h")
        ts = TimeSeries(name="Hourly")
        ts.set_data(
            input_df=pd.DataFrame({"datetime": dates, "v": np.arange(72.0)}),
            input_dtfield="datetime",
            input_varfield="v",
        )
        ts.normal_window = None
        # a date-only end includes the whole day
        ts.normal_period = ("2001-01-01", "2001-01-01")
        self.assertAlmostEqual(ts.get_anomaly()["normal"][0], 11.5)
        # start and end win over the period
        df = ts.get_anomaly(start="2001-01-02", end="2001-01-02")
        self.assertAlmostEqual(df["normal"][0], 35.5)
        # fewer than two reference values: blank
        df = ts.get_anomaly(start="2001-01-01 00:00", end="2001-01-01 00:30")
        self.assertTrue(df["normal"].isna().all())

    def test_series(self):
        ts = self.make(freq="MS", cls=RainSeries)
        ts.normal_period = ("1996-01-01", "2000-12-31")
        df = ts.get_anomaly()
        for kind, field, units, step in [
            ("absolute", "anomaly", ts.units, None),
            ("relative", "anomaly_rel", "%", None),
            ("standard", "zscore", "z-score", 0.5),
        ]:
            with self.subTest(kind=kind):
                ts_anomaly = ts.get_anomaly_series(kind=kind)
                # a plain series, not the child class
                self.assertIs(type(ts_anomaly), TimeSeries)
                self.assertEqual(ts_anomaly.units, units)
                np.testing.assert_allclose(
                    ts_anomaly.data[ts.varfield], df[field], equal_nan=True
                )
                specs = ts_anomaly.view_specs
                self.assertEqual(specs["threshold"], 0)
                self.assertEqual(specs["threshold_side"], "both")
                self.assertEqual(specs["threshold_step"], step)
                self.assertIn(kind, specs["title"])
                self.assertIn("1996-01-01 to 2000-12-31", specs["title"])
        with self.assertRaises(ValueError):
            ts.get_anomaly_series(kind="percent")

    def test_view(self):
        ts = self.make(freq="MS")
        ts.normal_period = ("1996-01-01", "2000-12-31")
        fig = ts.view_anomaly(kind="standard", show=False, return_fig=True)
        self.addCleanup(plt.close, fig)
        ax, ax_hist, ax_cdf = fig.get_axes()
        # line blue above zero and red below, then the zero line
        line_above, line_below, line_zero = ax.get_lines()
        np.testing.assert_allclose(
            mcolors.to_rgba(line_above.get_color()), plt.get_cmap("Blues")(0.9)
        )
        np.testing.assert_allclose(
            mcolors.to_rgba(line_below.get_color()), plt.get_cmap("Reds")(0.9)
        )
        self.assertTrue(np.nanmin(line_above.get_ydata()) >= -1e-9)
        self.assertTrue(np.nanmax(line_below.get_ydata()) <= 1e-9)
        self.assertEqual(line_zero.get_ydata()[0], 0)
        # zero line without label, and the labeled mean
        for ax_side in (ax_hist, ax_cdf):
            self.assertEqual(ax_side.get_lines()[-1].get_ydata()[0], 0)
            ls_texts = [t.get_text() for t in ax_side.texts]
            self.assertFalse(any(t.startswith("T =") for t in ls_texts))
            self.assertTrue(any("mu" in t for t in ls_texts))

    def test_line_by_side(self):
        dates = pd.date_range(start="2000-01-01", periods=2, freq="D")
        ts = TimeSeries(name="Cross")
        ts.set_data(
            input_df=pd.DataFrame({"datetime": dates, "v": [-1.0, 1.0]}),
            input_dtfield="datetime",
            input_varfield="v",
        )
        ts.view_specs.update(
            threshold=0, color_by_side=True, color_above="k", layout="simple"
        )
        fig = ts.view(show=False, return_fig=True)
        self.addCleanup(plt.close, fig)
        line_above, line_below, _ = fig.get_axes()[0].get_lines()
        self.assertEqual(line_above.get_color(), "k")
        # both switch at the crossing, in the middle
        x_mid = mdates.date2num(dates).mean()
        for line, i in [(line_above, 1), (line_below, 1)]:
            self.assertAlmostEqual(mdates.date2num(line.get_xdata()[i]), x_mid)
            self.assertEqual(line.get_ydata()[i], 0)

    def test_attributes_stay(self):
        ts = self.make(freq="MS")
        ts.normal_period = ("1996-01-01", "2000-12-31")
        ts.normal_window = "45D"
        ts.set_data(
            input_df=ts.data, input_dtfield=ts.dtfield, input_varfield=ts.varfield
        )
        ts.update()
        self.assertEqual(ts.normal_period, ("1996-01-01", "2000-12-31"))
        self.assertEqual(ts.normal_window, "45D")


# ... {develop}

# CLASSES -- Module-level
# =======================================================================
# ... {develop}


# SCRIPT
# ***********************************************************************
# standalone behaviour as a script
if __name__ == "__main__":
    # Script section
    # ===================================================================
    unittest.main()
    # ... {develop}
