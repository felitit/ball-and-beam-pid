// Firmware cekirdegi (Pid / Signals / Protocol) native Unity testleri.
// Beklenen vektorler Python ikizlerinden (ballbeam/controller.py, signals.py, fake_esp32.py)
// uretilmistir: bkz. vectors.h. float32 icin tolerans: max(1e-4, 1e-3*|beklenen|).
#include <math.h>
#include <stdio.h>
#include <string.h>

#include <initializer_list>

#include <unity.h>

#include "Format.h"
#include "Pid.h"
#include "Protocol.h"
#include "ServoMap.h"
#include "Settings.h"
#include "Signals.h"
#include "vectors.h"

void setUp() {}
void tearDown() {}

static float tolFor(float expected) {
    float rel = 1e-3f * fabsf(expected);
    return rel > 1e-4f ? rel : 1e-4f;
}
#define ASSERT_CLOSE(expected, actual) \
    TEST_ASSERT_FLOAT_WITHIN(tolFor(expected), (expected), (actual))

// Unity cift hassasiyeti kapali: double degerleri dogrudan (tam) karsilastir.
#define ASSERT_DEQ(expected, actual) TEST_ASSERT_TRUE_MESSAGE((expected) == (actual), #actual)

static char g_msg[160];
static const char* msg(const char* what, size_t i, const char* extra) {
    snprintf(g_msg, sizeof g_msg, "%s #%u: %s", what, (unsigned)i, extra);
    return g_msg;
}

// ------------------------------------------------------------------ Pid

static const float TS2 = 0.02f;  // Python birim testleriyle ayni

static void test_pid_defaults() {
    TEST_ASSERT_EQUAL_FLOAT(0.5f, bb::kDefaultKp);
    TEST_ASSERT_EQUAL_FLOAT(0.0f, bb::kDefaultKi);
    TEST_ASSERT_EQUAL_FLOAT(0.3f, bb::kDefaultKd);
    TEST_ASSERT_EQUAL_FLOAT(0.05f, bb::kDefaultDTau);
    TEST_ASSERT_EQUAL_FLOAT(30.0f, bb::kDefaultULimitDeg);
}

static void test_pid_p_only() {
    bb::Pid pid(1.0f, 0.0f, 0.0f, TS2);
    pid.setBand(0.0f);  // bant 0: eski (bantsiz) davranis; bant testleri test_band_*
    TEST_ASSERT_TRUE(pid.ok());
    ASSERT_CLOSE(10.0f, pid.step(10.0f, 0.0f));
}

// ---- tolerans bandi (olu bolge): Python tests/test_pid_band.py ile ayni senaryolar
static void test_band_default_is_15() {
    TEST_ASSERT_EQUAL_FLOAT(15.0f, bb::kDefaultBandMm);
    bb::Pid pid(1.0f, 0.0f, 0.0f, TS2);
    TEST_ASSERT_EQUAL_FLOAT(15.0f, pid.bandMm());
}

static void test_band_inside_p_zero_edge_inclusive_outside_shifted() {
    bb::Pid pid(2.0f, 0.0f, 0.0f, TS2);
    TEST_ASSERT_EQUAL_FLOAT(0.0f, pid.step(10.0f, 0.0f));
    TEST_ASSERT_EQUAL_FLOAT(0.0f, pid.step(15.0f, 0.0f));
    TEST_ASSERT_EQUAL_FLOAT(0.0f, pid.step(-15.0f, 0.0f));
    ASSERT_CLOSE(10.0f, pid.step(20.0f, 0.0f));
    ASSERT_CLOSE(-10.0f, pid.step(-20.0f, 0.0f));
}

static void test_band_zero_is_legacy() {
    bb::Pid pid(2.0f, 0.0f, 0.0f, TS2);
    TEST_ASSERT_TRUE(pid.setBand(0.0f));
    ASSERT_CLOSE(20.0f, pid.step(10.0f, 0.0f));
}

static void test_band_integrator_frozen_inside_not_cleared() {
    bb::Pid pid(0.0f, 1.0f, 0.0f, TS2);
    pid.setBand(10.0f);
    for (int i = 0; i < 50; ++i) pid.step(30.0f, 0.0f);  // e_eff = 20: birikir
    const float held = pid.step(5.0f, 0.0f);
    TEST_ASSERT_TRUE(held > 0.0f);
    for (int i = 0; i < 50; ++i) TEST_ASSERT_EQUAL_FLOAT(held, pid.step(5.0f, 0.0f));
    TEST_ASSERT_EQUAL_FLOAT(held, pid.step(-5.0f, 0.0f));
    TEST_ASSERT_TRUE(pid.step(30.0f, 0.0f) > held);
}

static void test_band_derivative_works_inside() {
    bb::Pid pid(1.0f, 0.0f, 1.0f, TS2, 30.0f, 0.0f);
    pid.step(0.0f, 0.0f);
    ASSERT_CLOSE(-30.0f, pid.step(0.0f, 5.0f));  // e = -5 bant ici; -kd * 5/TS2 = -250 -> 30'da kirpilir
    bb::Pid soft(1.0f, 0.0f, 0.02f, TS2, 30.0f, 0.0f);
    soft.step(0.0f, 0.0f);
    ASSERT_CLOSE(-5.0f, soft.step(0.0f, 5.0f));       // -0,02 * 250
}

static void test_band_state_mode() {
    bb::Pid pid(1.0f, 0.0f, 0.2f, TS2);
    TEST_ASSERT_EQUAL_FLOAT(0.0f, pid.stepState(0.0f, 10.0f, 0.0f));
    ASSERT_CLOSE(-4.0f, pid.stepState(0.0f, 10.0f, 20.0f));   // yalniz hiz freni
    ASSERT_CLOSE(23.0f, pid.stepState(40.0f, 0.0f, 10.0f));   // 25 - 2
    bb::Pid ipid(0.0f, 1.0f, 0.0f, TS2);                      // integral penceresi e_eff uzerinden
    TEST_ASSERT_EQUAL_FLOAT(0.0f, ipid.stepState(10.0f, 0.0f, 0.0f));
    ASSERT_CLOSE(5.0f * TS2, ipid.stepState(20.0f, 0.0f, 0.0f));
    ASSERT_CLOSE(5.0f * TS2, ipid.stepState(40.0f, 0.0f, 0.0f));  // e_eff = 25 > 10: birikmez
}

static void test_band_set_band_rejects_invalid() {
    bb::Pid pid(1.0f, 0.0f, 0.0f, TS2);
    TEST_ASSERT_TRUE(pid.setBand(7.5f));
    TEST_ASSERT_FALSE(pid.setBand(-1.0f));
    TEST_ASSERT_FALSE(pid.setBand(NAN));
    TEST_ASSERT_FALSE(pid.setBand(INFINITY));
    TEST_ASSERT_EQUAL_FLOAT(7.5f, pid.bandMm());
}


static void test_pid_output_clamped() {
    bb::Pid pid(10.0f, 0.0f, 0.0f, TS2);
    TEST_ASSERT_EQUAL_FLOAT(30.0f, pid.step(50.0f, 0.0f));
    TEST_ASSERT_EQUAL_FLOAT(-30.0f, pid.step(-50.0f, 0.0f));
}

static void test_pid_no_derivative_kick() {
    bb::Pid pid(0.0f, 0.0f, 1.0f, TS2);
    pid.step(0.0f, 0.0f);
    TEST_ASSERT_FLOAT_WITHIN(1e-6f, 0.0f, pid.step(50.0f, 0.0f));
}

static void test_pid_no_derivative_spike_on_first_step() {
    bb::Pid pid(0.0f, 0.0f, 1.0f, TS2);
    TEST_ASSERT_FLOAT_WITHIN(1e-6f, 0.0f, pid.step(0.0f, 100.0f));
}

static void test_pid_derivative_opposes_measurement_motion() {
    bb::Pid pid(0.0f, 0.0f, 1.0f, TS2);
    pid.step(0.0f, 0.0f);
    TEST_ASSERT_TRUE(pid.step(0.0f, 5.0f) < 0.0f);
}

