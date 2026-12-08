# Kalabalık modeller ve gib aydınlatması: davranışı koruyan CPU azaltımı

## Kapsam — 2026-12-07

Kullanıcı, çok sayıda gib veya 18–20 oyuncu aynı görüşteyken FPS düşüşü
bildirdi. Bu çalışma, profille belirlenmiş tek bir darboğaz veya bütün
düşüşlerin çözümü iddiası değildir. Mevcut model çizim yolundaki kanıtlanabilir
tekrarları azaltır; orijinal Sven binary'sine eşit/üstün FPS iddiası yoktur.

## Uygulama

- `ref/common/ref_light.c`: modelin dinamik aydınlatmasında sıfır/negatif
  yarıçaplı ışıklar atlanır. Pozitif ışıklarda aynı mesafe karesi hesaplanır;
  yarıçap karesinden büyükse karekök hesaplanmaz. Eşitlikte eski hesaplama
  korunur; özellikle küçük kayan nokta değerlerinde sınır davranışı değişmez.
  Katkı sağlayan ışığın renk, yön, şiddet ve sıralaması aynıdır.
- `r_dynamic 0` durumunda boş ışık listesi taraması yapılmaz. Bu optimizasyonun
  açık dinamik ışıkları kapatma veya güncelleme hızını düşürme etkisi yoktur.
- `ref/gl/gl_studio.c`: seçilmiş entity light yokken her vertex için boş
  `R_LightStrength` hazırlığı yapılmaz; klasik ve ağırlıklı kemik yolları
  korunur. Entity light bulunduğunda eski yol aynen çalışır.
- Aynı durumda üç kanallı renk dönüşümü triangle strip'in her köşesinde değil,
  normal başına bir kez yapılır. Alpha, mesh'in güncel `tr.blend` değerinden
  yine her köşede üretilir. Renk tablosu her submodel çiziminde mevcut ışık
  değerlerinden yeniden doldurulur; entity/harita/kareler arasında eski renk
  kullanılmaz. Tam kapasitede sabit ek maliyet `16384 * 3 = 49152` byte;
  entity başına allocation veya büyüyen cache yoktur.

Gib sayısı, ömrü, fiziği, NPC/oyuncu animasyonları, poligon/texture kalitesi,
`gl_picmip`, dinamik ışıkların görünümü ve mevcut lightmap güncellemeleri
değiştirilmedi. Yeni konsol ayarı veya periyodik kare atlama eklenmedi.

## Doğrulama

`scripts/tests/test_sven_model_lighting.py`, gerçek model aydınlatma
fonksiyonunu ve gerçek studio renk fonksiyonlarını kaynak dosyalarından
çıkarıp ASan/UBSan altında eski hesapla karşılaştırır:

- 12000 rastgele entity/ışık sahnesi; sky, ters ışık, light multiplier,
  alias/studio, negatif/sıfır yarıçap ve dinamik ışık kapalı durumları.
- Küçük/subnormal değerlerden büyük harita mesafelerine kadar yarıçap
  sınırının iki yanında kayan nokta komşuları; renk, integer ambient/shade,
  ışık yönü, statik örnek çıktıları ve floor color eşitliği.
- Tekrarlanan vertex/normal çiftleri, farklı alpha, ters viewmodel ve
  0–4 entity light arasında geçişte byte düzeyinde renk eşitliği.
- Kayan nokta contraction kapalı derlemede bit eşitliği; açık derlemede
  derleyicinin FMA yuvarlama farkları için normalize float renkte `1e-6`,
  ışık yönünde `1e-5` tolerans. Integer ambient/shade ve vertex RGBA karşılaştırmaları
  iki derlemede de tam eşitlik gerektirir.
- 32 canlı ama menzil dışı ışık içeren örnekte toplam karekök sayısı
  34'ten 2'ye iner; statik BSP ışık örneklerinin sayısı değişmez.

Tüm `test_sven_*.py` regresyonları geçti: 208 test, 142.479 saniye.
Gerçek iki renderer C biriminin yerel syntax denetimi geçti. Bu testler
Android/iOS APK/IPA derlemesi, GPU ölçümü veya cihazda kalabalık sunucu testi
yerine geçmez. ARMv7'ye özgü assembly/SIMD, hizasız erişim veya referans binary
offseti eklenmedi; bu ortamda ARMv7 cihaz testi yapılmadı.

Statik BSP ışık örnekleme, kemik hesapları ve gerçek model çizim çağrıları
halen vardır. Kalan yük bunlardan veya GPU/harita geometrisinden geliyorsa
bu değişiklik tek başına bütün FPS düşüşlerini ortadan kaldırmaz.
