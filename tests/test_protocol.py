import pytest

from ballbeam.protocol import (
    COMMANDS,
    MAX_T_MS,
    STATES,
    Ack,
    Config,
    Err,
    RawSample,
    Status,
    Telemetry,
    encode_command,
    parse_line,
)


def test_telemetry_round_trip():
    msg = parse_line("T,1200,50.0,48.7,-3.2,RUN")
    assert msg == Telemetry(t_ms=1200, ref_mm=50.0, pos_mm=48.7, u_deg=-3.2, state="RUN")


def test_all_states_accepted():
    for st in STATES:
        msg = parse_line(f"T,0,0.0,0.0,0.0,{st}")
        assert isinstance(msg, Telemetry) and msg.state == st


def test_integer_looking_floats_and_exponents():
    msg = parse_line("T,5,50,-48,3,OPEN")
    assert msg == Telemetry(5, 50.0, -48.0, 3.0, "OPEN")
    msg = parse_line("T,5,1e2,-4.5E-1,+.5,IDLE")
    assert msg == Telemetry(5, 100.0, -0.45, 0.5, "IDLE")


def test_raw_line():
    assert parse_line("R,77,2048") == RawSample(t_ms=77, adc=2048)
    assert parse_line("R,0,0") == RawSample(0, 0)
    assert parse_line("R,0,65535") == RawSample(0, 65535)


def test_raw_line_rejects_bad_values():
    for line in ("R,77,65536", "R,77,-1", "R,77,1.5", "R,-1,10", "R,77", "R,1,2,3", "R,x,2"):
        assert parse_line(line) is None, line


def test_ack_and_err_lines():
    assert parse_line("A,REF") == Ack(cmd="REF")
    assert parse_line("E,bad_args") == Err(reason="bad_args")


def test_ack_err_require_tokens():
    for line in ("A,", "E,", "A,RE F", "E,bad args", "A,R,EF", "E,bad-args", "A,é", "A", "E"):
        assert parse_line(line) is None, line


def test_crlf_and_lf_endings():
    expected = Telemetry(1, 2.0, 3.0, 4.0, "RUN")
    assert parse_line("T,1,2.0,3.0,4.0,RUN\r\n") == expected
    assert parse_line("T,1,2.0,3.0,4.0,RUN\n") == expected
    assert parse_line("A,PING\r\n") == Ack("PING")
    # yalnizca tek bir satir sonu soyulur
    assert parse_line("T,1,2.0,3.0,4.0,RUN\r\n\n") is None
    assert parse_line("\r\n") is None


def test_negative_t_ms_rejected():
    assert parse_line("T,-1,0.0,0.0,0.0,RUN") is None
    assert parse_line("R,-5,10") is None


@pytest.mark.parametrize(
    "line",
    [
        "",
        "T,1,2",
        "T,abc,1,2,3,RUN",
        "T,1,nan,2,3,RUN",
        "T,1,1,inf,3,RUN",
        "T,1,1,2,-inf,RUN",
        "T,1,1,2,3,BOGUS",
        "T,1,1,2,3,run",
        "T,1,1,2,3,RUN,extra",
        "T,1.5,1,2,3,RUN",
        "T,1,1,2,3,",
        "X,1,2",
        "t,1,1,2,3,RUN",
    ],
)
def test_malformed_lines_return_none(line):
    assert parse_line(line) is None


def test_overlong_line_rejected():
    ok = "A," + "x" * 198  # tam 200 karakter
    assert len(ok) == 200
    assert parse_line(ok) == Ack("x" * 198)
    assert parse_line(ok + "\n") == Ack("x" * 198)
    assert parse_line("A," + "x" * 199) is None
    assert parse_line("T,1,2,3,4," + "R" * 300) is None


def test_encode_gain_exact():
    assert encode_command("GAIN", 1.0, 0.0, 0.6) == "GAIN,1.0,0.0,0.6\n"


def test_encode_commands():
    assert encode_command("RUN") == "RUN\n"
    assert encode_command("PING") == "PING\n"
    assert encode_command("REF", 10) == "REF,10\n"
    assert encode_command("REF", -12.5) == "REF,-12.5\n"
    assert encode_command("SIG", "step", 20.0, 0.0, 0.0) == "SIG,step,20.0,0.0,0.0\n"
    assert encode_command("RAW", 1) == "RAW,1\n"
    assert set(COMMANDS) == {"REF", "SIG", "GAIN", "RUN", "STOP", "ANG", "RAW", "PING",
                             "SRV", "TRIM", "SDIR", "CAL", "SAVE", "CFG", "SRC", "LOG", "TOL", "SLEW", "ULIM"}


@pytest.mark.parametrize("bad", [float("nan"), float("inf"), float("-inf")])
def test_encode_rejects_non_finite(bad):
    with pytest.raises(ValueError):
        encode_command("REF", bad)


def test_encode_rejects_bad_names():
    for name in ("RE,F", "REF\n", "NOPE", "ref", "", "REF ", "T"):
        with pytest.raises(ValueError):
            encode_command(name)


