"""Yönetim kurulu kararı ve resmî defterler (F3a-3; `kararlar`, `defterler`, karar bağları).

Karar yeter sayısının (md. 13/3), tasdik kurallarının (md. 23/2) ve sakat kararın hiçbir akışa
bağlanamayacağının testleri `tests/kurallar` altındadır; burada servislerin akışı, sıra no'nun
tekilliği, kapanmış dönem, rol kapıları, defterin durumu ve uçlar sınanır. Adlar ve sayılar UYDURMADIR.
"""

from __future__ import annotations

from datetime import date, timedelta
from typing import Any

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from django.db.models import Model
from django.utils import timezone
from rest_framework.test import APIClient

from apps.oab.hatalar import DonemKapali, GecisKapali, GerekceGerekli, KuralSurumuGuncellenmeli
from apps.oab.kurallar import BilinmeyenKural
from apps.oab.models import (
    AssemblyStatus,
    BoardDecision,
    BoardMeeting,
    BookCertifier,
    BookKind,
    BookStatus,
    ComplianceItem,
    ComplianceKind,
    DecisionKind,
    DecisionStatus,
    DefterDurumuGecersiz,
    GeneralAssembly,
    KararDurumuGecersiz,
    MeetingKind,
    OabTerm,
    OfficialBook,
    OrganMembership,
    TermStatus,
)
from apps.oab.services import (
    defterler,
    gecis,
    gelen_giden_evrak,
    genel_kurul,
    kararlar,
    kurullar,
    temsilciler,
    uyelik_gecisleri,
    uyum,
)
from apps.oab.tests import genel_kurul_ortak as gko
from apps.oab.tests import uyelik_ortak as o
from apps.okul import denetim_izi
from apps.okul.models import AccountRole, Attachment, AuditLabel, AuditTrail
from shared.exceptions import RolYetkisiz

pytestmark = pytest.mark.django_db

GUN = date(2026, 11, 3)
GEREKCE = uyum.Gerekce(metin="Uydurma gerekçe.")
PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 32


def _toplanti(donem: OabTerm, uyeler: list[OrganMembership], *, katilan: int = 5) -> BoardMeeting:
    toplanti = kurullar.toplanti_olustur(
        donem=donem, organ="YK", kind=MeetingKind.AYLIK, scheduled_at=o.saat(GUN)
    )
    kurullar.katilim_toplu_yaz(
        toplanti,
        [kurullar.KatilimSatiri(uyelik=u, present=i < katilan) for i, u in enumerate(uyeler)],
    )
    yaz = kurullar.toplanti_yapildi if katilan >= 4 else kurullar.toplanti_yeter_sayi_yok
    return yaz(toplanti, held_at=o.saat(GUN))


def _kabul(
    toplanti: BoardMeeting, *, kind: str = DecisionKind.OLAGAN, kabul: int = 4, ret: int = 1
) -> BoardDecision:
    karar = kurullar.karar_taslagi_olustur(toplanti, kind=kind, text="Uydurma karar metni.")
    return kararlar.karar_sonucu_yaz(
        karar, status=DecisionStatus.KABUL_EDILDI, votes_for=kabul, votes_against=ret
    )


def _defter(son: int | None = 7, sayfa: int | None = 3) -> OfficialBook:
    return kurullar.karar_defteri_olustur(
        certified_by=BookCertifier.NOTER,
        certified_on=date(2024, 9, 2),
        last_no_before_program=son,
        last_page_before_program=sayfa,
    )


def _satirlar(konu: Model, kimlik: str) -> list[ComplianceItem]:
    return list(
        ComplianceItem.objects.filter(
            subject_type=f"oab.{type(konu).__name__}", subject_id=str(konu.pk), rule_id=kimlik
        )
    )


@pytest.fixture
def kurulum() -> tuple[OabTerm, list[OrganMembership], BoardMeeting]:
    donem = o.donem()
    uyeler = o.yk_kurulu(donem)
    return donem, uyeler, _toplanti(donem, uyeler)


# ============================================================ kabul, ret, düzeltme


def test_kabul_oylar_ve_gun_yazilir_iz_iki_satir(kurulum: Any) -> None:
    """Kabul oyları, şerhi (şifreli) ve toplantı gününü yazar; iz `GUNCELLE` + `DURUM`dur."""
    donem, _uyeler, toplanti = kurulum
    karar = kurullar.karar_taslagi_olustur(toplanti, kind=DecisionKind.HARCAMA)
    once = AuditTrail.objects.count()
    kararlar.karar_sonucu_yaz(
        karar,
        status=DecisionStatus.KABUL_EDILDI,
        votes_for=4,
        votes_against=1,
        dissent=" Uydurma şerh. ",
    )
    karar.refresh_from_db()
    assert (karar.status, karar.votes_for, karar.votes_against) == ("KABUL_EDILDI", 4, 1)
    assert (karar.dissent, karar.decision_date) == ("Uydurma şerh.", GUN)
    izler = list(AuditTrail.objects.order_by("pk")[once:])
    assert [i.action for i in izler] == ["GUNCELLE", "DURUM"]
    assert all(i.term_id == donem.pk and "dissent" not in i.values for i in izler)


def test_oylar_katilani_asamaz(kurulum: Any) -> None:
    karar = kurullar.karar_taslagi_olustur(kurulum[2], kind=DecisionKind.OLAGAN)
    with pytest.raises(ValueError, match=r"toplamı \(6\) .* sayısını \(5\) aşamaz"):
        kararlar.karar_sonucu_yaz(karar, status="KABUL_EDILDI", votes_for=4, votes_against=2)
    with pytest.raises(ValueError, match="Oy sayıları"):
        kararlar.karar_sonucu_yaz(karar, status="KABUL_EDILDI", votes_for=4, votes_against=-1)


def test_planlanan_toplantida_karar_alinmaz() -> None:
    donem = o.donem()
    toplanti = kurullar.toplanti_olustur(donem=donem, organ="YK", kind=MeetingKind.AYLIK)
    karar = kurullar.karar_taslagi_olustur(toplanti, kind=DecisionKind.OLAGAN)
    with pytest.raises(ValueError, match="yapılmış toplantıda"):
        kararlar.karar_sonucu_yaz(karar, status="KABUL_EDILDI", votes_for=4, votes_against=0)


