// Kullanım Kılavuzu — kabuk, bölüm dizilişi ve sözlük kilitleri (aile kalıbı). Aile iskeletinin
// kütüphane içeriği ve onu ekran metinleriyle eşleyen testler F1a-2'de silindi. F1c'nin bölümleri
// (13. adım) aynı kilitlere bağlandı: ekran, sekme, düğme ve belge adları ekran sabitlerinden okunur.
// F2'nin bölümleri (Genel Kurul, Gelen-Giden Evrak) ve F3a'nınkiler (Yönetim Kurulu Toplantıları,
// Defterler) ve güncellenen bölümler de aynı kilitlerdedir.
//
// Üç tür kilit var:
// 1. Ekran adları DEPODAN gelir: sekme, başlık ve düğme adları ekran sabitlerinden okunur;
//    ekrandaki ad değişirse kılavuz da değişmek zorunda kalır.
// 2. Sözlük (docs/sozluk.md, bağlayıcı): iç kodlar (§2) ve "Kullanılmaz" sütunu (§1) bütün
//    bölümlerde geçmez. Tarama çizilmiş metin üzerindedir ve İKİ uçta yapılır (bütün yetenekler
//    açık, hiçbiri açık değil): kaynak taransa yorumlar ve kod takılırdı, tek uç taransa
//    `yetki.acik(…)`in öteki kolu görülmezdi.
// 3. Mevzuat alıntıları docs/mevzuat'taki metinle BİREBİR yazılır. Ön yüz konteynerine yalnız
//    frontend/ bağlıdır, korpus buradan okunamaz: beklenen metinler `MEVZUAT_ALINTILARI`ye o
//    dosyalardan kopyalanır (aile kalıbı); sayfadaki her `Mevzuat` kutusu bu tabloyla eşleşmek
//    zorundadır, tabloda olmayan alıntı testi düşürür.
//
// Metin denetimleri `textContent` üzerinden yapılır: `getByText` yalnız tek elemanın metnine
// baktığından <strong>/<kbd> sınırını aşan ifade eşleşmezdi.

import { render, screen, within } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { describe, expect, it, vi } from "vitest";

import { TAB_ITEMS as AYAR_SEKMELERI } from "../ayarlar/AyarlarPage";
import {
  ACILIS_HAZIRLIK,
  BIRLIK_DONEMI_BASLIGI,
  DEFTERLER_KARTI_BASLIGI,
  DUGME_DEFTERLERI_AC,
  DONEM_YOK_YENI_OKUL_ACIKLAMASI,
  DUGME_DONEMI_IPTAL,
  DUGME_SURUMU_GUNCELLE,
  KURAL_GUNCELLEME_BASLIGI,
  KURAL_KOPYASI_BOZUK,
  KURAL_SURUMU_AYARLAR_BASLIGI,
} from "../birlik-donemi/metinler";
import {
  DEGISTIRILMIS_HESAP_KARTI_BASLIGI,
  DENETIM_IZI_KARTI_BASLIGI,
  EKSIK_EKLER_KARTI_BASLIGI,
  GERI_YUKLEME_KARTI_BASLIGI,
} from "../butunluk/metinler";
import {
  BOLUM_BASLIGI,
  DEFTERLER_BASLIGI,
  DUGME_ARSIV,
  DUGME_DOLDU,
  DUGME_DUZELT as DUGME_DEFTER_DUZELT,
  DUGME_IPTAL as DUGME_DEFTER_IPTAL,
  DUGME_KARAR_DEFTERI,
  TASDIK_UYARISI_BASLIGI,
} from "../defterler/metinler";
import { ERISIM_GUNLUGU_BASLIGI } from "../erisim/metinler";
import {
  DUGME_OLUSTUR,
  DUGME_PDF,
  DUGME_WORD,
  E01_ADI,
  E02_ADI,
  E03_ADI,
  E04_ADI,
  E05_ADI,
  E06_ADI,
  E07_ADI,
  E08_ADI,
  E09_ADI,
  E10_ADI,
  E11_ADI,
  E12_ADI,
  E13_ADI,
  E14_ADI,
  E64_ADI,
  TASLAK_ACIKLAMASI,
  URETIM_UYARILARI_BASLIGI,
} from "../evrak/metinler";
import {
  DEFTER_BASLIGI,
  DUGME_TAMAMLA,
  DUGME_UYE_EKLE,
  GECIS_BASLIGI,
  ILK_DONEM_BASLIGI,
  KURUL_BASLIGI,
  SAYAC_BASLIGI,
  GEREKMIYOR_NOTU,
  SIHIRBAZ_ADIM_ADI,
  TAMAMLA_BASLIGI,
} from "../gecis-kurulumu/metinler";
import {
  DEFTER_YOK,
  DOKUM_ADI,
  DUGME_DEFTER,
  DUGME_YENI_KAYIT,
  GELEN_GIDEN_BASLIGI,
  KAYIT_ACIKLAMASI,
  SIRADAKI_NO,
} from "../gelen-giden-evrak/metinler";
import {
  ADIM_CAGRI,
  ADIM_ILAN,
  ADIM_PLANLA,
  ADIM_SONRASI,
  ADIM_TOPLANTI,
  ADIM_TUTANAK,
  ALAN_CAGRI_KARARI,
  BELGELER_BASLIGI,
  DK_CAGRI_BOLUM_BASLIGI,
  DK_RAPORU_EKI_BASLIGI,
  DONEM_GECISI_BASLIGI,
  DOSYA_EKLERI_BASLIGI,
  DUGME_ADLI_PDF,
  DUGME_CAGRI,
  DUGME_DIVAN,
  DUGME_DONEM_GECISI,
  DUGME_EVRAK_KAYDI,
  DUGME_IBRA,
  DUGME_ILAN,
  DUGME_IPTAL,
  DUGME_KATILIM_ISARETLERI,
  DUGME_PLANLA,
  DUGME_SECIM,
  DUGME_TUTANAK_TAMAMLA,
  GENEL_KURUL_BASLIGI,
  LISTE_BASLIGI,
} from "../genel-kurul/metinler";
import {
  KILIT_EKRANI_BASLIGI,
  KURTARMA_ILE_AC_ETIKETI,
  UYELIK_ASKISI_METNI,
} from "../guvenlik/KilitEkrani";
import { KURTARMA_BELGESI_ADI } from "../guvenlik/kurtarma";
import {
  DOSYA_KAYIP_BASLIGI,
  DURUST_SINIRLAR,
  SIFRELI_YEDEK_DUGMESI,
  SIFRELI_YEDEK_KARTI_BASLIGI,
  YEDEK_RAPORU_ADI,
} from "../guvenlik/metinler";
import { KISISEL_VERI_BASLIGI, TEYIT_BASLIGI } from "../hakkinda/metinler";
import {
  BIRLIK_KISILERI_SEKMESI,
  DUGME_BIRLIK_KISISI_EKLE,
  DUGME_PASIF_YAP,
  DUGME_PERSONELDEN_EKLE,
  DUGME_VELI_LISTESINDEN_EKLE,
  VELI_LISTESI_SEKMESI,
} from "../kisiler/metinler";
import { TABS as KISI_SEKMELERI } from "../kisiler/KisilerPage";
import {
  ALAN_UYELIK,
  DUGME_ASKIDAN_CIKAR,
  DUGME_KAPAT,
  DUGME_SIFIRLA,
  KULLANICILAR_BASLIGI,
  GOREV_BOLUMUNU_GIR,
  ORGANLARA_GIT,
  YENI_HESAP_BASLIGI,
} from "../kullanicilar/metinler";
import { ADIMLAR as SIHIRBAZ_ADIMLARI } from "../kurulum/KurulumPage";
import {
  CAGRI_YAZISI_ADI,
  DUGME_CAGRI_KARARI_BAGLA,
  DUGME_DAYANAK,
  DUGME_DK_GOREV_BOLUMU,
  DUGME_DUSUR,
  DUGME_ENGEL,
  DUGME_GOREV_BOLUMU,
  DUGME_KARAR_BAGLA,
  DUGME_KAYDI_IPTAL,
  DUGME_YEDEK_CAGIR,
  DUGME_YK_TOPLANTILARI,
  ORGANLAR_BASLIGI,
  TOPLANTI_GUNU_BASLIGI,
} from "../organlar/metinler";
import { TAB_ITEMS as ORGAN_SEKMELERI } from "../organlar/OrganlarPage";
import { YETENEK_ADLARI } from "../oturum/api";
import type { YetenekAdi } from "../oturum/api";
import { YetkiDegeri, hazirYetki } from "../oturum/yetki";
import type { Yetki } from "../oturum/yetki";
import { GENEL_KURUL_MADDESI, YOL_HARITASI_MADDELERI } from "../pano/BaslangicYolHaritasi";
import {
  AY_BASLIGI,
  DEFTERE_ISLENECEK_BASLIGI,
  DEFTER_ADI,
  DONEM_ONAYI_BASLIGI,
  GK_IKINCI_TOPLANTI_BASLIGI,
  GK_ILAN_BASLIGI,
  GK_OLAGAN_BASLIGI,
  GK_YENI_OKUL_BASLIGI,
  HAFTA_BASLIGI,
  HESAP_ONERISI_BASLIGI,
  IBRA_BILDIRIMI_BASLIGI,
  KURAL_SURUMU_BASLIGI,
  MUDUR_YAZISI_BASLIGI,
  SEKME_OZET,
  SEKME_TAKVIM,
  TAMAMLANACAKLAR_BASLIGI,
  TEFBIS_BASLIKLARI,
  VERI_SORUMLUSU_TAMAMLANACAK,
  YAPILDI_PENCERESI_BASLIGI,
  YARIM_TASLAK_BASLIGI,
  YK_AYLIK_TOPLANTI_BASLIGI,
  YK_DEVAMSIZLIK_BASLIGI,
  YK_GOREV_BOLUMU_BASLIGI,
  YK_OLAGANUSTU_CAGRI_BASLIGI,
  YK_SONUC_BEKLIYOR_BASLIGI,
  YK_TOPLANTISI_BASLIGI,
} from "../pano/metinler";
import { CIZELGE_BASLIGI, DUGME_TEMSILCI_EKLE, TEMSILCILER_BASLIGI } from "../temsilciler/metinler";
import {
  AYLAR_BASLIGI,
  CAGRI_BASLIGI,
  CIZELGE_ADI,
  DEVAMSIZLIK_BASLIGI,
  DUGME_DUZELTME_KARARI,
  DUGME_ISLENDI,
  DUGME_KARAR_SONUCU,
  DUGME_KATILIM,
  DUGME_PLANLA as DUGME_TOPLANTI_PLANLA,
  DUGME_SAKAT,
  DUGME_SONUC as DUGME_TOPLANTI_SONUCU,
  DUGME_TASLAK_EKLE,
  DUGME_TOPLANTI_IPTAL,
  DUGME_YER_DUZELT,
  SAYFA_BASLIGI as YK_TOPLANTILARI_BASLIGI,
  TOPLANTI_BELGESI_ADI,
} from "../yonetim-kurulu/metinler";
import { KILAVUZ_SIHIRBAZ_KAPALI_METNI } from "./bolumler/PrograminKonumu";
import {
  AltBaslik,
  Ekran,
  Ipucu,
  KapiliEkran,
  KilavuzBolumu,
  Kod,
  Mevzuat,
  Tus,
} from "./KilavuzKabugu";
import KilavuzPage, { KILAVUZ_BOLUMLERI } from "./KilavuzPage";

