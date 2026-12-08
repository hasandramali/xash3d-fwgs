# İlk doğrulama ve tekrar üretme

## Otomatik kontroller

```sh
python scripts/tests/test_sven_server_foundations.py -v
python -m unittest discover -s scripts/tests -p 'test_sven_server*.py' -v
```

İlk dilimde 4 test geçti:

1. Referans snapshot callback sayısı, kritik adresler ve mesaj boyutları.
2. Yerel iki ammo kaydının orijinal kayıt boyutlarıyla eşleşmesi.
3. Binaries mevcutsa statik envanterin hash-korumalı yeniden üretimi.
4. Gerçek `CBasePlayer::GiveAmmo` ve `SendAmmoUpdate` gövdelerinin mock engine
   ile Clang/UBSan altında derlenip çalıştırılması: 10000 count'un korunması,
   INT_MAX, son geçerli ammo slotu, değişmeyen count'un tekrar gönderilmemesi,
   sıfıra geçiş, kapasite sınırı, geçersiz ammo, gamerules reddi ve kayıt
   öncesinde pickup bildirimi yollanmaması.

Mock test class layout, gerçek edict, bütün engine callback'leri veya canlı
paket yolunun doğru olduğunu kanıtlamaz. i386 referanslar bu cihazda çalıştırılmadı.

İkinci dilimde toplam yedi test geçti. Yeni fixture gerçek server writer'larını,
`CBasePlayerWeapon::UpdateClientData` ve client CurWeapon/WeapPickup okuyucularını
birlikte derleyip UBSan altında çalıştırır. 10000 clip, SHORT id 300, on-target /
reload bitleri, FOV, secondary-only clip değişimi, delta bastırma, aynı oturumda
clear → yeniden silah alma, observer clear ve on pickup göndericisi kapsanır.
ID 300 yalnız wire genişliğini sınayan fixture'dır; yerel sunucunun 300 silah
ID'sini gameplay/prediction ile desteklediği iddia edilmez. Legacy 4-byte client
pickup okuması da korunur. WeaponList alan sırası gerçek okuyucuyla karşılaştırılır.

## Bağımsız server build

CMake bu Termux ortamında linker hatası verdi; kaynak değiştirmeden Waf yolu
kullanıldı. Mevcut `hlsdk-portable/build/` içindeki client çıktıları silinmedi.

```sh
cd hlsdk-portable
WAFLOCK=.lock-waf_sven_server ./waf configure \
  --out=build/server-port --skip-subprojects=cl_dll \
  --build-type=debug --64bits --disable-werror
WAFLOCK=.lock-waf_sven_server ./waf build \
  --out=build/server-port --targets=server -j2
```

Gerçek sonuç: Android/AArch64, `build/server-port/dlls/libhl_android_arm64.so`.
Waf mod seçenekleri halen `valve/hl` varsayılanında; install çalıştırılmadı.
Bu dosyanın üretimi Sven sunucu özelliklerinin tamamlandığı anlamına gelmez.
Derlemede önceden mevcut `offsetof`, polymorphic memset ve NEON inline
uyarıları vardı; bu dilimde konuyla ilgisiz refactor yapılmadı.

Ortak weapons.h ve client clear değişikliği için ayrı no-VGUI client build'i:

```sh
cd hlsdk-portable
WAFLOCK=.lock-waf_sven_client ./waf configure \
  --out=build/server-port-client --skip-subprojects=dlls \
  --build-type=debug --64bits --disable-werror
WAFLOCK=.lock-waf_sven_client ./waf build \
  --out=build/server-port-client --targets=client -j2
```

`build/server-port-client/cl_dll/libclient_android_arm64.so` üretildi. Bu
no-VGUI host kontrolü, CI'daki tam FreeVGUI Android/iOS paket build'i değildir.

## Canlı smoke testi: henüz yapılmadı

Temel silah sözleşmeleri kapatıldı; diğer spawn/HUD mesajları gözden geçirilip
doğru gamedll yolu seçildikten sonra küçük kontrollü mapte:

1. Listen ve dedicated sunucuya bağlan; health 100, canlı scoreboard ve hareket.
2. İkinci oyuncuyla HUD/scoreboard/armor güncellemelerini karşılaştır.
3. Ammo al/tüket, yüksek count ve sıfıra geçiş; HUD doğru kalmalı.
4. Silah değiştir, reload, zoom; `cl_lw 0` ve `cl_lw 1` ayrı denenmeli.
5. Öl/respawn, observer, weaponstrip; 0.1 saniye içinde yeniden alma.
6. Disconnect/reconnect ve changelevel; HUD/ammo/FOV/control state'i yeniden kurulmalı.

Bu tur oyun datası + çalışan engine oturumu ile bu senaryolar yürütülmedi;
ARMv7 ve iOS build/canlı testleri de henüz yapılmadı.
# 2026-11-30 — HUD/score üçüncü dilim

`python -m unittest discover -s scripts/tests -p 'test_sven_server*.py' -v`:
9 test geçti. Yeni test gerçek ResetClientHUD, ForceClientDllUpdate,
SendAmmoUpdate ve UTIL_SendScoreInfo gövdelerini UBSan ile çalıştırır.
UpdateClientData'nın HUD başlangıç/health/armor/FOV prefix'i ve son cache
atamaları kaynak dosyadan alınır; damage, flashlight zamanlayıcısı, train
sender'ı, WeaponList döngüsü ve gerçek item callback'leri bu fixture'ın
dışındadır. Dolayısıyla tam UpdateClientData/oynanış testi değildir.

Kontroller: ResetHUD→InitHUD sırası; gamerules InitHUD callback'inin yaptığı
durum değişiminin gönderilmesi; ilk girişte bir kez init, tekrarlı reset'te
init/join tekrarının olmaması; değişmemiş FOV/health/armor ve 10000 reserve
merminin reset'ten sonra yeniden gönderilmesi; normal frame'de delta
bastırılması; ForceClientDllUpdate; hide-only değişimde ScoreInfo; 20-byte
float score/health/armor ve LONG deaths; null oyuncu; sıfır/fractional/büyük
Health sınırları. Paket fixture'ı little-endian byte yazımı yapar, i386
struct offsetlerini native yapıya kopyalamaz.

Aynı ayrı lock/output ile Android ARM64 server ve no-VGUI client Waf
derlemeleri geçti. Mevcut deprecated strtok/nontrivial-memcall
uyarıları bu işin kapsamına alınmadı. ARMv7/iOS derlemesi ve gerçek map testi
bu cihazda yapılmadı; bunlar için uyumluluk sonucu verilmez.

# 2026-11-30 — Observer/clientdata dördüncü dilim

Yeni test, gerçek UpdateClientData callback'inin tam gövdesini, gerçek
Observer_CheckProperties ve RenewItems gövdelerini mock entity/player/engine
üstünde derler. common/entity_state.h gerçek clientdata_t tanımı kullanılır;
iuser1/iuser3/fuser4 offsetof değerleri static_assert ile doğrulanır.
CLIENT_WEAPONS=0 ve =1 ayrı executable olarak ASan+UBSan altında çalışır.

Kapsam: null/başlatılmamış edict; normal state; cl_lw 0 iken in-eye aktif ID;
observer kimliği ile target health/FOV/fuser4 ayrımı; oyuncu olmayan target;
targetsız fallback; -1, MAX_AMMO_SLOTS ve son geçerli ammo index; uzun/null
physinfo; aynı observer state'inde delta bastırma; cache invalidation sonrası
aynı silahı yeniden bildirme; in-eye dışına çıkarken FOV 0; RenewItems'ın
metadata/HUD yenilemesi ve gerçek ammo/aktif item'ı koruması. Restore hata
kontrolünün RenewItems'tan önce olması kaynak testiyle kontrol edilir.

Bu bir gerçek save dosyası roundtrip'i, EHANDLE serial/edict yeniden kullanım
testi veya canlı iki oyunculu harita testi değildir. Fizik, silah prediction
simülasyonunun tamamı ve orijinal binary ile runtime karşılaştırma yapılmadı.

Tam paket: 11 test. Android ARM64 server ayrı Waf lock/output ile derlendi;
mevcut client.cpp nontrivial-memcall uyarısı kapsam dışı bırakıldı. Client
kaynağı değişmedi. ARMv7/iOS çapraz derlemesi yapılmadı.

# 2026-11-30 — Spawn, observer seçimi ve ölüm: üç dar dilim

Toplam 13 otomatik test. Yeni ASan+UBSan fixture gerçek Spawn, Killed,
EnableControl ve respawn gövdelerini çalıştırır. Engine/model/sound/gamerules
bağımlılıkları kontrollü mock'lardır; asset/AI/physics simülasyonu değildir.

Kontroller:

- Eski observer index/target, hide, train hızı ve ölüm think callback'i ile
  başlayan oyuncunun normal spawn'a dönmesi; durum temizliğinin gamerules
  callback'lerinden önce olması; self-view dönüşünün PlayerSpawn sonrasında
  olması; m_fGameHUDInitialized'ın respawn'da korunması.
- Health 100 ve negatif overkill ile doğrudan Killed; LONG Health 0 ve FOV 0
  bildirimleri; holster/tank çağrıları; gib kararında negatif health'in
  korunması; respawn'ın ölüm think'ini temizlemesi; co-op/deathmatch/corpse
  kopyalama ve eski single-player reload dalları.
- Değiştirilmemiş EnableControl'un FL_FROZEN aç/kapatması ve diğer flag'leri
  koruması.
- Önceki clientdata fixture'ı genişletildi: gerçek FindNextPlayer/CheckTarget
  gövdeleri de CLIENT_WEAPONS 0/1 altında çalışır. İleri/geri wrap, gizlenen
  veya spectator olmuş hedef, hiç hedef yokken roaming, hatalı client dışı
  target index, client slot'unda oyuncu olmayan entity, maxClients=0 ve
  aramanın en fazla maxClients lookup yapması kontrol edilir.

Snapshot'a DispatchSpawn→player vtable, observer-exit, Spawn, Killed health
clamp ve EnableControl disassembly kanıtları eklendi. Tam orijinal davranış,
save dosyası roundtrip'i, iki cihazlı canlı oyun veya EHANDLE serial yeniden
kullanımı bu fixture'larla doğrulanmış sayılmaz. ARM64 server build'i geçti;
ARMv7/iOS çapraz derleme ve canlı test yapılmadı.

# 2026-11-30 — Rules/respawn/restore çağıranı: üç dar dilim

Toplam 16 otomatik kontrol; yeni/uzatılan C++ fixture'lar ASan+UBSan ile çalışır.

- Rule-selection fixture gerçek InstallGameRules, IsMultiplayer, IsDeathmatch
  ve IsCoOp gövdelerini kullanır. Config'in seçimden önce yürütülmesi,
  coop/deathmatch=0/1 kombinasyonları, co-op'un teamplay/busters önceliği ve
  eski single/team/deathmatch/busters yollarının korunması test edilir.
- Spawn/death fixture artık gerçek PlayerDeathThink gövdesini de çalıştırır.
  DEAD_RESPAWNABLE olduktan sonra respawn izninin geri alınması, attack ile
  deadline'ın atlanamaması, deadline'a tam varıldığında yeniden doğuş ve
  auto-respawn'ın da izin kontrolünden geçmesi test edilir. Bu fixture'ın
  eski yöntemi PlayerDeathThink için stub idi; artık o sınır kaldırıldı.
- Restore fixture gerçek DispatchRestore, CBasePlayer::Restore ve RenewItems
  gövdelerini çalıştırır. Null context/private object, Restore false sonucu,
  must-spawn/precache ayrımı, Restore sırasında private object kaybı, global
  table/index/location ve ENTVARS peek hatası, eksik global kayıt, overlay
  hatasında landmark rollback/metadata değişmemesi ve başarılı overlay
  callback sırası test edilir. Başarılı player restore'da sağlık/zırh/ammo/FOV
  korunması, HUD yenilemesi, duck hull, landmark'sız konum ve timer sıfırlama
  dalları kontrol edilir.

Restore fixture'ının ReadFields/ReadEntVars bağımlılıkları kontrollü mock'tur;
gerçek CSave/CRestore byte formatı roundtrip'i veya orijinal save dosyası testi
değildir. Kodun tamamının bozuk save girdisine güvenli olduğu iddia edilmez.
ARM64 server Waf derlemesi geçti. Canlı map, ARMv7 ve iOS testi yapılmadı.

# 2026-11-30 — Rules mode/ilişki/hasar: dört dar dilim

Toplam 18 test. Yeni damage fixture gerçek IsCoOp, PlayerRelationship,
FPlayerCanTakeDamage ve FlPlayerFallDamage gövdelerini ASan+UBSan ile çalıştırır.
Null girdiler, aynı sınıf, ally/fear/hostile, farklı ve sınır dışı sınıflar,
brush flag/inline model/boş model, godmode önceliği, self/world damage ve
co-op dışı legacy yol kontrol edilir. -1/0/1, kesirli cvar, uç değerler,
NaN/sonsuz, progressive hasar ve velocity yan etkisi test edilir.
Relation callback'i mock'tur; tam NPC matrisi ve gerçek hasar uygulaması
fixture kapsamı değildir. Reference snapshot rules vtable, mod sorguları,
Classify/IsBSPModel çağrı hedefleri ve düşme sabitlerini hash'e bağlı saklar.
Rule-selection testi IsDeathmatch'in co-op içinde de TRUE olmasını doğrular.