def test_ret_oylarla_celisemez(kurulum: Any) -> None:
    """Yeter sayıyı bulan ve çoğunluğu alan karar ret yazılmaz; üç kabul iki ret kabuldür, iki kabul
    üç ret rettir."""
    karar = kurullar.karar_taslagi_olustur(kurulum[2], kind=DecisionKind.OLAGAN)
    with pytest.raises(ValueError, match="reddedildi olarak yazılmaz"):
        kararlar.karar_sonucu_yaz(karar, status="REDDEDILDI", votes_for=3, votes_against=2)
    sonuc = kararlar.karar_sonucu_yaz(karar, status="REDDEDILDI", votes_for=2, votes_against=3)
    assert sonuc.status == DecisionStatus.REDDEDILDI
    with pytest.raises(ValueError, match="Yalnız taslak"):
        kararlar.karar_sonucu_yaz(karar, status="KABUL_EDILDI", votes_for=4, votes_against=1)


def test_kabul_edilen_karar_deftere_islenene_dek_duzeltilir(kurulum: Any) -> None:
    karar = _kabul(kurulum[2])
    kararlar.karar_bilgisini_duzelt(karar, text="Uydurma düzeltme.", votes_for=5, votes_against=0)
    karar.refresh_from_db()
    assert (karar.text, karar.votes_for, karar.votes_against) == ("Uydurma düzeltme.", 5, 0)
    with pytest.raises(ValueError, match="aşamaz"):
        kararlar.karar_bilgisini_duzelt(karar, votes_against=1)
    _defter()
    with o.rol_olarak(AccountRole.SEKRETER):
        kararlar.deftere_isle(karar, decision_no=8, page_no=4)
    with pytest.raises(ValueError, match="defterde yazılı karar"):
        kararlar.karar_bilgisini_duzelt(karar, text="Uydurma.")
    karar.refresh_from_db()
    karar.text = "ORM ile değişiklik"
    with pytest.raises(KararDurumuGecersiz, match="değişmez"):
        karar.save()
    karar.refresh_from_db()
    karar.votes_for = 3
    with pytest.raises(KararDurumuGecersiz, match="değişmez"):
        karar.save(update_fields=["votes_for"])


def test_katilim_duzeltmesi_oylari_asagi_dusuremez(kurulum: Any) -> None:
    """Beş oyu yazılı kararın toplantısında katılan dörde indirilemez (hesap bütünlüğü)."""
    _donem, uyeler, toplanti = kurulum
    _kabul(toplanti)
    with pytest.raises(ValueError, match="oylarla"):
        kurullar.katilim_toplu_yaz(
            toplanti, [kurullar.KatilimSatiri(uyelik=uyeler[4], present=False)]
        )
    assert toplanti.attendances.filter(present=True).count() == 5


# ============================================================ deftere işleme


def test_deftere_isleme_oneri_ve_tekillik(kurulum: Any) -> None:
    """Öneri programdan önceki son sıra no'dan sürer; önceki numara ve kullanılmış numara serttir."""
    toplanti = kurulum[2]
    defter = _defter()
    assert (defterler.siradaki_karar_no(defter), defterler.son_karar_sayfasi(defter)) == (8, 3)
    ilk, ikinci = _kabul(toplanti), _kabul(toplanti)
    with o.rol_olarak(AccountRole.SEKRETER) as hesap:
        with pytest.raises(ValueError, match="programdan önce"):
            kararlar.deftere_isle(ilk, decision_no=7, page_no=4)
        islenen = kararlar.deftere_isle(ilk, decision_no=8, page_no=4)
        with pytest.raises(ValueError, match="8 sıra no'lu karar var"):
            kararlar.deftere_isle(ikinci, decision_no=8, page_no=4)
    assert (islenen.status, islenen.book_id) == (DecisionStatus.DEFTERE_ISLENDI, defter.pk)
    assert islenen.entered_by_id == hesap.id and islenen.entered_at is not None
    assert (defterler.siradaki_karar_no(defter), defterler.son_karar_sayfasi(defter)) == (9, 4)
    assert not ComplianceItem.objects.filter(rule_id=kararlar.SIRA_AKISI).exists()


def test_sira_atlayan_ve_geri_giden_karar_gerekce_ister(kurulum: Any) -> None:
    toplanti = kurulum[2]
    _defter()
    ilk, ikinci = _kabul(toplanti), _kabul(toplanti)
    with o.rol_olarak(AccountRole.SEKRETER):
        with pytest.raises(GerekceGerekli) as hata:
            kararlar.deftere_isle(ilk, decision_no=10, page_no=5)
        assert "8 bekleniyordu" in str(hata.value.detail) and "atlıyor" in str(hata.value.detail)
        assert BoardDecision.objects.get(pk=ilk.pk).status == DecisionStatus.KABUL_EDILDI
        kararlar.deftere_isle(ilk, decision_no=10, page_no=5, gerekce=GEREKCE)
        with pytest.raises(GerekceGerekli, match="geri gidiyor"):
            kararlar.deftere_isle(ikinci, decision_no=9, page_no=4)
        kararlar.deftere_isle(ikinci, decision_no=9, page_no=4, gerekce=GEREKCE)
    (satir,) = _satirlar(ikinci, kararlar.SIRA_AKISI)
    assert satir.kind == ComplianceKind.SAPMA and satir.justification_group is not None


def test_tasdik_ve_sira_uyarisi_birlikte_gorunur(kurulum: Any) -> None:
    """İki uyarı tek iletide birlikte görünür: kullanıcı gerekçeyi ikisini de görerek yazar."""
    kurullar.karar_defteri_olustur()
    karar = _kabul(kurulum[2])
    with o.rol_olarak(AccountRole.SEKRETER):
        with pytest.raises(GerekceGerekli) as hata:
            kararlar.deftere_isle(karar, decision_no=3, page_no=1)
    ileti = str(hata.value.detail)
    assert "md. 23/2" in ileti and "bekleniyordu" in ileti
    assert ileti.count("gerekçe yazılmalıdır") == 1


