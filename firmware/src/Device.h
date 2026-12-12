// Cihaz mantigi: durum makinesi, ariza mantigi, komut uygulama, tick. Donanimsiz (Arduino/FreeRTOS yok),
// heap/String/istisna yok. Davranis kaynagi: docs/protocol.md "Cihaz durum makinesi" ve referans uygulama
// ballbeam/fake_esp32.py (tick sirasi aynidir: komutlar -> ref -> olcum -> ariza -> PID -> satir).
//
// Donanim kabugu (Task 13b) her 10 ms'de:  bayt -> onByte(), sonra tick(k, olcum, sink); servoya servoTargetDeg()
// (fiziksel aci: yon + trim + kirpma) servoRateDegS() hiz siniriyla verilir. u (donus degeri) T satirindaki komuttur.
// Komutlar tick'ten ONCE islenir; SIG "komutun islendigi tick'ten" baslar (bekleyen bayrak, sonraki tick'te).
// Protokol v2: SETUP modu, kalibrasyon (konum = tel_k*adc + tel_b), kalici ayar (SettingsStore), K satirlari,
// temas kopmasi koprusu. Protokol v2.1: SRC (ana sensor), ToF modu (konum = tof_k*tof_mm + tof_b, gecersizlikte
// 30 tick son konum, 31. tick FAULT_NOBALL; tel kopru/mismatch kapali; ADS yokken drops sayilmaz).
// Protokol v2.1 (zone) / v2.2: SRC,1 ToF bolgesi modu = durum gozlemcisi (Observer.h) + ToF gecerlilik penceresi (ham <=
// kTofValidMaxMm) + hedef kirpmasi; SRC,2 fuzyon (ToF penceresi + araliklu tel); LOG,1: F satiri (yeni ToF orneginde).
#pragma once

#include <math.h>
#include <stddef.h>
#include <stdint.h>

#include "Format.h"
#include "LineReader.h"
#include "Observer.h"
#include "Pid.h"
#include "Protocol.h"
#include "Saturate.h"
#include "ServoMap.h"
#include "Settings.h"
#include "Signals.h"

#if defined(__FAST_MATH__)
#error "-ffast-math kapali olmali: isfinite korumalari silinir."
#endif

