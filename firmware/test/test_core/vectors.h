// OTOMATIK URETILDI (gecici betik, Python kodundan): elle degistirmeyin.
// NOT (2026-12-03, kullanici onayi): ANG sinir testleri +-10 -> +-20 icin elle tasindi (ANG,20.0001 / -20.5 / 25); beklenen E,range ayni.
// Beklenen degerler ballbeam/controller.py, signals.py ve fake_esp32.py ciktisidir.
#pragma once
#include <stddef.h>

struct PidCase { const char* name; float kp, ki, kd; size_t n; const float* ref; const float* y; const float* u; };
static const float pid_A_step_response_ref[] = { 20.0f, 20.0f, 20.0f, 20.0f, 20.0f, 20.0f, 20.0f, 20.0f, 20.0f, 20.0f, 10.0f, 10.0f, 10.0f, 10.0f, 10.0f, 10.0f, 10.0f, 10.0f, 10.0f, 10.0f };
static const float pid_A_step_response_y[] = { 0.0f, 0.5f, 1.4f, 2.8f, 4.5f, 6.4f, 8.3f, 10.1f, 11.8f, 13.3f, 14.6f, 15.7f, 16.6f, 17.3f, 17.9f, 18.4f, 18.8f, 19.1f, 19.4f, 19.6f };
static const float pid_A_step_response_u[] = { 10.0f, 7.25f, 2.7166666666666677f, -3.8861111111111093f, -11.155092592592588f, -18.45424382716049f, -24.695203189300408f, -29.50433599108366f, -30.0f, -30.0f, -30.0f, -30.0f, -30.0f, -30.0f, -30.0f, -30.0f, -29.896853842642734f, -27.297378202202292f, -25.156148501835236f, -22.846790418195987f };
static const float pid_B_noisy_ref[] = { 15.0f, 15.0f, 15.0f, 15.0f, 15.0f, 15.0f, 15.0f, 15.0f, 15.0f, 15.0f, 15.0f, 15.0f, 15.0f, 15.0f, 15.0f, 15.0f, 15.0f, 15.0f, 15.0f, 15.0f, 15.0f, 15.0f, 15.0f, 15.0f, 15.0f, 15.0f, 15.0f, 15.0f, 15.0f, 15.0f, 15.0f, 15.0f, 15.0f, 15.0f, 15.0f, 15.0f, 15.0f, 15.0f, 15.0f, 15.0f };
static const float pid_B_noisy_y[] = { 12.0f, 12.119f, 11.89f, 11.644f, 11.818f, 11.603f, 12.024f, 12.536f, 11.803f, 11.752f, 12.196f, 12.143f, 12.042f, 11.628f, 11.988f, 12.278f, 11.462f, 11.817f, 11.24f, 11.484f, 11.263f, 11.906f, 11.493f, 12.109f, 12.063f, 11.925f, 10.993f, 11.785f, 11.981f, 12.045f, 11.388f, 11.809f, 11.609f, 11.676f, 12.424f, 11.677f, 11.987f, 12.354f, 11.767f, 11.955f };
static const float pid_B_noisy_u[] = { 1.5f, 0.845500000000019f, 2.2041666666666693f, 3.4489722222222268f, 2.196810185185174f, 3.278341820987671f, 0.6995348508230714f, -1.9850542909807762f, 2.582621424182653f, 2.699101186818905f, 0.07791765568240816f, 0.5900980464019661f, 1.2853317053349942f, 3.5946097544458446f, 1.2965081287048825f, -0.2635765594126207f, 4.495186200489487f, 2.088321833741219f, 5.179018194784349f, 3.287181828986985f, 4.247818190822488f, 0.31476515901870084f, 2.791637632515603f, -0.7693853062369689f, -0.1472377551975219f, 0.8810518706687755f, 6.116459892223973f, 1.0749665768533117f, 0.08572214737777006f, -0.02898154385189411f, 3.8355987134567817f, 1.1818322612139616f, 2.3507768843449997f, 1.8730640702874988f, -2.276113274760405f, 2.4264056043663196f, 0.5939213369718859f, -1.2724822191900458f, 2.3885981506749427f, 1.2259151255624579f };
static const float pid_C_windup_ki_ref[] = { 50.0f, 50.0f, 50.0f, 50.0f, 50.0f, 50.0f, 50.0f, 50.0f, 50.0f, 50.0f, 50.0f, 50.0f, 50.0f, 50.0f, 50.0f, 50.0f, 50.0f, 50.0f, 50.0f, 50.0f, 50.0f, 50.0f, 50.0f, 50.0f, 50.0f, 50.0f, 50.0f, 50.0f, 50.0f, 50.0f, 50.0f, 50.0f, 50.0f, 50.0f, 50.0f, 50.0f, 50.0f, 50.0f, 50.0f, 50.0f, 50.0f, 50.0f, 50.0f, 50.0f, 50.0f, 50.0f, 50.0f, 50.0f, 50.0f, 50.0f, 50.0f, 50.0f, 50.0f, 50.0f, 50.0f, 50.0f, 50.0f, 50.0f, 50.0f, 50.0f, -10.0f, -10.0f, -10.0f, -10.0f, -10.0f, -10.0f, -10.0f, -10.0f, -10.0f, -10.0f, -10.0f, -10.0f, -10.0f, -10.0f, -10.0f, -10.0f, -10.0f, -10.0f, -10.0f, -10.0f };
static const float pid_C_windup_ki_y[] = { 0.0f, 0.1f, 0.2f, 0.3f, 0.4f, 0.5f, 0.6f, 0.7f, 0.8f, 0.9f, 1.0f, 1.1f, 1.2f, 1.3f, 1.4f, 1.5f, 1.6f, 1.7f, 1.8f, 1.9f, 2.0f, 2.1f, 2.2f, 2.3f, 2.4f, 2.5f, 2.6f, 2.7f, 2.8f, 2.9f, 3.0f, 3.1f, 3.2f, 3.3f, 3.4f, 3.5f, 3.6f, 3.7f, 3.8f, 3.9f, 4.0f, 4.1f, 4.2f, 4.3f, 4.4f, 4.5f, 4.6f, 4.7f, 4.8f, 4.9f, 5.0f, 5.1f, 5.2f, 5.3f, 5.4f, 5.5f, 5.6f, 5.7f, 5.8f, 5.9f, 6.0f, 6.1f, 6.2f, 6.3f, 6.4f, 6.5f, 6.6f, 6.7f, 6.8f, 6.9f, 7.0f, 7.1f, 7.2f, 7.3f, 7.4f, 7.5f, 7.6f, 7.7f, 7.8f, 7.9f };
static const float pid_C_windup_ki_u[] = { 30.0f, 30.0f, 30.0f, 30.0f, 30.0f, 30.0f, 30.0f, 30.0f, 30.0f, 30.0f, 30.0f, 30.0f, 30.0f, 30.0f, 30.0f, 30.0f, 30.0f, 30.0f, 30.0f, 30.0f, 30.0f, 30.0f, 30.0f, 30.0f, 30.0f, 30.0f, 30.0f, 30.0f, 30.0f, 30.0f, 30.0f, 30.0f, 30.0f, 30.0f, 30.0f, 30.0f, 30.0f, 30.0f, 30.0f, 30.0f, 30.0f, 30.0f, 30.0f, 30.0f, 30.0f, 30.0f, 30.0f, 30.0f, 30.0f, 30.0f, 30.0f, 30.0f, 30.0f, 30.0f, 30.0f, 30.0f, 30.0f, 30.0f, 30.0f, 30.0f, -21.31991126494117f, -21.741926054117677f, -22.165938378431377f, -22.59194864869282f, -23.019957207244023f, -23.449964339370023f, -23.881970282808343f, -24.315975235673612f, -24.751979363061338f, -25.189982802551135f, -25.629985668792603f, -26.07198805732718f, -26.51599004777263f, -26.961991706477225f, -27.409993088731f, -27.85999424060915f, -28.311995200507624f, -28.765996000423044f, -29.2219966670192f, -29.679997222516008f };
static const float pid_D_large_y_ref[] = { 50.0f, 50.0f, 50.0f, 50.0f, 50.0f, 50.0f, 50.0f, 50.0f, 50.0f, 50.0f, 50.0f, 50.0f, 50.0f, 50.0f, 50.0f, 50.0f, 50.0f, 50.0f, 50.0f, 50.0f, 50.0f, 50.0f, 50.0f, 50.0f, 50.0f, 50.0f, 50.0f, 50.0f, 50.0f, 50.0f };
static const float pid_D_large_y_y[] = { 80.0f, 82.96f, 85.65f, 87.83f, 89.32f, 89.97f, 89.74f, 88.63f, 86.75f, 84.27f, 81.41f, 78.42f, 75.57f, 73.12f, 71.28f, 70.22f, 70.04f, 70.74f, 72.27f, 74.49f, 77.21f, 80.17f, 83.12f, 85.78f, 87.94f, 89.38f, 89.99f, 89.7f, 88.55f, 86.63f };
static const float pid_D_large_y_u[] = { -15.0f, -30.0f, -30.0f, -30.0f, -30.0f, -30.0f, -30.0f, -30.0f, -22.040213120141857f, -7.789344266784788f, 6.383046444345936f, 19.14670537028818f, 29.26225447524027f, 30.0f, 30.0f, 30.0f, 29.05209417208747f, 18.69007847673948f, 5.431732063949703f, -9.539389946708859f, -24.95032495559071f, -30.0f, -30.0f, -30.0f, -30.0f, -30.0f, -30.0f, -30.0f, -30.0f, -26.705339538312046f };
static const PidCase kPidCases[] = {
    { "A_step_response", 0.5f, 0.0f, 0.3f, 20, pid_A_step_response_ref, pid_A_step_response_y, pid_A_step_response_u },
    { "B_noisy", 0.5f, 0.0f, 0.3f, 40, pid_B_noisy_ref, pid_B_noisy_y, pid_B_noisy_u },
    { "C_windup_ki", 1.0f, 2.0f, 0.5f, 80, pid_C_windup_ki_ref, pid_C_windup_ki_y, pid_C_windup_ki_u },
    { "D_large_y", 0.5f, 0.0f, 0.3f, 30, pid_D_large_y_ref, pid_D_large_y_y, pid_D_large_y_u },
};

