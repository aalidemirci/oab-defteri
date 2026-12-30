"""Kural paketi testleri (`kp`, tasarım §10.1 ve §10.2): D1-D8, atıf kilidi, değer tablosu, erişim.

Değer tablosu (`DEGER_TABLOSU`) korpustan ve tasarım §6.4'ten **elle** yazılmıştır, pakete bakmaz:
paketle karşılaştırılan ikinci kayıttır. Dönem bağı ve sapma-gerekçe testleri dosyanın sonundadır
(F1c'nin 3. adımı); kapanış testleri sentetik dönemle kurulur, gerçek kapanış F4'tedir.
"""

from __future__ import annotations

import hashlib
import json
import re
from copy import deepcopy
from dataclasses import dataclass
from datetime import UTC, date, datetime
from decimal import Decimal
from pathlib import Path
from string import Formatter
from types import ModuleType, SimpleNamespace
from typing import Any

import jsonschema
import pytest
from django.db import connection

from apps.oab import selectors
from apps.oab.hatalar import (
    DonemKapali,
    GerekceGerekli,
    KuralSert,
    RevizyonOnayiGerekli,
)
from apps.oab.kurallar import (
    BilinmeyenKural,
    KuralPaketiKullanilamaz,
    OlayTarihiGerekli,
    YururlukteDegerYok,
    bilgi_notu,
    denetimler,
    denetle,
    erisim,
    kural,
    yazma_kapisi,
)
from apps.oab.kurallar import genel_kurul as genel_kurul_hesabi
from apps.oab.kurallar import yukleyici as yk
from apps.oab.kurallar.dogrulayici import SemaHatasi, sema_hatalari
from apps.oab.models import (
    AssemblyCaller,
    AssemblyKind,
    AssemblyMeeting,
    AssemblyStatus,
    ComplianceItem,
    ComplianceJustification,
    ComplianceKind,
    GeneralAssembly,
    OabTerm,
    RulePackage,
    TermStatus,
)
from apps.oab.services import donem_kilidi, donemler, genel_kurul, kural_bagi, uyum
from apps.oab.tests.kurallar import atif_ortak, faz_ortak, isaret_ortak, paket_ortak
from apps.okul import denetim_izi
from apps.okul.models import (
    AuditAction,
    AuditTrail,
    CanteenMode,
    SchoolConfig,
    SchoolLevel,
    SchoolYear,
    SettlementType,
    StaffingMode,
)

SEMA: dict[str, Any] = json.loads((yk.PAKETLER_DIZINI / yk.SEMA_ADI).read_text(encoding="utf-8"))
#: Yayımlanmış revizyonlar değişmez (tasarım §6.2-1); `r1`'in sayımı ve D7 sentetik dizinleri buna bakar.
R1_DOSYA = "OAB-2023.12.r1.json"
R1: dict[str, Any] = paket_ortak.oku(R1_DOSYA)
R2_DOSYA = "OAB-2023.12.r2.json"
R2: dict[str, Any] = paket_ortak.oku(R2_DOSYA)
R3_DOSYA = "OAB-2023.12.r3.json"
R3: dict[str, Any] = paket_ortak.oku(R3_DOSYA)
#: Programla gelen bütün revizyonlar ve en yenisi: değer, atıf ve kapsam testleri en yenisine bakar
#: (plan F2 §3.3); yeni revizyon eklenince bu testler kendiliğinden ona geçer.
GERCEK = paket_ortak.REVIZYONLAR
EN_YENI = paket_ortak.EN_YENI
KURALLAR: dict[str, dict[str, Any]] = {k["id"]: k for k in EN_YENI["kurallar"]}
KORPUS = atif_ortak.korpus_kokleri(Path(__file__))
Y = "meb-okul-aile-birligi-yonetmeligi.md"
#: Tasarım §15.1 ve §15.1b'nin kullanıcı kararı kimlikleri (elle yazıldı).
KULLANICI_KARARLARI = frozenset(
    {"A-1", "KE-1", "M-5", "M-6", "B-13", "A-2", "KE-5", "KE-15", "D1", "D2", "D3", "D4", "D5"}
)

_KISA_DOSYA = {
    "Y": (Y, "madde-", False),
    "E2": (
        "meb-okul-aile-birligi-yonetmeligi-ek-2-kantin-kiralama-sozlesmesi.md",
        "genel-sartlar-madde-",
        True,
    ),
    "OKY": ("ortaogretim-kurumlari-yonetmeligi.md", "madde-", False),
    "OOIKY": ("meb-okul-oncesi-egitim-ve-ilkogretim-kurumlari-yonetmeligi.md", "madde-", False),
    "SEY": ("meb-egitim-kurumlari-sosyal-etkinlikler-yonetmeligi.md", "madde-", False),
    "RPD": ("meb-rehberlik-ve-psikolojik-danisma-hizmetleri-yonetmeligi.md", "madde-", False),
    "OSAY": ("okul-servis-araclari-yonetmeligi.md", "madde-", False),
    "UE": ("okul-servisi-calistirma-usul-esaslari.md", "madde-", False),
    "G2020": ("okul-kantinlerinde-gida-ve-hijyen-denetimi-genelgesi-2020-8.md", "bolum-a-1-", True),
    "K5510": ("5510-sosyal-sigortalar-ve-genel-saglik-sigortasi-kanunu.md", "madde-", True),
    "KDVK": ("3065-katma-deger-vergisi-kanunu.md", "madde-", False),
    "TMY": ("tasinir-mal-yonetmeligi.md", "madde-", False),
    "G2011": (
        "ogrenci-kayit-kabullerinde-bagis-alinmamasi-genelgesi-2011-40.md",
        "genelge-",
        False,
    ),
}


def _madde(kisa: str) -> dict[str, str]:
    """ "Y 17/1-a-1" → paketteki `madde` nesnesi; genelge bölümü "G2020 a" diye yazılır."""
    dosya_kisa, konum = kisa.split()
    dosya, onek, paragraf = _KISA_DOSYA[dosya_kisa]
    no, _, zincir = konum.partition("/")
    sonuc = {"capa": f"{dosya}#{onek}{no}"}
    if zincir:
        for ad, deger in zip(("fikra", "bent", "alt_bent"), zincir.split("-"), strict=False):
            sonuc[ad] = deger
    if paragraf:
        sonuc["fikra_bicimi"] = "paragraf"
    return sonuc


@dataclass(frozen=True)
class B:
    """Değer tablosunun satırı; alan adları kısaltılmadı, sıra paketle aynı."""

    deger: Any
    birim: str
    karsilastirma: str
    sert_gerekcesi: str | None
    dayanak_turu: str
    atif: tuple[str, ...]
    yururluk: str
    davranis_fazi: str = "F1c"
    kosul: dict[str, list[str]] | None = None
    karar: str | None = None
    eksik_veri: str = "tamamlanacak"
    giris: str = "F1c"
    olay_tarihi: str | None = None


HB, HD, HG, KK = "hesap_butunlugu", "hesaplanan_deger", "hukuki_gecersizlik", "kullanici_karari"
_2012, _2023 = "09.02.2012", "01.12.2023"
_LISE = {"okul.kademe": ["ORTAOGRETIM"]}
_KIRA = {"okul.kantin": ["KIRAYA_VERILIYOR"]}
_ISLETME = {"okul.kantin": ["BIRLIKCE_ISLETILIYOR"]}
_YK_KOLTUK = ("Y 12/1", "Y 11/1-a")
_DK_KOLTUK = ("Y 14/1", "Y 11/1-b")

# Satır başına bir kural: tablo paketle yan yana okunur, biçimleyici bölmesin.
# fmt: off
DEGER_TABLOSU: dict[str, B] = {
    # §6.4.1 Genel kurul (Y:137-180). `r2` (F2): sekiz ekleme; `olagan_son_ay` düzeltmesi dayanağı
    # yoruma çevirir (sınır birinci toplantının günü; plan F2 §9 S3).
    "genel_kurul.olagan_son_ay": B(10, "takvim_ayi", "en_cok", None, "yorum", ("Y 9/1",), _2012, "F2"),
    "genel_kurul.yeni_okul_ay": B(2, "ay", "en_cok", None, "lafiz", ("Y 9/1",), _2012, "F2", giris="F2"),
    "genel_kurul.ilan_en_az_gun": B(15, "gun", "en_az", None, "lafiz", ("Y 9/3", "Y 9/6"), _2012, "F2"),
    "genel_kurul.ilan_kanallari": B(["ELDEN_YAZILI", "ILAN_PANOSU", "INTERNET_SAYFASI"], "liste", "hepsi", None, "lafiz", ("Y 9/3", "Y 9/6"), _2012, "F2", giris="F2"),
    "genel_kurul.yeter_sayi_taban": B(16, "kisi", "parametre", HB, "yorum", ("Y 9/2", "Y 12/1", "Y 14/1"), _2012),
    "genel_kurul.yeter_sayi_carpan": B(4, "adet", "carpan", HB, "lafiz", ("Y 9/2", "Y 9/6"), _2012),
    "genel_kurul.kucuk_okul_carpan": B(2, "adet", "carpan", HB, "lafiz", ("Y 9/2", "Y 9/6"), _2012),
    "genel_kurul.kucuk_okul_esik": B(100, "ogrenci", "kucuktur", HB, "lafiz", ("Y 9/2", "Y 9/6"), _2012),
    "genel_kurul.ikinci_toplanti_en_gec_gun": B(30, "gun", "en_cok", None, "yorum", ("Y 9/2",), _2012, "F2"),
    "genel_kurul.ikinci_toplanti_cogunluk_aranmaz": B(True, "mantiksal", "esit", HB, "lafiz", ("Y 9/2",), _2012, "F2"),
    # Payda katılan üye sayısıdır, eşitlikte karar alınmaz (plan F2 §9 S2: yorum).
    "genel_kurul.karar_cogunlugu": B("0.50", "oran", "buyuktur", HB, "yorum", ("Y 9/2", "Y 9/6"), _2012, "F2", giris="F2"),
    "genel_kurul.gundem_degisikligi": B(True, "mantiksal", "esit", None, "lafiz", ("Y 9/4",), _2012, "F2", giris="F2"),
    "genel_kurul.olaganustu_cagiranlar": B(["YONETIM_KURULU", "OKUL_MUDURU", "DENETLEME_KURULU", "UYE_BASVURUSU", "BASKAN_VEYA_MUDUR_13_8", "MUDUR_25_2"], "liste", "liste_icinde", None, "lafiz", ("Y 9/6", "Y 13/8", "Y 14/5", "Y 25/2"), _2023, "F2", giris="F2"),
    "genel_kurul.olaganustu_basvuru_oran": B("0.10", "oran", "en_az", None, "lafiz", ("Y 9/6",), _2012, "F2", giris="F2"),
    "genel_kurul.olaganustu_gundeme_baglilik": B(True, "mantiksal", "esit", None, "lafiz", ("Y 9/6",), _2012, "F2", giris="F2"),
    "genel_kurul.divan_uye_turleri": B(["VELI", "KURSIYER"], "liste", "liste_icinde", None, "lafiz", ("Y 10/1-c",), _2023, "F2"),
    # Yürürlük 09.02.2012 DOĞRULANMADI: korpusta yalnız bugünkü metin var; 10/1-d şerhsizdir, "açık
    # oylamayla" ibaresinin (11/1-a, b) 2012 metninde bulunduğu korpustan teyit edilemedi (plan F2 §3.2).
    "genel_kurul.secim_bicimi": B(["LISTE", "ACIK_OY"], "liste", "hepsi", None, "lafiz", ("Y 10/1-d", "Y 11/1-a", "Y 11/1-b"), _2012, "F2", giris="F2"),
    # §6.4.2 Yönetim kurulu ve ortak üyelik (Y:113-116, 186-210, 396)
    "yonetim_kurulu.asil_uye": B(5, "kisi", "esit", None, "lafiz", _YK_KOLTUK, _2012),
    "yonetim_kurulu.yedek_uye": B(5, "kisi", "esit", None, "lafiz", _YK_KOLTUK, _2012),
    "yonetim_kurulu.uye_turleri": B(["VELI", "KURSIYER", "HAYIRSEVER"], "liste", "liste_icinde", HG, "lafiz", ("Y 12/1",), _2023),
    "yonetim_kurulu.okul_muduru_uye_olamaz": B(True, "mantiksal", "esit", KK, "kullanici_karari", ("Y 12/1", "Y 27/2", "Y 27/3"), _2023, karar="KE-15"),
    "yonetim_kurulu.gorev_suresi_yil": B(1, "yil", "esit", None, "lafiz", ("Y 12/2",), _2012),
    "yonetim_kurulu.gorev_bolumu_gun": B(7, "gun", "en_cok", None, "yorum", ("Y 12/3",), _2012),
    "yonetim_kurulu.gorevler": B({"BASKAN": 1, "BASKAN_YARDIMCISI": 1, "MUHASIP": 1, "SEKRETER": 1}, "tablo", "tablo", HB, "lafiz", ("Y 12/3",), _2012),
    "yonetim_kurulu.secilme_siniri": B(4, "adet", "en_cok", None, "lafiz", ("Y 12/4",), _2023),
    "yonetim_kurulu.tek_birlik": B(True, "mantiksal", "esit", None, "lafiz", ("Y 12/4",), _2012),
    "uyelik.suc_engeli": B(True, "mantiksal", "esit", None, "lafiz", ("Y 12/5", "Y 14/7"), _2023),
    "uyelik.ayrilan_veli_devam": B(True, "mantiksal", "esit", None, "lafiz", ("Y 7/2",), _2023),
    "yonetim_kurulu.yedek_cagirma": B(["OY_SIRASI"], "liste", "parametre", None, "lafiz", ("Y 13/6",), _2012),
    "yonetim_kurulu.toplanti_yeter_sayi": B(4, "kisi", "en_az", HB, "lafiz", ("Y 13/3",), _2012, "F3"),
    "yonetim_kurulu.karar_yeter_sayi": B(3, "kisi", "en_az", HB, "yorum", ("Y 13/3",), _2012, "F3"),
    "yonetim_kurulu.devamsizlik_siniri": B(3, "adet", "kucuktur", None, "yorum", ("Y 13/6",), _2012, "F3"),
    # `r3` (F3): on altı ekleme; değeri aynı yedi düzeltme (plan F3 §3, §9 S6 ve S7).
    "yonetim_kurulu.toplanti_sikligi": B(1, "adet", "en_az", None, "yorum", ("Y 13/3",), _2012, "F3", eksik_veri="sapma", giris="F3"),
    "yonetim_kurulu.olaganustu_cagri_ay": B(1, "ay", "en_cok", None, "lafiz", ("Y 13/8",), _2012, "F3", giris="F3"),
    "yonetim_kurulu.karar_defteri_noter_tasdiki": B(["NOTER"], "liste", "liste_icinde", None, "lafiz", ("Y 23/2",), _2012, eksik_veri="sapma"),
    "defter.mem_tasdiki": B(["IL_ILCE_MEM"], "liste", "liste_icinde", None, "lafiz", ("Y 23/2",), _2012, "F3", eksik_veri="sapma", giris="F3"),
    # §6.4.3 Denetleme Kurulu (Y:224-237)
    "denetleme_kurulu.asil_uye": B(3, "kisi", "esit", None, "lafiz", _DK_KOLTUK, _2012),
    "denetleme_kurulu.yedek_uye": B(3, "kisi", "esit", None, "lafiz", _DK_KOLTUK, _2012),
    "denetleme_kurulu.koltuklar": B({"VELI": {"ASIL": 1, "YEDEK": 1}, "OGRETMEN": {"ASIL": 2, "YEDEK": 2}}, "tablo", "tablo", HG, "lafiz", _DK_KOLTUK, _2023),
    "denetleme_kurulu.gorev_bolumu_gun": B(7, "gun", "en_cok", None, "yorum", ("Y 14/1",), _2012),
    "denetleme_kurulu.gorev_suresi_yil": B(1, "yil", "esit", None, "lafiz", ("Y 14/2",), _2012),
    "denetleme_kurulu.baskan_secilme_siniri": B(3, "adet", "en_cok", None, "lafiz", ("Y 14/3",), _2012),
    "denetleme_kurulu.yk_uyesi_olamaz": B(True, "mantiksal", "esit", KK, "kullanici_karari", ("Y 14/4",), _2023, karar="A-2"),
    "denetleme_kurulu.ogretmen_gorevlendirme_ay": B(4, "ay", "en_cok", None, "lafiz", ("Y 14/6",), _2012),
    # §6.4.4 Birlik temsilcileri
    "temsilci.odul_disiplin_kurulu": B({"ASIL": 1, "YEDEK": 1}, "kisi", "esit", None, "lafiz", ("OKY 185/1-ç", "OKY 186/1"), "07.09.2013", kosul=_LISE),
    "temsilci.davranis_degerlendirme_kurulu": B(1, "kisi", "esit", None, "lafiz", ("OOIKY 57/2-c",), "26.07.2014", kosul={"okul.kademe": ["ORTAOKUL"]}),
    "temsilci.sosyal_etkinlikler_kurulu": B(1, "kisi", "esit", None, "lafiz", ("SEY 6/1",), "08.06.2017"),
    "temsilci.kontenjan_komisyonu": B(1, "kisi", "esit", None, "lafiz", ("OKY 25/1-a",), "13.09.2014", kosul=_LISE),
    "temsilci.rpd_yurutme_komisyonu": B(1, "kisi", "esit", None, "yorum", ("RPD 16/2-e", "RPD 16/5"), "14.08.2020"),
    "temsilci.tasimaci_tespit_komisyonu": B(["BASKAN"], "liste", "liste_icinde", None, "lafiz", ("OSAY 3/1-m", "UE 3/1-e"), "25.10.2017"),
    "temsilci.muhammen_bedel_komisyonu": B(["BASKAN"], "liste", "liste_icinde", None, "lafiz", ("Y 19/1",), _2023),
    "temsilci.kiralama_ihale_komisyonu": B(["BASKAN"], "liste", "liste_icinde", None, "lafiz", ("Y 20/3",), _2012),
    "temsilci.pay_dagitim_komisyonu": B(2, "kisi", "parametre", None, "yorum", ("Y 17/1-b-3",), _2012),
    "temsilci.kantin_denetim_komisyonu": B(1, "kisi", "esit", None, "lafiz", ("G2020 a", "G2020 b"), "10.11.2020", kosul={"okul.kantin": ["KIRAYA_VERILIYOR", "BIRLIKCE_ISLETILIYOR"]}),
    # §6.4.5 Gelir, bağış, makbuz (Y:265, 269)
    "bagis.elden_yatirma_is_gunu": B(5, "is_gunu", "en_cok", None, "yorum", ("Y 16/3",), _2012, "F3"),
    "bagis.kayit_doneminde_toplanmaz": B(True, "mantiksal", "esit", None, "yorum", ("Y 15/2", "G2011 metni"), _2012, "F3", giris="F3"),
    "bagis.sartli_amac": B(True, "mantiksal", "esit", HB, "lafiz", ("Y 16/4",), _2012, "F3", giris="F3"),
    "bagis.ayni_teslim": B(True, "mantiksal", "esit", None, "yorum", ("Y 16/2", "TMY 16/1"), _2012, "F3", giris="F3"),
    "gelir.bankada_toplanir": B(True, "mantiksal", "esit", None, "yorum", ("Y 16/1", "Y 18/2"), _2012, "F3", giris="F3"),
    "makbuz.cilt_yaprak": B({"asil": 50, "kocan": 50}, "adet", "esit", None, "yorum", ("Y 16/5",), _2012, "F3"),
    "makbuz.seri_cilt_sira_tekil": B(True, "mantiksal", "esit", HB, "yorum", ("Y 16/5",), _2012, "F3", giris="F3"),
    "makbuz.muhur_ve_karar_kaydi": B(["MUHUR", "KARAR_KAYDI"], "liste", "hepsi", None, "yorum", ("Y 16/5", "Y 16/7"), _2012, "F3", giris="F3"),
    # §6.4.6 Harcama (Y:287)
    "harcama.alim_komisyonu_en_az": B(3, "kisi", "en_az", None, "lafiz", ("Y 18/1",), _2012),
    "harcama.alim_komisyonu_uyeleri": B(["YK_UYESI", "BIRLIK_UYESI"], "liste", "liste_icinde", None, "lafiz", ("Y 18/1",), _2012, "F4"),
    # §6.4.7 Kantin: arz bedeli ve pay (Y:280-282; EK-2 md. 7)
    "arz_bedeli.kira_oran": B("0.03", "oran", "parametre", HD, "yorum", ("Y 17/1-a-1", "E2 7/1"), _2012, "F3", kosul=_KIRA),
    "arz_bedeli.isletme_oran": B("0.01", "oran", "parametre", HD, "lafiz", ("Y 17/1-b-1",), _2012, "F5", kosul=_ISLETME),
    "arz_bedeli.sozlesme_vade_gunu": B(10, "ayin_gunu", "en_cok", None, "lafiz", ("E2 7/1",), _2023, "F3", kosul=_KIRA),
    "arz_bedeli.yonetmelik_vade_gunu": B(20, "ayin_gunu", "en_cok", None, "yorum", ("Y 17/1-a-1", "Y 17/1-b-1"), _2012, "F3"),
    "arz_bedeli.donem_ay": B(3, "ay", "parametre", HD, "yorum", ("Y 17/1-a-1", "Y 17/1-b-1", "E2 7/1"), _2012, "F3", giris="F3"),
    "arz_bedeli.takip_sorumlulari": B(["OKUL_MUDURU", "BIRLIK_BASKANI"], "liste", "hepsi", None, "yorum", ("Y 17/1-b-5",), _2012, "F3", giris="F3"),
    "pay_dagitimi.genel": B({"birlik": "0.80", "ilce": "0.10", "il": "0.10"}, "oran", "tablo", HD, "lafiz", ("Y 17/1-a-2", "Y 17/1-b-2", "E2 7/2"), _2012, "F3", kosul={"okul.yerlesim_turu": ["BUYUKSEHIR", "DIGER"]}),
    "pay_dagitimi.il_merkezi": B({"birlik": "0.80", "ilce": "0.00", "il": "0.20"}, "oran", "tablo", HD, "yorum", ("Y 17/1-a-2", "Y 17/1-b-2"), _2012, "F3", kosul={"okul.yerlesim_turu": ["IL_MERKEZI_BUYUKSEHIR_DEGIL"]}),
    "kira.odeme_gunleri": B({"ilk": 5, "son": 15}, "ayin_gunu", "aralik", None, "yorum", ("E2 4/1", "E2 7/2"), _2023, "F3", giris="F3"),
    "kira.yariyil_ayi_carpani": B("0.5", "oran", "carpan", HD, "yorum", ("E2 4/1",), _2023, "F3", giris="F3"),
    "kira.ay_sayisi": B([9, 12], "ay", "liste_icinde", None, "lafiz", ("E2 4/1", "Y 19/3"), _2023, "F3", giris="F3", olay_tarihi="imza_gunu"),
    "kira.dekont_teslimi": B(True, "mantiksal", "esit", None, "lafiz", ("E2 7/2", "E2 7/1"), _2023, "F3", giris="F3"),
    # 7103 sayılı Kanunun 30. maddesi yayımı günü yürürlüğe girdi (RG 27.03.2018, 2. mükerrer; 7103 sayılı Kanun md. 93/1-g).
    "kantin.kdv_istisnasi": B(True, "mantiksal", "esit", HD, "lafiz", ("KDVK 17/4-d",), "27.03.2018", "F3", kosul=_KIRA, giris="F3"),
    # §6.4.8 Kantin (Y:398)
    "kantin.isletmede_vergi_uyarisi": B(True, "mantiksal", "esit", None, "lafiz", ("Y 23/3",), _2012, kosul=_ISLETME),
    # §6.4.10 Personel (5510:60, 43; Y:72)
    "personel.sgk_saklama_yil": B(10, "yil", "parametre", HD, "yorum", ("K5510 86/2", "K5510 12/1", "Y 5/1"), "16.06.2006", "F8", kosul={"okul.personel": ["DOGRUDAN_ISVEREN"]}),
}
# fmt: on


