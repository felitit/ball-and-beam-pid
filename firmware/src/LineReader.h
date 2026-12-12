// Bayt akisindan satir toplayici (heap/String yok). Protokol: docs/protocol.md "Fiziksel katman".
//
// feed() her bayt icin Pending doner; '\n' gelince satir tamamlanir:
//   Line: line() NUL'lu satiri verir (sondaki tek "\r" soyulmus, "\n" yok); sonraki feed()'e kadar gecerli.
//   Bad : satir E,unknown ile yanitlanmali (200 karakteri asan, ASCII-disi bayt (>= 0x80) ya da 0x00 baytli
//         satir; komut adi taninsa bile). Hata satirin SONUNDA ('\n'de) tek kez bildirilir; tasan satirin
//         artigi yutulur, sonraki satir saglam okunur.
// 0x00: C dizgisine sigmaz, ayristirici gorseydi "RUN<NUL>junk"i "RUN" sanirdi. fake_esp32 argumandaki NUL'a
// E,bad_args verir; cihaz her NUL'a E,unknown verir (bilincli, bkz. task-13a raporu).
// Satir sonu: yalniz tek "\r\n" ya da "\n" soyulur; 200 karakter siniri satir sonu haric.
#pragma once

#include <stddef.h>
#include <stdint.h>

#include "Protocol.h"

namespace bb {

class LineReader {
public:
    enum class Status : uint8_t { Pending, Line, Bad };

    Status feed(uint8_t b) {
        if (done_) reset();
        if (b == '\n') {
            done_ = true;
            return finish();
        }
        if (b == 0 || b >= 0x80) bad_ = true;
        if (len_ < kStore) buf_[len_++] = static_cast<char>(b);
        else bad_ = true;  // 202. ham karakter: soyulan "\r" ile bile 200'u asar
        return Status::Pending;
    }

    const char* line() const { return buf_; }
    size_t length() const { return len_; }

private:
    // 200 icerik + 1 "\r" = 201 ham karakter saklanir; 202.'si kesin tasmadir.
    static constexpr size_t kStore = kMaxLine + 1;

    void reset() {
        len_ = 0;
        bad_ = false;
        done_ = false;
    }
    Status finish() {
        if (!bad_ && len_ > 0 && buf_[len_ - 1] == '\r') --len_;
        if (bad_ || len_ > kMaxLine) return Status::Bad;
        buf_[len_] = '\0';
        return Status::Line;
    }

    char buf_[kStore + 1] = {};
    size_t len_ = 0;
    bool bad_ = false, done_ = false;
};

}  // namespace bb