namespace bb {

constexpr uint32_t kTsMs = 10;  // kontrol/telemetri periyodu
constexpr float kTs = static_cast<float>(kTsMs) / 1000.0f;
constexpr float kDefaultBeamLenMm = 500.0f;  // config.h (Task 13b) BEAM_LEN_MM ile ayni olmali
constexpr float kRefMarginMm = 20.0f;        // |ref| <= L/2 - 20
constexpr float kEndMarginMm = 10.0f;        // |pos| > L/2 - 10 (240): FAULT_END (tampon okumasi >= 245)
constexpr float kEndClearMm = 20.0f;         // |pos| < L/2 - 20 (230): mandal temizlenir (histerezis 10 mm)
constexpr uint8_t kFaultHoldTicks = 10;      // kosul bu kadar ardisik tick yokken mod geri gelir
constexpr size_t kOutLineCap = 96;           // en uzun T satiri ~75 bayt; K,cfg <= ~90
constexpr uint32_t kStatPeriodTicks = 10;    // K,stat 10 Hz
constexpr float kMismatchMm = 30.0f;         // tel ve ToF konumu farki bunu asarsa mismatch
constexpr uint8_t kBridgePredictTicks = 15;  // temas kopmasi: son konum + hiz tahmini suresi (150 ms; tezgah: kopma kosulari 1-15 tick)
constexpr float kWireRangeMarginMm = 15.0f;  // tel konumu |x| > L/2 + bu kadarsa tick TEMAS YOK (direncli temas A0'i yalniz asagi ceker)
constexpr uint8_t kBridgeTofTicks = 30;      // ToF kalibreli/gecerliyse toplam kopru suresi (SRC,0 tel kopru ve SRC,1 ToF)
constexpr uint8_t kBridgeFusionTicks = 100;  // SRC,2 olcumsuz kopru (tezgah 2026-12-02: yuvarlanirken kuru temas kosulari 42-66 tick); fake BRIDGE_FUSION_TICKS
constexpr uint16_t kTofValidMaxMm = 100;     // ToF ham okuma bundan buyukse tunel zemini (gecersiz); observer.TOF_VALID_MAX_MM
constexpr float kTofBumperMm = 248.0f;       // ToF ucundaki tamponda bilye merkezi (controller.TOF_BUMPER_MM)
constexpr float kTofZoneMarginMm = 10.0f;    // SRC,1 hedef araligi bolge uclarindan bu kadar ic
constexpr float kVelAlpha = 0.3f;            // tel hizi (mm/tick) birinci derece suzgec katsayisi
// (v2.2) Temas uyandirma (SRC,2, RUN istenmisken, FAULT_END haric; fake WAKE_* ikizi): tel kWakeAfterTicks ardisik
// tick temassiz VE bilye neredeyse duruyorsa (gozlemleyici kurulmamis ya da |v| < kWakeMaxSpeedMmS) u'ya +-kWakeAmpDeg kare dalga eklenir (kWakeHalfTicks'te yon degisir). Tezgah 2026-12-02: 11 g bilye
// durunca uA olcum akiminda temas kurulmuyor (kuru temas); +-1 derece titresim temasi geri getirdi.
// RUN cikis suzgeci (controller.U_FILTER_TAU_S ikizi): u birinci derece alcak geciren suzgecten gecer; ariza u=0 aninda,
// suzgec son cikistan surer. Tezgah 2026-12-02: sert yon degisiminde bilye sekiyordu; 0,05 s k_s x2'ye kadar kararli.
constexpr float kUFilterTauS = 0.05f;
// Uctan kurtarma (RUN istenmisken FAULT_END; fake END_RECOVER_DEG ikizi): servo duz durmak yerine kirisi merkeze dogru
// kEndRecoverDeg (ULIM'i asmaz) eger. Tezgah 2026-12-02: bilye uca dayaninca sistem sonsuza dek bekliyordu.
constexpr float kEndRecoverDeg = 15.0f;
// Yumusak Coulomb surtunme telafisi (fake_esp32.FRICTION_* ikizi): SRC,2 RUN, ariza yokken servoya giden aci
// u_lin + kFrictionCompDeg*tanh(u_lin/kFrictionWidthDeg), ULIM'e kirpilir; cikis suzgecinden SONRA, uyandirmadan ONCE.
// Gozlemleyici yalniz u_lin (+ uyandirma) gorur. Tezgah 2026-12-03: MG996R olu bandi + ~6 derece ray surtunmesi.
constexpr float kFrictionCompDeg = 6.0f;
constexpr float kFrictionWidthDeg = 2.0f;
constexpr uint8_t kWakeAfterTicks = 20;
constexpr float kWakeMaxSpeedMmS = 30.0f;  // bundan hizli bilyede titresim yok (v: gozlemleyici mm/s)
constexpr uint8_t kWakeHalfTicks = 10;
constexpr float kWakeAmpDeg = 1.0f;
constexpr float kSetupRateDegS = cfg::SERVO_SETUP_RATE_DEG_S;
static_assert(kMaxTMs == 0xFFFFFFFFu, "t_ms uint32 modulu: tick * kTsMs uint32 aritmetigiyle sarar");

// Cikis satirlari buraya yazilir (donanimda Serial). data '\n' ile biter; len '\n' dahil, NUL haric.
class Sink {
public:
    virtual void write(const char* data, size_t len) = 0;

protected:
    ~Sink() = default;
};

struct Measurement {
    bool valid = false;   // tel temasi var mi (sonlu olmayan konum da "yok" sayilir)
    uint16_t adc = 0;     // ham sayim 0..65535 (R satiri); konum = tel_k*adc + tel_b (Device cevirir)
    bool tof_valid = false;  // ToF okumasi gecerli (bilye yuzeyine mesafe)
    bool tof_new = false;    // (v2.2) bu tick'te YENI bir ToF ornegi geldi (gozlemleyici duzeltmesi)
    uint16_t tof_mm = 0;     // sensorden bilye yuzeyine mm
    bool ads_ok = false, tof_ok = false;  // I2C'de yanit veriyorlar mi (K,stat)
    // Test/simulasyon yolu: true ise pos_mm dogrudan mm olarak kullanilir (kalibrasyon atlanir). Donanimda HEP false.
    bool pos_is_mm = false;
    float pos_mm = 0.0f;
};

class Device {
public:
    // store: kalici ayar bellegi (nullptr: yok, SAVE E,store). Acilista ayarlar yuklenir; yoksa/bozuksa varsayilan.
    explicit Device(float beam_len_mm = kDefaultBeamLenMm, SettingsStore* store = nullptr)
        : half_mm_(beam_len_mm / 2.0f),
          ref_limit_mm_(half_mm_ - kRefMarginMm),
          pid_(kDefaultKp, kDefaultKi, kDefaultKd, kTs),
          store_(store) {
        Settings loaded;
        if (store_ && store_->load(&loaded) && settingsValid(loaded)) {
            s_ = loaded;
            persisted_ = loaded;
        }
    }