def test_deftere_isleme_yalniz_karar_defterine(kurulum: Any) -> None:
    """Varsayılan kullanımdaki defterdir; açıkça verilen dolmuş deftere de işlenir (o deftere fiilen
    yazılmış karar), iptal edilmişe işlenmez."""
    toplanti = kurulum[2]
    karar = _kabul(toplanti)
    taslak = kurullar.karar_taslagi_olustur(toplanti, kind=DecisionKind.OLAGAN)
    evrak = OfficialBook.objects.create(kind=BookKind.GELEN_GIDEN_EVRAK_DEFTERI)
    with o.rol_olarak(AccountRole.SEKRETER):
        with pytest.raises(ValueError, match="Kullanımda karar defteri yok"):
            kararlar.deftere_isle(karar, decision_no=1, page_no=1)
        with pytest.raises(ValueError, match="karar defterine işlenir"):
            kararlar.deftere_isle(karar, decision_no=1, page_no=1, defter=evrak)
        dolan = _defter()
        defterler.defter_durumu_yaz(dolan, BookStatus.DOLDU)
        iptal = _defter(son=None, sayfa=None)
        defterler.defter_durumu_yaz(iptal, BookStatus.IPTAL, cancel_reason="Uydurma")
        with pytest.raises(ValueError, match="iptal edilmiş"):
            kararlar.deftere_isle(karar, decision_no=8, page_no=4, defter=iptal)
        _defter(son=None, sayfa=None)
        assert kararlar.deftere_isle(karar, decision_no=8, page_no=4, defter=dolan).book == dolan
        with pytest.raises(ValueError, match="yalnız kabul edilmiş"):
            kararlar.deftere_isle(taslak, decision_no=1, page_no=1)


@pytest.mark.parametrize("rol", [r for r in AccountRole if r != AccountRole.SEKRETER])
def test_defter_isaretleri_yalniz_sekreterin(kurulum: Any, rol: AccountRole) -> None:
    """Karar defteri, işaret ve sakat karar yalnız sekreterindir (²; servis de reddeder)."""
    toplanti = kurulum[2]
    defter, karar = _defter(), _kabul(toplanti)
    with o.rol_olarak(rol):
        for islem in (
            lambda: kararlar.deftere_isle(karar, decision_no=8, page_no=4),
            lambda: kararlar.sakat_karar_gir(
                toplanti, decision_no=8, page_no=4, votes_for=2, votes_against=1, aciklama="Uydurma"
            ),
            lambda: kararlar.sayfa_fotografi_ekle(karar, PNG, dosya_adi="uydurma.png"),
            lambda: defterler.karar_defteri_ac(gerekce=GEREKCE),
            lambda: defterler.defter_durumu_yaz(defter, BookStatus.DOLDU),
        ):
            with pytest.raises(RolYetkisiz):
                islem()


def _donemi_kapat(donem: OabTerm, *, yeni: bool) -> None:
    """Dönem kapanışı F4'tür; burada ORM'le yazılır."""
    OabTerm.objects.filter(pk=donem.pk).update(
        status=TermStatus.KAPANDI, end_date=date(2027, 10, 1)
    )
    if yeni:
        OabTerm.objects.create(
            name="uydurma sonraki dönem",
            school_year=donem.school_year,
            start_date=date(2027, 10, 1),
            status=TermStatus.ACIK,
            rule_package=donem.rule_package,
        )


def test_kapanmis_donemin_karari_deftere_islenir(kurulum: Any) -> None:
    """O2 beyaz listesi: işaret `KAPALI_DONEM` etiketiyle yazılır; sıra uyarısı açık döneme yazılır.
    Kapanmış dönemin kararı başka biçimde değişmez, sakat karar girilmez."""
    donem, _uyeler, toplanti = kurulum
    _defter()
    karar = _kabul(toplanti)
    _donemi_kapat(donem, yeni=True)
    with o.rol_olarak(AccountRole.SEKRETER):
        kararlar.deftere_isle(karar, decision_no=9, page_no=4, gerekce=GEREKCE)
        with pytest.raises(DonemKapali):
            kararlar.sakat_karar_gir(
                toplanti,
                decision_no=10,
                page_no=4,
                votes_for=2,
                votes_against=1,
                aciklama="Uydurma",
            )
    iz = AuditTrail.objects.filter(model="oab.BoardDecision", object_id=str(karar.pk)).latest("pk")
    assert (iz.label, iz.term_id) == (AuditLabel.KAPALI_DONEM, donem.pk)
    (satir,) = _satirlar(karar, kararlar.SIRA_AKISI)
    assert satir.term_id == OabTerm.objects.get(status=TermStatus.ACIK).pk
    with pytest.raises(DonemKapali):
        kararlar.karar_bilgisini_duzelt(karar, text="Uydurma.")


def test_acik_donem_yokken_sira_uyarisi_doguran_isaret_konmaz(kurulum: Any) -> None:
    donem, _uyeler, toplanti = kurulum
    _defter()
    karar = _kabul(toplanti)
    _donemi_kapat(donem, yeni=False)
    with o.rol_olarak(AccountRole.SEKRETER):
        with pytest.raises(DonemKapali):
            kararlar.deftere_isle(karar, decision_no=9, page_no=4, gerekce=GEREKCE)
        assert kararlar.deftere_isle(karar, decision_no=8, page_no=4).decision_no == 8


# ============================================================ sakat karar, düzeltme, fotoğraf


def test_sakat_karar_yeter_sayisiz_toplantiya_ve_kararina() -> None:
    """Sakat karar yeter sayısız toplantının ya da yeter sayıyı bulmayan kararındır; açıklama sapmanın
    şifreli gerekçesidir, sıra no'yu kullanır. Geçerli karar sakat girilmez."""
    donem = o.donem()
    uyeler = o.yk_kurulu(donem)
    yetersiz, gecerli = _toplanti(donem, uyeler, katilan=3), _toplanti(donem, uyeler)
    planli = kurullar.toplanti_olustur(donem=donem, organ="YK", kind=MeetingKind.AYLIK)
    defter = _defter()

    def gir(
        toplanti: BoardMeeting, no: int, kabul: int, aciklama: str = "Uydurma açıklama."
    ) -> Any:
        return kararlar.sakat_karar_gir(
            toplanti,
            decision_no=no,
            page_no=4,
            votes_for=kabul,
            votes_against=0,
            aciklama=aciklama,
        )

    with o.rol_olarak(AccountRole.SEKRETER):
        with pytest.raises(ValueError, match="açıklaması yazılmalıdır"):
            gir(yetersiz, 8, 3, aciklama="  ")
        ilk = gir(yetersiz, 8, 3)
        ikinci = gir(gecerli, 9, 2)
        with pytest.raises(ValueError, match="sakat olarak girilmez"):
            gir(gecerli, 10, 3)
        with pytest.raises(ValueError, match="yalnız yapılmış ya da"):
            gir(planli, 10, 2)
    for karar, eksik in ((ilk, "toplantı yeter sayısı"), (ikinci, "karar yeter sayısı")):
        assert (karar.status, karar.text) == (DecisionStatus.DEFTERDE_SAKAT, "")
        (satir,) = _satirlar(karar, kararlar.SAKAT_AKISI)
        assert eksik in satir.message and "Uydurma" not in satir.message
        assert satir.justification_group is not None
        assert satir.justification_group.text == "Uydurma açıklama."
    assert defterler.siradaki_karar_no(defter) == 10


