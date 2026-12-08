# Sven server: ilk statik envanter

Tarih: 2026-11-30. Bu kayıt P0/P1 başlangıcıdır, portun tamamlanma raporu değil.
Binary kimlikleri ve analiz ilkeleri kök `AGENTS.md` içindedir.

## Tekrar üretme

```sh
python scripts/sven_server_inventory.py
python scripts/tests/test_sven_server_foundations.py -v
```

Python standart kütüphanesi, `llvm-nm` ve `llvm-objdump` kullanılır. Referanslar
çalıştırılmaz. Script binary hash'i değişince adresleri körlemesine kullanmak
yerine hata verir. Hash/adres eşleştirmesi ancak tekrar analizden sonra değişir.
Varsayılan kaynak `hlsdk-portable`; farklı checkout için `--hlsdk-dir` verilir.

`reference-inventory.json` makine tarafından üretilir ve şunları içerir:

- Her iki binary'nin export adı/adresi ve SHA-256 kimliği.
- Yerel `LINK_ENTITY_TO_CLASS` ad/sınıf/dosya/satır eşleştirmeleri.
- Callback tablosunun 50 slotu için Linux/Windows adresleri.
- Windows kayıt fonksiyonunda görülen 85 usermessage kaydının adı, kayıt boyutu
  ve call-site/result-global adresi. Bu bir runtime ID tablosu değildir.
- İkinci dilimde doğrulanan silah yazıcıları ve varsayılan secondary clip
  başlatma yolunun bounded disassembly talimatları.
- Rules vtable'ından kanıtlanan mod, düşme hasarı, damage permission ve
  relationship yöntem adresleri; bunların bounded disassembly ve sabitleri.
- Respawn countdown/ready metinleri, rate-limit/ClientPrint çağrı aralıkları
  ve last-death zamanı yazımı/property kaydı. Tam observer manager değildir.

## İlk kapsam sayımı

| Ölçüm | Sayı | Sınır |
| --- | ---: | --- |
| Birleşik entity adayları + yerel adlar | 397 | Export adı mekanik kanıtı değil |
| İki referansta da lowercase factory adayı | 391 | Yardımcı export/alias olabilir |
| Yerel kaynakta kayıtlı benzersiz ad | 250 | Preprocessor/build ve davranış ayrıca kontrol edilmeli |
| Referansta olup yerel kaydı bulunmayan aday | 147 | Hepsi ayrı mekanik veya script API'si sayılmaz |
| Yalnız yerel kaynakta bulunan ad | 6 | Uyumluluk kararı verilmedi |

JSON'daki tüm entity durumları bilinçli olarak `incelenmedi` tutuldu. Otomatik
eşleşme bir entity'nin çalıştığı veya orijinalle aynı olduğu anlamına gelmez.

Eksik adaylar içinde 44 `monster_*`, 29 `trigger_*`, 15 `weapon_*`, 9 `info_*`,
7 `func_*`, 7 `env_*`, 7 `ammo_*` adı var. Diğer adlar da JSON'da saklanır;
yalnız tanıdık prefix'leri portlayıp envanterin geri kalanını unutma.

## Henüz çıkarılmayan envanter

- Cvar/command kayıtları ve varsayılan değerler.
- Resource/config/replacement yolları, yükleme öncelikleri ve save tabloları.
- Her entity'nin keyvalue, spawnflag, Use/Touch/Think ve lifecycle sözleşmesi.
- Runtime hook/script kaynaklı ek kayıtlar; callback ve silah state tabloları.

P0 henüz kapanmadı. Sonraki işler `progress.md` içinde sıralanır.

## Elle doğrulanan equipment alt kapsamı

| Kayıt | Durum | Sınır / kanıt |
| --- | --- | --- |
| game_player_equip mode=0 | uygulandı | F022–F024; master/UseOnly/target/replace/default flag altkümesi |
| equipmode!=0, inventorymode işlemleri | araştırılıyor | Anahtarlar ayrıldı, VM/inventory backend henüz yok |
| Ekipman isim/count/mod save alanları | uygulandı | F025; yerel şema, byte-format roundtrip yok |
| ClientKill temel guard/cooldown | uygulandı | F026; orijinal observer manager kapsamı değil |