def test_encode_rejects_bool_and_bad_str_and_other_types():
    for arg in (True, False, "Step", "a,b", "a b", "a\n", "", "é", None, [1], b"x"):
        with pytest.raises(ValueError):
            encode_command("SIG", arg)


def test_encode_parse_consistency_of_float_text():
    # kodlanan sayilar ayrisitirici tarafindan okunabilir bicimde olmali
    for val in (1e-7, 1e16, -0.0, 123456789.123):
        text = encode_command("REF", val)
        assert text.endswith("\n") and text.count("\n") == 1
        assert float(text.strip().split(",")[1]) == val
    assert parse_line("T,1,1e-07,1e+16,0.0,RUN") == Telemetry(1, 1e-7, 1e16, 0.0, "RUN")


NASTY = [
    "",
    "\n",
    "\r\n",
    ",",
    ",,,,,",
    "T",
    "T,",
    "T,,,,,",
    "\x00\x01\x02\xff\xfe",
    "ÿþ‮日本語,1,2",
    "😀,😀,😀",
    "x" * 100000,
    "R," + "9" * 150 + ",1",
]

MUST_REJECT = [
    "T,1_0,1,2,3,RUN",
    "T, 1,1,2,3,RUN",
    "T,１,1,2,3,RUN",  # tam genislikli rakam
    "T,1,١٢٣,2,3,RUN",  # Arap-Hint rakamlari
    "R,1,١٢",
    "T,1,2,3,4,RUN,",  # sondaki virgul
    "T,0x10,1,2,3,RUN",
    "T,1,0x10,2,3,RUN",
    "T,1,Infinity,2,3,RUN",
    "T,1,1_0.5,2,3,RUN",
    "T,1e999,1,2,3,RUN",
    "T,1,1e999,2,3,RUN",
    "T,1,-1e999,2,3,RUN",
    "T,1,nan,nan,nan,nan",
    "R,1,nan",
    "T,1,1,2,3,RUN\x00",
    "T,1,1,2,3,RUN\r\r\n",
    "T," + "9" * 5000 + ",1,2,3,RUN",
    "A,\x00",
    "A," + "é" * 50,
]


@pytest.mark.parametrize("line", MUST_REJECT)
def test_lenient_forms_are_rejected(line):
    assert parse_line(line) is None


@pytest.mark.parametrize("template", ["T,{},1.0,2.0,3.0,RUN", "R,{},10"])
def test_t_ms_upper_bound(template):
    assert parse_line(template.format(MAX_T_MS)) is not None
    assert parse_line(template.format(MAX_T_MS + 1)) is None
    assert parse_line(template.format("9" * 150)) is None


def test_t_ms_max_value_parsed_exactly():
    assert MAX_T_MS == 4294967295
    assert parse_line(f"R,{MAX_T_MS},7") == RawSample(MAX_T_MS, 7)
    assert parse_line(f"T,{MAX_T_MS},1.0,2.0,3.0,IDLE").t_ms == MAX_T_MS


def test_non_str_input_returns_none():
    assert parse_line(None) is None
    assert parse_line(b"T,1,2,3,4,RUN") is None


@pytest.mark.parametrize("line", NASTY)
def test_nasty_input_never_raises(line):
    result = parse_line(line)
    assert result is None or isinstance(result, (Telemetry, RawSample, Ack, Err, Status, Config))


def test_nasty_results_are_valid_when_not_none():
    import math

    for line in NASTY:
        res = parse_line(line)
        if isinstance(res, Telemetry):
            assert res.t_ms >= 0 and res.state in STATES
            assert all(math.isfinite(v) for v in (res.ref_mm, res.pos_mm, res.u_deg))
        elif isinstance(res, RawSample):
            assert res.t_ms >= 0 and 0 <= res.adc <= 65535


# --- v2: SETUP durumu, yeni komutlar, K,stat / K,cfg satirlari ---

def test_setup_state_and_telemetry():
    assert "SETUP" in STATES
    assert parse_line("T,5,0.0,0.0,8.0,SETUP") == Telemetry(5, 0.0, 0.0, 8.0, "SETUP")


def test_encode_v2_commands():
    assert encode_command("SDIR", -1) == "SDIR,-1\n"
    assert encode_command("SDIR", 1) == "SDIR,1\n"
    assert encode_command("SRV", -12.5) == "SRV,-12.5\n"
    assert encode_command("TRIM", 40.0) == "TRIM,40.0\n"
    assert encode_command("CAL", 0.0356, -1413.2, 1.0, -278.0) == "CAL,0.0356,-1413.2,1.0,-278.0\n"
    assert encode_command("SAVE") == "SAVE\n"
    assert encode_command("CFG") == "CFG\n"


def test_status_line_parsed():
    assert parse_line("K,stat,1200,1,1,1,526,3,0") == Status(1200, True, True, True, 526, 3, False)
    assert parse_line("K,stat,0,0,0,0,-1,0,1") == Status(0, False, False, False, None, 0, True)


