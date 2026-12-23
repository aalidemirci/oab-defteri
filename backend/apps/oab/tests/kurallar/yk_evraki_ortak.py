"""E15, E16, E23 ve E65 testlerinin uydurma kurulumu, kabul örnekleri, pilot tablosu ve metin listesi
(`ev::` F3a-4a kümesi; plan F3 §4.1, §10).

Birlik `gorev_evraki_ortak.tam_kurulum`'unkidir. Üstüne: noter tasdikli karar defteri (programdan önceki
son sıra no 7), 03.11.2026 aylık toplantısı (bir karar deftere işlenmiş, bir harcama ve bir yedek çağırma
kararı kabul edilmiş, bir karar reddedilmiş, biri iptal), 10.11.2026'da öğrencisi ayrılan üyenin düşmesi
ve ikinci yedeğin sıra dışı çağrılması, 01.12.2026'da yeter sayısı sağlanamayan toplantı, sıra atlayan
gelen-giden evrak kaydı.

Kişi adları, karar metinleri ve sayılar UYDURMADIR (sözlük §2.1).
"""

from __future__ import annotations

import io
from collections.abc import Callable, Iterator
from dataclasses import dataclass
from datetime import date
from typing import Any

from django.db.models import Model
from rest_framework.test import APIClient

from apps.oab.models import (
    BoardDecision,
    BoardMeeting,
    BookCertifier,
    DecisionKind,
    DecisionStatus,
    DropKind,
    GeneratedDocument,
    MeetingKind,
    OfficialBook,
    OrganMembership,
)
from apps.oab.services import evrak as evrak_servisi
from apps.oab.services import gelen_giden_evrak, kararlar, kurullar, uyelik_gecisleri, uyum
from apps.oab.services import yonetim_kurulu_evraki as yke
from apps.oab.services.gorev_evraki import BOS
from apps.oab.tests import uyelik_ortak as o
from apps.oab.tests.kurallar import gorev_evraki_ortak as ge_ortak
from apps.okul.models import AccountRole
from shared import docx, evrak, xlsx
from shared.text import tr_upper

TOPLANTI_GUNU = date(2026, 11, 3)
DUSME_GUNU = date(2026, 11, 10)
CAGRI_GUNU = date(2026, 11, 11)
IKINCI_TOPLANTI_GUNU = date(2026, 12, 1)
YIL = 2026
GEREKCE = uyum.Gerekce(metin="Uydurma gerekçe.")
GUNDEM = "1. Uydurma birinci madde\n2) Uydurma ikinci madde\n\nUydurma üçüncü madde"

#: Sayfa bütçesi, gerçek uzunlukta uydurma veriyle (ölçülen; tasarım sınırı yazmaz, §9.1-4).
SAYFA_SINIRI: dict[str, int] = {"E15": 4, "E16": 4, "E23": 2, "E65": 2}


@dataclass
class Kurulum:
    """Kurulan kayıtlar."""

    temel: ge_ortak.Kurulum
    toplanti: BoardMeeting
    yeter_sayisiz: BoardMeeting
    islenen: BoardDecision
    dusen: OrganMembership
    yedek: OrganMembership
    defter: OfficialBook


def karar(toplanti: BoardMeeting, kind: str, metin: str, *, kabul: int = 4) -> BoardDecision:
    """Sonucu yazılmış karar; üçten az kabulde reddedilmiş."""
    taslak = kurullar.karar_taslagi_olustur(toplanti, kind=kind, text=metin)
    durum = DecisionStatus.KABUL_EDILDI if kabul >= 3 else DecisionStatus.REDDEDILDI
    return kararlar.karar_sonucu_yaz(
        taslak, status=durum, votes_for=kabul, votes_against=4 - kabul, gerekce=GEREKCE
    )


def aylik_toplanti(
    k: ge_ortak.Kurulum, uyeler: list[OrganMembership], gun: date, katilmayan: dict[int, bool]
) -> BoardMeeting:
    """Sonucu yazılmış aylık toplantı; `katilmayan`: üye sırası → özürlü mü."""
    toplanti = kurullar.toplanti_olustur(
        donem=k.donem,
        organ="YK",
        kind=MeetingKind.AYLIK,
        scheduled_at=o.saat(gun),
        place=ge_ortak.TOPLANTI_YERI,
        agenda=GUNDEM,
    )
    kurullar.katilim_toplu_yaz(
        toplanti,
        [
            kurullar.KatilimSatiri(
                uyelik=u, present=i not in katilmayan, excused=katilmayan.get(i, False)
            )
            for i, u in enumerate(uyeler)
        ],
    )
    yaz = kurullar.toplanti_yapildi if len(katilmayan) < 2 else kurullar.toplanti_yeter_sayi_yok
    return yaz(toplanti, held_at=o.saat(gun))


