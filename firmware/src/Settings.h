// Kalici ayarlar (protokol v2/v2.1, docs/protocol.md "Kalici ayarlar (NVS)"): trim, servo yonu, dogrusal kalibrasyon,
// ana sensor kaynagi (src: 0 tel, 1 ToF, (v2.2) 2 fuzyon). Saf (Arduino yok, heap yok). Kayit: sihirli sayi + surum + alanlar + CRC32,
// little-endian, sabit 32 bayt. Surum 2: src, cal_ok baytinin bit 1-2'sinde (boyut ayni: main.cpp'deki n == kSettingsBytes
// denetimi surum 1 kaydini da okur). Surum 1 kaydi GECERLI yuklenir (src = 0): kayitli trim/kalibrasyon kaybolmaz.
// Bozuk/eksik/surum uyusmaz kayit -> varsayilan (trim 0, yon 1, kalibrasyon yok). SettingsStore arayuzu:
// main.cpp'de Preferences (NVS), native testte bellek arkali sahte.
#pragma once

#include <math.h>
#include <stddef.h>
#include <stdint.h>
#include <string.h>

namespace bb {

constexpr double kTelKMin = 0.001, kTelKMax = 1.0;  // |tel_k| mm/sayim (protocol.md CAL)
constexpr double kTofKMin = 0.5, kTofKMax = 2.0;    // |tof_k| (tof_k = tof_b = 0: ToF kalibrasyonu yok)
constexpr float kTrimLimitUs = 100.0f;              // TRIM +-100 us

struct Settings {
    float trim_us = 0.0f;
    int8_t dir = 1;  // 1 normal, -1 ters
    bool cal_ok = false;
    float tel_k = 0.0f, tel_b = 0.0f;  // konum_mm = tel_k * adc + tel_b
    float tof_k = 0.0f, tof_b = 0.0f;  // konum_mm = tof_k * tof_mm + tof_b (tof_k == 0: yok)
    uint8_t src = 0;                   // (v2.1) ana konum sensoru: 0 tel, 1 ToF, (v2.2) 2 fuzyon