    // Test/ayar: temas kopmasi koprusu sureleri (tick). (0, 0): kopru kapali. Uretimde varsayilan 5/30.
    // Test: RUN cikis suzgeci (v1 vektorleri/PID birim testleri suzgecsiz yazildi). Uretimde acik.
    void setOutputFilter(bool on) { u_filter_ = on; }
    // Test: uctan kurtarma (v1 vektorleri FAULT_END'de u=0 ile yazildi). Uretimde acik.
    void setEndRecovery(bool on) { end_recover_ = on; }
    // Test: surtunme telafisi (eski vektor/birim testleri telafisiz yazildi). Uretimde acik.
    void setFrictionComp(bool on) { friction_comp_ = on; }
    void setBand(float mm) { pid_.setBand(mm); }  // testler: tolerans bandi (varsayilan kDefaultBandMm)
    void setBridgeLimits(uint8_t predict_ticks, uint8_t tof_ticks) {
        bridge_predict_ = predict_ticks;
        bridge_tof_ = tof_ticks;
    }

    // Bayt akisi girisi: LineReader + onLine/onBadLine.
    void onByte(uint8_t b, Sink& out) {
        switch (rx_.feed(b)) {
            case LineReader::Status::Line: onLine(rx_.line(), out); break;
            case LineReader::Status::Bad: onBadLine(out); break;
            case LineReader::Status::Pending: break;
        }
    }

    // Tam satir ('\0'lu, satir sonu soyulmus): once uygula, basariliysa A,<cmd>; reddedilirse E,... ve
    // durum degismez.
    void onLine(const char* line, Sink& out) {
        Command c;
        if (!parseCommand(line, &c)) {
            reply(out, c.error == ErrorReason::None ? ErrorReason::Unknown : c.error);
            return;
        }
        const ErrorReason r = apply(c);
        if (r != ErrorReason::None) {
            reply(out, r);
            return;
        }
        char buf[kOutLineCap];
        if (c.type == CmdType::Cfg) emit(out, buf, formatCfg(buf, sizeof buf, s_, isSaved()));  // once K,cfg sonra A,CFG
        emit(out, buf, formatAck(buf, sizeof buf, c.type));
    }

    // LineReader::Status::Bad (cok uzun / ASCII-disi / NUL) icin.
    void onBadLine(Sink& out) { reply(out, ErrorReason::Unknown); }

