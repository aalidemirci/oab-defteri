// Defterin kaydı ve tasdik bilgisinin düzeltilmesi; Defterler ve Gelen-Giden Evrak ekranlarının ortak
// penceresi (plan F3 §6.1). Tasdik eksikse ya da makam başkaysa sunucu gerekçe ister (md. 23/2).
// Düzeltmede yalnız değişen alan gider (sunucu verilmeyen alana dokunmaz); değişiklik yoksa pencere
// istek göndermeden kapanır. Yarım bırakılan tarih alanının değeri tarayıcıda boştur: kayıtlı günü
// sessizce silmesin diye gönderilmez (Genel Kurul ekranının gün-saat alanı emsali).

import { useRef, useState } from "react";
import type { RefObject } from "react";

import Select from "../../ui/Select";
import { useSnackbar } from "../../ui/SnackbarProvider";
import TextField from "../../ui/TextField";
import { gelenGidenApi } from "../gelen-giden-evrak/api";
import type { EvrakDefteri, TasdikMakami } from "../gelen-giden-evrak/api";
import {
  ALAN_ACILIS_GUNU,
  ALAN_SAYFA_SAYISI,
  ALAN_SON_NO,
  ALAN_TASDIK_GUNU,
  ALAN_TASDIK_MAKAMI,
  ALAN_TASDIK_NO,
  DEFTER_ACIKLAMASI,
  DEFTER_KAYDEDILDI,
  DEFTER_KAYDEDILEMEDI,
  DEFTER_PENCERESI_BASLIGI,
  DUGME_DEFTER,
  TASDIK_MAKAMI_TR,
} from "../gelen-giden-evrak/metinler";
import type { GerekceEki } from "../genel-kurul/api";
import { SAYI_GECERSIZ } from "../genel-kurul/metinler";
import { SayiAlani, YazmaPenceresi, sayiOku } from "../genel-kurul/ortak";
import { defterlerApi } from "./api";
import type { DefterBilgisiGovdesi, KararDefteri } from "./api";
import {
  ALAN_ONCEKI_SON_SAYFA,
  ALAN_SON_KARAR_NO,
  DEFTER_DUZELTILDI,
  DEFTER_DUZELTILEMEDI,
  DUGME_DUZELT,
  DUGME_DUZELTMEYI_KAYDET,
  DUGME_KARAR_DEFTERI,
  DUZELTME_ACIKLAMASI,
  KARAR_PENCERESI_ACIKLAMASI,
  KARAR_PENCERESI_BASLIGI,
  SAYFA_SAYISI_GECERSIZ,
  TARIH_YARIM,
  TASDIK_MAKAMI,
} from "./metinler";
import type { DefterTuru } from "./metinler";

/** Tarayıcının yarım tarih girişi mi? (dosya başı) */
export function tarihYarimMi(alan: RefObject<HTMLInputElement>): boolean {
  return alan.current?.validity.badInput ?? false;
}

/** Denetimden geçmiş alanın sayısı; boş alan null. */
function sayi(metin: string): number | null {
  const okunan = sayiOku(metin);
  return typeof okunan === "number" ? okunan : null;
}

