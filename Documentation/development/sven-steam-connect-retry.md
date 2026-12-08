# Steam bağlantı tekrarları — 2026-12-07

## Gözlem ve sınır

Yeni engine.log ve xash_logs.txt aynı başlangıçtan sbmesh
109.176.229.158:27022 adresine beş giriş denemesi içeriyor.
Challenge aynı kalıyor; her denemede yeni sb_connect request ID,
ownership ticket ve game-connect token üretiliyor. Android AuthList
ACK'leri ilgili CRC'yi içeriyor; ownership sonucu da başarılı.
AuthList'teki ticket sayısı1'den5'e yükseliyor.

Bu kayıtta CM/broker bağlantı hatası, sunucudan kabul veya açık ret
yanıtı yok. FastDL henüz başlamıyor. Önce başka bir uzak sunucudan
disconnect yapılması bu yeni kayıtta ön koşul değil. Dolayısıyla
disconnect'in tek neden olduğu veya bir Cloudflare/FastDL hatası
bulunduğu sonucuna varılmadı.

Kesin bulunan istemci davranışı: UDP connect tekrarında bilet/CM
kaydının ve cdkey'nin yeniden oluşturulması. Bunun sunucunun yavaş
doğrulamasını yeniden başlatması bir olasılık; sunucu logu olmadan
bu sunucunun sessizliğinin kesin nedeni olduğu iddia edilemez.

## Düzeltme

- Gerçek Steam biletiyle hazırlanmış son connect datagramı, yalnız
  aynı giriş denemesinde tekrar gönderilmek üzere tutulur. Yeniden
  serileştirilmediği için ticket, cdkey ve userinfo aynı kalır.
- Cache yalnız ca_connecting/GoldSrc için, aynı adres+port, challenge,
  server SteamID, secure bayrağı, appid ayarı, gamefolder ve userinfo
  ile kullanılabilir. En fazla60 saniye geçerlidir; tek2048-byte
  datagram ve sabit metadata içerir. Sahte/null-ticket yolu cache'lenmez.
- Manuel disconnect (zaten disconnected olsa bile), bilet iptali
  ve broker transport kaybı cache'in bütün belleğini sıfırlar.
  Yeni bağlantı eski sunucunun biletini kullanamaz.
- Bilet hâlâ beklenirken aynı binding için ikinci CM işi başlatılmaz.
  Mevcut15 saniyelik watchdog deadline'ı her tekrarda ötelenmez.
  Challenge/adres/SteamID/appid/secure değişirse yeni request başlar.
  Gönderim başarısızlığında eski deadline yeni isteğe miras kalmaz.
- Taşan connect paketi gönderilmez/cache'lenmez; wire boyut limiti
  büyütülmedi. Mevcut bağlantı tekrar sayısı ve sunucu politikası
  değiştirilmedi.
- cl_goldsrc_debug>=1 ile bağlanılan sunucunun connectionless
  yanıtları da görünür. Varsayılan konsola yeni per-frame spam eklenmedi.

Paylaşılan engine yolu Android/iOS için geçerlidir; launcher/auth
mesaj biçimleri, imzalı ownership ticket içeriği ve lisans/VAC kuralları
değiştirilmedi. Sunucuya özel adres/model/weapon eşlemesi eklenmedi.

## Doğrulama

scripts/tests/test_sven_steam_connect_retry.py gerçek C cache/builder ve
broker request/cancel gövdelerini kontrollü engine sınırlarında
ASan/UBSan ile yürütür. Beş tekrarın byte-byte aynı paketi göndermesi,
yeni cdkey üretilmemesi, binding/timeout/lifecycle invalidation,
overflow, fake-ticket ve yavaş CM/pending request senaryoları sınanır.
Disconnect ve broker-loss çağrı yerleri ayrıca kaynak üzerinden denetlenir.

