// Donanim kabugunun saf (Wire/Arduino'suz) parcalari: UpperFilter.h, ServoMap.h, AdsRaw.h, config.h (Task 13b).
// main.cpp bunlari yalnizca donanima baglar; burada native Unity ile dogrulanir.
#include <math.h>
#include <stdint.h>
#include <string.h>

#include <unity.h>

#include "AdsRaw.h"
#include "Device.h"
#include "UpperFilter.h"
#include "ServoMap.h"
#include "config.h"

void setUp() {}
void tearDown() {}

// ---------------------------------------------------------------- config.h <-> cihaz cekirdegi tutarliligi
static_assert(cfg::TS_MS == bb::kTsMs, "TS_MS cihazin t_ms adimiyla ayni olmali");
static_assert(cfg::SERVO_LIMIT_DEG == bb::kDefaultULimitDeg, "servo siniri PID u siniriyla ayni olmali");
static_assert(cfg::BEAM_LEN_MM == bb::kDefaultBeamLenMm, "Device varsayilan kiris boyu ile ayni");
static_assert(cfg::TS_MS % cfg::SAMPLE_MS == 0 && cfg::UPPER_WINDOW == 2 * cfg::TS_MS / cfg::SAMPLE_MS,
              "pencere = 2 tick'lik ornek");
static_assert(cfg::UPPER_WINDOW % 2 == 0 && (cfg::UPPER_WINDOW / 2) * cfg::SAMPLE_MS == 10, "cift araligi 10 ms");
static_assert(cfg::SAMPLE_MS * cfg::ADS_SPS > 1000, "ornekler arasi > bir ADS donusum suresi (860 SPS = 1,163 ms)");
static_assert(cfg::SERVO_PWM_BITS >= 14, "LEDC >= 14 bit");

void test_pin_map_matches_wiring_doc() {  // docs/mekanik/kablolama.md Sec. 1.1
    TEST_ASSERT_EQUAL_UINT8(21, cfg::PIN_I2C_SDA);
    TEST_ASSERT_EQUAL_UINT8(22, cfg::PIN_I2C_SCL);
    TEST_ASSERT_EQUAL_UINT8(18, cfg::PIN_SERVO);
    TEST_ASSERT_EQUAL_UINT8(13, cfg::PIN_SERVO_ALT);
    TEST_ASSERT_EQUAL_UINT8(19, cfg::PIN_TOF_XSHUT);
    TEST_ASSERT_EQUAL_UINT32(400000, cfg::I2C_CLOCK_HZ);
    TEST_ASSERT_EQUAL_UINT8(0x48, cfg::ADS_ADDR);
    TEST_ASSERT_EQUAL_UINT8(0x29, cfg::TOF_ADDR);
    TEST_ASSERT_EQUAL_UINT32(230400, cfg::SERIAL_BAUD);
    TEST_ASSERT_EQUAL_FLOAT(30.0f, cfg::SERVO_LIMIT_DEG);
    TEST_ASSERT_EQUAL_FLOAT(500.0f, cfg::BEAM_LEN_MM);
}

// ---------------------------------------------------------------- UpperFilter (50 Hz centikli ust zarf, pencere 10)
using Filter = bb::UpperFilter<10>;
static constexpr int16_t kNoBall = -32768;

static void pushAll(Filter& f, const int16_t* v, int n) {
    for (int i = 0; i < n; ++i) f.push(v[i]);
}

void test_upper_pairs_second_largest() {
    Filter f;
    const int16_t v[10] = {100, 200, 300, 400, 500, 110, 210, 310, 410, 510};  // ciftler 105 205 305 405 505
    pushAll(f, v, 10);
    int16_t u = -1;
    TEST_ASSERT_TRUE(f.getUpper(&u, 3));
    TEST_ASSERT_EQUAL_INT16(405, u);
}

void test_upper_single_upward_spike_is_rejected() {
    Filter f;
    const int16_t v[10] = {1000, 1001, 999, 1002, 32767, 1000, 1001, 999, 1002, 32767};
    pushAll(f, v, 10);
    int16_t u = 0;
    TEST_ASSERT_TRUE(f.getUpper(&u, 3));
    TEST_ASSERT_EQUAL_INT16(1002, u);
}

