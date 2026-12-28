"""E15, E16, E23 ve E65'in servisi ve uçları (F3a-4a; `yonetim_kurulu_evraki`).

Kabul örnekleri, konum cümleleri, biçim eşdeğerliği ve sözlük `tests/kurallar/test_evrak_kurallari.py`
altındadır; burada kenar durumlar, retler, üreten roller, dönem anahtarı ve E65'in giden evrak kaydı
sınanır. Adlar ve sayılar UYDURMADIR.
"""

from __future__ import annotations

from datetime import date
from typing import Any

import pytest
from django.db import IntegrityError, connection, transaction
from django.utils import timezone
from rest_framework.test import APIClient

from apps.oab.kurallar import YururlukteDegerYok
from apps.oab.models import (
    BoardMeeting,
    DecisionKind,
    DocumentRecord,
    DocumentStatus,
    DropKind,
    EvrakKaydiGecersiz,
    GeneratedDocument,
    MeetingKind,
    MembershipRole,
    OrganMembership,
    SeatGroup,
    SeatType,
)
from apps.oab.services import evrak as evrak_servisi
from apps.oab.services import (
    gelen_giden_evrak,
    gorev_bolumu,
    kararlar,
    kisiler,
    kurullar,
    uyelik_gecisleri,
    uyum,
)
from apps.oab.services import yonetim_kurulu_evraki as yke
from apps.oab.services.gorev_evraki import BOS, UYARI_GOREV_BOS
from apps.oab.tests import uyelik_ortak as o
from apps.oab.tests.kurallar import gorev_evraki_ortak as ge_ortak
from apps.oab.tests.kurallar import yk_evraki_ortak as yk
from apps.okul.models import AccountRole, AuditAction, AuditTrail
from shared import evrak

pytestmark = pytest.mark.django_db

GEREKCE = uyum.Gerekce(metin="Uydurma gerekçe.")


def _sekreterle(kod: str, konu: Any, **alanlar: Any) -> tuple[evrak.Belge, tuple[str, ...]]:
    with o.rol_olarak(AccountRole.SEKRETER):
        uretim = yke.uret(kod, konu, **alanlar)
    return evrak_servisi.yeniden_ciz(uretim.kayit), uretim.uyarilar


def _dusur(uyelik: OrganMembership, tur: str, gun: date) -> OrganMembership:
    return uyelik_gecisleri.uyeligi_dusur(
        uyelik, drop_kind=tur, end_date=gun, dropped_reason="Uydurma.", gerekce=GEREKCE
    )


def _cagir(uyelik: OrganMembership, gun: date, *, organ: str = "YK") -> OrganMembership:
    rol = AccountRole.SEKRETER if organ == "YK" else AccountRole.YONETICI
    with o.rol_olarak(rol):
        return uyelik_gecisleri.yedek_cagir(uyelik, organ=organ, promoted_on=gun, gerekce=GEREKCE)


# ---------------------------------------------------------------------------
# E15
# ---------------------------------------------------------------------------
def test_e15_planlanmis_toplantida_gundem_olarak_basilir() -> None:
    """Katılım ve sonuç boş; imza alanı görevdeki bütün asıllara açılır; uyarı yalnız eksik gündemde."""
    k = ge_ortak.tam_kurulum()
    toplanti = kurullar.toplanti_olustur(
        donem=k.donem,
        organ="YK",
        kind=MeetingKind.AYLIK,
        scheduled_at=o.saat(date(2026, 11, 3)),
        agenda="\n".join(yke.BASLANGIC_GUNDEMI),
    )
    b, uyarilar = _sekreterle(yke.E15, toplanti)
    bilgi, katilim, gundem, kararlar_ = yk.tablolar(b)
    satir = {s[0]: s[1] for s in bilgi.satirlar}
    assert satir[yke.SATIR_KATILAN] == BOS
    assert satir[yke.SATIR_ZAMAN_YER] == f"03.11.2026 15:00 · {BOS}"
    assert [s[2:] for s in katilim.satirlar] == [("", "", "", "")] * 5
    assert [s[1] for s in gundem.satirlar] == list(yke.BASLANGIC_GUNDEMI)
    assert kararlar_.satirlar == ((BOS, "", "", ""),)
    assert len(yk.imzalar(b)) == 5 and uyarilar == ()

    BoardMeeting.objects.filter(pk=toplanti.pk).update(agenda="")
    b, uyarilar = _sekreterle(yke.E15, toplanti)
    assert yk.tablolar(b)[2].satirlar == (("1", BOS, "", ""),)
    assert uyarilar == (yke.UYARI_GUNDEM_YOK,)


def test_gundem_maddesinin_anlamli_sayisi_korunur() -> None:
    """Yalnız 1'den başlayan ve maddenin sırasına eşit sayı sıra no'dur."""
    assert yke.gundem_maddeleri("Açılış\n2. dönem bütçesi\n12. sınıf töreni") == [
        "Açılış",
        "2. dönem bütçesi",
        "12. sınıf töreni",
    ]
    assert yke.gundem_maddeleri(" 1. Açılış\n\n2) Bütçe\n12. sınıf töreni\nDilekler") == [
        "Açılış",
        "Bütçe",
        "12. sınıf töreni",
        "Dilekler",
    ]


