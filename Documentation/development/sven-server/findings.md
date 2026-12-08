# Reverse bulguları

## F001 — DLL API tablosu (doğrulandı: statik)

Kimlikler `AGENTS.md` ve `reference-inventory.json` içinde sabitlenmiştir.
Linux `GetEntityAPI` `0x002fc204` ve Windows `0x100fc140`, sürüm 140 için
50 pointer kopyalar. Linux PIC tabanı bu çağrıda `0x00b14000`; tablo ofseti
`+0x2640`. Windows tablo adresi `0x104e0c70`. Tabloların okunması ve yerel
eiface sırasıyla eşleştirilmesi snapshot'ta tekrar üretilebilir.

Disassembler bazen gizli fonksiyonları önceki export'a göre
`monster_chumtoad+...` veya `env_spritetrain+...` diye etiketler. Bu etiketler
fonksiyonun o entity'ye ait olduğunu göstermez. Gerçek callback adresini esas al.

## F002 — Mesaj kayıt yolu (doğrulandı: statik)

Windows kayıt rutini `0x1021c630–0x1021cc03`. Tekrarlanan wrapper
`0x1011e190`, name/size parametrelerini `0x104f9dfc` üzerinden çağırır ve sonucu
bir kayıt tablosuna saklar. CALL öncesi stack argümanlarından çıkarılan ilk
85 kayıt snapshot'ta saklandı; ID ataması engine'e aittir.

| Mesaj | Name push | Wrapper CALL | Size |
| --- | --- | --- | ---: |
| Health | `0x1021c68f` | `0x1021c699` | 4 |
| CurWeapon | `0x1021c64b` | `0x1021c655` | -1 |
| ScoreInfo | `0x1021c783` | `0x1021c78d` | 20 |
| AmmoPickup | `0x1021c7e0` | `0x1021c7e5` | 5 |
| WeapPickup | `0x1021c7ec` | `0x1021c7f6` | -1 |
| AmmoX | `0x1021c86b` | `0x1021c870` | 5 |

## F003 — Yerel ammo wire uyuşmazlığı (doğrulandı: kaynak + statik referans)

`dlls/player.cpp` kayıtları 2 byte, GiveAmmo/SendAmmoUpdate göndericileri
BYTE/BYTE idi. Mevcut clientteki iki okuyucu BYTE/LONG bekliyor. Orijinal
5-byte kayıtları bu okuyucuyla tutarlı. Bu dilimde iki kayıt ve iki gönderici
birlikte düzeltildi; UpdateClientData akışı veya client değiştirilmedi.

Test gerçek iki server metodunun kaynak gövdelerini mock engine yazıcılarıyla
derleyip çalıştırır. Bu, bütün DLL'in engine ile runtime testi yerine geçmez.

## F004 — Bilinen diğer başlangıç farkları (açık)

- CurWeapon, WeaponList ve WeapPickup eski HL göndericileriydi; ikinci dilimde
  writer/registration/sentinel genişlikleri düzeltildi (F005).
- Yerel ScoreInfo 22-byte uyarlaması client tarafından kabul ediliyor; orijinal
  20-byte kaydın tam flag/privilege gönderimi ayrıca reverse edilmeli.
- Spawn callback adresleri çıkarıldı; player vtable Spawn, HUD init/reset,
  hareket kilidi ve respawn sırası henüz tamamen eşleştirilmedi.
- Build varsayılan Waf `mod_options.txt` üzerinden `valve/hl` isimlerini
  kullanıyor. Test artifact'i kurulu svencoop sunucusuna otomatik dağıtılmadı.

## F005 — Silah mesajlarının gerçek yazıcıları (doğrulandı: statik + fixture)

Windows orijinal engine function-pointer adresleri: BYTE `0x104f9d90`, SHORT
`0x104f9d98`, LONG `0x104f9d9c`, STRING `0x104f9da8`.

- CurWeapon ID global'i `0x104fa300`; bu, kayıt rutininin ilk guard'ı olan
  `0x104fa2e4` değildir. REG çağrısından önce araya giren `%eax` store'u önceki
  mesajın sonucunu saklayabilir; eşleştirmeyi CALL sonrasına göre yap.
- `0x102026e0` writer'ında BYTE → SHORT → LONG → LONG çağrıları var.
  `0x10202750` clear writer'ı state=0, id=-1, clip1=0, clip2=0 yazar.
- Normal update çağrısı `0x102aadd0`: iki ayrı clip alanı `+0x1f4/+0x1f8`,
  iki ayrı önceki değer `+0x1fc/+0x200`; iki klipten biri değişirse bildirim var.
- `0x102aacc1–0x102aacd2`: aktif state 1 veya on-target 3 seçiliyor; hemen
  sonrasında reload alanı için bit 4 ekleniyor. Yerel eski on-target 0x40 yanlış.
- `0x102a9320` temel başlatma yolunda `0x102a9379` ikinci klibi -1 yapar.
  Yerel yeni getter varsayılanı -1; bir i386 field offseti ARM yapısına taşınmadı.
- WeapPickup global'i `0x104fa2dc`. Writer `0x102a9910`, `0x102a9982` üzerinden
  SHORT id gönderir; ikinci çağrı noktası `0x102ad399` da SHORT kullanır.
- WeaponList writer `0x10202560–0x102026d4`: string, iki BYTE ammo index,
  iki LONG limit, iki BYTE slot/position, SHORT id ve BYTE flags.
- Client `0x10002fe9–0x10003028` id=-1 için aktif silah/seçim temizleme
  yoluna gider; yerel invalid-id dalı seçimi bırakıyordu. Dar düzeltme uygulandı.

Bounded disassembly talimatları ve mesajın sonucunun saklandığı global adresler
yeniden üretilen `reference-inventory.json` içinde yer alır. Orijinal class,
weapon mekanikleri veya tam spawn akışı bu bulguyla tamamlandı sayılmaz.

## F006 — Downloader ve ek debug referansları (inceleme; indirme yapılmadı)

Android ve iOS downloader konfigürasyonları anonim app 276060 üzerinden
225841 ve 276062 depot'larını kullanıyor. Yolun `dlls/` olması tek başına
ayrı bir depot olduğunu göstermez; dosya-depot aidiyeti için manifest gerekir.
Mevcut filtreler `.a` ve native binary'leri dışlıyor. İncelenen Android filtresi
ve iOS `SteamContent.hpp` listesi `.pdb` uzantısını ayrıca dışlamıyor.
Bu tur launcher/downloader filtreleri değiştirilmedi.

Referansların debug metadata'sı:

- ELF `.gnu_debuglink`: `sv_public.so.debug`.
- Windows CodeView PDB adı `server.pdb`; GUID
  `F592C581-7E0E-4DB7-8F3E-0F0FFC597528`, age 19.

Bu isimler dosyaların public depot'ta dağıtıldığının kanıtı değildir. Gelecekte
sembol dosyası bulunursa PDB GUID/age veya GNU debuglink CRC/build kimliği
eşleşmeden kullanılmamalı. Şimdiki sözleşme için mevcut binary yeterliydi;
gereksiz büyük içerik indirilmedi ve yeni reverse aracı kurulmadı.

## Çalışma ortamı

CMake çağrısı, derleme başlamadan yerel `cmake` executable'ının libc++ sembolü
`_ZNSt6__ndk113__hash_memoryEPKvm` eksik olduğu için başarısız oldu. Paketler veya
sistem kütüphaneleri değiştirilmedi. Waf ile ayrı output ve ayrı lock kullanıldı;
server Android/AArch64 olarak derlendi. Bu durum kaynak CMake hatası değildir.
# F007 — ScoreInfo temel wire ve HUD reset sırası (2026-11-30)

Referans: baştaki SHA-256 ile sabitlenen server.dll; bu adresler yalnız o
binary içindir. Kanıtlar reference-inventory.json wire_writers altında saklandı.

- **Doğrulandı:** 0x101fd630 normal ScoreInfo sender'ı; 0x101fd6cd,
  0x101fd757 ve 0x101fd7b2 float yazıcı 0x10220f60'ı çağırır. Aradaki deaths
  WRITE_LONG; index ve üç son alan WRITE_BYTE. Toplam 20 byte.
- **Doğrulandı:** 0x101fd674'te alınan +0x8a4 alanı, 0x101fd7b7'deki son
  üç byte'ın ilkidir. AngelScript alan kaydı 0x10304f17, string 0x1047e2b4:
  `int m_iHideHUD`. Bu alan team/class SHORT değildir. Kayıt adı tek başına
  değil, alanı sender'a bağlayan load/write zinciriyle eşleştirildi.
- **Doğrulandı:** 0x101fd7c1..0x101fd7f2 iki ayrı byte daha yazar.
  Clientteki mevcut okuyucular bunları showPrivilege/serverOperator olarak
  saklar. Orijinal rol alanlarının tüm üretici koşulları henüz incelenmedi;
  yerel sunucunun rol altyapısı olmadığı için ikisi 0.
- **Doğrulandı:** 0x101fd200 ayrı clear sender'ı, sağlık/zırh için -128.0
  (`0xc3000000`), mask 2 ve son iki alan 0 yazar. Normal yaşayan oyuncunun
  paketi bununla karıştırılmadı. Yerelde otomatik clear sentinel'i eklenmedi.
- **Doğrulandı:** 0x101fd120 ResetHUD helper'ı MSG_ONE/BYTE 0; MessageEnd
  0x101fd15a sonrasında +0x8a8,+0x86c,+0x874 alanlarını -1 yapar.
  Üçünün de yerel C++ üyeleriyle birebir offset eşitliği varsayılmadı.
- **Doğrulandı:** ana HUD güncellemesinde 0x101fc55d reset helper'ını çağırır;
  ilk giriş dalında 0x101fc593..0x101fc59c boş InitHUD, sonra 0x101fc5ab
  gamerules virtual callback gelir. Ayrı InitHUD helper'ı 0x101fd190 da
  isteğe bağlı reset→InitHUD sırasını gösterir.
- **Yerel analizle doğrulandı:** client Ammo::Reset ammo/slot/aktif gösterimi
  sıfırlar, CHud::ResetHUD FOV/hide durumunu sıfırlar. Önceki server yolu
  m_fInitHUD sonrasında değişmemiş FOV/hide/rezerv mermiyi bastırabiliyordu.
  Cache invalidation ortak ResetClientHUD yoluna alındı; authoritative
  oyuncu durumu veya sahipliği değiştirilmedi.

**Açık:** normal ScoreInfo'nun alıcı ilişkisi/health visibility koşulları,
yerel TeamInfo/ScoreInfo takım semantiğinin tam Sven karşılığı, server.so
üzerinden bu yeni helper adreslerinin çapraz eşlemesi ve iki oyunculu canlı
spawn/restore/changelevel sırası. Statik/mocked sonuçlar canlı eşitlik değildir.

# F008 — Clientdata observer yolu ve restore yenilemesi (2026-11-30)

Referanslar önceki kayıtla aynı hash-pinned server.dll/server.so. Yeni bounded
disassembly kayıtları reference-inventory.json wire_writers altında saklanır.

- **Doğrulandı (iki binary):** UpdateClientData DLL 0x1012c380, ELF
  0x0030a414. In-eye modunda geçerli observer target varsa temel entvars
  görüntü/hedef bilgisi o entity'den, iuser1/iuser2 ise observer'dan gelir.
  Entity CBasePlayer değilse orijinal type check player-specific devamını
  engeller. Yerelde hedefi kör CBasePlayer cast'iyle kullanma kaldırıldı;
  entity görüntü bilgisi korunur, prediction oyuncu alanları okunmaz.
- **Doğrulandı:** DLL 0x1012c586..0x1012c5c2, ELF 0x0030a609..0x0030a61b
  ve devamındaki aktif item kontrolü, cd iuser1/iuser2/observer weapon iuser3
  alanlarını yazar. Bu kısım sendweapons dalından öncedir; cl_lw 0 için de
  observer aktif silah ID'si gönderilir. Yerel callback bu ID'yi atlıyordu.
- **Doğrulandı:** DLL 0x1012c5e7..0x1012c5ed ve ELF
  0x0030a646..0x0030a64e, entvars +0x260 → clientdata +0x1a8 aktarır.
  Bu alan fuser4'tür, iuser4 değildir. Gerçek yerel
  common/entity_state.h tanımındaki offsetof kontrolü testte kullanılır:
  iuser1=0x18c, iuser3=0x194, fuser4=0x1a8. Pointer içermeyen bu veri
  yapısının testte native ARM64 yerleşimi de kontrol edilir; edict veya
  CBasePlayer için i386 offsetleri kaynak koda taşınmaz. fuser4'ün bütün
  oyun anlamları henüz incelenmedi; değer dönüştürülmeden iletilir.
- **Doğrulandı:** DLL 0x1012c542..0x1012c54f ve ELF
  0x0030a5b4..0x0030a5c9 physinfo için 256-byte bounded kopya yapar.
  Yerel sınırsız strcpy, hedef boyutlu strlcpy'ye geçirildi; beklenmeyen null
  motor sonucu boş string olarak ele alınır.
- **Doğrulandı:** observer properties'in in-eye dışı dalı DLL 0x10208636'da
  player +0x870 m_iFOV alanını 0 yapar. Yerelde 90 sabiti vardı. Artık
  clientin default_fov'una dönen 0 kullanılır; 80/100 gibi tercih zorlanmaz.
- **Yerel kodla doğrulandı:** UpdateClientData prediction dalı, ammo-type -1
  veya MAX_AMMO_SLOTS dışındayken m_rgAmmo indeksleyebiliyordu. İki reserve
  okumasına sınır kontrolü eklendi; geçersiz tipin reserve değeri 0, type
  alanı ise kendi sentinel değerini korur. Bu wire limitini büyütmez.
- **Yerel lifecycle analizi:** ResetClientHUD aktif gösterimi temizlediği
  halde observer weapon cache'i aynı ID'de kalabiliyordu. Cache -1 yapılarak
  bir sonraki Observer_CheckProperties çağrısında aynı ID/FOV yeniden gider.
  Bu gerçek envanteri veya izlenen hedefi değiştirmez.
- **Yerel lifecycle analizi:** Restore, PLAYER ReadFields sonucunu kontrol
  etmeden ilerliyordu; RenewItems gövdesi boştu. Başarısız okumada 0 dönüşü
  eklendi; başarılı restore'da mevcut RenewItems çağrısı artık metadata ve
  HUD yenilemesini bir sonraki UpdateClientData'ya erteler. Ammo/aktif item/
  saklanmış FOV/health değiştirilmez. Bu davranış yerel save döngüsü için
  düzeltmedir; orijinal save biçimi uyumluluğu kanıtı değildir.

**Açık:** orijinal Spawn/Restore/ClientPutInServer'ın bütün çağrı sırası,
spectator/revive/team politikası, save dosyası karşılaştırması ve gerçek EHANDLE
serial değişimiyle canlı disconnect/changelevel testleri. Clientdata callback
incelemesi, bütün GetWeaponData/Sven prediction sözleşmesini kapatmaz.

# F009 — Spawn/kontrol ve doğrudan ölüm (2026-11-30)

Referans: aynı SHA-256'lı server.dll. `player_entrypoints` alanı gerçek
tablodan okunur; bounded gövdeler `wire_writers` içinde saklanır.

- **Doğrulandı:** constructor 0x10137581, vtable 0x103faef0'ı yükler.
  DLL_FUNCTIONS pfnSpawn callback'i 0x100fc1b0, 0x100fc250'de virtual +4
  çağırır. Bu tablonun +4 girdisi 0x101f7d60'tır: oyuncu Spawn gövdesi.
  Yerel HLSDK virtual slot sırası bu offsetlerle değiştirilmez.
- **Doğrulandı:** Spawn başında 0x101f7d68..0x101f7d6e observer manager
  0x10207950'yi false argümanıyla çağırır. Manager 0x10207a42 ve
  0x10207a72'de observer target index ve observer mode'u 0 yapar; dahili
  target handle'ı da 0x10207a7c..0x10207a83'te temizlenir.
- **Doğrulandı:** Spawn 0x101f7e60..0x101f7e68 flags'i FL_PROXY ile
  sınırlar ve FL_CLIENT ekler; deadflag 0x101f7ea9'da 0 olur. Yerel kodda
  bunlar zaten vardı. Ancak observer iuser/target, hide ve train düşük
  bitleri aynı noktada temizlenmiyordu. Yerel Spawn bunları ekipman/spawn
  callback'lerinden önce temizler; aktif observer input beklemesi sıfırlanır.
  Bunların tümü orijinalin birebir offset eşlemesi olarak sunulmaz; train/hide
  düzeltmesi yerel Precache/HUD/cache akışının analizine de dayanır.
- **Doğrulandı:** Spawn 0x101f840e'de SET_VIEW(self,self) çağırır.
  0x104f9e40 enginefuncs pfnSetView girdisidir (slot 92); MessageBegin
  slot 46/0x104f9d88 ile ortak tablo tabanı çapraz kontrol edildi.
  Bu işlem 0x101f83cf..0x101f83d1 gamerules PlayerSpawn callback'inden sonra
  gelir. Yerelde eksik self-view dönüşü aynı aşamaya eklendi. Yeni doğuşun
  eski kamera viewentity'sinde kalmaması amaçlanır.
- **Güçlü çıkarım:** orijinal Spawn sonunda 0x101f8749..0x101f8750 iki
  callback alanını sıfırlar. Yerel Spawn'da pending PlayerDeathThink işaretçisi
  kalabiliyordu. Yerel uygulama SetThink(NULL)/nextthink=-1 kullanır;
  orijinalin bütün spawn timer/think politikası portlanmış sayılmaz.
- **Doğrulandı:** EnableControl 0x102022a0..0x102022c4 yalnız FL_FROZEN
  set/clear yapar. Yerel yöntem aynı; işlevi gereksiz yere yeniden yazılmadı.
- **Doğrulandı:** player vtable +0x60 girdisi 0x101fb6a0; Killed gövdesi
  0x101fb77f..0x101fb790'da health > 0 ise 0 yapar. Yerelde doğrudan
  Killed çağrısı gerçek health'i pozitif bırakıp yalnız HUD'a 0 yollayabiliyordu.
  Clamp en başa alındı; gamerules/holster artık tutarlı health görür. Negatif
  overkill korunur, gib eşikleri veya hasar hesaplaması değiştirilmez.

## F010 — Observer hedef araması yerel güvenlik dilimi

- **Yerel analizle doğrulandı:** Observer_FindNextPlayer döngüsünün bitişi
  başlangıç entity index'ine geri dönmeye bağlıydı. Target index'i client
  aralığı dışındaysa wrap bu index'e hiç dönemez. Arama artık maxClients
  adım ile sınırlı; geçersiz başlangıç 0 sınırından ileri/geri taranır.
- Target bulunamazsa veya roaming modundaysa iuser2 0 olur; eski izlenen
  oyuncunun index'i ağ durumunda kalmaz. Hedef handle ve origin yalnız gerçek
  bir oyuncu seçilince güncellenir.
- Oyuncu olmayan entity'ler seçimde ve player-specific properties/check
  okumalarında reddedilir. UTIL_PlayerByIndex index/free kontrolü yapar ama
  IsPlayer garantisi vermiyordu. Kör downcast öncesine type kontrolü eklendi.
- İzlenen oyuncu başka observer'a veya EF_NODRAW durumuna geçerse mevcut
  hedef yeniden seçilir. Hiç hedef kalmayınca mevcut CheckTarget yolu roaming'e
  döner ve tercih edilen son modu korur. Mevcut ölüm bekleme koşulları
  değiştirilmedi; Sven revive/death observer politikası ayrıca incelenecek.

Bu arama güvenlik düzeltmeleri orijinal manager'ın bütün target filtrelerinin
portu değildir. trigger_camera multiplayer kontrol sahipliği, camera use
spawnflag'leri, yeni co-op/revive kuralları ve tüm death think zamanlamaları
hâlâ açık; bu dilimle tamamlandı sayılmaz.

# F011 — Co-op seçim temeli ve orijinal rules factory (2026-11-30)

- **Yerel kodla doğrulandı:** InstallGameRules yalnız deathmatch'e bakıyordu.
  coop=1/deathmatch=0 durumunda CHalfLifeRules seçiliyordu; oysa mevcut
  CHalfLifeMultiplay IsCoOp sorgusu gpGlobals->coop'u kullanır. Aynı class
  IsDeathmatch'te koşulsuz TRUE döndürüyordu. Önceki dilimde bunu yanlış bir
  tutarsızlık sayıp IsCoOp ile dışlayan değişiklik yapıldı; F014'te orijinal
  vtable kanıtıyla bu varsayım düzeltildi ve koşulsuz TRUE geri getirildi.
  Co-op seçimi single/teamplay/busters dallarından önceye alınmış kalır.
  Config yürütmesi seçimin önünde korunur.
- **Doğrulandı:** hash-pinned DLL world-init yolu 0x102a512d'de
  0x101736a0 factory'sini çağırır, sonucu 0x102a5138'de 0x104f9c90'a yazar.
  Factory 0x101736c8'de `exec game.cfg\n` string'ini, 0x101736d9..0x101736df
  engine ServerCommand/ServerExecute callback'lerini ve 0x101736ff'te
  0x101ded10 constructor'ını çağırır. Bu aralıkta HL single/team/busters
  seçimi yoktur; orijinal ayrı Sven rules nesnesi üretir.
- **Kapsam sınırı:** yereldeki değişiklik tam Sven gamerules sınıfı değildir.
  Mevcut multiplayer sınıfına doğru yönlendirme temelidir. Friendly-fire/PvP,
  ilişkiler, varsayılan ekipman, monster spawn izinleri, skor, checkpoint,
  revive ve özel oyun politikalarının tamamı henüz eşleştirilmedi. Eski
  deathmatch davranışının her bölümünün Sven co-op'a uygun olduğu varsayılmaz.

## F012 — Respawn izin ve deadline sözleşmesi

- **Yerel analizle doğrulandı:** PlayerDeathThink FPlayerCanRespawn'ı yalnız
  DEAD_DEAD→DEAD_RESPAWNABLE geçişinde kontrol ediyordu. Sonraki frame'de izin
  geri alınsa bile attack/forcerespawn Spawn'a gidebiliyordu. Ayrıca mevcut
  FlPlayerSpawnTime arayüzü tanımlı olmasına rağmen kullanılmıyordu.
- Gerçek respawn öncesi iki koşul yeniden kontrol edilir. İzin veya deadline
  sağlanmadıysa düğmeler/timer sıfırlanmaz; tekrar değerlendirme sonraki
  update'e kalır. Varsayılan HL rules deadline=şimdiki zaman döndürdüğü için
  bu guard rastgele yeni bir bekleme süresi getirmez. Mevcut 4/5/6 saniyelik
  yerel death animation/auto/deathcam koşulları bu dilimde değiştirilmedi.
- **Doğrulandı:** DLL cvar yapısı 0x104e2f10: ad pointer'ı 0x103f9178
  (`mp_respawndelay`), varsayılan string `6`, flags=0x120. Bu yalnız bir cvar
  örneğidir; tam cvar envanteri değildir. 0x102001d2..0x10200220 akışında
  cvar float okunur, iki player alanıyla (+0x854,+0x638) birleştirilir ve
  global time ile karşılaştırılır. Sadece `6 saniye bekle` diye portlanmadı;
  bu iki alanın yaşam döngüsü ve revive/death bağlantısı hâlâ araştırılıyor.

## F013 — Restore hatasının çağırana iletilmesi

- **Doğrulandı:** DLL DispatchRestore 0x100fc8d9'da virtual Restore adresini
  alır; 0x100fc8de/0x100fc8e9 çağrılarından sonra sonucu test etmeden
  Spawn/Precache çağırır. Orijinal player Restore 0x101fbca0, base restore
  sonucunu kontrol eder ve PLAYER field reader sonucunu saklar. Bu yollar
  snapshot'a eklendi. Orijinalin bütün hata davranışını kopyalamak tercih
  edilmedi; aşağıdaki değişiklikler yerel güvenlik iyileştirmesidir.
- **Yerel engine sözleşmesiyle doğrulandı:** engine/server/sv_save.c normal
  restore/transition yolunda pfnRestore < 0 sonucunu başarısızlık kabul edip
  entity'yi kaldırır. DLL başarıda eski 0 dönüşünü korur, başarısız Restore
  sonucunu artık -1'e çevirir; Spawn/Precache çalıştırılmaz.
- Restore callback'i private object'i kaldırdıysa işaretçi tekrar alınır ve
  takip callback'i çalıştırılmaz. Global overlay'de eski landmark offset'i
  başarısızlıkta da geri konur. Global metadata güncellemesi başarılı
  Restore ve takip callback'inden sonraya taşındı.
- Null edict/save context, global entity table index/location sınırları,
  başarısız ENTVARS peek ve eksik global kayıt için erken çıkış eklendi.
  CBasePlayer::Restore, gpGlobals->pSaveData eksikken alan okumaya başlamaz.
- **Sınır:** bu tam transactional restore değildir. Başarısız class Restore
  kendi alanlarını kısmen değiştirmiş olabilir; yeni bir bütün-entity snapshot
  rollback sistemi eklenmedi. Token/field parser'ının tüm bozuk girdi sınırları
  veya orijinal save dosyalarının binary uyumu bu dilimde doğrulanmadı.

## F014 — Rules vtable ve mod sorguları: önceki varsayımın düzeltilmesi

- **Doğrulandı (hash-pinned server.dll):** 0x101ded62 constructor yazımı
  vtable=0x1042a9d0. Slot 6/7, 0x101df790/0x101df7a0 fonksiyonlarına gider;
  ikisi de koşulsuz TRUE döndürür. Slot 9=0x101df7b0 globals coop float'ını
  okur. Orijinal co-op için IsMultiplayer ve IsDeathmatch birlikte TRUE'dur.
  F011'deki dışlayan sorgu varsayımı yanlıştı ve geri alındı.
- Yerel header'da ek IsAllowedToSpawn sanalı vardır; orijinal slotları yerel
  C++ indeksleriyle doğrudan eşleştirmek yanlıştır. Constructor, çağrı noktası
  ve fonksiyon gövdesi birlikte kullanıldı; orijinal offsetler yerel ABI'ya
  taşınmadı. Snapshot'ta adresler ve bounded disassembly saklanır.

## F015 — Düşme hasarı modları

- **Doğrulandı:** rules slot 15=0x101e00d0, mp_falldamage float'ını integer'a
  keser. -1→0, 1→(fallVelocity-580)*100/444, diğerleri→10. Progressive dal
  fallVelocity alanını da azaltır. Sabitlerin image adresleri snapshot'tadır.
- Yerel eksik -1 modu eklendi; mevcut 0/1 davranışı korunur. Sınırsız/NaN
  cvar değerini int'e dönüştürmenin C++ UB riski kaldırıldı; yalnız -2..2
  açık aralığı dönüştürülür, diğerleri sabit hasar moduna gider. Çağrıdaki
  düşme eşiği ve hareket/prediction değişmedi.

## F016 — İlişki sorgusunun co-op temeli

- **Doğrulandı:** rules slot 51=0x101e13f0 null girdilerde 0; aynı Classify
  veya ilk entity'nin ikinciye ilişkisi <=-2 ise GR_TEAMMATE=1 döndürür.
  Player vtable +0x48=0x101fe460 Classify'dır (varsayılan CLASS_PLAYER=2,
  orijinalde override alanları da var); +0x44=0x101c89a0 ilişki sorgusudur.
- 0x101c89ad..0x101c89c2 target FL_NOTARGET ve ignoreNoTarget=false durumunu
  0 dönüşüne yönlendirir. Rules bu parametreyi 0 gönderir. Yerel sorguda aynı
  sınıf kısa yolundan sonra FL_NOTARGET için ilişki tablosu çağrısı atlanır.
- Yerel co-op sorgusu aynı sınıfı ve mevcut monster IRelationship arayüzünü
  kullanır. Yerel HL ilişki tablosu 14x14 olduğu için farklı/sınır dışı
  sınıflarla bu tabloya gidilmez; oyuncu olmayan pointer kör cast edilmez.
  Co-op dışı eski deathmatch/teamplay davranışı değiştirilmedi.
- **Kısmi uyarlama:** Sven'in 20 sınıflı ilişki tablosu ve classification
  override/AngelScript politikası bu dilimde portlanmadı. Mevcut HL ilişki
  verisi kullanılır; bütün NPC ilişkilerinin Sven ile eşit olduğu söylenmez.

## F017 — Oyuncu hasar izni ve brush istisnası

- **Doğrulandı:** slot 16=0x101e0150; null attacker izinli, ardından victim
  FL_GODMODE reddi, attacker IsBSPModel istisnası ve PlayerRelationship sorgusu
  gelir. Teammate ise yalnız self-damage izinlidir. Attacker virtual +0xc8
  player vtable'ında 0x100fb090'a gider: SOLID_BSP, MOVETYPE_PUSHSTEP veya
  model adı '*' ile başlayan inline brush kontrolüdür; IsPlayer değildir.
- Yerel co-op gate aynı sıralamayı uygular; yerel IsBSPModel'e ek olarak
  inline model kontrolü burada yapılır. Godmode brush hasarından önce gelir;
  self-damage, düşme/world ve hostile hasar yolu korunur. Null victim için
  savunmacı ret eklendi. Deathmatch yolu eskisi gibi kalır.
- Bu gate hasar miktarı, armor, kill credit, PvP hook ve revive sisteminin
  portu değildir. F016'daki ilişki kapsamı sınırı burada da geçerlidir.

## F018 — Co-op respawn deadline ve ek gecikme alanı

- **Doğrulandı (aynı hash-pinned server.dll):** 0x10304d34 script property
  kayıt çağrısı player +0x638 alanını `float m_flRespawnDelayTime` olarak
  tanımlar. 0x1047de28 açıklaması bunun standart respawn beklemesine eklenip
  Spawn'da 0'a sıfırlandığını belirtir; 0x101f8416 gerçek sıfırlama yazımıdır.
  Killed 0x101fb808..0x101fb81e negatif değeri 0'a kırpar. Bu, AngelScript
  VM eklenmesi değil; mevcut alanın kimliğini doğrulayan bağımsız metadata'dır.
- 0x10202fbd..0x10203009: DEAD_RESPAWNABLE olmayan oyuncuda physics maskesi
  0x120 ve rules FPlayerCanRespawn kontrol edilir; ardından globals time
  +0x854'e yazılır ve deadflag=3 yapılır. +0x854 son ölüm zamanı değil,
  respawnable geçiş zamanıdır; yerelde m_fDeadTime bu rolü zaten taşır.
  Bu geçişte input-release şartı yoktur. Yerel co-op dalındaki bırakma
  zorunluluğu kaldırıldı; eski deathmatch/single yolunda korundu.
- 0x1020304a..0x1020306b: deadline=mp_respawndelay + readyTime + extraDelay;
  0x10203169..0x10203185 death-camera eşiği deadline+1. Ayrı callback
  0x102001d2..0x10200220 standardDelay<0.1 değerini 0 yapar; threshold
  0x104af570 double 0.1. Yerel helper aynı normalization politikasını
  kullanır. Orijinal DeathThink doğrudan cvar'ı toplar; iki orijinal yolun
  negatif/sub-0.1 davranışları birebir aynı değildir.
