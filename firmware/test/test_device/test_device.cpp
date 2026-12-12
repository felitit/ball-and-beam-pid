// Firmware cihaz mantigi (Device / LineReader / Saturate) native Unity testleri.
// 1) Birim testler: elle yazilmis beklentiler (docs/protocol.md "Cihaz durum makinesi").
// 2) Transkript paritesi: vectors_device.h ballbeam/fake_esp32.py FakeESP32 kosularindan uretilmistir.
//    Ayni komutlar ayni tick'lerde, fake'in GORDUGU ayni olcumlerle Device'a verilir (plant C++'da yok).
//    A,/E,/durum/t_ms/adc birebir; ref/pos/u max(1e-4, 1e-3*|beklenen|) toleransla karsilastirilir.
#include <float.h>
#include <math.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#include <initializer_list>

#include <unity.h>

#include "Device.h"
#include "LineReader.h"
#include "Saturate.h"
#include "vectors_device.h"
#include "vectors_device_v2.h"

// ------------------------------------------------------------------ yardimcilar

// Cihaz cikisini satir satir toplayan Sink (statik, heap yok).
struct TestSink : bb::Sink {
    static const size_t kMaxLines = 1200, kCap = 112;
    char line[kMaxLines][kCap];
    size_t count = 0;
    bool keep_k = false;  // false: "K,stat," satirlari atilir (v1 testleri tick basina tek satir bekler)
    void write(const char* data, size_t len) override {
        if (!keep_k && len >= 7 && memcmp(data, "K,stat,", 7) == 0) return;
        TEST_ASSERT_TRUE_MESSAGE(count < kMaxLines && len < kCap, "sink tasti");
        TEST_ASSERT_TRUE_MESSAGE(len > 0 && data[len - 1] == '\n', "satir '\\n' ile bitmeli");
        --len;
        memcpy(line[count], data, len);
        line[count][len] = '\0';
        ++count;
    }
    void clear() { count = 0; }
    const char* at(size_t i) const { return line[i]; }
    const char* last() const { return count ? line[count - 1] : ""; }
};
static TestSink g_sink;

struct NullSink : bb::Sink {
    void write(const char*, size_t) override {}
};
// v1 testleri: RUN icin kalibrasyon sarttir (v2) -> CAL enjekte; kopru kapali (temas kaybi hemen FAULT_NOBALL, v1 davranisi);
// olcum dogrudan mm (Measurement::pos_is_mm). Kalibrasyon sinyal/PID davranisini etkilemez.
struct LegacyDevice : bb::Device {
    explicit LegacyDevice(float beam_len_mm = 500.0f) : bb::Device(beam_len_mm) {
        NullSink n;
        onLine("CAL,1,0,0,0", n);
        setBridgeLimits(0, 0);
        setOutputFilter(false);  // v1 vektorleri ve PID birim testleri suzgecsiz
        setEndRecovery(false);   // v1 vektorleri FAULT_END'de u=0
        setFrictionComp(false);  // v1 vektorleri telafisiz (yalniz SRC,2 etkiler; savunma amacli)
        setBand(0.0f);           // v1 vektorleri tolerans bandi (2026-12-02) oncesi: bant 0 = eski davranis
    }
};

void setUp() {
    g_sink.clear();
    g_sink.keep_k = false;
}
void tearDown() {}

static float tolFor(float expected) {
    float rel = 1e-3f * fabsf(expected);
    return rel > 1e-4f ? rel : 1e-4f;
}
#define ASSERT_CLOSE(expected, actual) \
    TEST_ASSERT_FLOAT_WITHIN(tolFor(expected), (expected), (actual))
// Tam (bit duzeyinde) float esitligi; Unity'nin goreli toleransi FLT_MAX ile sorunlu.
#define ASSERT_FEQ(expected, actual) TEST_ASSERT_TRUE_MESSAGE((expected) == (actual), #actual)

static void sendN(bb::Device& d, const char* bytes, size_t n) {
    for (size_t i = 0; i < n; ++i) d.onByte(static_cast<uint8_t>(bytes[i]), g_sink);
    d.onByte('\n', g_sink);
}
static void send(bb::Device& d, const char* line) { sendN(d, line, strlen(line)); }
static void expectReply(const char* want) {
    TEST_ASSERT_TRUE_MESSAGE(g_sink.count >= 1, want);
    TEST_ASSERT_EQUAL_STRING(want, g_sink.last());
}

static bb::Measurement M(float pos, uint16_t adc = 2048) {
    bb::Measurement m;
    m.pos_mm = pos, m.valid = true, m.adc = adc, m.pos_is_mm = true;  // dogrudan mm (kalibrasyonsuz v1 testleri)
    return m;
}
static bb::Measurement NOBALL() {
    bb::Measurement m;  // kasitli cop: Device bunlari kullanmamali
    m.pos_mm = -9999.0f, m.valid = false, m.adc = 4242;
    return m;
}

struct Tele {
    unsigned long t_ms;
    float ref, pos, u;
    char state[16];
};
static bool parseTele(const char* s, Tele* t) {
    if (s[0] != 'T' || s[1] != ',') return false;
    char* e;
    t->t_ms = strtoul(s + 2, &e, 10);
    if (*e != ',') return false;
    t->ref = strtof(e + 1, &e);
    if (*e != ',') return false;
    t->pos = strtof(e + 1, &e);
    if (*e != ',') return false;
    t->u = strtof(e + 1, &e);
    if (*e != ',' || strlen(e + 1) >= sizeof t->state) return false;
    strcpy(t->state, e + 1);
    return true;
}

struct Out {
    Tele t;
    float ret;
};
// Bir tick kosar; sink'i tick'ten once temizler (yanitlari once tuketin). T satirini ayristirir.
static Out step(bb::Device& d, uint32_t k, const bb::Measurement& m) {
    g_sink.clear();
    Out o;
    o.ret = d.tick(k, m, g_sink);
    TEST_ASSERT_EQUAL_UINT32_MESSAGE(1, g_sink.count, "tick tam bir satir yazmali");
    memset(&o.t, 0, sizeof o.t);
    if (g_sink.last()[0] == 'T') {
        TEST_ASSERT_TRUE_MESSAGE(parseTele(g_sink.last(), &o.t), g_sink.last());
        ASSERT_FEQ(o.t.u, o.ret);  // donus degeri = telemetrideki komut
    }
    return o;
}
#define ASSERT_STATE(o, s) TEST_ASSERT_EQUAL_STRING(s, (o).t.state)

// ------------------------------------------------------------------ Saturate

static void test_saturate_passthrough() {
    ASSERT_FEQ(1.5f, bb::saturateToFloat(1.5));
    ASSERT_FEQ(-2.25f, bb::saturateToFloat(-2.25));
    ASSERT_FEQ(FLT_MAX, bb::saturateToFloat(static_cast<double>(FLT_MAX)));
    ASSERT_FEQ(FLT_MIN, bb::saturateToFloat(static_cast<double>(FLT_MIN)));
    TEST_ASSERT_TRUE(bb::saturateToFloat(0.0) == 0.0f && !signbit(bb::saturateToFloat(0.0)));
    TEST_ASSERT_TRUE(bb::saturateToFloat(-0.0) == 0.0f && signbit(bb::saturateToFloat(-0.0)));
}

static void test_saturate_overflow() {
    ASSERT_FEQ(FLT_MAX, bb::saturateToFloat(1e39));
    ASSERT_FEQ(-FLT_MAX, bb::saturateToFloat(-1e39));
    ASSERT_FEQ(FLT_MAX, bb::saturateToFloat(3.5e38));  // FLT_MAX = 3.4028235e38'in hemen ustu
    ASSERT_FEQ(FLT_MAX, bb::saturateToFloat(1e300));
    ASSERT_FEQ(FLT_MAX, bb::saturateToFloat(DBL_MAX));
    ASSERT_FEQ(FLT_MAX, bb::saturateToFloat(static_cast<double>(INFINITY)));
    ASSERT_FEQ(-FLT_MAX, bb::saturateToFloat(-static_cast<double>(INFINITY)));
}

static void test_saturate_underflow_stays_nonzero() {
    // Python'da 1e-50 > 0 ve != 0; float'ta 0 olursa "param > 0" / "ki != 0" sonuclari degisirdi.
    ASSERT_FEQ(FLT_MIN, bb::saturateToFloat(1e-50));
    ASSERT_FEQ(-FLT_MIN, bb::saturateToFloat(-1e-50));
    ASSERT_FEQ(FLT_MIN, bb::saturateToFloat(1e-300));
    ASSERT_FEQ(FLT_MIN, bb::saturateToFloat(DBL_MIN));
    ASSERT_FEQ(FLT_MIN, bb::saturateToFloat(5e-39));  // float denormal araligi: normale yukseltilir
    ASSERT_FEQ(-FLT_MIN, bb::saturateToFloat(-5e-39));
}

static void test_saturate_nan_propagates_and_results_are_finite() {
    TEST_ASSERT_TRUE(isnan(bb::saturateToFloat(static_cast<double>(NAN))));  // alt katman reddeder
    const double vals[] = {1e-320, -1e-320, 1e-10, -1e-10, 123.456, -9e37, 3.4e38, -3.4e38,
                           1e38, 1e40, -1e40, 1e308, -1e308};
    for (double v : vals) TEST_ASSERT_TRUE(isfinite(bb::saturateToFloat(v)));
}

// ------------------------------------------------------------------ LineReader

using Status = bb::LineReader::Status;

// Yalniz son bayt '\n' olabilir; oncekiler Pending donmeli. Son baytin sonucunu dondurur.
static Status feedN(bb::LineReader& r, const char* s, size_t n) {
    Status st = Status::Pending;
    for (size_t i = 0; i < n; ++i) {
        st = r.feed(static_cast<uint8_t>(s[i]));
        if (i + 1 < n) TEST_ASSERT_TRUE_MESSAGE(st == Status::Pending, "satir sonundan once sonuc");
    }
    return st;
}
static Status feedS(bb::LineReader& r, const char* s) { return feedN(r, s, strlen(s)); }

static char g_big[1024];
static size_t bigLine(size_t content, bool crlf) {  // 'X' * content [+ '\r'] + '\n'
    memset(g_big, 'X', content);
    size_t n = content;
    if (crlf) g_big[n++] = '\r';
    g_big[n++] = '\n';
    return n;
}

static void test_reader_simple_lines() {
    bb::LineReader r;
    TEST_ASSERT_TRUE(feedS(r, "RUN") == Status::Pending);
    TEST_ASSERT_TRUE(r.feed('\n') == Status::Line);
    TEST_ASSERT_EQUAL_STRING("RUN", r.line());
    TEST_ASSERT_EQUAL_UINT32(3, r.length());
    TEST_ASSERT_TRUE(feedS(r, "PING\n") == Status::Line);
    TEST_ASSERT_EQUAL_STRING("PING", r.line());  // onceki satirdan iz kalmaz
}

static void test_reader_empty_lines() {
    bb::LineReader r;
    TEST_ASSERT_TRUE(r.feed('\n') == Status::Line);
    TEST_ASSERT_EQUAL_STRING("", r.line());
    TEST_ASSERT_EQUAL_UINT32(0, r.length());
    TEST_ASSERT_TRUE(r.feed('\n') == Status::Line);
}

static void test_reader_crlf_strips_one_cr() {
    bb::LineReader r;
    TEST_ASSERT_TRUE(feedS(r, "RUN\r\n") == Status::Line);
    TEST_ASSERT_EQUAL_STRING("RUN", r.line());
    TEST_ASSERT_TRUE(feedS(r, "\r\n") == Status::Line);  // yalniz CRLF: bos satir
    TEST_ASSERT_EQUAL_UINT32(0, r.length());
    TEST_ASSERT_TRUE(feedS(r, "RUN\r\r\n") == Status::Line);  // en fazla tek '\r' soyulur
    TEST_ASSERT_EQUAL_UINT32(4, r.length());
}

static void test_reader_length_limit_200() {
    bb::LineReader r;
    TEST_ASSERT_TRUE(feedN(r, g_big, bigLine(200, false)) == Status::Line);
    TEST_ASSERT_EQUAL_UINT32(200, r.length());
    TEST_ASSERT_TRUE(feedN(r, g_big, bigLine(201, false)) == Status::Bad);
    TEST_ASSERT_TRUE(feedN(r, g_big, bigLine(202, false)) == Status::Bad);
    TEST_ASSERT_TRUE(feedN(r, g_big, bigLine(1000, false)) == Status::Bad);
    // satir sonu 200 sinirina dahil degil
    TEST_ASSERT_TRUE(feedN(r, g_big, bigLine(200, true)) == Status::Line);
    TEST_ASSERT_EQUAL_UINT32(200, r.length());
    TEST_ASSERT_TRUE(feedN(r, g_big, bigLine(201, true)) == Status::Bad);
    TEST_ASSERT_TRUE(feedN(r, g_big, bigLine(202, true)) == Status::Bad);
}

static void test_reader_recovers_after_overflow() {
    bb::LineReader r;
    TEST_ASSERT_TRUE(feedN(r, g_big, bigLine(300, false)) == Status::Bad);
    TEST_ASSERT_TRUE(feedS(r, "PING\n") == Status::Line);  // artik yutuldu, sonraki saglam
    TEST_ASSERT_EQUAL_STRING("PING", r.line());
    // tasan satirin artigi icinde '\r' ve rakamlar: yine tek Bad
    TEST_ASSERT_TRUE(feedN(r, g_big, bigLine(500, true)) == Status::Bad);
    TEST_ASSERT_TRUE(feedS(r, "RUN\n") == Status::Line);
    TEST_ASSERT_EQUAL_STRING("RUN", r.line());
}

static void test_reader_bad_reported_once_at_newline() {
    bb::LineReader r;
    for (int i = 0; i < 400; ++i) TEST_ASSERT_TRUE(r.feed('X') == Status::Pending);
    TEST_ASSERT_TRUE(r.feed('\n') == Status::Bad);
    TEST_ASSERT_TRUE(r.feed('\n') == Status::Line);  // sonraki bos satir: Bad tekrarlanmaz
    TEST_ASSERT_EQUAL_UINT32(0, r.length());
}

static void test_reader_nul_is_bad() {
    bb::LineReader r;
    TEST_ASSERT_TRUE(feedN(r, "PING\0\n", 6) == Status::Bad);  // komut adi taninsa bile
    TEST_ASSERT_TRUE(feedN(r, "RE\0F,5\n", 7) == Status::Bad);
    TEST_ASSERT_TRUE(feedN(r, "REF,5\0\n", 7) == Status::Bad);
    TEST_ASSERT_TRUE(feedN(r, "\0\n", 2) == Status::Bad);
    TEST_ASSERT_TRUE(feedN(r, "RUN\0junk\n", 9) == Status::Bad);
    TEST_ASSERT_TRUE(feedS(r, "PING\n") == Status::Line);
    TEST_ASSERT_EQUAL_STRING("PING", r.line());
    bigLine(300, false);
    g_big[10] = '\0';  // NUL + tasma: yine tek Bad
    TEST_ASSERT_TRUE(feedN(r, g_big, 301) == Status::Bad);
    TEST_ASSERT_TRUE(feedS(r, "PING\n") == Status::Line);
}

static void test_reader_non_ascii_is_bad() {
    bb::LineReader r;
    TEST_ASSERT_TRUE(feedS(r, "REF,5\xC3\xA9\n") == Status::Bad);
    TEST_ASSERT_TRUE(feedS(r, "PING\xE2\x82\xAC\n") == Status::Bad);
    TEST_ASSERT_TRUE(feedS(r, "\x80\n") == Status::Bad);
    TEST_ASSERT_TRUE(feedS(r, "\xFF\n") == Status::Bad);
    TEST_ASSERT_TRUE(feedS(r, "\x7f\n") == Status::Line);  // 0x7F ASCII (ayristirici reddeder)
    TEST_ASSERT_TRUE(feedS(r, "RUN\n") == Status::Line);
}

// ------------------------------------------------------------------ Device: komutlar

static void test_boot_defaults() {
    LegacyDevice d;
    TEST_ASSERT_TRUE(d.mode() == bb::State::Idle);
    ASSERT_FEQ(0.0f, d.ref());
    ASSERT_FEQ(0.5f, d.pid().kp());
    ASSERT_FEQ(0.0f, d.pid().ki());
    ASSERT_FEQ(0.3f, d.pid().kd());
    TEST_ASSERT_FALSE(d.rawMode());
    TEST_ASSERT_FALSE(d.signalActive());
    const float u = d.tick(0, M(1.5f), g_sink);
    ASSERT_FEQ(0.0f, u);
    TEST_ASSERT_EQUAL_UINT32(1, g_sink.count);
    TEST_ASSERT_EQUAL_STRING("T,0,0.0,1.5,0.0,IDLE", g_sink.at(0));
}

