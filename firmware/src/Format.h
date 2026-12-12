// Cikis satirlari: T/R/A/E bicimleyicileri (docs/protocol.md "Asagi akis"). Protocol.h'deki
// enum/adlari kullanir. Heap, String, istisna yok; yalniz snprintf ve yigin arabellegi.
#pragma once

#include "Protocol.h"
#include "Settings.h"

namespace bb {

// ---------------------------------------------------------------- bicimleyiciler
// Hepsi '\0' ile bitirir, uzunlugu ('\0' haric) dondurur; sigmazsa / gecersizse -1 (kismi yazim
// olabilir, cagiran satiri gondermemeli). Sonlu olmayan sayi asla yazilmaz.

namespace detail {

struct Writer {
    char* p;
    size_t cap, n;
    bool ok;
    Writer(char* buf, size_t c) : p(buf), cap(c), n(0), ok(buf != nullptr && c > 0) {}
    void put(char ch) {
        if (ok && n + 1 < cap) p[n++] = ch;
        else ok = false;
    }
    void str(const char* s) {
        while (*s) put(*s++);
    }
    void u32(uint32_t v) {
        char t[11];
        int k = 0;
        do t[k++] = static_cast<char>('0' + v % 10), v /= 10;
        while (v);
        while (k) put(t[--k]);
    }
    int finish() {
        if (!ok) return -1;
        p[n] = '\0';
        return static_cast<int>(n);
    }
};

// MALIYET (Task 13b'de cihazda olc): float basina en fazla 9 x (snprintf("%.*e") + strtof), T satiri basina
// <= 27 cift duyarlikli printf. ESP32'de double yazilim emulasyonudur; 10 ms'lik donguye sigdigini dogrulayin.
// Yavassa olasi hizlandirma (UYGULANMADI, dogrulanmadi): donguyu prec = 5'ten baslatmak; uygulanirsa
// test_core'daki kFloatCases / T satiri vektorleriyle ciktinin ayni kaldigi dogrulanmali.
// Float'i en kisa gidis-donus (float32) basamaklariyla Python repr yerlesiminde yazar:
// 48.7 -> "48.7", 50 -> "50.0", 1e-7 -> "1e-07", 1e16 -> "1e+16", -0 -> "-0.0".
// (%g/%f kullanilmaz: platforma gore us/uzunluk farki olur; yalniz %.*e + strtof.)
inline bool putFloat(Writer& w, float v) {
    if (!isfinite(v)) {
        w.ok = false;
        return false;
    }
    if (signbit(v)) w.put('-');
    const float a = fabsf(v);
    if (a == 0.0f) {
        w.str("0.0");
        return w.ok;
    }
    char t[32];
    for (int prec = 0; prec <= 8; ++prec) {  // prec = noktadan sonraki basamak, toplam prec+1
        snprintf(t, sizeof t, "%.*e", prec, static_cast<double>(a));
        if (strtof(t, nullptr) == a) break;
    }
    char ds[12];
    size_t nd = 0;
    const char* q = t;
    for (; *q && *q != 'e'; ++q)
        if (*q >= '0' && *q <= '9' && nd < sizeof ds - 1) ds[nd++] = *q;
    const int ex = (*q == 'e') ? atoi(q + 1) : 0;
    while (nd > 1 && ds[nd - 1] == '0') --nd;  // sondaki sifirlari at

    if (ex < -4 || ex >= 16) {  // ussel gosterim: d[.ddd]e+XX (en az 2 basamakli us)
        w.put(ds[0]);
        if (nd > 1) {
            w.put('.');
            for (size_t i = 1; i < nd; ++i) w.put(ds[i]);
        }
        w.put('e');
        w.put(ex < 0 ? '-' : '+');
        const int ae = ex < 0 ? -ex : ex;
        if (ae < 10) w.put('0');
        w.u32(static_cast<uint32_t>(ae));
    } else if (ex >= 0) {  // tam kisim ex+1 basamak
        for (int i = 0; i <= ex; ++i) w.put(static_cast<size_t>(i) < nd ? ds[i] : '0');
        w.put('.');
        if (nd > static_cast<size_t>(ex) + 1)
            for (size_t i = static_cast<size_t>(ex) + 1; i < nd; ++i) w.put(ds[i]);
        else w.put('0');
    } else {  // 0.000ddd
        w.str("0.");
        for (int i = 0; i < -ex - 1; ++i) w.put('0');
        for (size_t i = 0; i < nd; ++i) w.put(ds[i]);
    }
    return w.ok;
}

}  // namespace detail

// Satir sonu olmadan tek sayi (test/tanilama icin).
inline int formatFloat(char* buf, size_t cap, float v) {
    detail::Writer w(buf, cap);
    detail::putFloat(w, v);
    return w.finish();
}

// T,<t_ms>,<ref>,<pos>,<u>,<state>\n
inline int formatTelemetry(char* buf, size_t cap, uint32_t t_ms, float ref_mm, float pos_mm,
                           float u_deg, State state) {
    detail::Writer w(buf, cap);
    if (stateName(state)[0] == '\0') return -1;  // gecersiz enum
    w.str("T,");
    w.u32(t_ms);
    w.put(',');
    detail::putFloat(w, ref_mm);
    w.put(',');
    detail::putFloat(w, pos_mm);
    w.put(',');
    detail::putFloat(w, u_deg);
    w.put(',');
    w.str(stateName(state));
    w.put('\n');
    return w.finish();
}

// K,stat,<t_ms>,<ads_ok>,<tof_ok>,<cal_ok>,<tof_mm>,<drops>,<mismatch>\n  (v2; tof_mm -1: yok)
inline int formatStat(char* buf, size_t cap, uint32_t t_ms, bool ads_ok, bool tof_ok, bool cal_ok, int32_t tof_mm,
                      uint32_t drops, bool mismatch) {
    detail::Writer w(buf, cap);
    w.str("K,stat,");
    w.u32(t_ms);
    w.put(','), w.put(ads_ok ? '1' : '0');
    w.put(','), w.put(tof_ok ? '1' : '0');
    w.put(','), w.put(cal_ok ? '1' : '0');
    w.put(',');
    if (tof_mm < 0) {
        w.str("-1");
    } else {
        w.u32(static_cast<uint32_t>(tof_mm));
    }
    w.put(',');
    w.u32(drops);
    w.put(','), w.put(mismatch ? '1' : '0');
    w.put('\n');
    return w.finish();
}

// K,cfg,<trim_us>,<dir>,<cal_ok>,<tel_k>,<tel_b>,<tof_k>,<tof_b>,<saved>,<src>\n  (v2.1: 11 alan; cal_ok = etkin kaynagin)
inline int formatCfg(char* buf, size_t cap, const Settings& s, bool saved) {
    detail::Writer w(buf, cap);
    w.str("K,cfg,");
    detail::putFloat(w, s.trim_us);
    w.put(',');
    w.str(s.dir < 0 ? "-1" : "1");
    w.put(','), w.put(s.calOk() ? '1' : '0');
    w.put(',');
    detail::putFloat(w, s.tel_k);
    w.put(',');
    detail::putFloat(w, s.tel_b);
    w.put(',');
    detail::putFloat(w, s.tof_k);
    w.put(',');
    detail::putFloat(w, s.tof_b);
    w.put(','), w.put(saved ? '1' : '0');
    w.put(','), w.put(s.src == 2 ? '2' : (s.src == 1 ? '1' : '0'));
    w.put('\n');
    return w.finish();
}

// F,<t_ms>,<adc>,<tof_mm>,<x_hat>,<v_hat>,<u_deg>,<used>\n  (v2.2; tof_mm -1: yok; used 0..3 bit maskesi)
inline int formatFusion(char* buf, size_t cap, uint32_t t_ms, uint32_t adc, int32_t tof_mm, float x_hat, float v_hat,
                        float u_deg, uint8_t used) {
    detail::Writer w(buf, cap);
    if (adc > kMaxAdc || used > 3) return -1;
    w.str("F,");
    w.u32(t_ms);
    w.put(','), w.u32(adc);
    w.put(',');
    if (tof_mm < 0) w.str("-1");
    else w.u32(static_cast<uint32_t>(tof_mm));
    w.put(',');
    detail::putFloat(w, x_hat);
    w.put(',');
    detail::putFloat(w, v_hat);
    w.put(',');
    detail::putFloat(w, u_deg);
    w.put(','), w.put(static_cast<char>('0' + used));
    w.put('\n');
    return w.finish();
}

// R,<t_ms>,<adc>\n  (adc 0..65535)
inline int formatRaw(char* buf, size_t cap, uint32_t t_ms, uint32_t adc) {
    detail::Writer w(buf, cap);
    if (adc > kMaxAdc) return -1;
    w.str("R,");
    w.u32(t_ms);
    w.put(',');
    w.u32(adc);
    w.put('\n');
    return w.finish();
}

// A,<cmd>\n
inline int formatAck(char* buf, size_t cap, CmdType cmd) {
    detail::Writer w(buf, cap);
    if (cmdName(cmd)[0] == '\0') return -1;  // gecersiz enum
    w.str("A,");
    w.str(cmdName(cmd));
    w.put('\n');
    return w.finish();
}

// E,<reason>\n  (reason None ise -1)
inline int formatError(char* buf, size_t cap, ErrorReason reason) {
    if (reason == ErrorReason::None) return -1;
    detail::Writer w(buf, cap);
    w.str("E,");
    w.str(errorName(reason));
    w.put('\n');
    return w.finish();
}

}  // namespace bb
