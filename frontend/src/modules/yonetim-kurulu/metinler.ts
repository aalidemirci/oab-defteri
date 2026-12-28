// Yönetim Kurulu Toplantıları ekranının metinleri — tek kaynak (sözlük §1, §4.1; plan F3 §6.1). Terimler
// Yönetmeliğinkidir; organ adları açık yazılır. Program karar defterinin yerine geçmez: karar deftere el
// ile yazılır (md. 13/5). Uyarıların ve retlerin metni SUNUCUNUNDUR; yeter sayı ve süre değerleri burada
// yazılmaz. Karar durumlarının ve muhalefet şerhinin adı evraktakiyle aynıdır.

import { KARAR_TURU_TR as ORGAN_KARAR_TURU_TR } from "../organlar/metinler";
import type {
  AyToplantiDurumu,
  Karar,
  KararDurumu,
  KararTuru,
  ToplantiDurumu,
  ToplantiTuru,
} from "./api";

export const SAYFA_BASLIGI = "Yönetim Kurulu Toplantıları";
export const SAYFA_ACIKLAMASI =
  "Yönetim kurulunun toplantıları, üyelerin katılımı ve kararlar. Program karar defterinin yerine " +
  "geçmez: karar deftere el ile yazılıp imzalanır (md. 13/5), burada karar taslağı hazırlanır ve " +
  "kararın defterdeki yeri kaydedilir.";
export const DONEM_YOK_TOPLANTI_ACIKLAMASI =
  "Toplantılar birlik dönemine yazılır. Birlik dönemini Birlik Dönemi ekranından açın.";
export const OKUNUYOR = "Okunuyor…";
export const OKUNAMADI = "okunamadı";
export const BOS_DEGER = "—";
export const SECIN = "Seçin";
export const DUGME_KAYDET = "Kaydet";

/** Liste. */
export const LISTE_BASLIGI = "Toplantılar";
export const TOPLANTILAR_OKUNAMADI = "Yönetim kurulu toplantıları okunamadı.";
export const TOPLANTI_YOK = "Toplantı kaydı yok";
export const TOPLANTI_YOK_ACIKLAMASI =
  "Yönetim kurulu eğitim ve öğretim yılı içinde ayda bir toplanır (md. 13/3). Toplantıyı planlayarak " +
  "başlayın.";
export const TOPLANTI_BULUNAMADI = "Açılmak istenen toplantı kaydı bulunamadı.";
export const DUGME_PLANLA = "Toplantı planla";
export const DUGME_LISTEYE_DON = "Toplantılara dön";
export const SUTUN_NO = "Toplantı no";
export const SUTUN_GUN = "Gün ve saat";
export const SUTUN_TUR = "Tür";
export const SUTUN_DURUM = "Durum";
export const SUTUN_KARAR = "Karar sayısı";
export const GOREV_BOLUMU_NOTU =
  "Görev bölümü toplantısı burada planlanmaz; Organlar ekranında görev bölümü kaydedilince listeye girer.";

export const TUR_TR: Record<ToplantiTuru, string> = {
  AYLIK: "Aylık",
  OLAGANUSTU: "Olağanüstü",
  GOREV_BOLUMU: "Görev bölümü",
};
export const DURUM_TR: Record<ToplantiDurumu, string> = {
  PLANLANDI: "Planlandı",
  YAPILDI: "Yapıldı",
  YETER_SAYI_YOK: "Yeter sayı sağlanamadı",
  IPTAL: "İptal edildi",
};

/** Ders ayları. */
export const AYLAR_BASLIGI = "Ders Aylarının Toplantı Durumu";
export const AY_DURUMU_TR: Record<AyToplantiDurumu, string> = {
  TOPLANDI: "Toplantı yapıldı",
  YETER_SAYI_YOK: "Yeter sayı sağlanamadı",
  TOPLANTI_YOK: "Toplantı kaydı yok",
  BEKLENIYOR: "Bekleniyor",
};
const AY_ADLARI = [
  "Ocak",
  "Şubat",
  "Mart",
  "Nisan",
  "Mayıs",
  "Haziran",
  "Temmuz",
  "Ağustos",
  "Eylül",
  "Ekim",
  "Kasım",
  "Aralık",
];
/** "2026-11-01" → "Kasım 2026" */
export function ayAdi(ay: string): string {
  return `${AY_ADLARI[Number(ay.slice(5, 7)) - 1] ?? ""} ${ay.slice(0, 4)}`;
}