- **Uygulandı, kısmi:** mp_respawndelay=6 kaydedildi; helper toplamı double
  hesaplar (büyük iki finite float'ın toplamı taşmaz). NaN/sonsuz ve negatif
  ek bekleme güvenle 0 sayılır. Co-op'ta input veya auto-respawn deadline'ı
  atlayamaz; gamerules izin/deadline kontrolü gerçek respawn öncesinde kalır.
  Cvar değişirse deadline yeniden hesaplanır; her frame yeni başlangıç
  zamanı atanmaz. Spawn ek beklemeyi ve eski readyTime'ı sıfırlar.
- Yerel CSave şemasında readyTime FIELD_TIME, ek süre FIELD_FLOAT olarak
  kaydedilir. Bu kendi save/restore davranışımızdır, orijinal save binary
  uyumu değildir. Cvar flags taşınabilir yerel FCVAR_SERVER'dır; orijinal
  engine'in 0x120 flag numaraları kör kopyalanmadı.
- **Açık:** orijinal countdown yazısı, mp_observer_mode/cyclic, revive,
  checkpoint ve orijinal otomatik respawn globalinin anlamı. Yerel
  mp_forcerespawn seçimi korunur; co-op otomatik deneme deadline'da, legacy
  multiplayer denemesi eski >5 saniye eşiğindedir. Tam Sven DeathThink
  portu veya orijinalin bütün input/observer politikası tamamlandı sayılmaz.

## F019 — Respawn geri sayımı ve TextMsg yolu

- **Doğrulandı (hash-pinned server.dll):** 0x10203080 kalan süreyi double
  alan 0x1039d920 yordamına gönderir; pozitif yol 0x1039d9e2..0x1039da3c
  kesilmiş sayıya kesir varsa 1 ekler (ceil). 0x102030dc..0x10203106,
  `Respawn allowed in 1 second` / `Respawn allowed in %d seconds`
  string'lerini seçer. 0x10203109..0x10203147 player +0x624 son mesaj
  zamanını globals time ile karşılaştırıp en erken 1 saniye sonra yeniler.
- Mesaj, 0x1026b260 ClientPrint yoluna dest=4 ile gider; bu helper MSG_ONE,
  TextMsg, BYTE destination, STRING text ve varsa STRING parametreleri yazar.
  Yerel ClientPrint ile aynı sözleşme. Mevcut client text_message.cpp
  HUD_PRINTCENTER yolunu zaten işler; client değişikliği gerekmedi.
- **Uygulandı:** co-op bekleme dalında saniyede en fazla bir center mesajı.
  Seconds double/ceil olarak biçimlendirilir; büyük finite gecikmelerde
  orijinal int cast taşması taklit edilmez, 96-byte stack buffer sınırlıdır.
  Her Think'te allocation, dosya tarama veya yeni mesaj kaydı yoktur.
  Ready bildirimi farklı bir durumdur; F020'ye bak. Observer manager'ın
  orijinal mp_observer_mode/cyclic istisnalarının bütünü henüz portlanmadı;
  yerel gerçek spectator (iuser1!=0) için mesaj gönderilmez.

## F020 — Tek seferlik respawn-ready bildirimi

- **Doğrulandı:** 0x102034c2..0x102034e5 player +0x620 bayrağını kontrol
  eder, `You can respawn now!` metnini aynı ClientPrint dest=4 yoluyla
  gönderir ve bayrağı 1 yapar. 0x10203511 gerçek yeniden doğuş yolunda
  bayrağı sıfırlar. Bu mesaj her frame tekrarlanan bir countdown değildir.
- Yerelde ready bildirimi, temel deadline ve gamerules izin/deadline
  koşulları sağlandıktan sonra yalnız bir kez gider. Tuşa basılmasını
  beklerken de görünür. Co-op izin kontrolü bu noktaya alındı; aynı frame'de
  ikinci kez gamerules hook'u çağrılmaz. Legacy yolun kontrolü korunur.
- Bekleme cvar'ı artırılırsa yeniden bekleme durumuna geçilir ve ready
  bayrağı temizlenir; yeni deadline sonunda tekrar bir kez bildirim yapılır.
  Spawn/Killed/RenewItems mesaj saatini ve bayrağı temizler. Transient mesaj
  cache'i save'e yazılmaz; restore sonrası gerektiğinde yeniden üretilir.
- **Sınır:** orijinal spawn-point/checkpoint/observer izinlerinin bütünü
  uygulanmış değildir. Bu ready, mevcut yerel rules sözleşmesini ifade eder;
  tüm Sven spawn-point fallback/politikaları portlandı anlamına gelmez.

## F021 — Ölüm animasyonu timeout'unun elapsed-time olması

- **Doğrulandı:** 0x101fbafa..0x101fbb01 globals time'ı player +0x634'e
  yazar. Script property kaydı 0x10304d1d bunu `float m_flTimeOfLastDeath`
  olarak tanımlar; açıklama `Time of last death.`. +0x854 readyTime alanından
  farklıdır; ölüm zamanı ile respawnable zamanı ayrı tutulur.
- **Yerel hata doğrulandı:** PlayerDeathThink, ölüm animasyonu devam ederken
  m_flRespawnTimer'a gpGlobals->frametime ekliyordu. PlayerPostThink'ten
  gelen birden fazla usercmd aynı server time'da bu sayacı ilerletebiliyordu;
  aynı dünya süresinde çok çağrı, yerel 4 saniyelik güvenlik timeout'unu
  erken bitirebiliyordu. Bu FPS/cmd-rate bağımlılığıydı.
- Killed gerçek death-time'ı kaydeder. Timeout artık currentTime-lastDeath
  üzerinden hesaplanır; geriye kayan saat 0'a, timeout değeri 4'e kırpılır.
  Son ölüm saati FIELD_TIME ile save/restore zaman tabanına katılır.
  Spawn bu alanı son ölüm anlamını bozacak şekilde sıfırlamaz.
- Bu, **yerel zamanlama düzeltmesidir**: 4 saniyelik fallback önceki yerel
  davranıştır; orijinal Sven'in aynı 4 saniye cap'ini kullandığı bu bulguyla
  kanıtlanmış değildir. Orijinal sequence tamamlanması/drop/revive state
  makinesinin bütünü portlanmadı. Client shake/pmove/prediction değişmedi.

## F022 — game_player_equip ayarları ile item listesinin ayrılması

- **Doğrulandı (aynı hash-pinned server.dll):** game_player_equip factory
  0x101c5153 vtable=0x10428a20 yazar. KeyValue +0x10=0x101c48f0,
  Touch +0x100=0x101c4a00, Use +0x104=0x101c4a40. 0x101c491f..0x101c4975
  `equipmode` ve `inventorymode` adlarını item listesinden önce işler.
  0x101c4981..0x101c49d6 en çok 32 isim/sayı çifti ve en az 1 adet kullanır;
  isimde # suffix'i UTIL_StripToken yolu ile atılır. Bu limit artırılmadı.
- Yerel KeyValue bu iki ayarı yanlışlıkla item adı sanıyordu. Ayrı integer
  alanları eklendi; isimler silah listesine girmez. strtol ile ARM32/ARM64
  long genişliğinden bağımsız INT_MIN..INT_MAX kontrolü, boş/taşmış/bozuk
  sayı reddi eklendi. Meşru negatif/0 item adedi orijinal gibi 1'e çıkar.
- **Kısmi:** yalnız equipmode=0 silah/eşya dağıtımı çalışır. Nonzero mod
  developer çıktısıyla açıkça uygulanmamış olarak bildirilir; Touch/Use/
  otomatik spawn'da yanlışlıkla silah verme yoluna düşmez. inventorymode
  saklanır fakat global inventory işlemlerinin uygulandığı iddia edilmez.
  Orijinal atoi'nin `2abc` gibi girdileri keserek kabul etmesi taklit edilmez.

## F023 — Ekipman hedefi ve Use/replace akışı

- **Doğrulandı:** 0x101c4e91..0x101c4ed6 flag=2 ve equip target varsa,
  player targetname'i ile case-sensitive eşitlik arar. 0x100fac30 yardımcı
  gövdesi byte karşılaştırması ve eşitlik BOOL dönüşünü doğrular.
- 0x101c4ed8..0x101c4ee5 replace parametresi için RemoveAllItems(false,...)
  çağırır; item listesi daha sonra dağıtılır. Touch 0x101c4a2a parametre=0,
  Use 0x101c4a65..0x101c4a8e flag=4 durumunda parametre=1 gönderir.
  Activator oyuncu değilse flag=4 yolu client 1..maxClients üzerinde dolaşır;
  target filtresi her oyuncuya ayrı uygulanır. Normal Use non-player'a vermez.
- Yerelde flag=2 filtre ve flag=4 replace/player-all yolu eklendi. Null/
  non-player girdiler kör cast edilmez; all-player taraması maxClients ile
  sınırlıdır. Replace öncesi target kontrol edilir; uymayan oyuncu strip olmaz.
  Suit RemoveAllItems(FALSE) ile korunur; mevcut server ammo/weapon clear
  sözleşmesi kullanılır. Native busted-game egon filtresi korunur.
- Touch master ve UseOnly kontrol eder. Normal Use, referansın mode=0
  yolundaki gibi ayrıca master kontrolü yapmaz; bunun Touch ile aynı olduğu
  varsayılmadı. Orijinalin replace sonrasındaki +0xd28 alanından 256 zaman
  alanını resetleyen 0x101fc500 helper'ı yerelde karşılığı belirlenmeden
  başka ammo alanlarına kopyalanmadı. Tam item zamanlama/equipment parity açık.

## F024 — Co-op spawn ekipman seçimi ve flag 8

- **Doğrulandı:** rules PlayerSpawn 0x101e01e4..0x101e0237 master,
  UseOnly (flag=1) ve equipmode=0 kontrollerinden sonra Touch çağırır.
  Yalnız uygun entity default loadout kararını etkiler. Flag=8 varsa
  default loadout korunur; uygun herhangi bir entity'de flag=8 yoksa
  fallback kapatılır. Touch içindeki target filtresi bu karardan ayrıdır.
- Yerel co-op yolu ortak maprules helper'ına geçirildi; entity private
  alanları rules'a offset/cast tablosuyla taşınmadı. Uygun olmayan master/
  UseOnly/inventory modu artık sırf var diye default ekipmanı bastırmaz.
  Birden fazla equip için karar AND ile birikir. Flags callback öncesinde
  okunur; callback sonrasında o nesnenin flags alanı tekrar dereference edilmez.
- Legacy non-coop spawn yolu korunur. **Sınır:** orijinalin map/config
  default loadout listesi ve mp_nomedkit davranışı bu dilimde uygulanmadı;
  yerel fallback crowbar/pistol/9mm olarak kalır. Bütün Sven PlayerSpawn veya
  medkit silahı portlanmış sayılmaz. give callback'lerinin keyfi entity
  silmesi/re-entrancy senaryoları için canlı test hâlâ gerekir.

## F025 — Ekipman save/restore alanları (yerel doğruluk)

- **Yerel analizle doğrulandı:** önceki CGamePlayerEquip yalnız base
  save/restore'u miras alıyordu; 32 isim ve adet dizisini kaydetmiyordu.
  Reparse edilmeden restore edilen nesnenin ekipman listesini koruma
  sözleşmesi yoktu. Mevcut IMPLEMENT_SAVERESTORE altyapısı kullanıldı.
- İsim dizisi FIELD_STRING, adet dizisi FIELD_INTEGER, iki mod alanı
  FIELD_INTEGER olarak kaydedilir. Base veya alan yazıcı/okuyucu hatası
  üst katmana iletilir. Yeni ayrı save framework veya byte-format oluşturulmadı.
- Fixture gerçek sınıf, descriptor listesi ve üretim IMPLEMENT_SAVERESTORE
  makrosunu kullanır; WriteFields/ReadFields mock'tur. Alan verilerinin
  geri yüklenmesi ve hata dönüşü test edilir, gerçek string-table/save binary
  roundtrip'i değildir. Orijinal Sven save formatıyla uyum iddiası yoktur.

## F026 — ClientKill yaşam döngüsü korumaları

- **Doğrulandı:** callback tablosundaki ClientKill=0x10126500; observer
  manager'ın hedef iuser1 kontrolü 0x10126555..0x1012655f ve IsAlive virtual
  çağrısı 0x10126561..0x1012656f reddedici guard'lardır. Player vtable
  +0xc0=0x10138160, deadflag=0/health>0 ve ek bir virtual koşul kullanır;
  o ek koşulun tüm anlamı henüz portlanmadı.
- 0x10126576..0x10126594 next-suicide > currentTime kontrolü ve +1 saniye
  cooldown yazar. 0x1012659c..0x101265bd health-(health+10) ile -10
  overkill ve Killed(self, GIB_NEVER=1) üretir. Yerelde -10 doğrudan
  kullanılır; çok büyük float health'te aritmetik hassasiyet kaybı taklit edilmez.
- Null edict/private object/non-player, ölü veya gerçek observer artık
  suicide işlemini başlatmaz ve cooldown'u değiştirmez. Tekrar kill spam'ı
  Killed'ı tekrar çağırıp yeni deathTime/respawn beklemesi başlatamaz.
  Yerel observer temsili iuser1 kullanılır; orijinal manager'ın tamamı değil.
  Bir saniyelik legacy cooldown ve GIB_NEVER korunur.

## F027–F036 — On map-rule entity'sinin temel runtime sözleşmesi

Aynı hash-pinned server.dll kullanıldı. Factory içindeki vtable yazımı ve
tablodaki Spawn/KeyValue/Use adresleri `maprule_contracts` içinde saklanır;
factory prefix'leri ve aşağıdaki yöntemlerin bounded disassembly'si JSON'dadır.
İsim/export eşleşmesi tek başına davranış kanıtı sayılmadı. Tablo **doğrulandı**
olan temel alt sözleşmeyi ve yerel değişikliği gösterir; tüm entity kapsamı
veya canlı harita eşitliği değildir.

| Bulgu / entity | Referans Use / ilgili adres | Sonuç |
| --- | --- | --- |
| F027 game_score | 0x101c2f70; key 0x101c2fe0 | Player/null/master, kişisel/takım ve negatif skor bayrakları; null guard ve güvenli integer dönüşümü eklendi |
| F028 game_end | 0x101c30e0 | Master izinliyse rules EndMultiplayerGame; mevcut body eşleşti, değiştirilmedi |
| F029 game_text | 0x101c31a0; channel key 0x101c3390 | Kanal eşlemesi, console echo flag=2 ve eksik target zinciri eklendi |
| F030 game_team_master | 0x101c3990; sorgular 0x101c3a90 | SET ile takım alma/temizleme, triggerstate ve AnyTeam; Use için eksik null guard eklendi |
| F031 game_team_set | 0x101c3be0 | USE_SET 0/-1 ve fire-once; mevcut body eşleşti, değiştirilmedi |
| F032 game_zone_player | 0x101c3e40; iterator 0x1026dde0 | Player/world filtresi ve flag=1 only-alive eklendi; hull ve per-player/count çıktıları korundu |
| F033 game_player_hurt | 0x101c40d0 | Null ret, negatif dmg heal, pozitif damage, target ve fire-once; null crash düzeltildi |
| F034 game_counter | 0x101c4670; spawn 0x101c4610 | Eksik flag=4 ile count>=limit; default equality, reset/fire-once ve SET integer davranışı korundu |
| F035 game_counter_set | 0x101c4800 | frags float'ı kesilmeden USE_SET ile iletilir; mevcut body eşleşti, değiştirilmedi |
| F036 game_player_team | 0x101c5170 | game_team_master hedefi, kill/gib ve fire-once; eksik null guard eklendi |

### F029 ayrıntısı: HUD kanalı ve master'ın target zincirinden ayrılması

- 0x101c33da..0x101c3423 kanal girdisini 0..8'e kırpar, pozitifse 1 çıkarır,
  mod 4 ve +4 uygular. Sonuç kanalları 4..7'dir; doğrudan map key değerini
  wire'a yazmak aynı davranış değildi. Kanal 0/1→4, 2→5, 4/8→7.
- Flag=1 all/single HUD dağıtımını seçer. 0x101c31f7..0x101c3224 ve
  0x101c32c4..0x101c3302, flag=2 yoksa TextMsg/HUD_PRINTCONSOLE ile
  `HUD-MSG: "%s"` echo gönderir. Metin parametre olarak iletilir; format
  string'e eklenmez. Yerel mevcut ClientPrint helper'ları kullanılır.
- **Önemli:** master false dalı 0x101c31be'den 0x101c3367'ye gider;
  HUD bastırılır fakat SUB_UseTargets(activator, USE_TOGGLE, 0) yine çalışır.
  Diğer rule entity'leri gibi erken return yapılmadı. Null/non-net activator
  da HUD alamasa bile bu target zincirini çalıştırır. Bütün map-rule master
  politikaları tek ortak Use şablonuna zorlanmadı.
- Orijinal server'ın ayrıca yazdığı HUD log/eksik-activator diagnostic
  çıktıları bu dilimde kopyalanmadı. Text timing/color float'larının tüm
  malformed-girdi ve fixed-point wire sınırları hâlâ ayrı denetim gerektirir.

### F032 ayrıntısı: zone filtre ve callback rolleri

- 0x1026de73..0x1026deb0 world, connected ve optional IsAlive kontrolleri;
  flag=1 yalnız canlı oyuncular. Duck hull seçimi ve aynı origin'e TraceModel
  0x1026dee9..0x1026df22 içinde. Yerelde IsPlayer/IsInWorld ve alive flag
  eklendi; index taraması maxClients ile sınırlı kaldı.
- Per-player callback 0x101c7ab0: activator=bulunan oyuncu,
  caller=orijinal activator, useType/value korunur. Count çıktılarında
  activator=orijinal activator, caller=zone, USE_SET ve count kullanılır.
- **Kısmi:** orijinal player +0xcfc connected alanının lifecycle'ı henüz
  portlanmadı; yerelde UTIL_PlayerByIndex'in free/private kontrolü ve player
  tür kontrolü kullanılır. Target callback'inin keyfi entity silmesi, disconnect
  ve re-entrancy için tam EHANDLE snapshot/transaction portu yapılmadı.

### F034 ayrıntısı: count ve sayı güvenliği

- 0x101c46e7 flag=4 kontrolünden sonra 0x101c4704 signed >= kullanır;
  flag yoksa 0x101c470d equality. Adresli kontrol flag'in uydurulmadığını
  doğrular. Limit ve count integer'a kesilir; SET değeri de kesilir.
- Yerelde NaN/sonsuz veya INT_MIN..INT_MAX dışındaki float'ı int'e çevirmek
  yerine reddeden helper eklendi. Invalid count/limit HitLimit üretmez;
  invalid SET mevcut değeri değiştirmez. ARMv7/ARM64 için double karşılaştırma
  int üst sınırının float'ta 2^31'e yuvarlanması tuzağını önler.
- Key integer parser'ı equip dışındaki points/channel/effect için de ortak
  kullanıldığı için ParseEquipInteger→ParseRuleInteger olarak adlandırıldı.
  Geçerli girdilerin integer/float payload ayrımı korundu; counter_set
  frags=3.75 çıktısı yanlışlıkla 3'e kesilmedi.

### F030/F031 kapsam sınırı

Team lookup/match burada mevcut yerel gamerules arayüzünü kullanır. Orijinal
UTIL_TeamsMatch 0x1026a960 ve yerel helper, teamplay kapalıyken herkesi eşler;
teamplay açıkken boş olmayan adları case-insensitive karşılaştırır. Test bu
gerçek helper'ı çalıştırır. Runtime entity akışı doğrulandı; bütün co-op takım
backend'i ve dinamik team-master alanlarının save/restore kapsamı kapanmadı.

## F037 — Gerçek Sven dünya sınırı ve hız filtresi

- **Doğrulandı:** player vtable +0xd4=0x100fe1a0 IsInWorld, yalnız origin
  x/y/z değerlerine bakar. Sabitler 0x103f9f4c=65536 ve
  0x103f9f6c=-65536. Sınırda ret, içeride kabul; bu fonksiyonda velocity
  okuması yoktur. Yerel 4096 origin ve 2000 velocity cap'i Sven'e eşit değildi.
- Server CBaseEntity predicate'i referans sınırlarına geçirildi; keyfi
  ikiye katlama veya yeni cvar yok. Çok hızlı ama world içinde olan projectile
  bu mantık nedeniyle out-of-world sayılmaz. NaN/sonsuz origin yerelde
  güvenle ret edilir; orijinal unordered-FP yan etkileri taklit edilmez.
- Bu engine BSP/network-coordinate limitlerini değiştirmez ve büyük map'in
  tamamının portlandığını kanıtlamaz. Client prediction stub'ı, pm_shared,
  renderer ve çalışan remote-server client yolu değiştirilmedi.

## F038 — Equip ayar anahtarlarında case eşlemesi

F022'deki equipmode/inventorymode çağrısı 0x103a6395'e gider. Yeni alt analiz,
0x103a635c..0x103a6394 yolunun ASCII A..Z→a..z dönüştürerek karşılaştırdığını
doğruladı; bu iki ayar case-insensitive'dir. Yerel parser ve fixture
EquipMode/InventoryMode varyantlarını da ayar olarak işler. Bu, item ismi
veya flag=2 targetname eşleşmesini case-insensitive yapmak anlamına gelmez;
target için 0x100fac30 exact karşılaştırması hâlâ geçerlidir.

## F039 — Zone callback bağlamı ve entity ömrü

Referans yine başlangıç hash'i kayıtlı server.dll'dir; yeni binary sürümü yok.

- **Doğrulandı:** game_zone_player Use 0x101c3e96..0x101c3eba, intarget ve
  outtarget string ID'lerini stack callback bağlamına kopyalar. Orijinal
  activator için edict/serial çifti 0x101c3ebf..0x101c3eed'de saklanır.
- Callback 0x101c7ab0..0x101c7b0d her oyuncu çağrısında bu bağlamı kullanır.
  0x101c7ad0..0x101c7ae4 serial eşitliği, edict free ve private-data
  varlığını kontrol eder; geçersiz activator caller olarak null iletilir.
  İç içe Use veya callback'in target alanını değiştirmesi dış çağrının
  kopyalanmış intarget/outtarget adlarını değiştirmez.
- Yerel uygulamada bu iki ad çağrı başında alınır. Mevcut EHANDLE ile
  edict serial doğrulanır; dar helper ayrıca free/private-data kontrolünü
  yapar. Genel EHANDLE implementasyonu ve ABI değiştirilmedi.
- **Yerel güvenlik eklemesi:** zone'un kendisi callback tarafından
  silinir, private-data'sı kaybolur veya FL_KILLME alırsa kalan işlem
  durdurulur. Orijinalin self-removal güvenliği doğrulanmış değildir;
  bu dal orijinal davranışla birebir eşitlik iddiası değil UAF önlemidir.
  Count callback'lerinde de activator yeniden çözülür; ilk count zone'u
  kaldırırsa ikinci count çalışmaz. Bu, eski ham activator/count yolundan
  kasıtlı bir güvenlik farkıdır. Count hedefleri yaşayan zone'dan sırayla
  okunmaya devam eder; tüm entity alanları için transaction eklenmedi.
- Fixture gerçek EHANDLE yöntemlerini ve gerçek zone yöntemini çalıştırır;
  engine edict depolaması, serial/free/private yaşam döngüsü ve dispatcher
  mock'tur. Nested Use, key mutasyonu, serial değişimi, free/private-null,
  pending removal ve heap'teki activator/zone'un callback içinde gerçekten
  delete edilmesi ASan/UBSan altında kontrol edilir.

Connected-player yaşam döngüsü, disconnect sırasındaki gerçek engine
callback sırası, tüm FireTargets içi hedeflerin kendi pointer güvenliği ve
script re-entrancy kapsamı açık kalır. Orijinal binary çalıştırılmadı.

## F040 — Equipment dağıtımında callback sınırları

- **Doğrulandı:** başlangıç hash'i kayıtlı server.dll EquipPlayer
  0x101c4e60..0x101c4f4c, replace yolunda 0x101fc210 çağrısından sonra
  item adları/count üzerinden GiveNamedItem 0x10201f50 çağırır. Count döngüsü
  0x101c4f16..0x101c4f3d, dış kapasite 0x20'dir. Burada geçerli item
  count için ek üst limit veya frame'e bölünmüş iş kuyruğu görülmedi.
- Yerel HLSDK EquipPlayer, Use-all, spawn equip taraması ve PlayerSpawn
  callback dönüşlerinde entity kimliğini doğrulamıyordu. Artık mevcut
  EHANDLE ile serial, free/private-data, aynı C++ nesnesi ve FL_KILLME
  kontrol edilir. RemoveAllItems/GiveNamedItem dönüşünde equip/player
  kaldırılmışsa dağıtım durur; Use-all eski equip ile diğer oyunculara gitmez.
- Spawn equip callback'i kendisini kaldırırsa kaynak pointer'ı tekrar
  arama cursor'ı olarak kullanılmaz. Co-op helper FALSE ile durur; legacy
  dal döngüyü kırar. Yaşayan oyuncunun auto-switch tercihi geri yüklenir.
  PlayerSpawn default item/ammo callback'leri arasında player tekrar
  doğrulanır; silinen oyuncuya tercih veya ammo yazılmaz.
- Bunlar **yerel güvenlik genişletmeleridir**; orijinalin her silinme
  senaryosunda aynı dağıtımı durdurduğu kanıtlanmadı. Bütün harita callback
  sisteminin veya üst CBasePlayer::Spawn çağrı zincirinin güvenliği kapanmadı.
  GiveNamedItem/RemoveAllItems iç uygulamalarının bütün callback aralıkları
  bu dilimde değiştirilmedi; sınır fixture'ı bu fonksiyonları mock eder.
- ASan/UBSan fixture gerçek EHANDLE, equip/helper/PlayerSpawn yöntemlerini
  kullanır. Strip/give sınırında heap deletion, serial/free/private-null,
  pending-removal, all-player dağıtımın kesilmesi, co-op/legacy spawn'da
  equip silinmesi ve default crowbar/pistol/ammo aşamalarında player
  silinmesi test edildi. Edict depolaması/dispatcher/backend mock'tur.

İş bütçesi açık: count INT_MAX olabilir; yeni keyfi cap veya doğrulanmamış
asenkron dağıtım eklenmedi. Re-entrant Equip Use zincirlerine genel recursion
guard'ı konmadı; ileride davranış/zamanlama sözleşmesiyle ayrıca ele alınmalı.

## F041 — Default loadout gate ve eksik bağımlılıklar

- **Doğrulandı:** RulesSpawnEquip 0x101e020a'da Touch çağırır; allow-default
  flag 8'i 0x101e0210..0x101e021f'de, yani callback **sonrasında** okur.
  Yerel helper önce okuyordu; valid equip için sıralama buna uyarlandı.
- Default dalında 0x101e0239 servis erişimi, +0x40c'den context alma ve
  context varsa 0x101e0249'da 0x10118ae0 dispatch'i görülür. Context'in
  tam veri şeması/yüklenmesi henüz doğrulanmadı; **map/config loadout**
  olduğu şu aşamada güçlü çıkarımdır, tam portlandığı iddia edilmez.
- 0x101e0257'deki string 0x103f93c0 = mp_nomedkit; 0x101e027d'deki
  0x103f9314 = weapon_medkit. Cvar sıfırsa 0x10201f50 ile medkit verilir.
  Bu isimler pinned image'dan snapshot'a okunur; yerelde medkit/config
  backend'i hazır olmadığı için cvar veya çalışıyor görünen stub eklenmedi.
- Testler callback'te flag 8 açma/kapatma sırasını ve bu disassembly/string
  kanıtını denetler. Native HL default loadout hâlâ geçici fallback'tir.

Orijinal server burada çalıştırılmadı; hash/adresler yalnız bu sürüme aittir.

## F042 — Default loadout dispatcher'ın boş liste ve item/ammo ayrımı

Referans başlangıç hash'i kayıtlı server.dll; adresler i386 kanıtıdır,
taşınabilir veri yapısının bellek düzeni olarak kullanılmadı.

- **Doğrulandı:** 0x10118ae0 dispatcher'ı null player için false döner.
  Context başındaki liste pointer'ı boşsa 0x10118b11..0x10118b28'de iki
  GiveNamedItem çağrısı vardır: image string'leri weapon_crowbar ve
  weapon_9mmhandgun. Bu kısa boş-liste dalında ayrı GiveAmmo çağrısı yoktur.
  Bunun her map'in varsayılan mühimmat sayısını kanıtladığı söylenemez;
  silah Spawn/pickup default ammo ve config girdileri ayrıca belirleyicidir.
- **Doğrulandı:** dolu listede 0x10118b40, node +0x24 byte'ını test eder;
  0x101195b2'de +4 next pointer'ıyla devam eder. Silah karşılaştırmaları
  ile doğrudan item dispatch ve özel tekrar-ammo helper yolları ayrıdır.
  0x10119593..0x101195ad doğrudan node +0xc isim verisini ve 0x5000
  flag değerini GiveNamedItem'a iletir. Bu flag'lerin bütün anlamları burada
  çözülmedi ve yerel SF_NORESPAWN değeri körlemesine değiştirilmedi.
- 0x10118a60..0x10118ad0 tekrar-ammo helper'ı node +0x10 değerini dönüştürüp
  minimum 1 tekrar kullanır; player virtual +0x98 çağrısı tekrar edilir.
  Tam ammo adı/miktar/üst sınır eşlemeleri henüz portlanmadı.
- Snapshot bu dar aralıkları ve iki boş-liste classname'ini binary'den
  içerir. Testler liste-head, doğrudan Give çağrıları ve item flag/isim
  akışını denetler; config dosya parser'ının veya linked-list üreticisinin
  testi değildir. Yerel geçici HL loadout'unu bunlarla tam Sven sayma.

Context'in oluşturulması, dosya parse/ownership, enable alanı, alias ve
count/flag politikaları açık olduğu için kullanılmayan ikinci bir config
framework veya isim tahminine dayalı map parser eklenmedi.

## F043 — GiveNamedItem'ın spawn/Touch sınırı

- **Yerel kaynak kanıtı:** GiveNamedItem DispatchSpawn dönüşünü yok sayıp
  DispatchTouch'u her zaman çağırıyordu. DispatchSpawn IsAllowedToSpawn,
  FL_KILLME, _server_start filtresi ve global-entity durumlarında -1 dönebilir;
  bu dönüş engine caller tarafından temizlenme sözleşmesidir. GiveNamedItem
  doğrudan caller olduğundan eski yol bu reddi uygulamıyordu.
- **Orijinal karşılaştırması:** server.dll 0x10201fdb..0x10202019 factory
  sonucunu/free/private-data'yı inceler. 0x10202078'de dispatch spawn,
  0x102020f7'de dispatch touch vardır. Bunun tüm callback aralıklarında
  güvenli veya yeni yerel cleanup sırasıyla birebir olduğu iddia edilmez.
- Yerel GiveNamedItem artık null/boş adı ve başlangıçta geçersiz receiver'ı
  reddeder. CREATE sonrası receiver handle kimliği tekrar doğrulanır.
  Yeni item için ayrı EHANDLE tutulur; Spawn sonrası serial değişmiş veya
  free ise yeniden kullanılan slot'a dokunulmaz. Aynı item yaşıyorsa fakat
  Spawn negatif, private-data eksik, FL_KILLME verilmiş veya receiver
  geçersizleşmişse henüz Touch edilmeyen item REMOVE_ENTITY ile temizlenir.
  Başarılı yol origin ve mevcut SF_NORESPAWN politikasını korur; Touch
  sonrasında player/item alanlarına yeniden erişmez.
- Bu bir **yerel güvenlik/cleanup genişletmesi**dir. Orijinal Give'nin
  model replacement, özel item bayrakları ve tüm ammo/weapon ayrımlarını
  portladığı anlamına gelmez. RemoveAllItems iç callback zinciri ve üst
  CBasePlayer::Spawn callback'leri hâlâ ayrı kapsamdır.
- ASan/UBSan fixture gerçek GiveNamedItem, EHANDLE ve UTIL_IsValidEntity
  gövdelerini çalıştırır; factory/Spawn/Touch/Remove engine sınırları mock'tur.
  15 ayrı süreç senaryosu allocation failure, isim girişi, receiver/item
  invalidation, negatif/pozitif spawn sonucu, edict reuse, heap deletion,
  Touch'ta deletion ve nested Give'ı kapsar. Bu gerçek listen/dedicated
  harita testi veya orijinal runtime karşılaştırması değildir.

## F044 — PlayerSpawn callback'inden üst Spawn'a güvenli dönüş

- **Yerel kaynakla doğrulandı:** CBasePlayer::Spawn sonundaki
  g_pGameRules->PlayerSpawn(this) ardından koşulsuz edict()/SET_VIEW vardı.
  F040 alt gamerules yolunu korusa da callback player'ı kaldırınca üst
  çağrı bu eski this üzerinden edict okumaya devam ediyordu.
- Callback öncesi mevcut EHANDLE ile player kimliği alınır; dönüşte edict
  serial/free/FL_KILLME ve private-data identity doğrulanır. Geçerli player
  aynıysa SET_VIEW kendi edict'ine yapılır. Aksi durumda yeniden this alanı
  okunmadan işlev biter. Genel EHANDLE veya engine callback ABI değişmedi.
- Bu **yerel yaşam süresi korumasıdır**, orijinal server.dll'de aynı
  guard'ın bulunduğu iddiası değildir. Orijinal Spawn giriş/sıra bulguları
  F001–F043 ve snapshot'ta aynen korunur; yeni binary offset tahmini yok.
- Fixture gerçek Spawn/respawn/death akışına ek olarak gerçek EHANDLE ve
  UTIL_IsValidEntity yöntemlerini kullanır. Mock engine edict depolaması
  player nesnesinden uzun yaşar; PlayerSpawn callback'inde heap delete,
  serial değişimi, free, private-null, FL_KILLME, farklı private identity,
  aynı edict'in yeni player ile recycle edilmesi ve yaşayan FL_FROZEN
  player senaryoları ASan/UBSan altında çalışır. Sonuncuda kamera dönüşü
  korunur; diğerlerinde SET_VIEW çağrılmaz.

Bu tek callback sınırıdır. Spawn içindeki daha erken GetPlayerSpawnSpot,
Precache veya diğer hook'ların tamamını güvenli ilan etmez. Gerçek engine
disconnect/edict temizleme sırası, save/load ve orijinal runtime testi açık.

## F045 — RemoveAllItems iterator ve callback sınırları

Referans başlangıç hash'i kayıtlı server.dll; 0x101fc210..0x101fc3e9.

- **Doğrulandı:** active item +0x900/+0x904 edict/serial çifti ile çözülür;
  0x101fc28d'de holster virtual çağrısı, 0x101fc293..0x101fc2b8'de
  active/last temizliği vardır. Liste iterator'ı local esi'dir; active alanı
  bir sonraki silahı dolaşmak için kullanılmaz. 0x101fc2f4 virtual çağrısı
  sonrası +0x1ac/+0x1b0 next handle çözümlenir. Drop kimliği F048'de ayrıca
  factory/vtable yoluyla kontrol edildi.
- Yerelde active item liste iterator'ı olarak kullanılıyordu. Şimdi local
  item pointer'ı kullanılır; normal Drop sırasında active item NULL kalır.
  Sonraki item callback öncesi EHANDLE'a alınır; callback dönüşünde
  serial/free/private identity değişmişse o slotun eski zinciri takip edilmez.
  Sonraki slota geçilir, developer seviyesinde invalid-link bilgisi verilir.
- Player için entry, ResetAutoaim, Holster, tank Use, Drop, DeactivateSatchels
  ve UpdateClientData dönüşlerinde serial/free/private identity/FL_KILLME
  kontrol edilir; player kaldırıldıysa kalan işlev durur. Geçersizleşen
  active item autoaim sonrasında Holster edilmez. Bunlar yerel safety
  genişletmeleridir; orijinalin her deletion durumunda aynı kontrolü yaptığı
  iddia edilmez.
- Liste dolaşımı tüm slotlar için ortak gpGlobals->maxEntities bütçesiyle
  sınırlıdır. Bu bir yeni inventory limiti veya büyütülmüş engine kapasitesi
  değildir; geçerli benzersiz item sayısı engine edict sayısını aşamaz.
  Bozuk cycle bütçeyi tüketirse developer uyarısıyla durur; yeni allocation
  veya her-frame tarama eklenmedi.
- Mevcut suit/flashlight/ammo/train/model temizliği, satchelfix gate,
  UpdateClientData → CurWeapon-clear sırası normal yol için korundu.
  Referanstaki 10 liste başı veya 64 dword sıfırlama alanı yerel
  MAX_ITEM_TYPES=6/MAX_AMMO_SLOTS=32'yi körlemesine değiştirmek için kanıt
  sayılmadı; geniş tablo sözleşmesi P1/P4 açık kapsamıdır.

**Açık sınır:** başlangıçtan beri dangling olan raw liste başı/next pointer
bu yöntemle güvenli biçimde çözümlenemez. Callback pending node'u unlink
etmeden gerçekten silerse kalan aynı-slot kuyruğu kurtarılmaz; başka
slotlar temizlenir ama yok olan linkin ardındaki item'ların tam cleanup'ı
garanti edilmez. Callback'in yeni item vermesi veya başka liste başlarını
doğrudan bozması için transactional sahiplik/rollback uygulanmadı.
Kalıcı linked-list handle dönüşümü ve tüm pickup/strip entegrasyonu P4'te
ayrı iştir. Bu korumayı tüm envanter sisteminin tamamlanması olarak sunma.

## F046 — player_weaponstrip hedef seçimi ve full-strip altkümesi

- **Doğrulandı:** export 0x1021ddf0 factory'si vtable 0x10434258'i kurar;
  Use +0x104=0x1021da10, KeyValue +0x10=0x102205d0.
- KeyValue 0x102205d0..0x102206d3 case-sensitive karşılaştırmalarla image
  string'leri m_iAffected (0x104343f0), weapons_list (0x104343fc),
  weapons_list_mode (0x1043440c) alanlarını yazar. Ofsetler yalnız i386
  kanıtıdır; yeni C++ alan düzenine kopyalanmadı.
- Use 0x1021da10..0x1021db17: activator oyuncuysa seçilir; değilse rules
  IsDeathmatch false iken index 1 fallback'i kullanılır. m_iAffected=1
  tüm oyuncuları, =2 seçili oyuncu dışındakileri, diğer değerler yalnız
  seçili oyuncuyu etkiler. Null seçili + mode 2 bütün geçerli oyunculara gider.
  Yerel fallback ayrıca IsPlayer tipini kontrol ederek NPC cast'ini engeller.
- Mode dalı çağrı başında seçilir. Local affected değeri kullanılır; bir
  oyuncunun strip callback'i entity key'ini değiştirse de dış çağrı başka
  moda dönüşmez. Entity callback sırasında silinirse all-player dağıtım durur.
- Full-strip helper 0x1021db47..0x1021db70 weapons_list yokken flag bit 0'ı
  ilk RemoveAllItems argümanına, bit 1'i ikinci argümana gönderir. Yerel API
  tek parametrelidir; bu dilim yalnız **flag 1 removeSuit** davranışını portlar.
  İkinci bayrağın tüm anlamı/sözleşmesi burada tamamlandı sayılmaz.
- Selective yol 0x1021db75..0x1021dde4 image ';' delimiter'ı ile listeyi
  parçalayıp include/exclude yollarına gider. Bu ilk dilimde **portlanmadı**;
  sonraki uygulama ve kanıt F049/F050'dedir.
  Yerelde nonempty weapons_list açık developer uyarısıyla destek dışıdır;
  yanlışlıkla RemoveAllItems'e düşüp bütün silahları silmez. Bu bir
  tamamlanmış no-op implementasyonu değil açık uyumluluk sınırıdır.
- Üç key alanı yerel save descriptor'ına eklendi. Field-copy fixture
  mode/list alanlarının korunmasını ve hata dönüşlerini test eder;
  orijinal save binary uyumluluğu veya tam CSave byte roundtrip'i değildir.

## F047 — Ortak güvenli integer parser

Map-rule ParseRuleInteger aynı davranışla UTIL_ParseInteger adıyla util.cpp/
util.h'ye taşındı. Yeni strip mode key'leri aynı yardımcıyı kullanır. strtol,
ERANGE, INT_MIN/MAX, boş/suffix/whitespace ve unsigned-char isspace denetimi
korundu. Yeni bir parser framework, client heuristic'i veya konsol komutu yok.
Equipment/map-rule fixture'ları gerçek ortak helper'a geçirildi; malformed
girdinin orijinal atoi prefix davranışına eşitliği iddia edilmez.

## F048 — Yerleşik pistol Drop'unun ertelenmiş kaldırılması

- **Doğrulandı:** weapon_9mmhandgun export 0x1017dcb0 → 0x1018ba40 factory;
  0x1018baff vtable=0x10418968. +0x1ac entry=0x102a8f40, böylece
  F045'teki liste virtual çağrısı bu örnekte Drop'a bağlanır.
- 0x102a8f40..0x102a8f7f bir durum byte'ını +0x1b8'de 1 yapar,
  touch alanını temizler, think=0x10250ff0 ve nextthink=time+0.1 ayarlar.
  Delay double sabiti 0x104af570'ten snapshot'a okunur. Aynı çağrıda
  C++ nesnesini free etmez; state byte'ının bütün anlamı henüz çözülmedi.
- Yerel CBasePlayerItem::Drop da SUB_Remove'u time+0.1'e erteler; mevcut
  bu gövde değiştirilmedi. Bu tek vtable örneği tüm built-in/custom Drop
  override'larının davranışının veya script lifecycle'ının kanıtı değildir.

Yeni runtime fixture gerçek RemoveAllItems/CStripWeapons/EHANDLE/parser/
validity ve save macro'larını kullanır; autoaim/weapon/tank/satchel/HUD
backend'leri engine sınırı mock'larıdır. Orijinal binary çalıştırılmadı.

## F049 — Seçici strip listesi ve classname eşleştirmesi

Kanıt aynı pinned server.dll hash'ine aittir; adresler başka sürümden alınmadı.

- **Doğrulandı:** 0x1021db75..0x1021dde4, `;` delimiter 0x104a8b24 ve
  tokenizer 0x1026c0c0 kullanır. En çok 0x100 isim, her isim için 0x80-byte
  tampon vardır. 0x100d8920 copy helper önce tamponu sıfırlar, uzun kaynakta
  boyut-1 kopyalar: anlamlı isim en çok 127 byte'tır. Tokenizer kendi giriş
  kopyasını kullanır; boş delimiter aralıkları isim üretmez, trim yapılmaz.
- Mode 0 her token için 0x10201410 sahip olunan ilk classname eşleşmesini
  bulur ve player virtual +0x94 çağırır. Duplicate token ayrı kaldırmadır.
  Mode 1 envanterde 0x1011c410 ile alınan gerçek classname'i byte-byte
  karşılaştırır; eşleşmeyen item için aynı kaldırma çağrısı yapılır. Mod 0/1
  dışındaki dal hiçbir item kaldırmaz. Bu HUD adı veya dış silah alias tablosu
  değildir; büyük/küçük harf duyarlıdır, wildcard anlamı yoktur.
- Yerel parser aynı sınırları engine string ID + offset/uzunluk tanımlarıyla
  uygular; 32 KiB isim dizisi veya heap klonu oluşturmaz. Callback sırasında
  entity key'i değişse de başta alınan string ID/mod korunur. Exclude her
  başarılı kaldırma ardından güncel listeyi yeniden tarar; eski next pointer
  callback sonrasına taşınmaz. Taramalar engine maxEntities ile sınırlıdır.

## F050 — RemovePlayerItem, DestroyItem ve seçici cleanup

- **Doğrulandı:** pinned player vtable 0x103faef0 +0x94 = 0x10200800.
  0x10200800..0x102009b6 active karşılaştırması, ResetAutoaim 0x102044f0,
  Holster virtual +0x1f0, model/active temizliği, slot virtual +0x220 ve
  bağlı liste unlink işlemini içerir. Burada item Kill/Drop çağrısı yoktur;
  selective helper da bu çağrıdan sonra ayrı Kill yapmaz.
- Yerel genel RemovePlayerItem **item'ı öldürmez**; weaponbox transferlerinin
  kullandığı sözleşme korunur. Ek güvenlik olarak slot/üyelik callback öncesi
  denetlenir, player/item handle'ları dönüşte doğrulanır, link yeniden bulunur.
  Holster başka active seçerse onun modeli/active'ı sıfırlanmaz. Döngüsel
  listeler maxEntities bütçesiyle durur; baştan dangling link kurtarılmaz.
- **Yerel güvenlik tercihi, binary birebirliği değil:** seçici strip ayrılan
  item'ın owner/next alanını temizleyip mevcut deferred Kill yoluna verir.
  Başka oyuncuya aktarılmış item öldürülmez. Legacy bit ancak aynı ID'li item
  kalmadığında temizlenir; id>=WEAPON_SUIT ve negatif değerlerde shift yoktur.
  Ammo/suit/train topluca sıfırlanmaz. Geniş ID sahiplik altyapısı ayrıca açık.
- DestroyItem eskiden RemovePlayerItem(false) dönüşünde kendisine kayıtsız
  Kill çağırıyordu. Yerelde item callback sırasında delete/reuse edilmişse
  bu son erişim artık yapılmaz. DestroyItem'ın orijinal fonksiyon eşitliği
  bu güvenlik düzeltmesiyle doğrulanmış sayılmaz.

Fixture gerçek parser/strip/RemovePlayerItem/DestroyItem/EHANDLE gövdelerini
çalıştırır; weapon hook'ları, Kill zamanlayıcısı ve engine mesajları mock'tur.
Orijinal oyun veya gerçek harita üzerinde davranış eşitliği test edilmedi.

## F051 — Boş default loadout dalında fazladan HL mühimmatı

- **Doğrulandı:** aynı pinned server.dll'de 0x10118b0b..0x10118b2d context
  head boşken weapon_crowbar / weapon_9mmhandgun için iki GiveNamedItem çağrısı
  yapıp ortak çıkışa gider. Bu dalda ayrı GiveAmmo(68) yoktur. Silahın pickup
  default mühimmatı ayrı mekaniktir; sıfır toplam mühimmat anlamına gelmez.
- Yerelde CHalfLifeMultiplay::PlayerSpawn hâlâ HL'den kalan ek 68 adet 9mm
  veriyordu. Ek mühimmat yalnız non-coop HL yolu için korundu; co-op fallback
  artık iki item dışında ayrıca 68 mermi üretmez. Map-context üreticisi
  henüz yoktur; bu düzeltme bütün Sven loadout politikasını tamamlamaz.
- Fixture her iki game mode için item sırasını, ekstra ammo farkını, suit
  ve auto-switch geri yüklemesini test eder. Callback deletion testinin ammo
  aşaması non-coop yoluna taşındı; co-op Give sınırları korunur. Item pickup
  backend'i mock'tur; gerçek mermi sayıları canlı testte ayrıca karşılaştırılır.

## F052 — Map/config context'in üreticisi ve kayıt şeması

Bu bölüm **araştırma**, parser'ın yerelde uygulanmış olduğu iddiası değil.
Kanıt yine başlangıç SHA-256 kimlikli server.dll'dir.

- 0x1012d6d0 global 0x104f92a4 servis pointer'ını döndürür. 0x1012dc00..
  0x1012dccb map adından 0x103fe4cc = maps/%s.cfg yolunu üretir; context
  reader 0x101188c0 ile nesne oluşturulur, başarılı dosya flag'i +4 ise
  0x101195e0 ile server ayarları uygulanır ve nesne servis +0x40c'de tutulur.
  Bunlar yalnız i386 kanıt ofsetleridir; C++ yapısına aktarılmadı.
- 0x1012dcd0..0x1012dd59 default_map_settings.cfg'yi aynı reader ile okur,
  başarılıysa server-settings yolunu çalıştırır ve context'i serbest bırakır.
  0x101df024 default-settings çağrısı, 0x101df099 map-context çağrısından
  öncedir. Dolayısıyla default dosya oyuncu loadout listesinin doğrudan kalıcı
  yedeği gibi davranıyor diye varsayılamaz. Skill yolu maps/%s_skl.cfg'dir;
  onun ayrıntılı yürütme sırası ayrıca açık tutuldu.
- Reader 0x101188c0..0x10118a10, 512-byte satır tamponu, # / // yorum
  ayırımı ve kayıt başına 0x101186b0 çağrısı kullanır. Line parser 0x101186b0..
  0x101188aa: CR/LF sonlandırma, boşluk/tab ayırma ve çift tırnakla gruplanan
  altı adet 64-byte alan üretir; append sırası korunur. Orijinalin fazla alan
  ve fazla uzun token girdisinde güvenli olduğu buradan çıkarılmaz. Yerel
  parser yazılırken bu sınırlar güvenli biçimde denetlenmelidir.
- Classifier 0x101184d7..0x10118552 iki null-terminated isim tablosunu dolaşır:
  0x104e0d40'da **49 player kayıt adı**, 0x104e0e08'de **48 server kayıt adı**.
  starthealth/startarmor/maxhealth/maxarmor/nosuit ilk tabloda yer alır.
  Tam listeler snapshot'a image'dan okunur; dış custom weapon eşleme tablosu
  olarak üretim koduna hardcode edilmedi.

Açık: kayıtların enable/parametre bayrakları, whitelist dışı girdiler,
server command/cvar güvenlik politikası, tam ammo/alias tablosu, config
yenileme/save/restore ve context'in harita sonunda sahiplik/temizliği.
Bu bağımlılıklar kapanmadan SERVER_COMMAND ile tüm dosyayı exec etmek veya
ikinci, tahmine dayalı config framework'ü eklemek tercih edilmedi.

## F053 — Güvenli map-config reader ve sahiplik

F052'deki araştırmanın **player-loadout altkümesi** şimdi CSvenMapConfig ile
uygulandı. Map adı maps/<map>.cfg altında çözülür; slash/backslash/colon,
kontrol karakteri, `..` ve path truncation reddedilir. Dosya bir kere rules
oluşturulurken okunur; Think/oyuncu başına tekrar dosya taraması yapılmaz.

- Altı alan, alan başına en çok 63 byte + NUL, whitespace/tab/quote, CRLF ve
  # / // yorum ayrımı korunur. Referanstaki yorum taraması quote öncesidir;
  bu yüzden yorum işaretlerinin tırnak içine alınması onları escape etmez.
- **Yerel güvenlik politikası, referans limiti değil:** 1 MiB dosya ve 1024
  kayıt bütçesi vardır. FileSize callback'i varsa büyük dosya yüklenmeden
  elenir; LoadFile dönüş boyutu da denetlenir. Callback yoksa ilk allocation'ın
  büyüklüğünü denetleme imkânı yoktur; sonradan kontrol bu sınırı gizlemez.
  Gömülü NUL, taşan token/alan ve uzun satır reddedilir; uzun satırın kuyruğu
  yeni komut gibi okunmaz. Kayıt bütçesi aşılırsa kısmi liste yayımlanmaz.
- Kayıtlar immutable shared snapshot'tır. Spawn başına tüm listeyi kopyalama
  veya dosya yükleme yoktur. Callback config'i yenilese/rules'u silse bile
  o Apply çağrısının listesi yaşar. ServerDeactivate listeyi bırakır; yeni
  rules/map yeni dosyayı yükler. Bu yerel ömür politikasıdır; orijinal save
  veya config reload komutlarıyla birebirlik henüz doğrulanmadı.

## F054 — Player-loadout dispatcher'ın uygulanmış altkümesi

Pinned server.dll 0x101184d7..0x101185ce kayıt byte +0x24'ün enable maskesi
değil **player kaydı sınıflandırması** olduğunu gösterir. +0x25 server,
+0x26 sk_ prefix, +0x27 ise sınıflandırılamayan kayıttır. weapon_/ammo_/item_
prefix'leri whitelist dışında da player dalına alınır. Karşılaştırma helper'ı
0x10118680..0x101186ac aynı case-insensitive karşılaştırmayı kullanır.

Uygulananlar:

- Boş/missing map context: crowbar ve handgun fallback. Dolu fakat yalnız
  server/skill satırlı context'te bu fallback verilmez; referansın head-empty
  ayrımı korunur. Default-map-settings dosyası player listesiyle birleştirilmez.
- game_player_equip default gate'inden geçen co-op spawn bu listeyi kullanır.
  Non-coop HL yolu değişmez. Health/max_health pozitif integer kayıtları,
  normal 1–100 startarmor, nosuit sahiplik biti ve item_longjump physinfo'su
  desteklenir. Numeric parse yerel strict helper'dır; atoi suffix/overflow
  davranışı taşınmadı. Suit'in bütün HUD/voice etkileri tamamlandı sayılmaz.
- 0x10118d86..0x10118e01 glock→handgun, uziakimbo→iki Uzi ve desert_eagle→
  eagle alias yollarını gösterir. MP5/9mmar→weapon_9mmAR doğrudan dispatch
  dalı 0x1011959f..0x101195ad'dedir. Bunlar yerleşik alias'lardır; dış mod
  silah adları eşleme tablosuna eklenmedi. Diğer prefix isimleri normal
  GiveNamedItem/factory yolundan geçer; count silah kopyası sayılmaz.
- Snapshot'taki 11 ammo dalı ad/miktar/üst sınır ve kısa talimat aralıklarıyla
  doğrulanır: 9mm clip/box, 357, buckshot, bolts, 556, ARgrenades, rockets,
  uranium, m40a1, sporeclip. Repeat en az 1; her başarılı GiveAmmo'nun mesaj
  granülerliği korunur. Ammo slotu kayıtlı değilse developer uyarısıyla
  verilmez. Dolu/ilerlemeyen/negatif ammo state'inde döngü kesilir; INT_MAX
  count dolu kapasitede milyarlarca etkisiz çağrıya dönüşmez.

**Açık ve çalışıyor sayılmayanlar:** server/skill satırlarının yürütülmesi,
default_map_settings.cfg ayarları, mp_nomedkit/medkit backend'i, maxarmor ve
100 üstü armor, ammo_9mmAR'nin 30/50 dalı. İlgili ayarlar developer seviyesinde
bildirilir. 0x10119573..0x1011958c global service 0x10339b50 sonucu ile 30/50
seçer; 0x10101fe0 servis +0x10 == 1 kontrolüdür. Bu dilimde o servis state'inin
anlamı kanıtlanmadığı için doğrudan weaponmode_mp5 olduğu iddia edilmez.
Native Sven silah/factory'lerinin çoğu hâlâ yoktur; config'te adlarının
okunması silahların portlanmış olduğu anlamına gelmez. Orijinal 0x5000/0x4000
item flag kombinasyonlarının tamamı kopyalanmadı; yerel GiveNamedItem'ın
SF_NORESPAWN/Touch sözleşmesi kullanılır. AngelScript henüz eklenmedi.

## F055 — Config precache / registry güvenlik sınırı

Yerel world W_Precache sonrasında rules'a PrecacheMapEquipment çağrısı yapar.
Co-op config'inin item isimleri alias sonrası tekilleştirilir; gerçek weapon
prefix'leri mevcut UTIL_PrecacheOtherWeapon ile metadata/ammo registry'ye,
diğer item/ammo entity'leri UTIL_PrecacheOther yoluna gider. Sayısal ammo
komutları entity sayılmaz. Config'te ad okunması tek başına kaynak yüklenmiş
sayılmaz; olmayan factory mevcut hata yoluyla görünür olur.

UTIL_PrecacheOtherWeapon artık classname'i engine string havuzuna alır;
Precache/GetItemInfo callback dönüşlerinde handle/serial/identity denetler.
Metadata ID'si 1..MAX_WEAPONS-1 dışındaysa array'e yazmaz ve kayıt hatasını
developer seviyesinde bildirir. Böylece config kaynaklı yeni factory'ler
unchecked ID ile tabloyu bozamaz. Bu helper gerçek weapon factory sözleşmesini
varsayar; weapon_ adı altında rastgele C++ sınıfı kaydetme veya tüm script/plugin
ABI güvenliği sağlanmış değildir. Tam ammo registry kapasite politikası açık.

F055 yerel safety/resource sahipliği iyileştirmesidir; orijinalin precache
callback iç güvenlik kodu aynı olduğu iddia edilmez. Runtime fixture engine,
dosya yükleyici ve weapon callback backend'lerini mock'lar; orijinal binary
burada çalıştırılmadı.

## F056 — Default/map sunucu ayarlarının kontrollü uygulanması

Pinned server.dll `0x101195e0..0x1011aacb` sunucu ayar yazıcısı;
`0x101df024/0x101df099/0x101df0af/0x101df0bb` çağrıları sırasıyla default,
map, global skill ve map skill bağlamlarını uygular. Başarılı yüklenen server
bağlamında sv_allowdownload ve sv_send_resources 1 yapılır. Gravity dalı
`0x101199fb..0x10119a4c` tam sayıyı 1..32767 aralığına sıkıştırır.
Diğer düz integer dallar ve isimleri snapshot'ta tutulur. Güven: doğrulandı
(statik Windows analizi); oyun üzerinde karşılaştırılmadı.

Yerel Initialize aynı sırayı kullanır. Gravity dahil 28 isimlik dar whitelist
yalnız mevcut kayıtlı cvar'lara yazar; eksik backend için sahte cvar oluşturmaz.
Default dosyanın oyuncu ekipmanı map loadout'una sızmaz. Yeni reader arbitrary
exec/komut çalıştırmaz; malformed/sonekli/taşan integer reddi güvenlik tercihidir.
Bir cvar'ın ayarlanabilmesi ilgili bütün mekaniğin portlandığı anlamına gelmez.
forcerespawn, nextmap, alias/bit birleşimleri, survival ve diğer özel dallar açık.

## F057 — Skill dosyası sırası ve HLSDK uyarlaması

Pinned server.dll `0x104e2790` cvar yapısında skillcfgfile, varsayılan skill.cfg,
flags 0x104 bulunur. Global loader `0x1012da70..0x1012db53`, map loader
`0x1012d980..0x1012da60` maps/<map>_skl.cfg yolunu kullanır. Yazıcı
`0x1011aaf0..0x1011ac86` başarılı bağlamda skill=2 seçer; sk_ kayıtlarını
float olarak uygular. Tam ad kayıtlı değilse seçili difficulty son ekini
çıkararak kayıtlı taban ada geçer. Güven: doğrulandı (statik).

Yerelde skillcfgfile kaydedildi. Sven'in unsuffixed skill backend'i yerine
HLSDK'nın 1/2/3 cvar'ları bulunduğu için taban adlar mevcut ikinci-seviye
cvar'a uyarlanır; 1/3 kayıtları ikinci-seviye kardeşi varsa onu ezmez.
Kayıtlı exact ad ve seçili suffix -> taban yolu korunur. Bu, bütün karma custom
registry veya sonradan difficulty değiştirme davranışı için eşitlik iddiası değil.
NaN/Inf, taşma ve sayı sonuna ek komut reddedilir. Eksik dosya önceki cvar
değerlerini kendiliğinden sıfırlamaz. Global/mapskill bağlamları oyuncuya verilmez.

Önemli sınır: eski GameDLLInit içindeki exec skill.cfg yolu kaldırılmadı.
Yeni kontrollü reader komut çalıştırmaz; bütün eski startup CFG yürütmesinin
güvenli reader'a dönüştüğü iddia edilmez. Reload/save ve kalan P9 kapsamı açık.

## F058 — ammo_9mmAR ve nosuit ek çağrısı

Pinned server.dll `0x1011956e..0x10119591` ammo_9mmAR için 9MM/max250,
normal 30 ve classic 50 seçer. `0x10339b50` accessor'ı, `0x10101fe0` ile
servis state+0x10==1 kontrolüne gider; servis mp_classic_mode ile ilişkilidir.
Think `0x10101f20..0x10101f94` state'i ayrıca günceller. Güven: statik
çağrı yolu doğrulandı; gerçek oyun geçiş zamanlaması test edilmedi.

Yerelde on ikinci ammo dispatch eklendi: varsayılan 30; ancak zaten kayıtlı
mp_classic_mode tam 1 ise 50. Yeni cvar veya sahte classic controller eklenmedi.
Orijinalin latched state geçişiyle anlık cvar aynı olmayabilir; tam controller
portu açık, bu dal sınırlı uyarlamadır.

nosuit sonrası `0x101191a1..0x101191c0` çağrısı `0x101fd500` üzerinden
`0x101fd630` yoluna gider; kullanılan mesaj globali 0x104fa324 ScoreInfo'dur.
Bu, körlemesine HUD hide mask ekleme gerekçesi değildir. İlişki/classification
ScoreInfo yan etkisi, extended armor/maxarmor ve medkit halen açık tutuldu.
## F059 — startarmor/maxarmor ve spawn tavanı

Pinned server.dll (başlangıç SHA-256 aynı) `0x10119098..0x1011919d`:
startarmor pozitif integer'ı entvars+0x1bc'ye yazar; 100'ün üzerindeyse
entvars+0x1b8 tavanını da yükseltir. maxarmor pozitif integer'ı yalnız tavana
yazar; mevcut armor'u aşağı çekmez. Kayıt sırası önemlidir. PlayerSpawn
`0x101f7e19/0x101f7e26` armor=0 ve tavan=100 ile başlar. HLSDK entvars'ta
alanlar armorvalue/armortype'tır; uygulama i386 offset kullanmaz.
Durum: statik çağrı/alan sözleşmesi **doğrulandı**, canlı oyun testi yok.

Yerelde Spawn armortype=100 sıfırlar; config startarmor/maxarmor 1..32767
aralığında uygulanır. 32767 **orijinal oyun limiti olduğu iddiası değildir**:
mevcut Battery kaydı iki byte ve çalışan client READ_SHORT kullanır. Daha büyük
config değerleri developer uyarısıyla uygulanmaz; byte sayısı veya okuyucu
tahminen değiştirilmedi. Bu genişletilmiş zırhın sınırlı altkümesidir.
GetArmorCapacity, geçersiz/NaN/Inf veya destek sınırı dışı alan için 100 döndürür;
bu yerel güvenlik politikasıdır, orijinalin bozuk girdi davranışı değildir.
armortype mevcut entvars FIELD_FLOAT save tanımında var; yeni private offset yok.

## F060 — Batarya normal armor kapasite yolu

Pinned server.dll item_battery factory `0x101b4760` vtable 0x10424928 seçer;
MyTouch slot+0x19c -> `0x101c7720`. Bu yol armorvalue/armortype karşılaştırır
ve player virtual+0x5c -> `0x101fae20` çağırır. Çağrı `0x10120c10` üzerinden
`0x100fe080..0x100fe124` ortak armor helper'ına gider. Normal pozitif grant
tavana ulaşmışsa başarısızdır; toplam tavanı aşarsa tavana indirilir.
Durum: normal kapasite yolu statik **doğrulandı**.

Yerel batarya pickup'ında sabit 100 tavanı oyuncunun GetArmorCapacity değeriyle
değiştirildi. Ölü oyuncu/suit gate, pickup mesajı, skill miktarı ve suit raporu
mevcut yolda kaldı. Mevcut armor yeni tavandan yüksekse pickup armor'u azaltmaz.
Orijinaldeki item özel miktar/flag ve genel TakeArmor override/negatif grant API'si
bu değişiklikle portlanmış sayılmaz; sadece normal batarya kapasite yolu uygulandı.

## F061 — func_recharge armor kapasitesi

Pinned server.dll func_recharge factory `0x102a0050` vtable 0x1044d13c;
deny virtual+0x1a4 -> `0x102a1fd0..0x102a2063`, suit biti ve juice kontrolünden
sonra armorvalue >= armortype durumunu reddeder. Normal grant virtual+0x1a8
`0x102a0000..0x102a0028` player'ın armor virtual yoluna gider.
Durum: kapasite karşılaştırması statik **doğrulandı**; tüm charger ailesi değil.

Yerel charger'ın deny ve grant tarafları aynı GetArmorCapacity kullanır;
fractional kalan kapasitede son 1'lik grant taşmaz, dolu/overfilled oyuncuda
juice tüketilmez. Legacy chargerfix seçeneği korunur; kapalı olsa dahi grant
tavanı aşmaz. 0.1 saniye grant aralığı, ses ve recharge zamanlaması değiştirilmedi.
Native charger özel hedef/başlangıç-miktarı/diğer flag'ler halen ayrı kapsamdır.
## F062 — Co-op skill değerlerinin deathmatch sabitleriyle ezilmesi

Pinned server.dll `0x102a21b0..0x102a21b9` armor charger kapasitesini
0x104e3bd8'den okur. Bu adres cvar değer alanıdır; cvar yapısının name pointer'ı
0x10414fb4 -> sk_suitcharger'dır. Batarya Touch yolu 0x104e3bec değerini
kullanır; aynı çözümleme sk_battery adını verir. Cvar isimleri ve bounded
disassembly snapshot'a eklendi. Güven: bu iki tüketici için statik doğrulandı.
Orijinal oyun üzerinde gerçek skill CFG testi yapılmadı.

Yerel CGameRules::RefreshSkillData doğru skill cvar'larını okuduktan sonra
CHalfLifeMultiplay::RefreshSkillData HL deathmatch sabitlerini koşulsuz
yazıyordu: örneğin sk_suitcharger2 sonucu tekrar 30 oluyordu. Böylece önceki
config yükleyicinin bazı sonuçları kullanım öncesi kayboluyordu. Co-op artık
base skill yüklemesinden sonra döner; non-coop deathmatch sabitleri korunur.
Bu, bütün Sven silah/NPC skill şemasının eşitlendiği anlamına gelmez; HLSDK
base alanları ve örneğin sabit hornet değeri hâlâ kendi kapsamlarıyla sınırlıdır.

Yeni fixture gerçek skilldata_t, GetSkillCvar ve iki RefreshSkillData gövdesini
çalıştırır. Tüm eşleşen GetSkillCvar alanlarının co-op'ta korunması, deathmatch
override'ları, yeniden co-op refresh ve difficulty clamp sınanır. Cvar backend'i
mock'tur; dosya yükleyici ile gerçek harita üzerinde uçtan uca karşılaştırma yok.

## F063 — Medkit registry ve metadata: araştırma, uygulama değil

Pinned server.dll weapon_medkit factory 0x101c6b80 vtable 0x10428fd0 seçer;
ammo_medkit factory 0x101c6c30'dur. Table çözümlemesi Spawn=0x101c5710,
Precache=0x101c5780, GetItemInfo=0x101c5840, Deploy=0x101c58c0,
PrimaryAttack=0x101c5990, SecondaryAttack=0x101c5f90, Idle=0x101c58f0
adreslerini verir. Bunlar yerel C++ vtable offset'lerine kopyalanmaz.

GetItemInfo ammo adı health, max100, ammo entity adı ammo_medkit,
slot0/position2, ID18, clip -1, flags0x80 ve weight -5 yazar. Ammo factory
başlangıcı grant10/max100 değerlerini kurar. Spawn default miktarı50 seçer
ve classic accessor sonucuna göre models/hlclassic/w_pmedkit.mdl veya
models/w_pmedkit.mdl yolunu kullanır. Factory/Spawn/ItemInfo aralıkları ve
metadata isimleri snapshot/statik teste eklendi. Güven: bu sınırlı registry
ve metadata sözleşmesi statik doğrulandı; heal/revive algoritması çözülmedi.

Yerelde weapon_medkit/ammo_medkit sunucu factory'si hâlâ yok. item_healthkit
varlığı taşınabilir medkit olduğu anlamına gelmez. Spawn'a işlevsiz medkit
verme veya no-op attack/revive kaydetme yapılmadı. Sonraki dikey dilim için
hedef seçimi/mesafe, relationship, ammo yenilenmesi, heal zamanlaması ve
revive yaşam döngüsü bağımlılıkları ayrı çözülmelidir; henüz tamamlandı sayılmaz.
## F064 — Vital pickup healthcap alanı ve kalıcılık

Pinned server.dll `0x101c74c0..0x101c7523` healthcap adını (0x104246e4)
case-sensitive karşılaştırır, atoi sonucu sınıf+0x150'ye yazılır. Healthkit
vtable0x10424544 ve battery vtable0x10424928 aynı KeyValue metodunu kullanır.
Healthkit MyTouch `0x101c7530` ve battery MyTouch `0x101c7720` bu alanı
üçüncü grant argümanı olarak iletir. Güven: statik doğrulandı.

Yerelde yalnız bu iki vital pickup CItemVital ortak sınıfına alındı. Integer
healthcap alanı varsayılan0; bozuk/taşan girdiler eski değeri koruyup developer
uyarısı verir. Null KeyValue girdisi güvenle reddedilir. Save/Restore kendi
FIELD_INTEGER kaydını ve base hata propagasyonunu kullanır. Orijinal save
dosyalarının ikili uyumluluğu veya native private offset eşitliği iddia edilmez.

## F065 — Health pickup miktarı ve geçici tavan

Pinned HealthKitTouch `0x101c7530..0x101c7658` item pev->health pozitifse onu,
aksi halde sk_healthkit değerini kullanır. `0x100fdf90..0x100fe080` ortak
health helper pozitif grant için healthcap!=0 olduğunda geçici tavana bakar;
normal max_health alanını değiştirmez. cap0 normal max_health kullanır.
Player, takedamage0 olsa da IsAlive koşuluyla health alabilir. Native amount0,
tavanın altında sıfır artışla başarılı olabilir. Güven: bu dallar statik doğrulandı.

Yerel TakeHealthWithLimit yalnız bu nonnegative pickup yoludur: mevcut
TakeHealth virtual ABI'sı ve damage-bit tedavi yolu değiştirilmedi. Dead/health0
oyuncu revive edilmez. NaN/Inf ve negatif miktar reddi yerel güvenlik politikası;
orijinalin negatif grant ile hasar/ölüm davranışı henüz uygulanmadı.

Healthkit MyTouch'ın eski kendi Respawn/Remove dalı kaldırıldı. Bu dal ItemTouch
tarafından tekrar yürütülüyor, ayrıca GR_ITEM_RESPAWN_NO enum'u da truthy
olduğundan gereksiz respawn planlayabiliyordu. Yerel yaşam döngüsünün tek sahibi
artık CItem::ItemTouch'tır. Native cleanup/target ayrıntılarının bütün özel
item sınıflarında aynı sırayla portlandığı iddia edilmez.

## F066 — Armor pickup miktarı ve geçici tavan

BatteryTouch item pev->health pozitifse onu, yoksa sk_battery değerini seçer.
Player `0x101fae20` suit bitini kontrol ederek `0x10120c10` ve
`0x100fe080..0x100fe124` yoluna gider. Geçici cap!=0 dalı mevcut armortype
alanını değiştirmez; mevcut armor cap üzerinde ise küçültmez. Güven: statik.

Yerel GiveArmor bu nonnegative/suitsiz-olmayan/canlı pickup altkümesini paylaşır.
Özel miktar, sıfır grant ve healthcap uygulanır; normal kapasite getter'ı korunur.
32767 üstü geçici armor cap desteklenmez; Spawn developer uyarısı verir ve
grant başarısız olur. Bu sınır mevcut signed SHORT HUD yoluna aittir, orijinal
gameplay limiti değildir. Genel native TakeArmor API'si/negatif grant ve
diğer entity türleri bu helper ile tamamlanmış sayılmaz.

## F067 — Vital pickup model seçimi

Healthkit Precache `0x101c7b10..0x101c7b5f`, battery Precache
`0x101c7bf0..0x101c7c3f`: pev->model varsa onu precache eder; yoksa classic
accessor sonucuna göre modern/hlclassic modelini seçer. İsimler ve bu aralıklar
snapshot'tadır. Yerel Spawn/Precache aynı PickupModel yardımcısını kullanır;
haritadaki model adı artık varsayılanla ezilmez. Model verisi sprite veya
silah sahipliği olarak yorumlanmaz; normal engine resource yolu kullanılır.

Classic seçimi halen yalnız mevcut mp_classic_mode cvar'ı tam1 ise etkin olan
F058 uyarlamasıdır. Native latched classic controller'ın zamanlaması burada
portlanmadı. Özel skin/body/bbox/spawnflag/sequence seçeneklerinin tamamı açık.

## F068 — ItemTouch callback ömrü ve yeniden giriş

Native pickup dispatch `0x101b0bf0..0x101b0d05` MyTouch başarılı olunca
Touch/Use callback'lerini temizleyip target ve rules bildirimlerine gider.
Native item sınıflarının cleanup politikaları da ayrı dallara sahiptir.
Yerelde HLSDK ortak ItemTouch çerçevesi korundu, native özel item flag veya
script hook'ları varmış gibi no-op katman eklenmedi.

Stack EHANDLE ve serial/private-data/FL_KILLME denetimi; IsPlayer, CanHaveItem,
MyTouch, target, PlayerGotItem ve respawn-policy dönüşlerinde uygulanır.
İşlem-sürüyor bayrağı yeniden girişte ikinci grant'i engeller; başarısız pickup
ve izin reddi sonraki meşru denemeyi engellemez. Grant sonrası player yok
olursa item yeniden dağıtılmak yerine tüketilir. MyTouch öncesi player yok
olursa item tekrar kullanılabilir. Bu rollback/transaction'ın bütün plugin
ABI'larını veya zaten dangling bir giriş pointer'ını düzelttiği iddia edilmez.

## F069 — Respawn/materialize/restore ömür sınırı

Yerel Respawn, rules spot/time ve origin-link callback'leri sonrasında item
kimliğini tekrar kontrol eder. Materialize ses callback'i sonrasında item
silinmişse alanlara yazmaz. Gizli respawn süresinde pickup-in-progress bayrağı
yeniden grant'i engeller; Materialize tamamlanınca tekrar açılır. Restore bu
geçici bayrağı sıfırlar; dosyaya lock durumu yazılmaz. Bunlar yerel lifetime
iyileştirmeleridir; orijinal binary'nin aynı guard uygulamasına sahip olduğu
iddia edilmez. Respawn/ses aralıkları ve ortak rule enum değerleri değiştirilmedi.

## F070 — Medkit primary heal altkümesi

Pinned server.dll: `0x101c5990..0x101c5f90`. **Doğrulandı (statik):**
skill değeri `0x104e38e0`, cvar kaydı `0x104e38d4`: `sk_plr_HpMedic`,
varsayılan `0`. GunPosition'dan 32 birim line trace, kaçırınca head hull(3).
Deneme aralığı 0.2 saniye; başarıda animasyon3, weapon volume128,
primary cooldown0.5 ve idle1 saniye. Normal canlı hedefte miktar skill,
eksik health ve reserve minimumudur; ammo tüketimi float miktarın integer
kısmıdır. Target TakeHealth damage bits `0x02000000`, owner geri-heal miktarı
tüketilen integer ammo'nun0.25 katıdır. `mp_disable_medkit_points == 0`
durumunda miktarın0.1 katı frags eklenir (`0x103f2e4c`).

Yerel CSvenMedkit bu normal heal yolunu uygular; player için mevcut güvenli
TakeHealthWithLimit, NPC için TakeHealth kullanılır. Native poison/special
monster flag'i ve o flag'in temizleme callback'leri henüz yoktur. Yerel relation
tablosu düşmanı reddeder; native genişletilmiş relation API eşitliği iddia
edilmez. Finite/ammo-index/owner EHANDLE denetimleri ve100'lük kapasiteye
göre güvenli integer dönüşümü eklendi. Reserve0 için efekt üretilmez; native
özel zero-amount dalları tam port sayılmaz. Static Windows bulguları gerçek
orijinal oynanış veya Linux iç fonksiyon karşılaştırması değildir.

F081 düzeltmesi: yukarıdaki "poison/special" etiketi doğrulanmış bir poison
özelliği değildi. Save descriptor karşılaştırması bunun PROVOKED hafızası ve
enemy handle cleanup olduğunu gösterdi; o dal artık aşağıda ayrı kaydedildi.

## F071 — Medkit registry/ammo ve deploy düzeltmesi

Native metadata: ID18, slot0/position2, health ammo100, no clip, flags128,
weight-5; başlangıç ammo50. ammo_medkit factory10 health verir.
Ammo model accessor `0x101c7420` modern/hlclassic w_pmedkit seçer;
sound accessor `0x101380e0` → `items/9mmclip1.wav`.
Yerel factories ve W_Precache kayıtları eklendi; map-config'in genel
GiveNamedItem fallback'i ammo_medkit'i de kullanabilir. Native doğrudan ammo
dispatch tablosunda bulunmadığı için yeni özel config dalı eklenmedi.

Önceki F063 giriş adı düzeltildi: vtable+0x1d0 (`0x101c58c0`) **Deploy değil,
AddToPlayer**; owner argümanı ve ortak kayıt/pickup yolu bunu gösteriyor.
Gerçek Deploy +0x1e8 (`0x101c64e0`) animasyon5 ve `trip` extension kullanıyor.
Holster +0x1f0 (`0x101c6550`) next-attack0.5 ve weaponmodel reset yapıyor.
Idle0/1 dağılımının eşiği double0.9 (`0x103f9ec0`), aralığı2 saniye.
Snapshot etiketleri ve yerel animasyonlar buna göre düzeltildi.

## F072 — Medkit regeneration ve prediction sınırı

`0x101c6650..0x101c674c`: frame süresiyle accumulator; aktif rate0.5,
holstered rate0.2, threshold1.5 olduğunda GiveAmmo(5,health,100), accumulator0.
Native aktif/taşınan item frame girişleri `0x101c65d0` ve `0x101c6640`.
Yerelde eşdeğer zaman tabanlı, taşınan silaha ait0.1 saniyelik Think kullanılır;
uzun aralıkta bir grant yapılır, sınırsız catch-up döngüsü yoktur. Aktiflik
son örnek noktasında değerlendirilir; native her-frame birebir zamanlama değil.
Owner identity/edict uyuşmazlığı veya ölümde Think durur; transferde accumulator
sıfırlanır. Owner handle/accumulator/time/classic seçim save alanları eklendi;
gerçek save dosyası roundtrip'i henüz denenmedi.

Mevcut client prediction registry'sinde ID18 medkit uygulaması yok. Yeni silah
UseDecrement=FALSE ile sunucu otoritelidir; cl_lw1 için gerçek prediction
uyumluluğu ilan edilmez. Client kodu değiştirilmedi, yeni usermessage yoktur.

## F073 — Revive henüz uygulanmadı

Secondary `0x101c5f90..0x101c64e0`:50 reserve,2 saniyelik charge, ayrı hedef
eligibility locator `0x101c6750`, target virtual+0x168/+0x16c çağrıları.
Player'ın +0x16c hedefi `0x101dc2d0`, arg0.5 ile nextthink=now+arg yapar:
**0.5 health oranı değil, gecikmedir.** Bu yüzden Spawn() çağrısıyla sahte
revive veya health50% tahmini eklenmedi. Corpse eligibility, delayed revival,
inventory/control/score koruma ve ölüm/charge iptali sonraki iştir.

Yerel secondary kısa deny sesi ve developer diagnostic verir; revive desteği
sayılmaz. Native varsayılan spawn medkit grant'i de bu eksikliği örtmek için
açılmadı. Manuel give/map loadout ile primary dilimi test edilebilir.

## F074 — Medkit secondary ve oyuncu hedef seçimi

Pinned Windows server.dll, statik analiz: `0x101c6750..0x101c6a84` locator
GunPosition'dan16 birim line/head-hull trace ve bitiş çevresinde64 birim
aday araması kullanır; relation>0 adayları reddedilir, vtable+0x164 eligibility
çağrılır. `0x101c5f90..0x101c64e0`: reserve>=50, anim2/frame1 ile2 saniye
charge; süre tamamlanınca hedef yeniden aranır, revive scheduling kabulü
sonrası50 ammo, anim3, heal/electric sesleri ve next-secondary2 saniye.
Yetersiz ammo1 saniye, başlangıç hedef reddi0.6, bitiş reddi0.5 saniyedir.
Player hedef için points gate açıksa5 frags eklenir (`0x103f2f8c`).

Yerel secondary artık gerçek **oyuncu revive** yoludur, önceki deny stub'ı
kaldırıldı. Release/idle, holster, deploy ve primary charge'ı iptal eder.
Tamamlamada ammo/owner yeniden doğrulanır; hedef kaçmış, dirilmiş, observer
olmuş veya silinmişse tüketim yapılmaz. Aynı hedefe ikinci pending işlem
kabul edilmez. İş player index aralığıyla sınırlıdır, geçici liste allocation'ı
yoktur. Ek line-of-sight kontrolü duvar arkasına diriltmeyi reddeder.

Bu native locator'ın tamamı değildir: NPC/corpse ailesi, native BSP hull
intersection yardımcısı ve sphere/bbox ayrıntıları açık. Yerelde yalnız
oyuncular taranır, corpse origin'in trace noktasına mesafesi kullanılır.
64-unit native immediate ve çağrı yolu snapshot'tadır; gerçek oynanışla
eşdeğer menzil/engel davranışı karşılaştırılmadı.

## F075 — Player delayed revival ve yaşam state'i

Native player vtable0x103faef0: eligibility+0x164→`0x10205c70`,
schedule+0x16c→`0x101dc2d0`, complete+0x1cc→`0x101f8830`,
restore-life+0x350→`0x101f8b80`. Eligibility dead/gib/Think ve EF_NODRAW
kontrollerine dayanır; player charge-start+0x168 (`0x10205ca0`) ret4 no-op'tur.
Schedule0.5 saniye gecikme verir. Restore-life sağlık=max-health*0.5,
minimum1 ve maximum max-health, deadflag0, takedamage2, solid3, movetype3,
air12, FOV/observer/HUD state temizliği yapar. Dolayısıyla **0.5 hem farklı
yerlerde bir gecikme hem de ayrı restore-life sabitinde health oranıdır**;
F073'te yalnız schedule argümanının oran olmadığı söylenmişti.

Yeni sven_revive.cpp yerel player işlemini Spawn() çağırmadan tamamlar:
puan/ölüm sayısı, max-health, armor ve halen mevcut inventory korunur;
harita loadout'u yeniden verilmez. HUD reset/health/armor/FOV/weapon güncellemesi
mevcut server yaşam döngüsünden gönderilir. Ölü/gibbed/disconnected/observer,
intermission, bozuk sağlık/konum ve ikinci pending işlem reddedilir.
Pending/start/retry zamanı save alanıdır; Spawn/Killed ve disconnect pending'i
iptal eder, disconnect eski Think'i durdurur.

Native space Think `0x101ca420..0x101ca800` engelleri itme/ayırma ve4 saniyelik
vazgeçme yolu içerir. Yerelde daha muhafazakâr standing→duck hull denemesi,
0.5 saniye ilk gecikme, en fazla10Hz deneme ve başlangıçtan4 saniyede iptal
vardır. Adayları zorla itme/teleport yoktur; iki hull de kapalıysa ölü kalır.
Link/view callback'lerinde kimlik/death-epoch ve yeniden ölüm guard'ları vardır.
Bu native unstuck algoritmasının birebir portu olarak sunulmaz.

**Önemli açık:** mevcut HLSDK PackDeadPlayerItems/deathcam politikası bazı
silahları önceden düşürüp kaldırır. Bu dilim onları kopyalayarak geri üretmez;
elde kalanı korumak, native co-op death inventory desteği demek değildir.
NPC revival/AI restoration, native death inventory ve script hook'ları açıktır.

## F076 — Medkit owner clock ve yeniden canlanma sonrası regen

Yerel PLAYER m_flNextAttack, CLIENT_WEAPONS derlemesinde countdown'dır;
UseDecrement=FALSE olan medkit'in kendi attack/idle alanları absolute clock'tur.
Önceki medkit Holster gpGlobals->time+0.5'i owner countdown'a yazıyordu:
uzun oturumda sonraki silahı gereksiz uzun kilitleyebilirdi. Artık owner alanı
UTIL_WeaponTimeBase()+0.5 kullanır; DefaultDeploy sonrası medkit idle alanı
gpGlobals->time+1 olarak normalize edilir. Dead owner için de Holster cleanup
yapılır. Bu yerel clock uyarlamasıdır; native i386 alanlarını aynen taşımaz.

Owner aynı kaldığı sürece ölümde regen duraklatılır, accumulator temizlenir;
sonraki revival'da aynı silah tekrar regen yapabilir. Detached/invalid owner
Think'i kapatır. F072'deki ölümde kalıcı Think durdurma bu nedenle değiştirildi.

## F077 — Default spawn medkit gate

Native `0x101e0239..0x101e0289`, default equipment/loadout dalından sonra
mp_nomedkit==0 ise weapon_medkit verir. Cvar kaydı0x104e2b3c, default pointer
0x104e2b40→`0.0`. Yerel co-op PlayerSpawn aynı addDefault dalında ve callback
handle doğrulamasıyla medkit verir. mp_nomedkit kaydı eklendi; deathmatch veya
default equipment'i bastıran game_player_equip dalına zorla medkit eklenmez.
Bu F073'te ertelenen grant'in oyuncu revive altkümesiyle açılmasıdır; tüm
medkit/NPC/prediction uyumluluğu ilanı değildir.

## F078 — Co-op ölüm envanteri: tümünü silmek yerine drop politikası

Kanıt: bu defterdeki SHA-256 ile sabitlenmiş server.dll; statik disassembly.
Rules vtable0x1042a9d0 +0xc0/0xc4 →0x101e12f0/0x101e1370.
mp_weapon_droprules0x104e2c2c ve mp_dropweapons0x104e2ed4 kayıtlarının
ikisi de default `1` değerindedir. Float'tan integer'a dönüşümle mod0 hiç,
mod1 aktif silah/ilgili reserve, mod2 tüm silahlar/pozitif reserve seçer.
Diğer modlar drop yapmaz; mp_dropweapons integer>=1 ayrıca gereklidir.
Rules fonksiyonlarındaki player context üzerinden no-drop override'ın anlamı
henüz doğrulanmadı; private offset yerel yapıya kopyalanmadı.

PlayerDeathThink0x10202df0 private+0x644 byte'ıyla işlenme durumunu tutar.
Wrapper0x10202ce0..0x10202da0 aktif silahın metadata flags0x80 durumunda
normal drop'u bastırabilir. Pack0x101fbf10..0x101fc1bb yalnız seçilen
silah/ammo'yu aktarır; blanket RemoveAllItems çağrısı yoktur. Aktif yol
0x102015b0 world-drop yardımcısını çağırır; diğer yol weaponbox oluşturur.
0x1021cd80..0x1021ce94 silah transferi ALL için tüm zincirleri dolaşır;
aktif-only dışındaki taramada flags0x80 filtresi görülmedi. Ammo transferi
0x1021cea0..0x1021d006 named reserve'ü kutuya aktarır ve source'u sıfırlar.
Native on-slot sayısı/offsetleri yerel boyutlar olarak kullanılmadı.

Yerel sven_death_inventory.cpp co-op için seçilmemiş envanteri korur;
death işlemi yeniden giriş/aynı ölümde tekrar için bool ile kilitlenir.
Gib/ölümden gerçek Spawn() geçişinde kalan item'lar bir kez temizlenir;
CompleteRevival Spawn() çağırmadığından retained item'lar silinmez. Save
alanı yerel FIELD_BOOLEAN'dır; native save uyumluluğu iddiası yoktur.

Aktif silah sunumu şimdilik HLSDK weaponbox kullanır; native silahın kendi
world-drop sunumu tamamlanmadı. Kutu TTL120 yerel eski politikadır, native
süre diye doğrulanmadı. Native wrapper'ın yeniden deneme/özel state gate'leri,
player context override ve revive sonrası otomatik başka silah seçimi açıktır.
Önceden düşmüş/silinmiş silahlar revive ile kopyalanmaz. Observer/deathcam
gövdesi diriltme için uygun değilse eligibility bunu reddetmeye devam eder.

Factory spawn'ı sonrası serial/private doğrulaması, bounded inventory/box
zincirleri ve PackWeapon callback invalidation kontrolleri eklendi. Reserve
yalnız kutunun gerçekten kabul ettiği adet kadar eksilir. Silah ID64 alanı
ile 32-bit pev->weapons maskesi ayrıdır: ID>=32 için shift yapılmaz.
Bu tüm weaponbox pickup/re-entrant transaction'larının yeniden yazımı değildir;
callback içinde hedef kutu/oyuncu yok edilirse işlem güvenle kesilir, böyle
bir callback'in envanteri geri alacağı taahhüt edilmez. NPC revive/AI restoration,
poison ve medkit prediction hâlâ açık. Orijinal binary çalıştırılmadı.

## F079 — NPC medkit revival: eligibility, Spawn ve corpse/AI ayrımı

Kanıt: aynı hash kontrollü server.dll. monster_generic factory0x1017a8f0
vtable0x10417c1c, monster_scientist factory0x1023b0b0 vtable0x10438334
atar. İkisinde +0x164→0x101dc260 eligibility, +0x16c→0x101dc2d0 schedule,
+0x1cc→0x101ca800 completion bulunur. Scientist +0x350 başka bir metottur;
player restore-life slot'unun adını bütün sınıflara taşımıyoruz.

Eligibility0x101dc260..0x101dc29d: private byte+0x604 sıfır, IsAlive virtual
+0xc0 false, Think pointer mevcut, entvars flags FL_MONSTER ve private+0x470
!=-1 ister. Son alanın blood color olduğu, Spawn yollarındaki247/195/-1
atamalarıyla güçlü çıkarımdır. +0x604'ün anlamı henüz bilinmiyor; fading veya
script flag'i olduğu kesin diye etiketlenmedi. Bu offsetler yerel C++'a taşınmadı.

Completion0x101ca800..0x101ca8cb render mode/fx/amount/color snapshot'ını
geri koyar, max-health'i yerel register'a alır ve virtual Spawn (+4) çağırır.
Ardından health=max*0.5 ve max-health eski değer olur; pitch/roll sıfırlanır,
FL_FROZEN kaldırılır ve origin yeniden linklenir. Player completion'ın aksine
NPC yolunda Spawn çağrısı **doğrulandı**. Yalnız health vermek AI revival değildir.
Medkit0x101c6420..0x101c644e puan eklemeyi hedefin IsPlayer sonucu ile sınırlar;
NPC revival50 ammo tüketse de player revive puanını vermez.

Yerel sven_monster_revive.cpp non-player ölümünün ilk Killed çağrısından önce
sağlık/render/bbox snapshot'ı alır. Bunun nedeni HL BecomeDead'in max_health'i
5 kan-decal sayacına çevirmesidir. Tam death animation sonunda DEAD_DEAD ve
killed memory olan, kanayan ve kalıcı gövdeler uygun olabilir. İlk yaratılışta
ölü dekor, gib/NODRAW/removed, cinematic, owner'lı/fade corpse ve bozuk değerler
reddedilir. Bu native bütün NPC türlerinin eligibility eşdeğerliği değildir.

Önemli yerel uyarlama: HL TASK_DIE parked corpse için Think=NULL yapar.
Native Think!=NULL koşulunu doğrudan kopyalamak bütün normal yerel cesetleri
reddederdi. Snapshot+killed+deadflag sözleşmesi parked corpse'ü tanımlar;
yalnız pending revival'da ayrı Think kurulup önceki callback korunur.
0.5 saniye gecikme,10Hz engel denemesi ve4 saniye timeout vardır. Standing
player hull varsayılmadan ölümden önceki gerçek bbox ile TRACE_MONSTER_HULL
yapılır; corpse bbox her engel denemesinden sonra geri konur. Native push-apart
yerine engel varken bekleme/iptal kullanılır. Kalıcı corpse başına sürekli
Think veya bütün NPC'leri her frame dolaşan global timer eklenmedi.

Completion aynı entity'nin Spawn yolunu çalıştırır; killed memory/current AI
state temizlenir, MonsterInit normal schedule/route/enemy/Think kurulmasını
yapar. Health/max-health ve render geri dönüşü ayrı korunur; ikinci ölümde
yeni snapshot alınır. Callback sonrası entity identity/serial doğrulanır.
Timeout/cancel önceki corpse callback'ini geri koyar; dışarıdan değiştirilmiş
Think'i ezmez. Save alanları yerel tiplerdedir; callback FIELD_FUNCTION'dır.

Medkit bounded sphere sorgusunda player ve NPC'yi ortak seçer; ilişki ve LOS
korunur, hedef charge sonunda tekrar aranır. NPC puanı düzeltildi. Native
finder özel filtreleri, +0x604 anlamı, maker sayacı, boss/cinematic class state,
follow/squad/dropped-equipment özel davranışları ve gerçek save/load/live map
karşılaştırması açık. Bütün NPC ailesi veya medkit prediction tamamlanmadı.

## F080 — is_not_revivable keyvalue ile eligibility byte çözüldü

Pinned server.dll0x101c8fa7..0x101c8fd9,0x1042b0cc adresindeki
`is_not_revivable` anahtarını karşılaştırır; atoi sonucunu nonzero boolean'a
çevirip private+0x604'e yazar. NPC eligibility0x101dc263 ve player'ın çağırdığı
ortak eligibility0x101dc233 aynı byte'ı test eder. Böylece F079'daki bilinmeyen
byte'ın map no-revive ayarı olduğu **doğrulandı**; fading diye varsayılmadı.

Yerel CBaseMonster::KeyValue ve FIELD_BOOLEAN m_fNotRevivable eklendi.
Monster/player eligibility bu gate'i hem başlangıçta hem pending işlemde
kullanır. ResetMonsterRevival/MonsterInit harita ayarını sıfırlamaz; tekrar
death/revive veya Spawn bunu kendiliğinden açmaz. Native atoi yerine mevcut
bounded UTIL_ParseInteger kullanılır: geçerli signed integer nonzero=kapalı,
0=açık, hatalı/taşan metin önceki değeri değiştirmez. Bu bozuk girdiler için
bilinçli güvenlik farkıdır; eski native save dosyasını içe aktarma değildir.

## F081 — Medkit provocation forgiveness; poison olarak etiketleme düzeltildi

Kanıt: server.dll primary0x101c5beb..0x101c5e83 ve native save descriptor'ları.
0x104e7d00: m_afMemory offset0x46c/count1;0x104e7bd0: m_hEnemy
offset0x1f0/count1;0x104e7bf0: m_hOldEnemy offset0x210/count4.
Primary0x101c5c07 memory bit1'i test eder. Bu flag canlı hedef için relation/
BSP veya full-health ret dalını aşabilir.0x101c5e10..0x101c5e79 dört eski
enemy handle'ını, PROVOKED|SUSPICIOUS bitlerini (AND -6) ve current enemy'yi
temizler. Bu doğrudan doğrulanan hafıza/handle işlemleridir; DMG_POISON veya
time-based damage counter temizliği değildir. Önceki poison tahmini geri çekildi.

Yerelde MedicForgetProvocation aynı dört handle/current enemy ve yalnız bu
iki hafıza bitini temizler; schedule/follow/squad veya damage bitleri topluca
sıfırlanmaz. Normal enemy reddi korunur; PROVOKED hedefe medkit kullanımı
normal heal etkileriyle barışma sağlar. Full health'te ammo/puan üretmeden
cleanup yapılabilir. Doğrudan primary helper içinde sıfır reserve ile de bu
zero-heal dalına izin vardır; native primary'de ayrıca reserve>0 erken ret
görülmedi. Genel ItemPostFrame/oynanış karşılaştırması henüz yapılmadı.

Overheal durumda miktar0'a tabanlanır; negatif heal/ammo üretimi yapılmaz.
Native bu sınırın tamamı canlı testle doğrulanmadı, bu yerel güvenlik önlemidir.
NPC TakeHealth/owner heal callback'lerinden sonra lifetime guard korunur;
hedef silinmiş/ölmüşse düşman hafızasına tekrar erişilmez. Normal skill/mesafe,
animasyon/cooldown/ammo wire değişmedi. Poison sistemi portlandı iddiası yoktur.

## F082 — GetWeaponData ortak snapshot ve yerel lifetime sınırları

Pinned server.dll callback0x1012d200..0x1012d3ae ve server.so callback
0x0030a1f0..0x0030a414 karşılaştırıldı. İki tarafta çıktı0x5800 byte,
kayıt stride0x58=88 byte; native bu yolda256 kayıt kullanır. Windows ID
denetimi unsigned<=255'tir. Bu yerel engine/clientin64 ID alanını256'ya
çıkarmaya izin vermez; yerel çıktı hâlâ MAX_WEAPONS*88 ve mevcut API'dir.
Windows on EHANDLE slot başını dolaşır; yerel MAX_ITEM_TYPES aynen korunur.

Ortak writer ID/clip, üç attack/idle timer'ı ve reload'u yazar. Windows
0x1012d352..0x1012d35c, Linux0x0030a375..0x0030a37f bir byte'ı wire
offset0x30'a yazar: weapon_data_t::m_fInZoom. Sonra Windows virtual+0x298,
Linux virtual+0x29c silaha özgü ek writer'ı çağırır. Bu C++ ABI farkı bir
platformun private offsetlerini diğerine taşımanın yanlışlığını da gösterir.
Yerel eski GetWeaponData zoom alanını hiç yazmıyordu.

Yeni yerel GetWeaponZoomState getter'ı base weapon'da0, CPython/CCrossbow'da
mevcut m_fInZoom alanıdır. Bu native extra writer slotunun birebir ABI'sı
değildir; gelecekteki özel silahlar kendi gerçek state sözleşmesiyle ele alınır.
Çalışan client prediction algoritmasına/animasyon/FOV davranışına dokunulmadı;
ortak header değiştiği için server ve client beraber yeniden derlendi.

Yerel snapshot taraması maxEntities ve MAX_WEAPONS ile sınırlı; cycle/aynı
pointer, çakışan ID, yanlış ownership veya callback invalidation halinde
kısmi çıktı temizlenir. EHANDLE tabloları explicit zero-init'tir; HL EHANDLE'ın
default constructor'ı alanları sıfırlamaz. Callback sonrası oyuncu/current/next
serial/private identity kontrol edilir. Son kontrol daha önce görülmüş
handle'ları kullanır; callback önceki silahı silmişse freed pointer'a yeniden
EHANDLE kurmaz. Yeni/tanınmayan bir link son kontrolde görülürse o snapshot
reddedilir; sonraki engine çağrısı güncel envanteri yeniden okuyabilir.

GetItemInfo başarısız/ID0/ID>=64 veya item ID'siyle çelişkili metadata
yayımlanmaz. Metadata/snapshot sırasında unlink edilen silahlar son üyelik
denetiminde çıkarılır; ammo/sahiplik oyuncu adına üretilmez. NaN/Inf ortak
attack/idle/fuser1 timer'ları wire'a taşınmaz, -0.001 alt sınırına alınır.
Finite throw sentinel/user alanları ve yerel UseDecrement filtresi korunur.
Native yolda bu filtre görülmedi; medkit gibi henüz server-authoritative
yerel silahlar için bilinen geçici prediction farkıdır.

Ek heap allocation, edict kapasitesini sınırsız dolaşma veya varsayılan print
yoktur. Scratch tabloları O(MAX_WEAPONS), karşılaştırmalar en fazla64 öğeyle
sınırlıdır. Bu keyfi plugin tarafından girişte zaten dangling bırakılmış
envanter zincirini onarma taahhüdü veya bütün özel weapondata portu değildir.

P5 adayı Eagle için factory0x101456c0 →vtable0x104011e0,
GetItemInfo0x1013ad30, ID27/clip7/slot1-position2/weight15 görüldü.
Laser/secondary ve özel snapshot writer bağımlılıkları ayrı olduğundan bu
dilimde fake/no-op weapon_eagle factory eklenmedi; Eagle henüz portlanmadı.

## F083 — Revolver sunucu kontrol/reload sözleşmesi

Referanslar baştaki hash'leri sabit server.dll/server.so dosyalarıdır.
Windows weapon_357/weapon_python export'ları0x1022d870/0x1022d860 aynı
factory0x1023d490'a gider; constructor0x1023d54f vtable0x10434cac yazar.
Linux alias'lar0x004b591c/0x004b5922 →factory0x004b5a56;
constructor0x004b5b26 tabanı0x00adf8dc olan vtable'ı seçer.

**Doğrulandı:** Secondary Windows0x10228790..0x102287a5 yalnız weapon timebase
çağırır, double0x103f2eb8=0.6 ekler, next-secondary alanı+0x1e0'a yazar.
FOV/zoom toggle yoktur. Linux0x004b5036..0x004b5063 aynı akışı ve timer
yazımını(+0x1ec) doğrular. Mevcut client Sven prediction dalı zaten0.6
cooldown ve scope'suz davranıyordu; yerel server HL multiplayer scope
toggle'ı ile çelişiyordu. Server yolu düzeltildi, client/legacy dalı korundu.

Deploy Windows0x102287b0..0x10228807 normal/classic model seçiminden sonra
DefaultDeploy'a anim5/python ve sıfır body/skip argümanları yollar.
Holster0x10228810..0x1022888d reload byte'ını temizler, owner next-attack'e
timebase+1 yazar; holster animasyonu veya FOV toggle üretmez. Linux holster
0x004b5064..0x004b50f5 aynı timer/reload akışına sahiptir. Native owner
entvars+0xbc sıfırlaması görülür; bu alanın işlevi bu dilimde varsayılmadı.

Reload Windows0x10228890'da DefaultReload'a clip6/anim3/delay2.5/body0
verir. Linux0x004b5762 devamında aynı2.5/3/6 parametreleri vardır.
Windows başarılı reload sonrasında0x10228919..0x10228947 üzerinden
clcheck event'i, delay1.5, sound4, channel1 ve volume0.8..0.9 yollar.
Native delayed-event davranışı bu dilimde portlanmadı: yerel soundcache
üretimi/host prediction baskılama beraber doğrulanmadan doğrudan ek ses
gönderip cl_lw1'de çift ses üretmekten kaçınıldı. Eski reload-sound yolu
korundu; tamamlanmış ses eşitliği iddiası yoktur.

Yerel server spawn zoom/sound/body başlangıcını sıfırlar; deploy normal
body0 kullanır. Secondary başka harita/camera FOV'unu değiştirmez. Holster
reload'ı ve eski bekleyen reload sesini iptal eder, gereksiz holster anim
göndermez. Server reload2.5 saniyedir; haritanın verdiği FOV'u sıfırlamaz.
Idle anim body argümanı artık server multiplayer scope geometri bitini
kullanmaz. CLIENT_DLL dallarında mevcut uzak-server prediction/legacy
davranışı değiştirilmedi.

**Açık:** primary/dry-fire, event/bullet/hitgroup sözleşmesinin tamamı,
classic model seçimi, native delayed sound, autoaim temizliği ve idle
dağılımının tam karşılaştırması; Eagle hâlâ ayrı P5 işidir.

## F084 — Revolver primary/dry-fire ve event göndericisi

F083 ile aynı hash'li referanslar. Windows vtable0x10434cac+0x25c →
0x10228360..0x10228783; Linux vtable0x00adf8dc+0x260 →
0x004b530e..0x004b5761. İki binary'de waterlevel3 veya clip<=0 aynı
PlayEmptySound dalına gider; doğrudan Reload çağrısı yoktur. Başarılı ve
kuru atış timer'ı aynı0.75'tir (Win double0x103f2ed0). Yerel server'ın
0.15 kuru ateş/empty doğrudan reload'u ve dünya-zamanı modunda mutlak0.75
atış timer'ı düzeltildi. Ortak ItemPostFrame'in otomatik reload politikası
ayrıdır ve kaldırılmadı. Clientteki mevcut kuru ateş/reload yolu korundu.

Windows0x102283a9 ve Linux0x004b5365 tek clip düşürür. Win player private
+0x664'e0x600 ve+0x66c'ye0x200, Linux+0x674/+0x67c'ye aynı değerler yazılır;
yerel weapon-volume1536/flash512 karşılığı kullanıldı. Global LOUD_GUN_VOLUME
sabiti diğer silahlar için değiştirilmedi.

Saçılma Windows virtual weapon+0x254 →0x102a9e60..0x102a9f5a ile seçilir.
Helper üç bileşenli velocity uzunluğunu sıfırla karşılaştırır; hareket
varsa ilk vektör, duruyorsa ikinci, durup duck ise üçüncü vektördür.
Primary literal'leri0x102285c2/0x102285aa/0x10228585 ve Linux rodata
0x008d0c8c/0x008d0c88/0x008d0c84 her iki platformda sırasıyla
0.0349/0.02618/0.01745'tir. Dikey hareket de hareket sayılır; yatay hız
veya IN_DUCK tuşu üzerinden tahmin edilmez. Yerel server artık bu seçimi
yapar; oyuncu hareket etmiyorken sabit1 derece saçılmaya zorlanmaz.

Precache0x1022826f event path0x10435a08=`events/python.sc` üretir.
Primary0x102284cd empty boolean'ı clip düşüldükten sonra hesaplar;
0x1022850d..0x1022853c fparam1/2=0, iparam1/2=0, bparam1=empty,
bparam2=0 ile event yollar. Linux0x004b5462..0x004b54a9 aynı alanları
doğrular. Native'de event hasar trace'inden önce üretilir; yerel server'da
aynı sıra uygulanır. Yerel CLIENT_WEAPONS0 build'inde eski host-delivery
politikası korunur; native her zaman flags1 kullanır. Bu fark ayrıca
test edilir, native oyun motoru ile aynı prediction altyapısı varsayılmaz.

Native bullet enum5, mesafe8192, shot1 ve override damage alanı+0x20c
görülür. Yerel enumda5 farklı silahtır; ham5 kopyalanmadı, mevcut
BULLET_PLAYER_357 semantik enum'u ve skill hasarı korundu. Native override
damage/penetration/hitgroup/ortak FireBullets ve entity callback kapsamı
tamamlanmış değildir. Client reader'ın empty bitinin bütün görsel
karşılıkları ve native hit/decal eşitliği ayrıca araştırılmalıdır.

Yerel damage callback'i silahı/oyuncuyu silebilir veya strip edebilir.
Trace sonrasında gerçek EHANDLE serial/private identity ve owner üyeliği
kontrol edilir; geçersiz nesneye suit/timer yazılmaz. Bu, girişte zaten
dangling bırakılmış keyfi plugin pointer'ını onarma vaadi değildir.
Yeni heap allocation, Think taraması veya varsayılan debug print yoktur.

## F085 — Revolver idle seçimi ve zamanlaması

F083/F084 ile aynı hash'li referanslar. Windows WeaponIdle
0x10228960..0x10228b59 ve Linux0x004b50f6..0x004b530d karşılaştırıldı.
ResetEmptySound ve autoaim10 çağrıları timer kontrolünden önce; yeni random
çekimi ve animasyon seçimi yalnız idle timer dolduğunda yapılır.

Random float0..1, double0.4/float0.75/double0.9 eşikleriyle dört dala
ayrılır. Animasyonlar sırayla0/6/7/1. İlk üç dalın taban süresi71/30,
son dal170/30 saniyedir. Kalan ek süreler sırayla r*10,
(r-0.4)*20, (r-0.75)*60, (r-0.9)*70'tir. Bu30, emülasyon/game tick FPS'ini
sabitleme değil referans animasyon sürelerinin sayısal ifadesidir.
Windows sabitleri0x103f2ea8/0x103f2e58/0x103f9ec0,
0x10439fb0/0x10439fc0,0x103dd524/0x10413ac8/0x104055b8/0x104055c0;
Linux eşleri0x008d22a0/0x0089551c/0x008d3898,
0x008f87e8/0x008f87f0,0x00887034/0x0089b1ac/0x008a719c/0x008d1de0.
Generator bu literal'leri her iki binary'den okuyup eşitliğini sınar.

Yerel server'ın HL .5/.7/.9 eşikleri ve sabit70/30,60/30,88/30 süreleri
yerine bu seçim/zamanlama uygulandı. Float random'un double eşiklerle
karşılaştırılması korundu: örneğin float0.4, double0.4'ten azıcık büyüktür;
ikisini aynı hassasiyette sabitlemek sınırdaki animasyonu değiştirebilir.
Taban timer'ın float'a dönüştürülme noktası da korunur. ARM derleyicisinin
yuvarlama/FMA davranışıyla bit düzeyinde tüm platform eşitliği iddia edilmez.
CLIENT_DLL dalındaki eski client davranışı bu sunucu işi nedeniyle değişmedi.

Ek doğrulama: Unicorn x86 emülasyonunda hash'i doğrulanan server.dll'nin
gerçek WeaponIdle gövdesi44 senaryoda çalıştırıldı. Clock/random/autoaim ve
animasyon gönderim engine sınırları emülatör belleğinde stub'landı; orijinal
dosyalar değiştirilmedi. Gerçek ResetEmptySound ve branch/FPU/SSE kodu
çalışır; animasyon ID ve idle timer yerel gerçek C++ metoduyla karşılaştırılır.
0/1234 saniye ve countdown/world-time, eşiklerin altı/üstü dahil11 random
örneği kapsanır. Bu orijinal oyun veya canlı harita testi değildir.

Native SendWeaponAnim skiplocal0/body0 verir; yerel server'da F084'teki
UseDecrement host-delivery politikası değiştirilmedi (CLIENT_WEAPONS1'de
skiplocal1). Test bu farkı ayrıca doğrular; bütün idle wire teslimatının
aynı olduğu söylenmez. Yeni callback, tahsis veya entity alanı eklenmedi.

Önceki reload-sound blokajına açıklık: yerel EV_ClCheck sound4'ü statik
tablodan `weapons/357_reload1.wav` olarak çözüyor; bu event tek başına yeni
bir server soundcache formatına bağlı değil. Asıl açık native delayed-event
zamanlaması ve host suppression/prediction entegrasyonudur. Engine
CL_ParseClientData'da HUD_SvenWeaponData yalnız cl_sven_proto yolunda
çağrılır; yerel Xash protokolünde aynı client prediction modu varsayılamaz.
Bu nedenle bu adımda flags1 kopyalanıp reload sesi sessiz/çift yapılmadı.
Classic asset seçimi, override damage/bullet sistemi ve Eagle açık kalır.

## F086 — Eagle lazer noktası ve silaha özel snapshot sınırı (2026-12-02)

Kanıt: başlangıç hash'leri değişmeyen `server.dll`/`server.so` (P0 kimlikleri).
Windows weapon_eagle factory101456c0 (vtable ataması1014574b) →vtable104011e0;
Linux factory347f44 →3480ae →vtableac37ec. Bu adresteki i386 alanlar
yalnız reverse kaydıdır; ARM yapılarına offset olarak kopyalanmadı.

- Spot factory: Win101456b0 →10145e40 →vtable10401044;
  Linux34706a →34801e →vtableac3ab8. Native entity adı
  `desert_eagle_spot`, model `sprites/laserdot.spr`.
- Spawn Win1013ab00..1013ab7f / Linux346f9a..347024:
  MOVETYPE_NONE, SOLID_NOT, scale0.35, rendermode3 (Glow), renderfx14
  (NoDissipation), renderamt255 ve SetOrigin. RPG'nin mevcut spot'unun
  scale1 davranışı bu yüzden Eagle'a aynen taşınamaz.
- Suspend Win1013ab90 / Linux347026: EF_NODRAW açılır, Revive callback'i
  world time+duration için atanır. Revive Win1013abd0 / Linux3467e2:
  yalnız EF_NODRAW kapanır ve Think temizlenir. ObjectCaps
  Win1011c5e0 / Linux347f4a: 0x80000000 (FCAP_DONT_SAVE).
- Eagle ekstra writer Win1013bf20 / Linux346802: iuser1=primary ammo
  index, iuser2=owner reserve, iuser3=laser-installed bayrağı. Writer ortak
  0..0x37 byte alanları değiştirmez. Windows/Linux emülasyonunda 12
  senaryo ile bu üç alan ve geri kalan byte'ların korunması doğrulandı.
  Owner EHANDLE ve ammo dizisi bu testte kontrollüdür; gerçek ağ testi değil.
- Ortak GetWeaponData Win1012d200'de vtable+298; Linux30a1f0'da +29c
  ile silaha özel writer çağrılır. Yerelde bu dispatch eksikti. Yeni
  GetWeaponPredictionData hook'u mevcut HL özel alan varsayılanlarını
  korur; Sven ammo alanlarını bütün HL silahlarına zorla yazmaz.
- Win Deploy1013b6d0 `weaponmode_eagle` kontrol eder. Secondary1013b3f0
  ile Primary1013adf0 birlikte incelendi: ortak m_fInZoom bayrağı burada
  görünür lazerin açık olmasıyla eş anlamlı değil; bayrak1 daha hızlı ve
  daha geniş saçılan atış dalıdır. Clientteki m_bLaser adı tek başına
  davranış kanıtı sayılmadı. Lazer aktif private alanı ayrı tutuluyor.

Uygulandı: ayrı CSvenEagleSpot entity'si (Spawn/Precache/Create/Suspend/
Revive/FCAP_DONT_SAVE) ve genel snapshot writer dispatch'i. Snapshot
stack üzerinde hazırlanır; callback sonrası oyuncu/silah ömrü ve ID'si
yeniden doğrulanmadan çıktıya yazılmaz. Temel timer/fuser1 sonlu-değer
koruması hook sonrasında da uygulanır. Eski özel alanlar aynen kalır.
Spot yeni/yeniden Spawn ve Revive'da bekleyen nextthink'i temizler;
negatif/sonlu olmayan süreyi0 kabul eder, toplama taşmasında mevcut dünya
zamanını kullanır. Bunlar bozuk girdi/temizlik korumalarıdır; native
NaN davranışıyla birebir eşitlik iddiası değil.