JSON entity listesi otomatik isim envanteridir; elle doğrulanan alt kapsamın
tamamlanması entity'nin bütünüyle canlı karşılaştırıldığı anlamına gelmez.

## Map-rule temel runtime altkümesi

`maprule_contracts` on entity için ayrı factory/vtable/Spawn/KeyValue/Use
adreslerini içerir. F027–F036 ve test_sven_server_maprules, bu on kaydın
temel Use/flag sözleşmesini doğrular. game_end, game_team_set ve
game_counter_set gövdeleri zaten eşleştiği için değiştirilmedi. Diğerleri
kanıtlanan küçük farklar/safety guard'larıyla uyarlandı. Durum yalnız bu
altküme için `regresyon geçti`dir; canlı harita, bütün keyvalue/save/takım
backend'i veya tüm P6 entity ailesi tamamlandı sayılmaz.

`world_contract` ±65536 sabitlerini original image'dan okur. IsInWorld
testi engine/network world sınırlarının tamamının testi değildir.

F039 ile game_zone_player çağrı-bağlamı/activator handle ve self-removal
güvenliği altkümesi uygulandı; fixture regresyonu geçti. Bu kayıt connected
player lifecycle, genel dispatcher veya AngelScript callback desteğini
tamamlanmış saymaz.

F040: game_player_equip callback dönüşleri ve gamerules PlayerSpawn sınırları
korundu; bu altküme runtime fixture ile test edildi. İç GiveNamedItem /
RemoveAllItems callback zinciri ve dağıtım bütçesi açık kalır.
F041: default-loadout gate `sözleşme doğrulandı` (context/config şeması hariç);
mp_nomedkit ve weapon_medkit adları snapshot'ta. Medkit uygulaması ve context
backend'i bu bulguyla mevcut/tamamlandı sayılmaz.

F042: loadout dispatcher boş-liste/direct-item/repeated-ammo altkümesinin
adresli envanteri çıkarıldı; config üreticisi ve tam ammo şeması hâlâ
`araştırılıyor`. F043: GiveNamedItem spawn/Touch sınırındaki güvenlik ve
cleanup altkümesi `uygulandı`; engine-sınırı fixture regresyonu geçti.
Bu satır bütün item/pickup veya orijinal GiveNamedItem feature kapsamı değildir.

F044: CBasePlayer::Spawn → gamerules PlayerSpawn dönüşü → self-view
yaşam süresi koruması `uygulandı`; sekiz mock callback senaryosu eklendi.
Erken Spawn callback'leri ve gerçek engine lifecycle karşılaştırması açık.

F045/F048: RemoveAllItems normal cleanup sırası, local iterator, callback
ve next-handle safety altkümesi uygulandı; tüm pickup/linked-list transaction
ve already-dangling pointer recovery kapsamı değil. Pistol Drop delay 0.1
kanıtı snapshot'ta, durum byte'ı veya tüm silah override'ları tamamlanmadı.

F046: player_weaponstrip full-strip için tek/tüm/except hedef modları ve
removeSuit flag 1 uygulandı. F049 ile `weapons_list` / include-exclude
filtresi de `uygulandı`; canlı karşılaştırma henüz yapılmadı.
Üç yerel save alanı field-copy mock'uyla test edildi; byte roundtrip yok.
F047: UTIL_ParseInteger shared helper; mevcut map-rule/equip regresyonları
korunur. Bu kayıtlar canlı karşılaştırma veya tam entity uyumluluğu değildir.

F049/F050: case-sensitive classname filtresi, 256/127 token sınırları,
RemovePlayerItem üyelik/slot/callback guard'ları ve DestroyItem dönüş güvenliği
uygulandı. Snapshot yeni tokenizer/copy/classname/RemovePlayerItem disassembly
aralıklarını da içerir. Yerel deferred cleanup bilinçli bir güvenlik/ömür
tercihidir; orijinal selective yolun birebir Kill çağrısı olarak sunulmaz.
Extended-ID sahiplik, ikinci full-strip flag, gerçek save roundtrip ve genel
re-entrant pickup/strip transaction davranışı hâlâ açık.