/** Sihirbazı açabilen hesap (program yöneticisinin yeteneği). */
const SIHIRBAZ_ACIK = hazirYetki(["kurulum_tamamlama"]);
const BUTUN_YETENEKLER = hazirYetki(YETENEK_ADLARI);
const HICBIR_YETENEK = hazirYetki([]);

/** Bölüm dosyalarının kaynağı (`./bolumler/Ad.tsx` → metin). */
const BOLUM_KAYNAKLARI = import.meta.glob<string>("./bolumler/*.tsx", {
  query: "?raw",
  import: "default",
  eager: true,
});
const SAYFA_KAYNAGI = import.meta.glob<string>("./KilavuzPage.tsx", {
  query: "?raw",
  import: "default",
  eager: true,
})["./KilavuzPage.tsx"];
const KILIT_EKRANI_KAYNAGI = import.meta.glob<string>("../guvenlik/KilitEkrani.tsx", {
  query: "?raw",
  import: "default",
  eager: true,
})["../guvenlik/KilitEkrani.tsx"];

function sekmeAdi(sekmeler: ReadonlyArray<{ key: string; label: string }>, key: string): string {
  const sekme = sekmeler.find((s) => s.key === key);
  if (!sekme) throw new Error(`Sekme yok: ${key}`);
  return sekme.label;
}

/** Sıra kullanıcının iş sırasıdır; adı sabiti olanlar ekranın sabitinden gelir. */
const BEKLENEN_BOLUMLER: ReadonlyArray<readonly [id: string, baslik: string]> = [
  ["programin-konumu", "Programın Konumu"],
  ["programi-kurmak", "Programı Kurmak"],
  ["ilk-kurulum", "İlk Kurulum"],
  ["genel-bakis", "Genel Bakış"],
  ["hesaplar-ve-oturum", "Hesaplar ve Oturum"],
  ["kullanicilar", KULLANICILAR_BASLIGI],
  ["okul-karti", sekmeAdi(AYAR_SEKMELERI, "okul")],
  ["ders-yili-kapali-gunler", "Ders Yılları ve Kapalı Günler"],
  ["kisiler", "Kişiler"],
  ["veli-listesi", VELI_LISTESI_SEKMESI],
  // F1c (13. adım): birlik kişileri, birlik dönemi, geçiş kurulumu, organlar, temsilciler.
  ["birlik-kisileri", sekmeAdi(KISI_SEKMELERI, "birlik")],
  ["birlik-donemi", BIRLIK_DONEMI_BASLIGI],
  ["gecis-kurulumu", GECIS_BASLIGI],
  // F2: genel kurul (birlik dönemini açar, organları seçer) ve gelen-giden evrak.
  ["genel-kurul", GENEL_KURUL_BASLIGI],
  ["organlar", ORGANLAR_BASLIGI],
  // F3a: yönetim kurulunun toplantıları ve kararları, tasdikli defterler.
  ["yk-toplantilari", YK_TOPLANTILARI_BASLIGI],
  ["temsilciler", TEMSILCILER_BASLIGI],
  ["gelen-giden-evrak", GELEN_GIDEN_BASLIGI],
  ["defterler", DEFTERLER_BASLIGI],
  ["yedek-ve-geri-yukleme", "Yedek ve Geri Yükleme"],
  ["guvenlik-ve-kvkk", "Güvenlik ve Kişisel Veriler"],
  ["guncelleme", sekmeAdi(AYAR_SEKMELERI, "guncelleme")],
  ["cikis-ve-kapanis", "Çıkış ve Kapanış"],
];

