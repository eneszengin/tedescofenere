tedescofenere.com

Domenico Tedesco'nun Fenerbahçe dönemini kayıt altına alan, bugününü takip eden ve Fenerbahçe'nin güncel sonuçlarını aynı yerde tutan tek sayfalık bağımsız taraftar sitesi.

Yayında: https://tedescofenere.com

Bağımsız bir sayfadır. Fenerbahçe Spor Kulübü, Bologna FC 1909 ya da Domenico Tedesco ile resmî bir bağı, izni veya ortaklığı yoktur.

Sayfada ne var
Fikstürler — iki sekme: Tedesco'nun Fenerbahçe dönemi (45 maç, tamamı) ve görevdeki teknik direktör. Skora tıklayınca o maçın raporu açılır. Görevden ayrılan hocaların dönemleri veride kalır, sekme çubuğundan ve üstteki karne şeridinden çıkar; teknik direktörler tablosunda adlarına tıklayınca fikstürleri açılır. Teknik direktör değişince görevdeki hocanın seti kapatılıp yeni bir set açılır; gece botu her zaman "fb-simdi" kimlikli sete ve teknik direktörler tablosundaki "sürüyor" satırına yazar.
Karşılaştırma — 2010-11'den bugüne 16 teknik direktör dönemi arasından seçim yapıp yan yana koyma. Kulvar süzgeci: tüm maçlar, sadece lig, sadece Avrupa, sadece derbi. Derbi seçilince maç listesi de gelir.
Teknik direktörler — 2010-11'den bugüne maç başına puan tablosu.
Domenico Tedesco — kısa özgeçmiş ve kariyer tablosu.

Güncelleme
Site her gün kendini kontrol eder. scripts/gunluk.py tarihi geçmiş ama skoru boş maçları bulur, ESPN'in açık JSON API'sinden doldurur, teknik direktör karnesini fikstürden yeniden hesaplar ve "son güncelleme" tarihini tazeler. Yalnızca bekleyen maçların tarihleri sorulur; bekleyen yoksa ağa hiç çıkılmaz. Maç yoksa hiçbir şey yapmaz, boş commit atmaz. Anahtar ya da hesap gerekmez. Çalışma saati gece 01:00 (TR); akşam maçları aynı gece girer.

Güvenlik frenleri: var olan bir skoru asla ezmez, yalnızca boş olanı doldurur. Skoru ancak kaynak maçı bitmiş saydığında yazar. Yazmadan önce tırnaksız skor / tarih sırası / karne tutarlılığı doğrulanır; biri kalırsa dosyaya hiç dokunulmaz. Lig fikstür tarihini oynatırsa ±2 gün tarar ve aynı rakip/saha ile tek aday varsa tarihi düzeltip skoru yazar; birden fazla aday varsa dokunmaz.

Kaynağa erişimi sınamak için: Actions > Günlük skor kontrolü > Run workflow, "Yalnızca kaynağa erişimi sına" işaretli.

Elle güncellemek için index.html içindeki veri bloğunda null yerine skoru tırnak içinde yaz ("2-1"), gerisi otomatik hesaplanır. Tırnak önemli: tırnaksız yazılan skor JavaScript'te çıkarma işlemi sayılır ve sayfanın o noktadan sonrasını çizilmez hale getirir.

Kaynak: ESPN açık JSON API (site.api.espn.com). Yalnızca tarayıcı User-Agent'ı ile yanıt veriyor; sade bir bot başlığına 403 dönüyor. Türkiye Kupası bu kaynakta yok, o maçlar elle girilmeli.

Önceki kaynak Mackolik arşiviydi; sunucu IP'lerini 403 ile reddetmeye başlayınca bırakıldı.
