// Kılavuz bölümü: Defterler (çapa `defterler`). Başlık, ikon ve sıra `KilavuzPage`'dedir. Adlar
// `defterler/metinler`'den ve alan adlarını paylaştığı `gelen-giden-evrak/metinler`'den. Kaynaklar: plan F3
// §6.1; tasarım §5.2.8; sözlük §1 "Defterler ekranı (F3)". Karar defterini `karar_defteri_yazma`
// (sekreter), gelen-giden evrak defterini `evrak_kaydi` yazar. Program defterlerin yerine geçmez
// (md. 13/5, 23/1-2); defterler birlik dönemine bağlı değildir.

import {
  ALAN_SAYFA_SAYISI,
  ALAN_TASDIK_GUNU,
  ALAN_TASDIK_MAKAMI,
  ALAN_TASDIK_NO,
  DUGME_DEFTER,
  GELEN_GIDEN_BASLIGI,
} from "../../gelen-giden-evrak/metinler";
import { BIRLIK_DONEMI_BASLIGI } from "../../birlik-donemi/metinler";
import {
  ALAN_ONCEKI_SON_SAYFA,
  ALAN_SON_KARAR_NO,
  ARSIV_METNI,
  BOLUM_ACIKLAMASI,
  BOLUM_BASLIGI,
  DEFTERLER_BASLIGI,
  DEFTER_IPTAL_METNI,
  DOLDU_METNI,
  DUGME_ARSIV,
  DUGME_DOLDU,
  DUGME_DUZELT,
  DUGME_IPTAL,
  DUGME_KARAR_DEFTERI,
  DUZELTME_ACIKLAMASI,
  TASDIK_UYARISI_BASLIGI,
} from "../../defterler/metinler";
import { useYetki } from "../../oturum/yetki";
import { GEREKCE_BASLIGI } from "../../uyum/metinler";
import { AltBaslik, Ekran, Ipucu, KilavuzBolumu } from "../KilavuzKabugu";
import type { BolumProps } from "../KilavuzKabugu";

export default function Defterler(bolum: BolumProps) {
  const yetki = useYetki();
  const kararYazar = yetki.acik("karar_defteri_yazma");
  const evrakYazar = yetki.acik("evrak_kaydi");
  return (
    <KilavuzBolumu {...bolum}>
      <p>
        <Ekran to="/birlik-donemi/defterler">{DEFTERLER_BASLIGI}</Ekran> ekranı birliğin tasdikli
        defterlerinden ikisinin bilgisini tutar: <strong>{BOLUM_BASLIGI.karar}</strong> ve{" "}
        <strong>{BOLUM_BASLIGI.evrak}</strong>. Kenar çubuğunda yeri yoktur; {BIRLIK_DONEMI_BASLIGI}{" "}
        ekranındaki {DEFTERLER_BASLIGI} kartından ve {GELEN_GIDEN_BASLIGI} ekranından açılır.
      </p>
      <p>
        Program <strong>karar defterinin ve gelen-giden evrak defterinin yerine geçmez</strong>:
        kararlar karar defterine el ile yazılıp imzalanır (md. 13/5), evrak da deftere ayrıca
        yazılır. Defterler birlik dönemine bağlı değildir; dönem değişince yeni yönetim kuruluna
        devredilir, programda yeniden kaydedilmez.
      </p>
      <p>
        Ekranı her hesap okur. Karar defterini sekreter, gelen-giden evrak defterini program
        yöneticisi ve yönetim kurulu rolleri yazar.
        {!kararYazar && !evrakYazar && (
          <> Bir defterin bilgisinde yanlış görürseniz program yöneticisine başvurun.</>
        )}
      </p>

      <AltBaslik>Defterin kaydı</AltBaslik>
      <p>
        {BOLUM_ACIKLAMASI.karar} {BOLUM_ACIKLAMASI.evrak}
      </p>
      {(kararYazar || evrakYazar) && (
        <ol className="list-decimal space-y-1 pl-5">
          <li>
            {kararYazar && (
              <>
                Karar defteri için “{DUGME_KARAR_DEFTERI}”{evrakYazar ? ", " : " "}
              </>
            )}
            {evrakYazar && <>gelen-giden evrak defteri için “{DUGME_DEFTER}” </>}
            düğmesine basın.
          </li>
          <li>
            <strong>{ALAN_TASDIK_MAKAMI}</strong>, <strong>{ALAN_TASDIK_GUNU}</strong>,{" "}
            <strong>{ALAN_TASDIK_NO}</strong> ve <strong>{ALAN_SAYFA_SAYISI}</strong> alanlarını
            defterin tasdik sayfasından girin. Tasdik bilgisi eksikse ya da başka bir makam
            seçildiyse “{GEREKCE_BASLIGI}” kutusu çıkar.
          </li>
          {kararYazar && (
            <li>
              Karar defterine programdan önce karar yazıldıysa <strong>{ALAN_SON_KARAR_NO}</strong>{" "}
              ve <strong>{ALAN_ONCEKI_SON_SAYFA}</strong> alanlarını doldurun; program sonraki
              numarayı bundan sonra önerir. Yeni defterde ikisini boş bırakın.
            </li>
          )}
        </ol>
      )}
      <p>
        Tasdik bilgisi eksik defterin üstünde “{TASDIK_UYARISI_BASLIGI}” durur. Birlik dönemi
        açıkken kullanımdaki defterin eksik tasdiki sekreterin, muhasibin ve program yöneticisinin
        Genel Bakış&apos;ında da tamamlanacaklar arasında görünür. Tasdik bilgisi girilince ikisi de
        kalkar.
      </p>

      <AltBaslik>Düzeltme ve defterin durumu</AltBaslik>
      {kararYazar || evrakYazar ? (
        <ul className="list-disc space-y-1 pl-5">
          <li>
            <strong>{DUGME_DUZELT}:</strong> sonradan yapılan tasdiki ve yanlış girilmiş sayfa
            sayısını yazar. {DUZELTME_ACIKLAMASI}
          </li>
          <li>
            <strong>{DUGME_DOLDU}:</strong> {DOLDU_METNI}
          </li>
          <li>
            <strong>{DUGME_ARSIV}:</strong> {ARSIV_METNI} Düğme yalnız dolan defterde görünür.
          </li>
          <li>
            <strong>{DUGME_IPTAL}:</strong> {DEFTER_IPTAL_METNI}
          </li>
        </ul>
      ) : (
        <p>
          Dolan defter dolu, sonra arşivde olarak işaretlenir; bu işaretler geri alınmaz. Yanlış
          girilmiş defter kaydı silinmez, gerekçesiyle iptal edilir.
        </p>
      )}
      <Ipucu>
        Bir kararın defterdeki sıra no&apos;su ya da sayfası yanlışsa düzeltme bu ekranda değil,
        kararın kendisinde yapılır (
        <Ekran to="/kilavuz#yk-toplantilari">Yönetim Kurulu Toplantıları</Ekran>).
      </Ipucu>
    </KilavuzBolumu>
  );
}
