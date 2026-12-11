# SPDX-License-Identifier: GPL-3.0-or-later
#
# Copyright (C) 2025 The Project Authors
# See pyproject.toml for authors/maintainers.
# See LICENSE for license details.
"""
Classes for handling chronological (time series) datasets.
"""
from types import NoneType

# IMPORTS
# ***********************************************************************
# import modules from other libs

# Native imports
# =======================================================================
import json
import warnings

# ... {develop}

# External imports
# =======================================================================
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

# ... {develop}

# Project-level imports
# =======================================================================
from plans.datasets.core import *
from plans.stochastic import indices as _indices

# ... {develop}


# CONSTANTS
# ***********************************************************************


# FUNCTIONS
# ***********************************************************************


# Classes
# ***********************************************************************


# TIME SERIES
# ======================================================================

# Water Balance Series
# ----------------------------------------------------------------------


class WaterBalanceSeries(TimeSeries):
    """
    A time series of depths (e.g. mm) that add up over time, such as rain,
    streamflow and evapotranspiration.

    Standardized indices (e.g. SPI) come from :meth:`get_standard_index`, with
    the math in :mod:`plans.stochastic.indices`. The fits are kept by scale in
    ``index_params``, so they can be applied again to new data.
    """

    # standardized index: name of its column (plus _<scale>) and default distribution
    index_name = "std_index"
    index_distribution = "gamma"

    def __init__(self, name="MyWaterBalanceSeries", alias=None):
        # Use the superior initialization from the parent class (TimeSeries)
        super().__init__(name, alias=alias)
        self.varname = "Flow"
        self.varalias = "Wb"
        self.varfield = "wb"
        self.units = "mm"
        self.name_object = "Water Balance Time Series"
        self.agg = "sum"  # Aggregation method
        self.outlier_min = 0
        self.rawcolor = "blue"
        self.datarange_max = 10000  # absurd yearly precipitation
        self.datarange_min = 0
        self.generator_floor = 0.0

        # fits of the standardized index, by scale. See get_standard_index()
        self.index_params = None
        self.index_fits = {}

    def get_standard_index(
        self, scale=1, distribution=None, min_coverage=1.0, refit=True
    ):
        """
        Get a standardized index of the series, such as SPI, by month.

        Values are split into calendar months (each timestamp is the start of
        its interval), summed over ``scale`` months and fitted per calendar month
        on the months whose start is inside ``normal_period`` (None is the whole
        record). See :func:`plans.stochastic.indices.get_standard_index`.

        **Usage**

        >>> rain.normal_period = ("1991-01-01", "2020-12-31")  # optional
        >>> rain.get_standard_index(scale=3)  # table; also stores the fit
        >>> rain.view_standard_index(scale=3)
        >>> flow = discharge.to_streamflow()
        >>> flow.get_sri(scale=3)

        .. warning::

            - Gamma cannot lean left, and with its location at 0 it fits poorly
              a variable that sits on a high floor, such as a sustained low flow.
              In tests with known truth, errors at index +/-2 reached 0.5 to 0.85.
              ``"pearson3"`` fixed those shapes but is noisier with 30 years of
              data, and missed the dry tail of a lognormal-like low flow by about 1.1.
            - Weekly or 10-day records are split by days, as if rain was even
              within each record.
            - Rain files that store only wet records look incomplete: fill the
              zeros first.
            - Indices usually want 30 years of reference data. No minimum is
              enforced.
            - Values beyond about +/-3 extrapolate the fitted curve: read them as
              far outside the record, not as a measured rarity. Indices are
              clipped to +/-5.

        :param scale: number of months of the sums
        :type scale: int
        :param distribution: ``"gamma"``, ``"lognormal"`` or ``"pearson3"``. None
            is ``index_distribution`` of the class, or the stored one if not
            ``refit``.
        :type distribution: str
        :param min_coverage: share of a month that must be covered by valid
            records, from 0 to 1. Months below it are blank.
        :type min_coverage: float
        :param refit: fit again and replace the stored fit of this scale. If
            False, the stored fit is applied and nothing is fitted.
        :type refit: bool
        :return: one row per month, at its start: the monthly total (the variable
            field), the sum over ``scale`` months and the index, with the columns
            of :meth:`get_standard_index_fields` (e.g. ``ppt_acc_3`` and
            ``spi_3``)
        :rtype: :class:`pandas.DataFrame`
        """
        if self.data is None:
            raise ValueError("There is no data")
        params = None
        if not refit:
            if scale not in self.index_fits:
                raise ValueError("There is no stored fit of scale {}".format(scale))
            stored = self.index_fits[scale]["distribution"]
            if distribution is not None and distribution != stored:
                raise ValueError(
                    "The stored fit of scale {} is {}, not {}".format(
                        scale, stored, distribution
                    )
                )
            distribution = stored
            params = self.get_standard_index_params(scale=scale)
        elif distribution is None:
            distribution = self.index_distribution

        df = self.data.sort_values(by=self.dtfield)
        table, params = _indices.get_standard_index(
            dates=df[self.dtfield],
            values=df[self.varfield],
            scale=scale,
            normal_period=self.normal_period,
            distribution=distribution,
            min_coverage=min_coverage,
            params=params,
        )
        if refit:
            self._set_index_fit(
                scale=scale,
                distribution=distribution,
                params=params,
                min_coverage=min_coverage,
            )
        acc_field, index_field = self.get_standard_index_fields(scale=scale)
        return table.rename(
            columns={
                "datetime": self.dtfield,
                "monthly": self.varfield,
                "accumulated": acc_field,
                "index": index_field,
            }
        )

    def get_standard_index_fields(self, scale):
        """
        Get the columns of the sum and of the index of a scale, as
        ``<varfield>_acc_<scale>`` and ``<index_name>_<scale>``. The scale is
        always the text after the last ``_``, e.g. ``"spi_3".rsplit("_", 1)``.

        :param scale: number of months of the sums
        :type scale: int
        :return: names of the sum and index columns
        :rtype: tuple
        """
        return (
            "{}_acc_{}".format(self.varfield, scale),
            "{}_{}".format(self.index_name, scale),
        )

    def _set_index_fit(self, scale, distribution, params, min_coverage):
        """
        Store the fit of a scale, replacing the rows of that scale only.
        """
        df = params.copy()
        df.insert(0, "scale", scale)
        df.insert(2, "distribution", distribution)
        df = df[list(self.get_standard_index_params().columns)]
        if self.index_params is not None:
            others = self.index_params[self.index_params["scale"] != scale]
            df = pd.concat([others, df], ignore_index=True)
        self.index_params = df.sort_values(by=["scale", "month"], ignore_index=True)
        period = self.normal_period
        self.index_fits[scale] = {
            "distribution": distribution,
            "normal_period": None if period is None else [str(p) for p in period],
            "min_coverage": min_coverage,
            "variable": self.varname,
            "units": self.units,
            "fitted_at": pd.Timestamp.now().isoformat(timespec="seconds"),
        }
        return None

    def get_standard_index_params(self, scale=None):
        """
        Get a copy of the stored fits of the standardized index. ``shape``,
        ``loc`` and ``dist_scale`` are the arguments of the ``scipy.stats``
        family; ``scale`` is the number of months.

        :param scale: [optional] number of months. None gives all scales.
        :type scale: int
        :return: one row per scale and month, with the columns ``scale, month,
            distribution, n, p_zero, shape, loc, dist_scale``
        :rtype: :class:`pandas.DataFrame`
        """
        ls_columns = ["scale", "month", "distribution", *_indices.INDEX_PARAMS]
        if self.index_params is None:
            return pd.DataFrame(columns=ls_columns)
        df = self.index_params
        if scale is not None:
            df = df[df["scale"] == scale]
        return df[ls_columns].reset_index(drop=True).copy()

    def save_index_params(self, file):
        """
        Save the stored fits of the standardized index to a JSON file. NaN is
        written as null, and floats keep their full precision.

        :param file: path of the JSON file
        :type file: str
        :return: None
        :rtype: None
        """

        def get_value(v):
            if isinstance(v, (float, np.floating)):
                return None if np.isnan(v) else float(v)
            return int(v) if isinstance(v, (int, np.integer)) else v

        df = self.get_standard_index_params()
        ls_fits = []
        for scale, dc_fit in sorted(self.index_fits.items()):
            df_scale = df[df["scale"] == scale]
            ls_months = [
                {k: get_value(row[k]) for k in ["month", *_indices.INDEX_PARAMS]}
                for row in df_scale.to_dict("records")
            ]
            ls_fits.append(
                {
                    "scale": int(scale),
                    "distribution": dc_fit["distribution"],
                    "normal_period": dc_fit["normal_period"],
                    "min_coverage": dc_fit["min_coverage"],
                    "fitted_at": dc_fit["fitted_at"],
                    "months": ls_months,
                }
            )
        dc = {"variable": self.varname, "units": self.units, "fits": ls_fits}
        with open(file, "w", encoding="utf-8") as f:
            json.dump(dc, f, indent=1)
        return None

    def load_index_params(self, file):
        """
        Load fits of the standardized index from a JSON file of
        :meth:`save_index_params`. The scales in the file replace the stored
        ones; other scales are kept. A file of another variable or units warns.

        :param file: path of the JSON file
        :type file: str
        :return: None
        :rtype: None
        """
        with open(file, encoding="utf-8") as f:
            dc = json.load(f)
        for key, value in [("variable", self.varname), ("units", self.units)]:
            if dc.get(key) != value:
                warnings.warn(
                    "The fits are of {} {}, not {}".format(key, dc.get(key), value)
                )
        for dc_fit in dc["fits"]:
            params = pd.DataFrame(dc_fit["months"]).astype({"month": int, "n": int})
            params = params.fillna(value=np.nan).astype(
                {k: float for k in _indices.INDEX_PARAMS if k != "n"}
            )
            self._set_index_fit(
                scale=dc_fit["scale"],
                distribution=dc_fit["distribution"],
                params=params,
                min_coverage=dc_fit["min_coverage"],
            )
            # as in the file, not as now
            self.index_fits[dc_fit["scale"]].update(
                normal_period=dc_fit["normal_period"],
                variable=dc.get("variable"),
                units=dc.get("units"),
                fitted_at=dc_fit["fitted_at"],
            )
        return None

    def view_standard_index(
        self,
        scale=1,
        distribution=None,
        min_coverage=1.0,
        refit=True,
        show=True,
        return_fig=False,
    ):
        """
        View the standardized index of :meth:`get_standard_index`, in the style
        of the standard anomaly of :meth:`view_anomaly`: threshold at 0, bands of
        0.5, line blue above and red below.

        :param scale: number of months of the sums
        :type scale: int
        :param distribution: as in :meth:`get_standard_index`
        :type distribution: str
        :param min_coverage: as in :meth:`get_standard_index`
        :type min_coverage: float
        :param refit: as in :meth:`get_standard_index`
        :type refit: bool
        :param show: option for showing instead of saving
        :type show: bool
        :param return_fig: option for returning the figure object
        :type return_fig: bool
        :return: figure object if ``return_fig`` is True, else None
        :rtype: :class:`matplotlib.figure.Figure` or None
        """
        df = self.get_standard_index(
            scale=scale,
            distribution=distribution,
            min_coverage=min_coverage,
            refit=refit,
        )
        ts = self._get_anomaly_style_series(
            df=df,
            field=self.get_standard_index_fields(scale=scale)[1],
            units="z-score",
            title="{}-{} ({}) | {} | {} ({}) | Reference {}".format(
                self.index_name.upper(),
                scale,
                self.index_fits[scale]["distribution"],
                self.name,
                self.varname,
                self.varalias,
                self._get_period_text(),
            ),
            step=0.5,
        )
        ts.view_specs["folder"] = self.view_specs["folder"]
        ts.view_specs["filename"] = "{}_{}".format(
            self.view_specs["filename"],
            self.get_standard_index_fields(scale=scale)[1],
        )
        return ts.view(show=show, return_fig=return_fig)

    @staticmethod
    def view_pq_plot(ts_rain, ts_flow, specs, show=True, return_fig=False):

        # setup hard coded of Streamflow specs
        ts_flow.view_specs["zorder_data"] = 2
        ts_flow.view_specs["zorder_histh"] = 2
        ts_flow.view_specs["zorder_cdf"] = 2

        # setup hard coded Rain specs
        ts_rain.view_specs["zorder_data"] = 1
        ts_rain.view_specs["zorder_histh"] = 1
        ts_rain.view_specs["zorder_cdf"] = 1
        ts_rain.view_specs["fill"] = True
        ts_rain.view_specs["color_fill"] = None
        ts_rain.view_specs["fill_only"] = True

        output = TimeSeries.view_compare_times_series(
            ts_first=ts_flow,
            ts_second=ts_rain,
            specs=specs,
            show=show,
            return_fig=return_fig,
        )

        return output


