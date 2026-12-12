// Firmware (protokol v2): ince donanim kabugu. Mantik Device.h / AdsRaw.h / UpperFilter.h / ServoMap.h / Settings.h'dedir.
//   - TUM I2C ayri FreeRTOS gorevinde (sensorTask, cekirdek 0, oncelik 2): sensor yokken / hat yuzerken I2C bloklasa
//     bile kontrol dongusu (cekirdek 1, loopTask) 100 Hz kalir. Paylasim: SensorShare.h SensorMailbox, portMUX kritik
//     bolge (yalniz kopyalama). Kontrol tick'i son 5 ornegin ust zarfini (ikinci en buyuk) alir; son ornek 2 tick'ten eskiyse olcum yok.
//   - ADS1115 (yalniz Wire, kutuphanesiz): fark A0-A1, +-1,024 V, surekli 860 SPS. Gorev her SAMPLE_MS (2 ms) bir ornek
//     (860 SPS'te ardisik donusumler ayri: 1,163 ms < 2 ms) alir. Yeniden yapilandirma geri cekilmesi 200 ms -> 1 s.
//   - VL53L0X (pololu/VL53L0X, 0x29): surekli mod, ~33 ms butce; BLOKLAMASIZ okuma (veri hazir biti). Init once tek
//     adres sondasi, basarisizsa 1 s -> 5 s geri cekilme; tof_ok=0.
//   - Servo (MG996R): LEDC 50 Hz, 16 bit. Hedef = Device::servoTargetDeg() (yon + trim + kirpma), hiz siniri
//     Device::servoRateDegS() (SETUP 60, digerleri 300 derece/s).
//   - Kalici ayar: Preferences (NVS) namespace "bb", anahtar "cfg" (Settings.h kaydi, CRC32).
//   - Seri: 230400 baud, LineReader (Device icinde). Protokol disi satir YAZILMAZ (uygulamada bad_lines olur).
// Device / Serial / servo yalniz loop() icinde (loopTask, CONFIG_ARDUINO_RUNNING_CORE = 1): Device kilitsiz. Wire yalniz sensorTask'ta.
#if defined(ARDUINO)

#include <Arduino.h>
#include <Preferences.h>
#include <VL53L0X.h>
#include <Wire.h>
#include <esp_log.h>

#include <new>

#include "AdsRaw.h"
#include "Device.h"
#include "UpperFilter.h"
#include "SensorShare.h"
#include "ServoMap.h"
#include "Settings.h"
#include "config.h"

// Tanilama: 1 yapilirsa control periyodu / is suresi / dusen satir sayaci TOPLANIR ve her 500 tick'te
// "# dbg ..." satiri yazilir. Bu satir protokol disidir (uygulamada bad_lines olur): URETIMDE 0 KALMALI.
#ifndef BB_DEBUG_TIMING
#define BB_DEBUG_TIMING 0
#endif

#if CONFIG_FREERTOS_HZ != 1000
#error "FreeRTOS tick 1 ms olmali (CONFIG_FREERTOS_HZ = 1000): SAMPLE_MS/TS_MS tick'e tam bolunur"
#endif
static_assert(cfg::TS_MS == bb::kTsMs, "TS_MS cihazin t_ms adimiyla ayni olmali (Device t_ms = tick * kTsMs)");
static_assert(cfg::SERVO_LIMIT_DEG == bb::kDefaultULimitDeg, "servo siniri PID u siniriyla ayni olmali");
static_assert(cfg::BEAM_LEN_MM == bb::kDefaultBeamLenMm, "Device kiris boyu config.h ile ayni olmali");
static_assert(cfg::TS_MS % cfg::SAMPLE_MS == 0 && cfg::UPPER_WINDOW == 2 * cfg::TS_MS / cfg::SAMPLE_MS,
              "pencere = 2 tick'lik ornek (gorev 2 ms'de bir ornek alir)");
static_assert(cfg::UPPER_WINDOW % 2 == 0 && (cfg::UPPER_WINDOW / 2) * cfg::SAMPLE_MS == 10,
              "cift araligi 10 ms (50 Hz'in yarim periyodu) olmali");
static_assert(cfg::SAMPLE_MS * cfg::ADS_SPS > 1000, "ornekler arasi bir ADS donusum suresinden uzun olmali");