**Açık:** weapon_eagle factory ve gerçek silah, lazerin trace/takip/owner
temizliği, saldırı/reload, weaponmode cvar kaydı, save/restore ve yerel
Xash prediction köprüsü. Yeni spot entity'si tamamlandı diye bütün Eagle
uygulandı sayılmaz. Lazer kurulum/ses/animasyon ayrıntıları sonraki dar
dilimdir. Native record88 byte ve yerel MAX_WEAPONS64 değiştirilmedi.

## F087 — Sunucu otoriteli Eagle dikey dilimi (2026-12-02)

Referans kimlikleri F086/P0 ile aynıdır. Win Primary1013adf0..1013b3e4,
Reload1013b860..1013b984, Idle1013b990..1013bc96; Linux Primary347338..
347a07 ve Reload347a08..347ba9 karşılaştırma kayıtlarına eklendi.

Native primary: clip7, default give7; sualtı3/boş clip dry-fire0.3;
volume1536/flash512, event önce ve trace sonra. deagle.sc float/int
alanları0, bparam1 yeni clip boşluğu, bparam2=1. m_fInZoom/fast bayrağı1:
hareketli0.04362, duran0.0349, stationary duck0.02618; cooldown0.3.
Bayrak0:0.02618/0.01745/0.00873; cooldown0.6. İlk dal autoaim8°, ikinci5°.
İki dalda mesafe8192, idle10..15 saniye. Anim/efekt host teslimatı aşağıdaki
yerel prediction kararına göre native flags1'den ayrılır.