/** Olağanüstü genel kurul çağrısı (md. 13/8). */
export const CAGRI_BASLIGI = "Olağanüstü genel kurul çağrısı";
export function cagriMetni(tetik: string, sonGun: string): string {
  return (
    `Yönetim kurulunun üye sayısı yedeklerle birlikte ${tetik} günü karar yeter sayısının altına ` +
    `düştü. Öncelikle yönetim kurulu başkanı ya da okul müdürü genel kurulu olağanüstü toplantıya çağırır; son gün ${sonGun}.`
  );
}
export const CAGRILDI_NOTU = "Olağanüstü genel kurul çağrıldı.";
export const GENEL_KURUL_AC = "Genel Kurul'u aç";

/** Kural sürümü (dönemin sürümü toplantı takibinin kurallarını taşımıyor). */
export const KURAL_SURUMU_GUNCELLENMELI =
  "Açık birlik döneminin kural sürümü aylık toplantı ve olağanüstü genel kurul çağrısı takibinin " +
  "kurallarını taşımıyor; ikisi birlik döneminin kural sürümü güncellenince hesaplanır.";
export const KURAL_SURUMU_BASVURUN = "Güncelleme için program yöneticisine başvurun.";
export const KURAL_SURUMU_AC = "Birlik Dönemi → Kural Sürümü Güncellemesi'ni aç";

/** Devamsızlık önerisi. */
export const DEVAMSIZLIK_BASLIGI = "Devamsızlıkla Düşme Önerisi";
export const DEVAMSIZLIK_ACIKLAMASI =
  "Program önerir, üyelik kendiliğinden düşmez; düşme onayla kaydedilir.";
export const DUGME_DUSMEYI_GOZDEN_GECIR = "Düşmeyi gözden geçir";
export function dusmeEtiketi(ad: string): string {
  return `${ad}: ${DUGME_DUSMEYI_GOZDEN_GECIR}`;
}

/** Planla. */
export const PLANLA_BASLIGI = "Toplantı planla";
export const PLANLA_ACIKLAMASI =
  "Gündem, önerilen başlangıç maddeleriyle dolu gelir; her satıra bir madde yazarak düzenleyin. " +
  "Kayıttan sonra gün, yer ve gündem değiştirilmez; yanlışsa toplantı iptal edilip yeniden planlanır.";
export const ALAN_TOPLANTI_TURU = "Toplantının türü";
export const ALAN_ZAMAN = "Toplantının günü ve saati";
export const ALAN_YER = "Yer";
export const ALAN_GUNDEM = "Gündem";
export const ZAMAN_GEREKLI = "Toplantının günü ve saatini girin.";
export const DUGME_PLANLA_KAYDET = "Planla";
export const PLANLANDI = "Toplantı planlandı.";
export const PLANLANAMADI = "Toplantı planlanamadı.";

/** Toplantının ayrıntısı. */
export const BILGILER_BASLIGI = "Toplantının Bilgileri";
export const ALAN_DURUM = "Durum";
export const ALAN_PLANLANAN = "Planlanan gün ve saat";
export const ALAN_YAPILDIGI = "Yapıldığı gün ve saat";
export const ALAN_YAPILAMADIGI = "Toplanılamayan gün ve saat";
export const ALAN_IPTAL_NEDENI = "İptal gerekçesi";
export const GUNDEM_BASLIGI = "Gündem";
export const GUNDEM_YOK = "Gündem girilmedi.";
export const YETER_SAYI_YOK_NOTU =
  "Toplantı yeter sayısı sağlanamadı; bu toplantıda karar alınamaz (md. 13/3).";
export const IPTAL_NOTU = "Bu toplantı iptal edildi; kayıtları salt okunurdur.";