    // Bir kontrol adimi. tick_index uint32 sarar; t_ms = tick * kTsMs uint32 modulu.
    // Dondurdugu: servoya komut edilen aci (derece) = T satirindaki u.
    float tick(uint32_t tick_index, const Measurement& m, Sink& out) {
        const uint32_t t_ms = tick_index * kTsMs;
        if (sig_pending_) {
            sig_start_ = tick_index;
            sig_pending_ = false;
        }
        // tamsayi fark once (float hassasiyeti uzun kosuda kaybolmaz), sonra saniyeye
        const float ref_raw =
            sig_active_ ? sig_(static_cast<float>(tick_index - sig_start_) * kTs) : ref_;
        float ref = ref_raw;
        if (s_.src == 1 && s_.hasTofCal()) {  // controller.tof_zone_ref_limits ikizi
            const float a = s_.tof_k > 0.0f ? -kTofBumperMm : kTofBumperMm;
            const float b = s_.tof_k * static_cast<float>(kTofValidMaxMm) + s_.tof_b;
            const float lo = fmaxf(fminf(a, b) + kTofZoneMarginMm, -ref_limit_mm_);
            float hi = fminf(fmaxf(a, b) - kTofZoneMarginMm, ref_limit_mm_);
            if (hi < lo) hi = lo;
            ref = ref_raw < lo ? lo : (ref_raw > hi ? hi : ref_raw);
        }

        // --- tel okumasi -> mm (tel kalibrasyonu yoksa 0); gecerlilik tel temasindan
        const bool obs_mode = s_.src >= 1;  // gozlemleyicili mod: 1 ToF bolgesi, 2 fuzyon
        bool contact = m.valid;
        float meas = 0.0f;
        if (contact) {
            meas = m.pos_is_mm ? m.pos_mm : (s_.hasTelCal() ? s_.tel_k * static_cast<float>(m.adc) + s_.tel_b : 0.0f);
            contact = isfinite(meas);
            // Tel aralik kapisi (kalibrasyonlu adc yolu): kirisin disindaki okuma temas kopmasidir (kopma/drops/kopru/NOBALL ayni yol).
            if (contact && !m.pos_is_mm && s_.hasTelCal() && fabsf(meas) > half_mm_ + kWireRangeMarginMm) contact = false;
        }
        if (prev_contact_ && !contact && m.ads_ok) ++drops_;  // ADS yokken (ToF modu) kopma olayi sayilmaz
        if (contact && !obs_mode) {
            if (prev_contact_) vel_ += kVelAlpha * ((meas - last_pos_) - vel_);  // aradaki kopmada hiz korunur
            last_pos_ = meas;  // son GERCEK tel olcumu (kopru tahminleri buraya yazilmaz)
        }
        prev_contact_ = contact;
        if (contact) dry_ticks_ = 0;
        else if (dry_ticks_ < 65535) ++dry_ticks_;

        const bool tof_pos_ok = m.tof_valid && s_.hasTofCal();
        const float tof_pos = tof_pos_ok ? s_.tof_k * static_cast<float>(m.tof_mm) + s_.tof_b : 0.0f;
        mismatch_ = !obs_mode && contact && s_.hasTelCal() && tof_pos_ok && fabsf(meas - tof_pos) > kMismatchMm;
        tof_report_mm_ = m.tof_valid ? static_cast<int32_t>(m.tof_mm) : -1;

        // --- temas kopmasi koprusu (yalniz RUN/OPEN, kalibrasyon varken; fake_esp32._measure ile ayni)
        const bool controlled = mode_ == State::Run || mode_ == State::Open;
        bool ball = contact;
        float pos = last_pos_;  // topsuz: son gecerli olcum
        float fault_pos = 0.0f;
        uint8_t used = 0;
        if (obs_mode) {
            // Gozlemleyicili mod (fake_esp32._measure_tof ile ayni): gecerli ToF (taze, kalibreli, pencere ici) ve (SRC,2)
            // kalibreli tel temasi duzeltme yapar; olcum yokken model tahmini. Olcumsuz tick n <= 30 surer, n = 31 NOBALL.
            const bool tof_ok = m.tof_valid && s_.hasTofCal() && m.tof_mm <= kTofValidMaxMm;
            bool has_tof_y = false;
            float y_tof = 0.0f;
            if (tof_ok) {
                tof_pos_held_ = s_.tof_k * static_cast<float>(m.tof_mm) + s_.tof_b;
                if (m.tof_new) has_tof_y = true, y_tof = tof_pos_held_;
            }
            const bool wire_ok = s_.src == 2 && contact && s_.hasTelCal();
            const uint8_t bridge = s_.src == 2 ? kBridgeFusionTicks : kBridgeTofTicks;  // olcumsuz kopru siniri
            if (tof_ok || wire_ok) {
                tof_invalid_ = 0;
            } else {
                if (tof_invalid_ < 255) ++tof_invalid_;
                if (tof_invalid_ == bridge + 1) obs_.reset();
            }
            if (tof_invalid_ <= bridge) used = obs_.correct(s_.src == 2, has_tof_y, y_tof, wire_ok, meas, s_.hasTelCal() && s_.tel_k < 0.0f);
            pos = obs_.initialized() ? obs_.x() : last_pos_;
            last_pos_ = est_ = pos;
            fault_pos = wire_ok ? pos : (tof_ok ? tof_pos_held_ : pos);  // tel varken x-sapka: direncli tek ornek FAULT_END acmasin
            ball = tof_invalid_ <= bridge;
        } else if (contact) {
            bridge_ticks_ = 0;
            est_ = meas;
            pos = meas;
        } else {
            if (bridge_ticks_ < 255) ++bridge_ticks_;
            if (controlled && s_.hasTelCal()) {
                if (bridge_ticks_ <= bridge_predict_) {
                    est_ += vel_;
                    pos = est_, ball = true;
                } else if (bridge_ticks_ <= bridge_tof_ && tof_pos_ok && fabsf(tof_pos) <= half_mm_) {
                    est_ = tof_pos;
                    pos = est_, ball = true;
                }
            }
        }

        const float fault_check_pos = obs_mode ? fault_pos : pos;
        updateFaults(ball, fault_check_pos);
        const float f_x = obs_.x(), f_v = obs_.v();  // F satiri: duzeltme sonrasi (kontrol ve advance oncesi)
        State state;
        float u;
        if (activeFault()) {
            state = fault_ == Fault::End ? State::FaultEnd : State::FaultNoBall;
            u = 0.0f;
            if (fault_ == Fault::End && mode_ == State::Run && end_recover_) {  // uctan kurtarma: merkeze dogru egim
                const float r = fminf(kEndRecoverDeg, pid_.uLimitDeg());
                u = fault_check_pos > 0.0f ? -r : r;
            }
        } else if (mode_ == State::Run) {
            state = State::Run;
            // gozlemleyicili modda kurulmadan bayat konumla surme: kirisi duz tut (tezgah 2026-12-02)
            u = obs_mode ? (obs_.initialized() ? pid_.stepState(ref, obs_.x(), obs_.v()) : 0.0f) : pid_.step(ref, pos);
            if (u_filter_) u = u_f_ + (kTs / (kUFilterTauS + kTs)) * (u - u_f_);  // cikis suzgeci
        } else if (mode_ == State::Open) {
            state = State::Open;
            u = ang_;
        } else if (mode_ == State::Setup) {
            state = State::Setup;
            u = srv_;
        } else {
            state = State::Idle;
            u = 0.0f;
        }
        u_f_ = u;
        if (friction_comp_ && s_.src == 2 && state == State::Run) {  // yalniz ariza disi RUN (state: FaultEnd/NoBall degil)
            const float lim = pid_.uLimitDeg();
            const float c = u + kFrictionCompDeg * tanhf(u / kFrictionWidthDeg);
            u = fminf(fmaxf(c, -lim), lim);
        }
        const float wake = wakeDither();
        u += wake;
        last_u_ = u;
        if (obs_mode) obs_.advance(u_f_ + wake, servoRateDegS() * kTs);

        char buf[kOutLineCap];
        emit(out, buf,
             raw_ ? formatRaw(buf, sizeof buf, t_ms, contact ? m.adc : 0u)
                  : formatTelemetry(buf, sizeof buf, t_ms, ref, pos, u, state));
        if (log_ && obs_mode && m.tof_new && obs_.initialized())
            emit(out, buf, formatFusion(buf, sizeof buf, t_ms, contact ? m.adc : 0u, static_cast<int32_t>(m.tof_mm), f_x, f_v, u, used));
        if (tick_index % kStatPeriodTicks == 0)
            emit(out, buf,
                 formatStat(buf, sizeof buf, t_ms, m.ads_ok, m.tof_ok, s_.calOk(), tof_report_mm_, drops_, mismatch_));
        return u;
    }