namespace {

constexpr uint32_t kTofStepEvery = cfg::TS_MS / cfg::SAMPLE_MS;  // ToF servisi 10 ms'de bir (gorev 2 ms adimi)
constexpr uint32_t kAdsRetryMinMs = 200;          // ADS yeniden yapilandirma geri cekilmesi
constexpr uint32_t kAdsRetryMaxMs = 1000;
constexpr uint32_t kAdsRecheckMs = cfg::ADS_RECHECK_TICKS * cfg::TS_MS;  // saglikliyken yapilandirma dogrulama
constexpr uint32_t kTofRetryMinMs = 1000;         // ToF init geri cekilmesi
constexpr uint32_t kTofRetryMaxMs = 5000;
constexpr uint32_t kSensorTaskStackBytes = 6144;
constexpr UBaseType_t kSensorTaskPrio = 2;
constexpr BaseType_t kSensorTaskCore = 0;
constexpr float kTickS = static_cast<float>(cfg::TS_MS) / 1000.0f;
constexpr uint16_t kTofMaxRangeMm = 2000;         // bunun ustu / hata: gecersiz
constexpr uint32_t kTofTimingBudgetUs = 33000;
constexpr uint8_t kTofDataReadyMask = 0x07;       // RESULT_INTERRUPT_STATUS dusuk 3 bit

// Cikis satirini yalniz TAMAMI sigarsa yazar: Serial.write bloklamaz, kismi satir (= bad_line) olusmaz.
// Sigmazsa satir dusurulur ve sayilir (TX tamponu 1024 B, 100 Hz T satiri ~7,5 kB/s < 23 kB/s hat hizi).
class SerialSink final : public bb::Sink {
public:
    void write(const char* data, size_t len) override {
        if (static_cast<size_t>(Serial.availableForWrite()) >= len) {
            Serial.write(reinterpret_cast<const uint8_t*>(data), len);
        } else {
            ++dropped;
        }
    }
    uint32_t dropped = 0;
};

// Kalici bellek (NVS). Yazma: putBytes; Device SAVE'de geri okuyup karsilastirir (tutmazsa E,store).
class PrefsStore final : public bb::SettingsStore {
public:
    bool load(bb::Settings* out) override {
        *out = bb::Settings();
        Preferences p;
        if (!p.begin("bb", true)) return false;  // ad alani yok: ilk acilis
        uint8_t buf[bb::kSettingsBytes];
        const size_t n = p.getBytes("cfg", buf, sizeof buf);
        p.end();
        return n == bb::kSettingsBytes && bb::deserializeSettings(buf, n, out);
    }
    bool save(const bb::Settings& s) override {
        uint8_t buf[bb::kSettingsBytes];
        if (bb::serializeSettings(s, buf, sizeof buf) != bb::kSettingsBytes) return false;
        Preferences p;
        if (!p.begin("bb", false)) return false;
        const size_t n = p.putBytes("cfg", buf, sizeof buf);
        p.end();
        return n == bb::kSettingsBytes;
    }
};

// Device NVS'ten ayar okur: global kurucu zamaninda NVS hazir degildir -> setup()'ta yerlestirilerek olusturulur.
PrefsStore g_store;
alignas(bb::Device) uint8_t g_dev_mem[sizeof(bb::Device)];
bb::Device* g_dev = nullptr;
SerialSink g_sink;
portMUX_TYPE g_mux = portMUX_INITIALIZER_UNLOCKED;
bb::SensorMailbox<cfg::UPPER_WINDOW> g_box;  // sensorTask yazar, controlTick okur; erisim yalniz g_mux altinda
// --- yalniz sensorTask'in kullandigi durum
bool g_ads_ready = false;
bb::Backoff g_ads_backoff(kAdsRetryMinMs, kAdsRetryMaxMs);
uint32_t g_ads_next_check_ms = 0;
VL53L0X g_tof;
bool g_tof_ok = false;             // sensor I2C'de yanit veriyor
bool g_tof_valid = false;          // son okuma menzil icinde
uint16_t g_tof_mm = 0;
uint32_t g_tof_seq_seen = 0;       // kontrol dongusu: son gorulen ToF ornek sayaci
uint32_t g_tof_last_ms = 0;        // son basarili (menzil icinde) okumanin zamani
bb::Backoff g_tof_backoff(kTofRetryMinMs, kTofRetryMaxMs);
// --- yalniz loop() (kontrol)
uint32_t g_tick = 0;  // kontrol tick sayaci: t_ms = g_tick * TS_MS (tamsayi, Device icinde)
float g_servo_deg = 0.0f;
TickType_t g_last_wake = 0;

// ---------------------------------------------------------------- ADS1115 (Wire)
bool adsWriteReg(uint8_t reg, uint16_t v) {
    Wire.beginTransmission(cfg::ADS_ADDR);
    Wire.write(reg);
    Wire.write(static_cast<uint8_t>(v >> 8));
    Wire.write(static_cast<uint8_t>(v & 0xFF));
    return Wire.endTransmission() == 0;
}

// Isaretci yazilir, sonra 2 bayt okunur; NACK / kisa okuma -> false (cagiran onceki degeri KULLANMAZ).
bool adsReadReg(uint8_t reg, uint16_t* v) {
    Wire.beginTransmission(cfg::ADS_ADDR);
    Wire.write(reg);
    if (Wire.endTransmission() != 0) return false;
    if (Wire.requestFrom(static_cast<uint16_t>(cfg::ADS_ADDR), static_cast<uint8_t>(2), true) != 2) return false;
    const int hi = Wire.read();
    const int lo = Wire.read();
    if (hi < 0 || lo < 0) return false;
    *v = static_cast<uint16_t>((hi << 8) | lo);
    return true;
}

// OS biti (15) okumada donusum durumunu verir; geri kalan 15 bit yazilanla ayni olmali.
bool adsConfigMatches() {
    uint16_t rb = 0;
    return adsReadReg(bb::ads::REG_CONFIG, &rb) && (rb & 0x7FFFu) == (bb::ads::configWord() & 0x7FFFu);
}

bool adsConfigure() {
    return adsWriteReg(bb::ads::REG_CONFIG, bb::ads::configWord()) && adsConfigMatches();
}

void publishAds(bool ok, int16_t v) {
    const uint32_t now = millis();
    portENTER_CRITICAL(&g_mux);
    g_box.pushAds(ok, v, now);
    portEXIT_CRITICAL(&g_mux);
}

void publishAdsOk(bool ok) {
    portENTER_CRITICAL(&g_mux);
    g_box.setAdsOk(ok);
    portEXIT_CRITICAL(&g_mux);
}

void publishTof() {
    portENTER_CRITICAL(&g_mux);
    g_box.setTof(g_tof_ok, g_tof_valid, g_tof_mm, g_tof_last_ms);
    portEXIT_CRITICAL(&g_mux);
}

void adsLost(uint32_t now) {
    g_ads_ready = false;
    publishAdsOk(false);
    g_ads_backoff.success();  // ilk yeniden deneme 200 ms sonra
    g_ads_backoff.schedule(now);
}

// Her SAMPLE_MS'de bir: hata -> eksik ornek (onceki deger tekrarlanmaz). ADS yoksa geri cekilmeyle yeniden yapilandirir
// (200 ms -> 1 s); saglikliyken yapilandirmayi 1 s'de bir dogrular (brownout -> tek atimlik 128 SPS +-2,048 V varsayilani).
void adsStep() {
    const uint32_t now = millis();
    if (g_ads_ready) {
        uint16_t v = 0;
        if (adsReadReg(bb::ads::REG_CONVERSION, &v)) {
            publishAds(true, bb::ads::rawFromBytes(static_cast<uint8_t>(v >> 8), static_cast<uint8_t>(v & 0xFF)));
        } else {
            publishAds(false, 0);
            adsLost(millis());
            return;
        }
        if (static_cast<int32_t>(now - g_ads_next_check_ms) >= 0) {
            g_ads_next_check_ms = now + kAdsRecheckMs;
            if (!adsConfigMatches()) adsLost(millis());
        }
        return;
    }
    publishAds(false, 0);
    if (!g_ads_backoff.due(now)) return;
    if (adsConfigure()) {
        g_ads_ready = true;
        g_ads_backoff.success();
        g_ads_next_check_ms = millis() + kAdsRecheckMs;
        publishAdsOk(true);
    } else {
        g_ads_backoff.fail();
        g_ads_backoff.schedule(millis());
    }
}

// ---------------------------------------------------------------- VL53L0X (bloklamasiz)
// Hat yuzerken init() uzun bloklanir: once tek adres sondasi (yanit yoksa init denenmez).
bool tofProbe() {
    Wire.beginTransmission(cfg::TOF_ADDR);
    return Wire.endTransmission() == 0;
}

void tofInit() {
    g_tof.setTimeout(100);  // yalniz init() icindeki beklemeler; okuma yolunda hic beklenmez
    g_tof_ok = tofProbe() && g_tof.init() && g_tof.setMeasurementTimingBudget(kTofTimingBudgetUs);
    if (g_tof_ok) g_tof.startContinuous();
    g_tof_valid = false;
}

void tofLost(uint32_t now) {
    g_tof_ok = g_tof_valid = false;
    g_tof_backoff.success();  // ilk yeniden deneme 1 s sonra
    g_tof_backoff.schedule(now);
}

// Her 10 ms'de: veri hazir biti (REG 0x13 & 0x07) yoksa HIC beklemeden doner. I2C hatasi -> tof_ok=0, geri cekilmeli init.
void tofStep() {
    const uint32_t now = millis();
    if (!g_tof_ok) {
        if (!g_tof_backoff.due(now)) return;
        tofInit();
        if (g_tof_ok) {
            g_tof_backoff.success();
        } else {
            g_tof_backoff.fail();
            g_tof_backoff.schedule(millis());
        }
        publishTof();
        return;
    }
    const uint8_t status = g_tof.readReg(VL53L0X::RESULT_INTERRUPT_STATUS);
    if (g_tof.last_status != 0) {
        tofLost(now);
        publishTof();
        return;
    }
    if ((status & kTofDataReadyMask) != 0) {
        const uint16_t range = g_tof.readReg16Bit(VL53L0X::RESULT_RANGE_STATUS + 10);
        const bool i2c_ok = g_tof.last_status == 0;
        g_tof.writeReg(VL53L0X::SYSTEM_INTERRUPT_CLEAR, 0x01);
        if (!i2c_ok) {
            tofLost(now);
            publishTof();
            return;
        }
        if (range <= kTofMaxRangeMm) {  // 8190/8191/65535: menzil disi
            g_tof_mm = range;
            g_tof_last_ms = millis();
            g_tof_valid = true;
        } else {
            g_tof_valid = false;
        }
    }
    publishTof();
}

// Tum I2C burada. Bloklansa bile yalniz bu gorev gecikir; kontrol dongusu paylasilan son olcumun yasina bakar.
void sensorTask(void*) {
    Wire.begin(static_cast<int>(cfg::PIN_I2C_SDA), static_cast<int>(cfg::PIN_I2C_SCL));
    Wire.setClock(cfg::I2C_CLOCK_HZ);
    Wire.setTimeOut(cfg::I2C_TIMEOUT_MS);
    g_ads_backoff.schedule(millis());
    g_tof_backoff.schedule(millis());
    TickType_t wake = xTaskGetTickCount();
    uint32_t n = 0;
    for (;;) {
        if (xTaskDelayUntil(&wake, pdMS_TO_TICKS(cfg::SAMPLE_MS)) == pdFALSE) wake = xTaskGetTickCount();  // gecikmeyi telafi etme
        adsStep();
        if (++n % kTofStepEvery == 0) tofStep();
    }
}

// ---------------------------------------------------------------- servo (LEDC)
void servoWrite(float deg) {
    ledcWrite(cfg::SERVO_LEDC_CHANNEL, bb::servoDuty(bb::servoPulseUs(deg)));
}

#if BB_DEBUG_TIMING
uint32_t g_dbg_last_us = 0, g_dbg_max_period_us = 0, g_dbg_max_work_us = 0, g_dbg_overruns = 0;
#endif

// ---------------------------------------------------------------- 100 Hz kontrol tick'i
void controlTick() {
#if BB_DEBUG_TIMING
    const uint32_t t0 = micros();
    if (g_tick > 0) {
        const uint32_t period = t0 - g_dbg_last_us;
        if (period > g_dbg_max_period_us) g_dbg_max_period_us = period;
    }
    g_dbg_last_us = t0;
#endif
    for (int n = Serial.available(); n > 0; --n) {  // komutlar tick'ten ONCE islenir
        const int c = Serial.read();
        if (c < 0) break;
        g_dev->onByte(static_cast<uint8_t>(c), g_sink);
    }

    const uint32_t now = millis();
    portENTER_CRITICAL(&g_mux);
    const bb::SensorSnapshot snap = g_box.snapshot(now, cfg::UPPER_MIN_VALID);
    portEXIT_CRITICAL(&g_mux);
    bb::Measurement m = bb::ads::measurementFromUpper(snap.have_upper, snap.upper);
    m.ads_ok = snap.ads_ok;
    m.tof_ok = snap.tof_ok;
    m.tof_valid = snap.tof_valid;
    m.tof_mm = snap.tof_mm;
    m.tof_new = snap.tof_seq != g_tof_seq_seen;  // yeni ToF ornegi: gozlemleyici duzeltmesi (Observer.h)
    g_tof_seq_seen = snap.tof_seq;
    g_dev->tick(g_tick++, m, g_sink);

    // Servo Device'in hedefini izler: fiziksel aci = yon*u + trim, SETUP'ta 60, digerlerinde 300 derece/s.
    g_servo_deg = bb::slewStep(g_servo_deg, g_dev->servoTargetDeg(), g_dev->servoRateDegS() * kTickS);
    servoWrite(g_servo_deg);

#if BB_DEBUG_TIMING
    const uint32_t work = micros() - t0;
    if (work > g_dbg_max_work_us) g_dbg_max_work_us = work;
    if (g_tick % 500 == 0) {
        Serial.printf("# dbg max_period_us=%lu max_work_us=%lu overruns=%lu dropped=%lu ads_ready=%d\n",
                      static_cast<unsigned long>(g_dbg_max_period_us), static_cast<unsigned long>(g_dbg_max_work_us),
                      static_cast<unsigned long>(g_dbg_overruns), static_cast<unsigned long>(g_sink.dropped),
                      snap.ads_ok ? 1 : 0);
        g_dbg_max_period_us = g_dbg_max_work_us = 0;
    }
#endif
}

}  // namespace