/** Katılım. */
export const KATILIM_BASLIGI = "Katılım";
export const KATILIM_GIRILMEDI = "Katılım girilmedi.";
export const DUGME_KATILIM = "Katılımı gir";
export const DUGME_KATILIM_DUZELT = "Katılımı düzelt";
export const KATILIM_PENCERESI_BASLIGI = "Toplantının katılımı";
export const KATILIM_ACIKLAMASI =
  "Toplantı günü görevdeki her asıl üye için katıldı, özürlü ya da özürsüz seçin; özrün nedeni " +
  "tutulmaz. Üst üste özürsüz devamsızlık üyeliği sona erdirir (md. 13/6).";
export const ALAN_YAPILDIGI_GUN = "Toplantının günü";
export const YAPILDIGI_GUN_YARDIMI =
  "Toplantı planlanandan başka gün yapıldıysa o günü yazın; üyeler o günün kadrosundan gelir.";
export const GUN_GEREKLI = "Toplantının gününü girin.";
export const KATILDI = "Katıldı";
export const OZURLU = "Özürlü";
export const OZURSUZ = "Özürsüz";
export const KATILIM_EKSIK = "Her üye için katılımı seçin.";
export const KATILIM_O_GUN_DEGISTI =
  "Üyeliği o gün başladı ya da sona erdi; toplantıda kurul üyesi değildiyse boş bırakın.";
export const KADRO_BOS = "Bu gün görevde olan asıl üye kaydı yok; toplantının gününü denetleyin.";
export const KADRO_OKUNAMADI = "Yönetim kurulunun üyeleri okunamadı.";
export const KATILIM_KAYDEDILDI = "Katılım kaydedildi.";
export const KATILIM_KAYDEDILEMEDI = "Katılım kaydedilemedi.";

/** Toplantının sonucu. */
export const DUGME_SONUC = "Sonucu kaydet";
export const SONUC_PENCERESI_BASLIGI = "Toplantının sonucu";
export const SONUC_ACIKLAMASI =
  "Önce katılımı girin; toplantı ve karar yeter sayısını program katılımdan ve oylardan denetler. " +
  "Yeter sayı sağlanamadıysa toplantının karar taslakları iptal olur.";
export const SONUC_ZAMANI_YARDIMI =
  "Toplantının yapıldığı gün ve saat; planlanandan farklıysa değiştirin. Kayıttan sonra düzeltilmez.";
export const ALAN_SONUC = "Sonuç";
export const SONUC_SECIN = "Sonucu seçin.";
export const SONUC_KAYDEDILDI = "Toplantının sonucu kaydedildi.";
export const SONUC_KAYDEDILEMEDI = "Toplantının sonucu kaydedilemedi.";

/** Toplantının iptali. */
export const DUGME_TOPLANTI_IPTAL = "Toplantıyı iptal et";
export const TOPLANTI_IPTAL_BASLIGI = "Toplantı iptal edilsin mi?";
export const TOPLANTI_IPTAL_METNI =
  "Kayıt silinmez, iptal gerekçesiyle kalır; toplantının karar taslakları da iptal olur.";
export const TOPLANTI_IPTAL_EDILDI = "Toplantı iptal edildi.";
export const TOPLANTI_IPTAL_EDILEMEDI = "Toplantı iptal edilemedi.";

/** Kararlar. */
export const KARARLAR_BASLIGI = "Kararlar";
export const KARARLAR_ACIKLAMASI =
  "Buradaki metin karar taslağıdır; karar, karar defterine el ile yazılıp imzalanır (md. 13/5).";
export const KARAR_YOK = "Karar kaydı yok.";
export const DUGME_TASLAK_EKLE = "Karar taslağı ekle";
export const DUGME_SAKAT = "Defterde sakat karar gir";
export const KARAR_TURU_TR: Record<KararTuru, string> = ORGAN_KARAR_TURU_TR as Record<
  KararTuru,
  string
