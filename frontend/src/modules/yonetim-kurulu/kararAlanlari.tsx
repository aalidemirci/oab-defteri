// Karar pencerelerinin ortak alanları: oylar, kararın türü ve sayı okuma. Yeter sayı ve oyların katılanı
// aşmaması burada denetlenmez (kural sunucudadır); alan yalnız sayının girildiğini denetler.

import { SayiAlani, sayiOku } from "../genel-kurul/ortak";
import type { KararTuru, ToplantiYaniti } from "./api";
import * as M from "./metinler";

export interface PencereProps {
  onKapat: () => void;
  onKaydedildi: (yanit: ToplantiYaniti) => void;
}

/** Zorunlu sayı alanı: boş ya da geçersizse null. */
export function sayi(metin: string): number | null {
  const okunan = sayiOku(metin);
  return okunan === "gecersiz" ? null : okunan;
}

export const metne = (n: number | null): string => (n === null ? "" : String(n));

export const TUM_TURLER = Object.keys(M.KARAR_TURU_TR) as KararTuru[];

/** Görev bölümü kararı ancak görev bölümü toplantısında ya da böyle bir kararı düzeltirken alınır. */
export const yazilabilirTurler = (gorevBolumu: boolean): KararTuru[] =>
  TUM_TURLER.filter((t) => gorevBolumu || t !== "GOREV_BOLUMU");

export const turSecenekleri = (turler: readonly KararTuru[]) =>
  turler.map((t) => ({ value: t, label: M.KARAR_TURU_TR[t] }));

export function OyAlanlari({
  kabul,
  ret,
  setKabul,
  setRet,
  denetlendi,
}: {
  kabul: string;
  ret: string;
  setKabul: (v: string) => void;
  setRet: (v: string) => void;
  /** Gönderim denendi mi? (Alan hataları o zaman yazılır.) */
  denetlendi: boolean;
}) {
  return (
    <div className="grid gap-4 sm:grid-cols-2">
      <SayiAlani
        etiket={M.ALAN_KABUL}
        zorunlu
        deger={kabul}
        onDegis={setKabul}
        hata={denetlendi && sayi(kabul) === null ? M.OY_GEREKLI : undefined}
      />
      <SayiAlani
        etiket={M.ALAN_RET}
        zorunlu
        deger={ret}
        onDegis={setRet}
        hata={denetlendi && sayi(ret) === null ? M.OY_GEREKLI : undefined}
      />
    </div>
  );
}