Manuel smoke: iki canlı oyuncuyla teammate hasarı engellenmeli; self-grenade,
hostile NPC ve trigger_hurt hasarı korunmalı. Godmode brush'tan korunmalı.
mp_falldamage -1/0/1 ayrı düşme testleriyle denenmeli. Bunlar henüz çalıştırılmadı.

# 2026-11-30 — Co-op respawn deadline

Spawn/death fixture artık gerçek GetRespawnTime gövdesini de çalıştırır.
mp_respawndelay=6 + extra=2 için 107.99'da bekleme, 108'de respawn;
deadline'da geri çekilmiş gamerules izni; tuş basılıyken readyTime geçişi;
auto-respawn'ın 6 saniyeden önce başlamaması; spawn'da deadline/ek süre
temizliği; -1/0.09/0.1/NaN/sonsuz cvar ve negatif/NaN ek süre;
iki FLT_MAX toplanırken float taşması olmaması; legacy deathmatch bırakma
ve >5 saniye eşiği kontrol edilir. Ayrı sözleşme testi property/default/
registration/save alanlarını doğrular. Save byte-format roundtrip değildir.

Manuel senaryo: co-op'ta mp_respawndelay 6 ile ölürken attack basılı tut,
sonra 0/2/6 ile tekrar dene. mp_forcerespawn 0 ve 1'i ayrı dene; tuşlarla
deadline atlanmamalı, izin değişikliği gerçek Spawn öncesinde etkili olmalı.
Bu senaryolar cihazda henüz çalıştırılmadı.

# 2026-11-30 — Countdown, ready bildirimi ve ölüm animasyonu

- Spawn/death fixture gerçek UpdateRespawnMessage ve DeathThink'i kullanır:
  6→5→1 metni, aynı saniyede yüzlerce çağrıda tek mesaj, singular/plural,
  sadece doğru oyuncuya gönderim, gamerules izni/deadline'ın ready'yi
  engellemesi, idle durumda ready'nin bir kez görünmesi, bekleme uzatılınca
  yeniden kurulması, spawn'da cache temizliği, spectator/deathmatch dışlama
  ve çok büyük finite sayılarda bounded string testleri.
- Gerçek Killed/DeathThink ile aynı time=500'de 300 çağrı animasyon süresini
  ilerletmez; 503.99'da bekler, 504'te yerel 4 saniyelik fallback biter.
  Geriye kayan saat negatif sayaç üretmez. ReadFields mock'lu restore ve
  RenewItems fixture'ları transient mesaj cache'inin temizlenmesini de sınar.
- Yeni wire fixture gerçek util.cpp ClientPrint gövdesini ASan+UBSan ile
  çalıştırır: değişken kayıt ID'si, MSG_ONE recipient, dest=4 BYTE, NUL-sonlu
  STRING ve optional STRING parametreleri. Client TextMsg okuyucusunun
  HUD_PRINTCENTER/CenterPrint yolu kaynakta kontrol edildi; burada gerçek
  engine üzerinden HUD render testi yapılmadı.

Manuel test: mp_forcerespawn 0 ile öl, geri sayım sonunda hazır mesajını gör,
birkaç saniye bekle ve attack ile yeniden doğ. Ardından mp_forcerespawn 1,
beklerken mp_respawndelay değişimi ve save/load ile tekrarla. Çok farklı
FPS/cmd-rate koşullarında animasyon bekleme süresi aynı dünya süresi olmalı.
Bu canlı karşılaştırmalar henüz çalıştırılmadı; ARMv7/iOS cross-build yok.

# 2026-11-30 — Equipment alt kapsamı ve suicide

Equipment fixture gerçek CGamePlayerEquip sınıfını, KeyValue/Touch/EquipPlayer/
Use yöntemlerini, spawn helper'ını, CHalfLifeMultiplay::PlayerSpawn'ı ve
üretim IMPLEMENT_SAVERESTORE makrosunu ASan+UBSan ile çalıştırır.

- Ayar adlarının item olmaması, # suffix, count negatif/0→1, numeric overflow
  ve trailing garbage reddi; 32 slotta sınır. Item adları fixture örnekleridir,
  üretim koda modlu silah eşleme listesi eklenmedi.
- Master ve UseOnly Touch'u durdurur; doğrudan Use'un master davranışı
  referans gibi ayrı tutulur. Flag 2 targetname case mismatch/eksik/eşit
  senaryoları; flag 4 single/all replace ve non-player/null girdiler.
- Spawn'da uygunsuz master/UseOnly/mode default loadout'u bastırmaz;
  flag 8 tek/çok equip birikimi, suit ve auto-switch tercihi korunur.
  Legacy non-coop yolu değişmez. Native HL fallback test edilir; Sven
  default-config loadout'un tamamı test edildiği iddia edilmez.
- Save/restore gerçek descriptor'ları ve macro'su alanları field-copy mock'una
  yollar; mod/count/name geri yüklemesi, base ve field hata dönüşleri test
  edilir. Gerçek CSave token/string-table/byte roundtrip'i değildir.
- ClientKill fixture gerçek callback'i kullanır: null/private/non-player,
  dead/observer ret, self -10 overkill, GIB_NEVER, bir saniye cooldown ve tam
  sınır. Ölüde tekrar kill cooldown'u veya death akışını yenilemez.

Canlı test önerisi: game_player_equip içeren küçük map'te flag 1/2/4/8,
master ve iki farklı targetname ile spawn ve relay Use'u dene; save/load
sonrasında dağıtımı yinele. Ölüyken/observer iken kill spam'ı respawn süresini
yeniden başlatmamalı. Bu canlı testler henüz yapılmadı.

# 2026-11-30 — On map-rule runtime senaryosu + world sınırı

Yeni fixture üretim sınıf tanımları ve yöntem gövdelerini kaynaklardan alır;
CRuleEntity master gate'i, base Spawn, string/color ve TeamsMatch helper'ları
da gerçek gövdelerdir. Engine trace, HUD, target dispatcher ve gamerules
backend'i kontrollü mock'tur. Save descriptor/macro'ları yalnız link için
derlenir; bu fixture bir save/restore testi değildir.

| Test | Kontrol |
| --- | --- |
| counter | OFF/ON/TOGGLE/SET, integer kesme, default eşitlik/flag 4 >=, reset/fire-once, NaN/sonsuz/int taşması |
| counter_set | Fractional 3.75 değeri USE_SET ile korunur, fire-once/master |
| score | Kişisel/takım/negatif skor, null/non-player/master, NaN ve integer key taşması |
| end | Null activator ile izinli end çağrısı; master false engeli |
| text | 0..8 kanal, negatif/üst-limit/overflow key, renk/timing/effect, all/single, echo flag, master false iken relay |
| team_master | TeamMatch, triggerstate, SET ile takım alma/temizleme, null Use ve AnyTeam/fire-once |
| team_set | USE_SET 0/-1 ile değer ve fire-once |
| player_team | Master hedef seçimi, kill/gib bayrakları, null ve non-player yolu |
| hurt | Null ret, damage/heal, caller/activator ve flag/master davranışı |
| zone | MaxClients bounded arama, NPC filtresi, duck/human trace, live/dead flag, inside/outside count/callback |
| world | Üç eksende ±65536 sınırı, 60000 koordinat, >2000 hız kabulü, NaN/sonsuz ret |

Snapshot testi on factory/vtable kaydı, sayaç branch'ı, game_text channel
talimatları ve master-false relay hedefini de kontrol eder. Equip fixture
karma case'li ayar adlarıyla genişletildi. Canlı orijinal karşılaştırma,
ARMv7/iOS çapraz derleme, re-entrant target silme ve tüm malformed HUD wire
girdileri bu kontrollerin kapsamı değildir.

Manuel öneri: sayaç threshold/reset, game_text-master/relay, zone içi/dışı
iki oyuncu ve team-master zinciri içeren küçük fixture map'i; save/load ve
disconnect sırasında tetikleme ile ayrıca denenmeli. Henüz çalıştırılmadı.

Bu dilim sonunda toplam 36 otomatik test başarılı; yeni map-rule runtime
fixture ASan ve UBSan ile çalıştırıldı. Envanterin binary'den tekrar
üretilmesi aynı snapshot'ı verdi. Android ARM64 server ve no-VGUI client
Waf derlemeleri başarılı; ARMv7/iOS veya canlı oyun testi yerine geçmez.

# 2026-11-30 — Zone callback yaşam süresi

İki ek ASan/UBSan runtime senaryosu gerçek EHANDLE ve zone yöntemlerini
kullanır. Mock edict depolaması C++ entity silindikten sonra da yaşar;
bu engine'deki edict/private-data ayrımını modeller, gerçek engine testi
değildir.

- zone_callbacks: iç içe Use, iç çağrıda değişen outtarget'ın dış çağrıyı
  etkilememesi, use/value ayrımı; activator serial değişimi, free,
  private-null, null activator ve callback'te gerçek heap deletion.
- zone_removed: zone serial/free/private-null olunca ilk callback sonrası
  çıkış; ilk count callback'inde FL_KILLME verilince ikinci count'un
  çalışmaması; heap zone delete sonrası kalan trace/count'a dokunulmaması.
- Referans kontrolü snapshot'taki target kopyaları ve activator'ın
  serial/free/private-data doğrulama talimatlarını da denetler.

Canlı öneri: zone intarget'ından relay ile activator veya zone'u killtarget
et; iki oyuncu, nested relay, save/load ve disconnect ile ayrıca dene.
Bu canlı map karşılaştırması henüz yapılmadı.

Sonuç: 38 otomatik test geçti; referans snapshot kaynak satırları yeniden
üretildi ve tekrar üretilebilirlik kontrolü başarılı. Android ARM64 server
ve no-VGUI client Waf derlemeleri başarılı. ARMv7/iOS ve gerçek listen/
dedicated map testleri henüz çalıştırılmadı.

# 2026-11-30 — Equipment callback sınırları ve default gate

Equipment fixture normal/save-field-copy senaryosuna ek olarak ayrı safety
süreci çalıştırır. Gerçek EHANDLE, RuleHandleEntity/Available, EquipPlayer,
Use, spawn helper ve gamerules PlayerSpawn gövdeleri ASan/UBSan altındadır.
GiveNamedItem, RemoveAllItems, GiveAmmo ve edict engine depolaması mock'tur;
bu fonksiyonların iç çağrıları veya tam oyuncu Spawn akışı test edilmez.

- Replace strip callback'inde equip veya player delete: sonrasında give yok.
- İlk give callback'inde equip delete/serial/free/private-null/FL_KILLME:
  kalan item ve Use-all'daki ikinci oyuncu dağıtımı yok.
- Strip/give callback'inde player için aynı beş invalidation türü:
  bir sonraki give çağrısı yok.
- Co-op/legacy spawn equip self-deletion: sonraki equip/fallback verilmez,
  geçerli player auto-switch tercihi eski değerine döner.
- Equip, default crowbar/pistol ve ammo sınırlarında heap player deletion:
  sonraki aşamaya veya preference yazımına geçilmez.
- Touch callback'inde flag 8 açılması/kapanması: default kararı güncel
  flag'i izler; diğer normal ekipman regresyonları korunur.
- Yeni statik test default context dispatch ile pinned image'dan okunan
  mp_nomedkit/weapon_medkit adlarını doğrular; backend işlev testi değildir.

Canlı map/save-load, re-entrant Give döngüsü, gerçek spawn-hook sırasında
silinme ve çok büyük count bütçesi ayrıca doğrulanmalıdır; çalıştırılmadı.

Son doğrulama: 39 otomatik test ve snapshot tekrar üretilebilirlik testi
başarılı. Equipment normal/safety fixture süreçleri ASan/UBSan ile çalıştı;
Android ARM64 server ve no-VGUI client Waf derlemeleri geçti. ARMv7/iOS
cross-build ve orijinal runtime karşılaştırması henüz yok.

# 2026-11-30 — GiveNamedItem factory/spawn/Touch sınırı

Yeni fixture üretim GiveNamedItem, EHANDLE ve UTIL_IsValidEntity gövdelerini
ASan/UBSan altında çalıştırır. Edict havuzu C++ nesnesinden uzun yaşar;
CREATE/DispatchSpawn/DispatchTouch/REMOVE_ENTITY mock'ları engine sınırıdır.
Her senaryo yeni süreçte çalışır:

- normal ve null/boş isim; allocation failure; başlangıçta geçersiz player;
- CREATE sırasında receiver silinmesi veya yeni item'ın free edilmesi;
- Spawn ret -1 için cleanup, pozitif dönüş için Touch'a devam;
- Spawn'da item silinmesi/recycled slot, private-null veya FL_KILLME;
- Spawn'da receiver heap deletion veya free/serial/private/flags/identity
  değişimi: Touch yok, aynı yeni item temizlenir;
- Touch içinde receiver/item heap deletion; dönüşte UAF yok;
- Spawn callback'inden nested Give: her item doğru edict ile bir kez Touch.

Statik test F042/F043 aralıklarında boş-liste default classname'leri,
doğrudan item flags/name ve orijinal factory/spawn/Touch çağrılarını denetler.
Bu default config parser'ını veya tam orijinal Give mekaniklerini test etmez.
Gerçek map, save/load, engine callback re-entrancy ve cihaz karşılaştırması
henüz çalıştırılmadı; ARMv7/iOS cross-build yok.