void test_upper_mains_50hz_sine_is_notched_out() {
    const double kPi = 3.14159265358979323846;
    const double phases[] = {0.0, 0.7, 1.9, 3.1, 4.4, 5.9};
    for (double ph : phases) {
        Filter f;
        for (int k = 0; k < 60; ++k) {
            const double t = 0.002 * k;  // 2 ms ornekleme
            f.push(static_cast<int16_t>(lround(5000.0 + 500.0 * sin(2.0 * kPi * 50.0 * t + ph))));
            if (k < 9) continue;  // pencere dolana kadar
            int16_t u = 0;
            TEST_ASSERT_TRUE(f.getUpper(&u, 3));
            TEST_ASSERT_INT16_WITHIN(5, 5000, u);
        }
    }
}

void test_upper_noball_never_averaged_with_contact() {
    Filter f;
    for (int k = 0; k < 60; ++k) {
        f.push((k % 2 == 0) ? 20000 : kNoBall);  // her cift (i, i+5) bir temasli + bir no-ball
        int16_t u = 0;
        if (f.getUpper(&u, 3)) TEST_ASSERT_TRUE(u == 20000 || bb::ads::isNoBall(u));
    }
    // ayni deneme, iki farkli temas degeri: ortalama (~ -6000 / 5000) hicbir zaman cikmaz
    Filter g;
    for (int k = 0; k < 60; ++k) {
        g.push((k % 3 == 0) ? kNoBall : 10000);
        int16_t u = 0;
        if (g.getUpper(&u, 3)) TEST_ASSERT_TRUE(u == 10000 || bb::ads::isNoBall(u));
    }
}

void test_upper_ball_lift_detected_within_one_tick() {
    Filter f;
    for (int i = 0; i < 10; ++i) f.push(20000);
    int16_t u = 0;
    TEST_ASSERT_TRUE(f.getUpper(&u, 3));
    TEST_ASSERT_EQUAL_INT16(20000, u);
    for (int i = 0; i < 5; ++i) f.push(kNoBall);  // 5 yeni ornek = 1 tick
    TEST_ASSERT_TRUE(f.getUpper(&u, 3));
    TEST_ASSERT_TRUE(bb::ads::isNoBall(u));
}

void test_upper_all_missing_is_none_not_noball() {
    Filter f;
    int16_t u = 99;
    for (int i = 0; i < 10; ++i) f.push(20000);
    for (int i = 0; i < 10; ++i) f.pushMissing();
    TEST_ASSERT_FALSE(f.getUpper(&u, 3));
    Filter g;
    for (int i = 0; i < 5; ++i) g.push(kNoBall);
    for (int i = 0; i < 5; ++i) g.pushMissing();  // en yeni 5 I2C-eksik: no-ball'a cevrilmez
    TEST_ASSERT_FALSE(g.getUpper(&u, 3));
}

void test_upper_fallback_uses_newest_five_not_slot_order() {
    Filter f;
    for (int i = 0; i < 7; ++i) f.pushMissing();  // head_ ortada: slotlar 0..4 en yeni 5 DEGIL
    const int16_t v[3] = {10, 50, 30};
    pushAll(f, v, 3);
    // en yeni 5 = 2 eksik + 10 50 30 -> 3 temasli, ikinci en buyuk 30; cift yok
    int16_t u = 0;
    TEST_ASSERT_TRUE(f.getUpper(&u, 3));
    TEST_ASSERT_EQUAL_INT16(30, u);
}

void test_upper_fallback_two_contacts_enough_among_noball() {
    Filter f;
    for (int i = 0; i < 5; ++i) f.pushMissing();
    f.push(kNoBall);
    f.push(kNoBall);
    f.push(kNoBall);
    f.push(10);
    f.push(40);  // en yeni 5: 3 no-ball + 2 temasli -> temas degeri (ikinci en buyuk = 10)
    int16_t u = 0;
    TEST_ASSERT_TRUE(f.getUpper(&u, 3));
    TEST_ASSERT_EQUAL_INT16(10, u);
}

void test_upper_fallback_one_contact_four_noball_is_noball() {
    Filter f;
    for (int i = 0; i < 4; ++i) f.push(kNoBall);
    f.push(20000);
    int16_t u = 0;
    TEST_ASSERT_TRUE(f.getUpper(&u, 3));
    TEST_ASSERT_TRUE(bb::ads::isNoBall(u));
}

