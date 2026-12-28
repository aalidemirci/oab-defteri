// Yönetim Kurulu Toplantıları ekranının API istemcisi — backend `apps/oab/views.py`
// (`YkMeetingListView`'dan `DecisionBookEntryView`'a) ve `views_genel_kurul.DecisionPagePhotoView` ile
// BİREBİR (plan F3 F3a-2, F3a-3). Her yazma toplantının güncel hâlini ve kadronun önerilerini döner.
// Şifreli alan okunamazsa null gelir (`bozuk_alanlar`): ekran "okunamadı" yazar, boş saymaz.

import { api } from "../../lib/api";
import type { Ek, GerekceEki } from "../genel-kurul/api";
import type { KatilimSatiri, UyelikOnerisi } from "../organlar/api";

export type ToplantiTuru = "AYLIK" | "OLAGANUSTU" | "GOREV_BOLUMU";
export type ToplantiDurumu = "PLANLANDI" | "YAPILDI" | "YETER_SAYI_YOK" | "IPTAL";

export type KararTuru =
  | "OLAGAN"
  | "GENEL_KARAR"
  | "HARCAMA"
  | "GOREV_BOLUMU"
  | "YEDEK_CAGIRMA"
  | "KOCAN_KAYIT"
  | "GK_CAGRISI"
  | "BUTCE"
  | "DIGER";

export type KararDurumu =
  "TASLAK" | "KABUL_EDILDI" | "REDDEDILDI" | "DEFTERE_ISLENDI" | "IPTAL" | "DEFTERDE_SAKAT";

export interface Karar {
  id: number;
  meeting: number;
  kind: KararTuru;
  status: KararDurumu;
  /** Karar metni; okunamazsa null. */
  text: string | null;
  votes_for: number | null;
  votes_against: number | null;
  /** Muhalefet şerhi; okunamazsa null. */
  dissent: string | null;
  decision_date: string | null;
  book: number | null;
  decision_no: number | null;
  page_no: number | null;
  entered_at: string | null;
  /** Defter sayfasının fotoğrafının ek kimliği. */
  page_photo: number | null;
  /** Düzelttiği karar. */
  amends: number | null;
}

export interface YkToplantisi {
  id: number;
  term: number;
  meeting_no: number;
  kind: ToplantiTuru;
  scheduled_at: string | null;
  held_at: string | null;
  place: string | null;
  agenda: string | null;
  status: ToplantiDurumu;
  cancel_reason: string | null;
  katilim: KatilimSatiri[];
  /** Oyların üst sınırı (kadro o gün değiştiyse bir koltuk bir sayılır); taslak kararı yoksa null. */
  katilan: number | null;
  kararlar: Karar[];
}

export type AyToplantiDurumu = "TOPLANDI" | "YETER_SAYI_YOK" | "TOPLANTI_YOK" | "BEKLENIYOR";

/** Bir ders ayının toplantı durumu (md. 13/3; sunucu hesaplar). */
export interface AyDurumu {
  ay: string;
  durum: AyToplantiDurumu;
  metin: string;
  son_gun: string;
}

/** Üye sayısı karar yeter sayısının altına düşünce olağanüstü genel kurulun süresi (md. 13/8). */
export interface OlaganustuCagri {
  tetik_gunu: string;
  son_gun: string;
  cagrildi: boolean;
  gecikti: boolean;
  metin: string;
  atif: string;
}

export interface ToplantiListesi {
  toplantilar: YkToplantisi[];
  aylar: AyDurumu[];
  olaganustu_cagri: OlaganustuCagri | null;
  baslangic_gundemi: string[];
  kural_surumu_guncellenmeli: boolean;
}

export interface ToplantiYaniti {
  toplanti: YkToplantisi;
  oneriler: UyelikOnerisi[];
}

export interface PlanlaGovdesi {
  kind: Exclude<ToplantiTuru, "GOREV_BOLUMU">;
  scheduled_at: string;
  place: string;
  agenda: string;
}

