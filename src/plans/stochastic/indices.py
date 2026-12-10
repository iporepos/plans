# SPDX-License-Identifier: GPL-3.0-or-later
#
# Copyright (C) 2025 The Project Authors
# See pyproject.toml for authors/maintainers.
# See LICENSE for license details.
r"""
Standardized indices of accumulated depths, such as SPI and SRI.

Depths (e.g. mm of rain or runoff) are split into calendar months, accumulated
over a number of months (the scale), and fitted per calendar month. Zeros are
counted apart, with probability :math:`p_0`, and a family :math:`F` is fitted to
the positive values. The index of an accumulated value :math:`x` is the standard
normal quantile of its cumulative probability:

.. math::

    H(x) = p_0 + (1 - p_0) F(x), \qquad z = \Phi^{-1}(H(x))

with :math:`H = p_0` at zero. Families are ``gamma`` (location at 0, maximum
likelihood), ``lognormal`` (mean and standard deviation of the logs) and
``pearson3`` (moments). Functions take plain dates and values, so they know
nothing about variables or units.
"""

# IMPORTS
# ***********************************************************************
# import modules from other libs

# External imports
# =======================================================================
import numpy as np
import pandas as pd

# CONSTANTS
# ***********************************************************************
# define constants in uppercase

__all__ = [
    "get_record_ends",
    "get_monthly_totals",
    "fit_index_reference",
    "apply_index_fit",
    "get_standard_index",
    "get_depth_from_discharge",
]

INDEX_LIMIT = 5.0  # indices are clipped to +/- this value
INDEX_DISTRIBUTIONS = ("gamma", "lognormal", "pearson3")
INDEX_PARAMS = ("n", "p_zero", "shape", "loc", "dist_scale")


# FUNCTIONS
# ***********************************************************************


def _get_family(distribution):
    """
    Get the ``scipy.stats`` family of a distribution name.
    """
    from scipy import stats

    dc_families = {
        "gamma": stats.gamma,
        "lognormal": stats.lognorm,
        "pearson3": stats.pearson3,
    }
    if distribution not in dc_families:
        raise ValueError(
            "distribution must be one of {}".format(", ".join(INDEX_DISTRIBUTIONS))
        )
    return dc_families[distribution]


def get_record_ends(dates):
    """
    Get the interval of each record, whose timestamp is its start.

    A record lasts until the next timestamp if that gap is at most 1.5 time
    steps (the median gap), else one time step, so real gaps stay uncovered.
    Monthly records (median gap of 28 to 31 days) cover the calendar month of
    their timestamp, so month-start and month-end labels both work.

    :param dates: timestamps, sorted and unique
    :type dates: array-like
    :return: starts and ends of the intervals
    :rtype: tuple of :class:`pandas.DatetimeIndex`
    """
    t = pd.DatetimeIndex(dates)
    if len(t) < 2:
        raise ValueError("At least two records are needed to infer the time step")
    gaps = t[1:] - t[:-1]
    if (gaps <= pd.Timedelta(0)).any():
        raise ValueError("Timestamps must be sorted and unique")
    step = pd.Series(gaps).median()
    if pd.Timedelta("28D") <= step <= pd.Timedelta("31D"):
        start = t.to_period("M").to_timestamp()
        return start, start + pd.offsets.MonthBegin(1)
    ends = np.where(gaps <= 1.5 * step, t[1:], t[:-1] + step)
    ends = pd.DatetimeIndex(np.append(ends, t[-1] + step))
    return t, ends