struct SigCase { const char* name; float amp, param, offset, limit; size_t n; const float* t; const float* v; };
static const float sig0_t[] = { 0.0f, 0.5f, 7.5f };
static const float sig0_v[] = { 45.0f, 45.0f, 45.0f };
static const float sig1_t[] = { 0.0f, 0.013f, 2.0f, 3.7f, 5.0f, 10.0f, 100.0f };
static const float sig1_v[] = { 0.0f, 0.13f, 20.0f, 37.0f, 50.0f, 50.0f, 50.0f };
static const float sig2_t[] = { 0.0f, 2.0f, 3.3f, 100.0f };
static const float sig2_v[] = { 5.0f, -15.0f, -28.0f, -45.0f };
static const float sig3_t[] = { 2.0f, 100.0f };
static const float sig3_v[] = { 20.0f, 50.0f };
static const float sig4_t[] = { 0.0f, 0.013f, 0.5f, 1.0f, 1.37f, 1.5f, 2.0f, 3.3f, 7.77f, 20.123f };
static const float sig4_v[] = { 10.0f, 11.2248805593553f, 40.0f, 10.000000000000004f, -17.532638770519437f, -20.0f, 10.0f, -14.270509831248404f, -9.83935595970959f, 21.306130312364978f };
static const float sig5_t[] = { 0.0f, 0.05f, 0.1f, 0.15f, 0.2f, 0.3f, 0.37f, 1.11f };
static const float sig5_v[] = { -5.0f, 16.213203435596427f, 25.0f, 16.213203435596427f, -4.9999999999999964f, -35.0f, -18.61971499218641f, -34.63065021785412f };
static const float sig6_t[] = { 0.0f, 0.1f, 0.25f, 0.4f, 0.5f, 0.6f, 0.75f, 1.1f, 3.3f };
static const float sig6_v[] = { 40.0f, 40.0f, -20.0f, -20.0f, 40.0f, 40.0f, -20.0f, 40.0f, -20.0f };
static const float sig7_t[] = { 0.0f, 0.75f };
static const float sig7_v[] = { 230.0f, -230.0f };
static const float sig8_t[] = { 0.25f, 0.75f, 0.1f };
static const float sig8_v[] = { 25.0f, -25.0f, 25.0f };
static const float sig9_t[] = { 0.0f };
static const float sig9_v[] = { -230.0f };
static const float sig10_t[] = { 5.0f };
static const float sig10_v[] = { 230.0f };
static const SigCase kSigCases[] = {
    { "step", 40.0f, 123.0f, 5.0f, 230.0f, 3, sig0_t, sig0_v },
    { "ramp", 50.0f, 10.0f, 0.0f, 230.0f, 7, sig1_t, sig1_v },
    { "ramp", 50.0f, -10.0f, 5.0f, 230.0f, 4, sig2_t, sig2_v },
    { "ramp", -50.0f, 10.0f, 0.0f, 230.0f, 2, sig3_t, sig3_v },
    { "sine", 30.0f, 0.5f, 10.0f, 230.0f, 10, sig4_t, sig4_v },
    { "sine", 30.0f, 2.5f, -5.0f, 230.0f, 8, sig5_t, sig5_v },
    { "square", 30.0f, 2.0f, 10.0f, 230.0f, 9, sig6_t, sig6_v },
    { "square", 1000.0f, 1.0f, 0.0f, 230.0f, 2, sig7_t, sig7_v },
    { "sine", 100.0f, 1.0f, 0.0f, 25.0f, 3, sig8_t, sig8_v },
    { "step", -1000.0f, 0.0f, 0.0f, 230.0f, 1, sig9_t, sig9_v },
    { "ramp", 1000.0f, 1000.0f, 0.0f, 230.0f, 1, sig10_t, sig10_v },
};