static void test_ping_unknown_empty_and_bad_line() {
    LegacyDevice d;
    send(d, "PING");
    expectReply("A,PING");
    send(d, "FOO");
    expectReply("E,unknown");
    send(d, "");
    expectReply("E,unknown");
    send(d, "ping");
    expectReply("E,unknown");  // buyuk/kucuk harf duyarli
    g_sink.clear();
    d.onBadLine(g_sink);
    expectReply("E,unknown");
    TEST_ASSERT_EQUAL_UINT32(1, g_sink.count);
}

static void test_crlf_command_is_accepted() {
    LegacyDevice d;
    send(d, "RUN\r");  // bayt akisinda "RUN\r\n"
    expectReply("A,RUN");
    TEST_ASSERT_TRUE(d.mode() == bb::State::Run);
}

static void test_gain_overflow_accepted_and_saturated() {
    LegacyDevice d;
    send(d, "GAIN,1e39,0,0");
    expectReply("A,GAIN");  // fake: kabul eder
    ASSERT_FEQ(FLT_MAX, d.pid().kp());
    send(d, "GAIN,0,1e-50,0");
    expectReply("A,GAIN");
    ASSERT_FEQ(FLT_MIN, d.pid().ki());  // 0 olmaz: integrator sifirlanmamali
    send(d, "GAIN,-0.0,0,0");
    expectReply("A,GAIN");
    send(d, "GAIN,1e300,1e300,1e300");
    expectReply("A,GAIN");
    ASSERT_FEQ(FLT_MAX, d.pid().kd());
}

// Sabit hata e=10, kp=0.5, ki=10, kd=0 (olcum 0'da sabit): u(k) = 5 + (k+1) = 6 + k  (k = RUN'in k. tick'i)
static void pidSetup(bb::Device& d) {
    send(d, "GAIN,0.5,10,0");
    send(d, "REF,10");
    send(d, "RUN");
}
static void runTicks(bb::Device& d, uint32_t from, uint32_t to, float last_u_expected) {
    Out o;
    for (uint32_t k = from; k <= to; ++k) o = step(d, k, M(0.0f));
    ASSERT_CLOSE(last_u_expected, o.t.u);
}

static void test_tiny_ki_keeps_integrator() {
    LegacyDevice d;
    pidSetup(d);
    runTicks(d, 0, 9, 15.0f);
    send(d, "GAIN,0.5,1e-50,0");  // Python'da ki != 0: integrator korunur
    expectReply("A,GAIN");
    ASSERT_CLOSE(15.0f, step(d, 10, M(0.0f)).t.u);
}

static void test_ref_extremes_clamp_like_fake() {
    LegacyDevice d;
    send(d, "REF,1e39");
    expectReply("A,REF");
    ASSERT_FEQ(230.0f, d.ref());  // 500 mm kiris: 250 - 20
    send(d, "REF,-1e39");
    ASSERT_FEQ(-230.0f, d.ref());
    send(d, "REF,1e300");
    ASSERT_FEQ(230.0f, d.ref());
    send(d, "REF,1e-50");
    expectReply("A,REF");
    TEST_ASSERT_TRUE(fabsf(d.ref()) < 1e-30f);
    send(d, "REF,229.9");
    ASSERT_CLOSE(229.9f, d.ref());
}

static void test_sig_extreme_params_accepted_like_fake() {
    LegacyDevice d;
    send(d, "SIG,sine,10,1e-50,7");  // param > 0 (double): kabul; sinus ~ offset
    expectReply("A,SIG");
    for (uint32_t k = 0; k < 5; ++k) ASSERT_CLOSE(7.0f, step(d, k, M(0.0f)).t.ref);
    send(d, "SIG,square,5,1e-50,0");
    expectReply("A,SIG");
    for (uint32_t k = 5; k < 8; ++k) ASSERT_CLOSE(5.0f, step(d, k, M(0.0f)).t.ref);  // hep ilk yari
    send(d, "SIG,step,1e39,0,0");
    expectReply("A,SIG");
    ASSERT_CLOSE(230.0f, step(d, 8, M(0.0f)).t.ref);
    send(d, "SIG,step,-1e39,0,0");
    ASSERT_CLOSE(-230.0f, step(d, 9, M(0.0f)).t.ref);
    send(d, "SIG,ramp,1e39,1e39,0");
    expectReply("A,SIG");
    ASSERT_CLOSE(0.0f, step(d, 10, M(0.0f)).t.ref);   // 0 * FLT_MAX = 0
    ASSERT_CLOSE(230.0f, step(d, 11, M(0.0f)).t.ref);  // kirpilir
}

// Uygulama (makeSignal) reddederse E,bad_args ve durum degismez. Ayristirmadan gecen girdiyle
// ulasilabilen tek yol: ref siniri <= 0 olan kisa kiris (40 mm: 20 - 20 = 0).
static void test_apply_reject_gives_bad_args_and_changes_nothing() {
    LegacyDevice a(40.0f), b(40.0f);
    const char* setup[] = {"GAIN,1,2,0.5", "RUN"};
    for (const char* s : setup) {
        send(a, s);
        send(b, s);
    }
    for (uint32_t k = 0; k < 20; ++k) {
        if (k == 5 || k == 9) {
            g_sink.clear();
            send(a, k == 5 ? "SIG,step,1,0,0" : "SIG,ramp,3,2,1");
            expectReply("E,bad_args");
            TEST_ASSERT_EQUAL_UINT32(1, g_sink.count);  // ack yok
            TEST_ASSERT_FALSE(a.signalActive());
        }
        const bb::Measurement m = M(3.0f + 0.25f * k);
        step(a, k, m);
        char la[TestSink::kCap];
        strcpy(la, g_sink.last());
        step(b, k, m);
        TEST_ASSERT_EQUAL_STRING_MESSAGE(g_sink.last(), la, "reddedilen SIG iz birakti");
    }
}

struct RejectCase {
    const char* line;
    const char* reply;
};
static const RejectCase kRejects[] = {
    {"REF", "E,bad_args"}, {"REF,nan", "E,bad_args"}, {"REF,1,2", "E,bad_args"},
    {"REF,1e999", "E,bad_args"}, {"RUN,1", "E,bad_args"}, {"STOP,x", "E,bad_args"},
    {"PING,1", "E,bad_args"}, {"SIG,step,1,0", "E,bad_args"}, {"SIG,tri,1,1,0", "E,bad_args"},
    {"SIG,sine,1,0,0", "E,bad_args"}, {"SIG,step,nan,0,0", "E,bad_args"}, {"ANG", "E,bad_args"},
    {"ANG,nan", "E,bad_args"}, {"ANG,abc", "E,bad_args"}, {"ANG,20.5", "E,range"},
    {"ANG,-21", "E,range"}, {"RAW", "E,bad_args"}, {"RAW,x", "E,bad_args"}, {"RAW,2", "E,range"},
    {"RAW,-1", "E,range"}, {"GAIN,nan,0,0", "E,bad_args"}, {"GAIN,-1,0,0", "E,bad_args"},
    {"GAIN,1,0", "E,bad_args"}, {"GAIN,inf,0,0", "E,bad_args"}, {"FOO", "E,unknown"},
    {"", "E,unknown"}, {"REF,5\xC3\xA9", "E,unknown"},
};

// Reddedilen komut durumu degistirmez: ayni girdiyi alan, komut almayan ikiz ile ayni cikti.
static void test_rejected_commands_change_nothing() {
    for (const RejectCase& rc : kRejects) {
        LegacyDevice a, b;
        for (bb::Device* d : {&a, &b}) {
            send(*d, "GAIN,1,2,0.5");
            send(*d, "SIG,sine,20,0.5,5");
            send(*d, "RUN");
        }
        for (uint32_t k = 0; k < 12; ++k) {
            if (k == 6) {
                g_sink.clear();
                send(a, rc.line);
                TEST_ASSERT_EQUAL_UINT32_MESSAGE(1, g_sink.count, rc.line);
                TEST_ASSERT_EQUAL_STRING_MESSAGE(rc.reply, g_sink.last(), rc.line);
            }
            const bb::Measurement m = M(3.0f + 0.5f * k);
            step(a, k, m);
            char la[TestSink::kCap];
            strcpy(la, g_sink.last());
            step(b, k, m);
            TEST_ASSERT_EQUAL_STRING_MESSAGE(g_sink.last(), la, rc.line);
        }
    }
}

static void test_ang_open_and_range() {
    LegacyDevice d;
    send(d, "ANG,25");
    expectReply("E,range");
    TEST_ASSERT_TRUE(d.mode() == bb::State::Idle);
    send(d, "ANG,5");
    expectReply("A,ANG");
    Out o = step(d, 0, M(0.0f));
    ASSERT_STATE(o, "OPEN");
    ASSERT_FEQ(5.0f, o.ret);
    send(d, "ANG,20");
    expectReply("A,ANG");
    send(d, "ANG,-20.0");
    expectReply("A,ANG");
    send(d, "ANG,20.0001");
    expectReply("E,range");
    o = step(d, 1, M(0.0f));
    ASSERT_STATE(o, "OPEN");
    ASSERT_FEQ(-20.0f, o.ret);  // reddedilen ANG degistirmedi
}

static void test_stop_keeps_static_ref_and_gains_and_cancels_signal() {
    LegacyDevice d;
    send(d, "GAIN,1,0,0");
    send(d, "REF,30");
    send(d, "SIG,step,50,0,0");
    Out o = step(d, 0, M(0.0f));
    ASSERT_CLOSE(50.0f, o.t.ref);  // sinyal IDLE'da da raporlanir
    ASSERT_STATE(o, "IDLE");
    send(d, "RUN");
    send(d, "STOP");
    expectReply("A,STOP");
    TEST_ASSERT_FALSE(d.signalActive());
    o = step(d, 1, M(0.0f));
    ASSERT_STATE(o, "IDLE");
    ASSERT_FEQ(0.0f, o.ret);
    ASSERT_CLOSE(30.0f, o.t.ref);  // statik ref korunur
    ASSERT_FEQ(1.0f, d.pid().kp());
}

static void test_ref_cancels_signal() {
    LegacyDevice d;
    send(d, "SIG,step,50,0,0");
    ASSERT_CLOSE(50.0f, step(d, 0, M(0.0f)).t.ref);
    send(d, "REF,10");
    TEST_ASSERT_FALSE(d.signalActive());
    ASSERT_CLOSE(10.0f, step(d, 1, M(0.0f)).t.ref);
}

// ------------------------------------------------------------------ Device: zaman

static void test_sig_starts_at_processing_tick() {
    LegacyDevice d;
    for (uint32_t k = 0; k < 5; ++k) step(d, k, M(0.0f));
    send(d, "SIG,ramp,100,10,0");  // tick 5'ten once islenir
    for (uint32_t k = 5; k <= 15; ++k) ASSERT_CLOSE((k - 5) * 0.1f, step(d, k, M(0.0f)).t.ref);
}

static void test_signal_time_uses_integer_tick_difference() {
    LegacyDevice d;
    const uint32_t base = 100000000u;  // ~11,6 gun: float tick*Ts ms cozunurlugunu yitirirdi
    send(d, "SIG,ramp,200,1,0");
    ASSERT_CLOSE(0.0f, step(d, base, M(0.0f)).t.ref);  // pending: baslangic bu tick
    ASSERT_CLOSE(1.0f, step(d, base + 100, M(0.0f)).t.ref);
    ASSERT_CLOSE(123.45f, step(d, base + 12345, M(0.0f)).t.ref);
}

static void test_signal_time_survives_tick_index_wrap() {
    LegacyDevice d;
    send(d, "SIG,ramp,200,100,0");
    ASSERT_CLOSE(0.0f, step(d, 0xFFFFFFF0u, M(0.0f)).t.ref);
    ASSERT_CLOSE(15.0f, step(d, 0xFFFFFFFFu, M(0.0f)).t.ref);
    ASSERT_CLOSE(16.0f, step(d, 0u, M(0.0f)).t.ref);   // 32-bit tick sarmasi
    ASSERT_CLOSE(32.0f, step(d, 0x10u, M(0.0f)).t.ref);
}

static void test_t_ms_is_uint32_modular_integer() {
    struct Case {
        uint32_t tick;
        unsigned long t_ms;
    };
    const Case cases[] = {{0u, 0ul},
                          {1u, 10ul},
                          {123456789u, 1234567890ul},
                          {429496729u, 4294967290ul},  // son t_ms (TS_MS = 10): 4294967295'e ulasilmaz
                          {429496730u, 4ul},           // 4294967300 mod 2^32
                          {0xFFFFFFFFu, 4294967286ul},
                          {0u, 0ul}};  // 2^32 tick sonrasi t_ms surekli (10 * 2^32 = 0 mod 2^32)
    LegacyDevice d;
    for (const Case& c : cases) {
        const Out o = step(d, c.tick, M(0.0f));
        TEST_ASSERT_TRUE(o.t.t_ms == c.t_ms);
        TEST_ASSERT_TRUE(o.t.t_ms <= bb::kMaxTMs);
    }
}

// ------------------------------------------------------------------ Device: PID sifirlama kurallari

static void test_run_while_running_keeps_integrator() {
    LegacyDevice d;
    pidSetup(d);
    runTicks(d, 0, 9, 15.0f);
    send(d, "RUN");
    expectReply("A,RUN");
    ASSERT_CLOSE(16.0f, step(d, 10, M(0.0f)).t.u);  // sifirlanmadi
}

static void test_run_from_open_resets_pid() {
    LegacyDevice d;
    pidSetup(d);
    runTicks(d, 0, 9, 15.0f);
    send(d, "ANG,5");
    ASSERT_STATE(step(d, 10, M(0.0f)), "OPEN");
    step(d, 11, M(0.0f));
    send(d, "RUN");
    ASSERT_CLOSE(6.0f, step(d, 12, M(0.0f)).t.u);
}

static void test_run_from_idle_and_stop_reset_pid() {
    LegacyDevice d;
    pidSetup(d);
    runTicks(d, 0, 4, 10.0f);
    send(d, "STOP");
    ASSERT_STATE(step(d, 5, M(0.0f)), "IDLE");
    send(d, "RUN");
    ASSERT_CLOSE(6.0f, step(d, 6, M(0.0f)).t.u);
}

static void test_gain_ki_zero_clears_integrator_ki_positive_keeps() {
    LegacyDevice d;
    pidSetup(d);
    runTicks(d, 0, 9, 15.0f);
    send(d, "GAIN,0.5,0,0");
    ASSERT_CLOSE(5.0f, step(d, 10, M(0.0f)).t.u);  // yalniz kp*e
    send(d, "GAIN,0.5,10,0");
    ASSERT_CLOSE(6.0f, step(d, 11, M(0.0f)).t.u);  // sifirdan baslar

    LegacyDevice e;
    pidSetup(e);
    runTicks(e, 0, 9, 15.0f);
    send(e, "GAIN,1,10,0");  // ki > 0: kazanc degisimi integratoru korur
    ASSERT_CLOSE(10.0f + 11.0f, step(e, 10, M(0.0f)).t.u);
}

// ------------------------------------------------------------------ Device: arizalar

static void test_faults_only_for_run_or_open() {
    LegacyDevice d;
    ASSERT_STATE(step(d, 0, M(249.0f)), "IDLE");
    ASSERT_STATE(step(d, 1, NOBALL()), "IDLE");
    send(d, "RUN");
    Out o = step(d, 2, M(249.0f));
    ASSERT_STATE(o, "FAULT_END");  // istenen mod RUN oldugu ilk tick'ten
    ASSERT_FEQ(0.0f, o.ret);
    send(d, "STOP");
    ASSERT_STATE(step(d, 3, M(249.0f)), "IDLE");  // STOP arizayi temizler
    send(d, "ANG,3");
    ASSERT_STATE(step(d, 4, M(249.0f)), "FAULT_END");  // OPEN da gecerli
    send(d, "STOP");
    send(d, "ANG,3");
    o = step(d, 5, M(0.0f));
    ASSERT_STATE(o, "OPEN");  // eski mandal kalmadi
    ASSERT_FEQ(3.0f, o.ret);
}

