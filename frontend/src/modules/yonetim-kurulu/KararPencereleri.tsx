// Kararın sonucu, taslağın iptali ve defterdeki kaydı (plan F3 F3a-3): deftere işleme, defter bilgisinin
// düzeltilmesi, defterde sakat karar, sayfa fotoğrafı. Yeter sayı, noter tasdiki ve sıra no denetimi
// sunucudadır; sapmada gerekçe kutusu açılır. Sıra no ve sayfa sunucunun önerisiyle dolar, değiştirilir.

import { useCallback, useEffect, useRef, useState } from "react";
import { Link } from "react-router-dom";

import { formatDate } from "../../lib/format";
import ErrorBand, { hataOku } from "../../ui/ErrorBand";
import type { SayfaHatasi } from "../../ui/ErrorBand";
import Select from "../../ui/Select";
import { useSnackbar } from "../../ui/SnackbarProvider";
import { defterlerApi } from "../defterler/api";
import type { KararDefteri } from "../defterler/api";
import { DEFTER_DURUMU_TR } from "../gelen-giden-evrak/metinler";
import { MetinAlani } from "../genel-kurul/Pencereler";
import { SayiAlani, YazmaPenceresi } from "../genel-kurul/ortak";
import { ykToplantiApi } from "./api";
import type { DefterYeriGovdesi, Karar, KararSonucuGovdesi, KararTuru, YkToplantisi } from "./api";
import { OyAlanlari, TUM_TURLER, metne, sayi, turSecenekleri } from "./kararAlanlari";
import type { PencereProps } from "./kararAlanlari";
import { useKapatmaSorusu } from "./kapatmaSorusu";
import * as M from "./metinler";

/** Sakat karar açıklamasının alan sınırı (teknik sınır; sunucunun alanı). */
const ACIKLAMA_UST = 1000;

export function KararSonucuPenceresi({
  karar,
  katilan,
  onKapat,
  onKaydedildi,
}: PencereProps & { karar: Karar; katilan: number | null }) {
  const snackbar = useSnackbar();
  const [kabul, setKabul] = useState("");
  const [ret, setRet] = useState("");
  const [sonuc, setSonuc] = useState<KararSonucuGovdesi["status"] | "">("");
  const [serh, setSerh] = useState("");
  const [denetlendi, setDenetlendi] = useState(false);
  const soru = useKapatmaSorusu(serh.trim() !== "", onKapat);

  return (
    <YazmaPenceresi
      baslik={M.KARAR_SONUCU_BASLIGI}
      dugme={M.DUGME_KAYDET}
      yedekHata={M.KARAR_SONUCU_KAYDEDILEMEDI}
      baglam="yonetim_kurulu.karar_sonucu"
      onKapat={soru.iste}
      dogrula={() => {
        setDenetlendi(true);
        return sayi(kabul) !== null && sayi(ret) !== null && sonuc !== "";
      }}
      onGonder={async (ek) => {
        const k = sayi(kabul);
        const r = sayi(ret);
        if (k === null || r === null || sonuc === "") return;
        soru.kaldir();
        const yanit = await ykToplantiApi.kararSonucu(karar.id, {
          status: sonuc,
          votes_for: k,
          votes_against: r,
          dissent: serh.trim(),
          ...ek,
        });
        snackbar.success(M.KARAR_SONUCU_KAYDEDILDI);
        onKaydedildi(yanit);
      }}
    >
      {soru.bant}
      <p>{M.KARAR_SONUCU_ACIKLAMASI}</p>
      {katilan !== null && <p className="text-on-surface">{M.katilanMetni(katilan)}</p>}
      <OyAlanlari
        kabul={kabul}
        ret={ret}
        setKabul={setKabul}
        setRet={setRet}
        denetlendi={denetlendi}
      />
      <Select
        label={M.ALAN_KARAR_SONUCU}
        required
        placeholder={M.SECIN}
        value={sonuc}
        error={denetlendi && sonuc === "" ? M.SONUC_SECIN : undefined}
        onChange={(e) => setSonuc(e.target.value as KararSonucuGovdesi["status"] | "")}
        options={[
          { value: "KABUL_EDILDI", label: M.KARAR_DURUMU_TR.KABUL_EDILDI },
          { value: "REDDEDILDI", label: M.KARAR_DURUMU_TR.REDDEDILDI },
        ]}
      />
      <MetinAlani
        id="yk-muhalefet"
        etiket={M.ALAN_MUHALEFET}
        deger={serh}
        onDegis={setSerh}
        yardim={M.MUHALEFET_YARDIMI}
      />
    </YazmaPenceresi>
  );
}