def test_e15_e16_eksik_ve_okunamayan_veri(monkeypatch: pytest.MonkeyPatch) -> None:
    """Okunamayan gündem, girilmemiş katılım satırı, kararsız toplantı ve kural değeri olmayan gün:
    "………" ve basım uyarısı."""
    k = ge_ortak.tam_kurulum()
    toplanti = yk.aylik_toplanti(k, k.yk_asillar, date(2026, 11, 3), {})
    b, uyarilar = _sekreterle(yke.E15, toplanti)
    assert uyarilar == (yke.UYARI_KARAR_YOK,)
    toplanti.attendances.filter(membership=k.yk_asillar[4]).delete()
    with connection.cursor() as cursor:
        cursor.execute(
            "UPDATE oab_boardmeeting SET agenda = %s WHERE id = %s", ["UYDURMA HAM", toplanti.pk]
        )

    def degersiz(*_a: object, **_k: object) -> object:
        raise YururlukteDegerYok("uydurma")

    monkeypatch.setattr(yke, "kural", degersiz)
    b, uyarilar = _sekreterle(yke.E15, BoardMeeting.objects.get(pk=toplanti.pk))
    bilgi, _katilim, gundem, _kararlar = yk.tablolar(b)
    satir = {s[0]: s[1] for s in bilgi.satirlar}
    assert satir[yke.SATIR_YETER_SAYI] == satir[yke.SATIR_KARAR_YETER_SAYISI] == BOS
    assert gundem.satirlar == (("1", BOS, "", ""),)
    assert set(uyarilar) == {
        yke.UYARI_KURAL_YOK,
        yke.UYARI_METIN_OKUNAMADI,
        yke.UYARI_KATILIM_EKSIK,
        yke.UYARI_KARAR_YOK,
    }
    monkeypatch.undo()
    b, uyarilar = _sekreterle(yke.E16, k.donem)
    satir_ = next(s for s in yk.tablolar(b)[1].satirlar if s[0] == yk.ad(k.yk_asillar[4]))
    assert satir_[-1] == BOS and yke.UYARI_KATILIM_EKSIK in uyarilar


def test_e15_uyeler_gorev_sirasindadir() -> None:
    """Sıra ada göre değil göreve göredir (katılım çizelgesi ve imza alanı)."""
    k = ge_ortak.tam_kurulum()
    kisiler.update_person(k.yk_asillar[0].person, last_name="Züydurma", ayni_kisi_degil=True)
    toplanti = yk.aylik_toplanti(k, k.yk_asillar, date(2026, 11, 3), {})
    b, _ = _sekreterle(yke.E15, toplanti)
    beklenen = ["Başkan", "Başkan yardımcısı", "Muhasip", "Sekreter", "Üye"]
    assert [s[0] for s in yk.tablolar(b)[1].satirlar] == beklenen
    assert [gorev for _ad, gorev in yk.imzalar(b)] == beklenen


def _ikinci_gorev_bolumu(k: ge_ortak.Kurulum, gun: date) -> None:
    """Muhasip sekreter, sekreter muhasip olur; başkan ve yardımcısı değişmez."""
    a = k.yk_asillar
    o.yk_gorev_bolumu(
        k.donem,
        {
            MembershipRole.BASKAN: a[0],
            MembershipRole.BASKAN_YARDIMCISI: a[1],
            MembershipRole.MUHASIP: a[3],
            MembershipRole.SEKRETER: a[2],
        },
        gun=gun,
        gerekce="Uydurma gerekçe.",
    )


def _e15_gorevleri(
    toplanti: BoardMeeting,
) -> tuple[dict[str, str], dict[str, str], tuple[str, ...]]:
    """Katılım tablosunun ve imza alanının (kişi → görev) eşlemi ile basım uyarıları."""
    b, uyarilar = _sekreterle(yke.E15, toplanti)
    tablo = {s[1]: s[0] for s in yk.tablolar(b)[1].satirlar}
    return tablo, dict(yk.imzalar(b)), uyarilar


def test_e15_gorevi_toplantidaki_gorevdir() -> None:
    """Sonraki görev bölümü önceki toplantının belgesini değiştirmez; görev bölümü toplantısının kendi
    belgesinde o toplantıda verilen görev basılır. Katılım düzeltmesi saklanan görevi ezmez."""
    k = ge_ortak.tam_kurulum()
    a = k.yk_asillar
    toplanti = yk.aylik_toplanti(k, a, date(2026, 11, 3), {})
    yk.karar(toplanti, DecisionKind.OLAGAN, "Uydurma karar.")
    _ikinci_gorev_bolumu(k, date(2026, 11, 10))
    kurullar.katilim_yaz(toplanti, a[2], present=False, excused=True)
    kurullar.katilim_yaz(toplanti, a[2], present=True)

    tablo, imza, uyarilar = _e15_gorevleri(toplanti)
    assert (tablo[yk.ad(a[2])], tablo[yk.ad(a[3])]) == ("Muhasip", "Sekreter")
    assert (imza[yk.ad(a[2])], imza[yk.ad(a[3])]) == ("Muhasip", "Sekreter")
    assert uyarilar == ()

    bolum = BoardMeeting.objects.get(
        term=k.donem, organ="YK", kind=MeetingKind.GOREV_BOLUMU, held_at=o.saat(date(2026, 11, 10))
    )
    tablo, _imza, uyarilar = _e15_gorevleri(bolum)
    assert (tablo[yk.ad(a[2])], tablo[yk.ad(a[3])]) == ("Sekreter", "Muhasip")
    assert yke.UYARI_GOREV_BILINMIYOR not in uyarilar