static void test_fault_end_threshold_and_hysteresis_and_hold() {
    // R5 revizyonu: tetik |pos| > L/2 - 10 = 240, temizleme |pos| < L/2 - 20 = 230.
    // Tampon okumasi en az 245 (247,5 - 2,5 gurultu): her zaman tetikler; hedef siniri 230 tetiklemez.
    LegacyDevice d;
    send(d, "RUN");
    ASSERT_STATE(step(d, 0, M(239.99f)), "RUN");
    ASSERT_STATE(step(d, 1, M(240.0f)), "RUN");  // > 240 gerekir
    Out o = step(d, 2, M(240.01f));
    ASSERT_STATE(o, "FAULT_END");
    ASSERT_FEQ(0.0f, o.ret);  // arizada u ilk tick'ten 0
    ASSERT_STATE(step(d, 3, M(235.0f)), "FAULT_END");  // histerezis bandi
    ASSERT_STATE(step(d, 4, M(230.0f)), "FAULT_END");  // < 230 gerekir
    // 229.99: kosul kalkti, 10 ardisik tick: 9 tick daha ariza, 10.'da RUN
    for (uint32_t k = 5; k <= 13; ++k) {
        o = step(d, k, M(229.99f));
        TEST_ASSERT_EQUAL_STRING_MESSAGE("FAULT_END", o.t.state, "tutma suresi");
        ASSERT_FEQ(0.0f, o.ret);
    }
    ASSERT_STATE(step(d, 14, M(229.99f)), "RUN");

    LegacyDevice n;  // negatif uc
    send(n, "RUN");
    ASSERT_STATE(step(n, 0, M(-240.0f)), "RUN");
    ASSERT_STATE(step(n, 1, M(-240.01f)), "FAULT_END");

    LegacyDevice b;  // tampon: bilye merkezi 247,5 +- 2,5 gurultu, en dusuk okuma 245
    send(b, "RUN");
    ASSERT_STATE(step(b, 0, M(245.0f)), "FAULT_END");
    LegacyDevice t;  // hedef siniri 232 (+2,5 gurultu = 234,5): tetiklemez
    send(t, "RUN");
    ASSERT_STATE(step(t, 0, M(234.5f)), "RUN");
}

static void test_fault_hold_restarts_when_condition_returns() {
    LegacyDevice d;
    send(d, "RUN");
    ASSERT_STATE(step(d, 0, M(246.0f)), "FAULT_END");
    for (uint32_t k = 1; k <= 4; ++k) ASSERT_STATE(step(d, k, M(0.0f)), "FAULT_END");  // sayac 4
    ASSERT_STATE(step(d, 5, M(246.0f)), "FAULT_END");  // kosul geri geldi: sayac 0
    for (uint32_t k = 6; k <= 14; ++k) ASSERT_STATE(step(d, k, M(0.0f)), "FAULT_END");
    ASSERT_STATE(step(d, 15, M(0.0f)), "RUN");
}

static void test_noball_fault_hold_keeps_last_pos_and_resets_pid() {
    LegacyDevice d;
    pidSetup(d);
    runTicks(d, 0, 9, 15.0f);
    Out o = step(d, 10, NOBALL());
    ASSERT_STATE(o, "FAULT_NOBALL");
    ASSERT_FEQ(0.0f, o.ret);
    ASSERT_FEQ(0.0f, o.t.pos);  // son gecerli olcum (cop -9999 degil)
    step(d, 11, M(20.0f));      // top geri geldi (sayac 1) ...
    o = step(d, 11, NOBALL());  // ... ve yine gitti: son gecerli konum 20
    ASSERT_STATE(o, "FAULT_NOBALL");
    ASSERT_FEQ(20.0f, o.t.pos);
    for (uint32_t k = 12; k <= 20; ++k) ASSERT_STATE(step(d, k, M(0.0f)), "FAULT_NOBALL");  // 9 tick
    o = step(d, 21, M(0.0f));
    ASSERT_STATE(o, "RUN");
    ASSERT_CLOSE(6.0f, o.t.u);  // PID sifirlandi
}

static void test_noball_has_priority_and_end_latch_survives_absence() {
    LegacyDevice d;
    send(d, "RUN");
    ASSERT_STATE(step(d, 0, M(246.0f)), "FAULT_END");
    ASSERT_STATE(step(d, 1, NOBALL()), "FAULT_NOBALL");  // NOBALL onceliklidir
    ASSERT_STATE(step(d, 2, NOBALL()), "FAULT_NOBALL");
    ASSERT_STATE(step(d, 3, M(240.0f)), "FAULT_END");  // bantta donen top: mandal duruyor
    for (uint32_t k = 4; k <= 12; ++k) ASSERT_STATE(step(d, k, M(0.0f)), "FAULT_END");
    ASSERT_STATE(step(d, 13, M(0.0f)), "RUN");
}

static void test_open_mode_fault_returns_to_open() {
    LegacyDevice d;
    send(d, "ANG,4");
    Out o = step(d, 0, M(0.0f));
    ASSERT_STATE(o, "OPEN");
    ASSERT_FEQ(4.0f, o.ret);
    ASSERT_STATE(step(d, 1, M(246.0f)), "FAULT_END");
    for (uint32_t k = 2; k <= 10; ++k) ASSERT_STATE(step(d, k, M(0.0f)), "FAULT_END");
    o = step(d, 11, M(0.0f));
    ASSERT_STATE(o, "OPEN");
    ASSERT_FEQ(4.0f, o.ret);
}

static void test_non_finite_measurement_is_no_ball() {
    LegacyDevice d;
    send(d, "RUN");
    step(d, 0, M(5.0f));
    for (float bad : {NAN, INFINITY, -INFINITY}) {
        const Out o = step(d, 1, M(bad));
        ASSERT_STATE(o, "FAULT_NOBALL");
        ASSERT_FEQ(5.0f, o.t.pos);
    }
    LegacyDevice idle;  // IDLE'da da cikti sonlu kalir
    step(idle, 0, M(5.0f));
    ASSERT_FEQ(5.0f, step(idle, 1, M(NAN)).t.pos);
}

// ------------------------------------------------------------------ Device: ham mod

static void test_raw_mode_lines_and_range() {
    LegacyDevice d;
    send(d, "RAW,1");
    expectReply("A,RAW");
    TEST_ASSERT_TRUE(d.rawMode());
    g_sink.clear();
    d.tick(1, M(0.0f, 1234), g_sink);
    TEST_ASSERT_EQUAL_STRING("R,10,1234", g_sink.at(0));
    g_sink.clear();
    d.tick(2, M(0.0f, 65535), g_sink);
    TEST_ASSERT_EQUAL_STRING("R,20,65535", g_sink.at(0));
    g_sink.clear();
    d.tick(3, NOBALL(), g_sink);  // top yok: 0 (m.adc 4242 yok sayilir)
    TEST_ASSERT_EQUAL_STRING("R,30,0", g_sink.at(0));
    send(d, "RAW,2");
    expectReply("E,range");
    TEST_ASSERT_TRUE(d.rawMode());  // reddedilen komut degistirmez
    send(d, "RAW,0.0");
    expectReply("A,RAW");
    ASSERT_STATE(step(d, 4, M(0.0f)), "IDLE");
    send(d, "RAW,1.0");
    expectReply("A,RAW");
    TEST_ASSERT_TRUE(d.rawMode());
}

static void test_raw_changes_only_line_type() {
    LegacyDevice a, b;
    for (bb::Device* d : {&a, &b}) pidSetup(*d);
    send(a, "RAW,1");
    for (uint32_t k = 0; k < 30; ++k) {
        const bb::Measurement m = (k >= 12 && k < 14) ? NOBALL() : M(0.0f);
        g_sink.clear();
        const float ua = a.tick(k, m, g_sink);
        TEST_ASSERT_EQUAL_UINT32(1, g_sink.count);
        TEST_ASSERT_EQUAL_CHAR('R', g_sink.at(0)[0]);
        const Out ob = step(b, k, m);
        ASSERT_FEQ(ob.ret, ua);  // kontrol ve arizalar ham modda ayni surer
    }
}

// ------------------------------------------------------------------ Device: bayt akisi

static void test_byte_stream_bad_lines() {
    LegacyDevice d;
    sendN(d, "PING\0", 5);
    expectReply("E,unknown");
    TEST_ASSERT_EQUAL_UINT32(1, g_sink.count);
    g_sink.clear();
    // NUL argumanda: yazilim E,unknown verir (fake bad_args verirdi; bkz. rapor), durum degismez
    sendN(d, "REF,5\0", 6);
    expectReply("E,unknown");
    ASSERT_FEQ(0.0f, d.ref());
    g_sink.clear();
    send(d, "REF,5\xC3\xA9");
    expectReply("E,unknown");
    ASSERT_FEQ(0.0f, d.ref());
    g_sink.clear();
    send(d, "PING");
    expectReply("A,PING");
}

static void test_byte_stream_length_limit() {
    LegacyDevice d;
    char line[256];
    memcpy(line, "REF,", 4);
    memset(line + 4, '1', 196);  // tam 200 karakter
    sendN(d, line, 200);
    expectReply("A,REF");
    TEST_ASSERT_EQUAL_UINT32(1, g_sink.count);
    ASSERT_FEQ(230.0f, d.ref());
    g_sink.clear();
    send(d, "REF,5");
    g_sink.clear();
    memset(line + 4, '1', 197);  // 201 karakter
    sendN(d, line, 201);
    expectReply("E,unknown");
    TEST_ASSERT_EQUAL_UINT32(1, g_sink.count);  // tek yanit
    ASSERT_FEQ(5.0f, d.ref());
    g_sink.clear();
    send(d, "PING");
    expectReply("A,PING");
}

// Task 12 minor: enum sinir kontrolu (dizi tasmasi yok, gecersiz enum satir uretmez)
static void test_invalid_enum_values_are_rejected() {
    char buf[64];
    TEST_ASSERT_EQUAL_STRING("", bb::stateName(static_cast<bb::State>(99)));
    TEST_ASSERT_EQUAL_STRING("", bb::cmdName(static_cast<bb::CmdType>(99)));
    TEST_ASSERT_EQUAL_INT(-1, bb::formatTelemetry(buf, sizeof buf, 1, 0.0f, 0.0f, 0.0f,
                                                  static_cast<bb::State>(99)));
    TEST_ASSERT_EQUAL_INT(-1, bb::formatAck(buf, sizeof buf, static_cast<bb::CmdType>(99)));
    TEST_ASSERT_TRUE(bb::formatAck(buf, sizeof buf, bb::CmdType::Ping) > 0);  // gecerliler etkilenmez
}

// ------------------------------------------------------------------ protokol v2: SETUP, kalibrasyon, kalici ayar, kopru

// Bellek arkali kalici bellek; bozulma/yazma hatasi enjekte edilebilir.
struct MemStore : bb::SettingsStore {
    bb::Settings data;
    bool has = false, fail_save = false, corrupt_on_save = false;
    int saves = 0;
    bool load(bb::Settings* out) override {
        *out = has ? data : bb::Settings();
        return has;
    }
    bool save(const bb::Settings& s) override {
        if (fail_save) return false;
        data = s;
        if (corrupt_on_save) data.tel_b += 1.0f;  // geri okuma tutmaz
        has = true;
        ++saves;
        return true;
    }
};

static const char* const kCal = "CAL,0.0078125,-250.0,1.0,0.0";  // pos = adc/128 - 250; ToF pos = tof_mm
static const uint16_t kAdcZero = 32000;                     // pos 0 mm (1 mm = 128 sayim)

static bb::Measurement A(uint16_t adc, int tof_mm = -1) {
    bb::Measurement m;
    m.valid = true, m.adc = adc, m.ads_ok = true;
    if (tof_mm >= 0) m.tof_valid = true, m.tof_mm = static_cast<uint16_t>(tof_mm), m.tof_ok = true;
    return m;
}
static bb::Measurement AN(int tof_mm = -1) {  // tel temasi yok
    bb::Measurement m;
    m.ads_ok = true;
    if (tof_mm >= 0) m.tof_valid = true, m.tof_mm = static_cast<uint16_t>(tof_mm), m.tof_ok = true;
    return m;
}
static void cmd(bb::Device& d, const char* line, const char* want) {
    g_sink.clear();
    send(d, line);
    TEST_ASSERT_TRUE_MESSAGE(g_sink.count >= 1, line);
    TEST_ASSERT_EQUAL_STRING_MESSAGE(want, g_sink.last(), line);
}

static void test_tol_command_sets_band_in_every_mode_and_rejects_bad() {
    LegacyDevice d;
    cmd(d, "TOL,7.5", "A,TOL");  // IDLE
    ASSERT_FEQ(7.5f, d.pid().bandMm());
    cmd(d, "RUN", "A,RUN");
    cmd(d, "TOL,3", "A,TOL");
    ASSERT_FEQ(3.0f, d.pid().bandMm());
    cmd(d, "ANG,1", "A,ANG");
    cmd(d, "TOL,4", "A,TOL");
    cmd(d, "SRV,0", "A,SRV");
    cmd(d, "TOL,100", "A,TOL");
    ASSERT_FEQ(100.0f, d.pid().bandMm());
    cmd(d, "TOL,0", "A,TOL");
    ASSERT_FEQ(0.0f, d.pid().bandMm());
    cmd(d, "TOL,-0.1", "E,range");
    cmd(d, "TOL,100.1", "E,range");
    cmd(d, "TOL,x", "E,bad_args");
    cmd(d, "TOL", "E,bad_args");
    cmd(d, "TOL,1,2", "E,bad_args");
    ASSERT_FEQ(0.0f, d.pid().bandMm());
}

static void test_tol_band_silences_servo_inside_and_default_is_15() {
    bb::Device fresh;
    ASSERT_FEQ(15.0f, fresh.pid().bandMm());
    LegacyDevice d;
    cmd(d, "REF,10", "A,REF");
    cmd(d, "RUN", "A,RUN");
    ASSERT_FEQ(5.0f, d.tick(0, M(0.0f), g_sink));  // band 0: kp*e = 0,5*10
    cmd(d, "TOL,15", "A,TOL");
    ASSERT_FEQ(0.0f, d.tick(1, M(0.0f), g_sink));  // e = 10 <= 15: servo sakin
}

static void test_slew_ulim_accept_in_every_mode_and_reject_bad() {
    LegacyDevice d;
    ASSERT_FEQ(120.0f, d.servoRateDegS());
    ASSERT_FEQ(30.0f, d.pid().uLimitDeg());
    cmd(d, "SLEW,40", "A,SLEW");  // IDLE
    ASSERT_FEQ(40.0f, d.servoRateDegS());
    cmd(d, "ULIM,10", "A,ULIM");
    ASSERT_FEQ(10.0f, d.pid().uLimitDeg());
    cmd(d, "RUN", "A,RUN");
    cmd(d, "SLEW,300", "A,SLEW");
    cmd(d, "ULIM,1", "A,ULIM");
    cmd(d, "ANG,1", "A,ANG");
    cmd(d, "SLEW,10", "A,SLEW");
    cmd(d, "SRV,0", "A,SRV");
    cmd(d, "ULIM,30", "A,ULIM");
    cmd(d, "SLEW,9.9", "E,range");
    cmd(d, "SLEW,300.1", "E,range");
    cmd(d, "ULIM,0.9", "E,range");
    cmd(d, "ULIM,30.1", "E,range");
    cmd(d, "SLEW,x", "E,bad_args");
    cmd(d, "ULIM", "E,bad_args");
    cmd(d, "ULIM,1,2", "E,bad_args");
    ASSERT_FEQ(30.0f, d.pid().uLimitDeg());
}

static void test_slew_applies_in_run_open_but_not_setup() {
    LegacyDevice d;
    cmd(d, "SLEW,40", "A,SLEW");
    cmd(d, "ANG,5", "A,ANG");
    step(d, 0, M(0.0f));
    ASSERT_FEQ(40.0f, d.servoRateDegS());
    cmd(d, "SRV,5", "A,SRV");
    step(d, 1, M(0.0f));
    ASSERT_FEQ(60.0f, d.servoRateDegS());
    cmd(d, "STOP", "A,STOP");
    step(d, 2, M(0.0f));
    ASSERT_FEQ(40.0f, d.servoRateDegS());
}

static void test_ulim_clips_run_output_but_not_open_or_setup() {
    LegacyDevice d;
    cmd(d, "ULIM,3", "A,ULIM");
    cmd(d, "REF,100", "A,REF");
    cmd(d, "RUN", "A,RUN");
    ASSERT_FEQ(3.0f, d.tick(0, M(0.0f), g_sink));  // kp*e = 50 -> 3'e kirpilir
    cmd(d, "ANG,10", "A,ANG");
    ASSERT_FEQ(10.0f, d.tick(1, M(0.0f), g_sink));
    cmd(d, "SRV,25", "A,SRV");
    ASSERT_FEQ(25.0f, d.tick(2, M(0.0f), g_sink));
}

