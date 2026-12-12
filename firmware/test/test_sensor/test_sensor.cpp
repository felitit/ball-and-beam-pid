// SensorShare.h (sensor gorevi <-> kontrol dongusu paylasimi, geri cekilme) native testleri.
#include <unity.h>

#include "SensorShare.h"

void setUp() {}
void tearDown() {}

using Box = bb::SensorMailbox<10>;

static void pushN(Box& b, int n, int16_t v, uint32_t t0_ms) {
    for (int i = 0; i < n; ++i) b.pushAds(true, v, t0_ms + 2u * i);
}

void test_upper_of_pair_averages() {
    Box b;
    const int16_t vals[] = {100, 200, 300, 400, 500, 110, 210, 310, 410, 510};  // ciftler 105 205 305 405 505
    for (int i = 0; i < 10; ++i) b.pushAds(true, vals[i], 2u * i);
    const bb::SensorSnapshot s = b.snapshot(20, 3);
    TEST_ASSERT_TRUE(s.have_upper);
    TEST_ASSERT_EQUAL_INT16(405, s.upper);  // ikinci en buyuk cift
}

void test_one_upward_spike_and_dropouts_do_not_move_estimate() {
    Box b;
    // ciftler: 25000, (32767+25005)/2=28886 sicrama, (-32768,25000) top-yok'lu cift atilir, 25010, 24990
    const int16_t vals[] = {25000, 32767, -32768, 25010, 24990, 25000, 25005, 25000, 25010, 24990};
    for (int i = 0; i < 10; ++i) b.pushAds(true, vals[i], 2u * i);
    TEST_ASSERT_EQUAL_INT16(25010, b.snapshot(20, 3).upper);
}

void test_old_samples_fall_out_of_window() {
    Box b;
    pushN(b, 10, 100, 0);
    pushN(b, 10, 200, 20);
    TEST_ASSERT_EQUAL_INT16(200, b.snapshot(40, 3).upper);
}

void test_noball_reported_and_missing_is_none() {
    Box b;
    pushN(b, 10, 20000, 0);
    for (int i = 0; i < 5; ++i) b.pushAds(true, -32768, 20 + 2 * i);  // top kalkti: 1 tick
    bb::SensorSnapshot s = b.snapshot(30, 3);
    TEST_ASSERT_TRUE(s.have_upper);
    TEST_ASSERT_TRUE(bb::ads::isNoBall(s.upper));
    for (int i = 0; i < 5; ++i) b.pushAds(false, 0, 30 + 2 * i);  // I2C eksik: no-ball'a cevrilmez
    TEST_ASSERT_FALSE(b.snapshot(40, 3).have_upper);
}

void test_missing_samples_need_min_valid() {
    Box b;
    b.pushAds(true, 7, 0);
    b.pushAds(false, 0, 2);
    b.pushAds(false, 0, 4);
    b.pushAds(false, 0, 6);
    b.pushAds(true, 8, 8);
    TEST_ASSERT_TRUE(b.snapshot(10, 3).have_upper);  // yedek yol: 2 temasli yeter (ikinci en buyuk 7)
    b.pushAds(false, 0, 9);
    b.pushAds(false, 0, 9);
    b.pushAds(false, 0, 9);
    b.pushAds(false, 0, 9);
    b.pushAds(true, 8, 9);
    TEST_ASSERT_FALSE(b.snapshot(10, 3).have_upper);  // 1 temasli, no-ball yok: < 3
    Box c;
    c.pushAds(true, 7, 0);
    c.pushAds(true, 8, 2);
    c.pushAds(false, 0, 4);
    c.pushAds(false, 0, 6);
    c.pushAds(false, 0, 8);
    b = c;
    b.pushAds(true, 9, 10);
    b.pushAds(true, 11, 12);
    TEST_ASSERT_TRUE(b.snapshot(14, 3).have_upper);  // (7,9) ve (8,11) = 2 gecerli cift
    TEST_ASSERT_EQUAL_INT16(8, b.snapshot(14, 3).upper);  // ciftler 8 ve 9 -> ikinci en buyuk 8
}

