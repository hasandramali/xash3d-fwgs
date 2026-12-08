# Thirdperson fare ile kilit kontrolü

- Mevcut `+cammousemove` / `-cammousemove` komutları, eski platforma bağlı
  masaüstü imleç yolu yerine touch-orbit kilit oturumunu kullanır.
- Örnek: `bind MOUSE3 +cammousemove`. Thirdperson'da tuş tutulurken fare,
  oyuncunun bakışı yerine kamera yaw/pitch değerlerini değiştirir.
- MWHEELUP yakınlaştırır, MWHEELDOWN uzaklaştırır; adım 10 birimdir.
  `cam_idealdist` aralığı mevcut dokunmatik kontrol gibi -150 ile 150'dir.
  Kilit sırasında tekerlek, silah değiştirme binding'ine iletilmez.
- Tuş bırakılınca komutun açtığı kilit kapanır ve mevcut yedi saniyelik
  geri dönüş süresi başlar. Önceden çift dokunmayla açılmış kalıcı kilit
  varsa komut bırakıldığında o kilit korunur.
- Her iki kilit yolunun `cam_zoffset` değeri -15'ten -16'ya indirildi.
  Oturum bitince önceki pitch, mesafe ve yükseklik geri gelir; yaw mevcut
  touch-orbit davranışındaki gibi sıfıra döner.
- Kilit karesinin çerçeve alfa değeri128'den100'e indirildi: önceki
  görünümden yaklaşık11 yüzde puan daha saydamdır. Boyut ve hit alanı değişmez.
- Firstperson, HUD reset ve kamera state temizliği kilidi iptal eder.
  Input state temizliği basılı fare komutunu bırakır. SvenUI kamera
  kontrolü veya intermission sırasında yeni fare kilidi başlatılmaz.

## Doğrulama

`python -m unittest discover -s scripts/tests -p test_sven_touch_orbit.py -v`
gerçek orbit metotlarını, komut callback'lerini ve HUD klavye callback'ini
ASan/UBSan ile sınar. Basılı tutma, tekrar press, normal/touch kilit çakışması,
tekerlek yönleri/sınırları, timeout, reset, firstperson ve pinch kapsanır.

ARM64 client derlemesi geçti. Cihaz üzerinde fiziksel fareyle görsel test
henüz yapılmadı; FWGS relative-look ve GoldSource mouse-delta yolları ayrı
olarak kamera yönlendirmesine bağlandı.