def _deger_parametreleri(kimlikler: list[str]) -> list[Any]:
    return [pytest.param(kid, id=kid, marks=pytest.mark.kural_deger(kid)) for kid in kimlikler]


def _kopya() -> dict[str, Any]:
    return deepcopy(R1)


def _bul(icerik: dict[str, Any], kid: str) -> dict[str, Any]:
    return next(k for k in icerik["kurallar"] if k["id"] == kid)


def _d1(icerik: Any) -> list[str]:
    return denetimler.d1_sema(icerik, SEMA)


def _paket_dizini(hedef: Path, *icerikler: dict[str, Any], sema: Any = None) -> Path:
    """Şema, revizyon dosyaları ve doğru özetli MANIFEST taşıyan sentetik paket dizini."""
    hedef.mkdir(parents=True, exist_ok=True)
    sema_ham = (
        (yk.PAKETLER_DIZINI / yk.SEMA_ADI).read_bytes()
        if sema is None
        else json.dumps(sema).encode("utf-8")
    )
    (hedef / yk.SEMA_ADI).write_bytes(sema_ham)
    satirlar = []
    for icerik in icerikler:
        ad = f"{icerik['paket']}.r{icerik['rev']}.json"
        ham = json.dumps(icerik, ensure_ascii=False).encode("utf-8")
        (hedef / ad).write_bytes(ham)
        satirlar.append({"dosya": ad, "sha256": hashlib.sha256(ham).hexdigest()})
    manifest = {
        "surum": 1,
        "sema_sha256": hashlib.sha256(sema_ham).hexdigest(),
        "paketler": satirlar,
    }
    (hedef / yk.MANIFEST_ADI).write_text(json.dumps(manifest), "utf-8")
    return hedef


# ======================================================================= sayım


def _dagilim(degerler: list[str]) -> dict[str, int]:
    return {d: degerler.count(d) for d in set(degerler)}


def test_r1_kural_sayimi() -> None:
    """Tasarım §6.4.11: r1 = 55 kural; 17 sert, 38 uyarı; 37 davranışı F1c, 18'i sonra.

    `r1` dosyasından sayılır: yayımlanmış revizyon değişmez, en yeni revizyon ondan büyüktür."""
    kurallar = R1["kurallar"]
    assert (R1["rev"], len(kurallar)) == (1, 55)
    assert sum(k["tur"] == "sert" for k in kurallar) == 17
    assert sum(k["tur"] == "uyari" for k in kurallar) == 38
    assert sum(k["davranis_fazi"] == "F1c" for k in kurallar) == 37
    fazlar = [k["davranis_fazi"] for k in kurallar if k["davranis_fazi"] != "F1c"]
    assert {f: fazlar.count(f) for f in set(fazlar)} == {
        "F2": 5,
        "F3": 10,
        "F4": 1,
        "F5": 1,
        "F8": 1,
    }
    assert {k["giris"] for k in kurallar} == {"F1c"}


#: `r2`'nin (F2) sekiz eklemesi (tasarım §6.4.1, plan F2 §3.2).
R2_EKLENEN = frozenset(
    {
        "genel_kurul.yeni_okul_ay",
        "genel_kurul.ilan_kanallari",
        "genel_kurul.karar_cogunlugu",
        "genel_kurul.gundem_degisikligi",
        "genel_kurul.olaganustu_cagiranlar",
        "genel_kurul.olaganustu_basvuru_oran",
        "genel_kurul.olaganustu_gundeme_baglilik",
        "genel_kurul.secim_bicimi",
    }
)


def test_r2_kural_sayimi() -> None:
    """Plan F2 §3: r2 = 63 kural (55 + 8); 18 sert, 45 uyarı; giriş F1c 55, F2 8; davranış fazı F1c 37,
    F2 13, F3 10, F4 1, F5 1, F8 1."""
    kurallar = R2["kurallar"]
    assert (R2["rev"], len(kurallar)) == (2, 63)
    assert sum(k["tur"] == "sert" for k in kurallar) == 18
    assert sum(k["tur"] == "uyari" for k in kurallar) == 45
    assert _dagilim([k["giris"] for k in kurallar]) == {"F1c": 55, "F2": 8}
    assert {k["id"] for k in kurallar if k["giris"] == "F2"} == R2_EKLENEN
    assert _dagilim([k["davranis_fazi"] for k in kurallar]) == {
        "F1c": 37,
        "F2": 13,
        "F3": 10,
        "F4": 1,
        "F5": 1,
        "F8": 1,
    }
    sertler = {k["id"] for k in kurallar if k["tur"] == "sert"}
    assert sertler - {k["id"] for k in R1["kurallar"] if k["tur"] == "sert"} == {
        "genel_kurul.karar_cogunlugu"
    }


def test_r2_degisiklikleri_sekiz_ekleme_ve_bir_duzeltme() -> None:
    """`r1`'in 55 kuralı `olagan_son_ay` dışında aynen taşınır; düzeltme değeri ve aralığı korur
    (plan F2 §9 S3: dayanak yorum, sınır birinci toplantının günü)."""
    beyan = {(s["id"], s["tur"]) for s in R2["degisiklikler"]}
    assert beyan == {(kid, "ekleme") for kid in R2_EKLENEN} | {
        ("genel_kurul.olagan_son_ay", "duzeltme")
    }
    assert len(R2["degisiklikler"]) == 9
    assert denetimler.d2_kimlik(R2, R1) == []
    r2 = {k["id"]: k for k in R2["kurallar"]}
    for once in R1["kurallar"]:
        if once["id"] != "genel_kurul.olagan_son_ay":
            assert r2[once["id"]] == once, once["id"]
    once, simdi = _bul(R1, "genel_kurul.olagan_son_ay"), r2["genel_kurul.olagan_son_ay"]
    assert (simdi["deger"], simdi["yururluk"]) == (once["deger"], once["yururluk"])
    assert (once["dayanak_turu"], simdi["dayanak_turu"]) == ("lafiz", "yorum")
    assert "birinci toplantının günü" in simdi["yorum"]
    assert "birinci toplantının günü" in simdi["uyari_metni"]


#: `r3`'ün (F3) on altı eklemesi: tasarımda girişi F3 olan on üç kural ve plan F3 §9 S6'nın üç uyarısı.
R3_EKLENEN = frozenset(
    {
        "yonetim_kurulu.toplanti_sikligi",
        "yonetim_kurulu.olaganustu_cagri_ay",
        "bagis.kayit_doneminde_toplanmaz",
        "bagis.sartli_amac",
        "bagis.ayni_teslim",
        "makbuz.seri_cilt_sira_tekil",
        "makbuz.muhur_ve_karar_kaydi",
        "arz_bedeli.donem_ay",
        "arz_bedeli.takip_sorumlulari",
        "kira.odeme_gunleri",
        "kira.yariyil_ayi_carpani",
        "kira.ay_sayisi",
        "kantin.kdv_istisnasi",
        "defter.mem_tasdiki",
        "gelir.bankada_toplanir",
        "kira.dekont_teslimi",
    }
)
#: `r3`'ün yalnız uyarı metni değişen düzeltmesi: metin ödenmemiş bedeli de anlatır (F3a-1 denetimi).
R3_METNI_DUZELTILEN = "arz_bedeli.sozlesme_vade_gunu"
#: `r3`'ün yedi düzeltmesi: değer ve yürürlük aynı; altısının dayanağı yorum (plan F3 §9 S7).
R3_DUZELTILEN = frozenset(
    {
        R3_METNI_DUZELTILEN,
        "yonetim_kurulu.karar_yeter_sayi",
        "yonetim_kurulu.devamsizlik_siniri",
        "makbuz.cilt_yaprak",
        "arz_bedeli.kira_oran",
        "arz_bedeli.yonetmelik_vade_gunu",
        "pay_dagitimi.il_merkezi",
    }
)


def test_r3_kural_sayimi() -> None:
    """Plan F3 §3 ve §9 S6 (a): r3 = 79 kural (63 + 16); 23 sert, 56 uyarı; giriş F1c 55, F2 8, F3 16;
    davranış fazı F1c 37, F2 13, F3 26, F4 1, F5 1, F8 1."""
    kurallar = R3["kurallar"]
    assert (R3["rev"], len(kurallar)) == (3, 79)
    assert _dagilim([k["tur"] for k in kurallar]) == {"sert": 23, "uyari": 56}
    assert _dagilim([k["giris"] for k in kurallar]) == {"F1c": 55, "F2": 8, "F3": 16}
    assert {k["id"] for k in kurallar if k["giris"] == "F3"} == R3_EKLENEN
    assert _dagilim([k["davranis_fazi"] for k in kurallar]) == {
        "F1c": 37,
        "F2": 13,
        "F3": 26,
        "F4": 1,
        "F5": 1,
        "F8": 1,
    }
    sertler = {k["id"] for k in kurallar if k["tur"] == "sert"}
    assert sertler - {k["id"] for k in R2["kurallar"] if k["tur"] == "sert"} == {
        "bagis.sartli_amac",
        "makbuz.seri_cilt_sira_tekil",
        "arz_bedeli.donem_ay",
        "kira.yariyil_ayi_carpani",
        "kantin.kdv_istisnasi",
    }


def test_r3_degisiklikleri_on_alti_ekleme_ve_yedi_duzeltme() -> None:
    """`r2`'nin düzeltilmeyen her kuralı aynen taşınır; düzeltilenin yalnız metinleri ve dayanak türü
    değişir: hesaba ve uyarının doğmasına giren alanlar aynıdır (plan F3 §9 S7)."""
    beyan = {(s["id"], s["tur"]) for s in R3["degisiklikler"]}
    assert beyan == {(kid, "ekleme") for kid in R3_EKLENEN} | {
        (kid, "duzeltme") for kid in R3_DUZELTILEN
    }
    assert len(R3["degisiklikler"]) == len(beyan) == 23
    assert denetimler.d2_kimlik(R3, R2) == []
    r3 = {k["id"]: k for k in R3["kurallar"]}
    for once in R2["kurallar"]:
        simdi = r3[once["id"]]
        if once["id"] not in R3_DUZELTILEN:
            assert simdi == once, once["id"]
            continue
        degisen = {ad for ad in once.keys() | simdi.keys() if once.get(ad) != simdi.get(ad)}
        if once["id"] == R3_METNI_DUZELTILEN:
            assert degisen == {"uyari_metni"}
            continue
        assert "yorum" in degisen, once["id"]
        assert degisen <= {"aciklama", "dayanak_turu", "uyari_metni", "yorum"}, once["id"]
        assert simdi["dayanak_turu"] == "yorum", once["id"]


# ======================================================================= değer tablosu


def test_deger_tablosu_paketin_butun_kimliklerini_kapsar() -> None:
    assert set(DEGER_TABLOSU) == set(KURALLAR)


@pytest.mark.parametrize("kid", _deger_parametreleri(sorted(DEGER_TABLOSU)))
def test_deger_tablosu(kid: str) -> None:
    """Tasarım §10.1 çift kayıt: paket elle yazılmış tabloyla birebir aynı."""
    b = DEGER_TABLOSU[kid]
    k = KURALLAR[kid]
    assert k["deger"] == b.deger and type(k["deger"]) is type(b.deger)
    assert (k["birim"], k["karsilastirma"]) == (b.birim, b.karsilastirma)
    assert k["tur"] == ("sert" if b.sert_gerekcesi else "uyari")
    assert k.get("sert_gerekcesi") == b.sert_gerekcesi
    assert k["dayanak_turu"] == b.dayanak_turu
    assert [k["madde"], *k.get("ek_madde", [])] == [_madde(a) for a in b.atif]
    assert k["yururluk"] == {"baslangic": b.yururluk, "bitis": None}
    assert (k["giris"], k["davranis_fazi"]) == (b.giris, b.davranis_fazi)
    assert k.get("kosul") == b.kosul
    assert (k.get("karar") or {}).get("kimlik") == b.karar
    assert k.get("olay_tarihi") == b.olay_tarihi
    assert k["eksik_veri"] == b.eksik_veri and k["toplu_gerekce"] is True


# ======================================================================= D1


def test_sema_gecerli() -> None:
    """Programla gelen her revizyon bugünkü şemadan geçer: `r1` şemanın eklemeleriyle de geçerlidir
    (`hepsi`, `buyuktur`; `sema_surumu` 1'de kalır, plan F2 §3.3)."""
    jsonschema.Draft202012Validator.check_schema(SEMA)
    assert [icerik["rev"] for icerik in GERCEK] == list(range(1, len(GERCEK) + 1))
    assert len(GERCEK) >= 3
    for icerik in GERCEK:
        assert icerik["sema_surumu"] == 1
        assert not list(jsonschema.Draft202012Validator(SEMA).iter_errors(icerik))
        assert _d1(icerik) == []


def test_sema_hepsi_ve_buyuktur_karsilastirmalarini_tanir() -> None:
    """Yeni karşılaştırmalar kendi değer türleriyle geçerlidir: `hepsi` liste, `buyuktur` tamsayı
    ya da ondalık dize (r1'in kurallarına yazılarak; `sema_surumu` 1'de kalır)."""
    karsilastirmalar = SEMA["$defs"]["kural"]["properties"]["karsilastirma"]["enum"]
    assert {"hepsi", "buyuktur"} <= set(karsilastirmalar)
    for kid, ad in (
        ("genel_kurul.divan_uye_turleri", "hepsi"),  # liste değer
        ("genel_kurul.ilan_en_az_gun", "buyuktur"),  # tamsayı değer
        ("arz_bedeli.kira_oran", "buyuktur"),  # ondalık dize değer
    ):
        icerik = _kopya()
        _bul(icerik, kid)["karsilastirma"] = ad
        assert sema_hatalari(icerik, SEMA) == [], (kid, ad)
        assert not list(jsonschema.Draft202012Validator(SEMA).iter_errors(icerik)), (kid, ad)
        assert _d1(icerik) == [], (kid, ad)


def test_sema_aralik_ve_tamsayi_listesini_tanir() -> None:
    """`r3`'ün iki yeni değer biçimi (plan F3 §3.3): `aralik` yalnız `{ilk, son}` tamsayı nesnesiyle,
    tamsayı listesi yalnız `liste_icinde` ile geçerlidir."""
    for kars, deger, gecerli in (
        ("aralik", {"ilk": 5, "son": 15}, True),
        ("aralik", {"ilk": 5}, False),
        ("aralik", {"ilk": 5, "son": 15, "orta": 10}, False),
        ("aralik", {"ilk": "5", "son": "15"}, False),
        ("aralik", 5, False),
        ("aralik", [5, 15], False),
        ("liste_icinde", [9, 12], True),
        ("liste_icinde", [9, 9], False),
        ("liste_icinde", [9, "ON_IKI"], False),
        ("liste_icinde", [True], False),
        ("hepsi", [9, 12], False),
        ("esit", [9, 12], False),
        ("parametre", [9, 12], False),
    ):
        icerik = _kopya()
        _kural0(icerik).update(karsilastirma=kars, deger=deger)
        hatalar = sema_hatalari(icerik, SEMA)
        assert (hatalar == []) is gecerli, (kars, deger, hatalar)
        jsonschema_hatali = bool(list(jsonschema.Draft202012Validator(SEMA).iter_errors(icerik)))
        assert jsonschema_hatali is not gecerli, (kars, deger)
        if not gecerli:
            assert any(".deger" in satir for satir in hatalar), (kars, deger)


#: Karşılaştırmayla değer türünün uyuşmadığı yazımlar; `denetle`ye kalmadan açılışta (D1) düşer.
_UYUMSUZ_KARSILASTIRMALAR = [
    ("genel_kurul.ilan_en_az_gun", "hepsi"),  # küme karşılaştırması, tamsayı değer
    ("genel_kurul.ilan_en_az_gun", "liste_icinde"),
    ("genel_kurul.divan_uye_turleri", "buyuktur"),  # sıralı karşılaştırma, liste değer
    ("genel_kurul.divan_uye_turleri", "en_az"),
    ("pay_dagitimi.genel", "en_cok"),  # sıralı karşılaştırma, tablo değer
    ("yonetim_kurulu.karar_defteri_noter_tasdiki", "kucuktur"),
]


@pytest.mark.parametrize(
    ("kid", "ad"), _UYUMSUZ_KARSILASTIRMALAR, ids=[f"{k}-{a}" for k, a in _UYUMSUZ_KARSILASTIRMALAR]
)
def test_sema_karsilastirmayla_uyusmayan_degeri_reddeder(kid: str, ad: str) -> None:
    icerik = _kopya()
    _bul(icerik, kid)["karsilastirma"] = ad
    assert list(jsonschema.Draft202012Validator(SEMA).iter_errors(icerik))
    assert any(".deger" in satir for satir in sema_hatalari(icerik, SEMA))
    assert _d1(icerik)


def test_uyumsuz_karsilastirmali_paket_yuklenmez(tmp_path: Path) -> None:
    """Değer türüyle uyuşmayan karşılaştırma `denetle` çağrılınca değil, yüklemede (D1) yakalanır."""
    icerik = _kopya()
    _kural0(icerik)["karsilastirma"] = "hepsi"
    durum = yk.yukle(_paket_dizini(tmp_path, icerik))
    assert durum.yuklendi is False and durum.en_yeni is None
    assert any("(D1)" in satir and ".deger" in satir for satir in durum.hatalar)


def _boz(degistir: Any) -> dict[str, Any]:
    icerik = _kopya()
    degistir(icerik)
    return icerik


def _kural0(icerik: dict[str, Any]) -> dict[str, Any]:
    return _bul(icerik, "genel_kurul.ilan_en_az_gun")


def _sil(sozluk: dict[str, Any], ad: str) -> None:
    del sozluk[ad]


