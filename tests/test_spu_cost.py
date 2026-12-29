from datetime import date, datetime, timedelta
import pytest
from homeassistant.components.recorder import get_instance
from homeassistant.components.recorder.models import StatisticMeanType
from homeassistant.components.recorder.statistics import async_add_external_statistics, statistics_during_period
from homeassistant.util import dt as dt_util
from pytest_homeassistant_custom_component.common import async_fire_time_changed
from pytest_homeassistant_custom_component.components.recorder.common import async_wait_recording_done
from custom_components.spu_cost.pricing import is_holiday, is_on_peak

E_ID, W_ID = "mymeter:e", "mymeter:w"

@pytest.fixture(autouse=True)
def _custom(recorder_mock, enable_custom_integrations):
    yield

def test_rules():
    for d in [(2026,1,1),(2026,5,25),(2026,9,7),(2026,11,26),(2026,12,25),(2027,7,5)]:
        assert is_holiday(date(*d)), d
    for d in [(2026,11,27),(2026,5,18),(2026,9,14),(2026,7,6),(2026,12,28)]:
        assert not is_holiday(date(*d)), d
    assert not is_on_peak(datetime(2026,12,28,7)); assert is_on_peak(datetime(2026,12,28,8))
    assert is_on_peak(datetime(2026,12,28,19)); assert not is_on_peak(datetime(2026,12,28,20))
    assert not is_on_peak(datetime(2026,12,27,12))

def put(hass, sid, unit, cls, start, values, base=0.0):
    s, out = base, []
    for i, v in enumerate(values):
        s += v
        out.append({"start": start + timedelta(hours=i), "state": v, "sum": s})
    async_add_external_statistics(hass, {"has_sum": True, "mean_type": StatisticMeanType.NONE, "name": sid, "source": "mymeter", "statistic_id": sid, "unit_class": cls, "unit_of_measurement": unit}, out)

async def read(hass, sid):
    r = await get_instance(hass).async_add_executor_job(statistics_during_period, hass, datetime(2020,1,1,tzinfo=dt_util.UTC), None, {sid}, "hour", None, {"sum", "change", "state"})
    return r.get(sid, [])

async def test_flow_costs_and_updates(hass, freezer):
    await hass.config.async_set_time_zone("America/Chicago")
    tz = dt_util.get_default_time_zone()
    start = datetime(2026, 12, 1, tzinfo=tz)
    freezer.move_to(datetime(2026, 12, 29, 12, tzinfo=tz))
    hours = 24 * 28
    put(hass, E_ID, "kWh", "energy", start.astimezone(dt_util.UTC), [1.0] * hours)
    put(hass, W_ID, "ft³", "volume", start.astimezone(dt_util.UTC), [2.0] * hours)
    await async_wait_recording_done(hass)
    for k, v in {"on": .1705, "off": .082, "adj": .0047, "wat": 2.38, "sew": 4.52}.items():
        hass.states.async_set(f"input_number.{k}", str(v))
    f = await hass.config_entries.flow.async_init("spu_cost", context={"source": "user"})
    assert f["type"] == "form"
    f = await hass.config_entries.flow.async_configure(f["flow_id"], {"start_date": "2026-12-01", "electric_statistic": E_ID, "on_peak_rate": "input_number.on", "off_peak_rate": "input_number.off", "power_cost_adjustment": "input_number.adj", "water_statistic": W_ID, "water_rate": "input_number.wat", "sewer_rate": "input_number.sew"})
    assert f["type"] == "create_entry"
    await hass.async_block_till_done(); await async_wait_recording_done(hass)
    rows = await read(hass, "spu_cost:electric_cost")
    on = sum(1 for i in range(hours) if is_on_peak(start + timedelta(hours=i)))
    assert on == 19 * 12  # 20 weekdays minus Christmas
    want = on * .1752 + (hours - on) * .0867
    assert len(rows) == hours and rows[-1]["sum"] == pytest.approx(want, abs=1e-3)
    w = await read(hass, "spu_cost:water_cost")
    assert w[-1]["sum"] == pytest.approx(hours * 2 * .069, abs=1e-3)
    # rerun: nothing doubles
    async def tick():
        freezer.tick(3601); async_fire_time_changed(hass)
        await hass.async_block_till_done(wait_background_tasks=True); await async_wait_recording_done(hass)
    await tick()
    again = await read(hass, "spu_cost:electric_cost")
    assert len(again) == hours and again[-1]["sum"] == pytest.approx(want, abs=1e-3)
    # new data and a new rate: only the last 10 days change
    hass.states.async_set("input_number.off", "0.182")
    put(hass, E_ID, "kWh", "energy", (start + timedelta(days=28)).astimezone(dt_util.UTC), [1.0] * 5, base=hours)
    await async_wait_recording_done(hass); await tick()
    new = await read(hass, "spu_cost:electric_cost")
    assert len(new) == hours + 5
    assert new[100]["sum"] == pytest.approx(rows[100]["sum"])
    assert all(b["sum"] >= a["sum"] for a, b in zip(new, new[1:]))
    assert new[-1]["sum"] == pytest.approx(sum(r["state"] for r in new), abs=1e-2)
    # a missing rate leaves everything alone
    hass.states.async_set("input_number.on", "unavailable"); await tick()
    assert (await read(hass, "spu_cost:electric_cost"))[-1]["sum"] == new[-1]["sum"]
    entry = hass.config_entries.async_entries("spu_cost")[0]
    assert await hass.config_entries.async_unload(entry.entry_id)
