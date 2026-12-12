// ADS1115 ham okuma mantigi (Wire yok): yapilandirma sozcugu, +32768 ofset (R17), temas kaybi, Measurement.
// Wire girisi/cikisi main.cpp'dedir. Yazmac haritasi: ADS1115 veri sayfasi (Pointer 0 = donusum, 1 = yapilandirma).
#pragma once

#include <stdint.h>

#include "Device.h"
#include "config.h"

namespace bb {
namespace ads {

constexpr uint8_t REG_CONVERSION = 0;
constexpr uint8_t REG_CONFIG = 1;

// Yapilandirma yazmaci (16 bit): OS[15]=0, MUX[14:12]=000 (AIN0-AIN1 fark), PGA[11:9], MODE[8]=0 (surekli),
// DR[7:5], COMP_MODE[4]=0, COMP_POL[3]=0, COMP_LAT[2]=0, COMP_QUE[1:0]=11 (komparator kapali).
constexpr uint16_t configWord() {
    return static_cast<uint16_t>((0u << 12) |                                    // MUX = A0 - A1
                                 (static_cast<uint16_t>(cfg::ADS_PGA_BITS) << 9) |  // PGA
                                 (0u << 8) |                                     // surekli mod
                                 (static_cast<uint16_t>(cfg::ADS_DR_BITS) << 5) |   // veri hizi
                                 3u);                                            // komparator kapali
}

// PGA bitleri -> tam olcek (V). Kullanilmayan bit degeri (>= 6) icin 0 doner (donanimda 6, 7 de 0,256 V verir).
constexpr float fsrForPgaBits(uint8_t bits) {
    return bits == 0   ? 6.144f
           : bits == 1 ? 4.096f
           : bits == 2 ? 2.048f
           : bits == 3 ? 1.024f
           : bits == 4 ? 0.512f
           : bits == 5 ? 0.256f
                       : 0.0f;
}
static_assert(fsrForPgaBits(cfg::ADS_PGA_BITS) == cfg::ADS_PGA_FSR_V, "ADS_PGA_BITS ile ADS_PGA_FSR_V tutarsiz");
static_assert(cfg::ADS_DR_BITS == 7 && cfg::ADS_SPS == 860, "DR = 111 <-> 860 SPS");

constexpr int16_t rawFromBytes(uint8_t hi, uint8_t lo) {
    return static_cast<int16_t>(static_cast<uint16_t>((static_cast<uint16_t>(hi) << 8) | lo));
}

// R17: protokol ham degeri = isaretli sayim + 32768 (0..65535).
constexpr uint16_t toProtocolAdc(int16_t raw) {
    return static_cast<uint16_t>(static_cast<int32_t>(raw) + cfg::ADS_PROTOCOL_OFFSET);
}

// Negatif doygunluga yakin: tel ile ray arasinda temas yok (A0 ~0 V, A0-A1 ~ -1,43 V).
constexpr bool isNoBall(int16_t raw) { return raw <= cfg::ADS_NOBALL_RAW_MAX; }

// have_upper: ust zarf (UpperFilter) hesaplanabildi (yeterli gecerli ornek var). false (I2C hatasi vb.): top yok.
// 13b'de pos_mm kalibrasyonsuz oldugundan sabit 0 (sonlu; gercek donusum Task 13c, katsayilar 14b).
inline Measurement measurementFromUpper(bool have_upper, int16_t upper_raw) {
    Measurement m;
    if (!have_upper || isNoBall(upper_raw)) return m;  // valid=false, adc=0
    m.valid = true;
    m.adc = toProtocolAdc(upper_raw);
    m.pos_mm = 0.0f;
    return m;
}

}  // namespace ads
}  // namespace bb