void test_upper_fallback_one_contact_two_missing_is_none() {
    Filter f;
    for (int i = 0; i < 4; ++i) f.pushMissing();
    f.push(20000);  // 1 temasli, no-ball yok: (1+0) < 3
    int16_t u = 0;
    TEST_ASSERT_FALSE(f.getUpper(&u, 3));
}

void test_upper_alternating_contact_noball_always_measures() {
    Filter f;
    for (int k = 0; k < 60; ++k) {
        f.push((k % 2 == 0) ? 20000 : kNoBall);
        if (k < 4) continue;
        int16_t u = 0;
        TEST_ASSERT_TRUE(f.getUpper(&u, 3));
        TEST_ASSERT_TRUE(u == 20000 || bb::ads::isNoBall(u));
    }
}

void test_upper_partial_window_needs_min_valid() {
    Filter f;
    int16_t u = 0;
    TEST_ASSERT_FALSE(f.getUpper(&u, 3));  // bos
    f.push(10);
    TEST_ASSERT_FALSE(f.getUpper(&u, 3));  // 1 temasli
    f.push(20);
    TEST_ASSERT_TRUE(f.getUpper(&u, 3));  // 2 temasli yeter
    TEST_ASSERT_EQUAL_INT16(10, u);
}

void test_upper_missing_in_pair_drops_that_pair() {
    Filter f;
    const int16_t a[5] = {100, 200, 300, 400, 500};
    pushAll(f, a, 5);
    f.pushMissing();  // (100, eksik) -> gecersiz cift
    f.push(210);
    f.push(310);
    f.push(410);
    f.push(510);  // ciftler: -, 205 305 405 505 -> ikinci en buyuk 405
    int16_t u = 0;
    TEST_ASSERT_TRUE(f.getUpper(&u, 3));
    TEST_ASSERT_EQUAL_INT16(405, u);
}

void test_upper_window_slides_drops_oldest() {
    Filter f;
    for (int i = 0; i < 10; ++i) f.push(100);
    for (int i = 0; i < 10; ++i) f.push(300);
    int16_t u = 0;
    TEST_ASSERT_TRUE(f.getUpper(&u, 3));
    TEST_ASSERT_EQUAL_INT16(300, u);
}

void test_upper_reset_clears_window() {
    Filter f;
    for (int i = 0; i < 10; ++i) f.push(static_cast<int16_t>(i));
    f.reset();
    int16_t u = 99;
    TEST_ASSERT_FALSE(f.getUpper(&u, 3));
}

// ---------------------------------------------------------------- AdsRaw
void test_ads_config_word() {
    // MUX=000 (A0-A1), PGA=011 (+-1,024 V), MODE=0 (surekli), DR=111 (860 SPS), COMP_QUE=11 (kapali), OS=0.
    TEST_ASSERT_EQUAL_HEX16(0x06E3, bb::ads::configWord());
    const uint16_t w = bb::ads::configWord();
    TEST_ASSERT_EQUAL_UINT16(0, (w >> 15) & 1);  // OS
    TEST_ASSERT_EQUAL_UINT16(0, (w >> 12) & 7);  // MUX
    TEST_ASSERT_EQUAL_UINT16(3, (w >> 9) & 7);   // PGA
    TEST_ASSERT_EQUAL_UINT16(0, (w >> 8) & 1);   // MODE
    TEST_ASSERT_EQUAL_UINT16(7, (w >> 5) & 7);   // DR
    TEST_ASSERT_EQUAL_UINT16(3, w & 3);          // COMP_QUE
}

void test_ads_pga_table_and_config_consistency() {
    const float fsr[6] = {6.144f, 4.096f, 2.048f, 1.024f, 0.512f, 0.256f};
    for (uint8_t b = 0; b < 6; ++b) TEST_ASSERT_EQUAL_FLOAT(fsr[b], bb::ads::fsrForPgaBits(b));
    TEST_ASSERT_EQUAL_FLOAT(1.024f, cfg::ADS_PGA_FSR_V);
    TEST_ASSERT_EQUAL_FLOAT(cfg::ADS_PGA_FSR_V, bb::ads::fsrForPgaBits(cfg::ADS_PGA_BITS));
}

