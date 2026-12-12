// Bagimsiz servo tezgah testi (firmware/ ile ilgisi yok; protokol gerektirmez, bilye/ADS gerekmez).
// ESP32 38-pin + MG996R, sinyal GPIO18 (docs/mekanik/kablolama.md), 5 V ayri adaptor, ortak toprak.
// Seri monitor 115200, satir sonu: Newline.
//   <sayi>  -30..30  servo acisi (derece), 0 = orta (1500 us)
//   s       -30 -> +30 -> -30 yavas supurme (2 tur), bitince 0
//   c       0 derece, +15, 0, -15, 0 (k_s / kiris acisi olcumu icin dur-bekle, her adim 3 s)
// Olcek: 11.11 us/derece (MG996R tipik; ters yonse DIR = -1 yap, olcegi olcup duzelt).
// Kiris acisini telefon egimolcerle ya da kumpasla uc yuksekligi (h) olcerek bul: theta = asin(h / 250).

#include <Arduino.h>

static const int PIN = 18;
static const int DIR = 1;                 // yon ters cikarsa -1
static const float US_PER_DEG = 11.11f;
static const float US_MID = 1500.0f;
static const float LIM = 30.0f;           // yazilim siniri (derece)

#if defined(ESP_ARDUINO_VERSION_MAJOR) && ESP_ARDUINO_VERSION_MAJOR >= 3
  static void pwmBegin() { ledcAttach(PIN, 50, 14); }
  static void pwmWrite(uint32_t duty) { ledcWrite(PIN, duty); }
#else
  static void pwmBegin() { ledcSetup(0, 50, 14); ledcAttachPin(PIN, 0); }
  static void pwmWrite(uint32_t duty) { ledcWrite(0, duty); }
#endif

static float cur = 0.0f;

static void goDeg(float deg) {
  deg = constrain(deg, -LIM, LIM);
  cur = deg;
  float us = US_MID + DIR * deg * US_PER_DEG;
  pwmWrite((uint32_t)(us / 20000.0f * 16383.0f + 0.5f));
}

static void ramp(float to, float degPerSec) {
  float step = 0.5f;
  while (fabsf(cur - to) > 0.01f) {
    cur += (to > cur ? 1 : -1) * min(step, fabsf(to - cur));
    goDeg(cur);
    delay((uint32_t)(step / degPerSec * 1000.0f));
  }
}

void setup() {
  Serial.begin(115200);
  pwmBegin();
  goDeg(0);
  Serial.println("servo_test hazir: sayi (-30..30), s = supurme, c = adimli olcum");
}

void loop() {
  if (!Serial.available()) return;
  String l = Serial.readStringUntil('\n');
  l.trim();
  if (l == "s") {
    for (int i = 0; i < 2; i++) { ramp(-LIM, 10); ramp(LIM, 10); }
    ramp(0, 10);
    Serial.println("supurme bitti");
  } else if (l == "c") {
    const float a[] = {0, 15, 0, -15, 0};
    for (float x : a) { ramp(x, 10); Serial.printf("phi = %+.0f derece (3 s bekle, olc)\n", x); delay(3000); }
  } else if (l.length()) {
    goDeg(l.toFloat());
    Serial.printf("phi = %+.1f derece (%.0f us)\n", cur, US_MID + DIR * cur * US_PER_DEG);
  }
}