    // Salt okunur gorunumler (test/tanilama).
    State mode() const { return mode_; }  // istenen mod: Idle | Run | Open
    bool rawMode() const { return raw_; }
    float ref() const { return ref_; }  // statik referans
    bool signalActive() const { return sig_active_; }
    const Pid& pid() const { return pid_; }
    const Settings& settings() const { return s_; }
    // Servoya gidecek fiziksel hedef aci (dir*u + trim, +-30 kirpilmis) ve hiz siniri (SETUP'ta 60, digerinde 300 derece/s).
    float servoTargetDeg() const { return servoPhysicalDeg(last_u_, s_.dir, s_.trim_us); }
    float servoRateDegS() const { return mode_ == State::Setup ? kSetupRateDegS : rate_deg_s_; }

private:
    float wakeDither() const {
        if (s_.src != 2 || mode_ != State::Run || dry_ticks_ < kWakeAfterTicks || (activeFault() && fault_ == Fault::End))
            return 0.0f;
        if (obs_.initialized() && fabsf(obs_.v()) >= kWakeMaxSpeedMmS) return 0.0f;
        return ((dry_ticks_ - kWakeAfterTicks) / kWakeHalfTicks) % 2 == 0 ? kWakeAmpDeg : -kWakeAmpDeg;
    }

