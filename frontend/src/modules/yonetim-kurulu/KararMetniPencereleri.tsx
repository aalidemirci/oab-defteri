// Karar metninin pencereleri (plan F3 F3a-3): taslak, düzeltme kararının taslağı ve deftere işlenmemiş
// kararın metni ile oylarının düzeltilmesi. Karar deftere el ile yazılır; buradaki metin taslaktır. Bu
// pencereler gerekçe istemez; yarım metin kaydını metnin kendisi kullanır (`yarimMetin.ts`).

import { useCallback, useEffect, useState } from "react";

import { formatDateTime } from "../../lib/format";
import Button from "../../ui/Button";
import ErrorBand, { hataOku } from "../../ui/ErrorBand";
import type { SayfaHatasi } from "../../ui/ErrorBand";
import Select from "../../ui/Select";
import { useSnackbar } from "../../ui/SnackbarProvider";
import { MetinAlani } from "../genel-kurul/Pencereler";
import { YazmaPenceresi } from "../genel-kurul/ortak";
import { ykToplantiApi } from "./api";
import type { Karar, KararDuzeltmeGovdesi, KararTuru, YkToplantisi } from "./api";
import { OyAlanlari, metne, sayi, turSecenekleri, yazilabilirTurler } from "./kararAlanlari";
import type { PencereProps } from "./kararAlanlari";
import { useKapatmaSorusu } from "./kapatmaSorusu";
import * as M from "./metinler";
import { useYarimKararMetni } from "./yarimMetin";
import type { YarimMetinDurumu } from "./yarimMetin";

/** Karar metninin alan sınırı (teknik sınır; sunucunun alanı). Alan yazılanı kesmez, uzunluğu söyler. */
export const KARAR_METNI_UST = 4000;

const metinHatasi = (metin: string): string | undefined =>
  metin.trim().length > KARAR_METNI_UST
    ? M.metinUzunMetni(KARAR_METNI_UST, metin.trim().length)
    : undefined;

function KararMetniAlani({
  metin,
  onDegis,
  yarim,
  degisti,
  yardim,
}: {
  metin: string;
  onDegis: (metin: string) => void;
  yarim: YarimMetinDurumu;
  /** Alan ilk hâlinden farklı mı? (Yarım metin o zaman sona eklenir, yazılanı ezmez.) */
  degisti: boolean;
  yardim?: string;
}) {
  const hata = metinHatasi(metin);
  const yaz = (yeni: string) => {
    onDegis(yeni);
    yarim.degisti(yeni);
  };
  return (
    <>
      {yarim.teklif !== null && (
        <section
          aria-label={M.YARIM_METIN_BASLIGI}
          className="space-y-2 rounded-shape-sm bg-secondary-container px-4 py-3 text-on-secondary-container"
        >
          <p className="text-label-large">{M.YARIM_METIN_BASLIGI}</p>
          <p className="text-body-small">{M.YARIM_METIN_ACIKLAMASI}</p>
          <p className="max-h-32 overflow-y-auto whitespace-pre-wrap break-words text-body-medium scrollbar-thin">
            {yarim.teklif}
          </p>
          <div className="flex flex-wrap gap-2">
            <Button
              variant="tonal"
              onClick={() => {
                const eski = yarim.teklif ?? "";
                yarim.kullan();
                yaz(degisti && metin.trim() ? `${metin}\n${eski}` : eski);
              }}
            >
              {M.DUGME_YARIM_KULLAN}
            </Button>
            <Button variant="text" onClick={yarim.sil}>
              {M.DUGME_YARIM_SIL}
            </Button>
          </div>
        </section>
      )}
      <div>
        <label
          htmlFor="yk-karar-metni"
          className="mb-1.5 block text-label-medium font-semibold text-on-surface-variant"
        >
          {M.ALAN_KARAR_METNI}
        </label>
        <textarea
          id="yk-karar-metni"
          rows={8}
          value={metin}
          onChange={(e) => yaz(e.target.value)}
          aria-invalid={hata ? true : undefined}
          aria-describedby="yk-karar-metni-aciklama"
          className="block w-full rounded-shape-xs border border-outline bg-surface px-3 py-2 text-body-medium text-on-surface outline-none focus:border-primary focus-visible:ring-2 focus-visible:ring-primary"
        />
        <div id="yk-karar-metni-aciklama" className="mt-1 space-y-1 text-body-small">
          {hata && (
            <p role="alert" className="text-error">
              {hata}
            </p>
          )}
          {yarim.sigmiyor && (
            <p role="status" className="text-on-surface">
              {M.YARIM_METIN_SIGMIYOR}
            </p>
          )}
          {yardim && <p>{yardim}</p>}
        </div>
      </div>
    </>
  );
}