def test_duzeltme_karari_yalniz_defterdeki_karari_duzeltir(kurulum: Any) -> None:
    toplanti = kurulum[2]
    _defter()
    karar = _kabul(toplanti)
    with pytest.raises(ValueError, match="yalnız defterde yazılı"):
        kurullar.karar_taslagi_olustur(toplanti, kind=DecisionKind.OLAGAN, amends=karar)
    with o.rol_olarak(AccountRole.SEKRETER):
        kararlar.deftere_isle(karar, decision_no=8, page_no=4)
    duzeltme = kurullar.karar_taslagi_olustur(toplanti, kind=DecisionKind.OLAGAN, amends=karar)
    assert (duzeltme.amends_id, duzeltme.status) == (karar.pk, DecisionStatus.TASLAK)
    with pytest.raises(ValueError, match="görev bölümü kaydıyla"):
        kurullar.karar_taslagi_olustur(toplanti, kind=DecisionKind.GOREV_BOLUMU, amends=karar)


def test_sayfa_fotografi_kararin_ekidir(kurulum: Any) -> None:
    donem, _uyeler, toplanti = kurulum
    _defter()
    karar = _kabul(toplanti)
    with o.rol_olarak(AccountRole.SEKRETER):
        with pytest.raises(ValueError, match="defterde yazılı karara"):
            kararlar.sayfa_fotografi_ekle(karar, PNG, dosya_adi="uydurma.png")
        kararlar.deftere_isle(karar, decision_no=8, page_no=4)
        ilk = kararlar.sayfa_fotografi_ekle(karar, PNG, dosya_adi="uydurma.png")
        _donemi_kapat(donem, yeni=False)
        ikinci = kararlar.sayfa_fotografi_ekle(karar, PNG + b"1", dosya_adi="uydurma.png")
        yanit = APIClient().get(f"/api/v1/oab/attachments/{ikinci.pk}/")
    karar.refresh_from_db()
    assert karar.page_photo_id == ikinci.pk and Attachment.objects.filter(pk=ilk.pk).exists()
    assert yanit.status_code == 200
    assert "Karar-Defteri-Sayfas" in yanit["Content-Disposition"]
    assert "uydurma" not in yanit["Content-Disposition"]


# ============================================================ defterler


def test_defterin_durum_makinesi() -> None:
    with pytest.raises(DefterDurumuGecersiz):
        OfficialBook.objects.create(kind=BookKind.KARAR_DEFTERI, status=BookStatus.DOLDU)
    defter = _defter()
    defter.status = BookStatus.ARSIVDE
    with pytest.raises(DefterDurumuGecersiz):
        defter.save()
    with o.rol_olarak(AccountRole.SEKRETER):
        with pytest.raises(ValueError, match="bugünden sonra"):
            defterler.defter_durumu_yaz(defter, BookStatus.DOLDU, closed_on=date(2099, 1, 1))
        dolan = defterler.defter_durumu_yaz(defter, BookStatus.DOLDU)
        assert dolan.closed_on == timezone.localdate()
        assert defterler.karar_defteri() is None
        with pytest.raises(DefterDurumuGecersiz):
            defterler.defter_durumu_yaz(defter, BookStatus.IPTAL, cancel_reason="Uydurma")
        arsiv = defterler.defter_durumu_yaz(defter, BookStatus.ARSIVDE)
    assert arsiv.status == BookStatus.ARSIVDE


def test_kayit_tasiyan_defter_iptal_edilmez(kurulum: Any) -> None:
    """Kayıt taşıyan defter geçiş kurulumundan da iptal edilmez (hesap bütünlüğü)."""
    _donem, _uyeler, toplanti = kurulum
    defter = _defter()
    karar = _kabul(toplanti)
    with o.rol_olarak(AccountRole.SEKRETER):
        with pytest.raises(ValueError, match="İptal gerekçesi"):
            defterler.defter_durumu_yaz(defter, BookStatus.IPTAL)
        kararlar.deftere_isle(karar, decision_no=8, page_no=4)
        with pytest.raises(ValueError, match="girilmiş kayıt var"):
            defterler.defter_durumu_yaz(defter, BookStatus.IPTAL, cancel_reason="Uydurma")
    with pytest.raises(ValueError, match="girilmiş kayıt var"):
        gecis.karar_defterini_iptal_et(defter, cancel_reason="Uydurma")


def test_gecis_defteri_tamamlandiktan_sonra_iptal_edilmez() -> None:
    donem = o.donem()
    with denetim_izi.etiketle(AuditLabel.GECIS):  # `gecis.karar_defteri_kaydet` bu etiketle yazar
        defter = _defter()
    OabTerm.objects.filter(pk=donem.pk).update(transition_completed_on=timezone.localdate())
    with o.rol_olarak(AccountRole.SEKRETER):
        with pytest.raises(GecisKapali):
            defterler.defter_durumu_yaz(defter, BookStatus.IPTAL, cancel_reason="Uydurma")
        # Aynı gün sonradan kaydedilen yanlış defter geçiş kaydı değildir.
        sonraki = _defter()
        defterler.defter_durumu_yaz(sonraki, BookStatus.IPTAL, cancel_reason="Uydurma")


def test_defterin_ayni_durumu_ikinci_kez_yazilmaz() -> None:
    """Çift istek kapanış gününü ve şifreli iptal gerekçesini ezmez."""
    dolan, iptal = _defter(), _defter()
    with o.rol_olarak(AccountRole.SEKRETER):
        defterler.defter_durumu_yaz(dolan, BookStatus.DOLDU, closed_on=date(2026, 9, 1))
        defterler.defter_durumu_yaz(iptal, BookStatus.IPTAL, cancel_reason="Uydurma ilk")
        with pytest.raises(DefterDurumuGecersiz):
            defterler.defter_durumu_yaz(dolan, BookStatus.DOLDU)
        with pytest.raises(DefterDurumuGecersiz):
            defterler.defter_durumu_yaz(iptal, BookStatus.IPTAL, cancel_reason="Uydurma ikinci")
    dolan.refresh_from_db()
    iptal.refresh_from_db()
    assert (dolan.closed_on, iptal.cancel_reason) == (date(2026, 9, 1), "Uydurma ilk")


