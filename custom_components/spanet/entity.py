"""Base entity for SpaNET."""
from __future__ import annotations

import re

from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN

# SpaNET reports the circulation pump as pump number -1.
CIRCULATION_PUMP = "-1"

_NUMBERED = re.compile(r"^(Pump|Sleep Timer) (-?\d+)( Mode)?$")


def translation_for(name: str) -> tuple[str, dict[str, str] | None]:
    """Map an entity's English name to a translation key and placeholders.

    "Pump 2" -> ("pump", {"number": "2"}), "Pump -1 Mode" ->
    ("circulation_pump_mode", None), "Water Temperature" ->
    ("water_temperature", None).
    """
    match = _NUMBERED.match(name)
    if match:
        kind, number, mode = match.groups()
        base = "sleep_timer" if kind == "Sleep Timer" else "pump"
        suffix = "_mode" if mode else ""
        if base == "pump" and number == CIRCULATION_PUMP:
            return f"circulation_pump{suffix}", None
        return f"{base}{suffix}", {"number": number}
    return re.sub(r"[^a-z0-9]+", "_", name.lower()).strip("_"), None


def dedupe_unique_ids(entities) -> list:
    """Give the circulation pump its own unique id where it would clash.

    Unique ids drop non-alphanumerics, so "Pump -1" (circulation) and
    "Pump 1" both became "...Pump1" and Home Assistant rejected whichever
    was added second. Keep the original id (so existing entities stay
    valid) unless two entities of one platform collide; then the one whose
    name has a minus sign spells it "m".
    """
    counts: dict[str, int] = {}
    for entity in entities:
        counts[entity.unique_id] = counts.get(entity.unique_id, 0) + 1
    for entity in entities:
        if counts[entity.unique_id] > 1 and "-" in entity.source_name:
            entity.set_unique_name(entity.source_name.replace("-", "m"))
    return entities


class SpaEntity(CoordinatorEntity):
    _attr_has_entity_name = True

    def __init__(self, coordinator, entity_type, name) -> None:
        super().__init__(coordinator)

        self._entity_type = entity_type
        self.source_name = name
        # The unique id keeps the original English name so existing
        # entities (and their entity ids) are untouched.
        self.set_unique_name(name)
        key, placeholders = translation_for(name)
        self._attr_translation_key = key
        if placeholders:
            self._attr_translation_placeholders = placeholders

        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, self.coordinator.spa_id)},
        )

    def set_unique_name(self, name: str) -> None:
        self._attr_unique_id = (
            f"{self._entity_type}.{self._build_entity_id(self.coordinator.spa_id + '_' + name)}"
        )

    def _build_entity_id(self, name):
        entity_id = ""
        for char in name:
            if char.isalnum() or char == "_":
                entity_id += char
        return entity_id