void setup() {
    // ESP-IDF calisma zamani gunlukleri ("E (1234) tag: ...") UART0'a yazilir ve uygulamada bad_lines olur; CORE_DEBUG_LEVEL
    // yalniz Arduino log_x makrolarini keser. (ROM onyukleyici 115200 metni bastirilamaz.)
    esp_log_level_set("*", ESP_LOG_NONE);

    // Ayarlar (trim/yon/kalibrasyon) NVS'ten yuklenir; servo ilk darbesi trim dahil (IDLE: 0 derece + trim).
    g_dev = new (g_dev_mem) bb::Device(cfg::BEAM_LEN_MM, &g_store);
    g_servo_deg = g_dev->servoTargetDeg();

    // Servo ONCE: duty yazilir, sonra pin baglanir: ilk darbe zaten hedefte.
    ledcSetup(cfg::SERVO_LEDC_CHANNEL, cfg::SERVO_PWM_HZ, cfg::SERVO_PWM_BITS);
    servoWrite(g_servo_deg);
    ledcAttachPin(cfg::PIN_SERVO, cfg::SERVO_LEDC_CHANNEL);

    Serial.setRxBufferSize(512);   // begin()'den ONCE
    Serial.setTxBufferSize(1024);  // 0'dan buyuk TX tamponu: write() FIFO dolunca bloklamaz
    Serial.begin(cfg::SERIAL_BAUD);

    // I2C ayri gorevde: setup() sensorleri beklemez.
    xTaskCreatePinnedToCore(sensorTask, "sensor", kSensorTaskStackBytes, nullptr, kSensorTaskPrio, nullptr,
                            kSensorTaskCore);

    g_last_wake = xTaskGetTickCount();
}

void loop() {
    // Sabit 10 ms'lik kontrol adimi; xTaskDelayUntil mutlak zamana kilitlidir (kayma yok). Iptal edilen tick (pdFALSE)
    // telafi edilir; t_ms yine de tick SAYISINDAN gelir.
#if BB_DEBUG_TIMING
    if (xTaskDelayUntil(&g_last_wake, pdMS_TO_TICKS(cfg::TS_MS)) == pdFALSE) ++g_dbg_overruns;
#else
    vTaskDelayUntil(&g_last_wake, pdMS_TO_TICKS(cfg::TS_MS));
#endif
    controlTick();
}

#endif  // ARDUINO
