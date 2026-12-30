# CLAUDE.md — OAB Defteri

> Her oturumda otomatik yüklenir. Amaç: projeyi ilk kez gören bir ajanın işi doğru
> okuması ve **kasıtlı kararları kusur sanmaması**. Proje **F2** aşamasındadır (F0
> 31.10.2026'da kapandı; F1'in resmî kapanışı kullanıcıdaki iki işe bağlı). **Ana referans genel tasarımdır:**
> [`docs/tasarim/2026-10-31-genel-tasarim.md`](docs/tasarim/2026-10-31-genel-tasarim.md)
> (taslak v2, bağımsız denetimden geçti — [denetim](docs/kesif/2026-10-31-tasarim-denetimi.md)). Diğerleri:
> [`docs/kesif/2026-10-31-on-degerlendirme.md`](docs/kesif/2026-10-31-on-degerlendirme.md)
> (neden, ne, kararlar), [`docs/plan/2026-10-31-f0-f1-plani.md`](docs/plan/2026-10-31-f0-f1-plani.md)
> (ilk iki fazın işleri ve kapıları), [`docs/plan/2026-11-15-f2-plani.md`](docs/plan/2026-11-15-f2-plani.md)
> (F2'nin işleri, kararları ve kapısı), [`docs/mevzuat/`](docs/mevzuat/BENIOKU.md) (kanonik mevzuat),
> [`docs/sozluk.md`](docs/sozluk.md) (arayüz sözlüğü ve yazım kuralları; kullanıcıya görünen her metin uyar).
>
> Depo dili **Türkçe**: yorumlar, commit mesajları, testler, belgeler ve kullanıcıya
> görünen bütün metinler. Tanımlayıcılar (sınıf, alan, uç adları) İngilizcedir; OYS'den
> gelen model ve API yüzeyi korunur. Tarih `gg.aa.yyyy`, saat dilimi `Europe/Istanbul`.

---

## 1. Altmış saniyede proje

OAB Defteri, okul-aile birliğinin işlerini okulun bilgisayarında yürüten **çevrimdışı
bir masaüstü programıdır** (Windows 10/11 + Pardus 21/23/25). Organlar ve toplantılar,
genel kurul, işlem düzeyinde gelir-gider ve banka mutabakatı, harcama zinciri, bütçe ve
duyurular, denetleme kurulu, kantin ve servis, devir-teslim.

**Konum (bağlayıcı):** program **karar defterinin ve TEFBİS'in yerine geçmez.** Karar
defterine kararlar el ile yazılır ve defter noter tasdiklidir (OAB Yön. md. 13/5, 23/2);
birliğin gelir-gider kayıtlarını TEFBİS'e okul idaresi girer (md. 23/5). Program bunlara
girilecek metni ve listeyi hazırlar, tutarlılığı denetler. Bu cümle arayüzü, kılavuzu,
siteyi ve evrakı kapsar.

**Köken:**
- Masaüstü, paketleme, güvenlik, okul çekirdeği ve ön yüz kiti: **Kütüphane Defteri**
  (`../kutuphane`) — ailenin en güncel iskeleti (PySide6, lisans dizini, saha kabulü).
  Tepsi, ağ kataloğu, Ağ Doktoru, barkod **alınmaz**. Kelebek Sınav (`../kelebek-sinav`)
  ortak atadır.
- İş mantığı: OYS'nin (`../okulapp`) `backend/apps/okul_aile_birligi` modülü (ADR-0028),
  uyarlanarak. OYS bu cihazda bayat olabilir: bakmadan önce `git -C ../okulapp fetch` ve
  `origin/main` teyidi.
- Evrak birikimi ve mevzuat korpusu: `../evrakmotoru` (`mevzuat/*.md`, İŞ 12 OAB seti,
  İŞ 4 servis, İŞ 5 kantin). **O depodan kişisel veri içeren dosya (`_kaynak/`, gerçek
  adlı belgeler) buraya taşınmaz;** yalnız kamuya açık mevzuat ve şablon mantığı.
- AYNEN / UYARLA / ALMA haritası F0'daki genel tasarımda yazılır; haritaya uymayan
  "iyileştirme" yapılmaz.

## 2. Altın kurallar

1. **Mevzuat doğruluğu.** Programın koyduğu her kural (oran, süre, yeter sayı, sınır)
   madde numarasıyla `docs/mevzuat/` kanonik metnine dayanır. Doğrulanamayan hüküm koda,
   arayüze ve evraka girmez; kullanıcıya sorulur. `(Mülga:…)` hüküm yoktur; `(Değişik:…)`
   en güncel hâli esastır. **Özelge ve sirküler mevzuat değildir** — vergi konularında
   yalnız bilgi/uyarı metni olur, hüküm diye basılmaz. **Atıf yazarken** hükmü `docs/mevzuat/`'tan
   oku; adsız "md. 9/2" OAB Yönetmeliğidir, başka mevzuat adıyla yazılır ("BSG Yön. md. 9/2-c").
   Sına: `python scripts/mevzuat/mevzuat_atif.py --hepsi --uyari` (HATA kalamaz; CI kilidi
   `packaging/tests/test_mevzuat_atiflari.py`). `docs/mevzuat/` ve `scripts/mevzuat/` çekirdeği elle
   düzeltilmez, `mevzuat_esitle.py` ile yenilenir (ayrıntı: `docs/mevzuat/BENIOKU.md` §5, §8, §9).
2. **Kural paketi.** Oranlar, süreler, çarpanlar ve sınırlar kodda sabit değil, sürümlü
   kural dosyasındadır; her birlik dönemi kendi kural sürümüyle hesaplanır.
3. **Uyarı + gerekçe, sert engel değil** (OYS kullanıcı kararı 4): program doğrusunu
   gösterir, sapma gerekçesiyle kayda geçer. Sert engel yalnız şu hâllerdedir (kullanıcı
   kararları 31.10.2026): **hesap bütünlüğü** (toplamlar, numara tekilliği, kapanmış dönem,
   yeter sayı hesabı; YK görev tekilliği; bir kişinin aynı dönemde aynı kurulda tek koltuğu; programın **kendi hesapladığı** tutarda mevzuat oranı — arz bedeli,
   pay dağılımı, KDV yok); **hukuken geçersiz işlem** (kantin isteklisinde suç ya da
   hısımlık engeli; servis tespitinin mülki amir onayı olmadan kesinleşmesi; organda mevzuatın saymadığı kişi türü); **kullanıcı
   kararıyla** (aynı kişi aynı dönemde YK'de ve DK'de olamaz; okul müdürü YK'ye giremez;
   hesabın son kaydından sonra denetim izinden silinmiş ya da sırası değiştirilmiş kayıt o
   hesabın girişini kapatır — 03.11.2026, tasarım §4.6.3; öteki zincir bulguları girişi
   engellemez; girişe açık program yöneticisi taşımayan yedek geri yüklenmez — 07.11.2026,
   tasarım §4.4.4; genel kurulda — 15.11.2026, F2 planı S6: seçilen yalnız aynı genel kurulun
   aday kaydından olur ve karar sonucu oylardan hesaplanır, oylarla çelişen "kabul" konamaz
   (hesap bütünlüğü); Denetleme Kurulunun md. 14/5 çağrısı md. 6 aykırılık işareti olmadan
   açılmaz ve veri sorumlusu bilgisi boşken E04 basılmaz (hukuken geçersiz işlem); olağanüstü
   genel kurul Denetleme Kurulunun veli koltuğuna seçim yapmaz — F2 planı S10 (a), md. 13/8
   yalnız YK'yi sayar; 12.12.2026, F2 açık soruları AS-30, AS-76 – AS-81: E14 hazırlık dönemine
   yazılmaz; olağanüstü çağrıda en az bir gündem maddesi ve dağılım toplamı katılanı tutar; DK
   çağrısının raporu ve %10 başvurusunun gelen evrakı aynı dönemden, tek genel kurula, bir kez
   bağlanır; geçişteki son sıra no ve altı kullanılmış sayılır; bir genel kurul tek dönem açar; yeni
   okulda açılış tarihi ve ders yılı girilmeden genel kurul planlanmaz; tutanaktan sonraki genel
   kurul düzeltmesi dönem geçişinden sonra yapılmaz, AS-17; olağanüstü YK seçiminin iptali seçilen
   kurul o günden sonra görev bölümü yaptıysa, seçilenlerden biri düştüyse, dönemde sonra başka
   olağanüstü seçim yapıldıysa ya da geri gelecek kişinin dönemde başka kurul kaydı varsa yapılmaz,
   AS-14; F3'te — 12.12.2026, F3 planı S5: şartlı bağış alt hesabı eksiye düşmez, makbuz yaprağı
   ve karar defteri sıra no'su tekildir (programdan önceki son sıra no ve altı kullanılmış sayılır),
   iptal edilen yaprağa bağlı kayıt iptal ya da ters kayda zorlanır (hesap bütünlüğü); bugünden
   sonraya düşen banka özeti satırı alınmaz, ayni bağış bakiyeye girmez, şartlı alt hesaptan giderde
   amaç bağı boş geçilmez, katılım satırları girilmeden YK toplantı sonucu kaydedilmez; yarıyıl
   ayının yarım kirası ve arz bedelinin üç aylık dönemi programın hesapladığı tutar sayılır).
   Kullanıcının belgeden **girdiği** değer (teminat, kira, artış, ay sayısı, EK-3 puanı,
   taksit) mevzuattan saparsa, eksik belge ve kantinde onay eksikliği uyarı + gerekçedir.
   Henüz girilmemiş veri "eksik"tir, gerekçe istemez; gerekçe yalnız bilinçli sapmada.
4. **Kayıt silinmez, ters kayıtla düzeltilir;** kapanan dönem kilitlenir; her değişiklik
   denetim izine yazılır.
5. **KVKK.** T.C. kimlik numarası varsayılan kapalı (K9); veli verisi en aza (veli listesinden
   yalnız veli adı ve öğrencinin sınıfı alınır, dönem kapanışında ya da elle silinir; adlı cetveli
   yalnız yönetici basar, program saklamaz — T5); duyuru ve ilan çıktılarında kişi adı yok
   (tek istisna mevzuat gereği taşımacı listesi: ad/unvan, plaka, güzergâh — Servis U-E
   md. 10/3); gerçek veri, banka özeti, TEFBİS çıktısı, e-Okul
   listesi depoya girmez (`.gitignore` önler, sızıntı denetimi F1'de kapıya girer).
6. **Terimler Yönetmeliğinkidir:** "Denetleme Kurulu" (Denetim Kurulu değil), "muhasip",
   "birlik", "genel kurul", "tahmini bütçe". Servis evrakında "ihale/teklif/eksiltme"
   yazılmaz — "taşımacının tespiti" (İŞ 4 dersi). Okul müdürü yönetim kurulu üyesi
   değildir, kurula başkanlık etmez.
7. **Test ve lint yalnız Docker'da** (aile kuralı); faz, kod kapısı geçilmeden kapanmaz.
8. **Yayın işleri** (GitHub deposu, etiket, push, site, indirme alanı) dışa açıktır,
   kullanıcı onaylı adımlardır.

## 3. Kararlar (31.10.2026 — ön değerlendirme §9 ve F0 soruları; ayrıntı planın §1.8'inde)

| # | Karar |
|---|---|
| K1 | Gelir-gider **işlem düzeyinde** (banka hareketiyle eşlenir) |
| K2 | Okulda **tek bilgisayar**, rol bazlı yerel hesaplar (MY, başkan, muhasip, sekreter). **Mali kayıtları yalnız muhasip girer** (MY TEFBİS'i muhasibin girişinden sonra yapar). DK her şeyi okur, **yalnız denetim modülüne yazar** (md. 14/5 olağanüstü genel kurul çağrısı dâhil); müdür her şeyi okur, **yalnız kendi yazılarını** (harcama talebi, md. 27/3 uyarısı, yeni okulda genel kurul daveti, olağanüstü genel kurul çağrısı) yazar |
| K3 | Bordro **yok**; personel için özlük, yıllık izin kaydı, kıdem karşılığı (sürüm 2). Çalıştırma biçimi **okula göre**: okul kartında doğrudan işveren / hizmet alımı seçilir, personel modülü yalnız doğrudan işverende açılır |
| K4 | **Kantin ve servis ilk sürümde** (birliğin ve okulun evrakı ve takibi; komisyon kararının yerine geçmez) |
| K5 | Makbuz **basılmaz**; ciltli koçan envanteri ve yaprak kaydı |
| K6 | TEFBİS: giriş listesi + Excel çıktısıyla mutabakat; **otomatik giriş yok** (kullanıcı teyidi 31.10.2026) |
| K7 | Lisans **PolyForm Noncommercial 1.0.0**; kamuya "kaynağı açık" diye tanıtılır |
| K8 | Ad **OAB Defteri**; site `okulapp.org/oab-defteri` |
| K9 | Bağışçının T.C. kimlik no'su **varsayılan kapalı**, ayardan açılır (şifreli, maskeli) |
| T1 | **Kişisel hesaplar** (Argon2id); veri anahtarı her hesap için ayrı sarılır; kurtarma anahtarı basılıp **okul müdürlüğünde kapalı zarfta** saklanır, veliye geçmez |
| T2 | Evrak: **tek içerik, iki çizici** — Word python-docx, PDF ailenin WeasyPrint hattı; LibreOffice/Word gerekmez |
| T3 | Birlik dönemi **genel kuruldan genel kurula**; ders yılı ve TEFBİS dönemiyle eşlem tablosu |
| T4 | **Basit hesap planı** (banka, kasa, şartlı bağış alt hesabı), TEFBİS işlem tipine eşlemli; çift taraflı muhasebe değil |
| T5 | e-Okul'dan **personel** (ad-soyad, görev); **veli listesi** (yalnız veli adı + öğrencinin sınıfı; katılım cetveli için) okulun doldurduğu şablondan, çünkü e-Okul veli adı veren rapor sunmaz (kullanıcı 08.11.2026) |
| T6 | Çarpı **programı kapatır**; tepsi yok |
| — | Kantin arz bedeli vadesi: sözleşmedeki **ayın 10'u** (EK-2 md. 7) esas, Yönetmelikteki **20'si** (md. 17/1) üst sınır; iki tarih kural paketinde |

## 4. Faz durumu

| Faz | Durum |
|---|---|
| F0 Keşif tamamlama + genel tasarım + mevzuat | **tamam (31.10.2026)** — korpus, envanterler, kullanıcı kararları, saha notu, genel tasarım taslak v2, bağımsız denetim (129 bulgu işlendi); kullanıcı "F0 tamam" dedi. Ayrıntı planın §1.7'sinde |
| F1 İskelet + çekirdek + organlar + kural paketi | **sürüyor** — F1a (aile iskeleti) **tamam (31.10.2026)**: kapı CI'da ve Windows'ta elle geçti, ekler planın §2.1'inde. **F1b** (güvenlik çekirdeği, kurulum, okul kartı, roller) **tamam**: 0. adım (yeni logo "okul çatısı ve aile", görünen kütüphane metinleri, sözlük, ölü atıflar) **tamam (01.11.2026)**; 1. adım (kişisel hesaplar ve oturum, denetim izi, erişim günlüğü) **tamam (02.11.2026)**; 2. adım (rol matrisi, rol ve yetki kapısı, konsol geri yüklemesinin rol denetimi, parola kaydı ve hesap satırının izi, Kullanıcılar ve E63, Erişim Günlüğü, ön yüz rol süzmesi) **tamam (04.11.2026)**; 1. ve 2. adım tek PR'la (`f1b-hesaplar`, #4) 04.11.2026'da `main`'e girdi; iki adımın ekleri planın §2.2'sinde; 3. adım (tam yedek ve dosya deposu) **tamam (06.11.2026)**: kod kapısı yeşil, ekleri planın §2.2'sinde, `f1b-yedek` dalından PR'la (#5) 07.11.2026'da `main`'e girdi; Windows'ta Claude sınadı (07.11.2026, paket `bde6adc`: 211 adımdan 182'si geçti), bulunan kusurlar düzeltildi ve paket `76e7979` Windows'ta yeniden sınandı; yeniden sınamada çıkan kusurlar (WebView2'nin form önerisini ve sayfa önbelleğini şifresiz saklaması, kenar çubuğunda tekerlek) düzeltildi ve paket `ccea9c2` Windows'ta sınandı (planın §2.2'sinde iki "Windows ... sonra" eki); USB bellek adımları ve gerçek Pardus kullanıcıda; 4. adım (kurulum sihirbazının kalanı: okul kartının OAB alanları, ders yılı, dönemler, kapalı günler; sihirbazın ilk yönetici hesabı ve kurtarma anahtarı adımı 1. adımda yapıldı) **tamam (07.11.2026)**: kod kapısı yeşil, kararları ve ekleri planın §2.2'sinde, PR #6 ile 08.11.2026'da `main`'e girdi; 5. adım (öğrenci tarafının sökümü, görev türü, CSV ve makro reddi, personelin izli silinmesi, okulun şablonundan veli listesi, veri sorumlusu ve aydınlatma metinleri) **tamam (08.11.2026)**: kod kapısı yeşil, kararları ve ekleri planın §2.2'sinde, PR #7 ile 08.11.2026'da `main`'e girdi; 6. adım kapı (§14 F1b kapısının testleri, kılavuzun F1b bölümleri, yeni ekranlar 1366×768, CI paket hattı) **tamam, Windows sınaması sonraya (09.11.2026)**: kod kapısı yeşil, ekleri planın §2.2'sinde; PR #8 ile 12.11.2026'da `main`'e girdi (kullanıcı isteğiyle sınamadan önce); Windows sınaması 12.11.2026'da F1c'ninkiyle birlikte yapıldı (F1c satırı) |
| F1c Birlik dönemi, kişiler, organlar, kural paketi, ilk evrak | **tamam, Windows sınaması sonraya (11.11.2026)** — kararlar ve 14 adımlık sıra planın §2.3'ünde ("F1c uygulama kararları", 09.11.2026); 0-13. adımların her birinin notu, kapı kanıt tablosu ve "F1c ekleri (11.11.2026)" planın §2.3'ünde; kod kapısı (tam `gates.sh`) Docker'da ve CI'da yeşil; dal `f1c` PR #9 ile 12.11.2026'da `main`'e girdi (kullanıcı isteğiyle sınamadan önce; sınamada bulunan kusurlar yeni dal ve PR'la gider). **Windows sınaması (F1b-6 ile birlikte) 12.11.2026'da `main` paketiyle yapıldı** (planın §2.3'ünde "Windows sınaması (12.11.2026)"): uçtan uca zincir geçti; iki ortak bileşen kusuru (öneri listesinin kırpılması, gerekçe kutusunun düzeltilmiş sapmada kaydı engellemesi) ve geçişte devralınan üyenin seçilme beyanının sınırla karşılaştırılması (kullanıcı kararı 12.11.2026) `f1-sinama-duzeltmeleri` dalında. **Pardus 25 sınaması 12-13.11.2026'da** ayrı bir Claude oturumuyla yapıldı (planın §2.3'ünde "Pardus sınaması"): USB bellekle yedek ve geri yükleme dahil zincir geçti (geçici `LD_PRELOAD` çaresiyle); üç kusur (GLX çökmesi — gömülü libstdc++/libgbm, dış süreçlerin paketin kütüphane yolunu devralması, İngilizce ve USB göstermeyen Qt dosya penceresi) aynı dalda giderildi. 13.11.2026'da düzeltme dalının paketiyle `LD_PRELOAD`'suz yeniden sınandı: üç kusur geçti, "Personelden ekle" Pardus'ta tam; çıkan yeni kusurlar (lisans bağlantısı, zenity penceresinin arkaya düşmesi, Word süzgeci, kayıtta son klasör, önbellek büyümesi) aynı dalda giderildi; 14.11.2026'da bu düzeltmelerin paketiyle (`63ecd0c`) Pardus'ta son sınama yapıldı, USB bellek dahil hepsi geçti. Dal PR #11 ile 15.11.2026'da `main`'e girdi. Kalan (F1'in resmî kapanışı buna bağlı): kurulum sihirbazı sayfalarının görsel karşılaştırması ve E01-E03'ün pilot belgelerle karşılaştırması (kullanıcıda) |
| F2 Genel kurul | **sürüyor** — plan [`docs/plan/2026-11-15-f2-plani.md`](docs/plan/2026-11-15-f2-plani.md) (15.11.2026; altı okuyucu ve üç mercekli eleştiriyle). 0. adım (karar turu) **tamam (15.11.2026)**: S1-S13'ün hepsinde önerilen varsayılan kabul edildi (planın §9 başı), S6'nın dört sert engeli altın kural 3'te. 1-12. adımlar **tamam (15-16.11.2026)**; E04'ün dört alt metni 16.11.2026'da kullanıcı onayıyla kuruldu (planın §9 S8 (i)). 13. adım (kapı): **kod kapısı yeşil (17.11.2026)**, `gates.sh` tam zinciri, kanıt tablosu ve "F2 ekleri (16.11.2026)" planın §8'inde; dal `f2-plan` PR #14 ile 11.12.2026'da `main`'e girdi. **Windows sınaması (Claude) iki turda yapıldı:** 11.12.2026'da `main` paketiyle uçtan uca yeni okul zinciri geçti, beş arayüz kusuru (K1-K5) PR #15 ile 12.12.2026'da `main`'e girdi; 12.12.2026'da düzeltmelerin paketiyle olağanüstü genel kurul (md. 9/6), seçim iptaliyle geri dönen düşme, tutanak sonrası düzeltme kapısı ve görev bölümü yolları geçti, bulgular (ileri tarihli toplantı sonucunda uyarı + gerekçe, görünüm düzeltmeleri) PR #17 ile 12.12.2026'da `main`'e girdi. Açık sorular [`docs/kesif/2026-11-16-f2-acik-sorular.md`](docs/kesif/2026-11-16-f2-acik-sorular.md) **12.12.2026'da cevaplandı** (kararlar planın §9'unda, "F2 uygulama kararları (kullanıcı, 12.12.2026)"), PR #16 ile aynı gün `main`'e girdi. Kalan (F2'nin kapanışı buna bağlı): Pardus sınaması (kullanıcıda; USB bellekle yedek ve geri yükleme dahil) |
| F3 Yönetim kurulu, gelir-gider, banka, makbuz, kantin kirası | **sürüyor** — plan [`docs/plan/2026-12-12-f3-plani.md`](docs/plan/2026-12-12-f3-plani.md) (altı okuyucu ve üç mercekli eleştiriyle); önerilen dört alt faz (F3a YK ve karar defteri, F3b mali çekirdek, F3c koçan ve TEFBİS işaretleri, F3d kantin kira-pay), her biri kendi PR'ıyla. 0. adım: karar turu **tamam (12.12.2026)** — S1-S10'un hepsinde önerilen varsayılan kabul edildi (planın §9 başı), S5'in sertleri altın kural 3'te; korpus eklemeleri (2429 md. 1-2, OKY md. 4) ve tasarım düzeltme taslağı ([belge](docs/kesif/2026-12-23-f3-tasarim-duzeltmeleri.md)) **tamam (23.12.2026)**. F3a-1 (kural paketi `r3`, motor) **tamam (23.12.2026)**: 79 kural, üç mercekli denetim işlendi, notu planın §8'inde; `r3` F3a PR'ında donar; pilot okulun muhasibiyle görüşme (planın Ek A'sı) kullanıcıda, fazı kilitlemez. Plan PR #19 ile 12.12.2026'da `main`'e girdi; dal `f3a`. F3a-2 (toplantı durumları, toplu katılım, devamsızlık önerisi, aylık toplantı ve md. 13/8 süresi; ekranı F3a-4b'de) **tamam (23.12.2026)**: tam kapı yeşil, iki denetim turu işlendi, notu ve AS-14'ün kapsamına ilişkin açık soru planın §8'inde. F3a-3 (karar, karar defteri, sakat karar, defter tasdikleri, karar bağları; ekranı F3a-4b'de) **tamam (23.12.2026)**: tam kapı yeşil, iki denetim turu işlendi, notu ve iki açık soru (yanlış kabulün geri alınması, reddedilen kararın sıra no'su) planın §8'inde. F3a-4a (evrak: DFT cümlesi, E15, E16, E23, E65, evrak kaydının dönem anahtarı; ekranı F3a-4b'de) **tamam (23.12.2026)**: tam kapı yeşil, dört mercekli denetim işlendi, notu planın §8'inde. F3a-4b (Yönetim Kurulu Toplantıları ve Defterler ekranları, karar bağı ve evrak kartları, pano, kılavuz) **tamam (23.12.2026)**: tam kapı yeşil, tarayıcıda uydurma veriyle gezildi, beş mercekli denetim işlendi, notu planın §8'inde. F3a PR #20 açık; paketinin Windows sınamasında çıkan sekreter kilidi kullanıcı kararıyla (23.12.2026) açıldı: **sekreter görevi boşken YK görev bölümünü program yöneticisi de kaydeder** (planın §8'inde "Sekreter kilidi"). Yeni paketin Windows sınaması **tamam (24.12.2026)**: zincir geçti, bulunan dört kusur (E15'te o günkü görev, E16'da kişi başına satır, hesap değişince Genel Bakış, düşmüş üyelerin eksik sayımı) aynı dalda giderildi (planın §8'i). Sırada PR #20'nin birleşmesi (kullanıcı onayıyla; birleşince `r3` donar) |

Sapmalar ve tasarımda yazmayan kararlar faz bittikçe "F<n> ekleri (tarih)" satırıyla
plan/tasarım belgesine işlenir.
