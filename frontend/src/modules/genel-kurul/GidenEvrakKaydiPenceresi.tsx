// Programın ürettiği giden yazının evrak kaydı penceresi (plan F2 §7 U20, F3 §7 U39): ibra edilmeme
// yazısı ile yedek üyenin çağrı yazısı aynı pencereyi kullanır. Yazı kendiliğinden kaydedilmez: sunucunun
// önerisi görülür, düzeltilir ve onaylanır (`evrak_kaydi`). İkinci kaydın gerekçesini sunucu ister.

import { useEffect, useState } from "react";

import ErrorBand, { hataOku } from "../../ui/ErrorBand";
import type { SayfaHatasi } from "../../ui/ErrorBand";
import { useSnackbar } from "../../ui/SnackbarProvider";
import TextField from "../../ui/TextField";
import { gelenGidenApi } from "../gelen-giden-evrak/api";
import type { GidenKayitOnerisi } from "../gelen-giden-evrak/api";
import {
  ALAN_DIS_SAYI,
  ALAN_KARSI_TARAF,
  ALAN_KAYIT_NO,
  ALAN_KONU,
  ALAN_TARIH,
} from "../gelen-giden-evrak/metinler";
import {
  DUGME_EVRAK_KAYDET,
  EVRAK_KAYDI_ACIKLAMASI,
  EVRAK_KAYDI_BASLIGI,
  EVRAK_KAYDI_OKUNAMADI,
  GIDEN_KAYDEDILDI,
  GIDEN_KAYDEDILEMEDI,
  SAYI_GECERSIZ,
  kayitliMetni,
} from "./metinler";
import { SayiAlani, YazmaPenceresi, sayiOku } from "./ortak";

export default function GidenEvrakKaydiPenceresi({
  evrak,
  baglam,
  onKapat,
}: {
  /** Üretilmiş belgenin kaydı (geçerli sürüm). */
  evrak: number;
  /** Gerekçe kutusunun yarım metin bağlamı. */
  baglam: string;
  /** Vazgeçilince ve kayıttan sonra. */
  onKapat: () => void;
}) {
  const snackbar = useSnackbar();
  const [oneri, setOneri] = useState<GidenKayitOnerisi | null>(null);
  const [okunamadi, setOkunamadi] = useState<SayfaHatasi | null>(null);
  const [tarih, setTarih] = useState("");
  const [karsi, setKarsi] = useState("");
  const [konu, setKonu] = useState("");
  const [disSayi, setDisSayi] = useState("");
  const [no, setNo] = useState("");
  const [noHatasi, setNoHatasi] = useState<string | undefined>(undefined);

  useEffect(() => {
    let iptal = false;
    gelenGidenApi
      .gidenOnerisi(evrak)
      .then((o) => {
        if (iptal) return;
        setOneri(o);
        setTarih(o.tarih);
        setKarsi(o.counterparty);
        setKonu(o.subject);
        setNo(o.onerilen_no === null ? "" : String(o.onerilen_no));
      })
      .catch((e: unknown) => {
        if (!iptal) setOkunamadi(hataOku(e, EVRAK_KAYDI_OKUNAMADI));
      });
    return () => {
      iptal = true;
    };
  }, [evrak]);

  return (
    <YazmaPenceresi
      baslik={EVRAK_KAYDI_BASLIGI}
      dugme={DUGME_EVRAK_KAYDET}
      yedekHata={GIDEN_KAYDEDILEMEDI}
      baglam={baglam}
      onKapat={onKapat}
      dogrula={() => {
        // Rakam olmayan numara sessizce sıradaki numaraya dönmesin (gelen-giden kayıt penceresi gibi).
        const gecersiz = sayiOku(no) === "gecersiz";
        setNoHatasi(gecersiz ? SAYI_GECERSIZ : undefined);
        // Kayıtlı yazının ikinci kaydı da gönderilir; sunucu gerekçe ister (kullanıcı kararı AS-49).
        return oneri !== null && !gecersiz;
      }}
      onGonder={async (ek) => {
        const okunan = sayiOku(no);
        await gelenGidenApi.gidenKaydet(evrak, {
          tarih,
          counterparty: karsi.trim(),
          subject: konu.trim(),
          external_ref: disSayi.trim(),
          record_no: typeof okunan === "number" && okunan > 0 ? okunan : null,
          ...ek,
        });
        snackbar.success(GIDEN_KAYDEDILDI);
        onKapat();
      }}
      ikon="move_to_inbox"
    >
      <p className="text-body-medium text-on-surface-variant">{EVRAK_KAYDI_ACIKLAMASI}</p>
      {okunamadi && <ErrorBand hata={okunamadi} />}
      {oneri?.kayitli && (
        <p role="status" className="text-body-medium text-on-surface">
          {kayitliMetni(oneri.kayitli.yil, oneri.kayitli.kayit_no)}
        </p>
      )}
      {oneri && (
        <div className="grid gap-3 sm:grid-cols-2">
          <TextField
            label={ALAN_TARIH}
            type="date"
            value={tarih}
            onChange={(e) => setTarih(e.target.value)}
          />
          <SayiAlani etiket={ALAN_KAYIT_NO} deger={no} onDegis={setNo} hata={noHatasi} />
          <TextField
            label={ALAN_KARSI_TARAF}
            value={karsi}
            maxLength={1000}
            onChange={(e) => setKarsi(e.target.value)}
          />
          <TextField
            label={ALAN_KONU}
            value={konu}
            maxLength={1000}
            onChange={(e) => setKonu(e.target.value)}
          />
          <TextField
            label={ALAN_DIS_SAYI}
            value={disSayi}
            maxLength={64}
            onChange={(e) => setDisSayi(e.target.value)}
          />
        </div>
      )}
    </YazmaPenceresi>
  );
}