export function TaslakIptalPenceresi({
  karar,
  onKapat,
  onKaydedildi,
}: PencereProps & { karar: Karar }) {
  const snackbar = useSnackbar();
  return (
    <YazmaPenceresi
      baslik={M.TASLAK_IPTAL_BASLIGI}
      dugme={M.DUGME_TASLAK_IPTAL}
      ikon="block"
      yedekHata={M.TASLAK_IPTAL_EDILEMEDI}
      baglam="yonetim_kurulu.karar_iptali"
      onKapat={onKapat}
      onGonder={async (ek) => {
        const yanit = await ykToplantiApi.kararIptal(karar.id, ek);
        snackbar.success(M.TASLAK_IPTAL_EDILDI);
        onKaydedildi(yanit);
      }}
    >
      <p>{M.TASLAK_IPTAL_METNI}</p>
    </YazmaPenceresi>
  );
}

interface DefterYeri {
  defterler: KararDefteri[] | null;
  hata: SayfaHatasi | null;
  defter: string;
  no: string;
  sayfa: string;
  denetlendi: boolean;
  setDefter: (v: string) => void;
  setNo: (v: string) => void;
  setSayfa: (v: string) => void;
  dogrula: () => boolean;
  govde: () => DefterYeriGovdesi | null;
}

/** Karar defteri, sıra no ve sayfa: kayıtlı yer verilmezse sunucunun önerisiyle dolar; defter değişince
 * kullanıcının dokunmadığı alanlar yeni defterin önerisini alır. */
function useDefterYeri(kayitli?: Karar): DefterYeri {
  const [defterler, setDefterler] = useState<KararDefteri[] | null>(null);
  const [hata, setHata] = useState<SayfaHatasi | null>(null);
  const [defter, setDefter] = useState(metne(kayitli?.book ?? null));
  const [no, setNo] = useState(metne(kayitli?.decision_no ?? null));
  const [sayfa, setSayfa] = useState(metne(kayitli?.page_no ?? null));
  const [denetlendi, setDenetlendi] = useState(false);
  const kayitliMi = kayitli !== undefined;
  const dokunuldu = useRef({ no: kayitliMi, sayfa: kayitliMi });

  const oner = useCallback((d: KararDefteri | undefined) => {
    if (!dokunuldu.current.no) setNo(metne(d?.siradaki_no ?? null));
    if (!dokunuldu.current.sayfa) setSayfa(metne(d?.son_sayfa ?? null));
  }, []);

  useEffect(() => {
    let iptal = false;
    defterlerApi
      .kararDefterleri()
      .then((l) => {
        if (iptal) return;
        setDefterler(l.defterler);
        if (kayitliMi) return;
        setDefter(metne(l.varsayilan));
        oner(l.defterler.find((d) => d.id === l.varsayilan));
      })
      .catch((e: unknown) => {
        if (!iptal) setHata(hataOku(e, M.DEFTERLER_OKUNAMADI));
      });
    return () => {
      iptal = true;
    };
  }, [kayitliMi, oner]);

  const govde = (): DefterYeriGovdesi | null => {
    const n = sayi(no);
    const s = sayi(sayfa);
    if (defter === "" || n === null || s === null) return null;
    return { defter: Number(defter), decision_no: n, page_no: s };
  };
  return {
    defterler,
    hata,
    defter,
    no,
    sayfa,
    denetlendi,
    setDefter: (v) => {
      setDefter(v);
      oner(defterler?.find((d) => String(d.id) === v));
    },
    setNo: (v) => {
      dokunuldu.current.no = true;
      setNo(v);
    },
    setSayfa: (v) => {
      dokunuldu.current.sayfa = true;
      setSayfa(v);
    },
    dogrula: () => {
      setDenetlendi(true);
      return govde() !== null;
    },
    govde,
  };
}

