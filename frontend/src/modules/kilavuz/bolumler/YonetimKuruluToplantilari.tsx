// Kılavuz bölümü: Yönetim Kurulu Toplantıları ve kararlar (çapa `yk-toplantilari`). Başlık, ikon ve sıra
// `KilavuzPage`'dedir. Adlar `yonetim-kurulu/metinler`'den. Kaynaklar: plan F3 §6.1; tasarım §7.2; sözlük
// §1 "Yönetim Kurulu Toplantıları ekranı (F3)", "Yönetim kurulu kararları (F3) — ekran". Yazma adımları
// yeteneğe bağlıdır: toplantı ve karar taslağı `yk_toplanti_yazma`, defterdeki yer `karar_defteri_yazma`.
// Kabul edilmiş kararın iptali, reddedilen kararın deftere işlenmesi ve iki kararın sıra no'sunun tek
// işlemde değiştirilmesi programda yoktur; yer değiştirme boş numara üzerinden anlatılır. Alıntılar
// `docs/mevzuat/meb-okul-aile-birligi-yonetmeligi.md` ile birebirdir (md. 13/3, 13/5, 13/8).

import { DUGME_OLUSTUR, DUGME_PDF, DUGME_WORD, DUGME_YENIDEN_OLUSTUR } from "../../evrak/metinler";
import { DUGME_GOREV_BOLUMU } from "../../organlar/metinler";
import { useYetki } from "../../oturum/yetki";
import { GEREKCE_BASLIGI } from "../../uyum/metinler";
import {
  ALAN_GUNDEM,
  ALAN_KARAR_TURU,
  ALAN_MUHALEFET,
  ALAN_SAYFA,
  ALAN_SIRA_NO,
  ALAN_TOPLANTI_TURU,
  ALAN_YAPILDIGI_GUN,
  ALAN_YER,
  ALAN_ZAMAN,
  AYLAR_BASLIGI,
  CAGRI_BASLIGI,
  CIZELGE_ADI,
  DEVAMSIZLIK_ACIKLAMASI,
  DEVAMSIZLIK_BASLIGI,
  DUGME_DUSMEYI_GOZDEN_GECIR,
  DUGME_DUZELTME_KARARI,
  DUGME_FOTOGRAF_EKLE,
  DUGME_ISLENDI,
  DUGME_KARAR_DUZELT,
  DUGME_KARAR_SONUCU,
  DUGME_KATILIM,
  DUGME_KATILIM_DUZELT,
  DUGME_METIN_DUZELT,
  DUGME_PLANLA,
  DUGME_PLANLA_KAYDET,
  DUGME_SAKAT,
  DUGME_METNI_BIRAK,
  DUGME_SONUC,
  DUGME_TASLAK_EKLE,
  DUGME_TASLAK_IPTAL,
  DUGME_TOPLANTI_IPTAL,
  DUGME_YARIM_KULLAN,
  DUGME_YARIM_SIL,
  DUGME_YER_DUZELT,
  DURUM_TR,
  FOTOGRAF_ACIKLAMASI,
  KARAR_DURUMU_TR,
  KATILDI,
  LISTE_BASLIGI,
  OZURLU,
  OZURSUZ,
  PLANLA_ACIKLAMASI,
  SAKAT_ACIKLAMASI,
  SAYFA_BASLIGI,
  TOPLANTI_BELGESI_ADI,
  SONUC_ZAMANI_YARDIMI,
  TOPLANTI_IPTAL_METNI,
  YAPILDIGI_GUN_YARDIMI,
  YARIM_METIN_BASLIGI,
} from "../../yonetim-kurulu/metinler";
import { AltBaslik, Ekran, Ipucu, KilavuzBolumu, Mevzuat } from "../KilavuzKabugu";
import type { BolumProps } from "../KilavuzKabugu";

