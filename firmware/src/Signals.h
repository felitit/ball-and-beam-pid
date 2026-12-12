// Referans test sinyalleri (ballbeam/signals.py'nin C++ ikizi), mm. t: sinyal basindan saniye.
// param: rampada mm/s (isaretli), sinus/karede Hz (> 0), basamakta yok sayilir.
// Cikis her zaman [-limit, +limit] araligina sinirlanir. Heap/std::function yok (POD).
//
// float32 notu: ESP32'de double yazilimla calisir, bu yuzden float kullanilir. Faz
// c = freq*t'nin kesir kismi c - floor(c) ile alinir (fmod/%1.0 degil). c >= 2^24 olunca
// float'ta kesir biti kalmaz: sinus offset'e, kare ilk yariya sabitlenir (sonlu kalir ama dalga
// durur). Ayrica float t ~10^4 s'den sonra ms cozunurlugunu yitirir; t'yi tick*Ts'den uretin.
#pragma once

#include <math.h>
#include <stddef.h>
#include <string.h>

#if defined(__FAST_MATH__)
#error "-ffast-math kapali olmali: isfinite korumalari silinir."
#endif

namespace bb {

enum class SignalKind : unsigned char { Step, Ramp, Sine, Square };

// Ad buyuk/kucuk harf duyarlidir. Tanimazsa false.
inline bool signalKindFromName(const char* name, size_t len, SignalKind* out) {
    static const struct { const char* n; SignalKind k; } kTable[] = {
        {"step", SignalKind::Step}, {"ramp", SignalKind::Ramp},
        {"sine", SignalKind::Sine}, {"square", SignalKind::Square}};
    if (!name || !out) return false;
    for (const auto& e : kTable) {
        if (strlen(e.n) == len && memcmp(e.n, name, len) == 0) {
            *out = e.k;
            return true;
        }
    }
    return false;
}

struct Signal {
    SignalKind kind = SignalKind::Step;
    float amp = 0.0f, param = 0.0f, offset = 0.0f, limit = 1.0f;

    float operator()(float t) const {
        float raw = 0.0f;
        const float a = fabsf(amp);
        switch (kind) {
            case SignalKind::Step:
                raw = offset + amp;
                break;
            case SignalKind::Ramp: {
                float r = param * t;
                if (r != r) r = 0.0f;  // 0 * inf = NaN
                raw = offset + clip(r, -a, a);
                break;
            }
            case SignalKind::Sine:
                raw = offset + amp * sinf(kTwoPi * fraction(t));
                break;
            case SignalKind::Square:
                raw = offset + (fraction(t) < 0.5f ? amp : -amp);
                break;
        }
        if (raw != raw) raw = 0.0f;
        return clip(raw, -limit, limit);
    }

private:
    static constexpr float kTwoPi = 6.28318530717958647692f;
    static float clip(float x, float lo, float hi) { return x < lo ? lo : (x > hi ? hi : x); }
    // Devir kesri [0, 1); freq*t tasarsa/NaN ise 0 (Python _cycles ile ayni).
    float fraction(float t) const {
        const float c = param * t;
        if (!isfinite(c)) return 0.0f;
        return c - floorf(c);
    }
};

// Python make_signal'in karsiligi: gecersizse false (ValueError yerine), *out degismez.
inline bool makeSignal(SignalKind kind, float amp, float param, float offset, float limit,
                       Signal* out) {
    if (!out || !isfinite(amp) || !isfinite(param) || !isfinite(offset) || !isfinite(limit))
        return false;
    if (limit <= 0.0f) return false;
    if ((kind == SignalKind::Sine || kind == SignalKind::Square) && param <= 0.0f) return false;
    out->kind = kind;
    out->amp = amp;
    out->param = param;
    out->offset = offset;
    out->limit = limit;
    return true;
}

inline bool makeSignal(const char* name, float amp, float param, float offset, float limit,
                       Signal* out) {
    SignalKind kind;
    if (!name || !signalKindFromName(name, strlen(name), &kind)) return false;
    return makeSignal(kind, amp, param, offset, limit, out);
}

}  // namespace bb
