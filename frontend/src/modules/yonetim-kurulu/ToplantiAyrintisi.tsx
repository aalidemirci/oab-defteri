// Yönetim kurulu toplantısının ayrıntısı: bilgiler, gündem, katılım, kararlar ve belge (plan F3 §6.1).
// Düğmeler kaydın durumuna ve yeteneğe göre çizilir; kuralı sunucu uygular. Birlik dönemi kapanınca yalnız
// karar defterinin işaretleri (deftere işlendi, defter bilgisi, sayfa fotoğrafı) yazılır. Kabul edilmiş
// kararın iptali ve reddedilen kararın deftere işlenmesi bilerek yoktur (açık sorular, plan §8).

import { useState } from "react";
import type { ReactNode } from "react";

import { formatDate, formatDateTime } from "../../lib/format";
import Button from "../../ui/Button";
import Card from "../../ui/Card";
import { hataOku } from "../../ui/ErrorBand";
import { useSnackbar } from "../../ui/SnackbarProvider";
import { donemIsiBiter } from "../organlar/donem";
import type { BirlikDonemi } from "../birlik-donemi/api";
import EvrakKarti from "../evrak/EvrakKarti";
import { toplantiEvraki } from "../evrak/api";
import IptalPenceresi from "../gecis-kurulumu/IptalPenceresi";
import { ekYedekDosyaAdi, genelKurulApi } from "../genel-kurul/api";
import { Bilgi, Bolum, dosyayiKaydet } from "../genel-kurul/ortak";
import type { Uyelik } from "../organlar/api";
import { useYetki } from "../oturum/yetki";
import {
  DuzeltmeKarariPenceresi,
  KararDuzeltPenceresi,
  TaslakPenceresi,
} from "./KararMetniPencereleri";
import {
  DefterYeriPenceresi,
  FotografPenceresi,
  KararSonucuPenceresi,
  SakatKararPenceresi,
  TaslakIptalPenceresi,
} from "./KararPencereleri";
import { KatilimPenceresi, SonucPenceresi } from "./ToplantiPencereleri";
import { ykToplantiApi } from "./api";
import type { Karar, ToplantiYaniti, YkToplantisi } from "./api";
import * as M from "./metinler";

type ToplantiPenceresi = "katilim" | "sonuc" | "iptal" | "taslak" | "sakat";
type KararPenceresi =
  "kararSonucu" | "duzelt" | "taslakIptal" | "defterYeri" | "fotograf" | "duzeltme";
type Pencere = { tur: ToplantiPenceresi } | { tur: KararPenceresi; karar: Karar } | null;

/** Kararın eylemleri: durumuna, toplantıya ve yetkilere göre. */
export function kararEylemleri(
  karar: Pick<Karar, "status">,
  toplanti: Pick<YkToplantisi, "status">,
  yetkiler: { yazar: boolean; defter: boolean; duzeltme: boolean },
): KararPenceresi[] {
  const sonuc: KararPenceresi[] = [];
  const defterde = karar.status === "DEFTERE_ISLENDI" || karar.status === "DEFTERDE_SAKAT";
  if (karar.status === "TASLAK" && yetkiler.yazar) {
    if (toplanti.status === "YAPILDI") sonuc.push("kararSonucu");
    sonuc.push("duzelt", "taslakIptal");
  }
  if (karar.status === "KABUL_EDILDI") {
    if (yetkiler.defter) sonuc.push("defterYeri");
    if (yetkiler.yazar) sonuc.push("duzelt");
  }
  if (defterde && yetkiler.defter) sonuc.push("defterYeri", "fotograf");
  if (defterde && yetkiler.duzeltme) sonuc.push("duzeltme");
  return sonuc;
}

function eylemEtiketi(tur: KararPenceresi, karar: Karar): string {
  switch (tur) {
    case "kararSonucu":
      return M.DUGME_KARAR_SONUCU;
    case "duzelt":
      return karar.status === "TASLAK" ? M.DUGME_METIN_DUZELT : M.DUGME_KARAR_DUZELT;
    case "taslakIptal":
      return M.DUGME_TASLAK_IPTAL;
    case "defterYeri":
      return karar.status === "KABUL_EDILDI" ? M.DUGME_ISLENDI : M.DUGME_YER_DUZELT;
    case "fotograf":
      return karar.page_photo === null ? M.DUGME_FOTOGRAF_EKLE : M.DUGME_FOTOGRAF_DEGISTIR;
    case "duzeltme":
      return M.DUGME_DUZELTME_KARARI;
  }
}

function Durum({ children }: { children: ReactNode }) {
  return (
    <span className="inline-flex items-center rounded-full bg-surface-container-highest px-2 py-0.5 text-label-medium text-on-surface-variant">
      {children}
    </span>
  );
}

