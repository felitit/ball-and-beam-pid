// ESP32 <-> PC seri protokolu (satir tabanli ASCII). Tek kaynak: docs/protocol.md.
// Python ikizleri: ballbeam/protocol.py (satir bicimleri) ve ballbeam/fake_esp32.py
// (_execute: komut ayristirma/hata siniflandirma). Heap, String, istisna yok.
// Cikis satirlari (T/R/A/E bicimleyicileri): Format.h.
//
// parseCommand denetim sirasi (fake_esp32._execute ile ayni):
//   bos / > 200 karakter / ASCII-disi bayt            -> Unknown
//   bilinmeyen komut adi (buyuk/kucuk harf duyarli)   -> Unknown
//   yanlis arguman sayisi/bicimi, sonlu olmayan sayi,
//   negatif kazanc, gecersiz SIG adi/frekansi         -> BadArgs
//   ANG |deg| > 20, RAW 0/1 disi                      -> Range
//   (v2) SRV |deg| > 30, TRIM |us| > 100, SDIR 1/-1 disi, CAL katsayi araligi (tel_k |0,001..1|,
//        tof_k = tof_b = 0 ya da |tof_k| 0,5..2; (v2.1) tel_k = tel_b = 0 "tel yok", dort sifir Range,
//        SRC 0/1/2 disi, (v2.2) LOG 0/1 disi, TOL 0..100 disi,
//        (v2.4) SLEW 10..300 disi, ULIM 1..30 disi)  -> Range
// Sayilar double olarak ayristirilir (Python float ile ayni siniflandirma); cihaz tarafinda
// float'a indirgeme (ve float tasmasi reddi) kullanan katmana aittir (orn. Pid::setGains).
#pragma once

#include <math.h>
#include <stddef.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#include "Settings.h"
#include "Signals.h"

#if defined(__FAST_MATH__)
#error "-ffast-math kapali olmali: isfinite korumalari silinir."
#endif