def kurulum(*, uzun: bool = False, gizli: str = "Uydurma gerekçe.") -> Kurulum:
    """Modül başlığındaki uydurma birlik. `gizli`: belgeye girmemesi gereken serbest metinler."""
    k = ge_ortak.tam_kurulum(uzun=uzun)
    dolgu = " Uydurma ayrıntı cümlesi, gerçek uzunlukta bir karar metnini temsil eder." * 4
    ek = dolgu if uzun else ""
    kurullar.karar_defteri_olustur(
        certified_by=BookCertifier.NOTER,
        certified_on=date(2024, 9, 2),
        last_no_before_program=7,
        last_page_before_program=3,
    )
    toplanti = aylik_toplanti(k, k.yk_asillar, TOPLANTI_GUNU, {4: False})
    islenen = karar(toplanti, DecisionKind.OLAGAN, "Uydurma olağan karar." + ek)
    with o.rol_olarak(AccountRole.SEKRETER):
        islenen = kararlar.deftere_isle(islenen, decision_no=8, page_no=4)
    karar(toplanti, DecisionKind.HARCAMA, "Uydurma harcama kararı." + ek)
    cagri_karari = karar(toplanti, DecisionKind.YEDEK_CAGIRMA, "Uydurma çağrı kararı." + ek)
    karar(toplanti, DecisionKind.DIGER, "Uydurma reddedilen öneri." + ek, kabul=2)
    vazgecilen = kurullar.karar_taslagi_olustur(
        toplanti, kind=DecisionKind.OLAGAN, text="Uydurma vazgeçilen taslak."
    )
    kurullar.karar_durumu_yaz(vazgecilen, DecisionStatus.IPTAL, gerekce=GEREKCE)
    dusen = uyelik_gecisleri.uyeligi_dusur(
        k.yk_asillar[4],
        drop_kind=DropKind.OGRENCI_AYRILDI,
        end_date=DUSME_GUNU,
        dropped_reason=gizli,
        gerekce=GEREKCE,
    )
    with o.rol_olarak(AccountRole.SEKRETER):
        yedek = uyelik_gecisleri.yedek_cagir(
            k.yk_yedekler[1],
            organ="YK",
            promoted_on=CAGRI_GUNU,
            karar=cagri_karari,
            gerekce=uyum.Gerekce(metin=gizli),
        )
    yeter_sayisiz = aylik_toplanti(
        k, [*k.yk_asillar[:4], yedek], IKINCI_TOPLANTI_GUNU, {1: True, 4: False}
    )
    defter = gelen_giden_evrak.evrak_defteri_olustur(
        **o.MEM_TASDIKI, certification_no="U-12", last_no_before_program=3
    )
    # Programdan önceki son no yalnız defterin kaydedildiği yılda sayılır: kurgu takvimden bağımsız olsun.
    OfficialBook.objects.filter(pk=defter.pk).update(created_at=o.saat(date(YIL, 11, 1)))
    defter.refresh_from_db()
    for no, yon, taraf in (
        (4, "GELEN", "Uydurma Belediye Başkanlığı"),
        (7, "GIDEN", "Uydurma Yayınevi"),
        (8, "GELEN", "Uydurma Dernek"),
    ):
        gelen_giden_evrak.evrak_kaydet(
            direction=yon,
            tarih=date(YIL, 11, no),
            counterparty=taraf,
            subject=f"Uydurma konu {no}",
            external_ref=f"U-{no}",
            record_no=no,
            gerekce=GEREKCE,
        )
    return Kurulum(k, toplanti, yeter_sayisiz, islenen, dusen, yedek, defter)


def konu(kod: str, k: Kurulum) -> Model:
    konular: dict[str, Model] = {
        yke.E15: k.toplanti,
        yke.E16: k.temel.donem,
        yke.E23: k.defter,
        yke.E65: k.yedek,
    }
    return konular[kod]


