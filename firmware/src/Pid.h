// Ayrik PID (ballbeam/controller.py'nin C++ ikizi): hata mm, cikis servo derecesi.
// Donanim bagimliligi yok (Arduino.h yok); host'ta derlenir. Yigin/heap kullanmaz.
//
// Turev olcum uzerinden ve birinci derece suzgeclidir (d_tau); integrator kosulludur:
// cikis doymusken ve hata doymayi derinlestiriyorsa biriktirme durur.
//
// Tolerans bandi (olu bolge, band_mm; controller.DEFAULT_BAND_MM ikizi): |e| <= band iken oranti katkisi 0 ve
// integrator donar (sifirlanmaz); disinda e_eff = e - isaret(e)*band. Turev/hiz terimi bant icinde de calisir (fren).
// stepState'teki |e| <= kIntegralBandMm penceresi e_eff uzerinden uygulanir (|e_eff| <= 10); aksi halde band >= 10
// iken integrator hic birikmezdi. band 0 = eski davranis birebir.
//
// Python'dan bilincli sapmalar (yalniz uc durumda; sonlu girdide birebir ayni):
//  1. Sonlu olmayan ref/y: step() 0 dondurur ve durumu (integrator, suzgec, ilk-adim bayragi)
//     DEGISTIRMEZ; kalici NaN zehirlenmesi olmaz. (Arizalar zaten ust katmanda yakalanir.)
//  2. setGains(ki == 0): integrator sifirlanir. Python'da eski birikim sabit ofset olarak
//     kalir ve ki tekrar > 0 olunca geri sicrar.
//  3. Tasma (kazanc*girdi float'ta inf/NaN uretirse): tum durum reset() edilir, cikis 0.
#pragma once

#include <math.h>

#if defined(__FAST_MATH__)
#error "-ffast-math kapali olmali: isfinite korumalari silinir."
#endif

namespace bb {

constexpr float kDefaultKp = 0.5f;
constexpr float kDefaultKi = 0.0f;
constexpr float kDefaultKd = 0.3f;
constexpr float kDefaultDTau = 0.05f;
constexpr float kDefaultULimitDeg = 30.0f;
constexpr float kDefaultBandMm = 15.0f;  // tolerans bandi varsayilani (controller.DEFAULT_BAND_MM)
constexpr float kIntegralBandMm = 10.0f;  // stepState: integrator yalniz |hata| <= bu iken birikir (controller.INTEGRAL_BAND_MM)

class Pid {
public:
    // Gecersiz parametrede ok() false olur ve step() hep 0 dondurur (Python: ValueError).
    Pid(float kp, float ki, float kd, float ts, float u_limit_deg = kDefaultULimitDeg,
        float d_tau = kDefaultDTau) {
        ok_ = gainsValid(kp, ki, kd) && isfinite(ts) && ts > 0.0f && isfinite(u_limit_deg) &&
              u_limit_deg > 0.0f && isfinite(d_tau) && d_tau >= 0.0f;
        if (!ok_) return;
        kp_ = kp;
        ki_ = ki;
        kd_ = kd;
        ts_ = ts;
        u_limit_ = u_limit_deg;
        alpha_ = ts / (d_tau + ts);
        reset();
    }

    bool ok() const { return ok_; }
    float kp() const { return kp_; }
    float ki() const { return ki_; }
    float kd() const { return kd_; }

    float bandMm() const { return band_mm_; }

    float uLimitDeg() const { return u_limit_; }
    // Gecersizse (NaN/inf/<=0) false doner ve sinir degismez (controller.Pid.set_u_limit ikizi).
    bool setULimit(float u_limit_deg) {
        if (!isfinite(u_limit_deg) || u_limit_deg <= 0.0f) return false;
        u_limit_ = u_limit_deg;
        return true;
    }

    // Gecersizse (NaN/inf/negatif) false doner ve band degismez.
    bool setBand(float band_mm) {
        if (!isfinite(band_mm) || band_mm < 0.0f) return false;
        band_mm_ = band_mm;
        return true;
    }

    // Gecersizse (NaN/inf/negatif) false doner ve hicbir sey degismez.
    bool setGains(float kp, float ki, float kd) {
        if (!ok_ || !gainsValid(kp, ki, kd)) return false;
        kp_ = kp;
        ki_ = ki;
        kd_ = kd;
        if (ki == 0.0f) integ_ = 0.0f;
        return true;
    }

    void reset() {
        integ_ = 0.0f;
        y_f_ = 0.0f;
        first_ = true;
    }

    // Gozlemleyicili mod (ToF/fuzyon): konum ve hiz tahmini hazir, turev suzgeci yok; u = kp*(ref-x) - kd*v + integrator
    // (controller.Pid.step_state ikizi). Sonlu olmayan girdide 0 doner, durum degismez.
    float stepState(float ref_mm, float x_mm, float v_mm_s) {
        if (!ok_ || !isfinite(ref_mm) || !isfinite(x_mm) || !isfinite(v_mm_s)) return 0.0f;
        const float e_eff = deadZone(ref_mm - x_mm);
        const float p_d = kp_ * e_eff - kd_ * v_mm_s;
        const float u_pre = p_d + integ_;
        const bool pushing = (u_pre > u_limit_ && e_eff > 0.0f) || (u_pre < -u_limit_ && e_eff < 0.0f);
        if (!pushing && fabsf(e_eff) <= kIntegralBandMm) integ_ += ki_ * e_eff * ts_;
        const float u = p_d + integ_;
        if (!isfinite(u) || !isfinite(integ_)) {
            reset();
            return 0.0f;
        }
        return u > u_limit_ ? u_limit_ : (u < -u_limit_ ? -u_limit_ : u);
    }

    float step(float ref_mm, float y_mm) {
        if (!ok_ || !isfinite(ref_mm) || !isfinite(y_mm)) return 0.0f;
        const float e_eff = deadZone(ref_mm - y_mm);

        float d_meas;
        if (first_) {
            y_f_ = y_mm;
            d_meas = 0.0f;
            first_ = false;
        } else {
            const float y_prev = y_f_;
            y_f_ += alpha_ * (y_mm - y_f_);
            d_meas = (y_f_ - y_prev) / ts_;
        }

        const float p_d = kp_ * e_eff - kd_ * d_meas;
        const float u_pre = p_d + integ_;
        const bool pushing = (u_pre > u_limit_ && e_eff > 0.0f) || (u_pre < -u_limit_ && e_eff < 0.0f);
        if (!pushing) integ_ += ki_ * e_eff * ts_;

        const float u = p_d + integ_;
        if (!isfinite(u) || !isfinite(y_f_) || !isfinite(integ_)) {
            reset();
            return 0.0f;
        }
        return u > u_limit_ ? u_limit_ : (u < -u_limit_ ? -u_limit_ : u);
    }

private:
    // e - isaret(e)*band; |e| <= band ise 0.
    float deadZone(float e) const {
        const float mag = fabsf(e) - band_mm_;
        return mag > 0.0f ? copysignf(mag, e) : 0.0f;
    }

    static bool gainsValid(float kp, float ki, float kd) {
        return isfinite(kp) && kp >= 0.0f && isfinite(ki) && ki >= 0.0f && isfinite(kd) &&
               kd >= 0.0f;
    }

    bool ok_ = false;
    float kp_ = 0.0f, ki_ = 0.0f, kd_ = 0.0f;
    float ts_ = 0.01f, u_limit_ = kDefaultULimitDeg, alpha_ = 1.0f;
    float band_mm_ = kDefaultBandMm;
    float integ_ = 0.0f, y_f_ = 0.0f;
    bool first_ = true;
};

}  // namespace bb
