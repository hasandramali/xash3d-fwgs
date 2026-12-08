# Sunucu-client sözleşmesi: P1 başlangıcı

## ABI

Referans i386 `GetEntityAPI` arayüz sürümü 140 (`0x8c`) ister ve 200 byte
(`0xc8`, 50 adet 32-bit callback) kopyalar. Windows GetEntityAPI2 aynı tabloyu
kullanır ve sürüm uyuşmazlığında beklenen sürümü geri yazar.

| Alan | Linux referans | Windows referans |
| --- | --- | --- |
| GetEntityAPI | `0x002fc204` | `0x100fc140` |
| GetEntityAPI2 | `0x002fc29a` | `0x100fc170` |
| DLL_FUNCTIONS tablosu | `0x00b16640` | `0x104e0c70` |
| slot 0 / GameInit | `0x0037cc20` | `0x101724b0` |
| slot 18 / ClientPutInServer | `0x00311da4` | `0x101265d0` |
| slot 21 / ServerActivate | `0x0030802a` | `0x1012b290` |
| slot 34 / PM_Move | `0x0057afac` | `0x1033a2d0` |
| slot 38 / UpdateClientData | `0x0030a414` | `0x1012c380` |
| slot 42 / GetWeaponData | `0x0030a1f0` | `0x1012d200` |

Slot adları yerel `engine/eiface.h` standard DLL_FUNCTIONS düzeniyle eşleştirildi;
tam fonksiyon davranışlarının reverse edildiği anlamına gelmez. i386'daki 200
byte değeri ARM64 memcpy boyutu olarak kullanılmamalı. Yerel ABI native pointer
boyutuna uyar, ağ sözleşmesi ayrıca sabit alan genişliklerine uyar.

## İlk mesaj karşılaştırması

Boyut `-1` değişken uzunluklu kaydı ifade eder; sabit payload uzunluğu veya
runtime sayısal mesaj kimliği değildir.

| Mesaj | Orijinal kayıt | Yerel ilk durum | Bu dilim |
| --- | ---: | --- | --- |
| Health | 4 | LONG; kayıt 4 | Korundu |
| AmmoX | 5 | BYTE index + BYTE count; kayıt 2 | BYTE + LONG; kayıt 5 |
| AmmoPickup | 5 | BYTE index + BYTE count; kayıt 2 | BYTE + LONG; kayıt 5 |
| CurWeapon | -1 | Kayıt 3; eski BYTE/BYTE/BYTE göndericileri | Kayıt -1; bütün göndericiler 11-byte |
| WeaponList | -1 | Eski BYTE limit/id alanları | LONG limitler, SHORT id |
| WeapPickup | -1 | Kayıt 1; BYTE id göndericileri | Kayıt -1; on mevcut gönderici SHORT id |
| ScoreInfo | 20 | Yerel 22-byte varyant | Üçüncü dilimde 20-byte temel Sven biçimi |
| ResetHUD | 1 | 1 | BYTE 0; ardından yerel delta cache geçersizleştirme |
| InitHUD | -1 | 0 | Değişken kayıt, mevcut başlangıç göndericisinde boş payload |

## AmmoX / AmmoPickup

Sunucudan cliente giden payload:

| Offset | Tür | Anlam |
| --- | --- | --- |
| 0 | unsigned BYTE | Ammo index |
| 1–4 | signed LONG, little-endian wire | Count |

İlgili client okuyucuları `cl_dll/ammo.cpp` içindeki `MsgFunc_AmmoX` ve
`MsgFunc_AmmoPickup` fonksiyonlarıdır. Server `GiveAmmo` kabul ettiği miktarı,
`SendAmmoUpdate` eldeki güncel miktarı gönderir. Güncelleme yalnız count değişince
yapılır. Eski 254 sınırı wire biçimine ait değildi ve kaldırıldı. Oyun içindeki
kapasite hâlâ `GiveAmmo`/gamerules tarafından sınırlanır; bu bir sınırsız ammo
özelliği değildir. `MAX_AMMO_SLOTS` genişletilmedi.

## İkinci dilim: silah mesajları

CurWeapon: BYTE state, signed SHORT weapon ID, LONG primary clip, LONG secondary
clip. İkinci LONG reserve ammo değildir. Genel writer ve clear writer
`UTIL_SendCurrentWeapon` / `UTIL_ClearCurrentWeapon` içinde toplandı.

Orijinal clear mesajı `(0, -1, 0, 0)`; id=0 veya id=-1/clip=-1 gibi eski HL
death biçimlerine çevrilmez. Strip, ölüm ve observer'a geçişte üç player
göndericisi aynı helper'ı kullanır. Observer'ın iki göndericisi orijinaldeki
gibi state=1/id/0/0 yazar. Bu sentinel tek başına oyuncu öldü demek değildir.