Son doğrulama: toplam 41 otomatik test (yeni Give testinin 15 alt senaryosu
dahil) başarılı. Referans snapshot yeniden üretilebilirliği ve diff
kontrolleri geçti. Android ARM64 server ve no-VGUI client Waf derlemeleri
başarılı; canlı harita/orijinal karşılaştırma yapılmadı.

# 2026-11-30 — Üst Spawn callback dönüşü

Mevcut lifecycle fixture'ı gerçek EHANDLE/UTIL_IsValidEntity ve engine'den
uzun ömürlü mock edict havuzuyla genişletildi. Normal spawn/death/respawn
senaryolarındaki kamera-call sayısı korunur. Sekiz ek PlayerSpawn callback
senaryosu heap deletion, serial/free/private/flags/identity invalidation,
same-slot yeni player ve geçerli FL_FROZEN player'ı kapsar. ASan/UBSan
altında geçersiz eski/recycled entity için SET_VIEW olmaması, geçerli player
için self-view yapılması denetlenir. Gerçek map/disconnect testi değildir.

Sonuç: 41 otomatik test geçti; sekiz yeni alt senaryo aynı lifecycle testi
içindedir. ASan/UBSan, snapshot tekrar üretilebilirliği ve diff kontrolleri
başarılı. Android ARM64 server ve no-VGUI client Waf build'leri geçti;
ARMv7/iOS veya canlı orijinal karşılaştırması yapılmadı.

# 2026-12-01 — Strip lifecycle ve entity altkümesi

Yeni fixture gerçek RemoveAllItems, CStripWeapons yöntemleri ve sınıf alanları,
EHANDLE, UTIL_IsValidEntity, ortak integer parser ve save macro'sunu çalıştırır.
Weapon/tank/satchel/HUD backend'leri mock'tur. C++ entity silinse de edict
havuzu yaşar; bu gerçek engine veya map testi yerine geçmez.

| Dar kontrol | Senaryo |
| --- | --- |
| 1 Suit korunması | Normal slot sırası; suit ve flashlight kalır |
| 2 Suit kaldırılması | Weapon/suit/flashlight/ammo/model/train ve HUD temizliği |
| 3 Entry guard | Free/private-null/FL_KILLME player'da işlem yok |
| 4 Autoaim sınırı | Reset sırasında player deletion sonrası Holster yok |
| 5 Holster sınırı | Holster sırasında player deletion sonrası erişim yok |
| 6 Tank sınırı | Use sırasında player deletion sonrası Drop yok |
| 7 Drop sınırı | Drop sırasında player deletion sonrası devam yok |
| 8 Satchel sınırı | DeactivateSatchels deletion sonrası HUD erişimi yok |
| 9 HUD sınırı | UpdateClientData deletion sonrası clear paketi yok |
| 10 Active handle | Autoaim sırasında unlink+delete edilen active Holster edilmez |
| 11 Current item | Drop'ta item gerçekten delete edilse de güvenli next ile devam |
| 12 Pending item | Pending node silinirse stale link takip edilmez, diğer slot devam |
| 13 Recycled slot | Eski pending edict'teki yeni nesne Drop edilmez |
| 14 Nested strip | İç çağrı ve local iterator; üç mevcut item birer kez Drop |
| 15 Cycle bütçesi | Self-cycle maxEntities sonunda developer uyarısıyla durur |

Dokuz ek entity senaryosu: single/all/except hedef seçimi, non-deathmatch
fallback ve NPC reddi, removeSuit flag, key overflow/case kontrolü, all-mode
callback'inde key değişse de dalın korunması, entity self-deletion,
unsupported selective boundary ve Save/Restore field-copy/hata dönüşleri.
Save fixture gerçek byte/token/string-table roundtrip'i değildir.

Statik test pinned factory/vtable/key string'leri, selector branch'ları,
full-strip call/flag ve pistol Drop delay 0.1 kanıtını denetler. Geçerli
node'un linkinden başlayıp callback'in unlink etmeden sildiği node ardındaki
aynı-slot kuyruğu kurtarmak, baştan dangling pointer, yeni pickup atomikliği,
gerçek harita/reconnect/save/load ve original-runtime testi kapsam dışıdır.

Son doğrulama: 66 otomatik test başarılı; yeni 24 runtime senaryosu ve bir
statik reference testi bu toplama dahil. ASan/UBSan ve pinned snapshot tekrar
üretilebilirliği geçti. Android ARM64 server/no-VGUI client Waf build'leri ve
diff kontrolleri başarılı; ARMv7/iOS ve canlı orijinal karşılaştırması yok.

## 2026-12-01 — Selective strip ve RemovePlayerItem genişletmesi

Yeni testler önceki full-strip fixture'ını gerçek ParseWeaponStripTokens,
FindWeaponStripItem, RemoveWeaponStripItem, RemovePlayerItem ve DestroyItem
gövdeleriyle genişletir. Engine/weapon hook'ları mock olmaya devam eder.

- Include ve exclude doğru listeleri kaldırır; exact case/boşluk korunur,
  wildcard yoktur. Delimiter tekrarları, 128-byte adın 127'ye kırpılması ve
  257 token'ın 256 sınırında kalması doğrulanır.
- Duplicate classname/ID'de ilk kaldırma sahiplik bitini korur, son kaldırma
  temizler; aynı çağrıda yinelenen token iki ayrı item'ı kaldırabilir.
- Include non-active ve exclude active-whitelist yolları mevcut active'ı,
  modelini ve HUD clear durumunu bozmaz. Geçersiz mode hiçbir şey yapmaz;
  yalnız delimiter içeren nonempty list exclude'da tüm silahları kaldırır,
  ammo/train/suit/flashlight kalır.
- Holster başka active seçerse korunur. Holster'da strip entity deletion,
  autoaim'de player deletion, Kill hook'unda player deletion, slot getter'da
  item deletion ve DestroyItem'ın autoaim callback'inde self-deletion ASan/
  UBSan altında doğrulanır. Negative/out-of-range slot, foreign/null item ve
  cycle sınırsız erişime yol açmaz. Başta dangling pointer testi değildir.
- Negatif, 32 ve 63 ID'lerde undefined shift oluşmaz. Bu yalnız legacy bit
  temizleme güvenliği testidir, tam geniş-ID sahiplik desteği değildir.
- İkinci statik test binary selective token/copy/classname/lookup çağrılarını
  ve RemovePlayerItem autoaim/Holster/slot çağrılarını denetler.

Toplam **83 test geçti**; strip dosyasında 40 runtime + iki statik test.
Snapshot yeniden üretilebilir ve root/HLSDK diff kontrolleri temiz.
Android ARM64 server/no-VGUI client Waf build'leri geçti; ARMv7/iOS ve gerçek
oyun karşılaştırması yok. Sıradaki canlı senaryo: selective strip → hızlı
pickup → weaponbox drop/reacquire → ölüm/respawn → changelevel; suit/ammo ve
active korunması iki oyuncuyla izlenmeli. Geniş harita ve callback transaction
eşitliği yalnız bu fixture sonucuyla tamamlandı sayılmaz.

## 2026-12-01 — Default fallback / config kanıtı

Equipment fixture'ına ayrı `defaults` süreci eklendi: co-op ve non-coop
iki item sırasını ve suit/auto-switch korunmasını doğrular; yalnız non-coop
ek 68 adet 9mm alır. Co-op Give callback deletion kontrolleri korunur; ammo
callback deletion senaryosu ilgili non-coop dalında çalışır. Gerçek weapon
pickup mühimmatı bu mock testte ölçülmez.

Yeni statik test map/default/skill yollarını, context tutma çağrısını,
512-byte reader tamponunu, quote/64-byte alan parser talimatlarını, 49/48
isim tablolarını ve default-settings → map-context sırasını doğrular.
Dosya parser'ı yerelde uygulanmadığı için bu bir yerel CFG runtime testi
olarak raporlanmaz.

Toplam **84 test**, snapshot tekrar üretilebilirliği, root/HLSDK diff kontrolleri
ve Android ARM64 server/no-VGUI client Waf build'leri başarılı. ARMv7/iOS ve
canlı orijinal/map karşılaştırması yapılmadı. Uygulanan altküme smoke teste
hazırdır; tüm sunucu mekaniklerinin tamamlandığı anlamına gelmez.

## 2026-12-01 — Map-config player-loadout runtime altkümesi

Equipment fixture bu kez gerçek CSvenMapConfig header/kaynak gövdelerini de
derler; file/engine/weapon backend'leri mock'tur. `normal`, `safety`, `defaults`
yanında ayrı `config` süreci çalışır. Kapsananlar:

- Fixture CFG'den health/max-health/armor, weapon alias ve ammo repeat,
  longjump/nosuit; generic prefix, duplicate record ve dual-uzi iki Give çağrısı.
  Bunlar olmayan weapon sınıfının gerçek davranışını test etmez.
- Boş/missing context'te fallback; yalnız server/skill satırlı dolu context'te
  fallback olmaması; GPE allow-default/suppress ve non-coop izolasyonu.
- Quote/space/tab/CRLF/comment, altı alan, 63/64-byte sınırı, fazla alan,
  malformed quote, kontrol byte, uzun satır kuyruğu, NUL, dosya/kayıt bütçesi,
  path traversal ve önceki map listesinin temizlenmesi.
- INT_MAX ammo repeat capacity sonunda durur; malformed count/unregistered
  ammo güvenli ele alınır. Ammo backend mock olduğundan tüm engine pickup
  mesajları bu fixture'da byte düzeyinde yeniden ölçülmez.
- Give sırasında config reload, config sahibinin silinmesi, player deletion
  ve ammo callback deletion. Immutable snapshot stale record pointer'ı önler.
  Precache aynı classname'i tekilleştirir. Clear eski listeyi bırakır.
- Ayrı gerçek weapon-precache gövdesi fixture'ı null/empty ad, geçerli metadata,
  negatif/0/MAX_WEAPONS/INT_MAX ID, Precache ve GetItemInfo'da self-deletion
  senaryolarını ASan/UBSan ile denetler. Engine edict backend'i mock'tur.

Statik kontroller 11 ammo tuple'ını pinned binary call aralıkları ve yerel
tabloyla karşılaştırır; GPE gate, world precache sırası, deactivate temizliği
ve CMake kaynak girişi de denetlenir. Waf yeni cpp'yi mevcut source glob'uyla
alır. **87 test**, snapshot tekrar üretilebilirliği ve diff kontrolleri geçti.
Android ARM64 server/no-VGUI client Waf derlemeleri başarılı. CMake ortam
engeli sürüyor; ARMv7/iOS veya canlı orijinal oyun testi yapılmadı.

### Önerilen canlı smoke

1. Küçük bir yerel test map'inin mevcut `maps/<testmap>.cfg` dosyasını yedekle;
   `scripts/tests/fixtures/sven-mapconfig.cfg` içeriğini o ada koy ve co-op aç.
2. Can 200, max-health 250, armor 50 ve longjump'ı kontrol et. Handgun/MP5
   seçilebilmeli; ayrıca crowbar fallback'i verilmemeli. Ek ammo_9mm iki adet
   17'lik, ARgrenades üç adet 2'lik grant üretir. Weapon pickup'ın kendi
   clip/default ammo'su bunlardan ayrıdır; toplamı yalnız mock sayısıyla kıyaslama.
3. Öl/respawn ol; aynı değerlerin tekrar uygulandığını kontrol et. GPE entity
   default'u bastırıyorsa config'in uygulanmaması, flag 8 varsa uygulanması
   beklenir. Başka haritaya geçince önceki config item'ları taşınmamalı.
4. Dosyayı kaldırıp yeniden map aç: iki item fallback'ini kontrol et. Testten
   sonra eski CFG'yi geri yükle. Bu adımlar henüz cihazda çalıştırılmış değildir.

Server/skill/default-map-settings yürütme, extended armor, ammo_9mmAR 30/50
tercihi, suit HUD yan etkileri, medkit, reload/save komutları ve henüz olmayan
native weapon sınıfları bu dilimle tamamlandı sayılmaz.

## F056–F058: server/skill ayarları ve on ikinci ammo komutu

89 otomatik test başarılı; yeni equipment settings süreci gerçek uygulama
gövdelerini ASan/UBSan ile, kayıtlı cvar ve dosya mock backend'i üzerinde sınar:

- default → map → global skill → map skill önceliği; default player verisinin
  map loadout'una sızmaması; eksik ve boş dosyaların ayrı davranışı.
- Gravity 1/32767 sınırları, kayıtlı cvar şartı, integer taşması/sonek reddi;
  whitelist dışı exec/renderer girdisinin yeni loader'da yürütülmemesi.
- Skill=2, base/explicit adlar, 1/3 kardeşlerin korunması ve map float override;
  NaN/Inf/taşma/underflow/sayıya eklenen komut reddi ve güvenli dosya yolları.
- ammo_9mmAR iki tekrar için modern 60, mevcut classic cvar 1 iken 100 grant;
  ammo kapasitesi ve FREE_FILE dengesi. Tam classic controller sınanmadı.

