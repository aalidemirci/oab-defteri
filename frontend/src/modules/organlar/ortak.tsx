// Organlar, Temsilciler ve Genel Kurul pencerelerinin ortak parçaları: etkin birlik kişilerinin seçimi
// (Autocomplete), bağlanabilir kararların okuması ve seçimi, pencere formunun hata bandı. Okunamayan karar
// listesi "karar yok" diye gösterilmez: kullanıcı olmayan kararı kaydetmeye yönlendirilmesin.

import { useCallback, useEffect, useState } from "react";
import type { ReactNode } from "react";
import { Link } from "react-router-dom";

import Autocomplete from "../../ui/Autocomplete";
import Button from "../../ui/Button";
import ErrorBand from "../../ui/ErrorBand";
import type { SayfaHatasi } from "../../ui/ErrorBand";
import Select from "../../ui/Select";
import { KISI_ARA_YER_TUTUCU, KISI_BULUNAMADI, ALAN_KISI } from "../gecis-kurulumu/metinler";
import { BIRLIK_KISI_TURU_TR, birlikKisileriApi } from "../kisiler/birlikKisileriApi";
import type { BirlikKisisi } from "../kisiler/birlikKisileriApi";
import { formatDate } from "../../lib/format";
import { organlarApi } from "./api";
import type { BaglanabilirKarar } from "./api";
import {
  ALAN_KARAR_BAGLANMASIN,
  DUGME_YENIDEN_DENE,
  DUGME_YK_TOPLANTILARI,
  KARARLAR_OKUNAMADI,
  KARARLAR_OKUNUYOR,
  KARAR_BAGI_YARDIMI,
  KARAR_NEREDE,
  KARAR_TURU_TR,
  kararSecenegi,
} from "./metinler";

/** Etkin birlik kişileri (pencere açılınca bir kez okunur; okunamazsa liste boş kalır). */
export function useEtkinKisiler(): BirlikKisisi[] {
  const [kisiler, setKisiler] = useState<BirlikKisisi[]>([]);
  useEffect(() => {
    let iptal = false;
    birlikKisileriApi
      .liste()
      .then((liste) => {
        if (!iptal) setKisiler(liste.filter((k) => k.status === "AKTIF"));
      })
      .catch(() => undefined);
    return () => {
      iptal = true;
    };
  }, []);
  return kisiler;
}

/** Kişi seçimi: etkin birlik kişileri arasında adla arama (geçiş kurulumunun deseni). */
export function KisiSecimi({
  kisiler,
  secili,
  onSecim,
  hata,
  bosIpucu,
}: {
  kisiler: readonly BirlikKisisi[];
  secili: BirlikKisisi | null;
  onSecim: (kisi: BirlikKisisi | null) => void;
  hata?: string;
  /** Eşleşen kişi yokken iletinin altındaki ipucu (Genel Kurul'un divan ve aday pencereleri). */
  bosIpucu?: ReactNode;
}) {
  // Arama işlevi kararlı olmalı: `Autocomplete` onu etkinin bağımlılığında tutar.
  const ara = useCallback(
    async (sorgu: string) => {
      const aranan = sorgu.toLocaleLowerCase("tr");
      return kisiler.filter((k) => (k.full_name ?? "").toLocaleLowerCase("tr").includes(aranan));
    },
    [kisiler],
  );
  return (
    <Autocomplete<BirlikKisisi>
      label={ALAN_KISI}
      required
      placeholder={KISI_ARA_YER_TUTUCU}
      selected={secili}
      minChars={1}
      search={ara}
      onSelect={onSecim}
      onClear={() => onSecim(null)}
      getLabel={(k) => k.full_name ?? ""}
      getSublabel={(k) => BIRLIK_KISI_TURU_TR[k.kind]}
      getKey={(k) => k.id}
      emptyText={KISI_BULUNAMADI}
      emptyHint={bosIpucu}
      error={hata}
    />
  );
}

/** Bağlanabilir kararların okuması: okunan boş liste ile okunamayan liste ayrı durumlardır. */
export interface KararListesi {
  durum: "okunuyor" | "okunamadi" | "hazir";
  kararlar: BaglanabilirKarar[];
  yenidenOku: () => void;
}

