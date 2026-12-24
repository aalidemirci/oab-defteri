// Kararsız kaydedilmiş çağrıya ya da temsilciye yönetim kurulu kararının sonradan bağlanması (plan F3 §7
// U34; yalnız `karar_bagi_yazma`). Yedek çağrısı, temsilci ve genel kurul çağrısı aynı pencereyi kullanır:
// yalnız seçilebilecek kararın türü ve uç değişir. Seçenekler sunucunun bağlanabilir kararlarıdır; kararın
// günü çağrıyla uyuşmuyorsa gerekçeyi sunucu ister. Bağ bir kez kurulur.

import { useState } from "react";
import type { ReactNode } from "react";

import { useSnackbar } from "../../ui/SnackbarProvider";
import type { GerekceEki } from "../genel-kurul/api";
import { YazmaPenceresi } from "../genel-kurul/ortak";
import {
  DUGME_KARAR_BAGLA,
  KARAR_BAGI_ACIKLAMASI,
  KARAR_BAGLANAMADI,
  KARAR_BAGLANDI,
  KARAR_SECIN,
} from "./metinler";
import { KararSecimi, useBaglanabilirKararlar } from "./ortak";

export default function KararBagiPenceresi({
  baslik,
  etiket,
  bosMetin,
  donem,
  tur,
  baglam,
  onBagla,
  onKapat,
  children,
}: {
  baslik: string;
  /** Karar seçiminin adı. */
  etiket: string;
  /** Bağlanabilecek karar yokken. */
  bosMetin: string;
  /** Kararın aranacağı birlik dönemi. */
  donem: number;
  /** Yalnız bu türdeki kararlar (verilmezse dönemin bütün kabul edilmiş kararları). */
  tur?: string;
  baglam: string;
  /** Kaydı yazar; başarılıysa pencereyi çağıran kapatır. */
  onBagla: (karar: number, ek: GerekceEki) => Promise<void>;
  onKapat: () => void;
  /** Kararın bağlanacağı kayıt (ör. üyenin adı). */
  children?: ReactNode;
}) {
  const snackbar = useSnackbar();
  const liste = useBaglanabilirKararlar(donem, tur);
  const [karar, setKarar] = useState("");
  const [hata, setHata] = useState<string | undefined>(undefined);

  return (
    <YazmaPenceresi
      baslik={baslik}
      dugme={DUGME_KARAR_BAGLA}
      yedekHata={KARAR_BAGLANAMADI}
      baglam={baglam}
      ikon="link"
      gonderilemez={liste.durum !== "hazir" || liste.kararlar.length === 0}
      onKapat={onKapat}
      dogrula={() => {
        setHata(karar ? undefined : KARAR_SECIN);
        return karar !== "";
      }}
      onGonder={async (ek) => {
        await onBagla(Number(karar), ek);
        snackbar.success(KARAR_BAGLANDI);
      }}
    >
      {children}
      <p className="text-body-medium text-on-surface-variant">{KARAR_BAGI_ACIKLAMASI}</p>
      <KararSecimi
        etiket={etiket}
        liste={liste}
        deger={karar}
        onDegis={(deger) => {
          setKarar(deger);
          setHata(undefined);
        }}
        bosMetin={bosMetin}
        turlu={tur === undefined}
        zorunlu
        hata={hata}
      />
    </YazmaPenceresi>
  );
}
