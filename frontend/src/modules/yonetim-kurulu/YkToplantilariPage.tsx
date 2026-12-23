// Yönetim Kurulu Toplantıları ekranı (plan F3 §6.1; md. 13). Birlik dönemine göre toplantı listesi, ders
// aylarının toplantı durumu, olağanüstü genel kurul çağrısının süresi (md. 13/8), devamsızlıkla düşme
// önerisi ve izleme çizelgesi; satır seçilince ayrıntı açılır (`?toplanti=<kimlik>`). Aylık durumu ve
// süreyi sunucu hesaplar. Adresteki toplantı seçili dönemde yoksa öteki dönemlerde aranır: başka ekran
// yalnız kimlikle bağlanır. Program üyeliği kendiliğinden düşürmez; öneri Organlar'ın penceresiyle onaylanır.

import { useCallback, useEffect, useRef, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";

import { formatDate, formatDateTime } from "../../lib/format";
import Button from "../../ui/Button";
import Card from "../../ui/Card";
import DataTable from "../../ui/DataTable";
import type { Column } from "../../ui/DataTable";
import EmptyState from "../../ui/EmptyState";
import ErrorBand, { hataOku } from "../../ui/ErrorBand";
import type { SayfaHatasi } from "../../ui/ErrorBand";
import Icon from "../../ui/Icon";
import { SkeletonList } from "../../ui/Skeleton";
import type { BirlikDonemi } from "../birlik-donemi/api";
import { DONEM_YOK_BASLIGI } from "../birlik-donemi/metinler";
import EvrakKarti from "../evrak/EvrakKarti";
import { Bolum } from "../genel-kurul/ortak";
import { DusmePenceresi } from "../organlar/UyelikEylemleri";
import { organlarApi } from "../organlar/api";
import type { Uyelik, UyelikOnerisi } from "../organlar/api";
import { DonemBasligi, donemIsiBiter, donemYazilir, useDonemSecimi } from "../organlar/donem";
import { DUGME_BIRLIK_DONEMINE_GIT } from "../organlar/metinler";
import { SaltOkurNotu } from "../oturum/RolKapisi";
import { useYetki } from "../oturum/yetki";
import { Dayanak } from "../uyum/UyariGerekce";
import { atifAyir } from "../uyum/hatalar";
import ToplantiAyrintisi from "./ToplantiAyrintisi";
import { PlanlaPenceresi } from "./ToplantiPencereleri";
import { ykToplantiApi } from "./api";
import type {
  AyDurumu,
  OlaganustuCagri,
  ToplantiListesi,
  ToplantiYaniti,
  YkToplantisi,
} from "./api";
import * as M from "./metinler";

const YAZMA_YETENEKLERI = [
  "yk_toplanti_yazma",
  "karar_defteri_yazma",
  "yk_toplanti_evraki",
  "uyelik_dusurme",
] as const;

const zamani = (t: YkToplantisi) => formatDateTime(t.held_at ?? t.scheduled_at);

function Bant({ ikon, children }: { ikon: string; children: React.ReactNode }) {
  return (
    <div
      role="alert"
      className="flex items-start gap-3 rounded-shape-sm bg-tertiary-container px-4 py-3 text-on-tertiary-container"
    >
      <Icon name={ikon} size="lg" className="mt-0.5 shrink-0" />
      <div className="min-w-0 space-y-1 text-body-medium">{children}</div>
    </div>
  );
}

const BAG_SINIFI = "inline-flex text-label-large underline underline-offset-2";

function CagriBandi({ cagri }: { cagri: OlaganustuCagri }) {
  return (
    <Bant ikon="event_busy">
      <p className="text-label-large">{M.CAGRI_BASLIGI}</p>
      <p>{M.cagriMetni(formatDate(cagri.tetik_gunu), formatDate(cagri.son_gun))}</p>
      {/* Süre geçince sunucunun uyarısı, çağrı yapılınca bilgisi. */}
      {cagri.cagrildi ? (
        <p>{M.CAGRILDI_NOTU}</p>
      ) : (
        cagri.gecikti && cagri.metin && <p>{atifAyir(cagri.metin).govde}</p>
      )}
      <p>
        <Dayanak atif={cagri.atif} />
      </p>
      <Link to="/genel-kurul" className={BAG_SINIFI}>
        {M.GENEL_KURUL_AC}
      </Link>
    </Bant>
  );
}

function Aylar({ aylar }: { aylar: readonly AyDurumu[] }) {
  if (aylar.length === 0) return null;
  return (
    <Bolum baslik={M.AYLAR_BASLIGI}>
      <Card className="p-1">
        <ul aria-label={M.AYLAR_BASLIGI} className="divide-y divide-outline-variant/60">
          {aylar.map((a) => (
            <li key={a.ay} className="flex flex-wrap gap-x-4 gap-y-1 px-3 py-2 text-body-medium">
              <span className="w-32 shrink-0 text-on-surface">{M.ayAdi(a.ay)}</span>
              <span className="w-44 shrink-0 text-on-surface">{M.AY_DURUMU_TR[a.durum]}</span>
              {a.durum !== "TOPLANDI" && a.metin && (
                <span className="min-w-0 flex-1 text-body-small text-on-surface-variant">
                  {a.metin}
                </span>
              )}
            </li>
          ))}
        </ul>
      </Card>
    </Bolum>
  );
}

function DonemToplantilari({
  donem,
  acikDonem,
  secili,
  onSec,
  onDonem,
  onAra,
}: {
  donem: BirlikDonemi;
  acikDonem: BirlikDonemi | undefined;
  secili: number | null;
  onSec: (toplanti: number | null, donem?: number) => void;
  onDonem: (donem: number) => void;
  /** Adresteki toplantıyı öteki dönemlerde arar; bulunduğu dönem, yoksa null. */
  onAra: (toplanti: number, birakildi: () => boolean) => Promise<number | null>;
}) {
  const yetki = useYetki();
  const [liste, setListe] = useState<ToplantiListesi | null>(null);
  const [uyelikler, setUyelikler] = useState<Uyelik[] | null>(null);
  const [oneriler, setOneriler] = useState<UyelikOnerisi[]>([]);
  const [hata, setHata] = useState<SayfaHatasi | null>(null);
  const [kadroHatasi, setKadroHatasi] = useState<SayfaHatasi | null>(null);
  const [yenile, setYenile] = useState(0);
  const [planla, setPlanla] = useState(false);
  const [dusme, setDusme] = useState<{ uyelik: Uyelik; oneri: UyelikOnerisi } | null>(null);
  const [bulunamadi, setBulunamadi] = useState<number | null>(null);
  const tazele = useCallback(() => setYenile((y) => y + 1), []);

  useEffect(() => {
    let iptal = false;
    ykToplantiApi
      .liste(donem.id)
      .then((l) => {
        if (iptal) return;
        setListe(l);
        setHata(null);
      })
      .catch((e: unknown) => {
        if (!iptal) setHata(hataOku(e, M.TOPLANTILAR_OKUNAMADI));
      });
    Promise.all([organlarApi.kadro(donem.id, "YK"), organlarApi.uyelikler(donem.id, "YK")])
      .then(([kadro, uyeler]) => {
        if (iptal) return;
        setOneriler(kadro.oneriler);
        setUyelikler(uyeler);
        setKadroHatasi(null);
      })
      .catch((e: unknown) => {
        if (!iptal) setKadroHatasi(hataOku(e, M.KADRO_OKUNAMADI));
      });
    return () => {
      iptal = true;
    };
  }, [donem.id, yenile]);

  const toplanti = liste?.toplantilar.find((t) => t.id === secili);
  const aranacak = liste !== null && secili !== null && toplanti === undefined ? secili : null;
  useEffect(() => {
    if (aranacak === null) return;
    let iptal = false;
    void onAra(aranacak, () => iptal).then((bulunan) => {
      // Kullanıcı arama sürerken başka dönem seçtiyse seçimi geri alınmaz.
      if (iptal) return;
      if (bulunan === null) setBulunamadi(aranacak);
      else onDonem(bulunan);
    });
    return () => {
      iptal = true;
    };
  }, [aranacak, onAra, onDonem]);

  const degisti = (yanit: ToplantiYaniti) => {
    const yeni = yanit.toplanti;
    if (yeni.term !== donem.id) {
      onSec(yeni.id, yeni.term);
      return;
    }
    setListe((l) => {
      if (l === null) return l;
      const var_ = l.toplantilar.some((t) => t.id === yeni.id);
      return {
        ...l,
        toplantilar: var_
          ? l.toplantilar.map((t) => (t.id === yeni.id ? yeni : t))
          : [yeni, ...l.toplantilar],
      };
    });
    setOneriler(yanit.oneriler);
    if (yeni.id !== secili) onSec(yeni.id);
    tazele();
  };

  const yazilir = donemYazilir(donem);
  const planlayabilir = yazilir && yetki.acik("yk_toplanti_yazma");
  const dusurebilir = yazilir && yetki.acik("uyelik_dusurme");
  const devamsizlar = oneriler.flatMap((oneri) => {
    if (oneri.tur !== "DUSURME" || oneri.drop_kind !== "DEVAMSIZLIK") return [];
    const uyelik = uyelikler?.find((u) => u.id === oneri.uyelik);
    return uyelik ? [{ oneri, uyelik }] : [];
  });

  const sutunlar: Column<YkToplantisi>[] = [
    { header: M.SUTUN_NO, cell: (t) => t.meeting_no },
    { header: M.SUTUN_GUN, cell: zamani },
    { header: M.SUTUN_TUR, cell: (t) => M.TUR_TR[t.kind] },
    { header: M.SUTUN_DURUM, cell: (t) => M.DURUM_TR[t.status] },
    {
      header: M.SUTUN_KARAR,
      align: "right",
      cell: (t) => t.kararlar.filter((k) => k.status !== "IPTAL").length,
    },
  ];

  const oneriBolumu = devamsizlar.length > 0 && (
    <Bolum baslik={M.DEVAMSIZLIK_BASLIGI} aciklama={M.DEVAMSIZLIK_ACIKLAMASI}>
      <ul aria-label={M.DEVAMSIZLIK_BASLIGI} className="space-y-2">
        {devamsizlar.map(({ oneri, uyelik }) => {
          const ad = uyelik.person_name ?? M.OKUNAMADI;
          const { govde, atif } = atifAyir(oneri.metin);
          return (
            <li
              key={uyelik.id}
              className="flex flex-wrap items-center justify-between gap-3 rounded-shape-sm bg-tertiary-container px-4 py-3 text-on-tertiary-container"
            >
              <span className="min-w-0 flex-1 break-words text-body-medium">
                {ad}: {govde}
                {atif && (
                  <span className="block">
                    <Dayanak atif={atif} />
                  </span>
                )}
              </span>
              {dusurebilir && (
                <Button
                  variant="tonal"
                  aria-label={M.dusmeEtiketi(ad)}
                  onClick={() => setDusme({ uyelik, oneri })}
                >
                  {M.DUGME_DUSMEYI_GOZDEN_GECIR}
                </Button>
              )}
            </li>
          );
        })}
      </ul>
    </Bolum>
  );

  let govde: React.ReactNode;
  if (liste === null) govde = !hata && <SkeletonList rows={4} />;
  else if (toplanti !== undefined) {
    govde = (
      <ToplantiAyrintisi
        key={toplanti.id}
        donem={donem}
        acikDonem={acikDonem}
        toplanti={toplanti}
        tumKararlar={liste.toplantilar.flatMap((t) => t.kararlar)}
        uyelikler={uyelikler}
        kadroOkunamadi={kadroHatasi !== null}
        onListeyeDon={() => onSec(null)}
        onDegisti={degisti}
        onTazele={tazele}
      />
    );
  } else if (aranacak !== null && bulunamadi !== aranacak) govde = <SkeletonList rows={4} />;
  else {
    govde = (
      <>
        {aranacak !== null && <ErrorBand hata={M.TOPLANTI_BULUNAMADI} />}
        {donem.status === "ACIK" && liste.kural_surumu_guncellenmeli && (
          <Bant ikon="rule">
            <p>{M.KURAL_SURUMU_GUNCELLENMELI}</p>
            {yetki.acik("kural_surumu_guncelleme") ? (
              <Link to="/birlik-donemi" className={BAG_SINIFI}>
                {M.KURAL_SURUMU_AC}
              </Link>
            ) : (
              <p>{M.KURAL_SURUMU_BASVURUN}</p>
            )}
          </Bant>
        )}
        {liste.olaganustu_cagri && <CagriBandi cagri={liste.olaganustu_cagri} />}
        <Bolum
          baslik={M.LISTE_BASLIGI}
          aciklama={M.GOREV_BOLUMU_NOTU}
          eylem={
            planlayabilir && (
              <Button icon="event" onClick={() => setPlanla(true)}>
                {M.DUGME_PLANLA}
              </Button>
            )
          }
        >
          {liste.toplantilar.length === 0 ? (
            <EmptyState
              icon="groups"
              title={M.TOPLANTI_YOK}
              description={planlayabilir ? M.TOPLANTI_YOK_ACIKLAMASI : undefined}
            />
          ) : (
            <DataTable<YkToplantisi>
              columns={sutunlar}
              rows={liste.toplantilar}
              caption={M.LISTE_BASLIGI}
              onRowClick={(t) => onSec(t.id)}
              rowLabel={(t) =>
                M.toplantiSatirEtiketi(M.toplantiAdi(t.meeting_no, t.kind, zamani(t)))
              }
            />
          )}
        </Bolum>
        <Aylar aylar={liste.aylar} />
        <Bolum baslik={M.BELGE_BASLIGI}>
          <EvrakKarti
            donem={donem.id}
            kod="E16"
            baslik={M.CIZELGE_ADI}
            aciklama={M.CIZELGE_ACIKLAMASI}
            uretebilir={donemIsiBiter(donem) && yetki.acik("yk_toplanti_evraki")}
          />
        </Bolum>
      </>
    );
  }

  return (
    <>
      {hata && <ErrorBand hata={hata} />}
      {kadroHatasi && <ErrorBand hata={kadroHatasi} />}
      {oneriBolumu}
      {govde}
      {planla && liste !== null && (
        <PlanlaPenceresi
          donem={donem.id}
          baslangicGundemi={liste.baslangic_gundemi}
          onKapat={() => setPlanla(false)}
          onKaydedildi={(yanit) => {
            setPlanla(false);
            degisti(yanit);
          }}
        />
      )}
      {dusme && (
        <DusmePenceresi
          uyelik={dusme.uyelik}
          onerilenTur={dusme.oneri.drop_kind}
          onerilenGun={dusme.oneri.gun}
          onKapat={() => setDusme(null)}
          onKaydedildi={() => {
            setDusme(null);
            tazele();
          }}
        />
      )}
    </>
  );
}

export default function YkToplantilariPage() {
  const yetki = useYetki();
  const secim = useDonemSecimi();
  const [params, setParams] = useSearchParams();
  const ham = params.get("toplanti");
  const secili = ham && /^\d+$/.test(ham) ? Number(ham) : null;
  const { donemler, secili: donem, sec: donemSec } = secim;

  const sec = useCallback(
    (toplanti: number | null, yeniDonem?: number) => {
      if (yeniDonem !== undefined) donemSec(yeniDonem);
      setParams((p) => {
        const yeni = new URLSearchParams(p);
        if (toplanti === null) yeni.delete("toplanti");
        else yeni.set("toplanti", String(toplanti));
        return yeni;
      });
    },
    [donemSec, setParams],
  );

  // Arama yalnız dönemlerin o anki listesini okur; liste değişince yeniden aramaz.
  const aramaRef = useRef({ donemler, donem });
  aramaRef.current = { donemler, donem };
  const ara = useCallback(
    async (toplanti: number, birakildi: () => boolean): Promise<number | null> => {
      const { donemler: hepsi, donem: simdiki } = aramaRef.current;
      for (const d of hepsi) {
        if (birakildi()) return null;
        if (d.id === simdiki?.id) continue;
        try {
          const l = await ykToplantiApi.liste(d.id);
          if (l.toplantilar.some((t) => t.id === toplanti)) return d.id;
        } catch {
          // Okunamayan dönem atlanır; bulunamadı iletisi verilir.
        }
      }
      return null;
    },
    [],
  );

  const yazabilir = YAZMA_YETENEKLERI.some((y) => yetki.acik(y));

  return (
    <div className="mx-auto max-w-5xl space-y-[var(--od-page-gap)]">
      <div className="od-page-header">
        <div>
          <h1 className="od-page-title">{M.SAYFA_BASLIGI}</h1>
          <p className="od-page-description">{M.SAYFA_ACIKLAMASI}</p>
        </div>
      </div>
      {!yazabilir && yetki.durum === "hazir" && <SaltOkurNotu />}
      {secim.hata && <ErrorBand hata={secim.hata} />}
      {secim.yukleniyor ? (
        <SkeletonList rows={4} />
      ) : donem === undefined ? (
        !secim.hata && (
          <EmptyState
            icon="event_busy"
            title={DONEM_YOK_BASLIGI}
            description={
              yetki.acik("birlik_donemi_yazma") ? M.DONEM_YOK_TOPLANTI_ACIKLAMASI : undefined
            }
            action={
              yetki.acik("birlik_donemi_yazma") ? (
                <Link
                  to="/birlik-donemi"
                  className="inline-flex text-label-large text-primary underline underline-offset-2"
                >
                  {DUGME_BIRLIK_DONEMINE_GIT}
                </Link>
              ) : undefined
            }
          />
        )
      ) : (
        <>
          <DonemBasligi secim={{ ...secim, sec: (id) => sec(null, id) }} />
          <DonemToplantilari
            key={donem.id}
            donem={donem}
            acikDonem={donemler.find(donemYazilir)}
            secili={secili}
            onSec={sec}
            onDonem={donemSec}
            onAra={ara}
          />
        </>
      )}
    </div>
  );
}