function DefterYeriAlanlari({ yer }: { yer: DefterYeri }) {
  const secenekler = (yer.defterler ?? []).filter(
    (d) => d.status !== "IPTAL" || String(d.id) === yer.defter,
  );
  return (
    <>
      {yer.hata && <ErrorBand hata={yer.hata} />}
      {yer.defterler !== null && secenekler.length === 0 && (
        <div role="alert" className="space-y-1">
          <p>{M.DEFTER_YOK}</p>
          <Link
            to="/birlik-donemi/defterler"
            className="inline-flex text-label-large text-primary underline underline-offset-2"
          >
            {M.DEFTERLER_AC}
          </Link>
        </div>
      )}
      <Select
        label={M.ALAN_DEFTER}
        required
        placeholder={M.SECIN}
        value={yer.defter}
        error={yer.denetlendi && yer.defter === "" ? M.DEFTER_SECIN : undefined}
        onChange={(e) => yer.setDefter(e.target.value)}
        options={secenekler.map((d) => ({
          value: String(d.id),
          label: M.defterSecenegi(
            DEFTER_DURUMU_TR[d.status] ?? d.status,
            d.opened_on ? formatDate(d.opened_on) : null,
            d.siradaki_no,
          ),
        }))}
      />
      <div className="grid gap-4 sm:grid-cols-2">
        <SayiAlani
          etiket={M.ALAN_SIRA_NO}
          zorunlu
          deger={yer.no}
          onDegis={yer.setNo}
          hata={yer.denetlendi && sayi(yer.no) === null ? M.SIRA_GEREKLI : undefined}
        />
        <SayiAlani
          etiket={M.ALAN_SAYFA}
          zorunlu
          deger={yer.sayfa}
          onDegis={yer.setSayfa}
          hata={yer.denetlendi && sayi(yer.sayfa) === null ? M.SAYFA_GEREKLI : undefined}
        />
      </div>
    </>
  );
}

/** "Deftere işlendi" işareti ya da (karar defterdeyse) defter bilgisinin düzeltilmesi. */
export function DefterYeriPenceresi({
  karar,
  onKapat,
  onKaydedildi,
}: PencereProps & { karar: Karar }) {
  const snackbar = useSnackbar();
  const duzeltme = karar.status !== "KABUL_EDILDI";
  const yer = useDefterYeri(duzeltme ? karar : undefined);
  return (
    <YazmaPenceresi
      baslik={duzeltme ? M.YER_DUZELTME_BASLIGI : M.ISLEME_BASLIGI}
      dugme={M.DUGME_KAYDET}
      yedekHata={duzeltme ? M.YER_DUZELTILEMEDI : M.ISLENEMEDI}
      baglam={duzeltme ? "yonetim_kurulu.defter_yeri" : "yonetim_kurulu.deftere_isleme"}
      onKapat={onKapat}
      dogrula={yer.dogrula}
      onGonder={async (ek) => {
        const govde = yer.govde();
        if (govde === null) return;
        const yanit = await (duzeltme
          ? ykToplantiApi.defterYeriniDuzelt(karar.id, { ...govde, ...ek })
          : ykToplantiApi.deftereIsle(karar.id, { ...govde, ...ek }));
        snackbar.success(duzeltme ? M.YER_DUZELTILDI : M.ISLENDI);
        onKaydedildi(yanit);
      }}
    >
      <p>{duzeltme ? M.YER_DUZELTME_ACIKLAMASI : M.ISLEME_ACIKLAMASI}</p>
      <DefterYeriAlanlari yer={yer} />
    </YazmaPenceresi>
  );
}