Pinned binary snapshot tekrar üretilebilirliği ve Android ARM64 server/no-VGUI
client Waf derlemeleri geçti. Gerçek motor cvar clamp/read-only davranışı mock
tarafından doğrulanmaz. ARMv7/iOS veya orijinal oyunda canlı karşılaştırma yok.
Önerilen ek smoke: test map ayarına gravity/respawndelay ekle, skillcfgfile ve
maps/<map>_skl.cfg ile NPC skill değerini ayrı ayrı değiştir; map değişince
default/map önceliğini doğrula. Önce dosyaları yedekle; bu test yapılmış sayılmaz.
## F059–F061: armor kapasitesi, pickup ve charger

Yeni test_sven_server_armor.py gerçek server getter/MyTouch/Use gövdelerini
ASan/UBSan ile mock engine'de çalıştırır: normal 100, extended 250, signed
SHORT üst sınırı 32767, ölü/suitsiz pickup reddi, dolu/overfilled armor,
geçersiz kapasite (NaN/Inf dahil), NPC/null charger activator, fractional son
dolum, aynı zamanda tekrarlı Use, juice bitişi ve chargerfix açık/kapalı.

Equipment fixture startarmor/maxarmor sırasını iki yönde, tavandan fazla
mevcut armor'un korunmasını, küçük maxarmor'u, geçersiz sayı/komut soneki ve
destek dışı büyük değerin reddini sınar. Spawn fixture eski 250 tavanının
yeni yaşamda 100'e döndüğünü kontrol eder. Snapshot orijinal battery virtual,
armor helper ve charger kapasite karşılaştırmalarını içerir.

Canlı smoke (henüz yapılmadı): küçük co-op map CFG'sine startarmor 150,
maxarmor 250 yaz; batarya ve func_recharge ile 250'ye kadar doldur, daha fazla
doldurulmadığını ve HUD/scoreboard'da doğru armor'u doğrula. Öl/respawn ve
başka map'e geçişte tavan reset'ini dene. CFG sırasını ters çevirdiğinde
startarmor>100'ün tavanı yükseltmesi referansın beklenen sıra davranışıdır.
Test öncesi CFG'leri yedekle. Bütün native pickup flag/charger varyantları
ve ARMv7/iOS davranışı bu host fixture ile doğrulanmış sayılmaz.

Son doğrulama: **91 otomatik test başarılı** (tam sven_server test keşfi,
46.100 saniye). Snapshot yeniden üretilebilirliği ve root/HLSDK diff kontrolleri
geçti. Android ARM64 server ve no-VGUI client Waf derlemeleri başarılı;
yalnız önceden mevcut genel derleyici uyarıları görüldü. CMake ortam engeli,
ARMv7/iOS derlemeleri ve cihazdaki canlı karşılaştırma bu kayıtta çözülmüş sayılmaz.
## F062–F063: co-op skill backend ve medkit araştırma sınırı

test_sven_server_skill.py gerçek skill.h veri yapısını, GetSkillCvar ve
base/multiplayer RefreshSkillData gövdelerini ASan/UBSan altında çalıştırır.
60'tan fazla skill alanı co-op'ta yapılandırılmış değerini korumalı; non-coop
override sabitleri aynı kalmalı; yeniden refresh farklı cvar'ı okumalıdır.
Difficulty 0/4 için 1/3 seçimi sınanır. Dosya/cvar motor backend'i ve gerçek
NPC/weapon simülasyonu bu fixture'da yoktur; dosya parser'ı ayrı testtedir.

Medkit testi yalnız pinned factory/vtable ve ItemInfo/ammo metadata kanıtını
korur; heal/revive runtime testi değildir. Canlı ek smoke: co-op map skill
dosyasında sk_suitcharger 175 ayarla ve charger'ın juice miktarının HL
deathmatch sabiti30'a düşmediğini doğrula. Bu senaryo henüz cihazda yapılmadı.

Son doğrulama: **94 otomatik test başarılı** (46.771 saniye), snapshot yeniden
üretilebilirliği ve iki deponun diff kontrolleri geçti. Android ARM64 server
Waf derlemesi başarılı; no-VGUI client hedefi de güncel ve başarılı. ARMv7/iOS
ve orijinal binary üzerinde canlı karşılaştırma yapılmadı.
## F064–F069: vital pickup ve callback matrisi

Armor fixture gerçek GiveArmor/TakeHealthWithLimit ve health/battery MyTouch
gövdelerini; pickup fixture gerçek items.h, EHANDLE/UTIL_IsValidEntity,
ItemTouch/Respawn/Materialize/Restore/KeyValue/PickupModel gövdelerini ASan/UBSan
ile çalıştırır. Yeni helper'lar genel negative-grant veya revive testleri değildir.

20 davranış/sınır kontrol başlığı:
1. Normal batarya miktarı ve normal kapasite.
2. Normal sağlık miktarı ve normal max-health.
3. Haritanın özel sağlık miktarı.
4. Haritanın özel armor miktarı.
5. Geçici healthcap ile over-heal.
6. Geçici armor cap ile over-armor.
7. Geçici grant'in normal tavan alanını değiştirmemesi.
8. Cap üzerinde mevcut değerin küçültülmemesi.
9. Negatif cap ve armor SHORT destek sınırı.
10. Sıfır grant'in native normal başarı davranışı.
11. NaN/Inf/negatif amount ve bozuk health guard'ları.
12. Suit/dead/health0 ve health-godmode ayrımı; revive yapılmaması.
13. Malformed/taşan integer ve null KeyValue girdi reddi.
14. Healthcap save/restore ve base hata propagasyonu.
15. Özel modelin modern/classic fallback'i geçersiz kılması.
16. Modern/classic/default model seçimi.
17. Null/NPC touch ve başarısız grant'in tekrar denenmesi.
18. On callback noktasında yeniden girişin ikinci grant üretmemesi.
19. Aynı noktalarda item/player silinmesi, free/serial/private/kill invalidation.
20. Respawn gizlilik aralığı, Materialize sonrası yeniden alma ve Restore reset'i.

Pickup fixture 3 normal senaryo + 10 reentry + 100 lifetime süreç varyantı
çalıştırır; bunlar 113 ayrı port özelliği veya canlı oyun testi değildir.
Motor/rules/dosya backend'leri mock olduğundan gerçek entity/link/save dosyası
roundtrip'i, ARMv7/iOS ve orijinal binary üzerinde oyun karşılaştırması açık.

Önerilen canlı smoke: item_healthkit/item_battery entity'lerine health=75 ve
healthcap=200 ver; sağlık/zırh geçici olarak 200'e çıkmalı, normal tavanlar
değişmemeli. Target zinciri aynı item'i tekrar tetiklese ikinci grant olmamalı.
Respawn item'i görünmeden tekrar alınmamalı; Materialize sonrası alınabilmeli.
Özel model seçimi, save/load ve ölüm/respawn birlikte denenmeli. Henüz yapılmadı.

Son doğrulama: **96 otomatik test başarılı** (53.140 saniye). Snapshot
yeniden üretilebilirliği dahil tam keşif geçti; iki deponun diff kontrolleri
temiz. Android ARM64 server ve no-VGUI client Waf derlemeleri başarılı.
Fixture save backend'i mock'tur; gerçek save dosyası roundtrip'i, ARMv7/iOS
derlemesi ve orijinal binary üzerinde canlı karşılaştırma yapılmadı.

## Medkit primary/ammo/regen fixture (F070–F073)

`test_sven_server_medkit.py` gerçek sven_medkit.cpp kodunu mock engine/player
ile UBSan altında derler. Registry,50 başlangıç ammo/100 cap, SHORT pickup,
deploy5, holster0.5,32-unit hull fallback, normal player/NPC heal, fractional
ammo truncation, quarter self-heal, points switch, enemy/dead reddi, boş ammo,
NaN/Inf skill, taşan reserve/index, aktif/holstered regen, uzun süre sonrası
tek grant, kapasite, ölüm ve owner kaybı kapsanır. Secondary'nin ammo tüketip
sahte revive yapmadığı ve developer diagnostic ürettiği kontrol edilir.
Wire fixture artık11 gerçek pickup göndericisini çalıştırır. Binary snapshot
primary/secondary/regen/deploy/holster aralıkları ve cvar/float sabitlerini içerir.

Canlı test **yapılmadı**: kontrollü mapte `sk_plr_HpMedic 20` ardından
`give weapon_medkit`; yaralı dost oyuncu/NPC'ye32 birimden heal, health ammo
HUD ve regen; uzak/enemy/full/dead hedef reddi; ammo_medkit10 grant; drop,
yeniden alma, death/respawn, save/load, changelevel. cl_lw0/1 sunucu animasyonu
denenmeli; medkit client prediction/revive henüz desteklenmiyor. Native
skill default0 olduğundan uygun skill.cfg veya açık cvar olmadan heal olmaz.

Bu dilimin son doğrulaması: **98 otomatik test geçti** (40.150 saniye),
snapshot tekrar üretilebilirliği dahil. Android ARM64 server/no-VGUI client
derlemeleri başarılı; server DSO weapon_medkit ve ammo_medkit export'larını
içeriyor. Her iki Git ağacında diff kontrolü temiz. Bunlar canlı oynanış,
tam medkit, ARMv7/iOS veya native prediction uyumluluğu kanıtı değildir.

## Medkit oyuncu revive altkümesi (F074–F077)

Medkit fixture artık gerçek secondary/locator kodunu da derler:2 saniye sınırı,
50 tüketim,5 points gate, target revalidation, release/holster cancel, eksik
ammo, uzak hedef ve görüş engeli. Owner clock'unu nonzero world time'da
countdown olarak doğrular. Regen ölümde duraklar; owner kaybında kapanır.

`test_sven_server_revive.py` gerçek sven_revive.cpp'yi UBSan ile çalıştırır:
0.5 saniye gecikme, half-health/cap, score/death/armor/mevcut item koruma,
FOV/train/HUD/control reset, standing/duck, iki hull kapalıyken4 saniye timeout,
değişmeyen zamanda200 çağrıda yeniden trace yapılmaması,10Hz sınırı,
gib/nodraw/observer/disconnect/intermission/NaN reddi, serial invalidation ve
size/origin/view callback'inde yeniden ölüm sonrası eski Deploy'ın çağrılmaması.
Gerçek save alanı kayıtları ve Spawn/Killed pending reset'i kaynakta denetlenir;
save backend'i mock'tur, gerçek save roundtrip'i yapılmadı.

Equipment fixture native mp_nomedkit default gate'ini ayrı süreçte sınar:
default co-op medkit verir, cvar1 bastırır, default'u kapatan equip ve non-coop
aynı grant'i almaz. Önceden çalışan equipment/config/lifetime senaryoları korunur.

Canlı test **henüz yapılmadı**: iki oyuncuyla local co-op, normal/gib ölüm,
charge sırasında release/switch/strip/disconnect, target respawn/yer değiştirme,
dar tavan/kapalı alan, aynı corpse'a iki medic, save/load ve changelevel.
Native PackDeadPlayerItems/corpse/drop karşılaştırması ayrıca gereklidir;
bu dilim eski ölüm kodunun sildiği silahları geri getirmez. NPC revive ve
medkit client prediction açık olduğundan tam medkit uyumluluğu denmez.

Son doğrulama: **100 otomatik test başarılı**,44.102 saniye; snapshot
yeniden üretimi dahil. Android ARM64 server/no-VGUI client derlemeleri ve
iki Git ağacında diff kontrolü geçti. Canlı oyun, gerçek save dosyası
roundtrip'i, ARMv7/iOS derleme veya cihaz karşılaştırması yapılmadı.
# F078–F079 — Death inventory ve NPC revival kontrolü

F082: test_sven_server_weapondata.py gerçek GetWeaponData/UTIL_IsValidEntity
ve gerçek EHANDLE gövdelerini ASan+UBSan ile CLIENT_WEAPONS0/1 için derler.
88-byte layout, ID2/45/63 sınırları, zoom/reload/user/throw alanları, timer
NaN/Inf/floor, null/free/non-player girdileri, başarısız/çelişkili metadata,
owner mismatch, alias weapon pointer, cycle/duplicate ID kontrol edilir.
GetWeaponPtr/UseDecrement/GetItemInfo/zoom callback'lerinde owner/current/next
silinmesi ve serial değişimi; önce paketlenen silahın silinmesi/unlink edilmesi;
geç eklenen link sonrası bir sonraki snapshot'ta yeniden alma da denenir.
Fixtures yeni silah sınıfı veya gerçek cihaz yüksek-ping prediction testi değildir.

F080–F081 ek kontrolleri: gerçek CBaseMonster::KeyValue ve UTIL_ParseInteger
gövdeleriyle0/nonzero/negatif/taşan/bozuk değer, reset'te map gate korunması
ve NPC/player eligibility reddi denenir. Medkit fixture gerçek
MedicForgetProvocation gövdesini kullanır: provoked full/over-health,
zero-reserve zero-heal, hostile normal ret, suspicious-only ret, kısmi heal,
yalnız ilgili memory bitlerini ve dört enemy handle'ını temizleme. Native
save descriptor offset/count ve primary AND -6 talimatı snapshot'tan denetlenir.
Poison counter temizliği beklenmez. Gerçek barney/scientist friendly-fire →
medkit → barışma ve map no-revive0/1 canlı karşılaştırması hâlâ gereklidir.