def get_monthly_totals(dates, values, min_coverage=1.0):
    """
    Get the monthly totals of depths, splitting each record over the months
    its interval overlaps, in proportion to the time in each.

    A month with less than ``min_coverage`` of its duration covered by valid
    records is NaN. Missing data is never filled.

    :param dates: timestamps (interval starts), sorted and unique
    :type dates: array-like
    :param values: depths of the records, NaN for missing
    :type values: array-like
    :param min_coverage: share of the month that must be covered, from 0 to 1
    :type min_coverage: float
    :return: totals indexed by the month start
    :rtype: :class:`pandas.Series`
    """
    starts, ends = get_record_ends(dates=dates)
    if pd.Series(ends - starts).median() > pd.Timedelta("31D"):
        raise ValueError("The time step is coarser than monthly")
    values = np.asarray(values, dtype=float)
    months = pd.period_range(
        start=starts[0], end=ends[-1] - pd.Timedelta(1, "ns"), freq="M"
    )
    total = pd.Series(0.0, index=months)
    covered = pd.Series(0.0, index=months)

    is_valid = ~np.isnan(values)
    starts, ends, values = starts[is_valid], ends[is_valid], values[is_valid]
    month_start = starts.to_period("M")
    month_end = (ends - pd.Timedelta(1, "ns")).to_period("M")
    seconds = (ends - starts).total_seconds().to_numpy()

    # records inside one month, at once
    is_inside = month_start == month_end
    total = total.add(
        pd.Series(values[is_inside]).groupby(month_start[is_inside]).sum(),
        fill_value=0.0,
    )
    covered = covered.add(
        pd.Series(seconds[is_inside]).groupby(month_start[is_inside]).sum(),
        fill_value=0.0,
    )
    # records across months, split by time
    for a, b, v in zip(starts[~is_inside], ends[~is_inside], values[~is_inside]):
        month, left = a.to_period("M"), a
        while left < b:
            right = min(b, (month + 1).to_timestamp())
            total[month] += v * (right - left) / (b - a)
            covered[month] += (right - left).total_seconds()
            left, month = right, month + 1

    length = (months + 1).to_timestamp() - months.to_timestamp()
    share = covered.to_numpy() / length.total_seconds().to_numpy()
    total = total.where(share >= min_coverage - 1e-9)
    total.index = months.to_timestamp()
    return total


def fit_index_reference(reference, distribution="gamma"):
    """
    Fit a distribution to reference values. Zeros are counted apart and the
    family is fitted to the positive values.

    :param reference: reference values, NaN ignored
    :type reference: array-like
    :param distribution: ``"gamma"``, ``"lognormal"`` or ``"pearson3"``
    :type distribution: str
    :return: fit. Keys: n, p_zero, shape, loc, dist_scale (the arguments of the
        ``scipy.stats`` family). Parameters are NaN with fewer than 3 distinct
        positive values.
    :rtype: dict
    """
    from scipy import stats

    _get_family(distribution=distribution)
    ref = np.asarray(reference, dtype=float)
    ref = ref[~np.isnan(ref)]
    positive = ref[ref > 0]
    p_zero = 1 - len(positive) / len(ref) if len(ref) else np.nan
    dc_fit = {
        "n": len(ref),
        "p_zero": p_zero,
        "shape": np.nan,
        "loc": np.nan,
        "dist_scale": np.nan,
    }
    if len(np.unique(positive)) < 3:
        return dc_fit
    if distribution == "gamma":
        shape, loc, scale = stats.gamma.fit(positive, floc=0)
    elif distribution == "lognormal":
        log = np.log(positive)
        shape, loc, scale = log.std(ddof=1), 0.0, np.exp(log.mean())
    else:  # Pearson III by moments
        shape = stats.skew(positive, bias=False)
        loc, scale = positive.mean(), positive.std(ddof=1)
    dc_fit.update(shape=float(shape), loc=float(loc), dist_scale=float(scale))
    return dc_fit


def apply_index_fit(x, fit, distribution="gamma"):
    """
    Get the standardized index of values from a fit, clipped to +/- 5.

    :param x: values, NaN for missing
    :type x: array-like
    :param fit: fit of :func:`fit_index_reference`
    :type fit: dict
    :param distribution: distribution of the fit
    :type distribution: str
    :return: indices, NaN where the value or the fit is missing
    :rtype: :class:`numpy.ndarray`
    """
    from scipy import stats

    family = _get_family(distribution=distribution)
    x = np.asarray(x, dtype=float)
    z = np.full(x.shape, np.nan)
    if np.isnan(fit["shape"]):
        return z
    dist = family(fit["shape"], loc=fit["loc"], scale=fit["dist_scale"])
    is_ok = ~np.isnan(x)
    # zeros take the probability of zero
    cdf = np.where(x[is_ok] > 0, dist.cdf(x[is_ok]), 0.0)
    h = fit["p_zero"] + (1 - fit["p_zero"]) * cdf
    z[is_ok] = np.clip(stats.norm.ppf(h), -INDEX_LIMIT, INDEX_LIMIT)
    return z


