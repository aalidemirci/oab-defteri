// Defterler ekranının metinleri — tek kaynak (plan F3 §6.1; tasarım §5.2.8). Konum cümlesi kılavuzun
// "Programın Konumu" bölümüyle aynı sözdür: defterler tasdiklidir (md. 23/2), kararlar karar defterine el
// ile yazılır (md. 13/5), program yerlerine geçmez. Alan adları Gelen-Giden Evrak ekranınınkidir.

import type { TasdikMakami } from "../gelen-giden-evrak/api";

/** Ekranın iki bölümü. */
export type DefterTuru = "karar" | "evrak";

/** Sayfanın h1'i (sözlük §4.1; gezinmede yoktur, Birlik Dönemi'nden açılır). */
export const DEFTERLER_BASLIGI = "Defterler";
export const DEFTERLER_ACIKLAMASI =
  "Karar defterinin ve gelen-giden evrak defterinin tasdiki, sayfa sayısı, sıradaki numarası ve " +
  "durumu. Program bu defterlerin yerine geçmez: kararlar karar defterine el ile yazılarak imzalanır (md. 13/5), " +
  "gelen ve giden evrak da deftere ayrıca yazılır. Defterler birlik dönemine bağlı değildir; yeni " +
  "yönetim kuruluna devredilir.";
/** Bağlantılar (sözlük §3: gittiği yeri adıyla söyler). */
export const BAG_DEFTERLER = "Defterler'i aç";
export const BAG_GELEN_GIDEN = "Gelen-Giden Evrak'ı aç";

export const BOLUM_BASLIGI: Record<DefterTuru, string> = {
  karar: "Karar Defteri",
  evrak: "Gelen-Giden Evrak Defteri",
};
export const BOLUM_ACIKLAMASI: Record<DefterTuru, string> = {
  karar: "Karar defteri noterce tasdik edilir (md. 23/2).",
  evrak: "Gelen-giden evrak defteri il/ilçe millî eğitim müdürlüğünce tasdik edilir (md. 23/2).",
};
export const DEFTERLER_OKUNAMADI_TR: Record<DefterTuru, string> = {
  karar: "Karar defterleri okunamadı.",
  evrak: "Gelen-giden evrak defterleri okunamadı.",
};
export const DEFTER_YOK_TR: Record<DefterTuru, string> = {
  karar: "Karar defteri kayıtlı değil.",
  evrak: "Gelen-giden evrak defteri kayıtlı değil.",
};

/** Alanlar. */
export const ALAN_DURUM = "Durum";
export const ALAN_ACILIS = "Açılış günü";
export const ALAN_KAPANIS = "Kapanış günü";
export const ALAN_SIRADAKI_KARAR_NO = "Sıradaki karar sıra no'su";
export const ALAN_SON_YAZILI_SAYFA = "Son kararın sayfası";
export const ALAN_SON_KARAR_NO = "Programdan önceki son karar sıra no'su";
export const ALAN_ONCEKI_SON_SAYFA = "Programdan önceki son sayfa";

/** Kayıt ve düzeltme penceresi. */
export const KARAR_PENCERESI_BASLIGI = "Karar defteri";
export const DUGME_KARAR_DEFTERI = "Karar defterini kaydet";
export const KARAR_PENCERESI_ACIKLAMASI =
  "Karar defteri noterce tasdik edilir (md. 23/2). Deftere programdan önce karar yazıldıysa son " +
  "karar sıra no'su ve sayfası girilir, programın önereceği numara ondan sonra sürer; yeni defterde " +
  "ikisi de boş bırakılır.";
export const DUGME_DUZELT = "Tasdik ve sayfa bilgisini düzelt";
export const DUGME_DUZELTMEYI_KAYDET = "Düzeltmeyi kaydet";
export const DUZELTME_ACIKLAMASI =
  "Programdan önceki son numara burada düzeltilmez. Yanlış kaydedilen ve içinde programa girilmiş " +
  "kayıt olmayan defter iptal edilip yeniden kaydedilir. Geçiş kurulumunda kaydedilen karar defteri, " +
  "geçiş kurulumu tamamlandıktan sonra iptal edilmez.";
export const DEFTER_DUZELTILDI = "Tasdik ve sayfa bilgisi düzeltildi.";
export const DEFTER_DUZELTILEMEDI = "Tasdik ve sayfa bilgisi düzeltilemedi.";
export const SAYFA_SAYISI_GECERSIZ = "1 ya da daha büyük tam sayı girin.";
export const TARIH_YARIM = "Tarihi tam girin ya da bütünüyle boş bırakın.";

/** Durum geçişleri. */
export const DUGME_DOLDU = "Doldu olarak işaretle";
export const DOLDU_BASLIGI = "Defter doldu olarak işaretlensin mi?";
export const DOLDU_METNI =
  "Defter kullanımdan çıkar; bu işaret geri alınmaz. Yerine açılan defteri ayrıca kaydedin.";
export const KAPANIS_YARDIMI = "Boş bırakılırsa bugündür.";
export const DUGME_ARSIV = "Arşivde olarak işaretle";
export const ARSIV_BASLIGI = "Defter arşivde olarak işaretlensin mi?";
export const ARSIV_METNI = "Dolan defterin arşive kaldırıldığı kaydedilir; bu işaret geri alınmaz.";
export const DUGME_IPTAL = "Defter kaydını iptal et";
export const DEFTER_IPTAL_BASLIGI = "Defter kaydı iptal edilsin mi?";
export const DEFTER_IPTAL_METNI =
  "Yanlış girilmiş defter kaydı içindir. Kayıt silinmez, iptal gerekçesiyle kalır; tasdik uyarısı " +
  "kapanır. İçinde programa girilmiş kayıt olan defter iptal edilmez. Geçiş kurulumunda kaydedilen karar " +
  "defteri, geçiş kurulumu tamamlandıktan sonra iptal edilmez.";
export const DURUM_KAYDEDILDI = "Defterin durumu kaydedildi.";
export const DURUM_KAYDEDILEMEDI = "Defterin durumu kaydedilemedi.";

/** Tasdik uyarısı (md. 23/2): yalnız gösterimdir; gerekçeyi kayıt sırasında sunucu ister. */
export const TASDIK_UYARISI_BASLIGI = "Tasdik uyarısı";
export const TASDIK_DAYANAGI = "md. 23/2";
export const TASDIK_MAKAMI: Record<DefterTuru, TasdikMakami> = {
  karar: "NOTER",
  evrak: "IL_ILCE_MEM",
};
export const TASDIK_EKSIK = "Tasdik bilgisi eksik: tasdik eden makam ya da tasdik günü girilmedi.";
export const TASDIK_BASKA_MAKAM: Record<DefterTuru, string> = {
  karar: "Karar defteri noterce tasdik edilir; kayıtta başka makam yazıyor.",
  evrak:
    "Gelen-giden evrak defteri il/ilçe millî eğitim müdürlüğünce tasdik edilir; kayıtta başka " +
    "makam yazıyor.",
};

/** Defterin kart başlığı; düğmelerin erişilebilir adında da geçer. `acilis` biçimlenmiş gündür. */
export function defterAdi(acilis: string | null): string {
  return acilis ? `${acilis} günü açılan defter` : "Açılış günü girilmemiş defter";
}