F079 ek kontrolü: test_sven_server_monster_revive.py gerçek NPC lifecycle
gövdelerini UBSan ile çalıştırır. Parked corpse, BecomeDead max-health sayacı,
half-health/AI Spawn, render reset, iki ölüm döngüsü,0.5 saniye gecikme,
engel bbox restore/timeout/eski Think,14 eligibility reddi, clock NaN/rollback,
callback deletion/serial reuse/re-kill ve dışarıdan Think değiştirme denenir.
Medkit fixture'ı NPC hedefe charge→50 ammo fakat player puanı vermeme yolunu
da çalıştırır. Bunlar gerçek map/NPC sınıfı oynanış testi değildir.
Canlı sıradaki test: scientist/barney gibi kalıcı ally corpse üzerinde
cl_lw0/1 medkit secondary, blocked revival, yeniden death/revive, save/load,
follow/squad ve dropped item davranışları. Maker/fade/cinematic reddi beklenir.

`test_sven_server_death_inventory.py` gerçek transfer/PackWeapon/HasWeapon/
GiveAmmo/PackAmmoCount gövdelerini C++ fixture ile çalıştırır (UBSan açık).
Aktif/tümü/hiç, NaN/Inf/negatif cvar, flags128 aktif medkit retention,
ortak primary-secondary reserve, allocation/spawn/owner/box invalidation,
aynı ölümde reentry, inventory/box döngüsü, slot sınırı ve ID45 maskesi
kontrol edilir. Spawn/death fixture gerçek Spawn gövdesindeki yalnız gerçek
ölümden spawn'da retained inventory cleanup'ını da doğrular.

Canlı kontrol henüz yapılmadı: iki oyuncuyla medkit revive, drop modları0/1/2,
ölüm→kutu→pickup, revive öncesi kutuyu başka oyuncunun alması, gib/observer,
yeniden ölüm/respawn, save/load ve map değişimi birlikte denenmelidir.
Yerel aktif drop kutu sunumu native world-drop modeliyle aynı ilan edilmez.

## F083 — Revolver kontrol/reload

`test_sven_server_python.py` generator'ın Linux/Windows method/literal
kanıtını sınar. Gerçek Spawn/Deploy/Holster/SecondaryAttack/Reload/WeaponIdle
ve gerçek ortak DefaultReload gövdeleri ASan/UBSan fixture'ında çalışır;
CLIENT_DLL0/1 × CLIENT_WEAPONS0/1 dört derleme kapsanır. FOV0/40/75/80/100,
scope'suz secondary0.6, normal body0, holster anim göndermeme, pending
reload/sound iptali,2.5 timer, başarısız/full/no-reserve reload, idle body0
ve korunmuş client legacy/Sven davranışı kontrol edilir. Ses çalma ve
primary hasar eşitliği bu fixture'ın iddiası değildir.

Canlı kontrol: yerel co-op'da357 al, default_fov80/100 ve haritanın verdiği
FOV ile attack2/reload/switch yap. Scope oluşmamalı; reload2.5 saniyede
tamamlanmalı, erken switch reload'ı iptal etmeli. cl_lw0/1, reload spam,
ölüm/respawn, save/load ve native karşılaştırma cihazda ayrıca gereklidir.

## F084 — Revolver primary ve trace callback ömrü

`test_primary_attack_and_real_handle_lifetimes`, gerçek PrimaryAttack,
gerçek EHANDLE metotları ve UTIL_IsValidEntity ile ASan/UBSan altında dört
CLIENT_DLL/CLIENT_WEAPONS kombinasyonunu çalıştırır. Yürüyüş/duruş/duck/
dikey hareket, clip/reserve değişimi, mesafe/bullet/seed parametreleri,
event-before-damage, empty bit, zero float event alanları, host flags,
kuru atış/sualtı ve iki timer modeli kontrol edilir. Clientin eski event
sırası, saçılması ve empty/reload davranışının değişmediği de sınanır.

Hasar callback'inde gerçek heap oyuncu/silah silinmesi, strip/unlink,
oyuncu/silah edict serial değişimi ve FL_KILLME senaryolarında geçersiz
nesneye devam edilmemesi test edilir. Engine trace ve damage pipeline bu
fixture'da mock'tur; native hasar/decal eşitliği veya gerçek oyun testi
olarak raporlanmaz.

Canlı kontrol: yerel357 ile boş/sualtı kuru ateş, yerde/hareketli/duck
atış, son mermi ve reserve bitişi, damage ile tetiklenen strip/death,
cl_lw0/1 ve native sunucuyla hit dağılımı karşılaştırılmalıdır.

## F085 — Revolver idle differential testi

`test_sven_server_python.py` gerçek WeaponIdle'ı dört CLIENT_DLL/
CLIENT_WEAPONS konfigürasyonunda ASan/UBSan ile çalıştırır:11 random
örneği, eşik sınırları, anim ID, timer, body ve deadline öncesi random/
animasyon üretmeme. Clientin önceki davranışı ayrıca korunur.

`test_sven_python_idle_reference.py` opsiyonel Unicorn + pinned server.dll
ile gerçek x86 idle kodunu emüle eder; clock/random/autoaim/animasyon engine
sınırları stub'dır. İki world time × iki timer modeli ×11 float örneği=44
karşılaştırma; anim ID ve timer0.00025 saniye toleransla karşılaştırılır.
Native/local skiplocal farkı ayrı kontrol edilir. Referans dosyaları
salt okunur; stub'lar yalnız emülatörün bellek kopyasına yazılır.

Bu fixture canlı animasyon/model/ses karşılaştırması değildir. Mapta
revolver ile durup idle/fidget, reload→idle, holster/deploy ve cl_lw0/1
gözlenmeli; native PC client bağlantısı veya tam server portu bu testten
sonuçlandırılmamalıdır.

## F086 — Eagle altyapısı ve snapshot callback regresyonu

`test_sven_server_eagle.py`: gerçek spot Create/Precache/Spawn/Suspend/
Revive gövdeleri ASan/UBSan fixture'ında çalışır. Scale/render alanları,
ayrı entity adı/model, gizlerken diğer effect bitlerini koruma, yeniden
Suspend, callback temizliği, allocation başarısızlığı ve bozuk/taşan
süre girdileri test edilir. Engine model/origin çağrıları stub'dır;
gerçek mapta lazer çizilmesi veya silahın hedef takibi test edilmiş değil.

`test_sven_server_weapondata.py`: gerçek temel writer gövdesi ve gerçek
GetWeaponData, CLIENT_WEAPONS0/1 ile çalışır. Varsayılan byte alanları,
özel writer'ın iuser/fuser aktarımı, callback'in owner/silahı silmesi,
strip, ID/serial değişimi, KILLME ve sonlu olmayan timer'lar kontrol edilir.
Fixture temel writer metodunun yalnız adını değiştirerek mock virtual
sınırından çağırır; üretim algoritması değiştirilmez.

`test_sven_eagle_reference.py`: pinned orijinallerin gerçek writer'ları
Unicorn içinde salt okunur dosyalardan yüklenir; Windows/Linux × üç
ammo index × iki kurulum bayrağı =12 kontrollü senaryo. Sonuçta yalnız
iuser1/2/3 değişmeli, ortak alanlar ve kayıt kuyruğu korunmalıdır. Bu test
henüz yazılmamış yerel Eagle writer'ıyla oynanış eşitliği kanıtlamaz.

Bekleyen canlı senaryolar: gerçek Eagle'ın verilmesi/ateş/reload/holster,
laser mode, ölüm/strip/disconnect ve save/load (weapon sınıfı tamamlanınca).
Orijinal uzak Sven bağlantısı, ARMv7 ve iOS cihaz testi yapılmadı.

## F087 — Gerçek Eagle silah metotları

`test_sven_server_eagle_weapon.py` gerçek sınıfı, gerçek EHANDLE gövdelerini,
gerçek DefaultReload'u ve16 silah metodunu ASan/UBSan fixture'ında çalıştırır.
CLIENT_WEAPONS0/1 kontrol edilir. Engine helpers, model/animasyon gönderimi,
spot oluşturma/Suspend ve player/bullet/trace sınırları mock'tur.

Kontroller: metadata/default ammo, ilk pickup sırasında pev->owner henüz
atanmamışken deploy, laser/no-laser body, hareket/duck × fast/accurate
8 koni seçimi, cooldown ve autoaim, event-before-bullet/empty/noShell,
sonlu olmayan/taşan damage override, sualtı/boş ateş, secondary21/22,
1.5 reload/1.6 lazer gizleme, reload spamı, boş clip anim7/dolu clip anim8,
holster/spot temizliği, beş idle dalı/deadline öncesi tekrar etmeme.
Hasar callback'inde gerçek heap owner/weapon silinmesi, strip, serial ve
sahiplik değişimi; trace sırasında owner silinmesi; spot serial yenilenmesi
ve geçersiz private/owner da test edilir.

Gerçek combat.cpp Eagle case'i ayrı fixture'da fractional skill hasarıyla
çalıştırılır; yalnız mock FireBullets sonucu üzerinden doğrulanmaz.
Yeni bullet enum'u sona eklendiği için eski enum numaraları korunur.

Opsiyonel Unicorn: F086 referans testine eklenen compare_eagle_idle,
gerçek Windows Idle gövdesini clock/random/autoaim/spot-update/animasyon
stub'larıyla çalıştırır. İki world time ×14 eşik/sınır örneği=28 karşılaştırma;
animasyon ID ve timer0.00025 saniye toleransla yerel gerçek metotla eşleşir.
Referans binary dosyasına yazılmaz. Bu, fiziksel cihaz/native oynanış testi
veya local prediction eşitliği değildir.

Canlı kontrol bekliyor: `give weapon_eagle`, cl_lw0/1'de tek atış/tek ses,
laser mode/duvar/NPC hedef takibi, reload kesme/holster/ölüm/strip/disconnect,
map change ve save-load. Save alanları eklendi, gerçek save roundtrip
yapılmadı. Player reload pozu ve script callback'leri henüz uygulanmadı.

## F088 — Oyuncu reload animasyonu

`test_sven_player_reload_animation.py` gerçek player.h PLAYER_ANIM enum'unu,
activity.h enum'unu ve gerçek CBasePlayer::SetAnimation gövdesini derler.
ASan/UBSan: standing/duck × hız0/10/250, reload başlangıcı/frame/reset,
bitmemiş reload'un walk tarafından kesilmemesi, bitince aim'e dönüş,
gait güncellemesinin devam etmesi; eski shoot→walk retention regresyonu.
Ek sınırlar: SWIM/HOP/LEAP/DIESIMPLE/HOVER, silahsız/ölü/frozen oyuncu,
olmayan reload sequence'i ve terminatörsüz32-byte anim extension.
Model lookup/sequence reset fixture mock'larıdır; engine/model testi değil.

Opsiyonel pinned server.dll + Unicorn testi gerçek101fe470 gövdesini
çalıştırır. Native EHANDLE aktif silah denetimi ve activity seçimleri
çalışır; model lookup, bounded string yardımcıları, ResetSequenceInfo,
IsAlive ve security cookie sınırları stub'dır. Standing/duck × iki
extension=4 senaryo, reload + bitmemiş walk=8 çağrı. Prefix/sequence,
frame0/EF_NOINTERP ve bitmemiş pozun korunması bağımsız doğrulanır.
Native alt-gövde gait'i bu fixture'ın karşılaştırma hedefi değildir.

Mevcut gerçek Eagle fixture'ı reload pozu çağrısının yalnız bir kez
üretilmesini ve holster'da tamamlanmış işaretlenmesini de kontrol eder.
Client kaynak davranışı değiştirilmedi; player enum'una yeni değer
eklenmesi nedeniyle server yanında no-VGUI client derlemesi de yapılır.
Canlı iki oyunculu model/reload/koşma/crouch/holster testi, ARMv7/iOS
cihaz ve save-load testi henüz yapılmadı.

## F089–F091 — Revolver model/reload regresyonu

`python -m unittest discover -s scripts/tests -p 'test_sven_server_python.py' -q`
gerçek DefaultReload ve revolver metotlarını dört CLIENT_DLL/CLIENT_WEAPONS
kombinasyonunda ASan/UBSan ile çalıştırır. Native-compatible server branch
classic0/1/2 ve eksik cvar, dünya/v/p yolları, precache listesi, başarılı
reload/ses/poz, R spamı, bozuk ammo index/clip ve null owner'ı kapsar.
Holster yalnız kendisine ait aktif reload pozunu tamamlanmış işaretler.
Client branch mevcut FOV/reload/ses davranışını korur.

`python -m unittest discover -s scripts/tests -p 'test_sven_python*reference.py' -q`
önceki44 idle karşılaştırmasına ek olarak Windows/Linux gerçek Reload
gövdesini12 çağrıda çalıştırır. DefaultReload ve engine/post-reload helper
sınırları stub'dır. Başarısız reload'da event/poz helper'ı çağrılmaması,
başarılı reload'da argümanlar ve çağrı sırası kontrol edilir. Native flag1
ve yerel flag0 farkı bilinçlidir; native prediction henüz portlanmadı.
Gerçek EV_ClCheck okuyucusu normal/classic reload sample'ını shell
çıkarmadan çözer. Bu test yeni client davranışı eklemez.

Canlı kontrol: yerel listen/dedicated, cl_lw0/1, iki oyuncu; reload başlat,
R spamı/koşma/crouch/holster/ölüm/changelevel uygula. Ses reload başlangıcında
değil1.5 saniye sonra bir kez gelmeli; poz walking ile erken kesilmemeli.
Tam classic controller/HUD testi bu kapsamda tamamlanmış sayılmaz.
Canlı oyun, ARMv7/iOS ve save-load henüz test edilmedi.