    enum class Fault : uint8_t { None, End, NoBall };

    static bool toFloat(double v, float* out) {
        *out = saturateToFloat(v);
        return isfinite(*out);
    }
    static void emit(Sink& out, const char* buf, int n) {
        if (n > 0) out.write(buf, static_cast<size_t>(n));
    }
    static void reply(Sink& out, ErrorReason r) {
        char buf[kOutLineCap];
        emit(out, buf, formatError(buf, sizeof buf, r));
    }

    // Kayit yoksa 'kalici ayar' = varsayilan (acilista da boyle yuklenir): varsayilanlar saved=1 (fake_esp32 ile ayni).
    bool isSaved() const { return persisted_ == s_; }

    bool activeFault() const {
        return fault_ != Fault::None && (mode_ == State::Run || mode_ == State::Open);
    }

    // Arizalar yalniz istenen mod RUN/OPEN iken. NOBALL, END'e onceliklidir; top yokken mandal guncellenmez.
    void updateFaults(bool ball, float pos) {
        if (mode_ != State::Run && mode_ != State::Open) return;
        if (ball) {
            // ToF bolgesi (SRC=1): ToF ucundaki tampon fiziksel durdurucudur, o yanda uc arizasi yok
            // (bolge -248..-221 mm, |pos| > 240 esigiyle cakisirdi); karsi yan icin esik aynen gecerli.
            const bool tof_zone = s_.src == 1 && s_.hasTofCal();
            const float a = tof_zone ? pos : fabsf(pos);
            if (a > half_mm_ - kEndMarginMm) end_latched_ = true;
            else if (a < half_mm_ - kEndClearMm) end_latched_ = false;
        }
        if (!ball) {
            fault_ = Fault::NoBall;
            free_ticks_ = 0;
        } else if (end_latched_) {
            fault_ = Fault::End;
            free_ticks_ = 0;
        } else if (fault_ != Fault::None && ++free_ticks_ >= kFaultHoldTicks) {
            fault_ = Fault::None;  // 10. ardisik arizasiz tick: istenen moda don, PID temiz baslar
            free_ticks_ = 0;
            pid_.reset();
        }
    }

    // Kaynak degisince kopma/gecersizlik sayaclari ve tahmin durumu sifirlanir (fake_esp32._cmd_src).
    void invalid_reset() {
        bridge_ticks_ = 0;
        tof_invalid_ = 0;
        est_ = last_pos_;
        vel_ = 0.0f;
        obs_.reset();
    }

    void clearFaults() {
        fault_ = Fault::None;
        end_latched_ = false;
        free_ticks_ = 0;
    }
    void cancelSignal() {
        sig_active_ = false;
        sig_pending_ = false;
    }

