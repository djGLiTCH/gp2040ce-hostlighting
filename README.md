<!--
gp2040ce-hostlighting (GP2040-CE Host Lighting library and tools)
Filename: README.md
Folder: (repository root)
https://github.com/djGLiTCH/gp2040ce-hostlighting
SPDX-FileCopyrightText: (C) 2026 Jacob Simpson (DJ GLiTCH)
SPDX-License-Identifier: GPL-3.0-or-later
See LICENSES/GPL-3.0-or-later.txt at the repository root.
-->

<p align="center">
  <img src="https://raw.githubusercontent.com/djGLiTCH/gp2040ce-hostlighting/main/packaging/icons/hlp.svg" alt="The hlp icon: a leverless controller's buttons" width="128">
</p>

<h1 align="center">GP2040-CE - Host Lighting Library</h1>

<p align="center">
  A Python library and tools for the GP2040-CE Host Lighting add-on. Host
  software uses them to drive a board's RGB LEDs and reactive LEDs live over a
  vendor HID interface.
</p>

<p align="center">
  <a href="https://pypi.org/project/gp2040ce-hostlighting/"><img src="https://img.shields.io/pypi/v/gp2040ce-hostlighting" alt="PyPI version"></a>
  <a href="https://github.com/djGLiTCH/gp2040ce-hostlighting/blob/main/LICENSE"><img src="https://img.shields.io/badge/licence-GPL--3.0--or--later-blue" alt="Licence: GPL-3.0-or-later"></a>
  <a href="https://www.python.org/downloads/"><img src="https://img.shields.io/badge/python-3.14%2B-blue" alt="Python 3.14 or later"></a>
  <a href="https://github.com/OpenStickCommunity/GP2040-CE/releases"><img src="https://img.shields.io/badge/GP2040--CE-v0.8.0%2B-blue" alt="GP2040-CE v0.8.0 or later"></a>
</p>

The library implements the full Host Lighting Protocol, which the Host Lighting
add-on carries over its own interface. The Lighting Report add-on is a
separate, simpler interface for lighting software that drives standard HID
output values. It needs neither this library nor the protocol, and the library
does not drive it.

## Installation

```
pip install gp2040ce-hostlighting
```