class RainSeries(WaterBalanceSeries):
    """
    A class for representing and working with rainfall time series data.

    **Notes**

    todo notes

    **Examples**

    todo examples


    """

    index_name = "spi"

    def __init__(self, name="MyRainSeries", alias=None):
        # Use the superior initialization from the parent class (TimeSeries)
        super().__init__(name, alias=alias)
        self.varname = "Rain"
        self.varalias = "P"
        self.varfield = "ppt"
        # Overwrite attributes specific to RainSeries
        self.name_object = "Rain Time Series"
        self.gapsize = (
            7 * 72
        )  # Maximum gap size of 1 week assuming measure device turns off when is not raining
        self.rawcolor = "slateblue"
        self.generator_specs.update(
            {
                "baseline": 0.5,
                "topline": 10.0,
                "power": 3.0,
                "memory_days": 1.0,
                "remainder_sd": 2.0,
            }
        )

    def interpolate_gaps(self, inplace=False, method=None):
        # overwrite interpolation method with constant=0
        super().interpolate_gaps(method="constant", constant=0, inplace=inplace)
        return None

    def _set_frequency(self):
        super()._set_frequency()
        # overwrite gapsize to 1 week
        dict_gaps = {
            "second": int(7 * 24 * 60 * 60),
            "minute": int(7 * 24 * 3),
            "hour": int(7 * 24),
            "day": int(7),
            "month": 1,
            "year": 1,
        }
        self.gapsize = dict_gaps[self.dtres]
        return None

    def get_spi(self, scale=1, distribution=None, min_coverage=1.0, refit=True):
        """
        Get the SPI. Same as :meth:`get_standard_index`.
        """
        return self.get_standard_index(
            scale=scale,
            distribution=distribution,
            min_coverage=min_coverage,
            refit=refit,
        )

    def view_spi(
        self,
        scale=1,
        distribution=None,
        min_coverage=1.0,
        refit=True,
        show=True,
        return_fig=False,
    ):
        """
        View the SPI. Same as :meth:`view_standard_index`.
        """
        return self.view_standard_index(
            scale=scale,
            distribution=distribution,
            min_coverage=min_coverage,
            refit=refit,
            show=show,
            return_fig=return_fig,
        )