static void test_pid_anti_windup() {
    bb::Pid pid(1.0f, 1.0f, 0.0f, TS2);
    for (int i = 0; i < 500; ++i) TEST_ASSERT_EQUAL_FLOAT(30.0f, pid.step(50.0f, 0.0f));
    float last = 0.0f, lowest = 1e9f;
    for (int i = 0; i < 10; ++i) {
        last = pid.step(-10.0f, 0.0f);
        if (last < lowest) lowest = last;
    }
    TEST_ASSERT_TRUE(last < 30.0f);
    TEST_ASSERT_TRUE(lowest < 30.0f);
}

static void test_pid_reset_clears_state() {
    bb::Pid pid(1.0f, 1.0f, 0.5f, TS2);
    for (int i = 0; i < 20; ++i) pid.step(10.0f, 3.0f);
    pid.step(10.0f, 0.0f);
    pid.step(10.0f, 50.0f);
    pid.reset();
    bb::Pid fresh(1.0f, 1.0f, 0.5f, TS2);
    ASSERT_CLOSE(fresh.step(10.0f, 100.0f), pid.step(10.0f, 100.0f));

    bb::Pid d_only(0.0f, 0.0f, 1.0f, TS2);
    d_only.step(10.0f, 0.0f);
    d_only.step(10.0f, 50.0f);
    d_only.reset();
    TEST_ASSERT_FLOAT_WITHIN(1e-6f, 0.0f, d_only.step(0.0f, 100.0f));
}

static void test_pid_rejects_bad_gains() {
    bb::Pid pid(bb::kDefaultKp, bb::kDefaultKi, bb::kDefaultKd, TS2);
    TEST_ASSERT_FALSE(pid.setGains(NAN, 0.0f, 0.0f));
    TEST_ASSERT_FALSE(pid.setGains(-1.0f, 0.0f, 0.0f));
    TEST_ASSERT_FALSE(pid.setGains(1.0f, INFINITY, 0.0f));
    TEST_ASSERT_FALSE(pid.setGains(1.0f, 0.0f, -0.5f));
    // reddedilen cagrilar kazanclari degistirmemeli
    TEST_ASSERT_EQUAL_FLOAT(bb::kDefaultKp, pid.kp());
    TEST_ASSERT_EQUAL_FLOAT(bb::kDefaultKd, pid.kd());
    TEST_ASSERT_TRUE(pid.setGains(-0.0f, 0.0f, 0.0f));  // -0.0 >= 0 Python'da da kabul
}

static void test_pid_init_validates() {
    bb::Pid a(-1.0f, 0.0f, 0.0f, TS2);
    TEST_ASSERT_FALSE(a.ok());
    TEST_ASSERT_EQUAL_FLOAT(0.0f, a.step(10.0f, 0.0f));  // gecersiz Pid sifir uretir
    bb::Pid b(1.0f, 0.0f, 0.0f, 0.0f);
    TEST_ASSERT_FALSE(b.ok());
    bb::Pid c(1.0f, 0.0f, 0.0f, -0.01f);
    TEST_ASSERT_FALSE(c.ok());
    bb::Pid d(1.0f, 0.0f, 0.0f, TS2, 0.0f);
    TEST_ASSERT_FALSE(d.ok());
    bb::Pid e(1.0f, 0.0f, 0.0f, TS2, 30.0f, -0.1f);
    TEST_ASSERT_FALSE(e.ok());
    bb::Pid f(1.0f, 0.0f, 0.0f, TS2, 30.0f, 0.0f);  // d_tau = 0 gecerli (alpha = 1)
    TEST_ASSERT_TRUE(f.ok());
    bb::Pid g(NAN, 0.0f, 0.0f, TS2);
    TEST_ASSERT_FALSE(g.ok());
}

static void test_pid_parity_with_python() {
    for (size_t k = 0; k < sizeof kPidCases / sizeof kPidCases[0]; ++k) {
        const PidCase& c = kPidCases[k];
        bb::Pid pid(c.kp, c.ki, c.kd, 0.01f);  // varsayilan d_tau = 0.05, u siniri 30
        pid.setBand(0.0f);  // Python vektorleri bant 0 ile uretildi (conftest)
        for (size_t i = 0; i < c.n; ++i) {
            float u = pid.step(c.ref[i], c.y[i]);
            TEST_ASSERT_FLOAT_WITHIN_MESSAGE(tolFor(c.u[i]), c.u[i], u, msg(c.name, i, "pid"));
        }
    }
}

static void test_pid_nonfinite_input_is_skipped() {
    // Karar: sonlu olmayan ref/y 0 dondurur, integratoru ve suzgeci DEGISTIRMEZ.
    // Ayni diziden o adim atlanirsa sonraki ciktilar birebir ayni olmali.
    const float ys[] = {0.0f, 1.0f, 2.5f, 4.0f, 5.5f, 7.0f};
    bb::Pid a(1.0f, 2.0f, 0.5f, 0.01f), b(1.0f, 2.0f, 0.5f, 0.01f);
    const float bad[] = {NAN, INFINITY, -INFINITY};
    for (size_t i = 0; i < 6; ++i) {
        float ua = a.step(10.0f, ys[i]);
        float ub = b.step(10.0f, ys[i]);
        TEST_ASSERT_EQUAL_FLOAT(ub, ua);
        if (i == 2) {
            for (float v : bad) {
                TEST_ASSERT_EQUAL_FLOAT(0.0f, a.step(10.0f, v));  // y bozuk
                TEST_ASSERT_EQUAL_FLOAT(0.0f, a.step(v, 1.0f));   // ref bozuk
            }
        }
    }
    // ilk adimdan once bozuk girdi de ilk-adim bayragini tuketmemeli
    bb::Pid c(0.0f, 0.0f, 1.0f, 0.01f);
    TEST_ASSERT_EQUAL_FLOAT(0.0f, c.step(0.0f, NAN));
    TEST_ASSERT_FLOAT_WITHIN(1e-6f, 0.0f, c.step(0.0f, 100.0f));  // turev sicramasi yok
}

static void test_pid_overflow_does_not_poison() {
    bb::Pid pid(1e38f, 1e38f, 1e38f, 0.01f);
    pid.setBand(0.0f);
    float u = pid.step(1e30f, -1e30f);
    TEST_ASSERT_TRUE(isfinite(u));
    TEST_ASSERT_TRUE(fabsf(u) <= 30.0f);
    TEST_ASSERT_TRUE(pid.setGains(1.0f, 0.0f, 0.0f));
    ASSERT_CLOSE(5.0f, pid.step(5.0f, 0.0f));  // durum temiz: kalici NaN/inf yok
}

static void test_pid_ki_zero_clears_stale_integrator() {
    // Karar (Python'dan bilincli sapma): ki=0 yapilinca integrator sifirlanir,
    // boylece eski birikim sabit ofset olarak kalmaz ve ki tekrar >0 olunca geri sicramaz.
    bb::Pid pid(1.0f, 5.0f, 0.0f, 0.01f);
    pid.setBand(0.0f);
    for (int i = 0; i < 50; ++i) pid.step(10.0f, 0.0f);
    TEST_ASSERT_TRUE(pid.step(10.0f, 0.0f) > 10.0f);  // integrator birikmis
    TEST_ASSERT_TRUE(pid.setGains(1.0f, 0.0f, 0.0f));
    ASSERT_CLOSE(10.0f, pid.step(10.0f, 0.0f));  // yalniz kp*e
    TEST_ASSERT_TRUE(pid.setGains(1.0f, 5.0f, 0.0f));
    ASSERT_CLOSE(10.0f + 5.0f * 10.0f * 0.01f, pid.step(10.0f, 0.0f));  // sifirdan baslar
}

// -------------------------------------------------------------- Signals

static const float LIM = 230.0f;

static bb::Signal mk(const char* name, float amp, float param, float off, float lim = LIM) {
    bb::Signal s;
    TEST_ASSERT_TRUE(bb::makeSignal(name, amp, param, off, lim, &s));
    return s;
}

