# Arcade: FL_FLY hareket sözleşmesi

## Kanıt

`arcade/maps/arcade.bsp` entity lump'ı: Pong, Tron, Snake ve Pac-Man
kontrol zincirleri `trigger_changevalue` ile oyuncunun `flags` alanını 1
yapar; çıkışta 8'e döndürür. Yönler ve çıkış `trigger_condition` üzerinden
`button` bitleriyle okunur (8/16/512/1024/8192). Map adıyla özel durum yoktur.

`steam-refs/sven/client.dll` SHA-256:
`f40e74b7a703d193188d628066660ff0ac4be2b09613ae4b7f8d2c671991e7d6`.
Windows hareket rutini `0x100a3850`, `0x100a3866`'da pmove flags+0xb8
üzerindeki bit 1'i sınar. FL_FLY dalı su kontrolü, merdiven dışı jump,
basevelocity ekleme, FlyMove ve basevelocity çıkarma yapıp döner;
normal WALK ivmelenmesi/yerçekimi uygulanmaz. Linux karşılığı
`client.so:0x0016f42c`, bit testi `0x0016f43b`, dal `0x0016f4e2`.
Linux client SHA-256:
`50580344e1c59b3c77e8e4e52ed9f185fcec7da2da936873ec122f12c735a022`.
Bu, string tahmini değil iki binary'deki hareket dalının statik doğrulamasıdır.

## Uygulama ve sınır

Ortak pmove WALK dalına eksik FL_FLY yolu eklendi; mevcut FLY yoluyla
aynı yardımcı paylaşılır. Movetype WALK olarak kalır. Ağdaki usercmd veya
button alanı silinmez; arcade kontrolleri sunucuya gitmeye devam eder.
Flags temizlendiğinde normal yürüme aynı çağrıda geri gelir. Snapshot
veya harita tarayan bir heuristic, prediction hatası susturma yoktur.
Ortak kaynak hem client hem yerel server build'ini etkiler; sunucu entity
rewrite'ı değiştirilmedi.

## Doğrulama

`scripts/tests/test_sven_arcade_prediction.py`: gerçek yardımcı ve hareket
dispatch dilimi ASan/UBSan ile çalıştırılır; yön/reload bitleri, 200 komut
boyunca sıfır hızda sabit konum, çıkış, basevelocity, jump/ladder ve FLY
regresyonu sınanır. Bu test tam çarpışma/su simülasyonu değildir.
Canlı arcade testi ayrıca gereklidir: kabine gir, yönleri kullan, R ile çık;
oyun kontrolü sürerken oyuncu yerinde kalmalı ve çıkışta yürüyebilmelidir.
Bu çalışma sırasında engine.log mevcut değildi.
108 otomatik test (69.798 saniye), hedefli ASan/UBSan testi ve Termux ARM64 Waf client/server derlemeleri geçti;
ARMv7/iOS derlemesi ve canlı harita karşılaştırması yapılmadı.

## Mobil dört yönlü joystick

`_move` zaten `Touch_GetMove` → move event → `IN_ToggleButtons` üzerinden
yön bitleri üretir. Eski eşikler ileri/geri için 0.7, sağ/sol için 0.9'dur;
iki eksen aynı anda etkinleşebilir. Atari kontrolünde küçük kaydırma veya
parmak sapması için bunlar uygun değildir.

Ortak Android/iOS touch katmanında yalnız aktif Sven oyununda, geçerli
snapshot'taki canlı/observer olmayan WALK + FL_FLY oyuncusu için touch
vektörü dört yöne dönüştürülür. 0.2 merkez ölü bölgesi vardır; baskın
eksen seçilir ve diğer eksen sıfırlanır. Eksen değiştirmek için diğer
eksenin mevcut eksenden yüzde 25 güçlü olması gerekir; bu histerezis
çapraz sınırındaki küçük titremeleri engeller. Çıktı 0 veya ±1 olduğundan
mevcut client yön eşiklerini geçer. Bu eşikler kullanıcı arayüzü tercihidir,
orijinal Sven binary'sinden çıkarılmış touch davranışı değildir.

Normal hareket, observer/noclip ve bakış vektörü değiştirilmez; mouse,
klavye veya fiziksel joystick eksenlerine filtre uygulanmaz. Parmak
bırakma, merkez, touch reset, menü/edit ve atari modundan çıkış eksen
kilidini sıfırlar. Harita adı veya silah eşlemesi kullanılmaz.

Gerçek `Touch_GetMove`, yardımcı ve HLSDK `IN_ToggleButtons` gövdeleriyle
ASan/UBSan testi geçti: dört yön, çapraz titreme, yön değiştirme, merkez,
NaN/Inf, menü/edit/devre dışı touch ve normal analog hareket. Önceki
prediction testiyle toplam 2 hedefli test geçti. `in_touch.c` dosyasının
tamamı Termux clang GNU11 syntax kontrolünden geçti; tam Android/iOS APK/IPA
derlemesi ve cihaz testi bu ek dilimde yapılmadı.