class StreamflowSeries(WaterBalanceSeries):
    """
    A class for representing and working with streamflow data (specific flow).

    **Notes**

    todo notes

    **Examples**

    todo examples

    """

    index_name = "sri"
    index_distribution = "lognormal"

    def __init__(self, name="MyStreaFlowSeries", alias=None):
        # Use the superior initialization from the parent class (TimeSeries)
        super().__init__(name, alias=alias)
        self.varname = "Streamflow"
        self.varalias = "Q"
        self.varfield = "q"
        # Overwrite attributes specific
        self.name_object = "Streamflow Time Series"
        self.rawcolor = "blue"
        self.generator_specs.update(
            {
                "baseline": 0.5,
                "topline": 4.0,
                "peak_day": 45,
                "power": 2.0,
                "memory_days": 20.0,
                "remainder_sd": 0.3,
            }
        )

    def get_sri(self, scale=1, distribution=None, min_coverage=1.0, refit=True):
        """
        Get the SRI. Same as :meth:`get_standard_index`.
        """
        return self.get_standard_index(
            scale=scale,
            distribution=distribution,
            min_coverage=min_coverage,
            refit=refit,
        )

    def view_sri(
        self,
        scale=1,
        distribution=None,
        min_coverage=1.0,
        refit=True,
        show=True,
        return_fig=False,
    ):
        """
        View the SRI. Same as :meth:`view_standard_index`.
        """
        return self.view_standard_index(
            scale=scale,
            distribution=distribution,
            min_coverage=min_coverage,
            refit=refit,
            show=show,
            return_fig=return_fig,
        )

    def get_baseflow(self):
        # todo docstring
        df = StreamflowSeries.separate_baseflow(
            df=self.data, dt_field=self.dtfield, var_field=self.varfield
        )

        return df

    @staticmethod
    def separate_baseflow(df, dt_field="datetime", var_field="q"):
        # todo docstring

        df = df[[dt_field, var_field]].copy()

        # todo develop -- improve with method options
        w_size = 1
        v_rises = np.zeros(len(df))
        for i in range(w_size, len(v_rises) - w_size):
            lcl_v = df[var_field].values[i]
            lcl_v_last = df[var_field].values[i - w_size]
            lcl_v_next = df[var_field].values[i + w_size]
            if lcl_v_next > lcl_v and lcl_v_last >= lcl_v:
                v_rises[i] = lcl_v

        df_qb = df.copy()
        df_qb["qb"] = v_rises
        df_qb["qb"] = df_qb["qb"].replace(0, np.nan)
        df_qb.dropna(inplace=True)

        ts = StreamflowSeries()
        ts.varfield = "qb"

        # todo develop -- handle gapsize better
        ts.gapsize = 100

        ts.set_data(input_df=df_qb, input_dtfield=dt_field, input_varfield="qb")
        ts.standardize()
        df_qb = ts.interpolate_gaps(method="linear", inplace=False)
        df_qb = df_qb[[ts.dtfield, f"{ts.varfield}_interp"]].copy()
        df_qb = df_qb.rename(
            columns={f"{ts.varfield}_interp": ts.varfield, ts.dtfield: dt_field}
        )
        df = pd.merge(left=df_qb, right=df, on=dt_field, how="left")

        # fix qb
        vq = df[var_field].values
        vqb = df["qb"].values
        df["qb"] = np.where(vqb > vq, vq, vqb)

        # get qq
        df["qq"] = df[var_field] - df["qb"]

        return df