static void test_run_without_cal_is_no_cal_and_changes_nothing() {
    bb::Device d;
    cmd(d, "RUN", "E,no_cal");
    TEST_ASSERT_TRUE(d.mode() == bb::State::Idle);
    cmd(d, kCal, "A,CAL");
    cmd(d, "RUN", "A,RUN");
    TEST_ASSERT_TRUE(d.mode() == bb::State::Run);
}

static void test_setup_mode_no_faults_at_buffers() {
    bb::Device d;
    cmd(d, "SRV,10", "A,SRV");
    TEST_ASSERT_TRUE(d.mode() == bb::State::Setup);
    for (uint32_t k = 0; k < 40; ++k) {
        const float pos = (k & 1) ? 248.0f : -248.0f;  // tampon kalibrasyonu: bilye +-248 mm
        bb::Measurement m = M(pos);
        const Out o = step(d, k, m);
        ASSERT_STATE(o, "SETUP");
        ASSERT_FEQ(10.0f, o.t.u);
        ASSERT_FEQ(10.0f, o.ret);
    }
    // sensor yok: yine ariza yok
    const Out o = step(d, 40, NOBALL());
    ASSERT_STATE(o, "SETUP");
    ASSERT_FEQ(60.0f, d.servoRateDegS());
}

static void test_setup_exit_paths_and_ranges() {
    bb::Device d;
    cmd(d, "SRV,31", "E,range");
    TEST_ASSERT_TRUE(d.mode() == bb::State::Idle);
    cmd(d, "SRV,-30", "A,SRV");
    ASSERT_STATE(step(d, 0, M(0.0f)), "SETUP");
    cmd(d, "RUN", "E,no_cal");  // cal yok: SETUP'ta kalir
    TEST_ASSERT_TRUE(d.mode() == bb::State::Setup);
    cmd(d, "STOP", "A,STOP");
    ASSERT_STATE(step(d, 1, M(0.0f)), "IDLE");
    ASSERT_FEQ(120.0f, d.servoRateDegS());
    cmd(d, "SRV,5", "A,SRV");
    cmd(d, "ANG,2", "A,ANG");
    ASSERT_STATE(step(d, 2, M(0.0f)), "OPEN");
    cmd(d, kCal, "E,busy");  // OPEN'da kalibrasyon yazilamaz
    cmd(d, "STOP", "A,STOP");
    cmd(d, kCal, "A,CAL");
    cmd(d, "SRV,5", "A,SRV");
    cmd(d, "RUN", "A,RUN");
    ASSERT_STATE(step(d, 3, M(0.0f)), "RUN");
}

static void test_setup_clears_active_fault() {
    bb::Device d;
    cmd(d, kCal, "A,CAL");
    cmd(d, "RUN", "A,RUN");
    ASSERT_STATE(step(d, 0, M(245.0f)), "FAULT_END");
    cmd(d, "SRV,3", "A,SRV");
    const Out o = step(d, 1, M(245.0f));
    ASSERT_STATE(o, "SETUP");
    ASSERT_FEQ(3.0f, o.t.u);
}

static void test_busy_in_run_and_open_allowed_in_idle_setup() {
    bb::Device d;
    cmd(d, kCal, "A,CAL");
    cmd(d, "TRIM,10", "A,TRIM");
    cmd(d, "SDIR,-1", "A,SDIR");
    cmd(d, "SRV,5", "A,SRV");
    cmd(d, "TRIM,11", "A,TRIM");  // SETUP'ta serbest
    cmd(d, "SDIR,1", "A,SDIR");
    cmd(d, kCal, "A,CAL");
    cmd(d, "RUN", "A,RUN");
    cmd(d, "TRIM,5", "E,busy");
    cmd(d, "SDIR,1", "E,busy");
    cmd(d, "CAL,0.02,0,0,0", "E,busy");
    cmd(d, "SAVE", "E,busy");
    ASSERT_FEQ(11.0f, d.settings().trim_us);  // busy degistirmedi
    cmd(d, "TRIM,500", "E,range");            // dogrulama busy'den once
    cmd(d, "ANG,1", "A,ANG");
    cmd(d, "TRIM,5", "E,busy");
    g_sink.clear();
    send(d, "CFG");  // CFG her modda
    TEST_ASSERT_EQUAL_UINT32(2, g_sink.count);
    TEST_ASSERT_EQUAL_STRING("A,CFG", g_sink.at(1));
}

static void test_cfg_reply_order_and_values() {
    bb::Device d;
    g_sink.clear();
    send(d, "CFG");
    TEST_ASSERT_EQUAL_UINT32(2, g_sink.count);
    TEST_ASSERT_EQUAL_STRING("K,cfg,0.0,1,0,0.0,0.0,0.0,0.0,1,0", g_sink.at(0));  // varsayilan = kalici (kayit yok)
    TEST_ASSERT_EQUAL_STRING("A,CFG", g_sink.at(1));
    send(d, "TRIM,-12.5");
    send(d, "SDIR,-1");
    send(d, "CAL,0.0076,-250.0,1.0,3.0");
    cmd(d, "CFG", "A,CFG");
    TEST_ASSERT_EQUAL_STRING("K,cfg,-12.5,-1,1,0.0076,-250.0,1.0,3.0,0,0", g_sink.at(g_sink.count - 2));
}

static void test_save_then_reboot_restores_settings() {
    MemStore store;
    {
        bb::Device d(500.0f, &store);
        cmd(d, "TRIM,12.5", "A,TRIM");
        cmd(d, "SDIR,-1", "A,SDIR");
        cmd(d, "CAL,0.0076,-250.0,1.0,3.0", "A,CAL");
        cmd(d, "SAVE", "A,SAVE");
        g_sink.clear();
        send(d, "CFG");
        TEST_ASSERT_EQUAL_STRING("K,cfg,12.5,-1,1,0.0076,-250.0,1.0,3.0,1,0", g_sink.at(0));  // saved = 1
        cmd(d, "TRIM,13", "A,TRIM");
        g_sink.clear();
        send(d, "CFG");
        TEST_ASSERT_EQUAL_STRING("K,cfg,13.0,-1,1,0.0076,-250.0,1.0,3.0,0,0", g_sink.at(0));  // saved = 0
    }
    bb::Device reboot(500.0f, &store);  // "yeniden baslat": yeni Device, ayni kalici bellek
    g_sink.clear();
    send(reboot, "CFG");
    TEST_ASSERT_EQUAL_STRING("K,cfg,12.5,-1,1,0.0076,-250.0,1.0,3.0,1,0", g_sink.at(0));
    cmd(reboot, "RUN", "A,RUN");  // kalibrasyon NVS'ten geldi
}

static void test_boot_with_empty_or_corrupt_store_uses_defaults_and_no_cal() {
    MemStore store;  // kayit yok
    bb::Device d(500.0f, &store);
    g_sink.clear();
    send(d, "CFG");
    TEST_ASSERT_EQUAL_STRING("K,cfg,0.0,1,0,0.0,0.0,0.0,0.0,1,0", g_sink.at(0));
    cmd(d, "RUN", "E,no_cal");
    // bozuk kayit: load false + varsayilan (Settings testleri CRC'yi kanitlar)
    store.has = false;
    bb::Device e(500.0f, &store);
    cmd(e, "RUN", "E,no_cal");
}

static void test_save_failures_report_store() {
    MemStore store;
    bb::Device d(500.0f, &store);
    cmd(d, "TRIM,7", "A,TRIM");
    store.fail_save = true;
    cmd(d, "SAVE", "E,store");
    store.fail_save = false;
    store.corrupt_on_save = true;  // yazildi ama geri okuma tutmuyor
    cmd(d, "SAVE", "E,store");
    ASSERT_FEQ(7.0f, d.settings().trim_us);  // RAM ayari korunur
    g_sink.clear();
    send(d, "CFG");
    TEST_ASSERT_EQUAL_STRING("K,cfg,7.0,1,0,0.0,0.0,0.0,0.0,0,0", g_sink.at(0));  // saved 0
    store.corrupt_on_save = false;
    cmd(d, "SAVE", "A,SAVE");
    bb::Device nostore;
    cmd(nostore, "SAVE", "E,store");
}

static void test_cal_converts_adc_to_position() {
    bb::Device d;
    Out o = step(d, 0, A(kAdcZero));
    ASSERT_FEQ(0.0f, o.t.pos);  // cal yok: konum 0
    cmd(d, "CAL,0.0078125,-250.0,0,0", "A,CAL");
    o = step(d, 1, A(32128));
    TEST_ASSERT_FLOAT_WITHIN(1e-3f, 1.0f, o.t.pos);
    o = step(d, 2, A(19200));
    TEST_ASSERT_FLOAT_WITHIN(1e-3f, -100.0f, o.t.pos);
    cmd(d, "RAW,1", "A,RAW");
    g_sink.clear();
    d.tick(3, A(19200), g_sink);
    TEST_ASSERT_EQUAL_STRING("R,30,19200", g_sink.at(0));
}

static void test_stat_period_order_and_fields() {
    bb::Device d;
    g_sink.keep_k = true;
    cmd(d, "CAL,0.0078125,-250.0,1.0,0.0", "A,CAL");
    g_sink.clear();
    for (uint32_t k = 0; k < 25; ++k) d.tick(k, A(kAdcZero, 100), g_sink);
    TEST_ASSERT_EQUAL_UINT32(25 + 3, g_sink.count);  // 25 T + K@0,10,20
    TEST_ASSERT_EQUAL_STRING("T,0,0.0,0.0,0.0,IDLE", g_sink.at(0));
    TEST_ASSERT_EQUAL_STRING("K,stat,0,1,1,1,100,0,1", g_sink.at(1));  // tel 0 mm, ToF 100 mm: fark > 30
    TEST_ASSERT_EQUAL_STRING("T,100,0.0,0.0,0.0,IDLE", g_sink.at(2 + 9));
    TEST_ASSERT_EQUAL_STRING("K,stat,100,1,1,1,100,0,1", g_sink.at(2 + 10));
    TEST_ASSERT_EQUAL_STRING("K,stat,200,1,1,1,100,0,1", g_sink.at(g_sink.count - 5));
    // ADS/ToF yok, kalibrasyon yok
    bb::Device e;
    g_sink.clear();
    bb::Measurement m;  // her sey kapali (ads_ok = 0: ilk topsuz tick drop sayilmaz, fake ile ayni)
    e.tick(0, m, g_sink);
    TEST_ASSERT_EQUAL_STRING("K,stat,0,0,0,0,-1,0,0", g_sink.at(1));  // ADS yokken kopma olayi sayilmaz (fake ile ayni)
}

static void test_mismatch_and_tof_without_cal() {
    bb::Device d;
    g_sink.keep_k = true;
    cmd(d, "CAL,0.0078125,-250.0,1.0,0.0", "A,CAL");
    g_sink.clear();
    d.tick(0, A(kAdcZero, 30), g_sink);  // fark tam 30: mismatch degil (> 30 gerekir)
    TEST_ASSERT_EQUAL_STRING("K,stat,0,1,1,1,30,0,0", g_sink.at(1));
    g_sink.clear();
    d.tick(10, A(kAdcZero, 31), g_sink);
    TEST_ASSERT_EQUAL_STRING("K,stat,100,1,1,1,31,0,1", g_sink.at(1));
    g_sink.clear();
    d.tick(20, AN(31), g_sink);  // tel yok: karsilastirma yok
    TEST_ASSERT_EQUAL_STRING("K,stat,200,1,1,1,31,1,0", g_sink.at(1));  // ayni zamanda drop olayi
    // ToF kalibrasyonu yok: ham okunur, mismatch asla
    cmd(d, "CAL,0.0078125,-250.0,0,0", "A,CAL");
    g_sink.clear();
    d.tick(30, A(kAdcZero, 500), g_sink);
    TEST_ASSERT_EQUAL_STRING("K,stat,300,1,1,1,500,1,0", g_sink.at(1));
}

static void test_drops_count_valid_to_invalid_events() {
    bb::Device d;
    g_sink.keep_k = true;
    uint32_t k = 0;
    for (int ev = 0; ev < 3; ++ev) {  // 3 gecerli->gecersiz gecis (uzun kopma tek olay)
        d.tick(k++, A(kAdcZero), g_sink);
        d.tick(k++, AN(), g_sink);
        d.tick(k++, AN(), g_sink);
    }
    g_sink.clear();
    while (k % 10 != 0) d.tick(k++, AN(), g_sink);
    d.tick(k, AN(), g_sink);
    TEST_ASSERT_EQUAL_INT(0, strncmp("K,stat,", g_sink.at(g_sink.count - 1), 7));
    const char* last = g_sink.at(g_sink.count - 1);
    TEST_ASSERT_NOT_NULL(strstr(last, ",3,0"));  // drops=3, mismatch=0
}

// RUN, kalibre, top 1 mm/tick ile hareket ediyor (adc +128/tick).
static void startMovingRun(bb::Device& d, uint32_t* k, int ticks) {
    cmd(d, kCal, "A,CAL");
    cmd(d, "RUN", "A,RUN");
    for (int i = 0; i < ticks; ++i, ++*k) {
        const Out o = step(d, *k, A(static_cast<uint16_t>(kAdcZero + 128 * i)));
        ASSERT_STATE(o, "RUN");
    }
}

static void test_fault_end_recovery_tilts_toward_center_within_ulim() {
    bb::Device d;
    uint32_t k = 0;
    cmd(d, kCal, "A,CAL");
    cmd(d, "RUN", "A,RUN");
    Out o = step(d, k++, A(static_cast<uint16_t>(kAdcZero + 249 * 128)));  // + uc
    ASSERT_STATE(o, "FAULT_END");
    ASSERT_FEQ(-bb::kEndRecoverDeg, o.t.u);
    cmd(d, "ULIM,3", "A,ULIM");
    o = step(d, k++, A(static_cast<uint16_t>(kAdcZero - 249 * 128)));  // - uc
    ASSERT_STATE(o, "FAULT_END");
    ASSERT_FEQ(3.0f, o.t.u);
    cmd(d, "ULIM,12", "A,ULIM");
    o = step(d, k++, A(static_cast<uint16_t>(kAdcZero - 249 * 128)));
    ASSERT_FEQ(12.0f, o.t.u);
    cmd(d, "ULIM,30", "A,ULIM");
    o = step(d, k++, A(static_cast<uint16_t>(kAdcZero - 249 * 128)));
    ASSERT_FEQ(15.0f, o.t.u);
}

static void test_run_output_low_pass_softens_sharp_reversals() {
    bb::Device d;
    uint32_t k = 0;
    cmd(d, kCal, "A,CAL");
    cmd(d, "GAIN,1,0,0", "A,GAIN");
    cmd(d, "REF,0", "A,REF");
    cmd(d, "RUN", "A,RUN");
    for (int i = 0; i < 5; ++i) step(d, k++, A(kAdcZero));
    cmd(d, "REF,50", "A,REF");
    const Out o = step(d, k++, A(kAdcZero));
    const float a = bb::kTs / (bb::kUFilterTauS + bb::kTs);
    TEST_ASSERT_FLOAT_WITHIN(0.05f, a * 30.0f, o.t.u);  // ham 30 (kirpilmis) yerine suzgecli ilk adim
}

// --- Yumusak Coulomb surtunme telafisi (SRC,2 RUN, ariza yok; tezgah 2026-12-03) ---
static void fusionRun(bb::Device& d, const char* extra) {
    cmd(d, "CAL,0.0078125,-250.0,0,0", "A,CAL");
    cmd(d, "SRC,2", "A,SRC");
    cmd(d, "REF,50", "A,REF");
    if (extra) cmd(d, extra, "A,ULIM");
    cmd(d, "RUN", "A,RUN");
}
static float frictionComp(float u_lin, float ulim) {
    const float c = u_lin + 6.0f * tanhf(u_lin / 2.0f);
    return c > ulim ? ulim : (c < -ulim ? -ulim : c);
}

static void test_friction_comp_zero_input_gives_zero() {
    bb::Device d;
    uint32_t k = 0;
    cmd(d, "CAL,0.0078125,-250.0,0,0", "A,CAL");
    cmd(d, "SRC,2", "A,SRC");
    cmd(d, "GAIN,0,0,0", "A,GAIN");
    cmd(d, "RUN", "A,RUN");
    for (int i = 0; i < 10; ++i) ASSERT_FEQ(0.0f, step(d, k++, A(kAdcZero)).t.u);
}