export interface KatilimGovdesi {
  /** Planlanandan başka gün yapılan toplantının günü (kadro o günündür). */
  held_on?: string;
  katilim: KatilimSatiri[];
}

export interface SonucGovdesi extends GerekceEki {
  held_at: string;
  status: Extract<ToplantiDurumu, "YAPILDI" | "YETER_SAYI_YOK">;
}

export interface KararTaslagiGovdesi {
  kind: KararTuru;
  text: string;
  amends?: number;
}

/** Yalnız değişen alanlar gider. */
export interface KararDuzeltmeGovdesi {
  text?: string;
  votes_for?: number;
  votes_against?: number;
  dissent?: string;
}

export interface KararSonucuGovdesi extends GerekceEki {
  status: Extract<KararDurumu, "KABUL_EDILDI" | "REDDEDILDI">;
  votes_for: number;
  votes_against: number;
  dissent: string;
}

export interface DefterYeriGovdesi extends GerekceEki {
  defter: number;
  decision_no: number;
  page_no: number;
}

export interface SakatKararGovdesi extends DefterYeriGovdesi {
  kind: KararTuru;
  votes_for: number;
  votes_against: number;
  aciklama: string;
}

const T = "/oab/yk-meetings";
const K = "/oab/decisions";

export const ykToplantiApi = {
  liste: (donem: number): Promise<ToplantiListesi> =>
    api.get<ToplantiListesi>(`/oab/terms/${donem}/yk-meetings/`),
  planla: (donem: number, govde: PlanlaGovdesi): Promise<ToplantiYaniti> =>
    api.post<ToplantiYaniti>(`/oab/terms/${donem}/yk-meetings/`, govde),
  katilim: (toplanti: number, govde: KatilimGovdesi): Promise<ToplantiYaniti> =>
    api.put<ToplantiYaniti>(`${T}/${toplanti}/attendance/`, govde),
  sonuc: (toplanti: number, govde: SonucGovdesi): Promise<ToplantiYaniti> =>
    api.post<ToplantiYaniti>(`${T}/${toplanti}/result/`, govde),
  iptal: (toplanti: number, cancelReason: string): Promise<ToplantiYaniti> =>
    api.post<ToplantiYaniti>(`${T}/${toplanti}/cancel/`, { cancel_reason: cancelReason }),
  taslakEkle: (toplanti: number, govde: KararTaslagiGovdesi): Promise<ToplantiYaniti> =>
    api.post<ToplantiYaniti>(`${T}/${toplanti}/decisions/`, govde),
  sakatKarar: (toplanti: number, govde: SakatKararGovdesi): Promise<ToplantiYaniti> =>
    api.post<ToplantiYaniti>(`${T}/${toplanti}/defective-decisions/`, govde),
  kararDuzelt: (karar: number, govde: KararDuzeltmeGovdesi): Promise<ToplantiYaniti> =>
    api.patch<ToplantiYaniti>(`${K}/${karar}/`, govde),
  kararSonucu: (karar: number, govde: KararSonucuGovdesi): Promise<ToplantiYaniti> =>
    api.post<ToplantiYaniti>(`${K}/${karar}/result/`, govde),
  kararIptal: (karar: number, govde: GerekceEki): Promise<ToplantiYaniti> =>
    api.post<ToplantiYaniti>(`${K}/${karar}/cancel/`, govde),
  deftereIsle: (karar: number, govde: DefterYeriGovdesi): Promise<ToplantiYaniti> =>
    api.post<ToplantiYaniti>(`${K}/${karar}/book-entry/`, govde),
  defterYeriniDuzelt: (karar: number, govde: DefterYeriGovdesi): Promise<ToplantiYaniti> =>
    api.patch<ToplantiYaniti>(`${K}/${karar}/book-entry/`, govde),
  sayfaFotografi: (karar: number, dosya: File): Promise<Ek> => {
    const form = new FormData();
    form.append("file", dosya);
    return api.postForm<Ek>(`${K}/${karar}/page-photo/`, form);
  },
};
