# Sven server ilerleme kaydı

## 2026-11-30 — P0/P1 ilk dilim

**Durum:** Başladı; P0, P1 veya P2 bütünüyle tamamlanmış değil.

Tamamlananlar:

- Orijinal ELF/PE hash'leri doğrulandı; 397 entity/yerel kayıt adayı,
  50 DLL callback adresi ve 85 mesaj kaydı tekrar üretilebilir araçla çıkarıldı.
- Kaynak class bağlantıları ile export isimleri eşleştirildi. İsim eşleşmeleri
  mekanik tamamlanma sayılmadı; cvar/config/registry kapsamı hâlâ açık.
- Server-only Waf build ayrı lock/output ile geçti. Mevcut client build'ine
  ve kullanıcıya ait model tamamlama değişikliğine dokunulmadı.
- `AmmoX` ve `AmmoPickup` server kayıt/yazıcıları 5-byte Sven BYTE/LONG
  sözleşmesine geçirildi; 254'e kırpılan count düzeltildi.
- Dört otomatik kontrol geçti; gerçek yazar gövdeleri için UBSan fixture var.

İlk dilimde client kaynağı değiştirilmedi. GitLab kopyası senkronize edilmedi.
Commit/push yapılmadı. `hlsdk-portable` ayrı Git deposudur.
Kök `AGENTS.md` mevcut ignore kuralı nedeniyle takip dışıdır.

## 2026-11-30 — P1 ikinci dilim: silah wire sözleşmesi

- CurWeapon/WeaponList/WeapPickup kayıtları, göndericileri ve clear sentinel'i
  orijinal server.dll ile doğrulandı; bounded disassembly snapshot'a eklendi.
- Bütün CurWeapon göndericileri ortak 11-byte yazıcıya geçirildi; strip/ölüm/
  observer temizlemesi `(0, -1, 0, 0)`. Observer normal update'i de genişletildi.
- WeaponList limitleri LONG, id SHORT; on mevcut pickup sender'ının id'si SHORT.
- On-target state 0x40 yerine aktif bitini taşıyan 3; reload biti ve ikinci
  clip değişiminin delta bildirimi eklendi. Temel secondary getter -1 döner;
  Sven'e özgü ikinci klipli silahlar daha sonra bu arayüzü sağlayacak.
- Clientte id=-1 clear mesajının açık silah seçimini temizlememesi düzeltildi.
  Bu tam sahiplik snapshot'ı değildir; weaponlistfix envanteri silinmedi.
- Gerçek server yazarları ve client okuyucularını birlikte çalıştıran fixture
  geçti; toplam yedi otomatik test. Server ve no-VGUI client Android ARM64
  build'leri ayrı output/lock ile geçti. Canlı map testi hâlâ yapılmadı.
- Downloader incelendi; ek sembol dosyaları için isim/GUID metadata'sı kaydedildi.
  Referanslar yeterli olduğu için depot indirilmedi; launcher değiştirilmedi.

## Sıradaki dar iş

1. ScoreInfo görünürlük/ilişki/spectator koşulları ve takım politikasını incele;
   temel paket biçimi bu dilimde kapandı, bütün scoreboard davranışı değil.
2. Orijinal death/revive/observer politikası ve ClientPutInServer sırasını
   incele. Rules vtable, temel ilişki/hasar gate'i ve respawn deadline
   kaydedildi; countdown/ready mesajları eklendi. Observer, tam ilişki verisi,
   score/default-config loadout ve revive açık. game_player_equip mode=0
   hedef/replace/spawn altkümesi eklendi; inventory modu uygulanmadı.
   Save/restore callback testi var; gerçek byte-format roundtrip'i hâlâ açık.
3. Doğru svencoop gamedll seçimiyle küçük haritada P2 smoke testini hazırla.
4. Cvar/config/resource envanterine devam et; P0'nın geri kalanı açık.

## Açık kısıtlar

- CMake executable'ı yerel libc++ uyumsuzluğu nedeniyle açılmıyor; Waf alternatif
  build çalışıyor. Sistem paketleri izinsiz/konuyla ilgisiz güncellenmedi.
- Orijinal i386 binary bu ARM64 cihazda çalıştırılmadı; canlı karşılaştırma yok.
- Ammo ve üç temel silah mesajı kapatıldı; diğer mesajların tamamı, tam
  spawn akışı ve Sven silah/AI/entity mekanikleri henüz portlanmadı.

## 2026-11-30 — P1/P2 üçüncü dilim: HUD yaşam döngüsü

- ScoreInfo göndericisi, ResetHUD/InitHUD helper'ları ve başlangıç sırası
  original server.dll üzerinden adresli olarak incelendi; snapshot'a eklendi.
- ScoreInfo 20-byte Sven düzenine geçirildi; float bitleri açık memcpy ile
  taşınıyor, hide maskesi gönderiliyor, uygulanmamış yetki alanları 0.
- InitHUD kaydı -1; mevcut sender boş payload üretmeye devam eder.
- HUD reset'i artık ortak helper üzerinden health/battery/hide/FOV, train,
  aktif silah ve ammo delta cache'lerini yeniler. Reset sonrası sayılar aynı
  kaldı diye state bildirimleri bastırılmaz. Gerçek state/sahiplik korunur.
- Hide değişince ScoreInfo maskesi de güncellenir. Dokuz test geçti; yeni
  fixture gerçek gövdeleri ve HUD güncellemesinin belirtilmiş alt kümesini
  UBSan ile çalıştırır. Tam map/prediction/network testi değildir.
- Ayrı output/lock ile Android ARM64 server ve no-VGUI client derlemeleri
  geçti. ARMv7/iOS veya canlı harita karşılaştırması yapılmadı.
- Bu dilimde client, renderer, launcher ve gerçek submodule değiştirilmedi.
  Tam spawn/restore/observer ve alıcıya göre scoreboard gizleme hâlâ açık.

## Son aşama kararı

VAC'sız/insecure sunucuya Xash ve orijinal Sven oyuncularının SteamID ile
katılması P13'e alındı; AngelScript sonrasında ve ancak mümkün olduğu
kanıtlanırsa uygulanacak. `insecure` auth doğrulamasını kaldırma izni değildir.

## 2026-11-30 — P1/P2 dördüncü dilim: observer ve restore

- UpdateClientData, hash-pinned Windows/Linux referanslarında karşılaştırıldı.
  Eksik observer iuser3 ve fuser4 aktarımı eklendi; oyuncu olmayan hedefe
  kör player cast'i ve sınırsız physinfo kopyası kaldırıldı.
- Prediction callback'inde primary/secondary ammo reserve okumaları sentinel
  ve sınır kontrolüyle güvenli hale getirildi. CLIENT_WEAPONS 0/1 test edilir.
- In-eye dışındaki FOV sabiti 90 → 0; oyuncunun default_fov tercihi korunur.
- HUD reset'inde observer silah cache'i de geçersizleştirilir. Aynı silah/FOV
  reset sonrasında tekrar bildirilir, normal framelerde delta bastırılır.
- Boş RenewItems helper'ı, başarılı restore için metadata/HUD yenilemesini
  işaretler. PLAYER ReadFields başarısızlığı artık erken 0 döndürür.
- Yeni fixture gerçek clientdata_t ve yöntem gövdelerini ASan+UBSan ile
  çalıştırır. Tam save roundtrip'i/canlı map testi değildir. Client, launcher,
  renderer veya gerçek submodule kaynakları değiştirilmedi.
- Toplam 11 otomatik test ve Android ARM64 server/no-VGUI client Waf
  kontrolleri geçti. Canlı map, ARMv7 ve iOS testi yapılmadı.

## 2026-11-30 — P2 beşinci–yedinci dilimler

1. **Spawn/kontrol:** constructor/vtable/DispatchSpawn zinciri doğrulandı.
   Eski observer/hide/train/think durumları Spawn'da temizlenir; gamerules
   PlayerSpawn sonrasında self-view geri alınır. EnableControl referansla aynı
   olduğu için değiştirilmedi. İlk bağlantı HUD initialization bilgisi korunur.
2. **Observer seçimi:** client dışı başlangıç index'inin sonsuz arama riski
   kaldırıldı; tarama maxClients ile sınırlı. Hedef yokken iuser2 temizlenir;
   spectator/NODRAW hedef yeniden seçilir ve oyuncu olmayan entity'ye player
   downcast yapılmaz. Orijinal manager'ın bütün filtreleri tamamlanmış değil.
3. **Ölüm/respawn:** Killed pozitif gerçek health'i referanstaki gibi 0'a
   indirir; overkill/gib davranışı korunur. Gerçek Killed/Spawn/respawn yolları
   engine mock'larıyla birlikte test edildi; ölüm callback'i yeni spawn'da
   kalmaz. Death/revive ve co-op politika portu sonraki iştir.

13 test ASan/UBSan ve kaynak/snapshot kontrolleriyle geçti. Android ARM64
server derlemesi başarılı. Client/launcher/renderer/submodule kaynaklarına
bu tur dokunulmadı; canlı test ve ARMv7/iOS derlemesi yapılmadı.

## 2026-11-30 — P2 sekizinci–onuncu dilimler

1. **Co-op rules seçimi:** coop=1/deathmatch=0 artık yanlış single-player
   rules'a gitmez. Co-op seçimi öne alındı; multiplayer sorguları tutarlı.
   Orijinal factory/config/constructor yolu kaydedildi. Yerel mevcut sınıf
   tam Sven rules portu olarak sunulmaz; temel yönlendirmedir.
2. **Respawn gate:** izin ve spawn deadline'ı gerçek yeniden doğuş öncesinde
   tekrar doğrulanır. Attack veya auto-respawn sonradan iptal edilen izni
   atlayamaz. Orijinal mp_respawndelay=6 kaydı bulundu; ek player sürelerinin
   anlamı kapanmadığı için tahmini delay cvar'ı eklenmedi.
3. **Restore çağıranı:** class Restore başarısızsa engine'e -1 ile bildirilir;
   Spawn/Precache çalıştırılmaz. Kaybolan private object tekrar kontrol edilir.
   Global overlay'de landmark geri konur, metadata yalnız başarıda değişir;
   eksik context/table/global kayıt korunur. Player restore context'i doğrular.

16 otomatik kontrol; gerçek rule-selection, PlayerDeathThink ve restore
callback gövdeleri ASan+UBSan fixture'larında test edilir. Restore field
parser'ı mock'tur; gerçek save roundtrip'i/canlı uyumluluk değildir. Android
ARM64 server build'i geçti. Client/launcher/renderer değişikliği yapılmadı.

## 2026-11-30 — P2 on birinci–on dördüncü dilimler

1. **Rules sorguları:** gerçek vtable çözüldü. Önceki IsDeathmatch=false
   co-op varsayımı referansa aykırıydı; koşulsuz TRUE geri getirildi.
2. **Düşme hasarı:** eksik mp_falldamage=-1 modu eklendi; NaN/sonsuz ve
   int aralığı dışı cvar değerlerinde güvensiz dönüşüm önlendi.
3. **İlişki temeli:** co-op için aynı sınıf/mevcut ally ilişki sorgusu eklendi;
   HL 14x14 tablo sınırı kontrol edilir. Tam Sven ilişki tablosu portu değildir.
4. **Hasar izni:** dost oyuncu hasarı engellenir; self/hostile/brush istisnaları
   ve godmode sırası referansa uyarlandı. Legacy deathmatch korunur.

18 otomatik kontrol ve Android ARM64 server/no-VGUI client Waf kontrolü
geçti. Yeni fixture gerçek rules yöntemlerini ASan+UBSan ile çalıştırır;
entity/ilişki bağımlılıkları mock'tur. Canlı map, ARMv7/iOS ve orijinal
runtime karşılaştırması yapılmadı. Client/launcher/renderer değiştirilmedi.

## 2026-11-30 — P2 on beşinci dilim: respawn deadline

- Respawn ek süre alanı script property kaydı ve gerçek spawn/kill yazımlarıyla
  doğrulandı: m_flRespawnDelayTime. ReadyTime alanının da respawnable geçişinde
  yazıldığı görüldü; son ölüm zamanıyla karıştırılmadı.
- mp_respawndelay=6 ve ek süreyle co-op respawn gate'i uygulandı. Held input
  başlangıcı geciktirmez ve beklemeyi atlayamaz. Auto-respawn da aynı deadline'ı
  kullanır; eski deathmatch >5 saniye/bırakma davranışı korunur.
- Ek süre spawn'da sıfırlanır; negatif/NaN/sonsuz girdiler güvenli ele alınır.
  Toplam süre double hesaplanır. ReadyTime/ek süre save alanları eklendi.
- Bu tam revive/observer/countdown sistemi değildir; orijinal otomatik
  respawn politikası yerine yerel mp_forcerespawn seçimi hâlâ geçerlidir.

Testler: gerçek Spawn/Killed/DeathThink/helper gövdeleriyle normal/ek gecikme,
tam sınır, izin geri alma, held input, auto-respawn, NaN/sonsuz/büyük toplam,
spawn temizliği ve legacy yol fixture'ı genişletildi. Tam save roundtrip'i
ve canlı harita testi henüz yapılmadı.

19 otomatik test ve Android ARM64 server/no-VGUI client Waf derlemeleri
geçti. Mevcut memcpy/memset/strtok uyarıları kapsam dışı bırakıldı.
Client/launcher/renderer kaynakları değiştirilmedi; ARMv7/iOS çapraz derleme
ve orijinal runtime karşılaştırması yapılmadı. GitLab kopyası değiştirilmedi.

## 2026-11-30 — P2 on altıncı–on sekizinci dilimler

1. **Countdown:** orijinal metin ve TextMsg center yolu doğrulandı; kalan
   süre yukarı yuvarlanır, mesaj saniyede en fazla bir kez yalnız oyuncuya gider.
2. **Respawn-ready:** izin/deadline sağlanınca tek seferlik bildirim; bekleme
   uzatılırsa yeniden kurulur. Spawn/Killed/restore mesaj cache'ini temizler.
3. **Ölüm saati:** gerçek last-death alanı referansla ayrıştırıldı. Yerel
   animasyon güvenlik timeout'u frame/komut toplamından elapsed-time'a geçti;
   aynı dünya zamanında yüzlerce çağrı animasyon beklemesini bitiremez.

Observer/revive manager ve tüm spawn-point politikaları açık bırakıldı;
4 saniyelik animasyon cap'i orijinalle eşitliği iddia edilmeyen yerel fallback.
Client/launcher/renderer ve GitLab kopyasında kaynak değişikliği yapılmadı.

Fixture'lar gerçek DeathThink/message helper/ClientPrint yöntemleri ile
rate limit, singular/plural, hazır bildirimi, izin/deadline, bekleme uzatma,
spawn/restore temizliği, büyük sayılar ve sabit zamanda çok çağrıyı kapsar.
Canlı map ve orijinal runtime karşılaştırması henüz yapılmadı.

21 otomatik test ASan/UBSan kontrolleriyle geçti. Android ARM64 server ve
no-VGUI client Waf derlemeleri başarılı; önceden mevcut uyarılar kapsam dışı
bırakıldı. ARMv7/iOS çapraz derleme ve gerçek save roundtrip'i yapılmadı.

## 2026-11-30 — P2/P6 on dokuzuncu–yirmi üçüncü dar işler

1. **Ekipman ayarları:** equipmode/inventorymode item listesinden ayrıldı;
   32 slot ve minimum count=1 korundu, bozuk integer girdileri güvenli reddedilir.
2. **Ekipman hedef/Use:** flag=2 exact targetname filtresi, flag=4 replace
   ve non-player activator için bounded all-player dağıtımı eklendi. Touch
   suit'i/silahları silmez; target uymuyorsa replace uygulanmaz.
3. **Spawn seçimi:** co-op master/UseOnly/mode filtreleri ile flag=8 default
   ekipmanı koruma davranışı uygulandı; legacy non-coop dalı korundu.
4. **Save/restore:** isim/count dizileri ve mod alanları mevcut save şemasına
   katıldı; gerçek macro ile alan/hata fixture'ı eklendi. Byte roundtrip değil.