struct CmdCase { const char* line; const char* reply; };  // reply: 'A,X' ya da 'E,reason' (satir sonsuz)
static const CmdCase kCmdCases[] = {
    { "PING", "A,PING" },
    { "RUN", "A,RUN" },
    { "STOP", "A,STOP" },
    { "REF,10", "A,REF" },
    { "REF,-12.5", "A,REF" },
    { "REF,1e2", "A,REF" },
    { "REF,+.5", "A,REF" },
    { "REF,5.", "A,REF" },
    { "REF,1e39", "A,REF" },
    { "REF,1111111111111111111111111111111111111111111111111111111111111111111111111111111111111111111111111111111111111111111111111111111111111111111111111111111111111111111111111111111111111111111111111111", "A,REF" },
    { "GAIN,1,0,0.6", "A,GAIN" },
    { "GAIN,0.5,0.0,0.3", "A,GAIN" },
    { "GAIN,-0.0,0,0", "A,GAIN" },
    { "GAIN,1e39,0,0", "A,GAIN" },
    { "SIG,step,20.0,0.0,0.0", "A,SIG" },
    { "SIG,step,20,-5,0", "A,SIG" },
    { "SIG,ramp,50,10,0", "A,SIG" },
    { "SIG,ramp,50,-10,5", "A,SIG" },
    { "SIG,sine,30,0.5,10", "A,SIG" },
    { "SIG,square,30,2,10", "A,SIG" },
    { "ANG,10", "A,ANG" },
    { "ANG,-10", "A,ANG" },
    { "ANG,0", "A,ANG" },
    { "ANG,5.5", "A,ANG" },
    { "RAW,1", "A,RAW" },
    { "RAW,0", "A,RAW" },
    { "RAW,1.0", "A,RAW" },
    { "RAW,0.0", "A,RAW" },
    { "RAW,+1", "A,RAW" },
    { "RAW,1e0", "A,RAW" },
    { "RAW,-0", "A,RAW" },
    { "RUN\015", "A,RUN" },
    { "PING\015", "A,PING" },
    { "", "E,unknown" },
    { ",", "E,unknown" },
    { ",,,", "E,unknown" },
    { "ping", "E,unknown" },
    { "Run", "E,unknown" },
    { "FOO", "E,unknown" },
    { "RUNN", "E,unknown" },
    { " RUN", "E,unknown" },
    { "RUN ", "E,unknown" },
    { "R", "E,unknown" },
    { "REF,999999999999999999999999999999999999999999999999999999999999999999999999999999999999999999999999999999999999999999999999999999999999999999999999999999999999999999999999999999999999999999999999999999999999999999999999999999999999999999999999999999999999999999999999999999999999999999999999999999999999", "E,unknown" },
    { "REF,11111111111111111111111111111111111111111111111111111111111111111111111111111111111111111111111111111111111111111111111111111111111111111111111111111111111111111111111111111111111111111111111111111", "E,unknown" },
    { "xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx", "E,unknown" },
    { "PINGxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx", "E,unknown" },
    { "REF,5\303\251", "E,unknown" },
    { "\303\251", "E,unknown" },
    { "RUN\377", "E,unknown" },
    { "REF,\331\241\331\242", "E,unknown" },
    { "RUN\015\015", "E,unknown" },
    { "\015", "E,unknown" },
    { "REF", "E,bad_args" },
    { "REF,", "E,bad_args" },
    { "REF,,", "E,bad_args" },
    { "REF,1,2", "E,bad_args" },
    { "REF,abc", "E,bad_args" },
    { "REF,nan", "E,bad_args" },
    { "REF,inf", "E,bad_args" },
    { "REF,-inf", "E,bad_args" },
    { "REF,1e999", "E,bad_args" },
    { "REF,0x10", "E,bad_args" },
    { "REF,1_0", "E,bad_args" },
    { "REF, 1", "E,bad_args" },
    { "REF,1 ", "E,bad_args" },
    { "REF,1e", "E,bad_args" },
    { "REF,.", "E,bad_args" },
    { "REF,+", "E,bad_args" },
    { "REF,--1", "E,bad_args" },
    { "REF,1.2.3", "E,bad_args" },
    { "GAIN", "E,bad_args" },
    { "GAIN,1,2", "E,bad_args" },
    { "GAIN,1,2,3,4", "E,bad_args" },
    { "GAIN,nan,0,0", "E,bad_args" },
    { "GAIN,-1,0,0", "E,bad_args" },
    { "GAIN,1,-0.001,0", "E,bad_args" },
    { "GAIN,1,0,-1", "E,bad_args" },
    { "GAIN,inf,0,0", "E,bad_args" },
    { "GAIN,1,0,x", "E,bad_args" },
    { "GAIN,1,0,", "E,bad_args" },
    { "RUN,1", "E,bad_args" },
    { "RUN,", "E,bad_args" },
    { "STOP,1", "E,bad_args" },
    { "PING,x", "E,bad_args" },
    { "PING,", "E,bad_args" },
    { "SIG", "E,bad_args" },
    { "SIG,step", "E,bad_args" },
    { "SIG,step,1,2", "E,bad_args" },
    { "SIG,step,1,2,3,4", "E,bad_args" },
    { "SIG,saw,1,2,3", "E,bad_args" },
    { "SIG,,1,2,3", "E,bad_args" },
    { "SIG,STEP,1,2,3", "E,bad_args" },
    { "SIG,sine,10,0,0", "E,bad_args" },
    { "SIG,sine,10,-1,0", "E,bad_args" },
    { "SIG,square,10,0,0", "E,bad_args" },
    { "SIG,step,nan,0,0", "E,bad_args" },
    { "SIG,ramp,1,inf,0", "E,bad_args" },
    { "SIG,sine,10,1,x", "E,bad_args" },
    { "ANG", "E,bad_args" },
    { "ANG,abc", "E,bad_args" },
    { "ANG,nan", "E,bad_args" },
    { "ANG,1,2", "E,bad_args" },
    { "ANG,", "E,bad_args" },
    { "ANG,inf", "E,bad_args" },
    { "RAW", "E,bad_args" },
    { "RAW,x", "E,bad_args" },
    { "RAW,1,2", "E,bad_args" },
    { "RAW,nan", "E,bad_args" },
    { "RAW,", "E,bad_args" },
    { "ANG,20.0001", "E,range" },
    { "ANG,-20.5", "E,range" },
    { "ANG,25", "E,range" },
    { "ANG,1e5", "E,range" },
    { "RAW,2", "E,range" },
    { "RAW,-1", "E,range" },
    { "RAW,0.5", "E,range" },
    { "RAW,1.0001", "E,range" },
};