Aktif silah state'i 1, on-target aktif silah 3'tür; bit4 çift kullanım
durumudur (F104'te iki binary ile düzeltildi), reload işareti değildir.
Eski `0x40` aktif bitini taşımadığı için client tarafından aktif
silah güncellemesi sayılmıyordu. Secondary clip değişimi artık ayrı cache
karşılaştırmasıyla mesajı tetikler. Slot/ammo/FOV bilgisini clientte uydurma.

Mevcut HL silahlarında bağımsız secondary clip yoktur; temel
`GetSecondaryClip()` -1 döndürür. Sven'e özgü silahlar uygulanırken gerçek
ikinci klip state'ini bu arayüz üzerinden sağlayacak. Bu altyapı dual Uzi/M16
sunucu mekaniklerinin tamamlandığı anlamına gelmez.

WeaponList: STRING name, BYTE ammo1 index, LONG ammo1 max, BYTE ammo2 index,
LONG ammo2 max, BYTE slot, BYTE position, SHORT id, BYTE flags. String dahil
payload uzunluğu `strlen(name) + 16` olur. -1 ammo index wire üzerinde 255'tir.
Ad yoksa mevcut `Empty` fallback'i korundu.

WeapPickup: değişken kayıt ve normal pickup için signed SHORT id. On mevcut
weapon-specific AddToPlayer göndericisi düzeltildi; AddToPlayer başarısızsa
bildirim yok. Diğer silahların hiç bildirim üretmemesi ayrı P4/P5 kapsamıdır.
Clientteki 4-byte pickup uyumluluğu korunur; server bu dilimde 2-byte biçimi yazar.

Clientin gerçek CurWeapon okuyucusundaki -1 id dalı artık açık seçimi de
temizliyor ve mesajı kabul ediyor. `OBS_IN_EYE` için kullanıcının seçimi
korunur. Silah sahipliği tablosu clear mesajından otomatik olarak silinmez;
bu aktif silah bildirimi olup tam envanter snapshot'ı değildir.

## Üçüncü dilim: ScoreInfo ve HUD reset

Normal ScoreInfo göndericisinin temel wire düzeni:

| Offset | Tür | Anlam |
| --- | --- | --- |
| 0 | BYTE | Oyuncu entity index |
| 1–4 | IEEE754 float bitleri | Skor/frags |
| 5–8 | LONG | Ölümler |
| 9–12 | IEEE754 float bitleri | Sağlık veya referansın görünürlük sentinel'i |
| 13–16 | IEEE754 float bitleri | Zırh veya referansın görünürlük sentinel'i |
| 17 | BYTE | m_iHideHUD bit maskesi; team SHORT değil |
| 18 | BYTE | Privilege gösterme seçimi |
| 19 | BYTE | Server operator bilgisi |

Yerel temel sender mevcut score/health/armor değerlerini memcpy ile 32-bit
bit temsiline alır. Rol/yetki altyapısı henüz yok; iki rol alanı 0 gönderilir,
oyuncuya sahte yetki verilmez. Eski yerel 22-byte team/class eki kaldırıldı.
Client bu dilimde değiştirilmedi ve 20/22-byte okuyucularını korur. Clientteki
eski playerclass/team isimlendirmesi, tüm hide bitlerinin anlamı ve Sven takım
politikası ayrıca incelenecek; eski yerel teamplay eki Sven sözleşmesi değildir.

Orijinal gönderici alıcıya göre sağlık/zırhı gizleyebilir; -128.0 bilinmeyen,
-1.0 için ayrı dallar var. Bunların ilişki/observer/gamerules koşulları henüz
tam doğrulanmadı. Yerel sender'ın bu koşulları da uyguladığı iddia edilmez.
Temel paket biçiminin doğrulanması tüm scoreboard politikası demek değildir.

ResetHUD BYTE 0 gönderir; ilk HUD girişinde bundan sonra boş InitHUD ve
gamerules InitHUD gelir. Orijinal reset helper'ı gönderimden sonra üç cache
alanını -1 yapar. Yerel ResetClientHUD, kendi clientinin reset ettiği durumla
uyumlu olarak health/battery/hide/FOV cache'lerini, train bildirimi ve aktif
silah delta zorlamasını yeniler. Ammo cache'i sıfırlanır: client de ammo'yu
sıfırlar; eldeki sıfır olmayan miktarlar aynı değer taşısa bile tekrar gider.
Gerçek sahiplik/ammo/FOV/health değerleri reset helper'ında değiştirilmez.

Bu yol m_fInitHUD üzerinden respawn ve zorlanmış HUD yenilemelerinde ortak
çalışır; InitHUD/gamerules InitHUD her reset'te yeniden çalıştırılmaz.
FOV cache'i silah bildirimlerinden sonra güncellenmeye devam eder. HideWeapon
değişimi ScoreInfo'nun ilgili bayrağını da yeniler. Health/Battery/FOV sayıları
değişmedi diye reset sonrası bildirimin bastırılması böylece önlenir.
# Dördüncü dilim: observer clientdata ve restore

UpdateClientData callback'inde in-eye target geçerliyse view/health/FOV gibi
temel alanlar target entvars'ından, iuser1/iuser2 observer entvars'ından
alınır. Oyuncu target'ın aktif silah ID'si iuser3 ile sendweapons koşulundan
bağımsız gider; oyuncu olmayan target için player/prediction erişimi yoktur.
Normal veya targetsız yolda iuser3 sıfırdır. fuser4 temel entvars kaynağından
değiştirilmeden aktarılır. Physinfo her zaman bağlantının kendi edict'inden
alınır ve 256-byte hedefe sınırlandırılır. Bunlar wire struct boyutunu veya
edict ABI'sını değiştirmez.

Prediction etkinse aktif silahın primary/secondary ammo-type sentinel'leri
korunur; reserve miktarları yalnız 0..MAX_AMMO_SLOTS-1 aralığında okunur.
Geçersiz/sentinel type'ın reserve miktarı 0'dır. Silah/mermi limiti büyütülmez.

In-eye dışına çıkışta m_iFOV 90 değil 0 olur: clientin default FOV tercihi
geçerlidir. ResetClientHUD observer weapon cache'ini de geçersizleştirir;
aynı target/silah/FOV reset sonrasında yeniden bildirilir, normal frame'de
tekrar spamlanmaz. Mevcut observer silah bildirimi hâlâ clip=0/secondary=0
taşır; yeni bir tahmini clip/ownership mekanizması eklenmez.

Yerel Restore başarısız PLAYER alan okumasını reddeder; başarılı yoldaki
RenewItems artık WeaponList/HUD yenilemesini ertelenmiş biçimde işaretler.
Save'deki gerçek inventory/health/FOV bu helper ile sıfırlanmaz. Orijinal
save formatı veya tüm Spawn/Restore davranışı bu dilimde tamamlanmış değildir.

# Beşinci–yedinci dar dilimler: spawn, observer seçimi, ölüm

- Spawn, observer mode/target/iuser3, hide durumu, observer weapon/input cache
  ve train kontrol HUD'unu başlangıç durumuna alır. Bu işlem gamerules spawn
  callback'lerinden öncedir; callback'lerin yeni verdiği state sonradan
  silinmez. Önceki harita/kamera/ölümden kalan think temizlenir. Game HUD'un
  ilk bağlantı initialized bilgisi sıfırlanmaz; respawn yeni join değildir.
- Gamerules PlayerSpawn sonrasında SET_VIEW(self,self) yapılır. Eski kamera
  viewentity'si yeni doğuşta taşınmaz. EnableControl'un FL_FROZEN davranışı
  referansla aynı bulundu ve korunur; bir sonraki Spawn mevcut flags reset'i
  üzerinden frozen durumundan da çıkar.
- Observer player taraması en fazla maxClients lookup yapar, client dışı
  target index'inde döngüye girmez. Seçilemeyen hedefte iuser2 temizlenir;
  spectator/NODRAW hedef yeniden değerlendirilir. Pointer/edict seri takibi
  mevcut EHANDLE altyapısındadır; ayrı tahmini sahiplik tablosu eklenmez.
- Killed doğrudan çağrılsa bile pozitif gerçek health 0'a indirilir; negatif
  overkill değiştirilmez. Mevcut LONG Health/CurWeapon clear/SetFOV sırası
  korunur. Co-op/deathmatch respawn yolu Spawn'ı, tek oyunculu eski reload
  yolu ise reload komutunu kullanmaya devam eder. Bunlar Sven co-op
  gamerules'unun bütünüyle portlandığı anlamına gelmez.

# Sekizinci–onuncu dar dilimler: rules, respawn gate, restore çağıranı

Co-op flag'i rules factory'de deathmatch/teamplay/busters seçiminden önce
değerlendirilir; şimdilik mevcut multiplayer temelini kullanır. IsCoOp true
iken IsMultiplayer ve IsDeathmatch true olur (F014: önceki false varsayımı
orijinal vtable ile düzeltildi). Bu, bütün Sven co-op
kurallarının veya yeni ekipman/hasar/AI politikasının portu değildir.

PlayerDeathThink, gerçekten respawn etmeden önce FPlayerCanRespawn ve
FlPlayerSpawnTime sözleşmelerini yeniden kontrol eder. Sonradan iptal edilen
izin veya henüz gelmeyen spawn deadline'ı attack/auto-respawn ile atlanamaz.
Ret durumunda düğme/timer ve gerçek inventory değiştirilmez. Orijinal Sven
mp_respawndelay varsayılanı 6 olarak kaydedildi ama tam zamanlama/state
makinesi doğrulanmadan bu dilimde tahmini bir cvar eklenmedi. Daha sonraki
F018'de iki zaman alanı doğrulandı ve temel deadline uygulaması eklendi.

DLL DispatchRestore, class Restore başarısızsa -1 döndürür. Engine bu değeri
entity restore başarısızlığı olarak kullanır; başarılı yerel dönüş 0 kalır.
Başarısız veya private object'i kaybolmuş restore üzerinde Spawn/Precache
çağrılmaz. Global overlay'nin landmark offset'i her bitiş yolunda geri
konur; global metadata yalnız başarılı callback dizisinde güncellenir.
Eksik context/global kayıt ve table index/location sınırları kontrol edilir.

# On birinci–on dördüncü dilimler: rules ve damage

Rules mode sorguları orijinalle eşleştirildi; IsDeathmatch, IsCoOp ile
dışlanmaz. mp_falldamage -1 hasarı kapatır, 0/default sabit 10, 1 mevcut
progressive hesaplamayı kullanır. NaN/sonsuz cvar dönüşümü güvenle ele alınır.

Co-op PlayerRelationship aynı Classify veya mevcut monster ilişkisinde
R_AL/altını takım arkadaşı sayar. HL sınıf tablosunun sınırları korunur;
Sven'in tüm sınıfları ve override sistemi henüz portlanmadı. Co-op damage
gate teammate→other hasarını engeller; self, hostile ve inline brush hasarı
korunur. Godmode kontrolü brush istisnasından öncedir. Bunlar yeni wire
mesajları değildir; client kaynaklarında değişiklik gerektirmez.

# On beşinci dilim: co-op respawn bekleme temeli

mp_respawndelay varsayılanı 6 saniyedir. DEAD_RESPAWNABLE geçiş zamanı
yalnız bir kez kaydedilir; ek m_flRespawnDelayTime bu süreye eklenir.
Input ve yerel otomatik respawn deadline'dan önce Spawn çağıramaz.
Co-op'ta hazır olma geçişi için tuş bırakmak gerekmez; eski deathmatch
bırakma ve >5 saniyelik force-respawn davranışı korunur. Death-camera eşiği
co-op'ta deadline+1 olur. Gerçek respawn için gamerules izni de gerekir.

Ek süre Spawn'da 0'a sıfırlanır. ReadyTime save alanı FIELD_TIME, ek süre
FIELD_FLOAT'tır; ağ mesajı eklenmedi. Countdown HUD metni ve orijinal
observer/revive/auto-respawn politikası ayrı açık işlerdir.

# On altıncı–on sekizinci dilimler: respawn mesajları ve ölüm saati

Bekleme sırasında MSG_ONE TextMsg: BYTE HUD_PRINTCENTER (4), STRING metin.
Metin `Respawn allowed in N seconds`; N=ceil(kalan süre), 1 için singular.
Mesaj en fazla saniyede bir yenilenir; bütün clientlere broadcast yapılmaz.
Deadline + mevcut gamerules izni sağlanınca `You can respawn now!` bir kez
gönderilir. Bekleme uzatılırsa ready state yeniden kurulur. Spawn, Killed
ve restore/RenewItems transient mesaj cache'ini temizler. Bu yalnız server
tarafı uygulamadır; çalışan TextMsg client okuyucusu değiştirilmedi.

Ölüm saati m_flTimeOfLastDeath (FIELD_TIME), hazır olma saati m_fDeadTime'dan
ayrıdır. Yerel ölüm animasyonu 4 saniye fallback'i, frametime toplamak yerine
geçen dünya zamanı ile işler. 4 saniye cap'i Sven parity kanıtı değil, mevcut
yerel güvenlik davranışıdır. Orijinal observer manager/revive/spawn-point
politikaları bu üç küçük dilimle tamamlanmış sayılmaz.

# On dokuzuncu–yirmi üçüncü işler: ekipman ve suicide

game_player_equip equipmode=0 için flag 1=UseOnly, 2=target/targetname filtresi,
4=Use ile replace, 8=co-op spawn'da default loadout'a izin. Touch hiçbir
zaman replace yapmaz. Use flag 4 ile oyuncuya ya da non-player activator'da
uygun clientlere dağıtır; normal Use ayrıca master kontrolü yapmaz. Spawn
master/UseOnly/mode kontrolleriyle uygun entity'leri değerlendirir.

32 item slotu, suffix stripping ve count minimum 1 korunur. equipmode ve
inventorymode isimleri item değildir. Nonzero equipmode henüz uygulanmadığı
için developer çıktısı verir ve mode=0 gibi yürütülmez. Inventory modu
çalışıyor sayılmaz. Yerel fallback HL loadout'udur; config/medkit portu açıktır.
İsim/count/mod save alanları eklendi; orijinal save binary uyumu iddia edilmez.

ClientKill yalnız canlı, observer olmayan gerçek oyuncuya uygulanır;
null/private object guard vardır. Health=-10, Killed(self,GIB_NEVER), bir
saniye cooldown. Yeni wire mesajı yoktur; mevcut Health/ScoreInfo/weapon
state bildirimleri kullanılır. Orijinal observer manager hâlâ ayrı iştir.

# Yirmi dördüncü–otuz üçüncü işler: map-rule temel sözleşmeleri

- game_counter flag 4: count>=limit; default equality. SET integer'a keser;
  NaN/sonsuz/out-of-int girdi reddedilir. counter_set ise frags float'ını
  USE_SET ile aynen iletir; bu iki davranış birleştirilmez.
- game_text channel key 0..8'e kırpılır, pozitifse 1 azaltılır, mod 4 +4:
  4..7 wire kanalları. All flag 1, console echo'yu kapatma flag 2. Target
  zinciri USE_TOGGLE, value=0; master yalnız HUD/console görünümünü engeller,
  target zinciri master false olsa da çalışır. Mevcut HUD/TextMsg yazıcıları
  kullanılır; client değişmedi. Orijinal server HUD log'ları portlanmadı.
- game_zone_player flag 1 yalnız canlıları sayar. Oyuncu/human-duck hull
  trace'i, per-player activator/caller/use/value ve count USE_SET rolleri
  korunur. F039 ile intarget/outtarget callback başına değil Use başında
  kopyalanır; nested Use dış çağrının adlarını değiştirmez. Activator handle
  geçersizleşirse caller/count activator null olur. Zone'un kendisi
  kaldırılırsa dağıtım durur. Connected lifecycle ve genel dispatcher
  re-entrancy kapsamının tamamı hâlâ açık.
- Null activator score/hurt/team-master-Use/player-team için reddedilir;
  game_end/team-set/counter-set farklı master/target politikalarını korur.
- Server IsInWorld yalnız ±65536 açık origin aralığına bakar; eski HL hız
  filtresi yoktur. Bu yeni wire formatı, engine coordinate genişlemesi veya
  client prediction değişikliği değildir. Referans/safety sınırları F037'de.

Class alanlarının tamamını geri alan transactional rollback veya bütün save
format parser güvenliği bu sözleşmeyle sağlanmış sayılmaz. Bunlar ayrıca
test/uygulama gerektirir; canlı save/load roundtrip'i henüz yapılmadı.

# Otuz beşinci–otuz altıncı işler: equip callback sırası

Equip Touch sonrası yaşayan equip'in flag 8 değeri default loadout kararına
katılır; callback öncesi snapshot değildir. Equip/player callback sırasında
geçersizleşirse işlem durur. Spawn helper invalid equip cursor'ını sonraki
entity aramasına vermez. PlayerSpawn item/ammo/preference yazmadan önce
player handle kimliğini tekrar doğrular. Bunlar yeni wire mesajı veya client
heuristic'i değil sunucu içi yaşam süresi kontrolleridir; kaldırma yolları
için güvenlik genişletmesi F040'ta ayrı belirtilir.

Default context/config dispatch ve mp_nomedkit→weapon_medkit gate orijinalde
tespit edildi (F041); yerel default loadout henüz tam Sven karşılığı değildir.

# Otuz yedinci–otuz sekizinci işler: loadout/Give sınırı

Default context listesi boşken orijinal Give dispatcher iki yerleşik silah
verir (F042). Dolu liste item ve ammo yollarını ayırır; wire mesajı değildir.
Config sahipliği ve ammo şeması çözülmeden geçici HL fallback değiştirilmedi.

GiveNamedItem başarısız DispatchSpawn sonucunu artık Touch'a taşımaz.
CREATE/Spawn sonrasında receiver ve item handle kimliği kontrol edilir;
recycled slot korunur, başarısız henüz Touch edilmemiş item temizlenir.
Yeni client mesajı, prediction davranışı veya harici silah adı eşlemesi yok.
Orijinalle birebirlikten ayrı güvenlik/cleanup kapsamı F043'te açıklanır.

# Otuz dokuzuncu iş: üst Spawn kamera dönüşü

Gamerules PlayerSpawn sonrasında self-view yalnız aynı serial/identity ile
yaşayan ve FL_KILLME olmayan player edict'ine gönderilir (F044). Normal
oyuncunun kamera sırası değişmez; yeni wire alanı veya client state'i yok.
Bu diğer Spawn hook'larını veya tüm kamera/controller sistemini kapsamaz.

# Kırkıncı–kırk ikinci işler: strip sözleşmesi

- RemoveAllItems normal sıra: autoaim/holster, tank-off, local list Drop,
  model/ownership/suit/flashlight/ammo temizliği, isteğe bağlı satchelfix,
  UpdateClientData ve mevcut CurWeapon-clear yazıcısı. Client parser değişmedi.
- Player callback'te kaldırılırsa sonrasına erişilmez. Pending next item
  serial/free/private identity ile doğrulanır. Bozuk cycle sınırsız dolaşmaz;
  bütçe engine maxEntities'dir, network/weapon limit artırımı değildir.
- player_weaponstrip m_iAffected: 1 tüm oyuncular, 2 seçili dışındakiler,
  diğer değerler seçili oyuncu. Non-player/null activator için fallback yalnız
  non-deathmatch + geçerli player index 1. Flag 1 suit'i de kaldırır.
- Boş weapons_list full-strip'tir. Sonraki F049 diliminde nonempty liste
  için mode 0 include, mode 1 exclude uygulandı; diğer mode'lar işlem yapmaz.
  İkinci flag, tüm save ve pickup transaction kapsamı açık.
- Mod alanları ortak UTIL_ParseInteger ile doğrulanır; suffix/overflow key
  eski değeri değiştirmez. Malformed atoi prefix eşitliği hedeflenmez.

# Kırk üçüncü–kırk beşinci işler: seçici strip ve item kaldırma

- Liste `;` ile ayrılır, boş parçalar atlanır; trim/case-fold/wildcard yoktur.
  En çok 256 isim, isim başına 127 byte kullanılır. Include her liste girdisi
  için ilk sahip olunan classname eşleşmesini siler; yinelenen girdiler ayrı
  eşleşmeleri silebilir. Exclude eşleşenleri korur, diğerlerini kaldırır.
- Item slotu ve üyeliği kaldırmadan önce doğrulanır; Holster/autoaim sonrası
  player/item handle'ları ve liste bağlantısı yeniden kontrol edilir. Başka
  silahı active yapan callback'in seçimi/modeli korunur. Genel RemovePlayerItem
  item'ı öldürmez; weaponbox transferi bu yola ihtiyaç duyar.
- Yalnız seçici strip, ayrılan ve başka oyuncuya taşınmamış item'ı mevcut
  ertelenmiş Kill yoluna verir. Legacy ownership biti aynı ID'li başka item
  kalmadığında temizlenir; suit korunur, geniş ID'lerde geçersiz shift yapılmaz.
  Geniş ID'ler için yeni bir tam sahiplik protokolü eklenmedi.
- Ammo/train/flashlight ve suit seçici filtrede topluca sıfırlanmaz. HUD mevcut
  UpdateClientData üzerinden bildirilir; active kalmadıysa mevcut clear yazıcısı
  kullanılır. Client okuyucusu veya mesaj formatı değiştirilmedi.
- Re-entrant pickup'ın tam atomikliği ve baştan dangling raw link kurtarma
  sağlanmaz. Exclude her kaldırmadan sonra yaşayan listeyi yeniden tarar;
  maxEntities bütçesi cycle/tekrarın sınırsız çalışmasını önler. Bu performans
  üstünlüğü veya tüm server inventory sisteminin tamamlanma iddiası değildir.

# Kırk altıncı iş: co-op default ekipman altkümesi

Co-op fallback iki temel item'ı verirken HL'nin fazladan 68 adet 9mm çağrısı
yapılmaz. Non-coop HL yolu bu ek mühimmatı almaya devam eder. Weapon pickup'ın
kendi default ammo'su değiştirilmedi. Bu yeni mesaj veya client değişikliği
değildir; map/config kaynaklı başlangıç ekipmanı ve medkit hâlâ açık.

# Kırk yedinci–kırk dokuzuncu işler: map player-loadout altkümesi

Co-op rules map başında maps/<map>.cfg kayıtlarını tutar ve uygun default
spawn gate'inde uygular. Yeni mesaj tanımlanmadı: GiveNamedItem, GiveAmmo,
physinfo ve mevcut health/weapon/HUD update yolları kullanılır. Non-coop HL
başlangıcı korunur. Ammo repeat her başarılı miktar için mevcut pickup
mesajını kullanır; capacity dolduğunda etkisiz tekrarlar durur.

World precache ve ServerDeactivate lifecycle hook'ları yalnız yerel C++
rules arayüzüne eklendi; DLL_FUNCTIONS engine callback wire düzeni değişmedi.
Bu C++ düzeninin orijinal Metamod/binary plugin ABI eşitliği iddia edilmez.
Eski client/server protokol okuyucuları değiştirilmedi. Tam map/server/skill
config, medkit, extended armor ve ammo_9mmAR 30/50 tercihi hâlâ açık.

# Ellinci–elli ikinci işler: server/skill config altkümesi

Yeni usermessage, wire alanı veya client okuyucusu eklenmedi. Kayıtlı
skillcfgfile server cvar'ı default skill.cfg yolunu seçer. Config hazırlığı
RefreshSkillData öncesinde default → map → global skill → map skill sırasındadır.
Skill-2 eşlemesi mevcut HLSDK backend'ine uyarlamadır, yeni protokol değildir.
ammo_9mmAR mevcut GiveAmmo/Pickup yolunu kullanır; extended armor ve nosuit
ScoreInfo yan etkisi yeni, kanıtsız mesaj yazılarak çözülmedi.
# Elli üçüncü–elli beşinci işler: armor kapasite altkümesi

Battery usermessage boyutu 2 ve client READ_SHORT korunur. Config'in kabul
edilen pozitif armor/tavan aralığı 32767 ile sınırlıdır; daha büyük bir değer
payload büyüterek veya reader kaydırarak gönderilmez. Bu orijinal gameplay
limiti iddiası değildir. ScoreInfo float armor alanı değiştirilmedi.
Spawn armor=0/tavan=100 ile başlar; map config kayıt sırası startarmor ve
maxarmor sonucunu belirler. Kapasite mevcut entvars armortype alanındadır;
save alanı mevcut FIELD_FLOAT tanımıyla korunur, yeni DLL callback ABI yoktur.
## Co-op skill backend düzeltmesi (F062)

Yeni mesaj veya DLL callback ABI değişikliği yok. Co-op skill verisi base
RefreshSkillData sonrası HL deathmatch sabitleriyle ezilmez; mevcut damage ve
charger tüketicileri yapılandırılmış backend değerlerini kullanır. F063 medkit
metadata araştırması yeni factory, ammo mesajı veya revive protokolü eklemez.
## Vital pickup altkümesi (F064–F069)

ItemPickup STRING bildirimi, Battery SHORT, Health LONG ve ScoreInfo float
alanları değişmedi. Geçici healthcap oyuncunun normal max-health/armortype
alanlarını değiştirmez. Armor geçici cap destek aralığı mevcut signed SHORT
okuyucu nedeniyle 32767'ye kadardır. CItemVital save alanı yerel integer'dır;
native i386 private offsetleri veya save dosyası ABI'sı kopyalanmadı. Yeni
player grant yardımcıları nonvirtual'dır; DLL_FUNCTIONS tablosu değişmedi.

## Medkit ilk server dilimi (F070–F073)

WeaponList ID18, slot0/position2, health ammo/max100, no-clip, flags128;
WeapPickup SHORT18 ve mevcut AmmoX/AmmoPickup LONG sayaçları kullanılır.
Yeni mesaj/evrensel ID veya client reader değişikliği eklenmedi. Weapon ID,
ammo index ve entity index ayrıdır; reserve erişiminde ammo index doğrulanır.
Medkit sunucu otoritelidir: UseDecrement=FALSE, client prediction sınıfı yok;
server weaponanim korunur. Bu cl_lw1 medkit prediction portu değildir.
Save alanları yerel HLSDK tiplerindedir; i386 binary private offsetleri veya
orijinal save dosyası ikili ABI'sı kullanılmaz.

## Medkit player secondary ve revive (F074–F077)

Yeni usermessage yoktur. Secondary sonunda50 health ammo tüketilir; normal
AmmoX/CurWeapon güncellemeleri ve server weaponanim2/3 kullanılır. Player
0.5 saniye sonra uygun hull varsa max-health'in yarısıyla dirilir, mevcut
HUD init yolu health/armor/FOV/train/weapon state'ini yeniler. Puan/ölüm,
armor/max-health veya loadout sunucu tarafından sıfırdan üretilmez. Pending,
start ve next-attempt yerel save alanlarıdır; save dosyası native ABI değildir.

Owner m_flNextAttack her zaman yerel UTIL_WeaponTimeBase clock'u kullanır;
medkit UseDecrement=FALSE attack/idle timer'ları gpGlobals->time alanındadır.
Bu iki zaman tabanı birbirinin yerine geçirilmez. Client prediction sınıfı
eklenmedi. Native NPC/death inventory/unstuck yolları halen kapsam dışıdır.

## Co-op ölüm envanteri (F078)

Yeni mesaj veya client sahiplik heuristiği eklenmedi. Silah/ammo kutuya
sunucuda taşınır; normal AmmoX/CurWeapon/clientdata yolu mevcut formatıyla
kullanılır. Native ölüm politikası mod0/1/2 yerel cvar'lardan okunur; gerçek
Spawn temizliği ile Spawn çağırmayan revival farklı işlemlerdir. Yerel once
flag'i save'e boolean olarak yazılır. 64 silah ID'sinin yalnız ilk32'si
pev->weapons bitmaskesinde temsil edilebilir; üst ID'lere32-bit shift yoktur.
F074–F077'de açık olan death inventory kapsamı bu dilimde yalnız politika ve
retention düzeyinde ilerledi; native özel context/world-drop parity açık.

## NPC revival altkümesi (F079)

Yeni mesaj veya engine callback ABI'sı eklenmedi. Player ve NPC revival
yardımcıları nonvirtual'dır; NPC aynı edict üzerinde kendi virtual Spawn yoluna
döner. Health, deadflag, render ve hareket/animation state mevcut entity packing
yoluyla iletilir. Snapshot health/render/bbox, pending/start ve eski corpse
Think/nextthink alanları HLSDK save sisteminin yerel tiplerini kullanır;
i386 offsetleri veya raw function pointer byte'ları dosyaya doğrudan yazılmaz.
NPC secondary de50 health ammo tüketir; yalnız player hedef +5 puan alır.
Native save ikili uyumluluğu veya tam NPC-specific state uyumluluğu yoktur.

## Map revival gate ve medkit forgiveness (F080–F081)

Yeni wire mesajı yoktur. is_not_revivable yerel CBaseMonster boolean save
alanıdır; player bu alanı miras alır. Spawn/reset map gate'ini kendiliğinden
açmaz. Medkit forgiveness ammo/health/puan için mevcut güncelleme yolunu
kullanır; full-health zero-heal işleminde ammo/puan artışı yoktur. AI enemy
handle'ları ve memory yalnız sunucuda değişir, clientte düşmanlık uydurulmaz.
Native private offsets/save descriptor'ları kanıttır, yerel ABI alanı değildir.

## Weapondata ortak snapshot (F082)

GetWeaponData API imzası ve yerel MAX_WEAPONS64 değişmedi; kayıt88 byte'tır.
Ortak m_fInZoom wire offset0x30 artık yerel gerçek zoom getter'ından yazılır.
GetWeaponZoomState yerel C++ virtual yardımcıdır; engine DLL_FUNCTIONS slotu
veya native silah extra-writer vtable adresi değildir. Her iki yerel modül
bu header ile yeniden derlenmelidir; stock binary plugin C++ ABI eşitliği
ilan edilmez. Player FOV'dan zoom tahmin edilmez, weapon ID hardcode edilmez.

Başarısız metadata/çakışan ID/bozuk veya invalidate edilmiş zincir snapshot'ı
zero'ya alınır; mesaj parser kaydırma, clientside envanter tahmini veya sessiz
limit büyütme yoktur. GetWeaponData dönmeden unlink edilmiş kayıtlar çıkarılır.
Callback sırasında yeni/tanınmayan link görülürse güncel tablo bir sonraki
engine çağrısında tekrar okunur. Yerel UseDecrement filtresi ve legacy user/
throw alanları korunur; native silaha özgü extension writer portu hâlâ açık.

### F083: revolver kontrol ve FOV sahipliği

Yerel Sven revolver secondary FOV mesajı/state değişikliği üretmez; yalnız
next-secondary timebase+0.6 güncellenir. Spawn zoom state'i false'tur.
Reload/holster, haritanın veya camera mekanizmasının atadığı player FOV'unu
sıfırlamaz. Server deploy/idle body multiplayer HL scope bitini kullanmaz.
Reload clip6/anim3/2.5 saniye; ammo aktarımının sahibi mevcut ortak
ItemPostFrame/DefaultReload yaşam döngüsüdür, client adına ammo üretilmez.
Countdown ve dünya-zamanı konfigürasyonları ayrı test edilir. Native
reload clcheck delayed-event/soundcache ve skip-host sözleşmesi bu dilimde
uygulanmış sayılmaz; wire ID/boyut veya client parser değiştirilmedi.

### F084: revolver primary event

Server Python event'i ammo decrement sonrasında, bullet trace'inden önce
üretilir. fparam1/2 ve iparam1/2 sıfır, bparam1 yeni clip'in sıfır olması,
bparam2 sıfırdır. İndeks precache sonucudur; sabit event index kullanılmaz.
Bullet enum wire event ID değildir; native enum5 yerel BULLET_PLAYER_357
olarak semantik eşlenir. İki timer modelinde ateş/dry-fire0.75 gecikmesi
kendi UTIL_WeaponTimeBase tabanına eklenir; client timer yolu korunur.
Native event flags1 ve yerel CLIENT_WEAPONS0/1 host-delivery farkı
F084'te kaydedildi. Sahiplik silinmesi halinde trace-sonrası yeni suit/timer
yazımı yapılmaz; fire event'i hasar öncesinde zaten sıraya alınmış olabilir.

### F085: revolver idle timer ve animasyon seçimi

Server animasyon ID0/6/7/1 seçimi random0..1 ile .4/.75/.9 eşiklerindedir.
Timer sonuçları saniyedir; countdown build'inde silah timer tabanı0,
dünya-zamanı build'inde UTIL_WeaponTimeBase kullanılır. Her render/PMove
çağrısında random tüketilmez; mevcut deadline dolmadan yeni animasyon
gönderilmez. Native skiplocal0 ile yerel UseDecrement teslimatının farkı
F085'te belgelenmiştir; client parser/mesaj genişliği değiştirilmedi.

### F086: silaha özel weapondata writer

GetWeaponData ortak ID/clip/timer/reload/zoom alanlarını hazırlar, ardından
GetWeaponPredictionData ile sınıfa özel alanları doldurur. Varsayılan
writer eski fuser1/throw ve chargeReady/inAttack/fireState eşlemesini
korur. Henüz hiçbir mevcut silahın HL alanları Sven ammo alanlarıyla
değiştirilmedi; yerel Xash ve orijinal Sven prediction yolları farklıdır.

Native Eagle writer'ında iuser1 ammo index, iuser2 reserve ve iuser3
laser-installed değeridir; m_fInZoom görünür lazer değil atış modu
bayrağıdır. Bu sözleşme kaydedildi, fakat Eagle silah writer'ı henüz
yerel sınıfa uygulanmadı. Mevcut sınıflar eski wire davranışını korur.

Çıktı önce tek stack kaydıdır; virtual callback sonrası owner/weapon
EHANDLE, sahiplik ve ID doğrulanır. Silinen, strip edilen veya kimliği
değişen silahın kısmi verisi gönderilmez. Callback'in değiştirdiği temel
timer'lar yeniden normalize edilir. Wire boyutu, kayıt sayısı ve
cl_lw0/CLIENT_WEAPONS0 yolu değişmedi.

### F087: Eagle sunucu otoritesi

`weapon_eagle` ID27, slot1/position2, clip7, primary357/max36, weight15
ile kayıt edilir; pickup mevcut SHORT WeapPickup ve metadata yolunu kullanır.
Özel ağ mesajı, hardcoded usermessage ID veya modlu silah eşlemesi eklenmedi.

Bu dilimde Eagle UseDecrement=FALSE: active predicted clientdata ID ve
weapondata kaydı gönderilmez; mevcut player clientdata/HUD mesajları ammo
ve animasyonu taşır. Fire ve clcheck event flags0 ile owner dahil
teslim edilir; istemci aynı silahı yerelde tekrar simüle etmez. Bu politika
cl_lw1'in tam native tahmini değildir; gecikmeli sunucu otoritesi başlangıcıdır.

Fire event'i native boş float/int alanları ve bparam1=empty/bparam2=1
biçimindedir; secondary clcheck21/22, volume1, iparam1=2, channel1.
İndeksler gerçek precache dönüş değerleridir. Lazer kurulum bayrağı,
lazer aktifliği ve hızlı atış modu birbirinin yerine kullanılmaz.

### F088: oyuncu reload animasyonu

PLAYER_ANIM'e PLAYER_RELOAD=6 sona eklendi; mevcut0..5 değerleri korunur.
Bu DLL içi çağrı enum'udur, yeni bir usermessage veya wire ID değildir.
Yerel ACT_RELOAD zaten32 idi; bu activity enum'u değiştirilmedi.
Eagle yalnız başarılı reload sonrasında bu isteği üretir. Oyuncu sequence'i
modelde crouch_reload_/ref_reload_ + anim extension ile bulunur ve mevcut
entity_state sequence/frame/effects alanlarından iletilir. Viewmodel
reload animasyonu7/8 ve timer1.5, F087'nin DefaultReload yolunda kalır.

Reload üst gövde pozu bitmeden PLAYER_WALK ile aim pozuna dönülmez;
gait/movement girdileri engellenmez. Holster'ın yerel pose cleanup'ı
silah reload state'ini/prediction wire biçimini değiştirmez. Native yerel
prediction entegrasyonu hâlâ açık, bu dilimde açılmadı.

### F089–F091: revolver başarılı reload bildirimi

Viewmodel clip6/anim3, reload2.5 saniye sözleşmesi korunur. Başarılı reload
yalnız bir kez PLAYER_RELOAD6 ister ve events/clcheck.sc gönderir:
delay1.5, fparam1=4 (sample numarası, sound precache index'i değildir),
fparam2=volume0.8..0.9, iparam1=2, iparam2=CHAN_WEAPON, bparam1/2=0.
Event index'i her Precache çağrısında motordan alınır, wire ID hardcode
edilmez. Native flags1 yerine yerel flags0 kullanılır: yerel protokolde
native Sven prediction köprüsü olmadığı için owner'ın sesi dışlanmaz.
Client reader/prediction değiştirilmedi; server idle ikinci ses üretmez.
Native gibi event reload başında kuyruğa verilir, holster bunu iptal etmez.

Model yolları modern/hlclassic olarak Spawn/Deploy'da seçilir; bu dilim
ClassicMode HUD mesajı veya bütün classic controller'ını uygulamaz.
Reload pozu mevcut entity_state sequence/frame/effects yolunu kullanır;
yeni usermessage veya enum kaydırması yoktur. Holster yerel reload pozunu
sonlandırıp viewmodel'i temizler; FOV/harita kamera state'ini değiştirmez.

### F092: revolver map damage snapshot

weapon_357/weapon_python Spawn'da entvars.dmg'yi sunucuya özel float alana
kopyalar. Her atışta geçerli pozitif değer integer'a sıfıra doğru kesilerek
FireBulletsPlayer iDamage argümanına verilir;0/default skill hasarını seçer.
Bozuk/negatif/taşan girdiler0'a düşer; ARM float-to-int UB oluşturulmaz.
Bullet enum'u, damage mesajı, clientdata/weapondata biçimi değişmez;
client kendi başına hasar üretmez. Hasar alanı yerel save'de FIELD_FLOAT
olarak saklanır, orijinal save binary uyumluluğu ileri sürülmez.

### F093: explicit revolver/Eagle hasar flag'leri

FireBulletsPlayer'da yalnız pozitif override kullanılır;0/negatif default
skill yoluna düşer. Revolver/Eagle override flag'i DMG_BULLET ile birlikte:
MyMonsterPointer varsa ve ham hasar kayıtlı m_iMaxHealth'e eşit/büyükse
DMG_ALWAYSGIB, diğer durumlarda DMG_NEVERGIB. Hitgroup hasarı sonradan
TraceAttack'ta uygulanır; eşik kalan health veya headshot hasarı değildir.
Bullet enum'u, usermessage, event/clientdata/weapondata biçimi değişmez.

m_iMaxHealth mevcut FIELD_INTEGER save alanıdır. Canlı monster/player spawn
yerel azami can snapshot'ını başlatır;
player config callback'i sonrası yalnız geçerli handle ile yenilenir.
Diğer bullet ailelerinin flag portu ve native health setter API'si açık.

### F094: 9mm ve MP5 explicit-damage genişletmesi

F093'ün kayıtlı max-health gib seçimi BULLET_PLAYER_9MM/MP5'e de uygulanır.
Native1/2 eşlemesi default dispatch'in sk_plr_9mm_bullet ve
sk_plr_9mmAR_bullet kaynaklarıyla doğrulandı; wire ID veya yerel enum
değeri değiştirilmedi. Default/skill yolunda flags DMG_BULLET kalır;
0/negatif override default skill hasarını kullanır. Sağlık snapshot ve
save şeması bu adımda değişmez. Buckshot ve diğer bullet flag'leri ayrı iştir.

## F098 — Sniper sunucu kayıt/event sözleşmesi

ID23; ItemInfo slot5, position0, clip5, m40a1 reserve15. Yerel
WeapPickup yine mevcut SHORT ID yazıcısını kullanır. ammo_762 bağımsız
mühimmat entity'sidir, secondary ammo değildir. FOV20 scope; FOV0 default
geri dönüşüdür (75/80/100 kullanıcı ayarları sabit90 ile ezilmez).

sniperrifle.sc: iparam1 son mermi, bparam1 scope; clcheck.sc sound20,
volume1, iparam1=2, iparam2=CHAN_ITEM(3). Yerel server-authoritative yol
flags0 ile sahibine de gönderir. UseDecrement=FALSE olduğundan GetWeaponData
bu silahı tahmin edilen kayıt gibi paketlemez; bu native prediction portu
değildir. Client okuyucuları, wire boyutları ve eski enum değerleri değişmedi.
Hasar enum/flag ayrıntısı F098 findings kaydındadır; native bullet4 ile
yerel HL buckshot4 karıştırılmadı.

## F099 — M249 kayıt ve event sözleşmesi

weapon_m249/weapon_saw aynı kayıt: ID24, slot5/pozisyon1, clip200,
556 ammo/reserve600. ammo_556100, ammo_556clip30 verir; bunlar secondary
ammo değildir. WeapPickup yine SHORT, mevcut CurWeapon/AmmoX okuyucuları
ve boyutları korunur. Native m249(_LEGACY).sc event'inde iparam1 kalan clip,
diğer payload alanları0; prediction kaynağının cone/body alanlarıyla
karıştırılmadı. Yerel event flags0 ve UseDecrement=FALSE fallback'i geçerlidir.
Yeni semantik BULLET_PLAYER_556 sona eklendi; mevcut HL bullet ID'leri
değişmedi. Native bullet3 ve sk_556_bullet kaynağı için findings F099'a bak.

## F100 — M16 kayıt, burst ve secondary clip

ID25, slot2/position3, clip30/reserve556600, secondary ARgrenades10,
loaded clip1. Spawn mermi60/loaded0. Yükleme reserve10→9 ve loaded0→1;
atış loaded1→0, reserve9 olarak kalır. GetSecondaryClip mevcut CurWeapon
yazıcısına loaded sayısını sağlar: HUD1|9 ayrı alanlardır. Mesaj ID/uzunluk
ve client parser değişmedi; WeapPickup SHORT ID kaydı sürer.

m16a2.sc iparam1 atış öncesi clip, bparam1 burst'ün ilk mermisi, diğer
payload0. clcheck.sc sound2/3, volume0.8, iparam1=2, iparam2=CHAN_WEAPON1,
bparam1=1. Burst üç atış/0.07 aralık/0.5 primary gate; grenade yükleme1.5,
ateş sonrası primary/secondary0.8 ve idle5 saniye. Atışlar frame başına en
fazla1 kez ilerler; biriken bütün atışlar tek frame'de üretilmez.
Sunucu otoriteli UseDecrement=FALSE ve event flags0; native prediction
state writer'ı tamamlandı anlamına gelmez. Launcher/renderer ve uzak orijinal
sunucuların weaponlistfix sahiplik yolu değiştirilmedi.

## F101 — Uzi ön sözleşmesi; yeni wire biçimi yok

Native single/dual Uzi ortak ID17 kullanır; dual ownership ile seçili dual
mode farklı state'lerdir. Metadata clip32,9mm reserve250, slot1/position3,
flags32; weight15/20. Extra writer iuser3'e dual bool ve iuser4'e ikinci
clip'i yazar. Bu adımda yalnız binary sözleşmesi doğrulandı; yerel Uzi
prediction veya sahiplik mesajı eklenmedi. Ammo pickup32 adet9mm verir ve
ortak LONG AmmoX/AmmoPickup yolunu kullanır. Mesaj ID/uzunluk/client parser,
weaponlistfix ve cl_lw davranışları değiştirilmedi.

### F102 — Reload aktarımının sorumluluğu

Ortak server reload tamamlanması, owner next-attack kapısı geçildiğinde,
tek clip/ammo slot aktarımını yapar; ardından mevcut TabulateAmmo ve
in-reload temizliği korunur. Yeni mesaj, payload, ID, weapondata alanı veya
client prediction kuralı eklenmedi. TransferReloadAmmo yalnız server'dadır;
CLIENT_DLL dalının mevcut hesabı korunur. Uzi'nin ikinci clip'i ayrı native
fazda aktarılır; ortak helper eklenmesi Uzi state makinesi/prediction portu
anlamına gelmez. Duplicate pickup'ın extraction öncesi doğrulanmış clip
dönüşümü henüz bir sahiplik mesajı veya otomatik yerel pickup uygulaması değildir.

### F103 — Reload başlangıcı ve iki fazın kapıları

Server-only StartReload currentClip ve ammoIndex'i ayrı alır; burada ammo
mesajı/clip transferi yoktur. Normal DefaultReload mevcut primary alanlarını
kullanır. Owner gate delay, genel idle3 saniye olarak kurulur; server body
parametresi mevcut weaponanim göndericisinde korunur. Native Uzi üst helper'ı
idle'ı1.8'e çeker ve attack gate'lerini ayrıca yönetir; bu üst state makinesi
yerel Uzi olarak henüz uygulanmadı. Native Windows relative ve Linux absolute
timer modelleri testte ayrı kuruldu; binary offsetleri yerel C++ yapıya taşınmadı.
Yeni wire biçimi, kayıt numarası, client reader veya sahiplik heuristiği yoktur.

## F104 — Uzi/dual Uzi sunucu dilimi ve CurWeapon bit düzeltmesi

weapon_uzi/weapon_uziakimbo ortakID17 ve canonical weapon_uzi kaydıdır;
slot1/position3, flags32,32 clip ve250 adet9mm taşınır. İkinci şarjör ayrı
LONG olarak CurWeapon'a yazılır; mode açıkken state'e4 eklenir. Yeni
GetWeaponHUDFlags hook'u diğer silahlarda0'dır. Ortak eski m_fInReload→4
eşlemesi kaldırıldı: native Windows102aacbd–102aace5/Linux55c094–55c121
yürütmeleri reload değişiminin bu biti etkilemediğini doğruladı. Bu bir
client parser değişikliği değildir; yanlış yerel server göndericisi düzeltildi.

Atış uzi.sc/uziakimbo.sc, iparam1 anim5/14/13/15; fparam ve diğer payload0.
Sunucu otoriteli event flags0 kullanılır; native flags1 prediction köprüsü
henüz yoktur. Native bullet9, yerel enum12 ile temsil edilir; eski enumlar
yeniden numaralanmadı. sk_plr_uzi tamsayı kısmına pozitif map dmg eklenir;
TraceAttack bayrağı yalnız DMG_BULLET'tır,0 damage başka skill'e düşmez.
Primary0.07, dry0.15; single reload3/2.5, dual iki faz10/11/1.8 saniye.
İki şarjörün bitmesi, tek tarafın kalması, mod değiştirme ve son şarjörü
primary'ye aktarma server state'idir; clientte yeni heuristic eklenmedi.

Duplicate pickup ikinci Uzi sahipliğini kurar. Ek default/artan ammo'nun
aktarımı native koşullu helper'a göre spawnflag4096 ile yapılır; normal
ikinci Uzi alma fazladan bir reserve grant üretmez. F102/F103'te helper'ın
koşulsuz ExtractAmmo sanılan ismi düzeltildi; o testlerin clip dönüşüm
sonuçları geçerli, sonraki grant davranışı o aşamalarda sınanmamıştı.

F105 respawn callback korumaları wire formatını, ID'leri veya client
okuyucularını değiştirmez. Respawn noktası→factory→hidden/think→floor→zaman
normal sırası korunur; callback sonrası kaybolmuş entity için işlem kesilir.
Uzi mode kopyalama gerçek base CheckRespawn üzerinden sınandı; inherited
virtual dispatch zaten vardı, yeni vtable slotu eklenmedi.

### F106 — Split-drop ownership/HUD sözleşmesi

İkinci Uzi ayrıldığında eski item oyuncu listesinde ve ownership maskesinde
kalır; primary elde tutulur, left clip0 ve dual HUD bit4 false olur.
GetSecondaryClip/GetWeaponHUDFlags ve mevcut CurWeapon writer'ı bu durumu
aktarır; yeni mesaj veya sabit usermessage ID eklenmez. Normal tam drop'ta
weapon bit'i ancak item başarıyla paketlendikten sonra temizlenir.
Named inactive split-drop, aktif item'ın animasyonunu/silahını değiştirmez.
Yedek mermi regular silahlarda floor(reserve/2) aktarılır, source'ta ceil
yarısı kalır; kapasite/packing hatasında gerçekten aktarılmayan mermi silinmez.
Bu server-authoritative sözleşmedir; cl_lw1 prediction portu değildir.

### F107 — Minigun metadata ve event sınırı

Weapon ID21, HUD slot9/position1 ve primary556/reserve600, clip-1;
server liste bucket4 bu HUD slotundan bağımsızdır. Native iki binary'de
M249/sniper bucket3 iken HUD slot5'tir. Yeni wire alanı/mesaj ID'si eklenmedi.
WeapPickup mevcut SHORT writer'ını kullanır. Minigun bir atışta iki bullet
üretip reserve'den1 tüketir. Spin event iparam1 mode1=start,0=hold,2=stop;
diğer payload alanları0. Fire event payload'ı0; mevcut client okuyucusu
kullanılır. Yerel authoritative eventflags0, spin reliable/update bayrakları
korunur. Native weapondata writer/reader3ffd0e/3ffd74 henüz portlanmadı.

### F108 — Heavy hareket clientdata sözleşmesi

Minigun, deploy/idle sırasında0.33, spinup0.67, primary devamında0.99 hız
azaltması ister; holster kaldırır. fuser4>=1 zıplama engelidir; bu alanın
cd->fuser4 kopyası ve ortak PM_Jump okuyucusu zaten mevcuttu. Yeni wire alanı,
ID, physinfo key icadı veya client prediction değişikliği yapılmadı.
Hız sonucu pev.maxspeed ve mevcut pfnSetClientMaxspeed yolu ile yayımlanır;
engine callback yalnız değer değişince çağrılır. Server Jump animasyonu da
aynı engeli gözetir. Canlı uzak-server regresyonu yapılmadı.

### F109 — Ladder/held ayrımında yerel flag anlamı

Native physicsFlags bit64 barnacle victim istisnasıdır; yerel
PFLAG_ONBARNACLE bit4'tür. Bu bir wire flag taşıma değişikliği değildir.
Minigun server saldırı kararı yerel semantik bayrağı kullanır; clientdata,
mesaj ID/payload, prediction veya ortak pmove biçimi değiştirilmedi.
Waterlevel3 kontrolü held istisnasından bağımsızdır.

### F110 — Tertiary usercmd ve yerel timer

Mevcut IN_ALT1(1<<14) üçüncül saldırıya gider; hazır secondary/primary
önceliklidir. Secondary ve tertiary bit'i callback öncesi tüketilir;
clientte basılı tutulan tuş sonraki usercmd ile yeniden gelir. Yeni buton
biti, message ID, payload veya weapondata alanı eklenmedi. Bağımsız server
tertiary timer mevcut absolute/UseDecrement ayrımına uyar; minigun tertiary
secondary'ye delege eder. Bu yerel server input desteğidir, native tertiary
prediction/weapondata portu değildir. Client input/prediction kodu korunur.

### F111 — Shockrifle metadata ve charge yaşam döngüsü araştırması

Native ItemInfo: ID28, ammo "shock charges"/max100, clip-1,
HUD slot9/position0/flags6/weight25. i38660-byte ItemInfo belleği yerel
wire format veya struct şeması değildir; yerel kayıt implementasyonu bekler.
events/shockrifle.sc ve shockriflebeam.sc ayrı kayıtlar; indeksler runtime
precache sonucudur, evrensel event ID varsayılmaz.

Server primary normal tüketim2, sualtı discharge tüketim20. Düşük rezerv
decay'i<=30 eşikte1 tüketir; normal recharge değildir. Linux/Windows ammo
yardımcıları ve Linux primary çağrı sınırları F111 testleriyle kaydedildi.
Bu bulgu yeni mesaj/weapondata alanı eklemez. Prediction ammo/beam state
writer-reader ve depletion mesajları ayrıca incelenecek; çalışan client
ve uzak sunucu parser'ına bu tur değişiklik yapılmadı.

### F112 — ShkFlash server göndericisi

REG_USER_MSG("ShkFlash",13): xyz üç float32 little-endian bit temsili ve
uint8 large flag. Shock beam impact MSG_PVS ile large=1 gönderir. Yerel
engine'ın WRITE_COORD quantization yoluna bağlanmaz; memcpy ile float
bitleri WRITE_LONG üzerinden taşınır. Böylece mevcut client fixed13
reader'ı ve70000 gibi SHORT coord aralığı dışı konumlar korunur.
Linux gerçek Touch writer callback'leri ve Windows kayıt/global xref'i
bağımsız doğrulandı. Client reader veya engine protokolü değiştirilmedi.
Runtime mesaj ID'si link kaydından alınır; sabit ID eklenmedi.

### F113 — Shockrifle depletion mesajları

Linux4ddfe4 ve Windows10245ff0 gerçek gövdelerinde:
SRDetonate MSG_PVS fixed13 = float32 x/y/z + uint8 charge64.
Görsel origin, weapon origin ile aynı olmak zorunda değildir.
Hasar ve owner detach çağrılarından sonra SRPrimedOff MSG_ONE
fixed1 = uint8 owner entity index gelir. İki writer gövdesi aynı
13/1-byte sözleşmeyi üretir; mevcut client okuyucuları bu biçimdedir.
Yeni server weapon sınıfı ve onun yerel mesaj kayıtları henüz
eklenmedi. Bu araştırma client parser, numeric ID veya ağ limitini
değiştirmez. Native WriteCoord callback'i bu binary'de float32 writer
sınırıdır; yerel quantized WRITE_COORD ile otomatik eş tutulmaz.

### F114 — Shockrifle secondary event sözleşmesi

İki native server binary'sinde arc helper çağrısı sonunda PlaybackEvent
FEV_NOTHOST1, owner edict, runtime shockriflebeam event index kullanır.
Delay0, origin/angles sıfır vector ve altı custom parametre sıfırdır.
Hedef koordinatları, armor miktarı veya trace ağırlıkları için yeni
parametre/usermessage eklenmez. İlk secondary girişinde sound/muzzle FX
kurulur, arc helper/event bir sonraki aktif secondary çağrısındadır.
Native alan-hit helper içindeki tempentity writer'ları bu turun
sınırıdır; onlar tamamlandı veya clientte eksiksiz sayılmaz.
Çalışan client okuyucuları ve prediction bu araştırmada değiştirilmedi.

### F115 — Alan-hit tempentity ve holster

Alan-hit ek hasarından sonra MSG_BROADCAST/SVC_TEMPENTITY/TE_BEAMPOINTS
gönderilir: kaynak ve hedef xyz için altı engine coord, SHORT runtime
sprite; frame0/rate0/life1/width20/noise100/R96/G180/B255/A255/speed50.
Yerel helper WRITE_COORD ile mevcut engine serializer'ına uyar;
usermessage'ler gibi sabit float32 payload varsaymaz. Signed-short
sprite reader için geçerli pozitif wire aralığı korunur.

İki native holster/stop gövdesinde dört beam handle'ı temizlenir ve
SRPrimedOff owner-index byte mesajı state0 ve skiplocal1 dahil gönderilir.
Bu tur yerel holster writer veya yeni mesaj kaydı eklenmedi; tam
weapon sınıfı henüz yok. Yalnız alan-hit helper'ı server build'ine eklendi.
Çalışan client/engine parser'ları ve numeric message/event ID'leri korunur.

## F116 — Shockrifle priming ve attachment sunumu

SRPrimed göndericisi iki native server'da MSG_ONE(owner), sabit5 byte:
BYTE owner entity index + global time'ın float32 bitleri (dört BYTE).
ItemPostFrame ammo<=30 olduğunda yalnız ilk priming için gönderir.
Depletion, primed efekt helper'ı ve base frame sırası F116 findings'dedir.
Yeni yerel kayıt veya client değişikliği yapılmadı; mesaj tam silah
sınıfının priming yaşam döngüsüyle beraber bağlanacak.

Muzzle CSprite'ları owner'a MOVETYPE_FOLLOW ile bağlıdır; skin=owner
entity index, body=attachment1..4, aiment=owner edict. Efekt entity
indeksi ile weapon ID veya model precache indeksi karıştırılmaz.
Native effects0x8000 yazımı kanıtlıdır; tüketici semantiği henüz açık
olduğundan yeni parser/renderer anlamı eklenmez.