5. **Suicide:** null/non-player/dead/observer guard'ları ve orijinal -10
   overkill eklendi. Cooldown=1 korundu; ölüde tekrar Killed/respawn reset olmaz.

Bu işler tüm equipment ailesini tamamlamaz. equipmode!=0 açıkça destek dışı
developer mesajı verir; inventory işlemi veya AngelScript VM eklenmedi.
Default Sven map/config loadout, medkit ve orijinal ammo zaman cache'i açık.
Key başına item count için yeni keyfi üst limit eklenmedi; aşırı geçerli count
ile GiveNamedItem iş bütçesi ayrıca araştırılmalı. Callback re-entrancy ve
gerçek save string-table roundtrip'i canlı/entegrasyon testi bekliyor.

24 otomatik test (ASan/UBSan fixture'ları dahil) ve Android ARM64 server/
no-VGUI client Waf derleme kontrolleri geçti. Önceden mevcut uyarılar
kapsam dışı bırakıldı. ARMv7/iOS çapraz derleme veya canlı karşılaştırma
yapılmadı. Client/launcher/renderer ve gerçek submodule kaynaklarına bu
tur dokunulmadı; GitLab kopyası, commit ve push işlemi yapılmadı.

## 2026-11-30 — P6 yirmi dördüncü–otuz üçüncü dar kontroller

On ayrı entity'nin temel Use/key/flag akışı karşılaştırılıp ayrı fixture
senaryosuna bağlandı. Bu **on yeni entity portlandı** veya P6 bitti demek değil.

| İş | Temel sonuç |
| --- | --- |
| 24 game_score | Null/master/point/team flag kontrolü; güvenli integer dönüşümü |
| 25 game_end | EndMultiplayerGame gate eşleşti; mevcut yöntem değiştirilmedi |
| 26 game_text | 4..7 kanal eşlemesi, console echo, master'dan ayrı target zinciri |
| 27 game_team_master | Runtime SET/AnyTeam/triggerstate kontrolü; null guard |
| 28 game_team_set | USE_SET 0/-1 ve fire-once eşleşti; yöntem değiştirilmedi |
| 29 game_zone_player | Alive flag/world/player filtresi; hull ve callback rolleri |
| 30 game_player_hurt | Null ret, heal/damage/target/fire-once kontrolü |
| 31 game_counter | Eksik flag 4 >= limiti; finite/int sınırları ve SET guard |
| 32 game_counter_set | Kesilmemiş float USE_SET eşleşti; yöntem değiştirilmedi |
| 33 game_player_team | Target team lookup/kill/gib; null guard |

Bağımlı ek düzeltme: server IsInWorld referanstaki ±65536 origin sınırına
geçti; HL'den kalan 2000 hız reddi kaldırıldı. Equip ayar anahtarlarının
case-insensitive olduğu yeni CRT disassembly ile doğrulandı ve düzeltildi.
Client/launcher/renderer, Steam bağlantısı ve GitLab kopyası değiştirilmedi.

Açık kapsam: tam connected-player lifecycle, zone callback re-entrancy ve
EHANDLE snapshot'ları, tüm save byte-format roundtrip'leri, team backend'i,
HUD float/fixed-point malformed girdileri, engine coordinate limitleri ve
Sven default map/config loadout sistemi. AngelScript/inventory mode hâlâ yok.

Son doğrulama: 36 otomatik test geçti; yeni runtime fixture ASan/UBSan ile
çalıştırıldı. Referans snapshot yeniden üretilebilirliği ve iki deponun
diff whitespace kontrolleri geçti. Android ARM64 server ve no-VGUI client
Waf derlemeleri başarılı. ARMv7/iOS çapraz derleme ve canlı orijinal oyun
karşılaştırması yapılmadı; üç zaten eşleşen entity gövdesi değiştirilmedi.
Sıradaki dar iş: ekipman dağıtımı/zone callback yaşam süresi ve re-entrancy
sınırları; ardından default map/config loadout sözleşmesinin araştırılması.

## 2026-11-30 — P6 otuz dördüncü dar iş: zone callback ömrü

F039: intarget/outtarget çağrı bağlamına alındı; activator her callback'te
edict/serial/free/private-data ile yeniden çözülür. Nested Use dış işlemin
target adlarını değiştirmez. Zone callback içinde kaldırılırsa kalan
oyuncu/count dağıtımı durdurulur; activator kaldırılırsa null ile devam edilir.
Count yolu için bu güvenlik genişletmesi orijinalle birebirlik iddiası değildir.

Gerçek EHANDLE ve zone yöntemlerini kullanan fixture'a nested/key-mutation,
serial/free/private-null, pending removal ve callback içinde heap nesnesini
delete senaryoları eklendi. Genel EHANDLE, çalışan client, engine/renderer,
launcher veya GitLab kopyası değiştirilmedi.

Sıradaki iş ekipman GiveNamedItem/RemoveAllItems callback ömrü ve dağıtım
bütçesi araştırmasıdır. Default map/config loadout, connected-player
lifecycle ve genel target dispatcher güvenliği hâlâ açık kapsamdır.

Doğrulama: 38 otomatik test, snapshot tekrar üretilebilirliği ve root/HLSDK
diff kontrolleri başarılı. Android ARM64 server ve no-VGUI client Waf
derlemeleri geçti. ARMv7/iOS cross-build ve canlı oyun karşılaştırması yok.

## 2026-11-30 — P2/P6 otuz beşinci–otuz altıncı dar işler

1. F040: equip dağıtımı/replace/Use-all/spawn taraması ve gamerules
   PlayerSpawn callback dönüşlerine handle/identity/removal kontrolleri
   eklendi. Equip silinince eski cursor'la devam edilmez; player silinince
   kalan item/ammo ve preference yazımı durur. Geçerli oyuncunun mevcut
   auto-switch tercihi korunur; çalışan client değiştirilmedi.
2. F041: allow-default bayrağı referans gibi Touch sonrasında okunur.
   Default context dispatch ve mp_nomedkit/weapon_medkit gate kanıtları
   snapshot'a alındı. Config şeması/medkit backend'i bu dilimde portlanmadı.

Equipment fixture iki ayrı süreçte normal ve safety senaryolarını çalıştırır;
gerçek EHANDLE/equip/helper/PlayerSpawn kodu, engine edict ve callback sınırı
mock'ları kullanılır. GiveNamedItem/RemoveAllItems içi ve üst Spawn çağrı
zinciri henüz tümüyle güvenli ilan edilmez. INT_MAX count iş bütçesi ve
re-entrant equip döngüsü açıktır; keyfi limit veya async kuyruk eklenmedi.

Sırada default loadout context/config şemasının araştırılması ve built-in
medkit bağımlılığının envanteri var. Client/renderer/launcher/GitLab kopyası
değiştirilmedi; commit/push yapılmadı.

Doğrulama: toplam 39 otomatik test başarılı; equipment normal/safety
süreçleri ASan/UBSan ile geçti. Snapshot yeniden üretimi ve iki Git ağacında
diff kontrolleri başarılı. Android ARM64 server/no-VGUI client Waf build'leri
geçti. ARMv7/iOS çapraz derleme ve canlı orijinal karşılaştırması yapılmadı.

## 2026-11-30 — P2/P4/P9 otuz yedinci–otuz sekizinci dar işler

1. F042: default loadout dispatcher'ın boş liste, doğrudan item ve özel
   tekrar-ammo dalları araştırılıp snapshot'a alındı. Config üreticisi ve
   tam ammo/flag şeması henüz belirsiz; kullanılamayan parser eklenmedi.
2. F043: GiveNamedItem'ın yok saydığı negatif DispatchSpawn dönüşü ve
   Spawn/CREATE callback sınırları düzeltildi. Item ve receiver ayrı
   handle'larla izlenir; eski/recycle edilmiş item slot'u Touch edilmez.
   Aynı item başarısız spawn veya geçersiz receiver nedeniyle kaldıysa
   temizlenir. Nested Give birbirinin handle durumunu değiştirmez.

Yeni fixture gerçek GiveNamedItem/EHANDLE/UTIL_IsValidEntity yöntemlerini
15 engine-sınırı mock senaryosunda ASan/UBSan ile çalıştırır. Default
loadout hâlâ geçici HL fallback'tir; medkit/config ve RemoveAllItems iç
callback zinciri tamamlanmadı. Client/renderer/launcher/GitLab kopyası
değiştirilmedi; commit/push yapılmadı.

Sıradaki araştırma context/list üreticisi ve map/config parse sözleşmesi;
güvenlik tarafında üst CBasePlayer::Spawn callback dönüşü ve RemoveAllItems
yaşam süresi açık. Çok büyük count iş bütçesi için keyfi cap eklenmedi.

Doğrulama: toplam 41 otomatik test geçti; yeni Give fixture'ındaki 15
senaryo ASan/UBSan altında başarılı. Referans snapshot tekrar üretilebilirliği
ve root/HLSDK diff kontrolleri başarılı. Android ARM64 server/no-VGUI client
Waf derlemeleri geçti. Canlı orijinal oyun, ARMv7 ve iOS testi yapılmadı.

## 2026-11-30 — P2 otuz dokuzuncu dar iş: üst Spawn callback dönüşü

F044: gamerules PlayerSpawn dönüşünden sonra bu kez üst CBasePlayer::Spawn
da handle/identity/removal kontrolü yapar. Silinen veya recycled player'a
kamera yazılmaz; yaşayan oyuncunun mevcut self-view dönüşü korunur.
Fixture'a sekiz callback sınır senaryosu eklendi; gerçek EHANDLE ve
UTIL_IsValidEntity gövdeleri kullanıldı. Bu tek sınırın korumasıdır;
erken Spawn hook'ları ve RemoveAllItems zincirinin tamamı açık kalır.

Client/renderer/launcher/GitLab kopyası değişmedi; commit/push yapılmadı.
Sonraki araştırma default loadout context/config üreticisi ve kalan erken
yaşam döngüsü callback sınırlarıdır. Canlı karşılaştırma yapılmadı.

Doğrulama: mevcut 41 otomatik test, sekiz yeni lifecycle alt senaryosu
dahil başarılı. ASan/UBSan, snapshot tekrar üretilebilirliği ve diff
kontrolleri geçti. Android ARM64 server/no-VGUI client Waf derlemeleri
başarılı; ARMv7/iOS çapraz derleme veya canlı test yapılmadı.

## 2026-12-01 — P2/P4/P6 kırkıncı–kırk ikinci dar uygulama grupları

1. **Strip yaşam süresi (F045/F048):** active item iterator olmaktan çıkarıldı;
   callback/player/next-item handle kontrolleri ve bozuk cycle için engine
   kapasitesine bağlı bütçe eklendi. Normal suit/ammo/model/HUD sırası korundu.
2. **Strip entity seçimi (F046):** m_iAffected tek/tüm/harici-oyuncu modları,
   flag 1 removeSuit, güvenli fallback ve entity self-removal kontrolü eklendi.
   Üç ayar save şemasında. Nonempty weapons_list henüz desteklenmez; artık
   bu istek yanlışlıkla bütün envanteri silmez, açık developer uyarısı verir.
3. **Parser paylaşımı (F047):** mevcut güvenli integer parser util katmanına
   taşındı; eski map-rule/equip ve yeni strip alanları aynı kontrolü kullanır.

Bu çalışma **15 yeni sistem veya bütün P2/P4/P6 tamamlandı** demek değildir.
İlk fixture'daki 15 dar lifecycle kontrolü (entry, autoaim, holster, tank,
Drop ve pending item deletion/reuse, cycle, suit varyantları, satchel/HUD,
nested strip) ardından dokuz entity/save senaryosuyla genişletildi.

Selective include/exclude listesi, ikinci strip flag'inin tüm anlamı,
kalıcı raw inventory link dönüşümü, callback'te yeni pickup/transaction,
aynı-slot kopmuş kuyruğun cleanup'ı ve tam save roundtrip'i açık kaldı.
Şu anki testler zaten bozuk bir C++ pointer'ı güvenle okuyabildiğimizi
veya tüm re-entrant envanter işlemlerinin hatasız olduğunu kanıtlamaz.

Sonraki iş selective strip'in RemovePlayerItem/DestroyItem ile sözleşmesi;
ardından default loadout context/config üreticisi. Client/launcher/renderer,
gerçek submodule'ler ve GitLab kopyası değiştirilmedi; commit/push yok.

Doğrulama: toplam 66 otomatik test başarılı. Yeni strip fixture'ı 15
lifecycle ve dokuz entity/save runtime senaryosunu ASan/UBSan ile çalıştırdı;
ayrı statik test binary factory/key/mode/Drop kanıtını denetledi. Referans
snapshot tekrar üretilebilirliği ve root/HLSDK diff kontrolleri geçti.
Android ARM64 server/no-VGUI client Waf derlemeleri başarılı; yalnız
önceden mevcut uyarılar görüldü. ARMv7/iOS veya canlı harita/orijinal
karşılaştırması yapılmadı; destek dışı selective yol tamamlandı sayılmadı.

## 2026-12-01 — P2/P4/P6 kırk üçüncü–kırk beşinci dar işler

1. **Seçici strip (F049):** weapons_list için mode 0 include / mode 1
   exclude eklendi. Exact classname, delimiter, boş token, duplicate ve
   256 isim / 127 byte sınırları pinned server.dll ile doğrulandı. Offset
   tanımları kullanılarak orijinaldeki 32 KiB isim tamponundan kaçınıldı.
2. **Ortak item kaldırma (F050):** RemovePlayerItem slot/üyelik kontrolü,
   callback dönüşlerinde handle doğrulaması ve yeniden link aramasıyla
   korundu. Holster başka active seçerse bu seçim/model korunur. Genel
   kaldırma item'ı öldürmez; weaponbox transfer yolu korunur.
3. **Cleanup ve regresyon:** selective yolun deferred Kill/owner temizliği,
   duplicate-ID legacy bit koruması ve DestroyItem self-deletion guard'ı
   eklendi. Ammo/train/suit selective yolda topluca sıfırlanmaz. Geniş ID'ler
   için yanlış bit shift yapılmaz; yeni sahiplik protokolü eklenmedi.

Önceki selective destek dışı uyarısı kaldırıldı; bu altküme artık uygulanmış
durumda. Bu **bütün server portu tamamlandı** demek değildir. İkinci strip
flag'inin anlamı, extended-ID sahiplik altyapısı, bozuk raw link kurtarma,
tam re-entrant pickup transaction ve gerçek save roundtrip hâlâ açık.
Sonraki araştırma default loadout context/map-config üreticisi; ardından
geri kalan oyuncu/observer/revive ve silah altyapısı dilimleri.

Doğrulama: **83 otomatik test** başarılı; strip fixture'ında 40 runtime
senaryosu ve iki binary kanıt testi var. Yeni 16 runtime senaryosu include/
exclude, aynı çağrıda duplicate, parser sınırları, high-ID, active koruması,
entity/player/item callback deletion ve invalid slot/cycle yollarını kapsar.
ASan/UBSan, pinned snapshot tekrar üretilebilirliği ve diff kontrolleri geçti.
Android ARM64 server/no-VGUI client Waf derlemeleri başarılı. Client kaynağı,
launcher/renderer, gerçek submodule'ler ve GitLab kopyası bu dilimde değişmedi.
ARMv7/iOS veya canlı harita/orijinal karşılaştırması yapılmadı; commit/push yok.

## 2026-12-01 — P2/P9 kırk altıncı dar iş: default loadout farkı

F051: co-op default fallback'te referans boş-liste dalında bulunmayan ek
68 adet 9mm kaldırıldı. Non-coop HL yolu ve silah pickup default ammo'su
değiştirilmedi. Mode/equip gate ve callback güvenliği korunur.

F052: sıradaki map/config context üreticisinin adresleri bulundu; varsayılan
server-settings dosyası önce uygulanıyor, map context daha sonra kalıcı
oyuncu loadout kaynağı olarak tutuluyor. Reader, altı alanlı kayıt parser'ı,
49 player/48 server kayıt isim tablosu ve init sırası snapshot/teste eklendi.
Bu **parser uygulaması değildir**; kayıt flag'leri, whitelist dışı girdiler,
tam ammo/alias dönüşümleri, config yenileme/save/restore ve context cleanup
sözleşmesi henüz açık. Tahmini exec/parser eklenmedi.

