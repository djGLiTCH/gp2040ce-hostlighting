# gp2040ce-hostlighting (GP2040-CE Host Lighting library and tools)
# Filename: cache.py
# Folder: gp2040ce_hostlighting
# https://github.com/djGLiTCH/gp2040ce-hostlighting
# SPDX-FileCopyrightText: (C) 2026 Jacob Simpson (DJ GLiTCH)
# SPDX-License-Identifier: GPL-3.0-or-later
# See LICENSES/GPL-3.0-or-later.txt at the repository root.

"""Keep a board's configuration pages, reading again only the pages that changed.

The state token changes whenever anything a configuration page reports changes, and the Summary's change
counters say which pages changed. ConfigurationCache reads the Summary, then each kept page with a moved counter,
under the Summary's token, so that the pages it keeps never mix two states. Lights are read whole once, then
groups 1 to 3 alone, the groups a profile switch changes.

Like the device, a cache belongs to one thread.
"""
from typing import Any, Optional

from gp2040ce_hostlighting.protocol import (ADDRESSING_ACTION, ADDRESSING_KIND, ADDRESSING_LIGHT, ADDRESSING_PIN,
                                            ADDRESSING_REACTIVE_LED, ADDRESSING_REACTIVE_LED_ACTION, PAGE_ANIMATIONS,
                                            PAGE_CONTROLS, PAGE_GROUPS, PAGE_KEYBOARD_MAPPING, PAGE_LIGHTS,
                                            PAGE_PROFILES, PAGE_REACTIVE_LEDS, PAGE_SUMMARY, HostLightingDevice,
                                            HostLightingError, HostLightingIncompatibleError,
                                            HostLightingStaleTokenError)
from gp2040ce_hostlighting.records import (AnimationRecord, ControlRecord, Hello, KeyboardMappingRecord, LightRecord,
                                           ProfileRecord, ReactiveLedRecord, Summary)

__all__ = ['ConfigurationCache']

# the configuration pages, the Summary first
_CONFIGURATION_PAGES = (PAGE_SUMMARY, PAGE_PROFILES, PAGE_CONTROLS, PAGE_KEYBOARD_MAPPING, PAGE_LIGHTS,
                        PAGE_ANIMATIONS, PAGE_REACTIVE_LEDS)
# the configuration pages with change counters in the Summary, 8 to 15
_COUNTED_PAGES = range(PAGE_SUMMARY, PAGE_SUMMARY + 8)
# the Lights groups a profile switch changes: kind and flags, owner, owner instances
_LIGHTS_CHANGING = 0b1110
_SUMMARY_CHANGES = 0b10