struct FloatCase { float v; const char* text; };
static const FloatCase kFloatCases[] = {
    { 50.0f, "50.0" },
    { 48.7f, "48.7" },
    { -3.2f, "-3.2" },
    { 0.0f, "0.0" },
    { -0.0f, "-0.0" },
    { 1e-07f, "1e-07" },
    { 1e+16f, "1e+16" },
    { 1000000000000000.0f, "1000000000000000.0" },
    { 123456.789f, "123456.79" },
    { 0.1f, "0.1" },
    { -29.999f, "-29.999" },
    { 1e-05f, "1e-05" },
    { 0.0001f, "0.0001" },
    { 0.0001234f, "0.0001234" },
    { 3.4028235e+38f, "3.4028235e+38" },
    { 1e+22f, "1e+22" },
    { 12345678.0f, "12345678.0" },
    { 16777216.0f, "16777216.0" },
    { 1.17549435e-38f, "1.1754944e-38" },
    { 0.3f, "0.3" },
    { 0.0025f, "0.0025" },
    { 99999.99f, "99999.99" },
    { 1e-10f, "1e-10" },
    { -1234.5678f, "-1234.5677" },
    { 1.0f, "1.0" },
    { -1.0f, "-1.0" },
    { 100.0f, "100.0" },
    { 29.97f, "29.97" },
    { 0.5f, "0.5" },
    { 0.0042f, "0.0042" },
    { 7000000000.0f, "7000000000.0" },
};

struct TeleCase { unsigned long t_ms; float ref, pos, u; int state; const char* line; };
static const TeleCase kTeleCases[] = {
    { 1200UL, 50.0f, 48.7f, -3.2f, 1, "T,1200,50.0,48.7,-3.2,RUN\n" },
    { 0UL, 0.0f, 0.0f, 0.0f, 0, "T,0,0.0,0.0,0.0,IDLE\n" },
    { 4294967295UL, -20.5f, 1e-07f, 29.97f, 3, "T,4294967295,-20.5,1e-07,29.97,FAULT_END\n" },
    { 10UL, 0.0f, 123456.789f, 0.0f, 4, "T,10,0.0,123456.79,0.0,FAULT_NOBALL\n" },
    { 7770UL, 15.0f, -0.0f, 5.5f, 2, "T,7770,15.0,-0.0,5.5,OPEN\n" },
};