function KararKarti({
  sira,
  karar,
  duzeltilenNo,
  toplanti,
  yetkiler,
  onEylem,
}: {
  sira: number;
  karar: Karar;
  /** Düzelttiği kararın defterdeki sıra no'su (başka dönemdeyse bilinmez). */
  duzeltilenNo: number | null | undefined;
  toplanti: YkToplantisi;
  yetkiler: { yazar: boolean; defter: boolean; duzeltme: boolean };
  onEylem: (tur: KararPenceresi) => void;
}) {
  const snackbar = useSnackbar();
  const ad = M.kararBasligi(sira, karar);
  const eylemler = kararEylemleri(karar, toplanti, yetkiler);
  const foto = karar.page_photo;

  const fotografiKaydet = async (ek: number) => {
    try {
      const { blob, ad: dosya } = await genelKurulApi.ekIndir(ek);
      const yedek = { id: ek, ad: null, tur: blob.type, boyut: blob.size, yukleme_zamani: null };
      await dosyayiKaydet(blob, dosya ?? ekYedekDosyaAdi(yedek), M.FOTOGRAF_KAYDEDILDI, snackbar);
    } catch (e) {
      snackbar.error(hataOku(e, M.FOTOGRAF_KAYDEDILEMEDI).message);
    }
  };

  return (
    <Card className="space-y-2 p-4">
      <div className="flex flex-wrap items-center gap-2">
        <h4 className="text-title-small text-on-surface">{ad}</h4>
        <Durum>{M.KARAR_DURUMU_TR[karar.status]}</Durum>
      </div>
      {karar.amends !== null && (
        <p className="text-body-small text-on-surface-variant">{M.duzelttigiMetni(duzeltilenNo)}</p>
      )}
      <p className="whitespace-pre-wrap break-words text-body-medium text-on-surface">
        {karar.text === null ? M.METIN_OKUNAMADI : karar.text || M.METIN_GIRILMEDI}
      </p>
      <div className="space-y-0.5 text-body-small text-on-surface-variant">
        {karar.votes_for !== null && karar.votes_against !== null && (
          <p>{M.oylarMetni(karar.votes_for, karar.votes_against)}</p>
        )}
        {karar.dissent !== "" && (
          <p className="whitespace-pre-wrap break-words">
            {M.ALAN_MUHALEFET}: {karar.dissent ?? M.OKUNAMADI}
          </p>
        )}
        {karar.decision_no !== null && karar.page_no !== null && (
          <p>{M.defterdekiYerMetni(karar.decision_no, karar.page_no)}</p>
        )}
        {karar.entered_at !== null && <p>{M.islendigiMetni(formatDate(karar.entered_at))}</p>}
        {karar.status === "TASLAK" && toplanti.status === "PLANLANDI" && <p>{M.TASLAK_NOTU}</p>}
        {karar.status === "KABUL_EDILDI" && <p>{M.ISLENECEK_NOTU}</p>}
      </div>
      {karar.status === "DEFTERDE_SAKAT" && (
        <p
          role="note"
          className="rounded-shape-sm bg-tertiary-container px-3 py-2 text-body-small text-on-tertiary-container"
        >
          {M.SAKAT_NOTU}
        </p>
      )}
      {(eylemler.length > 0 || foto !== null) && (
        <div className="flex flex-wrap gap-2">
          {eylemler.map((tur, i) => {
            const etiket = eylemEtiketi(tur, karar);
            return (
              <Button
                key={tur}
                variant={i === 0 ? "tonal" : "text"}
                aria-label={`${ad}: ${etiket}`}
                onClick={() => onEylem(tur)}
              >
                {etiket}
              </Button>
            );
          })}
          {foto !== null && (
            <Button
              variant="text"
              icon="download"
              aria-label={`${ad}: ${M.DUGME_FOTOGRAF_KAYDET}`}
              onClick={() => void fotografiKaydet(foto)}
            >
              {M.DUGME_FOTOGRAF_KAYDET}
            </Button>
          )}
        </div>
      )}
    </Card>
  );
}

