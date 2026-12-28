// Defterler ekranı (plan F3 §6.1; tasarım §5.2.8): karar defteri ve gelen-giden evrak defterinin tasdiki,
// numarası ve durumu. Okuma her role açıktır; karar defterini `karar_defteri_yazma` (sekreter), evrak
// defterini `evrak_kaydi` yazar: bu yüzden salt okur notu bölüm başınadır, ikisi de kapalıysa sayfa
// başında tektir. İki liste ayrı okunur; birinin hatası ötekini kapatmaz. Yalnız geçerli durum geçişi
// çizilir (`services/defterler.py`); iptalin öteki koşullarını sunucu söyler.

import { useCallback, useEffect, useRef, useState } from "react";
import { Link } from "react-router-dom";

import { formatDate, formatNumber, todayIso } from "../../lib/format";
import Button from "../../ui/Button";
import Card from "../../ui/Card";
import ErrorBand, { hataOku } from "../../ui/ErrorBand";
import type { SayfaHatasi } from "../../ui/ErrorBand";
import { SkeletonList } from "../../ui/Skeleton";
import { useSnackbar } from "../../ui/SnackbarProvider";
import TextField from "../../ui/TextField";
import { AtifliUyarilar } from "../birlik-donemi/BirlikDonemiPage";
import IptalPenceresi from "../gecis-kurulumu/IptalPenceresi";
import { gelenGidenApi } from "../gelen-giden-evrak/api";
import type { EvrakDefteri } from "../gelen-giden-evrak/api";
import {
  ALAN_SAYFA_SAYISI,
  ALAN_SON_NO,
  ALAN_TASDIK_GUNU,
  ALAN_TASDIK_MAKAMI,
  ALAN_TASDIK_NO,
  DEFTER_DURUMU_TR,
  DUGME_DEFTER,
  SIRADAKI_NO,
  TASDIK_MAKAMI_TR,
  kayitNo,
} from "../gelen-giden-evrak/metinler";
import { Bilgi, YazmaPenceresi } from "../genel-kurul/ortak";
import { SaltOkurNotu } from "../oturum/RolKapisi";
import { useYetki } from "../oturum/yetki";
import DefterPenceresi, { tarihYarimMi } from "./DefterPenceresi";
import { defterlerApi } from "./api";
import type { DefterDurumuGovdesi, KararDefteri } from "./api";
import {
  ALAN_ACILIS,
  ALAN_DURUM,
  ALAN_KAPANIS,
  ALAN_ONCEKI_SON_SAYFA,
  ALAN_SIRADAKI_KARAR_NO,
  ALAN_SON_KARAR_NO,
  ALAN_SON_YAZILI_SAYFA,
  ARSIV_BASLIGI,
  ARSIV_METNI,
  BAG_GELEN_GIDEN,
  BOLUM_ACIKLAMASI,
  BOLUM_BASLIGI,
  DEFTERLER_ACIKLAMASI,
  DEFTERLER_BASLIGI,
  DEFTERLER_OKUNAMADI_TR,
  DEFTER_IPTAL_BASLIGI,
  DEFTER_IPTAL_METNI,
  DEFTER_YOK_TR,
  DOLDU_BASLIGI,
  DOLDU_METNI,
  DUGME_ARSIV,
  DUGME_DOLDU,
  DUGME_DUZELT,
  DUGME_IPTAL,
  DUGME_KARAR_DEFTERI,
  DURUM_KAYDEDILDI,
  DURUM_KAYDEDILEMEDI,
  KAPANIS_YARDIMI,
  TARIH_YARIM,
  TASDIK_BASKA_MAKAM,
  TASDIK_DAYANAGI,
  TASDIK_EKSIK,
  TASDIK_MAKAMI,
  TASDIK_UYARISI_BASLIGI,
  defterAdi,
} from "./metinler";
import type { DefterTuru } from "./metinler";

type Defter = KararDefteri | EvrakDefteri;
type DefterIslemi = "duzelt" | DefterDurumuGovdesi["status"];

/** Defterin tasdik uyarısı (md. 23/2); uygunsa null. */
function tasdikUyarisi(tur: DefterTuru, defter: Defter): string | null {
  if (!defter.certified_by || defter.certified_on === null) return TASDIK_EKSIK;
  return defter.certified_by === TASDIK_MAKAMI[tur] ? null : TASDIK_BASKA_MAKAM[tur];
}

function sayiMetni(n: number | null): string {
  return n === null ? "—" : formatNumber(n);
}