Doğrulama: **84 otomatik test** geçti; equipment fixture'ı co-op ve non-coop
boş fallback'i ayrı süreçte ASan/UBSan ile karşılaştırır. Snapshot tekrar
üretilebilirliği ve diff kontrolleri geçti. Android
ARM64 server/no-VGUI client Waf derlemeleri başarılı. Client/launcher/renderer/
GitLab kopyası değişmedi; ARMv7/iOS ve orijinal oyun üzerinde canlı test yok.

**Teste geçiş durumu:** şu anki uygulanan altküme test edilebilir; bütün
sunucu portu bitmiş değildir. Öncelikli smoke: canlı spawn/health/hareket,
ölüm/respawn, full ve selective strip → hızlı pickup/drop, ardından changelevel.
Config başlangıç ekipmanı, Sven'e özgü tüm silahlar, revive/observer, NPC/entity
aileleri ve sonraki P9–P13 kapsamları tamamlandı sayılmamalıdır.

## 2026-12-01 — P2/P4/P9 kırk yedinci–kırk dokuzuncu dar işler

1. **Reader / ömür (F053):** maps/<map>.cfg güvenli, altı alanlı parser ile
   bir kez yüklenir. Immutable shared snapshot callback reload/deletion
   sırasında listeyi yaşatır; ServerDeactivate ve yeni map eski veriyi bırakır.
   Yerel 1 MiB / 1024 kayıt bütçesi, gömülü NUL, path traversal, taşan token,
   alan ve uzun satır guard'ları eklendi. Bunlar protokol limiti değildir.
2. **Player dispatcher (F054):** uygun spawn gate'inde config loadout'u,
   starthealth/maxhealth, normal startarmor, longjump, nosuit biti, doğrulanmış
   yerleşik alias'lar ve 11 ammo komutu uygulanır. Dış weapon isimleri bir
   isim listesine eklenmez; prefix + gerçek factory/metadata yolu kullanılır.
   GPE replace/allow-default gate'i ve non-coop HL başlangıcı korunur.
3. **Kaynak hazırlama (F055):** world weapon precache sonrası config item'ları
   tekilleştirilir, weapon metadata/ammo registry'ye kaydedilir. Mevcut weapon
   precache helper'ına null-name, callback lifetime ve ID bounds koruması
   eklendi. Sunucu kaynağı CMake listesine ve mevcut Waf taramasına dahil.

**Doğrulama:** 87 otomatik test başarılı. Equipment fixture artık gerçek
config parser/Apply/Precache gövdelerini de ASan/UBSan ile çalıştırır;
ayrı precache fixture metadata sınırları ve callback deletion'ı denetler.
Ammo tabloları pinned binary aralıklarıyla karşılaştırılır; snapshot yeniden
üretilebilir ve root/HLSDK diff kontrolleri geçti. Android ARM64 server ve
no-VGUI client Waf derlemeleri başarılı; yalnız mevcut genel uyarılar görüldü.
Client kaynakları, launcher/renderer ve GitLab kopyası bu dilimde değişmedi.
ARMv7/iOS derlemesi veya orijinal oyun üzerinde canlı karşılaştırma yapılmadı.

Canlı smoke için scripts/tests/fixtures/sven-mapconfig.cfg eklendi; kullanım
ve beklenen sonuçlar validation.md içinde. Bu fixture otomatik testte okunur,
oyun veri dizinine kendiliğinden kopyalanmaz.

**Sıradaki dar işler:** default_map_settings.cfg ve map server/skill satırlarının
güvenli yürütme sözleşmesi; 30/50 tercihi olan ammo_9mmAR helper'ının modu;
extended armor, nosuit HUD yan etkileri ve medkit. Config reload/save komutları,
ammo registry kapasite politikası ve kalan P2/P4/P5 kapsamı da açık. Henüz
portlanmamış native weapon veya AngelScript sınıfı, config adı parse edildi
diye çalışır sayılmaz. Commit/push veya resvenclient senkronizasyonu yapılmadı.
## 2026-12-01 — P2/P9 ellinci–elli ikinci dar işler

- **F056:** default_map_settings.cfg → map ayarları sırası uygulandı. Gravity
  dahil 28 doğrulanmış düz cvar dalı yalnız mevcut backend'e yazılır; dosya
  içeriği ham komut olarak yürütülmez. Özel state/alias dalları henüz açık.
- **F057:** skillcfgfile kaydı, global skill → map_skl sırası ve mevcut HLSDK
  ikinci-seviye skill cvar'larına kontrollü float uyarlaması eklendi. Varsayılan
  player loadout'u ayrı tutulur; malformed/NaN/Inf girdileri reddedilir.
- **F058:** ammo_9mmAR normal 30 / mevcut classic cvar 1 ise 50 dalı eklendi.
  Orijinal latched classic controller ve nosuit ScoreInfo yan etkisi ayrıca açık.

**Doğrulama:** 89 otomatik test geçti; equipment fixture gerçek parser/yazıcı
gövdelerini ASan/UBSan ile çalıştırır. Snapshot tekrar üretilebilirliği geçti.
Android ARM64 server ve no-VGUI client Waf derlemeleri başarılı. ARMv7/iOS
derlemesi veya orijinal binary üzerinde canlı karşılaştırma yapılmadı.
Client kaynakları, launcher/renderer ve GitLab kopyası bu dilimde değişmedi.

**Sıradaki:** extended armor/maxarmor wire ve gameplay sözleşmesi, medkit,
özel server config dalları ve tam classic controller. Config reload/save,
nosuit relationship/ScoreInfo yan etkileri ve kalan P2/P4/P5 kapsamı açık.
Eski global exec skill.cfg yolu halen var; yeni reader'ın güvenlik politikasını
bütün legacy startup yollarına genelleme. Sunucu portunun tamamı bitmiş değildir.
## 2026-12-01 — P2/P6/P9 elli üçüncü–elli beşinci dar işler

- **F059:** startarmor/maxarmor, alan sırası ve spawn reset'i referansla
  doğrulanarak 1..32767 altkümesinde uygulandı. Sınır mevcut signed SHORT
  client okuyucusundan gelir; orijinal gameplay limiti olarak sunulmaz.
- **F060:** normal batarya pickup'ı oyuncunun armor kapasitesini kullanır;
  100 üstü dolum ve overfilled armor'un korunması regresyona eklendi.
- **F061:** func_recharge deny/grant aynı kapasiteyi kullanır; fazla juice
  tüketimi ve fractional tavan taşması önlenir. Ses/zamanlama değiştirilmedi.

Yeni armor fixture gerçek getter, MyTouch ve charger Use gövdelerini ASan/UBSan
ile çalıştırır. Config sıra/sınır/bozuk sayı ve Spawn tavan reset'i testlere
eklendi. Android ARM64 server/no-VGUI client derlemeleri başarılı. Son test
sayısı ve doğrulama sonucu validation.md kaydında tutulur; canlı orijinal,
ARMv7 ve iOS karşılaştırması henüz yok.

**Sıradaki:** medkit ve spawn gate'i, özel server config dalları; ayrıca tam
classic controller, suit/ScoreInfo yan etkileri ve genel TakeArmor API'si.
32767 üstü armor sözleşmesi, özel pickup miktar/flag'leri ve charger entity
ailesinin kalan keyvalue'ları açık. Server portu tamamlanmış sayılmaz.
Kullanıcı isteği gereği resvenclient değiştirilmedi; commit/push yok.
## 2026-12-01 — P2/P5/P9 elli altıncı dar iş ve medkit hazırlığı

**F062 uygulandı:** co-op'ta map/global skill yüklemesi sonrası bazı değerlerin
HL deathmatch sabitleriyle tekrar ezilmesi giderildi. Base skill refresh korunur;
deathmatch/teamplay yolu değişmedi. Charger/batarya native cvar tüketicileri
snapshot'a ve gerçek skilldata_t kullanan ASan/UBSan fixture'a eklendi.

**F063 araştırılıyor:** medkit/ammo factory, metadata, model seçimi ve temel
metot girişleri çözüldü. Heal/revive sözleşmesi tamamlanmadığı için işlevsiz
weapon kaydı veya spawn grant eklenmedi. Tüm silah portu tamamlanmış değildir.

Android ARM64 server derlendi; no-VGUI client hedefi de başarılı doğrulandı.
Tam otomatik test sonucu validation.md son kaydındadır. Orijinal oyun canlı
testi, ARMv7/iOS derlemesi yok. Client kaynakları ve resvenclient değiştirilmedi.
Sıradaki iş medkit primary/secondary hedef seçimi ve revive bağımlılıklarını
çözmek; özel map config dalları ve kalan önceki kapsamlar hâlâ açık.
## 2026-12-01 — P2/P6: vital pickup dikey dilimi (F064–F069)

- Ortak healthcap KeyValue, güvenli integer okuma ve save/restore eklendi.
- Healthkit ve batarya özel miktarı pev->health üzerinden alır; geçici cap,
  normal max-health/armor alanlarını değiştirmez. Nonnegative player grant
  yardımcıları eklendi; genel negatif TakeHealth/TakeArmor API'si açık.
- Healthkit'in çift cleanup/respawn sahipliği giderildi; CItem tek sahibi oldu.
- Haritanın özel modeli korunur; modern/classic fallback Precache ve Spawn
  tarafında aynı seçimi kullanır. Tam classic controller henüz yok.
- ItemTouch callback'leri EHANDLE/identity guard ve yeniden giriş kilidi ile
  korunur. Başarısız pickup tekrar denenebilir; sonraki item ömrü kilitlenmez.
- Respawn spot/time/origin, Materialize ses ve Restore geçici state sınırları
  korundu. Save alanı yalnız healthcap'tir; canlı pickup lock'u kaydedilmez.

Bu dilim 20 ayrı entity/weapon portu değildir. 20 davranış/sınır kontrol başlığı
ve callback invalidation matrisi validation.md içinde ayrıldı. Medkit heal/revive,
özel item flag'leri, bbox/sequence seçenekleri, item_inventory, charger ailesinin
özel alanları ve önceki açık kapsamlar tamamlanmış sayılmaz. Client kaynakları,
launcher/renderer, gerçek submodule'ler ve resvenclient değiştirilmedi.

Bu dilimin son doğrulaması: 96 otomatik test ve snapshot tekrar üretilebilirliği
geçti; Android ARM64 server/no-VGUI client derlemeleri başarılı. Cihazda canlı
harita veya ARMv7/iOS testi yapılmadı. Sonraki uygulama adayı medkit/revive
bağımlılıkları ve özel charger/harita ayarlarıdır; tam sunucu portu henüz bitmedi.

## 2026-12-01 — P4/P5 medkit ilk oynanabilir altkümesi (F070–F073)

- weapon_medkit/ammo_medkit gerçek factory/metadata ve normal primary heal
  eklendi; health ammo50/100, heal skill cvar, self-heal ve points gate.
- Native deploy animasyonu5/trip, holster0.5 ve idle0/1 dağılımı doğrulandı.
  Önceki metadata kaydındaki AddToPlayer/Deploy etiketi düzeltildi.
- Aktif/holstered zaman tabanlı regen ve owner lifetime/save alanları eklendi.
  Native her-frame yerine0.1 saniye Think; uzun aralıkta tek grant, bounded iş.
- Server-authoritative fallback: client prediction kodu değişmedi. Revive,
  poisoned-target dalı ve default spawn medkit grant **tamamlanmadı**.
  Secondary developer diagnostic ve deny sesi verir; no-op tamamlandı sayılmaz.
- `resvenclient`, launcher, renderer ve gerçek submodule'ler değiştirilmedi.

Sıradaki iş: secondary target/corpse eligibility ve gecikmeli revive'in player
state sözleşmesi; ardından native Sven silah registry'sinden sonraki dar silah
dilimi. Diğer Sven silahlarının tümü bu medkit dilimiyle portlanmış sayılmaz.

Son doğrulama: **98 otomatik test başarılı** (40.150 saniye), snapshot yeniden
üretilebilirliği dahil. Android ARM64 server ve no-VGUI client Waf derlemeleri
başarılı; üretilen server kütüphanesinde iki yeni factory export'u doğrulandı.
Root/HLSDK diff kontrolleri temiz. Canlı oyun, gerçek save/load, ARMv7 veya
iOS çalıştırma/derleme testi bu dilimde yapılmadı.

## 2026-12-01 — P2/P5 medkit oyuncu revival dilimi (F074–F077)

- Secondary deny stub kaldırıldı:2 saniye charge, hedefi tekrar doğrulama,
  50 ammo ve0.5 saniye gecikmeli gerçek oyuncu revival eklendi.
- Canlı state'e dönüş Spawn() veya loadout tekrarı değildir. Mevcut score,
  death, armor/max-health ve elde kalmış item'lar korunur; HUD/view/input reset'i
  mevcut sözleşmeden yapılır. Gib/observer/disconnected/invalid hedef reddedilir.
- Standing/duck hull kontrolü,10Hz retry ve4 saniye vazgeçme sınırı eklendi.
  Native entity-itme unstuck algoritması yerine muhafazakâr engel reddi vardır.
- Default co-op medkit grant'i mp_nomedkit gate'iyle eklendi; equip'in default
  bastırması korunur. Clock karışıklığı giderildi; owner countdown absolute
  world time ile artık kilitlenmez. Ölüm sonrası regen tekrar çalışabilir.
- `resvenclient`, launcher/renderer ve gerçek submodule'ler değiştirilmedi.

**Açık:** NPC revive/AI restoration, poison state, native co-op death inventory
(önceden düşen/silinen silahı geri üretmiyoruz), tam unstuck ve medkit client
prediction. Diğer Sven silahları henüz bütünüyle portlanmadı. Sonraki dar iş
death/drop/inventory'nin revival ile native sözleşmesi ve NPC corpse eligibility.

Son doğrulama: **100 otomatik test geçti** (44.102 saniye); snapshot tekrar
üretilebilirliği dahil tam keşif başarılı. Android ARM64 server ve no-VGUI
client Waf derlemeleri, iki Git ağacında diff kontrolü başarılı. Canlı iki
oyunculu oyun, gerçek save/load ve ARMv7/iOS derleme/cihaz testi yapılmadı.

## 2026-12-01 — P2/P4 ölüm envanteri ve revival retention (F078)

- Native server.dll death pack/rules/transfer yolları çıkarıldı; cvar kayıtları
  ve hedef disassembly aralıkları hash kontrollü snapshot'a eklendi.
- Co-op ölüm artık seçilmemiş bütün envanteri körlemesine silmez. Mod0 hiç,
  mod1 aktif ve ilişkili reserve, mod2 tüm silah/ammo aktarımı uygulanır;
  mp_dropweapons kapısı ve aktif metadata128 istisnası korunur.
- Gerçek respawn retained item'ları temizler; revival Spawn/loadout tekrarı
  yapmadığı için kalan item'ları korur. Aynı ölüm/reentry bir kez işlenir.
- Kutu spawn/pack lifetime kontrolleri, bounded zincirler, gerçek kabul edilen
  ammo sayısını düşme ve ID>=32 bitmask shift koruması eklendi.
- Client kaynakları, launcher/renderer, gerçek submodule'ler ve resvenclient
  bu dilimde değiştirilmedi.

**Açık:** native aktif silah world-drop sunumu (yerel weaponbox kullanılıyor),
özel player context override/yeniden deneme gate'leri ve revive sonrası otomatik
başka silah seçimi. NPC corpse/AI revival, poison, tam unstuck ve medkit client
prediction hâlâ açık. Sonraki dar iş NPC corpse eligibility/AI restore sözleşmesi;
kanıt olmadan generic NPC'ye yalnız health ekleyerek revival yapılmayacak.

Son doğrulama: **102 otomatik test başarılı** (48.120 saniye), hash/snapshot
tekrar üretilebilirliği dahil. Death transfer fixture'ı UBSan ile çalıştı.
Android ARM64 server ve no-VGUI client Waf derlemeleri başarılı. İki Git
ağacında diff kontrolü temiz. Canlı oyun, gerçek save/load, ARMv7 veya iOS
derleme/cihaz karşılaştırması yapılmadı; tam native eşdeğerlik ilan edilmez.