namespace bb {

constexpr size_t kMaxLine = 200;
constexpr uint32_t kMaxAdc = 65535;
constexpr uint32_t kMaxTMs = 4294967295u;  // cihaz ms'yi uint32 sayar
constexpr double kAngLimitDeg = 20.0;
constexpr double kSrvLimitDeg = 30.0;  // v2: SRV mutlak servo acisi
constexpr double kSlewMinDegS = 10.0, kSlewMaxDegS = 300.0;  // SLEW,<deg/s> (fake_esp32.SLEW_MIN/MAX_DEG_S)
constexpr double kUlimMinDeg = 1.0, kUlimMaxDeg = 30.0;       // ULIM,<deg> (fake_esp32.ULIM_MIN/MAX_DEG)
constexpr double kTolMaxMm = 100.0;    // TOL,<mm> ust siniri (fake_esp32.TOL_MAX_MM)

enum class CmdType : uint8_t { Ref, Sig, Gain, Run, Stop, Ang, Raw, Ping, Srv, Trim, Sdir, Cal, Save, Cfg, Src, Log, Tol, Slew, Ulim };
enum class ErrorReason : uint8_t { None, Unknown, BadArgs, Range, NoCal, Busy, Store };
enum class State : uint8_t { Idle, Run, Open, FaultEnd, FaultNoBall, Setup };

struct Command {
    CmdType type = CmdType::Ping;
    ErrorReason error = ErrorReason::None;  // parseCommand false ise nedeni burada
    // REF: a=mm | GAIN: a,b,c=kp,ki,kd | SIG: a,b,c=amp,param,offset | ANG/SRV: a=derece | TRIM: a=us
    // SDIR: a=1|-1 | CAL: a,b,c,d=tel_k,tel_b,tof_k,tof_b | SRC: a=0|1|2 | LOG: a=0|1 | TOL: a=mm (0..100) | SLEW: a=deg/s (10..300) | ULIM: a=deg (1..30)
    double a = 0.0, b = 0.0, c = 0.0, d = 0.0;
    SignalKind sig = SignalKind::Step;  // yalniz SIG
    bool raw_on = false;                // yalniz RAW
};

// Sinir disi enum degeri "" doner (dizi tasmasi yok); bicimleyiciler bunu gecersiz sayip -1 doner.
inline const char* cmdName(CmdType t) {
    static const char* const k[] = {"REF",  "SIG", "GAIN", "RUN", "STOP", "ANG", "RAW",
                                   "PING", "SRV", "TRIM", "SDIR", "CAL",  "SAVE", "CFG", "SRC", "LOG", "TOL", "SLEW", "ULIM"};
    const uint8_t i = static_cast<uint8_t>(t);
    return i < sizeof k / sizeof k[0] ? k[i] : "";
}
inline const char* errorName(ErrorReason r) {
    switch (r) {
        case ErrorReason::Unknown: return "unknown";
        case ErrorReason::BadArgs: return "bad_args";
        case ErrorReason::Range: return "range";
        case ErrorReason::NoCal: return "no_cal";
        case ErrorReason::Busy: return "busy";
        case ErrorReason::Store: return "store";
        default: return "";
    }
}
inline const char* stateName(State s) {
    static const char* const k[] = {"IDLE", "RUN", "OPEN", "FAULT_END", "FAULT_NOBALL", "SETUP"};
    const uint8_t i = static_cast<uint8_t>(s);
    return i < sizeof k / sizeof k[0] ? k[i] : "";
}

namespace detail {

// [+-]?([0-9]+\.?[0-9]*|\.[0-9]+)([eE][+-]?[0-9]+)? ve sonlu olmali (Python _float).
inline bool parseNumber(const char* s, size_t n, double* out) {
    if (n == 0 || n > kMaxLine) return false;
    size_t i = 0;
    if (s[i] == '+' || s[i] == '-') ++i;
    size_t d1 = 0, d2 = 0;
    while (i < n && s[i] >= '0' && s[i] <= '9') ++i, ++d1;
    if (i < n && s[i] == '.') {
        ++i;
        while (i < n && s[i] >= '0' && s[i] <= '9') ++i, ++d2;
    }
    if (d1 + d2 == 0) return false;
    if (i < n && (s[i] == 'e' || s[i] == 'E')) {
        ++i;
        if (i < n && (s[i] == '+' || s[i] == '-')) ++i;
        size_t de = 0;
        while (i < n && s[i] >= '0' && s[i] <= '9') ++i, ++de;
        if (de == 0) return false;
    }
    if (i != n) return false;
    char buf[kMaxLine + 1];
    memcpy(buf, s, n);
    buf[n] = '\0';
    const double v = strtod(buf, nullptr);
    if (!isfinite(v)) return false;
    *out = v;
    return true;
}

struct Field {
    const char* p;
    size_t n;
};

inline bool nameIs(const Field& f, const char* name) {
    return strlen(name) == f.n && memcmp(f.p, name, f.n) == 0;
}

inline bool fail(Command* out, ErrorReason r) {
    out->error = r;
    return false;
}

}  // namespace detail

// line: '\0' ile biten satir; sondaki tek "\n" veya "\r\n" (ya da yalniz "\r") soyulur.
// true: *out dolu, error=None. false: out->error nedeni verir (Unknown/BadArgs/Range).
inline bool parseCommand(const char* line, Command* out) {
    using namespace detail;
    if (!out) return false;
    *out = Command();
    if (!line) return fail(out, ErrorReason::Unknown);

    size_t len = 0;
    while (len < kMaxLine + 3 && line[len]) ++len;  // sinirli tarama (kotu girdide sonsuz degil)
    if (len > 0 && line[len - 1] == '\n') --len;
    if (len > 0 && line[len - 1] == '\r') --len;
    if (len == 0 || len > kMaxLine) return fail(out, ErrorReason::Unknown);
    for (size_t i = 0; i < len; ++i)
        if (static_cast<unsigned char>(line[i]) >= 0x80) return fail(out, ErrorReason::Unknown);

    // ',' ile bol; bos alanlar korunur (strtok degil). 6'dan fazla alan zaten gecersiz.
    constexpr size_t kMaxFields = 6;
    Field f[kMaxFields] = {};
    size_t nf = 0, start = 0;
    for (size_t i = 0; i <= len; ++i) {
        if (i == len || line[i] == ',') {
            if (nf < kMaxFields) f[nf] = {line + start, i - start};
            ++nf;
            start = i + 1;
        }
    }
    const size_t argc = nf - 1;
    const Field* args = f + 1;

    static const CmdType kTypes[] = {CmdType::Ref,  CmdType::Sig,  CmdType::Gain, CmdType::Run,  CmdType::Stop,
                                     CmdType::Ang,  CmdType::Raw,  CmdType::Ping, CmdType::Srv,  CmdType::Trim,
                                     CmdType::Sdir, CmdType::Cal,  CmdType::Save, CmdType::Cfg,
                                     CmdType::Src,  CmdType::Log,  CmdType::Tol,  CmdType::Slew, CmdType::Ulim};
    bool known = false;
    for (CmdType t : kTypes) {
        if (nameIs(f[0], cmdName(t))) {
            out->type = t;
            known = true;
            break;
        }
    }
    if (!known) return fail(out, ErrorReason::Unknown);

    auto numbers = [&](const Field* a, size_t want, double* v) {
        for (size_t i = 0; i < want; ++i)
            if (!parseNumber(a[i].p, a[i].n, &v[i])) return false;
        return true;
    };
    double v[4] = {0.0, 0.0, 0.0, 0.0};
    const ErrorReason bad = ErrorReason::BadArgs;

    switch (out->type) {
        case CmdType::Run:
        case CmdType::Stop:
        case CmdType::Ping:
        case CmdType::Save:
        case CmdType::Cfg:
            return argc == 0 ? true : fail(out, bad);
        case CmdType::Ref:
            if (argc != 1 || !numbers(args, 1, v)) return fail(out, bad);
            out->a = v[0];
            return true;
        case CmdType::Gain:
            if (argc != 3 || !numbers(args, 3, v)) return fail(out, bad);
            if (v[0] < 0.0 || v[1] < 0.0 || v[2] < 0.0) return fail(out, bad);
            out->a = v[0], out->b = v[1], out->c = v[2];
            return true;
        case CmdType::Sig: {
            SignalKind kind;
            if (argc != 4 || !numbers(args + 1, 3, v)) return fail(out, bad);
            if (!signalKindFromName(args[0].p, args[0].n, &kind)) return fail(out, bad);
            if ((kind == SignalKind::Sine || kind == SignalKind::Square) && v[1] <= 0.0)
                return fail(out, bad);
            out->sig = kind;
            out->a = v[0], out->b = v[1], out->c = v[2];
            return true;
        }
        case CmdType::Ang:
            if (argc != 1 || !numbers(args, 1, v)) return fail(out, bad);
            if (fabs(v[0]) > kAngLimitDeg) return fail(out, ErrorReason::Range);
            out->a = v[0];
            return true;
        case CmdType::Raw:
            if (argc != 1 || !numbers(args, 1, v)) return fail(out, bad);
            if (v[0] != 0.0 && v[0] != 1.0) return fail(out, ErrorReason::Range);
            out->raw_on = v[0] == 1.0;
            return true;
        case CmdType::Srv:
            if (argc != 1 || !numbers(args, 1, v)) return fail(out, bad);
            if (fabs(v[0]) > kSrvLimitDeg) return fail(out, ErrorReason::Range);
            out->a = v[0];
            return true;
        case CmdType::Trim:
            if (argc != 1 || !numbers(args, 1, v)) return fail(out, bad);
            if (fabs(v[0]) > static_cast<double>(kTrimLimitUs)) return fail(out, ErrorReason::Range);
            out->a = v[0];
            return true;
        case CmdType::Sdir:
            if (argc != 1 || !numbers(args, 1, v)) return fail(out, bad);
            if (v[0] != 1.0 && v[0] != -1.0) return fail(out, ErrorReason::Range);
            out->a = v[0];
            return true;
        case CmdType::Cal: {
            if (argc != 4 || !numbers(args, 4, v)) return fail(out, bad);
            const double tk = fabs(v[0]), ok = fabs(v[2]);
            const bool no_tel = v[0] == 0.0 && v[1] == 0.0;  // (v2.1) tel kalibrasyonu yok
            const bool no_tof = v[2] == 0.0 && v[3] == 0.0;
            if (no_tel && no_tof) return fail(out, ErrorReason::Range);
            if (!no_tel && (tk < kTelKMin || tk > kTelKMax)) return fail(out, ErrorReason::Range);
            if (!no_tof && (ok < kTofKMin || ok > kTofKMax)) return fail(out, ErrorReason::Range);
            out->a = v[0], out->b = v[1], out->c = v[2], out->d = v[3];
            return true;
        }
        case CmdType::Src:
            if (argc != 1 || !numbers(args, 1, v)) return fail(out, bad);
            if (v[0] != 0.0 && v[0] != 1.0 && v[0] != 2.0) return fail(out, ErrorReason::Range);
            out->a = v[0];
            return true;
        case CmdType::Log:
            if (argc != 1 || !numbers(args, 1, v)) return fail(out, bad);
            if (v[0] != 0.0 && v[0] != 1.0) return fail(out, ErrorReason::Range);
            out->a = v[0];
            return true;
        case CmdType::Tol:
            if (argc != 1 || !numbers(args, 1, v)) return fail(out, bad);
            if (v[0] < 0.0 || v[0] > kTolMaxMm) return fail(out, ErrorReason::Range);
            out->a = v[0];
            return true;
        case CmdType::Slew:
            if (argc != 1 || !numbers(args, 1, v)) return fail(out, bad);
            if (v[0] < kSlewMinDegS || v[0] > kSlewMaxDegS) return fail(out, ErrorReason::Range);
            out->a = v[0];
            return true;
        case CmdType::Ulim:
            if (argc != 1 || !numbers(args, 1, v)) return fail(out, bad);
            if (v[0] < kUlimMinDeg || v[0] > kUlimMaxDeg) return fail(out, ErrorReason::Range);
            out->a = v[0];
            return true;
    }
    return fail(out, ErrorReason::Unknown);
}

}  // namespace bb