Ek bulgu: native FireBulletsPlayer dispatch tablosu1011f254, case5
1011ef98 ve case6 (Eagle)1011efa5. İkisi de104e3958 skill value hücresini
okur; cvar adı104e394c→`sk_plr_357_bullet`. Eagle bu değeri float3'e
(literal103f2f48) bölüp ikiyle çarpar. Yerel bullet enum'una sona eklenen
BULLET_PLAYER_EAGLE, eski enum değerlerini kaydırmadan aynı kesirli hasarı
uygular. Native enum6 yerelde kopyalanmadı; yerel6 monster9mm'dir.
Spawn'da pev->dmg kopyalanır; pozitif int override korunur, NaN/sonsuz/
int-taşması güvenli biçimde default hasar yoluna döner. Ortak explicit
damage yolunun eski HL gib flag politikası henüz native karşılaştırılmadı.

Lazer: native ayrı aktif alanı ile fast-mode ters yönlüdür. Secondary
installed ise aktif alanı çevirir; kapatırken clcheck sound22, açarken21,
volume1/iparam1=2/channel1 gönderilir. Secondary cooldown0.6, idle6..12.
Kurulum yoksa ses yok, lazer kapalı/fast mode açık ve cooldown1.
Native `weaponmode_eagle` kaydı104e2b64: default0.0, kayıt+8 değeri32;
bu maskenin yerel cvar flag'leriyle birebir anlam eşitliği doğrulanmadı.
Port mevcut HLSDK'nin FCVAR_SERVER bildirim politikasını kullanır (4),
32 körlemesine yerel FCVAR_PROTECTED olarak kopyalanmaz.
Deploy'da value1 ise kurulum kapalı/body1, diğer değerler body0'dır.
Lazer trace'i owner view angle ve gun position ile8192 birimdir; trace
owner'ı dışlar, diğer canlı/brush engellerini içerir. Her frame allocation
yoktur; yalnız handle kayıpken tek spot oluşturulur.

