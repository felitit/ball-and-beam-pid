// Kayan UST ZARF suzgeci, 50 Hz centikli (heap yok, Wire/Arduino yok). Pencere N (cift) en son ham ADS ornegi;
// N = 10 ve 2 ms ornekleme ile 20 ms = tam bir 50 Hz sebeke periyodu.
//
// Neden ust zarf: bilye tel+cubuk uzerinde yuvarlanirken direncli/kopuk temas A0'i yalniz GND'ye dogru ceker (hatali
// ornek gercek degerin ALTINDA kalir). Yuksek temas direncinde (1 Mohm cekme) A0 ayrica 50 Hz sebeke gurultusu kapar.
//
// Algoritma:
//  1. N/2 ornek (10 ms = 50 Hz'in yarim periyodu) arayla ciftler (ham[i] + ham[i + N/2]) / 2, i = 0..N/2-1: sinus
//     bilesen yarim periyotta ters isaretlidir, ortalamada sifirlanir (centik). Dairesel tamponda slot i ile
//     (i + N/2) % N her zaman N/2 ornek arayla durur. Toplama int32'dedir.
//  2. Bir cift YALNIZ iki ornegi de I2C-gecerli ve !isNoBall ise gecerlidir: top-yok ornegi gecerli ornekle asla
//     ortalanmaz (ortalama sahte bir "temas" degeri uretirdi).
//  3. >= 2 gecerli cift varsa sonuc gecerli ciftlerin IKINCI EN BUYUGUdur (tek yukari sicramaya dayanir).
//  4. < 2 gecerli cift varsa EN YENI N/2 ornege (head_'den geriye) dusulur: bunlardan I2C-gecerli ve temasli olanlarin
//     ikinci en buyugu (en az 2 temasli ornek yeter). Aksi halde (temasli + no-ball) I2C-gecerli ornek sayisi
//     >= max(2, min_valid) ise sonuc no-ball'dur (isNoBall'a uyan ham deger). Aksi halde yok.
//
// Uc sonuc: deger (true, !isNoBall) / no-ball (true, isNoBall) / yok (false: eksik ornekler sifir sayilmaz, son deger
// tekrarlanmaz; eski olcumu "taze" gostermek tehlikelidir, I2C-eksik pencere no-ball'a CEVRILMEZ).
#pragma once

#include <stddef.h>
#include <stdint.h>

#include "AdsRaw.h"

namespace bb {

template <size_t N>
class UpperFilter {
    static_assert(N >= 4 && N % 2 == 0, "pencere cift olmali (N/2 aralikli ciftler), en az 4");
    static constexpr size_t kHalf = N / 2;

public:
    void push(int16_t v) { put(v, true); }
    void pushMissing() { put(0, false); }
    void reset() {
        head_ = 0;
        for (size_t i = 0; i < N; ++i) ok_[i] = false;
    }

    // true: *out = ust zarf (deger) ya da no-ball ham degeri (ads::isNoBall(*out)). false: olcum yok.
    // min_valid: yedek yolda no-ball icin gereken en az I2C-gecerli ornek sayisi (< 2 verilirse 2 alinir).
    bool getUpper(int16_t* out, size_t min_valid) const {
        int16_t pairs[kHalf];
        size_t np = 0;
        for (size_t i = 0; i < kHalf; ++i) {
            const size_t j = i + kHalf;
            if (!usable(i) || !usable(j)) continue;
            const int32_t avg = (static_cast<int32_t>(val_[i]) + static_cast<int32_t>(val_[j])) / 2;
            insertSorted(pairs, np++, static_cast<int16_t>(avg));
        }
        if (np >= 2) {
            *out = pairs[np - 2];
            return true;
        }
        return newestFallback(out, min_valid < 2 ? 2 : min_valid);
    }

private:
    bool usable(size_t slot) const { return ok_[slot] && !ads::isNoBall(val_[slot]); }

    static void insertSorted(int16_t* s, size_t n, int16_t v) {  // artan sirali yerinde ekleme
        size_t j = n;
        while (j > 0 && s[j - 1] > v) {
            s[j] = s[j - 1];
            --j;
        }
        s[j] = v;
    }

    bool newestFallback(int16_t* out, size_t need) const {
        int16_t contact[kHalf];
        size_t nc = 0;
        size_t n_noball = 0;
        int16_t noball = 0;
        for (size_t k = 0; k < kHalf; ++k) {
            const size_t slot = (head_ + N - 1 - k) % N;  // k = 0: en yeni
            if (!ok_[slot]) continue;
            if (ads::isNoBall(val_[slot])) {
                if (n_noball++ == 0 || val_[slot] > noball) noball = val_[slot];
            } else {
                insertSorted(contact, nc++, val_[slot]);
            }
        }
        if (nc >= 2) {
            *out = contact[nc - 2];
            return true;
        }
        if (nc + n_noball >= need) {  // 0-1 temasli: top yok sayilir (tek temasli ornek guvenilmez)
            *out = noball;
            return true;
        }
        return false;
    }

    void put(int16_t v, bool ok) {
        val_[head_] = v;
        ok_[head_] = ok;
        head_ = (head_ + 1) % N;
    }

    int16_t val_[N] = {};
    bool ok_[N] = {};  // ilk durum: hepsi eksik
    size_t head_ = 0;
};

}  // namespace bb