## F092 — Revolver harita hasarı ve yerel save alanı

`python -m unittest discover -s scripts/tests -p 'test_sven_python_damage.py' -q`
gerçek CPython save/restore metotları ve alan tablosuyla scalar serializer
mock'unu ASan/UBSan altında çalıştırır.37.75 snapshot/restore,0'a restore,
base ve field hatası yayılımı kontrol edilir. Bu gerçek save dosyası testi
değildir. Pinned Windows/Linux Spawn kopyalama/Primary cast parçaları
7'şer örnekle emüle edilir; orijinal dosyalar değiştirilmez. Pozitif
kesirlerin sıfıra doğru kesilmesi ve pev->dmg sonradan değişse bile
saklanan değerin kullanılması denetlenir. Negatif native dönüşüm gözlenir,
ancak yerelde güvenli0/default seçimi bilinçli farklılıktır.

Mevcut gerçek revolver fixture'ları Spawn capture/yeniden Spawn sıfırlaması,
atışa damage aktarımı,0/0.5/1/37.75, INT_MAX altındaki en büyük float,
taşma, negatif, NaN ve ±sonsuz girdileri denetler. Önceki event/reload/
idle/owner-silinmesi regresyonları korunur; dört client/prediction
konfigürasyonu sanitizer ile çalışır. Canlı hasar/hitgroup/save-load,
ARMv7 ve iOS cihaz testi henüz yapılmadı.

## F093 — Pistol override gib/max-health regresyonu

`python -m unittest discover -s scripts/tests -p 'test_sven_pistol_bullet_damage.py' -q`
gerçek FireBulletsPlayer, flag helper ve CaptureMaxHealth metotlarını
ASan/UBSan ile çalıştırır. Max-health25/100/250, hasar1/16/17/eşiğin altı/
eşit/üstü, iki tabanca, monster/nonmonster; sonradan değişen corpse
max_health sayacının kayıtlı eşiği etkilememesi kontrol edilir.0/negatif
override skill'e döner; Eagle/default357 hasarı ve diğer bullet'ın eski
flag davranışı korunur. Geçersiz/taşan health capture ayrıca sınanır.

Pinned Windows/Linux flag seçimi144 senaryoda emüle edilir. Yalnız
category/pointer virtual sınırları stub'dır; actual signed karşılaştırma,
jump-table pistol dalları ve bit seçimi yürür. Native save descriptor
name/offset snapshot'ta kontrol edilir, ARM runtime offset kullanmaz.

Mevcut spawn/death fixture'ı map-config callback'i sonrası azami canın
250 olarak yakalanmasını ve silinen/yeniden kullanılan entity'ye yeni
snapshot yazılmamasını kapsar. Mevcut m_iMaxHealth save bildirimi korunur;
gerçek save dosyası round-trip testi değildir. Canlı kontrol:100 ve250
azami canlı hedeflere iki pistol ile eşik altı/eşit/üstü override ver,
headshot/body ve corpse hallerini karşılaştır. Canlı oyun, ARMv7/iOS
ve orijinal motorla gib/hasar karşılaştırması henüz yapılmadı.

## F094 — 9mm/MP5 flag ve skill eşlemesi

`python -m unittest discover -s scripts/tests -p 'test_sven_pistol_bullet_damage.py' -q`
F093 matrisini9mm/MP5 ile genişletir: dört bullet × üç max-health × altı
hasar × monster/nonmonster × iki binary=288 native flag seçimi. Native
default dispatch1/2 ayrıca dört çağrıda değiştirilmiş test skill float'ını
ve flags2'yi TraceAttack sınırına kadar taşır. Category/pointer sınırları
stub'dır; orijinal dosyalar değiştirilmez, yalnız emülatör belleği kullanılır.

Gerçek C++ metot fixture'ı9mm/MP5 için0/negatif default skill değerlerini
ve pozitif override flag'lerini denetler; eski revolver/Eagle ve kapsam
dışı buckshot flag davranışı korunur. Sağlık kaydı, hareket/prediction,
wire ve efekt kodları değişmez. Canlı test: iki oyuncu/NPC ile9mm/MP5
özel hasarını azami can altı/eşit/üstü, brush ve corpse üzerinde karşılaştır.
Canlı oyun, ARMv7/iOS ve orijinal motor hasar karşılaştırması yapılmadı.

## F095 — Buckshot hasar maskesi

`python -m unittest discover -s scripts/tests -p 'test_sven_pistol_bullet_damage.py' -q`
native7'yi aynı flag matrisine ekler: beş bullet × üç max-health × altı
hasar × monster/nonmonster × iki binary=360 talimat-akışı senaryosu.
Default dispatch1/2/7 toplam6 çağrıda farklı skill float'larını TraceAttack
sınırına taşır; native7 için04000002 maskesi doğrulanır. Descriptor adları
ve Windows immediate bayrak değeri snapshot üretiminde referanstan okunur.

Gerçek C++ FireBulletsPlayer/helper fixture'ı buckshot0/negatif default
skill hasarını, pozitif override'ı, monster max-health altı/eşit/üstü ve
brush NEVERGIB seçimini ASan/UBSan ile sınar. Önceki dört bullet ve sağlık
capture testleri korunur. Saçılma/pellet sayısı ve client/prediction değişmez.

Canlı karşılaştırma: shotgun single/double atışını yakın/uzak monster,
oyuncu, brush ve corpse üzerinde dene; özel hasarı max-health altı/eşit/üstü
tekrarla, cl_lw0/1 ve harita değişimini kontrol et. ARMv7/iOS, canlı
oyun/gerçek save-load ve orijinal motor hasar alıcıları henüz karşılaştırılmadı.

## F096 — Toplu hasarda hedefin silinmesi/yeniden kullanılması

`python -m unittest discover -s scripts/tests -p 'test_sven_server_multidamage.py' -v`
üç kontrol içerir: kayıtlı sözleşme, gerçek yerel metot/handle sanitizer
fixture'ı ve iki pinned binary'nin normal hasar toplama akışı.

Native senaryo: Clear→boş Apply→null Add→A'ya4+7→B'ye3→iki Apply→Clear.
A flush'ı11 ve birleşmiş8195 flag'iyle inflictor/inflictor'a; B hasarı3
ve aynı flag ile çağıranın attacker'ına gider. Tekrar Apply'nin aynı hasarı
yeniden uyguladığı korunur. İki binary'de toplam6 TakeDamage sınır çağrısı
kaydedilir; native kod değiştirilmez, yalnız emülatör belleği kullanılır.

Yerel fixture gerçek EHANDLE Get/Set/assignment ve UTIL_IsValidEntity ile
free/killme/serial/private değişimi, silinmiş nesne, aynı adreste yeni nesne,
eski hasar callback'inin yeni hedefi silmesi, callback'in yeni kuyruk
oluşturması ve self-delete davranışını ASan/UBSan altında sınar.
Geçersiz yeni hedef yüzünden flush edilmiş eski hasar tekrar uygulanmaz;
callback'in Clear/Add ile oluşturduğu yeni kuyruk kaybolmaz.

Aynı fixture gerçek ServerDeactivate/ServerActivate metotlarını da
çalıştırır: tekrarlı deactivate erken dönüşünde dahi kuyruk boşalır;
entity Activate callback'i ve mesaj bağlama boş pending state ile başlar.

Canlı test adayı: shotgun ile birden fazla hedefe saçma isabeti, hasar
callback'inde hedef silme/yeniden spawn, corpse/world ve changelevel.
Genel re-entrant hasar izolasyonu, impact/shooter lifetime ve ARMv7/iOS
cihaz/save-load/orijinal motor karşılaştırması henüz tamamlanmadı.

## F097 — Player trace/impact callback ömrü

`python -m unittest discover -s scripts/tests -p 'test_sven_pistol_bullet_damage.py' -v`
gerçek player FireBulletsPlayer ve yeni hit-validity helper'ını gerçek
EHANDLE Get/Set ile ASan/UBSan altında çalıştırır. Mevcut180 yerel özel
hasar kombinasyonu ve360 native flag/6 default skill kontrolü korunur.

İki effect dalında (pozitif override ve BULLET_NONE) TraceAttack callback'i
hedefi free/killme yapar, serial değiştirir, private'ı siler/değiştirir veya
trace.pHit'i başka edict/null'a taşır: sound/decal sayısı artmamalıdır.
Sound callback'i serial değiştirince sound gerçekleşir ama decal yapılmaz.
Başlangıçta free/killme/eksik private hedef ve olmayan world güvenle atlanır;
geçerli world fallback çalışır; miss hasar üretmez. İki pellet'lik senaryoda
ilk hedef silinirken ikinci hedef vurulur, iki bubble ve bir son Apply kalır.

Canlı test adayı: silinen breakable/cam, hasar callback'inde entity respawn,
world isabeti, shotgun çoklu hedefi ve changelevel. Bu otomatik testler
gerçek ses renderer'ını, NPC bullet yolunu veya shooter/attacker lifetime'ını
doğrulamaz; ARMv7/iOS/canlı orijinal karşılaştırma açık kalır.

## F098 — Sniper ve alias regresyonu

`test_sven_server_sniper_weapon.py`: gerçek sınıf/metotlar, gerçek EHANDLE,
DefaultReload ve ortak ItemPostFrame ammo transfer bölümüyle ASan/UBSan;
CLIENT_WEAPONS=0/1 timer modelleri. Scoped/unscoped hareket/duck cone,
son mermi event'i, underwater/empty, hasar override NaN/Inf/taşma, FOV
geri dönüşü,100 kez R/attack/attack2 spam, boş/kısmi reload/finish, holster,
geç frame, geçersiz ammo index, owner serial değişimi, event veya bullet
callback'inde silinme, ammo kapasitesi ve sınırlı save/restore çağrı testi.
Ölü owner'ın holster'ında FOV temizliği ve yeniden deploy'da eski zoomun
taşınmaması da sınanır; bu canlı ölüm/respawn testinin yerine geçmez.
Uzun frame'de ortak ammo transferi finish Think'inden önce yürütülür;
ardından primary veya idle yalnız finish animasyonu üretmeli, aynı çağrıda
ateş etmemeli veya ikinci kez ammo tüketmemelidir. Erken primary çağrısı
finish deadline'ını öne alamaz.
Save fixture'ı çağrı/alan sayısını kontrol eder, gerçek engine serializer'ı değildir.

İki orijinal binary'nin metadata, staged reload helper ve finish-idle
talimatları Unicorn'da çalıştırılır; reload gate/idle/attack timer ve animasyon
sonuçları karşılaştırılır. MP5 üç alias'ının aynı factory'ye atlaması okunur.
`test_sven_pistol_bullet_damage.py` native4'ü de kapsar:432 native override
kombinasyonu,8 native skill çağrısı ve gerçek yerel bullet dispatch.

Canlı test adayı: skill.cfg ile sk_plr_762_bullet yükle; give
weapon_sniperrifle/ammo_762,5+15 kapasite; zoom/default_fov75/80/100;
boş şarjör4→5 ve kısmi6 animasyonları, R spam, reload sırasında silah değişimi,
drop/strip, ölüm/respawn, save/load, changelevel, cl_lw0/1. Mobil gerçek
zamanlama, ses/efekt, orijinal PC ile oynanış ve prediction eşitliği henüz
doğrulanmadı. Tüm silahların portu tamamlanmış sayılmaz.

## F099 — M249/SAW regresyonu

`test_sven_server_m249_weapon.py`: gerçek sınıf/metotlar, gerçek EHANDLE,
DefaultReload ve ortak ItemPostFrame ammo transfer bölümüyle ASan/UBSan,
CLIENT_WEAPONS=0/1. Legacy/modern reload gate, anim2→3/body0, clip200/reserve600,
R/attack spam, holster, owner serial kaybı, uzun frame, event/bullet/finish
callback'inde silinme, punch/spread/timer, idle seçimi ve100/30 ammo pickup.
Save fixture'ı çağrı/alan sayısını kontrol eder, engine serializer testi değildir.

Gerçek studio.h ile little-endian header/bodypart girdileri: yanlış magic,
version/length/count/offset, truncation, sonlandırılmamış ad, hizalanmamış
buffer; case-insensitive deploy marker'ı ve cache reuse/eviction/reset.
İki native binary metadata, factory alias ve reload helper/finish talimatları
Unicorn'da yürütülür; Linux body fonksiyonu402 clip/model kombinasyonuyla
sınanır. Hasar fixture'ı504 native flag kombinasyonu/10 skill çağrısı içerir.

Canlı test adayı: skill.cfg sk_556_bullet; give weapon_m249 ve weapon_saw,
ammo_556/clip; dolu/boş/kısmi reload, düşük FPS/lag, ölürken reload, strip/drop,
yeniden pickup ve changelevel. Deploy bodygroup'u olan/olmayan iki gerçek
model, cl_lw0/1 ve orijinal PC ile karşılaştırma gerekir. Native prediction
ve gerçek save/load eşitliği bu otomatik testlerden çıkarılamaz.

## F100 — M16 regresyonu