/** Dolan ya da arşive kaldırılan defterin onayı (gerekçe istemez: yarım metin bağlamı yoktur). */
function DurumPenceresi({
  hedef,
  onGonder,
  onKapat,
}: {
  hedef: "DOLDU" | "ARSIVDE";
  onGonder: (govde: DefterDurumuGovdesi) => Promise<void>;
  onKapat: () => void;
}) {
  const [gun, setGun] = useState(todayIso());
  const [hata, setHata] = useState<string | undefined>(undefined);
  const alan = useRef<HTMLInputElement>(null);
  const doldu = hedef === "DOLDU";
  return (
    <YazmaPenceresi
      baslik={doldu ? DOLDU_BASLIGI : ARSIV_BASLIGI}
      dugme={doldu ? DUGME_DOLDU : DUGME_ARSIV}
      yedekHata={DURUM_KAYDEDILEMEDI}
      baglam=""
      onKapat={onKapat}
      dogrula={() => {
        const yarim = doldu && tarihYarimMi(alan);
        setHata(yarim ? TARIH_YARIM : undefined);
        return !yarim;
      }}
      onGonder={() =>
        onGonder(doldu ? { status: hedef, closed_on: gun || null } : { status: hedef })
      }
      ikon="check"
    >
      <p className="text-body-medium text-on-surface">{doldu ? DOLDU_METNI : ARSIV_METNI}</p>
      {doldu && (
        <TextField
          ref={alan}
          label={ALAN_KAPANIS}
          type="date"
          value={gun}
          onChange={(e) => setGun(e.target.value)}
          helperText={KAPANIS_YARDIMI}
          error={hata}
        />
      )}
    </YazmaPenceresi>
  );
}

function DefterKarti({
  tur,
  defter,
  yazabilir,
  onIslem,
}: {
  tur: DefterTuru;
  defter: Defter;
  yazabilir: boolean;
  onIslem: (islem: DefterIslemi) => void;
}) {
  const karar = tur === "karar";
  const ad = defterAdi(defter.opened_on ? formatDate(defter.opened_on) : null);
  const iptal = defter.status === "IPTAL";
  const uyari = iptal ? null : tasdikUyarisi(tur, defter);
  const dugme = (etiket: string, ikon: string, islem: DefterIslemi) => (
    <Button
      variant="outlined"
      icon={ikon}
      aria-label={`${etiket}: ${ad}`}
      onClick={() => onIslem(islem)}
    >
      {etiket}
    </Button>
  );
  return (
    <li>
      <Card elevation={0} className="space-y-4 p-[var(--od-panel-padding)]">
        <h3 className="text-title-small text-on-surface">{ad}</h3>
        {uyari && (
          <AtifliUyarilar
            baslik={`${TASDIK_UYARISI_BASLIGI}: ${ad}`}
            uyarilar={[{ metin: uyari, atif: TASDIK_DAYANAGI, durum: "uyari" }]}
          />
        )}
        <dl className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
          <Bilgi etiket={ALAN_DURUM}>{DEFTER_DURUMU_TR[defter.status] ?? defter.status}</Bilgi>
          <Bilgi etiket={ALAN_TASDIK_MAKAMI}>
            {defter.certified_by ? TASDIK_MAKAMI_TR[defter.certified_by] : "—"}
          </Bilgi>
          <Bilgi etiket={ALAN_TASDIK_GUNU}>{formatDate(defter.certified_on)}</Bilgi>
          <Bilgi etiket={ALAN_TASDIK_NO}>{defter.certification_no || "—"}</Bilgi>
          <Bilgi etiket={ALAN_ACILIS}>{formatDate(defter.opened_on)}</Bilgi>
          <Bilgi etiket={ALAN_KAPANIS}>{formatDate(defter.closed_on)}</Bilgi>
          <Bilgi etiket={ALAN_SAYFA_SAYISI}>{sayiMetni(defter.page_count)}</Bilgi>
          {defter.status === "KULLANIMDA" && (
            <Bilgi etiket={karar ? ALAN_SIRADAKI_KARAR_NO : SIRADAKI_NO}>
              {karar ? defter.siradaki_no : kayitNo(new Date().getFullYear(), defter.siradaki_no)}
            </Bilgi>
          )}
          {"son_sayfa" in defter && !iptal && (
            <Bilgi etiket={ALAN_SON_YAZILI_SAYFA}>{sayiMetni(defter.son_sayfa)}</Bilgi>
          )}
          <Bilgi etiket={karar ? ALAN_SON_KARAR_NO : ALAN_SON_NO}>
            {defter.last_no_before_program ?? "—"}
          </Bilgi>
          {"last_page_before_program" in defter && (
            <Bilgi etiket={ALAN_ONCEKI_SON_SAYFA}>
              {sayiMetni(defter.last_page_before_program)}
            </Bilgi>
          )}
        </dl>
        {yazabilir && !iptal && (
          <div className="flex flex-wrap justify-end gap-2">
            {dugme(DUGME_DUZELT, "edit", "duzelt")}
            {defter.status === "KULLANIMDA" && dugme(DUGME_IPTAL, "block", "IPTAL")}
            {defter.status === "KULLANIMDA" && dugme(DUGME_DOLDU, "check", "DOLDU")}
            {defter.status === "DOLDU" && dugme(DUGME_ARSIV, "inventory_2", "ARSIVDE")}
          </div>
        )}
      </Card>
    </li>
  );
}

