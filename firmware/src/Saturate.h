// double -> float doyurma (UB'siz). Ayristirici sonlu double verir (Protocol.h); float menzili disindaki
// bir double'i dogrudan float'a cevirmek tanimsiz davranistir (C++ [conv.double]). Python/fake double
// ile calistigi icin ayni kabul/ret sonucunu vermek gerekir:
//   |v| >= FLT_MAX            -> +-FLT_MAX (inf dahil)        orn. GAIN,1e39,0,0 kabul, REF,1e39 kirpilir
//   0 < |v| < FLT_MIN         -> +-FLT_MIN (isaret korunur)   orn. SIG,sine,10,1e-50,0 (param > 0), ki=1e-50 (!= 0)
//   +-0.0                     -> degismez (-0.0 kazanci Python'da da gecerli)
//   NaN                       -> NaN (yayilir; alt katmanlarin isfinite denetimi reddeder)
// FLT_MIN'den kucuk degerler normale yukseltilir: ESP32 FPU'su denormal'i sifira cekebilir.
#pragma once

#include <float.h>
#include <math.h>

#if defined(__FAST_MATH__)
#error "-ffast-math kapali olmali: isfinite/NaN korumalari silinir."
#endif

namespace bb {

inline float saturateToFloat(double v) {
    if (v != v) return NAN;
    if (v >= static_cast<double>(FLT_MAX)) return FLT_MAX;
    if (v <= -static_cast<double>(FLT_MAX)) return -FLT_MAX;
    if (v == 0.0) return static_cast<float>(v);  // +-0.0 isaretiyle
    if (fabs(v) < static_cast<double>(FLT_MIN)) return v > 0.0 ? FLT_MIN : -FLT_MIN;
    return static_cast<float>(v);  // menzil icinde: tanimli (en yakina yuvarlama)
}

}  // namespace bb
