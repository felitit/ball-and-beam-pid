// ToF / fuzyon durum gozlemleyicisi (ballbeam/observer.py TofObserver'in C++ ikizi, float).
// Durumlar z = [x (mm), v (mm/s), phi (derece), x(k-1) .. x(k-D)] (D = kObsDelayTicks): ToF olcumu ~D tick
// gecikmeli kabul edilir; yenilik y - x(k-D). Kazanclar tools/design_tof_observer.py ile uretilir (ObserverGains.h);
// matris tersi yok, yalniz sabit kazanc. Servo komutu +-30 kirpilir ve hiz siniriyla (3 derece/tick) uygulanir.
// Tick sirasi: correct() (yeni olcum varsa) -> x()/v() -> kontrol -> advance(u).
#pragma once

#include <math.h>
#include <stdint.h>

#include "ObserverGains.h"

#if defined(__FAST_MATH__)
#error "-ffast-math kapali olmali: isfinite korumalari silinir."
#endif

namespace bb {

constexpr uint8_t kUsedTof = 1;
constexpr uint8_t kUsedWire = 2;
constexpr float kObsULimitDeg = 30.0f;
// Tele kurulma (ilk / yeniden) uzlasiyla (observer.py WIRE_* ikizi): son kWireHist tel orneginden (kWireConsensusWindow
// correct() icindekiler) en buyuk kWireConsensusN tanesinin yayilimi <= kWireConsensusMm ise medyanlarina. Direncli temas
// A0'i yalniz GND'ye ceker (hatali ornek gercegin altinda); tahminin USTUNDE tutarli uclu = kesin kanit, hemen kurulur.
constexpr int kWireHist = 15;
constexpr int kWireConsensusN = 2;
constexpr float kWireConsensusMm = 25.0f;
constexpr uint32_t kWireConsensusWindow = 50;
// Tel yenilik kapisi asimetrik (observer.py WIRE_GATE_MM / WIRE_GATE_DOWN_MM ikizi): iw = y_wire - x_hat icin kabul
// -kWireGateDownMm <= iw <= +kWireGateMm (yukari kWireGateMm ObserverGains.h'tan). Direncli temas A0'i yalniz asagi ceker.
// Kapi ADC yonunde uygulanir: wire_inv (tel_k < 0) ise iw = x_hat - y_wire, degilse y_wire - x_hat; "asagi" = dusuk ADC.
constexpr float kWireGateDownMm = 8.0f;

class Observer {
public:
    Observer() { reset(); }

    void reset() {
        for (int i = 0; i < kObsN; ++i) z_[i] = 0.0f;
        servo_ = 0.0f;
        wire_rej_ = 0;
        calls_ = 0;
        hist_n_ = 0;
        init_ = false;
    }

    bool initialized() const { return init_; }
    float x() const { return z_[0]; }
    float v() const { return z_[1]; }

    // fusion=false: yalniz ToF modeli (tel yok sayilir). wire_inv: tel_k < 0 (kapi ve uzlasi ADC yonunde).
    // Doner: kullanilan olcum maskesi (kUsedTof | kUsedWire).
    uint8_t correct(bool fusion, bool has_tof, float y_tof, bool has_wire, float y_wire, bool wire_inv = false) {
        ++calls_;
        if (fusion && has_wire) pushWire(y_wire);
        if (has_tof && (!init_ || fabsf(y_tof - z_[kObsN - 1]) > kObsGateMm)) {
            initAt(y_tof);
            return kUsedTof;
        }
        if (!init_) {
            float yc = 0.0f;
            if (!(fusion && has_wire) || !wireConsensus(&yc, wire_inv)) return 0;
            initAt(yc);
            return kUsedWire;
        }
        bool use_w = false;
        if (fusion && has_wire) {
            const float iw_adc = wire_inv ? z_[0] - y_wire : y_wire - z_[0];  // ADC yonunde yenilik
            if (iw_adc >= -kWireGateDownMm && iw_adc <= kWireGateMm) {
                use_w = true;
                wire_rej_ = 0;
            } else {
                float yc = 0.0f;
                ++wire_rej_;
                const bool have = wireConsensus(&yc, wire_inv);
                const bool above = have && (wire_inv ? yc < z_[0] - kWireGateMm : yc > z_[0] + kWireGateMm);  // ADC yonunde ustte tutarli: kesin kanit
                if (have && (above || wire_rej_ >= kWireReacquireTicks)) {  // tele yeniden kur
                    wire_rej_ = 0;
                    initAt(yc);
                    return kUsedWire;
                }
            }
        } else {
            wire_rej_ = 0;
        }
        float next[kObsN];
        if (has_tof && use_w) {
            const float it = y_tof - z_[kObsN - 1], iw = y_wire - z_[0];
            for (int i = 0; i < kObsN; ++i) next[i] = z_[i] + kFusionGainBoth[i] * it + kFusionGainBoth[kObsN + i] * iw;
        } else if (has_tof) {
            const float it = y_tof - z_[kObsN - 1];
            for (int i = 0; i < kObsN; ++i) next[i] = z_[i] + kTofGain[i] * it;
        } else if (use_w) {
            const float iw = y_wire - z_[0];
            for (int i = 0; i < kObsN; ++i) next[i] = z_[i] + kFusionGainWire[i] * iw;
        } else {
            return 0;
        }
        for (int i = 0; i < kObsN; ++i) z_[i] = next[i];
        return static_cast<uint8_t>((has_tof ? kUsedTof : 0) | (use_w ? kUsedWire : 0));
    }