## 2026-12-01 — P5/P8 kalıcı NPC cesedi revival altkümesi (F079)

- Generic/scientist vtable'larından ortak eligibility/schedule/completion
  doğrulandı. Native NPC completion gerçekten virtual Spawn çağırır; player
  helper'ının Spawn kullanmama kuralı NPC'ye körlemesine taşınmadı.
- İlk ölümde sağlık/render/bbox snapshot'ı, kalıcı kanayan corpse eligibility
  ve gecikmeli aynı-entity Spawn/AI init eklendi. HL corpse max-health=5
  sayacı restore sağlık değeri olarak kullanılmaz; eski max-health'in yarısıyla
  canlanır. Native i386 offsetleri C++ alan düzenine kopyalanmadı.
- Yerel TASK_DIE parked corpse'ü Think=NULL yapar; sırf native Think gate'i
  yüzünden bütün NPC'lerin reddedilmesi önlendi. Normal corpse tick'i yoktur;
  yalnız pending işlem0.5 saniye gecikme/10Hz clearance/4 saniye timeout kullanır.
- Gerçek ölüm-öncesi bbox ile clearance, eski corpse Think'i geri koyma,
  clock/serial/lifetime guard ve yerel save alanları eklendi.
- Medkit sphere taraması player/NPC'yi bounded biçimde seçer. Charge sonunda
  hedef yeniden seçilir, NPC50 ammo tüketir ama player revive puanını vermez.
- Client kaynakları/launcher/renderer, gerçek submodule'ler ve resvenclient
  değiştirilmedi. Ortak basemonster header'ı için client yeniden derlendi.

**Açık:** native özel eligibility byte+0x604'ün anlamı; maker/cinematic/boss,
follow/squad ve dropped-equipment özel state'leri; native push-apart, poison
ve medkit prediction. Maker/fade/cinematic/ilk-spawn-dead dekor desteği bu
dilimde ilan edilmez. Sonraki dar iş native NPC özel eligibility/fade ve
poisoned-target sözleşmesini ayırmak; sonraki P5 silah registry'sine bundan
sonra devam edilebilir. Tüm NPC veya server rewrite tamamlanmadı.

Son doğrulama: **104 otomatik test geçti** (48.133 saniye), hash/snapshot
tekrar üretilebilirliği dahil. Gerçek NPC lifecycle gövdeleri ve medkit charge
fixture'ları UBSan ile çalıştı. Android ARM64 server ve no-VGUI client Waf
derlemeleri başarılı; MonsterReviveThink export'u doğrulandı. İki Git ağacında
diff kontrolü temiz. Gerçek harita/NPC, save/load, ARMv7 veya iOS karşılaştırması
yapılmadı; statik bulgu/build sonucu canlı native eşdeğerlik değildir.

## 2026-12-01 — P5/P8 map revival gate ve medkit forgiveness (F080–F081)

- Native KeyValue setter ile private+0x604 çözüldü: `is_not_revivable`.
  Map boolean gate, save alanı ve player/NPC başlangıç/pending ret yolu eklendi.
  Reset/Spawn bu map tercihini kendiliğinden açmaz. Hatalı/taşan integer
  önceki ayarı değiştirmez; native atoi'nin bozuk girdi davranışı taklit edilmez.
- Önceki "poison/special" primary dalı tahmini düzeltildi: save descriptor
  isim/offset/count kanıtı bunun PROVOKED/SUSPICIOUS memory ve enemy handle
  temizliği olduğunu doğruladı. Gerçek poison sistemi uygulandı denmiyor.
- Provoked canlı NPC medkit ile yatıştırılır; normal hostile ret korunur.
  Full-health zero-heal dalı ammo/puan üretmeden memory ve enemy kayıtlarını
  temizler. Overheal'den negatif heal/ammo üretimi clamp ile engellendi.
- Native dört old-enemy/current-enemy cleanup yerel alanlarla yapılır;
  damage counters, follow/squad/schedule state'i topluca sıfırlanmaz.
- Client kaynakları, launcher/renderer, gerçek submodule'ler ve resvenclient
  değiştirilmedi. Ortak basemonster header'ı için client yeniden derlendi.

**Açık:** maker/cinematic/boss/follow/squad/dropped-equipment özel revival
uyumluluğu, native push-apart ve medkit prediction. Native poison/time-based
hasar davranışı ayrı envanter işidir; F081'deki memory dalı bunun kanıtı değildir.
Sonraki aday P5 native silah registry'sinden sıradaki eksik silah dilimi;
tam server/NPC veya silah portu tamamlandı ilan edilmez.

Son doğrulama: **105 otomatik test başarılı** (54.070 saniye), hash/snapshot
tekrar üretilebilirliği dahil. Gerçek KeyValue/parser ve medic memory helper
gövdeleri UBSan fixture'larıyla doğrulandı. Android ARM64 server ve no-VGUI
client Waf derlemeleri ve iki Git ağacında diff kontrolü başarılı. Canlı
barney/scientist friendly-fire/medkit, gerçek save/load, ARMv7 veya iOS
derleme/oynanış karşılaştırması yapılmadı.

## 2026-12-01 — P1/P4 silah snapshot sınırları ve zoom alanı (F082)

- Eagle ön incelemesinde GetWeaponData aktarımının yerelde sınırsız raw-pointer
  zinciri kullandığı görüldü; yeni silah sınıfından önce bu bağımlılık ele alındı.
- Native server.dll0x1012d200 ve server.so0x0030a1f0 karşılaştırıldı:88-byte
  kayıt, ortak zoom offset0x30 ve silaha özgü ek writer yolu doğrulandı.
  Native256 kayıt yerel engine/clientin64 ID alanına kopyalanmadı.
- GetWeaponData artık bounded tarama, explicit-zero EHANDLE tabloları,
  metadata/ID/owner kontrolü ve callback lifetime/serial denetimi kullanır.
  Son üyelik taraması, callback'te silinen/unlink edilen kayıtları ayıklar;
  cycle/çakışma/yeni-tanınmayan link halinde kısmi snapshot temizlenir.
- Eksik ortak zoom alanı local getter ile yazılır; CPython/CCrossbow mevcut
  zoom state'ini verir. Player FOV'dan state tahmin edilmez. Nonfinite ortak
  timer'lar engellenir; finite throw sentinel/legacy user alanları korunur.
- Sabit-bütçeli scratch tabloları vardır, heap allocation veya yeni default
  print yoktur. Client algoritmaları, launcher/renderer, gerçek submodule'ler
  ve resvenclient değiştirilmedi; shared header için iki modül yeniden derlendi.

**Açık:** native per-weapon extension writer'lar,256 ID motor entegrasyonu ve
yerel UseDecrement filtresinin tam native prediction kapsamı. Eagle metadata
araştırıldı fakat weapon_eagle placeholder/factory eklenmedi; lazer/secondary,
bullet/skill ve özel snapshot sözleşmesiyle ayrı P5 dilimi gerekir. Önceki
NPC/maker/scripted/medkit prediction açıkları bu adımda tamamlanmadı.

Son doğrulama: **107 otomatik test geçti** (60.053 saniye), hash/snapshot
tekrar üretilebilirliği dahil. GetWeaponData ve gerçek EHANDLE gövdeleri
CLIENT_WEAPONS0/1 için ASan+UBSan ile çalıştı. Android ARM64 server/no-VGUI
client Waf derlemeleri ve iki Git ağacında diff kontrolü başarılı. Canlı
oyun/ping/prediction karşılaştırması, ARMv7 veya iOS derleme/cihaz testi yoktur.

## Ara çalışma — arcade client prediction

Kullanıcı isteğiyle sunucu portuna ara verildi. `arcade.bsp` kontrol
zincirleri ve Windows/Linux client hareket dalları incelendi; eksik WALK +
FL_FLY yolu ortak pmove'a eklendi. Tuş/button gönderimi korunur, sunucu
entity implementasyonları değişmedi. Kanıt ve test kapsamı:
`Documentation/development/sven-arcade-prediction.md`. Hedefli ASan/UBSan
testi ve ARM64 server/client Waf derlemeleri geçti; canlı arcade testi yok.
Sunucu yol haritasındaki sonraki kapsam bu ara düzeltmeyle tamamlanmış sayılmaz.

## 2026-12-01 — P5 revolver kontrol/reload dilimi (F083)

Sunucu portuna dönüldü. Mevcut357 sunucusunun HL multiplayer scope toggle'ı,
zaten scope'suz olan Sven client prediction ile çelişiyordu. Linux/Windows
factory/vtable ve secondary/holster/reload akışları karşılaştırıldı.

- Server secondary artık yalnız0.6 cooldown verir; player FOV'una dokunmaz.
- Spawn/deploy/idle server scope/body durumu düzeltildi; holster reload'ı
  ve eski pending sesi iptal eder, native'de olmayan holster animi üretmez.
- Server reload2.5 saniye; haritanın/camera'nın verdiği FOV korunur.
- Clientin mevcut Sven ve legacy yolları korunur; fixture dört farklı
  CLIENT_DLL/CLIENT_WEAPONS konfigürasyonunda gerçek metotları çalıştırır.
- Native delayed reload sesi araştırıldı, fakat soundcache/host prediction
  bağımlılığı çözülmeden yeni event veya çift ses eklenmedi. Bu ses yolu,
  classic modeller, primary/idle ve Eagle hâlâ açıktır.

`resvenclient`, launcher ve renderer değiştirilmedi. Sonraki P5 adayı
revolver primary/event/bullet sözleşmesi; ardından Eagle lazer/metadata ve
ek snapshot writer'ları. Tam silah veya tam sunucu uyumluluğu ilan edilmez.

Son doğrulama: **111 otomatik test geçti** (58.626 saniye), referans snapshot
tekrar üretilebilirliği ve iki arcade regresyonu dahil. Revolver gerçek
metot fixture'ı dört build konfigürasyonunda ASan/UBSan ile geçti. Android
ARM64 server/no-VGUI client Waf derlemeleri başarılı (2.067/1.930 saniye);
iki Git ağacında diff kontrolü temiz. Canlı oyun, native oynanış,
ARMv7/iOS veya gerçek save/load karşılaştırması yapılmadı.

## 2026-12-01 — P5 revolver primary/event dilimi (F084)

- Linux/Windows primary, cone selector ve event sender karşılaştırıldı.
- Server kuru ateş/sualtı0.75 cooldown, boş primary'de doğrudan reload
  yapmama ve dünya-zamanı modundaki relative atış timer'ı düzeltildi.
- Hareketli/duran/duck saçılma konileri ve weapon-volume1536 uygulandı.
- Fire event'i hasardan önce, zero float alanlar ve son-mermi bitiyle
  gönderilir. Yerel bullet enum'u korunur; native5 körlemesine kopyalanmadı.
- Damage callback sonrası silah/owner silinmesi, strip veya serial
  değişiminde freed state'e suit/timer erişimi engellendi.
- Clientin mevcut prediction/event davranışı, launcher/renderer,
  submodule'ler ve resvenclient değiştirilmedi.

**Kalan:** revolver custom damage/ortak bullet ve event reader ayrıntıları,
classic/idle/delayed reload sesi, Eagle ve diğer Sven server silahları;
NPC/entity aileleri, tam save/restore ve diğer P0–P11 açıkları. AngelScript
P12, opsiyonel Steam host P13 en son kalır. Bu dilim bütün rewrite'ın
tamamlandığı veya bütün silahların native eşitliği anlamına gelmez.

Son doğrulama: **112 otomatik test geçti** (61.859 saniye), referans
snapshot tekrar üretilebilirliği dahil. Gerçek PrimaryAttack/EHANDLE
fixture'ı dört CLIENT_DLL/CLIENT_WEAPONS kombinasyonunda ASan/UBSan ile
geçti; heap silinmesi ve serial değişimi senaryoları dahil. Android ARM64
server/no-VGUI client Waf derlemeleri başarılı (2.598/2.278 saniye), iki
Git ağacında diff kontrolü temiz. Canlı native hit/decal/oynanış,
ARMv7/iOS veya gerçek map/save-load testi yapılmadı.

## 2026-12-01 — P5 revolver idle dilimi (F085)

- Native Linux/Windows idle eşikleri, animasyon ID'leri ve süreleri çıkarıldı.
- Server'daki HL sabit idle süreleri yerine native seçim ve random'a bağlı
  saniye tabanlı deadline uygulandı; clientin eski dalı korundu.
- Gerçek x86 idle gövdesi44 senaryoda emüle edilip yerel C++ metotla
  karşılaştırıldı. Engine sınırları stub'dır; canlı oyun testi değildir.
- Reload clcheck'in statik sound tablosu olduğu doğrulandı; gerçek açık
  soundcache parser değil delayed-event ve host prediction entegrasyonudur.
- Classic modeller, override damage/ortak bullets, delayed reload sesi ve
  Eagle hâlâ açık. Sonraki P5 adayı Eagle factory/metadata/lazer dilimi;
  bu sınıfın çalışmayan placeholder'ı eklenmeyecek.

Sunucu portunun diğer silah/NPC/entity ve P0–P11 açıkları bitmedi. AngelScript
ve opsiyonel Steam host en sonda; resvenclient/launcher/renderer değişmedi.

Son doğrulama: **113 otomatik test geçti** (67.926 saniye), referans
snapshot tekrar üretilebilirliği dahil. Idle gövdesi dört client/server
timer konfigürasyonunda ASan/UBSan ile, ayrıca44 Windows x86 emülasyon
senaryosunda karşılaştırıldı. Android ARM64 server/no-VGUI client Waf
derlemeleri başarılı (2.756/2.373 saniye); iki Git ağacında diff kontrolü
temiz. Canlı native oyun/model/ses, ARMv7 veya iOS testi yapılmadı.

## 2026-12-02 — Eagle lazer entity'si ve snapshot genişletme dilimi (F086)

- Eagle Linux/Windows factory/vtable, metadata ve snapshot writer'ı
  karşılaştırıldı; lazer kurulum, görünür lazer ve atış modu ayrımı çıkarıldı.
- Eksik `desert_eagle_spot` entity'si scale0.35 ve native render/gizleme
  davranışıyla eklendi. RPG spot'u ve çalışan client değiştirilmedi.
- GetWeaponData'ya silaha özel writer dispatch'i eklendi. Mevcut HL
  alanları korunur; callback sonrası yaşam süresi/owner/ID doğrulanır.
- Native Eagle writer'ı iki binary'de12 emülasyon senaryosuyla kontrol
  edildi. Yerel spot ve snapshot kodu sanitizer fixture'larında test edildi.

**Henüz bitmedi:** Eagle silah sınıfı/factory, atış/reload/lazer takibi,
yerel prediction/state eşlemesi ve save/restore. Bu turda placeholder
weapon eklenmedi. Sonraki dar iş gerçek Eagle'ın owner güvenliği ve
atış/deploy akışı; sonraki parça secondary/reload ve client prediction
entegrasyonudur. Revolver classic/delayed sound/custom damage ve diğer
P0–P11 açıkları da sürüyor. AngelScript ve Steam host en sonda kalır.

`resvenclient`, launcher, renderer ve gerçek submodule'ler değiştirilmedi.
Son doğrulama: **116 otomatik test geçti** (73.907 saniye), referans
envanterinin yeniden üretimi dahil. Spot/snapshot fixture'ları ASan/UBSan
ile, snapshot CLIENT_WEAPONS0/1 ile geçti; native Eagle writer'ı12
Windows/Linux emülasyon senaryosunda kontrol edildi. Android ARM64 server
ve no-VGUI client Waf derlemeleri başarılı (46.442/21.221 saniye);
server export'unda desert_eagle_spot mevcut. İki Git ağacında diff kontrolü
temiz. Canlı oyun, ARMv7 veya iOS doğrulaması yapılmadı.

## 2026-12-02 — Eagle sunucu otoriteli silah dilimi (F087)