def test_e15_gorevi_saklanmamis_eski_toplanti() -> None:
    """Alan eklenmeden önceki kayıt: sonra görev bölümü yapılmadıysa üyelikteki görev basılır, yapıldıysa
    "………" basılır ve uyarılır."""
    k = ge_ortak.tam_kurulum()
    a = k.yk_asillar
    toplanti = yk.aylik_toplanti(k, a, date(2026, 11, 3), {})
    yk.karar(toplanti, DecisionKind.OLAGAN, "Uydurma karar.")
    toplanti.attendances.update(role="")
    tablo, _imza, uyarilar = _e15_gorevleri(toplanti)
    assert tablo[yk.ad(a[0])] == "Başkan" and uyarilar == ()

    _ikinci_gorev_bolumu(k, date(2026, 11, 10))
    tablo, imza, uyarilar = _e15_gorevleri(toplanti)
    assert set(tablo.values()) == set(imza.values()) == {BOS}
    assert uyarilar == (yke.UYARI_GOREV_BILINMIYOR,)


def test_gec_girilen_toplanti_ve_gec_girilen_gorev_bolumu() -> None:
    """Görev bölümünden sonra girilen eski toplantının görevi bilinmez; geç girilen görev bölümü
    kendisinden sonra yapılmış toplantının görevlerini yeniler, öncekine dokunmaz."""
    k = ge_ortak.tam_kurulum()
    a = k.yk_asillar
    once = yk.aylik_toplanti(k, a, date(2026, 11, 3), {})
    sonra = yk.aylik_toplanti(k, a, date(2026, 11, 20), {})
    _ikinci_gorev_bolumu(k, date(2026, 11, 10))
    gec = yk.aylik_toplanti(k, a, date(2026, 11, 5), {})

    def gorev(toplanti: BoardMeeting) -> str:
        return str(toplanti.attendances.get(membership=a[2]).role)

    assert (gorev(once), gorev(sonra), gorev(gec)) == ("MUHASIP", "SEKRETER", "")


def _gorevler(toplanti: BoardMeeting) -> list[str]:
    return [str(s.role) for s in toplanti.attendances.order_by("membership_id")]


def _baskani_degistir(k: ge_ortak.Kurulum, uye: OrganMembership, gun: date) -> BoardMeeting:
    """Yalnız başkanın değiştiği görev bölümü; toplantıya o gün görevdeki bütün asıllar katılır."""
    with o.rol_olarak(AccountRole.SEKRETER):
        return gorev_bolumu.yk_gorev_bolumu(
            term=k.donem,
            held_at=o.saat(gun),
            gorevler={MembershipRole.BASKAN: uye},
            katilim=[kurullar.KatilimSatiri(uyelik=u, present=True) for u in k.yk_asillar],
            gerekce=GEREKCE,
        ).toplanti


def test_gec_girilen_kismi_gorev_bolumu_sonraki_gorevleri_tasimaz() -> None:
    """Sonraki görev bölümü kayıtlıyken geç girilen, yalnız başkanı değiştiren görev bölümü: aradaki
    toplantıda öteki üyeler o günkü görevinde kalır; kendi satırında bilinmeyen görev boştur."""
    k = ge_ortak.tam_kurulum()
    a = k.yk_asillar
    ara = yk.aylik_toplanti(k, a, date(2026, 11, 20), {})
    _ikinci_gorev_bolumu(k, date(2026, 12, 1))
    bolum = _baskani_degistir(k, a[4], date(2026, 11, 10))
    assert _gorevler(ara) == ["UYE", "BASKAN_YARDIMCISI", "MUHASIP", "SEKRETER", "BASKAN"]
    assert _gorevler(bolum) == ["", "", "", "", "BASKAN"]


def test_gec_girilen_gorev_bolumunde_onceki_baskan_dusmus() -> None:
    """Görevi devreden üye bu arada düşmüşse de toplantıda tek başkan vardır."""
    k = ge_ortak.tam_kurulum()
    a = k.yk_asillar
    ara = yk.aylik_toplanti(k, a, date(2026, 11, 20), {})
    _dusur(a[0], DropKind.ISTIFA, date(2026, 11, 25))
    bolum = _baskani_degistir(k, a[4], date(2026, 11, 10))
    beklenen = ["UYE", "BASKAN_YARDIMCISI", "MUHASIP", "SEKRETER", "BASKAN"]
    assert _gorevler(ara) == _gorevler(bolum) == beklenen


def test_e15_duzeltme_serh_ve_sakat_karar() -> None:
    k = yk.kurulum()
    ikinci = yk.aylik_toplanti(
        k.temel, [*k.temel.yk_asillar[:4], k.yedek], date(2026, 12, 8), {0: True}
    )
    taslak = kurullar.karar_taslagi_olustur(
        ikinci, kind=DecisionKind.OLAGAN, text="Uydurma düzeltme.", amends=k.islenen
    )
    kararlar.karar_sonucu_yaz(
        taslak, status="KABUL_EDILDI", votes_for=3, votes_against=1, dissent="Uydurma şerh."
    )
    kurullar.karar_taslagi_olustur(ikinci, kind=DecisionKind.OLAGAN)
    with o.rol_olarak(AccountRole.SEKRETER):
        kararlar.sakat_karar_gir(
            ikinci,
            decision_no=9,
            page_no=5,
            votes_for=2,
            votes_against=2,
            aciklama="Uydurma sakatlık açıklaması.",
            gerekce=GEREKCE,
        )
    b, uyarilar = _sekreterle(yke.E15, ikinci)
    duzeltme, bos = yk.tablolar(b)[3].satirlar
    assert yke.KARAR_DUZELTIR.format(no=8) in duzeltme[1]
    assert duzeltme[1].endswith("Muhalefet şerhi: Uydurma şerh.")
    assert bos[1] == f"Olağan: {BOS}" and bos[2] == f"Kabul: {BOS}, ret: {BOS}."
    assert "sakatlık" not in " ".join(evrak.metin_akisi(b))
    assert set(uyarilar) == {yke.UYARI_SAKAT_KARAR, yke.UYARI_KARAR_METNI_YOK}