`test_sven_server_m16_weapon.py`: gerçek sınıf/metotlar, gerçek EHANDLE,
DefaultReload/ortak ammo transfer prefix'i ve gerçek CGrenade::ShootContact
factory'si ASan/UBSan ile CLIENT_WEAPONS=0/1 modellerinde çalıştırılır.
Engine ammo/animation/model/physics ve base dispatch bütünü dublördür;
iki macro koşusu iki canlı cl_lw modu testi değildir.

Metadata, secondary sanal dispatch/clip, burst3/tek frame tek atış,
5/33.333/200/1000ms frame aralıkları, hareket/duck cone, clip1 bitişi,
R/attack/attack2 spam, yüklü son bomba ve reserve0, holster/deploy,
underwater/invalid ammo index, tek reload transferi, finite damage,
ölüm/serial değişimi ve event/bullet/sound callback'inde silinme sınanır.
İki native binary metadata, primary başlangıcı,1/2/10 reserve ile grenade
yükleme ve standing/duck projectile source/velocity/attack/idle sonuçları
Unicorn ile yürütülür. Grenade factory engine collision/explosion testi değildir.

Canlı test adayı: skill.cfg sk_556_bullet/sk_plr_9mmAR_grenade;
give weapon_m16/ammo_556clip/ammo_ARgrenades,30+reserve ve60 spawn ammo,
R/attack spam, hareket/duck spread, son bombayı yükleyip primary ammo'yu
bitirme,1|0 ve0|0 HUD, bomba yüklüyken drop/pickup/strip, ölüm/respawn,
save/load/changelevel. Orijinal PC ile görsel/ses/burst ve contact grenade
çarpışma/hasar/efekt karşılaştırması, ARMv7/iOS ve native prediction açık.

## F101 — Uzi temeli ve ammo pickup

`test_sven_server_uzi_foundations.py`: gerçek ammo sınıfı ve EHANDLE,
UTIL_IsValidEntity ASan/UBSan ile sınanır; GiveAmmo/engine model-ses ve
base Spawn dublördür.32 adet9mm,250 carry, kısmi kapasite, full reddi,
100 tekrar, null/non-player, model override, pickup callback'inde silinme
ve edict serial değişiminden sonra ses bastırılması doğrulanır.

İki pinned orijinalde gerçek ammo factory/model getter, GiveAmmo başarı ve
ret durumlarıyla gerçek generic AddAmmo, iki Uzi export'unun ortak factory
jump'ı, single/dual metadata ve16 native prediction-writer kombinasyonu
Unicorn ile yürütülür. Allocator/constructor/Spawn/GiveAmmo/ses dublörleri
nedeniyle bu native fizik, gerçek ağ bağlantısı veya canlı pickup testi değil.

Canlı test adayı: give ammo_uziclip ile9mm0/249/250 ve mevcut9mm silahı;
pickup/respawn/level change; model override'lı ammo entity'si. Uzi silahları
henüz yerel sınıf olarak kayıtlı olmadığından bu adım onları test etmiş veya
tamamlamış sayılmaz. ARMv7/iOS cihazı ve gerçek map/save testleri yapılmadı.

## F102 — İki şarjör aktarımı ve pickup dönüşüm sınırı

test_sven_server_reload_transfer.py gerçek TransferReloadAmmo ve ortak
ItemPostFrame reload tamamlanma ön ekini ASan/UBSan ile iki CLIENT_WEAPONS
timer modelinde çalıştırır. Clip0..32 çiftleri, iki sıra, on reserve değeri,
INT_MIN/INT_MAX, negatif/taşan index, null owner, kapı bekleme ve tek seferlik
TabulateAmmo/transfer sınanır. Bu test tüm ItemPostFrame dispatch'i değildir.
M16/M249/sniper fixture'ları da artık aynı gerçek aktarım helper'ını kullanır.

İki pinned orijinalde700 şarjör çifti/1400 gerçek helper çağrısı;144 Uzi
duplicate ön eki yürütmesi doğrulandı. Pickup testi generic ExtractAmmo'dan
önce durur: ownership, gerçek reserve grant, lifecycle ve animasyon sonucu
test edilmiş sayılmaz. Native boş iki clip için32 sonucu açıkça sınanır.
Yerel Uzi sınıfı henüz yoktur; iki fazlı reload/iptal/holster/drop ve gerçek
cl_lw0/1, save/load, ARMv7/iOS canlı karşılaştırmaları sonraki iştir.

## F103 — Başlangıç sınırları ve native iki faz

test_sven_server_reload_transfer.py gerçek StartReload ve DefaultReload'u
ASan/UBSan ile iki CLIENT_WEAPONS timer modelinde çalıştırır. Kapasite/clip/
reserve/index INT_MIN/INT_MAX matrisi, null owner, negatif/NaN/Inf süre,
sonlu olmayan saat, dolu primary clip'ten bağımsız ikinci clip başlangıcı,
body/animation/deadline ve başlangıçta sıfır ammo aktarımı doğrulanır.
M16/M249/sniper/eagle/python testleri gerçek ortak yardımcıyı kullanır.

test_sven_server_uzi_reload.py iki pinned binary'de40 ortak başlangıç ve60
Request12→gate bekleme→phase1→phase2/iptal senaryosunu yürütür. İlk iki taraf,
reserve1/31/32/33/64, button0/1/2048, ammo bitişi ve tamamlandıktan sonraki
tekrarlı çağrı doğrulanır. Native başlangıç ve transfer kodu gerçektir;
engine animation/clock/UseDecrement ve Linux RNG dublörleri kullanılır.
Windows RNG inline talimatları gerçektir. Fixture metadata clip32 ve geçerli
owner/edict kurar; tüm ItemPostFrame, drop/holster/save, gerçek animasyon
görünümü ve canlı ağ/prediction test edilmiş sayılmaz.

## F104 — Uzi/dual Uzi çalışan sunucu dilimi

test_sven_server_uzi_weapon.py gerçek CSvenUzi sınıfı/metotları, gerçek
EHANDLE/UTIL_IsValidEntity, StartReload/TransferReloadAmmo ve ortak reload
tamamlanma prefix'ini ASan/UBSan ile iki CLIENT_WEAPONS timer modelinde
çalıştırır. Base inventory, engine, attack input dispatch ve gerçek dosya
save/load dublördür. Metadata, single/dual deploy/fire cone, dört fire modu,
underwater, cooldown, R/attack spam, holster ve owner geçersizleşmesi sınanır.

900 şarjör/reserve/sıra/button kombinasyonu her timer modelinde yürütülür;
iki aşamalı transfer, dolu iki şarjör reddi, gate bekleme, attack kesilmesi,
reserve0 sonrası takip eden cleanup ve tekrar çağrıda ammo korunumu kontrol
edilir. 72 duplicate dönüşüm durumu her modelde -1/0/1/16/31/32 clip çifti
ve spawnflag0/4096 ile sınanır. Mod değiştirme, son clip normalizasyonu,
respawn varyantının korunması,10 save alanı/restore reddi, invalid ammo index,
NaN/Inf/negatif/taşan damage kontrol edilir. Event/bullet/player-animation,
deploy sesi, ikinci faz animasyonu ve GiveAmmo callback'inde silinme test edilir.
Callback dublörü base SendWeaponAnim veya genel player inventory akışının
bütün re-entrant durumlarını garanti etmez.

test_sven_server_uzi_native.py: iki binary32 active/target/dual/reload HUD
durumu;8 koşullu pickup ammo gate'i. Linux gerçek Primary+fire dört modda
event/damage/clip/cooldown/spread girdileriyle yürütülür; engine/event/saat,
autoaim/spread seçimi ve asıl bullet tracing dublörleri vardır. Windows bit
testi state hesaplama ön ekini, Linux testi writer öncesine kadarki yolu
kullanır. test_sven_pistol_bullet_damage.py özel native bullet9'un iki binary
0/1/17/100/10000 hasar payload/flags çağrı sınırını karşılaştırır; yerel
gerçek FireBulletsPlayer fixture'ı aynı plain damage davranışını doğrular.
test_sven_server_weapon_protocol.py gerçek ortak writer/client reader ile
reload'un bit4 üretmediğini ve dual hook'un bit4 gönderdiğini sınar.

Canlı test adayı: skill.cfg sk_plr_uzi; give weapon_uzi/ammo_uziclip;
ikinci Uzi alma, weapon_uziakimbo map spawn ve respawn, attack2 ile tek/çift
geçiş, sağ/sol boşalma, reserve1/31/32/33/64 reload ve attack ile kesilme,
owner ölümü/strip/drop/geri alma, save/load/changelevel. Native split-drop
henüz yoktur: yerelde iki Uzi birlikte weaponbox'a gider. Gold/perk seçimi,
native prediction, tam bullet penetration, ARMv7/iOS ve orijinal oyunla
görsel/ses/network karşılaştırması açık; iki macro build'i canlı cl_lw0/1
uyumluluk kanıtı değildir.

## F105 — Respawn callback güvenliği

test_sven_server_weapon_respawn.py gerçek CheckRespawn/Respawn,
UTIL_IsValidEntity ve EHANDLE metotlarını ASan/UBSan altında yürütür.
Normal hidden/think/time, factory failure, policy/spot/factory/floor/time
callback'inde kaynağın gerçekten delete edilmesi, floor/time sırasında
replacement delete edilmesi, FL_KILLME ve iki tarafta serial değişimi sınanır.
Kaynak kaybolduğunda replacement cleanup; replacement serial değiştiğinde
yeni sahibine dokunmama doğrulanır. Game rules/engine callback'leri fixture'dır.

test_sven_server_uzi_weapon.py gerçek CheckRespawn üzerinden tek/çift Uzi
override dispatch'ini iki timer macro build'inde sınar; no-op base yoluyla
yanlış pozitif alınmaması için CBaseEntity'nin virtual Respawn'ı modellenir.
test_sven_server_uzi_native.py Linux native respawn wrapper'ının dört
kaynak/oluşan mode kombinasyonunu ve NULL sonucunu kontrollü helper'larla,
varsayılan drop helper'ının this döndürmesini doğrudan yürütür.
Native split-drop'un tamamı veya gerçek pickup→respawn/map karşılaştırması
bu testlerce kapsanmaz; ARMv7/iOS cihaz testi halen gereklidir.

## F106 — Ayrı Uzi drop ve gerçek ortak player yolu

test_sven_server_uzi_native.py: hash'li Linux split gövdesi128 durum,
Windows clip prefix'i64 durum, Linux player caller24 durum yürütülür.
Native normalize gerçek kod; factory/presentation/detach/world sınırları
kontrollüdür. Kaynak==drop/!=drop ayrımı, inactive silahı koruma, anim6,
zero reserve clip normalizasyonu ve tek sayı reserve yuvarlaması sınanır.

test_sven_server_uzi_weapon.py artık gerçek DropPlayerItem,
CreateWeaponDropEntity, PackDrop/PackWeapon/HasWeapon, PackAmmoCount/GiveAmmo,
box Kill ve DefaultDeploy gövdelerini gerçek EHANDLE ile birlikte derler.
256 right/left/reserve/active/mode matrisi iki timer build'inde512 drop
durumu yapar. Sonrasında manuel AddDuplicate conversion da çağrılır;
world Touch veya engine frame simülasyonu değildir. Önceki reload/fire
matrisleri korunur. ASan/UBSan ile allocation/Spawn failure, clone allocation
failure, create/spawn sırasında gerçek owner/weapon delete, clone delete,
factory sırasında strip/ammo değişimi, recursive drop, deploy animasyonu/sesi
sırasında delete, ammo table full, invalid ammo index, weaponstay/singleplayer,
cyclic liste ve ID40 shift sınırı sınanır. Normal drop'ta9 reserve →4 box+5
source kontrol edilir. Yeni factory/deploy callback'leri fixture'dır.

Canlı kontrol: single/dual Uzi, attack2 ile single modda iki silah taşırken
drop, sağ0/sol>0/reserve0 drop, inactive named drop, drop→pickup→attack/reload,
ölüm/strip/save/load/changelevel. cl_lw0 öncelikli regresyondur; iki timer
macro fixture'ı cihaz testi veya native prediction eşitliği sayılmaz.
ARMv7/iOS ve native world Touch/cooldown/policy halen açıktır.

## F107 — Minigun ve inventory bucket regresyonu

test_sven_server_minigun.py: Linux/Windows gerçek metadata ve üç internal
bucket fonksiyonu; Linux primary başlangıcı, secondary başlangıç/devam ve
idle spin kapanışı Unicorn ile yürütülür. Native model/speed/sound engine
callback'leri kontrollü fixture'lardır; atış hasarı canlı ölçülmedi.
Gerçek yerel CSvenMinigun, EHANDLE, AddPlayerItem ve DefaultDeploy gövdeleri
CLIENT_WEAPONS0/1 altında ASan/UBSan ile derlenip çalıştırılır. Metadata,
deploy2s, spin1.0/0.9s, hold0.4s, fire0.06s, reserve0/1/100/600,
standing/moving/duck cone, su/FLY ret, idle/holster ve reload boşluğu sınanır.
Event/animation/pose/bullet callback'lerinde gerçek owner/weapon delete,
edict serial değişimi, dead owner, invalid slot-1/6/INT_MAX ve NULL item
test edilir. Fake save reader/writer yalnız altı alan çağrısını denetler;
gerçek save/load testi değildir. Canlı ses/shell, strip/drop/pickup,
iki oyuncu, changelevel, heavy hareket ve ARMv7/iOS testi halen gereklidir.

