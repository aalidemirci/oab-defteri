// Görev bölümü ve temsilci evrakı (E01, E02, E03) ve yıllık iş takvimi (E14; konusu birlik dönemi, F2) — backend `apps/oab/views.py` (`TermDocumentListView`,
// `E01DocumentView`, `E02DocumentView`, `E03DocumentView`, `DocumentDownloadView`) ile BİREBİR (plan F1c
// 10. adım notları; düğmeleri 11. adımda). Üretim yeni sürüm kaydıdır (PDF ve Word birlikte); yanıttaki
// `uyarilar` basım uyarılarıdır, belgeye basılmaz. Basım GET'tir ve `BASIM` satırını okuma rolünde de
// yazar; ön yüz HEAD göndermez (sunucu 405). Dosya adı sunucunundur (`Content-Disposition`); okunamazsa
// aynı kalıp (belge + üretim günü) ön yüzde kurulur.

import { api } from "../../lib/api";
import { dosyaAdi } from "../../lib/download";
import { formatDateTime } from "../../lib/format";

export type EvrakKodu = "E01" | "E02" | "E03" | "E04" | "E14" | "E15" | "E16" | "E23" | "E65";
export type EvrakBicimi = "pdf" | "docx" | "xlsx";

/** `GET terms/<pk>/documents/` satırı: dönemin geçerli kaydı (kişisiz). */
export interface EvrakKaydi {
  id: number;
  kod: EvrakKodu;
  ad: string;
  surum: number;
  durum: string;
  uretim_zamani: string;
  bicimler: string[];
  /** Belgenin dönem anahtarı (gelen-giden evrak dökümünde takvim yılı); öteki belgelerde yok ya da boş. */
  donem_anahtari?: string;
}

/** Üretimin yanıtı: kayıt ve basım uyarıları (belgeye basılmaz). */
export interface EvrakUretimi {
  evrak: EvrakKaydi;
  uyarilar: string[];
}

/**
 * Kaydedilen dosya adının belge kısmı (backend `gorev_evraki.DOSYA_ADI_KOKLERI`; sözlük §3 "Kaydedilen
 * dosya adı"): sunucunun adı okunamazsa yedek ad bununla ve üretim günüyle kurulur.
 */
const DOSYA_KOKLERI: Record<EvrakKodu, string> = {
  E01: "Yönetim-Kurulu-Görev-Bölümü-Karar-Taslağı",
  E02: "Denetleme-Kurulu-Görev-Bölümü-Tutanağı",
  E03: "Temsilci-Görevlendirme-Çizelgesi",
  E04: "Kişisel-Veri-Aydınlatma-Metni",
  E14: "Yıllık-İş-Takvimi",
  E15: "Yönetim-Kurulu-Toplantı-Gündemi-ve-Karar-Taslağı",
  E16: "Yönetim-Kurulu-Toplantı-ve-Katılım-Çizelgesi",
  E23: "Gelen-Giden-Evrak-Defterine-Geçirilecek-Kayıtlar",
  E65: "Yedek-Üyenin-Çağrı-Yazısı",
};

/** Sunucunun adı yoksa: belge kökü + üretim günü (Europe/Istanbul) + uzantı. */
export function evrakYedekDosyaAdi(kayit: EvrakKaydi, bicim: EvrakBicimi): string {
  const kok = DOSYA_KOKLERI[kayit.kod] + (kayit.donem_anahtari ? `-${kayit.donem_anahtari}` : "");
  return dosyaAdi([kok, formatDateTime(kayit.uretim_zamani).slice(0, 10)], bicim);
}

/** Kartın evrak kaynağı: geçerli kayıtların okunması ve üretim (konu belgeye göre değişir). */
export interface EvrakKaynagi {
  /** Kaynağın kimliği: değişince kart yeniden okur (ör. "yk-toplanti/12"). */
  anahtar: string;
  liste: () => Promise<EvrakKaydi[]>;
  uret: () => Promise<EvrakUretimi>;
}

const uretimYolu = (yol: string) => ({
  liste: () => api.get<EvrakKaydi[]>(yol),
  uret: () => api.post<EvrakUretimi>(yol),
});

/** Yönetim kurulu toplantısının gündemi ve karar taslağı (E15; konusu toplantı). */
export const toplantiEvraki = (toplanti: number): EvrakKaynagi => ({
  anahtar: `yk-toplanti/${toplanti}`,
  ...uretimYolu(`/oab/yk-meetings/${toplanti}/documents/e15/`),
});

/** Gelen-giden evrak defterine geçirilecek kayıtlar (E23; konusu defter ve takvim yılı). */
export const evrakDokumu = (defter: number, yil: number): EvrakKaynagi => {
  const yol = `/oab/document-books/${defter}/documents/e23/`;
  return {
    anahtar: `evrak-defteri/${defter}/${yil}`,
    liste: async () =>
      (await api.get<EvrakKaydi[]>(yol)).filter((k) => k.donem_anahtari === String(yil)),
    uret: () => api.post<EvrakUretimi>(yol, { yil }),
  };
};

/** Yedek üyenin asıl üyeliğe çağrı yazısı (E65; konusu üyelik). */
export const yedekCagriYazisi = (uyelik: number): EvrakKaynagi => ({
  anahtar: `uyelik/${uyelik}`,
  ...uretimYolu(`/oab/memberships/${uyelik}/documents/e65/`),
});

export const evrakApi = {
  liste: (donem: number): Promise<EvrakKaydi[]> =>
    api.get<EvrakKaydi[]>(`/oab/terms/${donem}/documents/`),

  uret: (donem: number, kod: EvrakKodu): Promise<EvrakUretimi> =>
    api.post<EvrakUretimi>(`/oab/terms/${donem}/documents/${kod.toLowerCase()}/`),

  /** Kaydın dosyası (basım; `BASIM` satırı yazılır). */
  dosya: (id: number, bicim: EvrakBicimi) => api.getDosya(`/oab/documents/${id}/${bicim}/`),
};