def get_standard_index(
    dates,
    values,
    scale=1,
    normal_period=None,
    distribution="gamma",
    min_coverage=1.0,
    params=None,
):
    """
    Get a standardized index of depths, such as SPI, by month.

    Monthly totals of :func:`get_monthly_totals` are summed over ``scale``
    months (a missing month in the window blanks the sum), and each calendar
    month is fitted on the sums whose month start is inside ``normal_period``.

    :param dates: timestamps (interval starts), sorted and unique
    :type dates: array-like
    :param values: depths, non-negative, NaN for missing
    :type values: array-like
    :param scale: number of months of the sums
    :type scale: int
    :param normal_period: [optional] reference period as ``(start, end)``.
        None is the whole record.
    :type normal_period: tuple
    :param distribution: ``"gamma"``, ``"lognormal"`` or ``"pearson3"``
    :type distribution: str
    :param min_coverage: share of a month that must be covered, from 0 to 1
    :type min_coverage: float
    :param params: [optional] stored fit, one row per month with the columns
        ``month`` and those of :func:`fit_index_reference`. If given, nothing
        is fitted.
    :type params: :class:`pandas.DataFrame`
    :return: table with the columns ``datetime`` (month start), ``monthly``,
        ``accumulated`` and ``index``, and the fit by month
    :rtype: tuple
    """
    if int(scale) != scale or scale < 1:
        raise ValueError("scale must be a positive integer (months)")
    scale = int(scale)
    _get_family(distribution=distribution)
    if np.nanmin(np.asarray(values, dtype=float)) < 0:
        raise ValueError("Negative values cannot be fitted")
    monthly = get_monthly_totals(dates=dates, values=values, min_coverage=min_coverage)
    acc = monthly.rolling(scale, min_periods=scale).sum()
    # rolling sums can leave tiny residues where the true sum is zero
    acc = acc.mask(acc.abs() < 1e-9, 0.0)

    # FIT
    # -------------------------------------------------------------------
    if params is None:
        ref = acc
        if normal_period is not None:
            start, end = (pd.Timestamp(d) for d in normal_period)
            ref = acc[(acc.index >= start) & (acc.index <= end)]
        params = pd.DataFrame(
            [
                {
                    "month": m,
                    **fit_index_reference(
                        reference=ref[ref.index.month == m], distribution=distribution
                    ),
                }
                for m in range(1, 13)
            ]
        )

    # APPLY
    # -------------------------------------------------------------------
    z = np.full(len(acc), np.nan)
    for row in params.to_dict("records"):
        is_month = acc.index.month == row["month"]
        z[is_month] = apply_index_fit(
            x=acc[is_month], fit=row, distribution=distribution
        )
    table = pd.DataFrame(
        {
            "datetime": monthly.index,
            "monthly": monthly.values,
            "accumulated": acc.values,
            "index": z,
        }
    )
    return table, params


def get_depth_from_discharge(dates, q, area_km2):
    """
    Convert mean discharge over each interval to depth over the area. Intervals
    are those of :func:`get_record_ends`; for daily data, depth is 86.4 Q / A.

    :param dates: timestamps (interval starts), sorted and unique
    :type dates: array-like
    :param q: discharge in m3/s, NaN for missing
    :type q: array-like
    :param area_km2: area in km2
    :type area_km2: float
    :return: depth in mm
    :rtype: :class:`numpy.ndarray`
    """
    starts, ends = get_record_ends(dates=dates)
    seconds = (ends - starts).total_seconds().to_numpy()
    return np.asarray(q, dtype=float) * seconds / (area_km2 * 1000.0)
