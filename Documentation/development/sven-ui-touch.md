# SvenUI kamera dokunmatik kontrolleri

`svenui.json` yerleşimi, `cl_dll/sven_ui_controls.h` ve
`cl_dll/sven_ui.cpp` içinde fiziksel ekran boyutlarına göre uygulanır;
`hud_scale` yerleşim hesabına katılmaz. Harici JSON çalışma anında okunmaz.

- INPT, WASD yön pedi ile Ctrl, Space ve E tuşlarını açıp kapatır.
  Açıkken INPT basılı görünür; yeni kamera oturumunda kapalı başlar.
- Yön pedi tek yön seçer. Merkez ölü bölgesi ve eksen değiştirme toleransı
  küçük parmak kaymalarının çapraz/istenmeyen giriş üretmesini önler.
- Tuşlar mevcut `cam_key 1 <VGUI keycode>` / `cam_key 0 <VGUI keycode>`
  protokolünü kullanır; basılı tutmak tekrar tekrar komut üretmez.
- Çoklu dokunma ve fiziksel klavye beraber kullanılabilir. Aynı tuşu tutan
  kaynaklardan biri bırakıldığında diğeri hâlâ tutuyorsa tuş bırakılmaz.
- INPT kapanınca ek dokunmatik tuşlar bırakılır. Kamera çıkış isteği,
  sunucunun kamera kapatma mesajı, reset, video yenilemesi ve oylama nedeniyle
  askıya alma da basılı girişleri temizler. Çıkış hâlâ sunucu onayına bağlıdır.
- Kontrol yazıları yaklaşık %11 saydamdır (VGUI ters alfa değeri 28).

## Doğrulama

`python -m unittest discover -s scripts/tests -p test_sven_ui_controls.py -v`
gerçek dokunma callback'ini ve tuş göndericilerini ASan/UBSan ile çalıştırır:
toggle, dört yön, eksen toleransı, çoklu dokunma, fiziksel/dokunmatik çakışma,
askıya alma ve farklı ekran boyutları kapsanır.

ARM64 no-VGUI client derlemesi ve gerçek VGUI başlıklarıyla `USE_VGUI=1`
syntax kontrolü geçti. Android/iOS cihazında görsel yerleşim ve gerçek harita
etkileşimi henüz denenmedi. Cihaz smoke testi: INPT aç; W ile Space/Ctrl/E'yi
beraber tut; INPT kapat; oylama ve kamera çıkışından sonra takılı tuş kalmadığını
kontrol et. Haritanın tuşlara vereceği tepki kendi kamera/script davranışıdır.