void test_ads_raw_from_bytes_is_signed_big_endian() {
    TEST_ASSERT_EQUAL_INT16(-32768, bb::ads::rawFromBytes(0x80, 0x00));
    TEST_ASSERT_EQUAL_INT16(32767, bb::ads::rawFromBytes(0x7F, 0xFF));
    TEST_ASSERT_EQUAL_INT16(-1, bb::ads::rawFromBytes(0xFF, 0xFF));
    TEST_ASSERT_EQUAL_INT16(0x1234, bb::ads::rawFromBytes(0x12, 0x34));
}

void test_ads_protocol_offset() {  // R17
    TEST_ASSERT_EQUAL_UINT16(0, bb::ads::toProtocolAdc(-32768));
    TEST_ASSERT_EQUAL_UINT16(32767, bb::ads::toProtocolAdc(-1));
    TEST_ASSERT_EQUAL_UINT16(32768, bb::ads::toProtocolAdc(0));
    TEST_ASSERT_EQUAL_UINT16(65535, bb::ads::toProtocolAdc(32767));
}

void test_ads_noball_threshold() {
    // R28: esik -0,25 V ~ -8000 sayim (FSR 1,024 V = 32768 sayim); gercek top araligi fark >= ~0 V.
    TEST_ASSERT_EQUAL_INT16(-8000, cfg::ADS_NOBALL_RAW_MAX);
    TEST_ASSERT_TRUE(bb::ads::isNoBall(cfg::ADS_NEG_SAT_RAW));  // -32768: tam doygunluk
    TEST_ASSERT_TRUE(bb::ads::isNoBall(-20000));
    TEST_ASSERT_TRUE(bb::ads::isNoBall(-19200));  // ~ -0,6 V: ADS giris empedansi nedeniyle doymayan temas kaybi
    TEST_ASSERT_TRUE(bb::ads::isNoBall(-8001));
    TEST_ASSERT_TRUE(bb::ads::isNoBall(-8000));
    TEST_ASSERT_FALSE(bb::ads::isNoBall(-7999));
    TEST_ASSERT_FALSE(bb::ads::isNoBall(-1));
    TEST_ASSERT_FALSE(bb::ads::isNoBall(0));
    TEST_ASSERT_FALSE(bb::ads::isNoBall(14000));  // ~ +0,44 V: ust uc
    TEST_ASSERT_FALSE(bb::ads::isNoBall(32767));
}

void test_measurement_noball_boundary() {
    TEST_ASSERT_FALSE(bb::ads::measurementFromUpper(true, -8000).valid);
    TEST_ASSERT_FALSE(bb::ads::measurementFromUpper(true, -19200).valid);
    const bb::Measurement ok = bb::ads::measurementFromUpper(true, -7999);
    TEST_ASSERT_TRUE(ok.valid);
    TEST_ASSERT_EQUAL_UINT16(24769, ok.adc);
    TEST_ASSERT_TRUE(bb::ads::measurementFromUpper(true, 0).valid);
}

struct StrSink : bb::Sink {
    char last[96] = "";
    int n = 0;
    void write(const char* d, size_t len) override {
        TEST_ASSERT_TRUE(len < sizeof last);
        memcpy(last, d, len);
        last[len] = '\0';
        ++n;
    }
};

void test_measurement_from_upper_drives_device_raw_line() {
    bb::Device dev(cfg::BEAM_LEN_MM);
    StrSink s;
    dev.onLine("RAW,1", s);
    TEST_ASSERT_EQUAL_STRING("A,RAW\n", s.last);

    dev.tick(1, bb::ads::measurementFromUpper(true, 0), s);
    TEST_ASSERT_EQUAL_STRING("R,10,32768\n", s.last);
    dev.tick(2, bb::ads::measurementFromUpper(true, 12000), s);
    TEST_ASSERT_EQUAL_STRING("R,20,44768\n", s.last);
    dev.tick(3, bb::ads::measurementFromUpper(true, -32768), s);  // temas kaybi: top yok -> adc 0
    TEST_ASSERT_EQUAL_STRING("R,30,0\n", s.last);
    dev.tick(4, bb::ads::measurementFromUpper(false, 12345), s);  // ust zarf yok (I2C hatasi): top yok
    TEST_ASSERT_EQUAL_STRING("R,40,0\n", s.last);
}