    bool hasTofCal() const { return cal_ok && tof_k != 0.0f; }
    bool hasTelCal() const { return cal_ok && tel_k != 0.0f; }  // tel_k = tel_b = 0: tel kalibrasyonu yok
    bool calOk() const { return src == 2 ? (hasTofCal() || hasTelCal()) : (src == 1 ? hasTofCal() : hasTelCal()); }  // etkin kaynagin kalibrasyonu: RUN kapisi, K,stat/K,cfg
    bool operator==(const Settings& o) const {
        return trim_us == o.trim_us && dir == o.dir && cal_ok == o.cal_ok && tel_k == o.tel_k &&
               tel_b == o.tel_b && tof_k == o.tof_k && tof_b == o.tof_b && src == o.src;
    }
    bool operator!=(const Settings& o) const { return !(*this == o); }
};

// Standart CRC-32 (IEEE 802.3, yansitilmis 0xEDB88320, baslangic/son XOR 0xFFFFFFFF); tablosuz (flash tasarrufu).
inline uint32_t crc32(const uint8_t* d, size_t n) {
    uint32_t c = 0xFFFFFFFFu;
    for (size_t i = 0; i < n; ++i) {
        c ^= d[i];
        for (int k = 0; k < 8; ++k) c = (c >> 1) ^ (0xEDB88320u & (0u - (c & 1u)));
    }
    return ~c;
}

constexpr uint32_t kSettingsMagic = 0x42424346u;  // "BBCF"
constexpr uint16_t kSettingsVersion = 2;
// magic(4) surum(2) trim(4) dir(1) cal_ok|src<<1 (1) 4 katsayi(16) crc(4)
constexpr size_t kSettingsBytes = 4 + 2 + 4 + 1 + 1 + 16 + 4;

// Alan degerleri gecerli mi (CRC'den bagimsiz anlamsal denetim).
inline bool settingsValid(const Settings& s) {
    if (!isfinite(s.trim_us) || fabsf(s.trim_us) > kTrimLimitUs) return false;
    if (s.dir != 1 && s.dir != -1) return false;
    if (!isfinite(s.tel_k) || !isfinite(s.tel_b) || !isfinite(s.tof_k) || !isfinite(s.tof_b)) return false;
    if (s.src > 2) return false;
    if (!s.cal_ok) return true;
    const bool tel_off = s.tel_k == 0.0f && s.tel_b == 0.0f;  // (v2.1) tel kalibrasyonu yok
    const bool tof_off = s.tof_k == 0.0f && s.tof_b == 0.0f;
    if (tel_off && tof_off) return false;
    if (!tel_off) {
        const double tk = fabs(static_cast<double>(s.tel_k));
        if (tk < kTelKMin || tk > kTelKMax) return false;
    }
    if (tof_off) return true;
    if (s.tof_k == 0.0f) return false;
    const double ok = fabs(static_cast<double>(s.tof_k));
    return ok >= kTofKMin && ok <= kTofKMax;
}

namespace detail {
inline void putU32(uint8_t* p, uint32_t v) {
    for (int i = 0; i < 4; ++i) p[i] = static_cast<uint8_t>(v >> (8 * i));
}
inline uint32_t getU32(const uint8_t* p) {
    return static_cast<uint32_t>(p[0]) | (static_cast<uint32_t>(p[1]) << 8) | (static_cast<uint32_t>(p[2]) << 16) |
           (static_cast<uint32_t>(p[3]) << 24);
}
inline void putF32(uint8_t* p, float f) {
    uint32_t v;
    memcpy(&v, &f, 4);
    putU32(p, v);
}
inline float getF32(const uint8_t* p) {
    const uint32_t v = getU32(p);
    float f;
    memcpy(&f, &v, 4);
    return f;
}
}  // namespace detail

// Yazilan bayt sayisi (kSettingsBytes) ya da tampon kucukse 0.
inline size_t serializeSettings(const Settings& s, uint8_t* buf, size_t cap) {
    if (!buf || cap < kSettingsBytes) return 0;
    using namespace detail;
    putU32(buf, kSettingsMagic);
    buf[4] = static_cast<uint8_t>(kSettingsVersion & 0xFF);
    buf[5] = static_cast<uint8_t>(kSettingsVersion >> 8);
    putF32(buf + 6, s.trim_us);
    buf[10] = static_cast<uint8_t>(s.dir);
    buf[11] = static_cast<uint8_t>((s.cal_ok ? 1 : 0) | ((s.src & 3) << 1));
    putF32(buf + 12, s.tel_k);
    putF32(buf + 16, s.tel_b);
    putF32(buf + 20, s.tof_k);
    putF32(buf + 24, s.tof_b);
    putU32(buf + 28, crc32(buf, 28));
    return kSettingsBytes;
}

// true: *out = kayit. false (her turlu bozukluk): *out = varsayilan.
inline bool deserializeSettings(const uint8_t* buf, size_t n, Settings* out) {
    if (!out) return false;
    *out = Settings();
    if (!buf || n != kSettingsBytes) return false;
    using namespace detail;
    if (getU32(buf + 28) != crc32(buf, 28)) return false;
    if (getU32(buf) != kSettingsMagic) return false;
    const uint16_t version = static_cast<uint16_t>(buf[4]) | (static_cast<uint16_t>(buf[5]) << 8);
    if (version != kSettingsVersion && version != 1) return false;  // 1: v2.1 oncesi kayit, src = 0
    if (buf[11] > (version == 1 ? 1 : 5)) return false;  // surum 2: bit 0 cal_ok, bit 1-2 src (0..2; 3 gecersiz)
    Settings s;
    s.trim_us = getF32(buf + 6);
    s.dir = static_cast<int8_t>(buf[10]);
    s.cal_ok = (buf[11] & 1) != 0;
    s.src = static_cast<uint8_t>((buf[11] >> 1) & 3);
    s.tel_k = getF32(buf + 12);
    s.tel_b = getF32(buf + 16);
    s.tof_k = getF32(buf + 20);
    s.tof_b = getF32(buf + 24);
    if (!settingsValid(s)) return false;
    *out = s;
    return true;
}

// Kalici bellek arayuzu. load: kayit yok/bozuksa false ve *out varsayilan. save: yazildi mi (geri okuma Device'ta).
class SettingsStore {
public:
    virtual bool load(Settings* out) = 0;
    virtual bool save(const Settings& s) = 0;

protected:
    ~SettingsStore() = default;
};

}  // namespace bb