// Ayni olcumlerle telafili/telafisiz iki cihaz: gozlemleyici u_lin gordugu icin pos ayni, u farki yalniz telafi.
static void test_friction_comp_adds_soft_coulomb_term_and_observer_sees_linear_u() {
    bb::Device on, off;
    off.setFrictionComp(false);
    uint32_t k = 0;
    fusionRun(on, nullptr);
    fusionRun(off, nullptr);
    float peak = 0.0f;
    for (int i = 0; i < 40; ++i, ++k) {
        const Out a = step(on, k, A(kAdcZero)), b = step(off, k, A(kAdcZero));
        ASSERT_FEQ(b.t.pos, a.t.pos);  // gozlemleyici telafi acisini gormez
        TEST_ASSERT_FLOAT_WITHIN(1e-4f, frictionComp(b.t.u, 30.0f), a.t.u);
        if (fabsf(b.t.u) > peak) peak = fabsf(b.t.u);
    }
    TEST_ASSERT_TRUE(peak > 0.5f);  // test gercekten sifirdan farkli u uretti
    TEST_ASSERT_TRUE(fabsf(frictionComp(1.0f, 30.0f) - 3.7727f) < 1e-3f);  // 1 + 6*tanh(0.5)
}

static void test_friction_comp_clamps_to_ulim() {
    bb::Device d;
    uint32_t k = 0;
    fusionRun(d, "ULIM,3");
    for (int i = 0; i < 40; ++i) {
        const Out o = step(d, k++, A(kAdcZero));
        TEST_ASSERT_TRUE(fabsf(o.t.u) <= 3.0f + 1e-5f);
        if (i > 20) ASSERT_FEQ(3.0f, o.t.u);  // u_lin ~0,8+ : 0,8 + 6*tanh(0,4) > 3
    }
}

static void test_friction_comp_off_for_src0() {
    bb::Device on, off;
    off.setFrictionComp(false);
    uint32_t k = 0;
    for (bb::Device* d : {&on, &off}) {
        cmd(*d, kCal, "A,CAL");
        cmd(*d, "REF,50", "A,REF");
        cmd(*d, "RUN", "A,RUN");
    }
    for (int i = 0; i < 20; ++i, ++k) {
        const Out a = step(on, k, A(kAdcZero)), b = step(off, k, A(kAdcZero));
        TEST_ASSERT_TRUE(fabsf(b.t.u) > 0.0f);
        ASSERT_FEQ(b.t.u, a.t.u);
    }
}

static void test_friction_comp_off_in_fault_end_recovery() {
    bb::Device d;
    uint32_t k = 0;
    fusionRun(d, nullptr);
    bool end = false;
    for (int i = 0; i < 400 && !end; ++i) {  // bilye 1 mm/tick ile uca yurur
        const Out o = step(d, k++, A(static_cast<uint16_t>(kAdcZero + (i < 249 ? i : 249) * 128)));
        if (strcmp(o.t.state, "FAULT_END") == 0) {
            end = true;
            ASSERT_FEQ(-bb::kEndRecoverDeg, o.t.u);
        }
    }
    TEST_ASSERT_TRUE(end);
}

static void test_fusion_contact_wake_dither_after_20_dry_ticks_when_ball_is_slow() {
    bb::Device d;
    d.setFrictionComp(false);  // uyandirma testi telafisiz (telafi kucuk u'yu 3x buyutur)
    uint32_t k = 0;
    cmd(d, "CAL,0.0078125,-250.0,0,0", "A,CAL");
    cmd(d, "SRC,2", "A,SRC");
    cmd(d, "RUN", "A,RUN");
    for (int i = 0; i < 20; ++i) step(d, k++, A(kAdcZero));
    float us[36];
    for (int i = 0; i < 35; ++i) us[i] = step(d, k++, AN()).t.u;
    us[35] = step(d, k++, A(kAdcZero)).t.u;
    for (int i = 0; i < 19; ++i) TEST_ASSERT_FLOAT_WITHIN(0.05f, 0.0f, us[i]);
    TEST_ASSERT_FLOAT_WITHIN(0.05f, 1.0f, us[19]);
    TEST_ASSERT_FLOAT_WITHIN(0.1f, -2.0f, us[29] - us[28]);
    TEST_ASSERT_TRUE(fabsf(us[35] - us[34]) > 0.9f && fabsf(us[35]) < 0.5f);
}

static void test_fusion_wake_dither_is_off_while_ball_moves_fast() {
    bb::Device d;
    uint32_t k = 0;
    cmd(d, "CAL,0.0078125,-250.0,0,0", "A,CAL");
    cmd(d, "SRC,2", "A,SRC");
    cmd(d, "GAIN,0,0,0", "A,GAIN");  // PID katkisi 0: u = yalniz titresim
    cmd(d, "RUN", "A,RUN");
    for (int i = 0; i < 30; ++i)  // 3 mm/tick = 300 mm/s, -100 mm'den
        step(d, k++, A(static_cast<uint16_t>((-100.0f + 3.0f * i + 250.0f) * 128.0f)));
    for (int i = 0; i < 25; ++i) {
        const Out o = step(d, k++, AN());
        ASSERT_STATE(o, "RUN");
        ASSERT_FEQ(0.0f, o.t.u);
    }
}

static void test_fusion_wake_dither_on_when_observer_not_initialized() {
    bb::Device d;
    uint32_t k = 0;
    cmd(d, "CAL,0.0078125,-250.0,0,0", "A,CAL");
    cmd(d, "SRC,2", "A,SRC");
    cmd(d, "GAIN,0,0,0", "A,GAIN");
    cmd(d, "RUN", "A,RUN");
    float u = 0.0f;
    for (int i = 0; i < 20; ++i) u = step(d, k++, AN()).t.u;  // hic temas yok: gozlemleyici kurulmamis
    TEST_ASSERT_FLOAT_WITHIN(0.01f, 1.0f, u);
}

// Tel yenilik kapisi asimetrik: yukari +50, asagi -8 mm (tel_k > 0: dusuk ADC = asagi). Kabul = x_hat kayar.
static void test_fusion_wire_gate_is_asymmetric_up_50_down_8() {
    const float cases[][2] = {{-9.0f, 0.0f}, {-7.0f, 1.0f}, {49.0f, 1.0f}, {51.0f, 0.0f}};  // {dx mm, kabul}
    for (const auto& c : cases) {
        bb::Device d;
        uint32_t k = 0;
        cmd(d, "CAL,0.0078125,-250.0,0,0", "A,CAL");
        cmd(d, "SRC,2", "A,SRC");
        cmd(d, "RUN", "A,RUN");
        for (int i = 0; i < 40; ++i) step(d, k++, A(kAdcZero));
        const Out o = step(d, k++, A(static_cast<uint16_t>(kAdcZero + c[0] * 128.0f)));
        if (c[1] > 0.5f) TEST_ASSERT_TRUE(fabsf(o.t.pos) > 0.2f);
        else TEST_ASSERT_TRUE(fabsf(o.t.pos) < 0.01f);
    }
}

// tel_k < 0 (pos = -adc/128 + 250): kapi ADC yonunde; dx = ADC yonunde mm. Kabul = x_hat kayar.
static void test_fusion_wire_gate_follows_adc_direction_when_tel_k_negative() {
    const float cases[][2] = {{-9.0f, 0.0f}, {-7.0f, 1.0f}, {49.0f, 1.0f}, {51.0f, 0.0f}};
    for (const auto& c : cases) {
        bb::Device d;
        uint32_t k = 0;
        cmd(d, "CAL,-0.0078125,250.0,0,0", "A,CAL");
        cmd(d, "SRC,2", "A,SRC");
        cmd(d, "RUN", "A,RUN");
        for (int i = 0; i < 40; ++i) step(d, k++, A(kAdcZero));
        const Out o = step(d, k++, A(static_cast<uint16_t>(kAdcZero + c[0] * 128.0f)));
        if (c[1] > 0.5f) TEST_ASSERT_TRUE(fabsf(o.t.pos) > 0.2f);
        else TEST_ASSERT_TRUE(fabsf(o.t.pos) < 0.01f);
    }
}

static void test_observer_wire_gate_boundaries_are_inclusive() {
    const float cases[][2] = {{-8.0f, 1.0f}, {0.0f, 1.0f}, {50.0f, 1.0f}, {-8.01f, 0.0f}, {50.01f, 0.0f}};
    for (const auto& c : cases) {
        bb::Observer o;
        for (int i = 0; i < 2; ++i) o.correct(true, false, 0.0f, true, -100.0f);
        TEST_ASSERT_EQUAL_UINT8(c[1] > 0.5f ? bb::kUsedWire : 0, o.correct(true, false, 0.0f, true, -100.0f + c[0]));
    }
}

static void test_observer_wire_inv_gate_runs_in_adc_direction() {
    const float cases[][2] = {{-9.0f, 0.0f}, {-8.0f, 1.0f}, {-7.0f, 1.0f}, {49.0f, 1.0f}, {50.0f, 1.0f}, {50.01f, 0.0f}, {51.0f, 0.0f}};
    for (const auto& c : cases) {  // {ADC yonunde mm, kabul}: y_wire = x_hat - dx
        bb::Observer o;
        for (int i = 0; i < 2; ++i) o.correct(true, false, 0.0f, true, -100.0f, true);
        TEST_ASSERT_EQUAL_UINT8(c[1] > 0.5f ? bb::kUsedWire : 0, o.correct(true, false, 0.0f, true, -100.0f - c[0], true));
    }
}

static void test_observer_ten_down_rejects_reacquire_both_directions() {
    for (int inv = 0; inv < 2; ++inv) {
        bb::Observer o;
        const float y = inv ? -88.0f : -112.0f;  // ADC yonunde 12 mm asagi (kapi 8 mm)
        for (int i = 0; i < 2; ++i) o.correct(true, false, 0.0f, true, -100.0f, inv != 0);
        for (int i = 0; i < 9; ++i) {
            TEST_ASSERT_EQUAL_UINT8(0, o.correct(true, false, 0.0f, true, y, inv != 0));
            o.advance(0.0f, 3.0f);
        }
        TEST_ASSERT_FLOAT_WITHIN(1.0f, -100.0f, o.x());
        // 10. red: gecmiste (kWireHist = 15) eski ornekler hala en yuksek tutarli ikili, tahmin onlara oturur
        TEST_ASSERT_EQUAL_UINT8(bb::kUsedWire, o.correct(true, false, 0.0f, true, y, inv != 0));
        ASSERT_FEQ(-100.0f, o.x());
        o.advance(0.0f, 3.0f);
        for (int i = 0; i < 9; ++i) {
            TEST_ASSERT_EQUAL_UINT8(0, o.correct(true, false, 0.0f, true, y, inv != 0));
            o.advance(0.0f, 3.0f);
        }
        TEST_ASSERT_EQUAL_UINT8(bb::kUsedWire, o.correct(true, false, 0.0f, true, y, inv != 0));  // eski ornekler dustu: kalici kayma
        ASSERT_FEQ(y, o.x());
    }
}

static void test_observer_wire_inv_consensus_picks_adc_high_pair() {
    bb::Observer o;
    for (int i = 0; i < 2; ++i) o.correct(true, false, 0.0f, true, -100.0f, true);
    TEST_ASSERT_EQUAL_UINT8(0, o.correct(true, false, 0.0f, true, -160.0f, true));
    TEST_ASSERT_EQUAL_UINT8(bb::kUsedWire, o.correct(true, false, 0.0f, true, -160.0f, true));  // ADC yonunde >50 mm ustte tutarli: hemen
    ASSERT_FEQ(-160.0f, o.x());
    bb::Observer s;
    for (int i = 0; i < 2; ++i) s.correct(true, false, 0.0f, true, -100.0f, true);
    const float scatter[] = {-60.0f, -250.0f, -40.0f, -200.0f};
    for (float y : scatter) s.correct(true, false, 0.0f, true, y, true);
    ASSERT_FEQ(-100.0f, s.x());
}

static void test_fusion_holds_level_until_observer_initialized() {
    bb::Device d;
    uint32_t k = 0;
    cmd(d, "CAL,0.0078125,-250.0,0,0", "A,CAL");
    cmd(d, "SRC,2", "A,SRC");
    cmd(d, "REF,50", "A,REF");
    cmd(d, "RUN", "A,RUN");
    const uint16_t a100 = static_cast<uint16_t>(kAdcZero + 100 * 128);
    const Out first = step(d, k++, A(a100));  // uzlasi 2 ornek: ilk tick kurulmamis, 2. tick kurulur
    ASSERT_STATE(first, "RUN");
    ASSERT_FEQ(0.0f, first.t.u);
    const Out second = step(d, k++, A(a100));
    ASSERT_STATE(second, "RUN");
    TEST_ASSERT_TRUE(second.t.u != 0.0f);
}

static void test_fusion_wire_only_spike_near_end_does_not_trip_fault_end() {
    bb::Device d;
    uint32_t k = 0;
    cmd(d, "CAL,0.0078125,-250.0,0,0", "A,CAL");  // yalniz tel
    cmd(d, "SRC,2", "A,SRC");
    cmd(d, "RUN", "A,RUN");
    for (int i = 0; i < 50; ++i) ASSERT_STATE(step(d, k++, A(kAdcZero)), "RUN");
    ASSERT_STATE(step(d, k++, A(static_cast<uint16_t>(kAdcZero - 248 * 128))), "RUN");  // direncli tek ornek: -248 mm
    for (int i = 0; i < 10; ++i) ASSERT_STATE(step(d, k++, A(kAdcZero)), "RUN");
}

static void test_bridge_predicts_predict_ticks_then_noball() {
    bb::Device d;
    uint32_t k = 0;
    startMovingRun(d, &k, 20);  // son tel konumu = 19 mm
    for (int i = 1; i <= bb::kBridgePredictTicks; ++i, ++k) {
        const Out o = step(d, k, AN());
        ASSERT_STATE(o, "RUN");  // ariza yok
        TEST_ASSERT_FLOAT_WITHIN(0.15f, 19.0f + i, o.t.pos);  // son konum + suzulmus hiz (~1 mm/tick)
    }
    const Out o = step(d, k++, AN());  // kBridgePredictTicks + 1. tick, ToF yok
    ASSERT_STATE(o, "FAULT_NOBALL");
    ASSERT_FEQ(0.0f, o.t.u);
    TEST_ASSERT_FLOAT_WITHIN(1e-3f, 19.0f, o.t.pos);  // arizada pos son GECERLI olcum
}

static void test_bridge_extends_to_30_ticks_with_calibrated_tof() {
    bb::Device d;
    uint32_t k = 0;
    startMovingRun(d, &k, 20);
    for (int i = 1; i <= 30; ++i, ++k) {
        const Out o = step(d, k, AN(40));  // ToF kalibreli (tof_k=1): konum 40 mm
        ASSERT_STATE(o, "RUN");
        if (i > bb::kBridgePredictTicks) TEST_ASSERT_FLOAT_WITHIN(1e-3f, 40.0f, o.t.pos);
    }
    ASSERT_STATE(step(d, k++, AN(40)), "FAULT_NOBALL");  // 31. tick
}

static void test_bridge_not_used_with_uncalibrated_or_out_of_range_tof() {
    bb::Device d;
    uint32_t k = 0;
    cmd(d, "CAL,0.0078125,-250.0,0,0", "A,CAL");  // ToF kalibrasyonu yok
    cmd(d, "RUN", "A,RUN");
    for (int i = 0; i < bb::kBridgePredictTicks; ++i) ASSERT_STATE(step(d, k++, AN(40)), "RUN");  // acilistan beri temas yok: yine de tahmin suresi (fake ile ayni)
    ASSERT_STATE(step(d, k++, AN(40)), "FAULT_NOBALL");                                           // ToF kalibresiz: sure dolunca ariza
    bb::Device f;  // ToF konumu kiris disinda (|pos| > 250): ToF koprusu kullanilmaz
    uint32_t q = 0;
    cmd(f, kCal, "A,CAL");
    cmd(f, "RUN", "A,RUN");
    for (int i = 0; i < 3; ++i) ASSERT_STATE(step(f, q++, A(kAdcZero)), "RUN");
    for (int i = 0; i < bb::kBridgePredictTicks; ++i) ASSERT_STATE(step(f, q++, AN(300)), "RUN");
    ASSERT_STATE(step(f, q++, AN(300)), "FAULT_NOBALL");
    bb::Device e;
    uint32_t j = 0;
    cmd(e, "CAL,0.0078125,-250.0,0,0", "A,CAL");
    cmd(e, "RUN", "A,RUN");
    for (int i = 0; i < 3; ++i) ASSERT_STATE(step(e, j++, A(kAdcZero)), "RUN");
    for (int i = 0; i < bb::kBridgePredictTicks; ++i) ASSERT_STATE(step(e, j++, AN(40)), "RUN");  // tahmin suresi
    ASSERT_STATE(step(e, j++, AN(40)), "FAULT_NOBALL");                                           // ToF kalibresiz: sure dolunca ariza
}