def test_e15_kadrosu_o_gun_degisen_toplanti() -> None:
    """Toplantı günü düşen üye ile yerine çağrılan yedek: satırı girilmiş olan basılır, öteki basılmaz;
    eksik satır uyarısı da çıkmaz."""
    k = ge_ortak.tam_kurulum()
    gun = date(2026, 11, 3)
    dusen = _dusur(k.yk_asillar[4], DropKind.ISTIFA, gun)
    yedek = _cagir(k.yk_yedekler[0], gun)
    toplanti = yk.aylik_toplanti(k, [*k.yk_asillar[:4], yedek], gun, {})
    yk.karar(toplanti, DecisionKind.OLAGAN, "Uydurma karar.")
    b, uyarilar = _sekreterle(yke.E15, toplanti)
    adlar = [s[1] for s in yk.tablolar(b)[1].satirlar]
    assert yk.ad(yedek) in adlar and yk.ad(dusen) not in adlar and len(adlar) == 5
    assert uyarilar == ()


@pytest.mark.parametrize("durum", ["iptal", "dk"])
def test_e15_retleri(durum: str) -> None:
    k = ge_ortak.tam_kurulum()
    if durum == "iptal":
        toplanti = kurullar.toplanti_olustur(donem=k.donem, organ="YK", kind=MeetingKind.AYLIK)
        kurullar.toplanti_iptal_et(toplanti, cancel_reason="Uydurma.")
        ileti = yke.TOPLANTI_IPTAL
    else:
        toplanti = BoardMeeting.objects.filter(organ="DK").get()
        ileti = yke.KONU_GECERSIZ
    with pytest.raises(ValueError, match=ileti):
        _sekreterle(yke.E15, toplanti)
    yol = yk.yol(yke.E15, toplanti)
    with o.rol_olarak(AccountRole.SEKRETER):
        yanit = APIClient().post(yol, {}, format="json")
    assert yanit.status_code == (400 if durum == "iptal" else 404)


# ---------------------------------------------------------------------------
# E16
# ---------------------------------------------------------------------------
def test_e16_ust_uste_uc_ozursuz_isaretlenir_ve_genis_tablo_bolunur() -> None:
    """md. 13/6 sınırını bulan üye C bölümünde; yedi toplantıda katılım tablosu ikiye bölünür (U16)."""
    k = ge_ortak.tam_kurulum()
    gunler = [date(2026, 10, 20 + i) for i in range(6)]
    for i, gun in enumerate(gunler):
        yk.aylik_toplanti(k, k.yk_asillar, gun, {4: False} if i in (1, 2, 3) else {})
    b, _ = _sekreterle(yke.E16, k.donem)
    toplantilar, birinci, ikinci, degisiklik = yk.tablolar(b)
    assert len(toplantilar.satirlar) == 7  # görev bölümü toplantısıyla
    assert (len(birinci.basliklar), len(ikinci.basliklar)) == (yke.TOPLANTI_SUTUNU + 1, 2)
    assert degisiklik.satirlar == (
        (
            yk.ad(k.yk_asillar[4]),
            yke.NEDEN_DEVAMSIZ.format(sinir=3, gun="23.10.2026"),
            *(yke.YOK,) * 4,
        ),
    )


def test_e16_gorevde_olmayanin_satiri_kalir_sayilmaz() -> None:
    """Katılım satırı girilmiş ama o gün görevde olmayan üye (sonradan geri tarihli düşme)."""
    k = ge_ortak.tam_kurulum()
    toplanti = yk.aylik_toplanti(k, k.yk_asillar, date(2026, 11, 3), {})
    OrganMembership.objects.filter(pk=k.yk_asillar[4].pk).update(
        status="DUSTU", end_date=date(2026, 11, 1), drop_kind=DropKind.DIGER
    )
    b, _ = _sekreterle(yke.E16, k.donem)
    toplantilar, katilim, degisiklik = yk.tablolar(b)
    assert [s[3] for s in toplantilar.satirlar] == ["4", "4"]
    satir = next(s for s in katilim.satirlar if s[0] == yk.ad(k.yk_asillar[4]))
    assert satir[1:] == ("Özürlü", "Katıldı (görevde değil)")
    assert degisiklik.satirlar[0][1:3] == ("Üyeliğin sona ermesi", "01.11.2026")
    b, _ = _sekreterle(yke.E15, toplanti)
    adlar = [s[1] for s in yk.tablolar(b)[1].satirlar]
    assert yke.GOREVDE_DEGIL.format(ad=yk.ad(k.yk_asillar[4])) in adlar
    assert yk.ad(k.yk_asillar[4]) not in {ad for ad, _g in yk.imzalar(b)}


def test_e16_yeniden_secilen_kisi_tek_satirdir() -> None:
    """Olağanüstü seçimle düşüp aynı seçimde yeniden seçilen kişinin iki üyeliği tek satırda birleşir."""
    k = ge_ortak.tam_kurulum()
    secim = date(2026, 11, 20)
    yk.aylik_toplanti(k, k.yk_asillar, date(2026, 11, 3), {})
    OrganMembership.objects.filter(pk__in=[u.pk for u in (*k.yk_asillar, *k.yk_yedekler)]).update(
        status="DUSTU", end_date=secim, drop_kind=DropKind.OLAGANUSTU_GK_SECIMI
    )
    yeni = [o.secilmis(k.donem, start_date=secim) for _ in range(5)]
    # Yeniden seçilme genel kurul akışındandır; burada kişi ORM'le bağlanır.
    OrganMembership.objects.filter(pk=yeni[0].pk).update(
        person=k.yk_asillar[0].person, assembly=o.olaganustu_genel_kurul(k.donem)
    )
    yeni[0] = OrganMembership.objects.get(pk=yeni[0].pk)
    yk.aylik_toplanti(k, yeni, date(2026, 12, 1), {})
    b, uyarilar = _sekreterle(yke.E16, k.donem)
    satirlar = yk.tablolar(b)[1].satirlar
    (satir,) = [s for s in satirlar if s[0] == yk.ad(yeni[0])]
    assert satir[-2:] == (yke.KATILDI, yke.KATILDI)
    assert len(satirlar) == 9
    assert yke.UYARI_KATILIM_EKSIK not in uyarilar