- `weapon_eagle` gerçek factory ve global precache listesine eklendi.
- Metadata/pickup/deploy/holster, atış/secondary/reload/idle ve lazer takip
  akışı native Windows/Linux kayıtlarına göre uygulandı.
- Native Eagle hasarının357 skill değerinin2/3'ü olduğu çıkarıldı; mevcut
  bullet ID'leri korunarak ayrı semantik bullet türü eklendi.
- Damage/trace sonrası entity/owner silinmesi ve strip/serial değişimine
  karşı koruma eklendi. Lazer yalnız gerektiğinde oluşturulur ve holster/
  silah kaldırılmasında temizlenir. Save alanları ve world-time timer'ları
  kaydedildi; gerçek save/load henüz test edilmedi.
- Yerel prediction köprüsü hazır olmadığı için bu silah cl_lw0/1'de sunucu
  otoritelidir. Eski client veya diğer silahların prediction'ı değiştirilmedi.

**Kalan:** Eagle prediction/state köprüsü, ortak bullet/override ayrıntıları,
cvar raw mask semantiği, player reload pozu ve canlı karşılaştırma. Native script hook'ları P12'ye
aittir. Sonraki aday bu prediction sözleşmesi ve player animasyon sınırı;
revolver classic/delayed sound, diğer Sven silahları ve P0–P11 açıkları sürer.
AngelScript ve opsiyonel Steam host en sonda kalır.

`resvenclient`, launcher ve renderer değiştirilmedi. Son doğrulama:
**119 otomatik test geçti** (73.984 saniye), referans snapshot yeniden
üretimi dahil. Gerçek Eagle sınıfı/DefaultReload/EHANDLE fixture'ı iki
CLIENT_WEAPONS konfigürasyonunda ASan/UBSan ile geçti; kesirli hasar case'i
ayrı çalıştırıldı. Gerçek Windows idle gövdesiyle28 emülasyon senaryosu
eşleşti. ARM64 server ve no-VGUI client Waf derlemeleri başarılı
(son server0.831, client12.420 saniye); weapon_eagle/desert_eagle_spot
export'ları mevcut. İki Git ağacında diff kontrolü temiz.
Canlı oyun, gerçek save/load, ARMv7 veya iOS testi yapılmadı.

## 2026-12-02 — Eagle genel oyuncu reload pozu (F088)

- Native server reload helper ve Windows/Linux SetAnimation seçim/sequence
  akışı incelendi; PLAYER_RELOAD=6 / ACT_RELOAD32 sözleşmesi çıkarıldı.
- Standing/crouch reload prefix lookup ve sequence reset eklendi;
  PLAYER_WALK pozu reload tamamlanmadan kesmez, gait çalışmaya devam eder.
- Eagle yalnız başarılı reload'da oyuncu reload pozu ister. R spamı pozu
  yeniden başlatmaz; holster eski reload'un yeni silaha kalmasını önler.
- Eksik sequence ve terminatörsüz anim extension güvenle ele alınır.
  Eski player anim enum değerleri ve çalışan client prediction korunur.

**Kalan:** Eagle prediction/state köprüsü, native weapon-specific reload
dalı ve diğer player pose/gait ayrıntıları, ortak bullet/override, cvar raw
mask semantiği ve canlı/save-load karşılaştırması. Diğer Sven silahları ve
P0–P11 açıkları sürüyor; AngelScript ve Steam host en sonda.

`resvenclient`, launcher ve renderer değiştirilmedi. **122 otomatik test
geçti** (72.315 saniye), referans snapshot yeniden üretimi dahil. Gerçek
SetAnimation ve Eagle fixture'ları ASan/UBSan ile geçti; native Windows
reload/yürüme akışında sekiz çağrı karşılaştırıldı. ARM64 server ve
no-VGUI client Waf derlemeleri başarılı (37.420 ve 19.316 saniye).
Canlı oyun/ARMv7/iOS/save-load testi yapılmadı.

## 2026-12-02 — Revolver üç küçük dilim (F089–F091)

- F089: native modern/hlclassic world/view/player model yolları doğrulandı;
  mevcut classic seçim politikasıyla Spawn/Deploy'a uygulandı, iki aile
  precache edilir. Bütün classic controller/HUD portu değildir.
- F090: başarılı reload'da1.5 saniye gecikmeli clcheck sound4 olayı eklendi;
  eski server idle ses tekrarı kaldırıldı. Yerel prediction sınırı nedeniyle
  event owner'ı da içerir; çalışan client/prediction davranışı değiştirilmedi.
- F091: revolver reload pozu, R-spam/ammo-clip korumaları ve holster'da
  viewmodel/yerel reload pozunun temizlenmesi eklendi.

**Kalan:** Eagle/native prediction köprüsü, revolver ortak bullet/custom
damage ayrıntıları, tam classic controller/HUD/replacement, diğer player
animasyonları ve P0–P11 açıkları. AngelScript/Steam host en sonda.

Native reload iki binary'de12 emülasyon çağrısıyla, yerel metotlar dört
client/prediction konfigürasyonunda ASan/UBSan ile doğrulandı. Gerçek
EV_ClCheck okuyucu testi ve önceki44 native idle senaryosu geçti.
**125 otomatik test geçti** (85.766 saniye), referans snapshot yeniden
üretimi dahil. ARM64 server ve no-VGUI client Waf derlemeleri başarılı
(42.700 ve18.777 saniye). İki Git ağacında diff kontrolü temiz.
Canlı oyun, ARMv7/iOS/save-load testi yapılmadı; resvenclient değiştirilmedi.

## 2026-12-02 — Revolver harita hasar override'ı (F092)

- Native Spawn dmg capture ve Primary float→int aktarımı Windows/Linux
  talimatlarından doğrulandı; harita hasarı artık atışa iletilir.
- Bozuk/negatif/taşan değerler default skill hasarına döner; ARM cast UB
  engellenir. Client/prediction/wire davranışı değiştirilmedi.
- Snapshot yerel FIELD_FLOAT save alanıyla korunur; base/field hata
  yayılımı test edildi. Native save dosyası uyumluluğu iddiası yoktur.

Dar sanitizer ve14 native talimat-parçası senaryosu geçti. **127 otomatik
test geçti** (103.163 saniye), referans snapshot yeniden üretimi dahil.
ARM64 server ve no-VGUI client Waf derlemeleri başarılı (51.180 ve22.678
saniye). İki Git ağacında diff kontrolü temiz. Canlı oyun,
ARMv7/iOS/gerçek save-load testi yapılmadı; resvenclient değiştirilmedi.

**Sıradaki aday:** ortak bullet explicit-damage/gib/hitgroup sözleşmesinin
küçük bir dilimi. Eagle prediction/state, classic controller/HUD ve
diğer P0–P11 açıkları sürüyor; AngelScript ve Steam host en sonda.

## 2026-12-02 — Tabanca özel hasarında gib eşiği (F093)

- Native descriptor/branch ile m_iMaxHealth'e dayalı eşik doğrulandı;
  revolver/Eagle pozitif override'ında sabit16 kaldırıldı. Monster olmayan
  hedef NEVERGIB kullanır. Diğer bullet ailelerinin flag portu yapılmadı.
- Başlatılmayan mevcut max-health save alanı canlı monster/player spawn
  yollarında yakalanır; player config callback'i sonrası geçerli handle
  ile yenilenir. Corpse max_health decal sayacı eşiği artık değiştirmez.
- Ortak player override yalnız pozitif hasar kabul eder. Client prediction,
  wire mesajları, renderer/launcher ve resvenclient değiştirilmedi.

144 native flag seçimi ve dar sanitizer/spawn kontrolleri geçti.
**130 otomatik test geçti** (145.532 saniye). Başlangıçta ölü NPC init'ine
ilişkin kanıt eksikliği nedeniyle o yola eklenen capture son kontrolde
çıkarıldı; referans snapshot yeniden üretildi, bullet3/spawn4/monster-revive2
olmak üzere ilgili9 test tekrar geçti. Native özel dead-init portu yapılmadı.
ARM64 server/no-VGUI client derlemeleri başarılı (96.342/30.625 saniye);
son daraltmadan sonraki server derlemesi de geçti (3.982 saniye).
İki Git ağacında diff kontrolü temiz. Canlı oyun/ARMv7/iOS/gerçek
save-load karşılaştırması yapılmadı.

**Kalan:** diğer bullet türlerinin flag/mesafe/hitgroup/penetration
sözleşmeleri, native health setter/init kapsamı, Eagle prediction/state,
classic controller/HUD ve diğer P0–P11 açıkları. AngelScript/Steam host son.

## 2026-12-02 — 9mm/MP5 özel hasar flag'leri (F094)

- Native1/2 bullet eşlemesi default skill dispatch ve cvar kayıtlarıyla
  doğrulandı; 9mm/MP5 override hasarında sabit16 yerine F093 max-health
  eşiği kullanılır. Nonmonster NEVERGIB ve eşit/üstü ALWAYSGIB korunur.
- Ortak helper genelleştirildi. Default skill hasarı, eski pistol flag'leri,
  sağlık kaydı ve kapsam dışı buckshot davranışı değiştirilmedi.
- Native matris288 flag senaryosuna genişletildi; default skill reader
  iki binary'de4 çağrıyla karşılaştırıldı. Gerçek yerel metot fixture'ı
  sanitizer ile0/negatif ve pozitif override yollarını denetler.

**131 otomatik test geçti** (127.063 saniye), referans snapshot yeniden
üretimi dahil. Native flag matrisi288 senaryo ve default skill dispatch4
çağrı geçti; gerçek metot fixture'ı ASan/UBSan ile doğrulandı.
ARM64 server derlemesi başarılı (2.013 saniye); no-VGUI client Waf hedefi
güncel ve başarılı (0.358 saniye, bu dilimde client derlemesi gerekmiyor).
İki Git ağacında diff kontrolü temiz.
Client prediction/wire, renderer/launcher ve resvenclient değiştirilmedi.
Canlı oyun/ARMv7/iOS/gerçek save-load karşılaştırması yapılmadı.

**Kalan:** buckshot/native9 özel override, diğer bullet damage türleri,
hitgroup/penetration/mesafe/callback ömrü; native health setter/init,
Eagle prediction/state, classic controller/HUD ve diğer P0–P11 açıkları.
AngelScript/Steam host en sonda.

## 2026-12-03 — Buckshot hasar maskesi (F095)

- Native buckshot ID7, iki binary'nin default skill dispatch ve
  `sk_plr_buckshot` descriptor'larıyla doğrulandı. Native9 ayrı bir daldır;
  önceki "buckshot/native9" aday ifadesi aynı ID olarak yorumlanmamalıdır.
- Default ve pozitif özel hasarda native ek04000000 bayrağı uygulanır.
  Özel hasar sabit16 yerine F093 ortak max-health gib eşiğini kullanır;
  nonmonster NEVERGIB korunur. Default skill miktarı değişmez.
- Pellet sayısı, saçılma, ses/decal/bubble akışı, client prediction/wire,
  renderer, launcher ve resvenclient değiştirilmedi. Ek bayrağın bütün
  hasar alıcılarındaki etkisi bu dar gönderici portuyla tamamlanmış sayılmaz.

**136 otomatik test geçti** (117.219 saniye), referans snapshot yeniden
üretimi dahil. Native flag matrisi360 senaryo, default skill dispatch6
çağrı; gerçek yerel metot ASan/UBSan fixture'ı geçti. ARM64 server Waf
derlemesi başarılı (1.770 saniye). Bu dilimde client kaynağı değişmedi,
ayrı client derlemesi gerekmiyor. İki Git ağacında diff kontrolü temiz.
Canlı oyun, ARMv7/iOS ve gerçek save-load/hasar karşılaştırması yapılmadı.

**Sıradaki aday:** native9 kimliği/çağıranları veya ortak trace/callback
ömrü. Diğer bullet türleri, ek bayrağın alıcıları, hitgroup/penetration/
mesafe; native health setter/init, Eagle prediction/state, classic
controller/HUD ve diğer P0–P11 açıkları sürüyor. AngelScript/Steam host son.

## 2026-12-03 — Toplu hasarda hedef ömrü (F096)

- Native Windows/Linux Clear/Add/Apply akışı çıkarıldı: merge, flag OR'u,
  hedef değişiminde inflictor/inflictor flush ve tüketmeyen tekrar Apply
  davranışı korunur. İki binary'de gerçek talimatlar emüle edildi.
- Yerel MULTIDAMAGE yapısı değişmeden EHANDLE sidecar'ı eklendi. Free,
  killme, serial/private değişimi ve aynı adreste yeniden oluşturulan
  hedeflere eski hasar uygulanmaz. Flush callback'inde silinen yeni hedef
  tekrar denetlenir; eski hasar ikinci kez vurulmaz, callback'in Clear/Add
  ile kurduğu yeni kuyruk korunur.
- ServerDeactivate tekrarlı çağrıda da kaydı temizler; ServerActivate
  entity callback'lerinden önce boş kuyrukla başlar. Bu bağımsız güvenlik
  katmanıdır; native'de aynı guard'lar varmış gibi raporlanmaz.

**139 otomatik test geçti** (110.278 saniye), referans snapshot yeniden
üretimi dahil. Son lifecycle temizliği sonrasında ilgili **24 test tekrar
geçti** (31.835 saniye): gerçek handle/accumulator/lifecycle sanitizer,
native emülasyon, foundation/equipment/spawn ve weapon protocol kontrolleri.
ARM64 server derlemeleri başarılı (3.356 ve son hâliyle3.258 saniye).
Client/prediction/wire, renderer/launcher ve resvenclient değiştirilmedi;
ayrı client derlemesi gerekmiyor. İki Git ağacında diff kontrolü temiz.
Canlı oyun, ARMv7/iOS ve gerçek save-load karşılaştırması yapılmadı.

**Kalan:** TraceAttack sonrası impact sound/decal ve shooter/attacker/
inflictor ömrü; genel nested damage izolasyonu, native9 kimliği, diğer
bullet/hitgroup/penetration/mesafe, health setter/init, Eagle prediction,
classic controller/HUD ve P0–P11 açıkları. AngelScript/Steam host en sonda.

## 2026-12-03 — Player mermi isabeti hedef ömrü (F097)

- Native Windows/Linux target/world çözümlemesi ve TraceAttack→sound
  sırası statik olarak karşılaştırıldı; sabit i386 offsetler koda taşınmadı.
- Player FireBulletsPlayer başlangıçta eksik/geçersiz private hedefi güvenle
  atlar. Hasar ve sound callback'leri arasında EHANDLE/trace.pHit kimliği
  denetlenir; silinen/değişen hedefe sound/decal ve cam rendermode erişimi
  sürdürülmez. Bu bağımsız hardening'dir; tam native efekt eşitliği değildir.
- Geçerli hasar/flag ve yerel efekt sırası, world fallback, kalan pellet'ler,
  bubble izleri ve son Apply korunur. Yeni allocation/cache/tarama yoktur.
- Kullanıcının ayrı görsel isteği: touch-orbit kilit karesi alfa128→100,
  yaklaşık11 yüzde puan daha saydam. Boyut ve hit alanı değişmedi.

**140 otomatik test geçti** (102.359 saniye), referans snapshot yeniden
üretimi dahil. Gerçek bullet/health/handle metotları ve yeni callback
senaryoları ASan/UBSan ile; önceki360 native flag ve6 skill dispatch
kontrolüyle beraber geçti. Touch-orbit testi çerçevenin dört kenarında
alfa100'ü doğrular. ARM64 server/client Waf derlemeleri başarılı
(1.146/3.490 saniye); gerçek VGUI başlıklarıyla client syntax kontrolü geçti.
İki Git ağacında diff kontrolü temiz. Prediction/wire, renderer/launcher
ve resvenclient değiştirilmedi. Canlı oyun, ARMv7/iOS ve gerçek save-load
karşılaştırması yapılmadı.

**Kalan:** NPC FireBullets impact karşılığı, shooter/attacker/inflictor
ömrü, daha erken virtual callback'ler ve sound helper'ın iç callback'leri;
genel nested damage izolasyonu, native9 kimliği ve efekt/diğer bullet/
hitgroup/penetration/mesafe açıkları. Health setter/init, Eagle prediction,
classic controller/HUD ve diğer P0–P11 işleri sürüyor. AngelScript/Steam host son.