export default function ToplantiAyrintisi({
  donem,
  acikDonem,
  toplanti,
  tumKararlar,
  uyelikler,
  kadroOkunamadi,
  onListeyeDon,
  onDegisti,
  onTazele,
}: {
  donem: BirlikDonemi;
  /** Yazılabilir açık dönem: düzeltme kararı onun toplantısına yazılır. */
  acikDonem: BirlikDonemi | undefined;
  toplanti: YkToplantisi;
  /** Dönemin bütün kararları (düzeltilen kararın sıra no'su için). */
  tumKararlar: readonly Karar[];
  /** Yönetim kurulunun üyelikleri; okunana dek null. */
  uyelikler: readonly Uyelik[] | null;
  kadroOkunamadi: boolean;
  onListeyeDon: () => void;
  onDegisti: (yanit: ToplantiYaniti) => void;
  onTazele: () => void;
}) {
  const yetki = useYetki();
  const snackbar = useSnackbar();
  const [pencere, setPencere] = useState<Pencere>(null);
  // Katılımda girilen gün sunucuda saklanmaz; sonuç penceresi planlanan günle değil onunla açılır.
  const [katilimGunu, setKatilimGunu] = useState<string | null>(null);
  const yazilir = donemIsiBiter(donem);
  const yazar = yazilir && yetki.acik("yk_toplanti_yazma");
  const defterYazar = yetki.acik("karar_defteri_yazma");
  const yetkiler = {
    yazar,
    defter: defterYazar && donem.kural_kopyasi_tutuyor && donem.status !== "IPTAL",
    duzeltme: acikDonem !== undefined && yetki.acik("yk_toplanti_yazma"),
  };
  const planli = toplanti.status === "PLANLANDI";
  const iptal = toplanti.status === "IPTAL";
  const sonuclu = toplanti.status === "YAPILDI" || toplanti.status === "YETER_SAYI_YOK";
  const adlar = new Map((uyelikler ?? []).map((u) => [u.id, u.person_name]));
  const kararlar = [...toplanti.kararlar].sort((a, b) => a.id - b.id);

  const kapat = () => setPencere(null);
  const kaydedildi = (yanit: ToplantiYaniti) => {
    setPencere(null);
    onDegisti(yanit);
  };
  const ortak = { onKapat: kapat, onKaydedildi: kaydedildi };

  return (
    <div className="space-y-[var(--od-page-gap)]">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h2 className="text-title-large text-on-surface">
          {M.toplantiAdi(
            toplanti.meeting_no,
            toplanti.kind,
            formatDateTime(toplanti.held_at ?? toplanti.scheduled_at),
          )}
        </h2>
        <Button variant="text" icon="arrow_back" onClick={onListeyeDon}>
          {M.DUGME_LISTEYE_DON}
        </Button>
      </div>

      <Bolum
        baslik={M.BILGILER_BASLIGI}
        eylem={
          yazar &&
          planli && (
            <>
              <Button icon="fact_check" onClick={() => setPencere({ tur: "sonuc" })}>
                {M.DUGME_SONUC}
              </Button>
              <Button variant="text" icon="block" onClick={() => setPencere({ tur: "iptal" })}>
                {M.DUGME_TOPLANTI_IPTAL}
              </Button>
            </>
          )
        }
      >
        <dl className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
          <Bilgi etiket={M.ALAN_DURUM}>{M.DURUM_TR[toplanti.status]}</Bilgi>
          {toplanti.scheduled_at !== null && (
            <Bilgi etiket={M.ALAN_PLANLANAN}>{formatDateTime(toplanti.scheduled_at)}</Bilgi>
          )}
          {toplanti.held_at !== null && (
            <Bilgi
              etiket={toplanti.status === "YETER_SAYI_YOK" ? M.ALAN_YAPILAMADIGI : M.ALAN_YAPILDIGI}
            >
              {formatDateTime(toplanti.held_at)}
            </Bilgi>
          )}
          <Bilgi etiket={M.ALAN_YER}>
            {toplanti.place === null ? M.OKUNAMADI : toplanti.place || M.BOS_DEGER}
          </Bilgi>
          {iptal && (
            <Bilgi etiket={M.ALAN_IPTAL_NEDENI}>
              {toplanti.cancel_reason === null
                ? M.OKUNAMADI
                : toplanti.cancel_reason || M.BOS_DEGER}
            </Bilgi>
          )}
        </dl>
        {toplanti.status === "YETER_SAYI_YOK" && (
          <p role="note" className="text-body-medium text-on-surface-variant">
            {M.YETER_SAYI_YOK_NOTU}
          </p>
        )}
        {iptal && (
          <p role="note" className="text-body-medium text-on-surface-variant">
            {M.IPTAL_NOTU}
          </p>
        )}
      </Bolum>

      <Bolum baslik={M.GUNDEM_BASLIGI}>
        <p className="whitespace-pre-wrap break-words text-body-medium text-on-surface">
          {toplanti.agenda === null ? M.OKUNAMADI : toplanti.agenda || M.GUNDEM_YOK}
        </p>
      </Bolum>

      <Bolum
        baslik={M.KATILIM_BASLIGI}
        eylem={
          yazar &&
          !iptal && (
            <Button
              variant="tonal"
              icon="how_to_reg"
              onClick={() => setPencere({ tur: "katilim" })}
            >
              {toplanti.katilim.length === 0 ? M.DUGME_KATILIM : M.DUGME_KATILIM_DUZELT}
            </Button>
          )
        }
      >
        {toplanti.katilim.length === 0 ? (
          <p className="text-body-medium text-on-surface-variant">{M.KATILIM_GIRILMEDI}</p>
        ) : (
          <ul aria-label={M.KATILIM_BASLIGI} className="divide-y divide-outline-variant/60">
            {toplanti.katilim.map((s) => (
              <li
                key={s.membership}
                className="flex flex-wrap justify-between gap-x-4 py-2 text-body-medium text-on-surface"
              >
                <span className="min-w-0 break-words">
                  {adlar.get(s.membership) ??
                    (uyelikler === null && !kadroOkunamadi ? M.OKUNUYOR : M.OKUNAMADI)}
                </span>
                <span className="text-on-surface-variant">
                  {s.present ? M.KATILDI : s.excused ? M.OZURLU : M.OZURSUZ}
                </span>
              </li>
            ))}
          </ul>
        )}
      </Bolum>

      <Bolum
        baslik={M.KARARLAR_BASLIGI}
        aciklama={M.KARARLAR_ACIKLAMASI}
        eylem={
          yazilir && (
            <>
              {yazar && (planli || toplanti.status === "YAPILDI") && (
                <Button
                  variant="tonal"
                  icon="post_add"
                  onClick={() => setPencere({ tur: "taslak" })}
                >
                  {M.DUGME_TASLAK_EKLE}
                </Button>
              )}
              {defterYazar && sonuclu && (
                <Button variant="text" onClick={() => setPencere({ tur: "sakat" })}>
                  {M.DUGME_SAKAT}
                </Button>
              )}
            </>
          )
        }
      >
        {kararlar.length === 0 ? (
          <p className="text-body-medium text-on-surface-variant">{M.KARAR_YOK}</p>
        ) : (
          <div className="space-y-3">
            {kararlar.map((k, i) => (
              <KararKarti
                key={k.id}
                sira={i + 1}
                karar={k}
                duzeltilenNo={tumKararlar.find((x) => x.id === k.amends)?.decision_no}
                toplanti={toplanti}
                yetkiler={yetkiler}
                onEylem={(tur) => setPencere({ tur, karar: k })}
              />
            ))}
          </div>
        )}
      </Bolum>

      <Bolum baslik={M.BELGE_BASLIGI}>
        <EvrakKarti
          donem={donem.id}
          kaynak={toplantiEvraki(toplanti.id)}
          kod="E15"
          baslik={M.TOPLANTI_BELGESI_ADI}
          aciklama={M.TOPLANTI_BELGESI_ACIKLAMASI}
          uretebilir={yazilir && !iptal && yetki.acik("yk_toplanti_evraki")}
        />
      </Bolum>

      {pencere?.tur === "katilim" && (
        <KatilimPenceresi
          toplanti={toplanti}
          uyelikler={uyelikler}
          kadroOkunamadi={kadroOkunamadi}
          ilkGun={katilimGunu}
          onYenidenOku={onTazele}
          onGun={setKatilimGunu}
          {...ortak}
        />
      )}
      {pencere?.tur === "sonuc" && (
        <SonucPenceresi toplanti={toplanti} katilimGunu={katilimGunu} {...ortak} />
      )}
      {pencere?.tur === "iptal" && (
        <IptalPenceresi
          baslik={M.TOPLANTI_IPTAL_BASLIGI}
          metin={M.TOPLANTI_IPTAL_METNI}
          yedekHata={M.TOPLANTI_IPTAL_EDILEMEDI}
          onKapat={kapat}
          onIptal={async (gerekce) => {
            const yanit = await ykToplantiApi.iptal(toplanti.id, gerekce);
            snackbar.success(M.TOPLANTI_IPTAL_EDILDI);
            kaydedildi(yanit);
          }}
        />
      )}
      {pencere?.tur === "taslak" && <TaslakPenceresi toplanti={toplanti} {...ortak} />}
      {pencere?.tur === "sakat" && <SakatKararPenceresi toplanti={toplanti} {...ortak} />}
      {pencere?.tur === "kararSonucu" && (
        <KararSonucuPenceresi karar={pencere.karar} katilan={toplanti.katilan} {...ortak} />
      )}
      {pencere?.tur === "duzelt" && <KararDuzeltPenceresi karar={pencere.karar} {...ortak} />}
      {pencere?.tur === "taslakIptal" && <TaslakIptalPenceresi karar={pencere.karar} {...ortak} />}
      {pencere?.tur === "defterYeri" && <DefterYeriPenceresi karar={pencere.karar} {...ortak} />}
      {pencere?.tur === "fotograf" && (
        <FotografPenceresi
          karar={pencere.karar}
          onKapat={kapat}
          onEklendi={() => {
            kapat();
            onTazele();
          }}
        />
      )}
      {pencere?.tur === "duzeltme" && acikDonem !== undefined && (
        <DuzeltmeKarariPenceresi karar={pencere.karar} acikDonem={acikDonem.id} {...ortak} />
      )}
    </div>
  );
}