void test_stale_ads_measurement_invalid_after_two_ticks() {
    Box b;
    pushN(b, 10, 100, 0);  // son ornek t=18
    TEST_ASSERT_TRUE(b.snapshot(18 + bb::kAdsMaxAgeMs, 3).have_upper);       // tam 2 tick: gecerli
    TEST_ASSERT_FALSE(b.snapshot(18 + bb::kAdsMaxAgeMs + 1, 3).have_upper);  // > 2 tick: gecersiz
}

void test_never_sampled_is_invalid() {
    Box b;
    TEST_ASSERT_FALSE(b.snapshot(1000, 3).have_upper);
    TEST_ASSERT_FALSE(b.snapshot(1000, 3).ads_ok);
}

void test_sample_newer_than_now_is_not_stale() {
    Box b;
    pushN(b, 10, 100, 1000);  // gorev "now"dan sonra yazdi
    TEST_ASSERT_TRUE(b.snapshot(1009, 3).have_upper);
}

void test_flags_come_from_task() {
    Box b;
    b.setAdsOk(true);
    b.setTof(true, false, 0, 0);
    bb::SensorSnapshot s = b.snapshot(0, 3);
    TEST_ASSERT_TRUE(s.ads_ok);
    TEST_ASSERT_TRUE(s.tof_ok);
    TEST_ASSERT_FALSE(s.tof_valid);
    b.setAdsOk(false);
    TEST_ASSERT_FALSE(b.snapshot(0, 3).ads_ok);
}

void test_tof_valid_goes_stale() {
    Box b;
    b.setTof(true, true, 321, 1000);
    bb::SensorSnapshot s = b.snapshot(1000 + bb::kTofStaleMs, 3);
    TEST_ASSERT_TRUE(s.tof_valid);
    TEST_ASSERT_EQUAL_UINT16(321, s.tof_mm);
    TEST_ASSERT_FALSE(b.snapshot(1000 + bb::kTofStaleMs + 1, 3).tof_valid);
}

void test_tof_invalid_when_not_ok() {
    Box b;
    b.setTof(false, true, 321, 1000);
    TEST_ASSERT_FALSE(b.snapshot(1000, 3).tof_valid);
}

void test_backoff_doubles_to_cap_and_resets() {
    bb::Backoff bo(200, 1000);
    TEST_ASSERT_EQUAL_UINT32(200, bo.delayMs());
    bo.fail();
    TEST_ASSERT_EQUAL_UINT32(400, bo.delayMs());
    bo.fail();
    TEST_ASSERT_EQUAL_UINT32(800, bo.delayMs());
    bo.fail();
    TEST_ASSERT_EQUAL_UINT32(1000, bo.delayMs());
    bo.fail();
    TEST_ASSERT_EQUAL_UINT32(1000, bo.delayMs());
    bo.success();
    TEST_ASSERT_EQUAL_UINT32(200, bo.delayMs());
}

void test_backoff_due_handles_wraparound() {
    bb::Backoff bo(1000, 5000);
    bo.schedule(0xFFFFFF00u);  // sonraki deneme now + 1000 -> sarar
    TEST_ASSERT_FALSE(bo.due(0xFFFFFF00u));
    TEST_ASSERT_FALSE(bo.due(0xFFFFFF00u + 999u));
    TEST_ASSERT_TRUE(bo.due(0xFFFFFF00u + 1000u));
}

int main() {
    UNITY_BEGIN();
    RUN_TEST(test_upper_of_pair_averages);
    RUN_TEST(test_one_upward_spike_and_dropouts_do_not_move_estimate);
    RUN_TEST(test_old_samples_fall_out_of_window);
    RUN_TEST(test_noball_reported_and_missing_is_none);
    RUN_TEST(test_missing_samples_need_min_valid);
    RUN_TEST(test_stale_ads_measurement_invalid_after_two_ticks);
    RUN_TEST(test_never_sampled_is_invalid);
    RUN_TEST(test_sample_newer_than_now_is_not_stale);
    RUN_TEST(test_flags_come_from_task);
    RUN_TEST(test_tof_valid_goes_stale);
    RUN_TEST(test_tof_invalid_when_not_ok);
    RUN_TEST(test_backoff_doubles_to_cap_and_resets);
    RUN_TEST(test_backoff_due_handles_wraparound);
    return UNITY_END();
}