_BOZUK_ORNEKLER = {
    "zorunlu_ust_alan_yok": lambda i: _sil(i, "korpus_teyit"),
    "tanimsiz_ust_alan": lambda i: i.update(fazla=1),
    "paket_bicimi": lambda i: i.update(paket="OAB-2023"),
    "rev_sifir": lambda i: i.update(rev=0),
    "sema_surumu": lambda i: i.update(sema_surumu=2),
    "bos_kurallar": lambda i: i.update(kurallar=[]),
    "kural_alani_yok": lambda i: _sil(_kural0(i), "giris"),
    "kural_fazla_alan": lambda i: _kural0(i).update(fazla=True),
    "birim_disi": lambda i: _kural0(i).update(birim="saat"),
    "karsilastirma_disi": lambda i: _kural0(i).update(karsilastirma="yaklasik"),
    "tur_disi": lambda i: _kural0(i).update(tur="bilgi"),
    "deger_serbest_metin": lambda i: _kural0(i).update(deger="on bes"),
    "deger_null": lambda i: _kural0(i).update(deger=None),
    "deger_bos_liste": lambda i: _kural0(i).update(deger=[]),
    "deger_liste_yinelenen": lambda i: _kural0(i).update(deger=["VELI", "VELI"]),
    "deger_liste_kucuk_harf": lambda i: _kural0(i).update(deger=["veli"]),
    "hepsi_tamsayi_deger": lambda i: _kural0(i).update(karsilastirma="hepsi"),
    "liste_icinde_ondalik_deger": lambda i: _bul(i, "arz_bedeli.kira_oran").update(
        karsilastirma="liste_icinde"
    ),
    "buyuktur_liste_deger": lambda i: _bul(i, "genel_kurul.divan_uye_turleri").update(
        karsilastirma="buyuktur"
    ),
    "en_az_mantiksal_deger": lambda i: _bul(i, "yonetim_kurulu.karar_defteri_noter_tasdiki").update(
        karsilastirma="en_az", deger=True
    ),
    "en_cok_tablo_deger": lambda i: _bul(i, "pay_dagitimi.genel").update(karsilastirma="en_cok"),
    "oran_tamsayi": lambda i: _bul(i, "arz_bedeli.kira_oran").update(deger=3),
    "oran_tablo_tamsayi": lambda i: _bul(i, "pay_dagitimi.genel").update(deger={"birlik": 1}),
    "kimlik_alan_disi": lambda i: _kural0(i).update(id="kulup.ad"),
    "kimlik_iki_nokta": lambda i: _kural0(i).update(id="genel_kurul.a.b"),
    "kimlik_buyuk_harf": lambda i: _kural0(i).update(id="genel_kurul.Ilan"),
    "capa_bicimi": lambda i: _kural0(i)["madde"].update(capa="madde-9"),
    "bent_fikrasiz": lambda i: _kural0(i).update(madde={"capa": f"{Y}#madde-9", "bent": "a"}),
    "alt_bent_bentsiz": lambda i: _kural0(i).update(
        madde={"capa": f"{Y}#madde-9", "fikra": "1", "alt_bent": "1"}
    ),
    "fikra_bicimi_disi": lambda i: _kural0(i)["madde"].update(fikra_bicimi="serbest"),
    "tarih_bicimi": lambda i: _kural0(i)["yururluk"].update(baslangic="2012-02-09"),
    "bitis_alani_yok": lambda i: _sil(_kural0(i)["yururluk"], "bitis"),
    "faz_disi": lambda i: _kural0(i).update(giris="F9"),
    "eksik_veri_disi": lambda i: _kural0(i).update(eksik_veri="yok"),
    "toplu_gerekce_metin": lambda i: _kural0(i).update(toplu_gerekce="evet"),
    "kosul_anahtari_disi": lambda i: _kural0(i).update(kosul={"okul.tur": ["A"]}),
    "kosul_degeri_disi": lambda i: _kural0(i).update(kosul={"okul.kantin": ["KIRALIK"]}),
    "kosul_bos": lambda i: _kural0(i).update(kosul={"okul.kantin": []}),
    "kosul_yinelenen": lambda i: _kural0(i).update(
        kosul={"okul.kantin": ["KANTIN_YOK", "KANTIN_YOK"]}
    ),
    "uyaride_metin_yok": lambda i: _sil(_kural0(i), "uyari_metni"),
    "uyarida_sert_gerekcesi": lambda i: _kural0(i).update(sert_gerekcesi="hesap_butunlugu"),
    "lafizda_yorum": lambda i: _kural0(i).update(yorum="not"),
    "lafizda_karar": lambda i: _kural0(i).update(karar={"kimlik": "A-2", "tarih": "31.10.2026"}),
    "karar_kimlik_bicimi": lambda i: _bul(i, "denetleme_kurulu.yk_uyesi_olamaz")["karar"].update(
        kimlik="a2"
    ),
    "degisiklik_turu_disi": lambda i: i["degisiklikler"][0].update(tur="silme"),
}


@pytest.mark.parametrize("ad", sorted(_BOZUK_ORNEKLER))
def test_kucuk_dogrulayici_jsonschema_ile_ayni_sonucu_verir(ad: str) -> None:
    """Plan F1c kararları: açılıştaki doğrulayıcı `jsonschema`'nın verdiği sonucu verir."""
    icerik = _boz(_BOZUK_ORNEKLER[ad])
    jsonschema_hatali = bool(list(jsonschema.Draft202012Validator(SEMA).iter_errors(icerik)))
    assert jsonschema_hatali is True
    assert bool(sema_hatalari(icerik, SEMA)) is jsonschema_hatali


@pytest.mark.parametrize(
    "ornek",
    [1, 1.0, True, None, "0.03", [], {}, {"a": 1}, {"a": {"b": "0.1"}}, ["A", "A"], ["A"], [9, 12]],
)
def test_kucuk_dogrulayici_deger_tanimini_jsonschema_gibi_okur(ornek: Any) -> None:
    sema = {**SEMA, "$ref": "#/$defs/deger"}
    for anahtar in ("type", "additionalProperties", "required", "properties"):
        sema.pop(anahtar)
    beklenen = bool(list(jsonschema.Draft202012Validator(sema).iter_errors(ornek)))
    assert bool(sema_hatalari(ornek, sema)) is beklenen


@pytest.mark.parametrize(
    "sema",
    [{"oneOf": []}, {"format": "date"}, {"$ref": "http://dis/kaynak"}, {"type": "tamsayi"}],
)
def test_dogrulayici_tanimadigi_semayi_reddeder(sema: dict[str, Any]) -> None:
    """Şemaya eklenen yeni anahtar sessizce denetimsiz kalmaz."""
    with pytest.raises(SemaHatasi):
        sema_hatalari({"a": 1}, sema)


def test_jsonschema_uretim_bagimliligi_degil() -> None:
    backend = Path(yk.__file__).resolve().parents[3]
    assert "jsonschema" not in (backend / "requirements.txt").read_text(encoding="utf-8")
    for yol in (backend / "apps" / "oab" / "kurallar").glob("*.py"):
        assert "import jsonschema" not in yol.read_text(encoding="utf-8"), yol


def test_ondalik_dize_kayan_nokta_yok() -> None:
    for icerik in GERCEK:
        assert denetimler._kayan_noktalar(icerik, "$") == []
    for kid, deger in (
        ("arz_bedeli.kira_oran", 0.03),
        ("pay_dagitimi.genel", {"birlik": 0.8, "ilce": 0.1, "il": 0.1}),
    ):
        icerik = _kopya()
        _bul(icerik, kid)["deger"] = deger
        assert _d1(icerik)
    # `1.0` şemada tamsayı sayılır; kayan nokta denetimi yine yakalar.
    icerik = _kopya()
    _kural0(icerik)["deger"] = 15.0
    assert any("kayan nokta" in satir for satir in _d1(icerik))


def test_sert_kuralda_gerekce_zorunlu() -> None:
    icerik = _kopya()
    del _bul(icerik, "genel_kurul.yeter_sayi_taban")["sert_gerekcesi"]
    assert _d1(icerik)
    sertler = EN_YENI["kurallar"]
    assert {k["sert_gerekcesi"] for k in sertler if k["tur"] == "sert"} == {HB, HD, HG, KK}


def test_kullanici_karari_kuralinda_karar_zorunlu() -> None:
    icerik = _kopya()
    del _bul(icerik, "denetleme_kurulu.yk_uyesi_olamaz")["karar"]
    assert _d1(icerik)


def test_yorum_kuralinda_yorum_zorunlu() -> None:
    icerik = _kopya()
    del _bul(icerik, "yonetim_kurulu.gorev_bolumu_gun")["yorum"]
    assert _d1(icerik)


def test_davranis_fazi_giristen_once_olamaz() -> None:
    icerik = _kopya()
    k = _kural0(icerik)
    k["giris"], k["davranis_fazi"] = "F3", "F2"
    assert any("davranis_fazi" in satir for satir in _d1(icerik))


def test_takvimde_olmayan_tarih_reddedilir() -> None:
    icerik = _kopya()
    _kural0(icerik)["yururluk"]["baslangic"] = "31.02.2012"
    assert any("takvimde olmayan" in satir for satir in _d1(icerik))


def test_tanimsiz_yer_tutucu_reddedilir() -> None:
    icerik = _kopya()
    _kural0(icerik)["uyari_metni"] = "En az {sinir} gün."
    assert any("yer tutucu" in satir for satir in _d1(icerik))


def test_kosul_anahtar_ve_degerleri_sozlukte() -> None:
    sozluk = SEMA["$defs"]["kosul"]["properties"]
    assert set(sozluk) == {
        "okul.kademe",
        "okul.yerlesim_turu",
        "okul.kantin",
        "okul.personel",
        "etkinlik.duzenleyen",
        "personel.sozlesme_turu",
    }
    for k in EN_YENI["kurallar"]:
        for anahtar, degerler in k.get("kosul", {}).items():
            assert set(degerler) <= set(sozluk[anahtar]["items"]["enum"]), k["id"]


@pytest.mark.parametrize(
    ("anahtar", "enum"),
    [
        ("okul.kademe", SchoolLevel),
        ("okul.yerlesim_turu", SettlementType),
        ("okul.kantin", CanteenMode),
        ("okul.personel", StaffingMode),
    ],
)
def test_kosul_degerleri_okul_karti_enumlariyla_ayni(anahtar: str, enum: Any) -> None:
    assert set(SEMA["$defs"]["kosul"]["properties"][anahtar]["items"]["enum"]) == set(enum.values)


# ======================================================================= D2


def test_kimlik_bicimi_ve_tekillik() -> None:
    """Programla gelen revizyon zinciri D2'den geçer: her revizyon bir öncekiyle karşılaştırılır."""
    for onceki, icerik in zip((None, *GERCEK), GERCEK, strict=False):
        assert denetimler.d2_kimlik(icerik, onceki) == [], icerik["rev"]
    icerik = _kopya()
    icerik["kurallar"].append(deepcopy(_kural0(icerik)))
    assert any("aynı aralıkla" in satir for satir in denetimler.d2_kimlik(icerik))


def _ikinci_kayit(icerik: dict[str, Any], baslangic: str, deger: Any = 20) -> dict[str, Any]:
    kayit = deepcopy(_kural0(icerik))
    kayit["yururluk"] = {"baslangic": baslangic, "bitis": None}
    kayit["deger"] = deger
    icerik["kurallar"].append(kayit)
    return kayit


def test_yururluk_araliklari_cakismaz() -> None:
    icerik = _kopya()
    _ikinci_kayit(icerik, "01.01.2025")
    assert any("çakışıyor" in s for s in denetimler.d2_kimlik(icerik))
    _kural0(icerik)["yururluk"]["bitis"] = "31.12.2024"
    assert not any("çakışıyor" in s for s in denetimler.d2_kimlik(icerik))
    _kural0(icerik)["yururluk"]["bitis"] = "01.01.2025"
    assert any("çakışıyor" in s for s in denetimler.d2_kimlik(icerik))


def _r2(degistir: Any, *beyan: tuple[str, str]) -> dict[str, Any]:
    icerik = _kopya()
    icerik["rev"] = 2
    degistir(icerik)
    icerik["degisiklikler"] = [{"id": kid, "tur": tur} for kid, tur in beyan]
    return icerik


def test_yayimlanmis_kimlik_silinmemis() -> None:
    def sil(icerik: dict[str, Any]) -> None:
        icerik["kurallar"] = [k for k in icerik["kurallar"] if k["id"] != "makbuz.cilt_yaprak"]

    assert any("silinmiş" in s for s in denetimler.d2_kimlik(_r2(sil), R1))


def test_duzeltme_kaydi_ayni_araligin_yerini_alir() -> None:
    """Tasarım §6.2-3a: aynı aralıkla düzeltme çakışma sayılmaz, beyansızı reddedilir."""

    def duzelt(icerik: dict[str, Any]) -> None:
        _kural0(icerik)["deger"] = 16

    kid = "genel_kurul.ilan_en_az_gun"
    assert denetimler.d2_kimlik(_r2(duzelt, (kid, "duzeltme")), R1) == []
    assert any("beyanı tutmuyor" in s for s in denetimler.d2_kimlik(_r2(duzelt), R1))
    assert any(
        "beyanı tutmuyor" in s for s in denetimler.d2_kimlik(_r2(duzelt, (kid, "ekleme")), R1)
    )


def test_degisiklikler_onceki_revizyonla_tutarli() -> None:
    kid = "genel_kurul.ilan_en_az_gun"

    def deger_degisti(icerik: dict[str, Any]) -> None:
        _kural0(icerik)["yururluk"]["bitis"] = "31.12.2024"
        _ikinci_kayit(icerik, "01.01.2025")

    def bitti(icerik: dict[str, Any]) -> None:
        _kural0(icerik)["yururluk"]["bitis"] = "31.12.2024"

    def eklendi(icerik: dict[str, Any]) -> None:
        yeni = deepcopy(_kural0(icerik))
        yeni["id"] = "genel_kurul.yeni_kural"
        icerik["kurallar"].append(yeni)

    assert denetimler.d2_kimlik(_r2(deger_degisti, (kid, "deger_degisikligi")), R1) == []
    assert denetimler.d2_kimlik(_r2(bitti, (kid, "bitis")), R1) == []
    assert denetimler.d2_kimlik(_r2(eklendi, ("genel_kurul.yeni_kural", "ekleme")), R1) == []
    # Değişiklik yokken beyan ve revizyon atlama.
    assert any(
        "beyanı tutmuyor" in s
        for s in denetimler.d2_kimlik(_r2(lambda _: None, (kid, "bitis")), R1)
    )
    atlayan = _r2(lambda _: None)
    atlayan["rev"] = 3
    assert any("bir fazlası" in s for s in denetimler.d2_kimlik(atlayan, R1))
    # r1'de bütün kimlikler `ekleme` beyan edilir; pakette olmayan kimlik beyan edilemez.
    eksik_beyan = _kopya()
    eksik_beyan["degisiklikler"].pop()
    assert denetimler.d2_kimlik(eksik_beyan)
    yabanci = _kopya()
    yabanci["degisiklikler"].append({"id": "kantin.yok", "tur": "ekleme"})
    assert any("olmayan kimlik" in s for s in denetimler.d2_kimlik(yabanci))


# ======================================================================= D3


@pytest.mark.parametrize("kid", _deger_parametreleri(sorted(KURALLAR)))
def test_atif_kilidi(kid: str) -> None:
    k = KURALLAR[kid]
    for madde in atif_ortak.butun_maddeler(k):
        assert atif_ortak.d3_capa_hatalari(madde, k, KORPUS) == [], madde


def _atif_kurali() -> dict[str, Any]:
    return deepcopy(_kural0(R1))


def test_bozuk_capa_yakalanir() -> None:
    hatalar = atif_ortak.d3_capa_hatalari({"capa": f"{Y}#madde-99"}, _atif_kurali(), KORPUS)
    assert any("çapa yok" in satir for satir in hatalar)
    assert atif_ortak.d3_capa_hatalari({"capa": "yok.md#madde-1"}, _atif_kurali(), KORPUS)


def test_bilgi_dizini_atfi_reddedilir(tmp_path: Path) -> None:
    (tmp_path / "bilgi").mkdir()
    (tmp_path / "bilgi" / "ozelge.md").write_text('<a id="madde-1"></a>\n', "utf-8")
    hatalar = atif_ortak.d3_capa_hatalari(
        {"capa": "bilgi/ozelge.md#madde-1"}, _atif_kurali(), tmp_path
    )
    assert any("bilgi/" in satir for satir in hatalar)


def test_draft_dosya_atfi_reddedilir(tmp_path: Path) -> None:
    (tmp_path / ".draft-x.md").write_text('<a id="madde-1"></a>\n', "utf-8")
    hatalar = atif_ortak.d3_capa_hatalari({"capa": ".draft-x.md#madde-1"}, _atif_kurali(), tmp_path)
    assert any("taslak" in satir for satir in hatalar)


def test_denetim_rehberi_atfi_reddedilir(tmp_path: Path) -> None:
    (tmp_path / "r.md").write_text(
        '---\nbelge-turu: "denetim rehberi"\n---\n<a id="m"></a>\n', "utf-8"
    )
    assert any(
        "denetim rehberi" in s
        for s in atif_ortak.d3_capa_hatalari({"capa": "r.md#m"}, _atif_kurali(), tmp_path)
    )


def test_yururlukten_kalkmis_metinde_bitis_zorunlu(tmp_path: Path) -> None:
    (tmp_path / "m.md").write_text('---\nyururlukte: false\n---\n<a id="m"></a>\n', "utf-8")
    kural_ = _atif_kurali()
    assert atif_ortak.d3_capa_hatalari({"capa": "m.md#m"}, kural_, tmp_path)
    kural_["yururluk"]["bitis"] = "31.12.2024"
    assert atif_ortak.d3_capa_hatalari({"capa": "m.md#m"}, kural_, tmp_path) == []


def test_kullanici_karari_kimligi_listede() -> None:
    kararlar = {k["karar"]["kimlik"] for k in EN_YENI["kurallar"] if "karar" in k}
    assert kararlar == {"A-2", "KE-15"}
    assert kararlar <= KULLANICI_KARARLARI
    assert "X-9" not in KULLANICI_KARARLARI


# ======================================================================= D4


@pytest.mark.parametrize("kid", sorted(KURALLAR), ids=str)
def test_fikra_bent_kilidi(kid: str) -> None:
    for madde in atif_ortak.butun_maddeler(KURALLAR[kid]):
        assert atif_ortak.d4_fikra_hatalari(madde, KORPUS) == [], madde


def test_cok_fikrali_maddede_fikra_zorunlu() -> None:
    hatalar = atif_ortak.d4_fikra_hatalari({"capa": f"{Y}#madde-9"}, KORPUS)
    assert any("fıkra boş olamaz" in satir for satir in hatalar)
    assert atif_ortak.d4_fikra_hatalari({"capa": f"{Y}#madde-9", "fikra": "7"}, KORPUS)
    ek2 = _madde("E2 7")
    assert any("fıkra boş olamaz" in s for s in atif_ortak.d4_fikra_hatalari(ek2, KORPUS))


def test_paragraf_bicimli_fikra() -> None:
    assert atif_ortak.d4_fikra_hatalari(_madde("E2 7/1"), KORPUS) == []
    assert atif_ortak.d4_fikra_hatalari(_madde("E2 7/5"), KORPUS) == []
    # Başlık satırı (`###`) sayılmaz: 6. paragraf yoktur.
    assert any("paragraf yok" in s for s in atif_ortak.d4_fikra_hatalari(_madde("E2 7/6"), KORPUS))
    dosya = "4857-is-kanunu.md"
    md17 = (KORPUS / dosya).read_text("utf-8")
    govde = atif_ortak.madde_govdesi(md17, "madde-17")
    assert govde is not None
    bolumler = atif_ortak.paragraflar(govde)
    # Bent satırları ve "feshedilmiş sayılır." ikinci paragraftadır.
    assert "İş sözleşmeleri;" in bolumler[1] and "feshedilmiş sayılır." in bolumler[1]
    for ad, fikra in (("madde-17", "2"), ("madde-17", "3"), ("madde-53", "4")):
        assert (
            atif_ortak.d4_fikra_hatalari(
                {"capa": f"{dosya}#{ad}", "fikra": fikra, "fikra_bicimi": "paragraf"}, KORPUS
            )
            == []
        )
    assert (
        atif_ortak.d4_fikra_hatalari(
            {"capa": f"{dosya}#madde-17", "fikra": "2", "bent": "d", "fikra_bicimi": "paragraf"},
            KORPUS,
        )
        == []
    )


def test_kanunun_numarali_fikrasi() -> None:
    """KDVK md. 17 `(n)` taşımaz: `4. Diğer İstisnalar:` fıkradır, d bendi onun penceresindedir."""
    assert atif_ortak.d4_fikra_hatalari(_madde("KDVK 17/4-d"), KORPUS) == []
    for kisa in ("KDVK 17/3-d", "KDVK 17/4-e"):
        assert atif_ortak.d4_fikra_hatalari(_madde(kisa), KORPUS), kisa
    # Başka kanunda numaralı satır bent ya da alt satırdır, fıkra sayılmaz.
    for capa, fikra in (
        ("193-gelir-vergisi-kanunu.md#madde-94", "6"),
        ("2429-ulusal-bayram-ve-genel-tatiller-hakkinda-kanun.md#madde-2", "1"),
    ):
        assert atif_ortak.d4_fikra_hatalari({"capa": capa, "fikra": fikra}, KORPUS), capa


def test_fikrasiz_genelge_atfi_yalniz_tek_capali_listede(tmp_path: Path) -> None:
    """Plan F3 §7 U13: `1-`, `2-` maddeli genelgeye fıkrasız atıf yalnız adı yazılı genelgede geçer."""
    assert atif_ortak.d4_fikra_hatalari(_madde("G2011 metni"), KORPUS) == []
    kok = _sentetik(tmp_path, "1- Birinci.\n\n2- İkinci.")
    hatalar = atif_ortak.d4_fikra_hatalari({"capa": "s.md#madde-1"}, kok)
    assert any("fıkra boş olamaz" in satir for satir in hatalar)
    assert atif_ortak.d4_fikra_hatalari({"capa": "s.md#madde-1", "fikra": "2"}, kok)
    # Fıkrasız geçilebilen her çapanın atıfta basılacak konumu yazılıdır, fazlası da yoktur.
    assert set(erisim._TEK_CAPALI_KONUMLAR) == set(atif_ortak.TEK_CAPALI_GENELGELER)