Reload: clip0→anim7, diğer eksik clip→anim8, süre1.5; aktif lazer1.6
gizlenir ve secondary aynı süre bekler; idle8..14. Native tail helper
102aa980 oyuncu animasyon6 ve script hook'u çağırır; mevcut HL PLAYER_ANIM
reload girişi içermediği için bu iki parça bu dilime eklenmedi. Viewmodel
reload gerçek DefaultReload üzerinden çalışır. Native idle eşikleri
.2/.3/.6/.8, anim0..4, süre tabanları76/30,77.5/30,52/30,76/30,61/30;
ek random katsayıları60/70/25/60/60. Anim0/1 lazeri2.4/2.4166667 gizler.
Idle timer/animasyon, gerçek Windows gövdesiyle28 emülasyon senaryosunda
yerel gerçek metotla karşılaştırıldı; engine çağrıları stub'dır.

**Yerel prediction kararı:** bu sınıf UseDecrement=FALSE ve event flags0
kullanır. GetWeaponData/UpdateClientData mevcut sözleşmede bu silah için
predicted active ID/state göndermez; clientin HL ve Sven state biçimlerini
karıştırıp çift animasyon/ses üretmek yerine cl_lw0/1'de Eagle sunucuda
otoritelidir. Silah timer'ları world time, oyuncunun NextAttack'ı mevcut
UTIL_WeaponTimeBase sözleşmesindedir. Bu native cl_lw1 prediction portu
değildir; diğer silahların prediction/client okuyucuları değiştirilmedi.
Native iuser1/2/3 writer'ı F086'da doğrulandı, bu sınıf için henüz wire'a
bağlanmadı. Yerel client idle4 tabanı ile native server tabanı arasındaki
fark da prediction entegrasyonunda ayrı karşılaştırılacak.

Uygulama: factory/registry/precache, pickup, deploy/holster, primary,
secondary, reload, idle ve lazer owner/trace temizliği. Damage/trace
callback'i owner veya silahı siler/strip eder/serial değiştirirse stale
state'e dönüş engellenir. Owner kontrolü pickup'ta AttachToPlayer'dan
önceki Deploy'u destekler; henüz atanmamış pev->owner'a bağlı değildir.
Save alanları owner handle, mod bayrakları, damage override ve world-time
timer'ları içerir. CLIENT_WEAPONS build'inde temel timer save türleri float
olduğundan Eagle kendi FIELD_TIME kayıtlarıyla restore zamanını düzeltir.
Spot save edilmez; holster ve UpdateOnRemove'da temizlenir. Gerçek save/load
ve oyun testi yapılmadı; alan kaydı tam save uyumluluğu kanıtı değildir.

**Kalan:** Eagle için yerel/native prediction köprüsü, ortak bullet/override
ve player reload animasyonu, script hook'ları (P12), gerçek iki oyunculu
map/save-load testi. Bu sınıfın çalışır server-only altkümesi tam native
eşdeğerlik veya tüm P5 silahlarının bitmesi anlamına gelmez.

## F088 — Eagle oyuncu reload pozu ve hareket sırasında korunması (2026-12-02)

Referans hash'leri P0 ile aynı. Windows `CBasePlayer::SetAnimation`
101fe470: input jump table101fef90'da entry6 →101fe5c0, varsayılan ideal
activity32 (ACT_RELOAD). Native current activity6/7/8/36/50 (SWIM/HOP/
LEAP/DIESIMPLE/HOVER) korunur. İkinci activity dispatch tablosu101ff068
ACT_RELOAD'u101fe856'ya yönlendirir. Aktif silah şarttır. Genel reload
dalı101fe91b..101fe997, crouch/ref prefix'ine anim extension ekleyip
LookupSequence yapar; bulunamazsa0, frame0, EF_NOINTERP ve sequence reset.
Prefix string'leri104333d0/104333e0 →crouch_reload_/ref_reload_.
Eagle reload tail helper102aa980, player animation6 çağırır.

