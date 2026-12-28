// Toplantının yazma pencereleri: planlama, katılım ve sonuç (plan F3 F3a-2). İptal penceresi ortaktır
// (`gecis-kurulumu/IptalPenceresi`). Yeter sayıyı ve gerekçe gereğini yalnız sunucu bilir; ekran iletisini
// gösterir. Gerekçe istemeyen pencerelerin yarım metin bağlamı boştur.

import { useRef, useState } from "react";

import { formatDate } from "../../lib/format";
import Button from "../../ui/Button";
import Select from "../../ui/Select";
import { useSnackbar } from "../../ui/SnackbarProvider";
import TextField from "../../ui/TextField";
import { MetinAlani } from "../genel-kurul/Pencereler";
import { YazmaPenceresi, alanAni, gunSaatHatasi, yerelAn } from "../genel-kurul/ortak";
import type { Uyelik } from "../organlar/api";
import { DUGME_YENIDEN_DENE } from "../organlar/metinler";
import { ykToplantiApi } from "./api";
import type { PlanlaGovdesi, SonucGovdesi, ToplantiYaniti, YkToplantisi } from "./api";
import { gununKadrosu, katilimGovdesi, kayitliSecim, oGunDegisti } from "./kadro";
import type { Katilim } from "./kadro";
import * as M from "./metinler";

interface PencereProps {
  onKapat: () => void;
  onKaydedildi: (yanit: ToplantiYaniti) => void;
}

export function PlanlaPenceresi({
  donem,
  baslangicGundemi,
  onKapat,
  onKaydedildi,
}: PencereProps & { donem: number; baslangicGundemi: readonly string[] }) {
  const snackbar = useSnackbar();
  const zamanAlani = useRef<HTMLInputElement>(null);
  const [tur, setTur] = useState<PlanlaGovdesi["kind"]>("AYLIK");
  const [zaman, setZaman] = useState("");
  const [yer, setYer] = useState("");
  const [gundem, setGundem] = useState(baslangicGundemi.join("\n"));
  const [zamanHatasi, setZamanHatasi] = useState<string | undefined>(undefined);

  return (
    <YazmaPenceresi
      genis
      baslik={M.PLANLA_BASLIGI}
      dugme={M.DUGME_PLANLA_KAYDET}
      ikon="event"
      yedekHata={M.PLANLANAMADI}
      baglam=""
      onKapat={onKapat}
      dogrula={() => {
        const h = gunSaatHatasi(zamanAlani.current, zaman, M.ZAMAN_GEREKLI);
        setZamanHatasi(h);
        return h === undefined;
      }}
      onGonder={async () => {
        const yanit = await ykToplantiApi.planla(donem, {
          kind: tur,
          scheduled_at: yerelAn(zaman),
          place: yer.trim(),
          agenda: gundem.trim(),
        });
        snackbar.success(M.PLANLANDI);
        onKaydedildi(yanit);
      }}
    >
      <p>{M.PLANLA_ACIKLAMASI}</p>
      <div className="grid gap-4 sm:grid-cols-2">
        <Select
          label={M.ALAN_TOPLANTI_TURU}
          value={tur}
          onChange={(e) => setTur(e.target.value as PlanlaGovdesi["kind"])}
          options={[
            { value: "AYLIK", label: M.TUR_TR.AYLIK },
            { value: "OLAGANUSTU", label: M.TUR_TR.OLAGANUSTU },
          ]}
        />
        <TextField
          ref={zamanAlani}
          type="datetime-local"
          required
          label={M.ALAN_ZAMAN}
          value={zaman}
          error={zamanHatasi}
          onChange={(e) => {
            setZaman(e.target.value);
            setZamanHatasi(undefined);
          }}
        />
      </div>
      <TextField
        label={M.ALAN_YER}
        value={yer}
        maxLength={128}
        onChange={(e) => setYer(e.target.value)}
      />
      <MetinAlani
        id="yk-gundem"
        etiket={M.ALAN_GUNDEM}
        deger={gundem}
        onDegis={setGundem}
        satir={9}
      />
    </YazmaPenceresi>
  );
}