class ConfigurationCache:
    """A board's configuration pages, as last read."""

    def __init__(self, hello: Hello, masks: Optional[dict[int, int]] = None) -> None:
        """Hold nothing read yet.

        :param hello: the board's HELLO reply, its page bitmap saying which pages it has
        :param masks: the field groups read per page, by default every group the library decodes. A mask of 0
            is every group, as for GET_PAGE. The Summary's change counters are read whatever its mask says
        :raises HostLightingIncompatibleError: for a board that does not list the Summary
        """
        if PAGE_SUMMARY not in hello.pages:
            raise HostLightingIncompatibleError("the board does not list page 8 (Summary), which the cache reads "
                                                "first")
        self.hello = hello
        every = {page: (1 << len(PAGE_GROUPS[page])) - 1 for page in _CONFIGURATION_PAGES}
        self.masks = {page: (masks or {}).get(page) or mask for page, mask in every.items()}
        # the configuration pages to keep, of those this library defines. The Summary is read whatever this holds
        self.pages = frozenset(page for page in _CONFIGURATION_PAGES if page in hello.pages)
        self.summary: Optional[Summary] = None
        self.token: Optional[int] = None
        self.counters: Optional[tuple[int, ...]] = None          # the Summary's change counters, pages 8 to 15
        # the configuration pages with a counter that moved at the last refresh, kept or not
        self.moved: frozenset[int] = frozenset()
        self._tables: dict[int, tuple[Any, ...]] = {}

    def lights_reached(self, addressing: int, address: int) -> Optional[tuple[int, ...]]:
        """Give the ordinals of the lights a STAGE entry reaches, as the board resolves it.

        A light ordinal reaches that light, a pin (a page 10 key) or an action the lights it owns, and a kind
        the lights of that kind. A light is reached only with an LED below the Summary's addressable LED limit.

        :param addressing: ADDRESSING_LIGHT, ADDRESSING_PIN, ADDRESSING_ACTION or ADDRESSING_KIND
        :param address: the entry's address
        :return: the ordinals, or None while the Summary or the Lights groups this needs are not read
        :raises ValueError: for a run's addressing or a reactive LED's
        """
        group = {ADDRESSING_LIGHT: 'leds', ADDRESSING_PIN: 'owner', ADDRESSING_ACTION: 'owner',
                 ADDRESSING_KIND: 'kind'}.get(addressing)
        if addressing in (ADDRESSING_REACTIVE_LED, ADDRESSING_REACTIVE_LED_ACTION):
            raise ValueError(f"addressing {addressing} reaches reactive LEDs, not lights")
        if group is None:
            raise ValueError(f"addressing {addressing} is a run, not an entry")
        lights = self.lights
        if self.summary is None or lights is None or not all(
                light.has('leds') and light.has(group) for light in lights):
            return None
        limit = self.summary.led_limit

        def matches(light: LightRecord) -> bool:
            if addressing == ADDRESSING_LIGHT:
                return light.ordinal == address
            if addressing == ADDRESSING_KIND:
                return light.kind.value == address
            owner = light.owner
            return (owner.pin if addressing == ADDRESSING_PIN else owner.action) == address
        return tuple(light.ordinal for light in lights
                     if matches(light) and light.leds.led_count and light.leds.first_led < limit)

    def reactive_leds_reached(self, addressing: int, address: int) -> Optional[tuple[int, ...]]:
        """Give the ordinals of the reactive LEDs a STAGE entry reaches, as the board resolves it.

        A reactive LED ordinal reaches that reactive LED, and an action every reactive LED with that action.

        :param addressing: ADDRESSING_REACTIVE_LED or ADDRESSING_REACTIVE_LED_ACTION
        :param address: the entry's address
        :return: the ordinals, or None while page 14's output group is not read
        :raises ValueError: for any other addressing
        """
        if addressing not in (ADDRESSING_REACTIVE_LED, ADDRESSING_REACTIVE_LED_ACTION):
            raise ValueError(f"addressing {addressing} does not reach reactive LEDs")
        leds = self.reactive_leds
        if leds is None or not all(led.has('output') for led in leds):
            return None
        if addressing == ADDRESSING_REACTIVE_LED:
            return tuple(led.ordinal for led in leds if led.ordinal == address)
        return tuple(led.ordinal for led in leds if led.output.action == address)

    def controls_with(self, key: Optional[int] = None,
                      action: Optional[int] = None) -> Optional[tuple[ControlRecord, ...]]:
        """Give the controls with a page 10 key, an action, or both.

        :return: the records, none when the board has no such control, or None while the Controls page's input
            group is not read
        """
        controls = self.controls
        if controls is None or not all(control.has('input') for control in controls):
            return None
        return tuple(control for control in controls if (key is None or control.input.key == key) and
                     (action is None or control.input.action == action))

    def keyboard_code(self, action: int) -> Optional[int]:
        """Give the code of a page 10 action's button, from the page 11 record with that action, if there is one.

        A control sends it while the gamepad holds the button, with the exceptions the specification gives for page
        11. Up to Right on a GPIO pin or a Hall-effect trigger hold their D-pad direction only in the digital D-pad
        mode (page 1's State dpad_mode), and an I/O-expander pin's in every mode. A Digital Direction action on a
        GPIO pin holds the D-pad direction of that name, which page 3's names join, unless an add-on that runs
        later sets the D-pad, which no page reports. A Dual Directional action, a macro action and a custom button
        combo hold buttons no page reports. An I/O-expander pin holds only the buttons of BUTTON_PRESS_UP to
        BUTTON_PRESS_R3, and other actions on an add-on input hold no button page 11 lists.

        :return: the code, or None when page 11 has no record with the action or while its group is not read
        """
        mapping = self.keyboard_mapping
        if mapping is None or not all(record.has('button') for record in mapping):
            return None
        return next((record.button.code for record in mapping if record.button.action == action), None)

    def sends_key(self, action: int) -> Optional[bool]:
        """Say whether the keyboard interface sends a page 10 action's button as its key, from page 11's flags.

        Such a button leaves the controller's input. Every flag is clear while the keyboard interface is not present,
        and a direction's flag is clear in the analog D-pad modes, where it stays on the controller.

        :return: the flag, or None when page 11 has no record with the action or while its groups are not read
        """
        mapping = self.keyboard_mapping
        if mapping is None or not all(record.has('button') and record.has('flags') for record in mapping):
            return None
        return next((record.flags.sends_key for record in mapping if record.button.action == action), None)

    @property
    def profiles(self) -> Optional[tuple[ProfileRecord, ...]]:
        """The page 9 records, or None until read."""
        return self._tables.get(PAGE_PROFILES)

    @property
    def controls(self) -> Optional[tuple[ControlRecord, ...]]:
        """The page 10 records, or None until read."""
        return self._tables.get(PAGE_CONTROLS)

    @property
    def keyboard_mapping(self) -> Optional[tuple[KeyboardMappingRecord, ...]]:
        """The page 11 records, or None until read."""
        return self._tables.get(PAGE_KEYBOARD_MAPPING)

    @property
    def lights(self) -> Optional[tuple[LightRecord, ...]]:
        """The page 12 records, or None until read."""
        return self._tables.get(PAGE_LIGHTS)

    @property
    def animations(self) -> Optional[tuple[AnimationRecord, ...]]:
        """The page 13 records, or None until read."""
        return self._tables.get(PAGE_ANIMATIONS)

    @property
    def reactive_leds(self) -> Optional[tuple[ReactiveLedRecord, ...]]:
        """The page 14 records, or None until read or for a board without page 14."""
        return self._tables.get(PAGE_REACTIVE_LEDS)

    def clear(self) -> None:
        """Drop everything read, as a host does after a replug, reboot or input-mode change."""
        self.summary = self.token = self.counters = None
        self.moved = frozenset()
        self._tables = {}

    def refresh(self, device: HostLightingDevice, attempts: int = 3) -> frozenset[int]:
        """Read the Summary, then each kept page with a moved change counter, or that was never read.

        Each page is read under the Summary's state token. A read the board answers as stale starts again from
        the Summary. Nothing is kept until every read has landed. `moved` then names every configuration page
        with a moved counter, kept or not, so that a host that keeps neither Controls nor Lights still learns
        that its frame has to be staged again.

        :param device: the opened device
        :param attempts: how many times to start from the Summary before giving up
        :return: the pages read again, with page 8 when the Summary itself changed
        :raises ValueError: for a kept page outside the pages this library defines, which it cannot decode
        :raises HostLightingError: when the configuration keeps changing under the reads
        """
        unknown = sorted(self.pages - set(_CONFIGURATION_PAGES))
        if unknown:
            raise ValueError(f"the cache keeps pages {', '.join(map(str, _CONFIGURATION_PAGES))}, not {unknown[0]}")
        for _ in range(attempts):
            read = device.read_record(PAGE_SUMMARY, self.masks[PAGE_SUMMARY] | _SUMMARY_CHANGES)
            record = read.records[0]
            counters = record.changes.counters
            moved = frozenset() if self.counters is None else frozenset(
                page for page in _COUNTED_PAGES if counters[page - PAGE_SUMMARY] != self.counters[page - PAGE_SUMMARY])
            due = [page for page in sorted(self.pages - {PAGE_SUMMARY})
                   if page not in self._tables or self.counters is None or page in moved]
            try:
                tables = {page: self._read(device, page, read.token) for page in due}
            except HostLightingStaleTokenError:
                continue
            summary = record.summary if record.has('summary') else self.summary
            changed = set(due) | ({PAGE_SUMMARY} if summary != self.summary else set())
            self.summary, self.token, self.counters, self.moved = summary, read.token, counters, moved
            self._tables.update(tables)
            return frozenset(changed)
        raise HostLightingError("the board's configuration kept changing while it was read")

    def _read(self, device: HostLightingDevice, page: int, token: int) -> tuple[Any, ...]:
        """Read one page under a token. Lights already held are read again by the groups that can change."""
        mask, held = self.masks[page], self._tables.get(page)
        if page == PAGE_LIGHTS and held is not None and mask & _LIGHTS_CHANGING:
            records = device.read_table(page, mask & _LIGHTS_CHANGING, token).records
            if len(records) == len(held):
                return tuple(old.merged(new) for old, new in zip(held, records))
        return device.read_table(page, mask, token).records