def yol(kod: str, konu_: Model) -> str:
    kok = {
        yke.E15: "yk-meetings",
        yke.E16: "terms",
        yke.E23: "document-books",
        yke.E65: "memberships",
    }[kod]
    return f"/api/v1/oab/{kok}/{konu_.pk}/documents/{kod.lower()}/"


def uret(
    kod: str, k: Kurulum, *, rol: AccountRole = AccountRole.SEKRETER
) -> tuple[GeneratedDocument, list[str]]:
    """Üretim ucundan; varsayılan yazar sekreterdir."""
    govde: dict[str, Any] = {"yil": YIL} if kod == yke.E23 else {}
    with o.rol_olarak(rol):
        yanit = APIClient().post(yol(kod, konu(kod, k)), govde, format="json")
    assert yanit.status_code == 201, yanit.content
    veri = yanit.json()
    return GeneratedDocument.objects.get(pk=veri["evrak"]["id"]), veri["uyarilar"]


def belge(kod: str, k: Kurulum | None = None, *, uzun: bool = False) -> evrak.Belge:
    """Kayda geçmiş belgenin içerik modeli."""
    kayit, _ = uret(kod, k or kurulum(uzun=uzun))
    return evrak_servisi.yeniden_ciz(kayit)


def metin_akisi(bayt: bytes, bicim: str) -> list[str]:
    """Word ya da Excel dosyasının gövde metni; PDF'te sayfaların metni."""
    if bicim == "DOCX":
        return list(docx.govde_metin_akisi(docx.ac(bayt)))
    if bicim == "XLSX":
        return list(xlsx.metin_akisi(bayt))
    from pypdf import PdfReader

    return [sayfa.extract_text() for sayfa in PdfReader(io.BytesIO(bayt)).pages]


def tablolar(belge_: evrak.Belge) -> list[evrak.Tablo]:
    return [b for b in belge_.bloklar if isinstance(b, evrak.Tablo)]


def paragraflar(belge_: evrak.Belge) -> list[str]:
    """Resmî yazının metin paragrafları."""
    return [b.metin for b in belge_.bloklar if isinstance(b, evrak.MetinParagrafi)]


def ad(uyelik: OrganMembership) -> str:
    return evrak.ad_soyad(uyelik.person.first_name, uyelik.person.last_name)


def imzalar(belge_: evrak.Belge) -> list[tuple[str, str]]:
    return [
        (s.ad, s.gorev)
        for b in belge_.bloklar
        if isinstance(b, evrak.Imza | evrak.ResmiImza)
        for s in b.sahipler
    ]


# ---------------------------------------------------------------------------
# Kabul örnekleri (tasarım §9.6)
# ---------------------------------------------------------------------------
def _kabul_e15() -> None:
    k = kurulum()
    kayit, uyarilar = uret(yke.E15, k)
    b = evrak_servisi.yeniden_ciz(kayit)
    assert kayit.term_id == k.temel.donem.pk and set(kayit.formats) == {"PDF", "DOCX"}
    bilgi, katilim, gundem, kararlar_ = tablolar(b)
    satir = {s[0]: s[1] for s in bilgi.satirlar}
    assert satir[yke.SATIR_ZAMAN_YER] == f"03.11.2026 15:00 · {ge_ortak.TOPLANTI_YERI}"
    assert satir[yke.SATIR_YETER_SAYI] == "4" and satir[yke.SATIR_KARAR_YETER_SAYISI] == "3"
    assert satir[yke.SATIR_KATILAN] == "4"
    a = k.temel.yk_asillar
    assert katilim.satirlar == (
        ("Başkan", ad(a[0]), "X", "", "", ""),
        ("Başkan yardımcısı", ad(a[1]), "X", "", "", ""),
        ("Muhasip", ad(a[2]), "X", "", "", ""),
        ("Sekreter", ad(a[3]), "X", "", "", ""),
        ("Üye", ad(a[4]), "", "", "X", ""),
    )
    assert [s[:2] for s in gundem.satirlar] == [
        ("1", "Uydurma birinci madde"),
        ("2", "Uydurma ikinci madde"),
        ("3", "Uydurma üçüncü madde"),
    ]
    islenen, harcama, cagri, ret = kararlar_.satirlar
    assert islenen[0].startswith("8") and "4" in islenen[0]
    assert islenen[2] == "Kabul: 4, ret: 0. Karar alındı."
    assert harcama[0] == cagri[0] == ret[0] == BOS
    assert harcama[1].startswith("Harcama: ") and harcama[1].endswith(yke.HARCAMA_BOSLUKLARI)
    assert cagri[1].startswith("Yedek çağırma: ")
    assert ret[2] == "Kabul: 2, ret: 2. Karar alınmadı."
    assert "vazgeçilen" not in " ".join(evrak.metin_akisi(b))
    assert imzalar(b) == [
        (ad(a[0]), "Başkan"),
        (ad(a[1]), "Başkan yardımcısı"),
        (ad(a[2]), "Muhasip"),
        (ad(a[3]), "Sekreter"),
    ]
    assert uyarilar == [yke.UYARI_HARCAMA]
    # Dörtten az katılım: karar bölümü yerine tek satır; ibare ve konum cümlesi kalır (U17).
    with o.rol_olarak(AccountRole.SEKRETER):
        sonuc = yke.uret(yke.E15, k.yeter_sayisiz)
    b = evrak_servisi.yeniden_ciz(sonuc.kayit)
    assert evrak.Paragraf(yke.TOPLANTI_YAPILAMADI) in b.bloklar and len(tablolar(b)) == 3
    assert evrak.KonumCumlesi(evrak.KDT) in b.bloklar
    assert b.bloklar[0] == evrak.Baslik(yke.BELGE_ADLARI["E15"], alt=evrak.TASLAK_IBARESI)
    assert {ad_ for ad_, _g in imzalar(b)} == {ad(a[0]), ad(a[2]), ad(a[3])}