F051: co-op boş default-loadout fallback'inde HL'den kalan ek 68 adet 9mm
kaldırıldı; non-coop HL davranışı korunur. Durum bu dar fark için `uygulandı`.
F052: map/default context reader ve altı alanlı kayıt şeması için bounded
disassembly/isim tabloları snapshot'a eklendi; durum `araştırılıyor`.
Config dosyalarını okuma/yürütme ve tam loadout uygulaması henüz mevcut değil.

F053–F055 ile F052 araştırmasının player-loadout kısmı `uygulandı`: güvenli
map dosyası reader'ı, normal health/armor ve longjump/nosuit biti, yerleşik
alias'lar, 11 doğrulanmış ammo komutu, genel factory dispatch, precache ve
metadata bounds. Durum bütün config sistemi için hâlâ `araştırılıyor`dur.
Server/skill/default-map-settings yürütme, extended armor, 30/50 ammo dalı,
medkit ve config/save/reload komutları açık; henüz olmayan native Sven silahları
adları parse ediliyor diye uygulanmış sayılmaz.
F056–F058 güncellemesi: default/map server ayarlarının 28 düz cvar dalı,
skillcfgfile ve global/map skill yükleme sırası, HLSDK skill-2 uyarlaması ile
on ikinci ammo komutu ammo_9mmAR `uygulandı`. Mevcut classic cvar üzerinden
30/50 uyarlaması tam classic controller portu değildir. Özel ayar dalları,
extended armor, nosuit ScoreInfo yan etkileri, medkit ve reload/save açık.
Bu altküme 89 otomatik test ve ARM64 derlemesi geçti; canlı karşılaştırılmadı.
F059–F061: startarmor/maxarmor ve spawn kapasite reset'i, normal item_battery
ile func_recharge kapasite tüketicileri `uygulandı` (yerel destek 1..32767).
Sınır mevcut client signed SHORT okumasına aittir, orijinal server limiti
kanıtı değildir. Getter/field/battery/charger çağrıları pinned disassembly'de
snapshot'a eklendi. Genel TakeArmor API'si, özel pickup flag/miktarı, 32767 üstü
HUD davranışı ve charger ailesinin bütün özellikleri henüz tamamlanmadı.
F062: co-op skill backend değerlerini koruma `uygulandı`; non-coop HL
deathmatch override'ları korunur. Bu tüm Sven skill cvar setinin portu değildir.
F063: weapon_medkit/ammo_medkit registry/metadata ve metot girişleri
`araştırılıyor`; native factory/oynanış henüz uygulanmadı. Snapshot'taki
adres ve metadata kaydı oynanabilir medkit desteği olarak yorumlanmamalıdır.
F064–F069: item_healthkit/item_battery özel miktar ve healthcap altkümesi,
healthcap save/restore, özel model seçimi ve ortak pickup lifetime korumaları
`uygulandı`. Genel native TakeHealth/TakeArmor ABI/negatif grant, native item
spawnflag/Use/bbox/replacement ve script hook'ları halen açık. CItemVital yerel
ortak sınıftır, yeni harita entity adı veya başka sınıflara sahte alias değildir.
F070–F073: weapon_medkit ve ammo_medkit `uygulandı` **kısmi altküme**:
normal primary heal, ammo/pickup metadata, deploy/holster/idle ve regen.
Revive/poisoned-target özel state, native spawn grant ve medkit client
prediction `araştırılıyor`; medkit'in tamamı veya diğer Sven silahları bitmedi.
Önceki F063 metadata-only durumu bu yeni dilimle ilerletildi; Deploy adresinin
yanlış etiketi AddToPlayer olarak düzeltildi. Gerçek oynanış karşılaştırılmadı.
F074–F077: medkit secondary'nin oyuncu hedefli charge→schedule→revival
altkümesi ve mp_nomedkit default spawn gate `uygulandı`. Native NPC revival,
poisoned-target state, co-op death inventory/unstuck tam eşdeğerliği ve client
prediction `araştırılıyor`. Desteklenen player yolu Spawn/loadout tekrarına
başvurmaz; önceden düşürülmüş/silinmiş silahları yeniden üretmez.