class AETSeries(WaterBalanceSeries):
    """
    A class for representing and working with actual evapotranspiration (AET) data.
    The data field stays ``et``.

    **Notes**

    todo notes

    **Examples**

    todo examples

    """

    def __init__(self, name="MyAETSeries", alias=None):
        # Use the superior initialization from the parent class
        super().__init__(name, alias=alias)
        self.varname = "ET"
        self.varfield = "et"
        # Overwrite attributes specific
        self.name_object = "ET Time Series"
        self.rawcolor = "red"
        self.generator_specs.update(
            {
                "baseline": 2.0,
                "topline": 4.5,
                "memory_days": 2.0,
                "remainder_sd": 0.5,
            }
        )


class PETSeries(WaterBalanceSeries):
    """
    A class for representing and working with potential evapotranspiration (PET) data.

    **Notes**

    todo notes

    **Examples**

    todo examples

    """

    def __init__(self, name="MyPETSeries", alias=None):
        # Use the superior initialization from the parent class (TimeSeries)
        super().__init__(name, alias=alias)
        self.varname = "PET"
        self.varalias = "PET"
        self.varfield = "pet"
        # Overwrite attributes specific
        self.name_object = "PET Time Series"
        self.rawcolor = "darkred"
        self.generator_specs.update(
            {
                "baseline": 3.0,
                "topline": 5.5,
                "memory_days": 2.0,
                "remainder_sd": 0.5,
            }
        )