export default function DefterPenceresi({
  tur,
  defter,
  onKapat,
  onKaydedildi,
}: {
  tur: DefterTuru;
  /** Verilirse bu defterin bilgisi düzeltilir; verilmezse yeni defter kaydedilir. */
  defter?: KararDefteri | EvrakDefteri;
  onKapat: () => void;
  /** Kaydedilen ya da düzeltilen defterin kimliğiyle. */
  onKaydedildi: (id: number) => void;
}) {
  const snackbar = useSnackbar();
  const karar = tur === "karar";
  const [makam, setMakam] = useState<TasdikMakami | "">(
    defter ? defter.certified_by : TASDIK_MAKAMI[tur],
  );
  const [tasdikGunu, setTasdikGunu] = useState(defter?.certified_on ?? "");
  const [tasdikNo, setTasdikNo] = useState(defter?.certification_no ?? "");
  const [sayfa, setSayfa] = useState(defter?.page_count == null ? "" : String(defter.page_count));
  const [sonNo, setSonNo] = useState("");
  const [sonSayfa, setSonSayfa] = useState("");
  const [acilis, setAcilis] = useState(defter?.opened_on ?? "");
  const [hatalar, setHatalar] = useState<Record<string, string>>({});
  const tasdikGunuAlani = useRef<HTMLInputElement>(null);
  const acilisAlani = useRef<HTMLInputElement>(null);

  const dogrula = () => {
    const h: Record<string, string> = {};
    const sayfaSayisi = sayiOku(sayfa);
    if (sayfaSayisi === "gecersiz" || sayfaSayisi === 0) h.sayfa = SAYFA_SAYISI_GECERSIZ;
    if (sayiOku(sonNo) === "gecersiz") h.sonNo = SAYI_GECERSIZ;
    if (sayiOku(sonSayfa) === "gecersiz") h.sonSayfa = SAYI_GECERSIZ;
    if (tarihYarimMi(tasdikGunuAlani)) h.tasdikGunu = TARIH_YARIM;
    if (tarihYarimMi(acilisAlani)) h.acilis = TARIH_YARIM;
    setHatalar(h);
    return Object.keys(h).length === 0;
  };

  const bilgi = {
    certified_by: makam,
    certified_on: tasdikGunu || null,
    certification_no: tasdikNo.trim(),
    page_count: sayi(sayfa),
    opened_on: acilis || null,
  };

  const duzelt = async (eski: KararDefteri | EvrakDefteri, ek: GerekceEki) => {
    const degisen = Object.fromEntries(
      Object.entries(bilgi).filter(([ad, deger]) => deger !== eski[ad as keyof typeof bilgi]),
    ) as DefterBilgisiGovdesi;
    if (Object.keys(degisen).length === 0) {
      onKapat();
      return;
    }
    const yaz = karar ? defterlerApi.kararDefteriDuzelt : defterlerApi.evrakDefteriDuzelt;
    await yaz(eski.id, { ...degisen, ...ek });
    snackbar.success(DEFTER_DUZELTILDI);
    onKaydedildi(eski.id);
  };

  const kaydet = async (ek: GerekceEki) => {
    const yeni = karar
      ? await defterlerApi.kararDefteriKaydet({
          ...bilgi,
          last_no_before_program: sayi(sonNo),
          last_page_before_program: sayi(sonSayfa),
          ...ek,
        })
      : await gelenGidenApi.defterKaydet({
          ...bilgi,
          // Evrak defterinde 0 "önceden kayıt yok" demektir; sunucu onu boş alanla alır.
          last_no_before_program: sayi(sonNo) || null,
          ...ek,
        });
    snackbar.success(DEFTER_KAYDEDILDI);
    onKaydedildi(yeni.id);
  };

  return (
    <YazmaPenceresi
      baslik={defter ? DUGME_DUZELT : karar ? KARAR_PENCERESI_BASLIGI : DEFTER_PENCERESI_BASLIGI}
      dugme={defter ? DUGME_DUZELTMEYI_KAYDET : karar ? DUGME_KARAR_DEFTERI : DUGME_DEFTER}
      yedekHata={defter ? DEFTER_DUZELTILEMEDI : DEFTER_KAYDEDILEMEDI}
      baglam={
        defter
          ? "defterler.defter_bilgisi"
          : karar
            ? "defterler.karar_defteri"
            : "gelen_giden_evrak.defter"
      }
      onKapat={onKapat}
      dogrula={dogrula}
      onGonder={(ek) => (defter ? duzelt(defter, ek) : kaydet(ek))}
      ikon="menu_book"
    >
      <p className="text-body-medium text-on-surface-variant">
        {defter ? DUZELTME_ACIKLAMASI : karar ? KARAR_PENCERESI_ACIKLAMASI : DEFTER_ACIKLAMASI}
      </p>
      <div className="grid gap-3 sm:grid-cols-2">
        {/* En uzun makam adı yarım sütuna sığmaz. */}
        <Select
          className="sm:col-span-2"
          label={ALAN_TASDIK_MAKAMI}
          value={makam}
          placeholder="— yok —"
          onChange={(e) => setMakam(e.target.value as TasdikMakami | "")}
          options={(Object.keys(TASDIK_MAKAMI_TR) as TasdikMakami[]).map((m) => ({
            value: m,
            label: TASDIK_MAKAMI_TR[m],
          }))}
        />
        <TextField
          ref={tasdikGunuAlani}
          label={ALAN_TASDIK_GUNU}
          type="date"
          value={tasdikGunu}
          onChange={(e) => setTasdikGunu(e.target.value)}
          error={hatalar.tasdikGunu}
        />
        <TextField
          label={ALAN_TASDIK_NO}
          value={tasdikNo}
          maxLength={64}
          onChange={(e) => setTasdikNo(e.target.value)}
        />
        <SayiAlani
          etiket={ALAN_SAYFA_SAYISI}
          deger={sayfa}
          onDegis={setSayfa}
          hata={hatalar.sayfa}
        />
        {!defter && (
          <SayiAlani
            etiket={karar ? ALAN_SON_KARAR_NO : ALAN_SON_NO}
            deger={sonNo}
            onDegis={setSonNo}
            hata={hatalar.sonNo}
          />
        )}
        {!defter && karar && (
          <SayiAlani
            etiket={ALAN_ONCEKI_SON_SAYFA}
            deger={sonSayfa}
            onDegis={setSonSayfa}
            hata={hatalar.sonSayfa}
          />
        )}
        <TextField
          ref={acilisAlani}
          label={ALAN_ACILIS_GUNU}
          type="date"
          value={acilis}
          onChange={(e) => setAcilis(e.target.value)}
          error={hatalar.acilis}
        />
      </div>
    </YazmaPenceresi>
  );
}
