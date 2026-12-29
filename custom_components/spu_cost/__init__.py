"""Hourly cost statistics for the Energy dashboard."""

from __future__ import annotations

import asyncio
from collections.abc import Callable
from datetime import UTC, datetime
import logging

from homeassistant.components.recorder import get_instance
from homeassistant.components.recorder.models import (
    StatisticData,
    StatisticMeanType,
    StatisticMetaData,
)
from homeassistant.components.recorder.statistics import (
    async_add_external_statistics,
    get_last_statistics,
    statistics_during_period,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.event import async_track_time_interval
from homeassistant.helpers.start import async_at_started
from homeassistant.util import dt as dt_util

from .const import (
    CONF_ADJUSTMENT,
    CONF_ELECTRIC,
    CONF_OFF_PEAK,
    CONF_ON_PEAK,
    CONF_SEWER_RATE,
    CONF_START,
    CONF_WATER,
    CONF_WATER_RATE,
    DOMAIN,
    ELECTRIC_COST_ID,
    OVERLAP,
    UPDATE_INTERVAL,
    WATER_COST_ID,
)
from .pricing import is_on_peak

_LOGGER = logging.getLogger(__name__)
_EPOCH = datetime(2000, 1, 1, tzinfo=UTC)


def _rate(hass: HomeAssistant, entity_id: str | None) -> float | None:
    """Read a price helper; an unset optional helper counts as 0."""
    if not entity_id:
        return 0.0
    state = hass.states.get(entity_id)
    try:
        return float(state.state) if state else None
    except ValueError:
        return None


async def _update_cost(
    hass: HomeAssistant,
    source_id: str,
    cost_id: str,
    name: str,
    first_start: datetime,
    price: Callable[[datetime], float],
) -> None:
    """Price the newest usage hours and store them as a cost statistic."""
    recorder = get_instance(hass)
    last = await recorder.async_add_executor_job(
        get_last_statistics, hass, 1, cost_id, False, {"sum"}
    )
    last_start: float | None = None
    start = first_start
    if last.get(cost_id):
        last_start = float(last[cost_id][0]["start"])
        start = max(first_start, dt_util.utc_from_timestamp(last_start) - OVERLAP)

    usage = (
        await recorder.async_add_executor_job(
            statistics_during_period,
            hass, start, None, {source_id}, "hour", None, {"change"},
        )
    ).get(source_id, [])
    rows = [row for row in usage if row.get("change") is not None]
    if not rows:
        _LOGGER.debug("No usage found in %s", source_id)
        return
    if last_start is not None and float(rows[-1]["start"]) < last_start:
        _LOGGER.warning("%s ends before the stored cost; nothing changed", source_id)
        return

    total = 0.0
    if last_start is not None:
        first = dt_util.utc_from_timestamp(float(rows[0]["start"]))
        earlier = (
            await recorder.async_add_executor_job(
                statistics_during_period,
                hass, _EPOCH, first, {cost_id}, "hour", None, {"sum"},
            )
        ).get(cost_id, [])
        prior = [r for r in earlier if float(r["start"]) < first.timestamp()]
        if prior:
            total = float(prior[-1]["sum"] or 0)

    data: list[StatisticData] = []
    for row in rows:
        hour = dt_util.utc_from_timestamp(float(row["start"]))
        cost = max(0.0, float(row["change"])) * price(dt_util.as_local(hour))
        total += cost
        data.append(StatisticData(start=hour, state=round(cost, 6), sum=round(total, 6)))

    async_add_external_statistics(
        hass,
        StatisticMetaData(
            has_sum=True,
            mean_type=StatisticMeanType.NONE,
            name=name,
            source=DOMAIN,
            statistic_id=cost_id,
            unit_class=None,
            unit_of_measurement=None,
        ),
        data,
    )


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Start the hourly cost update."""
    conf = entry.data
    first_start = dt_util.start_of_local_day(dt_util.parse_date(conf[CONF_START]))
    lock = asyncio.Lock()

    async def _update(_: object = None) -> None:
        async with lock:
            on_peak = _rate(hass, conf[CONF_ON_PEAK])
            off_peak = _rate(hass, conf[CONF_OFF_PEAK])
            adjustment = _rate(hass, conf.get(CONF_ADJUSTMENT))
            if None in (on_peak, off_peak, adjustment):
                _LOGGER.warning("An electric rate helper has no value; skipped")
            else:
                await _update_cost(
                    hass, conf[CONF_ELECTRIC], ELECTRIC_COST_ID,
                    "Sun Prairie Electric Cost", first_start,
                    lambda t: (on_peak if is_on_peak(t) else off_peak) + adjustment,
                )
            if not conf.get(CONF_WATER):
                return
            water = _rate(hass, conf.get(CONF_WATER_RATE))
            sewer = _rate(hass, conf.get(CONF_SEWER_RATE))
            if None in (water, sewer):
                _LOGGER.warning("A water rate helper has no value; skipped")
            else:
                await _update_cost(
                    hass, conf[CONF_WATER], WATER_COST_ID,
                    "Sun Prairie Water and Sewer Cost", first_start,
                    lambda _t: (water + sewer) / 100,
                )

    entry.async_on_unload(async_at_started(hass, _update))
    entry.async_on_unload(async_track_time_interval(hass, _update, UPDATE_INTERVAL))
    return True


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Unload; the listeners are removed by the entry."""
    return True