static void test_bridge_recovers_when_contact_returns() {
    bb::Device d;
    uint32_t k = 0;
    startMovingRun(d, &k, 10);
    for (int i = 0; i < 3; ++i) ASSERT_STATE(step(d, k++, AN()), "RUN");
    const Out o = step(d, k++, A(static_cast<uint16_t>(kAdcZero + 13 * 128)));
    ASSERT_STATE(o, "RUN");
    TEST_ASSERT_FLOAT_WITHIN(1e-3f, 13.0f, o.t.pos);
    for (int i = 0; i < bb::kBridgePredictTicks; ++i) ASSERT_STATE(step(d, k++, AN()), "RUN");  // sayac sifirlandi: yine tam kopru
}

static void test_bridge_predict_ticks_constants() {
    TEST_ASSERT_EQUAL_UINT8(15, bb::kBridgePredictTicks);
    TEST_ASSERT_EQUAL_FLOAT(15.0f, bb::kWireRangeMarginMm);
}

// Tel aralik kapisi: kalibreliyken |tel konumu| > L/2 + kWireRangeMarginMm (265 mm) ise tick TEMAS YOK.
static const char* const kCalShifted = "CAL,0.0078125,-200.0,1.0,0.0";  // pos = adc/128 - 200; adc 59520 -> 265, 59648 -> 266

static void test_wire_range_gate_boundary_is_contact_beyond_is_drop() {
    bb::Device d;
    uint32_t k = 0;
    cmd(d, kCalShifted, "A,CAL");
    cmd(d, "ANG,0", "A,ANG");
    ASSERT_STATE(step(d, k++, A(32000)), "OPEN");  // pos 50
    const Out edge = step(d, k++, A(59520));       // tam 265 mm: kapi gecer (FAULT_END, temas var)
    ASSERT_STATE(edge, "FAULT_END");
    TEST_ASSERT_FLOAT_WITHIN(1e-3f, 265.0f, edge.t.pos);
    bb::Device e;
    uint32_t q = 0;
    cmd(e, kCalShifted, "A,CAL");
    cmd(e, "ANG,0", "A,ANG");
    for (int i = 0; i < 25; ++i) ASSERT_STATE(step(e, q++, A(32000)), "OPEN");  // hiz suzgeci 0'a oturur (ilk tick 0'dan sicrar)
    const Out beyond = step(e, q++, A(59648));  // 266 mm: temas yok -> kopru (tahmin), ariza yok
    ASSERT_STATE(beyond, "OPEN");
    TEST_ASSERT_FLOAT_WITHIN(1.0f, 50.0f, beyond.t.pos);  // son gercek konum + hiz tahmini, 266 DEGIL
    for (int i = 1; i < bb::kBridgePredictTicks; ++i) ASSERT_STATE(step(e, q++, A(59648)), "OPEN");
    ASSERT_STATE(step(e, q++, A(59648)), "FAULT_NOBALL");  // kBridgePredictTicks + 1. kopuk tick
}

static void test_wire_range_gate_counts_drop_and_is_inactive_without_cal() {
    bb::Device d;
    g_sink.keep_k = true;
    cmd(d, kCalShifted, "A,CAL");
    cmd(d, "ANG,0", "A,ANG");
    g_sink.clear();
    d.tick(0, A(32000), g_sink);
    d.tick(1, A(59648), g_sink);  // kapi disi: kopma olayi
    for (uint32_t k = 2; k <= 10; ++k) d.tick(k, A(32000), g_sink);  // temas dondu; tick 10'da K,stat
    TEST_ASSERT_EQUAL_INT(0, strncmp("K,stat,", g_sink.at(g_sink.count - 1), 7));
    TEST_ASSERT_NOT_NULL(strstr(g_sink.at(g_sink.count - 1), ",1,0"));  // drops=1, mismatch=0
    g_sink.keep_k = false;
    bb::Device n;  // kalibrasyon yok: davranis degismez, adc ne olursa olsun temas
    uint32_t j = 0;
    cmd(n, "ANG,0", "A,ANG");
    ASSERT_STATE(step(n, j++, A(65535)), "OPEN");
    ASSERT_STATE(step(n, j++, A(65535)), "OPEN");
}

static void test_no_bridge_in_idle_and_setup() {
    bb::Device d;
    cmd(d, kCal, "A,CAL");
    ASSERT_STATE(step(d, 0, A(32128)), "IDLE");
    const Out o = step(d, 1, AN());
    ASSERT_STATE(o, "IDLE");
    TEST_ASSERT_FLOAT_WITHIN(1e-3f, 1.0f, o.t.pos);  // topsuz: son gecerli olcum
}

static void test_servo_target_uses_dir_trim_and_clamp() {
    bb::Device d;
    const float per = cfg::SERVO_US_PER_DEG;
    ASSERT_FEQ(0.0f, d.servoTargetDeg());
    cmd(d, "TRIM,50", "A,TRIM");
    TEST_ASSERT_FLOAT_WITHIN(1e-4f, 50.0f / per, d.servoTargetDeg());  // IDLE'da da trim uygulanir
    cmd(d, "SDIR,-1", "A,SDIR");
    cmd(d, "SRV,10", "A,SRV");
    step(d, 0, M(0.0f));
    TEST_ASSERT_FLOAT_WITHIN(1e-4f, -10.0f + 50.0f / per, d.servoTargetDeg());
    cmd(d, "SRV,30", "A,SRV");
    cmd(d, "TRIM,-100", "A,TRIM");
    cmd(d, "SDIR,1", "A,SDIR");
    step(d, 1, M(0.0f));
    ASSERT_FEQ(30.0f - 100.0f / per, d.servoTargetDeg());
    cmd(d, "SDIR,1", "A,SDIR");
    cmd(d, "TRIM,100", "A,TRIM");
    step(d, 2, M(0.0f));
    ASSERT_FEQ(30.0f, d.servoTargetDeg());  // 30 + 9 -> kirpilir
}

// ------------------------------------------------------------------ v2.1: SRC, ToF modu

static_assert(bb::kOutLineCap == 96, "test_core formatCfg en-uzun-satir testi 96 bayta gore");

static const char* const kTofCal = "CAL,0,0,1.0,-278.0";  // pos = tof_mm - 278, tel kalibrasyonu yok; ToF bolgesi: tof_mm <= 100

static bb::Measurement T(int tof_mm, bool ads = false, uint16_t adc = 0) {  // ToF okumasi (+ istege bagli tel)
    bb::Measurement m;
    m.ads_ok = ads, m.tof_ok = true, m.tof_valid = true, m.tof_new = true, m.tof_mm = static_cast<uint16_t>(tof_mm);
    if (ads) m.valid = true, m.adc = adc;
    return m;
}
static bb::Measurement TN() {  // ToF gecersiz (bayat/yok), ADS yok
    bb::Measurement m;
    m.tof_ok = true;
    return m;
}

static void startTofRun(bb::Device& d) {
    cmd(d, kTofCal, "A,CAL");
    cmd(d, "SRC,1", "A,SRC");
    cmd(d, "REF,-210", "A,REF");  // bolge icinde: u ~ 0, tahmin akisi gozlenir
    cmd(d, "RUN", "A,RUN");
}

static void test_src_command_replies_range_busy_and_cfg() {
    bb::Device d;
    cmd(d, "SRC,3", "E,range");
    cmd(d, "SRC,-1", "E,range");
    cmd(d, "SRC,x", "E,bad_args");
    cmd(d, "SRC", "E,bad_args");
    g_sink.clear();
    send(d, "CFG");
    TEST_ASSERT_EQUAL_STRING("K,cfg,0.0,1,0,0.0,0.0,0.0,0.0,1,0", g_sink.at(0));
    cmd(d, "SRC,1", "A,SRC");
    TEST_ASSERT_EQUAL_UINT8(1, d.settings().src);
    g_sink.clear();
    send(d, "CFG");
    TEST_ASSERT_EQUAL_STRING("K,cfg,0.0,1,0,0.0,0.0,0.0,0.0,0,1", g_sink.at(0));  // kayitsiz: saved 0, kalibrasyon yok
    cmd(d, kTofCal, "A,CAL");
    cmd(d, "RUN", "A,RUN");
    cmd(d, "SRC,0", "E,busy");  // RUN'da yalniz IDLE/SETUP
    TEST_ASSERT_EQUAL_UINT8(1, d.settings().src);
    cmd(d, "SRV,0", "A,SRV");
    cmd(d, "SRC,0", "A,SRC");  // SETUP'ta serbest
    TEST_ASSERT_EQUAL_UINT8(0, d.settings().src);
}

static void test_src_persists_via_save_and_reboot_and_unsaved_is_lost() {
    MemStore store;
    {
        bb::Device d(500.0f, &store);
        cmd(d, kTofCal, "A,CAL");
        cmd(d, "SRC,1", "A,SRC");
        cmd(d, "SAVE", "A,SAVE");
        g_sink.clear();
        send(d, "CFG");
        TEST_ASSERT_EQUAL_STRING("K,cfg,0.0,1,1,0.0,0.0,1.0,-278.0,1,1", g_sink.at(0));
        cmd(d, "SRC,0", "A,SRC");  // kaydedilmedi
    }
    bb::Device reboot(500.0f, &store);
    TEST_ASSERT_EQUAL_UINT8(1, reboot.settings().src);
    cmd(reboot, "RUN", "A,RUN");  // ToF kalibrasyonu NVS'ten, kaynak ToF
}

static void test_run_gate_and_cal_ok_follow_active_source() {
    bb::Device d;
    g_sink.keep_k = true;
    cmd(d, kTofCal, "A,CAL");
    cmd(d, "RUN", "E,no_cal");  // kaynak tel, tel kalibrasyonu yok
    cmd(d, "SRC,1", "A,SRC");
    cmd(d, "RUN", "A,RUN");
    cmd(d, "STOP", "A,STOP");
    cmd(d, "CAL,0.0078125,-250.0,0,0", "A,CAL");  // yalniz tel kalibre
    cmd(d, "RUN", "E,no_cal");                     // kaynak ToF
    cmd(d, "SRC,2", "A,SRC");                     // fuzyon: tel kalibrasyonu yeter (tezgah 2026-12-02)
    cmd(d, "RUN", "A,RUN");
    cmd(d, "STOP", "A,STOP");
    cmd(d, "SRC,1", "A,SRC");
    g_sink.clear();
    d.tick(0, TN(), g_sink);
    TEST_ASSERT_EQUAL_STRING("K,stat,0,0,1,0,-1,0,0", g_sink.at(1));  // cal_ok 0
    cmd(d, "SRC,0", "A,SRC");
    g_sink.clear();
    d.tick(10, TN(), g_sink);
    d.tick(20, TN(), g_sink);
    d.tick(30, TN(), g_sink);
    d.tick(40, TN(), g_sink);
    d.tick(50, TN(), g_sink);
    d.tick(60, TN(), g_sink);
    d.tick(70, TN(), g_sink);
    d.tick(80, TN(), g_sink);
    d.tick(90, TN(), g_sink);
    d.tick(100, TN(), g_sink);
    TEST_ASSERT_EQUAL_STRING("K,stat,1000,0,1,1,-1,0,0", g_sink.at(g_sink.count - 1));  // cal_ok 1 (kaynak tel)
}

static void test_tof_zone_position_comes_from_tof_not_wire() {
    bb::Device d;
    startTofRun(d);
    uint32_t k = 0;
    Out o = step(d, k++, T(68));  // -210 mm, ADS yok: ilk ornek gozlemleyiciyi kurar
    ASSERT_STATE(o, "RUN");
    TEST_ASSERT_FLOAT_WITHIN(1e-3f, -210.0f, o.t.pos);
    cmd(d, "STOP", "A,STOP");
    cmd(d, "SRC,1", "A,SRC");  // gozlemleyici sifirlanir
    cmd(d, kTofCal, "A,CAL");
    cmd(d, "RUN", "A,RUN");
    o = step(d, k++, T(78, true, kAdcZero));  // tel 0 mm'yi, ToF -200 mm'yi gosterir: ToF kazanir
    ASSERT_STATE(o, "RUN");
    TEST_ASSERT_FLOAT_WITHIN(1e-3f, -200.0f, o.t.pos);
}

static void test_tof_zone_predicts_30_invalid_ticks_then_noball_on_31st() {
    bb::Device d;
    startTofRun(d);
    uint32_t k = 0;
    for (int i = 0; i < 5; ++i) ASSERT_STATE(step(d, k++, T(68)), "RUN");  // -210 mm
    for (int n = 1; n <= 30; ++n) {
        const Out o = step(d, k++, TN());
        ASSERT_STATE(o, "RUN");
        TEST_ASSERT_FLOAT_WITHIN(1.5f, -210.0f, o.t.pos);  // gozlemleyici tahmini akar (u ~ 0 iken ~sabit)
    }
    const Out o = step(d, k++, TN());  // n = 31
    ASSERT_STATE(o, "FAULT_NOBALL");
    ASSERT_FEQ(0.0f, o.t.u);
    ASSERT_STATE(step(d, k++, T(68)), "FAULT_NOBALL");  // okuma dondu: 10 tick tutma suresi
}

static void test_tof_zone_recovers_after_hold_when_readings_return() {
    bb::Device d;
    startTofRun(d);
    uint32_t k = 0;
    step(d, k++, T(68));
    for (int i = 0; i < 10; ++i) step(d, k++, TN());  // 10 gecersiz tick, tahmin icinde
    for (int i = 0; i < 40; ++i) ASSERT_STATE(step(d, k++, T(68)), "RUN");
}

static void test_tof_zone_wall_or_far_reading_is_invalid_no_ball_after_30() {
    bb::Device d;
    startTofRun(d);
    uint32_t k = 0;
    step(d, k++, T(68));
    for (int i = 0; i < 30; ++i) ASSERT_STATE(step(d, k++, T(114)), "RUN");  // tunel zemini (pencere disi): olcum yok
    ASSERT_STATE(step(d, k++, T(114)), "FAULT_NOBALL");
    bb::Device e;
    startTofRun(e);
    k = 0;
    step(e, k++, T(68));
    for (int i = 0; i < 30; ++i) step(e, k++, T(540));  // bilye yok: karsi tampon
    ASSERT_STATE(step(e, k++, T(540)), "FAULT_NOBALL");
}

static void test_tof_zone_window_edge_is_100_mm() {
    bb::Device d;
    startTofRun(d);
    uint32_t k = 0;
    TEST_ASSERT_FLOAT_WITHIN(1e-3f, -178.0f, step(d, k++, T(100)).t.pos);  // <= 100: gecerli, gozlemleyici kurulur
    bb::Device e;
    startTofRun(e);
    k = 0;
    TEST_ASSERT_FLOAT_WITHIN(1e-3f, 0.0f, step(e, k++, T(101)).t.pos);     // > 100: gecersiz, olcum yok
}

static void test_tof_zone_ref_is_clipped_for_src1_only() {
    bb::Device d;
    startTofRun(d);
    cmd(d, "REF,0", "A,REF");
    TEST_ASSERT_FLOAT_WITHIN(1e-4f, -188.0f, step(d, 0, T(68)).t.ref);  // hi = (tof_k*100 + tof_b) - 10 = -178 - 10
    cmd(d, "REF,-230", "A,REF");
    TEST_ASSERT_FLOAT_WITHIN(1e-4f, -230.0f, step(d, 1, T(68)).t.ref);
    cmd(d, "REF,-240", "A,REF");  // REF siniri +-230: -230
    TEST_ASSERT_FLOAT_WITHIN(1e-4f, -230.0f, step(d, 2, T(68)).t.ref);
    cmd(d, "SIG,step,100.0,0.0,0.0", "A,SIG");
    TEST_ASSERT_FLOAT_WITHIN(1e-4f, -188.0f, step(d, 3, T(68)).t.ref);
    bb::Device n;  // bench: tampon ~65 mm -> tof_b = -313; bolge ucu -213 -> hedef <= -223
    cmd(n, "CAL,0,0,1.0,-313.0", "A,CAL");
    cmd(n, "SRC,1", "A,SRC");
    cmd(n, "REF,0", "A,REF");
    TEST_ASSERT_FLOAT_WITHIN(1e-4f, -223.0f, step(n, 0, T(65)).t.ref);
    bb::Device t;  // cok dar bolge (tof_b = -330): hi < lo -> lo (= -230, REF siniri) noktasina cokertilir
    cmd(t, "CAL,0,0,1.0,-330.0", "A,CAL");
    cmd(t, "SRC,1", "A,SRC");
    cmd(t, "REF,0", "A,REF");
    TEST_ASSERT_FLOAT_WITHIN(1e-4f, -230.0f, step(t, 0, T(100)).t.ref);
    bb::Device w;
    cmd(w, "REF,0", "A,REF");
    TEST_ASSERT_FLOAT_WITHIN(1e-4f, 0.0f, step(w, 0, M(0.0f)).t.ref);
}