    // None: uygulandi. Aksi halde neden (durum degismemis olmali: once dogrula, sonra yaz).
    ErrorReason apply(const Command& c) {
        const ErrorReason bad = ErrorReason::BadArgs;
        float a, b, o;
        if ((c.type == CmdType::Trim || c.type == CmdType::Sdir || c.type == CmdType::Cal || c.type == CmdType::Save ||
             c.type == CmdType::Src) &&
            mode_ != State::Idle && mode_ != State::Setup)
            return ErrorReason::Busy;
        switch (c.type) {
            case CmdType::Ref:
                if (!toFloat(c.a, &a)) return bad;
                cancelSignal();
                ref_ = a < -ref_limit_mm_ ? -ref_limit_mm_ : (a > ref_limit_mm_ ? ref_limit_mm_ : a);
                break;
            case CmdType::Sig: {
                Signal s;
                if (!toFloat(c.a, &a) || !toFloat(c.b, &b) || !toFloat(c.c, &o) ||
                    !makeSignal(c.sig, a, b, o, ref_limit_mm_, &s))
                    return bad;
                sig_ = s;
                sig_active_ = true;
                sig_pending_ = true;  // baslangic: sonraki tick (komutun islendigi tick)
                break;
            }
            case CmdType::Gain:
                if (!toFloat(c.a, &a) || !toFloat(c.b, &b) || !toFloat(c.c, &o) ||
                    !pid_.setGains(a, b, o))  // ki == 0 integratoru sifirlar
                    return bad;
                break;
            case CmdType::Run:
                if (!s_.calOk()) return ErrorReason::NoCal;  // etkin kaynagin kalibrasyonu
                if (mode_ != State::Run) pid_.reset();
                mode_ = State::Run;
                break;
            case CmdType::Stop:
                mode_ = State::Idle;
                cancelSignal();
                pid_.reset();
                clearFaults();
                break;
            case CmdType::Ang:
                if (!toFloat(c.a, &a)) return bad;
                ang_ = a;
                mode_ = State::Open;
                break;
            case CmdType::Raw: raw_ = c.raw_on; break;
            case CmdType::Ping: break;
            case CmdType::Cfg: break;  // yanit onLine'da
            case CmdType::Srv:
                if (!toFloat(c.a, &a)) return bad;
                srv_ = a;
                if (mode_ != State::Setup) pid_.reset();
                clearFaults();
                mode_ = State::Setup;
                break;
            case CmdType::Trim:
                if (!toFloat(c.a, &a)) return bad;
                s_.trim_us = a;
                break;
            case CmdType::Sdir: s_.dir = c.a > 0.0 ? 1 : -1; break;
            case CmdType::Cal: {
                float tk, tb, ok, ob;
                if (!toFloat(c.a, &tk) || !toFloat(c.b, &tb) || !toFloat(c.c, &ok) || !toFloat(c.d, &ob)) return bad;
                Settings n = s_;
                n.cal_ok = true, n.tel_k = tk, n.tel_b = tb, n.tof_k = ok, n.tof_b = ob;
                if (!settingsValid(n)) return ErrorReason::Range;
                s_ = n;
                break;
            }
            case CmdType::Src:
                s_.src = static_cast<uint8_t>(c.a);
                invalid_reset();
                break;
            case CmdType::Log: log_ = c.a > 0.0; break;
            case CmdType::Tol:
                if (!toFloat(c.a, &a) || !pid_.setBand(a)) return bad;
                break;
            case CmdType::Slew:
                if (!toFloat(c.a, &a)) return bad;
                rate_deg_s_ = a;
                break;
            case CmdType::Ulim:
                if (!toFloat(c.a, &a) || !pid_.setULimit(a)) return bad;
                break;
            case CmdType::Save:
                if (!store_ || !store_->save(s_)) return ErrorReason::Store;
                {
                    Settings back;
                    if (!store_->load(&back) || back != s_) return ErrorReason::Store;
                }
                persisted_ = s_;
                break;
        }
        return ErrorReason::None;
    }

    float half_mm_, ref_limit_mm_;
    Pid pid_;
    float rate_deg_s_ = cfg::SERVO_RATE_DEG_S;  // SLEW (RUN/OPEN servo hiz siniri); NVS yok
    LineReader rx_;
    Signal sig_;
    uint32_t sig_start_ = 0;
    bool sig_active_ = false, sig_pending_ = false;
    State mode_ = State::Idle;
    bool raw_ = false;
    float ref_ = 0.0f, ang_ = 0.0f, last_pos_ = 0.0f;
    Fault fault_ = Fault::None;
    bool end_latched_ = false;
    uint8_t free_ticks_ = 0;
    // v2
    SettingsStore* store_ = nullptr;
    Settings s_, persisted_;
    float srv_ = 0.0f, last_u_ = 0.0f;
    bool prev_contact_ = true;  // fake_esp32 ile ayni: acilista 'onceki okuma gecerli' (ilk topsuz tick bir drop sayilir)
    uint32_t drops_ = 0;
    bool mismatch_ = false;
    int32_t tof_report_mm_ = -1;
    float vel_ = 0.0f, est_ = 0.0f;  // tel hizi (mm/tick), kopru tahmini konumu
    float u_f_ = 0.0f;  // RUN cikis suzgeci durumu (son cikis)
    bool u_filter_ = true;
    bool end_recover_ = true;
    bool friction_comp_ = true;
    uint16_t dry_ticks_ = 0;  // (v2.2) ardisik temassiz tick (temas uyandirma)
    uint8_t tof_invalid_ = 0;  // gozlemleyicili mod: ardisik olcumsuz tick
    Observer obs_;
    bool log_ = false;
    float tof_pos_held_ = 0.0f;
    uint8_t bridge_ticks_ = 0, bridge_predict_ = kBridgePredictTicks, bridge_tof_ = kBridgeTofTicks;
};

}  // namespace bb
