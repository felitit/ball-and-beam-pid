// Donanim ve zamanlama sabitleri. Arduino-ESP32 BAGIMSIZDIR (yalniz constexpr + <stdint.h>): native testler
// de dahil eder. PIN HARITASI TEK KAYNAK: docs/mekanik/kablolama.md (Sec. 1.1, 1.2); bu dosya onunla birebir
// ayni olmali, birini degistiren digerini de degistirir.
#pragma once

#include <stdint.h>

namespace cfg {

// ---------------------------------------------------------------- pinler (kablolama.md Sec. 1.1)
constexpr uint8_t PIN_I2C_SDA = 21;        // ADS1115 + VL53L0X SDA
constexpr uint8_t PIN_I2C_SCL = 22;        // ADS1115 + VL53L0X SCL
constexpr uint8_t PIN_SERVO = 18;          // MG996R sinyal (LEDC); strapping/UART/flash pini degil
constexpr uint8_t PIN_SERVO_ALT = 13;      // yalniz yedek (JTAG pini, ADC2); kodda KULLANILMAZ
constexpr uint8_t PIN_TOF_XSHUT = 19;      // VL53L0X XSHUT (Task 13c; 13b'de kullanilmaz)

// ---------------------------------------------------------------- I2C
constexpr uint32_t I2C_CLOCK_HZ = 400000;  // parts.md Sec. 3.5; hata gorulurse 100 kHz'e in
constexpr uint16_t I2C_TIMEOUT_MS = 5;     // Wire varsayilani 50 ms: takili hat 10 ms donguyu bozar
constexpr uint8_t ADS_ADDR = 0x48;         // ADDR -> GND
constexpr uint8_t TOF_ADDR = 0x29;         // VL53L0X (XSHUT yok, kablolama.md)

// ---------------------------------------------------------------- ADS1115
// Fark girisi A0-A1 (MUX=000), surekli mod, 860 SPS (DR=111), komparator kapali.
// PGA = +-1,024 V (GAIN_FOUR, PGA bitleri 011): 28 GA telde tel dusumu ~0,44 V = tam olcegin ~%43'u
// (kablolama.md Sec. 1.2; R-M11). NOT: plan metnindeki "+-0,512 V" ESKIDIR, 29 GA tel varsayimina aitti.
constexpr uint8_t ADS_PGA_BITS = 3;
constexpr float ADS_PGA_FSR_V = 1.024f;    // ADS_PGA_BITS ile tutarli olmali (AdsRaw.h static_assert)
constexpr uint8_t ADS_DR_BITS = 7;         // 860 SPS
constexpr uint32_t ADS_SPS = 860;
constexpr int32_t ADS_PROTOCOL_OFFSET = 32768;  // R17: protokol ham degeri = isaretli sayim + 32768 (0..65535)
constexpr int16_t ADS_NEG_SAT_RAW = -32768;     // top yok: A0 ~0 V, A0-A1 ~ -1,43 V -> negatife doyar
// Medyan cikisi bu degerin ALTINDA ya da ESIT ise "top yok" (R28). Turetim: FSR 1,024 V = 32768 sayim, yani
// 0,25 V ~ 8000 sayim -> esik -0,25 V ~ -8000. Gercek top araligi fark >= ~0 V (tel alt ucu ~0 V, ust uc ~ +0,44 V);
// -0,25 V gurultu/ofset payidir. Esik tam olcege (-32768) yapistirilmaz: temas kaybinda A0 1 Mohm (ya da 100 kohm)
// cekmeyle GND'ye cekilse bile ADS giris empedansi farki doygunluga ulastirmayabilir (ornegin ~ -0,6 V).
// DONANIMDA DOGRULANACAK: esik 100 kohm ve 1 Mohm cekme direnciyle ayri ayri (temas kaybi okumasi < esik mi?).
constexpr int16_t ADS_NOBALL_RAW_MAX = -8000;
constexpr uint32_t ADS_RECHECK_TICKS = 100;     // yapilandirma yazmaci bu kadar tick'te bir dogrulanir (brownout)

// ---------------------------------------------------------------- zamanlama
// FreeRTOS tick 1 ms (CONFIG_FREERTOS_HZ = 1000; main.cpp'de dogrulanir). t_ms = tick sayisi * TS_MS (tamsayi).
constexpr uint32_t TS_MS = 10;             // kontrol/telemetri periyodu (= bb::kTsMs)
constexpr uint32_t SAMPLE_MS = 2;          // ADS okuma periyodu: 860 SPS'te ardisik donusumler ayri olsun
constexpr uint32_t UPPER_WINDOW = 10;      // 50 Hz centikli UST ZARF: son 10 ham ornek = 20 ms = tam sebeke periyodu.
                                           // 5 ornek (10 ms) arayli ciftler ortalanir (50 Hz sifirlanir), ciftlerin ikinci en buyugu alinir.
                                           // Pencere = 2 tick'lik ornek (UPPER_WINDOW == 2*TS_MS/SAMPLE_MS); neden: 1 Mohm cekmede A0 50 Hz kapar
constexpr uint32_t UPPER_MIN_VALID = 3;    // yedek yolda (en yeni 5 ornek) 2 temasli yoksa, temasli+no-ball I2C-gecerli ornek sayisi en az bu kadar degilse olcum yok

// ---------------------------------------------------------------- kiris
constexpr float BEAM_LEN_MM = 500.0f;      // Device ctor: L > 40 olmali (ref siniri L/2 - 20 > 0)
static_assert(BEAM_LEN_MM > 40.0f, "BEAM_LEN_MM > 40 mm olmali: REF/SIG siniri L/2 - 20 pozitif kalsin");

// ---------------------------------------------------------------- servo (MG996R)
constexpr uint32_t SERVO_PWM_HZ = 50;
constexpr uint8_t SERVO_PWM_BITS = 16;     // >= 14 (parts.md Sec. 3.2); 16 bit @ 50 Hz LEDC'te gecerli
constexpr uint8_t SERVO_LEDC_CHANNEL = 0;
constexpr float SERVO_LIMIT_DEG = 30.0f;   // = bb::kDefaultULimitDeg; ServoMap bunun disini asla komut etmez
constexpr float SERVO_RATE_DEG_S = 120.0f; // docs/protocol.md: servo hiz siniri (tezgah 2026-12-02: 300 sert, bilye sekiyor; benzetimde 120 = 300 basarim)
constexpr float SERVO_SETUP_RATE_DEG_S = 60.0f;  // (v2) SETUP modunda hiz siniri
// Aci -> darbe: 500..2500 us ~ 180 derece VARSAYIMI (parts.md satir 162, MG996R icin dogrulanmadi) = 11,11 us/derece.
// Isaret ve olcek gercek servo/kolla Task 14b/15b'de dogrulanir.
constexpr float SERVO_US_CENTER = 1500.0f; // 0 derece (kiris yatay)
constexpr float SERVO_US_PER_DEG = 2000.0f / 180.0f;
constexpr float SERVO_US_MIN = 1000.0f;    // guvenli darbe araligi (+-45 derece ~ +-500 us)
constexpr float SERVO_US_MAX = 2000.0f;

// ---------------------------------------------------------------- seri
constexpr uint32_t SERIAL_BAUD = 230400;

// ---------------------------------------------------------------- kalibrasyon (Task 14b dolduracak)
// ballbeam/calibration.py: u = (sayim - center) / scale, konum_mm = np.polyval(coeffs, u) (en yuksek derece basta);
// sayim = protokolun 0..65535 ham degeri. 13b'de KULLANILMAZ (ham RAW akisi kalibrasyonsuz); T satirindaki
// pos_mm 13b'de anlamsizdir (sabit 0). Task 14b gercek katsayilari yazar, 13c kullanir.
constexpr float CAL_CENTER = 0.0f;
constexpr float CAL_SCALE = 1.0f;
constexpr float CAL_COEFFS[3] = {0.0f, 0.0f, 0.0f};  // [a2, a1, a0]: ikinci derece, np.polyval sirasi

}  // namespace cfg