/** Defterde fiilen yazılı, yeter sayısı bulunmamış karar. */
export function SakatKararPenceresi({
  toplanti,
  onKapat,
  onKaydedildi,
}: PencereProps & { toplanti: YkToplantisi }) {
  const snackbar = useSnackbar();
  const yer = useDefterYeri();
  const [tur, setTur] = useState<KararTuru>("OLAGAN");
  const [kabul, setKabul] = useState("");
  const [ret, setRet] = useState("");
  const [aciklama, setAciklama] = useState("");
  const uzunluk = aciklama.trim().length;

  return (
    <YazmaPenceresi
      genis
      baslik={M.SAKAT_BASLIGI}
      dugme={M.DUGME_KAYDET}
      yedekHata={M.SAKAT_KAYDEDILEMEDI}
      baglam="yonetim_kurulu.sakat_karar"
      onKapat={onKapat}
      dogrula={() =>
        yer.dogrula() &&
        sayi(kabul) !== null &&
        sayi(ret) !== null &&
        uzunluk > 0 &&
        uzunluk <= ACIKLAMA_UST
      }
      onGonder={async (ek) => {
        const govde = yer.govde();
        const k = sayi(kabul);
        const r = sayi(ret);
        if (govde === null || k === null || r === null) return;
        const yanit = await ykToplantiApi.sakatKarar(toplanti.id, {
          kind: tur,
          votes_for: k,
          votes_against: r,
          aciklama: aciklama.trim(),
          ...govde,
          ...ek,
        });
        snackbar.success(M.SAKAT_KAYDEDILDI);
        onKaydedildi(yanit);
      }}
    >
      <p>{M.SAKAT_ACIKLAMASI}</p>
      <Select
        className="max-w-md"
        label={M.ALAN_KARAR_TURU}
        value={tur}
        onChange={(e) => setTur(e.target.value as KararTuru)}
        options={turSecenekleri(TUM_TURLER)}
      />
      <OyAlanlari
        kabul={kabul}
        ret={ret}
        setKabul={setKabul}
        setRet={setRet}
        denetlendi={yer.denetlendi}
      />
      <DefterYeriAlanlari yer={yer} />
      <MetinAlani
        id="yk-sakat-aciklama"
        etiket={M.ALAN_ACIKLAMA}
        zorunlu
        deger={aciklama}
        onDegis={setAciklama}
        yardim={M.ACIKLAMA_YARDIMI}
        hata={
          uzunluk > ACIKLAMA_UST
            ? M.metinUzunMetni(ACIKLAMA_UST, uzunluk)
            : yer.denetlendi && uzunluk === 0
              ? M.ACIKLAMA_GEREKLI
              : undefined
        }
      />
    </YazmaPenceresi>
  );
}

/** Kararın yazılı olduğu sayfanın fotoğrafı. */
export function FotografPenceresi({
  karar,
  onKapat,
  onEklendi,
}: {
  karar: Karar;
  onKapat: () => void;
  onEklendi: () => void;
}) {
  const snackbar = useSnackbar();
  const [dosya, setDosya] = useState<File | null>(null);
  const [eksik, setEksik] = useState(false);
  return (
    <YazmaPenceresi
      baslik={M.FOTOGRAF_BASLIGI}
      dugme={M.DUGME_KAYDET}
      yedekHata={M.FOTOGRAF_EKLENEMEDI}
      baglam=""
      onKapat={onKapat}
      dogrula={() => {
        setEksik(dosya === null);
        return dosya !== null;
      }}
      onGonder={async () => {
        if (dosya === null) return;
        await ykToplantiApi.sayfaFotografi(karar.id, dosya);
        snackbar.success(M.FOTOGRAF_EKLENDI);
        onEklendi();
      }}
    >
      <p>{M.FOTOGRAF_ACIKLAMASI}</p>
      <input
        type="file"
        accept="application/pdf,image/jpeg,image/png"
        aria-label={M.ALAN_DOSYA}
        aria-invalid={eksik ? true : undefined}
        className="min-w-0 max-w-full text-body-small text-on-surface"
        onChange={(e) => {
          setDosya(e.target.files?.[0] ?? null);
          setEksik(false);
        }}
      />
      {eksik && (
        <p role="alert" className="text-body-small text-error">
          {M.DOSYA_SECIN}
        </p>
      )}
    </YazmaPenceresi>
  );
}