def test_e16_toplantisi_olmayan_donem_ve_md_13_8() -> None:
    donem = o.donem()
    b, uyarilar = _sekreterle(yke.E16, donem)
    assert yk.tablolar(b) == []
    metinler = [p.metin for p in b.bloklar if isinstance(p, evrak.Paragraf)]
    assert metinler == [yke.TOPLANTI_KAYDI_YOK, yke.TOPLANTI_KAYDI_YOK, yke.DEGISIKLIK_YOK]
    assert yke.TOPLANTI_KAYDI_YOK in uyarilar
    assert UYARI_GOREV_BOS.format(gorev="Sekreter") in uyarilar

    uyeler = o.yk_kurulu(donem, asil=5)
    for uye in uyeler[:3]:
        _dusur(uye, DropKind.ISTIFA, date(2026, 11, 2))
    b, _ = _sekreterle(yke.E16, donem)
    son = [p.metin for p in b.bloklar if isinstance(p, evrak.Paragraf)][-1]
    assert son == yke.YETER_SAYI_ALTI.format(tetik="02.11.2026", son="02.12.2026")


def test_e16_yeni_gorev_bolumu_gunu() -> None:
    """Çağrıdan sonra yapılan ilk görev bölümü toplantısının günü; çağrıdan önceki sayılmaz."""
    k = ge_ortak.tam_kurulum()
    _dusur(k.yk_asillar[4], DropKind.ISTIFA, date(2026, 11, 2))
    yedek = _cagir(k.yk_yedekler[0], date(2026, 11, 4))
    a = k.yk_asillar
    o.yk_gorev_bolumu(
        k.donem,
        {
            MembershipRole.BASKAN: a[0],
            MembershipRole.BASKAN_YARDIMCISI: a[1],
            MembershipRole.MUHASIP: a[2],
            MembershipRole.SEKRETER: a[3],
        },
        gun=date(2026, 11, 9),
        gerekce="Uydurma gerekçe.",
    )
    b, _ = _sekreterle(yke.E16, k.donem)
    assert yk.tablolar(b)[-1].satirlar[0][3:] == (
        f"{yk.ad(yedek)} (1)",
        "04.11.2026",
        "09.11.2026",
    )


# ---------------------------------------------------------------------------
# E23
# ---------------------------------------------------------------------------
def test_e23_yil_basina_ayri_gecerli_kayit() -> None:
    """Dönem anahtarı (U22): iki yılın dökümü birbirinin yerini almaz; aynı yıl yeni sürümdür."""
    k = yk.kurulum()
    gelen_giden_evrak.evrak_kaydet(
        direction="GELEN",
        tarih=date(2025, 12, 1),
        counterparty="Uydurma",
        subject="Uydurma",
        gerekce=GEREKCE,
    )
    with o.rol_olarak(AccountRole.SEKRETER):
        for yil in (2026, 2025, 2026):
            yanit = APIClient().post(yk.yol(yke.E23, k.defter), {"yil": yil}, format="json")
            assert yanit.status_code == 201, yanit.content
            assert yanit.json()["evrak"]["donem_anahtari"] == str(yil)
    liste = APIClient().get(yk.yol(yke.E23, k.defter)).json()
    assert [(s["donem_anahtari"], s["durum"]) for s in liste] == [
        ("2026", "GECERLI"),
        ("2025", "GECERLI"),
    ]
    assert GeneratedDocument.objects.filter(status=DocumentStatus.YERINI_ALDI).count() == 1
    yanit = APIClient().get(f"/api/v1/oab/documents/{liste[0]['id']}/xlsx/")
    assert yanit.status_code == 200 and "-2026_" in yanit["Content-Disposition"]


@pytest.mark.parametrize("govde", [{}, {"yil": 26}, {"yil": "x"}, {"yil": 2024}])
def test_e23_yil_retleri(govde: dict[str, Any]) -> None:
    """Geçersiz yıl ve kaydı olmayan yıl 400'dür; kayıt açılmaz."""
    k = yk.kurulum()
    with o.rol_olarak(AccountRole.SEKRETER):
        yanit = APIClient().post(yk.yol(yke.E23, k.defter), govde, format="json")
    assert yanit.status_code == 400
    assert not GeneratedDocument.objects.filter(doc_type="E23").exists()