Linux eşleri: SetAnimation49c50c; Eagle helper55bbde →55bc49'da animation6
ile çağrı. Reload seçim49ccd8..49cd06, sequence/aktif silah dalı49d350..
49d4a5. Prefix string adresleri8f7147/8f7156, Windows ile eşit. Runtime
koduna bu i386 offsetlerin hiçbiri taşınmadı; yerel PLAYER_ANIM'e sona
PLAYER_RELOAD eklendi (0..5 ve Activity enum'u yeniden numaralanmadı).

Windows yürüyüşte eski ACT_RELOAD için101fec96..101fecad bitmemiş sequence'i
korur; tamamlanınca aim seçimine döner. Yerel kod yalnız attack animasyonunu
koruyordu ve yeni reload pozunu bir sonraki PLAYER_WALK çağrısında keserdi.
ACT_RELOAD da aynı tamamlama korumasına eklendi; gait güncellemesi mevcut
HL yolu üzerinden devam eder. Üst gövde reload sürerken hareket hâlâ serbest.

Uygulama yalnız genel reload pozu ve Eagle çağrısıdır. Eagle başarılı
DefaultReload'dan sonra PLAYER_RELOAD gönderir; tekrarlanan R girdisi
m_fInReload guard'ından geçtiği için pozu baştan başlatmaz. Holster, aktif
Eagle'ın reload pozunu tamamlanmış işaretler; mevcut HL deploy yolu native
draw pozu üretmediğinden eski reload'un yeni silaha taşınmasına yerel
temizlik önlemidir, native Holster'ın doğrudan kopyası değildir.
Ölü/silahsız reload isteği reddedilir, frozen dönüşümü eski PLAYER_IDLE
politikasını korur. Prefix birleştirme hem64-byte hedefi hem sabit genişlikli
anim extension kaynağını sınırlar; terminatörü olmayan extension okunup
taşılmaz. Eksik sequence native gibi0'a düşer; model animasyon indeksleri
hardcode edilmez.

Kanıt/test: yerel gerçek SetAnimation ASan/UBSan fixture'ı; standing/duck,
üç gait hızı, yarım/tamamlanmış reload, eski attack korunması, eksik model
sequence'i,32-byte terminatörsüz extension, frozen/dead/silahsız durumlar.
Orijinal Windows SetAnimation gövdesi4 senaryoda (standing/duck ×
onehanded/mp5 extension) reload→bitmemiş walk olarak8 çağrıda emüle edildi.
Model/string/reset/IsAlive sınırları stub'dır; native prefix, sequence,
frame/effects ve hareket sırasında retention gözlendi. Bu full native
model animasyonu, alt-gövde gait veya canlı oyuncu karşılaştırması değildir.

**Açık:** native weapon ID17 için ayrı reload dalı ve diğer player animasyon
istekleri, tam gait/jump/water/death uyumluluğu, Eagle prediction/state
köprüsü, ortak bullet/override ayrıntıları ve canlı/save-load testi.
Eagle cl_lw0/1'de halen server-authoritative; çalışan clientin prediction
okuyucuları ve silah davranışları değiştirilmedi. Script hook'ları P12'de.

## F089–F091 — Revolver model/reload dilimleri (2026-12-02)

Başlangıç hash'leri değişmeyen server.dll/server.so kullanıldı. Orijinal
binary çalıştırılmadı; statik analiz ve sınırları stub'lanmış emülasyon
kanıtı, canlı oynanış eşitliği yerine geçmez.

**F089 — model seçimi:** Windows Spawn10228100, Precache10228180 ve
Deploy102287b0 classic accessor10339b50 sonucuna göre modern/hlclassic
w/v/p_357 yollarını seçer. Linux Spawn4b4dba, Precache4b4e62, classic
precache dalı4b4ffa aynı yolları doğrular. Windows string adresleri
10435850/6c/80/9c/b8/cc, Linux8f85c5/8f85e0/8f85f1/8f860c/8f8627/8f8638
snapshot'ta ayrı kaydedildi. Yerel Spawn/Deploy bu yolları mevcut medkit
politikasıyla seçer: mp_classic_mode varsa ve tam1 ise classic; yoksa
modern. İki model ailesi precache edilir, deploy sırasında precache yapılmaz.
Yeni cvar/latched classic controller eklenmedi; bu seçim desteği bütün
classic modunun veya replacement helper'larının portlandığı anlamına gelmez.

**F090 — reload sesi:** Windows10228890 ve Linux4b5762 yalnız başarılı
DefaultReload sonrasında clcheck event'i üretir. Delay1.5, fparam1=4,
fparam2=RANDOM_FLOAT(0.8,0.9), iparam1=2, iparam2=CHAN_WEAPON(1), iki
bparam0'dır. Native flags1(FEV_NOTHOST) kullanır. Yerel Xash protokolünde
HUD_SvenWeaponData/native prediction modu devreye girmediğinden bu flag
körlemesine kopyalanmadı; Eagle gibi flags0 ile owner da sesi alır.
Yerel server'ın eski idle içindeki zaman tabanı belirsiz ikinci sesi
kaldırıldı, client dalları korundu. Event native gibi reload başında
kuyruğa verilir; holster sonrası ayrıca iptal edilmez. ClassicMode HUD
iletimi/classic controller bütünü ayrı açık iştir; okuyucunun her iki
sample yolunu çözebilmesi controller uyumluluğu kanıtı değildir.

**F091 — reload pozu/korumalar:** Native başarılı ses çağrısı ardından
Windows102aa980 / Linux55bbde ortak helper'ına gider. Windows102aa9e6–ea
PLAYER_RELOAD6 isteğini doğrular; script hook devamı P12'de kalır.
Yerel revolver başarılı DefaultReload'dan sonra bu pozu ister; R spamı
reload/poz/event'i yeniden başlatmaz. Ammo index, null owner ve geçersiz
clip değerleri reddedilir. Holster native10228881'deki viewmodel temizliğini
uygular; Eagle'daki yerel reload-pozu bitirme politikası da paylaşılır.
Bu, native draw pose/gait portu değildir.

Test: iki binary'nin gerçek Reload gövdeleri toplam12 çağrıda emüle
edildi (başarılı/başarısız × üç volume × iki binary). DefaultReload,
random, playback ve post-reload helper sınırları stub'dır; gerçek owner
EHANDLE kontrolü, dallanma ve event argümanları yürür. Gerçek yerel
Spawn/Precache/Deploy/Reload/Holster/Idle dört client/prediction derleme
kombinasyonunda ASan/UBSan ile kontrol edilir. Değiştirilmemiş EV_ClCheck
metodu ayrıca gerçek sample seçimi ve shell üretmemesi için çalıştırılır.

## F092 — Revolver harita hasar override'ı (2026-12-02)

Başlangıç hash'leri sabit server.dll/server.so referansları kullanıldı.
Windows Spawn1022816c–178, entvars+1e0'daki dmg float bitlerini weapon+20c
alanına kopyalar. Linux4b4e40–50 aynı kaynağı weapon+218'e aktarır.
Primary Windows102285ff / Linux4b555a CVTTSS2SI ile bu saklanan float'ı
integer'a sıfıra doğru keser; ardından Windows10228611 / Linux4b560d
ortak FireBulletsPlayer override argümanına geçirir. Yerel kod daha önce
her atışta bu argümana0 vererek harita override'ını kaybediyordu.

Uygulama yalnız server CPython'a m_flDamageOverride alanını ekler;
Spawn'da dmg kopyalanır, sonraki pev->dmg değişiklikleri bu snapshot'ı
değiştirmez. Pozitif, finite ve INT_MAX içinde temsil edilebilir değer
integer'a kesilir.0 veya1 altındaki değerler skill/default yolunu kullanır.
Negatif, NaN, sonsuz ve taşan değerlerde bilinçli güvenlik farkı vardır:
x86'nın INT_MIN/negatif üretimini ARM'da tanımsız cast/iyileştirme hasarı
olarak taklit etmek yerine0/default seçilir. Bu politika Eagle ile aynıdır.

Yerel save/restore FIELD_FLOAT alanı hasar snapshot'ını korur; base veya
field yazma/okuma başarısızlığı çağırana iletilir. Bu yerel alan sözleşmesidir,
orijinal save binary biçiminin uyumluluğu veya gerçek dosya save/load testi
değildir. Client CPython davranışı, wire/prediction alanları, bullet enum'u,
skill değeri ve ortak explicit-damage/gib politikası değiştirilmedi.

Kanıt: orijinal Spawn kopyalama ve Primary dönüşüm talimatları iki binary'de
7'şer örnekle (toplam14) Unicorn'da doğrudan çalıştırıldı. Bunlar fonksiyon
parçalarıdır; bütün Primary/engine trace emülasyonu değildir. Yerel gerçek
Spawn/Primary metotları ve callback EHANDLE regresyonları dört client/
prediction konfigürasyonunda sanitizer ile kontrol edilir. Gerçek save/restore
metotları ve field tablosu ayrı scalar serializer mock'u ile sınanır.

Kalan: ortak FireBulletsPlayer hasar/hitgroup/penetration/gib/decal
eşitliği, native save şeması ve canlı iki oyunculu hasar/save-load testi.

## F093 — Özel tabanca hasarında gib eşiği ve max-health kaydı

Referanslar başlangıç hash'leri sabit server.dll/server.so'dur. Windows
FireBulletsPlayer1011ec3d iDamage>0 kontrol eder; native bullet5(revolver)
ve6(Eagle), DMG_BULLET2 tabanıyla1011ec92 dalına ulaşır. Monster-category
virtual+d8 false ise NEVERGIB1000hex eklenir. True ise virtual+70 ile
monster pointer alınır;1011ecb1 signed karşılaştırmasında damage>=
monster+474 için ALWAYSGIB2000hex, küçük hasarda NEVERGIB seçilir.
Linux327b7a–327c71 ve328ad5–328afd aynı karşılaştırmayı monster+488 ile
yapar. Eşik16 değildir; hedefin o an kalan canı veya hitgroup çarpanı da
değildir. Ham integer override hasarı kayıtlı azami canla karşılaştırılır.

Alan kimliği string tahmini değildir: Windows save descriptor104e7d14
name pointer10429b48=`m_iMaxHealth`, offset104e7d18=474'tür. Native
chumtoad Spawn sağlık varsayılan yolu10123899–d0 ve diğer bir Spawn
kullanımı101a18e9–fa aynı int sağlık alanını destekler. Windows
player vtable103faef0 ve zombie104502cc için+d8→100d07b0 true,
+70→100faf90 this; Eagle vtable104011e0 için+d8→100d5960 false,
+70→10002db0 null'dır. Yerelde eşdeğer sınıf ayrımı MyMonsterPointer
ile yapılır; i386 vtable offsetleri runtime koduna taşınmadı.

Uygulama yalnız revolver/Eagle pozitif explicit-damage flag seçimini
değiştirir. Diğer bullet ailelerinin eski flag davranışı bu dilimde
portlanmış sayılmaz. Ortak player override girişi native gibi yalnız
pozitif hasarı kabul eder;0/negatif değer default skill dalına gider.
Skill/default pistol hasarı, hitgroup çarpanları, tracer/decal/ses,
Clear/ApplyMultiDamage düzeni ve non-player FireBullets değiştirilmedi.

Yerel m_iMaxHealth zaten vardı ve FIELD_INTEGER olarak kaydediliyordu,
ancak başlatılmıyordu. MonsterInit'te mevcut max_health
belirlendikten sonra güvenli integer snapshot alınır. Player Spawn'da
başlangıç kaydı ve geçerli owner handle ile PlayerSpawn callback'i sonrası
yenileme yapılır; maxhealth/starthealth harita config'i dikkate alınır.
Bu, bütün native monster init veya health setter API'sinin portu değildir.
Snapshot daha sonra corpse decal sayacına dönüşen pev->max_health'e
bağımlı kalmaz. Finite pozitif can integer'a kesilir, taşma INT_MAX'e
sınırlanır; geçersiz/<1 veya kayıtsız legacy hedef100'e düşer. Bu güvenlik
fallback'i native bozuk alan davranışının taklidi değildir. Başlangıçta
ölü map NPC'lerinin native özel init yolları henüz doğrulanmadığı için
bu dilimde yeniden yazılmaz; pozitif kayıtları yoksa güvenli fallback
kullanılır, geçerli önceden kaydedilmiş max-health korunur.

Test: iki binary'nin gerçek flag seçim akışı toplam144 emülasyon
senaryosunda (iki pistol × üç max-health × altı hasar × monster/nonmonster
× iki binary) çalıştırıldı. Category/pointer virtual sınırları stub'dır;
signed eşik, koşullu flag seçimi ve branch kodu orijinaldir. Gerçek yerel
FireBulletsPlayer/helper ve sağlık capture metotları ASan/UBSan fixture'ıyla
denetlendi. Player Spawn fixture'ı callback sonrası250 max-health'i ve
önceki silinme/serial/private/edict-reuse güvenliklerini de kontrol eder.
Bu tam hasar fonksiyonu emülasyonu veya canlı gib/oyuncu karşılaştırması
değildir. Diğer bullet aileleri, hitgroup/penetration ve canlı test açık.

## F094 — 9mm/MP5 özel hasar flag'leri (2026-12-02)

Başlangıç hash'leri sabit Windows/Linux referansları kullanıldı. Native
bullet1 ve2, pozitif override için F093'teki aynı monster/max-health
karşılaştırmasına gider; sabit16 eşiği kullanılmaz. Native5/6 ile aynı
DMG_BULLET tabanı, eşik altı/nonmonster NEVERGIB ve eşit/üstü ALWAYSGIB
sonucu iki binary'de doğrulandı. Yerel BULLET_PLAYER_9MM/MP5 artık aynı
helper'ı kullanır; genelleşen helper SvenBulletDamageType olarak adlandırıldı.
Diğer bullet'ların eski politikası değiştirilmedi.

Enum eşlemesi yalnız ad benzerliği değildir: Windows default dispatch
tablosu1011f254, bullet1→1011f110→cvar value104e3944; kayıt adı104e3938
sk_plr_9mm_bullet'tır. Bullet2→1011edbe→value104e396c, adı104e3960
sk_plr_9mmAR_bullet'tır. Linux tablo8d98b4, PIC tabanıb14000 ile
1→328a25 ve2→32888d; cvar tabanlarıb18430/b18408, float değerleri+c
aynı ad/skill ayrımını doğrular. Ham native bullet ID'leri yerel enum'a
kopyalanmadı; yerel semantik enum'lar kullanıldı.

Test: F093'ün gerçek native flag seçim matrisi1/2/5/6 için288 senaryoya
genişletildi. Default skill dispatch ayrıca iki binary'de toplam4 çağrıda
8.5/23.75 test değerleriyle TraceAttack sınırına kadar yürütüldü; iletilen
float ve flags2 doğrulandı. Bu tüm FireBulletsPlayer/TraceAttack motor
emülasyonu değildir. Yerel gerçek metot sanitizer fixture'ı dört bullet,
üç max-health, altı hasar ve iki hedef sınıfını;0/negatif default skill
yollarını, eski pistol davranışını ve kapsam dışı buckshot flag'ini kontrol
eder. Yeni cache/alan/message yoktur; health snapshot, default skill hasarı,
hitgroup, saçılma, tracer/decal, client prediction ve renderer değiştirilmedi.

Kalan: buckshot/native9 özel override yolu, diğer bullet damage türleri,
hitgroup/penetration/mesafe, geçersiz trace/callback ömrü ve canlı karşılaştırma.

## F095 — Buckshot skill kaynağı ve hasar bayrağı (2026-12-03)

Başlangıç hash'leri sabit iki server referansı karşılaştırıldı. Önceki
"buckshot/native9" aday ifadesi aynı bullet ID'si anlamına gelmiyordu:
buckshot'ın doğrulanan native ID'si **7**'dir; native9 ayrı, henüz semantik
olarak eşlenmemiş bir daldır. Yerel enum numaraları native sayılara çevrilmedi.

Windows default dispatch1011f254[7]→1011ef86, skill float'ını104e3994'ten
alır. Cvar descriptor104e3988 adı `sk_plr_buckshot`'tır.1011ef8e'deki
push immediate04000002, DMG_BULLET2'ye ek04000000 bayrağını taşır.
Linux tablo8d98b4[7]+PICb14000→32863b;328676 aynı04000002'yi
TraceAttack argümanına yazar.328695 descriptorb183e0'ı seçer;
float alanıb183ec ve adı yine `sk_plr_buckshot`'tır.

Pozitif override'da native7, Windows1011ec77 tablosundan1011ec85'e,
Linux327bdb tablosundan327be6'ya gider;04000000 eklenir ve daha önce
doğrulanan monster/max-health gib eşiği korunur. Default skill yolunda
bu gib kararı eklenmez. Ek bayrağın tüm hasar alıcılarındaki anlamı henüz
portlanmış sayılmaz; sadece doğrulanan gönderici maskesi uygulanır.
Client health.h'daki aynı bit için eski isim bu çalışma gerekçesiyle
değiştirilmedi; client/prediction/wire değişikliği yapılmadı.

Yerel player buckshot artık default ve pozitif override'da bu bayrağı
korur. Override gib seçimi sabit16 yerine F093 ortak max-health helper'ını
kullanır; nonmonster NEVERGIB'dir. Default skill miktarı, pellet sayısı,
saçılma, ses/decal/bubble akışı ve hasar uygulama sırası değiştirilmedi.
Mesafe zayıflaması tahmin edilerek eklenmedi: incelenen TraceAttack
sınırında skill/override miktarı aynen taşınır; bütün alıcı kodu ve tam
mesafe/penetration davranışı hâlâ ayrı araştırmadır.

Native flag matrisi7 eklenerek360 senaryoya çıktı; default dispatch
iki binary'de toplam6 çağrıyla sınandı. Yerel gerçek metot sanitizer
fixture'ı0/negatif default ve pozitif buckshot override yollarını da kapsar.
Bu tam FireBulletsPlayer/TraceAttack emülasyonu veya canlı gib testi değildir.

Kalan: native9 kimliği/çağıranları, diğer bullet türleri, ek hasar bayrağını
tüketen alıcılar, hitgroup/penetration/mesafe, callback/trace ömrü ve canlı
karşılaştırma. AngelScript ve Steam host sırası değişmedi.

## F096 — MultiDamage hedef ömrü (2026-12-03)

Başlangıç hash'leri sabit server.dll/server.so üzerinde ortak hasar
toplayıcısı doğrulandı. Windows Clear102abbe0, Apply102abc00,
Add102abc30; Linux Clear55eafe, Apply55eb28, Add55eb76'dır.
Windows AngelScript kayıt adapter'ları103142a0→Clear ve103142b0→Apply;
player FireBulletsPlayer1011e8e1 ve32768c aynı Clear yolunu kullanır.
AngelScript adapter'ı burada yalnız fonksiyon kimliğini çapraz doğrular;
VM/API portu yapılmadı.

Native kayıt Windows1050eccc ve Linuxb2d2a8'de pointer/float/int üçlüsüdür.
Clear üç alanı sıfırlar. Add null hedefi yok sayar; yeni flag'leri önce
OR'lar. Hedef değişince eski hedefin hasarını **inflictor/inflictor** ile
uygular, yeni miktarı sıfırdan başlatır; flag birleşimi korunur. Apply
çağıranın inflictor/attacker'ını kullanır ve kaydı tüketmez: araya Clear
girmeden tekrar Apply tekrar aynı hasarı verir. Bu eski attribution ve
repeat semantiği bu dilimde "daha doğru" varsayılarak değiştirilmedi.

İki native uygulama hedefi ham pointer olarak tutar; burada native'de
gizli bir EHANDLE koruması bulunduğu iddia edilmiyor. Yerelde aynı açık
MULTIDAMAGE yapısı korunarak ayrı EHANDLE ile bağımsız güvenlik katmanı
eklendi. Apply öncesi serial, free, FL_KILLME ve private pointer kimliği
denetlenir. Silinmiş hedefin hasarı slotun yeni sahibine taşınmaz.
Add sırasında eski hedefin TakeDamage callback'i yeni hedefi silebilir:
yeni hedefin handle'ı callback öncesi alınır ve sonrası tekrar kontrol
edilir. Geçersizleşirse yeni ham pointer yayınlanmaz. Callback kuyruğu
değiştirmediyse eski flush kaydı temizlenerek ikinci kez vurması önlenir;
Clear/Add ile yeni bir kuyruk oluşturduysa revision kontrolü onu korur.
Unsigned revision yalnız bu dar değişiklik tespiti içindir, ağ alanı değildir.

ServerDeactivate, tekrarlı çağrı için erken dönüşten de önce kaydı/handle'ı
temizler; eski edict dizisi harita sonunda tutulmaz. ServerActivate da entity
Activate callback'lerinden önce boş kuyrukla başlar. Bunlar yerel kaynak
ömrü önlemleridir; orijinal lifecycle'da aynı Clear çağrıları varmış gibi
raporlanmaz.

Normal birleştirme/flush/tekrar Apply yolları iki binary'nin gerçek
talimatlarıyla, TakeDamage sınırı stub edilerek karşılaştırıldı. Gerçek
yerel Clear/Add/Apply ve EHANDLE metotları sanitizer fixture'ında free,
killme, serial/private değişimi, aynı adreste yeniden oluşturma, silinen
yeni hedef, callback'in yeni kuyruk oluşturması ve kendi kendini silen
hedefle sınandı. World index0 için özel bir ret eklenmedi; geçerli
private nesnesi bulunan bütün hedefler aynı kontrolden geçer.

Kapsam sınırı: TraceAttack sonrası impact sound/decal erişimi, shooter/
attacker/inflictor ömrü ve tüm re-entrant hasar oturumlarının izolasyonu
henüz tamamlanmadı. Geçerli yeni hedefle iç içe callback'lerin native
global accumulator üzerine yazma semantiği bu dilimde yeniden tasarlanmadı.
Client/prediction, pellet/hasar değerleri, renderer/launcher ve resvenclient
değiştirilmedi. Canlı ve ARMv7/iOS/save-load karşılaştırması açık.

## F097 — Player mermi isabeti sonrası hedef kimliği (2026-12-03)

Başlangıç hash'leri sabit iki server referansı yeniden denetlendi.
Windows1011ec18–3b ve Linux327b5e–7a/328a8a–ac, null trace hit için
world lookup0 ve edict free/private nesne çözümleme yolunu gösterir.
Native32-bit private offset7c yalnız analiz bulgusudur; runtime koda
taşınmadı. Yerelde eşdeğer world index0 lookup ve SDK Instance kullanılır.

Pozitif özel hasarda Windows1011ed09 ve Linux327c6f virtual TraceAttack
sınırıdır; sonrasında1011ed3f/327d12 impact sound çağrısı vardır.
Arada hedef için serial/private kimlik snapshot kontrolü görülmez.
Windows1011ed49 sonrası bullet0 dalı ve Linux327d19 sonrası eşdeğeri
cam decal'i için hit/free/private kontrolleri yapar; bu tam efekt
eşitliği veya native'de bütün lifecycle guard'larının varlığı değildir.
Yerel pozitif hasarın generic decal davranışı bu dilimde değiştirilmedi;
native ile tüm decal/ses koşullarının eşitliği hâlâ ayrı araştırmadır.

Player FireBulletsPlayer artık trace hedefini hasar callback'inden önce
EHANDLE ile kaydeder. Başlangıçta free/killme/eksik private hedef atlanır;
world fallback bulunamazsa null pointer'a TraceAttack yapılmaz. Null hit
için geçerli world nesnesine çözümleme korunur. Hasar sonrası sound'dan
önce, sound sonrası decal'den önce serial/free/killme/private kimliği
yeniden doğrulanır. Callback trace.pHit'i başka hedefe veya null'a çevirirse
eski isabetin etkileri yeni hedefe uygulanmaz. BULLET_NONE cam dalında
VARS/rendermode erişimi de aynı kontrolün arkasındadır.

Bu, native'de birebir aynı helper bulunduğu iddiası değil, yerel
geçersiz erişim riskine karşı bağımsız korumadır. Geçerli hedefin önceki
TraceAttack/sound/decal sırası, skill/override hasarı ve gib flag'leri
korunur. Geçersiz hedef tek pellet'i etkiler; kalan pellet'ler, bubble
izleri ve son ApplyMultiDamage çağrısı atlanmaz. EHANDLE stack üzerinde,
lookup sabit maliyetlidir; yeni cache, tarama veya allocation eklenmedi.

Gerçek player bullet metodu, health capture ve EHANDLE Get/Set sanitizer
fixture'ında beraber çalıştırılır:180 yerel hasar/flag kombinasyonuna ek
free/killme/serial/private/trace-hit değişimleri, sound callback'inde
kimlik değişimi, eksik hedef/world fallback, miss ve iki pellet içinde
ilk hedefin silinmesi sınanır. F095'in360 native flag ve6 default skill
dispatch kontrolü korunur. Yeni post-impact korumasının kanıtı yerel
sanitizer/çağrı sayısı testidir; bütün native FireBulletsPlayer çalıştırıldı
veya canlı efekt eşitliği doğrulandı denmez.

Kalan: NPC FireBullets karşılığı, shooter/attacker/inflictor ömrü,
MyMonsterPointer gibi daha erken virtual callback'ler, TEXTURETYPE_PlaySound
içindeki callback ömrü, genel nested damage izolasyonu ve native efekt
koşullarının tamamı. Server kapsamındaki bu dilim client prediction'a,
wire/renderer/launcher'a veya resvenclient'e dokunmaz; kullanıcı isteğiyle
ayrı olarak touch-orbit kilit çerçevesinin saydamlığı değiştirildi.

## F098 — Sniper rifle sunucu dilimi ve MP5 alias (2026-12-03)

Kaynaklar kök AGENTS.md içindeki SHA-256 ile sabitlenmiş server.dll/server.so;
orijinal oyun çalıştırılmadı. Metadata ve reload/idle talimatları iki binary'de
Unicorn ile yürütülür; bu, engine callback'leri stub olan dar fonksiyon testidir.

| İşlev | Windows | Linux |
| --- | --- | --- |
| Vtable | 0x1043a510 | 0x00ae4c7c |
| Spawn | 0x10240610 | 0x004e7d80 |
| GetItemInfo | 0x102407f0 | 0x004e7c2c |
| PrimaryAttack | 0x102408b0 | 0x004e80dc |
| SecondaryAttack | 0x10240d00 | 0x004e86ae |
| Reload | 0x10240ed0 | 0x004e8a42 |
| Staged reload helper | 0x102410e0 | 0x004e88d6 |
| WeaponIdle | 0x10240f40 | 0x004e8580 |

**Doğrulandı:** ID23, sıfır tabanlı slot5/pozisyon0, ağırlık10; m40a1 ammo,
clip5/yedek15, ammo_762 pickup5, v/w/p_m40a1 ve w_m40a1clip kaynakları.
Windows ammo model getter0x10250c50, factory0x1024cb30; ammo miktarı ve
kapasite constructor alanlarından okunur. İki platformun ItemInfo'sunda
ammo entity adı ayrı alandır; yerel secondary ammo adına kopyalanmaz.

Primary event sniperrifle.sc; iparam1 son mermi, bparam1 zoom. Fire interval1.8,
dry fire0.15; scoped moving cone0.00873, sabit0; unscoped moving0.07846,
standing0.05234, crouched0.02618; distance8192, native bullet4, tracer2.
Volume1024/flash256; player attack pozu5. Native akış ve mevcut client
event'i karşılaştırıldı; clientin çalışan silah kodu değiştirilmedi.

Zoom FOV20; kapatırken FOV0 kullanıcı default_fov'una dönüş sentinel'ıdır,
90 sabiti değildir. Animasyon uzantıları sniper/sniperscope, clcheck sound20,
kanal3 ve secondary gecikmesi0.6. Native zoom izin koşulu (Windows owner+0x6bc
bit128 ve virtual zoom-enabled hook'ları) henüz yerel bir API'ye eşlenmedi.

Reload: boş anim4, owner gate2.5, finish başlangıcı2.2, atış kilidi3.5;
kısmi anim6, owner gate2.6, idle3.0. Stage5 finish anim5 üretir, idle+1.5,
primary/secondary idle-0.2. Ammo transferi mevcut ortak ItemPostFrame'dedir;
animasyon callback'i ammo üretmez. Yerel player gate idle çağrısını
engellediği için finish animasyonu bağlı silahın Think'inde zamanlanır.
Bu iç yapı uyarlamasıdır; orijinalde Think kullanıldığı iddia edilmez.
Holster/owner kaybı pending stage'i iptal eder; geç frame'de ammo zaten
aktarılmışsa finish ikinci aktarım başlatmaz. Native PrimaryAttack'taki
stage→idle→return kapısı da korunur: çok uzun frame'de transfer Think'ten
önce gerçekleşse bile finish animasyonundan önce atış yapılmaz. Idle aynı
finish helper'ını kullanır; Think ve idle iki kez finish üretemez.
Save alanları yerel semantiktir;
orijinal save binary uyumluluğu veya gerçek save/load testi iddia edilmez.

**Hasar ayrıntısı:** native4 default yolu Windows0x1011ef27/Linux0x00328779
civarında sk_plr_762_bullet.value + 0x01000000 kullanır. Windows cvar
descriptor0x104e3924, value0x104e3930; Linux value0x00b18450. Varsayılan
string0; Sven skill.cfg'nin gerçek değeri yüklemesi gerekir. Pozitif map
override ise 0x01000000'a ayrıca0x04000000 ve max-health'e göre gib bayrağı
ekler. Default ve override aynı maskeyi kullanmaz! İki binary'de432 override
kombinasyonu ve8 skill dispatch çağrısı emüle edilir; yerel gerçek bullet
fonksiyonuyla sniper ve önceki sınıflar test edilir. Yeni yerel enum sona
eklendi, native4 doğrudan HL buckshot enum4 yerine kullanılmadı.

**Alias:** Windows weapon_mp5=0x101e70e0, weapon_9mmar=0x101e70f0,
weapon_9mmAR=0x101e7100 aynı0x101ed6f0 factory'sine atlar. Linux
0x00423a56/5c/62 aynı0x00423d22'ye atlar. Eksik lowercase kayıt CMP5'e
eklendi; bu alias kanıtıdır, bütün MP5 mekaniklerinin eşitliği değildir.

**Sınır:** yeni sniper sunucu otoritelidir (UseDecrement=FALSE, event flags0).
cl_lw1 için çift prediction açılmaz; native weapondata writer ve prediction
köprüsü tamamlanmış sayılmaz. Zoom izin API'si, tam efekt/blood/hitgroup
uyumu, gerçek oyun/save-load ve diğer Sven silahları açık kalır.

## F099 — M249/SAW ve 5.56 mühimmat sunucu dilimi (2026-12-03)

Kök AGENTS.md'deki hash'lerle sabit server.dll/server.so analiz edildi.
Orijinal oyun çalıştırılmadı. Metadata, Linux body hesabı ve her iki
binary'nin staged reload/finish akışı Unicorn ile dar kapsamda yürütüldü;
engine animation/autoaim/time sınırları stub'dır, canlı oynanış kanıtı değildir.

| İşlev | Windows | Linux |
| --- | --- | --- |
| Vtable | 0x10424230 | 0x00ad5fc8 |
| Spawn | 0x101b3640 | 0x003f3416 |
| GetItemInfo | 0x101b37c0 | 0x003f32ac |
| PrimaryAttack | 0x101b3a20 | 0x003f3764 |
| Reload helper | 0x101b3880 | 0x003f3f46 |
| Reload | 0x101b4100 | 0x003f4078 |
| WeaponIdle | 0x101b4170 | 0x003f3d6e |
| Deploy | 0x101b3f50 | 0x003f4416 |

**Doğrulandı:** weapon_m249 ve weapon_saw aynı factory alias'larıdır;
SAW ayrı bir testere silahı değildir. Windows0x101be990/0x101be9a0 aynı
0x101c7030'a, Linux0x003f44dc/0x003f44e2 aynı0x003f4556'ya atlar.
ID24, slot5/pozisyon1, ağırlık20; clip/default200, ammo556/reserve600,
ammo entity adı ammo_556. Secondary ammo yoktur.

**Mühimmat:** Windows ammo_556 factory0x101c6db0 constructor100/600,
vtable0x10429628, model getter0x101c7440 → models/w_saw_clip.mdl.
ammo_556clip factory0x101be8e0 constructor30/600, vtable0x10426c5c,
getter0x101c7410 → models/w_9mmARclip.mdl. Yerel sınıflar bu iki miktarı
ayırır. Mevcut map-config ammo_556 çarpanı200 ayrı sözleşmedir;
entity miktarı100 bulundu diye kanıtsız değiştirilmedi, ayrıca incelenmelidir.

**Model seçimi:** Linux Deploy sonrası0x003f4138 varsayılan legacy=true
ile model cache'in studio bodypart adlarında case-insensitive deploy arar;
bulursa legacy=false yapar (eşleşme0x003f4400). Marker string0x008f078c.
Model dosya adıyla veya silah modu cvar'ıyla seçim yapılmaz. Body hesabı
0x003f40fe: legacy'de clip<8 için8-clip, modern'de clip<=15 için15-clip,
diğer durumlarda0.402 native body kombinasyonu yürütülür.

Yerel uygulama seçili viewmodel yolunun IDST/version10 header/bodypart
tablosunu doğrular; little-endian alanları byte üzerinden okur, hizalanmamış
struct cast yapmaz. Geçersiz length/count/offset veya sonlandırılmamış ad
legacy güvenli varsayılanına düşer. Sekiz girişlik sabit cache W_Precache'de
her harita başlangıcında temizlenir; geçici dosya buffer'ı hemen serbesttir.
Fire/idle/Think başına dosya taraması veya allocation yoktur. Bu kendi
güvenli kaynak okuma katmanımızdır, orijinalin engine model cache'i değildir.
Genel model replacement pipeline uyumu ayrıca açık kalır.

**Atış:** v/w/p_saw, saw_shell; legacy m249_LEGACY.sc / modern m249.sc.
Native event float/bool parametreleri0, iparam1 atış sonrası clip,
iparam2=0'dır; client prediction kaynağındaki cone/body event alanlarını
sunucu sözleşmesi sanıp kopyalamadık. Mesafe2048, native bullet3, tracer2,
moving cone0.06105/standing0.0349/duck0.02618; interval0.08/dry0.15.
Volume1536/flash512 ve muzzleflash. Shared random punch X -= [0,2],
Y += [-0.5,0.5]; suit ammo-empty bildirimi mevcut altyapıyla gönderilir.

**Hasar:** native3 default Windows0x1011eecd sk_556_bullet.value okur,
flags DMG_BULLET. Cvar descriptor0x104e3b2c/value0x104e3b38;
Linux descriptor0x00b1823c/value0x00b18248. İsim sk_plr_556_bullet değildir!
Default0; skill.cfg gerçek değeri sağlar. Pozitif override'a0x04000000 ve
hedef max-health'ine göre gib bayrağı eklenir.504 native override kombinasyonu
ve10 skill dispatch çağrısı, önceki silahları da kapsayarak doğrulanır.
Yerel enum sona eklendi; native3 ile HL .357 enum3 birleştirilmedi.

**Reload:** başlangıç anim2. Legacy owner gate/finish başlangıcı1.5/1.5;
modern3.5/2.5. Stage3 finish anim3, body0; sonraki idle legacy+2.5/modern+3,
primary/secondary=idle+0.1. Idle normalde random[0,4]==1 için anim0/delay9,
aksi anim1/delay13. Native ItemPostFrame stage idle'ını ortak işlemden önce
çağırır (Windows0x101b39f0); yerelde ortak ammo transferi korunur ve ayrıca
player gate sırasında finish animasyonu için tek Think zamanlanır.
Geç frame'de aktarılmış ammo finish tarafından tekrar aktarılmaz; holster,
owner kaybı ve callback'te silinme pending state'i güvenle sonlandırır.

**Sınır:** UseDecrement=FALSE/event flags0 ile sunucu otoriteli fallback.
Native prediction writer/reader köprüsü, tam model replacement, hasar/efekt
ailesinin tüm uyumu, save binary eşitliği ve canlı ARMv7/iOS/PC karşılaştırma
henüz tamamlanmadı. Çalışan cl_dll kaynaklarına dokunulmadı.

## F100 — M16 burst ve yüklü bomba sunucu dilimi

Referanslar F099 ile aynı SHA-256'lı server.dll/server.so; orijinal binary
çalıştırılmadı. Vtable Windows0x10423f6c/Linux0x00ad5b08.
Spawn0x101b2420/0x003f1d88, Precache0x101b24c0/0x003f1e5a,
GetItemInfo0x101b25c0/0x003f1bfc, Deploy0x101b3320/0x003f202e,
Holster0x101b2a60/0x003f20b6, Primary0x101b2af0/0x003f2154,
Secondary0x101b2b80/0x003f2234, Reload0x101b3370/0x003f2d3e,
Idle0x101b33b0/0x003f2dac, burst helper0x101b26b0/0x003f2922.

**Doğrulandı:** iki binary'nin metadata, primary başlangıcı ve secondary
yükleme/ateş talimatları Unicorn'da yürütüldü. Ses, animasyon, RNG, clock,
MakeVectors ve projectile factory bağımlılıkları test dublörüdür; gerçek
oyun/physics veya efekt eşitliği kanıtı değildir.

- ID25; slot2/position3, clip30, ammo556/reserve600, ammo_ARgrenades/reserve10,
  ikinci clip kapasitesi1, weight15. Spawn default ammo60, loaded0 ve pending
  animation8; client prediction constructor'ındaki loaded1 başlangıcı sunucu
  davranışı değildir. v_m16a2/w_m16/p_m16, draw0/extension m16.
- Primary burst3 başlatır, primary deadline+0.5. Burst her due frame'de bir
  mermi, secondary deadline+=0.07; eski deadline geride kalırsa now+0.07.
  Sınırsız catch-up döngüsü yok. Clip0, holster veya owner kaybı burst'ü bitirir.
  ItemPostFrame idle/burst'ü ortak işlemin önünde çağırır; yerel sınıf burst
  devam ederken ikinci bir ortak dispatch yapmaz. Reload6/gate3 burst içinde
  başlamaz. Idle2/3 ve shared random10..15 saniye.
- Native m16a2.sc iparam1 atış ÖNCESİ clip, bparam1 ilk burst mermisi;
  diğer payload0. Mesafe8192/native bullet3/tracer2, cone hareket0.05234,
  standing0.0349/duck0.02618; volume1024/flash256. F099'un556 damage dispatch'i
  kullanılır. Pozitif geçerli pev.dmg override; NaN/Inf/taşan değerler int'e
  çevrilmeden default yola alınır.
- İlk secondary gl_reload sesi/anim8/gate1.5 ile reserve'den1 düşürüp loaded1
  yapar. Sonraki secondary loaded'i0 yapıp anim7, clcheck sound2/3 volume0.8,
  iparam1=2/iparam2=CHAN_WEAPON/bparam1=1 gönderir. Ateş sırasında reserve
  tekrar düşmez; reserve0 olsa bile yüklü son bomba kullanılabilir.
- Native projectile çağrısı0x10163a70/0x0038b7c6: velocity forward1000;
  başlangıç origin+forward16+right6; ayaktayken ek view_ofs*0.5, duck'ta ek0.
  İki gerçek secondary fonksiyonunun bu vektörleri ve+0.8 attack/+5 idle
  sonuçları emülasyonda karşılaştırıldı; engine MakeVectors stub'ı sabit baz
  vektörleri sağlar, açısal dönüşün kendisini sınamaz.
- Native contact factory gravity0.7/avelocity.x2000/nextthink now+0.1 ve
  unsuffixed sk_plr_9mmAR_grenade.value okur. Descriptor Windows0x104e3974,
  value0x104e3980; Linux0x00b183f4/value0x00b18400; default0/FCVAR_SERVER.
  Yerel CGrenade::ShootContact yeniden kullanılıp yalnız M16 örneğinin bu
  parametreleri ayarlanır; mevcut MP5/client yolu değiştirilmez. Contact
  grenade ailesinin native explosion/decal/Think ayrıntıları hâlâ ayrı iştir.

GetSecondaryClip loaded sayısını mevcut CurWeapon yazıcısına verir;
SecondaryAmmoIndex sanal override'ı gerçek reserve indeksini döndürür.
Yüklü bombası kalan silah CanDeploy/IsUseable'da kullanılabilir sayılır.
Holster loaded ammo'yu silmez; drop/yeniden pickup'ta silah nesnesinde korunur.
Yedi save alanı owner/burst/loaded/damage ve üç absolute timer'dır.
UseDecrement=FALSE, event flags0 sunucu otoriteli fallback'tir; native
prediction writer, genel replacement ve save binary uyumluluğu uygulanmadı.
Client kaynaklarına dokunulmadı; mevcut event görsel/ses eşitliği canlı test
ister. Tüm P5 veya dokuz bağımsız silah tamamlanmış sayılmıyor.

## F101 — Uzi/akimbo sözleşmesi ve gerçek ammo_uziclip

Referans hash'leri F099/F100 ile aynı. Windows weapon vtable0x1044093c,
Linux0x00aefe4c. weapon_uzi ve weapon_uziakimbo export'ları aynı factory'ye
atlar: Windows0x1029b1c0/0x1029b1d0→0x102a0ba0,
Linux0x00553da4/0x00553d9e→0x00553edc. Bu, yalnız iki adın alias olduğu
anlamına gelmez: Spawn classname'i okuyup çift silah başlangıcını ayırır.

**Doğrulandı:** GetItemInfo Windows0x10273c60/Linux0x00551d70 her iki
binary'de Unicorn ile tek/dual state için yürütüldü. ID17, slot1/position3,
clip32/default metadata32,9mm reserve250, ammo_uziclip kaydı, secondary ammo
yok ve flags32. Weight single15/dual20; mode değişince aynı silahın metadata'sı
da değişir. Linux Spawn0x00553840 dual classname'de ikinci clip32 başlatır.

Native extra writer Windows0x10274db0/Linux0x00551e1e:
iuser1 primary ammo index, iuser2 reserve, iuser3 dual bool, iuser4 ikinci
clip. Her iki binary'de iki mode×dört clip değerinde gerçek talimatlar
yürütüldü. Bunun yerel GetWeaponData'ya port edildiği ileri sürülmez;
clientin mevcut Decode alanlarıyla sözleşme aynı, client değiştirilmedi.

**Araştırılan, henüz portlanmayan:** Linux reload0x0055355e →
özel helper0x00553372 → generic multi-clip helper0x00560ce8.
Single anim3/gate2.5. Dual bir taraf doluyken diğerine anim10 veya11/gate1.8;
iki taraf boşken anim12 isteği shared RNG ile ilk tarafı seçip ikinci
animasyonu ayrı state alanında saklar. Reload ilerleticisi0x005521fc
(vtable+0x270) iki fazı işler. Clientteki tek callback'te right→left transferini
sunucu sözleşmesi sanarak kopyalamamak gerekir; fazların transfer anları ve
iptal/holster/drop korunumu ayrıca doğrulanacak. Duplicate pickup akışı
0x0055394e, ikinci sahiplik/çift kullanım seçimi0x00553710, toggle
0x00553b8c ve ikinci silahı ayırma0x00553c22'de görülüyor; tam karşılaştırma
henüz yok. Bunlar canlı uyumluluk veya tamamlanmış implementasyon değildir.

**Uygulandı:** ammo_uziclip. Factory Windows0x1029b1e0,
Linux0x00553ffc; generic ammo tabanı üzerine count32, name9mm, carry250.
Model getter Windows0x102a21d0/Linux0x00553dcc→models/w_uzi_clip.mdl.
Generic AddAmmo Windows0x10137df0/Linux0x00333ff4 GiveAmmo başarısızlığını
-1 ile sınar; başarıda CHAN_ITEM3, items/9mmclip1.wav, volume1/attenuation0.8
sesini recipient'e değil pickup entity'sine bağlar.

Factory alanları ve model getter iki binary'de yürütüldü; allocator/base
constructor/Spawn stub'ları kullanıldı. Gerçek native AddAmmo, GiveAmmo
başarı ve ret durumlarında yürütülerek count/name/carry, sesin pickup'a
bağlanması ve başarısız pickup'ta ses olmaması karşılaştırıldı. Yerel sınıf
mevcut ammo yaşam döngüsünü kullanır; map entvars.model override'ını korur,
GiveAmmo callback'inde kendi entity'si silinir/değişirse ses için eski
pointer'ı kullanmaz. Ortak9mm limitleri/diğer pickup miktarları değiştirilmedi.

Native ammo Spawn/Touch/respawn, generic model/sound replacement, map-config
adet çarpanı ve Uzi silah state makinesi kapsamı tamamlanmadı. Default
model/ses/pickup alanları kanıtlıdır; tüm generic ammo davranışı portu değildir.

## F102 — Ortak şarjör aktarımı ve Uzi duplicate pickup ön eki

Referanslar F101 ile aynı pinned SHA-256 kimlikleridir; binary değiştirilmedi.
Windows0x102aab40 (thiscall, üç argüman), Linux0x0056006a
(cdecl, this ve üç argüman) ortak şarjör aktarım helper'larıdır.
**Doğrulandı:** clip referansı ve ammo index alır; min(maximum-clip,reserve)
kadar clip'i artırıp reserve'ü azaltır. TabulateAmmo veya engine callback'i
yoktur. Uzi reload ilerleticisi sağ/sol clip referanslarıyla bunu çağırır.
Her iki binary gerçek talimatları, iki sıra ve700 toplam şarjör çifti
üzerinde1400 çağrıyla yürütüldü. Bu test reload faz zamanlamasını çalıştırmaz.

Yerel server-only TransferReloadAmmo ortak ItemPostFrame reload tamamlanmasına
bağlandı. Geçersiz index, null owner, negatif/kapasite üstü clip, sıfır/negatif
reserve ve kapasite güvenle no-op olur. Native geçersiz girdi davranışı
kopyalanmaz; geçerli girdilerde aktarım ve korunumu aynıdır. Hesaplamadan önce
clip>=0 ve maximum>clip kontrol edildiği için çıkarma/int toplama taşmaz.
Ham owner pointer'ının ömrünü bu helper garanti etmez; geçerli owner önkoşulu
mevcut ItemPostFrame çağıranındadır. Client reload yolu değiştirilmedi.

**Doğrulandı, yalnız ön ek:** Uzi duplicate Windows0x10273d70 ve
Linux0x0055394e girişlerinde ID17 ve mevcut silahın ikinci Uzi sahibi olmama
koşulu vardır. Gelen silahın pozitif iki clip toplamından en fazla32 mevcut
silahın ikinci clip'ine taşınır;32 üzeri gelen silahın default ammo alanına
eklenir. İki clip de<=0 ise ikinci clip32 atanır, default ammo değişmez.
Bu son durum taze/düşmüş silah ve sonraki extraction akışından bağımsız
bir mühimmat üretimi sonucu olarak yorumlanmamalıdır.

İki native binary'de144 durum (-1/0/1/16/31/32 clip çifti ve0/32 default)
gerçek talimatlarla Windows0x10273ded/Linux0x005539af sınırına kadar
yürütüldü. Bu sınır generic ExtractAmmo çağrısından öncedir. Mevcut primary
clip ve gelen iki clip bu noktada değişmez. Sonraki extraction, ownership
toggle, animasyon, pickup bildirimi ve drop bölünmesi henüz portlanmadı.
Uzi reload helper0x00553372 →0x00560ce8 ve0x005521fc ilerleticisinin iki
fazı ayrı bir uygulama dilimidir. Native bullet9 özel dispatch'i plain
DMG_BULLET ve verilen damage kullanır; bunu yerel9mm enum'una körlemesine
eşlemek için yeterli kanıt yoktur.

## F103 — Reload başlangıcı ve Uzi iki fazın transfer zamanlaması

F101/F102 pinned server.dll/server.so kimlikleri korundu. **Doğrulandı:**
Windows0x102aa390/Linux0x00560ce8 ortak reload başlangıç helper'ı,
maximumClip/animation/delay/body/currentClip/ammoIndex alır. Reserve>0 ve
min(maximumClip-currentClip,reserve)!=0 ise owner nextAttack=now+delay,
animation, weapon body, inReload ve idle=now+3 kurulur. Bu çağrıda clip veya
reserve aktarılmaz. Her iki binary'de40 başlangıç durumu gerçek talimatlarla
karşılaştırıldı. Saat, UseDecrement ve animation engine çağrıları kontrollüdür;
native animation callback'inin mesaj göndermesi bu testin kapsamında değildir.

Yerel server-only StartReload eklendi; mevcut DefaultReload buna normal
primary clip/index ile delegasyon yapar. Farklı clip/index ile başlangıç
artık mevcut ortak altyapıda mümkündür; virtual tablo veya nesne alanı eklenmedi.
Geçersiz index, null owner, negatif/dolu/kapasite üstü clip, reserve<=0,
geçersiz kapasite, negatif/NaN/Inf süre ve sonlu olmayan deadline reddedilir.
Native hatalı girdi aritmetiği kopyalanmaz. Body, mevcut SendWeaponAnim'in
pev->body alanını kullanan göndericisiyle uyum için mesajdan önce ayarlanır;
böylece server reload body parametresi artık gerçekten uygulanır. Client
DefaultReload dalı değiştirilmedi. Ortak ham owner pointer'ının ömrü ve
SendWeaponAnim callback re-entrancy koruması bu dar dilimde çözülmüş sayılmaz.

**Doğrulandı:** Uzi staged başlangıç Windows0x10274ac0/Linux0x00553372;
ilerleme Windows0x10274870/Linux0x005521fc. Request12, ilk anim10/11 ve
diğerini queued olarak kurar; phase1 sonunda yalnız seçilen şarjör doldurulur.
Gate dolmadan hiçbir şarjör değişmez. Reserve kalırsa diğer anim, owner gate
ve idle+1.8 kurulur; queued=-1 olur. İkinci gate geçince ikinci şarjör
doldurulur ve inReload temizlenir. İlk transfer sonrası reserve0 ise queued
temizlenir; takip eden ilerleme çağrısı inReload'u kapatır. Aktarılan mermi
iki şarjör ve reserve arasında korunur; tamamlandıktan sonra tekrar çağrı
ikinci kez transfer yapmaz.

Owner entvars+0x180'de0x1 veya0x800 basılıysa ilk transfer yapılır, fakat
queued ikinci faz başlamaz ve inReload kapanır. Bu maskenin IN_ATTACK ve
IN_ATTACK2 eşlemesi ortak entvars/button düzenine dayalı **güçlü çıkarım**;
maskenin etkisi iki binary'de gerçek yürütmeyle doğrulanmıştır. Bunu ilk
şarjörün doldurulmasını geri almak olarak uygulamak doğru değildir.

60 timeline senaryosu iki binary toplamıdır: iki ilk taraf, beş reserve
(1/31/32/33/64) ve üç button maskesi. Request12 gerçekten çağrılır ve queued
durum native helper tarafından kurulur; fixture elle ikinci fazı yaratmaz.
Windows shared RNG'nin gerçek inline kodu, iki ilk tarafı sağlayan seed'lerle
çalıştırılır; Linux shared RNG çağrısı0/1 dublörüdür. Saat/animation/oyuncu
animasyonu dublörleri, metadata clip32 ve geçerli owner handle fixture'ı
kullanılır. Canlı reload animasyonu/prediction veya tüm weapon frame dispatch'i
testi değildir. Yerel Uzi iki fazlı state makinesi henüz eklenmedi; bu dilim
ortak başlangıcı uygular ve bir sonraki sınıf portunun zamanlama kanıtını kapatır.

## F104 — Tek/çift Uzi çalışan server sınıfı ve iki sözleşme düzeltmesi

Referans kimlikleri F101/F102/F103 ile aynı pinned SHA-256 değerleridir.
Yeni CSvenUzi iki export'u aynı sınıfa bağlar, canonical weapon_uzi adı,
ID17/slot1/position3/flags32/clip32/reserve250, weight15/20 kullanır.
Spawn çift varyantta ikinci clip32 ve default primary ammo32 kurar;
native Linux0x00553840–0x005538e9 bunu gösterir. Respawn wrapper
0x005538ea–0x0055394d yeni kopyanın mode'unu düzeltip dual ise left32
kurar; yerel override canonical isim nedeniyle çift varyantın kaybolmasını
önler. Metadata ve factory F101 native testleriyle desteklenir.

### Atış ve hasar

**Doğrulandı:** Linux Primary0x0055302c, fire helper0x0055288e.
Singlemode1/anim5, primary mevcut ve left0 mode2/anim14,
primary0 ve left mevcut mode3/anim13, ikisi mevcut mode4/anim15.
Mode4 iki mermi ve iki clip azalması; diğerleri ilgili tek clip'i azaltır.
Atış aralığı0.07, dry0.15, idle shared random10..15 saniye.
Single hareket/ayakta/duck cone0.05234/0.0349/0.02618;
dual0.08716/0.06976/0.06105. Normal volume1024/flash256.
Native event flags1 ve bütün float payload'ları0, iparam1 anim değeridir.
Yerel server UseDecrement=FALSE/flags0 ile mevcut event alıcısına bağlanır;
native prediction tamamlandı sayılmaz. Native FireBullets içinde gönderilen
özel argüman2 ve tam penetration/trace zinciri yerel FireBulletsPlayer
üzerinde birebir port edilmiş değildir; bu combat altyapısının açık maddesidir.

Native skill descriptor Linux0x00b18304→sk_plr_uzi; value0x00b18310.
cvttss2si ile skill'in tamsayı kısmına pozitif map dmg eklenip tekrar int'e
çevrilir. Ek bir predicate0x004acbdc(2,owner) başarıda+3 sağlar; bu
predicate'in rolü henüz doğrulanmadığı için yerelde ödül/perk uydurulmadı.
Gold player model seçimi aynı predicate'i kullanır; varsayılan modeller
çalışır, özel ödül seçimi açık kalır.

Native bullet9, Windows0x1011ec4b→0x1011edcb ve Linux0x00327b89→
0x00327e94 dispatch'inde pozitif override yolundaki gib sınıflamasını atlar.
İki binary'de0/1/17/100/10000 hasar gerçek TraceAttack çağrı sınırına kadar
yürütülerek yalnız DMG_BULLET ve verilen hasar doğrulandı. Yerel bullet12
eklendi; önceki enum değerleri korunur. Hasar0 iken9mm skill fallback'i yoktur.
Bozuk/negatif/sonlu olmayan cvar ve map damage, integer taşması güvenle
ele alınır; bunların native bozuk girdi davranışının aynısı olduğu iddia edilmez.

Gerçek Linux Primary ve fire helper birlikte dört modda yürütüldü; event,
clip değişimleri, skill13.75+map2.25→15, cone girdileri,0.07 ve10 saniyelik
ilk idle örneği doğrulandı. Engine/event/SetAnimation/gun position/autoaim,
spread seçim fonksiyonu ve asıl bullet tracing dublördür. Cone helper'a
verilen native üç sabit karşılaştırılır; gerçek çarpışma/hasar uygulaması
bu dört senaryonun kapsamında değildir.

### Pickup ve HUD düzeltmeleri

**F102/F103 yorum düzeltmesi:** Windows0x102a9590/Linux0x0055d00a
koşulsuz ExtractAmmo değildir. Incoming spawnflag4096 açık ve metadata
flags16 kapalıysa virtual extraction'a geçer; aksi halde FALSE döner.
İki binary'de8 gate senaryosu gerçek helper'la doğrulandı. Normal duplicate
ikinci clip'i kurar ama ekstra default ammo grant'i yapmaz. Yerel dönüşüm,
bu gate'i uygular; GiveAmmo callback'i için input/default state önceden
commit edilir ve sonra incoming/weapon/owner handle'ları yeniden denetlenir.
Tüm native ammo grant/Touch/respawn/CheckRespawn zincirinin eşitliği halen açık.

**F1 yorum düzeltmesi:** Windows UpdateClientData0x102aac90 içindeki
0x102aacbd–0x102aace5, Linux0x0055c094–0x0055c121, state4'ü dual
mode byte'ından üretir; inReload alanından değil. İki binary'de32 durum
aktif/target/dual/reload matrisiyle doğrulandı. Yerel GetWeaponHUDFlags
varsayılan0, Uzi dual4; shared UpdateClientData eski reload→4 eşlemesini
kullanmaz. Bütün eski payload uzunlukları ve ID kaydı korunur.

### Uygulama sınırı

Single/dual deploy, fire, toggle, son clip normalizasyonu, staged reload,
owner/weapon handle kontrolleri,10 save alanı, ammo ve global precache
uygulandı. Hareket/fps başına catch-up mermi döngüsü yoktur; bir çağrı bir
atış grubudur. İkinci şarjör ayrı reload kapısında aktarılır; holster ve
geçersiz owner reload'u keser, tamamlanan şarjör geri alınmaz.

Native split-drop0x00553c22/Windows0x10275070 mevcut player drop interface'ine
henüz bağlanmadı: şimdilik iki Uzi birlikte weaponbox'a gider. Bu bir no-op
değildir ama native tek Uzi'yi bırakıp diğerini elde tutma eşitliği değildir.
Gold/perk seçimi, model/sound replacement, tam penetration/combat,
native prediction, gerçek save/load/map/strip/drop karşılaştırması ve
ARMv7/iOS cihaz regresyonu açıktır. Başka silah aileleri tamamlandı sayılmaz.

Tek Uzi deploy'da native0x00553200–0x00553263 weapons/uzi/deploy.wav
volume0.7/attenuation0.8/pitch100 gönderir; çift mod bu dalı atlar. Yerel
deploy sesi aynı koşulda eklendi. Reserve0 ile çift reload'un queued alanı
temizlendikten sonraki takip eden cleanup çağrısı da korunur; ikinci kez
ammo vermez. Animasyon/Think başına tarama veya geçici allocation eklenmedi.

## F105 — Uzi respawn ve ortak callback ömrü (2026-12-04)

Referans hash'leri F104 ile aynıdır. Linux server.so0x005538ea–0x0055394d
Uzi respawn wrapper'ı Unicorn ile yürütüldü; yalnız ortak factory/helper
0x0055b4c0 ve SetMode0x00553710 çağrıları kontrollü callback ile değiştirildi.
Null factory sonucu doğrudan döner. Oluşturulan silahın modu kaynaktan
farklıysa SetMode(replacement, sourceMode,1) çağrılır; bu geçiş çift moda
ise sol clip32 yapılır. Mod zaten aynıysa sol clip'e dokunulmaz.
Bu, wrapper dallarının kanıtıdır; engine factory/save/map runtime testi değildir.

Yerel Respawn zaten virtual'dır: CBaseEntity::Respawn'dan kalıtılan virtual
özelliği CBasePlayerItem deklarasyonunda tekrar virtual yazılmasa da korunur.
Dolayısıyla ABI/deklarasyon değişikliği gerekmez. Önceki Uzi fixture'ı bu
kalıtımı modellemiyordu; düzeltildi ve gerçek CheckRespawn üzerinden base
pointer dispatch testi eklendi. Bir dispatch bug'ı bulunmuş sayılmaz.

Gerçek açık ortak CBasePlayerItem akışındaydı: WeaponShouldRespawn,
VecWeaponRespawnSpot, Create, DROP_TO_FLOOR veya FlWeaponRespawnTime
callback'leri sonrasında ham this/yeni entity tekrar kullanılıyordu.
EHANDLE/serial ve FL_KILLME kontrolleri eklendi; kaynak callback sırasında
silinirse yaşayan replacement kaldırılmak üzere işaretlenir, işlem NULL döner.
Replacement silinir/serial değiştirirse eski pointer'a yazılmaz ve yeni serial
sahibi entity kaldırılmaz. Normal sırada respawn noktası→Create→gizle/think→
eski silahı floor'a indir→respawn zamanı korunur; her frame tarama eklenmedi.

Split-drop araştırması: server.so0x00553c22–0x00553d9c statik akışında önce
NormalizeClips0x00553b1e, sonra yeni weapon_uzi oluşturma görülür. Yeni
silahın defaultammo'su0, primary clip'i eski left clip olur; eski left0,
ikinci silah sahipliği false ve mod single yapılır. Eski silah aktifse
Holster ve anim6 deploy helper'ı çağrılır. Tek silahın varsayılan helper'ı
0x0055acac yalnız this döndürür; bu helper ayrıca Unicorn'da yürütüldü.
Player caller'ın ammo/switch/box ve başarısızlık sözleşmesi henüz doğrulanmadı.
Bu nedenle drop mekanizması tahminle değiştirilmedi; iki Uzi birlikte drop
yerel sınırlaması sürüyor. Windows split akışı bu dilimde yürütülmedi.

## F106 — Uzi split-drop ve ortak drop/deploy güvenliği (2026-12-04)

F105'teki açık player caller bulundu: pinned server.so0x004a41e2–0x004a43c3.
GetWeaponPtr vtable+0x220, drop-item hook+0x22c çağrılır. Dönen item kaynakla
aynıysa +0x210 detach çağrısı, farklıysa eldeki kaynak korunur. Metadata'nın
birinci ammo adı çözümlenir; regular silah için reserve/2 aşağı yuvarlanarak
aktarılır ve oyuncudan bu miktar çıkarılır. Tek sayıda kalan mermi korunur.
World-drop helper0x004a4018(player, returnedItem, reserveAmount,0,1,1)
son adımdır. Caller24 source/returned/reserve/ammo-index kombinasyonunda
Unicorn ile yürütüldü; item seçimi/cast/timer/detach/world callback'leri
kontrollü, gerçek world Touch veya gameplay testi değildir.

Linux Uzi split0x00553c22–0x00553d9c128 right/left/reserve/active durumunda
yürütüldü. NormalizeClips0x00553b1e gerçek kod olarak çalışır; source primary0,
left>0 ve reserve<=0 ise önce left primary'ye geçer. Bu owner kontrolü aktif
silah olmayı gerektirmez. Ardından yeni Uzi primary'si kalan left, defaultammo0;
source left0, ikinci silah sahipliği false, single mode. Kaynak aktifse
Holster+anim6 deploy; değilse aktif silaha dokunmaz. Factory/SetMode/isim
sunumu/Holster/deploy helper'ları kontrol edildi, tüm engine çalıştırılmadı.

Windows server.dll0x10275070–0x102750d7 clip prefix'i64 durumla yürütüldü;
NormalizeClips0x102751e0 gerçek kod olarak çalışır. Aynı right/left/default
ve ikinci silah sonuçları doğrulandı. Windows'un sonraki model/owner/deploy
akışı bu testte yürütülmedi; bu bölüm statik karşılaştırmadır.

Yerel server-only HasExtraDrop/PackDrop item arayüzü oyuncu drop yoluna
bağlandı. Genel oyuncu kodu Uzi adına/ID17'ye göre branch yapmaz; normal
silah PackWeapon, Uzi ikinci silahı varsa ayrı single Uzi üretir. İki virtual
hook yalnız yerel sunucu C++ arayüzüdür; original binary plugin ABI desteği
anlamına gelmez, ağ biçimi değişmez. Elde kalan Uzi aynı item/list/weapon
bit'i ile korunur; left0 ve CurWeapon dual bit'i temizlenir. Aktifse anim6,
single deploy timing ve mevcut single deploy sesi kullanılır. İki Uzi tek
modda taşınıyor olsa bile ikinciyi ayırma uygulanır.

Güvenli yerel uyarlama olarak box ve clone allocation/Spawn/PackWeapon
başarılı olmadan source clip/ownership değiştirilmez; owner/item/box serial,
source slot üyeliği ve factory sırasında değişen clip/ammo kontrol edilir.
Recursive drop oyuncu başına yalnız devam eden çağrı süresince engellenir;
başarısız işlem sonraki drop'u kilitlemez. Varsayılan silah drop'unda da
NULL argüman, bounded arama, allocation/packing failure ve32-bit ownership
shift sınırı denetlenir. Named inactive drop gereksiz silah değiştirmez.
Reserve'den yalnız PackAmmoCount'un gerçekten paketlediği sayı çıkarılır;
önceki /=2 işleminin tek sayıda mermi kaybetmesi giderildi.

DefaultDeploy'nin server dalında CanDeploy/TabulateAmmo/SendWeaponAnim
sonrası owner/weapon handle kontrolleri eklendi. Önceki Uzi fixture'ı bunu
basitleştiriyordu; şimdi gerçek DefaultDeploy gövdesi kullanılır ve deploy
animasyonu/sesi sırasında C++ owner/weapon delete senaryoları sınanır.
Client dalının eski işlemleri/timer hesabı korunur; canlı prediction eşitliği
veya tüm SendWeaponAnim iç callback'lerinin güvenliği iddiası değildir.

Sunum halen HLSDK weaponbox'tır; native çıplak world-weapon modeli/Touch,
drop cooldown/mesafe, mp_dropweapons politikası ve tüm pickup lifecycle'ı
birebir portlanmadı. Death drop yolu bu yeni split hook'a zorla bağlanmadı.
F102/F104 native conversion prefix'inin incoming iki clip'i boşken left32
varsayılanı korunur; manuel AddDuplicate testi gerçek Touch kabul koşulunu
kanıtlamaz. Gold/perk ve native prediction açık. Canlı test yapılmadı.

## F107 — Minigun ilk sunucu dilimi ve internal slot sınırı

Referanslar baştaki sabit SHA-256'lı server.so/server.dll'dir. Linux factory
export4013c8, vtablead8b4c; Windows export101c6ce0, vtable10423ca8.
Linux GetItemInfo3ffc5c ve Windows karşılığı Unicorn üzerinde yürütüldü:
ID21, HUD slot9/position1, primary556/reserve600, clip-1, flags0x46,
weight25. Native genişletilmiş metadata'nın ammo_556/100 alanları pickup
entity/count'tur; yerel secondary ammo alanına kopyalanmadı. Spawn3ffde4
default400, w_minigun ve clip-1 kurar; mevcut ammo_556 entity'si paylaşılır.

Internal iItemSlot Linux4013d4 →4. M2493f44e8 ve sniper4e8afe →3.
Windows vtable+220, Linux+224 fonksiyonları üç silah için yürütüldü ve
sonuçlar aynı. HUD slot ile server liste bucket'ı ayrı sözleşmedir.
Yerel M249/sniper return6, MAX_ITEM_TYPES6 dizisinin dışına taşıyordu;
return3 yapıldı. AddPlayerItem NULL/slot<0/slot>=MAX_ITEM_TYPES reddeder
ve doğrulanan bucket'ı saklar. Bu dar kontrol tüm pickup callback/reentry/
linked-list ömrünü güvenli hale getirmiş değildir; onlar ayrıca incelenmeli.

Primary4005c4: başlangıç spin event mode1/flags10, anim6, üç timer+1.0;
Secondary400e64 başlangıç+0.9/flags2, devam mode0/anim8/timer+0.4.
Idle4011e8 spin kapatırken mode2/flags10, attack+0.5 ve idle+2.
Bu dört native dal Unicorn'da gerçek timer/event çağrılarıyla yürütüldü;
model/speed/engine sound yardımcıları kontrollü test sınırıdır.
Statik fire dalı: iki bullet, dist4096, native bullet3 (yerel556 enum11),
tek reserve tüketimi, primary+=0.06; deadline gerideyse now+0.06.
Hareket/standing/duck cone0.08716/0.06105/0.04362, anim9;
ammo0 mode0/anim8 ve primary/idle+0.06. Reload3ffd0c gerçek boş ret'tir.
Sualtı/ladder ret dalı+0.15; native ladder helper49e382 içindeki private
flag64 istisnasının anlamı henüz bilinmiyor; yerel MOVETYPE_FLY engeli kısmidir.

Yerel yeni CSvenMinigun server-authoritative'dir (UseDecrement FALSE).
Gerçek mevcut client event yolu ses/shell üretir; native fire eventflags1
yerine0 ile prediction olmayan yerel sahibin efekti korunur. Native spinup'ın
ek server ses çağrısı, mevcut client event sesini iki kez üretmemek için
eklenmedi. ShouldWeaponIdle FALSE yerel scheduler adaptasyonudur: catch-all
idle, native fire'ın güncellemediği idle deadline yüzünden her atışı kapatırdı.
Client kaynaklarına yeni prediction tahmini eklenmedi.

Native speed helper40022c, önceki contribution'ı player private float608'e
geri ekler; state1/2/3 için0.99/0.33/0.67 çıkarır, pev.fuser4=1 yapar,
418626 helper'ını çağırır. Bu başka player modifier'larla ortak birikimdir;
yerel maxspeed/gravity'ye tahminle eşlenmedi. Heavy hareket/jump, tertiary
alias, ladder istisnası, native prediction ve world drop/policy açık.
Save owner/spin/damage ve üç absolute timer alanıyla yerel döngü içindir;
orijinal save binary uyumluluğu veya canlı save/load doğrulaması değildir.

## F108 — Minigun heavy hareket ve player hız uygulaması

Aynı sabit hash'li referanslar kullanıldı. Linux40022c ile Windows101b2120
gerçek gövdeleri Unicorn'da60 geçişle yürütüldü: state0/1/2/3 contribution
0/0.99/0.33/0.67. Önce eski contribution geri eklenir, sonra yenisi
çıkarılır; aynı state tekrarında refresh yapılmaz. Linux private player608,
Windows5f4 hız faktörüdür; bu offsetler yalnız araştırma/testtedir.
Mode>0 pev.fuser4=1, mode0=0; bu alan gravity değildir, ortak pmove'daki
zıplama engelidir. Mevcut PM_Jump zaten bunu uyguluyordu. Server Jump
animasyon/ground-conveyor yolu da aynı flag ile erken döner.

Linux418626 genel özellik uygulayıcısı sonunda49ba1e hız helper'ına
gider. 49ba1e base6e8 veya override6ec>-1 seçer, hız faktörü608 ile
çarpıp ceilf yapar; friction604*614>1 ise sonucu friction'a bölüp tekrar
ceilf yapar. Sonuç pev.maxspeed'e yazılır, değiştiyse engine callback'i
çağrılır. Bu gerçek hesap72 base/override/factor/friction kombinasyonunda
yürütüldü; yalnız libc ceilf ve engine bildirimi fixture sınırıdır.

Alan tanımı entvars yazıcısıyla çapraz kontrol edildi:41891e çıktısı
entvars11c=gravity,418930 çıktısı120=friction. Hız helper'ının604*614
çarpımı ikincisidir; gravity ile karıştırılmadı. Yerel test gravity7 iken
hızın değişmediğini, friction>1 iken ek ceil bölmesini kontrol eder.

Yerelde server-only item GetMovementSpeedReduction/BlocksJump arayüzü ve
player UpdateWeaponMovement kullanılır; weapon adı/ID branch'i yoktur.
Minigun deploy/idle state2, spin başlangıcı3, primary devamı(ammo0 dahil)1,
holster0 üretir. Alt durumlar save FIELD_INTEGER ile korunur; geçersiz
state restore reddedilir. Player'ın uygulanmamış temel hız/son uygulanan
hız/jump tabanı ve iki sahiplik bayrağı da kendi save şemasında korunur.
PreThink ile tekrar değerlendirme attack cooldown'dan bağımsızdır.

Yerel hız, korunmuş temel maxspeed*(1-reduction) üzerinden iki aşamalı ceil
ile hesaplanır. Engine sınırladığı son değer takip edilir; aynı frame'lerde
tekrar uygulama hızı giderek düşürmez. Başka kod doğrudan maxspeed veya
fuser4 değiştirirse yeni değer temel alınır; değişmeden kalan kendi etkimiz
silah bırakılınca geri alınır. Spawn takip durumunu/jump flag'ini sıfırlar;
ölüm/observer/aktif silahın kaybolması sonraki değerlendirmede temizler.
Getters ve engine callback'lerinde handle/serial/ownership kontrolleri vardır.
Client kaynakları veya mevcut uzak-server pmove davranışı değiştirilmedi.

Sınır: native ortak additive speed/gravity özellik sisteminin tamamı henüz
yoktur. Birden çok native özellik aynı anda player hız faktörünü değiştirirse
bu yerel temel-hız adaptörünün onların toplam formülüyle eşitliği kanıtlanmış
değildir. Doğrudan harici hız yazımını koruma, bütün native perk/feature
stack'inin portlandığı anlamına gelmez. Ladder private flag64 istisnası,
tertiary ve native prediction/world policy hâlâ açıktır. Canlı test yapılmadı.

Sonraki araştırma ipucu: monster_barnacle ailesindeki2d8c8a/2d8d9c,
victim handle'ından player'a gidip private6cc bit64'ü kurar;2d85b9 aynı
victim'de temizler ve MOVETYPE_WALK'a döndürür. Grapple2db2dd de bu flag'i
okur. 49e382'nin MOVETYPE_FLY istisnasının barnacle tutulması olduğu
**güçlü çıkarım**dır. Yerel PFLAG_ONBARNACLE değeri4 olduğundan ham64
kopyalanamaz; isim bazlı semantik eşleme ve yakalama/release testi sonraki
dar dilimde doğrulanmalı. Bu tur minigun ladder dalı değiştirilmedi.

## F109 — Minigun barnacle/merdiven ayrımı

F108'deki aynı hash'li binary'ler kullanıldı. Linux49e382 ile Windows101fdb00
restriction helper'ları toplam40 flags/movetype kombinasyonunda yürütüldü.
Doğrulanan mantık: MOVETYPE_FLY && !(physicsFlags & 64). Linux flags offset
6cc, Windows6bc'dir. Sonuç AL boolean'ıdır; Windows tüm EAX'ı sıfırlamak
zorunda değildir. Bit4 veya128 tek başına istisna sağlamaz.

Linux monster_barnacle victim yolundaki2d8d9c OR64 ve release2d85b9 AND~64
prefix'leri gerçek instruction olarak yürütüldü; diğer bitler korunur.
Victim handle'dan player'a giden statik çağrı yolu F108'de kayıtlıdır.
Bu iki prefix'in yürütülmesi bütün barnacle AI/Think veya tam release
zincirinin canlı doğrulaması değildir. Yerel FBecomeProne/Released aynı
semantiği PFLAG_ONBARNACLE ile sağlar; yerel bit değeri4 korunur.

Linux gerçek minigun Primary4005c4/Secondary400e64 testinden sahte ladder
helper kaldırıldı. Artık gerçek49e382 çağrılır. On ek giriş kombinasyonu:
normal FLY reddi, held+FLY izni, ilgisiz bit4+FLY reddi, held+FLY+water3
reddi ve WALK izni. Reddedilen dalda event yok/timer+0.15; izin verilen
dalda primary spinup1.0, secondary0.9 görülür. Model/speed/sound engine
yardımcıları hâlâ kontrollü fixture'lardır.

Yerel minigun primary/secondary artık raw MOVETYPE_FLY yerine bu semantik
ayrımı uygular: ladder'da ateş/spin engelli, barnacle tuttuğunda mümkün;
waterlevel3 tutulurken de engelli kalır. Raw64/offset kopyalanmadı.
Gerçek yerel FBecomeProne/BarnacleVictimReleased minigun fixture'ına
alındı; yakalama flag'i, iki attack, gecikme sonrası gerçek bullet çağrısı,
release sonrası FLY reddi ve WALK'a dönünce yeniden spin doğrulanır.
Yerel bit64/128 ladder engelini yanlışlıkla kaldırmaz. Hareket/jump cleanup
regresyonları korunur. Başka silah, barnacle AI ve client kodu değiştirilmedi.

## F110 — Ortak saldırı yönlendirmesi ve minigun tertiary

Aynı sabit hash'li server.so/server.dll kullanıldı. Gerçek ortak
ItemPostFrame Linux55dbca/Windows102aa500, minigun vtable+200/+1fc'den
bulundu. Linux55cee8 başlangıçta adaydı ama IsUseable olduğu anlaşıldı;
dispatch adresi olarak kullanılmadı. 16 button birleşimi, sekiz bağımsız
deadline birleşimi, absolute/countdown ve iki binary: toplam512 gerçek
yürütme. Reload-maintenance, attack/reload/idle, script hook ve bazı virtual
policy yardımcıları kontrollü callback'lerdir; bütün frame oynanışı değildir.

Doğrulanan öncelik: hazır secondary, hazır primary, hazır tertiary, manual
reload, sonra no-attack idle. Secondary deadline ilerideyse primary, onunki
de ilerideyse tertiary denenebilir. Hazır olmayan attack tuşları idle/auto
yolunu kapatır; reload tuşu varsa manual reload ayrıca denenebilir.
Tertiary IN_ALT1=16384 ve ayrı deadline Linuxweapon1f0/Windows1e4 ile
kontrol edilir. Secondary IN_ATTACK2 ve tertiary IN_ALT1, ilgili virtual
callback'ten ÖNCE temizlenir; primary bit'i kalır. Yeni usercmd'de basılı
tuşun tekrar gelmesi normaldir, client key-up üretilmez.

Minigun tertiary Linux3ffd00/Windows101b1bd0 gerçek entry'leri, secondary
virtual'ına tail-jump eder; iki binary'de yürütüldü. Yerel TertiaryAttack
aynı delegasyonu yapar; secondary'nin kendi spin/deadline kontrolü korunur.
Mevcut client +alt1 komutu zaten IN_ALT1 gönderiyor. Client so'da +alt1/
-alt1 string'leri de var; yeni bir +attack3 komutu veya client patch'i
eklenmedi. String bulgusu tek başına native komut kayıt kanıtı sayılmadı.

Yerelde server-only TertiaryAttack callback'i ve bağımsız timer eklendi.
UseDecrement timer'ı PostThink'te diğer attack timer'larıyla azaltılır.
Common save FLOAT/TIME modunu korur; minigun authoritative timer'ı kendi
save bölümünde TIME olarak kaydeder. Base default callback boş olması,
diğer silahların özel tertiary davranışlarının portlandığı iddiası değildir.

Server ItemPostFrame dalı bounded ammo index/weapon ID, owner/weapon
EHANDLE, serial/active/dead kontrolleriyle yönlendirilir. Attack/reload/
IsUseable/ShouldWeaponIdle/switch callback'leri silahı veya owner'ı yok
ederse eski pointer kullanılmaz. Normal auto-switch'te eski silah hâlâ
aynı owner'a bağlıysa yeni active item'a rağmen eski cooldown+0.3 korunur.
Client dalının eski işlemleri ve CanAttack helper'ı değiştirilmedi.
Server countdown karşılaştırması native gibi doğrudan <=0'dır; clientin
eski floor-based helper'ını server'a taşımadık.

Yerel gerçek base ItemPostFrame/TransferReloadAmmo, gerçek minigun ve
EHANDLE aynı ASan/UBSan fixture'ında çalışır: her macro derlemesinde256
yönlendirme, silinme/serial/active değişimi, normal auto-switch cooldown,
bozuk ID/ammo index, küçük pozitif/negatif/NaN/Inf timer, minigun ALT1
başlangıç/hold/primary/idle akışı. Önceki silah fixture'larının yalnız
reload-prefix çıkarması yeni server prologunu almayacak şekilde güncellendi;
full dispatch testi artık ayrıca vardır.

Sınır: native script hook callback'leri P12 kapsamıdır; bu tur eklenmedi.
Native bütün reload-maintenance/weapon-disable/feature-stack policy akışı,
tertiary prediction wire alanları ve world drop/policy hâlâ açık.
Canlı orijinal karşılaştırma veya tam ItemPostFrame eşitliği iddia edilmez.

## F111 — Shockrifle temel sözleşmesi ve gerçek binary testleri

Kimlikler kök AGENTS.md'deki pinned server.so/server.dll SHA-256 değerleridir.
Factory Linux4df8ae→4dfb40, Windows10247430; weapon vtable Linuxae3fb0,
Windows1043ac34. Bu adresler yalnız bu i386 referanslarına aittir.
Yerel server sınıfı henüz eklenmedi; bu dilim araştırma/test temelidir.

**Doğrulandı — metadata:** gerçek Linux4dc710/Windows102434d0 yürütüldü.
ID28, HUD slot9/position0, ammo "shock charges", max100, clip-1,
flags6, weight25. Extended native ItemInfo60 byte; ammo2/pickup alanları
yerel ItemInfo alanlarına offset kopyalanarak taşınamaz. ItemInfo.name,
pev.classname string offset'i ile global string tabanının toplamıdır.
HUD slot9, internal iItemSlot veya m_rgpPlayerItems indeksi değildir.

**Doğrulandı — şarj tüketimi:** Linux4de468/Windows102455d0 gerçek gövdeleri
iki binary'de64 reserve/cost birleşiminde yürütüldü. Pozitif rezervden
maliyet düşülür; sonuç<=0 ise sıfırlanıp depletion çağrılır. Rezerv zaten
sıfırken helper depletion'ı tekrar çağırmaz. Depletion gövdeleri
Linux4ddfe4/Windows10245ff0 test sınırı olarak stub edildi: hasar, patlama,
silah silinmesi ve shockroach üretimi bu testle doğrulanmış değildir.

**Doğrulandı — düşük şarj decay:** Linux4deeae/Windows10245500 gerçek
gövdeleri60 eşik/zaman birleşiminde yürütüldü. Rezerv<=30 ve now>deadline
ise yalnız1 azalır; yeni deadline=now+0.05+remaining/60.
Tam eşit zamanda işlem yoktur, yüksek rezervde decay yoktur. Gecikmiş
frame'de bütün kaçırılmış adımları bir döngüyle tüketmez. Bu otomatik
recharge/artış değildir. Native ItemPostFrame Linux4df802 çağrı yolu,
düşük şarj FX ve tükenme durumunu ayrıca yönetir; bu üst akış henüz
tam yürütülmedi. Idle ve reload virtual slotları da decay helper'a ulaşır
(Linux4defa6/Windows10245800 tail-jump).

**Doğrulandı — Linux Precache4dc970:** gerçek akış beş model/sprite,
14 ses, monster_shockroach/shock_beam entity precache ve iki event üretir.
V_shock/p_shock ve w_shock_rifle isimleri birbirinin türetilmiş tahmini
değildir. events/shockrifle.sc ve shockriflebeam.sc dönen event indeksleri
ayrı ushort alanlara yazılır. Model/sound/replacement API'leri, script
callback ve entity precache içleri kontrollü test sınırlarıdır.
Windows kaynak listesi bu testte yürütülmedi.

**Doğrulandı — Linux Primary4df0a8 dar akış:** yedi durum gerçek gövdede
yürütüldü. Normal atış2 şarj; son rezerv1 iken de atar ve depletion'a
ulaşır. Gun position+globals[0x28]*16-globals[0x34]*12+globals[0x40]*8
origininden event ve shock_beam create çağrılır; velocity ilk basis*2000.
F113: önceki right/up adlandırması bağımsız engine doğrulamasına
dayanmıyordu; i386 global alanları burada ham offset ile belirtilir.
Primary deadline now+0.2; idle now+SharedRandom(10,15).
Waterlevel3 yolu20 şarj tüketir, discharge virtual'ını çağırır, primary
deadline now+0.5 olur; projectile/event üretmez. Beam state aktifse
stop helper'ını çağırıp primary değerlendirmesine devam eder; zorunlu
erken return yoktur. Bu stop helper'ın gerçek davranışı testte stub'dır.

Event, projectile factory, gun position, player animation, clock/random,
depletion/discharge/beam-stop callback sınırları kontrollüdür.
Projectile collision/damage, secondary beam, tüketimin diğer çağrı
yerleri, drop/holster/save, feature policy ve canlı oynanış eşitliği açık.
Mevcut client prediction'da primary tüketimi1 ve beam-stop sonrası return
görülüyor; server kanıtı tek başına client prediction sözleşmesinin tamamı
değildir. Client binary/prediction snapshot ayrıca doğrulanmadan çalışan
client bu tur değiştirilmedi. Eksik server silahı no-op entity ile
tamamlanmış gibi gösterilmedi.

## F112 — shock_beam projectile çekirdeği

Pinned hash'ler F111/AGENTS.md ile aynıdır. Factory Linux4e5592,
Windows10250660; vtable Linuxae4294/Windows1043aa98. Spawn
Linux4dff26/Windows10242b60, Precache Linux4dfec4/Windows102430d0,
Touch Linux4e0b32/Windows102431d0, FX Think Linux4e4d18/Windows10242c20.

**Doğrulandı:** iki gerçek Spawn gövdesi time0/100 altında yürütüldü.
MOVETYPE_BOUNCEMISSILE11, SOLID_BBOX2, sıfır boyut, classname shock_beam,
model models/shock_effect.mdl, origin relink ve nextthink=now.
Sonraki Think iki lgtning.spr beam kurar ve kendisini kapatır; per-frame
yeniden entity üretmez. Static disassembly: genişlik40/80, başlangıç
attachment1/bitiş0, renk180/255/96 ve85/200/255, brightness100/200,
noise40/0, flags0x80. Native private/entvars offsetleri yerel yapıya
kopyalanmadı; yerel CBeam semantic API'leri kullanılır.

**Doğrulandı:** Linux gerçek Touch iki kontrollü owner türüyle yürütüldü.
Player owner (edict entvars FL_CLIENT8) hasarı sk_plr_shockrifle,
diğer owner hasarı sk_shocktrooper_maxcharge kaynağından alır.
İkinci ad şaşırtıcı olsa da tahmin değildir: Linuxb18624+12 ve
Windows104e3750 value alanlarının cvar name pointer'ları karşılaştırıldı;
player karşılıkları Linuxb182dc+12/Windows104e3a98.
İki native cvar default string'i0; yerel GameDLLInit kayıtları bunları
korur. Gerçek oynanış değerlerinin skill.cfg'den geldiği varsayımı
yerel sınıfın alternatif hasarı hardcode etmesi için gerekçe değildir.
Damage flags0x08000100, owner entvars attribution, blood helper amount15,
sonraki impact mesajı ve remove Think adresi test edildi.
Damage callback ve blood/engine helper'ları native testte sınırdır.

Static Touch: health<=10 ve FL_CLIENT hedefte RANDOM_LONG(0,5)==5
ise normal TakeDamage yerine Killed(projectile,GIB_ALWAYS). Damage
olmayan yüzeyde sparks ve ofscorch decal0..2. Linux548bc6 decal helper'ının
b23b80 isim tablosundaki42..44 kayıtları {ofscorch1/2/3 olarak okundu.
Yerel eski SMALLSCORCH/smscorch1..3 farklıdır; üç yeni enum/tablo kaydı
sona eklenerek mevcut decal indeksleri korunur. Beam handle'ları
temizlenir; bağlantı attachment bitleri remove öncesi sıfırlanır.
Impact ShkFlash fixed13 byte: float x/y/z ve byte1, MSG_PVS.
Linux tam Touch yürütmesinde1.25/-123.5/70000 koordinatları korunarak
üç float write ve final byte doğrulandı. Windows kayıt global104fa374,
REG_USER_MSG call1021c961 üzerinden aynı isim/boyuta bağlandı.

**Uygulandı:** dlls/sven_shockbeam.cpp server entity; CMake kaydı,
Precache, Spawn, bir defalık/idempotent iki-beam FX, damage/low-health
gib, wall impact, ShkFlash sender, impact sonrası remove ve çocuk FX
cleanup. İki EHANDLE+impacted save alanı yerel save şemasına eklendi.
Üretim client değişmedi; mevcut ShkFlash reader fixed13 float biçimindedir.
Yeni usermessage runtime kaydolur; sabit numeric ID kullanılmaz.

Yerel güvenlik: self/target/owner handle kontrolleri; damage/BloodColor/
beam-remove/factory dönüşünde silinmiş nesneye erişimi kesme; impact
reentry engeli; NaN/Inf/negatif hasar reddi; UpdateOnRemove çocuk temizliği.
Fixture gerçek EHANDLE ve projectile gövdelerini ASan/UBSan altında
çalıştırır. Allocation başarısızlığı CBeam factory sınırında modellenir;
global GetClassPtr/allocator OOM güvenliğinin kanıtı değildir.

**Sınır:** 0x08000000 ek damage bit'i aynen taşınır ama yerel genel combat
backend'inde Sven shock-glow etkisinin tam karşılığı henüz doğrulanmadı/
uygulanmadı. Blood/trace/decal helper'ları mevcut HLSDK uyarlamalarıdır;
orijinal bütün efekt backend'iyle birebirlik iddia edilmez. Native skill
yükleyici, AngelScript hooks/replacements, tüm save formatı ve gerçek
engine/NPC collision testi açık. Yeni projectile kullanılabilir bir
çekirdektir, weapon_shockrifle/monster_shocktrooper portu değildir.

## F113 — Shockrifle tükenme ve terminal projectile güvenliği

Referanslar F111/F112 ile aynı SHA-256 kimliklerindeki server.so/server.dll.
Gerçek depletion gövdeleri Linux4ddfe4–4de467 ve
Windows10245ff0–10246382, iki binary'de üç takedamage değeriyle
(0,1,2) Unicorn altında yürütüldü. Engine writer, GetGunPosition,
TakeDamage, radius, rules ve owner detach callback'leri kontrollü
sınırlardır; bu helper'ların içleri veya canlı oynanış çalıştırılmadı.

**Doğrulandı:** ilk MSG_PVS SRDetonate fixed13: üç float32 ve byte64.
GunPosition(100,200,300), global0x28=(1,0,0),0x34=(0,0,1),
0x40=(0,1,0) için görsel origin(116,208,288). Ham formül
gun+globals[0x28]*16-globals[0x34]*12+globals[0x40]*8.
F111'deki right/up isimlerini yerel progdefs sırasından varsaymak doğru
değildi; native engine basis alan eşlemesi halen açık. Yerel gun sınıfı
henüz olmadığından bu düzeltme çalışan client/gun davranışını değiştirmez.

Owner takedamage!=0 ise doğrudan owner TakeDamage çağrılır:
inflictor=weapon entvars, attacker=owner entvars,
sk_shockroach_dmg_xpl_touch, flags0x08001100.
Cvar Linuxb18548.value(+12), Windows104e382c;
Windows struct104e3820.name gerçek isimle eşleşir.
Ardından takedamage0 dahil radius helper çağrılır
(Linux326672/Windows10124130): origin=weapon entvars origin,
inflictor=weapon, attacker=owner, sk_shockroach_dmg_xpl_splash,
radius=damage*2.5, class-ignore0, flags0x08001100.
Splash cvar Linuxb18534.value(+12), Windows104e3840;
isim pointer'ı Windows104e3834. Çarpan Linux8d2e78 float2.5.
Fixture ayrı weapon origin(1.25,-123.5,70000) kullanarak radius'un
görsel patlama konumundan bağımsızlığını sınar. Damage33/splash40
değerleri test girdisidir, native varsayılan veya sabit hasar değildir.

Ardından rules virtual Linux+0x18/Windows+0x14(owner,weapon),
owner virtual+0x94(weapon), SUB_Remove Think(now),
MSG_ONE SRPrimedOff fixed1(owner entity index) sırasıyla çağrılır.
Rules slotunun GetNextBestWeapon, owner slotunun RemovePlayerItem
olması güçlü çıkarımdır; bu tur hedef gövdeler yürütülmedi. Test slot
çağrı sırasını ve argümanları kanıtlar, tam autoswitch/sahiplik politikası
değil. SRDetonate globals Linuxb2b4ec/Windows104fa3b8,
SRPrimedOff Linuxb2b4e4/Windows104fa3c0; runtime ID sabit kabul edilmez.
Native owner kaybı yolları güvenli değildir; ileride port bu crash
yollarını kopyalamamalı, callback sonrası handle/sahiplik kontrolü yapmalı.

**Uygulandı:** mevcut shock_beam UpdateOnRemove, çocuk FX temizliği
öncesi terminal state'e geçer ve Think/Touch callback'lerini kapatır.
Child removal sırasında tekrar Touch/CreateBeams çağrılırsa hasar,
ShkFlash veya yeni beam üretilmez. Bu yerel savunmadır, native aynı
guard'a sahip iddiası değildir. Gerçek gövdeli ASan/UBSan fixture'ında
harici cleanup reentry ve daha önceki impact reentry ayrı sınanır.

**Açık:** weapon_shockrifle secondary dört-trace hedef/hasar/ally
iyileştirme ve armor aktarımı, düşük şarj priming, holster/drop/save,
depletion'ın gerçek yerel silaha bağlanması. Tükenme protokolünü
doğrulamak tam silah portu değildir; eksik secondary yerine stub
veya kaydı yapılan yarım weapon sınıfı eklenmedi.

## F114 — Shockrifle secondary dört ışın ve başlatma akışı

F111–F113'teki aynı pinned server.so/server.dll kimlikleri kullanıldı.
Secondary girişleri Linux4df488 / Windows102442d0 ve asıl arc helper'ları
Linux4de4dc / Windows10244600 gerçek gövdeleriyle Unicorn'da yürütüldü.
İz/engine, target query, TraceAttack/MultiDamage ve alan-hit callback'leri
kontrollü sınırdır; tüm engine veya AI hasar backend'i çalıştırılmadı.

**Doğrulandı — izler ve dağıtım:** dört TraceLine, uzunluk1024,
owner ignore, monster'lar dahil. Katsayı tablosu Linux8fa360,
Windows1043a180: (1,0,0),(.995,-.0995,0),(.995,.0995,0),
(.995,0,.0995). Bu katsayıların uygulandığı ham global basis sırası
0x28/0x40/0x34'tür; isimlerini yerel right/up sırasından varsayma.
Allsolid ve fraction1 izleri hit sayılmaz. En uygun hit için STEP4/FLY5
önceliklidir, aynı öncelikte daha küçük fraction seçilir. Diğer
movetype'lara çarpan veya boşa giden ışınların ağırlıkları seçili
ışına taşınır. İki STEP hedef ve iki miss'te yakın hedef3, diğer1 ağırlık;
yakın world/non-STEP ile uzak STEP varsa dört ağırlık STEP'e gider.
Yalnız non-STEP hit varsa dört ağırlık bunların en yakınına gider.
Seçili fakat takedamage0 hedef varsa hasar verilmez; damage timer yine
ilerler. Hiç seçili hit yoksa damage timer ilerlemez.

**Doğrulandı — hasar:** sk_plr_shockrifle_beam * ışın ağırlığı.
Pozitif map override varsa override/10 * ağırlık kullanılır. Bu,
hasarı isabet sayısına bölmek değildir. Cvar Linuxb182c8.name ve
Windows104e3aa0.name pointer'ları aynı ismi verir.
Her işlenen izde ClearMultiDamage, hedef TraceAttack(owner entvars,
damage,direction,trace,0x08000100), ApplyMultiDamage(owner,owner).
Aynı entity'ye dört hit, dört ayrı TraceAttack üretir; skill2 test
girdisiyle her biri2 hasar. Tek hit ve üç miss'te tek TraceAttack8.

**Doğrulandı — armor:** target query slot+0xdc ve+0xc0 true, owner
relationship slot+0x44 sonucu negatifse TraceAttack yerine
armorvalue'ya weapon increment eklenir; üst sınır hedef armortype.
Slot+0xc0 base gövdesi1916f0 deadflag0/health>0 kontrolüdür (IsAlive).
Slot+0xdc'nin IsPlayer olması güçlü çıkarımdır; taban189c00 false döner.
Bu akışta health iyileştirme yazımı yoktur. Dead veya relationship>=0
ise normal TraceAttack dalına döner. Armor90/kapasite100, increment3.5,
dört hit testinde100'e ulaşır;99→100, zaten101 ise101 kalır.
Armor artışı ağırlıkla çarpılmaz, işlenen iz başına yapılır.
Increment yerel sabit olarak seçilmedi; native weapon alan270/264
test girdisidir, asıl değerinin kuruluş/policy akışı henüz açık.

**Doğrulandı — alan-hit sınırı:** Linux4dcde2 / Windows10244d30,
hedefin body-center konumu, hedef edict'i ve sayısal strength alır.
Owner edict'i ile karıştırılmadı. Aynı hedefe isabetler birleştirilerek
bu helper bir kez çağrılır: ilk işlenen izdeki ağırlıklı hasar * o
entity'ye çarpan iz sayısı. Dört normal hitte strength8; iki hit+iki
miss'te TraceAttack toplam8 olmasına rağmen area strength12.
Dolayısıyla bunu yalnız kozmetik FX veya doğrudan hasar toplamı saymak
doğru değildir. Bu helper entity-sphere/ek hasar/beam etkileri içerir;
gerçek gövdesinin portu ve güvenli sınırlı callback ömrü ayrıca açık.

**Doğrulandı — zamanlama/event:** hasar now>dmgtime strict koşullu,
yeni dmgtime=now+0.2. Şarj now>=nextConsume koşuluyla, hit olmasa da1
tüketir; yeni süre now+0.08. Gecikmiş frame için catch-up döngüsü yok.
Sonunda FEV_NOTHOST1/owner/registered beam-event ile PlaybackEvent:
delay, origin, angles ve altı custom alan sıfır. Event index runtime
precache sonucudur; endpoint/hasar değerleri event'e tahminen eklenmez.

**Doğrulandı — giriş:** idle state0'da ammo>0 ise nextConsume=now,
weaponvolume450, CHAN_WEAPON debris/beamstart15.wav, CHAN_STATIC
weapons/lhit.wav (volume1,attenuation0.8,pitch100); dmgtime=now+0.2,
state1 ve muzzle-beam factory çağrısı. İlk giriş arc attack yapmaz.
State1'de helper çağrılır; sonrasında reserve<=0 ise stop ve state0.
State2 girişinde bunlar yapılmaz. Empty idle giriş empty-sound virtual'ına
gider. FL_INWATER16 set ise girişte ayrıca5 charge tüketilir; normal
timed1/0.08 tüketiminden ayrıdır, waterlevel3 primary20 yolu değildir.
Gerçek Spend helper çalıştırıldı; depletion callback'i kontrollü return.

Windows giriş helper'ına v_angle+punchangle geçerken Linux forward
globalini geçiyor. Asıl dört-trace helper bu ikinci vector argümanını
iz yönleri için kullanmıyor; global basis'ten üretir. İki binary'de
ikinci vector'ün aynı olduğunu varsayan sahte test yerine bu fark
ayrı kaydedildi. Bu araştırma çalışan client prediction'a müdahale etmez.

**Durum:** bu tur üretim kodu değiştirilmedi. Dokuz yeni native test,
iki ABI,59 helper/giriş senaryosu ve makine sözleşmesi eklendi.
Yerel tam weapon sınıfı, alan-hit backend'i, muzzle FX/priming,
holster/drop/save/policy ve canlı karşılaştırma halen açık.

## F115 — Shockrifle alan-hit çekirdeği ve holster/stop kanıtı

Aynı pinned server.so/server.dll kimlikleri. Gerçek alan-hit gövdeleri
Linux4dcde2/Windows10244d30, holster4dd6e4/10243b20 ve
stop4dd5fe/102451b0 bağımsız yürütüldü. Engine trace/sphere/sound/
message/remove ve combat callback'leri kontrollü sınırdır.

**Doğrulandı — alan-hit:** radius256 içinde takedamage!=0,
deadflag!=DEAD_DEAD2 hedefler; owner atlanır. DEAD_DYING1 atlanmaz.
Primary hit edict'i sphere aramasından dışlanmaz; yalnız TraceLine'ın
ignored edict'idir. Native sphere helper545c92'de dördüncü argüman0
olduğundan beşinci "targetname" parametresi bir ad filtresi değildir;
engine sphere aramasına gider. Sınıf/isim hardcode edilmez.
BodyTarget(source)'a line trace; fraction1 veya doğrudan hedefe çarpma
kabul edilir. Başka engel varsa ek hasar/beam yoktur. Startsolid kabul
edilen izde endpos=source, fraction0 olur.

Strength/1.5 hasar, mesafeye göre düşürülmez. Divisor Linux895544'teki
float1.5'tir. Strength12 test girdisi her iki binary'de8 hasar üretir.
Fraction1 ve startsolid olmayan yol TakeDamage(owner,owner,damage,
0x08000100); partial/startsolid yol ClearMultiDamage, TraceAttack(owner,
damage,normalized delta,trace,0x08000100), ApplyMultiDamage(owner,owner).
Sıfır delta normalize sonucu(0,0,1). Friendly fire kuralını burada
yeniden icat etmiyoruz; genel combat/rules backend'ine gider.

**Doğrulandı — beam:** her kabul edilen işlemden sonra MSG_BROADCAST,
SVC_TEMPENTITY23, TE_BEAMPOINTS0; source xyz, endpoint xyz, SHORT
sprite-index; byte dizisi0,0,1,20,100,96,180,255,255,50.
Native engine coord callback'inin float argümanları yakalandı;
bu, bütün engine wire serializer'ı çalıştırıldı demek değildir.
Yerel helper standart WRITE_COORD kullanır; motorun seçili local-server
protokolüne uyar. ShkFlash fixed13 özel mesajındaki WRITE_LONG float
taşımasını tempentity'ye körlemesine kopyalamaz.

**Uygulandı:** dlls/sven_shockrifle_effects.h/.cpp içinde çağrılabilir
SvenShockRifleAreaHit; CMake/Waf server build'ine dahil. Bu, tamamlanmış
dar yardımcıdır; henüz kayıtlı weapon_shockrifle tarafından çağrılmaz.
Kaynak/model adı tahmini veya no-op weapon sınıfı eklenmedi.
Sprite index caller'ın runtime precache sonucudur; signed-short okuyan
yerel CL_ParseViewBeam yoluna göre1..32767 dışında yalnız beam bastırılır,
hasar korunur. Kaynağın gerçekten precache edilmesi caller sorumluluğudur.

Yerel güvenlik ve bütçe:
- Self/owner/target/ignored/pending EHANDLE, serial ve private-data kimliği kontrolleri;
  aktif item/sahiplik devri veya callback sonrası owner kaybında durma.
- Bir sonraki aday damage callback'lerinden önce yakalanır: mevcut hedef
  anında silinse bile geçerli sıradaki hedef işlenebilir. Önceden yakalanan
  sonraki aday da silinir/serial değişirse kalan tarama güvenle sonlanır;
  gelecekteki keyfi AngelScript hook'larında tam devam garantisi değildir.
- Engine sphere taraması monotonic index ve maxEntities ile sınırlıdır;
  tekrarlı/geriye dönen cursor tekrar hasar veya sonsuz döngü üretemez.
- Dosya taraması, precache ve transient heap allocation yoktur.
  Aynı silah reentry'si engellenir; main-thread en fazla8 farklı iç içe
  area çağrısı kabul edilir. Bu yerel savunmadır, native limit iddiası değil.
- ServerActivate/Deactivate guard state'i sıfırlar. Generation kontrolü
  eski scope destructor'ının yeni map guard'ını silmesini ve eski saldırının
  reset sonrası sürmesini önler; repeated deactivate de güvenlidir.
- NaN/Inf/negatif strength, bozuk vektör/fraction ve normalize taşması
  reddedilir. TraceAttack hedefi/owner'ı silerse MultiDamage temizlenir.

**Doğrulandı — holster/stop:** iki binary'de state0/1/2 ve skiplocal0/1
olmak üzere12 senaryo. Aktif state'te gerçek stop helper, CHAN_STATIC
weapons/lhit_end.wav, dört geçerli beam handle'ına Remove çağrısı ve
handle alanlarının sıfırlanması, state0, primary/secondary now+0.5,
idle now+2. Holster owner nextattack now+0.5 yapar; state0 ve
skiplocal1 dahil SRPrimedOff MSG_ONE byte owner-index gönderir.
Owner viewmodel sıfırlanır. Son çapraz kontrolde UpdateClientData
30a4f1'de native entvars+0xbc string'i, global string tablosu ve engine
ModelIndex callback'i üzerinden30a507'de clientdata+0x18'e yazılıyor.
Mevcut doğrulanmış clientdata düzeninde bu alan viewmodel'dir; i386
offset yerel C++ alanı olarak kopyalanmadı.
Beam Remove fonksiyonunun gövdesi ve engine render cleanup'i sınırdır.
Holster'ın yerel weapon sınıfına bağlanması henüz yapılmadı.

**Doğrulama kapsamı:**16 native alan-hit durumu +12 holster/stop durumu,
gerçek yerel helper/EHANDLE/Vector ASan/UBSan fixture'ı. Self/owner/target
silinmesi, serial reuse, reentry/nesting, map reset, cursor, input ve
sprite sınırları var. Gerçek ServerActivate/Deactivate çıkarımlarının
mevcut MultiDamage fixture'ı reset çağrılarını da sayar. Tam yerel silah,
priming/muzzle creation/drop/save, genel shock glow, native kaynak policy,
canlı oyun ve ARMv7/iOS testleri açık; performans üstünlüğü iddia edilmez.

## F116 — Shockrifle muzzle sprite ve priming frame

Referanslar F111–F115 ile aynı SHA-256 kimlikli server.so/server.dll'dir.
Orijinal engine çalıştırılmadı; gerçek fonksiyon gövdeleri Unicorn'da
kontrollü factory/engine/base-frame sınırlarıyla yürütüldü.

**Doğrulandı — muzzle oluşturma:** Linux4dd2fc / Windows102452c0,
sprite factory36471c /1014e980. Dört kayıt CSprite'dır, CBeam değildir.
Model sprites/blueflare1.spr, sıfır origin, animate=false, dördüncü factory
argümanı0; Linux factory36474b..364751 bu float'ı framerate'e taşır.
Attachment'lar1..4; scale0.5, kRenderGlow3, RGB96/180/255, alpha255,
kRenderFxNoDissipation14. Effects alanına0x8000 OR edilir.
Skin owner entity index, body attachment numarası, aiment owner edict,
movetype MOVETYPE_FOLLOW12 olur.

Her slotun serial/free/private-data kontrolü vardır. Geçerli slotun
ayarları değiştirilmeden atlanır; eksik veya geçersiz slot yeniden kurulur.
İki binary'de empty/valid/serial/free/private senaryoları yürütüldü.
0x8000 bitinin orijinal render/network tüketicisi henüz doğrulanmadı;
bu bite tahmini bir EF adı veya yeni renderer davranışı verilmedi.

**Uygulandı — tek sprite yardımcısı:** SvenCreateShockRifleMuzzleSprite,
attachment1..4 için yukarıdaki görünüm ve attachment alanlarını kurar.
Sahip/aktif silah, edict serial/private-data ve lifecycle generation
oluşturma öncesi/sonrası denetlenir. ENTINDEX callback'inden sonra da
bağlam doğrulanır; bağlam kaybolmuşsa yeni sprite temizlenir. Attachment
alanları factory dönüşünden sonra callback içermeyen alan atamalarıyla
yazılır; SetAttachment içindeki ENTINDEX sırasında silinen nesneye
yazma riski bu yolda yoktur. Aynı silah reentry'si ve iç içe çağrı
guard'ı mevcut area yardımcısıyla paylaşılır.

Bu API tek bir sprite döndürür; dört handle'ın kalıcı sahipliği,
reuse/cleanup ve save'i gelecekteki silah sınıfına aittir.
İdempotent dört-slot native wrapper'ın tamamının portlandığı iddia edilmez.
Kaynak precache sorumluluğu da silahın Precache aşamasındadır.
Kullanılan mevcut CSprite::SpriteCreate/GetClassPtr genel allocator'ının
tam OOM güvenliği bu yama kapsamı değildir. Fixture'daki null factory
koruması bu altyapının tamamının OOM güvenli olduğunun kanıtı sayılmaz.

**Doğrulandı — priming/frame:** Linux4df802, Windows102456a0;
Linux mesaj alt yardımcısı4dd866, Windows'ta eşdeğeri inline.
Ammo<=30 ve primed=false ise bayrak açılır, MSG_ONE(owner)
SRPrimed5 gönderilir: owner entity BYTE ve gpGlobals->time float'ının
dört BYTE'ı. Ammo<=0 ise depletion çağrılır. Sonrasında primed=true
ise low-charge effects helper4dd9b0/102459f0, ardından base
ItemPostFrame55dbca/102aa500 gelir. Daha sonra ammo>30 olması bu
fonksiyonda primed bayrağını kapatmaz.
Ammo0/1/29/30/31/100 ve primed0/1 iki binary'de sınandı.

Bu frame gövdesinde doğrudan decay çağrısı yoktur; base frame/idle/reload
zincirinin tamamı burada yürütülmedi. Low-charge rastgele efekt
yardımcısı, depletion ve base frame bu testte sınırdır. Yerel SRPrimed
kaydı/göndericisi eklenmedi; mevcut client okuyucusu değiştirilmedi.
Tam weapon kaydı, internal item bucket, priming FX/drop/save, native
effect-bit tüketicisi ve canlı karşılaştırma sonraki kapsamdır.