/** Metin penceresinin ortak durumu: metin, yarım metin kaydı ve kapatma sorusu. `digerDegisti`: karar
 * metninden başka alanda (oylar, muhalefet şerhi) kaydedilmemiş değişiklik var. */
function useKararMetni(ilk: string, onKapat: () => void, digerDegisti = false) {
  const [metin, setMetin] = useState(ilk);
  const yarim = useYarimKararMetni();
  const { bitir } = yarim;
  const kapat = useCallback(() => {
    bitir();
    onKapat();
  }, [bitir, onKapat]);
  const degisti = metin !== ilk;
  const soru = useKapatmaSorusu(digerDegisti || (degisti && metin.trim() !== ""), kapat);
  return { metin, setMetin, yarim, kapat, degisti, soru };
}

/** Toplantıya karar taslağı. */
export function TaslakPenceresi({
  toplanti,
  onKapat,
  onKaydedildi,
}: PencereProps & { toplanti: YkToplantisi }) {
  const snackbar = useSnackbar();
  const { metin, setMetin, yarim, degisti, soru } = useKararMetni("", onKapat);
  const [tur, setTur] = useState<KararTuru>("OLAGAN");

  return (
    <YazmaPenceresi
      genis
      baslik={M.TASLAK_PENCERESI_BASLIGI}
      dugme={M.DUGME_KAYDET}
      yedekHata={M.TASLAK_EKLENEMEDI}
      baglam=""
      onKapat={soru.iste}
      dogrula={() => metinHatasi(metin) === undefined}
      onGonder={async () => {
        soru.kaldir();
        const yanit = await ykToplantiApi.taslakEkle(toplanti.id, {
          kind: tur,
          text: metin.trim(),
        });
        yarim.bitir();
        snackbar.success(M.TASLAK_EKLENDI);
        onKaydedildi(yanit);
      }}
    >
      {soru.bant}
      <p>{M.TASLAK_PENCERESI_ACIKLAMASI}</p>
      <Select
        className="max-w-md"
        label={M.ALAN_KARAR_TURU}
        value={tur}
        onChange={(e) => setTur(e.target.value as KararTuru)}
        options={turSecenekleri(yazilabilirTurler(toplanti.kind === "GOREV_BOLUMU"))}
      />
      <KararMetniAlani metin={metin} onDegis={setMetin} yarim={yarim} degisti={degisti} />
    </YazmaPenceresi>
  );
}

/** Defterde yazılı kararı düzelten yeni kararın taslağı: açık dönemin seçilen toplantısına yazılır. */
export function DuzeltmeKarariPenceresi({
  karar,
  acikDonem,
  onKapat,
  onKaydedildi,
}: PencereProps & { karar: Karar; acikDonem: number }) {
  const snackbar = useSnackbar();
  const { metin, setMetin, yarim, degisti, soru } = useKararMetni("", onKapat);
  const [toplantilar, setToplantilar] = useState<YkToplantisi[] | null>(null);
  const [okumaHatasi, setOkumaHatasi] = useState<SayfaHatasi | null>(null);
  const [toplanti, setToplanti] = useState("");
  const [toplantiHatasi, setToplantiHatasi] = useState<string | undefined>(undefined);
  const [tur, setTur] = useState<KararTuru>(karar.kind);

  useEffect(() => {
    let iptal = false;
    ykToplantiApi
      .liste(acikDonem)
      .then((l) => {
        if (iptal) return;
        setToplantilar(
          l.toplantilar.filter((t) => t.status === "PLANLANDI" || t.status === "YAPILDI"),
        );
      })
      .catch((e: unknown) => {
        if (!iptal) setOkumaHatasi(hataOku(e, M.TOPLANTILAR_OKUNAMADI));
      });
    return () => {
      iptal = true;
    };
  }, [acikDonem]);

  return (
    <YazmaPenceresi
      genis
      baslik={M.DUZELTME_PENCERESI_BASLIGI}
      dugme={M.DUGME_KAYDET}
      yedekHata={M.TASLAK_EKLENEMEDI}
      baglam=""
      onKapat={soru.iste}
      dogrula={() => {
        setToplantiHatasi(toplanti ? undefined : M.DUZELTME_TOPLANTISI_SECIN);
        return toplanti !== "" && metinHatasi(metin) === undefined;
      }}
      onGonder={async () => {
        soru.kaldir();
        const yanit = await ykToplantiApi.taslakEkle(Number(toplanti), {
          kind: tur,
          text: metin.trim(),
          amends: karar.id,
        });
        yarim.bitir();
        snackbar.success(M.TASLAK_EKLENDI);
        onKaydedildi(yanit);
      }}
    >
      {soru.bant}
      {okumaHatasi && <ErrorBand hata={okumaHatasi} />}
      <p>{M.DUZELTME_PENCERESI_ACIKLAMASI}</p>
      <p className="text-on-surface">{M.duzelttigiMetni(karar.decision_no)}</p>
      {toplantilar?.length === 0 && <p role="alert">{M.DUZELTME_TOPLANTISI_YOK}</p>}
      <div className="grid gap-4 sm:grid-cols-2">
        <Select
          label={M.ALAN_DUZELTME_TOPLANTISI}
          required
          placeholder={M.SECIN}
          value={toplanti}
          error={toplantiHatasi}
          onChange={(e) => {
            setToplanti(e.target.value);
            setToplantiHatasi(undefined);
          }}
          options={(toplantilar ?? []).map((t) => ({
            value: String(t.id),
            label: M.toplantiAdi(t.meeting_no, t.kind, formatDateTime(t.held_at ?? t.scheduled_at)),
          }))}
        />
        <Select
          label={M.ALAN_KARAR_TURU}
          value={tur}
          onChange={(e) => setTur(e.target.value as KararTuru)}
          options={turSecenekleri(yazilabilirTurler(karar.kind === "GOREV_BOLUMU"))}
        />
      </div>
      <KararMetniAlani metin={metin} onDegis={setMetin} yarim={yarim} degisti={degisti} />
    </YazmaPenceresi>
  );
}