F078: co-op ölümde `mp_weapon_droprules`/`mp_dropweapons` ve seçilmeyen
silah/reserve'ü koruma altkümesi `uygulandı`. Aktif/tümü/hiç politikaları,
tekrar-işleme engeli, gerçek Spawn cleanup ve revive retention ayrıldı.
Native aktif world-drop modeli, player context override ve otomatik revive
silah seçimi `araştırılıyor`; NPC/poison/prediction önceki gibi açıktır.

F079: weapon_medkit secondary'nin kalıcı/kanayan, non-scripted non-player
corpse revival altkümesi `uygulandı`. Death snapshot, gerçek bbox clearance,
gecikmeli aynı-entity Spawn/AI init ve half-max health restoration vardır.
Parked HL corpse'ün Think=NULL davranışı native Think gate'inden ayrıldı.
NPC'ye player revive puanı verilmez. Native özel eligibility byte/maker/boss/
cinematic/follow/squad/equipment parity ve medkit prediction `araştırılıyor`.

F080: `is_not_revivable` map keyvalue ve boolean save alanı, NPC/player
revival başlangıç/pending gate'i `uygulandı`. F079 özel byte artık bilinmiyor
değil; native setter ile no-revive ayarı olduğu doğrulandı.
F081: medkit primary PROVOKED hedef istisnası ve PROVOKED/SUSPICIOUS/current/
old enemy cleanup `uygulandı`. Önceki "poison" araştırma etiketi bu dal için
yanlıştı; gerçek poison/time-based hasar sistemi portlanmış sayılmaz.

F082: GetWeaponData ortak88-byte kayıt/zoom ve bounded lifetime-safe snapshot
altkümesi `uygulandı`. Linux/Windows callback/zoom alanı çapraz doğrulandı.
Native256 kayıt yerel64 ID sınırına kopyalanmadı; özel per-weapon writer'lar
ve native tam prediction kapsamı `araştırılıyor`. Eagle metadata/factory
araştırıldı, ancak çalışmayan placeholder entity eklenmedi.

F083: `weapon_357`/`weapon_python` sunucu no-scope, spawn/deploy body0,
holster/reload iptali ve2.5 saniyelik reload altkümesi `uygulandı`.
Linux/Windows secondary ve reload/holster çağrıları doğrulandı; gerçek
metotlarla server/client ve iki timer modelinin regresyon testi geçti.
Bu, revolver primary/idle/sound/classic veya bütün P5 silahlarının
tamamlandığı anlamına gelmez; ilgili açıklar F083'te listelidir.

F084: `weapon_357`/`weapon_python` server primary/dry-fire0.75, üç duruş
konisi, event zero-param/empty-bit/sıra ve trace-sonrası lifetime koruması
`uygulandı`. Linux/Windows gönderici karşılaştırıldı; clientin mevcut
prediction davranışı korundu. Native ortak FireBullets/custom damage,
event reader görsel ayrıntıları, idle/classic/sound ve Eagle hâlâ açıktır.

F085: revolver server idle seçimi ve süreleri `uygulandı`; Linux/Windows
literal ve akış karşılaştırması ile44 x86 referans emülasyon senaryosu
geçti. Bu, canlı native eşdeğerlik değil kontrollü metot karşılaştırmasıdır.
Client idle ve yerel host-delivery politikası korunur. Classic/sound,
override damage/bullet ve Eagle kapsamı henüz tamamlanmadı.

F086: `desert_eagle_spot` ayrı entity olarak `uygulandı`: native scale0.35,
Glow/NoDissipation, geçici gizleme/Revive ve save dışı yaşam döngüsü.
Genel silah snapshot writer hook'u `uygulandı`; eski HL varsayılanları
korundu, callback sonrası lifetime/ID kontrolü eklendi. Eagle native
metadata/writer ve görünür lazer/atış modu ayrımı `sözleşme doğrulandı`
(statik analiz + writer emülasyonu). `weapon_eagle` sunucu sınıfı,
owner/trace lazer takibi ve prediction entegrasyonu hâlâ `araştırılıyor`;
çalışmayan weapon factory eklenmedi. Canlı eşdeğerlik ilan edilmez.

