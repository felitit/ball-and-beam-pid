// Sensor gorevi (cekirdek 0, tum I2C) <-> kontrol dongusu (cekirdek 1) paylasimi ve geri cekilme. Arduino/FreeRTOS yok:
// kilitleme main.cpp'dedir (portMUX kritik bolge; icerde yalniz kopyalama, ~1 us). Zamanlar ms (millis), sarmaya dayanikli.
#pragma once

#include <stddef.h>
#include <stdint.h>

#include "UpperFilter.h"
#include "config.h"

namespace bb {

constexpr uint32_t kAdsMaxAgeMs = 2 * cfg::TS_MS;  // son ADS ornegi 2 tick'ten eskiyse bu tick icin olcum yok
constexpr uint32_t kTofStaleMs = 150;              // son ToF okumasi bundan eskiyse gecersiz (butce ~33 ms)

// now - then, isaretli (then now'dan sonraysa 0): gorev kontrol dongusunden sonra yazmis olabilir.
inline uint32_t ageMs(uint32_t now, uint32_t then) {
    const int32_t d = static_cast<int32_t>(now - then);
    return d < 0 ? 0u : static_cast<uint32_t>(d);
}

struct SensorSnapshot {
    bool ads_ok = false;
    bool have_upper = false;
    int16_t upper = 0;  // 50 Hz centikli ust zarf (UpperFilter); ads::isNoBall(upper) ise top yok
    bool tof_ok = false;
    bool tof_valid = false;
    uint16_t tof_mm = 0;
    uint32_t tof_seq = 0;  // yeni ToF ornegi sayaci (degisim = bu tick'te yeni ornek; gozlemleyici duzeltmesi)
};

template <size_t N>
class SensorMailbox {
public:
    // Sensor gorevi: ADS ornegi (ok=false: I2C hatasi / hazir degil -> eksik ornek).
    void pushAds(bool ok, int16_t v, uint32_t now_ms) {
        if (ok) {
            upper_.push(v);
        } else {
            upper_.pushMissing();
        }
        last_ads_ms_ = now_ms;
        any_ads_ = true;
    }
    void setAdsOk(bool ok) { ads_ok_ = ok; }
    void setTof(bool ok, bool valid, uint16_t mm, uint32_t last_ms) {
        tof_ok_ = ok;
        tof_valid_ = valid;
        tof_mm_ = mm;
        if (valid && last_ms != tof_last_ms_) ++tof_seq_;
        tof_last_ms_ = last_ms;
    }

    // Kontrol dongusu: tek kopya, bekleme yok.
    SensorSnapshot snapshot(uint32_t now_ms, size_t min_valid) const {
        SensorSnapshot s;
        s.ads_ok = ads_ok_;
        int16_t up = 0;
        if (any_ads_ && ageMs(now_ms, last_ads_ms_) <= kAdsMaxAgeMs && upper_.getUpper(&up, min_valid)) {
            s.have_upper = true;
            s.upper = up;
        }
        s.tof_ok = tof_ok_;
        s.tof_mm = tof_mm_;
        s.tof_seq = tof_seq_;
        s.tof_valid = tof_ok_ && tof_valid_ && ageMs(now_ms, tof_last_ms_) <= kTofStaleMs;
        return s;
    }

private:
    UpperFilter<N> upper_;
    uint32_t last_ads_ms_ = 0;
    bool any_ads_ = false;
    bool ads_ok_ = false;
    bool tof_ok_ = false;
    bool tof_valid_ = false;
    uint16_t tof_mm_ = 0;
    uint32_t tof_last_ms_ = 0;
    uint32_t tof_seq_ = 0;
};

// Ussel geri cekilme: basarisizlikta bekleme min -> 2x -> ... -> max; basarida min'e doner.
class Backoff {
public:
    Backoff(uint32_t min_ms, uint32_t max_ms) : min_(min_ms), max_(max_ms), cur_(min_ms) {}
    uint32_t delayMs() const { return cur_; }
    void fail() { cur_ = (cur_ * 2 > max_) ? max_ : cur_ * 2; }
    void success() { cur_ = min_; }
    void schedule(uint32_t now_ms) { next_ = now_ms + cur_; }
    bool due(uint32_t now_ms) const { return static_cast<int32_t>(now_ms - next_) >= 0; }

private:
    uint32_t min_, max_, cur_;
    uint32_t next_ = 0;
};

}  // namespace bb