/** Her `Mevzuat` kutusunun beklenen metni (kaynak satırı → docs/mevzuat'tan birebir kopya). */
const MEVZUAT_ALINTILARI: Readonly<Record<string, string>> = {
  "Yönetmelik md. 12/3":
    "Yönetim kurulu, seçimden sonraki ilk hafta içinde okulda toplanarak üyeleri arasından bir başkan, bir başkan yardımcısı, bir muhasip ve bir sekreter seçerek görev ve iş bölümü yapar. Yönetim kurulu üyelerinden üyeliği sona erenlerin yerine yedeklerin çağrılmasıyla oluşan yeni yönetim kurulu bir hafta içinde toplanarak aralarında görev dağılımı yaparlar.",
  "Yönetmelik md. 9/1":
    "Genel kurul, birliğin üyelerinden meydana gelir. Genel kurul, birlik yönetim kurulunun davetiyle her yıl en geç Ekim ayının sonuna kadar; yeni açılan okullarda ise okul müdürünün daveti üzerine okulun açıldığı tarihten itibaren en geç iki ay içinde okulda toplanır.",
  "Yönetmelik md. 9/2":
    "Genel kurul, katılan üyelerle toplanır ve bunların çoğunluğu ile karar alır. Ancak toplantı yeter sayısı, yönetim ve denetleme kurullarının asıl ve yedek üye sayısının dört katından, öğrenci mevcudu yüzün altında olan okullarda ise yönetim ve denetleme kurullarının asıl ve yedek üye sayısının iki katından az olamaz. Genel kurulun toplanamaması durumunda, en geç otuz gün içinde çoğunluk aranmaksızın toplantı yapılır ve kararlar katılanların çoğunluğu ile alınır.",
  "Yönetmelik md. 9/3":
    "Genel kurul toplantılarının yeri, zamanı ve gündemi en az onbeş gün önceden üyelere elden yazılı olarak bildirilir, okul ilan panosu ile okulun internet sayfasında duyurulur.",
  "Yönetmelik md. 11/1-ç":
    "Genel kurulda hesaplar ibra edilmediğinde diğer gündem maddelerinin görüşülmesine devam edilir. Divan, ibra edilmeyen muhasebe evraklarını tutanak altına alarak seçilen yeni yönetim ve denetleme kuruluna teslim eder. Bu durum, yeni yönetim kurulu ve okul yönetimi tarafından il/ilçe millî eğitim müdürlüğüne resmî yazıyla bildirilir.",
  "Yönetmelik md. 13/3":
    "Eğitim ve öğretim yılı içinde en az dört üyenin katılımı ile ayda bir toplanır ve karar yeter sayısı üçtür. Toplantılar gerektiğinde okulun eğitim ve öğretime açık olmadığı zamanlarda da yapılabilir.",
  "Yönetmelik md. 13/5": "Yönetim kurulu kararları, karar defterine el ile yazılarak imzalanır.",
  "Yönetmelik md. 13/6":
    "Özürsüz olarak üst üste üç toplantıya katılmayan yönetim kurulu üyesinin görevi sona erer. Bu şekilde görevi sona erenler ile öğrencisinin okuldan ayrılması veya öğrenciliğin sona ermesi nedenleriyle yönetim kurulu üyeliği sona eren velinin yerine yedek üyeler, aldıkları oy sırasına göre asıl üye olarak göreve çağırılır.",
  "Yönetmelik md. 13/8":
    "Yönetim kurulu üye sayısının, yedeklerle birlikte karar yeter sayısının altına düşmesi hâlinde, öncelikle başkan veya okul müdürü tarafından bir ay içinde genel kurul olağanüstü toplantıya çağrılır.",
  "Yönetmelik md. 14/5":
    "Denetleme kurulu, yaptığı denetimler sonucu, yönetim kurulunun 6 ncı maddede sayılan birliğin görev ve yetkilerine aykırı faaliyetlerini tespit etmesi hâlinde genel kurulu olağanüstü toplantıya çağırır.",
  "Yönetmelik md. 23/2":
    "Yönetim kurulunca, yönetim kurulu karar defterinin noterce tasdik edilmesi zorunlu olup diğer defter ve belgeler ise birliğin bağlı bulunduğu il/ilçe millî eğitim müdürlüğünce tasdik edilir.",
  "Yönetmelik md. 23/5":
    "Okul idaresi, okul-aile birliklerinin gelir ve gider kayıtları ile diğer mali işlemlerini Bakanlıkça kurulan merkezî bilgi sistemine (TEFBİS) kaydeder.",
};

/** Yalnız bazı rollere açık ekranlar: adresin kapısı (`App.tsx` rotaları, sekme yetenekleri). */
const KAPILI_ADRESLER: ReadonlyArray<readonly [adres: string, yetenek: YetenekAdi]> = [
  ["/kullanicilar", "kullanicilar"],
  ["/erisim-gunlugu", "erisim_gunlugu"],
  ["/kurulum", "kurulum_tamamlama"],
  ["/kisiler?tab=veli", "veli_listesi"],
  ["/kisiler?tab=havuz", "ayrilis_havuzu"],
  ["/ayarlar?tab=guncelleme", "guncelleme"],
];

/** Sayfaların adresleri (`App.tsx`); sekmeler ekranların sekme listelerinden. */
const SAYFA_ADRESLERI = [
  "/",
  "/birlik-donemi",
  "/birlik-donemi/gecis-kurulumu",
  "/birlik-donemi/defterler",
  "/genel-kurul",
  "/yk-toplantilari",
  "/gelen-giden-evrak",
  "/kisiler",
  "/organlar",
  "/temsilciler",
  "/kullanicilar",
  "/erisim-gunlugu",
  "/ayarlar",
  "/kilavuz",
  "/hakkinda",
  "/kurulum",
];

/** Türkçe harfte `\b` çalışmaz: sözcük sınırı harf sınıfıyla bakılır. */
function sozcuk(kalip: string): RegExp {
  return new RegExp(`(?<!\\p{L})${kalip}(?!\\p{L})`, "iu");
}

/** Sözlük §2 "İç kodlar yüzeye çıkmaz". Büyük/küçük harfe duyarlıdır. */
const IC_KODLAR: readonly RegExp[] = [
  /\b[KTDU]\d{1,2}\b/, // kullanıcı kararları, aile kodları, devralınan kusurlar
  /\bT[KB]\d+\b/, // teknik kararlar
  /\bR\d{1,2}\b/, // riskler ve denetim önerileri
  /\bF\d[a-z]?\b/, // fazlar ve adımlar
  /\bE\d{2}\b/, // evrak kodları
  /\b(?:M|A|B|KE|GA|UY|KM|SU|MA)-\d/, // açık kararlar ve denetim bulguları
  /OAB-\d{4}/, // kural paketinin kimliği
  /\bpk\b/,
  /\bid=/,
  /\b(?:SchoolConfig|Account)\b/, // model adları
  /\/api\b/, // uç yolları
  /\b[a-z]+_[a-z_]+\b/, // hata kodları, alan ve yetenek adları
  /\b[A-Z]+_[A-Z_]+\b/, // tür kodları
  /\.odbak/i, // yedek uzantısı (sözlük §1 "Yedek")
  /§/, // tasarım ve plan atıfları
];