def _kabul_e16() -> None:
    k = kurulum()
    kayit, uyarilar = uret(yke.E16, k)
    b = evrak_servisi.yeniden_ciz(kayit)
    assert set(kayit.formats) == {"PDF", "DOCX", "XLSX"}
    toplantilar, katilim, degisiklik = tablolar(b)
    assert [s[1:6] for s in toplantilar.satirlar] == [
        ("17.10.2026 15:00", "Görev bölümü", "4", "Yapıldı", BOS),
        ("03.11.2026 15:00", "Aylık", "4", "Yapıldı", f"8, {BOS}"),
        ("01.12.2026 15:00", "Aylık", "3", "Yeter sayı sağlanamadı", yke.YOK),
    ]
    assert {s[6] for s in toplantilar.satirlar} == {BOS}
    satirlar = {s[0]: s[1:] for s in katilim.satirlar}
    assert satirlar[ad(k.dusen)] == ("Özürlü", "Özürsüz", yke.YOK)
    assert satirlar[ad(k.yedek)] == (yke.YOK, yke.YOK, "Özürsüz")
    assert satirlar[ad(k.temel.yk_asillar[1])] == ("Katıldı", "Katıldı", "Özürlü")
    assert len(satirlar) == 6  # çağrılmamış yedekler yok
    assert degisiklik.satirlar == (
        (
            ad(k.dusen),
            yke.NEDEN_DUSME[DropKind.OGRENCI_AYRILDI],
            "10.11.2026",
            f"{ad(k.yedek)} (2)",
            "11.11.2026",
            BOS,
        ),
    )
    assert imzalar(b) == [
        (ad(k.temel.yk_asillar[3]), "Sekreter"),
        (ad(k.temel.yk_asillar[0]), "Birlik Başkanı"),
    ]
    assert uyarilar == [yke.UYARI_AYLIK_BILDIRIM]


def _kabul_e23() -> None:
    k = kurulum()
    uret(yke.E65, k)
    kayit, uyarilar = uret(yke.E23, k, rol=AccountRole.YONETICI)
    b = evrak_servisi.yeniden_ciz(kayit)
    assert (kayit.term_id, kayit.period_key, kayit.formats) == (None, "2026", ["PDF", "XLSX"])
    bilgi, dokum = tablolar(b)
    satir = {s[0]: s[1] for s in bilgi.satirlar}
    assert satir[yke.SATIR_YIL] == "2026" and satir[yke.SATIR_KAYIT_SAYISI] == "3"
    assert "01.09.2025" in satir[yke.SATIR_TASDIK] and "U-12" in satir[yke.SATIR_TASDIK]
    assert dokum.satirlar == (
        ("4", "04.11.2026", "Gelen", "Uydurma Belediye Başkanlığı", "Uydurma konu 4", "U-4"),
        ("5-6", "", "", "", yke.SIRA_ATLAMASI, ""),
        ("7", "07.11.2026", "Giden", "Uydurma Yayınevi", "Uydurma konu 7", "U-7"),
        ("8", "08.11.2026", "Gelen", "Uydurma Dernek", "Uydurma konu 8", "U-8"),
    )
    assert imzalar(b) == [(ad(k.temel.yk_asillar[3]), "Sekreter")]
    assert yke.UYARI_SIRA_ATLAMASI in uyarilar