>;
export const KARAR_DURUMU_TR: Record<KararDurumu, string> = {
  TASLAK: "Taslak",
  KABUL_EDILDI: "Kabul edildi",
  REDDEDILDI: "Reddedildi",
  DEFTERE_ISLENDI: "Deftere işlendi",
  IPTAL: "İptal edildi",
  DEFTERDE_SAKAT: "Defterde sakat karar",
};
export const METIN_GIRILMEDI = "Metin girilmedi.";
export const METIN_OKUNAMADI = "Karar metni okunamadı.";
export const TASLAK_NOTU = "Kararın sonucu, toplantı yapıldı olarak kaydedilince girilir.";
export const ISLENECEK_NOTU =
  "Karar, karar defterine el ile yazılıp imzalandıktan sonra deftere işlendi olarak işaretlenir; " +
  "işareti sekreter koyar.";
export const SAKAT_NOTU =
  "Defterde yazılı bu kararda yeter sayı bulunmadı (md. 13/3); karar geçerli sayılmaz, programda hiçbir " +
  "işleme bağlanmaz.";
export const ALAN_MUHALEFET = "Muhalefet şerhi";
export function oylarMetni(kabul: number, ret: number): string {
  return `Kabul: ${kabul}, ret: ${ret}`;
}
export function defterdekiYerMetni(no: number, sayfa: number): string {
  return `Karar defteri sıra no ${no}, sayfa ${sayfa}`;
}
export function islendigiMetni(gun: string): string {
  return `İşaret günü ${gun}`;
}
export function duzelttigiMetni(no: number | null | undefined): string {
  return no == null
    ? "Karar defterindeki önceki bir kararı düzeltir."
    : `Düzelttiği karar: karar defteri sıra no ${no}.`;
}
/** Kararın kart başlığı ve düğme etiketlerinin öneki: "Karar 2 · Harcama kararı". */
export function kararBasligi(sira: number, karar: Pick<Karar, "kind">): string {
  return `Karar ${sira} · ${KARAR_TURU_TR[karar.kind]}`;
}

/** Kararın düğmeleri. */
export const DUGME_KARAR_SONUCU = "Oyları ve sonucu gir";
export const DUGME_METIN_DUZELT = "Metni düzelt";
export const DUGME_KARAR_DUZELT = "Metni ve oyları düzelt";
export const DUGME_TASLAK_IPTAL = "Taslağı iptal et";
export const DUGME_ISLENDI = "Deftere işlendi";
export const DUGME_YER_DUZELT = "Defter bilgisini düzelt";
export const DUGME_FOTOGRAF_EKLE = "Sayfa fotoğrafı ekle";
export const DUGME_FOTOGRAF_DEGISTIR = "Sayfa fotoğrafını değiştir";
export const DUGME_FOTOGRAF_KAYDET = "Sayfa fotoğrafını kaydet";
export const DUGME_DUZELTME_KARARI = "Düzeltme kararı ekle";

/** Karar taslağı ve metin penceresi. */
export const TASLAK_PENCERESI_BASLIGI = "Karar taslağı";
export const DUZELTME_PENCERESI_BASLIGI = "Düzeltme kararının taslağı";
export const KARAR_DUZELT_BASLIGI = "Kararı düzelt";
export const TASLAK_PENCERESI_ACIKLAMASI =
  "Karar defterine geçirilecek metni yazın. Metin boş bırakılabilir; deftere işlenmeden önce tamamlanır.";
export const DUZELTME_PENCERESI_ACIKLAMASI =
  "Defterde yazılı karar değiştirilmez; yönetim kurulunun yeni bir kararıyla düzeltilir. Kararın " +
  "alınacağı toplantıyı seçin.";
export const ALAN_KARAR_TURU = "Kararın türü";
export const ALAN_KARAR_METNI = "Karar metni";
export const ALAN_DUZELTME_TOPLANTISI = "Düzeltme kararının alınacağı toplantı";
export const DUZELTME_TOPLANTISI_SECIN = "Toplantıyı seçin.";
export const DUZELTME_TOPLANTISI_YOK =
  "Açık birlik döneminde karar eklenebilecek toplantı yok; önce toplantıyı planlayın.";