/** Sözlük §1 "Kullanılmaz" sütunu, §3 yazım kuralları ve vaat yasağı. */
const YASAK_SOZLER: readonly RegExp[] = [
  // Program ve konum
  /otomasyon sistemi/i,
  /resmî sistem/i,
  /elektronik karar defteri/i,
  /dijital defter/i,
  /TEFBİS yerine/i,
  /karar belgesi/i,
  /TEFBİS'e (?:aktar|gönder)/i,
  /TEFBİS ile eşitle/i,
  /entegrasyon/i,
  // Birlik, organlar ve terimler
  sozcuk("dernek"),
  sozcuk("vakıf"),
  /Denetim Kurulu/i,
  /(?<!\p{L})(?:YK|DK|MY)(?!\p{L})/u,
  sozcuk("sayman"),
  sozcuk("muhasebeci"),
  /bütçe planı/i,
  /kural ihlali/i,
  sozcuk("override"),
  sozcuk("bypass"),
  /mali yıl/i,
  // Okul bilgileri, aktarım, personel
  /okul kartı/i,
  sozcuk("kısa ad(?:ı)?"),
  /(?<!\p{L})(?:e-okul|E-Okul|eOkul|eokul)(?!\p{L})/u,
  sozcuk("import"),
  /senkronizasyon/i,
  /eşitle/i,
  /üye türü/i,
  // Parola, roller, hesap
  /(?<!\p{L})şifre(?!\p{L})/iu,
  /uygulama parolası/i,
  /(?<!\p{L})PIN(?!\p{L})/u,
  /yönetici parolası/i,
  /sistem yöneticisi/i,
  sozcuk("admin"),
  /yetki matrisi/i,
  /denetleme_kurulu/,
  /kullanıcı yönetimi/i,
  /(?<!\p{L})(?:mühür|zincir)/iu,
  /iz boşluğu/i,
  /yönetici kipi/i,
  /görevli kipi/i,
  sozcuk("kip\\p{L}*"),
  /kullanıcı değiştir/i,
  /öğrenci modu/i,
  /admin modu/i,
  sozcuk("kiosk"),
  // Kurtarma anahtarı ve şifreleme
  /kurtarma kodu/i,
  /yedek parola/i,
  /ana anahtar/i,
  /anahtarı (?:sıfırla|değiştir)/i,
  /(?<!\p{L})(?:Fernet|AES|X25519|Argon2id|HMAC)(?!\p{L})/u,
  /veritabanı şifreli/i,
  // Denetim izi ve erişim günlüğü
  sozcuk("çapa"),
  sozcuk("tohum"),
  sozcuk("sarmal"),
  sozcuk("log"),
  sozcuk("audit"),
  /erişim logu/i,
  /hassas veri/i,
  // Yedek ve ekler
  /dış yedek/i,
  /harici yedek/i,
  /bulut yedeği/i,
  sozcuk("kapsayıcı"),
  /USB belleğe alındı/i,
  /db-onceki/i,
  /şifreli yede\p{L}* indir/iu,
  /yedek dosya\p{L}* yükle/iu,
  /dosya deposu/i,
  sozcuk("yetim"),
  // Sürüm, kurulum, eski program
  sozcuk("şema\\p{L}*"),
  sozcuk("migration"),
  sozcuk("göç\\p{L}*"),
  /sürüm uyuşmazlığı/i,
  /GitHub sürümü/i,
  /(?<!\p{L})Release(?!\p{L})/u,
  /kurucu/i,
  /yükleyici/i,
  /installer/i,
  sozcuk("setup"),
  /SHA-?\d/i,
  // Yazım (§3): düzeltme işareti
  /(?<!\p{L})(?:resmi|milli)(?!\p{L})/iu,
  // Olmayan özellik vaat edilmez
  /(?:ilerideki|ilerleyen|sonraki|gelecek) (?:bir )?sürüm/i,
  sozcuk("yakında"),
  // Kardeş programların işi
  /ödünç|nüsha|barkod|Ağ Kataloğu|kütüphane/i,
];

function bas(yol = "/kilavuz", yetki: Yetki = SIHIRBAZ_ACIK) {
  return render(
    <YetkiDegeri value={yetki}>
      <MemoryRouter initialEntries={[yol]}>
        <KilavuzPage />
      </MemoryRouter>
    </YetkiDegeri>,
  );
}

/**
 * Elemanın okunan metni. Mevzuat alıntıları kendi diliyledir, sözlüğe tabi değildir; ikonların
 * adı (`aria-hidden`, `power_settings_new` gibi) metin düğümü olsa da okunmaz.
 */
function alintisizMetin(oge: Element): string {
  const kopya = oge.cloneNode(true) as Element;
  kopya.querySelectorAll('blockquote, [aria-hidden="true"]').forEach((gizli) => gizli.remove());
  return kopya.textContent ?? "";
}

/** Sayfa başı ve her bölümün metni, verilen yetkiyle. */
function metinler(yetki: Yetki): Array<{ yer: string; metin: string }> {
  const { container, unmount } = bas("/kilavuz", yetki);
  const sonuc = [
    { yer: "sayfa başı", metin: alintisizMetin(container.querySelector("header") as Element) },
    ...KILAVUZ_BOLUMLERI.map(({ id }) => ({
      yer: id,
      metin: alintisizMetin(container.querySelector(`[id="${id}"]`) as Element),
    })),
  ];
  unmount();
  return sonuc;
}

/** Bütün dalları görmek için iki uç: her yetenek açık ve hiçbiri açık değil. */
function ikiUcMetinleri(): Array<{ yer: string; metin: string }> {
  return [...metinler(BUTUN_YETENEKLER), ...metinler(HICBIR_YETENEK)];
}

function bolumBaglantilari(yetki: Yetki): string[] {
  const { container, unmount } = bas("/kilavuz", yetki);
  const adresler = Array.from(container.querySelectorAll("section a[href]")).map(
    (a) => a.getAttribute("href") ?? "",
  );
  unmount();
  return adresler;
}

describe("KilavuzPage — kabuk ve bölümler", () => {
  it("başlık ve her bölüme çapalı bağlantı vardır", () => {
    bas();

    expect(screen.getByRole("heading", { level: 1, name: "Kullanım Kılavuzu" })).toBeVisible();
    const gezinme = screen.getByRole("navigation", { name: "Kılavuz bölümleri" });
    for (const bolum of KILAVUZ_BOLUMLERI) {
      expect(within(gezinme).getByRole("link", { name: bolum.baslik })).toHaveAttribute(
        "href",
        `#${bolum.id}`,
      );
      expect(screen.getByRole("region", { name: bolum.baslik })).toHaveAttribute("id", bolum.id);
    }
  });

  it("bölümler iş sırasıyla gelir, adı sabiti olan başlık ekranın sabitindedir", () => {
    expect(KILAVUZ_BOLUMLERI.map((b) => [b.id, b.baslik])).toEqual(BEKLENEN_BOLUMLER);

    const { container } = bas();
    expect(Array.from(container.querySelectorAll("section")).map((s) => s.id)).toEqual(
      BEKLENEN_BOLUMLER.map(([id]) => id),
    );
  });

  it("her bölüm dosyası sayfaya bağlıdır; bölüm sayısı dosya sayısıdır", () => {
    const dosyalar = Object.keys(BOLUM_KAYNAKLARI);

    expect(dosyalar).toHaveLength(KILAVUZ_BOLUMLERI.length);
    for (const dosya of dosyalar) {
      expect(SAYFA_KAYNAGI).toContain(`"${dosya.replace(/\.tsx$/, "")}"`);
    }
  });

  it("bölüm dosyaları çapa ve başlığı kendisi yazmaz, kabuğu kullanır", () => {
    for (const [dosya, kaynak] of Object.entries(BOLUM_KAYNAKLARI)) {
      expect(kaynak, dosya).toContain("<KilavuzBolumu {...bolum}>");
      expect(kaynak, dosya).not.toMatch(/TODO|FIXME/);
    }
  });

  it("çapalı adresle açılınca bölüme kaydırır", () => {
    const kaydir = vi.fn();
    const asil = Element.prototype.scrollIntoView;
    Element.prototype.scrollIntoView = kaydir;
    try {
      bas("/kilavuz#programin-konumu");
    } finally {
      Element.prototype.scrollIntoView = asil;
    }

    expect(kaydir).toHaveBeenCalledWith({ behavior: "smooth", block: "start" });
  });
});

describe("KilavuzPage — programın konumu", () => {
  it("karar defterinin ve TEFBİS'in yerine geçmez", () => {
    bas();

    const bolum = screen.getByRole("region", { name: "Programın Konumu" });
    expect(bolum).toHaveTextContent("karar defterinin ve TEFBİS'in yerine geçmez");
    expect(within(bolum).getByRole("link", { name: "Kurulum Sihirbazı" })).toHaveAttribute(
      "href",
      "/kurulum",
    );
    expect(bolum).not.toHaveTextContent(KILAVUZ_SIHIRBAZ_KAPALI_METNI);
  });

  it("sihirbazı açamayan rolde sihirbazın adı bağlantı değildir (kullanıcı kararı 04.11.2026)", () => {
    // Başkanın yetenekleri: kurulum_tamamlama yok.
    bas("/kilavuz", hazirYetki(["son_oturum_onay"]));

    const bolum = screen.getByRole("region", { name: "Programın Konumu" });
    expect(within(bolum).queryByRole("link")).toBeNull();
    expect(bolum).toHaveTextContent(KILAVUZ_SIHIRBAZ_KAPALI_METNI);
    expect(bolum).not.toHaveTextContent("Kurulum Sihirbazı'nı açın");
  });
});