The package is on [PyPI](https://pypi.org/project/gp2040ce-hostlighting/).
From 1.0.1, the repository's workflows upload each release there with trusted
publishing, so PyPI shows where each file was built.

It needs Python 3.14 or later. hidapi has no wheels for Python 3.15 yet, so on
3.15 pip builds it from source. That needs a C compiler, and on Linux the
development packages that hidapi's README lists.

From a clone, `pip install -e .[dev]` installs the commands and the development
tools.

The hlp app needs no Python. Each release on the repository's
[Releases page](https://github.com/djGLiTCH/gp2040ce-hostlighting/releases) has
it for Windows (x64), macOS (x64 and ARM64) and Linux (x64 and ARM64). The
Release workflow (`.github/workflows/`) builds it.

## The hlp app

The hlp app is `hlp` built as a single executable that needs no Python
installed, for Windows, macOS and Linux. Opened from a file manager, it shows
its menu. In a terminal, it works as `hlp` does.

The app holds this package's licence and the notices of the libraries it
bundles. `hlp --licences` (or `--licenses`), or `l` in the menu, prints them,
and each build also writes them beside the app as `THIRD-PARTY-NOTICES.txt`. On
Linux, the libraries the app bundles besides Python and hidapi come from
Ubuntu's packages. Each release also carries the source of those with a
GPL-family licence named in their copyright file, as
`hlp-linux-*-sources.tar.gz`.

To build it from a clone, with Python 3.14 or later and git, run the script for
the platform in the repository's root. On Linux, the build compiles hidapi
against the system's libudev and libusb. That needs a C compiler, binutils and
the development packages of both (on Debian and Ubuntu:
`build-essential libudev-dev libusb-1.0-0-dev`).

```
powershell -ExecutionPolicy Bypass -File scripts\build-app.ps1
sh scripts/build-app.sh
```

Each makes a virtual environment in `build/app-venv`, installs the versions in
`packaging/requirements.txt` and runs PyInstaller on `packaging/hlp.spec`.
PyInstaller builds for the platform and processor it runs on.

* Windows: `dist\hlp.exe`, with the icon, and the author, copyright and version
  in its Properties. It is not signed, so SmartScreen may warn on the first run.
  Windows 11 on ARM runs it through its x64 emulation.
* macOS: `dist/hlp`, and `dist/hlp.app`, signed ad hoc, which carries the icon
  and opens `hlp` in Terminal. A downloaded copy is not notarised, so macOS
  blocks its first run. Open it once, then choose Open Anyway in System
  Settings, Privacy & Security. `xattr -dr com.apple.quarantine hlp.app` in
  Terminal does the same.
* Linux: `dist/hlp`, with `hlp.desktop` and `hlp.png` beside it. To install
  them for the logged-in user (the udev rule below gives access to the board):

```
install -D -m 755 dist/hlp ~/.local/bin/hlp
install -D -m 644 dist/hlp.png ~/.local/share/icons/hicolor/256x256/apps/hlp.png
mkdir -p ~/.local/share/applications
sed "s|^Exec=hlp$|Exec=$HOME/.local/bin/hlp|" dist/hlp.desktop > ~/.local/share/applications/hlp.desktop
```

`scripts/make_icons.py` draws the icon files again. It needs Pillow.

## Layout

Each folder's README says what the folder is for and what each file in it does.

| Folder | Holds |
|---|---|
| [`gp2040ce_hostlighting/`](https://github.com/djGLiTCH/gp2040ce-hostlighting/tree/main/gp2040ce_hostlighting/) | The library: the protocol, the claim, frames, the session and the test boards |
| [`gp2040ce_hostlighting/tools/`](https://github.com/djGLiTCH/gp2040ce-hostlighting/tree/main/gp2040ce_hostlighting/tools/) | The `hlp` command and the `hlp-*` commands |
| [`docs/`](https://github.com/djGLiTCH/gp2040ce-hostlighting/tree/main/docs/) | The Host Lighting specification |
| [`tests/`](https://github.com/djGLiTCH/gp2040ce-hostlighting/tree/main/tests/) | The tests, run with pytest |
| [`tests/vectors/`](https://github.com/djGLiTCH/gp2040ce-hostlighting/tree/main/tests/vectors/) | Exact request and reply reports from `ModelBoard`, for hosts with a board model of their own |
| [`scripts/`](https://github.com/djGLiTCH/gp2040ce-hostlighting/tree/main/scripts/) | Scripts that build the hlp app, draw its icons, and write or replay the test vectors |
| [`packaging/`](https://github.com/djGLiTCH/gp2040ce-hostlighting/tree/main/packaging/) | What the hlp app is built from: the PyInstaller spec, the pinned build requirements, the third-party notices, the icons and the macOS and Linux files |
| [`.github/workflows/`](https://github.com/djGLiTCH/gp2040ce-hostlighting/tree/main/.github/workflows/) | The Release workflow, which builds the app on each platform and drafts each release, and the Publish workflow, which uploads each published release to PyPI |
| `.github/ISSUE_TEMPLATE/` | The issue forms: bug report, enhancement request and documentation |
| `LICENSES/` | The licence text, `GPL-3.0-or-later.txt`, where REUSE keeps it |
These files are at the root:

* `LICENSE` is the licence text.
* `pyproject.toml` describes the package, its commands and the settings of its
  checks.
* `REUSE.toml` gives the licence of the files that cannot carry a header.
* `.gitattributes` keeps LF line endings in the shell scripts.
* `.gitignore` leaves build output out of git.
* `.git_archival.txt` gives setuptools-scm the version in a GitHub source
  archive.

## Specification

`docs/host-lighting.md` is the Host Lighting Protocol 1.0 specification, the
document the Host Lighting add-on adds to GP2040-CE as `docs/host-lighting.md`.

## Firmware

The library supports only the
[official GP2040-CE stable release](https://github.com/OpenStickCommunity/GP2040-CE/releases/latest),
v0.8.0 or newer. The Host Lighting add-on is off by default, and you turn it on
in the web configurator. Use the latest release of the library with it.

The Lighting Report add-on needs v0.8.1 or newer to set the reactive LEDs. The
library does not use that add-on, so it can already set them on v0.8.0.

The [HLP v1.0 builds](https://github.com/djGLiTCH/GP2040-CE/releases/tag/HLP_v1.0)
were only for use until v0.8.0 was released. Update a board that has one to the
official GP2040-CE stable release.

The library does not open a board with another major version of the protocol.
When it finds only such boards, `open_device()` says to update the board's
firmware or the library.

## Host implementations

Examples of hosts that speak the protocol:

* [hlp-spice2x](https://github.com/djGLiTCH/hlp-spice2x) shows the cabinet
  lighting of games running under spice2x on a GP2040-CE controller's buttons.
  It is built on this library.
* [MESH](https://github.com/djGLiTCH/MESH) (Modern Emulator State Hub, not
  public yet) is a cross-platform desktop app that drives controller lighting
  from emulator game state. It implements the protocol itself, with this library
  as the reference for host behaviour, and replays `tests/vectors/` against its
  own board model.

## The library

`gp2040ce_hostlighting.protocol` speaks Host Lighting Protocol 1.0 to a board.
It needs only the `hidapi` package. The library never prints, exits or sets up
logging. Each module logs to its own logger. Each protocol or device failure
raises a subclass of `HostLightingError`, and an invalid argument raises
`ValueError`. A device, and everything built on it, belongs to one thread. Each
call that sends an answered request blocks for its round trip, and for about
200 ms while the board writes its settings flash. The package carries type
hints (`py.typed`) and passes mypy's strict mode.

A host drives the lights in these steps:

1. Open a board with `open_device()`. With several boards connected, pass a hex
   prefix of the board ID. When it finds no board to open, it raises
   `HostLightingBoardSelectionError`. Its `boards` and `matched` name the
   boards it found and `interfaces` counts the interfaces found, answering or
   not. `find_board()` opens one board by its whole ID and returns `None` when
   it is not connected. `find_board()` and `Session.reconnect()` raise
   `HostLightingIncompatibleError` for a board with an unsupported protocol
   version. `list_boards()` leaves such a board out, and adds the reason to the
   dict passed as `refused`. None of these finds a board with another major
   version, as it has another HID usage. `find_other_majors()` gives the major
   version of each one connected, so a host can ask for an update.
2. Read what the board reports with `hello()`, `read_identity()`,
   `read_record()` and `read_table()`. The two reads give a `PageRead` of the
   records and the state token. Each record carries its `ordinal`, its position
   in the page, and one attribute per field group, named after the
   specification's, such as `light.owner.pin`. Reading a group the reply did
   not return raises `HostLightingGroupNotReadError`, and `record.has(group)`
   says whether it was returned. A page reply at a record stride this
   library's layout cannot have raises `HostLightingIncompatibleError`, naming
   the page. A type checker knows each page's record type, such as
   `LightRecord` for `read_table(PAGE_LIGHTS)`. A host without a `Session`
   checks the HELLO reply with `require_capabilities()`.
3. Take the claim with `LightsClaim(device, name, settings).take()`, where the
   name is up to 16 bytes. `take()` claims, then sends the CONFIGURE settings,
   and drops the events received by then, which are older than the claim. While
   another application holds the claim, or takes it over before the settings
   are applied, it raises `HostLightingClaimedError`. With `force=True` it
   takes the claim over, and with `wait=True` it waits for it.
4. Stage pixels with `stage_run()` or `stage_entries()`, and publish them with
   `commit=True`, only while `claim.state` is `HELD`. Pass a status 4
   `HostLightingRejectedError` from staging to `claim.refused()` before staging
   again. After a refusal that shows another holder, the device sends no
   generation, so a frame would land in that application's claim.
5. Call the claim's `maintain()` often. It renews the claim when a renewal is
   due and returns a `ClaimChange`. When the change's `restage` is true, the
   claim started again with nothing staged, so stage the whole frame again.
   `keep(seconds, restage)` maintains the claim for a while, sleeping between
   renewals, and calls `restage` when a renewal took the claim again.
6. Give the claim up with `give_up()`, which a `with` block does, then close
   the device.

The example lights every LED red for 3 s:

```python
from gp2040ce_hostlighting.claim import LightsClaim
from gp2040ce_hostlighting.protocol import (
    ADDRESSING_LED_RUN, PAGE_SUMMARY, open_device)

with open_device() as device:
    leds = device.read_record(PAGE_SUMMARY).records[0].summary.led_extent
    with LightsClaim(device, 'my-host').take() as claim:
        red = [(255, 0, 0)] * leds
        device.stage_run(ADDRESSING_LED_RUN, 0, red, commit=True)
        claim.keep(3)
```

`LightsClaim` logs each change at INFO. Once another application takes the
lights over, `maintain()` returns a change of kind `LOST` and `keep()` returns
`False`. The claim then waits, and each renewal asks for it until the board is
unclaimed. With `wait_when_taken_over=False` the claim ends there, and the
lights belong to the new holder. `observe()` applies the holders that
`STATE_CHANGED` events show, and `refused()` applies a status 4 refusal to the
claim.

A streaming host builds each frame as a `Frame` of entries and runs, staged in
the order they were added, and sends it with `publish_frame()`. Every report
but the last goes with `NO_REPLY`. The last goes with `COMMIT_AFTER`. It alone
is answered, and it is sent once more when its answer does not come. The
`FrameResult` says whether the frame was acknowledged, and is true when it was.
When it was not, a host sends `HELLO` before taking the board as lost, and
passes a status 4 reply to `claim.refused()`, as `Session.show()` does.

With `reactive_leds=True`, `Frame.entries()` and `stage_entries()` stage
action entries by reactive LED action too, so each action's reactive LEDs show
its colour. `unstage_entries()` takes the same flag. The board's `HELLO` reply
must list that addressing mode.

To set a reactive LED's level, a host sends it in every channel of an RGB
colour, such as `(128, 128, 128)`. RGB565 cannot carry every level. In
whole-frame takeover, the default, a frame that stages only reactive LEDs turns
the lights off. In overlay takeover it leaves them as they are. A host sets
overlay takeover with `claim.configure(Settings(takeover=TAKEOVER_OVERLAY))`.

`subtractive_white()` can lower the highest channel, which is a reactive LED's
level. A host that converts its colours leaves `reactive_leds` off. It stages
the reactive LEDs by `ADDRESSING_REACTIVE_LED_ACTION`, with the colours from
before the conversion.

The board refuses an LED run that reaches past the Summary's `led_limit`, and
in a report sent with `NO_REPLY` the refusal is silent. `publish_frame()` with
`led_limit=`, and `Session.show()` always, raise `ValueError` for such a run
before anything is sent. `Frame.check_led_limit()` makes the same check.

A `ConfigurationCache` keeps the configuration pages. Its `refresh()` reads the
Summary, then each page with a moved change counter, under the Summary's state
token, and returns the pages it read again. Its `moved` names every page with a
moved counter, kept or not. A host calls it after each change of the state
token, and calls `clear()` after a reconnect. `lights_reached()` gives the
lights a `STAGE` entry reaches, as the board resolves it by ordinal, pin,
action or kind. It leaves out a light with no LED below the addressable limit.
`reactive_leds_reached()` gives the reactive LEDs an entry reaches, by page 14
ordinal or action. `controls_with()` gives the controls with a key or an
action. `keyboard_code()` gives the code that the Keyboard input mode and the
keyboard interface send for an action's button, from page 11. `sends_key()`
says whether the keyboard interface sends that code in place of the button's
controller input. Up to Right on a GPIO pin or Hall-effect trigger send their
codes only in the digital D-pad mode (page 1). In the analog D-pad modes the
keyboard interface sends no direction, and `sends_key()` gives False for Up to
Right. The Summary's `brightness_scale()` gives the scale the board applies at
a brightness step, and `stream_rate()` the render rate, past which frames are
not shown.

A `Session` runs the specification's whole host flow on these parts. `start()`,
or a `with` block, checks the board's capabilities, reads the configuration,
takes the claim, sends the settings and subscribes to `STATE_CHANGED`. `poll()`
renews the claim, applies the events, reads changed pages again and returns a
`SessionUpdate`. Its `restage` says when to stage the whole frame again, and
its `changed` names the page 1 fields that changed since the last update.
`show()` publishes a frame, the first after each start clearing first.
`configure()` changes the settings, `reconnect()` finds the board again after
it leaves the bus, and `close()` gives the claim up. Before `start()`, `poll()`
and `show()` raise `HostLightingError`. A failed start in a `with` block closes
the device. Its cache keeps the pages and groups that `pages` and `masks` name,
by default all of them. With the name `None`, a `Session` runs the flow of a
host that does not claim. It sends its settings only while the board is
unclaimed. It sends the defaults only in place of its own, while page 1 shows
them and no other since. Its `close()` puts the defaults back in place of its
own settings likewise, and once it has sent a frame, sends `RELEASE` and
`SET_BRIGHTNESS` 0xFF.

The example shows the case lights blue for 3 s at 60 frames a second:

```python
import time

from gp2040ce_hostlighting.frames import Frame
from gp2040ce_hostlighting.protocol import (
    ADDRESSING_KIND, KIND_CASE, open_device)
from gp2040ce_hostlighting.session import Session

with Session(open_device(), 'my-host') as session:
    frame = Frame()
    frame.entries(ADDRESSING_KIND, [(KIND_CASE, (0, 0, 255))])
    start = time.monotonic()
    for index in range(180):
        session.poll()
        session.show(frame)
        time.sleep(max(0.0, start + (index + 1) / 60 - time.monotonic()))
```

The loop sleeps until each frame's time, so the time spent sending a frame does
not slow the rate.

A device belongs to one thread and every call on it blocks. A `SessionRunner`
gives a session a thread that owns its device, for a GUI or any program that
must not block. `show()` posts the latest frame and `configure()` new settings
from any thread. The runner shows the frame posted last, and shows it again
whenever an update asks for a restage. It finds the board again by its board ID
after the board leaves the bus. A board that comes back with an unsupported
protocol version ends the runner, so a host starts a new one once the firmware
is updated. A `SessionGroup` does that itself.

Each update that carries anything goes to `on_update`, called on the runner's
thread, and to the `updates` queue. `AsyncSession` puts a runner behind
awaitables for an `asyncio` program, with `await update()` or `async for`. The
`async for` loop ends when the runner is closed, and raises the error that
ended it. A runner keeps the frame posted, so a host posts a new `Frame` for
each change, and closes each runner before it exits. A frame past the board's
LED limit when the runner shows it is dropped with a warning. A frame held for
a board that comes back with a lower limit is one example.

`BoardWatcher` reports boards arriving and leaving by board ID, opening only an
interface it has not seen. `SessionGroup` keeps a runner for each board on the
bus, built by a function the host gives. A board that fails to start a session
is tried again after `retry_seconds`, the wait doubling to `retry_max_seconds`,
with one warning until a start succeeds.

`lights_by_cell()` maps each cell of the LED layout grid to its lights. A
`Canvas` of the grid's size, `Canvas.for_summary(summary)`, holds a colour per
cell, and its `frame()` colours each light with its cell's colour.

`jsonable()` in `records.py` turns any record, field group or HELLO into values
`json.dumps()` takes. The logger `gp2040ce_hostlighting.trace` logs each report
written (`>`) and read (`<`) in hex at DEBUG. The `-d` option of the commands
shows it. `hlp-caps --json` and `hlp-conformance --json` print JSON on stdout.

A host can also send with `send()` and wait with `wait_reply()`. It reads the
reports already received with `drain()` before each send, and takes the events
received with `take_events()`. It builds the error for a refused reply with
`HostLightingDevice.rejected()`. The error's `holder` is the holder as
`claim()` returns it. A device keeps up to `EVENTS_KEPT` events until they are
taken, the oldest dropped first.

### What a session recovers from

A `Session` keeps to the claim rules through these failures:

* Another application takes the claim, shared or exclusive, at any point,
  `start()` included. A host that claims waits, or with
  `wait_when_taken_over=False` stops, and sends no frame and no `CONFIGURE`
  into that application's claim. One that does not claim stops at its next
  page 1 read or event.
* A request or its reply is lost. The call raises `HostLightingTimeoutError`,
  and `poll()` raises `HostLightingUnansweredError` after three in a row. A
  frame without an acknowledgement is sent once more, then `HELLO` follows. A
  `CLAIM` without a reply may have taken the claim, so `take()` and `close()`
  give it up. A claim renews at once and sends the settings when its
  `CONFIGURE`, or the renewal before a `configure()` change, goes unanswered. A
  host that does not claim reads page 1 before each `CONFIGURE`. It counts one
  without a reply as applied once page 1 shows its settings, or another host's
  sent since. It sends the request again while page 1 still shows what it
  showed before. When the read before it goes unanswered, settings other than
  the defaults replace the settings page 1 showed in two cases only. These are
  a change of holder, and the resend of an earlier `CONFIGURE` that did not
  land. A caller that needs them now should call `configure()` again.
* An event is lost. Every session reads page 1 at least every second, or a
  third of the timeout when that is shorter, with events or without. It also
  reads page 1 at the next `poll()` after a read goes unanswered. These reads
  show a change of holder or of the state token.
* The board leaves the bus. `reconnect()` finds it again by its board ID,
  starts again under the same token, and clears before its first frame.

Some things it cannot rule out. A host that does not claim can make neither
`CONFIGURE` nor a frame conditional. A claim taken since its last page 1 read
or event receives them until its next answered read or event. Two hosts that do
not claim cannot tell settings of the same values apart. The first to close, or
to go back to the defaults, can put the defaults over the other's settings. A
resend can go over the other's later settings when those equal what page 1
showed before. A host that needs known settings claims. The claim generation
has seven values, so a claim that changes holder seven times between two looks
seems unchanged. If a board's USB session restarts without leaving the bus, it
is noticed only when a request fails. `close()` does not retry a request it
loses, so the keepalive timeout or the next change of holder restores what it
would have. A keepalive timeout shorter than the 0.5 s a request waits for its
reply lets the claim lapse whenever a reply is lost.

### Enum names

The pages carry GP2040-CE's enum values verbatim, such as an action or a light
type. `read_enum_names()` in `gp2040ce_hostlighting.enums` reads their names
from GP2040-CE's `enums.proto`, given as the file or its directory, so a host
can show `BUTTON_PRESS_UP` beside action 1. The board gives the names of every
enum value its pages carry on page 3: actions, light kinds, authentication
methods, device types, D-pad modes, button layouts and their orientation, and
animation effects. `HostLightingDevice.read_names()` reads them in the same
shape, so a host needs no `.proto` file for those. Page 3 is fixed for the
firmware and outside the state token, so `read_names()` reads it without one. A
host can keep the names by firmware version. The commands read page 3 only with
`--names`, when `-P` names nothing. The library keeps no list of its own.

### Testing a host

`gp2040ce_hostlighting.testing` fakes a board, so a host's tests run without
one. `fake_device(FakeBoard())` returns a `HostLightingDevice` connected to a
board that answers and checks each request as the firmware does. `ModelBoard`
also follows the protocol's timing, the claim's refusals, events and the change
counters, on a clock the test controls with `sleep()` and `time()`. The record
builders set what a fake board reports, for example
`board.lights = [light_record(0, pin=2)]`. A fake board can also be unplugged
and plugged back, reconfigured or taken over by another application. Its
animations can go idle. `frames` keeps every frame it published.
`attach(monkeypatch, *boards)` puts fake boards on a fake bus, so
`open_device()`, `find_board()` and the rest find them. pytest's `monkeypatch`
fixture takes them off after the test.

A fake board can also answer as a real board did. `hlp capture board.json`
saves a connected board's `HELLO`, page 0's strings and pages as JSON (see
`hlp-capture`). `FakeBoard.from_capture('board.json')` then sets up a fake
board that answers as that board did. `ModelBoard.from_capture()` does the same
with a state token of its own. `capture_board()` makes a capture from an open
`HostLightingDevice`. Every profile of the fake board has the keyboard codes of
the profile active at the capture.

The library ships `HAUTE42_COSMOX_M_ULTRA_GEN2`, a capture of a Haute42 COSMOX
M Ultra Gen 2. Its Reactive LED add-on is set up for testing, with a reactive
LED on GP15 for B1 and one on GP22 for B2. The board has no LEDs wired to
either pin. The example lights both, staged by their actions:

```python
from gp2040ce_hostlighting.protocol import ADDRESSING_ACTION
from gp2040ce_hostlighting.testing import (
    HAUTE42_COSMOX_M_ULTRA_GEN2, FakeBoard, fake_device)

board = FakeBoard.from_capture(HAUTE42_COSMOX_M_ULTRA_GEN2)
device = fake_device(board)
device.stage_entries(ADDRESSING_ACTION, [(5, (255, 0, 0)), (6, (0, 0, 255))],
                     commit=True, reactive_leds=True)
assert board.level_frames[-1] == {0: 255, 1: 255}
```

A fake board's `HELLO` comes from its attributes: `magic`, `version`,
`request_flags`, `commands`, `pages`, `addressing_modes`, `pixel_formats` and
`events`. By default, they are what the firmware lists with
`Allow Host Lighting apps to change the keyboard mapping` on. A command or page
left out answers as one the firmware lacks. A fake without
`CMD_SET_KEYBOARD_MAPPING` in `commands` therefore answers as the firmware does
by default. `drop` discards the commands it names, neither run nor answered,
and `reject` answers each it names with a status and runs nothing. Both take a
command or a (command, `[3]`) pair and can change mid-test. Each of `hooks` is
called with the board and the request before every request. Setting `summary`
to `None` derives the Summary from the pages.

A host that keeps a board model of its own can test it against
`tests/vectors/vectors.json`. The file has exact requests, and every report
`ModelBoard` sent after each. Its README gives the format, the codes a replay
acts on and the bytes a board's own state changes.
`scripts/test_vectors.py --board ID` replays them on a board.

### Conformance checks

`gp2040ce_hostlighting.conformance` holds the checks `hlp-conformance` runs.
`run_checks()` runs them under a `LightsClaim` and yields each `CheckResult` as
it is made, and `Checks` collects and counts them. `measure_round_trips()`,
`measure_paced_frames()` and `measure_unthrottled_frames()` take the
measurements `hlp-bench` prints.

## The hlp-* commands

The `hlp-*` tools talk to a board running the GP2040-CE Host Lighting add-on.
The add-on has a vendor HID interface, which host software uses to drive the
board's RGB LEDs and reactive LEDs. The tools speak Host Lighting Protocol 1.0.
`hlp` runs each one as a subcommand, so `hlp ping` runs `hlp-ping`.
`hlp --help` lists them. With no arguments at a console, as when opened from a
file manager, `hlp` offers a menu. It picks the board, then takes a command by
number, by name or as a whole command line. It prints the command line and runs
it on that board, and goes on until `q`. A command that needs arguments shows
its usage and an example first, and the menu asks before `input-mode` and
`reboot`, which restart the board. In the menu, `m` lists the commands again,
`b` picks another board, `r` looks for boards again and `l` prints the
licences.

* They require the `hidapi` package and a board with the add-on enabled
  (Configuration -> Add-Ons Configuration -> Host Lighting in the web
  configurator).
* If more than one board is connected, select one with
  `--board-id <hex prefix of its board ID>`.
* Actions, light kinds and colour formats are GP2040-CE's own enum values.
  Given GP2040-CE's `.proto` files (`-P`), the tools also print their names.
* `hlp --licences` (or `--licenses`), or `l` in the menu, prints the licence
  and the notices of the libraries the hlp app bundles.
* `hlp --version` prints the library's and Python's versions and the
  copyright.

On Linux, the library uses hidapi's hidraw backend, which several applications
can share. A board's hidraw node is open only to root until a udev rule grants
access. The rule below lets the logged-in user reach the lighting interface in
each mode that carries it, at the mode's USB ID. A USB ID override in the web
configurator changes that ID. The rule matches only HID interfaces with two
endpoints. Those with one stay closed: the keyboard interface, and the
controller interface in the Keyboard and Generic HID modes. It also opens two
other interfaces with two endpoints: the controller interface in SInput mode,
and the Lighting Report add-on's interface, for lighting software that drives
it. The library itself uses neither. hidapi finds the lighting interface
without opening each node. A host that opens every node at these IDs to read
its report descriptor is refused the closed ones. It should pass over a refused
node on an interface without two endpoints (`bNumEndpoints` in sysfs), and not
report missing permission. Put the rule in
`/etc/udev/rules.d/70-gp2040ce-host-lighting.rules`, run
`sudo udevadm control --reload-rules` and replug the board.

```
# XInput, Keyboard, Generic HID and SInput with Host Lighting
KERNEL=="hidraw*", SUBSYSTEMS=="usb", IMPORT{builtin}="usb_id"
KERNEL=="hidraw*", ENV{ID_VENDOR_ID}=="24c6", ENV{ID_MODEL_ID}=="5bad", ATTRS{bNumEndpoints}=="02", TAG+="uaccess"
KERNEL=="hidraw*", ENV{ID_VENDOR_ID}=="cafe", ENV{ID_MODEL_ID}=="0001", ATTRS{bNumEndpoints}=="02", TAG+="uaccess"
KERNEL=="hidraw*", ENV{ID_VENDOR_ID}=="10c4", ENV{ID_MODEL_ID}=="82c0", ATTRS{bNumEndpoints}=="02", TAG+="uaccess"
KERNEL=="hidraw*", ENV{ID_VENDOR_ID}=="2e8a", ENV{ID_MODEL_ID}=="10c6", ATTRS{bNumEndpoints}=="02", TAG+="uaccess"
```

* `hlp-ping` says HELLO, checks the magic and protocol version, and times the
  command round trip.
* `hlp-caps` decodes everything the board reports about itself: the HELLO
  capabilities, identity, state, input modes, boot holds, summary, input
  profiles, controls, keyboard mapping, lights, on-board animations and reactive
  LEDs. The state includes the D-pad mode, the application holding the claim
  and the claim generation. Each input mode is listed with whether
  `SET_INPUT_MODE` accepts it, its lighting interface, category, USB host
  peripheral use, authentication methods and device types. The summary
  includes the USB host peripheral, the display's button layouts and each
  configuration page's change counter.
  Controls are listed lit or not. Each light is listed with its LEDs, kind,
  owner and grid cell, each animation with its speeds, and each reactive LED
  with its pin, action and modes.
  `--page NAME|NUMBER`, repeated as needed, prints only those pages: identity,
  state, input-modes, names, boot-holds, summary, profiles, controls, keyboard,
  lights, animations or reactive-leds, or their numbers. `--names` reads page 3
  for the enum names when `-P` names none, and `--json` prints the same as JSON.
  Input modes are named from page 2 when `-P` names none.
* `hlp-capture FILE` saves the board's `HELLO`, page 0's strings and pages as
  JSON, which `FakeBoard.from_capture()` answers with (see Testing a host). It
  sends only `HELLO` and `GET_PAGE`, so the board and its settings stay as they
  are.
* `hlp-fill` fills the LEDs with a colour
  (`--scope all|buttons|turbo|case|players`) as a quick visual test, then
  restores the board's own animations. `--seconds` sets how long it holds
  (default: 3).
* `hlp-set-light` colours lights by their light ordinal, or with
  `--by pin|action|kind` by what they belong to, then restores the board's own
  animations. `--by reactive-led|reactive-led-action` lights reactive LEDs at
  the colour's brightest channel. It names the addresses skipped, which have no
  light or none below the LED limit, or no reactive LED. An eight-digit colour
  (`RRGGBBWW`) sends RGBW pixels. A negative address needs no `--`
  (`--by action -10:FF0000`). `--seconds` sets how long the colours hold
  (default: 3).
* `hlp-stream` streams whole frames as a worked example: red, green and blue
  fills, then a rainbow at 60 fps. Each frame is sent as LED runs with
  `NO_REPLY`, and with `COMMIT_AFTER` on the last report, which alone is
  answered. `--leds` sets the frame size (default: the LED extent), and
  `--seconds` how long the rainbow runs (default: 5). `--timeout-test` then
  goes silent and times how long the board keeps the frame, which is the
  keepalive timeout.
* `hlp-show` runs a light show at 60 fps as a visual test, from the lights on
  page 12. A rainbow chase runs across the buttons, left to right, and a
  rainbow wave along the case lights. The player and turbo lights pulse cyan.
  `--seconds` sets how long (default: 15). A board that reports no lights shows
  a rainbow along its LEDs.
* `hlp-buttons` has three phases. First it gives every lit control its own hue,
  staged by action. Then it gives every light its own hue, with one light run.
  Last it shows the buttons the board lights among B1-B4, L1, R1, L2 and R2 in
  white over the running animations, with an overlay takeover. `--seconds` sets
  how long each phase holds (default: 5). `--names` reads the actions of the
  buttons from page 3 when `-P` names none.
* `hlp-settings` shows the input profile, animation, animation speeds,
  brightness and the active profile's keyboard codes, with the values each
  accepts. It shows the D-pad mode that the codes of Up to Right depend on, and
  marks the buttons the keyboard interface sends as keys. It changes them
  (`--profile`, `--animation N|off`, `--speed ORDINAL --idle/--pressed/--case`,
  `--brightness`, `--keyboard-code ORDINAL=CODE`, repeated as needed,
  consecutive ordinals sent in one request). `--keyboard-code` needs the
  board's `Allow Host Lighting apps to change the keyboard mapping` setting,
  off by default, and the codes show as read-only without it. `--profile`
  switches the live button mapping. Each differing value is written to the
  board's settings flash. A profile or keyboard code is written at once, and
  the others about a second later. Use it for a user's choice and not as an
  effect. `--brightness N --unsaved` shows step N unsaved for `--seconds`
  (default 5) and writes nothing. The command holds the claim meanwhile, so
  `--force` and `--exclusive` apply. The board shows the saved step again when
  the command ends, Ctrl-C and a killed command included. `--names` reads the
  enum names from page 3 when `-P` names none.
* `hlp-watch` subscribes to the board's `STATE_CHANGED` event and prints what
  each one changes: input mode, profile, player, animation, the brightness step
  shown and the saved one, the D-pad mode, takeover, the application holding
  the claim, whether its claim is exclusive, the claim generation, the
  `CONFIGURE` settings and the state token. The subscription is shared. Every
  application with the interface open receives the event until the board's USB
  session ends. `--seconds` stops it after that long (default: until Ctrl-C).
* `hlp-input-mode` sets the board's input mode and reboots into it. It accepts
  the modes page 2 marks as accepted. For a mode without the lighting
  interface, it first prints page 4's boot holds that start a mode with it or
  the web configurator. It then switches only with `--force`, because these
  tools cannot switch the board back. `--names` names the buttons of the holds
  from page 3 when `-P` names none.
* `hlp-reboot gamepad|webconfig|bootsel` reboots the board into its saved input
  mode, the web configurator or the BOOTSEL bootloader for flashing. The saved
  input mode can differ from the one the board runs when a boot hotkey chose
  that one.
* `hlp-conformance` checks a board against the protocol and prints each rule it
  checks. It covers the HELLO capabilities, framing, every page and field mask,
  and the cross-references between pages. It covers takeover, keepalive and
  claim-lease timing, the claim generation and the `CONFIGURE` defaults at each
  change of holder, shared and exclusive claims, unsaved brightness, staging,
  events and board-feature argument checks. It checks whether a second handle
  on the board receives every reply, which is the operating system's part of
  sharing a board. It then measures round trip and throughput. It holds the
  claim while it runs and renews it without keeping a takeover alive, so run it
  with no other lighting application. `--settings` also changes and restores a
  keyboard code (when the board's settings allow it), brightness, animation and
  a speed. This writes the settings flash. It checks the change counters too.
  `--quick` shortens the timing runs. `--json` prints the results as JSON when
  the run ends, the other lines going to stderr.
* `hlp-bench` measures round trip (median and p95) and frame rates: whole
  frames paced at 60 fps, then back to back with every report answered and
  pipelined. `--leds` sets the frame size (default: the LED extent).
  `--quick` takes fewer samples: 100 round trips, 60 frames and 1 s runs.

The tools that drive the LEDs (`hlp-fill`, `hlp-set-light`, `hlp-stream`,
`hlp-show`, `hlp-buttons`, `hlp-bench`, `hlp-conformance`) claim the board while
they do.

* They give the claim up afterwards, Ctrl-C included, which restores the
  on-board animations and the `CONFIGURE` defaults.
* Their requests carry the claim generation. Once another application takes
  over a tool's claim, the tool is refused at once and cannot stage into that
  application's frame. `hlp-fill` and `hlp-set-light` then end their hold at
  the next renewal and name the new holder.
* A tool's claim can lapse, on a stalled PC for example. The tool takes it
  again at its next renewal, and sends its `CONFIGURE` settings again.
* While another application holds the claim, MESH for example, they leave the
  lights alone unless `--force` takes them over.
* Their claim is shared unless `--exclusive` makes it exclusive. Until the
  lights are handed back, the board then refuses changes from applications that
  do not hold the claim. An `hlp-settings` run alongside is refused with
  `CLAIMED`, naming the holder. Reads, `CLAIM` and `SUBSCRIBE` still work.
* They print `claim taken`, or `claim taken (exclusive)`, once they hold the
  claim, and a line as each timed step starts, such as
  `show: 900 frames at 60 fps (46 lights)`.

Sample usage, from a board with
`Allow Host Lighting apps to change the keyboard mapping` on:

```
% hlp-ping
Haute42|COSMOX M Ultra Gen 2 (v0.8.0-...), board ID 433031323334352E
magic GPHL, protocol 1.0, reply queue limit 16
100 round trips in 200 ms (2.0 ms average)

% hlp-caps
...
page 8 (summary): LED extent 46, limit 100, render rate 40 Hz, colour format 0, no white channel
  brightness maximum 199, 10 steps; animation speed steps 10; grid 19x13
  1 profiles, 21 controls (16 lit, 5 unlit), 46 lights, 4 animations, 2 reactive LEDs
  button layouts 27 and 31, orientation 0
  changes counted on pages 8: 0, 9: 0, 10: 0, 11: 0, 12: 0, 13: 0, 14: 0, 15: 0
...
page 10 (controls): 21 (16 lit), token 0x01F983D6
  GP2 action 1 instance 1 of 2 LED 3 at (9,9), 1 light(s) from ordinal 3
  GP3 action 2 LED 1 at (6,4), 1 light(s) from ordinal 1
  ...
  GP14 action 32 unlit
  ...
  GP27 action 1 instance 2 of 2 LED 12 at (7,2), 1 light(s) from ordinal 12
page 11 (keyboard mapping): 32, token 0x01F983D6
   0 action 1: code 0x52
  ...
  17 action 16: code 0x3B
  18 action 41: no code
  ...
...

% hlp-settings
profile 1:
  * 1 enabled
animation 0 (an enabled ordinal, or off); speeds 0-10:
  * 0 enabled, idle 1, pressed 0, case 1, speeds 7/3/4
    1 enabled, idle 0, pressed 0, case 0, speeds 4/4/4
  ...
brightness step 4 of 0-10 (maximum 199)
D-pad mode 0 (Up to Right on a GPIO pin or Hall-effect trigger send their codes only in the digital D-pad mode)
keyboard codes, the active profile's (page 11 ordinal, its button's action, code, and whether it is sent as a key):
   0 action 1: code 0x52
  ...
   4 action 5: code 0xE1
  ...

% hlp-settings --keyboard-code 4=0x68
...
   4 action 5: code 0x68
...

% hlp-settings --brightness 2 --unsaved --exclusive
claim taken (exclusive)
brightness step 2 shown, unsaved, for 5.0 s
claim given up, on-board animations restored
...
brightness step 4 of 0-10 (maximum 199)
...

% hlp-watch --seconds 8
   0.000 takeover_live False, brightness_unsaved False, animations_idle False, input_mode 0, profile 1, ...
   0.958 holder_token 0x00000000 -> 0xAE7287C7, application_name  -> hlp-settings, exclusive False -> True, ...
   0.966 brightness_unsaved False -> True, brightness_step_shown 4 -> 2
   5.964 brightness_unsaved True -> False, brightness_step_shown 2 -> 4, holder_token 0xAE7287C7 -> 0x00000000, ...

% hlp-conformance --settings
HELLO:
  PASS  protocol major 1
  ...
Takeover and keepalive:
  ...
  PASS  the takeover ends at the timeout
        expiry seen after 306 ms (timeout 300)
...
RESULT: ALL PASS (238 passed, 0 failed)

% hlp-bench
claim taken
round trip: 300 HELLO requests
round trip: median 2.00 ms, p95 2.01 ms (300 of 300 answered)
60 fps: 300 frames (46 LEDs, 3 reports per frame)
60 fps: 300 of 300 frames acknowledged (46 LEDs, 3 reports per frame)
unthrottled, every report answered: frames back to back for 3.0 s
unthrottled, every report answered: 166 frames/s
unthrottled, pipelined: frames back to back for 3.0 s
unthrottled, pipelined: 249 frames/s
claim given up, on-board animations restored

% hlp-fill --scope case 0000FF
claim taken
filling case with #0000FF for 3.0 s
claim given up, on-board animations restored

% hlp-set-light --by action 1:FFFFFF00 17:00000080 99:FF0000
claim taken
2 applied, 1 skipped, holding for 3.0 s
skipped addresses (no light, or none below the LED limit): [99]
claim given up, on-board animations restored
```

The controls page shows that this board wires two buttons to action 1 (Up) and
two to action 17 (L3). `hlp-set-light --by action 1` lights both, and
`--by pin` or a light ordinal addresses one.

## Licence

GPL-3.0-or-later, (C) 2026 Jacob Simpson (DJ GLiTCH). Each file carries its
SPDX header, and `REUSE.toml` covers the files that cannot. The licence text is
the FSF's, in `LICENSE` and, where REUSE keeps it,
`LICENSES/GPL-3.0-or-later.txt`.
