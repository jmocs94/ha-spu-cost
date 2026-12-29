"""Constants for SPU Cost."""

from datetime import timedelta

DOMAIN = "spu_cost"

CONF_START = "start_date"
CONF_ELECTRIC = "electric_statistic"
CONF_ON_PEAK = "on_peak_rate"
CONF_OFF_PEAK = "off_peak_rate"
CONF_ADJUSTMENT = "power_cost_adjustment"
CONF_WATER = "water_statistic"
CONF_WATER_RATE = "water_rate"
CONF_SEWER_RATE = "sewer_rate"

ELECTRIC_COST_ID = f"{DOMAIN}:electric_cost"
WATER_COST_ID = f"{DOMAIN}:water_cost"

UPDATE_INTERVAL = timedelta(hours=1)
# The usage source rewrites its last 7 days, so reprice a little more than that.
OVERLAP = timedelta(days=10)