void test_measurement_negative_saturation_gives_noball_fault_in_open() {
    bb::Device dev(cfg::BEAM_LEN_MM);
    StrSink s;
    dev.onLine("ANG,5", s);
    float u = dev.tick(1, bb::ads::measurementFromUpper(true, 100), s);
    TEST_ASSERT_EQUAL_FLOAT(5.0f, u);
    u = dev.tick(2, bb::ads::measurementFromUpper(true, -32768), s);
    TEST_ASSERT_EQUAL_FLOAT(0.0f, u);
    TEST_ASSERT_NOT_NULL(strstr(s.last, "FAULT_NOBALL"));
}

void test_measurement_placeholder_pos_is_finite_zero() {
    const bb::Measurement m = bb::ads::measurementFromUpper(true, 500);
    TEST_ASSERT_TRUE(m.valid);
    TEST_ASSERT_EQUAL_UINT16(33268, m.adc);
    TEST_ASSERT_EQUAL_FLOAT(0.0f, m.pos_mm);
    const bb::Measurement n = bb::ads::measurementFromUpper(false, 500);
    TEST_ASSERT_FALSE(n.valid);
    TEST_ASSERT_EQUAL_UINT16(0, n.adc);
}

// ---------------------------------------------------------------- ServoMap
void test_servo_center_and_limits() {
    TEST_ASSERT_FLOAT_WITHIN(1e-3f, 1500.0f, bb::servoPulseUs(0.0f));
    const float span = 30.0f * cfg::SERVO_US_PER_DEG;
    TEST_ASSERT_FLOAT_WITHIN(1e-2f, 1500.0f + span, bb::servoPulseUs(30.0f));
    TEST_ASSERT_FLOAT_WITHIN(1e-2f, 1500.0f - span, bb::servoPulseUs(-30.0f));
    TEST_ASSERT_FLOAT_WITHIN(1e-2f, 1500.0f + 10.0f * cfg::SERVO_US_PER_DEG, bb::servoPulseUs(10.0f));
}

void test_servo_angle_clamped_to_limit() {
    TEST_ASSERT_EQUAL_FLOAT(30.0f, bb::servoClampDeg(45.0f));
    TEST_ASSERT_EQUAL_FLOAT(-30.0f, bb::servoClampDeg(-1000.0f));
    TEST_ASSERT_EQUAL_FLOAT(12.5f, bb::servoClampDeg(12.5f));
    TEST_ASSERT_EQUAL_FLOAT(30.0f, bb::servoClampDeg(INFINITY));
    TEST_ASSERT_EQUAL_FLOAT(-30.0f, bb::servoClampDeg(-INFINITY));
    TEST_ASSERT_EQUAL_FLOAT(0.0f, bb::servoClampDeg(NAN));  // NaN -> merkez (guvenli)
    TEST_ASSERT_FLOAT_WITHIN(1e-3f, 1500.0f, bb::servoPulseUs(NAN));
    TEST_ASSERT_FLOAT_WITHIN(1e-2f, bb::servoPulseUs(30.0f), bb::servoPulseUs(90.0f));
}

void test_servo_pulse_always_in_safe_range_and_monotonic() {
    float prev = -1.0f;
    for (float a = -200.0f; a <= 200.0f; a += 0.25f) {
        const float us = bb::servoPulseUs(a);
        TEST_ASSERT_TRUE(us >= cfg::SERVO_US_MIN && us <= cfg::SERVO_US_MAX);
        TEST_ASSERT_TRUE(us >= prev);
        prev = us;
    }
}

void test_servo_duty_16bit_50hz() {
    // duty = us * 2^16 / 20000, en yakina yuvarlanir
    TEST_ASSERT_EQUAL_UINT32(4915, bb::servoDuty(1500.0f));  // 4915,2
    TEST_ASSERT_EQUAL_UINT32(3277, bb::servoDuty(1000.0f));  // 3276,8
    TEST_ASSERT_EQUAL_UINT32(6554, bb::servoDuty(2000.0f));  // 6553,6
    // 0 derece komutu merkez duty'si
    TEST_ASSERT_EQUAL_UINT32(4915, bb::servoDuty(bb::servoPulseUs(0.0f)));
    TEST_ASSERT_TRUE(bb::servoDuty(1501.0f) > bb::servoDuty(1500.0f));  // adim ~0,3 us
}