## F108 — Heavy hız/jump ve geri alma regresyonu

Linux/Windows gerçek minigun movement helper'ları toplam60 state geçişinde
çalıştırılır; multiplier0.8/1/1.3, repeat/no-refresh, rollback ve jump flag
denetlenir. Ayrı Linux gerçek player speed helper72 base/override/factor/
friction kombinasyonunda çalışır; libc ceilf ve engine callback fixture'dır.
Yerel gerçek player UpdateWeaponMovement minigun fixture'ına eklenmiştir:
20 base/friction kombinasyonu, yedi state ve50 tekrar ile her derlemede7000
değerlendirmede kümülatif hız kaybı olmadığı kontrol edilir.
CLIENT_WEAPONS0/1, ASan/UBSan; deploy181/spinup90/fire3 (base270),
holster270/jump cleanup, external maxspeed/fuser4 değişimi, observer/dead,
aktif item NULL, engine speed clamp ve callback owner/weapon delete sınanır.
Gerçek Spawn fixture'ı eski heavy takip alanlarının ve jump flag'inin
temizlendiğini denetler. Save alanı kaydı ve PreThink/server Jump/clientdata
bağlantıları ayrıca statik kontroldür; canlı save/load/network doğrulaması
değildir. ARMv7/iOS cihazı ve native diğer özelliklerle speed stack testi
halen açık; bütün heavy mekaniklerinin eşitliği iddia edilmez.

## F109 — Barnacle altında minigun regresyonu

Linux/Windows gerçek restriction helper'ları40 durumda; Linux gerçek
capture/release bit prefix'leri ayrı yürütülür. Minigun gerçek Linux
primary/secondary testleri artık gerçek ladder helper'ını çağırır; on ek
ladder/held/submerged/walk girişi event ve timer sonuçlarıyla sınanır.
Yerel ASan/UBSan fixture'ı gerçek FBecomeProne/Released gövdelerini,
minigun'u ve player hareket uygulayıcısını CLIENT_WEAPONS0/1 ile çalıştırır:
iki attack başlangıcı, bekleme sonrası fire, held+water3 reddi, release
sonrası FLY reddi, WALK'a dönüş ve ölümde speed/jump cleanup. İlgisiz
yerel bit64/128 bayraklarının ladder engelini kaldırmadığı kontrol edilir.
Capture/release'in NPC tarafından çağrılması ve MOVETYPE dönüşleri fixture
tarafından sürülür; gerçek barnacle Think/save/load/iki oyunculu harita testi
değildir. Canlı test, ARMv7/iOS derleme/cihaz karşılaştırması açık kalır.

## F110 — Ortak dispatch toplu regresyonu

test_sven_server_attack_dispatch.py iki orijinalin gerçek ItemPostFrame
gövdelerini512 button/deadline/prediction kombinasyonunda çalıştırır:
secondary>primary>tertiary önceliği, cooldown fallback, manual reload,
held attack idle engeli ve callback öncesi bit tüketimi. Engine/policy/
script-hook callback'leri fixture'dır. Minigun tertiary entry'leri de iki
binary'de gerçek secondary virtual'ına yönlendirilir.

Yerel gerçek base frame/transfer ve minigun CLIENT_WEAPONS0/1 ASan/UBSan
altında sınanır: derleme başına256 route, callback sırasında gerçek owner/
weapon delete, active ve serial değişimi, auto-switch sonrası eski cooldown,
invalid ID/ammo index ve timer NaN/Inf/0/+0.0005/-0.0005. Gerçek minigun
base frame üzerinden ALT1 spinup/hold, primary fire ve release-idle akışı
çalıştırılır; yalnız doğrudan saldırı method testleriyle yetinilmez.

Önceki Uzi/M16/M249/sniper ve ortak reload testleri de sürdürülür. Timer
PostThink/save ve client branch sınırı statik kontrol edilir. Tertiary
wire prediction, gerçek save/load, native script hook ve tüm reload policy
eşitliği bu testlerden çıkmaz. Canlı test ve ARMv7/iOS cihaz/build açık.

## F111 — Shockrifle native sözleşme tabanı

Test: test_sven_server_shock_native.py. Altı kontrol:
snapshot'ın araştırma durumunu koruması; iki binary'de gerçek metadata;
64 ammo consumption/depletion sınırı;60 decay threshold/deadline durumu;
Linux gerçek Precache kaynak/event listesi; Linux gerçek primary'de
yedi normal/empty/son şarj/water/beam-state girişi.

Unicorn testleri pinned i386 binary hash'lerini kontrol eder. Decay strict
deadline ve one-step davranışı gerçek helper'da yürütülür; depletion
gövdesi kontrollü return'dür. Primary event origin, event flags/index,
factory class/owner, velocity, maliyet, attack/idle timer ve özel dal
sırası sınanır. Trace/damage/projectile/beam/engine/script callback
gövdeleri ve canlı referans bu testin kapsamında değildir. Yerel
shockrifle henüz uygulanmadığından bunlar port regresyonu değil, port
için bağımsız beklenen davranış testleridir.

## F112 — Projectile çekirdeği

test_sven_server_shock_native: gerçek Linux/Windows Spawn gövdeleri
time0/100; gerçek Linux Touch damage cvar/owner/flags/blood/flash/remove
akışı. Owner türleri bağımsız seçilir, skill değerleri20/40 olarak
ayarlanır; üç koordinat1.25,-123.5,70000 beklenir. Native trace/engine/
TakeDamage/BloodColor callback'leri kontrollü sınırlardır.

test_sven_server_shockbeam: gerçek yerel projectile ve EHANDLE gövdeleri
ASan/UBSan altında. Spawn/precache, iki beam parametreleri, tekrar FX
oluşturmanın idempotence'ı, attachment temizliği, wall/damage/player/NPC
owner/low-health gib,13-byte float mesajı, double-impact engeli ve
invalid skill hasarı sınanır. Damage, BloodColor, beam removal ve
factory callback'lerinde gerçek self-delete; cleanup sırasında reentrant
Touch ve factory failure modellenir. Runtime save/load yapılmadı;
fixture save makrosu dummy'dir, save alanları yalnız build/static
sınırında doğrulanır. Native bütün hasar/glow/AI/trace backend'i veya
canlı harita collision eşitliği bu fixture'dan çıkmaz.

## F113 — Depletion gövdeleri ve cleanup reentry

test_sven_server_shock_native:
test_depletion_messages_damage_and_removal_both_binaries,
Linux4ddfe4 ve Windows10245ff0 gerçek tam gövdelerinde takedamage0/1/2.
13-byte SRDetonate float origin/charge64, doğrudan hasar koşulu,
ayrı origin ve damage*2.5 radius, attacker/inflictor/flags,
rules-slot/owner-detach sırası, SUB_Remove ve nextthink=now,
tek byte SRPrimedOff/recipient sınanır. Callback hedef gövdeleri,
gerçek kurallar/armor/death/drop/strip/engine ağ taşıması çalıştırılmaz.
Her iki native çağrı ABI'sı ayrı modellenir; i386 offsetler yerel C++
struct alanı olarak kullanılmaz. Snapshot cvar isimleri gerçek
Windows pointer'larından okunur ve testte beklenen isimlere karşı sınanır.

test_sven_server_shockbeam gerçek UpdateOnRemove gövdesinde harici
cleanup sırasında child-remove hook'undan Touch ve CreateBeams çağırır.
Yeni hasar/flash/beam yoktur, çocuklar temizlenir, Think kapalı kalır.
Mevcut gerçek self-delete, serial ve impact reentry kontrolleri korunur.
ASan/UBSan fixture'ı gelecekteki AngelScript callback'leri veya genel
allocator güvenliğinin kanıtı değildir; canlı test halen gereklidir.

## F114 — Shockrifle secondary native sınırları

test_sven_server_shock_arcs_native.py, dokuz test/59 çağrı senaryosu:
dört yön/range, hit yokken tüketim, tek hit/miss aktarımı, aynı hedefe
duplicate hit, pozitif damage override, STEP/FLY önceliği/mesafe,
takedamage0/allsolid, strict damage ve inclusive consume deadline,
armor cap/dead/relation ayrımı, Linux/Windows karşılaştırması ve her
binary'de dokuz start/continue/empty/water giriş birleşimi.

Linux4de4dc ve Windows10244600 asıl trace-distribution/damage-gate
gövdeleri yürütülür; TraceLine sonuçları kontrollü fixture'lardır.
TraceAttack/MultiDamage, target query/relation/center ve area-hit
gövdeleri kontrollü sınır; actual radius hasarı test edildi denmez.
Body-center sret, Windows thiscall/vector-by-value ve Linux cdecl/
vector-reference ABI'sı ayrı modellenir; native GS cookie kontrolünün
girdisi doğrulanıp runtime helper sınırında return edilir.

Secondary girişleri Linux4df488/Windows102442d0 gerçekten çalışır;
Spend charge helper da çalışır. GetGunPosition/MakeVectors/sound,
muzzle-beam factory, arc helper, empty/stop/depletion bu giriş testinin
kontrollü sınırıdır. İkinci vector Linux forward, Windows aim-angle;
arc helper ikisini de yön üretiminde kullanmadığı için eşit argüman
varsayılmaz. Sound isim/channel/volume/attenuation/pitch sınanır.

Bu testler port için bağımsız beklenen davranışı kilitler, henüz
yerel weapon_shockrifle regresyonu değildir. Üretim server/client
kodu değişmedi; canlı oyun, tam hasar/efekt/save ve ARMv7/iOS
karşılaştırması yapılmadı.

## F115 — Alan-hit portu ve holster/stop

test_sven_server_shock_area_native.py: gerçek Linux/Windows area-hit
gövdelerinde16 clear/partial/startsolid/occluded/no-damage/dead/dying/
owner birleşimi. Radius/body/ignore, strength/1.5 ve attacker/inflictor,
normalize yönü, MultiDamage çağrı sırası ve bütün beam writer argümanları
kontrol edilir. Combat, sphere/trace ve engine writer içleri sınırdır.
Ek12 holster/stop koşulunda iki gerçek gövde ve beam handle cleanup
çalışır; dört Remove çağrısı, alan temizliği, üç timer, owner nextattack,
SRPrimedOff byte/recipient ve render alanının sıfırlanması sınanır.
Asıl engine Remove/sound/serialize backend'i çalıştırılmaz.

test_sven_server_shock_area.py: gerçek yeni helper, EHANDLE ve Vector
gövdeleri ASan/UBSan altında. Native ile aynı normal/partial/startsolid/
occlusion/skip/death/beam değerleri ve şunlar sınanır: hatalı strength/
origin/body/fraction/sprite, callback sırasında gerçek self/owner/target
delete, serial reuse/private-data detach, active-item değişimi, target delete sonrası sıradaki
geçerli hedefe devam, pending hedef kaybında güvenli sonlandırma,
repeated cursor, reentry,8 nested scope limiti, reset/generation ömrü.
Sprite kaydı/native grafik çıktısı ve gerçek physics trace bu fixture'ın
kapsamında değildir. Helper henüz yerel weapon sınıfına bağlı değildir.

Mevcut test_sven_server_multidamage gerçek Activate/Deactivate gövdelerinde
yeni lifecycle reset callback'ini her çağrıda sayar. Reset'in asıl guard
state'i ayrı gerçek helper fixture'ında çalıştırılır; yalnız no-op
çağrı sayımıyla state temizlendi iddiası kurulmaz.

## F116 — Muzzle ve priming frame

test_sven_server_shock_muzzle_native.py iki yeni test içerir.
İki orijinal binary'deki dört-slot muzzle wrapper'ı toplam10 durumda
çalışır: empty, valid, serial mismatch, free, private-data kaybı.
Model/factory argümanları, yalnız eksik slotun yeniden oluşturulması,
mevcut slotun değişmemesi, handle yazımı ve tüm appearance/attachment
alanları denetlenir. Factory ve ENTINDEX engine callback sınırlarıdır;
orijinal grafik çıktısı ve gerçek allocation çalıştırılmaz.

İkinci testte iki gerçek ItemPostFrame ve priming gönderici gövdeleri,
ammo0/1/29/30/31/100 x primed0/1 olmak üzere24 durumda çalışır.
SRPrimed yalnız bir kez, doğru recipient ve beş byte payload ile
üretilir. Threshold, depletion/effects/base sırası ve yüksek ammo'da
primed bayrağının korunması sınanır. Low-charge effects/depletion/base
gövdeleri bu testin kapsamına dahil değildir.

test_sven_server_shock_area.py artık aynı gerçek server effects dosyasının
tek-muzzle oluşturma yardımcısını da ASan/UBSan altında çalıştırır:
dört attachment'ın ayrı ayarları, geçersiz attachment/null owner/aktif
silah kaybı, factory failure, ENTINDEX veya factory sırasında owner/
weapon silinmesi, private-data detach, generation reset ve reentry.
Bağlam kaybında yeni sprite temizlenir; zaten kaldırılan sprite ikinci
kez kaldırılmaz. Gerçek EHANDLE/Vector/UTIL_IsValidEntity kullanılır;
sprite allocator/SetScale/SetTransparency ve grafik backend fixture'dır.

Tek-muzzle API'si dört kalıcı slotu yönetmez. Full weapon/save/native
render policy/canlı oyun, ARMv7 ve iOS cihaz testi henüz yoktur.