static void test_signal_step() {
    bb::Signal f = mk("step", 40.0f, 123.0f, 5.0f);
    TEST_ASSERT_EQUAL_FLOAT(45.0f, f(0.0f));
    TEST_ASSERT_EQUAL_FLOAT(45.0f, f(7.5f));
}

static void test_signal_ramp_slope_and_hold() {
    bb::Signal f = mk("ramp", 50.0f, 10.0f, 0.0f);
    TEST_ASSERT_EQUAL_FLOAT(0.0f, f(0.0f));
    ASSERT_CLOSE(20.0f, f(2.0f));
    ASSERT_CLOSE(50.0f, f(10.0f));
    ASSERT_CLOSE(50.0f, f(100.0f));
}

static void test_signal_ramp_negative_slope_and_amp() {
    bb::Signal f = mk("ramp", 50.0f, -10.0f, 5.0f);
    ASSERT_CLOSE(-15.0f, f(2.0f));
    ASSERT_CLOSE(-45.0f, f(100.0f));
    bb::Signal g = mk("ramp", -50.0f, 10.0f, 0.0f);
    ASSERT_CLOSE(20.0f, g(2.0f));
    ASSERT_CLOSE(50.0f, g(100.0f));
}

static void test_signal_sine_peaks() {
    bb::Signal f = mk("sine", 30.0f, 0.5f, 10.0f);
    ASSERT_CLOSE(10.0f, f(0.0f));
    ASSERT_CLOSE(40.0f, f(0.5f));
    ASSERT_CLOSE(-20.0f, f(1.5f));
}

static void test_signal_square_halves() {
    bb::Signal f = mk("square", 30.0f, 2.0f, 10.0f);  // periyot 0.5 s
    TEST_ASSERT_EQUAL_FLOAT(40.0f, f(0.0f));
    TEST_ASSERT_EQUAL_FLOAT(40.0f, f(0.1f));
    TEST_ASSERT_EQUAL_FLOAT(-20.0f, f(0.25f));  // sinir yeni yariya ait
    TEST_ASSERT_EQUAL_FLOAT(-20.0f, f(0.4f));
    TEST_ASSERT_EQUAL_FLOAT(40.0f, f(0.5f));
    TEST_ASSERT_EQUAL_FLOAT(-20.0f, f(0.75f));
}

static void test_signal_clamped_to_limit() {
    TEST_ASSERT_EQUAL_FLOAT(LIM, mk("step", 1000.0f, 0.0f, 0.0f)(0.0f));
    TEST_ASSERT_EQUAL_FLOAT(-LIM, mk("step", -1000.0f, 0.0f, 0.0f)(0.0f));
    TEST_ASSERT_EQUAL_FLOAT(LIM, mk("ramp", 1000.0f, 1000.0f, 0.0f)(5.0f));
    TEST_ASSERT_EQUAL_FLOAT(-LIM, mk("square", 1000.0f, 1.0f, 0.0f)(0.75f));
}

static void test_signal_finite_for_huge_t() {
    // float32 notu: freq*t 2^24'u asinca kesir kismi kalmaz (sinus 0'a, kare ilk yariya duser);
    // freq*t tasarsa (inf) faz 0 sayilir. Ana kosul: ciktilar sonlu ve sinirda kalir.
    const char* names[] = {"step", "ramp", "sine", "square"};
    const float ts[] = {0.0f, 1e6f, 1e30f, 3e38f, INFINITY, -INFINITY, NAN};
    for (const char* n : names) {
        bb::Signal f = mk(n, 50.0f, 10.0f, 0.0f);
        for (float t : ts) {
            float v = f(t);
            TEST_ASSERT_TRUE_MESSAGE(isfinite(v), n);
            TEST_ASSERT_TRUE_MESSAGE(v >= -LIM && v <= LIM, n);
        }
    }
    bb::Signal z = mk("ramp", 50.0f, 0.0f, 0.0f);  // 0 * inf = NaN korumasi
    TEST_ASSERT_TRUE(isfinite(z(INFINITY)));
}

static void test_signal_rejects_invalid() {
    bb::Signal s;
    TEST_ASSERT_FALSE(bb::makeSignal("saw", 10.0f, 1.0f, 0.0f, LIM, &s));
    TEST_ASSERT_FALSE(bb::makeSignal("STEP", 10.0f, 1.0f, 0.0f, LIM, &s));
    TEST_ASSERT_FALSE(bb::makeSignal("", 10.0f, 1.0f, 0.0f, LIM, &s));
    TEST_ASSERT_FALSE(bb::makeSignal(nullptr, 10.0f, 1.0f, 0.0f, LIM, &s));
    for (const char* n : {"sine", "square"}) {
        TEST_ASSERT_FALSE(bb::makeSignal(n, 10.0f, 0.0f, 0.0f, LIM, &s));
        TEST_ASSERT_FALSE(bb::makeSignal(n, 10.0f, -1.0f, 0.0f, LIM, &s));
    }
    const float bad[] = {NAN, INFINITY, -INFINITY};
    for (const char* n : {"step", "ramp", "sine", "square"}) {
        for (float b : bad) {
            TEST_ASSERT_FALSE(bb::makeSignal(n, b, 1.0f, 0.0f, LIM, &s));
            TEST_ASSERT_FALSE(bb::makeSignal(n, 10.0f, b, 0.0f, LIM, &s));
            TEST_ASSERT_FALSE(bb::makeSignal(n, 10.0f, 1.0f, b, LIM, &s));
            TEST_ASSERT_FALSE(bb::makeSignal(n, 10.0f, 1.0f, 0.0f, b, &s));
        }
        TEST_ASSERT_FALSE(bb::makeSignal(n, 10.0f, 1.0f, 0.0f, 0.0f, &s));
        TEST_ASSERT_FALSE(bb::makeSignal(n, 10.0f, 1.0f, 0.0f, -5.0f, &s));
    }
    TEST_ASSERT_TRUE(bb::makeSignal("step", 10.0f, 0.0f, 0.0f, LIM, &s));   // param yok sayilir
    TEST_ASSERT_TRUE(bb::makeSignal("ramp", 10.0f, -3.0f, 0.0f, LIM, &s));  // isaretli egim
}

static void test_signal_parity_with_python() {
    for (size_t k = 0; k < sizeof kSigCases / sizeof kSigCases[0]; ++k) {
        const SigCase& c = kSigCases[k];
        bb::Signal s = mk(c.name, c.amp, c.param, c.offset, c.limit);
        for (size_t i = 0; i < c.n; ++i)
            TEST_ASSERT_FLOAT_WITHIN_MESSAGE(tolFor(c.v[i]), c.v[i], s(c.t[i]), msg(c.name, i, "sinyal"));
    }
}

// ------------------------------------------------------------- Protocol

static bool parse(const char* line, bb::Command* c) { return bb::parseCommand(line, c); }

static void test_parse_gain_basic() {
    bb::Command c;
    TEST_ASSERT_TRUE(parse("GAIN,1,0,0.6", &c));
    TEST_ASSERT_TRUE(c.type == bb::CmdType::Gain);
    ASSERT_DEQ(1.0, c.a);
    ASSERT_DEQ(0.0, c.b);
    ASSERT_DEQ(0.6, c.c);
    TEST_ASSERT_TRUE(c.error == bb::ErrorReason::None);
}

static void test_parse_rejects_with_reasons() {
    bb::Command c;
    TEST_ASSERT_FALSE(parse("GAIN,nan,0,0", &c));
    TEST_ASSERT_TRUE(c.error == bb::ErrorReason::BadArgs);
    TEST_ASSERT_FALSE(parse("GAIN,-1,0,0", &c));
    TEST_ASSERT_TRUE(c.error == bb::ErrorReason::BadArgs);
    TEST_ASSERT_FALSE(parse("FOO", &c));
    TEST_ASSERT_TRUE(c.error == bb::ErrorReason::Unknown);
    TEST_ASSERT_FALSE(parse("ANG,25", &c));
    TEST_ASSERT_TRUE(c.error == bb::ErrorReason::Range);
    TEST_ASSERT_FALSE(parse("RAW,2", &c));
    TEST_ASSERT_TRUE(c.error == bb::ErrorReason::Range);
    TEST_ASSERT_FALSE(parse(nullptr, &c));
    TEST_ASSERT_TRUE(c.error == bb::ErrorReason::Unknown);
}