## 2026-12-03 — Sniper rifle sunucu dilimi (F098)

- server.dll/server.so vtable/metadata, primary/secondary, staged reload
  helper ve idle incelendi; metadata ve reload/finish talimatları iki
  orijinal binary'de Unicorn ile yürütüldü. Kaynak/hash/adresler findings'de.
- weapon_sniperrifle ve ammo_762 eklendi:5+15, zoom20/default sentinel0,
  scoped/unscoped spread, fire/zoom event'leri, iki aşamalı boş ve kısmi
  reload, ammo transferi, holster/death/owner kaybı ve yerel save alanları.
  CLIENT_WEAPONS=1 altında sunucu otoriteli idle timer'ı ayrı düzeltildi.
- Native4 skill/override maskeleri farklıdır; override ek0x04000000
  içerir.432 native flag kombinasyonu ve8 skill çağrısıyla doğrulandı.
  sk_plr_762_bullet kaydı native gibi unsuffixed/default0; skill.cfg yükler.
- Eksik weapon_9mmar alias'ı iki binary'nin ortak factory jump'ıyla
  doğrulanarak CMP5'e bağlandı. CMake/Waf registry ve precache tamamlandı.
- Tüm silahları bitmiş saymak yerine inventory.md'de HL temeli, kısmi Sven
  uyarlaması ve henüz olmayan sınıflar ayrı kapsam matrisiyle kaydedildi.

İlk tam koşuda yeni pickup yazıcısını dışlayan eski sabit12 test sayısı
yakalandı; test tüm yazıcıların gerçek payload'ını sınayacak biçimde düzeltildi.
Son kaynak hâliyle **144 otomatik test geçti** (96.536 saniye); ölüm/holster
zoom temizliği ve uzun frame'de transfer→finish→attack sırası dahil.
Client ARM64 derlemesi15.582 saniyede, son server derlemesi1.272
saniyede geçti; yeni entity/Think export'ları nm ile doğrulandı. cl_dll
kaynakları, renderer/launcher, gerçek submodule'ler ve resvenclient değiştirilmedi.

**Kalan:** tüm Sven silahları tamamlanmadı. M16/M249/Uzi/dual Uzi,
shockrifle/spore/minigun, grapple/displacer ve pipewrench/saw sınıfları;
HL silahlarının kalan Sven farkları, sniper/Eagle native prediction köprüsü,
zoom izin API'si ve genel hasar/efekt karşılaştırması açık. ARMv7/iOS,
gerçek save/load ve canlı orijinal oyun karşılaştırması yapılmadı.

## 2026-12-03 — M249/SAW sunucu dilimi (F099)

- Native server.dll/server.so vtable, metadata, factory alias, reload helper
  ve finish akışı çıkarıldı. İki binary'de metadata/reload talimatları,
  Linux'ta402 body kombinasyonu Unicorn ile yürütüldü.
- weapon_m249/weapon_saw aynı sınıfa eklendi; ammo_556100 ve
  ammo_556clip30 ayrı pickup'ları,200 clip/600 reserve ve ID24 kaydı tamamlandı.
- Legacy/modern seçim silah adı/cvar üzerinden değil modelin deploy
  bodygroup metadata'sıyla yapılır. Byte tabanlı güvenli parser, sabit8 girişlik
  harita ömürlü cache, geçici buffer temizliği eklendi; Think/fire/idle'da IO yok.
- Model tipine göre staged reload/finish, body, primary/event, spread/punch,
  holster/owner kaybı ve callback'te silinme korumaları uygulandı. Ammo transferi
  ortak ItemPostFrame'de kaldı; geç frame'de ikinci transfer/erken atış önlendi.
- Native3 hasar kaynağı sk_556_bullet (sk_plr_556_bullet değil) ve pozitif
  override'ın ek bayrağı doğrulandı.504 native flag kombinasyonu/10 skill
  dispatch çağrısı, önceki silahları da kapsayan gerçek yerel testlerle geçti.

**Son doğrulama:**147 otomatik test başarılı (103.295 saniye), referans
snapshot yeniden üretimi dahil. Gerçek weapon/handle/reload/parser/cache
kodları ASan/UBSan ile iki timer modelinde sınandı. ARM64 server1.105 saniye,
client20.355 saniyede derlendi. Yeni entity/Think export'ları nm ile görüldü;
iki Git ağacında diff kontrolü temiz. cl_dll kaynakları, renderer/launcher,
gerçek submodule'ler ve resvenclient değiştirilmedi.

**Sıradaki:** M16; ortak556 altyapısı hazır, burst/loaded grenade/projectile
ve secondary clip sözleşmesi ayrıca araştırılacak. Uzi/dual Uzi, shockrifle/
spore/minigun, grapple/displacer ve pipewrench hâlâ açık. Genel model
replacement, native prediction köprüleri, map-config ammo_556200 çarpanının
ayrı sözleşmesi ve hasar/efekt karşılaştırmaları tamamlanmadı. Canlı oyun,
ARMv7/iOS ve gerçek save/load testi yapılmadı; tüm P5 bitmiş sayılmaz.

## 2026-12-03 — M16 sunucu dilimi, dokuz bağlantılı iş (F100)

1. İki pinned server binary'sinde M16 vtable/metot/metadata sözleşmeleri
   çıkarıldı; primary ve grenade yükleme/ateş talimatları Unicorn'da yürütüldü.
2. weapon_m16 ID25/slot2/position3, clip30/reserve600/default60,
   ARgrenades10 kayıtları; CMake/Waf ve global weapon precache eklendi.
3. Üçlü burst/0.07 aralık/0.5 gate, native cone/event alanları ve F099
   ortak556 damage dispatch'i uygulandı; sınırsız frame catch-up yok.
4. Reload6/gate3, burst sırasında R spam engeli, ortak tek ammo transferi,
   idle2/3 ve holster/deploy zamanları tamamlandı.
5. Grenade yükleme1.5, loaded/reserve ayrımı ve son yüklü bombanın
   reserve0 iken de kullanılabilmesi uygulandı; ateşte ikinci reserve düşüşü yok.
6. Mevcut contact grenade factory üzerinden forward1000, standing/duck
   source farkı, gravity0.7/avelocity2000 ve unsuffixed native skill kaydı
   eklendi. İki gerçek native factory ayrıca Unicorn'da çalıştırılarak
   gravity/avelocity/skill90/nextthink100.1 sonuçları doğrulandı; engine
   allocator/Spawn/SetOrigin/angle dönüşü test dublörleriyle izole edildi.
7. GetSecondaryClip ve SecondaryAmmoIndex sanal override'ları mevcut HUD
   yazıcısına bağlandı;1|9 loaded/reserve sayıları ayrı kaldı.
8. Owner EHANDLE, burst/loaded/damage ve timer save alanları; holster,
   owner/serial kaybı, ölüm ve event/bullet/sound callback temizliği eklendi.
9. Native karşılaştırmalı ve gerçek yerel kodla ASan/UBSan testleri,
   envanter snapshot'ı, protokol/kanıt/test kayıtları güncellendi.

İlk tam koşuda ortak pickup-writer fixture'ının yeni M16 burst alanını
modellemediği görüldü; fixture genişletildi, gerçek writer/client reader
testi tekrar geçti. **Son tam koşu150 test başarılı (118.249 saniye).**
İki CLIENT_WEAPONS timer modeli,5/33.333/200/1000ms burst frame aralıkları,
R/attack spam, loaded last grenade, secondary sanal dispatch, gerçek yerel
CGrenade::ShootContact ve ortak ammo transfer prefix'i sınandı.
ARM64 server2.247 saniyede, client cache doğrulaması0.302 saniyede geçti;
weapon_m16 export'u nm ile doğrulandı. İki Git ağacında diff kontrolü temiz.
Client kaynakları, launcher/renderer, gerçek submodule'ler ve resvenclient
değiştirilmedi. Bu dokuz bağlı iş, dokuz silah/aile portu anlamına gelmez.

**Sıradaki:** Uzi/dual Uzi; metadata, akimbo sahipliği/ikinci clip ve event
sözleşmesi önce araştırılacak. M16/M249/sniper için native prediction
köprüleri, genel model replacement ve tam grenade explosion/Think/efekt
uyumu açık. M16 mevcut client event'inin görsel/ses eşitliği, canlı
drop/strip/respawn/save/load/changelevel karşılaştırması, ARMv7/iOS testi
yapılmadı. P5 ve genel P0–P11 kapsamı henüz tamamlanmadı.

## 2026-12-03 — Uzi/akimbo temeli ve mühimmat dilimi (F101)

- İki pinned server binary'sinde ortak Uzi factory, single/dual metadata
  ve prediction extra writer gerçek talimatlarla karşılaştırıldı. OrtakID17,
  slot1/position3, clip32/reserve250, weight15/20 ve flags32 kaydedildi.
  iuser3 dual mode/iuser4 ikinci clip sözleşmesi16 kombinasyonla doğrulandı.
- ammo_uziclip sunucu entity'si eklendi:32 adet9mm,250 carry,
  models/w_uzi_clip.mdl, map model override ve pickup entity'sine bağlı ses.
  CMake/Waf ve global ammo precache tamamlandı. GiveAmmo callback'inde
  silinmiş/değişmiş pickup üzerinden ses gönderilmez; mevcut ortak ammo
  mesajları ve9mm kapasitesi değişmedi.
- Native ammo factory/model getter ve generic AddAmmo iki binary'de
  emüle edildi: grant/ret, payload miktarı/adı/kapasitesi, sesin pickup'a
  bağlanması ve ret halinde ses bastırılması doğrulandı. Allocator,
  constructor/Spawn/GiveAmmo/engine sound dublörleri kullanıldı.
- Dual reload'un ayrı fazlar, iki şarjör ve shared RNG ile ilk taraf
  seçimi kullandığı bulundu. Duplicate pickup/ownership/dual toggle/drop
  yollarının adresleri kaydedildi. Bu akışlar henüz portlanmadı; client
  prediction kodundaki tek seferde sağ→sol transfer sunucu yerine kopyalanmadı.

**Doğrulama:**153 otomatik test başarılı (106.565 saniye). Gerçek yerel
ammo sınıfı/handle/validation ASan/UBSan ile kapasite, full reddi,100 tekrar,
null/non-player, model override, callback'te silinme/serial değişimiyle geçti.
ARM64 server2.689 saniyede, client cache kontrolü0.319 saniyede başarılı;
ammo_uziclip export'u nm ile doğrulandı. Referans snapshot yeniden üretildi;
iki Git ağacında diff kontrolü temiz. Client/launcher/renderer, gerçek
submodule'ler ve resvenclient değiştirilmedi.

**Sıradaki:** Uzi silah state makinesi. Önce akimbo pickup'ında ikinci
şarjör/artan mermi korunumu, iki reload fazının transfer anı, iptal/holster
ve ikinci silahı ayırma karşılaştırılacak; ardından küçük bir sunucu silah
dilimi uygulanacak. weapon_uzi/weapon_uziakimbo için no-op veya eksik alias
kayıt edilmedi. Mühimmatın eklenmesi silahların tamamlandığı anlamına gelmez.
Canlı map/pickup/respawn/save/load, ARMv7/iOS ve native prediction açık.

## 2026-12-03 — Uzi önkoşulu: ortak reload aktarımı (F102)

- Ortak native clip transferi Windows0x102aab40/Linux0x0056006a
  gerçek talimatlarla karşılaştırıldı;700 çift/1400 helper çağrısında
  iki şarjör sırası, reserve azalması ve mermi korunumu doğrulandı.
- Server-only TransferReloadAmmo eklendi ve ortak ItemPostFrame reload
  bitişine bağlandı. Negatif/taşan index, clip/kapasite, null owner ve
  signed taşma sınırları korundu. Client reload aritmetiği değiştirilmedi.
- Uzi duplicate pickup extraction ön eki iki binary'de144 durumla
  doğrulandı: ikinci clip'e32 üst sınırı ve artanın default ammo'ya
  aktarımı; iki clip boşken native32 sonucu ayrıca kaydedildi. Sonraki
  extraction/ownership/animasyon akışı henüz uygulanmış sayılmıyor.
- Gerçek helper ve reload bitiş prefix'i ASan/UBSan ile iki timer modelinde
  sınandı; M16/M249/sniper fixture'ları ortak helper'a geçirildi.

**Doğrulama:** hedefli3 test geçti (2.641 saniye); tam156 test başarılı
(114.270 saniye). ARM64 server46.295 ve client15.797 saniyede derlendi.
Referans snapshot yeniden üretildi; iki Git ağacında diff kontrolü temiz.
Orijinal binary çalıştırılarak canlı oyun karşılaştırması yapılmadı;
Unicorn sonuçları belirtilen fonksiyon/ön ek kapsamındadır. Client kaynakları,
launcher/renderer, gerçek submodule'ler ve resvenclient değiştirilmedi.

**Sıradaki:** Uzi iki fazlı reload/iptal/holster, duplicate extraction sonrası
sahiplik ve ikinci silahı ayırma sözleşmesi; sonra küçük server Uzi dilimi.
Native bullet9 hasar dispatch'i henüz yerel9mm enum'una eşlenmedi. Uzi silah
sınıfı yok; ammo ve ortak helper eklenmesi akimbo portu tamamlandı demek değil.
ARMv7/iOS, gerçek map ve cl_lw0/1/save/load karşılaştırmaları açık.

## 2026-12-03 — Reload başlangıcı ve Uzi faz sözleşmesi (F103)

- Ortak reload başlangıcı Windows0x102aa390/Linux0x00560ce8 gerçek
  talimatlarla doğrulandı. Ayrı currentClip/ammoIndex, animation/body,
  owner gate ve idle sözleşmesi40 başlangıç durumuyla karşılaştırıldı.
- Server-only StartReload eklendi; normal DefaultReload buna delegasyon
  yapıyor. Index/kapasite/clip/süre/saat sınırları korunuyor; başlangıç
  mermi tüketmiyor. Server reload body parametresi artık mesaja yansıyor.
  Client dalı ve wire kayıtları değiştirilmedi.
- Uzi Request12'nin iki fazı iki binary'de60 senaryoyla yürütüldü:
  iki ilk şarjör sırası, gate bekleme, reserve1/31/32/33/64,
  iki saldırı maskesiyle ikinci fazın kesilmesi, ammo bitişi ve tekrar
  çağrıda çift transfer olmaması. Windows RNG gerçek inline kod;
  Linux RNG ve engine/saat/animasyon çağrıları kontrollü dublörlerdir.
- M16/M249/sniper/eagle/python testleri gerçek ortak başlangıcı kullanıyor;
  şarjör sınırları ve ayrı clip başlangıcı ASan/UBSan ile sınandı.

**Doğrulama:** hedefli silah/transfer/native faz testleri geçti.
157 test başarılı (129.318 saniye). ARM64 server43.507 ve client17.499
saniyede derlendi. Referans snapshot yeniden üretildi; iki Git ağacında
diff kontrolü temiz. Client kaynakları/launcher/renderer,
gerçek submodule'ler ve resvenclient değiştirilmedi.

**Sıradaki:** doğrulanan ortak başlangıç/transfer üzerine yerel Uzi sınıfı;
iki faz state'i ve save/holster, ardından duplicate extraction/ownership ve
ikinci silahı ayırma. Bu adımda Uzi reload state makinesi yerel entity'ye
bağlanmadı; silah sınıfı veya tamamlanmış akimbo desteği iddiası yoktur.
Genel ham owner/callback ömrü, native bullet9 ve prediction, gerçek map
karşılaştırması, ARMv7/iOS cihaz testleri halen açık.

## 2026-12-03 — Tek/çift Uzi sunucu dilimi (F104)

- weapon_uzi/weapon_uziakimbo gerçek sunucu sınıfı eklendi; ortakID17,
  canonical kayıt, metadata, single/dual spawn/deploy/ateş/idle/toggle,
  son clip normalizasyonu, ikinci Uzi pickup dönüşümü ve variant respawn.
  Ammo, global precache ve CMake/Waf entegrasyonu tamamlandı.