const KATILIM_SECENEKLERI: { value: Katilim; label: string }[] = [
  { value: "KATILDI", label: M.KATILDI },
  { value: "OZURLU", label: M.OZURLU },
  { value: "OZURSUZ", label: M.OZURSUZ },
];

export function KatilimPenceresi({
  toplanti,
  uyelikler,
  kadroOkunamadi,
  ilkGun,
  onYenidenOku,
  onGun,
  onKapat,
  onKaydedildi,
}: PencereProps & {
  toplanti: YkToplantisi;
  /** Okunana dek null: kadro boş sanılmaz. */
  uyelikler: readonly Uyelik[] | null;
  kadroOkunamadi: boolean;
  /** Bu toplantıya az önce girilen gün (planlanandan farklı olabilir). */
  ilkGun: string | null;
  onYenidenOku: () => void;
  onGun: (gun: string) => void;
}) {
  const snackbar = useSnackbar();
  const gunAlani = useRef<HTMLInputElement>(null);
  const planli = toplanti.status === "PLANLANDI";
  const [gun, setGun] = useState(
    toplanti.held_at === null && ilkGun !== null
      ? ilkGun
      : alanAni(toplanti.held_at ?? toplanti.scheduled_at).slice(0, 10),
  );
  const [secim, setSecim] = useState<Record<number, Katilim | "">>(() =>
    kayitliSecim(toplanti.katilim),
  );
  const [gunHatasi, setGunHatasi] = useState<string | undefined>(undefined);
  const [eksik, setEksik] = useState(false);
  const kadro = gun ? gununKadrosu(uyelikler ?? [], gun) : [];

  return (
    <YazmaPenceresi
      genis
      baslik={M.KATILIM_PENCERESI_BASLIGI}
      dugme={M.DUGME_KAYDET}
      yedekHata={M.KATILIM_KAYDEDILEMEDI}
      baglam=""
      gonderilemez={uyelikler === null}
      onKapat={onKapat}
      dogrula={() => {
        const h = planli ? gunSaatHatasi(gunAlani.current, gun, M.GUN_GEREKLI) : undefined;
        const bos = kadro.some((u) => !secim[u.id] && !oGunDegisti(u, gun));
        setGunHatasi(h);
        setEksik(bos);
        return h === undefined && !bos && kadro.length > 0;
      }}
      onGonder={async () => {
        const yanit = await ykToplantiApi.katilim(toplanti.id, {
          ...(planli ? { held_on: gun } : {}),
          katilim: katilimGovdesi(kadro, secim),
        });
        snackbar.success(M.KATILIM_KAYDEDILDI);
        if (planli) onGun(gun);
        onKaydedildi(yanit);
      }}
    >
      <p>{M.KATILIM_ACIKLAMASI}</p>
      {planli ? (
        <TextField
          ref={gunAlani}
          className="max-w-xs"
          type="date"
          required
          label={M.ALAN_YAPILDIGI_GUN}
          value={gun}
          helperText={M.YAPILDIGI_GUN_YARDIMI}
          error={gunHatasi}
          onChange={(e) => {
            setGun(e.target.value);
            setGunHatasi(undefined);
          }}
        />
      ) : (
        <p className="text-on-surface">
          {M.ALAN_YAPILDIGI_GUN}: {formatDate(gun)}
        </p>
      )}
      {uyelikler === null &&
        (kadroOkunamadi ? (
          <div role="alert" className="flex flex-wrap items-center gap-2 text-error">
            {M.KADRO_OKUNAMADI}
            <Button variant="text" icon="refresh" onClick={onYenidenOku}>
              {DUGME_YENIDEN_DENE}
            </Button>
          </div>
        ) : (
          <p role="status">{M.OKUNUYOR}</p>
        ))}
      {uyelikler !== null && gun !== "" && kadro.length === 0 && (
        <p role="alert" className="text-error">
          {M.KADRO_BOS}
        </p>
      )}
      {eksik && (
        <p role="alert" className="text-body-small text-error">
          {M.KATILIM_EKSIK}
        </p>
      )}
      <ul aria-label={M.KATILIM_BASLIGI} className="divide-y divide-outline-variant">
        {kadro.map((u) => {
          const ad = u.person_name ?? M.OKUNAMADI;
          return (
            <li key={u.id} className="flex flex-wrap items-center justify-between gap-x-4 py-2">
              <span className="min-w-0 flex-1 break-words text-on-surface">
                {ad}
                {oGunDegisti(u, gun) && (
                  <span className="block text-body-small text-on-surface-variant">
                    {M.KATILIM_O_GUN_DEGISTI}
                  </span>
                )}
              </span>
              <Select
                className="w-44"
                label=""
                aria-label={`${ad} · ${M.KATILIM_BASLIGI}`}
                placeholder={M.SECIN}
                value={secim[u.id] ?? ""}
                onChange={(e) => {
                  const deger = e.target.value as Katilim | "";
                  setSecim((s) => ({ ...s, [u.id]: deger }));
                  setEksik(false);
                }}
                options={KATILIM_SECENEKLERI}
              />
            </li>
          );
        })}
      </ul>
    </YazmaPenceresi>
  );
}