def test_mulga_fikraya_atif_yakalanir() -> None:
    hatalar = atif_ortak.d4_fikra_hatalari({"capa": f"{Y}#madde-20", "fikra": "10"}, KORPUS)
    assert any("mülga" in satir for satir in hatalar)


def _sentetik(tmp_path: Path, govde: str) -> Path:
    (tmp_path / "s.md").write_text(
        f'<a id="madde-1"></a>\n{govde}\n<a id="madde-2"></a>\n', "utf-8"
    )
    return tmp_path


def test_mulga_bende_atif_yakalanir(tmp_path: Path) -> None:
    kok = _sentetik(tmp_path, "MADDE 1 – (1) Giriş;\n\na) (Mülga:RG-1/1/2020-1)\n\nb) Yürürlükte.")
    hatalar = atif_ortak.d4_fikra_hatalari({"capa": "s.md#madde-1", "fikra": "1", "bent": "a"}, kok)
    assert any("mülga" in satir for satir in hatalar)
    assert (
        atif_ortak.d4_fikra_hatalari({"capa": "s.md#madde-1", "fikra": "1", "bent": "b"}, kok) == []
    )


def test_bent_kendi_fikrasinda_aranir(tmp_path: Path) -> None:
    kok = _sentetik(tmp_path, "MADDE 1 – (1) Giriş;\n\na) Birinci.\n\n(2) İkinci fıkra.")
    assert (
        atif_ortak.d4_fikra_hatalari({"capa": "s.md#madde-1", "fikra": "1", "bent": "a"}, kok) == []
    )
    assert atif_ortak.d4_fikra_hatalari({"capa": "s.md#madde-1", "fikra": "2", "bent": "a"}, kok)


def test_alt_bent_satir_icinde_aranir() -> None:
    temel = {"capa": f"{Y}#madde-17", "fikra": "1", "bent": "b"}
    assert atif_ortak.d4_fikra_hatalari({**temel, "alt_bent": "3"}, KORPUS) == []
    assert atif_ortak.d4_fikra_hatalari({**temel, "alt_bent": "9"}, KORPUS)


OSAY = "okul-servis-araclari-yonetmeligi.md#madde-5"


def test_yd_bende_atif_yakalanir() -> None:
    hatalar = atif_ortak.d4_fikra_hatalari({"capa": OSAY, "fikra": "2", "bent": "b"}, KORPUS)
    assert any("yürütmesi durdurulan" in satir for satir in hatalar)


def test_yd_ibareye_atif_yakalanir() -> None:
    dosya = _KISA_DOSYA["E2"][0]
    hatalar = atif_ortak.d4_fikra_hatalari(
        {"capa": f"{dosya}#ozel-sartlar-madde-1", "fikra": "1", "fikra_bicimi": "paragraf"}, KORPUS
    )
    assert any("yürütmesi durdurulan" in satir for satir in hatalar)


def test_yeniden_duzenlenen_iptal_bent_gecer(tmp_path: Path) -> None:
    assert atif_ortak.d4_fikra_hatalari({"capa": OSAY, "fikra": "2", "bent": "d"}, KORPUS) == []
    kok = _sentetik(tmp_path, "MADDE 1 – (1) Giriş;\n\na) (Danıştay kararı ile iptal bent) Eski.")
    hatalar = atif_ortak.d4_fikra_hatalari({"capa": "s.md#madde-1", "fikra": "1", "bent": "a"}, kok)
    assert any("iptal" in satir for satir in hatalar)


# ======================================================================= D5


def test_yeter_sayi_tabani_bilesimle_tutarli() -> None:
    for gercek in GERCEK:
        assert denetimler.d5_tutarlilik(gercek) == []
    icerik = _kopya()
    _bul(icerik, "genel_kurul.yeter_sayi_taban")["deger"] = 15
    assert any("yeter_sayi_taban" in s for s in denetimler.d5_tutarlilik(icerik))
    icerik = _kopya()
    _bul(icerik, "yonetim_kurulu.asil_uye")["deger"] = 6
    assert any("yeter_sayi_taban" in s for s in denetimler.d5_tutarlilik(icerik))


def test_koltuklar_bilesimle_tutarli() -> None:
    icerik = _kopya()
    _bul(icerik, "denetleme_kurulu.koltuklar")["deger"]["OGRETMEN"]["ASIL"] = 3
    assert any("koltuklar" in s for s in denetimler.d5_tutarlilik(icerik))


def test_pay_tablolari_toplami_bir() -> None:
    icerik = _kopya()
    _bul(icerik, "pay_dagitimi.genel")["deger"]["il"] = "0.11"
    assert any("pay_dagitimi.genel" in s for s in denetimler.d5_tutarlilik(icerik))


def test_arz_vadeleri_sirali() -> None:
    icerik = _kopya()
    _bul(icerik, "arz_bedeli.sozlesme_vade_gunu")["deger"] = 20
    assert any("vade" in s for s in denetimler.d5_tutarlilik(icerik))


def test_kira_odeme_gunleri_sirali() -> None:
    for ilk, gecerli in ((14, True), (15, False), (16, False)):
        icerik = deepcopy(R3)
        _bul(icerik, "kira.odeme_gunleri")["deger"]["ilk"] = ilk
        assert (denetimler.d5_tutarlilik(icerik) == []) is gecerli, ilk


def test_arz_donemi_yili_tam_boler() -> None:
    for ay, gecerli in ((3, True), (12, True), (5, False), (24, False), (0, False)):
        icerik = deepcopy(R3)
        _bul(icerik, "arz_bedeli.donem_ay")["deger"] = ay
        assert (denetimler.d5_tutarlilik(icerik) == []) is gecerli, ay


def test_yeter_sayi_carpani_kucuk_okul_carpanindan_buyuk() -> None:
    icerik = _kopya()
    _bul(icerik, "genel_kurul.yeter_sayi_carpan")["deger"] = 2
    assert any("carpan" in s for s in denetimler.d5_tutarlilik(icerik))


def test_ek3_azami_toplami_25() -> None:
    """EK-3 kuralı F6'da gelir; o güne dek denetim atlanır, gelince dişlidir."""
    assert "servis.ek3_kriter_azami_puan" not in KURALLAR
    icerik = _kopya()
    yeni = deepcopy(_kural0(icerik))
    yeni["id"] = "servis.ek3_kriter_azami_puan"
    yeni["deger"] = {"a": 5, "b": 5, "c": 5, "d": 5, "e": 5}
    icerik["kurallar"].append(yeni)
    assert denetimler.d5_tutarlilik(icerik) == []
    yeni["deger"]["e"] = 6
    assert any("25" in s for s in denetimler.d5_tutarlilik(icerik))


# ======================================================================= D6


def test_isaretler_pyproject_markers_listesinde(pytestconfig: pytest.Config) -> None:
    """Tasarım §6.3 D6: iki işaret kayıtlıdır; kayıtsız işaret toplama hatasıdır."""
    kayitli = {satir.split(":", 1)[0] for satir in pytestconfig.getini("markers")}
    assert {"kural_deger", "kural_davranis"} <= kayitli
    assert pytestconfig.getini("strict_markers") is True


def _kural_isaretleri() -> dict[str, set[str]]:
    return isaret_ortak.kural_isaretleri(isaret_ortak.kural_test_modulleri())


def _backend() -> Path:
    return Path(yk.__file__).resolve().parents[3]


def test_koddaki_kural_cagrilari_pakette() -> None:
    kimlikler, okunamayan = isaret_ortak.koddaki_kural_cagrilari(
        [_backend() / "apps", _backend() / "shared"]
    )
    assert okunamayan == []
    assert kimlikler  # okul kartı bilgisi bugünden çağırır
    assert kimlikler <= set(KURALLAR), kimlikler - set(KURALLAR)


def test_kural_cagrisi_taramasi_kimligi_okur() -> None:
    kaynak = (
        'SABIT = "bagis.a"\n'
        'x = kural("genel_kurul.b")\n'
        'y = erisim.denetle("harcama.c", 3)\n'
        "z = bilgi_notu(SABIT)\n"
        "t = kural(degisken)\n"
    )
    kimlikler, sabitsiz = isaret_ortak.kural_cagrilari(kaynak)
    assert kimlikler == {"bagis.a", "genel_kurul.b", "harcama.c"}
    assert sabitsiz == [5]


def test_her_kuralin_deger_testi_var() -> None:
    isaretler = _kural_isaretleri()
    assert isaretler["kural_deger"] == set(KURALLAR)
    assert isaretler["kural_davranis"] <= set(KURALLAR)


def test_davranis_fazi_gelen_kuralin_davranis_testi_var() -> None:
    fazlar = {k["id"]: k["davranis_fazi"] for k in EN_YENI["kurallar"]}
    gelenler = faz_ortak.fazi_gelenler(fazlar)
    assert gelenler <= _kural_isaretleri()["kural_davranis"]


@pytest.mark.parametrize(
    ("gecerli", "beklenen"),
    [
        ("F1b", {"F1b_kurali"}),
        ("F1c", {"F1b_kurali", "F1c_kurali"}),
        ("F2", {"F1b_kurali", "F1c_kurali", "F2_kurali"}),
        ("F8+", {"F1b_kurali", "F1c_kurali", "F2_kurali", "F8+_kurali"}),
    ],
)
def test_fazi_gelenler_gecerli_faza_esit_ya_da_kucuk_olanlardir(
    gecerli: str, beklenen: set[str]
) -> None:
    """Tasarım §6.3 D6: `davranis_fazi` geçerli faza eşit ya da küçük olan kural istenir."""
    fazlar = {"F1b_kurali": "F1b", "F1c_kurali": "F1c", "F2_kurali": "F2", "F8+_kurali": "F8+"}
    assert faz_ortak.fazi_gelenler(fazlar, gecerli=gecerli) == beklenen


def test_bilinmeyen_faz_yazim_hatasidir() -> None:
    """Yanlış yazılmış faz "henüz gelmedi" sayılıp testi sessizce kapatmaz."""
    with pytest.raises(ValueError, match="F9"):
        faz_ortak.fazi_gelenler({"kural": "F9"})


def test_gecerli_faz_sirada_tanimlidir() -> None:
    assert faz_ortak.GECERLI_FAZ in faz_ortak.FAZ_SIRASI
    assert len(set(faz_ortak.FAZ_SIRASI)) == len(faz_ortak.FAZ_SIRASI)


def test_f1c_kurallarinin_davranis_testi_tamam() -> None:
    """F1c'nin 6. adımının "Bitti" ölçütü (plan F1c-6): geçerli faz F1c olunca istenen 36 kuralın
    hepsinin davranış testi vardır. `GECERLI_FAZ` evrakla birlikte 10. adımda F1c oldu:
    `test_davranis_fazi_gelen_kuralin_davranis_testi_var` bu kümeyi kendiliğinden ister. 8. adımda
    karar defterinin noter tasdiki kurala bağlandı (36 → 37; plan F1c 8. adım notları)."""
    fazlar = {k["id"]: k["davranis_fazi"] for k in EN_YENI["kurallar"]}
    gelenler = faz_ortak.fazi_gelenler(fazlar, gecerli="F1c")
    assert len(gelenler) == 37
    assert gelenler - _kural_isaretleri()["kural_davranis"] == set()


def test_f2_kurallarinin_davranis_testi_tamam() -> None:
    """F2 kapısı (plan F2 §2, 13. adım): geçerli faz F2'dir ve varsayılan süzme F1c'nin 37 kuralına
    `r2`'nin davranış fazı F2 olan 13 kuralını katar (50); hepsinin davranış testi vardır. Değer
    yanlışlıkla F1c'ye dönerse küme küçülür ve bu test düşer (alt küme denetimi bunu yakalamaz)."""
    assert faz_ortak.GECERLI_FAZ == "F2"
    fazlar = {k["id"]: k["davranis_fazi"] for k in EN_YENI["kurallar"]}
    gelenler = faz_ortak.fazi_gelenler(fazlar)
    assert gelenler == faz_ortak.fazi_gelenler(fazlar, gecerli="F2")
    assert len(gelenler) == 50
    assert gelenler - _kural_isaretleri()["kural_davranis"] == set()


def test_davranis_kolu_eksik_isarette_dislidir() -> None:
    """Davranış kolu dişlidir: işareti olmayan bir F1c kuralı kümeden düşünce eksik görünür."""
    fazlar = {k["id"]: k["davranis_fazi"] for k in EN_YENI["kurallar"]}
    gelenler = faz_ortak.fazi_gelenler(fazlar, gecerli="F1c")
    isaretli = _kural_isaretleri()["kural_davranis"] - {"temsilci.pay_dagitim_komisyonu"}
    assert gelenler - isaretli == {"temsilci.pay_dagitim_komisyonu"}


def _sahte_modul() -> ModuleType:
    modul = ModuleType("sahte")

    @pytest.mark.kural_davranis("a.b")
    def test_bir() -> None: ...

    @pytest.mark.parametrize(
        "x", [pytest.param("c", marks=pytest.mark.kural_deger("c.d")), pytest.param("e")]
    )
    def test_iki(x: str) -> None: ...

    def test_uc() -> None: ...

    vars(modul).update(test_bir=test_bir, test_iki=test_iki, test_uc=test_uc)
    return modul


def test_isaret_taramasi_parametre_isaretlerini_gorur() -> None:
    assert isaret_ortak.modul_isaretleri(_sahte_modul()) == {
        ("kural_davranis", "a.b"),
        ("kural_deger", "c.d"),
    }


def test_kimliksiz_isaret_yazim_hatasidir() -> None:
    modul = ModuleType("sahte")

    @pytest.mark.kural_deger()
    def test_bos() -> None: ...

    vars(modul).update(test_bos=test_bos)
    with pytest.raises(ValueError, match="tek bir kural kimliği"):
        isaret_ortak.modul_isaretleri(modul)


# ======================================================================= D7


#: Yayımlanmış revizyonun bayt özeti: dosya bir daha değişmez (tasarım §6.2-1), MANIFEST yeniden
#: üretilse de bu satır tutmalıdır. Yeni revizyon program sürümüyle yayımlanınca buraya eklenir.
YAYIMLANMIS_OZETLER = {
    R1_DOSYA: "e0ba5c776da96b5aa9bec39f6a5f9152c53101f9334f64fdecee32011228b68a",
    R2_DOSYA: "a27dc43ea26ff8a7d312e06428c0a4604863d775f87e55b52fea064a63211e22",
    R3_DOSYA: "286443ffdfcce54386a4c5d7010cde86b20a2930310b61fc7ac97d68f6ff5c0a",
}


def test_dagitilan_paket_ozeti() -> None:
    """D7: MANIFEST dizindeki bütün revizyonları sırasıyla ve bayt özetleriyle taşır."""
    manifest = json.loads((yk.PAKETLER_DIZINI / yk.MANIFEST_ADI).read_text("utf-8"))
    diskteki = sorted(
        (yol.name for yol in yk.PAKETLER_DIZINI.glob("OAB-*.r*.json")), key=yk._ad_parcalari
    )
    assert diskteki == list(paket_ortak.DOSYALAR) and set(YAYIMLANMIS_OZETLER) == set(diskteki)
    assert manifest["paketler"] == [
        {"dosya": ad, "sha256": hashlib.sha256((yk.PAKETLER_DIZINI / ad).read_bytes()).hexdigest()}
        for ad in diskteki
    ]
    ozetler = {satir["dosya"]: satir["sha256"] for satir in manifest["paketler"]}
    for ad, ozet in YAYIMLANMIS_OZETLER.items():
        assert ozetler[ad] == ozet, ad
    sema_ham = (yk.PAKETLER_DIZINI / yk.SEMA_ADI).read_bytes()
    assert manifest["sema_sha256"] == hashlib.sha256(sema_ham).hexdigest()
    durum = yk.yukle()
    assert durum.yuklendi is True
    assert [(p.kimlik, p.rev) for p in durum.paketler] == [
        (icerik["paket"], icerik["rev"]) for icerik in GERCEK
    ]
    assert durum.en_yeni is not None and durum.en_yeni.icerik == EN_YENI


def test_ozeti_tutmayan_paket_yuklenmez(tmp_path: Path) -> None:
    dizin = _paket_dizini(tmp_path, _kopya())
    (dizin / R1_DOSYA).write_bytes((dizin / R1_DOSYA).read_bytes() + b" ")
    durum = yk.yukle(dizin)
    assert durum.yuklendi is False and durum.en_yeni is None
    assert any("D7" in satir for satir in durum.hatalar)


def test_ozeti_tutmayan_sema_yuklenmez(tmp_path: Path) -> None:
    """Şema da MANIFEST kapsamındadır: gevşetilmiş şema D1'i sessizce açamaz."""
    dizin = _paket_dizini(tmp_path, _kopya())
    (dizin / yk.SEMA_ADI).write_bytes((dizin / yk.SEMA_ADI).read_bytes() + b" ")
    durum = yk.yukle(dizin)
    assert durum.yuklendi is False
    assert any(yk.SEMA_ADI in satir and "D7" in satir for satir in durum.hatalar)


def test_sema_ozeti_olmayan_manifest_yuklenmez(tmp_path: Path) -> None:
    dizin = _paket_dizini(tmp_path, _kopya())
    manifest = json.loads((dizin / yk.MANIFEST_ADI).read_text("utf-8"))
    del manifest["sema_sha256"]
    (dizin / yk.MANIFEST_ADI).write_text(json.dumps(manifest), "utf-8")
    assert yk.yukle(dizin).yuklendi is False


def test_manifestte_olmayan_paket_yuklenmez(tmp_path: Path) -> None:
    dizin = _paket_dizini(tmp_path, _kopya())
    (dizin / "OAB-2023.12.r2.json").write_text("{}", "utf-8")
    assert yk.yukle(dizin).yuklendi is False


def test_dosya_adi_icerikle_tutmali(tmp_path: Path) -> None:
    dizin = _paket_dizini(tmp_path, _kopya())
    (dizin / R1_DOSYA).rename(dizin / "OAB-2023.12.r5.json")
    manifest = json.loads((dizin / yk.MANIFEST_ADI).read_text("utf-8"))
    manifest["paketler"][0]["dosya"] = "OAB-2023.12.r5.json"
    (dizin / yk.MANIFEST_ADI).write_text(json.dumps(manifest), "utf-8")
    assert any("dosya adı" in s for s in yk.yukle(dizin).hatalar)


@pytest.mark.parametrize(
    ("ham", "ileti"),
    [(b'{"a": 1, "a": 2}', "Yinelenen"), (b'{"a": NaN}', "olmayan sayı")],
)
def test_kati_json(ham: bytes, ileti: str) -> None:
    with pytest.raises(ValueError, match=ileti):
        yk.json_coz(ham)


def test_kanonik_icerik_ozeti_anahtar_sirasindan_bagimsiz() -> None:
    """`content_sha256` kanonik JSON'un özetidir: `JSONField` gidiş-dönüşü baytı korumaz."""
    ters = dict(reversed(list(R1.items())))
    assert yk.icerik_ozeti(ters) == yk.icerik_ozeti(R1)
    degisik = _kopya()
    degisik["rev"] = 2
    assert yk.icerik_ozeti(degisik) != yk.icerik_ozeti(R1)


def test_acilista_bozuk_revizyon_butun_paketi_kapatir(tmp_path: Path) -> None:
    """Herhangi bir revizyon denetimden geçemezse yazma kapalı (fail-closed)."""
    bozuk = _kopya()
    bozuk["rev"] = 2
    bozuk["degisiklikler"] = []
    _bul(bozuk, "genel_kurul.yeter_sayi_taban")["deger"] = 15
    durum = yk.yukle(_paket_dizini(tmp_path, _kopya(), bozuk))
    assert durum.yuklendi is False
    assert any("(D2)" in s for s in durum.hatalar) and any("(D5)" in s for s in durum.hatalar)


def test_semaya_uyup_d5te_patlayan_deger_programi_dusurmez(tmp_path: Path) -> None:
    """`koltuklar.deger=5` şemadan geçer, D5 okurken `AttributeError` verir: durum "yüklenemedi"."""
    bozuk = _kopya()
    _bul(bozuk, "denetleme_kurulu.koltuklar")["deger"] = 5
    assert _d1(bozuk) == []
    durum = yk.yukle(_paket_dizini(tmp_path, bozuk))
    assert durum.yuklendi is False and durum.en_yeni is None
    assert any("AttributeError" in satir for satir in durum.hatalar)


@pytest.mark.parametrize(
    "sema",
    [
        pytest.param([], id="dizi"),
        pytest.param({"properties": {"paket": {"pattern": "("}}}, id="bozuk_pattern"),
    ],
)
def test_bozuk_sema_programi_dusurmez(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, sema: Any
) -> None:
    """Özeti tutan ama okunamayan şema: açılış hata yükseltmez, durum "yüklenemedi"."""
    monkeypatch.setattr(yk._Onbellek, "durum", None)
    durum = yk.ac(_paket_dizini(tmp_path, _kopya(), sema=sema))
    assert durum.yuklendi is False
    assert durum.hatalar and "okunamadı" in durum.hatalar[0]


