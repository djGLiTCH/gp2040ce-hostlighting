# gp2040ce-hostlighting (GP2040-CE Host Lighting library and tools)
# Filename: test_capture.py
# Folder: tests
# https://github.com/djGLiTCH/gp2040ce-hostlighting
# SPDX-FileCopyrightText: (C) 2026 Jacob Simpson (DJ GLiTCH)
# SPDX-License-Identifier: GPL-3.0-or-later
# See LICENSES/GPL-3.0-or-later.txt at the repository root.

"""Test capture_board(), FakeBoard.from_capture() and hlp-capture."""
import json

import pytest

from gp2040ce_hostlighting import protocol as hl
from gp2040ce_hostlighting.testing import (HAUTE42_COSMOX_M_ULTRA_GEN2, FakeBoard, ModelBoard, capture_board,
                                           fake_device, reactive_led_record)
from gp2040ce_hostlighting.tools import commands as tools
from gp2040ce_hostlighting.tools import conformance


def _board():
    """Make a fake board with reactive LEDs, keyboard codes it sends and strings of its own."""
    board = FakeBoard()
    board.reactive_leds = [reactive_led_record(15, 5), reactive_led_record(22, 6, shared=True, down=2, up=3)]
    board.keyboard_mask = {1, 5}
    board.identity = ['Board', 'Config', 'rp2040', 'v1', '1', 'abc', 'Debug', 'file.uf2']
    board.token = 0x01F983D6
    return board


def test_a_board_from_a_capture_answers_as_the_board_did():
    """Test that a board loaded from a capture captures the same, and a model board differs only in its token."""
    captured = capture_board(fake_device(_board()))
    assert captured['identity'][0] == 'Board' and captured['token'] == 0x01F983D6
    assert list(captured['pages']) == ['1', '2', '3', '4', '8', '9', '10', '11', '12', '13', '14']
    assert capture_board(fake_device(FakeBoard.from_capture(captured))) == captured
    model = capture_board(fake_device(ModelBoard.from_capture(captured)))
    assert model['token'] != captured['token'] and {**model, 'token': 0} == {**captured, 'token': 0}


def test_a_capture_loads_from_its_file_in_its_own_format(tmp_path):
    """Test from_capture() with a file's path, and its refusal of another format."""
    captured = capture_board(fake_device(_board()))
    path = tmp_path / 'board.json'
    path.write_text(json.dumps(captured), encoding='utf-8')
    assert capture_board(fake_device(FakeBoard.from_capture(str(path)))) == captured
    with pytest.raises(ValueError, match='capture format 2, not 1'):
        FakeBoard.from_capture({**captured, 'format': 2})


def test_a_capture_starts_again_when_the_state_changes():
    """Test that the reads start again under the new token, and only HELLO and GET_PAGE are sent."""
    board = _board()
    pages_read = []

    def change_once(fake, request):
        if request[0] == hl.CMD_GET_PAGE:
            pages_read.append(request[3])
            if len(pages_read) == 6:
                fake.token += 1
    board.hooks.append(change_once)
    captured = capture_board(fake_device(board))
    assert captured['token'] == 0x01F983D7 and pages_read.count(hl.PAGE_STATE) == 2
    assert {request[0] for request in board.requests} == {hl.CMD_HELLO, hl.CMD_GET_PAGE}
    board.hooks.append(lambda fake, request: setattr(fake, 'token', fake.token + 1))
    with pytest.raises(hl.HostLightingError, match='kept changing during 5 captures'):
        capture_board(fake_device(board))


def test_a_capture_refuses_a_page_without_every_group():
    """Test that a page with fewer field groups than this library defines is refused."""
    board = _board()
    board.older_groups = {hl.PAGE_LIGHTS: 3}
    with pytest.raises(hl.HostLightingError, match='page 12 leaves out field groups this library defines'):
        capture_board(fake_device(board))


def test_the_m_ultra_gen_2_capture_lights_its_reactive_leds():
    """Test the capture shipped with the library, for page 0's strings, the pages and the two reactive LEDs."""
    board = FakeBoard.from_capture(HAUTE42_COSMOX_M_ULTRA_GEN2)
    assert board.identity[1] == 'Haute42COSMOXMUltraGen2'
    device = fake_device(board)
    assert [led.output.pin for led in device.read_table(hl.PAGE_REACTIVE_LEDS).records] == [15, 22]
    assert len(device.read_table(hl.PAGE_CONTROLS).records) == 21
    assert len(device.read_table(hl.PAGE_LIGHTS).records) == 46
    device.stage_entries(hl.ADDRESSING_ACTION, [(5, (255, 128, 128))], commit=True, reactive_leds=True)
    assert board.level_frames[-1] == {0: 255}


@pytest.fixture
def hlp_model_board():
    """Make a model board from the capture shipped with the library, for hlp_run_on_model_board."""
    return ModelBoard.from_capture(HAUTE42_COSMOX_M_ULTRA_GEN2)


def test_conformance_passes_on_the_m_ultra_gen_2_capture(hlp_run_on_model_board, hlp_model_board, capsys):
    """Test that a model board loaded from the shipped capture passes every check."""
    hlp_run_on_model_board(conformance.conformance, '--quick')
    out = capsys.readouterr().out
    assert 'FAIL' not in out and 'RESULT: ALL PASS' in out
    assert not hlp_model_board.live and hlp_model_board.holder_token == 0


def test_hlp_capture_writes_a_capture(hlp_run_on_fake_board, hlp_fake_board, tmp_path, capsys):
    """Test that hlp-capture saves what capture_board() reads, and says so."""
    path = tmp_path / 'board.json'
    hlp_run_on_fake_board(tools.capture, str(path))
    assert f'11 pages of Fake board saved to {path}' in capsys.readouterr().out
    saved = json.loads(path.read_text(encoding='utf-8'))
    assert saved['pages'] == capture_board(fake_device(FakeBoard()))['pages']