static void test_tof_mode_disables_mismatch_and_wire_drops_do_not_count_without_ads() {
    bb::Device d;
    g_sink.keep_k = true;
    cmd(d, "CAL,0.0078125,-250.0,1.0,-228.0", "A,CAL");  // tel ile ToF 50 mm ayrik
    cmd(d, "SRC,1", "A,SRC");
    cmd(d, "RUN", "A,RUN");
    g_sink.clear();
    uint32_t k = 0;
    for (; k < 20; ++k) d.tick(k, T(68, true, kAdcZero), g_sink);
    for (; k < 40; ++k) d.tick(k, T(68), g_sink);  // tel kopar (ADS ok degil)
    const char* st = nullptr;
    for (size_t i = 0; i < g_sink.count; ++i)
        if (strncmp(g_sink.at(i), "K,stat,", 7) == 0) st = g_sink.at(i);
    TEST_ASSERT_NOT_NULL(st);
    TEST_ASSERT_NOT_NULL(strstr(st, ",0,0"));  // drops=0, mismatch=0 (ADS yokken kopma sayilmaz)
}

// --- (v2.2) fuzyon (SRC,2) ve LOG/F

static bool endsWith(const char* s, const char* suf) {
    const size_t n = strlen(s), m = strlen(suf);
    return n >= m && strcmp(s + n - m, suf) == 0;
}

static bb::Measurement FU(int tof_mm, bool tof_new, bool wire, uint16_t adc = 0) {
    bb::Measurement m = tof_mm >= 0 ? T(tof_mm, wire, adc) : TN();
    m.tof_new = tof_new;
    m.ads_ok = true;
    m.valid = wire, m.adc = wire ? adc : 0;
    return m;
}

static void test_fusion_uses_wire_each_tick_and_tof_window_and_logs_f_lines() {
    bb::Device d;
    g_sink.keep_k = true;
    cmd(d, "CAL,0.0078125,-250.0,1.0,-278.0", "A,CAL");  // tel pos = adc/128 - 250; ToF pos = tof - 278
    cmd(d, "SRC,2", "A,SRC");
    cmd(d, "LOG,1", "A,LOG");
    cmd(d, "REF,-100", "A,REF");
    cmd(d, "RUN", "A,RUN");
    g_sink.clear();
    const uint16_t adc_m210 = static_cast<uint16_t>((-210.0f + 250.0f) * 128.0f);
    uint32_t k = 0;
    for (; k < 12; ++k) d.tick(k, FU(68, k % 3 == 0, true, adc_m210), g_sink);   // ToF penceresinde + tel
    int fusion_lines = 0;
    for (size_t i = 0; i < g_sink.count; ++i) {
        const char* l = g_sink.at(i);
        if (l[0] != 'F') continue;
        ++fusion_lines;
        TEST_ASSERT_EQUAL_UINT8(',', l[1]);
        TEST_ASSERT_TRUE(endsWith(l, fusion_lines == 1 ? ",1" : ",3"));  // ilk ornek gozlemleyiciyi ToF'a kurar (used = 1)
    }
    TEST_ASSERT_EQUAL_INT(4, fusion_lines);  // tick 0, 3, 6, 9
    g_sink.clear();
    d.tick(k++, FU(114, true, true, adc_m210), g_sink);  // ToF duvar (pencere disi) ama tel var: yalniz tel
    bool saw = false;
    for (size_t i = 0; i < g_sink.count; ++i)
        if (g_sink.at(i)[0] == 'F') {
            saw = true;
            TEST_ASSERT_NOT_NULL(strstr(g_sink.at(i), ",114,"));
            TEST_ASSERT_TRUE(endsWith(g_sink.at(i), ",2"));
        }
    TEST_ASSERT_TRUE(saw);
    cmd(d, "LOG,0", "A,LOG");
    g_sink.clear();
    d.tick(k++, FU(68, true, true, adc_m210), g_sink);
    for (size_t i = 0; i < g_sink.count; ++i) TEST_ASSERT_TRUE(g_sink.at(i)[0] != 'F');
}

static void test_fusion_src2_cfg_reports_2_and_wire_dropout_noball_after_100_ticks() {
    bb::Device d;
    cmd(d, "CAL,0.0078125,-250.0,1.0,-278.0", "A,CAL");
    cmd(d, "SRC,2", "A,SRC");
    g_sink.clear();
    send(d, "CFG");
    TEST_ASSERT_TRUE(endsWith(g_sink.at(0), ",2"));  // K,cfg son alan: src = 2
    cmd(d, "REF,-210", "A,REF");
    cmd(d, "RUN", "A,RUN");
    const uint16_t adc = static_cast<uint16_t>((-210.0f + 250.0f) * 128.0f);
    uint32_t k = 0;
    for (int i = 0; i < 20; ++i) ASSERT_STATE(step(d, k++, FU(114, i % 3 == 0, true, adc)), "RUN");
    for (int n = 1; n <= 100; ++n) ASSERT_STATE(step(d, k++, FU(114, n % 3 == 0, false)), "RUN");  // tel yok, ToF duvar: tahmin
    ASSERT_STATE(step(d, k++, FU(114, false, false)), "FAULT_NOBALL");
}

static void test_fusion_wire_dropout_bridges_100_ticks_then_noball_at_101st() {
    bb::Device d;
    uint32_t k = 0;
    cmd(d, "CAL,0.0078125,-250.0,0,0", "A,CAL");  // yalniz tel
    cmd(d, "SRC,2", "A,SRC");
    cmd(d, "RUN", "A,RUN");
    for (int i = 0; i < 20; ++i) step(d, k++, A(kAdcZero));
    for (int n = 1; n <= 99; ++n) ASSERT_STATE(step(d, k++, AN()), "RUN");  // 31..99: arizasiz
    ASSERT_STATE(step(d, k++, AN()), "RUN");                                 // 100.
    ASSERT_STATE(step(d, k++, AN()), "FAULT_NOBALL");                        // 101.
}

// SRC,1 (yalniz ToF) kopru siniri 30 kalir: 31. gecersiz tick ariza.
static void test_tof_src1_invalid_still_noball_at_31st() {
    bb::Device d;
    uint32_t k = 0;
    cmd(d, "CAL,0,0,1.0,-278.0", "A,CAL");
    cmd(d, "SRC,1", "A,SRC");
    cmd(d, "RUN", "A,RUN");
    for (int i = 0; i < 20; ++i) step(d, k++, FU(68, i % 3 == 0, false));
    for (int n = 1; n <= 30; ++n) ASSERT_STATE(step(d, k++, FU(114, false, false)), "RUN");
    ASSERT_STATE(step(d, k++, FU(114, false, false)), "FAULT_NOBALL");
}

static void test_observer_unit_init_gate_rate_limit_and_wire_reacquire() {
    bb::Observer o;
    TEST_ASSERT_FALSE(o.initialized());
    TEST_ASSERT_EQUAL_UINT8(0, o.correct(false, false, 0.0f, true, -100.0f));  // ToF modunda tel yok sayilir
    TEST_ASSERT_EQUAL_UINT8(bb::kUsedTof, o.correct(false, true, -200.0f, false, 0.0f));
    ASSERT_FEQ(-200.0f, o.x());
    TEST_ASSERT_EQUAL_UINT8(bb::kUsedTof, o.correct(false, true, -100.0f, false, 0.0f));  // 100 mm > kapi: yeniden kur
    ASSERT_FEQ(-100.0f, o.x());
    bb::Observer f;
    TEST_ASSERT_EQUAL_UINT8(0, f.correct(true, false, 0.0f, true, -100.0f));  // tek ornek yetmez: 2 tutarli ornek
    TEST_ASSERT_EQUAL_UINT8(bb::kUsedWire, f.correct(true, false, 0.0f, true, -100.0f));
    for (int i = 0; i < 9; ++i) {
        TEST_ASSERT_EQUAL_UINT8(0, f.correct(true, false, 0.0f, true, -140.0f));  // yari temas sicramasi (asagi): red
        f.advance(0.0f, 3.0f);
    }
    TEST_ASSERT_FLOAT_WITHIN(1.0f, -100.0f, f.x());
    TEST_ASSERT_EQUAL_UINT8(bb::kUsedWire, f.correct(true, false, 0.0f, true, -140.0f));  // 10. red: eski -100 ornekleri hala en yuksek ikili
    ASSERT_FEQ(-100.0f, f.x());
    f.advance(0.0f, 3.0f);
    for (int i = 0; i < 9; ++i) {
        TEST_ASSERT_EQUAL_UINT8(0, f.correct(true, false, 0.0f, true, -140.0f));
        f.advance(0.0f, 3.0f);
    }
    TEST_ASSERT_EQUAL_UINT8(bb::kUsedWire, f.correct(true, false, 0.0f, true, -140.0f));  // eski ornekler dustu: kalici kayma
    ASSERT_FEQ(-140.0f, f.x());
}

static void test_observer_wire_consensus_ignores_scattered_samples() {
    bb::Observer o;
    const float scatter[] = {-240.0f, -35.0f, -180.0f, -90.0f, -120.0f, -200.0f};
    for (float y : scatter) TEST_ASSERT_EQUAL_UINT8(0, o.correct(true, false, 0.0f, true, y));
    TEST_ASSERT_FALSE(o.initialized());
    TEST_ASSERT_EQUAL_UINT8(0, o.correct(true, false, 0.0f, true, 2.0f));  // en yuksek ikili (2, -35): 25 mm'den yayik
    TEST_ASSERT_EQUAL_UINT8(bb::kUsedWire, o.correct(true, false, 0.0f, true, -3.0f));  // (2, -3): yayilim 5 mm
    ASSERT_FEQ(-3.0f, o.x());  // ikilinin alt medyani
    const float spikes[] = {-240.0f, -150.0f, -120.0f, -200.0f, -60.0f, -90.0f, -180.0f, -30.0f, -200.0f, -130.0f, -240.0f, -170.0f};
    for (float y : spikes) {
        o.correct(true, false, 0.0f, true, y);
        o.advance(0.0f, 3.0f);
    }
    TEST_ASSERT_FLOAT_WITHIN(1.0f, -3.0f, o.x());  // 12 red, tutarli ikili asagida: yeniden kurulmaz
    for (int i = 0; i < 40 && fabsf(o.x() + 60.0f) > 1e-3f; ++i) {  // tutarli -60: eski ornekler gecmisten dusene dek tahmin korunur
        o.correct(true, false, 0.0f, true, -60.0f);
        if (fabsf(o.x() + 60.0f) > 1e-3f) TEST_ASSERT_FLOAT_WITHIN(1.0f, -3.0f, o.x());
        o.advance(0.0f, 3.0f);
    }
    ASSERT_FEQ(-60.0f, o.x());
    // ustte tutarli ikili: kesin kanit, 10 red beklenmez (tezgah: x-sapka 0, bilye +195)
    bb::Observer u;
    for (int i = 0; i < 2; ++i) u.correct(true, false, 0.0f, true, 0.0f);
    TEST_ASSERT_EQUAL_UINT8(0, u.correct(true, false, 0.0f, true, 195.0f));
    TEST_ASSERT_EQUAL_UINT8(0, u.correct(true, false, 0.0f, true, -200.0f));
    TEST_ASSERT_EQUAL_UINT8(bb::kUsedWire, u.correct(true, false, 0.0f, true, 199.0f));
    ASSERT_FEQ(195.0f, u.x());  // en yuksek ikili (199, 195): alt medyan
}

static void test_cfg_reply_survives_worst_case_line_length() {
    bb::Device d;
    cmd(d, "TRIM,-99.123459", "A,TRIM");
    cmd(d, "SDIR,-1", "A,SDIR");
    cmd(d, "CAL,-0.012345679,-1234.5679,-1.2345679,-1234.5679", "A,CAL");
    cmd(d, "SRC,1", "A,SRC");
    g_sink.clear();
    send(d, "CFG");
    TEST_ASSERT_EQUAL_UINT32(2, g_sink.count);  // K,cfg dusmedi (sigmazsa emit sessizce atar)
    TEST_ASSERT_EQUAL_UINT8('K', g_sink.at(0)[0]);
}

static void test_cal_rejects_leave_settings_unchanged() {
    bb::Device d;
    cmd(d, "CAL,0.002,10,0,0", "A,CAL");
    cmd(d, "CAL,5,10,0,0", "E,range");
    cmd(d, "CAL,0.002,10,0,1", "E,range");
    cmd(d, "CAL,0,0,0,0", "E,range");  // v2.1: dort sifir
    cmd(d, "CAL,0,5,1,0", "E,range");
    g_sink.clear();
    send(d, "CFG");
    TEST_ASSERT_EQUAL_STRING("K,cfg,0.0,1,1,0.002,10.0,0.0,0.0,0,0", g_sink.at(0));
}

// ------------------------------------------------------------------ Parite (Python FakeESP32)

static const char* fieldAt(const char* s, int i) {
    for (; i > 0 && s; --i) {
        s = strchr(s, ',');
        if (s) ++s;
    }
    return s;
}
static bool fieldEq(const char* a, const char* b, int i) {
    const char* fa = fieldAt(a, i);
    const char* fb = fieldAt(b, i);
    if (!fa || !fb) return false;
    while (*fa && *fa != ',' && *fa == *fb) ++fa, ++fb;
    return (*fa == '\0' || *fa == ',') && (*fb == '\0' || *fb == ',');
}

static void compareLine(const DevScenario& sc, size_t i, const char* want, const char* got) {
    char ctx[220];
    snprintf(ctx, sizeof ctx, "%s #%u beklenen '%.70s' alinan '%.70s'", sc.name, (unsigned)i, want, got);
    if (want[0] == 'T' && want[1] == ',') {
        TEST_ASSERT_TRUE_MESSAGE(got[0] == 'T' && got[1] == ',', ctx);
        TEST_ASSERT_TRUE_MESSAGE(fieldEq(want, got, 1), ctx);  // t_ms birebir
        TEST_ASSERT_TRUE_MESSAGE(fieldEq(want, got, 5), ctx);  // durum birebir
        TEST_ASSERT_TRUE_MESSAGE(fieldAt(got, 5) != nullptr && strchr(fieldAt(got, 5), ',') == nullptr, ctx);
        for (int f = 2; f <= 4; ++f) {  // ref, pos, u: toleransla
            char* ew;
            char* eg;
            const double w = strtod(fieldAt(want, f), &ew);
            const double g = strtod(fieldAt(got, f), &eg);
            TEST_ASSERT_TRUE_MESSAGE(*ew == ',' && *eg == ',', ctx);
            const double tol = fmax(1e-4, 1e-3 * fabs(w));
            TEST_ASSERT_TRUE_MESSAGE(fabs(w - g) <= tol, ctx);
        }
    } else {
        TEST_ASSERT_EQUAL_STRING_MESSAGE(want, got, ctx);  // A, E, R birebir
    }
}

static void runScenario(const DevScenario& sc) {
    LegacyDevice d;
    g_sink.clear();
    size_t ci = 0;
    for (size_t k = 0; k < sc.n_ticks; ++k) {
        while (ci < sc.n_cmds && sc.cmds[ci].tick == k) {  // komutlar o tick'in basinda (fake gibi)
            sendN(d, sc.cmds[ci].bytes, sc.cmds[ci].len);
            ++ci;
        }
        const DevMeas& v = sc.meas[k];
        bb::Measurement m;
        m.pos_mm = v.pos, m.valid = v.valid != 0, m.adc = v.adc, m.pos_is_mm = true;
        const size_t before = g_sink.count;
        const float u = d.tick(sc.first_tick + static_cast<uint32_t>(k), m, g_sink);
        TEST_ASSERT_EQUAL_UINT32_MESSAGE(before + 1, g_sink.count, sc.name);
        if (g_sink.last()[0] == 'T') {  // donus degeri = telemetrideki komut (servo buna surulur)
            const char* uf = fieldAt(g_sink.last(), 4);
            TEST_ASSERT_TRUE_MESSAGE(strtof(uf, nullptr) == u, g_sink.last());
        }
    }
    TEST_ASSERT_EQUAL_UINT32_MESSAGE(sc.n_cmds, ci, sc.name);
    TEST_ASSERT_EQUAL_UINT32_MESSAGE(sc.n_exp, g_sink.count, sc.name);
    for (size_t i = 0; i < sc.n_exp; ++i) compareLine(sc, i, sc.exp[i], g_sink.at(i));
}

