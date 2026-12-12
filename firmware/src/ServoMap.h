// Servo aci -> darbe (us) -> LEDC duty, ve hiz sinirli adim. Saf fonksiyonlar (Arduino yok). Sabitler config.h.
//   aci kirpilir (+-SERVO_LIMIT_DEG; NaN -> 0), us = CENTER + PER_DEG * aci, us [MIN, MAX] araligina kirpilir,
//   duty = us * 2^BITS / (1e6 / PWM_HZ) en yakina yuvarlanir (16 bit @ 50 Hz: adim ~0,3 us).
#pragma once

#include <math.h>
#include <stdint.h>

#include "config.h"

namespace bb {

inline float servoClampDeg(float deg) {
    if (isnan(deg)) return 0.0f;
    if (deg > cfg::SERVO_LIMIT_DEG) return cfg::SERVO_LIMIT_DEG;
    if (deg < -cfg::SERVO_LIMIT_DEG) return -cfg::SERVO_LIMIT_DEG;
    return deg;
}

// v2: komut edilen aci u (derece) -> fiziksel servo acisi = dir * u + trim_us / US_PER_DEG, +-SERVO_LIMIT_DEG'ye
// kirpilir (NaN -> 0). Trim: 0 derece = 1500 us + trim.
inline float servoPhysicalDeg(float u, int dir, float trim_us) {
    return servoClampDeg(static_cast<float>(dir) * u + trim_us / cfg::SERVO_US_PER_DEG);
}

inline float servoPulseUs(float deg) {
    const float us = cfg::SERVO_US_CENTER + cfg::SERVO_US_PER_DEG * servoClampDeg(deg);
    if (us < cfg::SERVO_US_MIN) return cfg::SERVO_US_MIN;
    if (us > cfg::SERVO_US_MAX) return cfg::SERVO_US_MAX;
    return us;
}

// us burada da kirpilir/NaN'e karsi korunur: LEDC'ye periyottan buyuk duty hic gitmez.
inline uint32_t servoDuty(float us) {
    if (isnan(us)) us = cfg::SERVO_US_CENTER;
    if (us < cfg::SERVO_US_MIN) us = cfg::SERVO_US_MIN;
    if (us > cfg::SERVO_US_MAX) us = cfg::SERVO_US_MAX;
    constexpr float kPeriodUs = 1.0e6f / static_cast<float>(cfg::SERVO_PWM_HZ);
    constexpr float kCounts = static_cast<float>(1u << cfg::SERVO_PWM_BITS);
    return static_cast<uint32_t>(us * kCounts / kPeriodUs + 0.5f);
}

// current'tan target'a en fazla max_step (derece) ilerler. NaN hedef: konum tutulur.
inline float slewStep(float current, float target, float max_step) {
    if (isnan(target)) return current;
    const float d = target - current;
    if (d > max_step) return current + max_step;
    if (d < -max_step) return current - max_step;
    return target;
}

}  // namespace bb