# Other
# ----------------------------------------------------------------------


class TemperatureSeries(TimeSeries):
    """
    A class for representing and working with temperature time series data.

    **Notes**

    todo notes

    **Examples**

    todo examples

    """

    def __init__(self, name="MyTemperatureSeries", alias=None):
        # Use the superior initialization from the parent class (TimeSeries)
        super().__init__(name, alias=alias)
        self.varname = "Temperature"
        self.varalias = "TAS"
        self.varfield = "tas"
        self.units = "Celsius"
        # Overwrite attributes specific
        self.name_object = "Temperature Time Series"
        self.agg = "mean"  # Aggregation method,
        self.gapsize = 6  # Maximum gap size of 6 hours assuming hourly Temperature
        self.datarange_max = 50
        self.datarange_min = -20
        self.rawcolor = "orange"
        self.generator_specs.update(
            {
                "baseline": 18.0,
                "topline": 28.0,
                "memory_days": 3.0,
                "remainder_sd": 1.5,
                "change_per_year": 0.03,
            }
        )


class StageSeries(TimeSeries):
    """
    A class for representing and working with river stage time series data.


    **Notes**

    todo notes

    **Examples**

    todo examples


    """

    def __init__(self, name="MyStageSeries", alias=None):
        """
        Initialize a ``StageSeries`` object.
        """
        # Use the superior initialization from the parent class (TimeSeries)
        super().__init__(name, alias=alias)
        self.varname = "Stage"
        self.varalias = "H"
        self.varfield = "H"
        self.units = "cm"
        # Overwrite attributes specific to StageSeries
        self.name_object = "Stage Time Series"
        self.agg = "mean"  # Aggregation method, set to "mean" by default
        self.gapsize = 10  # Maximum gap size allowed for data interpolation
        # Extra attributes specific to StageSeries
        self.upstream_area = None
        self.generator_floor = 0.0
        self.generator_specs.update(
            {
                "baseline": 50.0,
                "topline": 200.0,
                "peak_day": 45,
                "power": 2.0,
                "memory_days": 20.0,
                "remainder_sd": 10.0,
            }
        )

    def get_metadata(self):
        # Get metadata from the base class (TimeSeries)
        base_metadata = super().get_metadata()
        # Additional TimeSeries-specific metadata
        extra_metadata = {
            "UpstreamArea": self.upstream_area,
        }
        # Combine both base and specific metadata
        base_metadata.update(extra_metadata)
        return base_metadata