def test_e23_kaydedilmemis_giden_yaziyi_hatirlatir() -> None:
    """Programın hazırladığı ve giden kaydı yapılmamış yazı basım uyarısıdır; kaydedilince çıkmaz."""
    k = yk.kurulum()
    yil = timezone.localdate().year
    yazi, _ = yk.uret(yke.E65, k)
    beklenen = yke.UYARI_KAYITSIZ_GIDEN.format(adlar=yke.BELGE_ADLARI[yke.E65])
    gelen_giden_evrak.evrak_kaydet(
        direction="GELEN", tarih=timezone.localdate(), counterparty="U", subject="U"
    )
    gelen_giden_evrak.evrak_kaydet(
        direction="GELEN",
        tarih=date(2025, 12, 1),
        counterparty="U",
        subject="U",
        gerekce=GEREKCE,
    )
    _, uyarilar = _sekreterle(yke.E23, k.defter, yil=2025)
    assert beklenen not in uyarilar  # başka yılın yazısı
    _, uyarilar = _sekreterle(yke.E23, k.defter, yil=yil)
    assert beklenen in uyarilar
    _giden_kaydet(yazi)
    b, uyarilar = _sekreterle(yke.E23, k.defter, yil=yil)
    assert beklenen not in uyarilar
    assert yk.tablolar(b)[1].satirlar[-1][3:5] == (yk.ad(k.yedek), yke.E65_KONU)


def test_donem_anahtarinin_bicimi_ve_tekilligi() -> None:
    k = yk.kurulum()
    kayit, _ = yk.uret(yke.E23, k)
    belge = evrak_servisi.yeniden_ciz(kayit)
    with pytest.raises(EvrakKaydiGecersiz):
        evrak_servisi.kaydet(
            belge, konu=k.defter, bicimler=("PDF",), donem=None, donem_anahtari="2026-13"
        )
    with pytest.raises(IntegrityError), transaction.atomic():
        GeneratedDocument.objects.bulk_create(
            [
                GeneratedDocument(
                    doc_type="E23",
                    subject_type=kayit.subject_type,
                    subject_id=kayit.subject_id,
                    period_key="2026",
                    version=9,
                    formats=["PDF"],
                    content_sha256=kayit.content_sha256,
                    content_json=kayit.content_json,
                    generated_by=kayit.generated_by,
                    generated_at=kayit.generated_at,
                )
            ]
        )


# ---------------------------------------------------------------------------
# E65
# ---------------------------------------------------------------------------
def _giden_kaydet(kayit: GeneratedDocument, **alanlar: Any) -> dict[str, Any]:
    """Önerinin olduğu gibi onayı."""
    yol = f"/api/v1/oab/documents/{kayit.pk}/outgoing-record/"
    oneri = APIClient().get(yol).json()
    yanit = APIClient().post(
        yol,
        {
            "tarih": oneri["tarih"],
            "counterparty": oneri["counterparty"],
            "subject": oneri["subject"],
            **alanlar,
        },
        format="json",
    )
    assert yanit.status_code == 201, yanit.content
    return dict(oneri)


def test_e65_sayisi_giden_kayittan(monkeypatch: pytest.MonkeyPatch) -> None:
    """U39: öneri muhatabın adını ("Sayın"sız) ve konuyu taşır; kayıttan sonra yeniden üretilen yazı
    kaydın numarasını ve tarihini basar; yeni sürümün kaydı eski sürümünkidir, ikinci kayıt gerekçe ister."""
    k = yk.kurulum()
    o.bugunu_sabitle(monkeypatch, date(2026, 12, 23))
    ilk, _ = yk.uret(yke.E65, k)
    oneri = _giden_kaydet(ilk, tarih="2026-11-12")
    assert (oneri["counterparty"], oneri["subject"]) == (yk.ad(k.yedek), yke.E65_KONU)
    assert oneri["kayitli"] is None and oneri["onerilen_no"] == 9 and oneri["gecerli"]
    yeni, uyarilar = yk.uret(yke.E65, k)
    bas = evrak_servisi.yeniden_ciz(yeni).bloklar[0]
    assert isinstance(bas, evrak.KisiyeResmiYazi)
    assert (bas.sayi, bas.tarih) == ("2026/9", "12.11.2026")
    assert yke.UYARI_E65_SAYI not in uyarilar
    yol = f"/api/v1/oab/documents/{yeni.pk}/outgoing-record/"
    oneri = APIClient().get(yol).json()
    assert oneri["kayitli"]["kayit_no"] == 9
    govde = {"tarih": "2026-11-12", "counterparty": "U", "subject": "U"}
    yanit = APIClient().post(yol, govde, format="json")
    assert yanit.status_code == 400, yanit.content
    assert "2026/9" in yanit.content.decode() and yanit.json()["code"] == "gerekce_gerekli"
    assert DocumentRecord.objects.filter(generated_document__isnull=False).count() == 1
    yanit = APIClient().post(yol, {**govde, "gerekce": "Uydurma gerekçe."}, format="json")
    assert yanit.status_code == 201, yanit.content
    son, _ = yk.uret(yke.E65, k)
    bas = evrak_servisi.yeniden_ciz(son).bloklar[0]
    assert isinstance(bas, evrak.KisiyeResmiYazi) and bas.sayi == "2026/10"


def test_e65_sirasinda_cagri_istifa_ve_deftere_islenmis_karar() -> None:
    """İstifada md. 13/6 anılmaz (md. 12/3); oy sırasındaki çağrıda gerekçe satırı yok; deftere işlenmiş
    kararın sıra numarası basılır."""
    k = yk.kurulum()
    _dusur(k.temel.yk_asillar[2], DropKind.ISTIFA, date(2026, 11, 20))
    ikinci = yk.aylik_toplanti(
        k.temel, [*k.temel.yk_asillar[:2], k.temel.yk_asillar[3], k.yedek], date(2026, 12, 8), {}
    )
    karar = yk.karar(ikinci, DecisionKind.YEDEK_CAGIRMA, "Uydurma çağrı.")
    with o.rol_olarak(AccountRole.SEKRETER):
        karar = kararlar.deftere_isle(karar, decision_no=9, page_no=5)
        yedek = uyelik_gecisleri.yedek_cagir(
            k.temel.yk_yedekler[0], organ="YK", promoted_on=date(2026, 12, 8), karar=karar
        )
    b, uyarilar = _sekreterle(yke.E65, yedek)
    cagri, sira, karar_metni, *_ = yk.paragraflar(b)
    assert cagri == yke.E65_YK_CAGRI_12_3.format(
        neden=yke.E65_NEDENLER[DropKind.ISTIFA], gun="08.12.2026"
    )
    assert sira == yke.E65_SIRA.format(sira=1)
    assert karar_metni == yke.E65_KARAR.format(gun="08.12.2026", no=9)
    assert uyarilar == (yke.UYARI_E65_SAYI,)


