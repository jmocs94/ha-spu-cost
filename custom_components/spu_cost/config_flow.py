"""Config flow for SPU Cost."""

from __future__ import annotations

from typing import Any

import voluptuous as vol

from homeassistant.config_entries import ConfigFlow, ConfigFlowResult
from homeassistant.helpers.selector import (
    DateSelector,
    EntitySelector,
    EntitySelectorConfig,
    StatisticSelector,
)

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
)

_NUMBER = EntitySelector(EntitySelectorConfig(domain="input_number"))


class SpuCostConfigFlow(ConfigFlow, domain=DOMAIN):
    """Pick the usage statistics and the price helpers."""

    VERSION = 1

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Handle the only step."""
        if user_input is not None:
            return self.async_create_entry(title="SPU Cost", data=user_input)
        return self.async_show_form(
            step_id="user",
            data_schema=vol.Schema(
                {
                    vol.Required(CONF_START): DateSelector(),
                    vol.Required(CONF_ELECTRIC): StatisticSelector(),
                    vol.Required(CONF_ON_PEAK): _NUMBER,
                    vol.Required(CONF_OFF_PEAK): _NUMBER,
                    vol.Optional(CONF_ADJUSTMENT): _NUMBER,
                    vol.Optional(CONF_WATER): StatisticSelector(),
                    vol.Optional(CONF_WATER_RATE): _NUMBER,
                    vol.Optional(CONF_SEWER_RATE): _NUMBER,
                }
            ),
        )