def test_ikinci_karar_defteri_gerekce_ister_eskisi_dolunca_kapanir() -> None:
    o.donem()
    eski = _defter()
    tasdik: dict[str, Any] = {"certified_by": "NOTER", "certified_on": date(2026, 9, 1)}
    with o.rol_olarak(AccountRole.SEKRETER):
        with pytest.raises(GerekceGerekli, match="zaten var"):
            defterler.karar_defteri_ac(**tasdik)
        yeni = defterler.karar_defteri_ac(**tasdik, gerekce=GEREKCE)
        (satir,) = _satirlar(yeni, defterler.IKINCI_DEFTER_AKISI)
        assert satir.resolved_at is None
        defterler.defter_durumu_yaz(eski, BookStatus.DOLDU)
        satir.refresh_from_db()
        assert satir.resolved_at is not None
        defterler.defter_durumu_yaz(yeni, BookStatus.DOLDU)
        # Kullanımda defter kalmadı: uyarı yok. 0, boş defterdir.
        bos = defterler.karar_defteri_ac(**tasdik, last_no_before_program=0)
        assert defterler.siradaki_karar_no(bos) == 1


def test_metinsiz_karar_gerekceyle_islenir(kurulum: Any) -> None:
    """Metin işaretten sonra girilemez: boşken uyarı + gerekçe."""
    _defter()
    karar = kurullar.karar_taslagi_olustur(kurulum[2], kind=DecisionKind.OLAGAN)
    kararlar.karar_sonucu_yaz(karar, status="KABUL_EDILDI", votes_for=5, votes_against=0)
    with o.rol_olarak(AccountRole.SEKRETER):
        with pytest.raises(GerekceGerekli, match="metni programa girilmedi"):
            kararlar.deftere_isle(karar, decision_no=8, page_no=4)
        kararlar.deftere_isle(karar, decision_no=8, page_no=4, gerekce=GEREKCE)
    assert len(_satirlar(karar, kararlar.METINSIZ_AKISI)) == 1


def test_yanlis_yazilan_defter_yeri_gerekceyle_duzeltilir(kurulum: Any) -> None:
    """9 yerine 8: düzeltme gerekçelidir, numara boşalır, açık sıra uyarısı kapanır; metin ve oylar aynı
    kalır. Kapanmış dönemde de yapılır (O2)."""
    donem, _uyeler, toplanti = kurulum
    _defter()
    ilk, ikinci = _kabul(toplanti), _kabul(toplanti)
    with pytest.raises(RolYetkisiz):
        kararlar.defter_yerini_duzelt(ilk, decision_no=8, page_no=4, gerekce=GEREKCE)
    with o.rol_olarak(AccountRole.SEKRETER):
        with pytest.raises(ValueError, match="yalnız defterde yazılı"):
            kararlar.defter_yerini_duzelt(ilk, decision_no=8, page_no=4, gerekce=GEREKCE)
        kararlar.deftere_isle(ilk, decision_no=9, page_no=4, gerekce=GEREKCE)
        with pytest.raises(GerekceGerekli, match="defter bilgisinin düzeltilmesi"):
            kararlar.defter_yerini_duzelt(ilk, decision_no=8, page_no=4)
        with pytest.raises(ValueError, match="programdan önce"):
            kararlar.defter_yerini_duzelt(ilk, decision_no=7, page_no=4, gerekce=GEREKCE)
        duzeltilen = kararlar.defter_yerini_duzelt(ilk, decision_no=8, page_no=4, gerekce=GEREKCE)
        assert (duzeltilen.decision_no, duzeltilen.text) == (8, "Uydurma karar metni.")
        kararlar.deftere_isle(ikinci, decision_no=9, page_no=4)  # numara gerçek sahibine
        with pytest.raises(ValueError, match="9 sıra no'lu karar var"):
            kararlar.defter_yerini_duzelt(ilk, decision_no=9, page_no=4, gerekce=GEREKCE)
        _donemi_kapat(donem, yeni=True)
        kararlar.defter_yerini_duzelt(ilk, decision_no=8, page_no=5, gerekce=GEREKCE)
    (sira,) = _satirlar(ilk, kararlar.SIRA_AKISI)
    assert sira.resolved_at is not None
    duzeltmeler = _satirlar(ilk, kararlar.YER_DUZELTME_AKISI)
    assert len(duzeltmeler) == 2 and all(s.resolved_at is not None for s in duzeltmeler)
    iz = AuditTrail.objects.filter(model="oab.BoardDecision", object_id=str(ilk.pk)).latest("pk")
    assert (iz.label, iz.values["page_no"]) == (AuditLabel.KAPALI_DONEM, [4, 5])


@pytest.mark.parametrize("ret", [True, False])
def test_gorev_bolumunun_karari_gerekcesiz_dusmez(ret: bool) -> None:
    """Kayıtlı görev bölümünün tek kararı reddedilince ya da iptal edilince görevler yürürlükte kalır:
    uyarı + gerekçe. Toplantıda geçerli başka görev bölümü kararı varken uyarı yoktur."""
    donem = o.donem()
    uyeler = o.yk_kurulu(donem)
    toplanti = _toplanti(donem, uyeler)
    BoardMeeting.objects.filter(pk=toplanti.pk).update(kind=MeetingKind.GOREV_BOLUMU)
    ilk, ikinci = (
        kurullar.karar_taslagi_olustur(toplanti, kind=DecisionKind.GOREV_BOLUMU) for _ in range(2)
    )

    def dusur(karar: BoardDecision, gerekce: uyum.Gerekce | None = None) -> BoardDecision:
        if ret:
            return kararlar.karar_sonucu_yaz(
                karar, status="REDDEDILDI", votes_for=2, votes_against=3, gerekce=gerekce
            )
        return kurullar.karar_durumu_yaz(karar, DecisionStatus.IPTAL, gerekce=gerekce)

    dusur(ikinci)
    with pytest.raises(GerekceGerekli, match="yeniden kaydedin"):
        dusur(ilk)
    dusur(ilk, GEREKCE)
    (satir,) = _satirlar(toplanti, kurullar.GOREV_DAYANAKSIZ_AKISI)
    assert satir.resolved_at is None
    yeni = kurullar.karar_taslagi_olustur(toplanti, kind=DecisionKind.GOREV_BOLUMU)
    satir.refresh_from_db()
    assert satir.resolved_at is not None  # yeni dayanak yazıldı
    # Sonradan yapılmış görev bölümü varken eskisinin kararı uyarısız düşer.
    sonraki = _toplanti(donem, uyeler)
    BoardMeeting.objects.filter(pk=sonraki.pk).update(kind=MeetingKind.GOREV_BOLUMU)
    assert dusur(yeni).status != DecisionStatus.TASLAK