describe("KilavuzPage — sözlük ve kalıntı denetimi", () => {
  it("iç kodlar geçmez", () => {
    for (const { yer, metin } of ikiUcMetinleri()) {
      for (const kalip of IC_KODLAR) expect(metin, yer).not.toMatch(kalip);
      for (const yetenek of YETENEK_ADLARI) expect(metin, yer).not.toContain(yetenek);
    }
  });

  it("sözlüğün kullanmadığı sözler ve olmayan özelliğin vaadi geçmez", () => {
    for (const { yer, metin } of ikiUcMetinleri()) {
      for (const kalip of YASAK_SOZLER) expect(metin, yer).not.toMatch(kalip);
    }
  });

  it("tırnak kıvrık, kesme işareti düzdür (sözlük §3)", () => {
    for (const { yer, metin } of ikiUcMetinleri()) {
      expect(metin, yer).not.toContain('"');
      expect(metin, yer).not.toContain("’");
    }
  });

  it("rol tablosu yazılmaz: yönlendirme cümlesi yeter", () => {
    const { container } = bas("/kilavuz", BUTUN_YETENEKLER);

    for (const baslik of Array.from(container.querySelectorAll("th"))) {
      expect(baslik.textContent ?? "").not.toMatch(sozcuk("rol(?:ler)?"));
    }
  });

  it("mevzuat alıntıları korpustan kopyalanan tabloyla birebirdir", () => {
    const { container } = bas("/kilavuz", BUTUN_YETENEKLER);

    for (const kutu of Array.from(container.querySelectorAll("figure"))) {
      const kaynak = kutu.querySelector("figcaption")?.textContent ?? "";
      const alinti = kutu.querySelector("blockquote")?.textContent ?? "";
      expect(MEVZUAT_ALINTILARI[kaynak], kaynak).toBe(alinti.replace(/\s+/g, " ").trim());
    }
  });
});

describe("KilavuzPage — ekran bağlantıları", () => {
  it.each(KAPILI_ADRESLER)("%s yalnız kendi yeteneğiyle bağlantı olur", (adres, yetenek) => {
    const yeteneksiz = hazirYetki(YETENEK_ADLARI.filter((ad) => ad !== yetenek));

    expect(bolumBaglantilari(yeteneksiz).filter((a) => a.startsWith(adres))).toEqual([]);
  });

  it("kurtarma anahtarı görevleri yalnız kartları görebilen hesaba anlatılır", () => {
    const yeteneksiz = hazirYetki(YETENEK_ADLARI.filter((ad) => ad !== "guvenlik"));
    const { container } = bas("/kilavuz", yeteneksiz);
    const metin = container.querySelector('[id="yedek-ve-geri-yukleme"]')?.textContent ?? "";

    expect(metin).not.toContain("Kurtarma anahtarını yenilemek için");
    expect(metin).not.toContain("Kurtarma anahtarı belgesini yeniden almak için");
    expect(metin).toContain("program yöneticisine başvurun");
  });

  it("bağlantılar var olan sayfaya, sekmeye ve bölüme gider", () => {
    const sekmeler: Record<string, readonly string[]> = {
      // Genel Bakış'ın sekmeleri (`pano/PanelPage` `TAB_ITEMS`, dışa açık değil; sözlük §1 "Yıllık İş
      // Takvimi (F2)").
      "/": ["ozet", "takvim"],
      "/ayarlar": AYAR_SEKMELERI.map((s) => s.key),
      "/kisiler": KISI_SEKMELERI.map((s) => s.key),
      "/organlar": ORGAN_SEKMELERI.map((s) => s.key),
    };
    const capalar = KILAVUZ_BOLUMLERI.map((b) => `#${b.id}`);

    for (const adres of bolumBaglantilari(BUTUN_YETENEKLER)) {
      const url = new URL(adres, "http://kilavuz.test");
      expect(SAYFA_ADRESLERI, adres).toContain(url.pathname);
      const sekme = url.searchParams.get("tab");
      if (sekme !== null) expect(sekmeler[url.pathname] ?? [], adres).toContain(sekme);
      if (url.hash) expect(capalar, adres).toContain(url.hash);
    }
  });

  it("kilit ekranından kılavuza bağlantı yoktur (kılavuz kilitliyken açılmaz)", () => {
    expect(KILIT_EKRANI_KAYNAGI).not.toContain("/kilavuz");
  });
});