def _kabul_e65() -> None:
    k = kurulum(gizli="Uydurma gizli ayrıntı")
    kayit, uyarilar = uret(yke.E65, k)
    b = evrak_servisi.yeniden_ciz(kayit)
    akis = " ".join(evrak.metin_akisi(b))
    assert paragraflar(b) == [
        yke.E65_YK_CAGRI.format(neden=yke.E65_NEDENLER[DropKind.OGRENCI_AYRILDI], gun="11.11.2026"),
        yke.E65_SIRA_DISI.format(sira=2),
        yke.E65_KARAR.format(gun="03.11.2026", no=BOS),
        yke.E65_GOREV_BOLUMU.format(sure=7, son="18.11.2026"),
        "Bilgilerinize sunulur.",
    ]
    assert ad(k.dusen) not in akis and "gizli" not in akis
    assert uyarilar == [yke.UYARI_KARAR_ISLENMEDI, yke.UYARI_E65_SAYI]


KABULLER: dict[str, Callable[[], None]] = {
    yke.E15: _kabul_e15,
    yke.E16: _kabul_e16,
    yke.E23: _kabul_e23,
    yke.E65: _kabul_e65,
}

#: Şablonun bölüm ve alanları (GNL-OAB-FR-007, 008): (şablondaki, belgedeki karşılığı, gerekçe).
PILOT: dict[str, list[tuple[str, str | None, str]]] = {
    yke.E15: [
        ("A. Toplantı ve katılım", "A. Toplantı ve katılım", ""),
        ("Toplantı no, tarih, saat, yer", yke.SATIR_ZAMAN_YER, ""),
        ("Çağrı", None, "Yönetmelik yönetim kurulu toplantısının çağrısını düzenlemez"),
        ("Görev, ad, katıldı, özürlü, özürsüz, imza", "Özürsüz", ""),
        ("Toplantı yeter sayısı", yke.SATIR_YETER_SAYI, ""),
        ("B. Gündem", "B. Gündem", ""),
        ("Madde, ilgili belge, görüşme özeti", "Görüşme özeti", ""),
        ("Okul talebinin tarihi", None, "Harcama talebi F4'tedir"),
        ("C. Kararlar", "C. Kararlar", ""),
        ("Karar no, karar, oylama, sorumlu/süre", "Sorumlu ve süre", ""),
        ("Ödeme usulü", None, "Ödeme kaydı F4'tedir; karar metnine el ile yazılır"),
    ],
    yke.E16: [
        ("A. Aylık toplantı çizelgesi", "A. Toplantılar", ""),
        ("Müdüre yazılı bildirim tarihi", "Aylık yazılı bildirim (md. 18/5)", ""),
        ("Üye bazlı katılım", "B. Üyelerin katılımı", ""),
        (
            "B. Devamsızlık ve üyelik değişikliği",
            "C. Devamsızlık ve üyelik değişiklikleri",
            "",
        ),
        ("Çağrılan yedek (oy sırası)", "Çağrılan yedek (oy sırası)", ""),
        ("Yeni görev bölümü tarihi", "Yeni görev bölümü", ""),
        ("Eylül-Haziran ay iskeleti", None, "Satırlar gerçek toplantılardandır (plan F3 §4.1)"),
        ("Suç engeli sebebi (md. 12/5)", None, "Özel nitelikli kişisel veri belgeye girmez"),
    ],
}
PILOT_ALINMAYANLAR: dict[str, tuple[str, ...]] = {
    yke.E15: ("≥", "OAB-FR", "Ödeme usulü", "Görüldü", "talebin tarihi"),
    yke.E16: ("12/5", "OAB-FR", "Haziran", "Görüldü"),
}