export const TASLAK_EKLENDI = "Karar taslağı eklendi.";
export const TASLAK_EKLENEMEDI = "Karar taslağı eklenemedi.";
export const KARAR_DUZELTILDI = "Karar düzeltildi.";
export const KARAR_DUZELTILEMEDI = "Karar düzeltilemedi.";
export function metinUzunMetni(ust: number, simdi: number): string {
  return `En çok ${ust} karakter yazılabilir; şu anda ${simdi} karakter.`;
}
export const METIN_OKUNAMADI_YARDIMI =
  "Kayıtlı metin okunamadı. Boş bırakırsanız kayıt değişmez; yeni metin yazarsanız onun yerine geçer.";

/** Yarım kalan karar metni. */
export const YARIM_METIN_BASLIGI = "Yarım kalan karar metni var";
export const YARIM_METIN_ACIKLAMASI =
  "Son açtığınız karar penceresinden kaldı; başka bir karar için yazılmış ya da uzun metnin sonu " +
  "eksik olabilir. Okuyup kullanın.";
export const DUGME_YARIM_KULLAN = "Bu metni kullan";
export const DUGME_YARIM_SIL = "Yarım metni sil";
export const YARIM_METIN_SIGMIYOR =
  "Metin sınırı aştı; kısaltılana kadar son yazdıklarınız yarım metin olarak saklanmaz.";
export const KAPATMA_BASLIGI = "Yazdığınız metin kaydedilmedi";
export const KAPATMA_METNI = "Pencere kapanırsa yazdıklarınız silinir.";
export const DUGME_YAZMAYA_DON = "Yazmaya devam et";
export const DUGME_METNI_BIRAK = "Kaydetmeden kapat";

/** Kararın sonucu. */
export const KARAR_SONUCU_BASLIGI = "Kararın oyları ve sonucu";
export const KARAR_SONUCU_ACIKLAMASI =
  "Kabul ve ret oylarını girin. Karar yeter sayısı ve oyların katılan üye sayısını aşmaması kayıtta " +
  "denetlenir.";
export const ALAN_KABUL = "Kabul oyu";
export const ALAN_RET = "Ret oyu";
export const ALAN_KARAR_SONUCU = "Kararın sonucu";
export const MUHALEFET_YARDIMI =
  "Karara karşı oy veren üyenin gerekçesi; isteğe bağlıdır, şifreli saklanır.";
export const OY_GEREKLI = "Oy sayısını girin (sıfır ya da pozitif tam sayı).";
export const KARAR_SONUCU_KAYDEDILDI = "Kararın sonucu kaydedildi.";
export const KARAR_SONUCU_KAYDEDILEMEDI = "Kararın sonucu kaydedilemedi.";
export function katilanMetni(sayi: number): string {
  return `Katıldı olarak kayıtlı üye: ${sayi}`;
}

/** Taslağın iptali. */
export const TASLAK_IPTAL_BASLIGI = "Karar taslağı iptal edilsin mi?";
export const TASLAK_IPTAL_METNI =
  "Taslak silinmez, iptal edildi olarak kalır; gerekirse yeni taslak eklenir.";
export const TASLAK_IPTAL_EDILDI = "Karar taslağı iptal edildi.";
export const TASLAK_IPTAL_EDILEMEDI = "Karar taslağı iptal edilemedi.";

/** Deftere işleme ve defter bilgisi. */
export const ISLEME_BASLIGI = "Kararın deftere işlendiğini kaydet";
export const ISLEME_ACIKLAMASI =
  "Kararı önce karar defterine el ile yazıp imzalatın, sonra defterdeki sıra no'sunu ve sayfasını " +
  "buraya girin. Dolu gelen değerler öneridir. İşaretten sonra metin ve oylar değişmez.";
export const YER_DUZELTME_BASLIGI = "Defter bilgisini düzelt";
export const YER_DUZELTME_ACIKLAMASI =
  "Programa yanlış yazılmış defter, sıra no ya da sayfa gerekçeyle düzeltilir; kararın metni ve " +
  "oyları değişmez.";