function DefterBolumu({
  tur,
  yazabilir,
  saltOkurNotu,
}: {
  tur: DefterTuru;
  yazabilir: boolean;
  saltOkurNotu: boolean;
}) {
  const snackbar = useSnackbar();
  const [defterler, setDefterler] = useState<Defter[] | null>(null);
  const [hata, setHata] = useState<SayfaHatasi | null>(null);
  const [yenile, setYenile] = useState(0);
  const [yeni, setYeni] = useState(false);
  const [secim, setSecim] = useState<{ islem: DefterIslemi; defter: Defter } | null>(null);

  useEffect(() => {
    let iptal = false;
    const istek: Promise<{ defterler: Defter[] }> =
      tur === "karar" ? defterlerApi.kararDefterleri() : gelenGidenApi.defterler();
    istek
      .then((d) => {
        if (iptal) return;
        setDefterler(d.defterler);
        setHata(null);
      })
      .catch((e: unknown) => {
        if (!iptal) setHata(hataOku(e, DEFTERLER_OKUNAMADI_TR[tur]));
      });
    return () => {
      iptal = true;
    };
  }, [tur, yenile]);

  const kapat = useCallback(() => {
    setYeni(false);
    setSecim(null);
  }, []);
  const bitti = () => {
    kapat();
    setYenile((y) => y + 1);
  };
  const durumYaz = async (defter: Defter, govde: DefterDurumuGovdesi) => {
    const yaz = tur === "karar" ? defterlerApi.kararDefteriDurumu : defterlerApi.evrakDefteriDurumu;
    await yaz(defter.id, govde);
    snackbar.success(DURUM_KAYDEDILDI);
    bitti();
  };

  const baslikId = `defterler-${tur}`;
  return (
    <section aria-labelledby={baslikId} className="space-y-3">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div className="min-w-0 space-y-1">
          <h2 id={baslikId} className="text-title-medium text-on-surface">
            {BOLUM_BASLIGI[tur]}
          </h2>
          <p className="text-body-medium text-on-surface-variant">{BOLUM_ACIKLAMASI[tur]}</p>
          {tur === "evrak" && (
            <Link
              to="/gelen-giden-evrak"
              className="inline-flex text-label-large text-primary underline underline-offset-2"
            >
              {BAG_GELEN_GIDEN}
            </Link>
          )}
        </div>
        {yazabilir && defterler !== null && (
          <Button icon="menu_book" onClick={() => setYeni(true)}>
            {tur === "karar" ? DUGME_KARAR_DEFTERI : DUGME_DEFTER}
          </Button>
        )}
      </div>
      {saltOkurNotu && <SaltOkurNotu />}
      {hata && <ErrorBand hata={hata} />}
      {defterler === null ? (
        !hata && <SkeletonList rows={2} />
      ) : defterler.length === 0 ? (
        <p className="text-body-medium text-on-surface-variant">{DEFTER_YOK_TR[tur]}</p>
      ) : (
        <ul aria-labelledby={baslikId} className="space-y-3">
          {defterler.map((d) => (
            <DefterKarti
              key={d.id}
              tur={tur}
              defter={d}
              yazabilir={yazabilir}
              onIslem={(islem) => setSecim({ islem, defter: d })}
            />
          ))}
        </ul>
      )}

      {yeni && <DefterPenceresi tur={tur} onKapat={kapat} onKaydedildi={bitti} />}
      {secim?.islem === "duzelt" && (
        <DefterPenceresi tur={tur} defter={secim.defter} onKapat={kapat} onKaydedildi={bitti} />
      )}
      {(secim?.islem === "DOLDU" || secim?.islem === "ARSIVDE") && (
        <DurumPenceresi
          hedef={secim.islem}
          onKapat={kapat}
          onGonder={(govde) => durumYaz(secim.defter, govde)}
        />
      )}
      {secim?.islem === "IPTAL" && (
        <IptalPenceresi
          baslik={DEFTER_IPTAL_BASLIGI}
          metin={DEFTER_IPTAL_METNI}
          yedekHata={DURUM_KAYDEDILEMEDI}
          onKapat={kapat}
          onIptal={(gerekce) => durumYaz(secim.defter, { status: "IPTAL", cancel_reason: gerekce })}
        />
      )}
    </section>
  );
}

export default function DefterlerPage() {
  const yetki = useYetki();
  const kararYazar = yetki.acik("karar_defteri_yazma");
  const evrakYazar = yetki.acik("evrak_kaydi");
  const hazir = yetki.durum === "hazir";
  const hicYazamaz = !kararYazar && !evrakYazar;
  return (
    <div className="mx-auto max-w-5xl space-y-[var(--od-page-gap)]">
      <div className="od-page-header">
        <div>
          <h1 className="od-page-title">{DEFTERLER_BASLIGI}</h1>
          <p className="od-page-description">{DEFTERLER_ACIKLAMASI}</p>
        </div>
      </div>
      {hazir && hicYazamaz && <SaltOkurNotu />}
      <DefterBolumu
        tur="karar"
        yazabilir={kararYazar}
        saltOkurNotu={hazir && !kararYazar && !hicYazamaz}
      />
      <DefterBolumu
        tur="evrak"
        yazabilir={evrakYazar}
        saltOkurNotu={hazir && !evrakYazar && !hicYazamaz}
      />
    </div>
  );
}