#define PARITY_TEST(idx, nm)                                                        \
    static void test_parity_##nm() {                                                \
        TEST_ASSERT_EQUAL_STRING(#nm, kScenarios[idx].name);                        \
        runScenario(kScenarios[idx]);                                               \
    }
PARITY_TEST(0, session)
PARITY_TEST(1, end_hyst)
PARITY_TEST(2, end_open_neg)
PARITY_TEST(3, noball)
PARITY_TEST(4, priority)
PARITY_TEST(5, bad_lines)
PARITY_TEST(6, signals)
PARITY_TEST(7, gain_ki)
PARITY_TEST(8, tms_wrap)

// ------------------------------------------------------------------ Parite v2 (vectors_device_v2.h, tools/gen_device_vectors.py)
// Ham olcum (adc, ToF) fake'in gordugu ile verilir; Device kalibrasyonla konuma cevirir. K,stat/K,cfg dahil.
// T: t_ms/durum birebir, ref/pos/u float32-cift duyarlik toleransli. K,stat birebir. K,cfg sayisal (float32 katsayilar).

static bool numClose(const char* want, const char* got, double abs_tol, double rel_tol) {
    char* ew;
    char* eg;
    const double w = strtod(want, &ew);
    const double g = strtod(got, &eg);
    if ((*ew != ',' && *ew != '\0') || (*eg != ',' && *eg != '\0')) return false;
    return fabs(w - g) <= abs_tol + rel_tol * fabs(w);
}

static void compareLineV2(const DevScenarioV2& sc, size_t i, const char* want, const char* got) {
    char ctx[260];
    snprintf(ctx, sizeof ctx, "%s #%u beklenen '%.80s' alinan '%.80s'", sc.name, (unsigned)i, want, got);
    if (want[0] == 'T' && want[1] == ',') {
        TEST_ASSERT_TRUE_MESSAGE(got[0] == 'T' && got[1] == ',', ctx);
        TEST_ASSERT_TRUE_MESSAGE(fieldEq(want, got, 1), ctx);
        TEST_ASSERT_TRUE_MESSAGE(fieldEq(want, got, 5), ctx);
        TEST_ASSERT_TRUE_MESSAGE(numClose(fieldAt(want, 2), fieldAt(got, 2), 1e-4, 1e-3), ctx);   // ref
        TEST_ASSERT_TRUE_MESSAGE(numClose(fieldAt(want, 3), fieldAt(got, 3), 5e-3, 1e-3), ctx);   // pos
        TEST_ASSERT_TRUE_MESSAGE(numClose(fieldAt(want, 4), fieldAt(got, 4), 5e-2, 1e-3), ctx);   // u
    } else if (want[0] == 'F' && want[1] == ',') {
        TEST_ASSERT_TRUE_MESSAGE(got[0] == 'F' && got[1] == ',', ctx);
        for (int f : {1, 2, 3, 7}) TEST_ASSERT_TRUE_MESSAGE(fieldEq(want, got, f), ctx);
        TEST_ASSERT_TRUE_MESSAGE(numClose(fieldAt(want, 4), fieldAt(got, 4), 5e-2, 1e-3), ctx);   // x^
        TEST_ASSERT_TRUE_MESSAGE(numClose(fieldAt(want, 5), fieldAt(got, 5), 5e-1, 1e-3), ctx);   // v^
        TEST_ASSERT_TRUE_MESSAGE(numClose(fieldAt(want, 6), fieldAt(got, 6), 5e-2, 1e-3), ctx);   // u
    } else if (strncmp(want, "K,cfg,", 6) == 0) {
        TEST_ASSERT_TRUE_MESSAGE(strncmp(got, "K,cfg,", 6) == 0, ctx);
        for (int f = 2; f <= 10; ++f)
            TEST_ASSERT_TRUE_MESSAGE(numClose(fieldAt(want, f), fieldAt(got, f), 1e-6, 1e-5), ctx);
    } else {
        TEST_ASSERT_EQUAL_STRING_MESSAGE(want, got, ctx);  // A, E, R, K,stat birebir
    }
}

static void runScenarioV2(const DevScenarioV2& sc) {
    MemStore store;
    if (sc.has_cal) {
        store.data.cal_ok = true;
        store.data.tel_k = static_cast<float>(sc.tel_k), store.data.tel_b = static_cast<float>(sc.tel_b);
        store.data.tof_k = static_cast<float>(sc.tof_k), store.data.tof_b = static_cast<float>(sc.tof_b);
        store.has = true;
    }
    bb::Device d(500.0f, &store);
    g_sink.clear();
    g_sink.keep_k = true;
    size_t ci = 0;
    for (size_t k = 0; k < sc.n_ticks; ++k) {
        while (ci < sc.n_cmds && sc.cmds[ci].tick == k) {
            sendN(d, sc.cmds[ci].bytes, sc.cmds[ci].len);
            ++ci;
        }
        const DevMeasV2& v = sc.meas[k];
        bb::Measurement m;
        m.valid = v.valid != 0, m.adc = v.adc, m.tof_valid = v.tof_valid != 0, m.tof_mm = v.tof_mm, m.tof_new = v.tof_new != 0;
        m.ads_ok = sc.ads_ok != 0, m.tof_ok = sc.tof_ok != 0;
        d.tick(sc.first_tick + static_cast<uint32_t>(k), m, g_sink);
    }
    TEST_ASSERT_EQUAL_UINT32_MESSAGE(sc.n_cmds, ci, sc.name);
    TEST_ASSERT_EQUAL_UINT32_MESSAGE(sc.n_exp, g_sink.count, sc.name);
    for (size_t i = 0; i < sc.n_exp; ++i) compareLineV2(sc, i, sc.exp[i], g_sink.at(i));
}

#define PARITY_V2_TEST(idx, nm)                                            \
    static void test_parity_v2_##nm() {                                    \
        TEST_ASSERT_EQUAL_STRING(#nm, kScenariosV2[idx].name);             \
        runScenarioV2(kScenariosV2[idx]);                                  \
    }
PARITY_V2_TEST(0, session)
PARITY_V2_TEST(1, setup)
PARITY_V2_TEST(2, bridge)
PARITY_V2_TEST(3, noball)
PARITY_V2_TEST(4, end_hyst)
PARITY_V2_TEST(5, tms_wrap)
PARITY_V2_TEST(6, tofmode)
PARITY_V2_TEST(7, tofsrc_ads)
PARITY_V2_TEST(8, fusion)
PARITY_V2_TEST(9, slew_ulim)
PARITY_V2_TEST(10, fusion_bridge100)
PARITY_V2_TEST(11, wake_fast)
PARITY_V2_TEST(12, src1_bridge30)
PARITY_V2_TEST(13, wire_gate)
PARITY_V2_TEST(14, wire_gate_inv)

static void test_parity_v2_table_complete() {
    TEST_ASSERT_EQUAL_UINT32(15, sizeof kScenariosV2 / sizeof kScenariosV2[0]);
}

static void test_parity_table_complete() {
    TEST_ASSERT_EQUAL_UINT32(9, sizeof kScenarios / sizeof kScenarios[0]);
}

int main() {
    UNITY_BEGIN();
    RUN_TEST(test_saturate_passthrough);
    RUN_TEST(test_saturate_overflow);
    RUN_TEST(test_saturate_underflow_stays_nonzero);
    RUN_TEST(test_saturate_nan_propagates_and_results_are_finite);
    RUN_TEST(test_reader_simple_lines);
    RUN_TEST(test_reader_empty_lines);
    RUN_TEST(test_reader_crlf_strips_one_cr);
    RUN_TEST(test_reader_length_limit_200);
    RUN_TEST(test_reader_recovers_after_overflow);
    RUN_TEST(test_reader_bad_reported_once_at_newline);
    RUN_TEST(test_reader_nul_is_bad);
    RUN_TEST(test_reader_non_ascii_is_bad);
    RUN_TEST(test_boot_defaults);
    RUN_TEST(test_ping_unknown_empty_and_bad_line);
    RUN_TEST(test_crlf_command_is_accepted);
    RUN_TEST(test_gain_overflow_accepted_and_saturated);
    RUN_TEST(test_tiny_ki_keeps_integrator);
    RUN_TEST(test_ref_extremes_clamp_like_fake);
    RUN_TEST(test_sig_extreme_params_accepted_like_fake);
    RUN_TEST(test_apply_reject_gives_bad_args_and_changes_nothing);
    RUN_TEST(test_rejected_commands_change_nothing);
    RUN_TEST(test_ang_open_and_range);
    RUN_TEST(test_stop_keeps_static_ref_and_gains_and_cancels_signal);
    RUN_TEST(test_ref_cancels_signal);
    RUN_TEST(test_sig_starts_at_processing_tick);
    RUN_TEST(test_signal_time_uses_integer_tick_difference);
    RUN_TEST(test_signal_time_survives_tick_index_wrap);
    RUN_TEST(test_t_ms_is_uint32_modular_integer);
    RUN_TEST(test_run_while_running_keeps_integrator);
    RUN_TEST(test_run_from_open_resets_pid);
    RUN_TEST(test_run_from_idle_and_stop_reset_pid);
    RUN_TEST(test_gain_ki_zero_clears_integrator_ki_positive_keeps);
    RUN_TEST(test_faults_only_for_run_or_open);
    RUN_TEST(test_fault_end_threshold_and_hysteresis_and_hold);
    RUN_TEST(test_fault_hold_restarts_when_condition_returns);
    RUN_TEST(test_noball_fault_hold_keeps_last_pos_and_resets_pid);
    RUN_TEST(test_noball_has_priority_and_end_latch_survives_absence);
    RUN_TEST(test_open_mode_fault_returns_to_open);
    RUN_TEST(test_non_finite_measurement_is_no_ball);
    RUN_TEST(test_raw_mode_lines_and_range);
    RUN_TEST(test_raw_changes_only_line_type);
    RUN_TEST(test_byte_stream_bad_lines);
    RUN_TEST(test_byte_stream_length_limit);
    RUN_TEST(test_invalid_enum_values_are_rejected);
    RUN_TEST(test_run_without_cal_is_no_cal_and_changes_nothing);
    RUN_TEST(test_setup_mode_no_faults_at_buffers);
    RUN_TEST(test_setup_exit_paths_and_ranges);
    RUN_TEST(test_setup_clears_active_fault);
    RUN_TEST(test_busy_in_run_and_open_allowed_in_idle_setup);
    RUN_TEST(test_cfg_reply_order_and_values);
    RUN_TEST(test_save_then_reboot_restores_settings);
    RUN_TEST(test_boot_with_empty_or_corrupt_store_uses_defaults_and_no_cal);
    RUN_TEST(test_save_failures_report_store);
    RUN_TEST(test_cal_converts_adc_to_position);
    RUN_TEST(test_stat_period_order_and_fields);
    RUN_TEST(test_mismatch_and_tof_without_cal);
    RUN_TEST(test_drops_count_valid_to_invalid_events);
    RUN_TEST(test_bridge_predicts_predict_ticks_then_noball);
    RUN_TEST(test_bridge_predict_ticks_constants);
    RUN_TEST(test_wire_range_gate_boundary_is_contact_beyond_is_drop);
    RUN_TEST(test_wire_range_gate_counts_drop_and_is_inactive_without_cal);
    RUN_TEST(test_bridge_extends_to_30_ticks_with_calibrated_tof);
    RUN_TEST(test_bridge_not_used_with_uncalibrated_or_out_of_range_tof);
    RUN_TEST(test_bridge_recovers_when_contact_returns);
    RUN_TEST(test_fusion_wire_only_spike_near_end_does_not_trip_fault_end);
    RUN_TEST(test_fusion_holds_level_until_observer_initialized);
    RUN_TEST(test_friction_comp_zero_input_gives_zero);
    RUN_TEST(test_friction_comp_adds_soft_coulomb_term_and_observer_sees_linear_u);
    RUN_TEST(test_friction_comp_clamps_to_ulim);
    RUN_TEST(test_friction_comp_off_for_src0);
    RUN_TEST(test_friction_comp_off_in_fault_end_recovery);
    RUN_TEST(test_fusion_contact_wake_dither_after_20_dry_ticks_when_ball_is_slow);
    RUN_TEST(test_fusion_wake_dither_is_off_while_ball_moves_fast);
    RUN_TEST(test_fusion_wake_dither_on_when_observer_not_initialized);
    RUN_TEST(test_fusion_wire_gate_is_asymmetric_up_50_down_8);
    RUN_TEST(test_fusion_wire_gate_follows_adc_direction_when_tel_k_negative);
    RUN_TEST(test_observer_wire_gate_boundaries_are_inclusive);
    RUN_TEST(test_observer_wire_inv_gate_runs_in_adc_direction);
    RUN_TEST(test_observer_ten_down_rejects_reacquire_both_directions);
    RUN_TEST(test_observer_wire_inv_consensus_picks_adc_high_pair);
    RUN_TEST(test_fusion_wire_dropout_bridges_100_ticks_then_noball_at_101st);
    RUN_TEST(test_run_output_low_pass_softens_sharp_reversals);
    RUN_TEST(test_fault_end_recovery_tilts_toward_center_within_ulim);
    RUN_TEST(test_no_bridge_in_idle_and_setup);
    RUN_TEST(test_servo_target_uses_dir_trim_and_clamp);
    RUN_TEST(test_cal_rejects_leave_settings_unchanged);
    RUN_TEST(test_src_command_replies_range_busy_and_cfg);
    RUN_TEST(test_src_persists_via_save_and_reboot_and_unsaved_is_lost);
    RUN_TEST(test_run_gate_and_cal_ok_follow_active_source);
    RUN_TEST(test_tof_zone_position_comes_from_tof_not_wire);
    RUN_TEST(test_tof_zone_predicts_30_invalid_ticks_then_noball_on_31st);
    RUN_TEST(test_tof_zone_recovers_after_hold_when_readings_return);
    RUN_TEST(test_tof_zone_wall_or_far_reading_is_invalid_no_ball_after_30);
    RUN_TEST(test_tof_zone_window_edge_is_100_mm);
    RUN_TEST(test_tof_zone_ref_is_clipped_for_src1_only);
    RUN_TEST(test_tof_mode_disables_mismatch_and_wire_drops_do_not_count_without_ads);
    RUN_TEST(test_fusion_uses_wire_each_tick_and_tof_window_and_logs_f_lines);
    RUN_TEST(test_tol_command_sets_band_in_every_mode_and_rejects_bad);
    RUN_TEST(test_tol_band_silences_servo_inside_and_default_is_15);
    RUN_TEST(test_slew_ulim_accept_in_every_mode_and_reject_bad);
    RUN_TEST(test_slew_applies_in_run_open_but_not_setup);
    RUN_TEST(test_ulim_clips_run_output_but_not_open_or_setup);
    RUN_TEST(test_fusion_src2_cfg_reports_2_and_wire_dropout_noball_after_100_ticks);
    RUN_TEST(test_tof_src1_invalid_still_noball_at_31st);
    RUN_TEST(test_observer_unit_init_gate_rate_limit_and_wire_reacquire);
    RUN_TEST(test_observer_wire_consensus_ignores_scattered_samples);
    RUN_TEST(test_cfg_reply_survives_worst_case_line_length);
    RUN_TEST(test_parity_table_complete);
    RUN_TEST(test_parity_v2_table_complete);
    RUN_TEST(test_parity_v2_session);
    RUN_TEST(test_parity_v2_setup);
    RUN_TEST(test_parity_v2_bridge);
    RUN_TEST(test_parity_v2_noball);
    RUN_TEST(test_parity_v2_end_hyst);
    RUN_TEST(test_parity_v2_tms_wrap);
    RUN_TEST(test_parity_v2_tofmode);
    RUN_TEST(test_parity_v2_tofsrc_ads);
    RUN_TEST(test_parity_v2_fusion);
    RUN_TEST(test_parity_v2_slew_ulim);
    RUN_TEST(test_parity_v2_fusion_bridge100);
    RUN_TEST(test_parity_v2_wake_fast);
    RUN_TEST(test_parity_v2_src1_bridge30);
    RUN_TEST(test_parity_v2_wire_gate);
    RUN_TEST(test_parity_v2_wire_gate_inv);
    RUN_TEST(test_parity_session);
    RUN_TEST(test_parity_end_hyst);
    RUN_TEST(test_parity_end_open_neg);
    RUN_TEST(test_parity_noball);
    RUN_TEST(test_parity_priority);
    RUN_TEST(test_parity_bad_lines);
    RUN_TEST(test_parity_signals);
    RUN_TEST(test_parity_gain_ki);
    RUN_TEST(test_parity_tms_wrap);
    return UNITY_END();
}