F087: `weapon_eagle` server-authoritative dikey dilimi `uygulandı`:
metadata/pickup/precache/deploy/holster, primary/cone/damage, secondary,
reload/idle ve lazer takip/temizliği. `weaponmode_eagle` native default ve
yerel FCVAR_SERVER politikasıyla kaydedildi; native raw mask semantiği açık.
Eski bullet enum'larını kaydırmadan Eagle skill
hasarı eklendi (357/3*2). Gerçek metot sanitizer regresyonları ve28 native
idle emülasyon senaryosu geçti. **Kısmi:** cl_lw0/1'de Eagle şu an sunucu
otoritelidir, native local prediction yapılmaz. Player reload pozu,
script hook'ları, ortak bullet/override ayrıntıları ve canlı/save-load
karşılaştırması açık; diğer Sven silahlarının kapsamı değişmedi.

F088: genel oyuncu reload pozu ve Eagle'ın çağrısı `uygulandı`.
PLAYER_RELOAD=6 → ACT_RELOAD32, crouch/ref model sequence lookup,
movement update sırasında sequence tamamlanana kadar retention ve
Eagle holster pose cleanup eklendi. Linux/Windows statik kayıtlar,
sanitizer regresyonları ve8 Windows emülasyon çağrısı geçti. Native
weapon ID17 özel dalı, diğer player pose'ları/gait ve Eagle prediction
köprüsü açık; tam SetAnimation uyumluluğu veya canlı eşitlik ilan edilmez.

F089: revolver modern/hlclassic model seçimi `uygulandı` (kısmi).
Spawn dünya modeli ve Deploy v/p modelleri iki binary ile eşleştirildi;
iki aile precache edilir. Mevcut mp_classic_mode mevcutsa tam1 kontrolü
kullanılır; native latched controller/replacement/full classic HUD açık.

F090: revolver delayed clcheck reload olayı `uygulandı`.
1.5 saniye/sound4/volume0.8..0.9/channel1, yalnız başarılı reload. Native
flags1 yerine yerel prediction sınırı nedeniyle flags0 kullanılır;
server idle ses tekrarı kaldırıldı. Client okuyucusu değiştirilmedi.

F091: revolver PLAYER_RELOAD pozu, R-spam/bozuk ammo-clip korumaları ve
holster viewmodel/poz temizliği `uygulandı`. Native Reload iki binary'de
12 emülasyon çağrısıyla; gerçek yerel metotlar sanitizer fixture'ıyla
denetlendi. Canlı cl_lw0/1 ve classic/save-load karşılaştırması açık.

F092: revolver Spawn dmg snapshot → primary damage override → yerel
save/restore dilimi `uygulandı`. Windows/Linux capture ve float→int
dönüşümü14 talimat-parçası senaryosuyla doğrulandı. Geçersiz girdiler
default skill hasarına döner; mevcut client/prediction değişmez.
Ortak bullet/gib/hitgroup/penetration ve gerçek save dosyası/canlı
karşılaştırma açık; tüm hasar sistemi portlanmış sayılmaz.

F093: revolver/Eagle pozitif özel mermi hasarında hedef max-health gib
eşiği ve nonmonster NEVERGIB `uygulandı`. Native m_iMaxHealth alanı save
descriptor adı/offseti ve iki binary'nin signed karşılaştırmasıyla
doğrulandı. Mevcut yerel health snapshot/save alanı canlı monster spawn ve
player config sonrası başlatılır; yeni wire alanı yoktur.144 native
flag senaryosu ve gerçek metot sanitizer testleri geçti. Diğer bullet
aileleri, tam health setter/init, hitgroup/penetration ve canlı gib açık.

F094: 9mm/MP5 pozitif explicit-damage flag seçimi `uygulandı`.
Native bullet1/2 default cvar kaynakları Windows/Linux dispatch ile
doğrulandı. Ortak helper max-health eşiği/nonmonster NEVERGIB kullanır;
default skill ve önceki pistol davranışı korunur. Native flag matrisi288,
default skill dispatch4 çağrıyla; gerçek yerel metot sanitizer ile
sınandı. Buckshot/diğer bullet aileleri ve canlı karşılaştırma açık.