class DischargeSeries(TimeSeries):
    """
    A class for representing and working with discharge time series data (volumentric flow).

    **Notes**

    todo notes

    **Examples**

    todo examples

    """

    def __init__(self, name="MyFlowSeries", alias=None):
        # Use the superior initialization from the parent class (TimeSeries)
        super().__init__(name, alias=alias)
        self.varname = "Discharge"
        self.varfield = "Q"
        self.varalias = self.varfield
        self.units = "m3/s"
        # Overwrite attributes specific
        self.name_object = "Discharge Time Series"
        self.agg = "mean"  # Aggregation method, set to "mean" by default
        self.gapsize = 6  # Maximum gap size of 6 hours assuming hourly Flow
        self.datarange_max = 300000  # Amazon discharge
        self.datarange_min = 0
        self.rawcolor = "navy"
        # Specific attributes
        self.upstream_area = None  # in sq km
        self.generator_floor = 0.0
        self.generator_specs.update(
            {
                "baseline": 5.0,
                "topline": 40.0,
                "peak_day": 45,
                "power": 2.0,
                "memory_days": 20.0,
                "remainder_sd": 3.0,
            }
        )

    def to_streamflow(self):
        """
        Convert the discharge to streamflow depth over ``upstream_area`` (km2):
        depth (mm) = Q (m3/s) x interval (s) / (area x 1000), with the intervals
        of :func:`plans.stochastic.indices.get_record_ends`. For daily data, this
        is 86.4 Q / A. Missing values stay missing.

        :return: new series with the name, alias and ``normal_period`` of this one
        :rtype: :class:`StreamflowSeries`
        """
        if self.data is None:
            raise ValueError("There is no data")
        if self.upstream_area is None:
            raise ValueError("Set upstream_area (km2) first")
        df = self.data.sort_values(by=self.dtfield)
        flow = StreamflowSeries(name=self.name, alias=self.alias)
        flow.normal_period = self.normal_period
        flow.set_data(
            input_df=pd.DataFrame(
                {
                    self.dtfield: df[self.dtfield],
                    flow.varfield: _indices.get_depth_from_discharge(
                        dates=df[self.dtfield],
                        q=df[self.varfield],
                        area_km2=self.upstream_area,
                    ),
                }
            ),
            input_dtfield=self.dtfield,
            input_varfield=flow.varfield,
        )
        return flow

    @staticmethod
    def view_cfcs(freqs, specs=None, show=True, colors=None, labels=None):
        import matplotlib.pyplot as plt

        default_specs = {
            "folder": "C:/data",
            "filename": "cfcs",
            "fig_format": "jpg",
            "dpi": 300,
            "width": 4,
            "height": 6,
            "xmin": 0,
            "xmax": 100,
            "ymin": 0,
            "ymin_log": 1,
            "ymax": None,
            "log": True,
            "title": "CFCs",
            "ylabel": "m3/s",
            "xlabel": "Exeed. Prob. (%)",
        }
        # get specs
        if specs is not None:
            default_specs.update(specs)
        specs = default_specs.copy()

        # --------------------- figure setup --------------------- #
        fig = plt.figure(figsize=(specs["width"], specs["height"]))  # Width, Height

        # handle min max
        if specs["ymax"] is None:
            lst_max = [freq["Values"].max() for freq in freqs]
            specs["ymax"] = max(lst_max)

        if colors is None:
            colors = ["navy" for freq in freqs]
        if labels is None:
            labels = [None for freq in freqs]

        # --------------------- plotting --------------------- #
        for i in range(len(freqs)):
            plt.plot(
                freqs[i]["Exceedance"],
                freqs[i]["Values"],
                color=colors[i],
                label=labels[i],
            )
        if labels is not None:
            plt.legend()

        # --------------------- post-plotting --------------------- #
        # set basic plotting stuff
        plt.title(specs["title"])
        plt.ylabel(specs["ylabel"])
        plt.xlabel(specs["xlabel"])
        plt.xlim(specs["xmin"], specs["xmax"])
        if specs["log"]:
            plt.ylim(specs["ymin_log"], 1.2 * specs["ymax"])
            plt.yscale("log")
        else:
            plt.ylim(specs["ymin"], 1.2 * specs["ymax"])

        # Get current axes
        ax = plt.gca()
        # Set the y-ticks more densely
        ax.set_yticks([1, 2.5, 5, 10, 25, 50, 100, 250, 500])

        # Adjust layout to prevent cutoff
        plt.tight_layout()

        # --------------------- end --------------------- #
        # show or save
        if show:
            plt.show()
            return None
        else:
            file_path = "{}/{}.{}".format(
                specs["folder"], specs["filename"], specs["fig_format"]
            )
            plt.savefig(file_path, dpi=specs["dpi"])
            plt.close(fig)
            return file_path