def test_e65_neden_eslemesi() -> None:
    """Düşme ve çağrı tarih sırasıyla eşlenir; farklı nedenli iki boş üyelikte uyarı, karşılığı olmayan
    çağrıda "………". "Diğer" düşmenin nedeni yazılmaz."""
    k = ge_ortak.tam_kurulum()
    _dusur(k.yk_asillar[4], DropKind.DIGER, date(2026, 11, 2))
    _dusur(k.yk_asillar[1], DropKind.DEVAMSIZLIK, date(2026, 11, 3))
    birinci = _cagir(k.yk_yedekler[0], date(2026, 11, 4))
    ikinci = _cagir(k.yk_yedekler[1], date(2026, 11, 5))
    fazla = _cagir(k.yk_yedekler[2], date(2026, 11, 6))
    b, uyarilar = _sekreterle(yke.E65, birinci)
    assert yk.paragraflar(b)[0] == yke.E65_YK_CAGRI_12_3.format(
        neden=yke.E65_NEDENLER[DropKind.DIGER], gun="04.11.2026"
    )
    assert yke.UYARI_NEDEN_BELIRSIZ in uyarilar and yke.UYARI_KARAR_BAGI_YOK in uyarilar
    b, uyarilar = _sekreterle(yke.E65, ikinci)
    assert yk.paragraflar(b)[0] == yke.E65_YK_CAGRI.format(
        neden=yke.E65_NEDENLER[DropKind.DEVAMSIZLIK], gun="05.11.2026"
    )
    assert yke.UYARI_NEDEN_BELIRSIZ not in uyarilar
    b, uyarilar = _sekreterle(yke.E65, fazla)
    assert f"kurulunda {BOS} boşalan" in yk.paragraflar(b)[0]
    assert yke.UYARI_NEDEN_YOK in uyarilar


@pytest.mark.parametrize(
    ("tur", "bitis", "madde", "uyari"),
    [
        (DropKind.BASKA_KURUMDA_GOREV, date(2027, 5, 1), True, False),
        (DropKind.BASKA_KURUMDA_GOREV, date(2026, 12, 15), False, False),
        (DropKind.BASKA_KURUMDA_GOREV, None, False, True),
        (DropKind.ISTIFA, None, False, False),
    ],
)
def test_e65_denetleme_kurulu_yedegi(
    tur: str, bitis: date | None, madde: bool, uyari: bool
) -> None:
    """DK yedeğinde karar ve görev bölümü satırı yoktur; md. 14/6 yalnız süresi kayıtta dört ayı aşan
    görevlendirmede anılır, süre girilmemişse uyarı. Veli koltuğunun düşmesi öğretmen yedeğiyle eşlenmez."""
    k = ge_ortak.tam_kurulum()
    _dusur(k.dk_asillar[0], DropKind.DIGER, date(2026, 11, 1))
    OrganMembership.objects.filter(pk=k.dk_asillar[1].pk).update(
        external_assignment_start=date(2026, 11, 2), external_assignment_end=bitis
    )
    _dusur(k.dk_asillar[1], tur, date(2026, 11, 2))
    yedek = _cagir(k.dk_yedekler[1], date(2026, 11, 3), organ="DK")
    assert (yedek.seat_type, yedek.seat_group) == (SeatType.YEDEK, SeatGroup.OGRETMEN)
    with o.rol_olarak(AccountRole.YONETICI):
        uretim = yke.uret(yke.E65, yedek)
    metinler = yk.paragraflar(evrak_servisi.yeniden_ciz(uretim.kayit))
    beklenen = (
        yke.E65_DK_CAGRI.format(ay=4, gun="03.11.2026")
        if madde
        else yke.E65_DK_CAGRI_ATIFSIZ.format(
            neden=yke.E65_NEDENLER[tur], koltuk="öğretmen", gun="03.11.2026"
        )
    )
    assert metinler == [beklenen, yke.E65_BITIS]
    assert uretim.uyarilar == (
        *((yke.UYARI_GOREVLENDIRME_SURESI,) if uyari else ()),
        yke.UYARI_E65_SAYI,
    )


@pytest.mark.parametrize("kendi", [False, True])
def test_e65_sirasi_denetlenememis_cagri(kendi: bool) -> None:
    """Bekleyen bir yedeğin (ya da çağrılanın) oy sırası girilmemişse yazı sıraya uyulduğunu söylemez."""
    k = ge_ortak.tam_kurulum()
    sirasiz = k.yk_yedekler[2 if kendi else 0]
    OrganMembership.objects.filter(pk=sirasiz.pk).update(seat_order=None)
    _dusur(k.yk_asillar[4], DropKind.ISTIFA, date(2026, 11, 2))
    yedek = _cagir(k.yk_yedekler[2], date(2026, 11, 4))
    b, uyarilar = _sekreterle(yke.E65, yedek)
    assert yk.paragraflar(b)[1] == yke.E65_SIRA_BELIRSIZ.format(sira=BOS if kendi else 3)
    assert yke.UYARI_SIRA_DOGRULANAMADI in uyarilar
    assert (yke.UYARI_OY_SIRASI_YOK in uyarilar) is kendi