F095: player buckshot default ve pozitif override hasar bayrakları
`uygulandı`. Native7 eşlemesi Windows/Linux `sk_plr_buckshot` skill
descriptor/dispatch ile doğrulandı; iki yolda ek04000000 korunur.
Pozitif override F093 max-health gib eşiğini kullanır; default skill
miktarı değişmez. Native flag matrisi360, default dispatch6 çağrı;
gerçek yerel metot sanitizer kontrolü geçti. Native9 buckshot değildir;
kimliği, tam hasar alıcısı/mesafe/penetration ve canlı karşılaştırma açık.

F096: MultiDamage hedef ömrü koruması `uygulandı`.
Windows/Linux Clear/Add/Apply normal merge/flush/flags/attribution/tekrar
Apply sözleşmesi talimat emülasyonuyla doğrulandı. Açık MULTIDAMAGE yapısı
değişmeden yerel EHANDLE sidecar'ı silinmiş/free/killme/serial veya private
değişmiş hedefleri engeller; eski hedef flush callback'inde silinen yeni
hedef de tekrar denetlenir. Gerçek handle/hasar metotları ASan/UBSan ile
sınandı. Bu native'de var olduğu iddia edilen bir guard değil, bağımsız
güvenlik katmanıdır. Impact/shooter ömrü, genel nested damage izolasyonu
ve canlı karşılaştırma açık; client/prediction değişmez.

F097: player FireBulletsPlayer hedef çözümleme ve post-impact kimlik
koruması `uygulandı`. Null hit/world lookup korunur; geçersiz private
hedefe TraceAttack yapılmaz. Hasar/sound callback'leri arasında target
handle ve trace.pHit kimliği denetlenir; silinen/değişen hedefe sound veya
decal sürdürülmez. Geçerli yerel etkiler, hasar/flag ve pellet/bubble/son
Apply sırası korunur. Bu bağımsız güvenlik katmanıdır; tam native efekt
eşitliği, NPC karşılığı ve shooter/attacker ömrü henüz tamamlanmadı.

## P5 silah kapsamı — F101 güncellemesi