def test_en_yeni_revizyon_okunur(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    r2 = _r2(lambda i: _kural0(i).update(deger=16), ("genel_kurul.ilan_en_az_gun", "duzeltme"))
    monkeypatch.setattr(yk._Onbellek, "durum", yk.yukle(_paket_dizini(tmp_path, _kopya(), r2)))
    assert kural("genel_kurul.ilan_en_az_gun") == 16
    assert denetle("genel_kurul.ilan_en_az_gun", 20)["rev"] == 2


def test_gercek_acilis_ac_islevi_durumu_yeniler(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    monkeypatch.setattr(yk._Onbellek, "durum", None)
    with caplog.at_level("ERROR"):
        assert yk.ac(tmp_path).yuklendi is False
    assert "Kural paketi denetimi" in caplog.text
    assert yk.ac().yuklendi is True
    assert yk.durum().en_yeni is not None


# ======================================================================= D8


def _d8_sayilari() -> tuple[set[int], set[str]]:
    return isaret_ortak.paket_sayilari(k for icerik in GERCEK for k in icerik["kurallar"])


def test_sabit_taramasi() -> None:
    tamsayilar, ondaliklar = _d8_sayilari()
    assert {2, 4, 15, 16, 30} <= tamsayilar and {"0.03", "0.80", "0.10", "0.50"} <= ondaliklar
    oab = _backend() / "apps" / "oab"
    assert isaret_ortak.oab_sabit_bulgulari(oab, tamsayilar, ondaliklar, izinli=set()) == []


def test_sabit_taramasi_kaliplari_yakalar() -> None:
    tamsayilar, ondaliklar = _d8_sayilari()
    kaynak = (
        'a = Decimal("0.03")\n'
        'b = "0.80"\n'
        "c = timedelta(days=15)\n"
        "d = taban * 4\n"
        "e = timedelta(days=37)\n"
        "f = x * 37\n"
    )
    assert isaret_ortak.sabit_bulgulari(kaynak, tamsayilar, ondaliklar) == [
        (1, '"0.03"'),
        (2, '"0.80"'),
        (3, "timedelta(days=15)"),
        (4, "* 4"),
    ]


def test_sabit_taramasi_izin_listesine_uyar(tmp_path: Path) -> None:
    (tmp_path / "servis.py").write_text("c = x * 4\n", "utf-8")
    tamsayilar, ondaliklar = _d8_sayilari()
    assert isaret_ortak.oab_sabit_bulgulari(tmp_path, tamsayilar, ondaliklar, set())
    assert (
        isaret_ortak.oab_sabit_bulgulari(tmp_path, tamsayilar, ondaliklar, {("servis.py", "* 4")})
        == []
    )


# ======================================================================= erişim


@pytest.fixture
def bozuk_paket(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(yk._Onbellek, "durum", yk.yukle(tmp_path))


@pytest.mark.usefixtures("bozuk_paket")
def test_paket_yuklenemezse_yazma_kapali_okuma_acik() -> None:
    """D1: kural kullanan yazma durur, okuma (durum sorgusu) açık kalır."""
    for cagri in (
        lambda: kural("genel_kurul.ilan_en_az_gun"),
        lambda: denetle("genel_kurul.ilan_en_az_gun", 20),
        lambda: bilgi_notu("kantin.isletmede_vergi_uyarisi"),
    ):
        with pytest.raises(KuralPaketiKullanilamaz):
            cagri()
    with pytest.raises(KuralPaketiKullanilamaz):
        yazma_kapisi()
    assert yk.durum().yuklendi is False and yk.durum().hatalar


def _donem(icerik: dict[str, Any] | None = None) -> Any:
    return SimpleNamespace(rule_package=SimpleNamespace(content=icerik or _kopya()))


@pytest.mark.usefixtures("bozuk_paket")
def test_paket_yuklenemezse_donem_kopyasi_okunur() -> None:
    """Tasarım §6.2-4, D1 "okuma açık": dağıtılan dosya bozulsa da bağlı dönem kopyasıyla okunur."""
    gun = date(2026, 11, 9)
    kid = "genel_kurul.ilan_en_az_gun"
    donem = _donem()
    assert kural(kid, gun, donem) == 15
    sonuc = denetle(kid, 14, tarih=gun, donem=donem)
    assert (sonuc["durum"], sonuc["paket"], sonuc["rev"]) == ("uyari", "OAB-2023.12", 1)
    bilgi = bilgi_notu(
        "kantin.isletmede_vergi_uyarisi",
        tarih=gun,
        donem=donem,
        okul={"okul.kantin": "BIRLIKCE_ISLETILIYOR"},
    )
    assert bilgi is not None and bilgi["atif"] == "md. 23/3"


def test_yazma_kapisi_paket_yuklendiyse_aciktir() -> None:
    yazma_kapisi()


def test_bilinmeyen_kimlikte_yazma_kapali() -> None:
    with pytest.raises(BilinmeyenKural):
        kural("genel_kurul.yok")
    with pytest.raises(BilinmeyenKural):
        denetle("genel_kurul.yok", 1)
    assert BilinmeyenKural.status_code == 500
    assert KuralPaketiKullanilamaz.status_code == 503


def test_yururluk_disi_olayda_denetim_yok_bilgi_notu() -> None:
    once = date(2023, 11, 30)
    kid = "yonetim_kurulu.secilme_siniri"
    sonuc = denetle(kid, 9, tarih=once)
    assert sonuc["durum"] == "denetlenmedi"
    assert sonuc["mesaj"] == erisim.DENETLENMEDI_NOTU
    with pytest.raises(YururlukteDegerYok):
        kural(kid, tarih=once)
    # Değerin bugünkü hâliyle yürürlüğe girdiği gün denetlenir (sınırın iki yanı).
    assert denetle(kid, 9, tarih=date(2023, 12, 1))["durum"] == "uyari"


def _bitisli_paket(**alanlar: Any) -> dict[str, Any]:
    """İlan kuralı 31.12.2024'te biten sentetik içerik: yanlış gün hemen görünür."""
    icerik = _kopya()
    _kural0(icerik)["yururluk"]["bitis"] = "31.12.2024"
    _kural0(icerik).update(alanlar)
    return icerik


@pytest.mark.parametrize(
    "cagri",
    [
        pytest.param(lambda d: kural("genel_kurul.ilan_en_az_gun", donem=d), id="kural"),
        pytest.param(lambda d: denetle("genel_kurul.ilan_en_az_gun", 20, donem=d), id="denetle"),
        pytest.param(lambda d: bilgi_notu("kantin.isletmede_vergi_uyarisi", donem=d), id="bilgi"),
    ],
)
def test_donem_verilince_olay_tarihi_zorunlu(cagri: Any) -> None:
    """Tasarım §6.1 "Olay tarihi": dönem kuralı işlem anıyla sessizce hesaplanmaz."""
    with pytest.raises(OlayTarihiGerekli):
        cagri(_donem())


def test_donem_tarihsiz_cagrida_bilinmeyen_kimlik_once_gelir() -> None:
    with pytest.raises(BilinmeyenKural):
        kural("genel_kurul.yok", donem=_donem())


def test_tarihsiz_donemsiz_okuma_bugunu_kullanir(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    icerik = _bitisli_paket()
    monkeypatch.setattr(yk._Onbellek, "durum", yk.yukle(_paket_dizini(tmp_path, icerik)))
    kid = "genel_kurul.ilan_en_az_gun"
    monkeypatch.setattr("django.utils.timezone.localdate", lambda: date(2024, 12, 31))
    assert kural(kid) == 15
    monkeypatch.setattr("django.utils.timezone.localdate", lambda: date(2025, 1, 1))
    with pytest.raises(YururlukteDegerYok):
        kural(kid)


def test_kuralin_olay_tarihi_alani_okunur() -> None:
    """`olay_tarihi` olayın adıdır; günü çağıran `olaylar` ile verir, kural o güne bakar."""
    icerik = _bitisli_paket(olay_tarihi="duyuru_gunu")
    assert _d1(icerik) == []
    donem = _donem(icerik)
    kid = "genel_kurul.ilan_en_az_gun"
    assert kural(kid, donem=donem, olaylar={"duyuru_gunu": date(2024, 12, 31)}) == 15
    with pytest.raises(YururlukteDegerYok):
        kural(kid, donem=donem, olaylar={"duyuru_gunu": date(2025, 1, 1)})
    sonuc = denetle(kid, 20, donem=donem, olaylar={"duyuru_gunu": date(2025, 1, 1)})
    assert sonuc["durum"] == "denetlenmedi"
    # Verilen tarih önceliklidir; olayın günü bilinmiyorsa dönemde hata, bugüne düşmez.
    assert kural(kid, date(2024, 1, 1), donem, olaylar={"duyuru_gunu": date(2025, 1, 1)}) == 15
    with pytest.raises(OlayTarihiGerekli):
        kural(kid, donem=donem, olaylar={"baska_gun": date(2024, 1, 1)})


def test_yururluk_bitisi_dahildir(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    icerik = _kopya()
    _kural0(icerik)["yururluk"]["bitis"] = "31.12.2024"
    r2 = deepcopy(icerik)
    r2["rev"] = 1
    monkeypatch.setattr(yk._Onbellek, "durum", yk.yukle(_paket_dizini(tmp_path, r2)))
    kid = "genel_kurul.ilan_en_az_gun"
    assert kural(kid, tarih=date(2024, 12, 31)) == 15
    assert denetle(kid, 20, tarih=date(2025, 1, 1))["durum"] == "denetlenmedi"


def test_kullanici_karari_atfi_yonetmelik_geregi_demez() -> None:
    a2 = denetle("denetleme_kurulu.yk_uyesi_olamaz", False)
    assert a2["atif"] == "kullanıcı kararı A-2 (gerekçe md. 14/4)"
    ke15 = denetle("yonetim_kurulu.okul_muduru_uye_olamaz", False)
    assert ke15["atif"] == "kullanıcı kararı KE-15 (gerekçe md. 12/1, 27/2-3)"
    for sonuc in (a2, ke15):
        assert sonuc["dayanak_turu"] == "kullanici_karari"
        assert "Yönetmelik gereği" not in f"{sonuc['mesaj']} {sonuc['atif']}"


@pytest.mark.parametrize(
    ("kid", "beklenen"),
    [
        ("genel_kurul.ilan_en_az_gun", "md. 9/3"),
        ("genel_kurul.divan_uye_turleri", "md. 10/1-c"),
        ("temsilci.pay_dagitim_komisyonu", "md. 17/1-b-3"),
        ("temsilci.odul_disiplin_kurulu", "OKY md. 185/1-ç"),
        ("temsilci.davranis_degerlendirme_kurulu", "OÖİKY md. 57/2-c"),
        ("temsilci.sosyal_etkinlikler_kurulu", "SEY md. 6/1"),
        ("temsilci.rpd_yurutme_komisyonu", "RPD md. 16/2-e"),
        ("temsilci.tasimaci_tespit_komisyonu", "OSAY md. 3/1-m"),
        ("arz_bedeli.sozlesme_vade_gunu", "EK-2 md. 7/1. paragraf"),
        ("personel.sgk_saklama_yil", "5510 md. 86/2. paragraf"),
        ("temsilci.kantin_denetim_komisyonu", "G.2020/8 A-1/a"),
        ("genel_kurul.olaganustu_cagiranlar", "md. 9/6"),
        ("genel_kurul.secim_bicimi", "md. 10/1-d"),
        ("kantin.kdv_istisnasi", "KDVK md. 17/4-d"),
        ("kira.odeme_gunleri", "EK-2 md. 4/1. paragraf"),
        ("arz_bedeli.takip_sorumlulari", "md. 17/1-b-5"),
        ("defter.mem_tasdiki", "md. 23/2"),
    ],
)
def test_atif_metni(kid: str, beklenen: str) -> None:
    assert erisim.atif_metni(KURALLAR[kid]) == beklenen


def test_ek_atif_metinleri_kisa_adla_basilir() -> None:
    """OAB Yönetmeliği dışındaki ek dayanak kısa adıyla basılır; tek çapalı genelge "(1-2)" (U13)."""
    for kid, beklenen in (
        ("bagis.kayit_doneminde_toplanmaz", "G.2011/40 (1-2)"),
        ("bagis.ayni_teslim", "TMY md. 16/1"),
    ):
        assert [erisim._tam_konum(m) for m in KURALLAR[kid]["ek_madde"]] == [beklenen]


def test_her_atif_dosyasinin_kisa_adi_var() -> None:
    for k in EN_YENI["kurallar"]:
        for madde in atif_ortak.butun_maddeler(k):
            assert madde["capa"].split("#")[0] in erisim._KISA_ADLAR, k["id"]


@pytest.mark.parametrize(
    ("kid", "gozlenen", "durum"),
    [
        ("genel_kurul.ilan_en_az_gun", 15, "uygun"),
        ("genel_kurul.ilan_en_az_gun", 14, "uyari"),
        ("genel_kurul.ikinci_toplanti_en_gec_gun", 30, "uygun"),
        ("genel_kurul.ikinci_toplanti_en_gec_gun", 31, "uyari"),
        ("denetleme_kurulu.ogretmen_gorevlendirme_ay", 4, "uygun"),
        ("denetleme_kurulu.ogretmen_gorevlendirme_ay", 5, "uyari"),
        ("yonetim_kurulu.devamsizlik_siniri", 2, "uygun"),
        ("yonetim_kurulu.devamsizlik_siniri", 3, "uyari"),
        ("yonetim_kurulu.toplanti_yeter_sayi", 4, "uygun"),
        ("yonetim_kurulu.toplanti_yeter_sayi", 3, "sert"),
        ("yonetim_kurulu.asil_uye", 5, "uygun"),
        ("yonetim_kurulu.asil_uye", 4, "uyari"),
        ("yonetim_kurulu.uye_turleri", "VELI", "uygun"),
        ("yonetim_kurulu.uye_turleri", "OGRETMEN", "sert"),
        ("genel_kurul.yeni_okul_ay", 2, "uygun"),
        ("genel_kurul.yeni_okul_ay", 3, "uyari"),
        ("genel_kurul.olaganustu_cagiranlar", "MUDUR_25_2", "uygun"),
        ("genel_kurul.olaganustu_cagiranlar", "MUDUR_YENI_OKUL", "uyari"),
        ("kira.odeme_gunleri", 4, "uyari"),
        ("kira.odeme_gunleri", 5, "uygun"),
        ("kira.odeme_gunleri", 15, "uygun"),
        ("kira.odeme_gunleri", 16, "uyari"),
        ("kira.ay_sayisi", 9, "uygun"),
        ("kira.ay_sayisi", 10, "uyari"),
        ("kira.ay_sayisi", 12, "uygun"),
        ("yonetim_kurulu.toplanti_sikligi", 1, "uygun"),
        ("yonetim_kurulu.toplanti_sikligi", 0, "uyari"),
        ("yonetim_kurulu.olaganustu_cagri_ay", 1, "uygun"),
        ("yonetim_kurulu.olaganustu_cagri_ay", 2, "uyari"),
        ("defter.mem_tasdiki", "IL_ILCE_MEM", "uygun"),
        ("defter.mem_tasdiki", "NOTER", "uyari"),
        ("makbuz.muhur_ve_karar_kaydi", ["MUHUR"], "uyari"),
    ],
)
def test_denetle_sinirin_iki_yani(kid: str, gozlenen: Any, durum: str) -> None:
    assert denetle(kid, gozlenen)["durum"] == durum


def test_denetle_mesaji_yer_tutucuyu_doldurur() -> None:
    sonuc = denetle("genel_kurul.ilan_en_az_gun", 14)
    assert sonuc == {
        "durum": "uyari",
        "mesaj": "Duyuru ile toplantı arasında 14 gün var; en az 15 gün olmalı.",
        "atif": "md. 9/3",
        "dayanak_turu": "lafiz",
        "paket": "OAB-2023.12",
        "rev": paket_ortak.EN_YENI_REV,
    }


def test_denetle_ondalik_dizeyle_kiyaslar() -> None:
    assert (
        denetle("arz_bedeli.kira_oran", Decimal("0.03"), okul={"okul.kantin": "KIRAYA_VERILIYOR"})[
            "durum"
        ]
        == "uygun"
    )
    assert (
        denetle("arz_bedeli.kira_oran", Decimal("0.04"), okul={"okul.kantin": "KIRAYA_VERILIYOR"})[
            "durum"
        ]
        == "sert"
    )
    with pytest.raises(TypeError):
        denetle("arz_bedeli.kira_oran", 0.03, okul={"okul.kantin": "KIRAYA_VERILIYOR"})


def test_liste_gozlenen_alt_kume_olarak_kiyaslanir() -> None:
    assert denetle("yonetim_kurulu.uye_turleri", ["VELI", "KURSIYER"])["durum"] == "uygun"
    assert denetle("yonetim_kurulu.uye_turleri", ["VELI", "IDARECI"])["durum"] == "sert"


@pytest.mark.parametrize(
    ("karsilastirma", "gozlenen", "deger", "beklenen"),
    [
        ("en_az", Decimal("0.10"), "0.10", True),
        ("en_az", Decimal("0.0999"), "0.10", False),
        ("en_az", 1, "0.10", True),
        ("en_az", "0.25", "0.10", True),
        ("en_cok", Decimal("0.20"), "0.2", True),
        ("en_cok", Decimal("0.2001"), "0.2", False),
        ("kucuktur", Decimal("0.0999"), "0.10", True),
        ("kucuktur", Decimal("0.10"), "0.10", False),
        ("buyuktur", Decimal("0.5001"), "0.50", True),
        ("buyuktur", Decimal("0.50"), "0.50", False),
        ("buyuktur", 5, 4, True),
        ("buyuktur", 4, 4, False),
        ("en_az", 15, 15, True),
    ],
)
def test_sirali_karsilastirma_ondalik_dizeyi_decimal_ile_kiyaslar(
    karsilastirma: str, gozlenen: Any, deger: Any, beklenen: bool
) -> None:
    """Plan F2 §3.3: `en_az`, `en_cok`, `kucuktur`, `buyuktur` ondalık dizeyi `Decimal`'e çevirir
    (eskiden yalnız `esit` çevirirdi; `Decimal >= str` `TypeError` verirdi)."""
    assert erisim._uyuyor(karsilastirma, gozlenen, deger) is beklenen


def test_oran_kurali_decimal_ile_denetlenir() -> None:
    kid = "genel_kurul.olaganustu_basvuru_oran"
    assert denetle(kid, Decimal(10) / Decimal(100))["durum"] == "uygun"
    assert denetle(kid, Decimal(9) / Decimal(100))["durum"] == "uyari"
    assert denetle(kid, Decimal(12) / Decimal(100))["durum"] == "uygun"
    with pytest.raises(TypeError):
        denetle(kid, 0.12)


def test_buyuktur_esitlik_sinirinda_uymaz() -> None:
    """`karar_cogunlugu`: kabul oyu katılanların yarısından fazla olmalı; tam yarı karar değildir
    (plan F2 §9 S2). Kural sert olduğu için sapma `sert` döner."""
    kid = "genel_kurul.karar_cogunlugu"
    assert denetle(kid, Decimal(50) / Decimal(100))["durum"] == "sert"
    assert denetle(kid, Decimal(51) / Decimal(100))["durum"] == "uygun"
    assert denetle(kid, Decimal(32) / Decimal(64))["durum"] == "sert"
    assert denetle(kid, Decimal(33) / Decimal(64))["durum"] == "uygun"
    assert denetle(kid, Decimal(0))["durum"] == "sert"


@pytest.mark.parametrize(
    ("kid", "gozlenen", "durum"),
    [
        (
            "genel_kurul.ilan_kanallari",
            ["ELDEN_YAZILI", "ILAN_PANOSU", "INTERNET_SAYFASI"],
            "uygun",
        ),
        (
            "genel_kurul.ilan_kanallari",
            ["INTERNET_SAYFASI", "ELDEN_YAZILI", "ILAN_PANOSU"],
            "uygun",
        ),
        (
            "genel_kurul.ilan_kanallari",
            ("ILAN_PANOSU", "INTERNET_SAYFASI", "ELDEN_YAZILI"),
            "uygun",
        ),
        (
            "genel_kurul.ilan_kanallari",
            {"ILAN_PANOSU", "INTERNET_SAYFASI", "ELDEN_YAZILI"},
            "uygun",
        ),
        (
            "genel_kurul.ilan_kanallari",
            ["ELDEN_YAZILI", "SMS", "ILAN_PANOSU", "INTERNET_SAYFASI"],
            "uygun",
        ),
        ("genel_kurul.ilan_kanallari", ["ILAN_PANOSU", "INTERNET_SAYFASI"], "uyari"),
        ("genel_kurul.ilan_kanallari", ["ILAN_PANOSU", "INTERNET_SAYFASI", "SMS"], "uyari"),
        ("genel_kurul.ilan_kanallari", [], "uyari"),
        ("genel_kurul.secim_bicimi", ["LISTE", "ACIK_OY"], "uygun"),
        ("genel_kurul.secim_bicimi", ["ACIK_OY", "LISTE"], "uygun"),
        ("genel_kurul.secim_bicimi", ["LISTE"], "uyari"),
        ("genel_kurul.secim_bicimi", ["LISTE", "GIZLI_OY"], "uyari"),
    ],
)
def test_hepsi_kumeyi_kapsar_siradan_bagimsiz(kid: str, gozlenen: Any, durum: str) -> None:
    """Plan F2 §3.3: `hepsi` gözlenen kümenin değeri kapsamasıdır; sıra ve fazla öğe sonucu
    değiştirmez, eksik öğe uyarıdır. Sıraya duyarlı liste eşitliğine düşmez."""
    assert denetle(kid, gozlenen)["durum"] == durum


def test_hepsi_tek_degeri_kume_saymaz() -> None:
    """Düz dize karakterlerine bölünüp yanlış "uygun" vermesin: gözlenen bir küme olmalıdır."""
    with pytest.raises(TypeError):
        denetle("genel_kurul.secim_bicimi", "LISTE")
    assert erisim._uyuyor("hepsi", ["B", "A", "C"], ["A", "B"]) is True
    assert erisim._uyuyor("hepsi", ["A"], ["A", "B"]) is False


def test_aralik_iki_ucu_da_kapsar_sayi_ister() -> None:
    """Plan F3 §3.3: `aralik` ilk ≤ gözlenen ≤ son; sayı olmayan gözlenen programlama hatasıdır."""
    deger = {"ilk": 5, "son": 15}
    assert [g for g in range(1, 32) if erisim._uyuyor("aralik", g, deger)] == list(range(5, 16))
    for bozuk in (True, "10", [10], {"ilk": 5}, 10.0):
        with pytest.raises(TypeError):
            erisim._uyuyor("aralik", bozuk, deger)


def test_r3_sapma_kurallarinda_eksik_veri_metni_yer_tutucusuzdur() -> None:
    """`eksik_veri: sapma` metni veri yokken biçimlenmeden gösterilir (`denetle`): yer tutucu kalmaz."""
    for k in EN_YENI["kurallar"]:
        if k["eksik_veri"] == "sapma":
            sonuc = denetle(k["id"])
            assert sonuc["durum"] == "uyari" and "{" not in sonuc["mesaj"], k["id"]


def test_eksik_veri_gerekce_istemeden_eksik_doner() -> None:
    sonuc = denetle("genel_kurul.ilan_en_az_gun")
    assert sonuc["durum"] == "eksik" and sonuc["mesaj"] == erisim.EKSIK_NOTU


def test_eksik_veri_sapma_kuralinda_bastan_sapmadir(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    icerik = _kopya()
    _kural0(icerik)["eksik_veri"] = "sapma"
    monkeypatch.setattr(yk._Onbellek, "durum", yk.yukle(_paket_dizini(tmp_path, icerik)))
    assert denetle("genel_kurul.ilan_en_az_gun")["durum"] == "uyari"


def test_kosul_saglanmazsa_kural_uygulanmaz() -> None:
    kid = "temsilci.kontenjan_komisyonu"
    assert denetle(kid, 0, okul={"okul.kademe": ["ORTAOKUL"]}) == {
        "durum": "uygun",
        "mesaj": "",
        "atif": "OKY md. 25/1-a",
        "dayanak_turu": "lafiz",
        "paket": "OAB-2023.12",
        "rev": paket_ortak.EN_YENI_REV,
    }
    # Karma okul: kesişim boş değilse uygulanır.
    assert denetle(kid, 0, okul={"okul.kademe": ["ORTAOKUL", "ORTAOGRETIM"]})["durum"] == "uyari"


@pytest.mark.parametrize("okul", [None, {}, {"okul.kademe": []}])
def test_okul_kartinda_kosul_girilmemisse_eksik(okul: Any) -> None:
    assert denetle("temsilci.kontenjan_komisyonu", 1, okul=okul)["durum"] == "eksik"


def test_donem_kopyasindan_okunur() -> None:
    """Dönem kendi kopyasıyla hesaplanır; dağıtılan paket değişse de etkilenmez (§6.2-4)."""
    kopya = _kopya()
    _kural0(kopya)["deger"] = 21
    donem = _donem(kopya)
    kid = "genel_kurul.ilan_en_az_gun"
    gun = date(2026, 11, 9)
    assert kural(kid, gun, donem) == 21
    assert kural(kid) == 15
    assert denetle(kid, 20, tarih=gun, donem=donem)["durum"] == "uyari"


def test_kural_kopya_doner() -> None:
    deger = kural("yonetim_kurulu.uye_turleri")
    deger.append("OGRETMEN")
    assert "OGRETMEN" not in kural("yonetim_kurulu.uye_turleri")


#: Ekran metni kendi atfını yazmaz (§6.1: atıf `madde`den eklenir); özelge ve sirküler dayanak olamaz.
_METINDE_ATIF = re.compile(
    r"\bmd\.|\bmadde\b|\bfıkra|\bözelge|\bsirküler|\bsayılı\b|Yönetmelik gereği", re.IGNORECASE
)
_METINDE_KISI_VERISI = re.compile(
    r"T\.\s?C\.|kimlik n|\btelefon|\badres|\bsuç|\bhüküm giy|\b\d{11}\b", re.IGNORECASE
)
#: Yönetmelik maddesinin kendi sözü: atıf değil, hükmün içeriği (korpus testi sınar).
_METNIN_KENDI_ATFI = {
    "kantin.isletmede_vergi_uyarisi": ("madde-23", "213 sayılı Vergi Usul Kanunu")
}


def _ekran_metni_bulgulari(metin: str) -> list[str]:
    bulgular = [e.group() for e in _METINDE_ATIF.finditer(metin)]
    bulgular += [e.group() for e in _METINDE_KISI_VERISI.finditer(metin)]
    yer_tutucular = {ad for _, ad, _, _ in Formatter().parse(metin) if ad is not None}
    return bulgular + sorted(yer_tutucular - denetimler.YER_TUTUCULAR)


@pytest.mark.parametrize("kid", sorted(KURALLAR))
def test_uyari_metinlerinde_yonetmelik_disi_atif_ve_kisi_verisi_yok(kid: str) -> None:
    """Ekrana çıkan metin (`uyari_metni`, sert kuralda `aciklama`) atıf ve kişi verisi taşımaz.

    `suc_engeli` metni suçu ele vermez (KVKK md. 6/1; tasarım §6.4.2).
    """
    k = KURALLAR[kid]
    bulgular = _ekran_metni_bulgulari(k.get("uyari_metni", k["aciklama"]))
    beklenen = ["sayılı"] if kid in _METNIN_KENDI_ATFI else []
    assert bulgular == beklenen


def test_metnin_kendi_atfi_yonetmelik_maddesinin_sozudur() -> None:
    for kid, (capa, ibare) in _METNIN_KENDI_ATFI.items():
        govde = atif_ortak.madde_govdesi((KORPUS / Y).read_text("utf-8"), capa)
        assert govde is not None and ibare in " ".join(govde.split()), kid
        assert ibare in KURALLAR[kid]["uyari_metni"]


@pytest.mark.parametrize(
    "metin",
    [
        "Süre md. 9/3 gereği en az on beş gündür.",
        "Bu ödeme madde hükmüne aykırı.",
        "İdarenin özelgesine göre muaftır.",
        "Sirküler uyarınca yapılır.",
        "5018 sayılı Kanun uygulanır.",
        "Yönetmelik gereği olamaz.",
        "Kişinin T.C. numarası eksik.",
        "Kimlik no girilmedi.",
        "12345678901 numaralı kişi.",
        "Bu kişinin suç kaydı var.",
        "{ad} görev alamaz.",
    ],
)
def test_ekran_metni_taramasi_yakalar(metin: str) -> None:
    assert _ekran_metni_bulgulari(metin)


# ============================================================ dönem bağı (§6.2; sentetik r3, r4)

GUN = date(2026, 10, 1)
IZIN_KURALI = "genel_kurul.ilan_en_az_gun"
CARPAN_KURALI = "genel_kurul.yeter_sayi_carpan"
ESIK_KURALI = "genel_kurul.kucuk_okul_esik"
YENI_KURAL = "genel_kurul.yeni_bilgi"
PAKET = "OAB-2023.12"
#: Yeni dönem programla gelen en yeni gerçek revizyona bağlanır; sentetik revizyonlar onun üstüne
#: kurulur (plan F2 §3.3: gerçek `r2` gelince sentetik `rev=2` bozulmasın diye `r3` ve sonrası).
SON_REV = paket_ortak.EN_YENI_REV
YENI_REV = SON_REV + 1


def _dagit(monkeypatch: pytest.MonkeyPatch, *icerikler: dict[str, Any]) -> None:
    """Sentetik revizyonları programla gelmiş gibi gösterir (`monkeypatch` geri alır)."""
    monkeypatch.setattr(
        yk._Onbellek,
        "durum",
        yk.PaketDurumu(paketler=tuple(yk.Paket.sozlukten(icerik) for icerik in icerikler)),
    )


def _rev(rev: int, *degisiklikler: tuple[str, str]) -> dict[str, Any]:
    kopya = deepcopy(EN_YENI)
    kopya["rev"] = rev
    kopya["degisiklikler"] = [{"id": kid, "tur": tur} for kid, tur in degisiklikler]
    return kopya


def _kayit_al(icerik: dict[str, Any], kid: str) -> dict[str, Any]:
    return next(k for k in icerik["kurallar"] if k["id"] == kid)


def _ekleme_revizyonu(rev: int = YENI_REV) -> dict[str, Any]:
    kopya = _rev(rev, ("genel_kurul.yeni_bilgi", "ekleme"))
    yeni = deepcopy(_kayit_al(kopya, IZIN_KURALI))
    yeni["id"] = "genel_kurul.yeni_bilgi"
    kopya["kurallar"].append(yeni)
    return kopya


def _duzeltme_revizyonu(rev: int = YENI_REV, *, carpan: int = 3, gun: int = 14) -> dict[str, Any]:
    """Değeri baştan yanlış yazılmış kurallar: aynı yürürlük aralığı, yeni değer (§6.2-3a)."""
    kopya = _rev(rev, (CARPAN_KURALI, "duzeltme"), (IZIN_KURALI, "duzeltme"))
    _kayit_al(kopya, CARPAN_KURALI)["deger"] = carpan
    _kayit_al(kopya, IZIN_KURALI)["deger"] = gun
    return kopya


def _deger_degisikligi_revizyonu(
    rev: int = YENI_REV, *, kid: str = IZIN_KURALI, deger: int = 20
) -> dict[str, Any]:
    """Değer 01.01.2027'de değişir: eski kaydın bitişi dolar, yeni kayıt eklenir (§6.2-3)."""
    kopya = _rev(rev, (kid, "deger_degisikligi"))
    eski = _kayit_al(kopya, kid)
    yeni = deepcopy(eski)
    eski["yururluk"]["bitis"] = "31.12.2026"
    yeni["deger"] = deger
    yeni["yururluk"] = {"baslangic": "01.01.2027", "bitis": None}
    kopya["kurallar"].append(yeni)
    return kopya


def _ilk_donem() -> OabTerm:
    yil = SchoolYear.objects.create(
        name="2026-2027",
        start_date=date(2026, 9, 7),
        end_date=date(2027, 6, 25),
        is_active=True,
    )
    return donemler.create_term(name="2026-2027 birlik dönemi", school_year=yil, start_date=GUN)


def _kapat(donem: OabTerm) -> OabTerm:
    """Sentetik kapanış: gerçek kapanış F4'tedir (plan F1c-3 "Testler")."""
    OabTerm.objects.filter(pk=donem.pk).update(
        status=TermStatus.KAPANDI, end_date=date(2027, 10, 1)
    )
    return OabTerm.objects.get(pk=donem.pk)


def _kurul(donem: OabTerm, mevcut: int = 120) -> GeneralAssembly:
    SchoolConfig.objects.update_or_create(
        pk=SchoolConfig.SINGLETON_PK,
        defaults={"student_count": mevcut, "student_count_as_of": GUN},
    )
    return genel_kurul.genel_kurul_olustur(donem=donem, kind=AssemblyKind.OLAGAN)


def _bag(donem: OabTerm) -> tuple[str, int]:
    donem = OabTerm.objects.select_related("rule_package").get(pk=donem.pk)
    return str(donem.rule_package.package), int(donem.rule_package.rev)


def test_sentetik_revizyonlar_d2_den_gecer() -> None:
    assert denetimler.d2_kimlik(_ekleme_revizyonu(), EN_YENI) == []
    assert denetimler.d2_kimlik(_duzeltme_revizyonu(), EN_YENI) == []
    assert denetimler.d2_kimlik(_deger_degisikligi_revizyonu(), EN_YENI) == []


@pytest.mark.django_db
def test_kapanmis_donem_yeni_revizyonla_ayni_sonuc(monkeypatch: pytest.MonkeyPatch) -> None:
    donem = _kapat(_ilk_donem())
    _dagit(monkeypatch, *GERCEK, _duzeltme_revizyonu())
    assert kural(CARPAN_KURALI, tarih=GUN) == 3  # program yeni revizyonu taşıyor
    assert kural(CARPAN_KURALI, tarih=GUN, donem=donem) == 4
    assert genel_kurul_hesabi.genel_kurul_yeter_sayisi(120, tarih=GUN, donem=donem).gerekli == 64


@pytest.mark.django_db
def test_kapanmis_donemde_revizyon_gecisi_sert(monkeypatch: pytest.MonkeyPatch) -> None:
    donem = _kapat(_ilk_donem())
    _dagit(monkeypatch, *GERCEK, _ekleme_revizyonu())
    with pytest.raises(DonemKapali):
        kural_bagi.revizyon_gecisi(donem, paket="OAB-2023.12", rev=YENI_REV)
    assert _bag(donem) == (PAKET, SON_REV)


@pytest.mark.django_db
def test_acik_donem_gecisi_fark_listesi_ve_denetim_izi(monkeypatch: pytest.MonkeyPatch) -> None:
    donem = _ilk_donem()
    r3 = _ekleme_revizyonu()
    _dagit(monkeypatch, *GERCEK, r3)
    fark = kural_bagi.revizyon_farki(donem, paket="OAB-2023.12", rev=YENI_REV)
    assert fark.eklenen == ("genel_kurul.yeni_bilgi",)
    assert (fark.biten, fark.deger_degisen, fark.duzeltilen, fark.cikarilan) == ((), (), (), ())
    assert fark.kayitlar == ()
    assert _bag(donem) == (PAKET, SON_REV)  # fark kayıt yazmaz

    kural_bagi.revizyon_gecisi(donem, paket="OAB-2023.12", rev=YENI_REV)
    assert _bag(donem) == (PAKET, YENI_REV)
    guncelleme = AuditTrail.objects.get(model="oab.OabTerm", action=AuditAction.GUNCELLE)
    assert guncelleme.term_id == donem.pk
    assert guncelleme.account_id is not None
    assert "rule_package" in guncelleme.changed_fields
    olay = AuditTrail.objects.get(model="kural.revizyon_gecisi", object_id=str(donem.pk))
    assert olay.values == {"paket": ["OAB-2023.12", "OAB-2023.12"], "rev": [SON_REV, YENI_REV]}
    assert olay.term_id == donem.pk


@pytest.mark.django_db
def test_acik_donem_gecisi_geri_alinir(monkeypatch: pytest.MonkeyPatch) -> None:
    """Geçiş dönem kapanana kadar geri alınabilir (§6.2-5)."""
    donem = _ilk_donem()
    _dagit(monkeypatch, *GERCEK, _ekleme_revizyonu())
    kural_bagi.revizyon_gecisi(donem, paket="OAB-2023.12", rev=YENI_REV)
    fark = kural_bagi.revizyon_farki(donem, paket="OAB-2023.12", rev=SON_REV)
    assert fark.cikarilan == ("genel_kurul.yeni_bilgi",)
    kural_bagi.revizyon_gecisi(donem, paket="OAB-2023.12", rev=SON_REV)
    assert _bag(donem) == (PAKET, SON_REV)
    with pytest.raises(ValueError, match="zaten"):
        kural_bagi.revizyon_gecisi(donem, paket="OAB-2023.12", rev=SON_REV)


@pytest.mark.django_db
def test_olmayan_revizyona_gecilmez() -> None:
    donem = _ilk_donem()
    with pytest.raises(ValueError, match="programda yok"):
        kural_bagi.revizyon_gecisi(donem, paket="OAB-2023.12", rev=7)


@pytest.mark.django_db
def test_eski_degerli_olay_eski_degerle_hesaplanir(monkeypatch: pytest.MonkeyPatch) -> None:
    """Değer değişince değişiklikten önceki olaylar eski değerle kalır (§6.2-3)."""
    donem = _ilk_donem()
    r3 = _deger_degisikligi_revizyonu()
    _dagit(monkeypatch, *GERCEK, r3)
    kural_bagi.revizyon_gecisi(donem, paket="OAB-2023.12", rev=YENI_REV)
    donem = OabTerm.objects.get(pk=donem.pk)
    assert kural(IZIN_KURALI, tarih=date(2026, 12, 31), donem=donem) == 15
    assert kural(IZIN_KURALI, tarih=date(2027, 1, 1), donem=donem) == 20


@pytest.mark.django_db
def test_ekleme_revizyonu_hesap_degistirmez(monkeypatch: pytest.MonkeyPatch) -> None:
    donem = _ilk_donem()
    kurul = genel_kurul.yeter_sayiyi_dondur(_kurul(donem), tarih=GUN)
    _dagit(monkeypatch, *GERCEK, _ekleme_revizyonu())
    fark = kural_bagi.revizyon_gecisi(donem, paket="OAB-2023.12", rev=YENI_REV)
    assert fark.kayitlar == ()
    assert (
        genel_kurul_hesabi.genel_kurul_yeter_sayisi(
            120, tarih=GUN, donem=OabTerm.objects.get(pk=donem.pk)
        ).gerekli
        == 64
    )
    assert GeneralAssembly.objects.get(pk=kurul.pk).quorum_required == 64


#: `r1`'den `r2`'ye geçişin hesabı değiştirmediğinin ölçüsü: kuralın değeri ve hesaba ya da uyarının
#: doğmasına giren alanları (metin, açıklama ve dayanak türü hesap değildir).
_HESAP_ALANLARI = (
    "deger",
    "birim",
    "karsilastirma",
    "tur",
    "kosul",
    "olay_tarihi",
    "yururluk",
    "eksik_veri",
    "toplu_gerekce",
)
#: `r2`'nin tek düzeltmesi (S3 (a)): değer aynı, dayanak yorum, ileti "birinci toplantının günü".
_R2_DUZELTME = "genel_kurul.olagan_son_ay"


def _r1e_bagli_donem(monkeypatch: pytest.MonkeyPatch) -> OabTerm:
    """F1 kurulumunun hâli: dönem yalnız `r1` dağıtılmışken açıldı, program sonra `r2` ile güncellendi."""
    _dagit(monkeypatch, R1)
    donem = _ilk_donem()
    _dagit(monkeypatch, *GERCEK)
    assert _bag(donem) == (PAKET, 1)
    return donem


def _hesap_alanlari(icerik: dict[str, Any], kid: str) -> list[dict[str, Any]]:
    return [{a: k.get(a) for a in _HESAP_ALANLARI} for k in icerik["kurallar"] if k["id"] == kid]


@pytest.mark.django_db
def test_r2_yalniz_ekleme_ve_hesap_degistirmez(monkeypatch: pytest.MonkeyPatch) -> None:
    """Plan F2 2. adım, §7 U1; tasarım §6.2-2: gerçek `r2` yalnız sekiz ekleme ve değeri aynı bir
    düzeltme taşır (`olagan_son_ay`, dayanak yorum). `r1`'in öteki her kuralı `r2`'de aynen, düzeltilen
    kural aynı değer ve yürürlükle durur; `r1`'e bağlı açık dönemin geçişi etkilenen kayıt üretmez, onay
    istemez, dondurulmuş yeter sayıyı ve hesabı değiştirmez."""
    donem = _r1e_bagli_donem(monkeypatch)
    kurul = genel_kurul.yeter_sayiyi_dondur(_kurul(donem), tarih=GUN)
    once = genel_kurul_hesabi.genel_kurul_yeter_sayisi(
        120, tarih=GUN, donem=OabTerm.objects.get(pk=donem.pk)
    ).gerekli

    fark = kural_bagi.revizyon_farki(donem, paket=PAKET, rev=2)
    eklenen = {d["id"] for d in R2["degisiklikler"] if d["tur"] == "ekleme"}
    assert len(eklenen) == 8
    assert set(fark.eklenen) == eklenen
    assert fark.duzeltilen == (_R2_DUZELTME,)
    assert (fark.cikarilan, fark.biten, fark.deger_degisen) == ((), (), ())
    assert fark.kayitlar == ()
    for kayit in R1["kurallar"]:
        kid = kayit["id"]
        if kid == _R2_DUZELTME:
            assert _hesap_alanlari(R2, kid) == _hesap_alanlari(R1, kid)
        else:
            assert [k for k in R2["kurallar"] if k["id"] == kid] == [
                k for k in R1["kurallar"] if k["id"] == kid
            ], kid

    sonuc = kural_bagi.revizyon_gecisi(donem, paket=PAKET, rev=2)
    assert sonuc.kayitlar == ()
    assert _bag(donem) == (PAKET, 2)
    sonra = OabTerm.objects.get(pk=donem.pk)
    assert genel_kurul_hesabi.genel_kurul_yeter_sayisi(120, tarih=GUN, donem=sonra).gerekli == once
    assert GeneralAssembly.objects.get(pk=kurul.pk).quorum_required == kurul.quorum_required
    assert kural(_R2_DUZELTME, tarih=GUN, donem=sonra) == _kayit_al(R1, _R2_DUZELTME)["deger"]


@pytest.mark.django_db
def test_r3_e_gecis_hesap_degistirmez_onay_istemez(monkeypatch: pytest.MonkeyPatch) -> None:
    """Plan F3 §7 U1: `r2`'ye bağlı açık dönem `r3`'e on altı ekleme ve yedi düzeltmeyle geçer;
    düzeltilen kuralların hesaba giren alanları aynı, etkilenen kayıt yok, onay istenmez."""
    _dagit(monkeypatch, R1, R2)
    donem = _ilk_donem()
    kurul = genel_kurul.yeter_sayiyi_dondur(_kurul(donem), tarih=GUN)
    _dagit(monkeypatch, R1, R2, R3)
    fark = kural_bagi.revizyon_gecisi(donem, paket=PAKET, rev=3)
    assert set(fark.eklenen) == R3_EKLENEN and set(fark.duzeltilen) == R3_DUZELTILEN
    assert (fark.cikarilan, fark.biten, fark.deger_degisen, fark.kayitlar) == ((), (), (), ())
    for kid in R3_DUZELTILEN:
        assert _hesap_alanlari(R3, kid) == _hesap_alanlari(R2, kid), kid
    assert _bag(donem) == (PAKET, 3)
    assert GeneralAssembly.objects.get(pk=kurul.pk).quorum_required == kurul.quorum_required


@pytest.mark.django_db
def test_acilis_bagi_en_yeni_revizyondur_acik_donem_kendiliginden_gecmez(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Plan F2 §7 U2, tasarım §6.2-4: açılan dönem (ilk dönem; F2'nin 4. adımında hazırlık dönemi)
    programla gelen en yeni revizyona bağlanır; daha yeni revizyon gelince açık dönemin bağı
    kendiliğinden değişmez, yalnız öneri çıkar (`guncelleme_onerisi`)."""
    donem = _ilk_donem()
    assert kural_bagi.acilis_bagi() == donem.rule_package
    assert kural_bagi.guncelleme_onerisi() is None
    _dagit(monkeypatch, *GERCEK, _ekleme_revizyonu())
    yeni = kural_bagi.acilis_bagi()
    assert (yeni.package, yeni.rev) == (PAKET, YENI_REV)
    assert _bag(donem) == (PAKET, SON_REV)
    assert kural_bagi.guncelleme_onerisi() == {
        "donem": donem.pk,
        "bagli": {"paket": PAKET, "rev": SON_REV},
        "en_yeni": {"paket": PAKET, "rev": YENI_REV},
    }
    kural_bagi.revizyon_gecisi(donem, paket=PAKET, rev=YENI_REV)
    assert kural_bagi.guncelleme_onerisi() is None


@pytest.mark.django_db
def test_guncelleme_onerisi_kapanmis_bozuk_ve_daha_yeni_bagda_cikmaz(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Öneri yalnız `ACIK` dönem eski revizyondayken çıkar: kapanmış dönem geçemez (§6.2-6), kopyası
    tutmayan dönem salt okurdur (D7), dönem dağıtılandan daha yeni revizyondaysa (ör. daha yeni
    programın yedeği) eskiye geçiş önerilmez; paket yüklenemezse (D1) öneri yoktur."""
    r3 = _ekleme_revizyonu()
    donem = _ilk_donem()
    _dagit(monkeypatch, *GERCEK, r3)
    kural_bagi.revizyon_gecisi(donem, paket=PAKET, rev=YENI_REV)
    _dagit(monkeypatch, *GERCEK)
    assert kural_bagi.guncelleme_onerisi() is None  # dönem dağıtılandan yeni
    kural_bagi.revizyon_gecisi(donem, paket=PAKET, rev=SON_REV)
    _dagit(monkeypatch, *GERCEK, r3)
    assert kural_bagi.guncelleme_onerisi() is not None
    monkeypatch.setattr(yk._Onbellek, "durum", yk.PaketDurumu(hatalar=("Uydurma D1 hatası",)))
    assert kural_bagi.guncelleme_onerisi() is None
    _dagit(monkeypatch, *GERCEK, r3)
    # Kapanmış dönem kolu kopyası sağlamken sınanır (bozuk kopya sonucu örtmesin).
    bitis = OabTerm.objects.get(pk=donem.pk).end_date
    assert donem_kilidi.kural_kopyasi_tutuyor(_kapat(donem))
    assert kural_bagi.guncelleme_onerisi() is None
    OabTerm.objects.filter(pk=donem.pk).update(status=TermStatus.ACIK, end_date=bitis)
    assert kural_bagi.guncelleme_onerisi() is not None  # aynı dönem açıkken öneri çıkar
    with connection.cursor() as cursor:
        cursor.execute(
            "UPDATE oab_rulepackage SET content = json_set(content, '$.bozuk', 1) WHERE id = %s",
            [OabTerm.objects.get(pk=donem.pk).rule_package_id],
        )
    assert kural_bagi.guncelleme_onerisi() is None


@pytest.mark.django_db
def test_duzeltme_revizyonunda_hesabi_degisecek_kayitlar_listelenir(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    donem = _ilk_donem()
    kurul = _kurul(donem)
    GeneralAssembly.objects.filter(pk=kurul.pk).update(
        first_meeting_at=datetime(2026, 10, 20, tzinfo=UTC)
    )
    genel_kurul.yeter_sayiyi_dondur(kurul, tarih=GUN)
    satir = uyum.denetle(
        IZIN_KURALI,
        3,
        donem=donem,
        konu=kurul,
        tarih=GUN,
        gerekce=uyum.Gerekce(metin="Uydurma gerekçe"),
    ).satir
    assert satir is not None
    _dagit(monkeypatch, *GERCEK, _duzeltme_revizyonu())
    fark = kural_bagi.revizyon_farki(donem, paket="OAB-2023.12", rev=YENI_REV)
    assert fark.duzeltilen == (IZIN_KURALI, CARPAN_KURALI)
    assert {(k.model, k.kayit_id, k.kural_id) for k in fark.kayitlar} == {
        ("oab.ComplianceItem", str(satir.pk), IZIN_KURALI),
        ("oab.GeneralAssembly", str(kurul.pk), CARPAN_KURALI),
    }
    with pytest.raises(RevizyonOnayiGerekli):
        kural_bagi.revizyon_gecisi(donem, paket="OAB-2023.12", rev=YENI_REV)
    assert _bag(donem) == (PAKET, SON_REV)
    kural_bagi.revizyon_gecisi(donem, paket="OAB-2023.12", rev=YENI_REV, onay=True)
    assert _bag(donem) == (PAKET, YENI_REV)


def _atlamali_revizyonlar() -> tuple[dict[str, Any], dict[str, Any]]:
    """r3 kuralı bitirir, r4 aynı aralıkta değeri düzeltir; ikisi de ardışık olarak D2'den geçer."""
    r3 = _rev(YENI_REV, (IZIN_KURALI, "bitis"))
    _kayit_al(r3, IZIN_KURALI)["yururluk"]["bitis"] = "31.12.2026"
    r4 = deepcopy(r3)
    r4["rev"] = YENI_REV + 1
    r4["degisiklikler"] = [{"id": IZIN_KURALI, "tur": "duzeltme"}]
    _kayit_al(r4, IZIN_KURALI)["deger"] = 14
    return r3, r4


@pytest.mark.django_db
def test_atlamali_geciste_duzeltme_bitis_sayilmaz(monkeypatch: pytest.MonkeyPatch) -> None:
    r3, r4 = _atlamali_revizyonlar()
    assert denetimler.d2_kimlik(r3, EN_YENI) == []
    assert denetimler.d2_kimlik(r4, r3) == []
    donem = _ilk_donem()
    satir = uyum.denetle(
        IZIN_KURALI,
        3,
        donem=donem,
        konu=_kurul(donem),
        tarih=GUN,
        gerekce=uyum.Gerekce(metin="Uydurma gerekçe"),
    ).satir
    assert satir is not None
    _dagit(monkeypatch, *GERCEK, r3, r4)
    fark = kural_bagi.revizyon_farki(donem, paket=PAKET, rev=YENI_REV + 1)
    assert (fark.deger_degisen, fark.biten) == ((IZIN_KURALI,), ())
    assert [(k.model, k.kayit_id) for k in fark.kayitlar] == [("oab.ComplianceItem", str(satir.pk))]
    with pytest.raises(RevizyonOnayiGerekli):
        kural_bagi.revizyon_gecisi(donem, paket=PAKET, rev=YENI_REV + 1)
    assert _bag(donem) == (PAKET, SON_REV)


def test_tek_revizyonda_bitis_kiliginda_deger_degisikligi_yakalanir() -> None:
    r3 = _rev(YENI_REV, (IZIN_KURALI, "bitis"))
    _kayit_al(r3, IZIN_KURALI)["yururluk"]["bitis"] = "31.12.2026"
    _kayit_al(r3, IZIN_KURALI)["deger"] = 14
    assert any("beyanı tutmuyor" in s for s in denetimler.d2_kimlik(r3, EN_YENI))


def _dondurulmus_kurul(donem: OabTerm, ilk_toplanti: datetime | None) -> GeneralAssembly:
    kurul = _kurul(donem)
    GeneralAssembly.objects.filter(pk=kurul.pk).update(first_meeting_at=ilk_toplanti)
    return genel_kurul.yeter_sayiyi_dondur(kurul, tarih=GUN)


@pytest.mark.django_db
def test_tarihsiz_dondurulmus_kurul_duzeltmede_listelenir(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    donem = _ilk_donem()
    kurul = _dondurulmus_kurul(donem, None)
    _dagit(monkeypatch, *GERCEK, _duzeltme_revizyonu())
    fark = kural_bagi.revizyon_farki(donem, paket=PAKET, rev=YENI_REV)
    assert [(k.model, k.kayit_id, k.kural_id) for k in fark.kayitlar] == [
        ("oab.GeneralAssembly", str(kurul.pk), CARPAN_KURALI)
    ]
    with pytest.raises(RevizyonOnayiGerekli):
        kural_bagi.revizyon_gecisi(donem, paket=PAKET, rev=YENI_REV)


@pytest.mark.django_db
def test_hedefte_yururlukte_deger_yoksa_kurul_listelenir(monkeypatch: pytest.MonkeyPatch) -> None:
    """Eşik düzeltilir, çarpan toplantıdan önce biter: fark çökmez, kurul onaya düşer (§6.1)."""
    r3 = _rev(YENI_REV, (ESIK_KURALI, "duzeltme"), (CARPAN_KURALI, "bitis"))
    _kayit_al(r3, ESIK_KURALI)["deger"] = 90
    _kayit_al(r3, CARPAN_KURALI)["yururluk"]["bitis"] = "31.12.2026"
    donem = _ilk_donem()
    kurul = _dondurulmus_kurul(donem, datetime(2027, 3, 1, 9, 0, tzinfo=UTC))
    _dagit(monkeypatch, *GERCEK, r3)
    fark = kural_bagi.revizyon_farki(donem, paket=PAKET, rev=YENI_REV)
    assert [(k.model, k.kayit_id, k.kural_id) for k in fark.kayitlar] == [
        ("oab.GeneralAssembly", str(kurul.pk), ESIK_KURALI)
    ]


@pytest.mark.django_db
def test_deger_degisikliginde_acik_satir_listelenir_onay_ister(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    donem = _ilk_donem()
    satir = uyum.denetle(IZIN_KURALI, donem=donem, konu=_kurul(donem), tarih=GUN).satir
    assert satir is not None
    _dagit(monkeypatch, *GERCEK, _deger_degisikligi_revizyonu())
    fark = kural_bagi.revizyon_farki(donem, paket=PAKET, rev=YENI_REV)
    assert fark.deger_degisen == (IZIN_KURALI,)
    assert [(k.model, k.kayit_id) for k in fark.kayitlar] == [("oab.ComplianceItem", str(satir.pk))]
    with pytest.raises(RevizyonOnayiGerekli):
        kural_bagi.revizyon_gecisi(donem, paket=PAKET, rev=YENI_REV)
    assert _bag(donem) == (PAKET, SON_REV)


def _r3te_acik_eksik(
    monkeypatch: pytest.MonkeyPatch, r3: dict[str, Any] | None = None, kurul_sayisi: int = 1
) -> tuple[OabTerm, list[ComplianceItem]]:
    """Dönem sentetik r3'e geçer; bağlı revizyonda olmayan kural için açık `EKSIK` satırları yazılır."""
    donem = _ilk_donem()
    kurullar = [_kurul(donem) for _ in range(kurul_sayisi)]
    _dagit(monkeypatch, *GERCEK, r3 or _ekleme_revizyonu())
    kural_bagi.revizyon_gecisi(donem, paket=PAKET, rev=YENI_REV)
    satirlar = [
        uyum.denetle(YENI_KURAL, donem=donem, konu=kurul, tarih=GUN).satir for kurul in kurullar
    ]
    return donem, [s for s in satirlar if s is not None]


@pytest.mark.django_db
def test_geri_almada_cikarilan_kuralin_satiri_listelenir(monkeypatch: pytest.MonkeyPatch) -> None:
    donem, (satir,) = _r3te_acik_eksik(monkeypatch)
    fark = kural_bagi.revizyon_farki(donem, paket=PAKET, rev=SON_REV)
    assert fark.cikarilan == (YENI_KURAL,)
    assert [(k.model, k.kayit_id) for k in fark.kayitlar] == [("oab.ComplianceItem", str(satir.pk))]
    with pytest.raises(RevizyonOnayiGerekli):
        kural_bagi.revizyon_gecisi(donem, paket=PAKET, rev=SON_REV)
    assert _bag(donem) == (PAKET, YENI_REV)


@pytest.mark.django_db
def test_geri_alinan_revizyonun_eksigi_kapanista_sapmaya_doner(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """§6.2-5, O3: kural bağlı revizyonda yoksa bayrak satırın yazıldığı revizyondan okunur."""
    donem, (satir,) = _r3te_acik_eksik(monkeypatch)
    kural_bagi.revizyon_gecisi(donem, paket=PAKET, rev=SON_REV, onay=True)
    uyum.kapanis_gecisi(
        donem, gerekceler={YENI_KURAL: uyum.Gerekce(metin="Uydurma gerekçe")}, tarih=GUN
    )
    satir.refresh_from_db()
    assert (satir.kind, satir.rev) == (ComplianceKind.SAPMA, YENI_REV)
    assert satir.justification_group is not None


@pytest.mark.django_db
def test_geri_alinan_kuralin_kapali_toplu_bayragi_satirin_revizyonundan(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    r3 = _ekleme_revizyonu()
    _kayit_al(r3, YENI_KURAL)["toplu_gerekce"] = False
    donem, satirlar = _r3te_acik_eksik(monkeypatch, r3, kurul_sayisi=2)
    kural_bagi.revizyon_gecisi(donem, paket=PAKET, rev=SON_REV, onay=True)
    with pytest.raises(GerekceGerekli):
        uyum.kapanis_gecisi(donem, gerekceler={YENI_KURAL: uyum.Gerekce(metin="Tek")}, tarih=GUN)
    assert {ComplianceItem.objects.get(pk=s.pk).kind for s in satirlar} == {ComplianceKind.EKSIK}


@pytest.mark.django_db
def test_fark_listesi_yalniz_kendi_donemine_bakar(monkeypatch: pytest.MonkeyPatch) -> None:
    eski = _ilk_donem()
    kurul = _dondurulmus_kurul(eski, datetime(2026, 10, 20, tzinfo=UTC))
    uyum.denetle(IZIN_KURALI, donem=eski, konu=kurul, tarih=GUN)
    OabTerm.objects.filter(pk=eski.pk).update(status=TermStatus.IPTAL, start_date=None)
    yeni = donemler.create_term(name="ikinci", school_year=eski.school_year, start_date=GUN)
    _dagit(monkeypatch, *GERCEK, _duzeltme_revizyonu())
    fark = kural_bagi.revizyon_farki(yeni, paket=PAKET, rev=YENI_REV)
    assert fark.duzeltilen == (IZIN_KURALI, CARPAN_KURALI)
    assert fark.kayitlar == ()


@pytest.mark.django_db
def test_etkilenen_kurulun_gunu_istanbul_gunudur(monkeypatch: pytest.MonkeyPatch) -> None:
    """31.12.2026 21:30 UTC, İstanbul'da 01.01.2027 00:30'dur: yeni değerle hesaplanır."""
    donem = _ilk_donem()
    kurul = _dondurulmus_kurul(donem, datetime(2026, 12, 31, 21, 30, tzinfo=UTC))
    assert kurul.quorum_required == 64
    _dagit(monkeypatch, *GERCEK, _deger_degisikligi_revizyonu(kid=CARPAN_KURALI, deger=3))
    fark = kural_bagi.revizyon_farki(donem, paket=PAKET, rev=YENI_REV)
    assert [(k.model, k.kayit_id, k.kural_id) for k in fark.kayitlar] == [
        ("oab.GeneralAssembly", str(kurul.pk), CARPAN_KURALI)
    ]


@pytest.mark.django_db
def test_etkilenen_kayit_ikinci_toplantida_birinci_gunle_hesaplanir(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Plan F2 §7 U6, U7: genel kurulun günü (`genel_kurul_gunu`) ikinci toplantıda yapılan kurulda
    ikinci toplantının günüdür; revizyon farkı ise dondurulmuş yeter sayıyı birinci toplantının
    günüyle yeniden hesaplar (dondurmanın kural günü). Çarpan 01.01.2027'de değişirse birinci toplantısı
    30.12.2026, ikinci toplantısı 10.01.2027 olan kurul etkilenmez; birinci toplantısı yeni değerin
    yürürlüğüne düşen kurul etkilenir."""
    donem = _ilk_donem()
    kurul = _dondurulmus_kurul(donem, datetime(2026, 12, 30, 7, 0, tzinfo=UTC))
    GeneralAssembly.objects.filter(pk=kurul.pk).update(
        status=AssemblyStatus.YAPILDI,
        called_by=AssemblyCaller.YONETIM_KURULU,
        second_meeting_at=datetime(2027, 1, 10, 7, 0, tzinfo=UTC),
        first_attendee_count=10,
        second_attendee_count=20,
        held_at_meeting=AssemblyMeeting.IKINCI,
    )
    assert selectors.genel_kurul_gunu(GeneralAssembly.objects.get(pk=kurul.pk)) == date(2027, 1, 10)
    _dagit(monkeypatch, *GERCEK, _deger_degisikligi_revizyonu(kid=CARPAN_KURALI, deger=3))
    assert kural_bagi.revizyon_farki(donem, paket=PAKET, rev=YENI_REV).kayitlar == ()
    GeneralAssembly.objects.filter(pk=kurul.pk).update(
        first_meeting_at=datetime(2027, 1, 2, 7, 0, tzinfo=UTC)
    )
    fark = kural_bagi.revizyon_farki(donem, paket=PAKET, rev=YENI_REV)
    assert [(k.model, k.kayit_id, k.kural_id) for k in fark.kayitlar] == [
        ("oab.GeneralAssembly", str(kurul.pk), CARPAN_KURALI)
    ]


@pytest.mark.django_db
def test_geri_alma_dagitimda_olmayan_revizyonu_kopyadan_okur(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    donem = _ilk_donem()
    r3 = _ekleme_revizyonu()
    _dagit(monkeypatch, *GERCEK, r3)
    kural_bagi.revizyon_gecisi(donem, paket=PAKET, rev=YENI_REV)
    _dagit(monkeypatch, r3)
    assert kural_bagi.revizyon_farki(donem, paket=PAKET, rev=SON_REV).cikarilan == (YENI_KURAL,)
    kural_bagi.revizyon_gecisi(donem, paket=PAKET, rev=SON_REV)
    assert _bag(donem) == (PAKET, SON_REV)


@pytest.mark.django_db
@pytest.mark.parametrize(
    "sql",
    [
        "UPDATE oab_rulepackage SET content = json_set(content, '$.kurallar[0].deger', 11) "
        "WHERE id = %s",
        "UPDATE oab_rulepackage SET content = json_set(content, '$.bozuk', 1.5) WHERE id = %s",
    ],
    ids=["deger", "kayan-nokta"],
)
def test_bozuk_kopyaya_gecilmez_donem_saglam_kopyasinda_kalir(
    monkeypatch: pytest.MonkeyPatch, sql: str
) -> None:
    """D7, §6.2-5: bozukluk geçiş anında bilinir; dönem salt okura düşmez."""
    donem = _ilk_donem()
    r3 = _ekleme_revizyonu()
    _dagit(monkeypatch, *GERCEK, r3)
    kural_bagi.revizyon_gecisi(donem, paket=PAKET, rev=YENI_REV)
    kural_bagi.revizyon_gecisi(donem, paket=PAKET, rev=SON_REV)
    hedef = RulePackage.objects.get(package=PAKET, rev=YENI_REV)
    with connection.cursor() as cursor:
        cursor.execute(sql, [hedef.pk])
    izler = AuditTrail.objects.filter(model="kural.revizyon_gecisi").count()
    with pytest.raises(ValueError, match="bozuk"):
        kural_bagi.revizyon_gecisi(donem, paket=PAKET, rev=YENI_REV)
    with pytest.raises(ValueError, match="bozuk"):
        kural_bagi.revizyon_farki(donem, paket=PAKET, rev=YENI_REV)
    with pytest.raises(ValueError, match="tutmuyor"):
        kural_bagi.kopya_dondur(yk.Paket.sozlukten(r3))
    assert _bag(donem) == (PAKET, SON_REV)
    assert AuditTrail.objects.filter(model="kural.revizyon_gecisi").count() == izler
    donem_kilidi.yazma_denetimi(OabTerm.objects.get(pk=donem.pk))


@pytest.mark.django_db
def test_donem_kopyasi_ozeti() -> None:
    """D7 dönem kolu: dondurulmuş kopyanın kanonik özeti."""
    donem = _ilk_donem()
    kopya = donem.rule_package
    assert kopya.content_sha256 == yk.icerik_ozeti(kopya.content) == yk.icerik_ozeti(EN_YENI)
    assert donem_kilidi.kural_kopyasi_tutuyor(donem)
    bozuk = deepcopy(EN_YENI)
    bozuk["kurallar"][0]["deger"] = 11
    with connection.cursor() as cursor:
        cursor.execute(
            "UPDATE oab_rulepackage SET content = %s WHERE id = %s",
            [json.dumps(bozuk, ensure_ascii=False), kopya.pk],
        )
    assert not donem_kilidi.kural_kopyasi_tutuyor(OabTerm.objects.get(pk=donem.pk))


# ============================================================ uyum hattı (§5 O3, §6.1)


@pytest.mark.django_db
def test_hesaplanan_degerde_fiili_fark_kaydedilir_uyari() -> None:
    """D1, KE-23: hesaplanan değer serttir, gerçek değer kaydedilir, fark uyarı + gerekçe olur."""
    donem = _ilk_donem()
    ozellik = {"okul.kantin": "KIRAYA_VERILIYOR"}
    with pytest.raises(KuralSert):
        uyum.denetle(
            "arz_bedeli.kira_oran",
            Decimal("0.05"),
            donem=donem,
            konu=donem,
            tarih=GUN,
            okul=ozellik,
        )
    with pytest.raises(GerekceGerekli):
        uyum.denetle(
            "arz_bedeli.kira_oran",
            Decimal("0.05"),
            donem=donem,
            konu=donem,
            tarih=GUN,
            okul=ozellik,
            fiili_kayit=True,
        )
    sonuc = uyum.denetle(
        "arz_bedeli.kira_oran",
        Decimal("0.05"),
        donem=donem,
        konu=donem,
        tarih=GUN,
        okul=ozellik,
        fiili_kayit=True,
        gerekce=uyum.Gerekce(metin="Uydurma gerekçe"),
    )
    assert sonuc.sonuc["durum"] == "uyari"
    assert sonuc.satir is not None and sonuc.satir.kind == ComplianceKind.SAPMA
    assert sonuc.satir.rule_id == "arz_bedeli.kira_oran"


@pytest.mark.django_db
def test_hesaplanan_olmayan_sert_kural_fiili_kayitla_gecmez() -> None:
    donem = _ilk_donem()
    with pytest.raises(KuralSert):
        uyum.denetle(
            "denetleme_kurulu.yk_uyesi_olamaz",
            False,
            donem=donem,
            konu=donem,
            tarih=GUN,
            fiili_kayit=True,
            gerekce=uyum.Gerekce(metin="Uydurma gerekçe"),
        )


@pytest.mark.django_db
def test_uyari_gerekcesiz_reddedilir_gerekceyle_kaydedilir() -> None:
    donem = _ilk_donem()
    kurul = _kurul(donem)
    with pytest.raises(GerekceGerekli):
        uyum.denetle(IZIN_KURALI, 3, donem=donem, konu=kurul, tarih=GUN)
    assert not ComplianceItem.objects.exists()
    sonuc = uyum.denetle(
        IZIN_KURALI, 3, donem=donem, konu=kurul, tarih=GUN, gerekce=uyum.Gerekce(metin="Uydurma")
    )
    assert sonuc.satir is not None
    satir = sonuc.satir
    assert (satir.kind, satir.rule_package, satir.rev) == (ComplianceKind.SAPMA, PAKET, SON_REV)
    assert satir.justification_group is not None
    iz = AuditTrail.objects.get(model="oab.ComplianceItem", object_id=str(satir.pk))
    assert iz.compliance_item_id == satir.pk
    assert iz.term_id == donem.pk
    assert iz.values["rule_id"] == [None, IZIN_KURALI]
    assert iz.values["rev"] == [None, SON_REV]
    assert denetim_izi.kaydi_dogrula(ComplianceItem, satir.pk) is True


@pytest.mark.django_db
def test_gerekce_alinmis_sapma_ayni_degerle_yeniden_sorulmaz() -> None:
    donem = _ilk_donem()
    kurul = _kurul(donem)
    uyum.denetle(
        IZIN_KURALI, 3, donem=donem, konu=kurul, tarih=GUN, gerekce=uyum.Gerekce(metin="Uydurma")
    )
    izler = AuditTrail.objects.count()
    sonuc = uyum.denetle(IZIN_KURALI, 3, donem=donem, konu=kurul, tarih=GUN)
    assert sonuc.satir is not None
    assert ComplianceItem.objects.count() == 1
    assert AuditTrail.objects.count() == izler


@pytest.mark.django_db
def test_sapan_deger_degisince_yeni_gerekce_istenir_ileti_ve_iz_guncellenir() -> None:
    """O3, O4: açık sapmanın değeri başka sapan değere dönerse yeni sapma gerekçesiz geçmez."""
    donem = _ilk_donem()
    kurul = _kurul(donem)
    satir = uyum.denetle(
        IZIN_KURALI, 3, donem=donem, konu=kurul, tarih=GUN, gerekce=uyum.Gerekce(metin="Birinci")
    ).satir
    assert satir is not None
    with pytest.raises(GerekceGerekli):
        uyum.denetle(IZIN_KURALI, 4, donem=donem, konu=kurul, tarih=GUN)
    satir.refresh_from_db()
    assert "3 gün" in satir.message
    izler = AuditTrail.objects.filter(model="oab.ComplianceItem", object_id=str(satir.pk)).count()
    uyum.denetle(
        IZIN_KURALI, 4, donem=donem, konu=kurul, tarih=GUN, gerekce=uyum.Gerekce(metin="İkinci")
    )
    satir.refresh_from_db()
    assert ComplianceItem.objects.count() == 1
    assert "4 gün" in satir.message
    assert satir.justification_group is not None and satir.justification_group.text == "İkinci"
    assert (
        AuditTrail.objects.filter(model="oab.ComplianceItem", object_id=str(satir.pk)).count()
        == izler + 1
    )
    assert denetim_izi.kaydi_dogrula(ComplianceItem, satir.pk) is True


@pytest.mark.django_db
def test_kayit_duzeltilince_sapma_kapanir() -> None:
    donem = _ilk_donem()
    kurul = _kurul(donem)
    uyum.denetle(
        IZIN_KURALI, 3, donem=donem, konu=kurul, tarih=GUN, gerekce=uyum.Gerekce(metin="Uydurma")
    )
    uyum.denetle(IZIN_KURALI, 15, donem=donem, konu=kurul, tarih=GUN)
    satir = ComplianceItem.objects.get()
    assert satir.kind == ComplianceKind.SAPMA
    assert satir.resolved_at is not None


@pytest.mark.django_db
def test_eksik_veri_gerekce_istemez() -> None:
    """R5: eksik gerekçesiz yazılır; bilgi girilince kapanır."""
    donem = _ilk_donem()
    kurul = _kurul(donem)
    sonuc = uyum.denetle(IZIN_KURALI, donem=donem, konu=kurul, tarih=GUN)
    assert sonuc.sonuc["durum"] == "eksik"
    assert sonuc.satir is not None
    assert (sonuc.satir.kind, sonuc.satir.justification_group) == (ComplianceKind.EKSIK, None)
    # İkinci denetim yeni satır açmaz; bilgi girilince kapanır, satır silinmez.
    uyum.denetle(IZIN_KURALI, donem=donem, konu=kurul, tarih=GUN)
    assert ComplianceItem.objects.count() == 1
    uyum.denetle(IZIN_KURALI, 15, donem=donem, konu=kurul, tarih=GUN)
    assert ComplianceItem.objects.get().resolved_at is not None


@pytest.mark.django_db
def test_eksik_bilgi_sapan_degerle_gelince_sapmaya_doner() -> None:
    donem = _ilk_donem()
    kurul = _kurul(donem)
    uyum.denetle(IZIN_KURALI, donem=donem, konu=kurul, tarih=GUN)
    with pytest.raises(GerekceGerekli):
        uyum.denetle(IZIN_KURALI, 3, donem=donem, konu=kurul, tarih=GUN)
    assert ComplianceItem.objects.get().kind == ComplianceKind.EKSIK
    uyum.denetle(
        IZIN_KURALI, 3, donem=donem, konu=kurul, tarih=GUN, gerekce=uyum.Gerekce(metin="Uydurma")
    )
    satir = ComplianceItem.objects.get()
    assert satir.kind == ComplianceKind.SAPMA
    assert satir.justification_group is not None


@pytest.mark.django_db
def test_eksik_veri_sapma_olan_kuralda_eksiklik_bastan_sapmadir(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    r3 = _rev(YENI_REV, (IZIN_KURALI, "duzeltme"))
    _kayit_al(r3, IZIN_KURALI)["eksik_veri"] = "sapma"
    _dagit(monkeypatch, r3)
    donem = _ilk_donem()
    kurul = _kurul(donem)
    with pytest.raises(GerekceGerekli):
        uyum.denetle(IZIN_KURALI, donem=donem, konu=kurul, tarih=GUN)


@pytest.mark.django_db
def test_denetlenmedi_satir_acmaz_bilgi_notu_doner() -> None:
    donem = _ilk_donem()
    kurul = _kurul(donem)
    sonuc = uyum.denetle(
        "genel_kurul.ilan_en_az_gun", 3, donem=donem, konu=kurul, tarih=date(2000, 1, 1)
    )
    assert sonuc.sonuc["durum"] == "denetlenmedi"
    assert sonuc.satir is None
    assert not ComplianceItem.objects.exists()


@pytest.mark.django_db
def test_kapanis_gecisinde_eksik_sapmaya_doner() -> None:
    donem = _ilk_donem()
    kurul = _kurul(donem)
    uyum.denetle(IZIN_KURALI, donem=donem, konu=kurul, tarih=GUN)
    with pytest.raises(GerekceGerekli):
        uyum.kapanis_gecisi(donem, konu=kurul, gerekceler={}, tarih=GUN)
    assert ComplianceItem.objects.get().kind == ComplianceKind.EKSIK
    cevrilen = uyum.kapanis_gecisi(
        donem,
        konu=kurul,
        gerekceler={IZIN_KURALI: uyum.Gerekce(metin="Uydurma gerekçe")},
        tarih=GUN,
    )
    assert [s.pk for s in cevrilen] == [ComplianceItem.objects.get().pk]
    satir = ComplianceItem.objects.get()
    assert satir.kind == ComplianceKind.SAPMA
    assert satir.justification_group is not None
    durum = AuditTrail.objects.filter(
        model="oab.ComplianceItem", object_id=str(satir.pk), action=AuditAction.DURUM
    )
    assert durum.count() == 1
    assert durum.get().compliance_item_id == satir.pk
    assert durum.get().values["kind"] == ["EKSIK", "SAPMA"]


@pytest.mark.django_db
def test_toplu_gerekce_bir_gerekce_cok_kayit() -> None:
    """Aynı kural ve kök neden için tek gerekçe; bağlanan her satır denetim izine yazılır."""
    donem = _ilk_donem()
    birinci, ikinci = _kurul(donem), _kurul(donem)
    for kurul, metin in ((birinci, "Uydurma toplu gerekçe"), (ikinci, "")):
        uyum.denetle(
            IZIN_KURALI,
            3,
            donem=donem,
            konu=kurul,
            tarih=GUN,
            gerekce=uyum.Gerekce(metin=metin, kok_neden="ilan-kaniti:1"),
        )
    gerekce = ComplianceJustification.objects.get()
    assert gerekce.root_cause == "ilan-kaniti:1"
    assert gerekce.text == "Uydurma toplu gerekçe"
    assert gerekce.items.count() == 2
    assert AuditTrail.objects.filter(model="oab.ComplianceItem").count() == 2
    assert AuditTrail.objects.filter(model="oab.ComplianceJustification").count() == 1


@pytest.mark.django_db
def test_toplu_gerekce_kapali_kuralda_tek_tek(monkeypatch: pytest.MonkeyPatch) -> None:
    r3 = _rev(YENI_REV, (IZIN_KURALI, "duzeltme"))
    _kayit_al(r3, IZIN_KURALI)["toplu_gerekce"] = False
    _dagit(monkeypatch, r3)
    donem = _ilk_donem()
    birinci, ikinci = _kurul(donem), _kurul(donem)
    uyum.denetle(
        IZIN_KURALI,
        3,
        donem=donem,
        konu=birinci,
        tarih=GUN,
        gerekce=uyum.Gerekce(metin="Birinci", kok_neden="ilan-kaniti:1"),
    )
    with pytest.raises(GerekceGerekli):
        uyum.denetle(
            IZIN_KURALI,
            3,
            donem=donem,
            konu=ikinci,
            tarih=GUN,
            gerekce=uyum.Gerekce(metin="", kok_neden="ilan-kaniti:1"),
        )
    uyum.denetle(
        IZIN_KURALI,
        3,
        donem=donem,
        konu=ikinci,
        tarih=GUN,
        gerekce=uyum.Gerekce(metin="İkinci", kok_neden="ilan-kaniti:1"),
    )
    assert ComplianceJustification.objects.count() == 2
    assert set(ComplianceJustification.objects.values_list("root_cause", flat=True)) == {""}


@pytest.mark.django_db
def test_toplu_gerekce_kapali_kuralda_kapanis_tek_tek(monkeypatch: pytest.MonkeyPatch) -> None:
    """O3: tek metin her satıra çoğaltılmaz; kök neden yok sayılır, her kayıt kendi metnini alır."""
    r3 = _rev(YENI_REV, (IZIN_KURALI, "duzeltme"))
    _kayit_al(r3, IZIN_KURALI)["toplu_gerekce"] = False
    _dagit(monkeypatch, r3)
    donem = _ilk_donem()
    kurullar = (_kurul(donem), _kurul(donem))
    for kurul in kurullar:
        uyum.denetle(IZIN_KURALI, donem=donem, konu=kurul, tarih=GUN)
    with pytest.raises(GerekceGerekli, match="kendi gerekçesini"):
        uyum.kapanis_gecisi(
            donem,
            gerekceler={IZIN_KURALI: uyum.Gerekce(metin="Tek", kok_neden="ilan-kaniti:1")},
            tarih=GUN,
        )
    assert set(ComplianceItem.objects.values_list("kind", flat=True)) == {ComplianceKind.EKSIK}
    assert not ComplianceJustification.objects.exists()
    for kurul, metin in zip(kurullar, ("Birinci", "İkinci"), strict=True):
        uyum.kapanis_gecisi(
            donem,
            konu=kurul,
            gerekceler={IZIN_KURALI: uyum.Gerekce(metin=metin, kok_neden="ilan-kaniti:1")},
            tarih=GUN,
        )
    assert set(ComplianceItem.objects.values_list("kind", flat=True)) == {ComplianceKind.SAPMA}
    assert {g.text for g in ComplianceJustification.objects.all()} == {"Birinci", "İkinci"}
    assert set(ComplianceJustification.objects.values_list("root_cause", flat=True)) == {""}


@pytest.mark.django_db
def test_toplu_gerekce_acik_kuralda_kapanis_tek_gerekceyle_gecer() -> None:
    donem = _ilk_donem()
    for kurul in (_kurul(donem), _kurul(donem)):
        uyum.denetle(IZIN_KURALI, donem=donem, konu=kurul, tarih=GUN)
    cevrilen = uyum.kapanis_gecisi(
        donem,
        gerekceler={IZIN_KURALI: uyum.Gerekce(metin="Uydurma", kok_neden="ilan-kaniti:1")},
        tarih=GUN,
    )
    assert len(cevrilen) == 2
    assert ComplianceJustification.objects.get().items.count() == 2


@pytest.mark.django_db
def test_kapanis_gecisi_yalniz_verilen_kaydin_eksigini_cevirir() -> None:
    donem = _ilk_donem()
    birinci, ikinci = _kurul(donem), _kurul(donem)
    satir_a = uyum.denetle(IZIN_KURALI, donem=donem, konu=birinci, tarih=GUN).satir
    satir_b = uyum.denetle(IZIN_KURALI, donem=donem, konu=ikinci, tarih=GUN).satir
    assert satir_a is not None and satir_b is not None
    uyum.kapanis_gecisi(
        donem, konu=birinci, gerekceler={IZIN_KURALI: uyum.Gerekce(metin="Uydurma")}, tarih=GUN
    )
    satir_a.refresh_from_db()
    satir_b.refresh_from_db()
    assert (satir_a.kind, satir_b.kind) == (ComplianceKind.SAPMA, ComplianceKind.EKSIK)


@pytest.mark.django_db
def test_kapanmis_eksik_kapanista_yeniden_cevrilmez() -> None:
    donem = _ilk_donem()
    kurul = _kurul(donem)
    uyum.denetle(IZIN_KURALI, donem=donem, konu=kurul, tarih=GUN)
    uyum.denetle(IZIN_KURALI, 15, donem=donem, konu=kurul, tarih=GUN)
    assert uyum.kapanis_gecisi(donem, gerekceler={}, tarih=GUN) == []
    assert ComplianceItem.objects.get().kind == ComplianceKind.EKSIK


@pytest.mark.django_db
def test_kapanan_sapmadan_sonra_yeni_sapma_yeni_satir_acar() -> None:
    donem = _ilk_donem()
    kurul = _kurul(donem)
    gerekce = uyum.Gerekce(metin="Uydurma")
    uyum.denetle(IZIN_KURALI, 3, donem=donem, konu=kurul, tarih=GUN, gerekce=gerekce)
    uyum.denetle(IZIN_KURALI, 15, donem=donem, konu=kurul, tarih=GUN)
    uyum.denetle(IZIN_KURALI, 3, donem=donem, konu=kurul, tarih=GUN, gerekce=gerekce)
    assert ComplianceItem.objects.count() == 2
    assert ComplianceItem.objects.filter(resolved_at__isnull=True).count() == 1


@pytest.mark.django_db
def test_denetlenmedi_acik_satira_dokunmaz() -> None:
    donem = _ilk_donem()
    kurul = _kurul(donem)
    uyum.denetle(IZIN_KURALI, donem=donem, konu=kurul, tarih=GUN)
    sonuc = uyum.denetle(IZIN_KURALI, 3, donem=donem, konu=kurul, tarih=date(2000, 1, 1))
    assert sonuc.sonuc["durum"] == "denetlenmedi"
    satir = ComplianceItem.objects.get()
    assert (satir.kind, satir.resolved_at) == (ComplianceKind.EKSIK, None)


@pytest.mark.django_db
def test_kok_neden_baska_kuralin_gerekcesine_baglanmaz() -> None:
    donem = _ilk_donem()
    kurul = _kurul(donem)
    uyum.denetle(
        IZIN_KURALI,
        3,
        donem=donem,
        konu=kurul,
        tarih=GUN,
        gerekce=uyum.Gerekce(metin="Uydurma", kok_neden="ortak"),
    )
    with pytest.raises(GerekceGerekli):
        uyum.denetle(
            "genel_kurul.olagan_son_ay",
            11,
            donem=donem,
            konu=kurul,
            tarih=GUN,
            gerekce=uyum.Gerekce(metin="", kok_neden="ortak"),
        )
    assert ComplianceItem.objects.count() == 1


@pytest.mark.django_db
def test_eksikten_donen_sapma_ileti_paket_ve_revizyonu_gunceller(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    donem = _ilk_donem()
    kurul = _kurul(donem)
    satir = uyum.denetle(IZIN_KURALI, donem=donem, konu=kurul, tarih=GUN).satir
    assert satir is not None
    assert (satir.message, satir.rule_package, satir.rev) == (erisim.EKSIK_NOTU, PAKET, SON_REV)
    r3 = _rev(YENI_REV)
    r3["paket"] = "OAB-2099.01"
    _dagit(monkeypatch, *GERCEK, r3)
    kural_bagi.revizyon_gecisi(donem, paket="OAB-2099.01", rev=YENI_REV)
    uyum.denetle(
        IZIN_KURALI, 3, donem=donem, konu=kurul, tarih=GUN, gerekce=uyum.Gerekce(metin="Uydurma")
    )
    satir.refresh_from_db()
    assert satir.kind == ComplianceKind.SAPMA
    assert "3 gün" in satir.message
    assert (satir.rule_package, satir.rev) == ("OAB-2099.01", YENI_REV)