- İki şarjör ayrı fazlarda dolar; reserve0 cleanup, saldırıyla ikinci fazı
  kesme, holster/owner geçersizleşmesi ve10 save alanı uygulandı.
  Canlı save/load testi değil; schema ve metot davranışları fixture ile sınandı.
- Native Linux Primary+fire dört modda yürütüldü. sk_plr_uzi, pozitif map
  dmg katkısı,32 clip,250 reserve,0.07 atış, özel bullet9/plain damage
  doğrulandı. Yerel bullet12 eklendi; eski enumlar değişmedi. İki binary'de
  özel bullet0..10000 damage sınırına kadar karşılaştırıldı.
- İki eski yorum düzeltildi: CurWeapon bit4 reload değil dual mode'dur;
  pickup helper koşulsuz ExtractAmmo değil spawnflag4096/metadata16 gate'idir.
  İki binary'de32 HUD ve8 gate durumu yürütüldü. Yanlış reload→dual gönderimi
  server'da kaldırıldı; client okuyucusu değiştirilmedi.
- Yerel900 reload matrisi ve72 pickup matrisi iki timer modelinde, callback
  silinmeleri, ammo/damage/restore sınırları ASan/UBSan ile kontrol edildi.

**Doğrulama:** son deploy sesi/cleanup sınırlarıyla162 test başarılı
(128.572 saniye). ARM64 server/client derlendi; geniş rebuild40.195/15.265,
son server incremental0.915/client cache0.137 saniye. ammo_uziclip ve iki Uzi
export'u nm ile doğrulandı. Referans snapshot güncellendi; iki Git ağacında
diff kontrolü temiz. Client kaynakları, launcher/renderer, gerçek submodule'ler,
resvenclient, commit/push değiştirilmedi/yapılmadı.

**Açık sınır/sıradaki:** Native Uzi split-drop henüz player drop arayüzüne
bağlanmadı; yerelde iki Uzi birlikte weaponbox'a gider. İkinci silahı ayırma,
tam generic pickup/strip/drop/save/load ve penetration akışı sonraki dar
iştir; ardından minigun gibi ağır silah state makinelerine geçilebilir.
Gold/perk seçimi ve native prediction açık. Canlı orijinal karşılaştırma,
ARMv7/iOS testi yapılmadı; bu iki export'un eklenmesi P5'in veya iki bağımsız
silah ailesinin tamamen bittiği anlamına gelmez.

## 2026-12-04 — Respawn ömrü ve Uzi drop araştırması (F105)

- Ortak weapon respawn'da policy/spot/factory/floor/time callback'lerinden
  sonra kaynak/replacement entity'nin silinmesi veya serial değiştirmesi
  güvenceye alındı. Kaynak kaybolursa yaşayan replacement cleanup edilir;
  yeni serial sahibine dokunulmaz. Normal callback sırası korunur.
- Uzi'nin native Linux respawn wrapper'ı dört mode kombinasyonu ve NULL
  sonucu için yürütüldü. Gerçek yerel CheckRespawn üzerinden single/dual
  dispatch testi eklendi. Dispatch zaten inherited virtual'dı; production
  vtable/ABI değişikliği yapılmadı, fixture'ın eksik kalıtımı düzeltildi.
- Native split-drop'un clip/ikinci silah/mod ve aktif silah animasyon dalı
  statik analizle kaydedildi; default helper'ın this döndürdüğü yürütüldü.
  Player caller/ammo/weaponbox sözleşmesi henüz tamamlanmadığından drop
  tahminle değiştirilmedi. Yerelde çift Uzi birlikte düşmeye devam eder.

**Doğrulama:** hedefli 10 Uzi testi ve ayrı gerçek respawn/lifetime fixture'ı
başarılı. ASan/UBSan callback delete, FL_KILLME, edict serial reuse ve factory
failure yollarını kontrol etti. ARM64 server3.217/client cache0.532 saniyede
derlendi. Tam164 regresyon testi160.409 saniyede başarılı; referans snapshot
yeniden üretildi ve iki Git ağacında diff kontrolü temiz. Canlı referans, ARMv7/iOS
cihaz/save/load testi yapılmadı. Client/launcher/renderer, gerçek submodule'ler,
resvenclient ve commit/push değiştirilmedi/yapılmadı.

**Sıradaki:** player drop caller'ın item dönüşü→switch→box→ammo sırası ve
başarısızlık yolları; ardından canonical ad branch'i eklemeden ortak drop
arayüzüyle Uzi split-drop. Gold/perk ve native prediction ayrıca açık.

## 2026-12-04 — Uzi split-drop entegrasyonu ve ortak drop/deploy (F106)

- Native Linux player caller bulundu ve24 durumda yürütüldü: dönen item
  aynıysa detach, farklıysa eldeki kaynak korunur; regular reserve'ün
  floor yarısı aktarılır, tek sayıdaki kalan mermi source'ta kalır.
- Linux split128, Windows clip prefix64 durumda yürütüldü. Gerçek native
  clip normalizasyonu karşılaştırıldı; engine/factory/presentation yardımcıları
  kontrollü sınırlar olarak bırakıldı. Tam world runtime testi değildir.
- Server-only HasExtraDrop/PackDrop arayüzüyle ikinci Uzi ayrı bir single
  item olarak box'a girer. Kaynak item/ownership bit'i korunur; sol clip0,
  single mode, aktifse anim6/deploy. Inactive named drop aktif silahı bozmaz.
  İki Uzi single modda taşınırken de ayrı bırakılabilir. Genel player yolu
  silah adı/ID17 branch'i içermez.
- Ortak drop NULL/bounded liste/shift/reentry/factory/packing kontrolleriyle
  yenilendi. Source değişmeden önce box/clone paketleme doğrulanır; callback
  sırasında strip/ammo değişimi ve silinen/serial değişen handle'lar kesilir.
  Başarısız drop kilidi kalıcı bırakmaz; odd reserve kaybı giderildi.
- Gerçek ortak DefaultDeploy server dalına owner/weapon callback kontrolleri
  eklendi. Uzi fixture'ı artık gerçek bu metodu ve gerçek player/box/factory
  yolunu kullanır; sadeleştirilmiş deploy stub'ı kaldırıldı.

**Doğrulama:** 13 hedefli Uzi testi;512 yerel split/drop matrisi, önceki fire/
reload/pickup matrisleri ve allocation, Spawn, reentry, delete, strip/ammo
değişimi, ammo capacity/index, cyclic liste, ID40 sınırları ASan/UBSan altında
başarılı. Tam167 regresyon testi132.404 saniyede başarılı. ARM64 server geniş
rebuild41.154, son incremental3.448; client16.293, son cache0.280 saniyede
derlendi. Referans snapshot yeniden üretildi; iki Git ağacında diff kontrolü
temiz. Client kaynakları, launcher/renderer, gerçek submodule'ler, resvenclient
ve commit/push değiştirilmedi/yapılmadı. Canlı test, ARMv7/iOS derlemesi/cihaz
ve orijinal gameplay karşılaştırması yapılmadı.

**Sınır/sıradaki:** HLSDK weaponbox sunumu korunuyor; native world-weapon
Touch/cooldown/drop policy ve tam pickup/save/load akışı ayrıca araştırılmalı.
Gold/perk, penetration ve native prediction açık. Sonraki dar silah dilimi
minigun registry/metadata/state makinesi olabilir; önce sözleşmesi çıkarılacak.
Bu dilim P5 veya bütün sunucu rewrite'ının tamamlandığı anlamına gelmez.

## 2026-12-04 — Minigun ilk dilimi ve internal item bucket (F107)

- Minigun metadata/registry ve internal slot Linux/Windows binary'lerinde
  yürütülerek doğrulandı. Linux primary/secondary spin başlangıçları,
  devam ve idle kapanış zamanlamaları kontrollü Unicorn testiyle karşılaştırıldı.
- CSvenMinigun: server-authoritative spin/fire/idle, 556 reserve, iki bullet
  başına bir mermi tüketimi, model/event/animasyon akışı, map damage,
  su/FLY engeli ve yerel save alanları eklendi. CMake/Waf registry tamamlandı.
  Sahiplik/death/serial değişimi ve efekt callback delete sınırları korundu.
- M249/sniper internal iItemSlot6 hatası giderildi: altı elemanlı server
  dizisine native gibi bucket3 ile girerler. HUD slotları değişmedi.
  AddPlayerItem NULL/invalid bucket reddeder; tüm pickup callback güvenliği
  veya listelerin tüm lifecycle'ının kapanması olarak raporlanmaz.

**Doğrulama:** dört yeni hedefli test; gerçek yerel minigun/EHANDLE/
AddPlayerItem/DefaultDeploy CLIENT_WEAPONS0/1 altında ASan/UBSan ile geçti.
Tam171 regresyon testi151.652 saniyede başarılı. ARM64 server yeni kaynaklarla
5.298 saniyede derlendi; son server/client cache kontrolleri0.248/0.451s.
Referans snapshot yeniden üretildi; iki Git ağacında diff kontrolü temiz.
Client kaynakları, launcher/renderer, gerçek submodule'ler, resvenclient ve
commit/push değiştirilmedi/yapılmadı. Canlı referans, ARMv7/iOS derlemesi ve
cihaz/save/load testi yapılmadı; mevcut host build bunların yerine geçmez.

**Sınır/sıradaki:** minigun heavy hareket/jump modifier'ının player ortak
speed birikimiyle sözleşmesi, ladder flag istisnası ve tertiary alias;
native prediction ve world drop/policy ayrıca açık. Hız/gravity tahminle
değiştirilmedi. Bu dilim bütün minigun davranışlarının veya P5'in bittiği
anlamına gelmez. Sonraki dar iş heavy modifier/helper ilişkisini doğrulamak.

## 2026-12-04 — Minigun heavy hareket ve jump kilidi (F108)

- Linux/Windows gerçek movement helper'ları60 geçişte yürütüldü:
  idle/deploy0.33, spinup0.67, primary0.99 hız azaltması; holster geri alır.
  Native player hız helper'ı72 base/override/factor/friction birleşiminde
  yürütüldü. İki aşamalı ceil ve friction>1 bölmesi doğrulandı; gravity ile
  karıştırılmadı. Clientteki fuser4 jump okuyucusu zaten vardı.
- Ortak server item hareket arayüzü/player uygulayıcısı eklendi. Silah
  adı/ID hardcode edilmeden minigun state değişimleri ve her PreThink'te
  hız/jump durumu uygulanır. Engine bildirimi yalnız hız değişince yapılır.
  Tekrar uygulama, engine clamp ve doğrudan dış hız değişimi kümülatif
  yavaşlama üretmez; dış jump flag'i mümkün olduğunda korunur.
- Holster, ölüm, observer ve aktif silahın kaybolmasında geri alma; Spawn'da
  kesin reset; yerel save alanları ve geçersiz minigun state reddi eklendi.
  Engine callback sırasında owner/weapon silinmesi handle ile kesilir.
  Server Jump animasyon/ground-conveyor yolu da fuser4 engelini gözetir.

**Doğrulama:** yedi hedefli minigun ve dört spawn/death testi başarılı.
Gerçek minigun/player/EHANDLE/DefaultDeploy CLIENT_WEAPONS0/1 altında
ASan/UBSan ile çalıştı; her derlemede7000 tekrar değerlendirmede hız kaybı
olmadığı kontrol edildi. Tam174 regresyon testi132.328 saniyede başarılı.
ARM64 server geniş rebuild44.386, son3.226s; client geniş16.196, son
cache0.232s. Referans snapshot yeniden üretildi; iki Git ağacında diff
kontrolü temiz. Client/pm_shared kaynakları, launcher/renderer, gerçek
submodule'ler, resvenclient ve commit/push değiştirilmedi/yapılmadı.
Canlı karşılaştırma, gerçek save/load ve ARMv7/iOS cihaz/build testi yapılmadı.

**Sınır/sıradaki:** native ortak additive özellik/perk speed stack'inin
tamamı henüz yoktur; doğrudan harici hız yazımını koruma bunun eşitliği
değildir. Ladder helper'ın bit64 istisnasının barnacle tutulması olduğu
yeni güçlü çıkarım findings F108'e yazıldı; yerel semantik eşleme ve
capture/release testi sonraki küçük iştir. Tertiary, native prediction ve
world drop/policy ayrıca açık. P5 bütünüyle tamamlanmış sayılmıyor.

## 2026-12-04 — Minigun barnacle/merdiven ayrımı (F109)

- Linux49e382/Windows101fdb00 restriction helper'ları40 durumda yürütüldü.
  Native MOVETYPE_FLY engeli, barnacle victim flag64 varken kalkar. Linux
  barnacle capture/release prefix'lerinin aynı biti kurup temizlediği ayrıca
  yürütüldü. Tam NPC Think akışı canlı doğrulanmış değildir.
- Yerel minigun primary/secondary, PFLAG_ONBARNACLE semantiğine geçirildi;
  yerel bit4 korunur, native64 veya private offset kopyalanmaz. Normal
  ladder engeli ve tutulurken bile waterlevel3 engeli korunur.
- Native minigun spin testindeki sahte ladder helper kaldırıldı; gerçek
  helper ile on ek primary/secondary girişi event ve timer üzerinden sınanır.
  Yerel fixture gerçek FBecomeProne/Released gövdelerini kullanır:
  iki attack, bekleyip fire, release/FLY reddi, WALK'a dönüş, ilgisiz flags
  ve ölümde heavy hareket/jump cleanup.

**Doğrulama:** sekiz hedefli minigun testi başarılı. Yerel gövdeler
CLIENT_WEAPONS0/1 altında ASan/UBSan ile geçti. Tam175 regresyon testi
121.326 saniyede başarılı. ARM64 server1.027s, client cache0.424s derlendi.
Referans snapshot yeniden üretildi; iki Git ağacında diff kontrolü temiz.
Client/pm_shared, barnacle AI, launcher/renderer, gerçek submodule'ler,
resvenclient ve commit/push değiştirilmedi/yapılmadı. Canlı referans, gerçek
barnacle Think/save/load ve ARMv7/iOS derleme/cihaz testi yapılmadı.

**Sıradaki:** minigun tertiary ve ortak attack dispatch sözleşmesi.
Native prediction, additive feature/perk speed stack ve world drop/policy
ayrıca açık; minigun veya P5 bütünüyle tamamlandı sayılmaz.

## 2026-12-04 — Ortak attack dispatch, tertiary ve güvenlik grubu (F110)

- Gerçek Linux55dbca/Windows102aa500 base ItemPostFrame512 input/timer/
  prediction birleşiminde yürütüldü. Secondary>primary>tertiary>reload
  sırası, hazır olmayan attack'tan sonraki dala geçiş ve held idle engeli
  doğrulandı. İlgili secondary/ALT1 biti callback öncesinde tüketiliyor.
- Server-only TertiaryAttack ve bağımsız timer, save alanı/UseDecrement
  PostThink azaltması eklendi. Minigun tertiary, iki binary'deki tail-jump
  gibi secondary'ye delege eder; mevcut client +alt1/IN_ALT1 yolu kullanılır.
  Client input/prediction veya yeni wire alanı eklenmedi.
- Ortak server dispatch owner/weapon handle, serial, active/alive ve ammo
  index sınırlarıyla korundu. Attack/reload/idle/policy callback'lerinde
  silinmiş nesneye erişim kesilir. Normal auto-switch'te eski silah hâlâ
  aynı owner'a aitse +0.3 cooldown korunur; stale pointer'a yazılmaz.
- Minigun fixture'ı artık gerçek base ItemPostFrame ve TransferReloadAmmo
  gövdelerini de çalıştırır. Eski yalnız-reload-prefix kullanan beş silah/
  reload fixture'ının kaynak çıkarımı prologdan ayrıldı; tam dispatch
  regresyonu ayrıca eklendi. Client dalının eski işlemleri korunur.