static void test_parse_long_lines() {
    char buf[400];
    bb::Command c;
    memset(buf, 'x', sizeof buf);
    memcpy(buf, "REF,", 4);
    memset(buf + 4, '1', 196);  // tam 200 karakter: kabul
    buf[200] = '\0';
    TEST_ASSERT_TRUE(parse(buf, &c));
    buf[200] = '1';  // 201 karakter
    buf[201] = '\0';
    TEST_ASSERT_FALSE(parse(buf, &c));
    TEST_ASSERT_TRUE(c.error == bb::ErrorReason::Unknown);
    memset(buf + 4, '1', 300);
    buf[304] = '\0';
    TEST_ASSERT_FALSE(parse(buf, &c));
    TEST_ASSERT_TRUE(c.error == bb::ErrorReason::Unknown);
    // satir sonu 200 sinirina dahil degil
    memset(buf + 4, '1', 196);
    buf[200] = '\n';
    buf[201] = '\0';
    TEST_ASSERT_TRUE(parse(buf, &c));
}

static void test_parse_line_endings() {
    bb::Command c;
    TEST_ASSERT_TRUE(parse("RUN\n", &c));
    TEST_ASSERT_TRUE(parse("RUN\r\n", &c));
    TEST_ASSERT_TRUE(parse("RUN\r", &c));
    TEST_ASSERT_FALSE(parse("RUN\r\n\n", &c));  // yalniz tek satir sonu soyulur
    TEST_ASSERT_TRUE(c.error == bb::ErrorReason::Unknown);
    TEST_ASSERT_FALSE(parse("\r\n", &c));
    TEST_ASSERT_TRUE(c.error == bb::ErrorReason::Unknown);
}

static void test_parse_values() {
    bb::Command c;
    TEST_ASSERT_TRUE(parse("REF,-12.5", &c));
    TEST_ASSERT_TRUE(c.type == bb::CmdType::Ref);
    ASSERT_DEQ(-12.5, c.a);
    TEST_ASSERT_TRUE(parse("REF,+.5", &c));
    ASSERT_DEQ(0.5, c.a);
    TEST_ASSERT_TRUE(parse("REF,1e2", &c));
    ASSERT_DEQ(100.0, c.a);
    TEST_ASSERT_TRUE(parse("REF,1e39", &c));  // double olarak sonlu: Python gibi kabul
    ASSERT_DEQ(1e39, c.a);

    TEST_ASSERT_TRUE(parse("SIG,sine,30,0.5,10", &c));
    TEST_ASSERT_TRUE(c.type == bb::CmdType::Sig);
    TEST_ASSERT_TRUE(c.sig == bb::SignalKind::Sine);
    ASSERT_DEQ(30.0, c.a);
    ASSERT_DEQ(0.5, c.b);
    ASSERT_DEQ(10.0, c.c);
    TEST_ASSERT_TRUE(parse("SIG,step,20.0,0.0,0.0", &c));
    TEST_ASSERT_TRUE(c.sig == bb::SignalKind::Step);

    TEST_ASSERT_TRUE(parse("ANG,-20", &c));
    TEST_ASSERT_TRUE(c.type == bb::CmdType::Ang);
    ASSERT_DEQ(-20.0, c.a);
    TEST_ASSERT_FALSE(parse("ANG,20.0001", &c));
    TEST_ASSERT_TRUE(c.error == bb::ErrorReason::Range);

    const char* ones[] = {"RAW,1", "RAW,1.0", "RAW,+1", "RAW,1e0"};
    for (const char* l : ones) {
        TEST_ASSERT_TRUE_MESSAGE(parse(l, &c), l);
        TEST_ASSERT_TRUE_MESSAGE(c.type == bb::CmdType::Raw && c.raw_on, l);
    }
    const char* zeros[] = {"RAW,0", "RAW,0.0", "RAW,-0"};
    for (const char* l : zeros) {
        TEST_ASSERT_TRUE_MESSAGE(parse(l, &c), l);
        TEST_ASSERT_TRUE_MESSAGE(c.type == bb::CmdType::Raw && !c.raw_on, l);
    }

    TEST_ASSERT_TRUE(parse("RUN", &c) && c.type == bb::CmdType::Run);
    TEST_ASSERT_TRUE(parse("STOP", &c) && c.type == bb::CmdType::Stop);
    TEST_ASSERT_TRUE(parse("PING", &c) && c.type == bb::CmdType::Ping);
}

static void test_command_replies_match_python_fake() {
    char buf[32];
    for (size_t i = 0; i < sizeof kCmdCases / sizeof kCmdCases[0]; ++i) {
        const CmdCase& k = kCmdCases[i];
        bb::Command c;
        int n;
        if (parse(k.line, &c)) n = bb::formatAck(buf, sizeof buf, c.type);
        else n = bb::formatError(buf, sizeof buf, c.error);
        TEST_ASSERT_TRUE_MESSAGE(n > 0, msg("cmd", i, k.line));
        char want[32];
        snprintf(want, sizeof want, "%s\n", k.reply);
        TEST_ASSERT_EQUAL_STRING_MESSAGE(want, buf, msg("cmd", i, k.line));
        TEST_ASSERT_EQUAL_INT((int)strlen(want), n);
    }
}

static void test_format_float_shortest() {
    char buf[40];
    for (size_t i = 0; i < sizeof kFloatCases / sizeof kFloatCases[0]; ++i) {
        int n = bb::formatFloat(buf, sizeof buf, kFloatCases[i].v);
        TEST_ASSERT_EQUAL_INT_MESSAGE((int)strlen(kFloatCases[i].text), n, msg("float", i, kFloatCases[i].text));
        TEST_ASSERT_EQUAL_STRING_MESSAGE(kFloatCases[i].text, buf, msg("float", i, kFloatCases[i].text));
    }
}

static void test_format_float_rejects_bad() {
    char buf[40];
    TEST_ASSERT_EQUAL_INT(-1, bb::formatFloat(buf, sizeof buf, NAN));
    TEST_ASSERT_EQUAL_INT(-1, bb::formatFloat(buf, sizeof buf, INFINITY));
    TEST_ASSERT_EQUAL_INT(-1, bb::formatFloat(buf, sizeof buf, -INFINITY));
    TEST_ASSERT_EQUAL_INT(-1, bb::formatFloat(buf, 3, 48.7f));  // "48.7" + NUL sigmaz
    TEST_ASSERT_EQUAL_INT(-1, bb::formatFloat(nullptr, 40, 1.0f));
    TEST_ASSERT_EQUAL_INT(4, bb::formatFloat(buf, 5, 48.7f));  // tam sigar
}

static void test_format_telemetry_matches_python() {
    char buf[200];
    for (size_t i = 0; i < sizeof kTeleCases / sizeof kTeleCases[0]; ++i) {
        const TeleCase& t = kTeleCases[i];
        int n = bb::formatTelemetry(buf, sizeof buf, (uint32_t)t.t_ms, t.ref, t.pos, t.u,
                                    (bb::State)t.state);
        TEST_ASSERT_EQUAL_STRING_MESSAGE(t.line, buf, msg("tele", i, t.line));
        TEST_ASSERT_EQUAL_INT((int)strlen(t.line), n);
        TEST_ASSERT_TRUE(n <= (int)bb::kMaxLine + 1);
    }
    TEST_ASSERT_EQUAL_INT(-1, bb::formatTelemetry(buf, sizeof buf, 1, NAN, 0.0f, 0.0f, bb::State::Run));
    TEST_ASSERT_EQUAL_INT(-1, bb::formatTelemetry(buf, 10, 1200, 50.0f, 48.7f, -3.2f, bb::State::Run));
}

