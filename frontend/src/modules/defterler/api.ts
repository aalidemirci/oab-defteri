// Karar defteri ve gelen-giden evrak defterinin durumu — backend `apps/oab/views.py`
// (`DecisionBookListView`, `DecisionBookDetailView`, `DecisionBookStatusView`) ve
// `views_genel_kurul.py` (`DocumentBookDetailView`, `DocumentBookStatusView`) ile BİREBİR (plan F3
// F3a-3; ekranı F3a-4b). Gelen-giden evrak defterinin listesi ve kaydı `gelen-giden-evrak/api.ts`'tedir.
// Karar defterini yalnız sekreter yazar (`karar_defteri_yazma`), gelen-giden evrak defterini program
// yöneticisi ve yönetim kurulu rolleri (`evrak_kaydi`). Sıradaki sıra no ve son sayfa öneridir.

import { api } from "../../lib/api";
import type { EvrakDefteri, TasdikMakami } from "../gelen-giden-evrak/api";
import type { GerekceEki } from "../genel-kurul/api";

export type DefterDurumu = "KULLANIMDA" | "DOLDU" | "ARSIVDE" | "IPTAL";

export interface KararDefteri {
  id: number;
  status: DefterDurumu;
  certified_by: TasdikMakami | "";
  certified_on: string | null;
  certification_no: string;
  page_count: number | null;
  opened_on: string | null;
  closed_on: string | null;
  last_no_before_program: number | null;
  last_page_before_program: number | null;
  /** Sıradaki karar sıra no'su (öneri). */
  siradaki_no: number;
  /** Defterde yazılı son kararın sayfası (yoksa programdan önceki son sayfa; bilinmiyorsa null). */
  son_sayfa: number | null;
}

export interface KararDefterleri {
  defterler: KararDefteri[];
  /** Kullanımdaki en yeni defter (yoksa null). */
  varsayilan: number | null;
}

/** Tasdik bilgisi, sayfa sayısı ve açılış günü (yalnız verilen alanlar yazılır). */
export interface DefterBilgisiGovdesi extends GerekceEki {
  certified_by?: TasdikMakami | "";
  certified_on?: string | null;
  certification_no?: string;
  page_count?: number | null;
  opened_on?: string | null;
}

export interface KararDefteriGovdesi extends DefterBilgisiGovdesi {
  last_no_before_program?: number | null;
  last_page_before_program?: number | null;
}

export interface DefterDurumuGovdesi {
  status: Exclude<DefterDurumu, "KULLANIMDA">;
  closed_on?: string | null;
  cancel_reason?: string;
}

const KARAR = "/oab/decision-books/";
const EVRAK = "/oab/document-books/";

export const defterlerApi = {
  kararDefterleri: (): Promise<KararDefterleri> => api.get<KararDefterleri>(KARAR),
  kararDefteriKaydet: (govde: KararDefteriGovdesi): Promise<KararDefteri> =>
    api.post<KararDefteri>(KARAR, govde),
  kararDefteriDuzelt: (id: number, govde: DefterBilgisiGovdesi): Promise<KararDefteri> =>
    api.patch<KararDefteri>(`${KARAR}${id}/`, govde),
  kararDefteriDurumu: (id: number, govde: DefterDurumuGovdesi): Promise<KararDefteri> =>
    api.post<KararDefteri>(`${KARAR}${id}/status/`, govde),
  evrakDefteriDuzelt: (id: number, govde: DefterBilgisiGovdesi): Promise<EvrakDefteri> =>
    api.patch<EvrakDefteri>(`${EVRAK}${id}/`, govde),
  evrakDefteriDurumu: (id: number, govde: DefterDurumuGovdesi): Promise<EvrakDefteri> =>
    api.post<EvrakDefteri>(`${EVRAK}${id}/status/`, govde),
};