def test_yer_duzeltmesi_oteki_kararin_sira_uyarisini_ve_defteri_gozetir(kurulum: Any) -> None:
    """8 yerine 80 yazılınca 9 no'lu karar da uyarı almıştı: düzeltmeyle ikisi de kapanır. Yalnız defter
    değişirse satır bunu söyler; sakat kararın yeri de düzelir."""
    toplanti = kurulum[2]
    eski = _defter()
    ilk, ikinci = _kabul(toplanti), _kabul(toplanti)
    with o.rol_olarak(AccountRole.SEKRETER):
        kararlar.deftere_isle(ilk, decision_no=80, page_no=4, gerekce=GEREKCE)
        kararlar.deftere_isle(ikinci, decision_no=9, page_no=4, gerekce=GEREKCE)
        kararlar.defter_yerini_duzelt(ilk, decision_no=8, page_no=4, gerekce=GEREKCE)
        for karar in (ilk, ikinci):
            (satir,) = _satirlar(karar, kararlar.SIRA_AKISI)
            assert satir.resolved_at is not None
        sakat = kararlar.sakat_karar_gir(
            toplanti, decision_no=10, page_no=4, votes_for=2, votes_against=1, aciklama="Uydurma"
        )
        yeni = _defter()
        sakat = kararlar.defter_yerini_duzelt(
            sakat, decision_no=10, page_no=4, defter=yeni, gerekce=GEREKCE
        )
    assert sakat.book_id == yeni.pk != eski.pk
    (satir,) = _satirlar(sakat, kararlar.YER_DUZELTME_AKISI)
    assert kararlar.YER_BASKA_DEFTERDE in satir.message
    (satir,) = _satirlar(sakat, kararlar.SAKAT_AKISI)
    assert satir.resolved_at is None and "10" not in satir.message


def test_yeni_karar_defteri_tasdik_tamamlaninca_satir_kapanir() -> None:
    o.donem()
    with o.rol_olarak(AccountRole.SEKRETER):
        with pytest.raises(GerekceGerekli, match="md. 23/2"):
            defterler.karar_defteri_ac(page_count=100)
        assert not OfficialBook.objects.exists()
        defter = defterler.karar_defteri_ac(page_count=100, gerekce=GEREKCE)
        (satir,) = _satirlar(defter, kurullar.TASDIK_KURALI)
        assert satir.resolved_at is None
        defterler.defter_bilgisini_duzelt(
            defter, certified_by=BookCertifier.NOTER, certified_on=date(2026, 9, 1)
        )
    satir.refresh_from_db()
    assert satir.resolved_at is not None


def test_mem_tasdiki_kural_surumunde_yoksa(monkeypatch: pytest.MonkeyPatch) -> None:
    """Dönemin kural sürümü `defter.mem_tasdiki`'ni taşımıyorsa (r2) defter kaydı güncelleme ister
    (409), var olan deftere evrak kaydı beklemez (U1)."""
    o.donem()
    with o.rol_olarak(AccountRole.SEKRETER):
        defter = gelen_giden_evrak.evrak_defteri_olustur(gerekce=GEREKCE)

        def yok(*_a: Any, **_k: Any) -> Any:
            raise BilinmeyenKural(defterler.MEM_TASDIK_KURALI)

        monkeypatch.setattr(defterler, "mem_tasdik_denetimi", yok)
        with pytest.raises(KuralSurumuGuncellenmeli, match="md. 23/2"):
            gelen_giden_evrak.evrak_defteri_olustur()
        sonuc = gelen_giden_evrak.evrak_kaydet(
            direction="GELEN", tarih=date(2026, 11, 3), defter=defter
        )
    assert sonuc.kayit.record_no == 1


def test_acik_donem_yokken_defter_kaydi_tasdigi_ilk_kullanima_birakir() -> None:
    """Yeni açılan okulda ilk genel kuruldan önce açık dönem yoktur: defter gerekçesiz kaydedilir."""
    with o.rol_olarak(AccountRole.SEKRETER):
        defter = gelen_giden_evrak.evrak_defteri_olustur()
    assert not ComplianceItem.objects.exists()
    o.donem()
    with o.rol_olarak(AccountRole.SEKRETER):
        with pytest.raises(GerekceGerekli, match="md. 23/2"):
            gelen_giden_evrak.evrak_kaydet(
                direction="GELEN", tarih=date(2026, 11, 3), defter=defter
            )
        ilk, ikinci = (
            gelen_giden_evrak.evrak_kaydet(
                direction="GELEN", tarih=date(2026, 11, 3), defter=defter, gerekce=GEREKCE
            )
            for _ in range(2)
        )
    # Yeni yazılan sapma yanıtta görünür, gerekçesi alınmış açık satır yinelenmez.
    assert [u["kural"] for u in ilk.uyarilar] == [defterler.MEM_TASDIK_KURALI]
    assert ikinci.uyarilar == ()


# ============================================================ karar bağı (U34)


def test_yedek_cagrisina_karar_sonradan_baglanir() -> None:
    donem = o.donem()
    uyeler = o.yk_kurulu(donem, asil=4, yedek=1)
    toplanti = _toplanti(donem, uyeler[:4], katilan=4)
    cagrilan = uyelik_gecisleri.yedek_cagir(
        uyeler[4], organ="YK", promoted_on=date(2026, 11, 4), gerekce=GEREKCE
    )
    (satir,) = _satirlar(cagrilan, uyelik_gecisleri.KARARSIZ_CAGRI_AKISI)
    karar = _kabul(toplanti, kind=DecisionKind.YEDEK_CAGIRMA, kabul=4, ret=0)
    taslak = kurullar.karar_taslagi_olustur(toplanti, kind=DecisionKind.YEDEK_CAGIRMA)
    with pytest.raises(ValueError, match="kabul edilmiş olmalı"):
        uyelik_gecisleri.cagri_kararini_bagla(cagrilan, karar=taslak)
    with pytest.raises(ValueError, match="çağrılmış ve kararı bağlanmamış"):
        uyelik_gecisleri.cagri_kararini_bagla(uyeler[0], karar=karar)
    bagli = uyelik_gecisleri.cagri_kararini_bagla(cagrilan, karar=karar)
    satir.refresh_from_db()
    assert bagli.promoted_by_decision_id == karar.pk and satir.resolved_at is not None
    with pytest.raises(ValueError, match="bağlanmamış"):
        uyelik_gecisleri.cagri_kararini_bagla(cagrilan, karar=karar)