def kullanici_metinleri() -> Iterator[str]:
    """Dört belgenin kullanıcıya görünen sabit metinleri (yer tutucular sözlükteki biçimiyle)."""
    g = "gg.aa.yyyy"
    yield from yke.BELGE_ADLARI.values()
    yield from (tr_upper(a) for kod, a in yke.BELGE_ADLARI.items() if kod != yke.E65)
    yield from yke.BASLANGIC_GUNDEMI
    yield from (*yke.E15_BOLUMLER, yke.SATIR_TOPLANTI, yke.SATIR_ZAMAN_YER, yke.SATIR_YETER_SAYI)
    yield yke.TOPLANTI_ADI.format(no="N", tur="<tür>")
    yield from (yke.SATIR_KARAR_YETER_SAYISI, yke.SATIR_KATILAN, *yke.KATILIM_BASLIKLARI)
    yield from (yke.GOREVDE_DEGIL.format(ad="Ad SOYAD"), *yke.GUNDEM_BASLIKLARI)
    yield from (*yke.KARAR_BASLIKLARI, yke.KARAR_DUZELTIR.format(no="N"))
    yield from (yke.KARAR_SERHI.format(metin="<metin>"), yke.HARCAMA_BOSLUKLARI)
    yield from (yke.OYLAR.format(kabul="N", ret="N"), yke.KARAR_ALINDI, yke.KARAR_ALINMADI)
    yield from (yke.TOPLANTI_YAPILAMADI, *yke.E16_BOLUMLER, *yke.TOPLANTI_BASLIKLARI)
    yield from (yke.SONUC_YAPILDI, yke.SONUC_YAPILAMADI, yke.UYE_BASLIGI)
    yield from (yke.KATILDI, yke.OZURLU, yke.OZURSUZ, yke.SAYILMAZ.format(durum="<durum>"))
    yield from (*yke.DEGISIKLIK_BASLIKLARI, *yke.NEDEN_DUSME.values())
    yield yke.NEDEN_DEVAMSIZ.format(sinir="N", gun=g)
    yield from (yke.DEGISIKLIK_YOK, yke.TOPLANTI_KAYDI_YOK)
    yield yke.YETER_SAYI_ALTI.format(tetik=g, son=g)
    yield from (*yke.E23_BASLIKLARI, yke.SATIR_DEFTER, yke.SATIR_TASDIK, yke.SATIR_YIL)
    yield from (yke.SATIR_KAYIT_SAYISI, yke.SIRA_ATLAMASI, yke.E65_KONU)
    yield yke.E65_DK_CAGRI_ATIFSIZ.format(neden="<neden>", koltuk="<koltuk>", gun=g)
    yield from (yke.E65_SIRA_BELIRSIZ.format(sira="N"), *yke.E65_KOLTUKLAR.values())
    for metin in (yke.E65_YK_CAGRI, yke.E65_YK_CAGRI_12_3):
        yield metin.format(neden="<neden>", gun=g)
    yield from (yke.E65_SIRA.format(sira="N"), yke.E65_SIRA_DISI.format(sira="N"))
    yield from (yke.E65_KARAR.format(gun=g, no="N"), yke.E65_GOREV_BOLUMU.format(sure="N", son=g))
    yield from (yke.E65_DK_CAGRI.format(ay="N", gun=g), yke.E65_BITIS, *yke.E65_NEDENLER.values())
    yield from (
        yke.UYARI_KURAL_YOK,
        yke.UYARI_GUNDEM_YOK,
        yke.UYARI_METIN_OKUNAMADI,
        yke.UYARI_KARAR_YOK,
        yke.UYARI_KARAR_METNI_YOK,
        yke.UYARI_HARCAMA,
        yke.UYARI_SAKAT_KARAR,
        yke.UYARI_KATILIM_EKSIK,
        yke.UYARI_AYLIK_BILDIRIM,
        yke.UYARI_SIRA_ATLAMASI,
        yke.UYARI_KAYITSIZ_GIDEN.format(adlar="<belge adları>"),
        yke.UYARI_NEDEN_YOK,
        yke.UYARI_NEDEN_BELIRSIZ,
        yke.UYARI_OY_SIRASI_YOK,
        yke.UYARI_SIRA_DOGRULANAMADI,
        yke.UYARI_GOREVLENDIRME_SURESI,
        yke.UYARI_KARAR_BAGI_YOK,
        yke.UYARI_KARAR_ISLENMEDI,
        yke.UYARI_E65_SAYI,
        yke.KONU_GECERSIZ,
        yke.TOPLANTI_IPTAL,
        yke.YIL_GECERSIZ,
        yke.KAYIT_YOK,
        yke.CAGRI_YOK,
    )