@pytest.mark.parametrize("line", [
    "K,stat,1,1,1,1,5,0",            # alan eksik
    "K,stat,1,1,1,1,5,0,0,0",        # fazla alan
    "K,stat,-1,1,1,1,5,0,0",         # t_ms negatif
    "K,stat,1,2,1,1,5,0,0",          # bayrak 0/1 disi
    "K,stat,1,01,1,1,5,0,0",         # bayrak yalniz '0'/'1'
    "K,stat,1,true,1,1,5,0,0",
    "K,stat,1,1,1,1,-2,0,0",         # tof_mm: -1 ya da >= 0
    "K,stat,1,1,1,1,5.5,0,0",        # tof_mm tamsayi
    "K,stat,1,1,1,1,x,0,0",
    "K,stat,1,1,1,1,5,-1,0",         # drops uint
    "K,stat,1,1,1,1,5,4294967296,0",
    "K,stat,4294967296,1,1,1,5,0,0",
    "K,foo,1,1,1,1,5,0,0",           # bilinmeyen K altturu
    "K,stat",
    "K",
])
def test_bad_status_lines_rejected(line):
    assert parse_line(line) is None


def test_status_extremes_accepted():
    assert parse_line("K,stat,4294967295,1,1,1,0,4294967295,0").drops == 4294967295


def test_config_line_parsed():
    msg = parse_line("K,cfg,12.5,-1,1,0.0356,-1413.2,1.0,-278.0,1,0")
    assert msg == Config(12.5, -1, True, 0.0356, -1413.2, 1.0, -278.0, True, 0)
    assert parse_line("K,cfg,0.0,1,0,0.0,0.0,0.0,0.0,0,1") == Config(0.0, 1, False, 0.0, 0.0, 0.0, 0.0, False, 1)


def test_config_src_defaults_to_wire_for_old_constructors():
    assert Config(0.0, 1, False, 0.0, 0.0, 0.0, 0.0, False).src == 0


def test_src_command_encodes():
    assert encode_command("SRC", 1) == "SRC,1\n"


@pytest.mark.parametrize("line", [
    "K,cfg,0,1,1,0.1,0,1,0",             # alan eksik
    "K,cfg,0,1,1,0.1,0,1,0,1",           # v2 (10 alan) artik gecersiz
    "K,cfg,0,1,1,0.1,0,1,0,1,1,1",       # fazla alan
    "K,cfg,0,1,1,0.1,0,1,0,1,3",         # src yalniz 0/1/2
    "K,cfg,0,1,1,0.1,0,1,0,1,-1",
    "K,cfg,0,1,1,0.1,0,1,0,1,01",
    "K,cfg,0,1,1,0.1,0,1,0,1,x",
    "K,cfg,0,0,1,0.1,0,1,0,1,0",         # dir 0
    "K,cfg,0,2,1,0.1,0,1,0,1,0",
    "K,cfg,0,+1,1,0.1,0,1,0,1,0",
    "K,cfg,0,1.0,1,0.1,0,1,0,1,0",
    "K,cfg,0,1,2,0.1,0,1,0,1,0",         # cal_ok bayragi
    "K,cfg,0,1,1,0.1,0,1,0,yes,0",       # saved bayragi
    "K,cfg,nan,1,1,0.1,0,1,0,1,0",
    "K,cfg,0,1,1,inf,0,1,0,1,0",
    "K,cfg,0,1,1,0.1,0,1e999,0,1,0",
    "K,cfg,x,1,1,0.1,0,1,0,1,0",
])
def test_bad_config_lines_rejected(line):
    assert parse_line(line) is None


# --- (v2.2) F satiri (FusionSample) ve SRC,2 ---

def test_parse_fusion_line_and_config_src_2():
    from ballbeam.protocol import FusionSample
    assert parse_line("F,12340,40000,95,-210.5,3.25,-1.5,3\n") == FusionSample(12340, 40000, 95, -210.5, 3.25, -1.5, 3)
    assert parse_line("F,10,0,-1,0.0,0.0,0.0,0") == FusionSample(10, 0, None, 0.0, 0.0, 0.0, 0)
    assert parse_line("K,cfg,0,1,1,0.1,0,1,0,1,2").src == 2
    assert encode_command("LOG", 1) == "LOG,1\n"


@pytest.mark.parametrize("bad", [
    "F,1,2,3,4.0,5.0,6.0",              # 7 alan
    "F,1,2,3,4.0,5.0,6.0,3,9",          # 9 alan
    "F,1,65536,3,4.0,5.0,6.0,1",        # adc > 65535
    "F,1,2,-2,4.0,5.0,6.0,1",           # tof_mm -1 disinda negatif
    "F,1,2,3,nan,5.0,6.0,1",            # sonlu degil
    "F,1,2,3,4.0,5.0,6.0,4",            # used 0..3
    "F,1,2,3,4.0,5.0,6.0,01",           # used tam
    "F,-1,2,3,4.0,5.0,6.0,1",           # t_ms negatif
])
def test_bad_fusion_lines_rejected(bad):
    assert parse_line(bad) is None
