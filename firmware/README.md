# Firmware (ESP32)

`src/Pid.h`, `Signals.h`, `Protocol.h`: donanimsiz, host'ta derlenen cekirdek (Python ikizleriyle ayni davranis).
`src/Device.h` (durum makinesi, ariza mantigi, komut uygulama, tick), `LineReader.h` (bayt akisindan satir),
`Saturate.h` (double->float doyurma) ve `Format.h` da donanimsizdir (Task 13a). Donanim kabugu Task 13b'dedir (asagida).

## Native testler (Unity)

Host derleyicisi olarak `zig c++` kullanilir (PlatformIO native platformu gcc/g++ ister, bu makinede yok).
Tek seferlik kurulum (yalniz gelistirme araci; pyproject.toml bagimliligi degildir):

```
.venv\Scripts\python -m pip install ziglang
```

Calistirma (PATH degisikligi gerekmez; `zig_cc.py` zig'i repodaki `.venv`'den bulur):

```
cd firmware
pio test -e native
```

Ilk derleme zig onbellegini doldurdugu icin ~45 sn surer, sonrakiler ~2 sn.
`test/test_core/vectors.h` Python kodundan uretilmis beklenen degerlerdir (elle degistirmeyin).
`test/test_device/vectors_device.h` da Python `FakeESP32` kosularindan uretilmis beklenen satirlardir (elle degistirmeyin):
her senaryoda komutlar, fake'in her tick'te gordugu olcum ve fake'in yazdigi tum satirlar vardir; `Device` ayni
komutlari ayni tick'lerde ayni olcumlerle alir (kapali cevrim C++'ta kurulmaz). Uretici betik commit edilmez.

## Donanim kabugu (Task 13b: ham okuma, servo 0 derece)

`include/config.h` pin haritasi (tek kaynak: `docs/mekanik/kablolama.md`), zamanlama, servo ve ADS1115 sabitleri.
`src/main.cpp` yalnizca donanima baglar (Wire/ADS1115 kutuphanesiz, LEDC servo, Serial, `Device`); mantik
`AdsRaw.h` (yapilandirma sozcugu, +32768 ofset, temas kaybi), `UpperFilter.h` (50 Hz centik: 10 ornek = 20 ms, 10 ms aralikli cift ortalamalari, ikinci en buyuk cift), `ServoMap.h`
(aci -> us -> duty, hiz siniri) icindedir ve `pio test -e native` ile test edilir (`test/test_hw`).

```
cd firmware
pio run -e esp32dev          # derleme (kutuphane/ag gerekmez; toolchain ~/.platformio altinda kurulu)
pio run -e esp32dev -t upload
```

Bu surumde servo yalniz 0 derece ve `ANG` (OPEN) ile surulur; `RUN`/`SIG`/`REF` servoyu surmez (kalibrasyon yok,
Task 13c). `T` satirindaki `pos_mm` sabit 0'dir; anlamli akis `RAW,1` ile `R,<t_ms>,<adc>` satirlaridir.
Zamanlama olcumu icin `-DBB_DEBUG_TIMING=1` (protokol disi `# dbg` satiri yazar, uretimde kapali tutun).