static void test_format_fusion_line() {
    char buf[96];
    TEST_ASSERT_TRUE(bb::formatFusion(buf, sizeof buf, 12340, 40000, 95, -210.5f, 3.25f, -1.5f, 3) > 0);
    TEST_ASSERT_EQUAL_STRING("F,12340,40000,95,-210.5,3.25,-1.5,3\n", buf);
    TEST_ASSERT_TRUE(bb::formatFusion(buf, sizeof buf, 0, 0, -1, 0.0f, 0.0f, 0.0f, 0) > 0);
    TEST_ASSERT_EQUAL_STRING("F,0,0,-1,0.0,0.0,0.0,0\n", buf);
    TEST_ASSERT_EQUAL_INT(-1, bb::formatFusion(buf, sizeof buf, 1, 65536, 5, 0.0f, 0.0f, 0.0f, 0));  // adc araligi
    TEST_ASSERT_EQUAL_INT(-1, bb::formatFusion(buf, sizeof buf, 1, 1, 5, 0.0f, 0.0f, 0.0f, 4));      // used 0..3
    TEST_ASSERT_EQUAL_INT(-1, bb::formatFusion(buf, 8, 1, 1, 5, 0.0f, 0.0f, 0.0f, 1));              // sigmaz
}

static void test_format_raw_ack_error() {
    char buf[40];
    TEST_ASSERT_EQUAL_INT(10, bb::formatRaw(buf, sizeof buf, 77, 2048));
    TEST_ASSERT_EQUAL_STRING("R,77,2048\n", buf);
    TEST_ASSERT_TRUE(bb::formatRaw(buf, sizeof buf, 4294967295u, 65535) > 0);
    TEST_ASSERT_EQUAL_STRING("R,4294967295,65535\n", buf);
    TEST_ASSERT_TRUE(bb::formatRaw(buf, sizeof buf, 0, 0) > 0);
    TEST_ASSERT_EQUAL_STRING("R,0,0\n", buf);
    TEST_ASSERT_EQUAL_INT(-1, bb::formatRaw(buf, sizeof buf, 1, 65536));
    TEST_ASSERT_EQUAL_INT(-1, bb::formatRaw(buf, 4, 1, 2));

    TEST_ASSERT_TRUE(bb::formatAck(buf, sizeof buf, bb::CmdType::Ping) > 0);
    TEST_ASSERT_EQUAL_STRING("A,PING\n", buf);
    TEST_ASSERT_TRUE(bb::formatError(buf, sizeof buf, bb::ErrorReason::BadArgs) > 0);
    TEST_ASSERT_EQUAL_STRING("E,bad_args\n", buf);
    TEST_ASSERT_TRUE(bb::formatError(buf, sizeof buf, bb::ErrorReason::Range) > 0);
    TEST_ASSERT_EQUAL_STRING("E,range\n", buf);
    TEST_ASSERT_EQUAL_INT(-1, bb::formatError(buf, sizeof buf, bb::ErrorReason::None));
    TEST_ASSERT_EQUAL_INT(-1, bb::formatAck(buf, 3, bb::CmdType::Gain));
}

static void test_state_names() {
    TEST_ASSERT_EQUAL_STRING("IDLE", bb::stateName(bb::State::Idle));
    TEST_ASSERT_EQUAL_STRING("RUN", bb::stateName(bb::State::Run));
    TEST_ASSERT_EQUAL_STRING("OPEN", bb::stateName(bb::State::Open));
    TEST_ASSERT_EQUAL_STRING("FAULT_END", bb::stateName(bb::State::FaultEnd));
    TEST_ASSERT_EQUAL_STRING("FAULT_NOBALL", bb::stateName(bb::State::FaultNoBall));
    TEST_ASSERT_EQUAL_UINT32(4294967295u, bb::kMaxTMs);
}


// ------------------------------------------------------------------ protokol v2: komutlar

static bb::ErrorReason parseErr(const char* line) {
    bb::Command c;
    if (bb::parseCommand(line, &c)) return bb::ErrorReason::None;
    return c.error == bb::ErrorReason::None ? bb::ErrorReason::Unknown : c.error;
}

static void test_parse_tol() {
    bb::Command c;
    TEST_ASSERT_TRUE(bb::parseCommand("TOL,7.5", &c));
    TEST_ASSERT_TRUE(c.type == bb::CmdType::Tol);
    TEST_ASSERT_TRUE(c.a == 7.5);
    TEST_ASSERT_TRUE(bb::parseCommand("TOL,0", &c));
    TEST_ASSERT_TRUE(bb::parseCommand("TOL,100", &c));
    using R = bb::ErrorReason;
    TEST_ASSERT_TRUE(parseErr("TOL,-0.1") == R::Range);
    TEST_ASSERT_TRUE(parseErr("TOL,100.1") == R::Range);
    TEST_ASSERT_TRUE(parseErr("TOL") == R::BadArgs);
    TEST_ASSERT_TRUE(parseErr("TOL,x") == R::BadArgs);
    TEST_ASSERT_TRUE(parseErr("TOL,1,2") == R::BadArgs);
    TEST_ASSERT_TRUE(parseErr("TOL,nan") == R::BadArgs);
}

static void test_parse_slew_ulim() {
    bb::Command c;
    TEST_ASSERT_TRUE(bb::parseCommand("SLEW,40", &c));
    TEST_ASSERT_TRUE(c.type == bb::CmdType::Slew);
    TEST_ASSERT_TRUE(c.a == 40.0);
    TEST_ASSERT_TRUE(bb::parseCommand("SLEW,10", &c));
    TEST_ASSERT_TRUE(bb::parseCommand("SLEW,300", &c));
    TEST_ASSERT_TRUE(bb::parseCommand("ULIM,10", &c));
    TEST_ASSERT_TRUE(c.type == bb::CmdType::Ulim);
    TEST_ASSERT_TRUE(bb::parseCommand("ULIM,1", &c));
    TEST_ASSERT_TRUE(bb::parseCommand("ULIM,30", &c));
    using R = bb::ErrorReason;
    TEST_ASSERT_TRUE(parseErr("SLEW,9.9") == R::Range);
    TEST_ASSERT_TRUE(parseErr("SLEW,300.1") == R::Range);
    TEST_ASSERT_TRUE(parseErr("ULIM,0.9") == R::Range);
    TEST_ASSERT_TRUE(parseErr("ULIM,30.1") == R::Range);
    TEST_ASSERT_TRUE(parseErr("SLEW") == R::BadArgs);
    TEST_ASSERT_TRUE(parseErr("ULIM,x") == R::BadArgs);
    TEST_ASSERT_TRUE(parseErr("SLEW,1,2") == R::BadArgs);
    TEST_ASSERT_TRUE(parseErr("ULIM,nan") == R::BadArgs);
}