cl_main.c ve cl_steam.c gerçek başlıklarıyla ARM64/Termux clang C syntax
kontrolünden geçti. Bu, SDL linkli APK/iOS derlemesi veya gerçek Steam
sunucusunun yeni build'i kabul ettiğinin kanıtı değildir.
Yeni build ile sbmesh canlı bağlantı testi gereklidir. Sessizlik sürerse
cl_goldsrc_debug1 kaydı artık connectionless yanıtları da gösterecektir;
sunucu logu veya ağ yakalaması ek ayırıcı kanıt olabilir.

## Başarılı kayıt ve zorla kapatma sonrası reconnect

engine1.log aynı68366c9 build'inde, yaklaşık altı dakika sonraki yeni
çalıştırmada sbmesh'e ilk denemede kabul ve tamamlanan signon gösteriyor.
Başarısız kayıtta ownership/AuthList onayları da başarılıydı.
Kabulden önce FastDL aşaması başlamadığı için oyun dosyası önbelleği,
bu iki kayıttaki accept/no-accept farkını doğrudan açıklamaz. Beklerken
eski oturumun sona ermesi olasıdır; bu iki kayıt tek başına kanıtlamaz.
Başarılı kayıt henüz bu yamayı içermediğinden yama başarısı sayılmaz.

Ek kaynak karşılaştırması:

- steam-refs/goldsrc-reverse/engine/net_ws.cpp ve
  steam-refs/ReHLDS_Sven/rehlds/engine/net_ws.cpp clientport27005 kullanır.
- İlgili sv_main.cpp SV_ConnectClient akışı aynı tam uzak adresi
  (IP+UDP portu) reconnect olarak tanır. Eski oyuncu callback'i/Steam
  disconnect bildirimi yapılıp yeni bağlantı standart auth yolundan geçer.
  ReHLDS_FIXES dalında10 saniyeden eski aynı-IP kayıtları için ayrıca
  gevşetilmiş eşleşme vardır; portun ona bağlı davranması gerekmiyor.
- Bunlar mevcut kaynak referanslarıdır; bütün özel Sven sunucularının
  aynı reconnect politikasını kullandığının binary/canlı kanıtı değildir.

Bizde clientport0 olduğundan süreç tekrar açıldığında farklı yerel UDP
portu seçiliyordu. Varsayılan27005'e uyarlandı. Explicit -clientport,
ip_clientport, cl_nat ve port meşgulse ephemeral fallback davranışı
korundu. Paylaşılan engine yolu Android/iOS için geçerli; uygulamanın
force-stop sırasında kod çalıştırabildiği varsayılmadı.

Bu bir eski oyuncuyu SteamID beyanıyla silme veya doğrulamayı atlama
işlemi değildir. Aynı dış adres korunursa sunucunun mevcut reconnect
policy'sine ulaşmayı kolaylaştırır. NAT farklı port verirse, IP/ağ
değişirse, başka süreç27005'i tutarsa veya özel sunucu reconnect'i
engellerse eski oturumun timeout'unu istemci zorla kaldıramaz.
Bu durumlar için garanti edilmiş anlık slot devralma iddiası yoktur.
Belirsiz her Steam validation reddine kör retry döngüsü eklenmedi.

Broker transport kaybı ayrıca pending request ID/deadline'ını geçersiz
kılar; eski TCP oturumunun bekleyen işi yeni broker'a miras kalmaz.

Ek regression gerçek NET_OpenIP gövdesini POSIX UDP socket'leriyle
çalıştırır: üç socket kapat/aç döngüsünde sunucunun aynı kaynak IP/portu
görmesi, port meşgul fallback'i, cl_nat, explicit port ve port0 seçimi.
Bu yerel socket testi NAT/Steam sunucu davranışının veya SIGKILL sırasında
sağlıklı quit gönderiminin kanıtı değildir.

Son doğrulama: üç hedefli test3.795s, bütün206 Sven regresyon
testi142.999s ile geçti. Üç değişen C çeviri birimi gerçek başlıklarla,
XASH_ENGINE_TESTS kapalı/açık ARM64 clang syntax kontrolünden geçti.
Tam APK/iOS linki ve cihazda sbmesh/force-stop reconnect testi yapılmadı.
resvenclient ve HLSDK server portu bu çalışmada değiştirilmedi.