    // Komut u_deg (+-30 kirpilir), servo max_step_deg/tick ile yaklasir; durum bir tick ilerler.
    void advance(float u_deg, float max_step_deg) {
        if (!init_ || !isfinite(u_deg)) return;
        const float target = u_deg > kObsULimitDeg ? kObsULimitDeg : (u_deg < -kObsULimitDeg ? -kObsULimitDeg : u_deg);
        float d = target - servo_;
        d = d > max_step_deg ? max_step_deg : (d < -max_step_deg ? -max_step_deg : d);
        servo_ += d;
        float next[kObsN];
        for (int i = 0; i < 3; ++i)
            next[i] = kObsAd[3 * i] * z_[0] + kObsAd[3 * i + 1] * z_[1] + kObsAd[3 * i + 2] * z_[2] + kObsBd[i] * servo_;
        next[3] = z_[0];  // gecikme zinciri: yeni d1 = eski x, yeni dj = eski d(j-1)
        for (int i = 4; i < kObsN; ++i) next[i] = z_[i - 1];
        for (int i = 0; i < kObsN; ++i) z_[i] = next[i];
    }

private:
    void pushWire(float y) {
        if (hist_n_ == kWireHist) {
            for (int i = 1; i < kWireHist; ++i) hist_y_[i - 1] = hist_y_[i], hist_t_[i - 1] = hist_t_[i];
            --hist_n_;
        }
        hist_y_[hist_n_] = y;
        hist_t_[hist_n_] = calls_;
        ++hist_n_;
    }

    // Penceredeki orneklerin ADC yonunde en yuksek kWireConsensusN tanesi (wire_inv: en kucuk mm) tutarliysa medyanlari.
    bool wireConsensus(float* out, bool wire_inv) const {
        float s[kWireHist];
        int n = 0;
        for (int i = 0; i < hist_n_; ++i) {
            if (calls_ - hist_t_[i] >= kWireConsensusWindow) continue;
            int j = n++;
            while (j > 0 && (wire_inv ? s[j - 1] > hist_y_[i] : s[j - 1] < hist_y_[i])) s[j] = s[j - 1], --j;  // ADC'de azalan sira
            s[j] = hist_y_[i];
        }
        if (n < kWireConsensusN || fabsf(s[0] - s[kWireConsensusN - 1]) > kWireConsensusMm) return false;
        *out = s[kWireConsensusN / 2];
        return true;
    }

    void initAt(float y) {
        z_[0] = y;
        z_[1] = 0.0f;
        z_[2] = servo_;
        for (int i = 3; i < kObsN; ++i) z_[i] = y;
        init_ = true;
    }

    float z_[kObsN];
    float servo_ = 0.0f;
    int wire_rej_ = 0;
    uint32_t calls_ = 0;
    float hist_y_[kWireHist] = {};
    uint32_t hist_t_[kWireHist] = {};
    int hist_n_ = 0;
    bool init_ = false;
};

}  // namespace bb