static void test_parse_v2_commands_ok() {
    bb::Command c;
    TEST_ASSERT_TRUE(bb::parseCommand("SRV,-12.5", &c));
    TEST_ASSERT_TRUE(c.type == bb::CmdType::Srv);
    ASSERT_DEQ(-12.5, c.a);
    TEST_ASSERT_TRUE(bb::parseCommand("SRV,30", &c));
    TEST_ASSERT_TRUE(bb::parseCommand("TRIM,-100", &c));
    TEST_ASSERT_TRUE(c.type == bb::CmdType::Trim);
    ASSERT_DEQ(-100.0, c.a);
    TEST_ASSERT_TRUE(bb::parseCommand("SDIR,-1", &c));
    TEST_ASSERT_TRUE(c.type == bb::CmdType::Sdir);
    ASSERT_DEQ(-1.0, c.a);
    TEST_ASSERT_TRUE(bb::parseCommand("SDIR,1.0", &c));
    TEST_ASSERT_TRUE(bb::parseCommand("CAL,0.0076,-250.0,1.0,-3.5", &c));
    TEST_ASSERT_TRUE(c.type == bb::CmdType::Cal);
    ASSERT_DEQ(0.0076, c.a);
    ASSERT_DEQ(-250.0, c.b);
    ASSERT_DEQ(1.0, c.c);
    ASSERT_DEQ(-3.5, c.d);
    TEST_ASSERT_TRUE(bb::parseCommand("CAL,-0.001,5,0,0", &c));  // tel_k negatif olabilir, ToF yok
    TEST_ASSERT_TRUE(bb::parseCommand("CAL,1,0,0.5,0", &c));
    TEST_ASSERT_TRUE(bb::parseCommand("CAL,1,0,-2,0", &c));
    TEST_ASSERT_TRUE(bb::parseCommand("CAL,0,0,1.0,-278.0", &c));  // (v2.1) tel kalibrasyonu yok
    ASSERT_DEQ(0.0, c.a);
    ASSERT_DEQ(-278.0, c.d);
    TEST_ASSERT_TRUE(bb::parseCommand("SRC,2", &c));
    TEST_ASSERT_TRUE(c.type == bb::CmdType::Src && c.a == 2.0);
    TEST_ASSERT_TRUE(bb::parseCommand("LOG,1", &c));
    TEST_ASSERT_TRUE(c.type == bb::CmdType::Log && c.a == 1.0);
    TEST_ASSERT_TRUE(bb::parseCommand("SRC,1", &c));
    TEST_ASSERT_TRUE(c.type == bb::CmdType::Src);
    ASSERT_DEQ(1.0, c.a);
    TEST_ASSERT_TRUE(bb::parseCommand("SRC,0.0", &c));
    ASSERT_DEQ(0.0, c.a);
    TEST_ASSERT_TRUE(bb::parseCommand("SRC,1.0", &c));
    TEST_ASSERT_TRUE(bb::parseCommand("SAVE", &c));
    TEST_ASSERT_TRUE(c.type == bb::CmdType::Save);
    TEST_ASSERT_TRUE(bb::parseCommand("CFG", &c));
    TEST_ASSERT_TRUE(c.type == bb::CmdType::Cfg);
}

static void test_parse_v2_error_reasons() {
    using R = bb::ErrorReason;
    TEST_ASSERT_TRUE(parseErr("SRV,30.1") == R::Range);
    TEST_ASSERT_TRUE(parseErr("SRV,-31") == R::Range);
    TEST_ASSERT_TRUE(parseErr("SRV") == R::BadArgs);
    TEST_ASSERT_TRUE(parseErr("SRV,nan") == R::BadArgs);
    TEST_ASSERT_TRUE(parseErr("TRIM,100.5") == R::Range);
    TEST_ASSERT_TRUE(parseErr("TRIM,a") == R::BadArgs);
    TEST_ASSERT_TRUE(parseErr("SDIR,0") == R::Range);
    TEST_ASSERT_TRUE(parseErr("SDIR,2") == R::Range);
    TEST_ASSERT_TRUE(parseErr("SDIR,1,2") == R::BadArgs);
    TEST_ASSERT_TRUE(parseErr("SAVE,1") == R::BadArgs);
    TEST_ASSERT_TRUE(parseErr("CFG,1") == R::BadArgs);
    TEST_ASSERT_TRUE(parseErr("CAL,1,2,3") == R::BadArgs);
    TEST_ASSERT_TRUE(parseErr("CAL,1,2,3,4,5") == R::BadArgs);
    TEST_ASSERT_TRUE(parseErr("CAL,1,2,3,x") == R::BadArgs);
    TEST_ASSERT_TRUE(parseErr("CAL,inf,2,1,0") == R::BadArgs);
    TEST_ASSERT_TRUE(parseErr("CAL,0,2,0,0") == R::Range);       // tel_k 0, tel_b != 0
    TEST_ASSERT_TRUE(parseErr("CAL,0,0,0,0") == R::Range);       // (v2.1) dort sifir
    TEST_ASSERT_TRUE(parseErr("CAL,0,5,1,0") == R::Range);
    TEST_ASSERT_TRUE(parseErr("CAL,0,0,0.4,0") == R::Range);
    TEST_ASSERT_TRUE(parseErr("SRC,3") == R::Range);
    TEST_ASSERT_TRUE(parseErr("LOG,2") == R::Range);
    TEST_ASSERT_TRUE(parseErr("LOG") == R::BadArgs);
    TEST_ASSERT_TRUE(parseErr("LOG,x") == R::BadArgs);
    TEST_ASSERT_TRUE(parseErr("LOG,1,0") == R::BadArgs);
    TEST_ASSERT_TRUE(parseErr("SRC,-1") == R::Range);
    TEST_ASSERT_TRUE(parseErr("SRC,0.5") == R::Range);
    TEST_ASSERT_TRUE(parseErr("SRC") == R::BadArgs);
    TEST_ASSERT_TRUE(parseErr("SRC,a") == R::BadArgs);
    TEST_ASSERT_TRUE(parseErr("SRC,1,0") == R::BadArgs);
    TEST_ASSERT_TRUE(parseErr("SRC,nan") == R::BadArgs);
    TEST_ASSERT_TRUE(parseErr("CAL,0.0009,2,0,0") == R::Range);  // < 0,001
    TEST_ASSERT_TRUE(parseErr("CAL,1.01,2,0,0") == R::Range);    // > 1
    TEST_ASSERT_TRUE(parseErr("CAL,-1.5,2,0,0") == R::Range);
    TEST_ASSERT_TRUE(parseErr("CAL,0.01,2,0.49,0") == R::Range);  // |tof_k| < 0,5
    TEST_ASSERT_TRUE(parseErr("CAL,0.01,2,2.1,0") == R::Range);
    TEST_ASSERT_TRUE(parseErr("CAL,0.01,2,0,1") == R::Range);     // tof_k = 0 ama tof_b != 0
    TEST_ASSERT_TRUE(parseErr("srv,1") == R::Unknown);
}

static void test_format_v2_lines() {
    char buf[120];
    TEST_ASSERT_TRUE(bb::formatAck(buf, sizeof buf, bb::CmdType::Cfg) > 0);
    TEST_ASSERT_EQUAL_STRING("A,CFG\n", buf);
    TEST_ASSERT_TRUE(bb::formatAck(buf, sizeof buf, bb::CmdType::Srv) > 0);
    TEST_ASSERT_EQUAL_STRING("A,SRV\n", buf);
    TEST_ASSERT_TRUE(bb::formatError(buf, sizeof buf, bb::ErrorReason::NoCal) > 0);
    TEST_ASSERT_EQUAL_STRING("E,no_cal\n", buf);
    TEST_ASSERT_TRUE(bb::formatError(buf, sizeof buf, bb::ErrorReason::Busy) > 0);
    TEST_ASSERT_EQUAL_STRING("E,busy\n", buf);
    TEST_ASSERT_TRUE(bb::formatError(buf, sizeof buf, bb::ErrorReason::Store) > 0);
    TEST_ASSERT_EQUAL_STRING("E,store\n", buf);
    TEST_ASSERT_EQUAL_STRING("SETUP", bb::stateName(bb::State::Setup));
    int n = bb::formatTelemetry(buf, sizeof buf, 10, 0.0f, 0.0f, 5.0f, bb::State::Setup);
    TEST_ASSERT_TRUE(n > 0);
    TEST_ASSERT_EQUAL_STRING("T,10,0.0,0.0,5.0,SETUP\n", buf);

    n = bb::formatStat(buf, sizeof buf, 1230, true, false, true, -1, 7u, false);
    TEST_ASSERT_TRUE(n > 0);
    TEST_ASSERT_EQUAL_STRING("K,stat,1230,1,0,1,-1,7,0\n", buf);
    n = bb::formatStat(buf, sizeof buf, 4294967295u, false, true, false, 312, 4294967295u, true);
    TEST_ASSERT_TRUE(n > 0);
    TEST_ASSERT_EQUAL_STRING("K,stat,4294967295,0,1,0,312,4294967295,1\n", buf);

    bb::Settings s;
    n = bb::formatCfg(buf, sizeof buf, s, false);
    TEST_ASSERT_TRUE(n > 0);
    TEST_ASSERT_EQUAL_STRING("K,cfg,0.0,1,0,0.0,0.0,0.0,0.0,0,0\n", buf);
    s.trim_us = -12.5f, s.dir = -1, s.cal_ok = true;
    s.tel_k = 0.0076f, s.tel_b = -250.0f, s.tof_k = 1.0f, s.tof_b = 3.0f;
    n = bb::formatCfg(buf, sizeof buf, s, true);
    TEST_ASSERT_TRUE(n > 0);
    TEST_ASSERT_EQUAL_STRING("K,cfg,-12.5,-1,1,0.0076,-250.0,1.0,3.0,1,0\n", buf);
    s.src = 1;
    n = bb::formatCfg(buf, sizeof buf, s, false);
    TEST_ASSERT_TRUE(n > 0);
    TEST_ASSERT_EQUAL_STRING("K,cfg,-12.5,-1,1,0.0076,-250.0,1.0,3.0,0,1\n", buf);
    s.src = 0;
    TEST_ASSERT_EQUAL_INT(-1, bb::formatCfg(buf, 10, s, true));
    // en uzun K,cfg: her sayi 9 basamak + eksi + us (kOutLineCap = 96 icinde kalmali, yoksa satir sessizce kaybolur)
    bb::Settings w;
    w.trim_us = -99.123459f, w.dir = -1, w.cal_ok = true, w.src = 1;
    w.tel_k = -0.012345679f, w.tel_b = -1234.5679f, w.tof_k = -1.2345679f, w.tof_b = -1234.5679f;
    char small[96];  // = bb::kOutLineCap (Device.h; test_device static_assert ile baglar)
    TEST_ASSERT_TRUE(bb::formatCfg(small, sizeof small, w, true) > 0);
    w.tel_k = -1.2345679e-3f, w.tel_b = -1.2345679e-5f, w.tof_k = -1.2345679f, w.tof_b = -1.2345679e-5f;
    TEST_ASSERT_TRUE(bb::formatCfg(small, sizeof small, w, true) > 0);
    s.tel_k = NAN;
    TEST_ASSERT_EQUAL_INT(-1, bb::formatCfg(buf, sizeof buf, s, true));
}