| Kayıt/Grup | Durum | Açık kapsam |
| --- | --- | --- |
| weapon_sniperrifle / ammo_762 | uygulandı, otomatik regresyon geçti | F098; sunucu otoritesi, native prediction/izin API'si ve canlı karşılaştırma açık |
| weapon_m249 / weapon_saw, ammo_556 / ammo_556clip | uygulandı, hedefli regresyon geçti | F099; SAW alias, iki model/reload modu, native prediction ve canlı karşılaştırma açık |
| weapon_m16 | uygulandı, hedefli regresyon geçti | F100; burst, loaded grenade/secondary clip, ortak556/ARgrenades; native prediction ve tam projectile/canlı karşılaştırması açık |
| weapon_9mmar | alias sözleşmesi doğrulandı, uygulandı | Native MP5 factory'si; ana mekaniklerin tümü doğrulanmış değil |
| weapon_eagle / weapon_medkit | önceki kısmi dikey dilimler | F083–F097 ve kendi kayıtları; tam uyumluluk iddiası yok |
| weapon_357 / weapon_python | kısmi Sven uyarlaması | Classic/modern karşılaştırmasının kalanları, prediction ve canlı regresyon |
| weapon_9mmhandgun / weapon_glock, weapon_9mmAR / weapon_mp5 | HL temeli + bazı Sven sözleşmeleri | Tam reload/secondary/model/event karşılaştırması |
| crowbar, shotgun, crossbow, rpg, gauss, egon, hornetgun | HL temeli mevcut | Sven karşılığının state/animasyon/hasar/efekt matrisi tamamlanmadı |
| handgrenade, tripmine, satchel, snark | HL temeli mevcut | Sven bitiş/remote charge/drop/strip/prediction ayrıntıları |
| displacer, grapple, pipewrench | incelenmedi/kısmi araştırma | Sunucu entity sınıfları henüz yok |
| minigun | uygulandı, hedefli regresyon geçti | F107–F110; registry, spin/fire/idle, heavy hız/jump, barnacle/ladder, tertiary; native feature stack, prediction ve world policy açık |
| Ortak server saldırı yönlendirmesi | uygulandı, hedefli regresyon geçti | F110; native512 timer/button matrisi, tertiary bağımsız timer, callback öncesi bit tüketimi, bounded ammo ve callback ömrü; native tam frame policy değildir |
| M249/sniper internal item bucket | sözleşme doğrulandı, uygulandı | F107; iki native binary'de 3; HUD slot5 değişmedi; altı elemanlı server dizisindeki eski index6 erişimi düzeltildi |
| ammo_uziclip | uygulandı, hedefli regresyon geçti | F101;32 adet9mm, reserve250, model override ve pickup sesi |
| uzi, uziakimbo | uygulandı, hedefli regresyon geçti | F104; server-authoritative tek/çift kullanım, ateş/toggle/pickup/reload/respawn; native split-drop, perk/gold ve prediction açık |
| Ortak reload şarjör aktarımı | uygulandı, hedefli regresyon geçti | F102; server-only helper, index/kapasite/taşma korumaları; client yolu korunuyor |
| Ortak reload başlangıcı | uygulandı, hedefli regresyon geçti | F103; ayrı clip/index, normal DefaultReload delegasyonu, süre/index sınırları ve server body |
| Uzi staged reload | uygulandı, hedefli regresyon geçti | F103/F104; ayrı şarjör fazları, attack kesilmesi, reserve0 cleanup ve holster |
| Uzi duplicate pickup clip dönüşümü | uygulandı, hedefli regresyon geçti | F102/F104; sahiplik/mod değişimi ve koşullu ek ammo; tam native pickup/drop zinciri açık |
| Ortak weapon respawn callback ömrü | uygulandı, hedefli regresyon geçti | F105; policy/spot/factory/floor/time sonrası EHANDLE ve serial; Uzi virtual dispatch; canlı respawn testi açık |
| Uzi split-drop | uygulandı, hedefli regresyon geçti | F106; Linux split/caller ve Windows clip prefix yürütüldü; elde kalan silah, ayrı clip ve yarım reserve; native world sunumu/policy ve canlı test açık |
| Player drop güvenliği ve ortak deploy ömrü | uygulandı, hedefli regresyon geçti | F106; bounded liste, reentry, factory/packing failure, odd ammo koruma ve server DefaultDeploy callback handle kontrolleri |
| CurWeapon bit4 ve Uzi bullet9 | sözleşme doğrulandı, uygulandı | F104; iki binary'de dual≠reload ve plain DMG_BULLET; yerel bullet12 |
| shockrifle | araştırılıyor; dar sözleşmeler doğrulandı | F111–F116; metadata/charge/primary, depletion, secondary, holster/stop, muzzle/priming; sunucu weapon sınıfı henüz yok |
| Shockrifle muzzle sprite helper | uygulandı, hedefli regresyon geçti | F116; bir attachment için oluşturma/görünüm/owner güvenliği; dört handle sahipliği ve reuse/cleanup çağıran silahın görevi, tam hookup/render policy açık |
| Shockrifle area-hit helper | uygulandı, hedefli regresyon geçti | F115; radius/LOS/ek hasar/beam, bounded callback güvenliği ve map reset; tam weapon hookup ve canlı karşılaştırma açık |
| shock_beam | çekirdek uygulandı, hedefli regresyon geçti | F112–F113; Spawn/impact/damage/FX cleanup/ShkFlash, harici cleanup reentry guard; genel shock-glow backend/save formatı/canlı collision karşılaştırması açık |
| sporelauncher | incelenmedi/kısmi araştırma | Sunucu entity sınıfı henüz yok |

Tablodaki kısaltılmış silah adlarında weapon_ öneki geçerlidir. Ayrı ammo ve
projectile kayıtları ayrıca envanterlenmelidir; silah sınıfının varlığı onları
otomatik tamamlamaz. Client sven_weapons.cpp kapsamı sunucu portu değildir.
Makine snapshot'ının incelenmedi etiketleri otomatik export adayları içindir;
yukarıdaki dar mekanik kanıtlarını veya tüm oyun eşitliğini temsil etmez.
