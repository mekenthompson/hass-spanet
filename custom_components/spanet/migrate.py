"""Move status entities from the sensor domain to binary_sensor."""
from __future__ import annotations

import logging

from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers import issue_registry as ir

from .binary_sensor import binary_sensor_names
from .const import DOMAIN

_LOGGER = logging.getLogger(__name__)


def _strip(value: str) -> str:
    return "".join(c for c in value if c.isalnum() or c == "_")


@callback
def async_migrate_binary_sensors(hass: HomeAssistant, entry, coordinators) -> None:
    """Re-register on/off status entities in the binary_sensor domain.

    Earlier versions added them through the sensor platform, so they lived
    at sensor.<name> with "on"/"off" text states. Keep each entity's object
    id, name, icon and disabled state; only the domain changes. A repair
    issue lists the renamed entities so dashboards and automations can be
    updated.
    """
    registry = er.async_get(hass)
    moved: list[str] = []
    for coordinator in coordinators:
        names = [name for name, _key in binary_sensor_names(coordinator)]
        stripped = [_strip(name) for name in names]
        # "Pump 1" and "Pump -1" shared one old unique id; it belonged to
        # whichever was added first, give it to "Pump 1" (no minus sign).
        for name in sorted(names, key=lambda n: "-" in n):
            suffix = _strip(f"{coordinator.spa_id}_{name}")
            new_name = name
            if "-" in name and stripped.count(_strip(name)) > 1:
                new_name = name.replace("-", "m")
            old_id = registry.async_get_entity_id("sensor", DOMAIN, f"sensor.{suffix}")
            if old_id is None:
                continue
            old = registry.async_get(old_id)
            new_unique_id = f"binary_sensor.{_strip(f'{coordinator.spa_id}_{new_name}')}"
            if registry.async_get_entity_id("binary_sensor", DOMAIN, new_unique_id) is None:
                new = registry.async_get_or_create(
                    "binary_sensor",
                    DOMAIN,
                    new_unique_id,
                    config_entry=entry,
                    suggested_object_id=old_id.split(".", 1)[1],
                    disabled_by=old.disabled_by,
                    hidden_by=old.hidden_by,
                )
                registry.async_update_entity(
                    new.entity_id,
                    name=old.name,
                    icon=old.icon,
                    area_id=old.area_id,
                    labels=old.labels,
                )
                moved.append(f"{old_id} -> {new.entity_id}")
            registry.async_remove(old_id)

    if moved:
        _LOGGER.warning("SpaNET status entities moved to binary_sensor: %s", ", ".join(moved))
        ir.async_create_issue(
            hass,
            DOMAIN,
            f"binary_sensors_moved_{entry.entry_id}",
            is_fixable=False,
            is_persistent=True,
            severity=ir.IssueSeverity.WARNING,
            translation_key="binary_sensors_moved",
            translation_placeholders={"entities": "\n".join(f"- {m}" for m in moved)},
        )