def test_yedek_karari_cagridan_sonraysa_gerekce_ister() -> None:
    donem = o.donem()
    uyeler = o.yk_kurulu(donem, asil=4, yedek=1)
    karar = _kabul(
        _toplanti(donem, uyeler[:4], katilan=4), kind=DecisionKind.YEDEK_CAGIRMA, kabul=4, ret=0
    )
    erken = date(2026, 11, 2)
    with pytest.raises(GerekceGerekli, match=r"03\.11\.2026.*02\.11\.2026"):
        uyelik_gecisleri.yedek_cagir(uyeler[4], organ="YK", promoted_on=erken, karar=karar)
    cagrilan = uyelik_gecisleri.yedek_cagir(
        uyeler[4], organ="YK", promoted_on=erken, gerekce=GEREKCE
    )
    with pytest.raises(GerekceGerekli, match="sonra"):
        uyelik_gecisleri.cagri_kararini_bagla(cagrilan, karar=karar)
    uyelik_gecisleri.cagri_kararini_bagla(cagrilan, karar=karar, gerekce=GEREKCE)
    assert len(_satirlar(cagrilan, uyelik_gecisleri.KARAR_CAGRIDAN_SONRA_AKISI)) == 1


def test_temsilciye_karar_sonradan_baglanir(kurulum: Any) -> None:
    donem, uyeler, toplanti = kurulum
    temsilci = temsilciler.temsilci_ekle(
        term=donem, person=o.kisi(), representation="SOSYAL_ETKINLIKLER_KURULU", gerekce=GEREKCE
    )
    karar = _kabul(toplanti)
    with pytest.raises(ValueError, match="görevlendirilmiş"):
        temsilciler.karari_bagla(uyeler[0], karar=karar)
    assert temsilciler.karari_bagla(temsilci, karar=karar).representative_decision_id == karar.pk
    with pytest.raises(ValueError, match="bağlanmamış"):
        temsilciler.karari_bagla(temsilci, karar=karar)


def _gk_karari(donem: OabTerm) -> BoardDecision:
    """Genel kurul çağrısı kararı, dönemin içindeki bir toplantıda (ORM'le kabul: kurul kurulmadı)."""
    toplanti = kurullar.toplanti_olustur(donem=donem, organ="YK", kind=MeetingKind.AYLIK)
    karar = kurullar.karar_taslagi_olustur(toplanti, kind=DecisionKind.GK_CAGRISI)
    BoardDecision.objects.filter(pk=karar.pk).update(status=DecisionStatus.KABUL_EDILDI)
    return BoardDecision.objects.get(pk=karar.pk)


def test_genel_kurul_cagrisi_kararla() -> None:
    """Karar çağrıda bağlanınca uyarı yoktur; tür, dönem ve durum serttir."""
    donem = gko.acik_donem()
    kurul = gko.planla()
    karar = _gk_karari(donem)
    baska = kurullar.karar_taslagi_olustur(karar.meeting, kind=DecisionKind.OLAGAN)
    taslak = kurullar.karar_taslagi_olustur(karar.meeting, kind=DecisionKind.GK_CAGRISI)
    with o.rol_olarak(AccountRole.SEKRETER):
        with pytest.raises(ValueError, match="genel kurul çağrısı kararı"):
            genel_kurul.cagir(kurul, call_decision=baska)
        with pytest.raises(ValueError, match="kabul edilmiş olmalı"):
            genel_kurul.cagir(kurul, call_decision=taslak)
        cagrilan = genel_kurul.cagir(kurul, call_decision=karar).kurul
    assert (cagrilan.call_decision_id, cagrilan.status) == (karar.pk, AssemblyStatus.CAGRILDI)
    assert _satirlar(cagrilan, genel_kurul.KARARSIZ_CAGRI_AKISI) == []


def test_genel_kurul_cagrisina_karar_sonradan_baglanir() -> None:
    donem = gko.acik_donem()
    kurul = gko.olagan_cagir(gko.planla())
    (satir,) = _satirlar(kurul, genel_kurul.KARARSIZ_CAGRI_AKISI)
    karar = _gk_karari(donem)
    with pytest.raises(RolYetkisiz):  # varsayılan yazar program yöneticisidir
        genel_kurul.cagri_kararini_bagla(kurul, karar=karar)
    with o.rol_olarak(AccountRole.SEKRETER):
        sonuc = genel_kurul.cagri_kararini_bagla(kurul, karar=karar)
        with pytest.raises(ValueError, match="çağrı kararı bağlı"):
            genel_kurul.cagri_kararini_bagla(kurul, karar=karar)
    satir.refresh_from_db()
    assert sonuc.kurul.call_decision_id == karar.pk and satir.resolved_at is not None
    assert genel_kurul.KARARSIZ_CAGRI_AKISI not in str(sonuc.kurul.rule_warnings)


def test_uyumsuz_cagri_karari_gerekce_ister_tutanaktan_sonra_da_baglanir() -> None:
    kurul = gko.yapilmis_olagan()
    GeneralAssembly.objects.filter(pk=kurul.pk).update(status=AssemblyStatus.TUTANAK_TAMAM)
    assert kurul.term is not None
    karar = _gk_karari(kurul.term)
    BoardDecision.objects.filter(pk=karar.pk).update(decision_date=date(2027, 6, 1))
    with o.rol_olarak(AccountRole.SEKRETER):
        with pytest.raises(GerekceGerekli, match=r"01\.06\.2027.*sonra"):
            genel_kurul.cagri_kararini_bagla(kurul, karar=karar)
        kurul.refresh_from_db()
        assert kurul.call_decision_id is None
        sonuc = genel_kurul.cagri_kararini_bagla(kurul, karar=karar, gerekce=GEREKCE)
    assert genel_kurul.CAGRI_KARARI_UYUMSUZ_AKISI in str(sonuc.kurul.rule_warnings)