export const ALAN_DEFTER = "Karar defteri";
export const ALAN_SIRA_NO = "Karar defteri sıra no";
export const ALAN_SAYFA = "Sayfa";
export const DEFTER_SECIN = "Karar defterini seçin.";
export const SIRA_GEREKLI = "Sıra no'yu girin.";
export const SAYFA_GEREKLI = "Sayfayı girin.";
export const DEFTER_YOK = "Kayıtlı karar defteri yok; önce karar defterini kaydedin.";
export const DEFTERLER_AC = "Birlik Dönemi → Defterler'i aç";
export const DEFTERLER_OKUNAMADI = "Karar defterleri okunamadı.";
export const ISLENDI = "Kararın deftere işlendiği kaydedildi.";
export const ISLENEMEDI = "Kararın deftere işlendiği kaydedilemedi.";
export const YER_DUZELTILDI = "Defter bilgisi düzeltildi.";
export const YER_DUZELTILEMEDI = "Defter bilgisi düzeltilemedi.";
/** Defterin seçenek adı: "Kullanımda · açılış 01.09.2026 · sıradaki no 13". */
export function defterSecenegi(durum: string, acilis: string | null, siradaki: number): string {
  return [durum, acilis === null ? null : `açılış ${acilis}`, `sıradaki no ${siradaki}`]
    .filter(Boolean)
    .join(" · ");
}

/** Defterde sakat karar. */
export const SAKAT_BASLIGI = "Defterde sakat karar";
export const SAKAT_ACIKLAMASI =
  "Yalnız karar defterinde fiilen yazılı, toplantı ya da karar yeter sayısı (md. 13/3) bulunmamış karar " +
  "girilir. Karar geçerli sayılmaz ve programda hiçbir işleme bağlanmaz; kaydı Denetleme Kurulu da görür.";
export const ALAN_ACIKLAMA = "Açıklama";
export const ACIKLAMA_YARDIMI = "Kararın neden sakat olduğunu yazın; şifreli saklanır.";
export const ACIKLAMA_GEREKLI = "Açıklamayı yazın.";
export const SAKAT_KAYDEDILDI = "Defterde sakat karar kaydedildi.";
export const SAKAT_KAYDEDILEMEDI = "Defterde sakat karar kaydedilemedi.";

/** Sayfa fotoğrafı. */
export const FOTOGRAF_BASLIGI = "Defter sayfasının fotoğrafı";
export const FOTOGRAF_ACIKLAMASI =
  "Kararın yazılı olduğu sayfanın fotoğrafı ya da taraması (PDF, JPEG, PNG); isteğe bağlıdır. Yeni " +
  "dosya öncekinin yerine geçer, önceki silinmez.";
export const ALAN_DOSYA = "Dosya";
export const DOSYA_SECIN = "Dosyayı seçin.";
export const FOTOGRAF_EKLENDI = "Sayfa fotoğrafı eklendi.";
export const FOTOGRAF_EKLENEMEDI = "Sayfa fotoğrafı eklenemedi.";
export const FOTOGRAF_KAYDEDILDI = "Sayfa fotoğrafı kaydedildi.";
export const FOTOGRAF_KAYDEDILEMEDI = "Sayfa fotoğrafı kaydedilemedi.";

/** Belgeler (adlar backend `yonetim_kurulu_evraki.BELGE_ADLARI` ile birebir). */
export const BELGE_BASLIGI = "Belge";
export const TOPLANTI_BELGESI_ADI = "Yönetim kurulu toplantı gündemi ve karar taslağı";
export const TOPLANTI_BELGESI_ACIKLAMASI =
  "Karar taslağıdır: karar defterine el ile yazılır ve imzalanır; program karar defterinin yerine geçmez.";
export const CIZELGE_ADI = "Yönetim kurulu toplantı ve katılım izleme çizelgesi";
export const CIZELGE_ACIKLAMASI =
  "Birlik döneminin toplantıları, üyelerin katılımı, devamsızlık ve üyelik değişiklikleri.";

/** "3. toplantı · Aylık · 03.11.2026 15:30" */
export function toplantiAdi(no: number, tur: ToplantiTuru, zaman: string): string {
  return `${no}. toplantı · ${TUR_TR[tur]} · ${zaman}`;
}
export function toplantiSatirEtiketi(ad: string): string {
  return `${ad} kaydını aç`;
}