def test_olaganustu_secimden_sonra_yedek_yeni_kurulun_bosalaniyla_eslenir() -> None:
    """Seçimden önce istifayla boşalıp doldurulamayan eski üyelik ve seçimle düşen eski kurul, yeni
    kurulun yedeğiyle eşlenmez (E65 nedeni ve E16'nın C bölümü)."""
    k = ge_ortak.tam_kurulum()
    secim = date(2026, 11, 20)
    eski = _dusur(k.yk_asillar[4], DropKind.ISTIFA, date(2026, 11, 2))
    OrganMembership.objects.filter(
        pk__in=[u.pk for u in (*k.yk_asillar[:4], *k.yk_yedekler)]
    ).update(status="DUSTU", end_date=secim, drop_kind=DropKind.OLAGANUSTU_GK_SECIMI)
    yeni = [o.secilmis(k.donem, start_date=secim) for _ in range(5)]
    yedek = o.secilmis(k.donem, seat_type=SeatType.YEDEK, seat_order=1, start_date=secim)
    _dusur(yeni[2], DropKind.DEVAMSIZLIK, date(2026, 12, 10))
    yedek = _cagir(yedek, date(2026, 12, 11))
    b, uyarilar = _sekreterle(yke.E65, yedek)
    assert yk.paragraflar(b)[0] == yke.E65_YK_CAGRI.format(
        neden=yke.E65_NEDENLER[DropKind.DEVAMSIZLIK], gun="11.12.2026"
    )
    assert yke.UYARI_NEDEN_BELIRSIZ not in uyarilar
    b, _ = _sekreterle(yke.E16, k.donem)
    cagrilan = {s[0]: s[3] for s in yk.tablolar(b)[-1].satirlar}
    assert cagrilan[yk.ad(yeni[2])] == f"{yk.ad(yedek)} (1)"
    assert cagrilan[yk.ad(eski)] == yke.YOK
    assert [ad for ad, c in cagrilan.items() if c != yke.YOK] == [yk.ad(yeni[2])]


def test_e65_yalniz_cagrilmis_yedek() -> None:
    k = ge_ortak.tam_kurulum()
    for uyelik in (k.yk_asillar[0], k.yk_yedekler[0]):
        with pytest.raises(ValueError, match=yke.CAGRI_YOK):
            _sekreterle(yke.E65, uyelik)


# ---------------------------------------------------------------------------
# Roller, iz, uçlar
# ---------------------------------------------------------------------------
@pytest.mark.parametrize("kod", yke.KODLAR)
def test_ureten_roller(kod: str) -> None:
    """Tasarım §9.6 "Üreten": yalnız sekreter; E23'te program yöneticisi de (servis kapısı)."""
    k = yk.kurulum()
    izinli = {AccountRole.SEKRETER} | ({AccountRole.YONETICI} if kod == yke.E23 else set())
    for rol in AccountRole:
        with o.rol_olarak(rol):
            govde = {"yil": yk.YIL} if kod == yke.E23 else {}
            yanit = APIClient().post(yk.yol(kod, yk.konu(kod, k)), govde, format="json")
        assert yanit.status_code == (201 if rol in izinli else 403), (kod, rol)
    if kod == yke.E65:
        dk = OrganMembership.objects.filter(organ="DK", seat_type="YEDEK").first()
        assert dk is not None
        OrganMembership.objects.filter(pk=dk.pk).update(promoted_on=date(2026, 11, 3))
        for rol in (AccountRole.SEKRETER, AccountRole.YONETICI):
            with o.rol_olarak(rol):
                yanit = APIClient().post(yk.yol(kod, dk), {}, format="json")
            assert yanit.status_code == (201 if rol == AccountRole.YONETICI else 403), rol


@pytest.mark.parametrize("kod", yke.KODLAR)
def test_liste_basim_ve_iz(kod: str) -> None:
    """Kayıt listelenir, her okur rol basar, her basım bir `BASIM` satırıdır; olmayan biçim 404."""
    k = yk.kurulum()
    kayit, _ = yk.uret(kod, k)
    yol = (
        f"/api/v1/oab/terms/{k.temel.donem.pk}/documents/"
        if kod == yke.E16
        else yk.yol(kod, yk.konu(kod, k))
    )
    with o.rol_olarak(AccountRole.DENETLEME_KURULU):
        satirlar = [s for s in APIClient().get(yol).json() if s["kod"] == kod]
        assert [(s["id"], s["ad"]) for s in satirlar] == [(kayit.pk, yke.BELGE_ADLARI[kod])]
        for bicim in kayit.formats:
            yanit = APIClient().get(f"/api/v1/oab/documents/{kayit.pk}/{str(bicim).lower()}/")
            assert yanit.status_code == 200, bicim
            b"".join(yanit.streaming_content)  # type: ignore[attr-defined]
        olmayan = "docx" if kod == yke.E23 else "html"
        yanit = APIClient().get(f"/api/v1/oab/documents/{kayit.pk}/{olmayan}/")
        assert yanit.status_code == 404
    satirlar_ = AuditTrail.objects.filter(action=AuditAction.BASIM)
    assert satirlar_.count() == len(kayit.formats)


def test_baslangic_gundemi_toplanti_ucunda() -> None:
    donem = o.donem()
    yanit = APIClient().get(f"/api/v1/oab/terms/{donem.pk}/yk-meetings/")
    assert yanit.json()["baslangic_gundemi"] == list(yke.BASLANGIC_GUNDEMI)
    assert not any("md." in m or "FR-" in m for m in yke.BASLANGIC_GUNDEMI)