# ------------- TIME SERIES COLLECTIONS -------------  #


class RainSeriesCluster(TimeSeriesCluster):
    """
    Cluster of rainfall series from different sites (e.g., a rain gauge network).
    """

    def __init__(self, name="MyRSCluster"):
        super().__init__(name=name, base_object=RainSeries)
        # overwrite parent attributes
        self.name_object = "Rainfall Series Cluster"
        self._set_view_specs()


class TemperatureSeriesCluster(TimeSeriesCluster):
    """
    Cluster of temperature series from different sites (e.g., a weather station network).
    """

    def __init__(self, name="MyTSCluster"):
        super().__init__(name=name, base_object=TemperatureSeries)
        # overwrite parent attributes
        self.name_object = "Temperature Series Cluster"
        self._set_view_specs()


class StageSeriesCollection(TimeSeriesCluster):
    # todo docstring
    def __init__(self, name="MySSColection"):
        # todo docstring
        super().__init__(name=name, base_object=StageSeries)
        # overwrite parent attributes
        self.name_object = "Stage Series Collection"
        self._set_view_specs()

    def set_data(self, df_info, src_dir=None, filter_dates=None):
        # generic part
        super().set_data(df_info=df_info, filter_dates=filter_dates)
        # custom part
        for i in range(len(df_info)):
            name = df_info["Name"].values[i]
            self.collection[name].upstream_area = df_info["UpstreamArea"].values[i]
        self.update(details=True)
        return None


if __name__ == "__main__":
    print("Hello World")
    # todo [move to testing]