// ------------------------------------------------------------------ Settings (NVS kaydi)

static bb::Settings goodSettings() {
    bb::Settings s;
    s.trim_us = 12.5f, s.dir = -1, s.cal_ok = true;
    s.tel_k = 0.0076f, s.tel_b = -250.0f, s.tof_k = 1.0f, s.tof_b = -4.0f;
    return s;
}

static void test_crc32_known_vector() {
    const uint8_t d[] = {'1', '2', '3', '4', '5', '6', '7', '8', '9'};
    TEST_ASSERT_EQUAL_HEX32(0xCBF43926u, bb::crc32(d, sizeof d));  // standart IEEE kontrol degeri
}

static void test_settings_defaults() {
    bb::Settings s;
    ASSERT_DEQ(0.0f, s.trim_us);
    TEST_ASSERT_EQUAL_INT(1, s.dir);
    TEST_ASSERT_FALSE(s.cal_ok);
}

static void test_settings_roundtrip() {
    uint8_t buf[bb::kSettingsBytes];
    const bb::Settings in = goodSettings();
    TEST_ASSERT_EQUAL_UINT32(bb::kSettingsBytes, bb::serializeSettings(in, buf, sizeof buf));
    bb::Settings out;
    TEST_ASSERT_TRUE(bb::deserializeSettings(buf, sizeof buf, &out));
    TEST_ASSERT_TRUE(in == out);
}

static void test_settings_src_roundtrip_and_cal_bit_packing() {
    uint8_t buf[bb::kSettingsBytes];
    bb::Settings in = goodSettings();
    in.src = 1;
    bb::serializeSettings(in, buf, sizeof buf);
    TEST_ASSERT_EQUAL_UINT8(2, buf[4]);   // surum 2
    TEST_ASSERT_EQUAL_UINT8(3, buf[11]);  // cal_ok | (src << 1)
    bb::Settings out;
    TEST_ASSERT_TRUE(bb::deserializeSettings(buf, sizeof buf, &out));
    TEST_ASSERT_TRUE(in == out);
    TEST_ASSERT_EQUAL_UINT8(1, out.src);
    bb::Settings off = goodSettings();
    off.cal_ok = false, off.src = 1;
    bb::serializeSettings(off, buf, sizeof buf);
    TEST_ASSERT_EQUAL_UINT8(2, buf[11]);
    TEST_ASSERT_TRUE(bb::deserializeSettings(buf, sizeof buf, &out));
    TEST_ASSERT_EQUAL_UINT8(1, out.src);
    TEST_ASSERT_FALSE(out.cal_ok);
    bb::Settings fus = goodSettings();
    fus.src = 2;
    bb::serializeSettings(fus, buf, sizeof buf);
    TEST_ASSERT_EQUAL_UINT8(5, buf[11]);  // cal_ok | (2 << 1)
    TEST_ASSERT_TRUE(bb::deserializeSettings(buf, sizeof buf, &out));
    TEST_ASSERT_EQUAL_UINT8(2, out.src);
}

// Elle kurulmus surum 1 kayit (python zlib.crc32 ile bagimsiz hesaplandi): trim 12.5, dir -1, cal_ok,
// 0.0076 / -250 / 1.0 / -4.0. Kullanicinin kayitli trimi/kalibrasyonu surum yukseltmesinde kaybolmamali.
static void test_settings_v1_record_loads_valid_with_src_zero() {
    static const uint8_t kV1[bb::kSettingsBytes] = {
        0x46, 0x43, 0x42, 0x42, 0x01, 0x00, 0x00, 0x00, 0x48, 0x41, 0xFF, 0x01, 0x6C, 0x09, 0xF9, 0x3B,
        0x00, 0x00, 0x7A, 0xC3, 0x00, 0x00, 0x80, 0x3F, 0x00, 0x00, 0x80, 0xC0, 0x2B, 0xB8, 0x85, 0x94};
    bb::Settings out;
    TEST_ASSERT_TRUE(bb::deserializeSettings(kV1, sizeof kV1, &out));
    TEST_ASSERT_TRUE(out == goodSettings());
    TEST_ASSERT_EQUAL_UINT8(0, out.src);
    ASSERT_DEQ(12.5f, out.trim_us);
    TEST_ASSERT_EQUAL_INT(-1, out.dir);
    // surum 1'de bit 1 (src) tanimsiz: bozuk sayilir
    uint8_t bad[bb::kSettingsBytes];
    memcpy(bad, kV1, sizeof bad);
    bad[11] = 3;
    const uint32_t crc = bb::crc32(bad, bb::kSettingsBytes - 4);
    for (int i = 0; i < 4; ++i) bad[bb::kSettingsBytes - 4 + i] = static_cast<uint8_t>(crc >> (8 * i));
    TEST_ASSERT_FALSE(bb::deserializeSettings(bad, sizeof bad, &out));
}

static void test_settings_validity_v21_rules() {
    bb::Settings s = goodSettings();
    s.tel_k = 0.0f, s.tel_b = 0.0f;  // tel yok, ToF var
    TEST_ASSERT_TRUE(bb::settingsValid(s));
    TEST_ASSERT_FALSE(s.hasTelCal());
    TEST_ASSERT_TRUE(s.hasTofCal());
    s.tel_b = 5.0f;
    TEST_ASSERT_FALSE(bb::settingsValid(s));  // tel_k = 0 ama tel_b != 0
    s = goodSettings();
    s.tel_k = s.tel_b = s.tof_k = s.tof_b = 0.0f;
    TEST_ASSERT_FALSE(bb::settingsValid(s));  // dort sifir
    s = goodSettings();
    s.src = 2;
    TEST_ASSERT_TRUE(bb::settingsValid(s));   // (v2.2) fuzyon
    TEST_ASSERT_TRUE(s.calOk());              // fuzyon: ToF kalibrasyonu
    s.src = 3;
    TEST_ASSERT_FALSE(bb::settingsValid(s));
    s = goodSettings();
    TEST_ASSERT_TRUE(s.calOk());  // src 0: tel
    s.src = 1;
    TEST_ASSERT_TRUE(s.calOk());
    s.tof_k = s.tof_b = 0.0f;
    TEST_ASSERT_FALSE(s.calOk());  // src 1 ama ToF kalibrasyonu yok
    s.src = 0;
    TEST_ASSERT_TRUE(s.calOk());
}