describe("KilavuzPage — bölüm içerikleri", () => {
  /** Bölüm → ekranda sabiti olan ve bölümde adıyla geçmesi gereken adlar. */
  const EKRAN_ADLARI: Readonly<Record<string, readonly string[]>> = {
    "ilk-kurulum": [
      "Kurulum Sihirbazı",
      KURTARMA_BELGESI_ADI,
      ...SIHIRBAZ_ADIMLARI.map((a) => a.label),
      SIHIRBAZ_ADIM_ADI,
    ],
    "genel-bakis": [
      AY_BASLIGI,
      HAFTA_BASLIGI,
      TAMAMLANACAKLAR_BASLIGI,
      YK_GOREV_BOLUMU_BASLIGI,
      HESAP_ONERISI_BASLIGI,
      YARIM_TASLAK_BASLIGI,
      ...YOL_HARITASI_MADDELERI.map((m) => m.baslik),
      DENETIM_IZI_KARTI_BASLIGI,
      DEGISTIRILMIS_HESAP_KARTI_BASLIGI,
      GERI_YUKLEME_KARTI_BASLIGI,
      EKSIK_EKLER_KARTI_BASLIGI,
      // F2: sekmeler, genel kurul süreleri, takvim işaretleri ve yeni açılan okulun maddesi.
      SEKME_OZET,
      SEKME_TAKVIM,
      KURAL_SURUMU_BASLIGI,
      GK_OLAGAN_BASLIGI,
      GK_YENI_OKUL_BASLIGI,
      GK_ILAN_BASLIGI,
      GK_IKINCI_TOPLANTI_BASLIGI,
      MUDUR_YAZISI_BASLIGI,
      IBRA_BILDIRIMI_BASLIGI,
      DONEM_ONAYI_BASLIGI,
      ...Object.values(TEFBIS_BASLIKLARI),
      YAPILDI_PENCERESI_BASLIGI,
      VERI_SORUMLUSU_TAMAMLANACAK,
      E14_ADI,
      GENEL_KURUL_MADDESI.baslik,
      // F3a: yönetim kurulunun toplantı ve karar işleri, tasdiki eksik defterler.
      YK_AYLIK_TOPLANTI_BASLIGI,
      YK_TOPLANTISI_BASLIGI,
      YK_SONUC_BEKLIYOR_BASLIGI,
      DEFTERE_ISLENECEK_BASLIGI,
      YK_DEVAMSIZLIK_BASLIGI,
      YK_OLAGANUSTU_CAGRI_BASLIGI,
      DEFTER_ADI.KARAR_DEFTERI,
      DEFTER_ADI.GELEN_GIDEN_EVRAK_DEFTERI,
    ],
    "hesaplar-ve-oturum": [
      KILIT_EKRANI_BASLIGI,
      KURTARMA_ILE_AC_ETIKETI,
      "Kilitle",
      UYELIK_ASKISI_METNI,
    ],
    kullanicilar: [
      YENI_HESAP_BASLIGI,
      DUGME_SIFIRLA,
      DUGME_ASKIDAN_CIKAR,
      DUGME_KAPAT,
      ALAN_UYELIK,
      ORGANLARA_GIT,
      GOREV_BOLUMUNU_GIR,
    ],
    "okul-karti": [sekmeAdi(AYAR_SEKMELERI, "okul")],
    "ders-yili-kapali-gunler": [
      sekmeAdi(AYAR_SEKMELERI, "ders-yillari"),
      sekmeAdi(AYAR_SEKMELERI, "kapali-gunler"),
    ],
    kisiler: [sekmeAdi(KISI_SEKMELERI, "personel"), sekmeAdi(KISI_SEKMELERI, "havuz")],
    "veli-listesi": [VELI_LISTESI_SEKMESI],
    "birlik-kisileri": [
      BIRLIK_KISILERI_SEKMESI,
      DUGME_BIRLIK_KISISI_EKLE,
      DUGME_PERSONELDEN_EKLE,
      DUGME_VELI_LISTESINDEN_EKLE,
      DUGME_PASIF_YAP,
    ],
    "birlik-donemi": [
      BIRLIK_DONEMI_BASLIGI,
      DUGME_DONEMI_IPTAL,
      KURAL_SURUMU_AYARLAR_BASLIGI,
      KURAL_KOPYASI_BOZUK,
      ACILIS_HAZIRLIK,
      DONEM_YOK_YENI_OKUL_ACIKLAMASI,
      KURAL_GUNCELLEME_BASLIGI,
      DUGME_SURUMU_GUNCELLE,
      DEFTERLER_KARTI_BASLIGI,
      DUGME_DEFTERLERI_AC,
    ],
    "yk-toplantilari": [
      YK_TOPLANTILARI_BASLIGI,
      AYLAR_BASLIGI,
      DUGME_TOPLANTI_PLANLA,
      DUGME_KATILIM,
      DUGME_TOPLANTI_SONUCU,
      DUGME_TOPLANTI_IPTAL,
      DUGME_TASLAK_EKLE,
      DUGME_KARAR_SONUCU,
      DUGME_ISLENDI,
      DUGME_YER_DUZELT,
      DUGME_DUZELTME_KARARI,
      DUGME_SAKAT,
      DEVAMSIZLIK_BASLIGI,
      CAGRI_BASLIGI,
      TOPLANTI_BELGESI_ADI,
      CIZELGE_ADI,
    ],
    defterler: [
      DEFTERLER_BASLIGI,
      ...Object.values(BOLUM_BASLIGI),
      DUGME_KARAR_DEFTERI,
      DUGME_DEFTER,
      DUGME_DEFTER_DUZELT,
      DUGME_DOLDU,
      DUGME_ARSIV,
      DUGME_DEFTER_IPTAL,
      TASDIK_UYARISI_BASLIGI,
    ],
    "genel-kurul": [
      GENEL_KURUL_BASLIGI,
      LISTE_BASLIGI,
      ADIM_PLANLA,
      ADIM_CAGRI,
      ADIM_ILAN,
      ADIM_TOPLANTI,
      ADIM_TUTANAK,
      ADIM_SONRASI,
      DUGME_PLANLA,
      DUGME_CAGRI,
      DUGME_ILAN,
      DUGME_KATILIM_ISARETLERI,
      DUGME_DIVAN,
      DUGME_IBRA,
      DUGME_SECIM,
      DUGME_TUTANAK_TAMAMLA,
      DONEM_GECISI_BASLIGI,
      DUGME_DONEM_GECISI,
      DOSYA_EKLERI_BASLIGI,
      BELGELER_BASLIGI,
      DUGME_ADLI_PDF,
      DUGME_EVRAK_KAYDI,
      DUGME_IPTAL,
      E05_ADI,
      E06_ADI,
      E07_ADI,
      E08_ADI,
      E09_ADI,
      E10_ADI,
      E11_ADI,
      E12_ADI,
      E13_ADI,
      E64_ADI,
      GK_OLAGAN_BASLIGI,
      IBRA_BILDIRIMI_BASLIGI,
      DONEM_ONAYI_BASLIGI,
      DUGME_OLUSTUR,
      DUGME_PDF,
      DUGME_WORD,
      URETIM_UYARILARI_BASLIGI,
      ALAN_CAGRI_KARARI,
      DUGME_CAGRI_KARARI_BAGLA,
    ],
    "gelen-giden-evrak": [
      GELEN_GIDEN_BASLIGI,
      DOKUM_ADI,
      CAGRI_YAZISI_ADI,
      DEFTER_YOK,
      DUGME_DEFTER,
      DUGME_YENI_KAYIT,
      KAYIT_ACIKLAMASI,
      SIRADAKI_NO,
      DUGME_EVRAK_KAYDI,
    ],
    "gecis-kurulumu": [
      GECIS_BASLIGI,
      GEREKMIYOR_NOTU,
      GENEL_KURUL_MADDESI.baslik,
      ILK_DONEM_BASLIGI,
      KURUL_BASLIGI,
      SAYAC_BASLIGI,
      DEFTER_BASLIGI,
      TAMAMLA_BASLIGI,
      DUGME_TAMAMLA,
      DUGME_UYE_EKLE,
    ],
    organlar: [
      ORGANLAR_BASLIGI,
      ...ORGAN_SEKMELERI.map((s) => s.label),
      DUGME_GOREV_BOLUMU,
      DUGME_DK_GOREV_BOLUMU,
      DUGME_YEDEK_CAGIR,
      DUGME_DUSUR,
      DUGME_ENGEL,
      DUGME_KAYDI_IPTAL,
      TOPLANTI_GUNU_BASLIGI,
      E01_ADI,
      E02_ADI,
      DUGME_OLUSTUR,
      DUGME_PDF,
      DUGME_WORD,
      URETIM_UYARILARI_BASLIGI,
      // F2: Denetleme Kurulunun genel kurul işi.
      DK_CAGRI_BOLUM_BASLIGI,
      DK_RAPORU_EKI_BASLIGI,
      // F3a: toplantı ekranı, çağrı kararı ve çağrı yazısı.
      DUGME_YK_TOPLANTILARI,
      DUGME_CAGRI_KARARI_BAGLA,
      CAGRI_YAZISI_ADI,
      DUGME_EVRAK_KAYDI,
    ],
    temsilciler: [
      TEMSILCILER_BASLIGI,
      CIZELGE_BASLIGI,
      DUGME_TEMSILCI_EKLE,
      DUGME_KARAR_BAGLA,
      E03_ADI,
    ],
    "yedek-ve-geri-yukleme": [
      SIFRELI_YEDEK_KARTI_BASLIGI,
      SIFRELI_YEDEK_DUGMESI,
      YEDEK_RAPORU_ADI,
      DOSYA_KAYIP_BASLIGI,
      KURTARMA_BELGESI_ADI,
      "Kurtarma Anahtarını Yenile",
    ],
    "guvenlik-ve-kvkk": [
      ERISIM_GUNLUGU_BASLIGI,
      ...DURUST_SINIRLAR.map((s) => s.baslik),
      E04_ADI.toLocaleLowerCase("tr"),
      KISISEL_VERI_BASLIGI,
      TEYIT_BASLIGI,
    ],
    guncelleme: [sekmeAdi(AYAR_SEKMELERI, "guncelleme")],
  };

  /** Bölüm → metinde madde numarasıyla geçmesi gereken dayanaklar (tasarım ve plan istekleri). */
  const MADDE_ATIFLARI: Readonly<Record<string, readonly string[]>> = {
    "programin-konumu": ["13/5", "23/2", "23/5"],
    "ilk-kurulum": ["9/1"],
    "okul-karti": ["9/1", "9/2", "17/1", "23/3"],
    "genel-bakis": [
      "9/1",
      "9/2",
      "9/3",
      "11/1-ç",
      "12/3",
      "13/3",
      "13/6",
      "13/8",
      "14/1",
      "23/2",
      "23/5",
    ],
    "yk-toplantilari": ["7/2", "13/3", "13/5", "13/6", "13/8"],
    defterler: ["13/5", "23/2"],
    "veli-listesi": ["9/3", "10/1-a"],
    "birlik-kisileri": ["12/1", "14/1"],
    "birlik-donemi": ["9/1", "12/2", "14/2"],
    "gecis-kurulumu": ["12/4", "14/3", "23/2"],
    "genel-kurul": [
      "9/1",
      "9/2",
      "9/3",
      "9/4",
      "9/5",
      "9/6",
      "10/1-a",
      "10/1-b",
      "10/1-c",
      "10/1-ç",
      "10/1-d",
      "11/1-a",
      "11/1-c",
      "11/1-ç",
      "12/3",
      "13/8",
      "14/1",
      "14/5",
      "23/1-a",
      "23/5",
      "25/2",
      "27/1",
    ],
    organlar: [
      "7/2",
      "12/1",
      "12/3",
      "12/4",
      "12/5",
      "13/3",
      "13/5",
      "13/6",
      "13/8",
      "14/1",
      "14/4",
      "14/5",
      "14/6",
      "14/7",
      "18/1",
    ],
    "gelen-giden-evrak": ["13/4", "23/1-c", "23/2"],
    "guvenlik-ve-kvkk": ["10/1", "12/1", "12/5"],
  };

  function bolumMetni(id: string): string {
    const { container } = bas("/kilavuz", BUTUN_YETENEKLER);
    return container.querySelector(`[id="${id}"]`)?.textContent ?? "";
  }

  it("yer tutucu kalmamıştır", () => {
    for (const [dosya, kaynak] of Object.entries(BOLUM_KAYNAKLARI)) {
      expect(kaynak, dosya).not.toContain("Bu bölüm yazılacak.");
    }
  });

  it.each(Object.entries(EKRAN_ADLARI))("%s: ekran adları sabitlerle birebirdir", (id, adlar) => {
    const metin = bolumMetni(id);
    for (const ad of adlar) expect(metin, ad).toContain(ad);
  });

  it.each(Object.entries(MADDE_ATIFLARI))("%s: dayanak maddeleri yazılıdır", (id, maddeler) => {
    const metin = bolumMetni(id);
    for (const madde of maddeler) expect(metin, madde).toContain(madde);
  });

  it("F1 kod kapısının kılavuz bölümleri yazılıdır: kurulum, okul bilgileri, kullanıcılar, organlar", () => {
    // Plan §2.4 "Kılavuzda F1 bölümleri"; tasarım §14 F1c satırı.
    for (const id of ["programi-kurmak", "ilk-kurulum", "okul-karti", "kullanicilar", "organlar"]) {
      expect(
        KILAVUZ_BOLUMLERI.map((b) => b.id),
        id,
      ).toContain(id);
      expect(bolumMetni(id).length, id).toBeGreaterThan(400);
    }
    expect(bolumMetni("programi-kurmak")).toMatch(/kurulum dosyası/);
    expect(bolumMetni("programi-kurmak")).toContain(".deb");
  });

  it("evrakın konumu: karar taslağı karar defterine el ile yazılır (CLAUDE.md §1)", () => {
    expect(bolumMetni("programin-konumu")).toContain("karar defterine el ile yazılır ve imzalanır");
    expect(bolumMetni("organlar")).toContain(TASLAK_ACIKLAMASI);
    expect(bolumMetni("temsilciler")).toContain(TASLAK_ACIKLAMASI);
    for (const id of ["organlar", "gecis-kurulumu"]) {
      expect(bolumMetni(id), id).toContain("karar defterinin yerine geçmez");
    }
  });

  it("F2 bölümlerinin konumu: karar defteri, TEFBİS ve gelen-giden evrak defteri (CLAUDE.md §1)", () => {
    expect(bolumMetni("genel-kurul")).toContain("karar defterinin ve TEFBİS'in yerine geçmez");
    expect(bolumMetni("gelen-giden-evrak")).toContain("gelen-giden evrak defterinin yerine geçmez");
    expect(bolumMetni("genel-bakis")).toContain("Program TEFBİS'in yerine geçmez.");
  });

  it("okul müdürü yönetim kurulu üyesi gösterilmez; genel kurulu divan yönetir", () => {
    const metin = bolumMetni("genel-kurul");
    expect(metin).toContain("Okul müdürü yönetim kurulu üyesi değildir");
    expect(metin).not.toMatch(/müdür(?:ü)? (?:yönetim kurulu üyesidir|kurula başkanlık eder)/);
  });

  it("F2 kod kapısının kılavuz bölümleri yazılıdır: genel kurul ve gelen-giden evrak", () => {
    for (const id of ["genel-kurul", "gelen-giden-evrak"]) {
      expect(bolumMetni(id).length, id).toBeGreaterThan(1200);
    }
  });

  it("F2 bölümlerinin yazma adımları yalnız o yeteneği olan hesaba anlatılır", () => {
    const yazmayan: YetenekAdi[] = [
      "genel_kurul_yazma",
      "kisisel_veri_ciktisi",
      "donem_gecisi_onayi",
      "genel_kurul_iptal",
      "evrak_kaydi",
      "kural_surumu_guncelleme",
      "dk_genel_kurul_yazma",
      "takvim_isareti",
    ];
    const { container } = bas(
      "/kilavuz",
      hazirYetki(YETENEK_ADLARI.filter((ad) => !yazmayan.includes(ad))),
    );
    const metin = (id: string) => container.querySelector(`[id="${id}"]`)?.textContent ?? "";
    const genelKurul = metin("genel-kurul");
    for (const ad of [
      DUGME_PLANLA,
      DUGME_TUTANAK_TAMAMLA,
      DUGME_KATILIM_ISARETLERI,
      DUGME_ADLI_PDF,
      DUGME_DONEM_GECISI,
      DUGME_IPTAL,
    ]) {
      expect(genelKurul, ad).not.toContain(ad);
    }
    expect(genelKurul).toMatch(/program yöneticisine başvurun/);
    expect(metin("veli-listesi")).not.toContain(DUGME_ADLI_PDF);
    expect(metin("gelen-giden-evrak")).not.toContain(DUGME_YENI_KAYIT);
    expect(metin("gelen-giden-evrak")).toMatch(/program yöneticisine başvurun/);
    expect(metin("birlik-donemi")).not.toContain(DUGME_SURUMU_GUNCELLE);
    expect(metin("organlar")).not.toContain(DK_CAGRI_BOLUM_BASLIGI);
    expect(metin("genel-bakis")).not.toContain(YAPILDI_PENCERESI_BASLIGI);
  });

  describe("F3a: yönetim kurulu toplantıları, kararlar ve defterler", () => {
    function yetkisizMetin(id: string, kapali: readonly YetenekAdi[]): string {
      const { container, unmount } = bas(
        "/kilavuz",
        hazirYetki(YETENEK_ADLARI.filter((ad) => !kapali.includes(ad))),
      );
      const metin = container.querySelector(`[id="${id}"]`)?.textContent ?? "";
      unmount();
      return metin;
    }

    it("konum her hesapta yazılıdır: program defterlerin yerine geçmez, karar el ile yazılır", () => {
      for (const yetki of [BUTUN_YETENEKLER, HICBIR_YETENEK]) {
        const bolumler = new Map(metinler(yetki).map(({ yer, metin }) => [yer, metin]));
        const toplantilar = bolumler.get("yk-toplantilari") ?? "";
        expect(toplantilar).toContain("karar defterinin yerine geçmez");
        expect(toplantilar).toContain("karar deftere el ile yazılıp imzalanır");
        expect(bolumler.get("defterler")).toContain(
          "karar defterinin ve gelen-giden evrak defterinin yerine geçmez",
        );
        for (const id of ["yk-toplantilari", "defterler"]) {
          expect((bolumler.get(id) ?? "").length, id).toBeGreaterThan(1000);
        }
      }
    });

    it("md. 7/2 toplantı, md. 13/8 karar yeter sayısına bağlanır; süre yalnız 13/8'dedir", () => {
      const { container } = bas("/kilavuz", HICBIR_YETENEK);
      const maddeler = Array.from(
        container.querySelectorAll('[id="yk-toplantilari"] li'),
        (li) => li.textContent ?? "",
      );
      const yedi = maddeler.find((m) => m.startsWith("Md. 7/2")) ?? "";
      const onuc = maddeler.find((m) => m.startsWith("Md. 13/8")) ?? "";
      expect(yedi).toContain("toplantı yeter sayısının altına");
      expect(yedi).not.toContain("bir ay içinde");
      expect(onuc).toContain("karar yeter sayısının altına");
      expect(onuc).toContain("bir ay içinde");
    });

    it("karışan iki sıra no boş bir numara üzerinden düzeltilir", () => {
      const { container } = bas("/kilavuz", BUTUN_YETENEKLER);
      const liste = Array.from(container.querySelectorAll('[id="yk-toplantilari"] ol')).find((ol) =>
        ol.textContent?.includes("boş bir numaraya"),
      );
      const adimlar = Array.from(liste?.querySelectorAll("li") ?? [], (li) => li.textContent);
      expect(adimlar).toHaveLength(3);
      expect(adimlar[0]).toContain("Birinci kararı");
      expect(adimlar[1]).toContain("İkinci karara");
    });

    it("toplantı ve karar adımları yalnız yazabilen hesaba anlatılır", () => {
      const metin = yetkisizMetin("yk-toplantilari", ["yk_toplanti_yazma"]);
      for (const ad of [
        DUGME_TOPLANTI_PLANLA,
        DUGME_KATILIM,
        DUGME_TASLAK_EKLE,
        DUGME_KARAR_SONUCU,
        DUGME_DUZELTME_KARARI,
      ]) {
        expect(metin, ad).not.toContain(ad);
      }
      expect(metin).toContain("program yöneticisine başvurun");
    });

    it("defterdeki yerin adımları yalnız sekreterin yeteneğiyle anlatılır", () => {
      const metin = yetkisizMetin("yk-toplantilari", ["karar_defteri_yazma"]);
      for (const ad of [DUGME_YER_DUZELT, DUGME_SAKAT, "boş bir numaraya"]) {
        expect(metin, ad).not.toContain(ad);
      }
      expect(metin).toContain(DUGME_TOPLANTI_PLANLA);
    });

    it("defterlerin düğmeleri yazılabilen deftere göre anlatılır", () => {
      const evrakci = yetkisizMetin("defterler", ["karar_defteri_yazma"]);
      expect(evrakci).not.toContain(DUGME_KARAR_DEFTERI);
      expect(evrakci).toContain(DUGME_DEFTER);
      expect(evrakci).toContain(DUGME_DOLDU);

      const okuyan = yetkisizMetin("defterler", ["karar_defteri_yazma", "evrak_kaydi"]);
      for (const ad of [DUGME_KARAR_DEFTERI, DUGME_DEFTER, DUGME_DOLDU, DUGME_DEFTER_IPTAL]) {
        expect(okuyan, ad).not.toContain(ad);
      }
      expect(okuyan).toContain("program yöneticisine başvurun");
    });

    it("karar bağının düğmeleri yalnız sekreterin yeteneğiyle anlatılır", () => {
      for (const id of ["organlar", "genel-kurul"]) {
        expect(yetkisizMetin(id, ["karar_bagi_yazma"]), id).not.toContain(DUGME_CAGRI_KARARI_BAGLA);
      }
      expect(yetkisizMetin("temsilciler", ["karar_bagi_yazma"])).not.toContain(DUGME_KARAR_BAGLA);
    });

    it("kararsız temsilci gerekçe istemez, kararsız yedek çağrısı ister", () => {
      expect(bolumMetni("temsilciler")).toContain("gerekçe yazılmadan kaydedilir");
      expect(bolumMetni("organlar")).toContain("Karar bağlanmadan yapılan çağrı gerekçe ister");
    });

    it("programda olmayan karar işlemleri anlatılmaz", () => {
      const metin = bolumMetni("yk-toplantilari");
      expect(metin).not.toMatch(/kabul edil(?:en|miş) karar(?:ı)? iptal/i);
      expect(metin).not.toMatch(/reddedilen karar[^.]*deftere/i);
    });
  });

  it("sihirbazın adımları ekrandaki sırayla sayılır; birlik dönemi adımı atlanabilir", () => {
    const { container } = bas("/kilavuz", BUTUN_YETENEKLER);
    const liste = container.querySelector('[id="ilk-kurulum"] ol');
    const maddeler = Array.from(liste?.querySelectorAll("li") ?? []).map((li) => li.textContent);
    expect(maddeler).toHaveLength(SIHIRBAZ_ADIMLARI.length);
    SIHIRBAZ_ADIMLARI.forEach((adim, i) => expect(maddeler[i]).toContain(adim.label));
    expect(maddeler.at(-1)).toContain("atlanabilir");
  });

  it("F1c bölümlerinin yazma adımları yalnız o yeteneği olan hesaba anlatılır", () => {
    const yazmayan = ["birlik_donemi_yazma", "birlik_kisi_yazma", "temsilci_yazma"];
    const { container } = bas(
      "/kilavuz",
      hazirYetki(YETENEK_ADLARI.filter((ad) => !yazmayan.includes(ad))),
    );
    const metin = (id: string) => container.querySelector(`[id="${id}"]`)?.textContent ?? "";
    expect(metin("birlik-donemi")).not.toContain(DUGME_DONEMI_IPTAL);
    expect(metin("birlik-kisileri")).not.toContain(DUGME_BIRLIK_KISISI_EKLE);
    expect(metin("temsilciler")).not.toContain(DUGME_TEMSILCI_EKLE);
    expect(metin("gecis-kurulumu")).not.toContain(DUGME_UYE_EKLE);
    for (const id of ["birlik-donemi", "birlik-kisileri", "temsilciler", "gecis-kurulumu"]) {
      expect(metin(id), id).toMatch(/program yöneticisine (?:başvurun|bildirin)/);
    }
  });

  it("görev alma engelinin dayanağı yalnız onu okuyabilen hesaba anlatılır", () => {
    const engelsiz = hazirYetki(YETENEK_ADLARI.filter((ad) => ad !== "gorev_alma_engeli"));
    const { container, unmount } = bas("/kilavuz", engelsiz);
    expect(container.querySelector('[id="organlar"]')?.textContent).toContain(
      "yalnız engelin var olduğu görünür",
    );
    unmount();
    expect(bolumMetni("organlar")).toContain(DUGME_DAYANAK);
  });

  it("öğretmen üyenin yedek çağrısı görevlendirmenin süresine bağlanır, geçen zamana değil (md. 14/6)", () => {
    const metin = bolumMetni("genel-bakis");
    expect(metin).toContain("dört aydan fazla süreli görevlendirildi (md. 13/6, 14/6)");
    expect(metin).not.toContain("dört ayı aştı");
  });

  it("parolayı unutunca ne olacağı kilit ekranından önce öğretilir", () => {
    expect(bolumMetni("hesaplar-ve-oturum")).toContain("Parolamı unuttum");
  });
});