def test_cagri_karari_ilan_gunuyle_yeniden_karsilastirilir() -> None:
    """Çağrıda toplantı gününden önceki karar uyarısızdır; ilan karardan önceyse ilanda gerekçe istenir."""
    donem = gko.acik_donem()
    kurul = gko.planla()
    karar = _gk_karari(donem)
    BoardDecision.objects.filter(pk=karar.pk).update(
        decision_date=gko.ILAN_GUNU + timedelta(days=1)
    )
    with o.rol_olarak(AccountRole.SEKRETER):
        genel_kurul.cagir(kurul, call_decision=karar)
        with pytest.raises(GerekceGerekli, match="ilan gününden"):
            genel_kurul.ilan_et(kurul, kanallar=gko.kanallar())
        sonuc = genel_kurul.ilan_et(kurul, kanallar=gko.kanallar(), gerekce=GEREKCE)
    assert genel_kurul.CAGRI_KARARI_UYUMSUZ_AKISI in str(sonuc.kurul.rule_warnings)
    # İlan günü kanıtla düzeltilir ve karar artık ilandan önceyse uyarı kapanır.
    duyuru = genel_kurul.kurulun_duyurulari(sonuc.kurul)[0]
    with o.rol_olarak(AccountRole.SEKRETER):
        genel_kurul.ilan_kanitlarini_yaz(
            duyuru, kanallar=gko.kanallar(gko.ILAN_GUNU + timedelta(days=2)), gerekce=GEREKCE
        )
    (satir,) = _satirlar(kurul, genel_kurul.CAGRI_KARARI_UYUMSUZ_AKISI)
    assert satir.resolved_at is not None


# ============================================================ uçlar


def test_karar_uclari_uctan_uca(kurulum: Any) -> None:
    """Taslak, düzeltme, kabul, deftere işleme, fotoğraf, iptal, sakat karar; defter listesi öneri
    taşır, bağlanabilir kararlar dolar."""
    donem, _uyeler, toplanti = kurulum
    kok = "/api/v1/oab"
    with o.rol_olarak(AccountRole.SEKRETER):
        api = APIClient()
        yanit = api.post(
            f"{kok}/decision-books/",
            {"certified_by": "NOTER", "certified_on": "2024-09-02", "last_no_before_program": 7},
            format="json",
        )
        assert yanit.status_code == 201 and yanit.json()["siradaki_no"] == 8, yanit.json()
        defter = yanit.json()["id"]
        yanit = api.post(
            f"{kok}/yk-meetings/{toplanti.pk}/decisions/", {"kind": "HARCAMA"}, format="json"
        )
        assert yanit.status_code == 201, yanit.json()
        karar = yanit.json()["toplanti"]["kararlar"][0]["id"]
        yol = f"{kok}/decisions/{karar}"
        assert api.patch(f"{yol}/", {"text": "Uydurma metin."}, format="json").status_code == 200
        yanit = api.post(
            f"{yol}/result/",
            {"status": "KABUL_EDILDI", "votes_for": 2, "votes_against": 3},
            format="json",
        )
        assert yanit.status_code == 400 and "sakat karar" in str(yanit.json())
        yanit = api.post(
            f"{yol}/result/",
            {"status": "KABUL_EDILDI", "votes_for": 5, "votes_against": 0},
            format="json",
        )
        assert yanit.status_code == 200, yanit.json()
        (bagli,) = api.get(f"{kok}/terms/{donem.pk}/linkable-decisions/").json()
        assert bagli["id"] == karar and "text" not in bagli
        yanit = api.post(f"{yol}/book-entry/", {"decision_no": 8, "page_no": 1}, format="json")
        assert yanit.status_code == 200, yanit.json()
        satir = yanit.json()["toplanti"]["kararlar"][0]
        assert (satir["status"], satir["book"], satir["text"]) == (
            "DEFTERE_ISLENDI",
            defter,
            "Uydurma metin.",
        )
        yanit = api.post(
            f"{yol}/page-photo/", {"file": SimpleUploadedFile("uydurma.png", PNG)}, "multipart"
        )
        assert yanit.status_code == 201, yanit.json()
        yanit = api.post(
            f"{kok}/yk-meetings/{toplanti.pk}/defective-decisions/",
            {
                "decision_no": 9,
                "page_no": 2,
                "votes_for": 2,
                "votes_against": 3,
                "aciklama": "Uydurma açıklama.",
            },
            format="json",
        )
        assert yanit.status_code == 201, yanit.json()
        yanit = api.post(
            f"{kok}/yk-meetings/{toplanti.pk}/decisions/", {"amends": karar}, format="json"
        )
        duzeltme = next(
            k["id"] for k in yanit.json()["toplanti"]["kararlar"] if k["amends"] == karar
        )
        assert api.post(f"{kok}/decisions/{duzeltme}/cancel/", {}, "json").status_code == 200
        liste = api.get(f"{kok}/decision-books/").json()
        assert liste["varsayilan"] == defter and liste["defterler"][0]["siradaki_no"] == 10
        yanit = api.patch(f"{kok}/decision-books/{defter}/", {"page_count": 200}, format="json")
        assert yanit.status_code == 200 and yanit.json()["page_count"] == 200
        yanit = api.post(f"{kok}/decision-books/{defter}/status/", {"status": "DOLDU"}, "json")
        assert yanit.status_code == 200 and yanit.json()["status"] == "DOLDU"
        yanit = api.patch(
            f"{yol}/book-entry/",
            {"decision_no": 8, "page_no": 2, "gerekce": "Uydurma."},
            format="json",
        )
        assert yanit.status_code == 200, yanit.json()
        yerler = {k["id"]: k["page_no"] for k in yanit.json()["toplanti"]["kararlar"]}
        assert yerler[karar] == 2


def test_evrak_defteri_uclari_gerekce_duzeltme_durum() -> None:
    o.donem()
    with o.rol_olarak(AccountRole.SEKRETER):
        api = APIClient()
        yol = "/api/v1/oab/document-books/"
        yanit = api.post(yol, {}, format="json")
        assert yanit.status_code == 400 and yanit.json()["code"] == "gerekce_gerekli", yanit.json()
        yanit = api.post(yol, {"gerekce": "Uydurma gerekçe."}, format="json")
        assert yanit.status_code == 201, yanit.json()
        defter = yanit.json()["id"]
        yanit = api.patch(
            f"{yol}{defter}/",
            {"certified_by": "IL_ILCE_MEM", "certified_on": "2026-09-01"},
            format="json",
        )
        assert yanit.status_code == 200, yanit.json()
        assert not ComplianceItem.objects.filter(resolved_at__isnull=True).exists()
        assert (
            api.patch(f"/api/v1/oab/decision-books/{defter}/", {}, format="json").status_code == 404
        )
        yanit = api.post(f"{yol}{defter}/status/", {"status": "DOLDU"}, format="json")
        assert yanit.status_code == 200 and yanit.json()["status"] == "DOLDU"
        assert yanit.json()["closed_on"] == timezone.localdate().isoformat()