export default function YonetimKuruluToplantilari(bolum: BolumProps) {
  const yetki = useYetki();
  const toplantiYazar = yetki.acik("yk_toplanti_yazma");
  const defterYazar = yetki.acik("karar_defteri_yazma");
  return (
    <KilavuzBolumu {...bolum}>
      <p>
        <Ekran to="/yk-toplantilari">{SAYFA_BASLIGI}</Ekran> ekranı yönetim kurulunun
        toplantılarını, üyelerin katılımını ve kararları tutar; kenar çubuğunda{" "}
        <strong>Yönetim Kurulu</strong> adıyla durur. Program{" "}
        <strong>karar defterinin yerine geçmez</strong>: karar deftere el ile yazılıp imzalanır,
        ekranda karar taslağı hazırlanır ve kararın defterdeki yeri kaydedilir.
      </p>
      <Mevzuat kaynak="Yönetmelik md. 13/5">
        Yönetim kurulu kararları, karar defterine el ile yazılarak imzalanır.
      </Mevzuat>
      <p>
        Ekranı her hesap okur. Toplantıyı, katılımı ve karar taslağını program yöneticisi ve yönetim
        kurulu rolleri girer; kararın deftere işlendiğini yalnız sekreter işaretler.
        {!toplantiYazar && <> Bir kayıtta yanlış görürseniz program yöneticisine başvurun.</>}
      </p>

      <AltBaslik>Aylık toplantı</AltBaslik>
      <Mevzuat kaynak="Yönetmelik md. 13/3">
        Eğitim ve öğretim yılı içinde en az dört üyenin katılımı ile ayda bir toplanır ve karar
        yeter sayısı üçtür. Toplantılar gerektiğinde okulun eğitim ve öğretime açık olmadığı
        zamanlarda da yapılabilir.
      </Mevzuat>
      <p>
        <strong>{LISTE_BASLIGI}</strong> listesinde satıra basınca toplantının ayrıntısı açılır.
        Durumlar: {Object.values(DURUM_TR).join(" · ")}. <strong>{AYLAR_BASLIGI}</strong> bölümü her
        ders ayında toplanılıp toplanılmadığını yazar. Görev bölümü toplantısı burada planlanmaz:
        Organlar ekranında “{DUGME_GOREV_BOLUMU}” kaydedilince listeye girer (
        <Ekran to="/kilavuz#organlar">Organlar</Ekran>).
      </p>
      {toplantiYazar && (
        <>
          <AltBaslik>Toplantıyı planlamak ve sonucunu yazmak</AltBaslik>
          <ol className="list-decimal space-y-1 pl-5">
            <li>
              “{DUGME_PLANLA}” düğmesine basın; <strong>{ALAN_TOPLANTI_TURU}</strong>,{" "}
              <strong>{ALAN_ZAMAN}</strong>, <strong>{ALAN_YER}</strong> ve{" "}
              <strong>{ALAN_GUNDEM}</strong> alanlarını doldurup “{DUGME_PLANLA_KAYDET}” deyin.{" "}
              {PLANLA_ACIKLAMASI}
            </li>
            <li>
              Toplantıdan önce ya da sonra “{DUGME_TASLAK_EKLE}” düğmesiyle kararların metnini
              hazırlayın (aşağıda).
            </li>
            <li>
              Toplantıdan sonra “{DUGME_KATILIM}” düğmesine basın. Her üye için {KATILDI}, {OZURLU}{" "}
              ya da {OZURSUZ} seçin; özrün nedeni yazılmaz. <strong>{ALAN_YAPILDIGI_GUN}</strong>{" "}
              alanı: {YAPILDIGI_GUN_YARDIMI} Yanlış, “{DUGME_KATILIM_DUZELT}” düğmesiyle düzeltilir.
            </li>
            <li>
              “{DUGME_SONUC}” düğmesine basıp {DURUM_TR.YAPILDI} ya da {DURUM_TR.YETER_SAYI_YOK}{" "}
              seçin. {SONUC_ZAMANI_YARDIMI} Yeter sayıyı program katılımdan denetler. Yeter sayı
              sağlanamadıysa o toplantıda karar alınamaz, toplantının karar taslakları iptal olur.
            </li>
          </ol>
          <p>
            Yapılmayacak ya da yanlış planlanmış toplantı “{DUGME_TOPLANTI_IPTAL}” düğmesiyle iptal
            edilir. {TOPLANTI_IPTAL_METNI} Sonucu yazılmış toplantı iptal edilmez.
          </p>
        </>
      )}

      <AltBaslik>Kararlar</AltBaslik>
      <p>
        Kararlar toplantının ayrıntısındadır. Kararın durumu sırayla ilerler:{" "}
        {KARAR_DURUMU_TR.TASLAK} → {KARAR_DURUMU_TR.KABUL_EDILDI} ya da {KARAR_DURUMU_TR.REDDEDILDI}{" "}
        → kabul edilen kararda {KARAR_DURUMU_TR.DEFTERE_ISLENDI}. Yedek çağrısına, temsilciye ve
        genel kurul çağrısına yalnız kabul edilmiş ya da deftere işlenmiş karar bağlanır.
      </p>
      {toplantiYazar ? (
        <>
          <ol className="list-decimal space-y-1 pl-5">
            <li>
              “{DUGME_TASLAK_EKLE}” düğmesine basın, <strong>{ALAN_KARAR_TURU}</strong> alanını
              seçin ve deftere geçirilecek metni yazın. Metin sonra da tamamlanabilir (“
              {DUGME_METIN_DUZELT}”). Alınmayacak karar “{DUGME_TASLAK_IPTAL}” ile kapatılır.
            </li>
            <li>
              Toplantı {DURUM_TR.YAPILDI} olarak kaydedilince “{DUGME_KARAR_SONUCU}” düğmesiyle
              kabul ve ret oylarını girin. Karşı oy veren üyenin gerekçesi{" "}
              <strong>{ALAN_MUHALEFET}</strong> alanına yazılabilir. Kararın kabulünü program
              oylardan denetler.
            </li>
            <li>
              Kabul edilen kararın metninde yanlış varsa deftere işlenmeden önce “
              {DUGME_KARAR_DUZELT}” düğmesiyle düzeltin.
            </li>
          </ol>
          <p>
            Karar metni yazılırken program kilitlenir ya da kapanırsa metin kaybolmaz: karar
            penceresi yeniden açılınca “{YARIM_METIN_BASLIGI}” yazar. Metni okuyup “
            {DUGME_YARIM_KULLAN}” ya da “{DUGME_YARIM_SIL}” düğmesine basın. Pencereyi “
            {DUGME_METNI_BIRAK}” ile kapatırsanız metin silinir.
          </p>
        </>
      ) : (
        <p>Karar taslağının metnini, oylarını ve durumunu buradan okursunuz.</p>
      )}

      <AltBaslik>Kararı deftere işlemek</AltBaslik>
      {defterYazar ? (
        <>
          <ol className="list-decimal space-y-1 pl-5">
            <li>
              Kabul edilen kararı karar defterine el ile yazın ve üyelere imzalatın. Metni ekrandan
              ya da <strong>{TOPLANTI_BELGESI_ADI}</strong> belgesinden okuyabilirsiniz.
            </li>
            <li>
              Kararın “{DUGME_ISLENDI}” düğmesine basın; defterdeki <strong>{ALAN_SIRA_NO}</strong>{" "}
              ve <strong>{ALAN_SAYFA}</strong> alanlarını girin. Dolu gelen değerler öneridir:
              defterde ne yazıyorsa onu girin. Karar defteri kayıtlı değilse önce{" "}
              <Ekran to="/kilavuz#defterler">Defterler</Ekran> ekranında kaydedilir.
            </li>
            <li>
              İsterseniz “{DUGME_FOTOGRAF_EKLE}” düğmesiyle sayfayı ekleyin. {FOTOGRAF_ACIKLAMASI}
            </li>
          </ol>
          <p>
            Programa yanlış yazılmış sıra no ya da sayfa “{DUGME_YER_DUZELT}” düğmesiyle gerekçe
            yazılarak düzeltilir. Bir sıra no yalnız bir karara verilir. İki kararın sıra no&apos;su
            birbirine karıştıysa üç adımda düzeltin:
          </p>
          <ol className="list-decimal space-y-1 pl-5">
            <li>Birinci kararı deftere yazılmamış, boş bir numaraya taşıyın.</li>
            <li>İkinci karara kendi numarasını verin.</li>
            <li>Birinci karara, boşalan kendi numarasını verin.</li>
          </ol>
          <p>
            Her adımda “{GEREKCE_BASLIGI}” kutusu çıkar; düzeltmenin nedenini yazın. Son adımdan
            sonra iki kararın yerini defterle karşılaştırın.
          </p>
        </>
      ) : (
        <p>
          Sekreter kararı deftere yazıp imzalattıktan sonra sıra no&apos;sunu ve sayfasını programa
          girer; kararın altında defterdeki yeri yazar.
        </p>
      )}
      <p>
        Deftere işlenen kararın metni ve oyları artık değişmez. Defterde yazılı karar yanlışsa
        yönetim kurulu yeni bir karar alır.
        {toplantiYazar && (
          <>
            {" "}
            Bunun için kararın “{DUGME_DUZELTME_KARARI}” düğmesine basıp yeni kararın alınacağı
            toplantıyı seçin; yeni karar da deftere el ile yazılır.
          </>
        )}
      </p>
      <p>
        <strong>{KARAR_DURUMU_TR.DEFTERDE_SAKAT}</strong>, defterde yazılı olduğu hâlde toplantı ya
        da karar yeter sayısı bulunmamış karardır.{" "}
        {defterYazar && (
          <>
            Sekreter bunu “{DUGME_SAKAT}” düğmesiyle kaydeder; düğme, toplantının sonucu
            kaydedilince toplantının ayrıntısında görünür. {SAKAT_ACIKLAMASI}
          </>
        )}
      </p>
      <p>
        Yeni birlik dönemi başlayınca eski dönemin yarım kalan toplantı ve kararları, dönem kapanana
        kadar bu ekrandan bitirilir. Birlik dönemi kapandıktan sonra o dönemin toplantı ve kararları
        değişmez; yalnız kabul edilmiş kararın deftere işlendiği, defterdeki yeri ve sayfa fotoğrafı
        yazılabilir.
      </p>

      <AltBaslik>Devamsızlık</AltBaslik>
      <p>
        Üst üste özürsüz devamsızlık üyeliği sona erdirir (md. 13/6). Katılım satırlarından bu
        duruma gelen üye <strong>{DEVAMSIZLIK_BASLIGI}</strong> bölümünde görünür.{" "}
        {DEVAMSIZLIK_ACIKLAMASI}
        {yetki.acik("uyelik_dusurme") && (
          <>
            {" "}
            “{DUGME_DUSMEYI_GOZDEN_GECIR}” düğmesi üyeliğin düşme penceresini açar. Üyelik düşünce
            yedeğin çağrılması gündeme gelir (<Ekran to="/kilavuz#organlar">Organlar</Ekran>).
          </>
        )}
      </p>

      <AltBaslik>Üye sayısı azalırsa: md. 7/2 ile md. 13/8 farkı</AltBaslik>
      <Mevzuat kaynak="Yönetmelik md. 13/8">
        Yönetim kurulu üye sayısının, yedeklerle birlikte karar yeter sayısının altına düşmesi
        hâlinde, öncelikle başkan veya okul müdürü tarafından bir ay içinde genel kurul olağanüstü
        toplantıya çağrılır.
      </Mevzuat>
      <ul className="list-disc space-y-1 pl-5">
        <li>
          <strong>Md. 7/2, kurulun toplanabilmesi içindir.</strong> Üye sayısı{" "}
          <strong>toplantı</strong> yeter sayısının altına düşecekse öğrencisi okuldan ayrılan
          velinin üyeliği hemen bitmez, olağanüstü genel kurula kadar sürer. Bu, Organlar ekranında
          üyelik düşürülürken seçilir.
        </li>
        <li>
          <strong>Md. 13/8, yeni kurulun seçilmesi içindir.</strong> Üye sayısı yedekler de
          sayılınca <strong>karar</strong> yeter sayısının altına düşmüşse genel kurul bir ay içinde
          olağanüstü toplantıya çağrılır. Program sayının düştüğü günü ve son günü “{CAGRI_BASLIGI}”
          bandında yazar; çağrı <Ekran to="/kilavuz#genel-kurul">Genel Kurul</Ekran> ekranında
          kaydedilir.
        </li>
      </ul>

      <AltBaslik>Belgeler</AltBaslik>
      <p>
        Toplantının ayrıntısında <strong>{TOPLANTI_BELGESI_ADI}</strong>, listenin altında{" "}
        <strong>{CIZELGE_ADI}</strong> kartı durur. Belgeyi sekreter “{DUGME_OLUSTUR}” düğmesiyle
        oluşturur; her hesap “{DUGME_PDF}” ya da “{DUGME_WORD}” düğmesiyle kaydeder. Kayıt değişirse
        “{DUGME_YENIDEN_OLUSTUR}” yeni bir sürüm üretir.
      </p>
      <Ipucu>
        Kabul edilip deftere henüz işlenmemiş kararlar sekreterin Genel Bakış&apos;ında görünür;
        kararı deftere yazmadan “{KARAR_DURUMU_TR.DEFTERE_ISLENDI}” işaretini koymayın.
      </Ipucu>
    </KilavuzBolumu>
  );
}
