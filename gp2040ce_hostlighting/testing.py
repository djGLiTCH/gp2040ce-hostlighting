# gp2040ce-hostlighting (GP2040-CE Host Lighting library and tools)
# Filename: testing.py
# Folder: gp2040ce_hostlighting
# https://github.com/djGLiTCH/gp2040ce-hostlighting
# SPDX-FileCopyrightText: (C) 2026 Jacob Simpson (DJ GLiTCH)
# SPDX-License-Identifier: GPL-3.0-or-later
# See LICENSES/GPL-3.0-or-later.txt at the repository root.

"""Fake GP2040-CE boards and build Host Lighting reports, to test host software without a board.

FakeBoard answers requests as the firmware does. ModelBoard also follows the
protocol's timing, claim and staging rules, on a clock the caller controls.
fake_device gives a HostLightingDevice connected to either, and attach()
puts fake boards on a fake bus, so discovery finds them. The record builders
make the pages' records, the replies and the events. capture_board() reads a
real board, and FakeBoard.from_capture() answers with what it read.
"""
import dataclasses
import json
import os
import pathlib
import struct
import zlib
from typing import Any, Callable, Iterable, Mapping, Optional, Self, Sequence, Union

from gp2040ce_hostlighting import protocol as hl
# bound at import, so a test that replaces protocol.HostLightingDevice still gets real devices here
from gp2040ce_hostlighting.protocol import HostLightingDevice

__all__ = ['BOARD_ID', 'CAPTURE_FORMAT', 'FakeBoard', 'HAUTE42_COSMOX_M_ULTRA_GEN2', 'ModelBoard', 'attach',
           'capture_board', 'control_record', 'fake_device', 'hello_reply', 'identity_reply', 'keyboard_record',
           'light_record', 'other_event', 'page_reply', 'state_event', 'state_record', 'summary_record']

BOARD_ID = bytes.fromhex('433030343237362E')
# the layout of a capture, as capture_board() makes it and FakeBoard.from_capture() reads it
CAPTURE_FORMAT = 1
# a capture of a Haute42 COSMOX M Ultra Gen 2. Its Reactive LED add-on is set up for testing, with a reactive LED
# on GP15 for B1 and one on GP22 for B2. The board has no LEDs wired to either pin
HAUTE42_COSMOX_M_ULTRA_GEN2 = pathlib.Path(__file__).with_name('captures') / 'haute42-cosmox-m-ultra-gen2.json'