**Doğrulama:** sekiz minigun ve üç yeni dispatch kontrolü; ayrıca ortak
reload/Uzi/M16 hedefli kontrolleri geçti. Yerel CLIENT_WEAPONS0/1
ASan/UBSan fixture'ları toplam512 yönlendirme, gerçek owner/weapon delete,
serial/active değişimi, auto-switch cooldown, invalid ammo/ID, NaN/Inf/
sub-ms timer ve minigun ALT1→hold→fire→idle akışını sınadı. Tam178
regresyon testi127.840 saniyede başarılı. ARM64 server geniş37.117s,
son2.604s; client geniş20.136s, son cache0.194s derlendi. Referans snapshot
yeniden üretildi; iki Git ağacında diff kontrolü temiz.

Client kaynakları, launcher/renderer, gerçek submodule'ler, resvenclient ve
commit/push değiştirilmedi/yapılmadı. Canlı referans, gerçek save/load ve
ARMv7/iOS derleme/cihaz testi yapılmadı. Native emülasyon callback'leri
kontrollü sınırlar olduğundan bütün ItemPostFrame gameplay eşitliği değildir.

**Açık/sıradaki:** native script hook'ları P12'de kalır; tüm reload-maintenance/
weapon-disable policy ve tertiary wire prediction bu gruba dahil değildir.
Minigun feature/perk additive stack/world drop policy açık. Sonraki silah
dilimi için shockrifle registry/primary-secondary/projectile sözleşmesi
çıkarılabilir; bilinen açıklar kapatılmadan P5 tamamlandı sayılmaz.

## 2026-12-04 — Shockrifle bağımsız native sözleşme tabanı (F111)

- Gerçek Linux/Windows metadata ve charge tüketim/decay gövdeleri
  yürütüldü. ID28/ammo "shock charges"/max100/flags6 ve HUD slot9/pos0
  doğrulandı. Native private/ItemInfo offsetleri yerel struct'a taşınmadı.
- Düşük şarj işleminin recharge değil decay olduğu doğrulandı:
  <=30 rezerv ve strict deadline'da1 azalır; yeni süre
  now+0.05+remaining/60. Bir gecikmiş frame bütün geçmiş adımları tüketmez.
- Linux gerçek Precache kaynak/event listesi ve primary'nin normal,
  empty, son şarj, waterlevel3 ve beam-stop dalları yürütüldü.
  Normal atış2 şarj/0.2s, sualtı discharge20 şarj/0.5s.
  Projectile origin ve velocity2000 callback sınırlarında kontrol edildi.
- Altı yeni native/snapshot testi ve hash/adresli shockrifle_contract
  snapshot kaydı eklendi. Bulgular findings/protocol/inventory/validation
  dosyalarına işlendi. Silah veya projectile henüz uygulanmış sayılmaz.

**Kapsam:** bu tur üretim server/client kodu değiştirilmedi. Henüz
doğrulanmayan secondary beam/damage, depletion patlama/remove, projectile
touch/think, save/drop/policy yerine no-op sınıf eklenmedi. Mevcut client
prediction'ın görülen ammo/beam-stop farkları bağımsız client binary/wire
doğrulaması bekler; yalnız server disassembly'siyle client değiştirilmedi.

**Doğrulama:** tam184 regresyon testi117.299 saniyede başarılı. ARM64
server/client mevcut hedefleri cache build ile0.279s/0.228s geçti;
üretim kaynakları değişmediğinden bunlar yeni silah implementasyonunun
derleme testi değildir. Python syntax ve iki Git ağacında diff kontrolü
temiz; referans snapshot yeniden üretildi. Canlı test yapılmadı.
resvenclient, gerçek submodule'ler, commit/push değiştirilmedi/yapılmadı.

**Sıradaki:** shock_beam Spawn/Touch/Think ve hasar, ardından shockrifle
secondary/depletion/save yaşam döngüsü; kanıtlanan dikey dilimde server
sınıfını eklemek. F110 minigun/policy açıkları, P0–P13 kapsamı, canlı
karşılaştırma ve ARMv7/iOS testleri hâlâ açık.

## 2026-12-04 — shock_beam projectile çekirdeği (F112)

- Gerçek Linux/Windows Spawn ve Linux Touch writer/damage akışı
  yürütüldü; beklenmedik sk_shocktrooper_maxcharge NPC damage kaynağı
  Windows cvar isim pointer'ıyla çapraz doğrulandı.
- Server shock_beam sınıfı eklendi: spawn/FX Think, iki attachment beam,
  damage/low-health gib, world impact,13-byte ShkFlash ve cleanup.
  Bir impact birden çok hasar üretmez; beam FX her frame çoğalmaz.
- Self/target/owner EHANDLE, silinme/serial ve callback sonrası kontroller,
  reentry engeli, finite skill damage guard'ı ve yerel save alanları var.
  CMake ve iki skill cvar kaydı eklendi; çalışan client korunur.
- İki native ve iki yerel test eklendi. Production gövdeleri
  ASan/UBSan fixture'ıyla hedefli kontrolden geçti.
- Ek decal tablosu kontrolünde native42..44'ün {ofscorch1/2/3 olduğu
  görüldü; eski SMALLSCORCH ile karıştırılmadı. Üç enum/tablo kaydı sona
  eklendi, eski enum değerleri korunur. Native isimler snapshot/testte var.

**Açık:** weapon_shockrifle sınıfı, secondary/depletion/holster/drop,
monster_shocktrooper, genel combat shock-glow backend'i, orijinal save
uyumluluğu ve canlı engine collision karşılaştırması bitmedi.
Native callback sınırları tam oynanış eşitliği sayılmaz; allocator OOM
güvenliği veya ARMv7/iOS runtime testi iddia edilmez.

**Sıradaki:** shockrifle secondary/depletion sözleşmesi ve projectile
çekirdeği üzerine silah dikey dilimi; skill/config ve glow backend
bağımlılıklarını ayrıca doğrula. resvenclient senkronizasyonu yapılmaz.

**Son doğrulama:** bütün188 test155.048 saniyede başarılı. Yerel gerçek
projectile/EHANDLE ASan/UBSan fixture'ı; native iki-binary Spawn ve Linux
damage/flash testleri geçti. Factory sırasında reentrant impact oluşursa
geç dönen beam de temizlenir; idempotent FX testi geçer. Son ARM64 server
header-bağımlı17.634s, client cache0.467s derlemesi başarılı. Snapshot
yeniden üretildi; iki Git ağacında diff kontrolü temiz.
Canlı harita/orijinal oyun, tam save/load ve ARMv7/iOS derleme/cihaz testi
yapılmadı. Client/launcher/renderer, gerçek submodule'ler, resvenclient,
commit/push değiştirilmedi/yapılmadı.

## 2026-12-04 — Shockrifle depletion sözleşmesi ve cleanup (F113)

- Gerçek Linux/Windows depletion gövdeleri takedamage0/1/2 ile yürütüldü:
  SRDetonate float13, koşullu doğrudan hasar, ayrı weapon-origin radius,
  rules/owner-detach çağrı sırası, remove Think ve SRPrimedOff byte1.
- sk_shockroach_dmg_xpl_touch/splash isimleri Windows cvar pointer'larından
  alındı; damage*2.5 radius ve0x08001100 flag'leri bağımsız sınandı.
  Callback içleri tam gameplay/ownership politikası sayılmaz.
- F111 muzzle origin'deki kanıtsız right/up isimlendirmesi düzeltildi:
  native global basis ham offsetleri kaydedildi. Bu araştırma kaydıdır;
  çalışan client/prediction veya var olan silahlar değiştirilmedi.
- shock_beam harici removal sırasında terminal state'e geçer.
  Çocuk FX cleanup callback'i Touch/CreateBeams'e tekrar girse bile
  hasar/flash/beam üretemez. Gerçek gövdeli sanitizer testi eklendi.
- Findings/protocol/inventory/validation ve makine sözleşmesi güncellendi.
  Yerel yarım weapon_shockrifle kaydı veya sahte secondary eklenmedi.

**Sıradaki:** shockrifle secondary dört-trace hedef/hasar/ally armor
mekaniğini, priming/holster/drop ve save bağımlılıklarını doğrulayarak
yerel silah dikey dilimini tamamlamak. Native engine basis eşlemesi,
genel shock-glow, canlı testler, ARMv7/iOS ve P0–P13 kapsamı hâlâ açık.

**Doğrulama:** hedefli11 native/yerel test ve bütün189 regresyon testi
başarılı (tam koşu135.321s). ARM64 server1.090s ve değişmeyen client
cache build0.291s geçti. Snapshot yeniden üretildi; Python syntax ve
iki Git ağacında diff kontrolü temiz. Canlı oyun, orijinal engine,
ARMv7/iOS derleme/cihaz ve tam save/load karşılaştırması yapılmadı.
resvenclient, gerçek submodule'ler, commit/push değiştirilmedi/yapılmadı.

## 2026-12-04 — Shockrifle secondary sözleşmesi (F114)

- Gerçek Linux/Windows secondary ve dört-trace helper'ları çalıştırıldı.
  Dokuz yeni test/59 çağrı senaryosu bağımsız beklenen davranışı kilitler.
- STEP/FLY önceliği, miss/non-STEP ağırlıklarının hedefe taşınması,
  hasar katsayısı, duplicate alan-hit birleştirme ve armor cap doğrulandı.
  Armor dalı health iyileştirme değildir; bütün alan-hit backend'i de
  yalnız kozmetik efekt sanılmamalıdır.
- Hasar strict now>dmgtime/0.2s, hit olmasa bile tüketim
  inclusive now>=nextConsume/0.08s. FL_INWATER girişinde ayrıca5 maliyet.
  State0 başlangıç sound/FX, state1 aktif arc, empty/stop akışları sınandı.
- İki binary'nin ikinci vector argümanı farklıdır ama trace helper'ı
  yönleri bu argümandan değil global basis'ten üretir. Bu fark ve
  event'in sıfır parametre sözleşmesi belgelendi.
- Snapshot ve findings/protocol/inventory/validation güncellendi.

**Kapsam:** bu tur üretim server/client kodu değiştirilmedi.
Tam yerel weapon sınıfı, alan-hit hasar/beam backend'i, muzzle FX,
priming, holster/drop/save ve canlı karşılaştırma henüz bitmedi.
Kontrollü native callback sınırlarını tam mekanik portu saymıyoruz.

**Sıradaki:** alan-hit helper'ı ve priming/holster/drop temizliğini
doğrulayıp mevcut projectile çekirdeği üzerine gerçek silah dilimini
eklemek; yarım secondary veya sahte weapon kaydı eklememek.

**Doğrulama:** hedefli18 test3.726s, bütün198 regresyon testi141.378s
ile başarılı. Değişmeyen ARM64 server/client cache build'leri
0.617s/0.517s geçti; bunlar yeni weapon implementasyonu testi değildir.
Snapshot yeniden üretildi; Python syntax ve iki Git diff kontrolü temiz.
Canlı oyun, orijinal engine, tam alan-hit/hasar/save ve ARMv7/iOS
derleme/cihaz testi yapılmadı. resvenclient, launcher/renderer,
gerçek submodule'ler, commit/push değiştirilmedi/yapılmadı.

## 2026-12-04 — Shockrifle area-hit portu ve holster/stop (F115)

- Gerçek Linux/Windows alan-hit ve holster/stop/beam cleanup gövdeleri
  16+12 senaryoda yürütüldü. Alan hasarı strength/1.5, LOS, doğrudan/
  traced hasar, attacker/inflictor, dört beam temizliği ve timer'lar doğrulandı.
- Yeni SvenShockRifleAreaHit server yardımcısı uygulandı: radius256,
  hasar ve standart engine coord writer'ıyla orijinal beam parametreleri.
  Aktif owner/weapon/target ömrü, serial/private-data, reentry, sınırlı tarama ve bozuk
  girdi kontrolleri var. Dosya taraması/tekrar precache/heap allocation yok.
- Taramanın sonraki adayı damage öncesi yakalanır. Mevcut hedef silinse
  bile sıradaki geçerli hedefe devam edilir; pending aday da kaybolursa
  güvenle sonlanır. Genel keyfi script hook eşitliği iddia edilmiyor.
- Activate/Deactivate reset ve generation, eski callback/RAII scope'un
  yeni map state'ine taşmasını önler. Gerçek lifecycle fixture'ı güncellendi.
- CMake/Waf kaydı, native ve gerçek yerel ASan/UBSan fixture'ları,
  findings/protocol/inventory/validation/snapshot güncellendi.

**Kapsam:** tamamlanmış dar area-hit yardımcısı server build'ine dahil,
ama henüz yerel weapon_shockrifle tarafından çağrılmıyor. Holster/stop
sözleşmesi doğrulandı; yerel tam silah/muzzle creation/priming/drop/save,
genel shock-glow ve canlı karşılaştırma açık. Client/engine parser,
launcher/renderer, resvenclient ve gerçek submodule'ler değiştirilmedi.

**Sıradaki:** muzzle-beam creation ve düşük şarj priming/drop yaşam
döngüsü; ardından mevcut projectile/area-hit üzerine gerçek silahı
bağlamak. Sahte secondary veya eksik weapon kaydı eklenmez.

**Doğrulama:** hedefli15 test8.333s; private-data guard sonrası hedefli6
test9.426s; son tam201 regresyon testi191.025s ile başarılı. Son ARM64
server1.103s, değişmeyen client cache0.170s derlendi. Snapshot yeniden
üretildi; Python syntax ve iki Git diff kontrolü temiz.
Canlı oyun, tam weapon/save/engine backend eşitliği ve ARMv7/iOS
derleme/cihaz testi yapılmadı. Son metadata notunda native viewmodel
alanı UpdateClientData writer'ıyla çapraz doğrulandı.
Commit/push ve resvenclient senkronizasyonu yapılmadı.

## 2026-12-04 — Shockrifle muzzle ve priming frame (F116)

- Dört-slot muzzle wrapper'ı Linux/Windows'ta10 senaryoda yürütüldü.
  Bunlar CSprite: blueflare1, attachment1..4, glow/scale/color/alpha,
  owner follow alanları ve geçerli handle reuse davranışı doğrulandı.
- Tek attachment için SvenCreateShockRifleMuzzleSprite yardımcısı
  server'a eklendi. Owner/weapon/active-item, serial/private-data,
  lifecycle reset ve reentry kontrolleri var. ENTINDEX/factory sırasında
  bağlam kaybolursa yeni efekt tutulmaz; mevcut area guard'ı paylaşılır.
- Priming/ItemPostFrame24 native senaryoda doğrulandı: ammo<=30'da
  tek SRPrimed5, ammo0'da depletion, primed FX ve base frame sırası.
  Float zaman raw byte olarak gönderilir. Ammo>30 bu gövdede
  primed bayrağını sıfırlamaz; doğrudan decay çağrısı da yoktur.
- Snapshot ve findings/protocol/inventory/validation yenilendi;
  gerçek yerel helper/EHANDLE fixture'ı ASan/UBSan ile genişletildi.

**Kapsam:** tek-muzzle API'si derleniyor fakat henüz tam weapon sınıfı
tarafından çağrılmıyor. Dört handle'ın sahipliği/reuse/cleanup/save,
low-charge rastgele FX, internal item bucket ve tam weapon hookup
açık. Native0x8000 effect bitinin render tüketicisi henüz doğrulanmadı;
renderer'a tahmini bir anlam eklenmedi. SRPrimed için eksik bir
silahı çalışıyor gösterecek no-op kayıt/gönderici eklenmedi.
Genel CSprite allocator OOM ve tüm native render policy bu dar yardımcının
tamamlanma iddiasına dahil değildir.

**Sıradaki:** low-charge efektleri ve internal bucket/world/drop
politikası; sonra mevcut projectile/area/muzzle çekirdeklerini tam
silah state makinesine bağlamak.

**Doğrulama:** hedefli25 test9.819s, tam203 regresyon testi144.418s
ile başarılı. ARM64 server2.491s, değişmeyen client cache0.300s derlendi.
Snapshot yeniden üretildi; Python syntax ve iki Git diff kontrolü temiz.
Canlı oyun, native grafik çıktısı, ARMv7/iOS derleme/cihaz testi yapılmadı.
Client/engine/launcher/renderer, resvenclient ve gerçek submodule'ler
değiştirilmedi; commit/push yapılmadı.