/** Deftere işlenmemiş kararın metni; kabul edilmişse oyları ve muhalefet şerhi de. Yalnız değişen gider. */
export function KararDuzeltPenceresi({
  karar,
  onKapat,
  onKaydedildi,
}: PencereProps & { karar: Karar }) {
  const snackbar = useSnackbar();
  const oylu = karar.status === "KABUL_EDILDI";
  const ilkMetin = karar.text ?? "";
  const ilkSerh = karar.dissent ?? "";
  const [kabul, setKabul] = useState(metne(karar.votes_for));
  const [ret, setRet] = useState(metne(karar.votes_against));
  const [serh, setSerh] = useState(ilkSerh);
  const { metin, setMetin, yarim, kapat, degisti, soru } = useKararMetni(
    ilkMetin,
    onKapat,
    kabul !== metne(karar.votes_for) || ret !== metne(karar.votes_against) || serh !== ilkSerh,
  );
  const [denetlendi, setDenetlendi] = useState(false);

  const govde = (): KararDuzeltmeGovdesi => {
    const g: KararDuzeltmeGovdesi = {};
    if (metin.trim() !== ilkMetin.trim()) g.text = metin.trim();
    if (oylu) {
      const k = sayi(kabul);
      const r = sayi(ret);
      if (k !== null && k !== karar.votes_for) g.votes_for = k;
      if (r !== null && r !== karar.votes_against) g.votes_against = r;
      if (serh.trim() !== ilkSerh.trim()) g.dissent = serh.trim();
    }
    return g;
  };

  return (
    <YazmaPenceresi
      genis
      baslik={M.KARAR_DUZELT_BASLIGI}
      dugme={M.DUGME_KAYDET}
      yedekHata={M.KARAR_DUZELTILEMEDI}
      baglam=""
      onKapat={soru.iste}
      dogrula={() => {
        setDenetlendi(true);
        if (metinHatasi(metin) !== undefined) return false;
        return !oylu || (sayi(kabul) !== null && sayi(ret) !== null);
      }}
      onGonder={async () => {
        soru.kaldir();
        const g = govde();
        if (Object.keys(g).length === 0) {
          kapat();
          return;
        }
        const yanit = await ykToplantiApi.kararDuzelt(karar.id, g);
        yarim.bitir();
        snackbar.success(M.KARAR_DUZELTILDI);
        onKaydedildi(yanit);
      }}
    >
      {soru.bant}
      <KararMetniAlani
        metin={metin}
        onDegis={setMetin}
        yarim={yarim}
        degisti={degisti}
        yardim={karar.text === null ? M.METIN_OKUNAMADI_YARDIMI : undefined}
      />
      {oylu && (
        <>
          <OyAlanlari
            kabul={kabul}
            ret={ret}
            setKabul={setKabul}
            setRet={setRet}
            denetlendi={denetlendi}
          />
          <MetinAlani
            id="yk-muhalefet"
            etiket={M.ALAN_MUHALEFET}
            deger={serh}
            onDegis={setSerh}
            yardim={karar.dissent === null ? M.METIN_OKUNAMADI_YARDIMI : M.MUHALEFET_YARDIMI}
          />
        </>
      )}
    </YazmaPenceresi>
  );
}