/** Dönemin bağlanabilir kararları; `tur` verilirse yalnız o tür. Dönem null ise okunmaz. */
export function useBaglanabilirKararlar(donem: number | null, tur?: string): KararListesi {
  const [durum, setDurum] = useState<KararListesi["durum"]>("okunuyor");
  const [kararlar, setKararlar] = useState<BaglanabilirKarar[]>([]);
  const [yenile, setYenile] = useState(0);
  const yenidenOku = useCallback(() => setYenile((k) => k + 1), []);
  useEffect(() => {
    setDurum("okunuyor");
    setKararlar([]);
    if (donem === null) return;
    let iptal = false;
    organlarApi
      .baglanabilirKararlar(donem)
      .then((liste) => {
        if (iptal) return;
        setKararlar(tur === undefined ? liste : liste.filter((k) => k.kind === tur));
        setDurum("hazir");
      })
      .catch(() => {
        if (!iptal) setDurum("okunamadi");
      });
    return () => {
      iptal = true;
    };
  }, [donem, tur, yenile]);
  return { durum, kararlar, yenidenOku };
}

/** Kararın seçenekleri (sıra no ve toplantı günü; karar metni yoktur). `turlu`: türler karışıkken
 * aynı günün kararları ayrılsın diye kararın türü de yazılır. */
export function kararSecenekleri(kararlar: readonly BaglanabilirKarar[], turlu = false) {
  return kararlar.map((k) => {
    const gun = formatDate(k.decision_date ?? k.toplanti_gunu);
    const ad = kararSecenegi(k.decision_no, gun, k.toplanti_sirasi);
    const turAdi = turlu ? KARAR_TURU_TR[k.kind] : undefined;
    return { value: String(k.id), label: turAdi ? `${ad} · ${turAdi}` : ad };
  });
}

/** Karar seçimi: okunurken ve okunamadığında durumu, karar yoksa nerede yazılacağını söyler. */
export function KararSecimi({
  etiket,
  liste,
  deger,
  onDegis,
  bosMetin,
  yardim,
  turlu = false,
  zorunlu = false,
  hata,
}: {
  etiket: string;
  liste: KararListesi;
  deger: string;
  onDegis: (deger: string) => void;
  bosMetin: string;
  /** Karar seçilmezse ne olacağı (seçimin ve boş listenin altında). */
  yardim?: string;
  turlu?: boolean;
  /** Zorunlu değilse "Bağlanmasın" seçeneği vardır. */
  zorunlu?: boolean;
  hata?: string;
}) {
  if (liste.durum === "okunuyor") {
    return (
      <p role="status" className="text-body-medium text-on-surface-variant">
        {KARARLAR_OKUNUYOR}
      </p>
    );
  }
  if (liste.durum === "okunamadi") {
    return (
      <div className="flex flex-wrap items-center gap-x-3 gap-y-1">
        <p role="alert" className="text-body-medium text-error">
          {KARARLAR_OKUNAMADI}
        </p>
        <Button variant="text" icon="refresh" onClick={liste.yenidenOku}>
          {DUGME_YENIDEN_DENE}
        </Button>
      </div>
    );
  }
  if (liste.kararlar.length === 0) {
    return (
      <div className="space-y-1 text-body-medium text-on-surface-variant">
        <p>{bosMetin}</p>
        <p>
          {KARAR_NEREDE}
          {yardim && ` ${yardim}`}
        </p>
        <Link
          to="/yk-toplantilari"
          className="inline-flex text-label-large text-primary underline underline-offset-2"
        >
          {DUGME_YK_TOPLANTILARI}
        </Link>
      </div>
    );
  }
  return (
    <Select
      label={etiket}
      required={zorunlu}
      placeholder={zorunlu ? "Seçin" : undefined}
      value={deger}
      onChange={(e) => onDegis(e.target.value)}
      options={[
        ...(zorunlu ? [] : [{ value: "", label: ALAN_KARAR_BAGLANMASIN }]),
        ...kararSecenekleri(liste.kararlar, turlu),
      ]}
      helperText={yardim ? `${KARAR_BAGI_YARDIMI} ${yardim}` : KARAR_BAGI_YARDIMI}
      error={hata}
    />
  );
}

/** Pencerenin genel hata bandı (yoksa hiçbir şey). */
export function PencereHatasi({ hata }: { hata: SayfaHatasi | null }) {
  return hata ? <ErrorBand hata={hata} /> : null;
}