void test_servo_duty_never_exceeds_period() {
    TEST_ASSERT_TRUE(bb::servoDuty(1e9f) <= (1u << cfg::SERVO_PWM_BITS) - 1u);
    TEST_ASSERT_EQUAL_UINT32(bb::servoDuty(cfg::SERVO_US_MIN), bb::servoDuty(-5.0f));
    TEST_ASSERT_EQUAL_UINT32(bb::servoDuty(cfg::SERVO_US_CENTER), bb::servoDuty(NAN));
}

void test_slew_step() {
    TEST_ASSERT_EQUAL_FLOAT(3.0f, bb::slewStep(0.0f, 30.0f, 3.0f));
    TEST_ASSERT_EQUAL_FLOAT(-3.0f, bb::slewStep(0.0f, -30.0f, 3.0f));
    TEST_ASSERT_EQUAL_FLOAT(2.0f, bb::slewStep(0.0f, 2.0f, 3.0f));
    TEST_ASSERT_EQUAL_FLOAT(7.0f, bb::slewStep(10.0f, 7.0f, 3.0f));
    TEST_ASSERT_EQUAL_FLOAT(7.5f, bb::slewStep(10.0f, 0.0f, 2.5f));
    TEST_ASSERT_EQUAL_FLOAT(10.0f, bb::slewStep(10.0f, NAN, 3.0f));  // anlamsiz hedef: tut
    // 100 Hz'te 120 derece/s = 1,2 derece/tick (tezgah 2026-12-02: 300 sert, bilye sekiyor)
    TEST_ASSERT_EQUAL_FLOAT(1.2f, cfg::SERVO_RATE_DEG_S * cfg::TS_MS / 1000.0f);
}

int main(int, char**) {
    UNITY_BEGIN();
    RUN_TEST(test_pin_map_matches_wiring_doc);
    RUN_TEST(test_upper_pairs_second_largest);
    RUN_TEST(test_upper_single_upward_spike_is_rejected);
    RUN_TEST(test_upper_mains_50hz_sine_is_notched_out);
    RUN_TEST(test_upper_noball_never_averaged_with_contact);
    RUN_TEST(test_upper_ball_lift_detected_within_one_tick);
    RUN_TEST(test_upper_all_missing_is_none_not_noball);
    RUN_TEST(test_upper_fallback_uses_newest_five_not_slot_order);
    RUN_TEST(test_upper_fallback_two_contacts_enough_among_noball);
    RUN_TEST(test_upper_fallback_one_contact_four_noball_is_noball);
    RUN_TEST(test_upper_fallback_one_contact_two_missing_is_none);
    RUN_TEST(test_upper_alternating_contact_noball_always_measures);
    RUN_TEST(test_upper_partial_window_needs_min_valid);
    RUN_TEST(test_upper_missing_in_pair_drops_that_pair);
    RUN_TEST(test_upper_window_slides_drops_oldest);
    RUN_TEST(test_upper_reset_clears_window);
    RUN_TEST(test_ads_config_word);
    RUN_TEST(test_ads_pga_table_and_config_consistency);
    RUN_TEST(test_ads_raw_from_bytes_is_signed_big_endian);
    RUN_TEST(test_ads_protocol_offset);
    RUN_TEST(test_ads_noball_threshold);
    RUN_TEST(test_measurement_noball_boundary);
    RUN_TEST(test_measurement_from_upper_drives_device_raw_line);
    RUN_TEST(test_measurement_negative_saturation_gives_noball_fault_in_open);
    RUN_TEST(test_measurement_placeholder_pos_is_finite_zero);
    RUN_TEST(test_servo_center_and_limits);
    RUN_TEST(test_servo_angle_clamped_to_limit);
    RUN_TEST(test_servo_pulse_always_in_safe_range_and_monotonic);
    RUN_TEST(test_servo_duty_16bit_50hz);
    RUN_TEST(test_servo_duty_never_exceeds_period);
    RUN_TEST(test_slew_step);
    return UNITY_END();
}