export function SonucPenceresi({
  toplanti,
  katilimGunu,
  onKapat,
  onKaydedildi,
}: PencereProps & { toplanti: YkToplantisi; katilimGunu: string | null }) {
  const snackbar = useSnackbar();
  const zamanAlani = useRef<HTMLInputElement>(null);
  const [zaman, setZaman] = useState(() => {
    const planlanan = alanAni(toplanti.scheduled_at);
    return katilimGunu === null ? planlanan : `${katilimGunu}T${planlanan.slice(11) || "00:00"}`;
  });
  const [sonuc, setSonuc] = useState<SonucGovdesi["status"] | "">("");
  const [hatalar, setHatalar] = useState<{ zaman?: string; sonuc?: string }>({});

  return (
    <YazmaPenceresi
      baslik={M.SONUC_PENCERESI_BASLIGI}
      dugme={M.DUGME_KAYDET}
      yedekHata={M.SONUC_KAYDEDILEMEDI}
      baglam="yonetim_kurulu.toplanti_sonucu"
      onKapat={onKapat}
      dogrula={() => {
        const h = {
          zaman: gunSaatHatasi(zamanAlani.current, zaman, M.ZAMAN_GEREKLI),
          sonuc: sonuc === "" ? M.SONUC_SECIN : undefined,
        };
        setHatalar(h);
        return h.zaman === undefined && h.sonuc === undefined;
      }}
      onGonder={async (ek) => {
        if (sonuc === "") return;
        const yanit = await ykToplantiApi.sonuc(toplanti.id, {
          held_at: yerelAn(zaman),
          status: sonuc,
          ...ek,
        });
        snackbar.success(M.SONUC_KAYDEDILDI);
        onKaydedildi(yanit);
      }}
    >
      <p>{M.SONUC_ACIKLAMASI}</p>
      <TextField
        ref={zamanAlani}
        type="datetime-local"
        required
        label={M.ALAN_ZAMAN}
        value={zaman}
        error={hatalar.zaman}
        helperText={M.SONUC_ZAMANI_YARDIMI}
        onChange={(e) => setZaman(e.target.value)}
      />
      <Select
        label={M.ALAN_SONUC}
        required
        placeholder={M.SECIN}
        value={sonuc}
        error={hatalar.sonuc}
        onChange={(e) => setSonuc(e.target.value as SonucGovdesi["status"] | "")}
        options={[
          { value: "YAPILDI", label: M.DURUM_TR.YAPILDI },
          { value: "YETER_SAYI_YOK", label: M.DURUM_TR.YETER_SAYI_YOK },
        ]}
      />
    </YazmaPenceresi>
  );
}