def page_reply(page: int, records: Sequence[Sequence[bytes]], start: int = 0, mask: int = 0, token: int = 0x1234ABCD,
               sequence: int = 1, status: int = hl.STATUS_OK, widths: tuple[int, ...] = ()) -> bytes:
    """Build a GET_PAGE reply as the firmware does: groups in bit order while one record fits in 48 bytes.

    widths, when given, replaces the page's group widths, for a board with other or more groups.
    """
    widths = widths or hl.PAGE_GROUPS.get(page, ())                                # page 0 only when stale
    wanted = (mask or (1 << len(widths)) - 1) if status == hl.STATUS_OK else 0     # a stale reply echoes no groups
    groups = stride = 0
    for group, width in enumerate(widths):
        if wanted & (1 << group) and stride + width <= hl.RECORD_AREA:
            groups |= 1 << group
            stride += width
    total = len(records)
    count = 0 if status != hl.STATUS_OK or not stride else max(0, min(hl.RECORD_AREA // stride, total - start))
    body = b''.join(b''.join(record[group] for group in range(len(widths)) if groups & (1 << group))
                    for record in records[start:start + count])
    header = bytes([hl.CMD_GET_PAGE | hl.REPLY_FLAG, sequence, status, page])
    header += struct.pack('<HHBBH', start, total, count, stride, groups)
    return header + body.ljust(hl.RECORD_AREA, b'\x00') + struct.pack('<I', token)


def state_record(takeover_live: int = 0, input_mode: int = 0, profile: int = 1, player: int = 1,
                 animation: int = 0, brightness_step_shown: int = 5, takeover_number: int = 3,
                 holder_token: int = 0, application_name: bytes = b'', takeover: int = 0,
                 keepalive_ms: int = 2000, brightness_applied: int = 1, brightness_unsaved: int = 0,
                 exclusive: int = 0, saved_brightness_step: Optional[int] = None, claim_generation: int = 1,
                 animations_idle: int = 0, dpad_mode: int = 0) -> list[bytes]:
    """One page 1 record as its three groups, with the saved step the step shown unless given.

    Each keyword is the field of the same name in records.State, Holder or Settings.
    """
    saved = brightness_step_shown if saved_brightness_step is None else saved_brightness_step
    flags = takeover_live | brightness_unsaved << 1 | animations_idle << 2
    return [bytes([flags, input_mode, profile, player]) + struct.pack('<H', animation) +
            bytes([brightness_step_shown, takeover_number, saved, dpad_mode]),
            struct.pack('<I', holder_token) + application_name.ljust(16, b'\x00') +
            bytes([exclusive, claim_generation]),
            struct.pack('<BHB', takeover, keepalive_ms, brightness_applied)]


def summary_record(led_extent: int = 19, led_limit: int = 100, render_hz: int = 40, colour_format: int = 0,
                   white_channel: int = 0, usb_host: int = 0, brightness_maximum: int = 255, brightness_steps: int = 10,
                   animation_speed_steps: int = 10, button_layout: int = 0, button_layout_right: int = 0,
                   button_layout_orientation: int = 0, grid_width: int = 9, grid_height: int = 6,
                   profiles: int = 3, controls: int = 12, lit_controls: int = 10, unlit_controls: int = 2,
                   lights: int = 16, animations: int = 3, counters: bytes = bytes(8),
                   reactive_leds: int = 0) -> list[bytes]:
    """One page 8 record as its three groups: the Summary, the change counters and page 14's total.

    Each keyword is the field of the same name in records.Summary or Changes, or reactive_leds page 14's total.
    """
    return [struct.pack('<HHHBBBBBBBBHHHHHHHH', led_extent, led_limit, render_hz, colour_format,
                        white_channel | usb_host << 1,
                        brightness_maximum, brightness_steps, animation_speed_steps, button_layout,
                        button_layout_right, button_layout_orientation, grid_width, grid_height, profiles, controls,
                        lit_controls, unlit_controls, lights, animations),
            bytes(counters), struct.pack('<H', reactive_leds)]


# names enums.proto gives, for the fakes' page 3: the GpioAction values the fakes use, and every LightType
_ACTION_NAMES = {-10: 'NONE', -5: 'RESERVED', 0: 'ASSIGNED_TO_ADDON', 1: 'BUTTON_PRESS_UP', 5: 'BUTTON_PRESS_B1',
                 13: 'BUTTON_PRESS_S1'}
_KIND_NAMES = ('ActionButton', 'Case', 'Turbo', 'Player1Light', 'Player2Light', 'Player3Light', 'Player4Light')
# and of the other enums the pages carry: every value of the short ones, the first few of the layouts and effects
_OTHER_NAMES = {
    hl.NAMES_AUTH_TYPE: ('INPUT_MODE_AUTH_TYPE_NONE', 'INPUT_MODE_AUTH_TYPE_KEYS', 'INPUT_MODE_AUTH_TYPE_USB',
                         'INPUT_MODE_AUTH_TYPE_I2C'),
    hl.NAMES_DEVICE_TYPE: ('INPUT_MODE_DEVICE_TYPE_GAMEPAD', 'INPUT_MODE_DEVICE_TYPE_WHEEL',
                           'INPUT_MODE_DEVICE_TYPE_HOTAS', 'INPUT_MODE_DEVICE_TYPE_GUITAR',
                           'INPUT_MODE_DEVICE_TYPE_DRUM', 'INPUT_MODE_DEVICE_TYPE_MECHA',
                           'INPUT_MODE_DEVICE_TYPE_ARCADE_STICK',
                           'INPUT_MODE_DEVICE_TYPE_GAMEPAD_ALT'),
    hl.NAMES_DPAD_MODE: ('DPAD_MODE_DIGITAL', 'DPAD_MODE_LEFT_ANALOG', 'DPAD_MODE_RIGHT_ANALOG'),
    hl.NAMES_BUTTON_LAYOUT: ('BUTTON_LAYOUT_STICK', 'BUTTON_LAYOUT_STICKLESS'),
    hl.NAMES_BUTTON_LAYOUT_RIGHT: ('BUTTON_LAYOUT_ARCADE', 'BUTTON_LAYOUT_STICKLESSB'),
    hl.NAMES_BUTTON_LAYOUT_ORIENTATION: ('BUTTON_ORIENTATION_DEFAULT', 'BUTTON_ORIENTATION_SOUTHPAW',
                                         'BUTTON_ORIENTATION_SWITCHED'),
    hl.NAMES_NON_PRESSED_EFFECT: ('EFFECT_STATIC_COLOR', 'EFFECT_RAINBOW_SYNCED', 'EFFECT_RAINBOW_ROTATE'),
    hl.NAMES_PRESSED_EFFECT: ('PRESSEDEFFECT_STATIC_COLOR', 'PRESSEDEFFECT_RANDOM'),
    hl.NAMES_REACTIVE_LED_MODE: ('REACTIVE_LED_STATIC_OFF', 'REACTIVE_LED_STATIC_ON', 'REACTIVE_LED_FADE_IN',
                                 'REACTIVE_LED_FADE_OUT'),
}


def name_record(enum: int, value: int, name: str) -> list[bytes]:
    """One page 3 record: the enum (a NAMES_ number), the value and its name."""
    return [struct.pack('<Bh', enum, value), name.encode().ljust(40, b'\x00')[:40]]


def input_mode_record(value: int, name: bytes, *, lighting: int = 0, detected: int = 0, accepted: int = 1,
                      capability_lighting: int = hl.INPUT_MODE_LIGHTING_NEVER,
                      category: int = hl.INPUT_MODE_CATEGORY_PRIMARY, player: int = 0, keyboard_codes: int = 0,
                      usb_host: int = hl.INPUT_MODE_USB_HOST_UNUSED, auth_methods: int = 0, auth_selected: int = 0xFF,
                      device_types: int = 0, device_selected: int = 0xFF) -> list[bytes]:
    """One page 2 record as its five groups.

    Each keyword is a field of records.InputModeFlags, InputModeCapabilities, InputModeAuthentication or
    InputModeDeviceTypes, 0xFF meaning none.
    """
    return [bytes([value, lighting | detected << 1 | accepted << 2]), name.ljust(22, b'\x00')[:22],
            bytes([capability_lighting, category, player | keyboard_codes << 1]),
            bytes([usb_host, auth_methods, auth_selected]), struct.pack('<HB', device_types, device_selected)]


def boot_hold_record(kind: int, mode: int = 0xFF, profile: int = 0xFF, locked: int = 0,
                     actions: Sequence[int] = (), pins: int = 0) -> list[bytes]:
    """One page 4 record as its two groups: buttons by action, or a pin mask when pins is given."""
    slots = list(actions) + [-0x8000] * (3 - len(actions))
    return [bytes([kind, mode, profile, locked]),
            bytes([hl.BOOT_HOLD_PINS if pins else hl.BOOT_HOLD_BUTTONS]) + struct.pack('<hhhQ', *slots, pins)]


def control_record(key: int, action: int, duplicated: int = 0, lit: int = 1, instance: int = 1,
                   instances: int = 1, first_led: int = 0,
                   grid_rectangle: tuple[int, int, int, int] = (1, 0, 1, 0), first_light: int = 0,
                   light_count: int = 1) -> list[bytes]:
    """One page 10 record. Each keyword is the field of the same name in its group's record class."""
    flags = duplicated | (lit << 1)
    return [struct.pack('<BhB', key, action, flags), struct.pack('<HH', instance, instances),
            struct.pack('<H', first_led if lit else 0xFFFF) + (bytes(grid_rectangle) if lit else bytes(4)),
            struct.pack('<HH', first_light if lit else 0xFFFF, light_count)]


def keyboard_record(action: int, code: int, sends_key: bool = False) -> list[bytes]:
    """One page 11 record as its two groups: a button's action and the code it sends, and its flags."""
    return [struct.pack('<hB', action, code), bytes([hl.KEYBOARD_SENDS_KEY if sends_key else 0])]


# the fakes' keyboard mapping: KeyboardMapping's fields in order, each with its button's GpioAction as enums.proto
# numbers it and the code GP2040-CE's configs/Pico/BoardConfig.h gives (TinyUSB's HID usages), 0 where it gives none
_KEYBOARD_BUTTONS = ((1, 0x52), (2, 0x51), (3, 0x50), (4, 0x4F), (5, 0xE1), (6, 0x1D), (7, 0xE0), (8, 0xE2),
                     (9, 0x06), (10, 0x2C), (11, 0x19), (12, 0x1B), (13, 0x22), (14, 0x1E), (17, 0x2E), (18, 0x2D),
                     (15, 0x26), (16, 0x3B)) + tuple((action, 0) for action in range(41, 55))
# _set_keyboard_mapping()'s answer while a profile switch waits to apply or for another profile: status 3
_STALE = -1


def light_record(first_led: int, led_count: int = 1, kind: int = 0, duplicated: int = 0, pin: int = 0xFF,
                 action: int = hl.ACTION_NONE, instance: int = 0, instances: int = 0, x: int = 0, y: int = 0,
                 slot: int = 0xFF) -> list[bytes]:
    """One page 12 record. Each keyword is the field of the same name in its group's record class."""
    return [struct.pack('<HH', first_led, led_count), bytes([kind, duplicated]), struct.pack('<Bh', pin, action),
            struct.pack('<HH', instance, instances), bytes([x, y]), bytes([slot])]


def reactive_led_record(pin: int, action: int, shared: bool = False, down: int = 1, up: int = 0) -> list[bytes]:
    """One page 14 record. Each keyword is the field of the same name in its group's record class."""
    return [struct.pack('<BhB', pin, action, hl.REACTIVE_LED_SHARED if shared else 0), bytes([down, up])]


def identity_reply(strings: list[str], mask: int = 0xFF, sequence: int = 1, start: int = 0) -> bytes:
    """Build a page 0 reply: strings in bit order while they fit in the 48-byte area.

    Past start 0 the reply carries no record, with the groups and stride the record would have.
    """
    area = b''
    groups = 0
    for group, text in enumerate(strings):
        if not mask & (1 << group):
            continue
        raw = text.encode()[:hl.IDENTITY_STRING_MAX]
        piece = raw + (b'\x00' if len(raw) < hl.IDENTITY_STRING_MAX else b'')
        if len(area) + len(piece) > hl.RECORD_AREA:
            continue
        area += piece
        groups |= 1 << group
    header = bytes([hl.CMD_GET_PAGE | hl.REPLY_FLAG, sequence, hl.STATUS_OK, hl.PAGE_IDENTITY])
    header += struct.pack('<HHBBH', start, 1, 1 if groups and not start else 0, len(area), groups)
    records = b'' if start else area[:hl.RECORD_AREA]
    return header + records.ljust(hl.RECORD_AREA, b'\x00') + struct.pack('<I', 0x1234ABCD)


# what this firmware's HELLO lists with keyboard mapping changes allowed, the fakes' defaults. A fake without
# CMD_SET_KEYBOARD_MAPPING in its commands answers as the firmware does by default
HELLO_REQUEST_FLAGS = frozenset(range(7))
HELLO_COMMANDS = frozenset((0x01, 0x02, 0x03, 0x04, 0x05, 0x10, 0x11, 0x12, 0x13, 0x20, 0x21, 0x30, 0x31, 0x32,
                            0x33, 0x34, 0x70, 0x71))
HELLO_PAGES = frozenset((0, 1, 2, 3, 4, 8, 9, 10, 11, 12, 13, 14))
HELLO_ADDRESSING_MODES = frozenset((0, 1, 4, 5, 6, 7, 8, 9))
HELLO_PIXEL_FORMATS = frozenset((0, 1, 2))
HELLO_EVENTS = frozenset((0,))


def _bitmap(members: Iterable[int], size: int) -> bytes:
    return sum(1 << member for member in set(members)).to_bytes(size, 'little')


def hello_reply(sequence: int = 1, major: int = 1, board_id: bytes = BOARD_ID, events_enabled: int = 0,
                reply_queue_limit: int = 16, *, magic: bytes = hl.MAGIC, minor: int = 0,
                request_flags: Iterable[int] = HELLO_REQUEST_FLAGS, commands: Iterable[int] = HELLO_COMMANDS,
                pages: Iterable[int] = HELLO_PAGES, addressing_modes: Iterable[int] = HELLO_ADDRESSING_MODES,
                pixel_formats: Iterable[int] = HELLO_PIXEL_FORMATS, events: Iterable[int] = HELLO_EVENTS) -> bytes:
    """Build a HELLO reply, by default with this firmware's magic, version and capabilities."""
    body = (magic + bytes([major, minor]) + board_id + bytes([reply_queue_limit]) + _bitmap(request_flags, 1) +
            _bitmap(commands, 16) + _bitmap(pages, 4) + _bitmap(addressing_modes, 2) + _bitmap(pixel_formats, 2) +
            _bitmap(events, 2) + struct.pack('<H', events_enabled))
    return (bytes([hl.CMD_HELLO | hl.REPLY_FLAG, sequence, 0]) + body).ljust(hl.REPORT_SIZE, b'\x00')


# where the fakes read the Summary group's fields
_SUMMARY_LIMIT = 2
_SUMMARY_RENDER_HZ = 4
_SUMMARY_BRIGHTNESS_STEPS = 9
_SUMMARY_SPEED_STEPS = 10
_SUMMARY_CONTROLS = 20
_SUMMARY_LIT = 22
_SUMMARY_UNLIT = 24
_SUMMARY_LIGHTS = 26
# the configuration pages' change counters the fakes step: Controls and Lights
_CHANGES_CONTROLS = hl.PAGE_CONTROLS - hl.PAGE_SUMMARY
_CHANGES_LIGHTS = hl.PAGE_LIGHTS - hl.PAGE_SUMMARY
# the entry modes that reach page 14's reactive LEDs, not lights
_REACTIVE_ADDRESSING = (hl.ADDRESSING_REACTIVE_LED, hl.ADDRESSING_REACTIVE_LED_ACTION)
# page 11's D-pad records, BUTTON_PRESS_UP to BUTTON_PRESS_RIGHT, which the keyboard interface sends only in the
# digital D-pad mode (page 1's State +9 DPAD_MODE_DIGITAL, 0)
_DIRECTION_ACTIONS = frozenset(range(1, 5))
# the pages a capture sets as they are, by the attribute that holds them. _load_capture() decodes pages 1, 8 and 11
_CAPTURED_TABLES = {hl.PAGE_INPUT_MODES: 'modes', hl.PAGE_NAMES: 'names', hl.PAGE_BOOT_HOLDS: 'boot_holds',
                    hl.PAGE_PROFILES: 'profiles', hl.PAGE_CONTROLS: 'controls', hl.PAGE_LIGHTS: 'lights',
                    hl.PAGE_ANIMATIONS: 'animations', hl.PAGE_REACTIVE_LEDS: 'reactive_leds'}


def _pixel(data: bytes, pixel_format: int) -> tuple[int, ...]:
    """Decode one staged pixel as the colour it carries: RGB, RGBW, or RGB565 widened to 8 bits."""
    if pixel_format == hl.PIXEL_RGB565:
        value = struct.unpack_from('<H', data)[0]
        red, green, blue = value >> 11, (value >> 5) & 0x3F, value & 0x1F
        return (red << 3 | red >> 2, green << 2 | green >> 4, blue << 3 | blue >> 2)
    return tuple(data[:hl.PIXEL_SIZES[pixel_format]])


def _check_written(data: bytes) -> None:
    """Refuse a report not framed as hidapi writes it: report ID 0, then 64 bytes."""
    if len(data) != hl.REPORT_SIZE + 1 or data[0] != 0:
        raise ValueError(f"a report is written as report ID 0 then {hl.REPORT_SIZE} bytes, not {len(data)} bytes "
                         f"starting 0x{data[0] if data else 0:02X}")


class _Outbox(list[bytes]):
    """A fake board's reports waiting for its first handle.

    Each report queued is copied to every other open handle, as the operating system delivers each input
    report to every application with the interface open.
    """

    def __init__(self, board: 'FakeBoard') -> None:
        """Start empty, for one board."""
        super().__init__()
        self.board = board

    def append(self, report: bytes) -> None:
        """Queue one report."""
        super().append(report)
        self.deliver([report])

    def extend(self, reports: Iterable[bytes]) -> None:
        """Queue several reports."""
        reports = list(reports)
        super().extend(reports)
        self.deliver(reports)

    def deliver(self, reports: Iterable[bytes]) -> None:
        """Give the other open handles their copies."""
        for handle in self.board.handles:
            handle.inbox.extend(bytes(report) for report in reports)


class FakeBoard:
    """Answer HLP requests the way the firmware does.

    Each request is answered and checked as the firmware does: the commands it lists, the arguments, the staging
    capacities and the addressable LED limit, page 0's start, CONFIGURE's settings on page 1, the takeover and its
    number, and what a change of holder resets. ModelBoard adds the timing, the reply queue limit, the claim
    generation's and the exclusive claim's refusals, events and the change counters.
    """

    COMMANDS = {hl.CMD_HELLO, hl.CMD_GET_PAGE, hl.CMD_CLAIM, hl.CMD_CONFIGURE, hl.CMD_SUBSCRIBE, hl.CMD_STAGE,
                hl.CMD_UNSTAGE, hl.CMD_FILL, hl.CMD_CLEAR, hl.CMD_COMMIT, hl.CMD_RELEASE, hl.CMD_SET_PROFILE,
                hl.CMD_SET_ANIMATION, hl.CMD_SET_ANIMATION_SPEED, hl.CMD_SET_BRIGHTNESS, hl.CMD_SET_KEYBOARD_MAPPING,
                hl.CMD_SET_INPUT_MODE, hl.CMD_REBOOT}

    def __init__(self) -> None:
        """Set up a small board: three controls (one an expander pin), a button light and a case strip."""
        self.state = state_record()
        self.summary = summary_record()
        # page 3's records, or None to derive them from the pages (name_record())
        self.names: Optional[list[list[bytes]]] = None
        # what HELLO lists. A command or page left out answers as one the firmware lacks
        self.magic = hl.MAGIC
        self.version = (1, 0)
        self.request_flags = set(HELLO_REQUEST_FLAGS)
        self.commands = set(HELLO_COMMANDS)
        self.pages = set(HELLO_PAGES)
        self.addressing_modes = set(HELLO_ADDRESSING_MODES)
        self.pixel_formats = set(HELLO_PIXEL_FORMATS)
        self.events = set(HELLO_EVENTS)
        # commands, or (command, [3]) pairs, discarded: neither run nor answered, as a full reply queue does
        self.drop: set[Union[int, tuple[int, int]]] = set()
        # commands, or (command, [3]) pairs, answered with this status and not run. Status 2 names [3],
        # status 4 shows the holder
        self.reject: dict[Union[int, tuple[int, int]], int] = {}
        # called with (board, request) before each request is taken, to change the board at an exact point
        self.hooks: list[Callable[['FakeBoard', bytes], None]] = []
        self.controls = [control_record(2, 1), control_record(12, 13, lit=0),
                         control_record(hl.KEY_EXPANDER + 3, 5, lit=0, light_count=0)]
        self.lights = [light_record(0, pin=2, action=1, instance=1, instances=1),
                       light_record(1, 3, kind=1, slot=0)]
        self.modes = [input_mode_record(0, b'XInput', lighting=1, detected=1,
                                        capability_lighting=hl.INPUT_MODE_LIGHTING_SETTING, player=1,
                                        usb_host=hl.INPUT_MODE_USB_HOST_OPTIONAL, auth_methods=0b101, auth_selected=0,
                                        device_types=0b11011, device_selected=0),
                      input_mode_record(3, b'Keyboard', lighting=1, capability_lighting=hl.INPUT_MODE_LIGHTING_ALWAYS,
                                        keyboard_codes=1),
                      input_mode_record(4, b'PS4', usb_host=hl.INPUT_MODE_USB_HOST_OPTIONAL, auth_methods=0b111,
                                        auth_selected=0, device_types=0b10111, device_selected=0),
                      input_mode_record(5, b'Xbox One', accepted=0, usb_host=hl.INPUT_MODE_USB_HOST_REQUIRED)]
        self.boot_holds = [boot_hold_record(hl.BOOT_HOLD_UF2_BOOTLOADER, actions=(13, 14, 1)),
                           boot_hold_record(hl.BOOT_HOLD_WEB_CONFIGURATOR, actions=(14,)),
                           boot_hold_record(hl.BOOT_HOLD_INPUT_MODE, 4, actions=(5,)),
                           boot_hold_record(hl.BOOT_HOLD_INPUT_MODE, 0, actions=(6,)),
                           boot_hold_record(hl.BOOT_HOLD_INPUT_MODE, 3, actions=(12,))]
        self.profiles = [[bytes([1, 1]) + b'Base'.ljust(16, b'\x00')]]
        self.animations = [[bytes([1, 2, 1, 2]), bytes([5, 5, 5])]]
        # page 14, the Reactive LED add-on's LEDs with a pin. The board has none, as most do
        self.reactive_leds: list[list[bytes]] = []
        # page 11: the buttons' actions, and each profile's codes by profile number. A profile without codes of
        # its own has profile 1's, as GP2040-CE copies the base mapping into each profile at boot. The first write
        # gives each listed profile its own copy, so that a change stays in its profile
        self.keyboard_actions = [action for action, _ in _KEYBOARD_BUTTONS]
        self.keyboard_codes: dict[int, list[int]] = {1: [code for _, code in _KEYBOARD_BUTTONS]}
        # the actions of the buttons in the keyboard interface's mask while it is present, none while it is not. A
        # button in it with a code sends that code in place of its controller input, a direction only in the
        # digital D-pad mode
        self.keyboard_mask: set[int] = set()
        # page 0's strings, which name no real board
        self.identity = ['Fake board', 'FakeBoard', 'rp2040', 'v0.8.0', '0.8.0', '0000000', 'Release',
                         'GP2040-CE_0.8.0_FakeBoard']
        self.token = 0x1234ABCD
        self.requests: list[bytes] = []
        self.outbox = _Outbox(self)
        # other applications' handles, beside the first
        self.handles: list[_SecondHandle] = []
        self.opened = False
        self.stale_once_at = None       # a GET_PAGE start at which the token changes once
        # commands, or (command, [3]) pairs, at which the board drops off the bus
        self.disconnect_on: set[Union[int, tuple[int, int]]] = set()
        self.departed = False           # the board has left the bus, so a write fails and a read raises
        self.holder_token = 0
        self.holder_name = bytes(16)
        self.holder_flags = 0
        self.generation = 1             # steps 1 to 7 and back to 1 at every change of holder
        self.saved_step = self.state[0][6]
        self.subscribed = 0
        self.queue_limit = 16
        # command -> reports that arrive between it and its reply, and reports queued after its reply (events)
        self.before: dict[int, list[bytes]] = {}
        self.after: dict[int, list[bytes]] = {}
        # page -> a group newer firmware adds, the same bytes in every record
        self.later_groups: dict[int, bytes] = {}
        # page -> how many of its groups older firmware defines, the first ones
        self.older_groups: dict[int, int] = {}
        self.board_id = BOARD_ID
        # LED index -> colour, the staged frame, and every frame published
        self.staged: dict[int, tuple[int, ...]] = {}
        self.frames: list[dict[int, tuple[int, ...]]] = []
        # page 14 ordinal -> level, the reactive LEDs staged, and their levels in every frame published
        self.staged_levels: dict[int, int] = {}
        self.level_frames: list[dict[int, int]] = []

    @classmethod
    def from_capture(cls, capture: Union[Mapping[str, Any], str, os.PathLike[str]]) -> Self:
        """Set up a board that answers with a captured board's HELLO, page 0's strings and pages.

        Every profile has the keyboard codes of the profile active at the capture.

        :param capture: a capture as capture_board() returns it, or the path of a JSON file that holds one
        :raises ValueError: for a capture in another format
        """
        read: Mapping[str, Any] = capture if isinstance(capture, Mapping) else json.loads(
            pathlib.Path(capture).read_text(encoding='utf-8'))
        if read.get('format') != CAPTURE_FORMAT:
            raise ValueError(f"capture format {read.get('format')}, not {CAPTURE_FORMAT}")
        board = cls()
        board._load_capture(read)
        return board

    def _load_capture(self, capture: Mapping[str, Any]) -> None:
        """Take a capture's HELLO, strings, token and pages in place of this board's."""
        hello = hl.decode_hello(bytes.fromhex(capture['hello']))
        self.magic, self.version, self.board_id = hello.magic, (hello.major, hello.minor), bytes.fromhex(hello.board_id)
        self.queue_limit = hello.reply_queue_limit
        self.request_flags, self.commands, self.pages = set(hello.request_flags), set(hello.commands), set(hello.pages)
        self.addressing_modes, self.pixel_formats = set(hello.addressing_modes), set(hello.pixel_formats)
        self.events = set(hello.events)
        self.identity = list(capture['identity'])
        self.token = capture['token']
        pages = {int(page): [[bytes.fromhex(group) for group in record] for record in records]
                 for page, records in capture['pages'].items()}
        for page, name in _CAPTURED_TABLES.items():
            if page in pages:
                setattr(self, name, pages[page])
        if hl.PAGE_STATE in pages:
            self.state = pages[hl.PAGE_STATE][0]
            self.saved_step = self.state[0][8]
        if hl.PAGE_SUMMARY in pages:
            self.summary = pages[hl.PAGE_SUMMARY][0]
        if hl.PAGE_KEYBOARD_MAPPING in pages:
            mapping = [(struct.unpack_from('<hB', record[0]), record[1][0])
                       for record in pages[hl.PAGE_KEYBOARD_MAPPING]]
            self.keyboard_actions = [action for (action, _), _ in mapping]
            self.keyboard_codes = {1: [code for (_, code), _ in mapping]}
            self.keyboard_mask = {action for (action, _), flags in mapping if flags & hl.KEYBOARD_SENDS_KEY}

    def write(self, data: bytes) -> int:
        """Take one report as hidapi writes it (report ID 0 first) and queue the reply."""
        _check_written(data)
        if self.departed:
            return -1                   # as hidapi reports a write the device did not take
        request = bytes(data[1:])
        for hook in list(self.hooks):
            hook(self, request)
        self.requests.append(request)
        command, sequence, flags = request[0], request[1], request[2]
        if command in self.disconnect_on or (command, request[3]) in self.disconnect_on:
            raise OSError("device disconnected")
        if self._listed(self.drop, request):
            return len(data)            # discarded, neither run nor answered
        rejection = self._rejection(request)
        reply = (self.answer(command, sequence, request) if rejection is None else
                 self._rejected(command, sequence, rejection))
        publishes = command == hl.CMD_COMMIT or flags & hl.FLAG_COMMIT_AFTER
        if command == hl.CMD_CLAIM and struct.unpack_from('<I', request, 4)[0] != self.holder_token:
            publishes = False           # a CLAIM's flags act only when it leaves the sender holding
        if reply is not None and reply[2] == hl.STATUS_OK and publishes:
            self._record_frame()
            self._start_takeover()
        self.outbox.extend(self.before.pop(command, []))
        if reply is not None and not flags & hl.FLAG_NO_REPLY:
            self.outbox.append(reply)
        self.outbox.extend(self.after.pop(command, []))
        return len(data)

    @staticmethod
    def _listed(entries: Iterable[Union[int, tuple[int, int]]], request: bytes) -> bool:
        """Say whether a request's command, or its command and [3], is among the entries."""
        entries = set(entries)
        return request[0] in entries or (request[0], request[3]) in entries

    def _rejection(self, request: bytes) -> Optional[int]:
        """Return the status reject names for this request, or None."""
        return self.reject.get(request[0], self.reject.get((request[0], request[3])))

    def _rejected(self, command: int, sequence: int, status: int) -> bytes:
        """Build a reply with a status reject named: status 2 names [3], status 4 shows the holder."""
        detail = b''
        if status == hl.STATUS_CLAIMED:
            detail = self._holder()
        elif status == hl.STATUS_INVALID:
            detail = bytes([3])
        return (bytes([command | hl.REPLY_FLAG, sequence, status]) + detail).ljust(hl.REPORT_SIZE, b'\x00')

    def answer(self, command: int, sequence: int, request: bytes) -> Optional[bytes]:
        """Build the reply to one request as the firmware does, or None when the request gets none."""
        if command == 0 or command & hl.REPLY_FLAG:
            return None
        ok = bytes([command | hl.REPLY_FLAG, sequence, hl.STATUS_OK])
        if command not in self.COMMANDS or command not in self.commands:
            return ok[:2] + bytes([hl.STATUS_UNSUPPORTED]) + bytes(61)
        if command == hl.CMD_HELLO:
            return hello_reply(sequence, self.version[0], self.board_id, self.subscribed, self.queue_limit,
                               magic=self.magic, minor=self.version[1], request_flags=self.request_flags,
                               commands=self.commands, pages=self.pages, addressing_modes=self.addressing_modes,
                               pixel_formats=self.pixel_formats, events=self.events)
        if command == hl.CMD_GET_PAGE:
            return self._page(sequence, request)
        handlers = {hl.CMD_CLAIM: self._claim, hl.CMD_CONFIGURE: self._configure, hl.CMD_SUBSCRIBE: self._subscribe,
                    hl.CMD_STAGE: self._stage, hl.CMD_UNSTAGE: self._unstage, hl.CMD_FILL: self._fill,
                    hl.CMD_CLEAR: self._lifecycle, hl.CMD_COMMIT: self._lifecycle, hl.CMD_RELEASE: self._lifecycle,
                    hl.CMD_SET_INPUT_MODE: self._guarded, hl.CMD_REBOOT: self._guarded}
        if command in handlers:
            return handlers[command](ok, request)
        return self._feature(ok, command, request)

    @staticmethod
    def _wrong_magic(request: bytes, magic: bytes) -> int:
        """Return the offset of the first magic byte ([4..7]) that differs from the magic, or 0."""
        return next((4 + index for index, byte in enumerate(magic) if request[4 + index] != byte), 0)

    @staticmethod
    def _invalid(ok: bytes, offset: int) -> bytes:
        """Build a status 2 reply naming the request byte at fault."""
        return ok[:2] + bytes([hl.STATUS_INVALID, offset]) + bytes(60)

    def _configure(self, ok: bytes, request: bytes) -> bytes:
        """Set the takeover mode, the timeout (0 = 2000, clamped to 100-10000) and brightness scaling, on page 1."""
        overlay, timeout, brightness = request[3], struct.unpack_from('<H', request, 4)[0], request[6]
        if overlay > 1:
            return self._invalid(ok, 3)
        if brightness > 1:
            return self._invalid(ok, 6)
        settings = struct.pack('<BHB', overlay, 2000 if timeout == 0 else min(max(timeout, 100), 10000), brightness)
        self.state = self.state[:2] + [settings]
        return (ok + settings).ljust(hl.REPORT_SIZE, b'\x00')

    def _subscribe(self, ok: bytes, request: bytes) -> bytes:
        """Add the events asked for that the board has."""
        return self._feature(ok, hl.CMD_SUBSCRIBE, request)

    def _lifecycle(self, ok: bytes, request: bytes) -> bytes:
        """CLEAR unstages every pixel and reactive LED, and RELEASE ends the takeover.

        COMMIT publishes, which write() records.
        """
        if request[0] == hl.CMD_RELEASE:
            self._end_takeover()
        elif request[0] == hl.CMD_CLEAR:
            self._clear_staged()
        return ok.ljust(hl.REPORT_SIZE, b'\x00')

    def _fill(self, ok: bytes, request: bytes) -> bytes:
        """Apply FILL with a known pixel format in bits 4-7. Bits 0-3 are ignored."""
        if request[3] >> 4 not in hl.PIXEL_SIZES:
            return self._invalid(ok, 3)
        self._fill_staged(request)
        return ok.ljust(hl.REPORT_SIZE, b'\x00')

    def _guarded(self, ok: bytes, request: bytes) -> bytes:
        """SET_INPUT_MODE and REBOOT: a listed mode or a known target, then the magic, byte by byte."""
        if request[0] == hl.CMD_SET_INPUT_MODE:
            accepted = [mode[0][0] for mode in self.modes if mode[0][1] & 0x04]       # page 2 flag bit 2
            valid, magic = request[3] != 255 and request[3] in accepted, hl.MAGIC_INPUT_MODE
        else:
            valid, magic = request[3] in (hl.REBOOT_GAMEPAD, hl.REBOOT_WEBCONFIG, hl.REBOOT_BOOTSEL), hl.MAGIC_REBOOT
        if not valid:
            return self._invalid(ok, 3)
        wrong = self._wrong_magic(request, magic)
        return self._invalid(ok, wrong) if wrong else ok.ljust(hl.REPORT_SIZE, b'\x00')

    def _start_takeover(self) -> None:
        """Show a takeover live from its first publish, with the next takeover number."""
        if not self.state[0][0] & hl.STATE_LIVE:
            self.set_state(0, bytes([self.state[0][0] | hl.STATE_LIVE]))
            self.set_state(7, bytes([(self.state[0][7] + 1) & 0xFF]))

    def _end_takeover(self) -> None:
        """End the takeover, which clears the staged frame as CLEAR does."""
        self._clear_staged()
        self.set_state(0, bytes([self.state[0][0] & ~hl.STATE_LIVE]))

    def _change_holder(self) -> None:
        """Do what every change of holder does.

        It ends the takeover and an unsaved step, returns the CONFIGURE settings to their defaults and steps the
        claim generation.
        """
        self._end_takeover()
        self._show_step(self.saved_step)
        self.state = self.state[:2] + [struct.pack('<BHB', hl.TAKEOVER_WHOLE_FRAME, 2000, 1)]
        self.generation = self.generation % hl.GENERATION_MAX + 1

    def _claim(self, ok: bytes, request: bytes) -> bytes:
        """Answer CLAIM as the firmware keeps the holder."""
        action, token = request[3], struct.unpack_from('<I', request, 4)[0]
        if action > hl.CLAIM_GIVE_UP or token == 0:
            return self._invalid(ok, 3 if action > hl.CLAIM_GIVE_UP else 4)
        given_up = action == hl.CLAIM_GIVE_UP and token == self.holder_token
        taken = action != hl.CLAIM_GIVE_UP and token != self.holder_token and (
            action == hl.CLAIM_TAKE_OVER or not self.holder_token)
        if given_up or taken:
            self._change_holder()
        if action == hl.CLAIM_GIVE_UP:
            if token == self.holder_token:
                self.holder_token, self.holder_name, self.holder_flags = 0, bytes(16), 0
        elif action == hl.CLAIM_TAKE_OVER or self.holder_token in (0, token):
            self.holder_token, self.holder_name = token, request[8:24]
            self.holder_flags = request[24] & hl.CLAIM_EXCLUSIVE
        return (ok + request[3:8] + self._holder()).ljust(hl.REPORT_SIZE, b'\x00')

    def _holder(self) -> bytes:
        """Page 1's Holder group: the holder's token, name and claim flags, and the claim generation."""
        return struct.pack('<I', self.holder_token) + self.holder_name + bytes([self.holder_flags, self.generation])

    def _feature(self, ok: bytes, command: int, request: bytes) -> bytes:
        """Answer SUBSCRIBE and the board-feature commands as the firmware checks them."""
        if command == hl.CMD_SUBSCRIBE:
            self.subscribed |= struct.unpack_from('<H', request, 3)[0] & (1 << hl.EVENT_STATE_CHANGED)
            return (ok + struct.pack('<H', self.subscribed)).ljust(hl.REPORT_SIZE, b'\x00')
        setters = {hl.CMD_SET_PROFILE: self._set_profile, hl.CMD_SET_ANIMATION: self._set_animation,
                   hl.CMD_SET_ANIMATION_SPEED: self._set_speed, hl.CMD_SET_BRIGHTNESS: self._set_brightness,
                   hl.CMD_SET_KEYBOARD_MAPPING: self._set_keyboard_mapping}
        offset = setters[command](request)
        if offset == _STALE:
            return ok[:2] + bytes([hl.STATUS_STALE]) + bytes(61)
        if offset:
            return ok[:2] + bytes([hl.STATUS_INVALID, offset]) + bytes(60)
        return ok.ljust(hl.REPORT_SIZE, b'\x00')

    def set_state(self, offset: int, value: bytes) -> None:
        """Change page 1's State group from offset."""
        state = bytearray(self.state[0])
        state[offset:offset + len(value)] = value
        self.state = [bytes(state)] + self.state[1:]

    def _set_profile(self, request: bytes) -> int:
        """Apply SET_PROFILE, and return the byte at fault, or 0. The profile shown is status 0, checked first."""
        if request[3] == self.state[0][2]:
            return 0
        if request[3] not in [record[0][0] for record in self.profiles if record[0][1] & 1]:
            return 3
        self.set_state(2, request[3:4])
        return 0

    def _set_animation(self, request: bytes) -> int:
        """Apply SET_ANIMATION, and return the byte at fault, or 0. A change to an animation wakes the animations."""
        index = struct.unpack_from('<H', request, 3)[0]
        if index != hl.ANIMATION_OFF and (index >= len(self.animations) or not self.animations[index][0][0] & 1):
            return 3
        changed = index != struct.unpack_from('<H', self.state[0], 4)[0]
        self.set_state(4, request[3:5])
        if changed and index != hl.ANIMATION_OFF:
            self.set_state(0, bytes([self.state[0][0] & ~hl.STATE_IDLE]))
        return 0

    def _set_speed(self, request: bytes) -> int:
        """Apply SET_ANIMATION_SPEED up to the Summary's speed steps, and return the byte at fault, or 0."""
        index = struct.unpack_from('<H', request, 3)[0]
        if index >= len(self.animations):
            return 3
        new = request[5:8]
        for place, speed in enumerate(new):
            if speed != hl.SPEED_UNCHANGED and speed > self.summary[0][_SUMMARY_SPEED_STEPS]:
                return 5 + place
        old = self.animations[index][1]
        speeds = bytes(was if speed == hl.SPEED_UNCHANGED else speed for was, speed in zip(old, new))
        self.animations[index] = [self.animations[index][0], speeds]
        return 0

    def keyboard_records(self) -> list[list[bytes]]:
        """Build page 11's records: each button's action, the applied profile's code, and whether it sends it."""
        digital = self.state[0][9] == 0
        return [keyboard_record(action, code, action in self.keyboard_mask and code != 0
                                and (digital or action not in _DIRECTION_ACTIONS))
                for action, code in zip(self.keyboard_actions, self.profile_codes(self.applied_profile()))]

    def profile_codes(self, profile: int) -> list[int]:
        """Give a profile's keyboard codes, profile 1's for a profile without codes of its own."""
        return self.keyboard_codes.get(profile, self.keyboard_codes[1])

    def applied_profile(self) -> int:
        """Give the profile of the mappings the pages report: the one page 1 shows, applied at once here."""
        return int(self.state[0][2])

    def switch_pending(self) -> bool:
        """Say whether a profile switch waits to apply. FakeBoard applies one at once."""
        return False

    def _set_keyboard_mapping(self, request: bytes) -> int:
        """Apply SET_KEYBOARD_MAPPING to the applied profile's codes.

        :return: the byte at fault, _STALE while a profile switch waits to apply or for another profile, or 0
        """
        profile, first, count = struct.unpack_from('<BHB', request, 3)
        if first >= len(self.keyboard_actions):
            return 4
        if not count or count > len(self.keyboard_actions) - first:
            return 6
        if self.switch_pending() or profile != self.applied_profile():
            return _STALE
        for record in self.profiles:
            self.keyboard_codes.setdefault(record[0][0], list(self.keyboard_codes[1]))
        codes = list(self.profile_codes(profile))
        codes[first:first + count] = request[7:7 + count]
        self.keyboard_codes[profile] = codes
        return 0

    def _set_brightness(self, request: bytes) -> int:
        """Apply SET_BRIGHTNESS, and return the byte at fault, or 0.

        A step up to the Summary's steps is saved with [4] = 1 and otherwise only shown. 0xFF shows the saved step.
        """
        step = request[3]
        if step != hl.BRIGHTNESS_SAVED and step > self.summary[0][_SUMMARY_BRIGHTNESS_STEPS]:
            return 3
        if request[4] > 1:
            return 4
        if request[4] and step != hl.BRIGHTNESS_SAVED:
            self.saved_step = step
        self._show_step(self.saved_step if step == hl.BRIGHTNESS_SAVED else step)
        return 0

    def _show_step(self, step: int) -> None:
        """Show a brightness step in page 1, flagged unsaved while it differs from the saved step."""
        self.set_state(6, bytes([step]))
        self.set_state(8, bytes([self.saved_step]))
        self.set_state(0, bytes([self.state[0][0] & ~0x02 | (0x02 if step != self.saved_step else 0)]))

    def _stage(self, ok: bytes, request: bytes) -> bytes:
        """Answer STAGE with each run member's or entry's outcome, staging the LEDs each reaches."""
        addressing, pixel_format, count = request[3] & 0x0F, request[3] >> 4, request[4]
        if pixel_format not in hl.PIXEL_SIZES:
            return self._invalid(ok, 3)
        if addressing in (hl.ADDRESSING_LED_RUN, hl.ADDRESSING_LIGHT_RUN):
            return self._run(ok, request, addressing)
        if addressing not in hl.ADDRESS_SIZES or addressing not in self.addressing_modes:
            return self._invalid(ok, 3)
        if not 0 < count <= hl.stage_capacity(addressing, pixel_format):
            return self._invalid(ok, 4)
        address_size = hl.ADDRESS_SIZES[addressing]
        size = address_size + hl.PIXEL_SIZES[pixel_format]
        applied, mask = 0, 0
        for index in range(count):
            entry = request[5 + index * size:5 + (index + 1) * size]
            colour = _pixel(entry[address_size:], pixel_format)
            if addressing in _REACTIVE_ADDRESSING:
                ordinals = self._reactive_leds_of(addressing, entry)
                self.staged_levels.update((ordinal, max(colour)) for ordinal in ordinals)
                reached = bool(ordinals)
            else:
                leds = self._leds_of(addressing, entry)
                self.staged.update((led, colour) for led in leds)
                reached = bool(leds)
            if reached:
                applied += 1
                mask |= 1 << index
        return (ok + bytes([applied, count - applied]) + struct.pack('<I', mask)).ljust(hl.REPORT_SIZE, b'\x00')

    def _unstage(self, ok: bytes, request: bytes) -> bytes:
        """Answer UNSTAGE with each run member's or entry's outcome, unstaging the LEDs each reaches."""
        addressing = request[3] & 0x0F
        if addressing in (hl.ADDRESSING_LED_RUN, hl.ADDRESSING_LIGHT_RUN):
            return self._run(ok, request, addressing)
        if addressing not in hl.ADDRESS_SIZES or addressing not in self.addressing_modes:
            return self._invalid(ok, 3)
        count, size = request[4], hl.ADDRESS_SIZES[addressing]
        if not 0 < count <= hl.stage_capacity(addressing, None):
            return self._invalid(ok, 4)
        entries = [request[5 + i * size:5 + (i + 1) * size] for i in range(count)]
        if addressing in _REACTIVE_ADDRESSING:
            reached = [self._reactive_leds_of(addressing, entry) for entry in entries]
            unstaged: dict[int, Any] = self.staged_levels
        else:
            reached = [self._leds_of(addressing, entry) for entry in entries]
            unstaged = self.staged
        for members in reached:
            for member in members:
                unstaged.pop(member, None)
        return self._outcome(ok, [bool(members) for members in reached])

    def _run(self, ok: bytes, request: bytes, addressing: int) -> bytes:
        """Stage or unstage a run of LEDs or lights, within its capacity and, for LEDs, the addressable LED limit."""
        capacity = hl.stage_capacity(addressing, request[3] >> 4 if request[0] == hl.CMD_STAGE else None)
        first, count = struct.unpack_from('<H', request, 4)[0], request[6]
        led_run, limit = addressing == hl.ADDRESSING_LED_RUN, self.led_limit()
        if led_run and first >= limit:
            return self._invalid(ok, 4)
        if not 0 < count <= capacity or (led_run and first + count > limit):
            return self._invalid(ok, 6)
        members = [[first + i] if led_run else self._light_leds(first + i) for i in range(count)]
        if request[0] == hl.CMD_STAGE:
            pixel_format = request[3] >> 4
            size = hl.PIXEL_SIZES[pixel_format]
            for index, leds in enumerate(members):
                colour = _pixel(request[7 + index * size:7 + (index + 1) * size], pixel_format)
                self.staged.update((led, colour) for led in leds)
        else:
            for leds in members:
                for led in leds:
                    self.staged.pop(led, None)
        return self._outcome(ok, [bool(leds) for leds in members])

    @staticmethod
    def _outcome(ok: bytes, applied: list[bool]) -> bytes:
        """Build a STAGE or UNSTAGE reply: the entries applied and skipped, and the outcome mask."""
        mask = sum(1 << i for i, done in enumerate(applied) if done)
        return (ok + bytes([sum(applied), len(applied) - sum(applied)]) + struct.pack('<I', mask)).ljust(
            hl.REPORT_SIZE, b'\x00')

    def _clear_staged(self) -> None:
        """Unstage every pixel and reactive LED, as CLEAR and the end of a takeover do."""
        self.staged.clear()
        self.staged_levels.clear()

    def _fill_staged(self, request: bytes) -> None:
        """Stage FILL's pixel on every LED below the addressable LED limit."""
        if request[3] >> 4 in hl.PIXEL_SIZES:
            colour = _pixel(request[4:], request[3] >> 4)
            self.staged.update((led, colour) for led in range(self.led_limit()))

    def _record_frame(self) -> None:
        """Publish the staged frame, as COMMIT and COMMIT_AFTER do."""
        self.frames.append(dict(self.staged))
        self.level_frames.append(dict(self.staged_levels))

    def _page(self, sequence: int, request: bytes) -> bytes:
        """Answer GET_PAGE: a page the board lists, then the expected-token check, as the firmware orders them."""
        page, start, token, mask = struct.unpack_from('<BHIH', request, 3)
        state = [self.state[0], self._holder()] + self.state[2:]
        tables = {hl.PAGE_STATE: [state], hl.PAGE_INPUT_MODES: self.modes, hl.PAGE_NAMES: self.name_records(),
                  hl.PAGE_BOOT_HOLDS: self.boot_holds, hl.PAGE_SUMMARY: [self.summary],
                  hl.PAGE_PROFILES: self.profiles, hl.PAGE_CONTROLS: self.controls,
                  hl.PAGE_KEYBOARD_MAPPING: self.keyboard_records(), hl.PAGE_LIGHTS: self.lights,
                  hl.PAGE_ANIMATIONS: self.animations, hl.PAGE_REACTIVE_LEDS: self.reactive_leds}
        if page not in self.pages or (page != hl.PAGE_IDENTITY and page not in tables):
            return bytes([hl.CMD_GET_PAGE | hl.REPLY_FLAG, sequence, hl.STATUS_INVALID, 3]) + bytes(60)
        if self.stale_once_at is not None and start == self.stale_once_at:
            self.stale_once_at = None
            self.token += 1
        if token and token != self.token:
            return page_reply(page, [], start, mask, self.token, sequence, hl.STATUS_STALE)
        if page == hl.PAGE_IDENTITY:
            return identity_reply(self.identity, mask or 0xFF, sequence, start)
        records, widths = tables[page], hl.PAGE_GROUPS[page]
        if page in self.older_groups:
            defined = self.older_groups[page]
            records, widths = [list(record)[:defined] for record in records], widths[:defined]
        if page in self.later_groups:
            later = self.later_groups[page]
            records, widths = [list(record) + [later] for record in records], widths + (len(later),)
        return page_reply(page, records, start, mask, self.token, sequence, widths=widths)

    def led_limit(self) -> int:
        """Give the Summary's addressable LED limit."""
        limit: int = struct.unpack_from('<H', self.summary[0], _SUMMARY_LIMIT)[0]
        return limit

    def _light_leds(self, ordinal: int) -> list[int]:
        """List one light's LEDs below the addressable LED limit, none for a light that does not exist."""
        if ordinal >= len(self.lights):
            return []
        first, count = struct.unpack_from('<HH', self.lights[ordinal][0])
        return [led for led in range(first, first + count) if led < self.led_limit()]

    def _leds_of(self, addressing: int, entry: bytes) -> list[int]:
        """List the LEDs a STAGE or UNSTAGE entry's address reaches, none when no light with LEDs is behind it."""
        if addressing == hl.ADDRESSING_LIGHT:
            return self._light_leds(struct.unpack_from('<H', entry)[0])
        records = [hl.decode_records(page_reply(hl.PAGE_LIGHTS, [light]))[0] for light in self.lights]
        if addressing == hl.ADDRESSING_PIN:
            matches = [record.owner.pin == entry[0] for record in records]
        elif addressing == hl.ADDRESSING_ACTION:
            matches = [record.owner.action == struct.unpack_from('<h', entry)[0] for record in records]
        else:
            matches = [record.kind.value == entry[0] for record in records]
        return [led for ordinal, match in enumerate(matches) if match for led in self._light_leds(ordinal)]

    def _reactive_leds_of(self, addressing: int, entry: bytes) -> list[int]:
        """List the page 14 ordinals a reactive LED or reactive LED action entry reaches."""
        if addressing == hl.ADDRESSING_REACTIVE_LED:
            return [entry[0]] if entry[0] < len(self.reactive_leds) else []
        action = struct.unpack_from('<h', entry)[0]
        return [ordinal for ordinal, led in enumerate(self.reactive_leds)
                if struct.unpack_from('<h', led[0], 1)[0] == action]

    # -- what another application, the user or the bus does --------------------

    def take_over(self, token: int = 0xB2, name: bytes = b'Other', exclusive: bool = False) -> None:
        """Have another application take the claim over, a change of holder."""
        if token != self.holder_token:
            self._change_holder()
        self.holder_token, self.holder_name = token, name.ljust(16, b'\x00')
        self.holder_flags = hl.CLAIM_EXCLUSIVE if exclusive else 0

    def let_go(self) -> None:
        """Have the holder give the claim up, a change of holder."""
        if self.holder_token:
            self._change_holder()
        self.holder_token, self.holder_name, self.holder_flags = 0, bytes(16), 0

    def idle(self, idle: bool = True) -> None:
        """Have the LED idle timeout turn the animations off, or a button press wake them."""
        self.set_state(0, bytes([self.state[0][0] & ~hl.STATE_IDLE | (hl.STATE_IDLE if idle else 0)]))

    @property
    def summary(self) -> list[bytes]:
        """Page 8's record: the Summary, derived from the pages while none is set, the counters and page 14's total."""
        return [self._summary if self._summary is not None else self.derived_summary(), self._counters,
                struct.pack('<H', len(self.reactive_leds))]

    @summary.setter
    def summary(self, record: Optional[Sequence[bytes]]) -> None:
        """Set page 8's record as summary_record() builds it, or None to derive the Summary from the pages."""
        if record is None:
            self._summary = None
            self._counters = getattr(self, '_counters', bytes(8))
        else:
            self._summary, self._counters = bytes(record[0]), bytes(record[1])

    def _put_summary(self, summary: bytes, counters: bytes) -> None:
        """Store the Summary group, unless it is derived, and the counters."""
        if self._summary is not None:
            self._summary = bytes(summary)
        self._counters = bytes(counters)

    def name_records(self) -> list[list[bytes]]:
        """Page 3's records: those set, else every action the pages carry and every LightType.

        An action without a name enums.proto gives here is named ACTION_ and its value.
        """
        if self.names is not None:
            return self.names
        actions = {struct.unpack_from('<h', control[0], 1)[0] for control in self.controls}
        actions |= {struct.unpack_from('<h', light[2], 1)[0] for light in self.lights} - {hl.ACTION_NONE}
        actions |= set(self.keyboard_actions)
        actions |= {struct.unpack_from('<h', led[0], 1)[0] for led in self.reactive_leds}
        actions |= {action for hold in self.boot_holds for action in struct.unpack_from('<hhh', hold[1], 1)} - {-0x8000}
        actions |= set(_ACTION_NAMES)
        records = [name_record(hl.NAMES_GPIO_ACTION, value, _ACTION_NAMES.get(value, f'ACTION_{value}'))
                   for value in sorted(actions)]
        records += [name_record(hl.NAMES_LIGHT_TYPE, value, name) for value, name in enumerate(_KIND_NAMES)]
        return records + [name_record(enum, value, name) for enum, names in sorted(_OTHER_NAMES.items())
                          for value, name in enumerate(names)]

    def derived_summary(self) -> bytes:
        """Build the Summary group the pages give: the LED extent and grid from the lights, the totals from the pages.

        The other fields take summary_record()'s defaults.
        """
        limit = struct.unpack_from('<H', summary_record()[0], _SUMMARY_LIMIT)[0]
        ranges = [struct.unpack_from('<HH', light[0]) for light in self.lights]
        ends = [min(first + count, limit) for first, count in ranges if count and first < limit]
        lit = sum(1 for control in self.controls if control[0][3] & 0x02)
        return summary_record(led_extent=max(ends, default=0),
                              grid_width=max((light[4][0] + 1 for light in self.lights), default=0),
                              grid_height=max((light[4][1] + 1 for light in self.lights), default=0),
                              profiles=len(self.profiles), controls=len(self.controls), lit_controls=lit,
                              unlit_controls=len(self.controls) - lit, lights=len(self.lights),
                              animations=len(self.animations))[0]

    def reconfigure(self, lights: Optional[list[list[bytes]]] = None,
                    controls: Optional[list[list[bytes]]] = None) -> None:
        """Change the Lights or Controls page, as a profile switch or a change of add-on input does.

        The Summary's totals follow, the state token changes and the changed pages' counters step.
        """
        changes = bytearray(self.summary[1])
        summary = bytearray(self.summary[0])
        if lights is not None:
            self.lights = list(lights)
            struct.pack_into('<H', summary, _SUMMARY_LIGHTS, len(self.lights))
            changes[_CHANGES_LIGHTS] = (changes[_CHANGES_LIGHTS] + 1) & 0xFF
        if controls is not None:
            self.controls = list(controls)
            lit = sum(1 for control in self.controls if control[0][3] & 0x02)
            struct.pack_into('<HHH', summary, _SUMMARY_CONTROLS, len(self.controls), lit, len(self.controls) - lit)
            changes[_CHANGES_CONTROLS] = (changes[_CHANGES_CONTROLS] + 1) & 0xFF
        self._put_summary(bytes(summary), bytes(changes))
        self.token = (self.token + 1) & 0xFFFFFFFF or 1
        if self.subscribed & (1 << hl.EVENT_STATE_CHANGED):
            self.outbox.append(state_event(self.token))

    def unplug(self) -> None:
        """Take the board off the bus, so that a write fails and a read raises."""
        self.departed = True

    def replug(self) -> None:
        """Put the board back on the bus after a power cycle: a new USB session, unclaimed and unsubscribed.

        The configuration and its token are the same. The change counters start again at 0. The next
        fake_device() opens it again.
        """
        self.departed = False
        self.opened = False
        self.handles.clear()
        self.outbox.clear()
        self._clear_staged()
        self.subscribed = 0
        self.holder_token, self.holder_name, self.holder_flags = 0, bytes(16), 0
        self.generation = 1
        self._put_summary(self.summary[0], bytes(8))

    def _serve(self) -> None:
        """Send what waits on the board to every open handle. FakeBoard keeps nothing waiting."""

    def read(self, size: int, timeout_ms: int = 0) -> list[int]:
        """Give hidapi's next input report, or nothing."""
        if self.departed:
            raise OSError("read error")
        return list(self.outbox.pop(0)) if self.outbox else []

    def close(self) -> None:
        """Close, as hidapi does."""
        self.opened = False

    def sent(self, command: int) -> list[bytes]:
        """Every request with this command."""
        return [request for request in self.requests if request[0] == command]


def state_event(token: int = 0x1234ABCD, **fields: Any) -> bytes:
    """Build a STATE_CHANGED event, [3..63] of a page 1 reply with mask 0, under a state token.

    The other keywords are state_record's.
    """
    reply = page_reply(hl.PAGE_STATE, [state_record(**fields)], token=token)
    return bytes([hl.EVENT_MARKER, 0, 0]) + reply[3:]


def other_event() -> bytes:
    """Build an event other than STATE_CHANGED (event 1)."""
    event = bytearray(state_event(profile=9))
    event[1] = 1
    return bytes(event)


class _SecondHandle:
    """Another application's handle on a fake board that is already open.

    It writes to the board and reads its own copy of every report.
    """

    def __init__(self, board: FakeBoard):
        """Open a handle beside the board's first."""
        self.board = board
        self.inbox: list[bytes] = []
        board.handles.append(self)

    def write(self, data: bytes) -> int:
        """Send one report to the board."""
        return self.board.write(data)

    def read(self, size: int, timeout_ms: int = 0) -> list[int]:
        """Give this handle's next report, or with none, wait the timeout on the board's clock when it has one."""
        self.board._serve()
        if self.inbox:
            return list(self.inbox.pop(0))
        if timeout_ms and hasattr(self.board, 'sleep'):
            self.board.sleep(timeout_ms / 1000)
        return []

    def close(self) -> None:
        """Close this handle."""
        if self in self.board.handles:          # a replug() closed every handle already
            self.board.handles.remove(self)


def fake_device(board: FakeBoard) -> hl.HostLightingDevice:
    """Connect a HostLightingDevice to a FakeBoard instead of hidapi, or to a second handle while the board is open.

    Its sequence numbers start at 1, so replies can be built with known sequences.
    """
    device = HostLightingDevice(handle=_SecondHandle(board) if board.opened else board)
    board.opened = True
    device.sequence = 0
    return device


def capture_board(device: HostLightingDevice, attempts: int = 5) -> dict[str, Any]:
    """Read a board's HELLO, page 0's strings and the records of every page it lists, for FakeBoard.from_capture().

    Only HELLO and GET_PAGE are sent, so the board, its settings and its claim stay as they were. The pages the state
    token covers are read under one token, and the reads start again when it changes. Field groups this library
    does not define are left out. The capture is plain data, which json.dump() writes.

    :param device: an open board
    :param attempts: how many times to start the reads before giving up
    :return: the format, the HELLO reply, page 0's strings, the state token and each page's records, each record as
        its field groups in hex
    :raises HostLightingError: if a page leaves out a field group this library defines, or the state keeps changing
    """
    hello = device.request_ok(hl.CMD_HELLO)
    listed = hl.decode_hello(hello).pages
    identity = device.read_identity() if hl.PAGE_IDENTITY in listed else hl.Identity()
    for _ in range(attempts):
        token, pages = 0, {}
        for page in sorted(listed & hl.PAGE_GROUPS.keys()):
            read = _captured_records(device, page, 0 if page == hl.PAGE_NAMES else token)
            if read is None:
                break
            pages[str(page)], token = read[0], token if page == hl.PAGE_NAMES else read[1]
        else:
            return {'format': CAPTURE_FORMAT, 'hello': hello.hex(),
                    'identity': [getattr(identity, field.name) or '' for field in dataclasses.fields(hl.Identity)],
                    'token': token, 'pages': pages}
    raise hl.HostLightingError(f"the board's state kept changing during {attempts} captures")


def _captured_records(device: HostLightingDevice, page: int, token: int) -> Optional[tuple[list[list[str]], int]]:
    """Read a page's records as their field groups in hex, and the token they carry, or None when the token is stale.

    :param token: the state token to read under, or 0 for none
    """
    widths = hl.PAGE_GROUPS[page]
    defined = (1 << len(widths)) - 1
    records: list[list[str]] = []
    while True:
        reply = device.get_page(page, len(records), 0, token)
        if reply[2] == hl.STATUS_STALE:
            return None
        header = hl.decode_page_header(reply)
        if header.count and header.groups & defined != defined:
            raise hl.HostLightingError(f"page {page} leaves out field groups this library defines")
        for at in range(hl.HEADER_RECORDS, hl.HEADER_RECORDS + header.count * header.stride, header.stride):
            ends = [at + sum(widths[:group]) for group in range(len(widths) + 1)]
            records.append([reply[start:end].hex() for start, end in zip(ends, ends[1:])])
        if not header.count or len(records) >= header.total:
            return records, header.token


class ModelBoard(FakeBoard):
    """A fake board that follows the protocol's rules, on a clock the caller controls.

    It models what gp2040ce_hostlighting.conformance checks: unknown and unanswerable commands, the reply queue
    limit (a request that needs a reply while the queue is full is discarded), the takeover and its number,
    publishing, the keepalive and the claim lease (both CONFIGURE's timeout), the claim generation and the refusal
    of an outdated one, the CONFIGURE defaults at every change of holder, the exclusive claim's refusals, the
    unsaved brightness step and its keepalive, events sent only while no reply waits, run and entry staging with the
    capacity and limit rules, FILL, UNSTAGE, the magic-guarded commands, and a state token and change counters that
    follow the configuration pages. Each report written takes 1 ms. A read with nothing to read waits its timeout.
    Reports wait on the board until a handle reads, where a host's operating system takes them as they come.

    As the firmware times them: SET_PROFILE stores the profile, and page 1 shows it with its pages (profile_pages
    and the profile's keyboard codes), the token and one event at the board's next pass, SET_KEYBOARD_MAPPING
    answering STALE until then and for another profile; SET_ANIMATION from the idle timeout clears the idle flag at the
    next render tick. bus_reset(), suspend(), resume() and deconfigure() are the USB events of the specification's
    Session state, set_dpad_mode() a D-pad hotkey or a held SUSTAIN_DP_MODE_* button, and store_profile() a
    profile hotkey.
    """

    def __init__(self) -> None:
        """Set up a small, self-consistent board.

        It has three controls, one lit, with a Hall-effect trigger that shares the lit control's action, a button
        light and a case strip.
        """
        super().__init__()
        self.controls = [control_record(2, 1, duplicated=1, instances=2, grid_rectangle=(1, 0, 1, 0), first_led=0,
                                        first_light=0, light_count=1),
                         control_record(12, 13, lit=0, light_count=0),
                         control_record(hl.KEY_TRIGGER, 1, duplicated=1, lit=0, instance=2, instances=2, light_count=0)]
        self.lights = [light_record(0, pin=2, action=1, duplicated=1, instance=1, instances=2, x=1, y=0),
                       light_record(1, 3, kind=1, slot=0, x=0, y=1)]
        self.summary = summary_record(led_extent=4, grid_width=2, grid_height=2, profiles=1, controls=3, lit_controls=1,
                                      unlit_controls=2, lights=2, animations=1)
        self.now = 0.0
        self.live = False
        self.number = 3
        self.overlay, self.keepalive_ms, self.brightness = 0, 2000, 1
        self.refreshed = self.leased = self.unsaved_refreshed = 0.0
        self.pending = False
        self.queue: list[bytes] = []    # the reports waiting on the board until a handle reads
        self.steal_at = None            # a time at which another application takes the claim over
        self.queue_limit = 16
        # profile number -> (controls, lights): the pages a SET_PROFILE to it shows. A profile not here keeps them
        self.profile_pages: dict[int, tuple[list[list[bytes]], list[list[bytes]]]] = {}
        self.suspended = False          # USB suspend: nothing is sent and a write fails until resume()
        # the profile stored, by SET_PROFILE or any other source. One other than page 1's, the applied one, is a
        # switch that page 1, its pages, the token and its event show at the next pass. Page 1's profile set by
        # hand returns to it then, so a test switches with store_profile() or SET_PROFILE
        self.stored_profile = int(self.state[0][2])
        self._wake_due: Optional[float] = None   # when a SET_ANIMATION clears the idle flag
        self._hashes: list[int] = []         # each configuration page as last hashed, for the change counters
        self._refresh()
        self._seen = (tuple(self.state), self.token)

    def _load_capture(self, capture: Mapping[str, Any]) -> None:
        """Take a capture's pages, with no takeover live, and follow them from here. The token is this model's own."""
        super()._load_capture(capture)
        self.live, self.number = False, self.state[0][7]
        self.overlay, self.keepalive_ms, self.brightness = struct.unpack('<BHB', self.state[2])
        self.stored_profile = int(self.state[0][2])
        self._hashes = []
        self._refresh()
        self._seen = (tuple(self.state), self.token)

    # -- the clock ---------------------------------------------------------------

    def time(self) -> float:
        """Read the board's clock, for time.monotonic and time.perf_counter."""
        return self.now

    def sleep(self, seconds: float) -> None:
        """Let time pass, for time.sleep."""
        self.now += max(seconds, 0.0)
        self._tick()

    # -- hidapi ------------------------------------------------------------------

    def write(self, data: bytes) -> int:
        """Take one report, answer it and apply its flags when it succeeds."""
        _check_written(data)
        if self.departed or self.suspended:
            return -1                   # as hidapi reports a write the device did not take
        request = bytes(data[1:])
        for hook in list(self.hooks):
            hook(self, request)
        self.requests.append(request)
        command, sequence, flags = request[0], request[1], request[2]
        if command in self.disconnect_on or (command, request[3]) in self.disconnect_on:
            raise OSError("device disconnected")
        self.now += 0.001
        self._tick()
        queued = [report for report in self.queue if report[0] != hl.EVENT_MARKER]
        if (not flags & hl.FLAG_NO_REPLY and len(queued) >= self.queue_limit) or self._listed(self.drop, request):
            return len(data)            # discarded, neither executed nor answered
        generation = (flags & hl.FLAG_GENERATION) >> hl.FLAG_GENERATION_SHIFT
        # a request other than CLAIM under a generation that is no longer current, since the holder has changed
        outdated = (command in self.commands and command != hl.CMD_CLAIM and
                    generation not in (0, self.generation))
        guarded = self.holder_token and self.holder_flags & hl.CLAIM_EXCLUSIVE and not (
            flags & hl.FLAG_HOLDER and generation == self.generation)
        reply: Optional[bytes]
        rejection = self._rejection(request)
        if rejection is not None:
            reply = self._rejected(command, sequence, rejection)
        elif outdated or (guarded and self._refused(command, flags)):
            reply = self._claimed(command, sequence)
        else:
            reply = self.answer(command, sequence, request)
        acts = self._flags_act(command, request, bool(guarded))
        if reply is not None and reply[2] == hl.STATUS_OK and acts:
            self._apply_flags(command, flags)
        self.queue.extend(self.before.pop(command, []))
        if reply is not None and not flags & hl.FLAG_NO_REPLY:
            self.queue.append(reply)
        self._note()
        self.queue.extend(self.after.pop(command, []))
        return len(data)

    def _serve(self) -> None:
        """Send the reports waiting, then a pending event, to every open handle, as a read of any handle has USB do.

        An event goes only once no reply waits, as the firmware sends it. Nothing goes during a USB suspend.
        """
        self._tick()
        if self.suspended:
            return
        if self.queue:
            self.outbox.extend(self.queue)
            self.queue.clear()
        if self.pending:
            self.pending = False
            self.outbox.append(self._event())

    def read(self, size: int, timeout_ms: int = 0) -> list[int]:
        """Give the next report, after the board sends what waits, else wait the timeout (none when non-blocking)."""
        if self.departed:
            raise OSError("read error")
        self._serve()
        if self.outbox:
            return list(self.outbox.pop(0))
        if timeout_ms:
            self.now += timeout_ms / 1000
            self._tick()
        return []

    # -- rules -------------------------------------------------------------------

    def _refused(self, command: int, flags: int) -> bool:
        """Say whether an exclusive claim refuses a request without HOLDER and the current generation.

        It refuses every command but HELLO, GET_PAGE, CLAIM and SUBSCRIBE, and those with COMMIT_AFTER or
        KEEPALIVE but CLAIM, which is never refused. An unknown command is status 1.
        """
        if command not in self.commands or command == hl.CMD_CLAIM:
            return False
        reads = (hl.CMD_HELLO, hl.CMD_GET_PAGE, hl.CMD_SUBSCRIBE)
        return command not in reads or bool(flags & (hl.FLAG_COMMIT_AFTER | hl.FLAG_KEEPALIVE))

    def _claimed(self, command: int, sequence: int) -> bytes:
        """Build a status 4 reply: the holder at [3..24], as page 1's Holder group."""
        return (bytes([command | hl.REPLY_FLAG, sequence, hl.STATUS_CLAIMED]) + self._holder()).ljust(
            hl.REPORT_SIZE, b'\x00')

    def _flags_act(self, command: int, request: bytes, guarded: bool) -> bool:
        """Say whether a request's COMMIT_AFTER and KEEPALIVE act.

        A CLAIM has them act only when it leaves the sender holding the claim, under either claim. Under an
        exclusive claim, any other request without HOLDER and the current generation has them ignored.
        """
        if command == hl.CMD_CLAIM:
            return bool(self.holder_token) and self.holder_token == struct.unpack_from('<I', request, 4)[0]
        return not guarded

    def _page(self, sequence: int, request: bytes) -> bytes:
        """Answer GET_PAGE from the pages as they stand now."""
        self._refresh()
        return super()._page(sequence, request)

    def _claim(self, ok: bytes, request: bytes) -> bytes:
        """Claim, take over or give up. Each claim or take over by the holder renews the lease."""
        action, token = request[3], struct.unpack_from('<I', request, 4)[0]
        if action > hl.CLAIM_GIVE_UP:
            return self._invalid(ok, 3)
        if token == 0:
            return self._invalid(ok, 4)
        if action == hl.CLAIM_GIVE_UP:
            if token == self.holder_token:
                self._set_holder(0, bytes(16))
        elif action == hl.CLAIM_TAKE_OVER or self.holder_token in (0, token):
            self._set_holder(token, request[8:24], request[24] & hl.CLAIM_EXCLUSIVE)
            self.leased = self.now
        return (ok + request[3:8] + self._holder()).ljust(hl.REPORT_SIZE, b'\x00')

    def take_over(self, token: int = 0xB2, name: bytes = b'Other', exclusive: bool = False) -> None:
        """Have another application take the claim over, which also renews its lease."""
        self._set_holder(token, name.ljust(16, b'\x00'), hl.CLAIM_EXCLUSIVE if exclusive else 0)
        self.leased = self.now
        self._note()

    def let_go(self) -> None:
        """Have the holder give the claim up."""
        self._set_holder(0, bytes(16))
        self._note()

    def idle(self, idle: bool = True) -> None:
        """Have the LED idle timeout turn the animations off, or a button press wake them."""
        self._wake_due = None
        super().idle(idle)
        self._note()

    def set_dpad_mode(self, mode: int) -> None:
        """Have a D-pad hotkey or a held SUSTAIN_DP_MODE_* button change the D-pad mode the gamepad applies."""
        self.set_state(9, bytes([mode]))
        self._note()

    def bus_reset(self) -> None:
        """Have the host reset the bus: the replies still waiting are dropped, and a claim ends (a change of holder).

        The subscription stays, and while no claim is held the CONFIGURE settings, the takeover and an unsaved
        step stay too.
        """
        self.queue.clear()
        if self.holder_token:
            self._set_holder(0, bytes(16))
        self._note()

    def suspend(self) -> None:
        """Have the host suspend the bus: the takeover, the staged frame and an unsaved step end.

        The claim and its lease run on, so a claim lapses during a suspend that outlasts it. Until resume(),
        nothing is sent, an event included, and a write fails.
        """
        self.suspended = True
        self._end_takeover()
        self._show_step(self.saved_step)
        self._note()

    def resume(self) -> None:
        """Have the host resume the bus. What waited is sent at the next read."""
        self.suspended = False

    def deconfigure(self) -> None:
        """Have the host deconfigure the board (SET_CONFIGURATION 0), which ends the USB session.

        The board is left unclaimed and unsubscribed, with the CONFIGURE defaults, no takeover or unsaved step,
        and no reply or event waiting. A claim it ends is a change of holder. The bus is active, so a suspend ends.
        """
        self.suspended = False
        if self.holder_token:
            self._set_holder(0, bytes(16))
        else:
            self._reset_control()
        self.subscribed = 0
        self.pending = False
        self.queue.clear()
        self._refresh()
        self._seen = (tuple(self.state), self.token)

    def reconfigure(self, lights: Optional[list[list[bytes]]] = None,
                    controls: Optional[list[list[bytes]]] = None) -> None:
        """Change the Lights or Controls page. The token and the counters follow the pages, and an event is raised."""
        summary = bytearray(self.summary[0])
        if lights is not None:
            self.lights = list(lights)
            struct.pack_into('<H', summary, _SUMMARY_LIGHTS, len(self.lights))
        if controls is not None:
            self.controls = list(controls)
            lit = sum(1 for control in self.controls if control[0][3] & 0x02)
            struct.pack_into('<HHH', summary, _SUMMARY_CONTROLS, len(self.controls), lit, len(self.controls) - lit)
        self._put_summary(bytes(summary), self.summary[1])
        self._note()

    def replug(self) -> None:
        """Put the board back on the bus after a power cycle, with the CONFIGURE defaults and no takeover."""
        super().replug()
        self.live = False
        self.overlay, self.keepalive_ms, self.brightness = 0, 2000, 1
        self.pending = False
        self.queue.clear()
        self._hashes = []
        self._refresh()
        self._seen = (tuple(self.state), self.token)

    def switch_pending(self) -> bool:
        """Say whether a stored profile waits to apply, at the board's next pass."""
        return self.stored_profile != self.applied_profile()

    def store_profile(self, number: int) -> None:
        """Have a profile hotkey store a profile, which applies at the board's next pass.

        A hotkey stores profile 1 or an enabled profile, as Storage::setProfile does, so number is one of those.
        """
        self.stored_profile = number

    def _set_profile(self, request: bytes) -> int:
        """Store SET_PROFILE's profile, and return the byte at fault, or 0. The stored profile is status 0."""
        if request[3] == self.stored_profile:
            return 0
        if request[3] not in [record[0][0] for record in self.profiles if record[0][1] & 1]:
            return 3
        self.stored_profile = request[3]
        return 0

    def _set_animation(self, request: bytes) -> int:
        """Apply SET_ANIMATION, and return the byte at fault, or 0.

        Page 1 shows the animation at once. One that wakes the animations clears the idle flag at the next render
        tick, one period of the Summary's render rate later.
        """
        idle = self.state[0][0] & hl.STATE_IDLE
        offset = super()._set_animation(request)
        if not offset and idle and not self.state[0][0] & hl.STATE_IDLE:
            self.set_state(0, bytes([self.state[0][0] | hl.STATE_IDLE]))
            render_hz = struct.unpack_from('<H', self.summary[0], _SUMMARY_RENDER_HZ)[0] or 1
            self._wake_due = self.now + 1 / render_hz
        if not offset and struct.unpack_from('<H', request, 3)[0] == hl.ANIMATION_OFF:
            self._wake_due = None       # the board applies the last request: off leaves the animations idle
        return offset

    def _set_brightness(self, request: bytes) -> int:
        """Apply SET_BRIGHTNESS. An unsaved step starts its keepalive."""
        offset = super()._set_brightness(request)
        if not offset and self._unsaved():
            self.unsaved_refreshed = self.now
        return offset

    def _configure(self, ok: bytes, request: bytes) -> bytes:
        """Set the takeover mode, the timeout (0 = 2000, clamped to 100-10000) and brightness scaling."""
        overlay, timeout, brightness = request[3], struct.unpack_from('<H', request, 4)[0], request[6]
        if overlay > 1:
            return self._invalid(ok, 3)
        if brightness > 1:
            return self._invalid(ok, 6)
        self.overlay, self.brightness = overlay, brightness
        self.keepalive_ms = 2000 if timeout == 0 else min(max(timeout, 100), 10000)
        settings = struct.pack('<BHB', self.overlay, self.keepalive_ms, self.brightness)
        return (ok + settings).ljust(hl.REPORT_SIZE, b'\x00')

    def _subscribe(self, ok: bytes, request: bytes) -> bytes:
        """Add event 0 when asked. The first subscription does not report changes made before it."""
        first = not self.subscribed
        reply = self._feature(ok, hl.CMD_SUBSCRIBE, request)
        if first and self.subscribed:
            self._refresh()
            self._seen = (tuple(self.state), self.token)
        return reply

    def _lifecycle(self, ok: bytes, request: bytes) -> bytes:
        """CLEAR, COMMIT (starts a takeover when none is live) and RELEASE (ends it)."""
        if request[0] == hl.CMD_COMMIT:
            self._publish()
        elif request[0] == hl.CMD_RELEASE:
            self._end_takeover()
        else:
            self._clear_staged()
        return ok.ljust(hl.REPORT_SIZE, b'\x00')

    # -- state -------------------------------------------------------------------

    def _apply_flags(self, command: int, flags: int) -> None:
        if flags & hl.FLAG_COMMIT_AFTER:
            self._publish()
        if 0x10 <= command <= 0x2F or flags & (hl.FLAG_COMMIT_AFTER | hl.FLAG_KEEPALIVE):
            self.refreshed = self.now
            if self._unsaved():
                self.unsaved_refreshed = self.now

    def _publish(self) -> None:
        if not self.live:
            self.live = True
            self.number = (self.number + 1) & 0xFF
        self.refreshed = self.now
        self._record_frame()

    def _end_takeover(self) -> None:
        """End the takeover, which clears the staged frame as CLEAR does."""
        self.live = False
        self._clear_staged()

    def _reset_control(self) -> None:
        """End the takeover and an unsaved step, and put the CONFIGURE settings back to their defaults."""
        self._end_takeover()
        self._show_step(self.saved_step)
        self.overlay, self.keepalive_ms, self.brightness = 0, 2000, 1

    def _set_holder(self, token: int, name: bytes, flags: int = 0) -> None:
        if token != self.holder_token:
            # a change of holder resets the control state and steps the generation
            self._reset_control()
            self.generation = self.generation % hl.GENERATION_MAX + 1
        self.holder_token, self.holder_name, self.holder_flags = token, bytes(name), flags

    def _unsaved(self) -> bool:
        """Say whether the brightness step shown differs from the saved step."""
        return bool(self.state[0][6] != self.saved_step)

    def _tick(self) -> None:
        if self.switch_pending():
            # the board's next pass: page 1, the profile's pages and the token follow it, with one event
            self.set_state(2, bytes([self.stored_profile]))
            pages = self.profile_pages.get(self.stored_profile)
            if pages is not None:
                self.reconfigure(controls=pages[0], lights=pages[1])
        if self._wake_due is not None and self.now >= self._wake_due:
            self._wake_due = None
            self.set_state(0, bytes([self.state[0][0] & ~hl.STATE_IDLE]))
        timeout = self.keepalive_ms / 1000
        if self.steal_at is not None and self.now >= self.steal_at:
            self.steal_at = None
            self._set_holder(0xB2, b'Other'.ljust(16, b'\x00'))
            self.leased = self.now
        if self.live and self.now - self.refreshed > timeout:
            self._end_takeover()
        if self.holder_token and self.now - self.leased > timeout:
            self._set_holder(0, bytes(16))
        if self._unsaved() and self.now - self.unsaved_refreshed > timeout:
            self._show_step(self.saved_step)
        self._note()

    def _refresh(self) -> None:
        state = bytearray(self.state[0])
        state[0], state[7] = int(self.live) | state[0] & (hl.STATE_UNSAVED | hl.STATE_IDLE), self.number
        self.state = [bytes(state), self._holder(),
                      struct.pack('<BHB', self.overlay, self.keepalive_ms, self.brightness)]
        # the token follows what the configuration pages report, the change counters apart. A page that
        # changed since it was last hashed steps its counter, each page 8 to 15 in its own slot
        summary = self.summary
        pages = {hl.PAGE_SUMMARY: (summary[0], summary[2]), hl.PAGE_PROFILES: self.profiles,
                 hl.PAGE_CONTROLS: self.controls, hl.PAGE_KEYBOARD_MAPPING: self.keyboard_records(),
                 hl.PAGE_LIGHTS: self.lights, hl.PAGE_ANIMATIONS: self.animations,
                 hl.PAGE_REACTIVE_LEDS: self.reactive_leds}
        hashes = [zlib.crc32(repr(pages.get(page)).encode()) for page in range(hl.PAGE_SUMMARY, hl.PAGE_SUMMARY + 8)]
        changes = bytearray(self.summary[1])
        for index, (was, now) in enumerate(zip(self._hashes, hashes)):
            if was != now:
                changes[index] = (changes[index] + 1) & 0xFF
        self._hashes = hashes
        self._put_summary(self.summary[0], bytes(changes))
        self.token = zlib.crc32(repr(hashes).encode()) or 1

    def _note(self) -> None:
        self._refresh()
        now = (tuple(self.state), self.token)
        if now != self._seen:
            self._seen = now
            if self.subscribed & (1 << hl.EVENT_STATE_CHANGED):
                self.pending = True

    def _event(self) -> bytes:
        self._refresh()
        reply = page_reply(hl.PAGE_STATE, [self.state], token=self.token)
        return bytes([hl.EVENT_MARKER, hl.EVENT_STATE_CHANGED, 0]) + reply[3:]


class _FakeHid:
    """A stand-in for the hidapi module that enumerates and opens fake boards, for attach()."""

    def __init__(self, boards: tuple['FakeBoard', ...], other_majors: tuple[int, ...]) -> None:
        """Hold the boards on the fake bus and the usages of interfaces that speak another major."""
        self.boards = boards
        self.other_majors = other_majors

    def enumerate(self) -> list[dict[str, Any]]:         # noqa: A003 hidapi's name
        """List the Host Lighting interfaces present, as hidapi enumeration dicts."""
        infos = [{'path': b'board-%d' % index, 'usage_page': hl.USAGE_PAGE, 'usage': hl.USAGE}
                 for index, board in enumerate(self.boards) if not board.departed]
        infos += [{'path': b'other-%d' % index, 'usage_page': hl.USAGE_PAGE, 'usage': usage}
                  for index, usage in enumerate(self.other_majors)]
        return infos

    def device(self) -> '_FakeHidDevice':
        """Make an unopened device, as hidapi does."""
        return _FakeHidDevice(self)


class _FakeHidDevice:
    """An unopened fake hidapi device, bound to its board by open_path()."""

    def __init__(self, hid: _FakeHid):
        """Remember the fake bus."""
        self.hid = hid
        self.handle: Any = None

    def open_path(self, path: bytes) -> None:
        """Open a board by its fake path, the first handle or another application's."""
        if not path.startswith(b'board-'):
            raise OSError(f"cannot open {path!r}")
        board = self.hid.boards[int(path[6:])]
        if board.departed:
            raise OSError("open failed")
        self.handle = _SecondHandle(board) if board.opened else board
        board.opened = True

    def set_nonblocking(self, nonblocking: bool) -> None:
        """Accept the non-blocking mode HostLightingDevice asks for."""

    def write(self, data: bytes) -> int:
        """Write one report to the board."""
        written: int = self.handle.write(data)
        return written

    def read(self, size: int, timeout_ms: int = 0) -> list[int]:
        """Read one report from the board."""
        report: list[int] = self.handle.read(size, timeout_ms)
        return report

    def close(self) -> None:
        """Close the handle."""
        self.handle.close()


def attach(monkeypatch: Any, *boards: FakeBoard, other_majors: tuple[int, ...] = ()) -> None:
    """Put fake boards on a fake bus, so find_devices(), open_device(), find_board() and the rest find them.

    Each board needs its own board_id. The bus lists a board while it is plugged in.

    :param monkeypatch: pytest's monkeypatch fixture, which undoes this after the test
    :param boards: the fake boards on the bus
    :param other_majors: the usages of interfaces on the usage page that speak another protocol major
    """
    hid = _FakeHid(boards, tuple(other_majors))
    monkeypatch.setattr(hl, '_import_hid', lambda: hid)