static void test_settings_rejects_corruption_and_defaults() {
    uint8_t buf[bb::kSettingsBytes];
    const bb::Settings in = goodSettings();
    bb::serializeSettings(in, buf, sizeof buf);
    for (size_t i = 0; i < sizeof buf; ++i) {  // her bayttaki tek bit bozulma reddedilir
        uint8_t c[bb::kSettingsBytes];
        memcpy(c, buf, sizeof c);
        c[i] ^= 0x10;
        bb::Settings out = in;
        TEST_ASSERT_FALSE_MESSAGE(bb::deserializeSettings(c, sizeof c, &out), "bozuk kayit kabul edildi");
        TEST_ASSERT_TRUE_MESSAGE(out == bb::Settings(), "bozuk kayitta varsayilan beklenir");
    }
    bb::Settings out = in;
    TEST_ASSERT_FALSE(bb::deserializeSettings(buf, sizeof buf - 1, &out));  // eksik
    TEST_ASSERT_TRUE(out == bb::Settings());
    TEST_ASSERT_FALSE(bb::deserializeSettings(nullptr, 0, &out));
    uint8_t zeros[bb::kSettingsBytes] = {};
    TEST_ASSERT_FALSE(bb::deserializeSettings(zeros, sizeof zeros, &out));
}

static void test_settings_rejects_version_mismatch_with_valid_crc() {
    uint8_t buf[bb::kSettingsBytes];
    bb::serializeSettings(goodSettings(), buf, sizeof buf);
    buf[4] = static_cast<uint8_t>(buf[4] + 1);  // surum alani (3: bilinmeyen); CRC'yi yeniden hesapla
    const uint32_t crc = bb::crc32(buf, bb::kSettingsBytes - 4);
    for (int i = 0; i < 4; ++i) buf[bb::kSettingsBytes - 4 + i] = static_cast<uint8_t>(crc >> (8 * i));
    bb::Settings out;
    TEST_ASSERT_FALSE(bb::deserializeSettings(buf, sizeof buf, &out));
    TEST_ASSERT_TRUE(out == bb::Settings());
}

static void test_settings_rejects_invalid_values_with_valid_crc() {
    bb::Settings bad = goodSettings();
    bad.dir = 2;
    uint8_t buf[bb::kSettingsBytes];
    bb::serializeSettings(bad, buf, sizeof buf);
    bb::Settings out;
    TEST_ASSERT_FALSE(bb::deserializeSettings(buf, sizeof buf, &out));
    bad = goodSettings();
    bad.tel_k = NAN;
    bb::serializeSettings(bad, buf, sizeof buf);
    TEST_ASSERT_FALSE(bb::deserializeSettings(buf, sizeof buf, &out));
    bad = goodSettings();
    bad.trim_us = 500.0f;
    bb::serializeSettings(bad, buf, sizeof buf);
    TEST_ASSERT_FALSE(bb::deserializeSettings(buf, sizeof buf, &out));
    TEST_ASSERT_EQUAL_UINT32(0, bb::serializeSettings(goodSettings(), buf, 8));  // kucuk tampon
}

// ------------------------------------------------------------------ servoPhysicalDeg

static void test_servo_physical_deg() {
    const float per = cfg::SERVO_US_PER_DEG;
    ASSERT_DEQ(0.0f, bb::servoPhysicalDeg(0.0f, 1, 0.0f));
    ASSERT_DEQ(10.0f, bb::servoPhysicalDeg(10.0f, 1, 0.0f));
    ASSERT_DEQ(-10.0f, bb::servoPhysicalDeg(10.0f, -1, 0.0f));  // ters yon
    TEST_ASSERT_FLOAT_WITHIN(1e-4f, 5.0f + 50.0f / per, bb::servoPhysicalDeg(5.0f, 1, 50.0f));
    TEST_ASSERT_FLOAT_WITHIN(1e-4f, -5.0f + 50.0f / per, bb::servoPhysicalDeg(5.0f, -1, 50.0f));
    TEST_ASSERT_FLOAT_WITHIN(1e-4f, -100.0f / per, bb::servoPhysicalDeg(0.0f, 1, -100.0f));  // IDLE'da trim
    ASSERT_DEQ(30.0f, bb::servoPhysicalDeg(29.0f, 1, 100.0f));     // 29 + 9 -> 30'a kirpilir
    ASSERT_DEQ(-30.0f, bb::servoPhysicalDeg(-30.0f, 1, -100.0f));  // -30 - 9 -> -30'a kirpilir
    ASSERT_DEQ(0.0f, bb::servoPhysicalDeg(NAN, 1, 0.0f));          // NaN -> merkez
}

int main() {
    UNITY_BEGIN();
    RUN_TEST(test_pid_defaults);
    RUN_TEST(test_band_default_is_15);
    RUN_TEST(test_band_inside_p_zero_edge_inclusive_outside_shifted);
    RUN_TEST(test_band_zero_is_legacy);
    RUN_TEST(test_band_integrator_frozen_inside_not_cleared);
    RUN_TEST(test_band_derivative_works_inside);
    RUN_TEST(test_band_state_mode);
    RUN_TEST(test_band_set_band_rejects_invalid);
    RUN_TEST(test_parse_tol);
    RUN_TEST(test_parse_slew_ulim);
    RUN_TEST(test_pid_p_only);
    RUN_TEST(test_pid_output_clamped);
    RUN_TEST(test_pid_no_derivative_kick);
    RUN_TEST(test_pid_no_derivative_spike_on_first_step);
    RUN_TEST(test_pid_derivative_opposes_measurement_motion);
    RUN_TEST(test_pid_anti_windup);
    RUN_TEST(test_pid_reset_clears_state);
    RUN_TEST(test_pid_rejects_bad_gains);
    RUN_TEST(test_pid_init_validates);
    RUN_TEST(test_pid_parity_with_python);
    RUN_TEST(test_pid_nonfinite_input_is_skipped);
    RUN_TEST(test_pid_overflow_does_not_poison);
    RUN_TEST(test_pid_ki_zero_clears_stale_integrator);
    RUN_TEST(test_signal_step);
    RUN_TEST(test_signal_ramp_slope_and_hold);
    RUN_TEST(test_signal_ramp_negative_slope_and_amp);
    RUN_TEST(test_signal_sine_peaks);
    RUN_TEST(test_signal_square_halves);
    RUN_TEST(test_signal_clamped_to_limit);
    RUN_TEST(test_signal_finite_for_huge_t);
    RUN_TEST(test_signal_rejects_invalid);
    RUN_TEST(test_signal_parity_with_python);
    RUN_TEST(test_parse_gain_basic);
    RUN_TEST(test_parse_rejects_with_reasons);
    RUN_TEST(test_parse_long_lines);
    RUN_TEST(test_parse_line_endings);
    RUN_TEST(test_parse_values);
    RUN_TEST(test_command_replies_match_python_fake);
    RUN_TEST(test_format_float_shortest);
    RUN_TEST(test_format_float_rejects_bad);
    RUN_TEST(test_format_telemetry_matches_python);
    RUN_TEST(test_format_fusion_line);
    RUN_TEST(test_format_raw_ack_error);
    RUN_TEST(test_state_names);
    RUN_TEST(test_parse_v2_commands_ok);
    RUN_TEST(test_parse_v2_error_reasons);
    RUN_TEST(test_format_v2_lines);
    RUN_TEST(test_crc32_known_vector);
    RUN_TEST(test_settings_defaults);
    RUN_TEST(test_settings_roundtrip);
    RUN_TEST(test_settings_src_roundtrip_and_cal_bit_packing);
    RUN_TEST(test_settings_v1_record_loads_valid_with_src_zero);
    RUN_TEST(test_settings_validity_v21_rules);
    RUN_TEST(test_settings_rejects_corruption_and_defaults);
    RUN_TEST(test_settings_rejects_version_mismatch_with_valid_crc);
    RUN_TEST(test_settings_rejects_invalid_values_with_valid_crc);
    RUN_TEST(test_servo_physical_deg);
    return UNITY_END();
}