describe("KilavuzKabugu", () => {
  it("kabuk bileşenleri içeriklerini çizer", () => {
    render(
      <MemoryRouter>
        <KilavuzBolumu id="deneme" baslik="Deneme Bölümü" ikon="info">
          <AltBaslik>Alt başlık</AltBaslik>
          <Ipucu>İpucu metni</Ipucu>
          <Mevzuat kaynak="Yönetmelik md. 1">Alıntı metni</Mevzuat>
          <Ekran to="/ayarlar">Ayarlar</Ekran>
          <Tus>Ctrl</Tus>
          <Kod>oab-defteri --autotest</Kod>
        </KilavuzBolumu>
      </MemoryRouter>,
    );

    const bolum = screen.getByRole("region", { name: "Deneme Bölümü" });
    expect(within(bolum).getByRole("heading", { level: 3, name: "Alt başlık" })).toBeVisible();
    expect(within(bolum).getByText("İpucu metni")).toBeVisible();
    expect(within(bolum).getByText("Yönetmelik md. 1")).toBeVisible();
    expect(within(bolum).getByRole("link", { name: "Ayarlar" })).toHaveAttribute(
      "href",
      "/ayarlar",
    );
    expect(within(bolum).getByText("Ctrl").tagName).toBe("KBD");
    expect(within(bolum).getByText("oab-defteri --autotest").tagName).toBe("CODE");
  });

  it("KapiliEkran: yetenek açıksa bağlantı, değilse düz addır", () => {
    const { rerender } = render(
      <YetkiDegeri value={hazirYetki(["kullanicilar"])}>
        <MemoryRouter>
          <KapiliEkran to="/kullanicilar" yetenek="kullanicilar">
            Kullanıcılar
          </KapiliEkran>
        </MemoryRouter>
      </YetkiDegeri>,
    );
    expect(screen.getByRole("link", { name: "Kullanıcılar" })).toHaveAttribute(
      "href",
      "/kullanicilar",
    );

    rerender(
      <YetkiDegeri value={hazirYetki([])}>
        <MemoryRouter>
          <KapiliEkran to="/kullanicilar" yetenek="kullanicilar">
            Kullanıcılar
          </KapiliEkran>
        </MemoryRouter>
      </YetkiDegeri>,
    );
    expect(screen.queryByRole("link")).toBeNull();
    expect(screen.getByText("Kullanıcılar")).toBeVisible();
  });
});
