"""Yönetim kurulu kuralları (`yk`, tasarım §6.4.2, §10.3; F1c 5. adım: bileşim ve seçilme sayacı).

Bileşim: kim oturabilir (veli, 18 yaşını doldurmuş kursiyer, hayırsever; SERT), okul müdürü giremez
(SERT, kullanıcı kararı KE-15), dört görev görevdeki seçilmiş asıllar arasında tekildir (SERT), kadro
sayıları uyarıdır ve yalnız seçilmiş kayıt sayılır. Görev seçimde verilmez (md. 12/3): programda açılan
kayıt `UYE`'dir, görevli kayıt yalnız devralınan asıldır. Sayaç: başkan ve üye tek sayaç, asıl ve yedek
her seçilme; `SECILDI` ve `DUSTU` sayılır, `ADAY`, `IPTAL` ve `DEVRALINAN` sayılmaz; yalnız yönetim
kurulu seçilmeleri; programın kayıtları + beyan; beyan bilinmiyorsa eksik (R5).

6. adım (bu dosyanın sonu): görev bölümü (dört görev tekil, bir hafta, uçtan gerekçe akışı), görev
süresi, yedek çağrısı (oy sırası, sıra dışı ve kararsız çağrı uyarı + gerekçe), düşme (tür zorunlu;
md. 7/2 istisnası), suç ve tek birlik engelleri (seçimde uyarı + gerekçe, görevdeki üyede düşürme
önerisi, beyan okul uygulaması), alım komisyonunun en az üç kişisi (organ ekranı). Kişi adları
UYDURMADIR.

8. adım (dosyanın en sonu): karar defterinin noter tasdiki (md. 23/2; plan F1c 8. adım notları):
noter tasdiki ve günü girilmişse uyarısız, tasdik bilgisi eksikse ya da il/ilçe millî eğitim
müdürlüğü tasdiki girilmişse uyarı + gerekçe; konu defter, gerekçe defter başına bir.

F3a-2 (dosyanın en sonu): toplantı yeter sayısı ve durum makinesi (md. 13/3), devamsızlıkla düşme
önerisi (md. 13/6), aylık toplantı (md. 13/3) ve olağanüstü çağrının bir aylık süresi (md. 13/8).
"""

from __future__ import annotations

from datetime import UTC, date, datetime
from typing import Any

import pytest
from rest_framework.test import APIClient

from apps.oab import selectors
from apps.oab.hatalar import GerekceGerekli, KuralSert
from apps.oab.kurallar import VERI_YOK
from apps.oab.kurallar.erisim import denetle as paket_denetle
from apps.oab.models import (
    AssemblyCaller,
    AssemblyKind,
    AssemblyStatus,
    BoardDecision,
    BoardMeeting,
    BoardMeetingAttendance,
    BookCertifier,
    ComplianceItem,
    ComplianceJustification,
    ComplianceKind,
    DecisionKind,
    DecisionStatus,
    DropKind,
    EligibilityBar,
    GeneralAssembly,
    MeetingKind,
    MeetingStatus,
    MembershipRole,
    MembershipSource,
    MembershipStatus,
    OabTerm,
    OfficialBook,
    OrganMembership,
    PersonKind,
    SeatType,
    TermStatus,
)
from apps.oab.serializers import YkToplantisiSerializer
from apps.oab.services import (
    gelen_giden_evrak,
    gorev_bolumu,
    hesap_baglari,
    kararlar,
    kisiler,
    kurullar,
    temsilciler,
    uyelik_gecisleri,
    uyelikler,
    uyum,
    yk_toplantilari,
)
from apps.oab.services import genel_kurul as gk_servisi
from apps.oab.tests import genel_kurul_ortak as gko
from apps.oab.tests import uyelik_ortak as o
from apps.oab.tests.kurallar import paket_ortak
from apps.okul.models import Account, AccountRole, AccountStatus, AuditTrail
from apps.okul.oturum import Yazar, yazar_olarak
from apps.okul.services import hesaplar
from apps.okul.tests.hesap_ortak import GECICI_PAROLA
from conftest import TEST_HESAP_ID
from shared.exceptions import RolYetkisiz

pytestmark = pytest.mark.django_db

YK = "yonetim_kurulu"


def _satirlar(uyelik: OrganMembership, kural_id: str) -> list[ComplianceItem]:
    return list(
        ComplianceItem.objects.filter(
            subject_type="oab.OrganMembership", subject_id=str(uyelik.pk), rule_id=kural_id
        ).order_by("pk")
    )


def _secilmis_yk(donem: Any, kisi: Any, **alanlar: Any) -> OrganMembership:
    """Genel kurulun aday kaydından seçilen yönetim kurulu üyesi (tek kaynak)."""
    kurul = alanlar.pop("kurul", None) or o.olaganustu_genel_kurul(donem)
    gerekce = alanlar.pop("gerekce", None)
    aday = o.yk_adayi(donem, kisi, kurul, **alanlar)
    return uyelikler.elect_membership(aday, start_date=o.SECIM_GUNU, gerekce=gerekce)


# ============================================================ kadro sayıları


@pytest.mark.parametrize(
    ("koltuk", "kural"),
    [
        pytest.param(
            SeatType.ASIL,
            f"{YK}.asil_uye",
            id="asil",
            marks=pytest.mark.kural_davranis(f"{YK}.asil_uye"),
        ),
        pytest.param(
            SeatType.YEDEK,
            f"{YK}.yedek_uye",
            id="yedek",
            marks=pytest.mark.kural_davranis(f"{YK}.yedek_uye"),
        ),
    ],
)
def test_yk_eksik_kadro_uyari(koltuk: str, kural: str) -> None:
    """Eksik kadro uyarıdır: yazım engellenmez, kadro okumasında atıflı uyarı çıkar."""
    donem = o.donem()
    o.devralinan(donem, o.kisi(), seat_type=koltuk)
    uyarilar = uyelikler.kadro_uyarilari(donem, "YK", tarih=o.SECIM_GUNU)
    ad = "asıl" if koltuk == SeatType.ASIL else "yedek"
    ilgili = [u for u in uyarilar if f"{ad} üye var" in u["mesaj"]]
    assert len(ilgili) == 1 and ilgili[0]["durum"] == "uyari"
    assert ilgili[0]["atif"] == "md. 12/1"
    assert ilgili[0]["mesaj"] == f"Yönetim kurulunda 1 {ad} üye var; 5 {ad} üye olmalı."
    assert not ComplianceItem.objects.filter(rule_id=kural).exists()  # okuma satır yazmaz


@pytest.mark.kural_davranis(f"{YK}.asil_uye")
@pytest.mark.kural_davranis(f"{YK}.yedek_uye")
def test_yk_tam_kadro_uyarisiz() -> None:
    donem = o.donem()
    for koltuk in (SeatType.ASIL, SeatType.YEDEK):
        for sira in range(5):
            rol = "BASKAN" if (koltuk, sira) == (SeatType.ASIL, 0) else "UYE"
            o.devralinan(donem, o.kisi(), seat_type=koltuk, role=rol)
    # Görevdeki başkanı olan tam kadro uyarısız ve eksiksizdir.
    assert uyelikler.kadro_uyarilari(donem, "YK", tarih=o.SECIM_GUNU) == []


@pytest.mark.kural_davranis(f"{YK}.asil_uye")
def test_dusen_koltuk_sayima_girmez() -> None:
    """AYNEN (§12.A): düşen koltuk sayılmaz; aday da sayılmaz (kadro sayımı yalnız `SECILDI`)."""
    donem = o.donem()
    asillar = [o.devralinan(donem, o.kisi()) for _ in range(5)]
    dusen = asillar[0]
    dusen.status, dusen.drop_kind = MembershipStatus.DUSTU, "ISTIFA"
    dusen.save(update_fields=["status", "drop_kind"])
    kurul = o.olaganustu_genel_kurul(donem)
    o.yk_adayi(donem, o.kisi(), kurul)  # aday sayılmaz
    sayilar = selectors.kadro_sayilari(donem, "YK")
    assert sayilar[SeatType.ASIL] == 4
    mesajlar = [u["mesaj"] for u in uyelikler.kadro_uyarilari(donem, "YK", tarih=o.SECIM_GUNU)]
    assert any("4 asıl üye var" in m for m in mesajlar)


def test_ayni_kisi_asil_ve_yedek_koltukta_olamaz() -> None:
    """Bir kişi aynı dönemde yönetim kurulunda tek koltuk tutar: asıl üye aynı dönemin başka genel
    kurulunda yedek seçilemez (sert, hesap bütünlüğü; kullanıcı kararı 10.11.2026). Aynı genel
    kurulda ikinci kayıt zaten kısmi tekil kısıtla kesilir; aday kaydı koltuk değildir."""
    donem = o.donem()
    ikinci_kurul = o.olaganustu_genel_kurul(donem)
    secilmis = o.kisi()
    devralinmis = o.kisi()
    _secilmis_yk(donem, secilmis)
    o.devralinan(donem, devralinmis)
    for kisi in (secilmis, devralinmis):
        aday = o.yk_adayi(donem, kisi, ikinci_kurul, seat_type=SeatType.YEDEK)
        with pytest.raises(ValueError, match="tek koltuk"):
            uyelikler.elect_membership(aday, start_date=o.SECIM_GUNU)
        assert OrganMembership.objects.get(pk=aday.pk).status == MembershipStatus.ADAY
    assert selectors.kadro_sayilari(donem, "YK") == {SeatType.ASIL: 2, SeatType.YEDEK: 0}
    # Genel kurulsuz kanalda (devralınan) ikinci kayıt servisin "zaten var" iletisiyle kesilir.
    with pytest.raises(ValueError, match="zaten var"):
        o.devralinan(donem, devralinmis, seat_type=SeatType.YEDEK)


# ============================================================ kim oturabilir


@pytest.mark.kural_davranis(f"{YK}.uye_turleri")
@pytest.mark.parametrize("tur", [PersonKind.OGRETMEN, PersonKind.IDARECI, PersonKind.DIGER])
def test_yk_ye_veli_olmayan_ogretmen_ve_idareci_eklenemez(tur: str) -> None:
    donem = o.donem()
    kisi = o.kisi(kind=tur, is_parent=False)
    with pytest.raises(KuralSert) as hata:
        o.devralinan(donem, kisi)
    assert "md. 12/1" in str(hata.value.detail)
    assert not OrganMembership.objects.exists()  # işlem geri alındı
    # Uç da aynı kuraldan geçer: aday kaydı da sert reddedilir.
    kurul = o.olaganustu_genel_kurul(donem)
    yanit = APIClient().post(
        "/api/v1/oab/memberships/",
        {
            "term": donem.pk,
            "person": kisi.pk,
            "organ": "YK",
            "seat_type": "ASIL",
            "elected_by": "GENEL_KURUL",
            "assembly": kurul.pk,
        },
        format="json",
    )
    assert yanit.status_code == 400 and yanit.json()["code"] == "kural_sert"
    assert not OrganMembership.objects.exists()


@pytest.mark.kural_davranis(f"{YK}.uye_turleri")
@pytest.mark.parametrize("tur", [PersonKind.OGRETMEN, PersonKind.IDARECI])
def test_veli_olan_ogretmen_yk_ye_eklenebilir(tur: str) -> None:
    donem = o.donem()
    uyelik = o.devralinan(donem, o.kisi(kind=tur, is_parent=True))
    assert uyelik.status == MembershipStatus.SECILDI


@pytest.mark.kural_davranis(f"{YK}.uye_turleri")
def test_yk_ye_kursiyer_ve_hayirsever_eklenebilir() -> None:
    donem = o.donem()
    o.devralinan(donem, o.kisi(kind=PersonKind.KURSIYER, adult_declared=True))
    o.devralinan(donem, o.kisi(kind=PersonKind.HAYIRSEVER))
    assert OrganMembership.objects.count() == 2
    # 18 yaşını doldurduğu beyan edilmemiş kursiyer giremez (md. 12/1).
    with pytest.raises(KuralSert):
        o.devralinan(donem, o.kisi(kind=PersonKind.KURSIYER, adult_declared=False))


@pytest.mark.kural_davranis(f"{YK}.okul_muduru_uye_olamaz")
def test_veli_olan_okul_muduru_yk_ye_eklenemez() -> None:
    donem = o.donem()
    mudur = kisiler.update_person(
        o.kisi(kind=PersonKind.IDARECI, is_parent=True), is_principal=True
    )
    with pytest.raises(KuralSert):
        o.devralinan(donem, mudur)
    kurul = o.olaganustu_genel_kurul(donem)
    with pytest.raises(KuralSert):
        o.yk_adayi(donem, mudur, kurul)
    assert not OrganMembership.objects.exists()


@pytest.mark.kural_davranis(f"{YK}.okul_muduru_uye_olamaz")
def test_atif_kullanici_karari_ke15_diye_basilir() -> None:
    donem = o.donem()
    mudur = kisiler.update_person(o.kisi(), is_principal=True)
    with pytest.raises(KuralSert) as hata:
        o.devralinan(donem, mudur)
    metin = str(hata.value.detail)
    assert "kullanıcı kararı KE-15 (gerekçe md. 12/1, 27/2-3)" in metin
    assert "Yönetmelik gereği" not in metin


@pytest.mark.kural_davranis(f"{YK}.gorevler")
def test_ikinci_baskan_kaydedilemez() -> None:
    """Dört görev seçilmiş üyeler arasında tekildir; başka görev ve üye sayısız yazılır."""
    donem = o.donem()
    o.devralinan(donem, o.kisi(), role="BASKAN")
    o.devralinan(donem, o.kisi(), role="MUHASIP")
    o.devralinan(donem, o.kisi(), role="UYE")
    o.devralinan(donem, o.kisi(), role="UYE")
    with pytest.raises(KuralSert) as hata:
        o.devralinan(donem, o.kisi(), role="BASKAN")
    assert "md. 12/3" in str(hata.value.detail)
    assert OrganMembership.objects.count() == 4


@pytest.mark.kural_davranis(f"{YK}.gorevler")
def test_gorev_tekilligi_yalniz_secilmisleri_sayar() -> None:
    """İstifayla düşen ya da iptal edilen başkan yeni başkanı engellemez (yanlış sert engel olurdu;
    altın kural 3)."""
    donem = o.donem()
    eski = o.devralinan(donem, o.kisi(), role="BASKAN")
    eski.status, eski.drop_kind = MembershipStatus.DUSTU, "ISTIFA"
    eski.save(update_fields=["status", "drop_kind"])
    yanlis = o.devralinan(donem, o.kisi(), role="MUHASIP")
    yanlis.status = MembershipStatus.IPTAL
    yanlis.save(update_fields=["status"])
    yeni = o.devralinan(donem, o.kisi(), role="BASKAN")
    muhasip = o.devralinan(donem, o.kisi(), role="MUHASIP")
    for uyelik in (yeni, muhasip):
        assert uyelik.status == MembershipStatus.SECILDI
        assert _satirlar(uyelik, f"{YK}.gorevler") == []


def test_secimde_gorev_verilmez_yedege_hic_verilmez() -> None:
    """Görevleri kurul görev bölümünde "üyeleri arasından" seçer (md. 12/3): genel kurulun adayı
    görevle açılmaz; yedek (devralınan da olsa) görev almaz, yoksa 6. adımın görev bölümünde seçilecek
    asıl muhasip görev tekilliğine takılırdı. Uç da aynı yapısal retten geçer."""
    donem = o.donem()
    kurul = o.olaganustu_genel_kurul(donem)
    for rol in ("BASKAN", "MUHASIP"):
        with pytest.raises(ValueError, match="görev bölümünde"):
            o.yk_adayi(donem, o.kisi(), kurul, role=rol)
        with pytest.raises(ValueError, match="yedek üye çağrılmadan"):
            o.yk_adayi(donem, o.kisi(), kurul, role=rol, seat_type=SeatType.YEDEK)
        with pytest.raises(ValueError, match="yedek üye çağrılmadan"):
            o.devralinan(donem, o.kisi(), role=rol, seat_type=SeatType.YEDEK)
    assert not OrganMembership.objects.exists()
    govde = {
        "term": donem.pk,
        "person": o.kisi().pk,
        "organ": "YK",
        "seat_type": "ASIL",
        "role": "MUHASIP",
        "elected_by": "GENEL_KURUL",
        "assembly": kurul.pk,
    }
    for alanlar in ({}, {"seat_type": "YEDEK"}):
        yanit = APIClient().post("/api/v1/oab/memberships/", {**govde, **alanlar}, format="json")
        assert yanit.status_code == 400, yanit.json()
    assert not OrganMembership.objects.exists()


def test_gorev_organda_yoksa_yapisal_ret() -> None:
    donem = o.donem()
    with pytest.raises(ValueError, match="Bu görev bu organda yoktur"):
        o.devralinan(donem, o.kisi(), role="KATIP")


# ============================================================ seçilme sayacı (md. 12/4)


@pytest.mark.kural_davranis(f"{YK}.secilme_siniri")
def test_baskan_besinci_secim_gerekcesiz_reddedilir() -> None:
    """Dört kez başkan seçilmiş kişinin beşinci seçilmesi (başkan ve üye tek sayaç; görev seçimde değil
    görev bölümünde verilir)."""
    donem = o.donem()
    kisi = o.kisi(external_yk_terms=0)
    o.gecmis_secilmeler(kisi, role="BASKAN", adet=4)
    with pytest.raises(GerekceGerekli) as hata:
        _secilmis_yk(donem, kisi)
    assert "5 defa" in str(hata.value.detail) and "md. 12/4" in str(hata.value.detail)
    # Seçilme geri alındı; aday kaydı aday kalır.
    assert OrganMembership.objects.get(term=donem).status == MembershipStatus.ADAY


@pytest.mark.kural_davranis(f"{YK}.secilme_siniri")
def test_baskan_besinci_secim_gerekceyle_gecer() -> None:
    """Gerekçeyle kaydedilir; sapma satırı kural kimliği, paket ve revizyonla izde durur."""
    donem = o.donem()
    kisi = o.kisi(external_yk_terms=0)
    o.gecmis_secilmeler(kisi, role="BASKAN", adet=4)
    uyelik = _secilmis_yk(donem, kisi, gerekce=uyum.Gerekce(metin="Uydurma gerekçe metni."))
    assert uyelik.status == MembershipStatus.SECILDI
    (satir,) = _satirlar(uyelik, f"{YK}.secilme_siniri")
    assert satir.kind == ComplianceKind.SAPMA and satir.justification_group is not None
    assert (satir.rule_package, satir.rev) == ("OAB-2023.12", paket_ortak.EN_YENI_REV)
    iz = AuditTrail.objects.filter(model="oab.ComplianceItem", object_id=str(satir.pk)).first()
    assert iz is not None and iz.values["rule_id"][1] == f"{YK}.secilme_siniri"
    assert iz.values["rev"][1] == paket_ortak.EN_YENI_REV
    ozet = {u["kural"]: u for u in OrganMembership.objects.get(pk=uyelik.pk).rule_warnings}
    assert ozet[f"{YK}.secilme_siniri"]["durum"] == "uyari"
    assert ozet[f"{YK}.secilme_siniri"]["atif"] == "md. 12/4"


@pytest.mark.kural_davranis(f"{YK}.secilme_siniri")
def test_uye_dorduncu_secimde_uyarisiz_besincide_uyari() -> None:
    """Sınırın iki yanı: dördüncü seçilme uyarısız, beşinci uyarı (yedek de sayılır; B-12)."""
    donem = o.donem()
    kurul = o.olaganustu_genel_kurul(donem)
    dorduncu = o.kisi(external_yk_terms=1)
    o.gecmis_secilmeler(dorduncu, adet=1, seat_type=SeatType.YEDEK)
    o.gecmis_secilmeler(dorduncu, adet=1)
    uyelik = _secilmis_yk(donem, dorduncu, kurul=kurul)
    assert _satirlar(uyelik, f"{YK}.secilme_siniri") == []
    assert uyelikler.secilme_sayaci(dorduncu, "YK") == 4
    besinci = o.kisi(external_yk_terms=2)
    o.gecmis_secilmeler(besinci, adet=2, seat_type=SeatType.YEDEK)
    with pytest.raises(GerekceGerekli):
        _secilmis_yk(donem, besinci, kurul=kurul)


@pytest.mark.kural_davranis(f"{YK}.secilme_siniri")
def test_aday_ve_iptal_sayaca_girmez() -> None:
    donem = o.donem()
    kisi = o.kisi(external_yk_terms=0)
    o.gecmis_secilmeler(kisi, adet=3)
    iptal = o.gecmis_secilmeler(kisi, adet=1)[0]
    iptal.status = MembershipStatus.IPTAL
    iptal.save(update_fields=["status"])
    kurul = o.olaganustu_genel_kurul(donem)
    aday = o.yk_adayi(donem, kisi, kurul)
    assert uyelikler.yk_secilme_sayisi(kisi) == 3
    uyelikler.elect_membership(aday, start_date=o.SECIM_GUNU)  # dördüncü: uyarısız
    assert uyelikler.yk_secilme_sayisi(kisi) == 4


@pytest.mark.kural_davranis(f"{YK}.secilme_siniri")
def test_dusen_secilme_sayaca_girer() -> None:
    """Seçilip düşmüş kayıt sayılır (§15 B-12): istifa eden başkanın seçilmeleri sayaçtan çıkmaz."""
    donem = o.donem()
    kisi = o.kisi(external_yk_terms=0)
    o.gecmis_secilmeler(kisi, adet=3)
    (dusen,) = o.gecmis_secilmeler(kisi, role="BASKAN", adet=1)
    dusen.status, dusen.drop_kind = MembershipStatus.DUSTU, "ISTIFA"
    dusen.save(update_fields=["status", "drop_kind"])
    assert uyelikler.yk_secilme_sayisi(kisi) == 4
    with pytest.raises(GerekceGerekli):
        _secilmis_yk(donem, kisi)


@pytest.mark.kural_davranis(f"{YK}.secilme_siniri")
def test_dk_secilmeleri_yk_sayacina_girmez() -> None:
    """md. 12/4 yalnız yönetim kurulundaki seçilmeleri sayar: Denetleme Kurulu üyelikleri ve
    başkanlıkları yönetim kurulu sayacına girmez."""
    donem = o.donem()
    kisi = o.kisi(external_yk_terms=0)
    o.gecmis_secilmeler(kisi, organ="DK", adet=4)
    o.gecmis_secilmeler(kisi, organ="DK", role="BASKAN", adet=1)
    uyelik = _secilmis_yk(donem, kisi)  # gerekçesiz geçer
    assert _satirlar(uyelik, f"{YK}.secilme_siniri") == []
    assert uyelikler.yk_secilme_sayisi(kisi) == 1
    assert uyelikler.secilme_sayaci(kisi, "YK") == 1


@pytest.mark.kural_davranis(f"{YK}.secilme_siniri")
def test_gecmis_eksikse_tamamlanacak_engel_yok() -> None:
    """Beyan "bilinmiyor"sa sayaç eksiktir: gerekçe istemez, eksik satırı açılır (R5)."""
    donem = o.donem()
    kisi = o.kisi()  # external_yk_terms = None
    o.gecmis_secilmeler(kisi, adet=2)
    uyelik = _secilmis_yk(donem, kisi)
    (satir,) = _satirlar(uyelik, f"{YK}.secilme_siniri")
    assert satir.kind == ComplianceKind.EKSIK and satir.justification_group is None
    assert uyelikler.secilme_sayaci(kisi, "YK") is None
    ozet = OrganMembership.objects.get(pk=uyelik.pk).rule_warnings
    assert [u["durum"] for u in ozet if u["kural"] == f"{YK}.secilme_siniri"] == ["eksik"]


@pytest.mark.kural_davranis(f"{YK}.secilme_siniri")
def test_beyan_bilinmese_de_bilinen_kayitlar_siniri_asiyorsa_uyari() -> None:
    donem = o.donem()
    kisi = o.kisi()
    o.gecmis_secilmeler(kisi, adet=4)
    with pytest.raises(GerekceGerekli):
        _secilmis_yk(donem, kisi)


@pytest.mark.kural_davranis(f"{YK}.secilme_siniri")
def test_devralinan_kayit_sayac_disinda() -> None:
    """Devralınan üyelik sayıma girmez: beyan görevdeki seçimi içerir (plan F1c kararları). Beyanın
    kendisi sınırla karşılaştırılır (kullanıcı kararı 12.11.2026): dört seçilme beyanlı başkan
    uyarısızdır (devralınan kayıt sayılsaydı beşe çıkar, gerekçe isterdi); beyan "bilinmiyor"sa satır
    açılmaz (eksik satırı kişinin beyan adımındadır). Sınır üstü beyanla ilk giriş aşağıdaki testte,
    geçişin beyan adımı `test_gecis.py`'dedir."""
    donem = o.donem()
    kisi = o.kisi(external_yk_terms=4)
    uyelik = o.devralinan(donem, kisi, role="BASKAN")
    assert uyelik.status == MembershipStatus.SECILDI
    assert _satirlar(uyelik, f"{YK}.secilme_siniri") == []
    assert uyelikler.yk_secilme_sayisi(kisi) == 0
    assert uyelikler.secilme_sayaci(kisi, "YK") == 4
    bilinmeyen = o.devralinan(donem, o.kisi())  # external_yk_terms = None
    assert _satirlar(bilinmeyen, f"{YK}.secilme_siniri") == []


@pytest.mark.kural_davranis(f"{YK}.secilme_siniri")
def test_devralinan_kaydin_sinir_ustu_beyani_ilk_giriste_uyari_gerekce() -> None:
    """Beyan verilmiş kişinin devralınan kaydı girilirken beyan sınırla karşılaştırılır (md. 12/4;
    kullanıcı kararı 12.11.2026): beş seçilme beyanı gerekçesiz geri alınır, gerekçeyle `SAPMA`."""
    donem = o.donem()
    kisi = o.kisi(external_yk_terms=5)
    with pytest.raises(GerekceGerekli) as hata:
        o.devralinan(donem, kisi, role="BASKAN")
    assert "md. 12/4" in str(hata.value.detail)
    assert not OrganMembership.objects.filter(person=kisi).exists()
    uyelik = uyelikler.assign_membership(
        term=donem,
        person=kisi,
        organ="YK",
        seat_type="ASIL",
        elected_by="GENEL_KURUL",
        role="BASKAN",
        source=MembershipSource.DEVRALINAN,
        start_date=o.GUN,
        gerekce=uyum.Gerekce(metin="Uydurma gerekçe metni."),
    )
    (satir,) = _satirlar(uyelik, f"{YK}.secilme_siniri")
    assert (satir.kind, satir.resolved_at) == (ComplianceKind.SAPMA, None)
    assert uyelikler.secilme_sayaci(kisi, "YK") == 5


@pytest.mark.kural_davranis(f"{YK}.secilme_siniri")
@pytest.mark.kural_davranis("denetleme_kurulu.baskan_secilme_siniri")
def test_donem_siniri_ucu_gerekce() -> None:
    """Seçilme sınırının (dönem sınırı sayacı) gerekçesi uçtan da aynı akıştır: gerekçesiz istek 400
    `gerekce_gerekli` (kayıt yok), gerekçeyle 201 ve `SAPMA` satırı. Yönetim kurulu seçiminin ucu F2'de
    genel kurul sihirbazıyla geldi (`oab-agenda-item-election`); bu test sayacı Denetleme Kurulunun
    görev bölümü ucundan koşturur (md. 14/3; aynı sayaç hattı). Yönetim kurulu sayacının servis akışı
    yukarıdaki testlerdedir."""
    donem = o.donem()
    kisi = o.ogretmen(external_dk_chair_terms=3)
    uye = o.dk_ogretmeni(donem, kisi)
    govde = {
        "held_at": "2026-10-16T15:00:00+03:00",
        "baskan": uye.pk,
        "katilim": [
            {"membership": u.pk, "present": True} for u in selectors.gorevdeki_asillar(donem, "DK")
        ],
    }
    yol = f"/api/v1/oab/terms/{donem.pk}/duty-assignment/dk/"
    with o.rol_olarak(AccountRole.DENETLEME_KURULU):
        ret = APIClient().post(yol, govde, format="json")
        assert ret.status_code == 400 and ret.json()["code"] == "gerekce_gerekli", ret.content
        assert not BoardMeeting.objects.exists()
        kabul = APIClient().post(yol, {**govde, "gerekce": "Uydurma gerekçe."}, format="json")
    assert kabul.status_code == 201, kabul.content
    (satir,) = _satirlar(uye, "denetleme_kurulu.baskan_secilme_siniri")
    assert satir.kind == ComplianceKind.SAPMA and satir.justification_group is not None


# ============================================================ tek kaynak


def test_aday_ve_secilen_ayni_kayit() -> None:
    """Genel kurulda seçilen, aynı genel kurulun aday kaydının kendisidir (§12.A ilkesi AYNEN)."""
    donem = o.donem()
    kurul = o.olaganustu_genel_kurul(donem)
    kisi = o.kisi(external_yk_terms=0)
    aday = o.yk_adayi(donem, kisi, kurul)
    assert (aday.status, aday.start_date) == (MembershipStatus.ADAY, None)
    secilen = uyelikler.elect_membership(aday, start_date=o.SECIM_GUNU, votes=41)
    assert secilen.pk == aday.pk and secilen.assembly_id == kurul.pk
    assert (secilen.status, secilen.start_date, secilen.votes) == (
        MembershipStatus.SECILDI,
        o.SECIM_GUNU,
        41,
    )
    assert OrganMembership.objects.count() == 1
    # Genel kurul kanalında kayıt doğrudan seçilmiş açılamaz; seçilmiş yeniden seçilemez.
    with pytest.raises(ValueError, match="genel kurula bağlanır"):
        uyelikler.assign_membership(
            term=donem,
            person=o.kisi(),
            organ="YK",
            seat_type="ASIL",
            elected_by="GENEL_KURUL",
            start_date=date(2026, 10, 15),
        )
    with pytest.raises(ValueError, match="Yalnız aday"):
        uyelikler.elect_membership(secilen)
    durumlar = list(
        AuditTrail.objects.filter(model="oab.OrganMembership", object_id=str(aday.pk))
        .order_by("seq")
        .values_list("action", flat=True)
    )
    assert durumlar[0] == "OLUSTUR" and "DURUM" in durumlar


def test_secilme_gunu_genel_kurulun_yerel_gunudur() -> None:
    """Gün verilmezse seçilme günü genel kurulun birinci toplantısının İstanbul'daki günüdür: UTC
    14.10.2026 22.30, yerelde 15.10.2026 01.30'dur (UTC günü ya da bugün değil)."""
    donem = o.donem()
    kurul = o.olaganustu_genel_kurul(donem)
    GeneralAssembly.objects.filter(pk=kurul.pk).update(
        first_meeting_at=datetime(2026, 10, 14, 22, 30, tzinfo=UTC)
    )
    aday = o.yk_adayi(donem, o.kisi(external_yk_terms=0), kurul)
    secilen = uyelikler.elect_membership(aday)
    assert secilen.start_date == date(2026, 10, 15)


# ============================================================ 6. adım: görev bölümü (md. 12/3)


def _toplanti_satirlari(toplanti: BoardMeeting, kural_id: str) -> list[ComplianceItem]:
    return list(
        ComplianceItem.objects.filter(
            subject_type="oab.BoardMeeting", subject_id=str(toplanti.pk), rule_id=kural_id
        )
    )


@pytest.mark.kural_davranis(f"{YK}.gorev_bolumu_gun")
def test_gorev_bolumu_7_gun_uyarisiz() -> None:
    """Seçimden sonra bir hafta (md. 12/3; yorum KE-12: izleyen 7 takvim günü): 7. gün uyarısız."""
    donem = o.donem()
    uyeler = o.yk_kurulu(donem)  # seçilme günü 15.10.2026
    yedinci = o.yk_gorev_bolumu(donem, {"SEKRETER": uyeler[0]}, gun=date(2026, 10, 22))
    assert not _toplanti_satirlari(yedinci.toplanti, f"{YK}.gorev_bolumu_gun")


@pytest.mark.kural_davranis(f"{YK}.gorev_bolumu_gun")
def test_gorev_bolumu_8_gun_uyari() -> None:
    """Kurulun ilk görev bölümü 8. gündeyse gerekçesiz reddedilir (işlem geri alınır), gerekçeyle
    kaydedilir. Sınırın öteki yanı ayrı kurulumdadır: önceki görev bölümü süreyi kapatır."""
    donem = o.donem()
    uyeler = o.yk_kurulu(donem)
    with pytest.raises(GerekceGerekli) as hata:
        o.yk_gorev_bolumu(donem, {"MUHASIP": uyeler[1]}, gun=date(2026, 10, 23))
    assert "8 gün" in str(hata.value.detail) and "md. 12/3" in str(hata.value.detail)
    assert not BoardMeeting.objects.exists()  # toplantı da geri alındı
    assert OrganMembership.objects.get(pk=uyeler[1].pk).role == "UYE"
    sekizinci = o.yk_gorev_bolumu(
        donem, {"MUHASIP": uyeler[1]}, gun=date(2026, 10, 23), gerekce="Uydurma gerekçe."
    )
    (satir,) = _toplanti_satirlari(sekizinci.toplanti, f"{YK}.gorev_bolumu_gun")
    assert satir.kind == ComplianceKind.SAPMA and satir.justification_group is not None


def _yedegi_cagrilmis_kurul(donem: Any) -> list[OrganMembership]:
    """Bir asıl 01.11.2026'da istifa eder, birinci yedek 02.11.2026'da çağrılır (karar bağı
    yok: gerekçeyle)."""
    uyeler = o.yk_kurulu(donem, yedek=1)
    uyelik_gecisleri.uyeligi_dusur(uyeler[0], drop_kind="ISTIFA", end_date=date(2026, 11, 1))
    uyelik_gecisleri.yedek_cagir(
        uyeler[5],
        organ="YK",
        promoted_on=date(2026, 11, 2),
        gerekce=uyum.Gerekce(metin="Uydurma: karar defteri ekranı F3'te."),
    )
    return uyeler


@pytest.mark.kural_davranis(f"{YK}.gorev_bolumu_gun")
@pytest.mark.parametrize(("gun", "uyari"), [(date(2026, 11, 9), False), (date(2026, 11, 10), True)])
def test_yedek_cagrisindan_sonra_7_gun(gun: date, uyari: bool) -> None:
    """Yedeğin çağrılmasıyla oluşan yeni kurul bir hafta içinde görev dağılımı yapar (md. 12/3 2.
    cümle): süre çağrı gününden (`promoted_on`) başlar, seçilme gününden değil. 7. gün uyarısız,
    8. gün uyarı (ayrı kurulumlar: önceki görev bölümü süreyi kapatır)."""
    donem = o.donem()
    uyeler = _yedegi_cagrilmis_kurul(donem)
    if not uyari:
        sonuc = o.yk_gorev_bolumu(donem, {"BASKAN": uyeler[5]}, gun=gun)
        assert not _toplanti_satirlari(sonuc.toplanti, f"{YK}.gorev_bolumu_gun")
        return
    with pytest.raises(GerekceGerekli) as hata:
        o.yk_gorev_bolumu(donem, {"BASKAN": uyeler[5]}, gun=gun)
    assert "8 gün" in str(hata.value.detail)


@pytest.mark.kural_davranis(f"{YK}.gorev_bolumu_gun")
def test_bilesim_degismeden_gorev_degisimi_sureye_bagli_degil(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """md. 12/3 süreyi yalnız seçimden ve yedek çağrısından sonraki görev bölümüne koyar: kurulun
    bileşimi değişmeden yapılan dönem içi görev değişimi gerekçe istemez, süre satırı açmaz."""
    o.bugunu_sabitle(monkeypatch, date(2027, 6, 1))
    donem = o.donem()
    uyeler = o.yk_kurulu(donem)  # 15.10.2026
    o.yk_gorev_bolumu(donem, {"BASKAN": uyeler[0]}, gun=date(2026, 10, 20))
    degisim = o.yk_gorev_bolumu(donem, {"BASKAN": uyeler[1]}, gun=date(2027, 1, 15))
    assert not _toplanti_satirlari(degisim.toplanti, f"{YK}.gorev_bolumu_gun")
    assert not ComplianceItem.objects.filter(rule_id=f"{YK}.gorev_bolumu_gun").exists()
    # Yedek çağrısıyla bileşim değişince süre yeniden başlar (çağrıdan önceki görev bölümü saymaz).
    uyelik_gecisleri.uyeligi_dusur(uyeler[2], drop_kind="ISTIFA", end_date=date(2027, 2, 1))
    yedek = o.secilmis(donem, seat_type=SeatType.YEDEK, seat_order=1)
    uyelik_gecisleri.yedek_cagir(
        yedek, organ="YK", promoted_on=date(2027, 2, 2), gerekce=uyum.Gerekce(metin="Uydurma.")
    )
    with pytest.raises(GerekceGerekli):
        o.yk_gorev_bolumu(donem, {"SEKRETER": yedek}, gun=date(2027, 2, 10))


@pytest.mark.kural_davranis(f"{YK}.gorevler")
def test_baskansiz_gorev_bolumu_yazilir_kadroda_eksik() -> None:
    """Başkansız görev bölümü yazılır (engel yok, gerekçe istemez); görevdeki asıllar arasında başkan
    yoksa kadro okumasında eksiktir: atıf md. 12/3, uyum satırı açılmaz, uç `kadro_uyarilari`'nda
    `eksik` durumuyla döner. Başkan seçilince kalkar (plan F1c 6. adım notları)."""
    donem = o.donem()
    uyeler = o.yk_kurulu(donem)
    yol = f"/api/v1/oab/terms/{donem.pk}/roster/YK/"

    def eksikler() -> list[tuple[str, str]]:
        return [
            (s["metin"], s["atif"])
            for s in APIClient().get(yol).json()["kadro_uyarilari"]
            if s["durum"] == "eksik"
        ]

    beklenen = [(f"{uyelikler.BASKAN_YOK['YK'].rstrip('.')} (md. 12/3).", "md. 12/3")]
    assert eksikler() == beklenen  # görev bölümü henüz yapılmadı
    sonuc = o.yk_gorev_bolumu(
        donem, {"MUHASIP": uyeler[1], "SEKRETER": uyeler[2]}, gun=date(2026, 10, 16)
    )
    assert sonuc.karar.status == "TASLAK"
    assert eksikler() == beklenen
    assert not ComplianceItem.objects.filter(rule_id=f"{YK}.gorevler").exists()
    o.yk_gorev_bolumu(donem, {"BASKAN": uyeler[0]}, gun=date(2026, 10, 20))
    assert eksikler() == []


@pytest.mark.kural_davranis(f"{YK}.gorev_bolumu_gun")
def test_gorev_bolumu_kurul_olusmadan_once_olamaz() -> None:
    """Görev bölümü görevdeki asılların seçilme ya da yedekten çağrı gününden önce olamaz (sert, tarih
    sırası)."""
    donem = o.donem()
    uyeler = o.yk_kurulu(donem)  # 15.10.2026
    with pytest.raises(ValueError, match="yedekten çağrıldığı günden önce"):
        o.yk_gorev_bolumu(donem, {"BASKAN": uyeler[0]}, gun=date(2026, 10, 14))
    assert not BoardMeeting.objects.exists()


@pytest.mark.kural_davranis(f"{YK}.gorev_bolumu_gun")
def test_gorev_bolumu_ucu_gerekce_akisi() -> None:
    """Uçtan gerekçe akışı: 8. günde gerekçesiz istek 400 `gerekce_gerekli` (kayıt yok), gerekçeyle
    201; toplantı `YAPILDI`, karar `TASLAK`, görev yazılı. Kaydı sekreter yazar (tasarım §7.2)."""
    donem = o.donem()
    uyeler = o.yk_kurulu(donem)
    govde = {
        "held_at": "2026-10-23T15:00:00+03:00",
        "sekreter": uyeler[0].pk,
        "katilim": [
            {"membership": u.pk, "present": i != 4, "excused": i == 4} for i, u in enumerate(uyeler)
        ],
    }
    yol = f"/api/v1/oab/terms/{donem.pk}/duty-assignment/yk/"
    with o.rol_olarak(AccountRole.SEKRETER):
        istemci = APIClient()
        ret = istemci.post(yol, govde, format="json")
        assert ret.status_code == 400, ret.content
        assert ret.json()["code"] == "gerekce_gerekli"
        assert not BoardMeeting.objects.exists()
        kabul = istemci.post(yol, {**govde, "gerekce": "Uydurma gerekçe."}, format="json")
    assert kabul.status_code == 201, kabul.content
    veri = kabul.json()
    assert veri["karar_durumu"] == DecisionStatus.TASLAK
    assert [u["role"] for u in veri["uyelikler"]] == ["SEKRETER"]
    toplanti = BoardMeeting.objects.get(pk=veri["toplanti"])
    assert (toplanti.kind, toplanti.status) == (MeetingKind.GOREV_BOLUMU, "YAPILDI")
    assert toplanti.attendances.count() == 5
    assert _toplanti_satirlari(toplanti, f"{YK}.gorev_bolumu_gun")[0].kind == ComplianceKind.SAPMA
    # Sekreter seçildi: uç artık yalnız sekreterindir (tasarım §7.2 "Kim"); başkan hiç yazmaz.
    for rol in (AccountRole.YONETICI, AccountRole.BASKAN):
        with o.rol_olarak(rol):
            assert APIClient().post(yol, govde, format="json").status_code == 403


@pytest.mark.kural_davranis(f"{YK}.gorevler")
def test_gorev_bolumu_dort_gorev_tekil_ve_gorev_degisimi() -> None:
    """Dört görev görevdeki asıllar arasında tekildir: görevi yeni üye alınca önceki sahibi üye olur
    (dönem içi görev değişimi); bir üyeye iki görev ve yedeğe görev verilmez."""
    donem = o.donem()
    uyeler = o.yk_kurulu(donem, yedek=1)
    gun = date(2026, 10, 20)
    o.yk_gorev_bolumu(
        donem,
        {
            "BASKAN": uyeler[0],
            "BASKAN_YARDIMCISI": uyeler[1],
            "MUHASIP": uyeler[2],
            "SEKRETER": uyeler[3],
        },
        gun=gun,
    )
    o.yk_gorev_bolumu(donem, {"BASKAN": uyeler[4]}, gun=gun)
    gorevler = {u.pk: u.role for u in selectors.gorevdeki_asillar(donem, "YK")}
    assert gorevler[uyeler[0].pk] == "UYE" and gorevler[uyeler[4].pk] == "BASKAN"
    assert sorted(r for r in gorevler.values() if r != "UYE") == [
        "BASKAN",
        "BASKAN_YARDIMCISI",
        "MUHASIP",
        "SEKRETER",
    ]
    with pytest.raises(ValueError, match="tek görev"):
        o.yk_gorev_bolumu(donem, {"BASKAN": uyeler[1], "MUHASIP": uyeler[1]}, gun=gun)
    with pytest.raises(ValueError, match="yalnız asıl"):
        o.yk_gorev_bolumu(donem, {"MUHASIP": uyeler[5]}, gun=gun)
    with pytest.raises(ValueError, match="görev bölümünde verilmez"):
        o.yk_gorev_bolumu(donem, {"KATIP": uyeler[1]}, gun=gun)
    # Katılım görevdeki her asıl için zorunludur (tasarım §7.2 `YAPILDI` [S]).
    with o.rol_olarak(AccountRole.SEKRETER), pytest.raises(ValueError, match="katılım satırı"):
        gorev_bolumu.yk_gorev_bolumu(
            term=donem, held_at=o.saat(gun), gorevler={"MUHASIP": uyeler[1]}, katilim=[]
        )


def _baskan_satirlari(donem: Any) -> dict[str, set[tuple[int, str]]]:
    return {
        temsil: {
            (s.person_id, s.status)
            for s in OrganMembership.objects.filter(
                term=donem, organ="TEMSILCI", representation=temsil
            )
        }
        for temsil in temsilciler.BASKANIN_KOMISYONLARI
    }


@pytest.mark.kural_davranis(f"{YK}.gorevler")
def test_baskan_kendiliginden_komisyon_satirlarini_alir() -> None:
    """Görev bölümünün başkanı taşımacı, muhammen bedel ve kiralama komisyonlarına kendiliğinden
    yazılır; başkanlığı bırakanın bu satırları düşer (E03 "başkanın adı kendiliğinden")."""
    donem = o.donem()
    uyeler = o.yk_kurulu(donem)
    o.yk_gorev_bolumu(donem, {"BASKAN": uyeler[0]}, gun=date(2026, 10, 20))
    o.yk_gorev_bolumu(donem, {"BASKAN": uyeler[1]}, gun=date(2026, 10, 21))
    for temsil in temsilciler.BASKANIN_KOMISYONLARI:
        satirlar = OrganMembership.objects.filter(
            term=donem, organ="TEMSILCI", representation=temsil
        )
        assert {(s.person_id, s.status) for s in satirlar} == {
            (uyeler[0].person_id, MembershipStatus.DUSTU),
            (uyeler[1].person_id, MembershipStatus.SECILDI),
        }


@pytest.mark.kural_davranis("temsilci.tasimaci_tespit_komisyonu")
@pytest.mark.parametrize(
    "eski_baskanin_gorevi",
    [
        pytest.param("MUHASIP", id="baska_goreve_gecis"),
        pytest.param("BASKAN_YARDIMCISI", id="takas"),
    ],
)
def test_baskanligi_birakip_baska_gorev_alanin_satirlari_duser(eski_baskanin_gorevi: str) -> None:
    """Başkanlığı bırakan önceki başkan aynı görev bölümünde başka görev alsa da kendiliğinden
    satırları düşer; her komisyonda tek başkan satırı kalır, çizelge uygundur (E03)."""
    donem = o.donem()
    uyeler = o.yk_kurulu(donem)
    o.yk_gorev_bolumu(
        donem, {"BASKAN": uyeler[0], "BASKAN_YARDIMCISI": uyeler[1]}, gun=date(2026, 10, 20)
    )
    o.yk_gorev_bolumu(
        donem, {"BASKAN": uyeler[1], eski_baskanin_gorevi: uyeler[0]}, gun=date(2026, 10, 21)
    )
    for satirlar in _baskan_satirlari(donem).values():
        assert satirlar == {
            (uyeler[0].person_id, MembershipStatus.DUSTU),
            (uyeler[1].person_id, MembershipStatus.SECILDI),
        }
    cizelge = {
        s.representation: s for s in temsilciler.temsilci_cizelgesi(donem, tarih=date(2026, 10, 21))
    }
    for temsil in temsilciler.BASKANIN_KOMISYONLARI:
        assert cizelge[temsil].durum == "uygun"


@pytest.mark.kural_davranis("temsilci.muhammen_bedel_komisyonu")
def test_baska_gorevi_birakanin_elle_satiri_dusmez() -> None:
    """Yalnız başkanlığı bırakanın satırları düşer: muhasipliği bırakanın gerekçeyle elle girilmiş
    komisyon satırı görev bölümünde kendiliğinden düşmez (kayıt bilinçsiz geçiş görmez)."""
    donem = o.donem()
    uyeler = o.yk_kurulu(donem)
    o.yk_gorev_bolumu(donem, {"BASKAN": uyeler[0], "MUHASIP": uyeler[2]}, gun=date(2026, 10, 20))
    elle = temsilciler.temsilci_ekle(
        term=donem,
        person=uyeler[2].person,
        representation="MUHAMMEN_BEDEL_KOMISYONU",
        start_date=date(2026, 10, 20),
        gerekce=uyum.Gerekce(metin="Uydurma: başkan izinli."),
    )
    o.yk_gorev_bolumu(donem, {"BASKAN": uyeler[0], "MUHASIP": uyeler[3]}, gun=date(2026, 10, 21))
    assert OrganMembership.objects.get(pk=elle.pk).status == MembershipStatus.SECILDI


@pytest.mark.kural_davranis("temsilci.kiralama_ihale_komisyonu")
def test_baskan_duserse_satirlari_duser_yeni_baskan_tek_kalir() -> None:
    """Başkanlık kaydı düşünce (istifa) kendiliğinden satırları aynı işlemde düşer (`DIGER`, düşme
    günüyle); yedek çağrılır, yeni başkan atanır: her komisyonda tek seçilmiş satır yeni başkanındır."""
    donem = o.donem()
    uyeler = o.yk_kurulu(donem, yedek=1)
    o.yk_gorev_bolumu(donem, {"BASKAN": uyeler[0]}, gun=date(2026, 10, 20))
    uyelik_gecisleri.uyeligi_dusur(uyeler[0], drop_kind="ISTIFA", end_date=date(2026, 11, 1))
    dusenler = OrganMembership.objects.filter(
        term=donem, organ="TEMSILCI", person_id=uyeler[0].person_id
    )
    assert {(s.status, s.drop_kind, s.end_date) for s in dusenler} == {
        (MembershipStatus.DUSTU, "DIGER", date(2026, 11, 1))
    }
    uyelik_gecisleri.yedek_cagir(
        uyeler[5], organ="YK", promoted_on=date(2026, 11, 2), gerekce=uyum.Gerekce(metin="Uydurma.")
    )
    o.yk_gorev_bolumu(donem, {"BASKAN": uyeler[1]}, gun=date(2026, 11, 5))
    for satirlar in _baskan_satirlari(donem).values():
        assert satirlar == {
            (uyeler[0].person_id, MembershipStatus.DUSTU),
            (uyeler[1].person_id, MembershipStatus.SECILDI),
        }


@pytest.mark.kural_davranis("temsilci.tasimaci_tespit_komisyonu")
def test_baskan_iptal_edilirse_satirlari_iptal_olur() -> None:
    """Başkanlık kaydı yanlış kayıt diye iptal edilirse kendiliğinden satırları da iptal olur (hiç
    olmamış sayılır); md. 7/2 ertelemesinde başkan görevde kalır, satırlar seçilmiş kalır."""
    donem = o.donem()
    uyeler = o.yk_kurulu(donem)
    o.yk_gorev_bolumu(donem, {"BASKAN": uyeler[0]}, gun=date(2026, 10, 20))
    uyelik_gecisleri.uyeligi_iptal_et(uyeler[0], cancel_reason="Uydurma yanlış kayıt.")
    for satirlar in _baskan_satirlari(donem).values():
        assert satirlar == {(uyeler[0].person_id, MembershipStatus.IPTAL)}
    # md. 7/2: dört asıl kalmış kurulda öğrencisi ayrılan başkanın düşmesi ertelenir.
    o.yk_gorev_bolumu(donem, {"BASKAN": uyeler[1]}, gun=date(2026, 10, 21))
    uyelik_gecisleri.uyeligi_dusur(uyeler[1], drop_kind="OGRENCI_AYRILDI", ertele=True)
    for satirlar in _baskan_satirlari(donem).values():
        assert (uyeler[1].person_id, MembershipStatus.SECILDI) in satirlar


# ============================================================ görev süresi (md. 12/2)


def _sure_uyarilari(donem: Any, organ: str, gun: date) -> list[str]:
    return [
        s["atif"]
        for s in uyelikler.kadro_uyarilari(donem, organ, tarih=gun)
        if "görev süresi" in s["mesaj"]
    ]


@pytest.mark.kural_davranis(f"{YK}.gorev_suresi_yil")
def test_gorev_suresi_bitiminde_uyari() -> None:
    """Görev süresi bir yıldır, son genel kuruldan (dönemin başı 10.10.2026) sayılır: 09.10.2027
    uyarısız, yıl dönümü 10.10.2027 uyarı (kadro okuması; gerekçe istemez)."""
    donem = o.donem()
    o.yk_kurulu(donem)
    assert _sure_uyarilari(donem, "YK", date(2027, 10, 9)) == []
    assert _sure_uyarilari(donem, "YK", date(2027, 10, 10)) == ["md. 12/2"]


# ============================================================ yedek çağrısı (md. 13/6)


def _yedek_karari(donem: Any, *, durum: str = DecisionStatus.KABUL_EDILDI) -> Any:
    """Yedek çağırma kararı. Kabulün akışı `test_kararlar`dadır; burada durum ORM'le yazılır."""
    toplanti = kurullar.toplanti_olustur(donem=donem, organ="YK", kind=MeetingKind.OLAGANUSTU)
    karar = kurullar.karar_taslagi_olustur(toplanti, kind=DecisionKind.YEDEK_CAGIRMA)
    if durum == DecisionStatus.IPTAL:
        return kurullar.karar_durumu_yaz(karar, DecisionStatus.IPTAL)
    BoardDecision.objects.filter(pk=karar.pk).update(status=durum)
    return BoardDecision.objects.get(pk=karar.pk)


@pytest.mark.kural_davranis(f"{YK}.yedek_cagirma")
def test_yedek_oy_sirasi_alani() -> None:
    """Yedek sırası (aldığı oy sırası) yalnız yedekte verilir; bekleyen yedekler sırayla listelenir."""
    donem = o.donem()
    asil = o.secilmis(donem)
    ikinci = o.secilmis(donem, seat_type=SeatType.YEDEK, seat_order=2)
    birinci = o.secilmis(donem, seat_type=SeatType.YEDEK, seat_order=1)
    assert [y.pk for y in selectors.bekleyen_yedekler(donem, "YK")] == [birinci.pk, ikinci.pk]
    with pytest.raises(ValueError, match="yalnız yedek"):
        uyelikler.update_membership(asil, seat_order=1)


@pytest.mark.kural_davranis(f"{YK}.yedek_cagirma")
def test_yedek_oy_sirasiyla_cagrilir() -> None:
    """Sıradaki yedek kararla çağrılınca uyarı yoktur; kayıt aynıdır, koltuğu yedek kalır,
    `promoted_on` çağrıyı gösterir ve görevdeki asıllara girer."""
    donem = o.donem()
    uyeler = o.yk_kurulu(donem, asil=4, yedek=2)
    karar = _yedek_karari(donem)
    cagrilan = uyelik_gecisleri.yedek_cagir(
        uyeler[4], organ="YK", promoted_on=date(2026, 11, 2), karar=karar
    )
    assert (cagrilan.pk, cagrilan.seat_type) == (uyeler[4].pk, SeatType.YEDEK)
    assert cagrilan.promoted_on == date(2026, 11, 2)
    assert cagrilan.promoted_by_decision_id == karar.pk
    assert uyeler[4].pk in {u.pk for u in selectors.gorevdeki_asillar(donem, "YK")}
    assert _satirlar(cagrilan, f"{YK}.yedek_cagirma") == []
    with pytest.raises(ValueError, match="çağrılmamış yedek"):
        uyelik_gecisleri.yedek_cagir(uyeler[4], organ="YK", karar=karar)


@pytest.mark.kural_davranis(f"{YK}.yedek_cagirma")
def test_sira_disi_cagri_gerekce_ister() -> None:
    """Sıradakinin atlanması (yedeğin çekilmesi vb.) uyarı + gerekçedir (md. 13/6)."""
    donem = o.donem()
    uyeler = o.yk_kurulu(donem, asil=4, yedek=2)
    karar = _yedek_karari(donem)
    with pytest.raises(GerekceGerekli) as hata:
        uyelik_gecisleri.yedek_cagir(uyeler[5], organ="YK", karar=karar)
    assert "sıra dışı" in str(hata.value.detail) and "md. 13/6" in str(hata.value.detail)
    assert OrganMembership.objects.get(pk=uyeler[5].pk).promoted_on is None
    cagrilan = uyelik_gecisleri.yedek_cagir(
        uyeler[5], organ="YK", karar=karar, gerekce=uyum.Gerekce(metin="Birinci yedek çekildi.")
    )
    (satir,) = _satirlar(cagrilan, f"{YK}.yedek_cagirma")
    assert satir.kind == ComplianceKind.SAPMA and satir.justification_group is not None


@pytest.mark.kural_davranis(f"{YK}.yedek_cagirma")
def test_karar_bagi_yoksa_uyari_ve_bag_dogrulanir() -> None:
    """Karar bağı yoksa uyarı + gerekçedir (plan F3 U34; Yönetmelik hükmü değildir):
    ileti md. 13/6 atfı taşımaz, sıra doğruyken md. 13/6 satırı yazılmaz, gerekçe atıfsız akış
    satırındadır. Bağlanan karar yedek çağırma kararı, toplantısı yönetim kurulu toplantısı, dönemi
    yedeğin dönemi olmalı ve kabul edilmiş olmalıdır (sert, hesap bütünlüğü)."""
    donem = o.donem()
    uyeler = o.yk_kurulu(donem, asil=4, yedek=2)
    with pytest.raises(GerekceGerekli) as hata:
        uyelik_gecisleri.yedek_cagir(uyeler[4], organ="YK")
    assert "kararına bağlanmadı" in str(hata.value.detail)
    assert "md." not in str(hata.value.detail)
    toplanti = kurullar.toplanti_olustur(donem=donem, organ="YK", kind=MeetingKind.GOREV_BOLUMU)
    gorev_karari = kurullar.karar_taslagi_olustur(toplanti, kind=DecisionKind.GOREV_BOLUMU)
    with pytest.raises(ValueError, match="yedek çağırma kararı olmalıdır"):
        uyelik_gecisleri.yedek_cagir(uyeler[4], organ="YK", karar=gorev_karari)
    with pytest.raises(ValueError, match="bu kurulun yedeği"):
        uyelik_gecisleri.yedek_cagir(uyeler[4], organ="DK", karar=_yedek_karari(donem))
    # Başka birlik döneminin kararı bağlanamaz (geçmiş dönem ORM'le; kapanmış dönem yazılmaz).
    (gecmis,) = o.gecmis_secilmeler(o.kisi())
    baska_donem_karari = _yedek_karari(donem)
    BoardMeeting.objects.filter(pk=baska_donem_karari.meeting_id).update(term=gecmis.term)
    with pytest.raises(ValueError, match="birlik döneminin kararı"):
        uyelik_gecisleri.yedek_cagir(uyeler[4], organ="YK", karar=baska_donem_karari)
    cagrilan = uyelik_gecisleri.yedek_cagir(
        uyeler[4], organ="YK", gerekce=uyum.Gerekce(metin="Uydurma: karar henüz alınmadı.")
    )
    assert _satirlar(cagrilan, f"{YK}.yedek_cagirma") == []
    (satir,) = _satirlar(cagrilan, uyelik_gecisleri.KARARSIZ_CAGRI_AKISI)
    assert satir.kind == ComplianceKind.SAPMA and satir.justification_group is not None
    assert "kararına bağlanmadı" in satir.message and "md." not in satir.message
    assert (satir.rule_package, satir.rev) == ("", None)


@pytest.mark.kural_davranis(f"{YK}.yedek_cagirma")
@pytest.mark.parametrize("durum", [DecisionStatus.TASLAK, DecisionStatus.IPTAL])
def test_kabul_edilmemis_karar_baglanamaz(durum: str) -> None:
    """Bağlanan karar kabul edilmiş olmalıdır (tasarım §7.2 "Notlar"): taslak ya da iptal edilmiş
    karar bağlanamaz, karar bağı yokluğu uyarısını susturamaz (sert, hesap bütünlüğü)."""
    donem = o.donem()
    uyeler = o.yk_kurulu(donem, asil=4, yedek=1)
    with pytest.raises(ValueError, match="kabul edilmiş olmalı"):
        uyelik_gecisleri.yedek_cagir(uyeler[4], organ="YK", karar=_yedek_karari(donem, durum=durum))
    assert OrganMembership.objects.get(pk=uyeler[4].pk).promoted_on is None


@pytest.mark.kural_davranis(f"{YK}.yedek_cagirma")
def test_sira_disi_ve_kararsiz_cagri_iki_ayri_satir() -> None:
    """Sıra dışı ve kararsız çağrıda iki denetim sırayla koşar: md. 13/6 satırı yalnız sıradandır,
    karar bağı yokluğu ayrı akış satırıdır; ikisi aynı gerekçeyle kaydedilir."""
    donem = o.donem()
    uyeler = o.yk_kurulu(donem, asil=4, yedek=2)
    with pytest.raises(GerekceGerekli) as hata:
        uyelik_gecisleri.yedek_cagir(uyeler[5], organ="YK")
    assert "sıra dışı" in str(hata.value.detail) and "md. 13/6" in str(hata.value.detail)
    cagrilan = uyelik_gecisleri.yedek_cagir(
        uyeler[5], organ="YK", gerekce=uyum.Gerekce(metin="Uydurma: birinci yedek çekildi.")
    )
    (sira,) = _satirlar(cagrilan, f"{YK}.yedek_cagirma")
    assert "sıra dışı" in sira.message and "kararına" not in sira.message
    (akis,) = _satirlar(cagrilan, uyelik_gecisleri.KARARSIZ_CAGRI_AKISI)
    assert akis.kind == ComplianceKind.SAPMA


def test_cagri_gunu_secimden_once_olamaz() -> None:
    """Yedeğin çağrı günü seçildiği günden önce olamaz (sert, tarih sırası)."""
    donem = o.donem()
    uyeler = o.yk_kurulu(donem, asil=4, yedek=1)
    with pytest.raises(ValueError, match="seçildiği günden önce"):
        uyelik_gecisleri.yedek_cagir(
            uyeler[4], organ="YK", promoted_on=date(2026, 10, 14), karar=_yedek_karari(donem)
        )


@pytest.mark.kural_davranis(f"{YK}.yedek_cagirma")
def test_yedek_sirasi_girilmemisse_tamamlanacak() -> None:
    """Bekleyen yedeklerden birinin sırası girilmemişse sıra eksiktir (gerekçe istemez, R5)."""
    donem = o.donem()
    o.yk_kurulu(donem, asil=4)
    yedek = o.secilmis(donem, seat_type=SeatType.YEDEK)
    cagrilan = uyelik_gecisleri.yedek_cagir(yedek, organ="YK", karar=_yedek_karari(donem))
    (satir,) = _satirlar(cagrilan, f"{YK}.yedek_cagirma")
    assert satir.kind == ComplianceKind.EKSIK


# ============================================================ düşme ve md. 7/2


@pytest.mark.kural_davranis("uyelik.ayrilan_veli_devam")
@pytest.mark.parametrize("tur", ["veli", "kursiyer"])
def test_yk_4_altina_duserse_ayrilan_uye_devam_onerisi(tur: str) -> None:
    """Öğrencisi ayrılan velinin (eğitimini tamamlayan kursiyerin) üyeliği, kurul toplantı yeter
    sayısının (4) altına düşecekse olağanüstü genel kurula kadar sürer (md. 7/2): düşürme gerekçe
    ister, erteleme işaretlenir. Beş asıllı kurulda dört kalır: gerekçesiz düşer."""
    donem = o.donem()
    kisi = (
        o.kisi(kind=PersonKind.KURSIYER, is_parent=False, adult_declared=True)
        if tur == "kursiyer"
        else o.kisi()
    )
    ayrilan = o.secilmis(donem, kisi)
    o.yk_kurulu(donem, asil=3)
    with pytest.raises(GerekceGerekli) as hata:
        uyelik_gecisleri.uyeligi_dusur(ayrilan, drop_kind="OGRENCI_AYRILDI")
    assert "olağanüstü genel kurula kadar" in str(hata.value.detail)
    assert "md. 7/2" in str(hata.value.detail)
    ertelenen = uyelik_gecisleri.uyeligi_dusur(ayrilan, drop_kind="OGRENCI_AYRILDI", ertele=True)
    assert (ertelenen.status, ertelenen.retained_until_assembly) == (MembershipStatus.SECILDI, True)
    assert _satirlar(ertelenen, "uyelik.ayrilan_veli_devam") == []
    dusen = uyelik_gecisleri.uyeligi_dusur(
        ayrilan, drop_kind="OGRENCI_AYRILDI", gerekce=uyum.Gerekce(metin="Uydurma gerekçe.")
    )
    assert dusen.status == MembershipStatus.DUSTU
    (satir,) = _satirlar(dusen, "uyelik.ayrilan_veli_devam")
    assert satir.kind == ComplianceKind.SAPMA
    # Beş asıllı kurulda düşen veliyle dört asıl kalır: istisna yok, gerekçesiz düşer.
    yeterli = o.secilmis(donem)
    o.yk_kurulu(donem, asil=1)
    assert uyelik_gecisleri.uyeligi_dusur(yeterli, drop_kind="OGRENCI_AYRILDI").status == (
        MembershipStatus.DUSTU
    )
    with pytest.raises(ValueError, match="md. 7/2"):
        uyelik_gecisleri.uyeligi_dusur(o.secilmis(donem), drop_kind="ISTIFA", ertele=True)


@pytest.mark.kural_davranis("uyelik.ayrilan_veli_devam")
def test_dusurme_gerekcesiz_reddedilir() -> None:
    """UYARLA (tasarım §12.A): düşmede zorunlu olan türdür (`drop_kind`), serbest gerekçe isteğe
    bağlıdır; türsüz düşme servis ve uçta reddedilir, aday düşürülmez."""
    donem = o.donem()
    uyelik = o.secilmis(donem)
    with pytest.raises(ValueError, match="Düşme türü"):
        uyelik_gecisleri.uyeligi_dusur(uyelik, drop_kind="")
    yanit = APIClient().post(f"/api/v1/oab/memberships/{uyelik.pk}/drop/", {}, format="json")
    assert yanit.status_code == 400 and "drop_kind" in yanit.json()["fields"]
    assert OrganMembership.objects.get(pk=uyelik.pk).status == MembershipStatus.SECILDI
    aday = o.yk_adayi(donem, o.kisi(), o.olaganustu_genel_kurul(donem))
    with pytest.raises(ValueError, match="Yalnız seçilmiş"):
        uyelik_gecisleri.uyeligi_dusur(aday, drop_kind="ISTIFA")


@pytest.mark.kural_davranis("uyelik.ayrilan_veli_devam")
def test_dusme_gerekcesi_kaydi() -> None:
    """Düşme gerekçesi isteğe bağlı ve şifrelidir; KVKK boşaltma kümesindedir, iz satırına ve kadro
    serileştiricisine girmez."""
    donem = o.donem()
    uyelik = o.secilmis(donem)
    dusen = uyelik_gecisleri.uyeligi_dusur(
        uyelik,
        drop_kind="ISTIFA",
        end_date=date(2026, 11, 2),
        dropped_reason="Uydurma istifa dilekçesi.",
    )
    assert (dusen.status, dusen.drop_kind, dusen.end_date) == (
        MembershipStatus.DUSTU,
        "ISTIFA",
        date(2026, 11, 2),
    )
    assert OrganMembership.objects.get(pk=uyelik.pk).dropped_reason == "Uydurma istifa dilekçesi."
    iz = AuditTrail.objects.filter(model="oab.OrganMembership", object_id=str(uyelik.pk)).last()
    assert iz is not None and iz.action == "DURUM" and "dropped_reason" not in iz.values
    yanit = APIClient().get(f"/api/v1/oab/memberships/{uyelik.pk}/")
    assert "dropped_reason" not in yanit.json()
    with pytest.raises(ValueError, match="seçilme gününden önce"):
        uyelik_gecisleri.uyeligi_dusur(
            o.secilmis(donem), drop_kind="ISTIFA", end_date=date(2026, 10, 1)
        )


# ============================================================ suç ve tek birlik engelleri


def _engelli_aday(donem: Any, dayanak: str) -> OrganMembership:
    aday = o.yk_adayi(donem, o.kisi(external_yk_terms=0), o.olaganustu_genel_kurul(donem))
    return uyelik_gecisleri.engel_yaz(
        aday,
        eligibility_bar=EligibilityBar.VAR,
        eligibility_bar_basis=dayanak,
        eligibility_bar_found_on=date(2026, 10, 14),
    )


@pytest.mark.kural_davranis(f"{YK}.tek_birlik")
def test_baska_birlikte_gorevli_isaretiyle_uyari() -> None:
    """Başka birlik yönetiminde görev işaretli adayın seçimi uyarı + gerekçedir (md. 12/4 2. cümle);
    görevdeki üyede işaret düşürme önerisidir (kayıt engellenmez)."""
    donem = o.donem()
    aday = _engelli_aday(donem, "TEK_BIRLIK_12_4")
    with pytest.raises(GerekceGerekli) as hata:
        uyelikler.elect_membership(aday, start_date=o.SECIM_GUNU)
    assert "md. 12/4" in str(hata.value.detail)
    secilen = uyelikler.elect_membership(
        aday, start_date=o.SECIM_GUNU, gerekce=uyum.Gerekce(metin="Uydurma gerekçe.")
    )
    (satir,) = _satirlar(secilen, f"{YK}.tek_birlik")
    assert satir.kind == ComplianceKind.SAPMA
    assert [oneri.tur for oneri in uyelik_gecisleri.oneriler(secilen)][0] == "DUSURME"


@pytest.mark.kural_davranis(f"{YK}.tek_birlik")
def test_tek_birlik_beyani_yoksa_mevzuat_uyarisi_yok() -> None:
    """Beyan almak okulun uygulamasıdır (KM-8): beyan günü yoksa mevzuat uyarısı ve uyum satırı
    yoktur, yalnız okul uygulaması hatırlatması (madde atfı taşımaz); beyan girilince kalkar."""
    donem = o.donem()
    aday = o.yk_adayi(donem, o.kisi(external_yk_terms=0), o.olaganustu_genel_kurul(donem))
    secilen = uyelikler.elect_membership(aday, start_date=o.SECIM_GUNU)
    assert _satirlar(secilen, f"{YK}.tek_birlik") == []
    metinler = [oneri.metin for oneri in uyelik_gecisleri.oneriler(secilen)]
    assert uyelik_gecisleri.TEK_BIRLIK_BEYANI_HATIRLATMASI in metinler
    assert not any("md." in metin for metin in metinler)
    beyanli = uyelikler.update_membership(secilen, single_birlik_declared_on=date(2026, 10, 15))
    assert uyelik_gecisleri.TEK_BIRLIK_BEYANI_HATIRLATMASI not in [
        oneri.metin for oneri in uyelik_gecisleri.oneriler(beyanli)
    ]


@pytest.mark.kural_davranis("uyelik.suc_engeli")
def test_engel_tespitinde_dusurme_onerisi_tespit_tarihiyle() -> None:
    """Görevdeki üyede engel tespiti düşürme önerisidir: tespit günüyle, `DIGER` düşme türüyle
    (tür suçu ele vermez, KVKK md. 6/1); öneri metni dayanağı söylemez. Seçimde uyarı + gerekçedir."""
    donem = o.donem()
    uye = o.secilmis(donem)
    engelli = uyelik_gecisleri.engel_yaz(
        uye,
        eligibility_bar=EligibilityBar.VAR,
        eligibility_bar_basis="SUC_12_5_14_7",
        eligibility_bar_found_on=date(2026, 11, 5),
    )
    (oneri,) = [x for x in uyelik_gecisleri.oneriler(engelli) if x.tur == "DUSURME"]
    assert (oneri.gun, oneri.drop_kind) == (date(2026, 11, 5), "DIGER")
    assert "05.11.2026" in oneri.metin and "suç" not in oneri.metin.lower()
    assert _satirlar(engelli, "uyelik.suc_engeli") == []
    dusen = uyelik_gecisleri.uyeligi_dusur(engelli, drop_kind="DIGER", end_date=oneri.gun)
    assert (dusen.status, dusen.end_date) == (MembershipStatus.DUSTU, date(2026, 11, 5))
    aday = _engelli_aday(donem, "SUC_12_5_14_7")
    with pytest.raises(GerekceGerekli) as hata:
        uyelikler.elect_membership(aday, start_date=o.SECIM_GUNU)
    assert "md. 12/5" in str(hata.value.detail)
    with pytest.raises(ValueError, match="dayanağı ve tespit günü"):
        uyelik_gecisleri.engel_yaz(o.secilmis(donem), eligibility_bar=EligibilityBar.VAR)


@pytest.mark.kural_davranis("uyelik.suc_engeli")
def test_beyansiz_uye_okul_uygulamasi_hatirlatmasi() -> None:
    """Okulun beyan uygulaması işaretlenmediyse yalnız hatırlatma: uyum satırı yok, gerekçe yok."""
    donem = o.donem()
    uye = o.secilmis(donem)
    assert uyelik_gecisleri.SUC_BEYANI_HATIRLATMASI in [
        oneri.metin for oneri in uyelik_gecisleri.oneriler(uye)
    ]
    assert not ComplianceItem.objects.filter(rule_id="uyelik.suc_engeli").exists()
    beyanli = uyelikler.update_membership(uye, eligibility_declared_on=date(2026, 10, 15))
    assert uyelik_gecisleri.SUC_BEYANI_HATIRLATMASI not in [
        oneri.metin for oneri in uyelik_gecisleri.oneriler(beyanli)
    ]


@pytest.mark.kural_davranis("uyelik.suc_engeli")
def test_beyan_yalniz_tarih() -> None:
    """Beyanın içeriği ve adli sicil verisi tutulmaz (KVKK; envanter S-20): yalnız tarih alanıdır."""
    alan = OrganMembership._meta.get_field("eligibility_declared_on")
    assert alan.get_internal_type() == "DateField"
    adlar = {f.name for f in OrganMembership._meta.get_fields()}
    assert not {a for a in adlar if "declaration" in a or a.startswith("eligibility_note")}


# ============================================================ alım komisyonu (md. 18/1)


def _alim_uyarilari(donem: Any) -> list[str]:
    return [s["atif"] for s in uyelikler.kadro_uyarilari(donem, "ALIM_KOMISYONU")]


@pytest.mark.kural_davranis("harcama.alim_komisyonu_en_az")
def test_alim_komisyonu_ucten_az_uyari() -> None:
    """Organ ekranında iki kişilik komisyon uyarıdır (gerekçe istemez; yazım engellenmez)."""
    donem = o.donem()
    for _ in range(2):
        temsilciler.alim_komisyonu_uyesi_ekle(term=donem, person=o.kisi())
    assert _alim_uyarilari(donem) == ["md. 18/1"]
    yanit = APIClient().get(f"/api/v1/oab/terms/{donem.pk}/roster/ALIM_KOMISYONU/")
    assert yanit.status_code == 200 and yanit.json()["kadro"]["asil"] == 2
    assert [u["atif"] for u in yanit.json()["kadro_uyarilari"]] == ["md. 18/1"]


@pytest.mark.kural_davranis("harcama.alim_komisyonu_en_az")
def test_uc_kisilik_alim_komisyonu_uyarisiz() -> None:
    donem = o.donem()
    for _ in range(3):
        temsilciler.alim_komisyonu_uyesi_ekle(term=donem, person=o.kisi())
    assert _alim_uyarilari(donem) == []
    kisi = OrganMembership.objects.filter(organ="ALIM_KOMISYONU").first()
    assert kisi is not None
    with pytest.raises(ValueError, match="zaten var"):
        temsilciler.alim_komisyonu_uyesi_ekle(term=donem, person=kisi.person)


# ============================================================ karar defterinin noter tasdiki (md. 23/2)

TASDIK = f"{YK}.karar_defteri_noter_tasdiki"
#: Kuralın ekran metni (paketten gelir; burada elle yazıldı). Atıf `madde`den eklenir.
TASDIK_METNI = (
    "Yönetim kurulu karar defterinin noterce tasdik edilmesi zorunludur; programa defterin noter "
    "tasdiki ve tasdik günü girilmedi."
)
TASDIK_GUNU = date(2024, 9, 2)


def _defter(makam: str = "", gun: date | None = None) -> OfficialBook:
    """Karar defteri kaydı (dönemsiz); tasdik bilgisi verilen makam ve gündür. Değerler uydurmadır."""
    return kurullar.karar_defteri_olustur(
        certified_by=makam, certified_on=gun, last_no_before_program=7, last_page_before_program=3
    )


def _tasdik_satirlari(defter: OfficialBook) -> list[ComplianceItem]:
    return list(
        ComplianceItem.objects.filter(
            subject_type="oab.OfficialBook", subject_id=str(defter.pk), rule_id=TASDIK
        ).order_by("pk")
    )


@pytest.mark.kural_davranis(TASDIK)
def test_noter_tasdiki_ve_gunu_girilmis_karar_defteri_uyarisiz() -> None:
    """Sapma yokken uyarısız: noter tasdiki ve günü girilmiş defter `uygun`dur, satır açılmaz."""
    donem = o.donem()
    defter = _defter(BookCertifier.NOTER, TASDIK_GUNU)
    sonuc = kurullar.tasdik_denetimi(defter, donem=donem)
    assert sonuc.sonuc["durum"] == "uygun" and sonuc.satir is None
    assert _tasdik_satirlari(defter) == []


@pytest.mark.kural_davranis(TASDIK)
@pytest.mark.parametrize(
    ("makam", "gun"),
    [
        pytest.param("", None, id="tasdik-bilgisi-yok"),
        pytest.param(BookCertifier.NOTER, None, id="tasdik-gunu-yok"),
        pytest.param(BookCertifier.IL_ILCE_MEM, TASDIK_GUNU, id="il-ilce-mem-tasdiki"),
    ],
)
def test_noter_tasdiki_yoksa_gerekcesiz_reddedilir(makam: str, gun: date | None) -> None:
    """Eksik tasdik bilgisi de sapmadır (`eksik_veri: sapma`); il/ilçe millî eğitim müdürlüğü tasdiki
    öteki defterlerindir, karar defterine yetmez (md. 23/2). Gerekçesiz geçmez; ileti atıflıdır."""
    donem = o.donem()
    defter = _defter(makam, gun)
    with pytest.raises(GerekceGerekli) as hata:
        kurullar.tasdik_denetimi(defter, donem=donem)
    assert f"{TASDIK_METNI.rstrip('.')} (md. 23/2)." in str(hata.value.detail)
    assert "Yönetmelik gereği" not in str(hata.value.detail)
    assert _tasdik_satirlari(defter) == []


@pytest.mark.kural_davranis(TASDIK)
def test_noter_tasdiki_sapmasi_gerekceyle_kaydedilir_defter_basina_bir_gerekce() -> None:
    """Gerekçeyle kaydedilir; satır kural kimliği, paket ve revizyonla izde durur. Konu defterdir,
    gerekçe defter başına birdir (O3): aynı defter yeniden denetlenince ("deftere işlendi"
    işareti) gerekçe yeniden sorulmaz; başka defter kendi gerekçesini ister."""
    donem = o.donem()
    defter = _defter(BookCertifier.IL_ILCE_MEM, TASDIK_GUNU)
    sonuc = kurullar.tasdik_denetimi(defter, donem=donem, gerekce="Uydurma gerekçe metni.")
    (satir,) = _tasdik_satirlari(defter)
    assert sonuc.satir is not None and sonuc.satir.pk == satir.pk
    assert (satir.kind, satir.rule_package, satir.rev, satir.message) == (
        ComplianceKind.SAPMA,
        "OAB-2023.12",
        paket_ortak.EN_YENI_REV,
        TASDIK_METNI,
    )
    assert satir.justification_group is not None
    assert satir.justification_group.root_cause == kurullar.tasdik_kok_nedeni(defter)
    iz = AuditTrail.objects.filter(model="oab.ComplianceItem", object_id=str(satir.pk)).first()
    assert iz is not None and iz.values["rule_id"][1] == TASDIK
    assert iz.values["rev"][1] == paket_ortak.EN_YENI_REV
    tekrar = kurullar.tasdik_denetimi(defter, donem=donem)
    assert tekrar.satir is not None and tekrar.satir.pk == satir.pk
    assert ComplianceJustification.objects.filter(rule_id=TASDIK).count() == 1
    with pytest.raises(GerekceGerekli):
        kurullar.tasdik_denetimi(_defter(), donem=donem)


@pytest.mark.kural_davranis(TASDIK)
def test_noter_tasdiki_kural_paketindedir_akis_satiri_degil() -> None:
    """Kimlik paketteki kuraldır (altın kural 1 ve 2): atıf md. 23/2, kimlik akış önekli değildir."""
    assert kurullar.TASDIK_KURALI == TASDIK
    assert not TASDIK.startswith(uyum.AKIS_ONEKI)
    sonuc = paket_denetle(TASDIK, BookCertifier.NOTER.value, tarih=TASDIK_GUNU)
    assert sonuc["durum"] == "uygun"
    for gozlenen in (BookCertifier.IL_ILCE_MEM.value, VERI_YOK):
        sonuc = paket_denetle(TASDIK, gozlenen, tarih=TASDIK_GUNU)
        assert (sonuc["durum"], sonuc["mesaj"], sonuc["atif"]) == (
            "uyari",
            TASDIK_METNI,
            "md. 23/2",
        )


# ============================================================ F2 6. adım: genel kurul seçimi ve yeni dönem
# Genel kurul ikinci toplantıda (05.11.2026) yapılır; birinci toplantı 20.10.2026'dır (plan F2 §7 U6,
# U26, U28; `genel_kurul_ortak`). Adlar UYDURMADIR.


def test_aday_ve_secilen_ayni_kayit_genel_kurul_kanalinda() -> None:
    """Tek kaynak (§12.A ilkesi AYNEN; S6 (i)) genel kurulun seçim yolunda: aday kaydı genel kurulun
    adayıdır, seçilen aynı kaydın `ADAY` → `SECILDI` geçişidir; seçilme günü genel kurulun yapıldığı
    gündür (ikinci toplantı, U6), kayıt hazırlık dönemindedir. Seçimin sonucu bir kez girilir."""
    kurul = gko.ikinci_toplantida_yapilmis_olagan()
    aday = gko.aday(kurul)
    assert (aday.status, aday.assembly_id, aday.term_id) == (
        MembershipStatus.ADAY,
        kurul.pk,
        kurul.opens_term_id,
    )
    sonuc = gko.secim(kurul, "SECIM_YK", [aday], oylar=[17])
    (secilen,) = sonuc.secilenler
    assert secilen.pk == aday.pk
    assert (secilen.status, secilen.start_date, secilen.votes) == (
        MembershipStatus.SECILDI,
        gko.IKINCI_GUN,
        17,
    )
    assert OrganMembership.objects.filter(organ="YK").count() == 1
    with pytest.raises(ValueError, match="sonucu girildi"):
        gko.secim(kurul, "SECIM_YK", [gko.aday(kurul)])


@pytest.mark.kural_davranis(f"{YK}.gorev_bolumu_gun")
@pytest.mark.parametrize(
    ("gun", "uyari"), [(date(2026, 11, 12), False), (date(2026, 11, 13), True)]
)
def test_gorev_bolumu_suresi_ikinci_toplanti_gunundan(gun: date, uyari: bool) -> None:
    """md. 12/3 "seçimden sonraki ilk hafta" (saha 8): genel kurul ikinci toplantıda yapıldıysa süre
    ikinci toplantının gününden (05.11.2026) sayılır, birinci toplantının gününden (20.10.2026) değil
    (U6). Yeni dönemin ilk görev bölümünde 7. gün uyarısız, 8. gün uyarı + gerekçe."""
    kurul = gko.ikinci_toplantida_yapilmis_olagan()
    yk, _ = gko.kurullari_sec(kurul)
    yeni = gko.tamamla_ve_onayla(kurul).yeni_donem
    if not uyari:
        o.yk_gorev_bolumu(yeni, {MembershipRole.BASKAN: yk[0]}, gun=gun)
        assert not ComplianceItem.objects.filter(rule_id=f"{YK}.gorev_bolumu_gun").exists()
        return
    with pytest.raises(GerekceGerekli) as hata:
        o.yk_gorev_bolumu(yeni, {MembershipRole.BASKAN: yk[0]}, gun=gun)
    assert "8 gün" in str(hata.value.detail)
    o.yk_gorev_bolumu(yeni, {MembershipRole.BASKAN: yk[0]}, gun=gun, gerekce="Uydurma gerekçe.")
    (satir,) = ComplianceItem.objects.filter(rule_id=f"{YK}.gorev_bolumu_gun")
    assert (satir.kind, satir.term_id) == (ComplianceKind.SAPMA, yeni.pk)


def test_yeni_donem_gorev_bolumu_eski_donem_yk_hesabini_askiya_alir() -> None:
    """U28 (tasarım §4.4.5, §7.8 "Yeni görev bölümü kaydı eski organ hesaplarını askıya alır"): dönem
    geçişinden sonra eski dönemin yönetim kurulu hesabı açık kalır (eski kurul devir-teslime dek
    görevdedir); yeni dönemin görev bölümü yazılınca aynı işlemde `ASKIDA (GOREV_BOLUMU)` olur. Hesap
    önerileri eski hesabı kapanışa, yeni görevliyi hesap açmaya önerir. Denetleme Kurulu hesabı yönetim
    kurulunun görev bölümüyle askıya alınmaz."""
    kurul = gko.ikinci_toplantida_yapilmis_olagan()
    eski_muhasip = o.devralinan(OabTerm.objects.get(assemblies=kurul), o.kisi(), role="MUHASIP")
    eski_dk = o.secilmis(OabTerm.objects.get(assemblies=kurul), organ="DK", seat_group="VELI")
    muhasip_hesabi = _hesap_ac(AccountRole.MUHASIP, eski_muhasip)
    dk_hesabi = _hesap_ac(AccountRole.DENETLEME_KURULU, eski_dk)
    yk, _ = gko.kurullari_sec(kurul)
    yeni = gko.tamamla_ve_onayla(kurul).yeni_donem
    assert Account.objects.get(pk=muhasip_hesabi.pk).status == AccountStatus.PAROLA_YENILENMELI
    assert hesap_baglari.gecersizlik_nedeni(Account.objects.get(pk=muhasip_hesabi.pk)) is None
    o.yk_gorev_bolumu(
        yeni,
        {MembershipRole.BASKAN: yk[0], MembershipRole.MUHASIP: yk[1]},
        gun=date(2026, 11, 8),
    )
    askida = Account.objects.get(pk=muhasip_hesabi.pk)
    assert (askida.status, askida.suspend_reason) == (AccountStatus.ASKIDA, "GOREV_BOLUMU")
    assert Account.objects.get(pk=dk_hesabi.pk).status == AccountStatus.PAROLA_YENILENMELI
    oneriler = hesap_baglari.hesap_onerileri()
    assert {
        "tur": "HESAP_KAPAT",
        "hesap": str(muhasip_hesabi.pk),
        "rol": "muhasip",
        "neden": "GOREV_BOLUMU",
    } in oneriler
    assert any(
        o_["tur"] == "HESAP_AC" and o_["uyelik"] == yk[1].pk and o_["rol"] == "muhasip"
        for o_ in oneriler
    )


def _yk_gorev_govdesi(
    donem: OabTerm, gorevler: dict[str, OrganMembership], gun: str
) -> dict[str, Any]:
    """Yönetim kurulu görev bölümü ucunun gövdesi: görevdeki her asıl katıldı."""
    return {
        "held_at": f"{gun}T15:00:00+03:00",
        **{alan: uyelik.pk for alan, uyelik in gorevler.items()},
        "katilim": [
            {"membership": u.pk, "present": True, "excused": False}
            for u in selectors.gorevdeki_asillar(donem, "YK")
        ],
    }


def _kadro_sekretersiz_mi(donem: OabTerm) -> bool:
    veri = APIClient().get(f"/api/v1/oab/terms/{donem.pk}/roster/YK/").json()
    return bool(veri["sekreter_gorevi_bos"])


@pytest.mark.parametrize("ilk_yazan", [AccountRole.YONETICI, AccountRole.SEKRETER])
def test_s7_yeni_donemin_ilk_gorev_bolumunu_yonetici_de_yazar(ilk_yazan: AccountRole) -> None:
    """Kullanıcı kararı S7 (a) (15.11.2026; plan F2 §9): genel kurulla açılan yeni dönemin İLK yönetim
    kurulu görev bölümünü program yöneticisi de yazar (yeni kurulun üyeleri görev bölümünden önce
    hesap alamaz, önceki dönemin sekreteri yeniden seçilmemiş olabilir); sonraki görev bölümleri yalnız
    sekreterdedir. Uçta: ilkinde program yöneticisi ve sekreter 201, ikincisinde program yöneticisi
    403, sekreter 201; öteki roller her zaman 403 (ilkinde servis kapısı da `RolYetkisiz` verir).
    Kadro okuması sekreter görevinin boş olduğunu söyler (Organlar'ın düğmesi; ölçüt 23.12.2026'dan beri
    budur, `gorev_bolumu` modül başlığı)."""
    kurul = gko.ikinci_toplantida_yapilmis_olagan()
    yk, _ = gko.kurullari_sec(kurul)
    yeni = gko.tamamla_ve_onayla(kurul).yeni_donem
    yol = f"/api/v1/oab/terms/{yeni.pk}/duty-assignment/yk/"
    ilk = _yk_gorev_govdesi(yeni, {"baskan": yk[0], "sekreter": yk[1]}, "2026-11-08")
    ikinci = _yk_gorev_govdesi(yeni, {"muhasip": yk[2]}, "2026-11-20")
    digerleri = (
        AccountRole.BASKAN,
        AccountRole.BASKAN_YARDIMCISI,
        AccountRole.MUHASIP,
        AccountRole.DENETLEME_KURULU,
        AccountRole.MUDUR,
    )
    assert selectors.yk_sekreter_gorevi_bos_mu(yeni) and _kadro_sekretersiz_mi(yeni)
    for rol in digerleri:
        with o.rol_olarak(rol):
            yanit = APIClient().post(yol, ilk, format="json")
        assert yanit.status_code == 403, (rol, yanit.content)
        # Servis kapısı uç kuralından bağımsızdır: sekreter yokken (program yöneticisi kolu ret sebebini
        # örtmez) öteki roller servisten de geçemez (`gorev_bolumu.yk_gorev_bolumu_kapisi`).
        with pytest.raises(RolYetkisiz):
            o.yk_gorev_bolumu(
                yeni, {"BASKAN": yk[0], "SEKRETER": yk[1]}, gun=date(2026, 11, 8), rol=rol
            )
    assert not BoardMeeting.objects.filter(term=yeni).exists()
    with o.rol_olarak(ilk_yazan):
        yanit = APIClient().post(yol, ilk, format="json")
    assert yanit.status_code == 201, yanit.content
    assert not selectors.yk_sekreter_gorevi_bos_mu(yeni) and not _kadro_sekretersiz_mi(yeni)
    for rol in (AccountRole.YONETICI, *digerleri):
        with o.rol_olarak(rol):
            yanit = APIClient().post(yol, ikinci, format="json")
        assert yanit.status_code == 403, (rol, yanit.content)
    assert BoardMeeting.objects.filter(term=yeni).count() == 1
    with o.rol_olarak(AccountRole.SEKRETER):
        yanit = APIClient().post(yol, ikinci, format="json")
    assert yanit.status_code == 201, yanit.content
    assert BoardMeeting.objects.filter(term=yeni).count() == 2


def test_sekreter_yokken_gecis_doneminde_yonetici_de_yazar() -> None:
    """Kullanıcı kararı 23.12.2026: ölçüt dönemin nasıl açıldığı değil, sekreter görevinin boş
    olmasıdır (`selectors.yk_sekreter_gorevi_bos_mu`). Geçiş kurulumunun döneminde de sekreter yokken
    program yöneticisi yazar; sekretersiz görev bölümünden sonra yeniden yazabilir, sekreter
    seçilince yazamaz. Servis kapısı uçtan bağımsızdır: yazarsız ya da `SISTEM` bağlamı reddedilir."""
    donem = o.donem()
    assert not selectors.yk_sekreter_gorevi_bos_mu(donem)  # üyesi girilmemiş kurul
    uyeler = o.yk_kurulu(donem)
    assert selectors.yk_sekreter_gorevi_bos_mu(donem) and _kadro_sekretersiz_mi(donem)
    yol = f"/api/v1/oab/terms/{donem.pk}/duty-assignment/yk/"
    for kim in (None, Yazar(hesap_id=None, rol=None)):
        with yazar_olarak(kim), pytest.raises(RolYetkisiz):
            gorev_bolumu.yk_gorev_bolumu(
                term=donem,
                held_at=o.saat(date(2026, 10, 16)),
                gorevler={"BASKAN": uyeler[0]},
                katilim=[
                    kurullar.KatilimSatiri(uyelik=u, present=True)
                    for u in selectors.gorevdeki_asillar(donem, "YK")
                ],
            )
    assert not BoardMeeting.objects.exists()
    for gorevler, gun in (
        ({"baskan": uyeler[0]}, "2026-10-16"),
        ({"sekreter": uyeler[1]}, "2026-10-20"),
    ):
        yanit = APIClient().post(yol, _yk_gorev_govdesi(donem, gorevler, gun), format="json")
        assert yanit.status_code == 201, yanit.content
    assert not selectors.yk_sekreter_gorevi_bos_mu(donem) and not _kadro_sekretersiz_mi(donem)
    sonraki = _yk_gorev_govdesi(donem, {"muhasip": uyeler[2]}, "2026-10-25")
    assert APIClient().post(yol, sonraki, format="json").status_code == 403
    with o.rol_olarak(AccountRole.SEKRETER):
        assert APIClient().post(yol, sonraki, format="json").status_code == 201


def test_as108_olaganustu_secimden_sonraki_ilk_gorev_bolumunu_yonetici_de_yazar() -> None:
    """Kullanıcı kararı AS-108 (a) (12.12.2026): olağanüstü genel kurul yönetim kurulunu seçince (U27,
    md. 13/8) dönem değişmez, eski üyelikler sekreterinki dahil düşer, yeni üyeler görevsiz (`UYE`)
    seçilir. Sekreter görevi boşaldığından (`selectors.yk_sekreter_gorevi_bos_mu`) program yöneticisi yeni
    kurulun görev bölümünü yazar (servis ve uç 201), kadro okuması bunu söyler. Sekreter seçilince
    yetki kapanır: sonraki görev bölümünü program yöneticisi yazamaz (403), sekreter yazar."""
    kurul = gko.ikinci_toplantida_yapilmis_olagan()
    yk, _ = gko.kurullari_sec(kurul)
    yeni = gko.tamamla_ve_onayla(kurul).yeni_donem
    o.yk_gorev_bolumu(
        yeni,
        {"BASKAN": yk[0], "SEKRETER": yk[1]},
        gun=date(2026, 11, 8),
        rol=AccountRole.YONETICI,
    )
    assert not selectors.yk_sekreter_gorevi_bos_mu(yeni)
    olaganustu = gko.olaganustu_cagir(
        gko.planla(kind="OLAGANUSTU", birinci=gko.an(date(2026, 12, 10)))
    )
    gk_servisi.ilan_et(olaganustu, kanallar=gko.kanallar(date(2026, 11, 20)))
    gk_servisi.birinci_toplanti(olaganustu, katilim=gko.katilim(gko.KATILAN))
    secilen = gko.secim(olaganustu, "SECIM_YK", [gko.aday(olaganustu) for _ in range(5)]).secilenler
    assert OabTerm.objects.get(pk=yeni.pk).status == TermStatus.ACIK
    assert OrganMembership.objects.get(pk=yk[1].pk).status == MembershipStatus.DUSTU
    assert {u.role for u in secilen} == {MembershipRole.UYE}
    assert selectors.yk_sekreter_gorevi_bos_mu(yeni) and _kadro_sekretersiz_mi(yeni)
    for rol in (AccountRole.BASKAN, AccountRole.MUHASIP, AccountRole.MUDUR):
        with pytest.raises(RolYetkisiz):
            o.yk_gorev_bolumu(
                yeni,
                {"BASKAN": secilen[0], "SEKRETER": secilen[1]},
                gun=date(2026, 12, 12),
                rol=rol,
            )
    yol = f"/api/v1/oab/terms/{yeni.pk}/duty-assignment/yk/"
    govde = _yk_gorev_govdesi(yeni, {"baskan": secilen[0], "sekreter": secilen[1]}, "2026-12-12")
    with o.rol_olarak(AccountRole.YONETICI):
        yanit = APIClient().post(yol, govde, format="json")
    assert yanit.status_code == 201, yanit.content
    assert not selectors.yk_sekreter_gorevi_bos_mu(yeni) and not _kadro_sekretersiz_mi(yeni)
    assert OrganMembership.objects.get(pk=secilen[1].pk).role == MembershipRole.SEKRETER
    ikinci = _yk_gorev_govdesi(yeni, {"muhasip": secilen[2]}, "2026-12-20")
    with o.rol_olarak(AccountRole.YONETICI):
        yanit = APIClient().post(yol, ikinci, format="json")
    assert yanit.status_code == 403, yanit.content
    with o.rol_olarak(AccountRole.SEKRETER):
        yanit = APIClient().post(yol, ikinci, format="json")
    assert yanit.status_code == 201, yanit.content
    assert BoardMeeting.objects.filter(term=yeni, kind=MeetingKind.GOREV_BOLUMU).count() == 3


def test_sekreter_dusunce_gorev_bolumunu_yonetici_de_yazar() -> None:
    """Kullanıcı kararı 23.12.2026 (AS-108'in "sekreterin düşmesi açmaz" sınırını kaldırır): dönem
    içinde sekreter düşünce hesabı askıya alınır, yenisinin hesabı görev bölümünden önce açılmaz;
    görev bölümünü program yöneticisi yazar. Sekreter seçilince yetki kapanır."""
    kurul = gko.ikinci_toplantida_yapilmis_olagan()
    yk, _ = gko.kurullari_sec(kurul)
    yeni = gko.tamamla_ve_onayla(kurul).yeni_donem
    o.yk_gorev_bolumu(
        yeni,
        {"BASKAN": yk[0], "SEKRETER": yk[1]},
        gun=date(2026, 11, 8),
        rol=AccountRole.YONETICI,
    )
    with pytest.raises(RolYetkisiz):
        o.yk_gorev_bolumu(
            yeni, {"MUHASIP": yk[2]}, gun=date(2026, 11, 15), rol=AccountRole.YONETICI
        )
    uyelik_gecisleri.uyeligi_dusur(yk[1], drop_kind=DropKind.ISTIFA, end_date=date(2026, 11, 20))
    assert selectors.yk_sekreter_gorevi_bos_mu(yeni) and _kadro_sekretersiz_mi(yeni)
    for rol in (AccountRole.BASKAN, AccountRole.MUHASIP, AccountRole.MUDUR):
        with pytest.raises(RolYetkisiz):
            o.yk_gorev_bolumu(yeni, {"SEKRETER": yk[2]}, gun=date(2026, 11, 25), rol=rol)
    o.yk_gorev_bolumu(yeni, {"SEKRETER": yk[2]}, gun=date(2026, 11, 25), rol=AccountRole.YONETICI)
    assert not selectors.yk_sekreter_gorevi_bos_mu(yeni) and not _kadro_sekretersiz_mi(yeni)


def _olaganustu_secimi(yeni: OabTerm) -> tuple[GeneralAssembly, list[OrganMembership]]:
    """Açık dönemde olağanüstü genel kurul (10.12.2026) yönetim kurulunu seçer: eski üyelikler düşer."""
    olaganustu = gko.olaganustu_cagir(
        gko.planla(kind="OLAGANUSTU", birinci=gko.an(date(2026, 12, 10)))
    )
    gk_servisi.ilan_et(olaganustu, kanallar=gko.kanallar(date(2026, 11, 20)))
    gk_servisi.birinci_toplanti(olaganustu, katilim=gko.katilim(gko.KATILAN))
    secilen = gko.secim(olaganustu, "SECIM_YK", [gko.aday(olaganustu) for _ in range(5)]).secilenler
    return GeneralAssembly.objects.get(pk=olaganustu.pk), list(secilen)


def test_as14_olaganustu_secimin_iptalinde_eski_yk_geri_gelir() -> None:
    """Kullanıcı kararı AS-14 (12.12.2026): olağanüstü genel kurulun yönetim kurulu seçimi iptal edilince
    seçilenler `IPTAL` olur ve o seçimle düşen eski üyelikler (`DUSTU (OLAGANUSTU_GK_SECIMI)`) aynı
    işlemde görevleriyle `SECILDI`'ye döner (izli; düşme alanları boşalır). Askıya alınmış hesap
    kendiliğinden açılmaz: bağı yeniden geçerli olduğundan hesap önerilerinde "askıdan çıkar" olur."""
    kurul = gko.ikinci_toplantida_yapilmis_olagan()
    yk, _ = gko.kurullari_sec(kurul)
    yeni = gko.tamamla_ve_onayla(kurul).yeni_donem
    o.yk_gorev_bolumu(
        yeni, {"BASKAN": yk[0], "SEKRETER": yk[1]}, gun=date(2026, 11, 8), rol=AccountRole.YONETICI
    )
    baskan_hesabi = _hesap_ac("baskan", yk[0])
    olaganustu, secilen = _olaganustu_secimi(yeni)
    assert Account.objects.get(pk=baskan_hesabi.pk).status == AccountStatus.ASKIDA
    eskiler = [u.pk for u in yk]
    assert set(OrganMembership.objects.filter(pk__in=eskiler).values_list("status", flat=True)) == {
        MembershipStatus.DUSTU
    }
    sonuc = gk_servisi.secimi_iptal_et(
        gko.madde(olaganustu, "SECIM_YK"), cancel_reason="Uydurma: yanlış genel kurul kaydı."
    )
    assert {u.pk for u in sonuc.iptaller} == {u.pk for u in secilen}
    assert {u.pk for u in sonuc.geri_gelenler} == set(eskiler)
    for uyelik in OrganMembership.objects.filter(pk__in=eskiler):
        assert (uyelik.status, uyelik.drop_kind, uyelik.end_date) == (
            MembershipStatus.SECILDI,
            "",
            None,
        )
    assert OrganMembership.objects.get(pk=yk[1].pk).role == MembershipRole.SEKRETER
    assert (
        AuditTrail.objects.filter(
            model="oab.OrganMembership", object_id=str(yk[1].pk), action="DURUM"
        ).count()
        >= 2
    )
    assert Account.objects.get(pk=baskan_hesabi.pk).status == AccountStatus.ASKIDA
    assert {
        "tur": "HESAP_ASKIDAN_CIKAR",
        "hesap": str(baskan_hesabi.pk),
        "rol": "baskan",
    } in hesap_baglari.hesap_onerileri()
    assert not selectors.yk_sekreter_gorevi_bos_mu(yeni)


def test_as14_gorev_bolumunden_sonra_olaganustu_secim_iptal_edilmez() -> None:
    """AS-14'ün sınırı (sert, hesap bütünlüğü): olağanüstü genel kurulun seçtiği yönetim kurulu görev
    bölümünü yaptıysa görevler ve hesaplar yeni kurula geçmiştir; seçimin iptali reddedilir, hiçbir şey
    yazılmaz."""
    kurul = gko.ikinci_toplantida_yapilmis_olagan()
    yk, _ = gko.kurullari_sec(kurul)
    yeni = gko.tamamla_ve_onayla(kurul).yeni_donem
    o.yk_gorev_bolumu(
        yeni, {"BASKAN": yk[0], "SEKRETER": yk[1]}, gun=date(2026, 11, 8), rol=AccountRole.YONETICI
    )
    olaganustu, secilen = _olaganustu_secimi(yeni)
    o.yk_gorev_bolumu(
        yeni,
        {"BASKAN": secilen[0], "SEKRETER": secilen[1]},
        gun=date(2026, 12, 12),
        rol=AccountRole.YONETICI,
    )
    izler = AuditTrail.objects.count()
    with pytest.raises(ValueError, match="görev bölümünü yaptı"):
        gk_servisi.secimi_iptal_et(
            gko.madde(olaganustu, "SECIM_YK"), cancel_reason="Uydurma: geç fark edildi."
        )
    assert AuditTrail.objects.count() == izler
    assert OrganMembership.objects.get(pk=yk[1].pk).status == MembershipStatus.DUSTU


def _hesap_ac(rol: str, uyelik: OrganMembership) -> Account:
    return hesaplar.open_account(
        by_hesap_id=TEST_HESAP_ID,
        role=rol,
        tanitici=hesaplar.default_login_name(rol),
        display_name="Uydurma Hesap Sahibi",
        temp_password=GECICI_PAROLA,
        uyelik=uyelik.pk,
    )


# ---------------------------------------------------------------------------
# F3a-2: toplantı yeter sayısı ve durum makinesi (md. 13/3)
# ---------------------------------------------------------------------------
def _satir(uyelik: OrganMembership, isaret: str) -> kurullar.KatilimSatiri:
    """`+` katıldı, `o` özürlü, `-` özürsüz."""
    return kurullar.KatilimSatiri(uyelik=uyelik, present=isaret == "+", excused=isaret == "o")


def _planli(donem: OabTerm, gun: date, *, organ: str = "YK") -> BoardMeeting:
    return kurullar.toplanti_olustur(
        donem=donem, organ=organ, kind=MeetingKind.AYLIK, scheduled_at=o.saat(gun)
    )


def _toplanti(donem: OabTerm, gun: date, uyeler: list[OrganMembership], isaretler: str) -> Any:
    """Sonucu yazılmış yönetim kurulu toplantısı: katılan dörtse yapıldı, azsa yeter sayı yok."""
    toplanti = _planli(donem, gun)
    kurullar.katilim_toplu_yaz(
        toplanti, [_satir(u, i) for u, i in zip(uyeler, isaretler, strict=True)]
    )
    yaz = (
        kurullar.toplanti_yapildi if isaretler.count("+") >= 4 else kurullar.toplanti_yeter_sayi_yok
    )
    return yaz(toplanti, held_at=o.saat(gun))


@pytest.mark.kural_davranis(f"{YK}.toplanti_yeter_sayi")
def test_3_katilimla_karar_girilemez() -> None:
    """Üç katılımla toplantı yapıldı olmaz (sert); yeter sayı yok olarak kaydedilir, taslakları iptal
    olur ve yeni karar taslağı yazılmaz."""
    donem = o.donem()
    uyeler = o.yk_kurulu(donem)
    gun = date(2026, 11, 3)
    toplanti = _planli(donem, gun)
    taslak = kurullar.karar_taslagi_olustur(toplanti, kind=DecisionKind.YEDEK_CAGIRMA)
    kurullar.katilim_toplu_yaz(
        toplanti, [_satir(u, i) for u, i in zip(uyeler, "+++-o", strict=True)]
    )
    with pytest.raises(KuralSert, match="en az dört üyenin katılımıyla"):
        kurullar.toplanti_yapildi(toplanti, held_at=o.saat(gun))
    toplanti.refresh_from_db()
    assert (toplanti.status, toplanti.held_at) == (MeetingStatus.PLANLANDI, None)

    sonuc = kurullar.toplanti_yeter_sayi_yok(toplanti, held_at=o.saat(gun))
    assert sonuc.status == MeetingStatus.YETER_SAYI_YOK
    taslak.refresh_from_db()
    assert taslak.status == DecisionStatus.IPTAL
    with pytest.raises(ValueError, match="karar taslağı yazılmaz"):
        kurullar.karar_taslagi_olustur(toplanti, kind=DecisionKind.YEDEK_CAGIRMA)


@pytest.mark.kural_davranis(f"{YK}.karar_yeter_sayi")
def test_2_kabul_oyuyla_karar_alinmadi() -> None:
    """İki kabul oyuyla kabul yazılmaz (sert, md. 13/3); ileti sakat karar yolunu gösterir (U6), karar
    taslak kalır; ret yazılır."""
    donem = o.donem()
    toplanti = _toplanti(donem, date(2026, 11, 3), o.yk_kurulu(donem), "++++o")
    karar = kurullar.karar_taslagi_olustur(toplanti, kind=DecisionKind.OLAGAN)
    with pytest.raises(KuralSert) as hata:
        kararlar.karar_sonucu_yaz(
            karar, status=DecisionStatus.KABUL_EDILDI, votes_for=2, votes_against=1
        )
    assert "md. 13/3" in str(hata.value.detail)
    assert "defterde sakat karar olarak girilir" in str(hata.value.detail)
    karar.refresh_from_db()
    assert (karar.status, karar.votes_for) == (DecisionStatus.TASLAK, None)
    sonuc = kararlar.karar_sonucu_yaz(
        karar, status=DecisionStatus.REDDEDILDI, votes_for=2, votes_against=1
    )
    assert sonuc.status == DecisionStatus.REDDEDILDI


@pytest.mark.kural_davranis(f"{YK}.karar_yeter_sayi")
def test_3_kabul_oyuyla_karar_alindi() -> None:
    """Üç kabul oyu yeter (md. 13/3); uyum satırı yazılmaz."""
    donem = o.donem()
    toplanti = _toplanti(donem, date(2026, 11, 3), o.yk_kurulu(donem), "++++o")
    karar = kurullar.karar_taslagi_olustur(toplanti, kind=DecisionKind.OLAGAN)
    sonuc = kararlar.karar_sonucu_yaz(
        karar, status=DecisionStatus.KABUL_EDILDI, votes_for=3, votes_against=1
    )
    assert (sonuc.status, sonuc.decision_date) == (
        DecisionStatus.KABUL_EDILDI,
        date(2026, 11, 3),
    )
    assert not ComplianceItem.objects.filter(rule_id=f"{YK}.karar_yeter_sayi").exists()


@pytest.mark.kural_davranis(TASDIK)
def test_deftere_islemede_tasdik_yeniden_denetlenir() -> None:
    """Deftere işleme defterin noter tasdikini yeniden denetler (md. 23/2): tasdiksiz defterde gerekçesiz
    geçmez; gerekçe defter başına birdir, ikinci kararda yeniden sorulmaz."""
    donem = o.donem()
    toplanti = _toplanti(donem, date(2026, 11, 3), o.yk_kurulu(donem), "+++++")
    ilk, ikinci = (
        kararlar.karar_sonucu_yaz(
            kurullar.karar_taslagi_olustur(
                toplanti, kind=DecisionKind.OLAGAN, text="Uydurma karar metni."
            ),
            status=DecisionStatus.KABUL_EDILDI,
            votes_for=5,
            votes_against=0,
        )
        for _ in range(2)
    )
    defter = _defter()
    with o.rol_olarak(AccountRole.SEKRETER):
        with pytest.raises(GerekceGerekli, match="md. 23/2"):
            kararlar.deftere_isle(ilk, decision_no=8, page_no=3)
        ilk.refresh_from_db()
        assert ilk.status == DecisionStatus.KABUL_EDILDI and _tasdik_satirlari(defter) == []
        kararlar.deftere_isle(
            ilk, decision_no=8, page_no=3, gerekce=uyum.Gerekce(metin="Uydurma gerekçe.")
        )
        kararlar.deftere_isle(ikinci, decision_no=9, page_no=4)
    (satir,) = _tasdik_satirlari(defter)
    assert satir.kind == ComplianceKind.SAPMA and satir.term_id == donem.pk


MEM_TASDIKI = "defter.mem_tasdiki"


@pytest.mark.kural_davranis(MEM_TASDIKI)
def test_mem_tasdiki_olmayan_defter_uyari() -> None:
    """Karar defteri dışındaki defterin il/ilçe millî eğitim müdürlüğü tasdiki yoksa (noter tasdiki de
    yetmez) kayıt gerekçe ister (md. 23/2; S6 (a)); evrak kaydında yeniden sorulmaz. Tasdikli defter
    uyarısızdır."""
    donem = o.donem()
    with o.rol_olarak(AccountRole.SEKRETER):
        for makam, gun in (("", None), (BookCertifier.NOTER, TASDIK_GUNU)):
            with pytest.raises(GerekceGerekli, match="md. 23/2"):
                gelen_giden_evrak.evrak_defteri_olustur(certified_by=makam, certified_on=gun)
        assert not OfficialBook.objects.exists()
        defter = gelen_giden_evrak.evrak_defteri_olustur(
            gerekce=uyum.Gerekce(metin="Uydurma gerekçe.")
        )
        gelen_giden_evrak.evrak_kaydet(direction="GELEN", tarih=date(2026, 11, 3), defter=defter)
        (satir,) = ComplianceItem.objects.filter(rule_id=MEM_TASDIKI)
        assert (satir.kind, satir.term_id) == (ComplianceKind.SAPMA, donem.pk)
        assert satir.subject_id == str(defter.pk)
        gelen_giden_evrak.evrak_defteri_olustur(
            certified_by=BookCertifier.IL_ILCE_MEM, certified_on=TASDIK_GUNU
        )
    assert ComplianceItem.objects.filter(rule_id=MEM_TASDIKI).count() == 1


@pytest.mark.kural_davranis(f"{YK}.toplanti_yeter_sayi")
def test_4_katilimla_toplanti_gecerli() -> None:
    """Dört katılım yeter; çağrılmış yedek asıl sayılır; yeter sayı varken "yok" yazılamaz."""
    donem = o.donem()
    *asillar, yedek = o.yk_kurulu(donem, asil=4, yedek=1)
    cagrilan = uyelik_gecisleri.yedek_cagir(
        yedek, organ="YK", promoted_on=date(2026, 11, 2), gerekce=uyum.Gerekce(metin="Uydurma.")
    )
    gun = date(2026, 11, 3)
    toplanti = _planli(donem, gun)
    kurullar.katilim_toplu_yaz(
        toplanti, [_satir(u, i) for u, i in zip([*asillar, cagrilan], "+++-+", strict=True)]
    )
    with pytest.raises(ValueError, match="yeter sayısı sağlanmış"):
        kurullar.toplanti_yeter_sayi_yok(toplanti, held_at=o.saat(gun))
    assert kurullar.toplanti_yapildi(toplanti, held_at=o.saat(gun)).status == MeetingStatus.YAPILDI


@pytest.mark.kural_davranis(f"{YK}.toplanti_yeter_sayi")
def test_gorev_bolumu_toplantisinda_da_yeter_sayi_aranir() -> None:
    donem = o.donem()
    uyeler = o.yk_kurulu(donem)
    with o.rol_olarak(AccountRole.SEKRETER), pytest.raises(KuralSert):
        gorev_bolumu.yk_gorev_bolumu(
            term=donem,
            held_at=o.saat(date(2026, 10, 17)),
            gorevler={MembershipRole.BASKAN: uyeler[0]},
            katilim=[_satir(u, i) for u, i in zip(uyeler, "+++--", strict=True)],
        )
    assert not BoardMeeting.objects.exists()


def test_dk_toplantisinda_yk_yeter_sayisi_aranmaz() -> None:
    """md. 13/3 yönetim kurulunundur."""
    donem = o.donem()
    uyeler = o.dk_kurulu(donem)
    gun = date(2026, 11, 3)
    toplanti = _planli(donem, gun, organ="DK")
    kurullar.katilim_toplu_yaz(toplanti, [_satir(u, "+") for u in uyeler])
    with pytest.raises(ValueError, match="yalnız yönetim kurulu"):
        kurullar.toplanti_yeter_sayi_yok(toplanti, held_at=o.saat(gun))
    assert kurullar.toplanti_yapildi(toplanti, held_at=o.saat(gun)).status == MeetingStatus.YAPILDI


def test_eksik_katilim_satiriyla_sonuc_yazilmaz() -> None:
    """Kullanıcı kararı S5: iki sonuçta da görevdeki her asılın satırı zorunludur."""
    donem = o.donem()
    uyeler = o.yk_kurulu(donem)
    toplanti = _planli(donem, date(2026, 11, 3))
    kurullar.katilim_toplu_yaz(toplanti, [_satir(u, "+") for u in uyeler[:4]])
    for yaz in (kurullar.toplanti_yapildi, kurullar.toplanti_yeter_sayi_yok):
        with pytest.raises(ValueError, match="katılım satırı"):
            yaz(toplanti, held_at=o.saat(date(2026, 11, 3)))


def test_katilim_kadrosu_toplanti_gunununudur() -> None:
    """Sonradan girilen toplantıda sonradan düşen üyenin satırı istenir, sonradan çağrılan yedeğinki
    yazılmaz."""
    donem = o.donem()
    *asillar, yedek = o.yk_kurulu(donem, asil=5, yedek=1)
    uyelik_gecisleri.uyeligi_dusur(asillar[4], drop_kind="ISTIFA", end_date=date(2026, 11, 20))
    cagrilan = uyelik_gecisleri.yedek_cagir(
        yedek, organ="YK", promoted_on=date(2026, 11, 21), gerekce=uyum.Gerekce(metin="Uydurma.")
    )
    gun = date(2026, 11, 3)
    toplanti = _planli(donem, gun)
    with pytest.raises(ValueError, match="toplantı günü görevde"):
        kurullar.katilim_toplu_yaz(toplanti, [_satir(cagrilan, "+")])
    kurullar.katilim_toplu_yaz(toplanti, [_satir(u, "+") for u in asillar[:4]])
    with pytest.raises(ValueError, match="katılım satırı"):
        kurullar.toplanti_yapildi(toplanti, held_at=o.saat(gun))
    kurullar.katilim_toplu_yaz(toplanti, [_satir(asillar[4], "-")])
    kurullar.toplanti_yapildi(toplanti, held_at=o.saat(gun))


@pytest.mark.kural_davranis(f"{YK}.toplanti_yeter_sayi")
def test_planlanandan_baska_gun_yapilan_toplanti_o_gunun_kadrosuyla_sayilir() -> None:
    """Toplantı 03.11 için planlandı, 17.11'de yapıldı; arada bir üye düştü, bir yedek çağrıldı. Düşenin
    planlanan güne göre yazılmış "katıldı" satırı sayılmaz; yedeğin satırı toplantının günüyle yazılır."""
    donem = o.donem()
    *asillar, yedek = o.yk_kurulu(donem, asil=5, yedek=1)
    toplanti = _planli(donem, date(2026, 11, 3))
    kurullar.katilim_toplu_yaz(
        toplanti, [_satir(u, i) for u, i in zip(asillar, "+++-+", strict=True)]
    )
    uyelik_gecisleri.uyeligi_dusur(asillar[4], drop_kind="ISTIFA", end_date=date(2026, 11, 10))
    cagrilan = uyelik_gecisleri.yedek_cagir(
        yedek, organ="YK", promoted_on=date(2026, 11, 12), gerekce=uyum.Gerekce(metin="Uydurma.")
    )
    gun = date(2026, 11, 17)
    with pytest.raises(ValueError, match="toplantı günü görevde"):
        kurullar.katilim_toplu_yaz(toplanti, [_satir(cagrilan, "-")])
    kurullar.katilim_toplu_yaz(toplanti, [_satir(cagrilan, "-")], gun=gun)
    with pytest.raises(KuralSert):
        kurullar.toplanti_yapildi(toplanti, held_at=o.saat(gun))
    kurullar.katilim_toplu_yaz(toplanti, [_satir(cagrilan, "+")], gun=gun)
    with pytest.raises(ValueError, match="yeter sayısı sağlanmış"):
        kurullar.toplanti_yeter_sayi_yok(toplanti, held_at=o.saat(gun))
    kurullar.toplanti_yapildi(toplanti, held_at=o.saat(gun))


def test_toplanti_gunu_cagrilan_yedegin_satiri_aranmaz() -> None:
    donem = o.donem()
    *asillar, yedek = o.yk_kurulu(donem, asil=4, yedek=1)
    gun = date(2026, 11, 3)
    uyelik_gecisleri.yedek_cagir(
        yedek, organ="YK", promoted_on=gun, gerekce=uyum.Gerekce(metin="Uydurma.")
    )
    toplanti = _planli(donem, gun)
    kurullar.katilim_toplu_yaz(toplanti, [_satir(u, "+") for u in asillar])
    kurullar.toplanti_yapildi(toplanti, held_at=o.saat(gun))


@pytest.mark.kural_davranis(f"{YK}.toplanti_yeter_sayi")
def test_ayni_gun_dusen_ve_yerine_cagrilan_tek_koltuktur() -> None:
    """17.11'de C düştü, yerine Y çağrıldı; ikisi de "katıldı" yazılsa da koltuk bir kez sayılır."""
    donem = o.donem()
    *asillar, yedek = o.yk_kurulu(donem, asil=5, yedek=1)
    gun = date(2026, 11, 17)
    uyelik_gecisleri.uyeligi_dusur(asillar[2], drop_kind="ISTIFA", end_date=gun)
    cagrilan = uyelik_gecisleri.yedek_cagir(
        yedek, organ="YK", promoted_on=gun, gerekce=uyum.Gerekce(metin="Uydurma.")
    )
    toplanti = _planli(donem, gun)
    kurullar.katilim_toplu_yaz(
        toplanti, [_satir(u, i) for u, i in zip([*asillar, cagrilan], "+++--+", strict=True)]
    )
    with pytest.raises(KuralSert):
        kurullar.toplanti_yapildi(toplanti, held_at=o.saat(gun))
    kurullar.toplanti_yeter_sayi_yok(toplanti, held_at=o.saat(gun))


def test_oylarin_ust_siniri_ekrana_koltuk_sayisiyla_gider() -> None:
    """Aynı gün düşen ve çağrılan üyenin ikisi de katıldıysa ekrandaki "katıldı" sayısı da oyların üst
    sınırıdır (`katilan`); oyları girilecek taslak yokken sayılmaz."""
    donem = o.donem()
    *asillar, yedek = o.yk_kurulu(donem, asil=5, yedek=1)
    gun = date(2026, 11, 17)
    uyelik_gecisleri.uyeligi_dusur(asillar[2], drop_kind="ISTIFA", end_date=gun)
    cagrilan = uyelik_gecisleri.yedek_cagir(
        yedek, organ="YK", promoted_on=gun, gerekce=uyum.Gerekce(metin="Uydurma.")
    )
    toplanti = _planli(donem, gun)
    kurullar.katilim_toplu_yaz(
        toplanti, [_satir(u, i) for u, i in zip([*asillar, cagrilan], "+++++-", strict=True)]
    )
    kurullar.katilim_toplu_yaz(toplanti, [_satir(cagrilan, "+")])
    kurullar.toplanti_yapildi(toplanti, held_at=o.saat(gun))
    toplanti.refresh_from_db()
    assert YkToplantisiSerializer(toplanti).data["katilan"] is None
    kurullar.karar_taslagi_olustur(toplanti, kind="OLAGAN")
    assert toplanti.attendances.filter(present=True).count() == 6
    assert YkToplantisiSerializer(toplanti).data["katilan"] == 5


def test_olaganustu_secim_gunu_onceki_kurulun_toplantisi_kaydedilir() -> None:
    """Sabah önceki kurul toplandı, aynı gün olağanüstü genel kurul yeni kurulu seçti: sonuç önceki
    kurulun satırlarıyla yazılır, yeni üyenin serisine girmez. İki kadro da tam değilse yazılmaz."""
    donem = o.donem()
    eskiler = o.yk_kurulu(donem)
    gun = _GUNLER[0]
    OrganMembership.objects.filter(pk__in=[u.pk for u in eskiler]).update(
        status=MembershipStatus.DUSTU, drop_kind=DropKind.OLAGANUSTU_GK_SECIMI, end_date=gun
    )
    yeniler = o.yk_kurulu(donem)
    OrganMembership.objects.filter(pk__in=[u.pk for u in yeniler]).update(start_date=gun)
    toplanti = _planli(donem, gun)
    kurullar.katilim_toplu_yaz(toplanti, [_satir(u, "+") for u in eskiler[:4]])
    with pytest.raises(ValueError, match="katılım satırı"):
        kurullar.toplanti_yapildi(toplanti, held_at=o.saat(gun))
    kurullar.katilim_toplu_yaz(toplanti, [_satir(eskiler[4], "-")])
    kurullar.toplanti_yapildi(toplanti, held_at=o.saat(gun))
    for sonraki in _GUNLER[1:3]:
        _toplanti(donem, sonraki, yeniler, "++++-")
    yeniler[4].refresh_from_db()
    metinler = [oneri.metin for oneri in uyelik_gecisleri.oneriler(yeniler[4])]
    assert uyelik_gecisleri.DEVAMSIZLIK_EKSIK_KATILIM not in metinler
    assert _dusme_onerileri(yeniler[4]) == []


def test_donem_disi_toplanti_gerekce_ister() -> None:
    """Dönemi bitmiş kurula sonraki bir günün toplantısı gerekçesiz yazılmaz."""
    donem = o.donem()
    uyeler = o.yk_kurulu(donem)
    OabTerm.objects.filter(pk=donem.pk).update(
        status=TermStatus.KAPANISTA, end_date=date(2026, 11, 2)
    )
    gun = date(2026, 11, 3)
    toplanti = _planli(donem, gun)
    kurullar.katilim_toplu_yaz(toplanti, [_satir(u, "+") for u in uyeler])
    with pytest.raises(GerekceGerekli):
        kurullar.toplanti_yapildi(toplanti, held_at=o.saat(gun))
    kurullar.toplanti_yapildi(toplanti, held_at=o.saat(gun), gerekce=uyum.Gerekce(metin="Uydurma."))
    assert ComplianceItem.objects.filter(rule_id=kurullar.DONEM_DISI_TOPLANTI_AKISI).exists()


def test_gorevde_asil_yokken_sonuc_yazilmaz() -> None:
    donem = o.donem()
    o.yk_kurulu(donem)
    toplanti = _planli(donem, date(2026, 10, 12))  # seçilme 15.10.2026
    with pytest.raises(ValueError, match="görevde asıl üyesi yok"):
        kurullar.toplanti_yeter_sayi_yok(toplanti, held_at=o.saat(date(2026, 10, 12)))


def test_toplanti_durum_makinesi() -> None:
    """Son durumdan çıkış yok (model koruması); iptal gerekçe ister ve taslakları iptal eder."""
    donem = o.donem()
    uyeler = o.yk_kurulu(donem)
    yapilan = _toplanti(donem, date(2026, 11, 3), uyeler, "+++++")
    yapilan.status = MeetingStatus.IPTAL
    with pytest.raises(ValueError, match="bu duruma geçirilemez"):
        yapilan.save(update_fields=["status"])
    with pytest.raises(ValueError, match="planlanmış olarak açılır"):
        BoardMeeting.objects.create(
            term=donem, organ="YK", meeting_no=90, kind="AYLIK", status=MeetingStatus.IPTAL
        )
    planli = _planli(donem, date(2026, 12, 1))
    taslak = kurullar.karar_taslagi_olustur(planli, kind=DecisionKind.YEDEK_CAGIRMA)
    with pytest.raises(ValueError, match="iptal gerekçesi"):
        kurullar.toplanti_iptal_et(planli, cancel_reason="  ")
    iptal = kurullar.toplanti_iptal_et(planli, cancel_reason=" Uydurma neden. ")
    assert (iptal.status, iptal.cancel_reason) == (MeetingStatus.IPTAL, "Uydurma neden.")
    taslak.refresh_from_db()
    assert taslak.status == DecisionStatus.IPTAL
    iz_satiri = AuditTrail.objects.filter(model="oab.BoardMeeting").order_by("-seq")[0]
    assert iz_satiri.action == "DURUM" and "cancel_reason" not in (iz_satiri.values or {})
    with pytest.raises(ValueError):
        kurullar.katilim_toplu_yaz(iptal, [_satir(uyeler[0], "+")])


def test_ileri_tarihli_sonuc_gerekce_ister(monkeypatch: pytest.MonkeyPatch) -> None:
    donem = o.donem()
    uyeler = o.yk_kurulu(donem)
    gun = date(2026, 11, 3)
    o.bugunu_sabitle(monkeypatch, date(2026, 11, 2))
    toplanti = _planli(donem, gun)
    kurullar.katilim_toplu_yaz(toplanti, [_satir(u, "+") for u in uyeler])
    with pytest.raises(GerekceGerekli):
        kurullar.toplanti_yapildi(toplanti, held_at=o.saat(gun))
    kurullar.toplanti_yapildi(toplanti, held_at=o.saat(gun), gerekce=uyum.Gerekce(metin="Uydurma."))
    assert ComplianceItem.objects.filter(rule_id=kurullar.ILERI_TARIHLI_TOPLANTI_AKISI).count() == 1


def test_katilim_duzeltmesi_sonucu_degistiremez() -> None:
    """Sonucu yazılmış toplantıda satır düzeltilir; yeter sayı sonucunu değiştiren düzeltmenin hiçbir
    satırı yazılmaz."""
    donem = o.donem()
    uyeler = o.yk_kurulu(donem)
    toplanti = _toplanti(donem, date(2026, 11, 3), uyeler, "++++-")
    kurullar.katilim_toplu_yaz(toplanti, [_satir(uyeler[4], "o")])
    assert BoardMeetingAttendance.objects.get(membership=uyeler[4]).excused
    with pytest.raises(ValueError, match="yeter sayı sonucunu değiştirir"):
        kurullar.katilim_toplu_yaz(toplanti, [_satir(uyeler[0], "-")])
    assert BoardMeetingAttendance.objects.get(membership=uyeler[0]).present


def test_ileri_tarihli_gorev_bolumu_gerekce_ister(monkeypatch: pytest.MonkeyPatch) -> None:
    donem = o.donem()
    uyeler = o.yk_kurulu(donem)
    o.bugunu_sabitle(monkeypatch, date(2026, 10, 16))

    def kaydet(gerekce: uyum.Gerekce | None = None) -> None:
        with o.rol_olarak(AccountRole.SEKRETER):
            gorev_bolumu.yk_gorev_bolumu(
                term=donem,
                held_at=o.saat(date(2026, 10, 17)),
                gorevler={MembershipRole.BASKAN: uyeler[0]},
                katilim=[_satir(u, "+") for u in uyeler],
                gerekce=gerekce,
            )

    with pytest.raises(GerekceGerekli):
        kaydet()
    assert not BoardMeeting.objects.exists()
    kaydet(uyum.Gerekce(metin="Uydurma."))


# ---------------------------------------------------------------------------
# F3a-2: devamsızlık (md. 13/6)
# ---------------------------------------------------------------------------
_GUNLER = [date(2026, 11, 3), date(2026, 11, 17), date(2026, 12, 1), date(2026, 12, 15)]


def _seri(donem: OabTerm, uyeler: list[OrganMembership], isaretler: str) -> None:
    """Beşinci üyenin sırayla katılımları; öteki dördü katıldı."""
    for gun, isaret in zip(_GUNLER, isaretler, strict=False):
        _toplanti(donem, gun, uyeler, "++++" + isaret)


def _dusme_onerileri(uyelik: OrganMembership) -> list[uyelik_gecisleri.Oneri]:
    uyelik.refresh_from_db()
    return [
        oneri
        for oneri in uyelik_gecisleri.oneriler(uyelik)
        if oneri.drop_kind == DropKind.DEVAMSIZLIK
    ]


@pytest.mark.kural_davranis(f"{YK}.devamsizlik_siniri")
def test_ust_uste_3_ozursuz_dusme_onerisi() -> None:
    """Öneri üçüncüde çıkar, kendiliğinden düşürmez; dördüncüde de gün üçüncü toplantınınkidir. Onay
    gerekçesizdir ve hesabı askıya alan düşme yolundan geçer. Yeter sayısız toplantı da sayılır (U35)."""
    donem = o.donem()
    uyeler = o.yk_kurulu(donem)
    hedef = uyeler[4]
    _toplanti(donem, _GUNLER[0], uyeler, "++++-")
    _toplanti(donem, _GUNLER[1], uyeler, "+++o-")
    assert _dusme_onerileri(hedef) == []
    _toplanti(donem, _GUNLER[2], uyeler, "++++-")
    (oneri,) = _dusme_onerileri(hedef)
    assert (oneri.tur, oneri.gun) == ("DUSURME", _GUNLER[2])
    assert "üst üste 3 toplantıya katılmadı" in oneri.metin and "md. 13/6" in oneri.metin
    assert hedef.status == MembershipStatus.SECILDI
    _toplanti(donem, _GUNLER[3], uyeler, "++++-")
    (oneri,) = _dusme_onerileri(hedef)
    assert oneri.gun == _GUNLER[2]
    dusen = uyelik_gecisleri.uyeligi_dusur(
        hedef, drop_kind=DropKind.DEVAMSIZLIK, end_date=oneri.gun
    )
    assert (dusen.status, dusen.end_date) == (MembershipStatus.DUSTU, _GUNLER[2])
    assert not ComplianceItem.objects.filter(rule_id=uyelik_gecisleri.DEVAMSIZLIK_AKISI).exists()


@pytest.mark.kural_davranis(f"{YK}.devamsizlik_siniri")
def test_ozurlu_devamsizlik_saymaz() -> None:
    donem = o.donem()
    uyeler = o.yk_kurulu(donem)
    _seri(donem, uyeler, "--o-")
    assert _dusme_onerileri(uyeler[4]) == []


@pytest.mark.kural_davranis(f"{YK}.devamsizlik_siniri")
def test_araya_katilim_seriyi_bozar() -> None:
    donem = o.donem()
    uyeler = o.yk_kurulu(donem)
    _seri(donem, uyeler, "--+-")
    assert _dusme_onerileri(uyeler[4]) == []


@pytest.mark.kural_davranis(f"{YK}.devamsizlik_siniri")
def test_sinirdan_sonraki_katilim_oneriyi_kaldirmaz() -> None:
    """md. 13/6: görev üçüncü toplantıda sona erer; onaylanmamış öneri sonraki katılımla silinmez."""
    donem = o.donem()
    uyeler = o.yk_kurulu(donem)
    _seri(donem, uyeler, "---+")
    (oneri,) = _dusme_onerileri(uyeler[4])
    assert oneri.gun == _GUNLER[2]


@pytest.mark.kural_davranis(f"{YK}.devamsizlik_siniri")
def test_devamsizlikla_dusme_gunu_ucuncu_toplantinindir() -> None:
    """Gün verilmezse üçüncü toplantının günü yazılır; başka gün gerekçe ister."""
    donem = o.donem()
    uyeler = o.yk_kurulu(donem)
    _seri(donem, uyeler, "---")
    for gun in (date(2026, 11, 5), date(2026, 12, 20)):
        with pytest.raises(GerekceGerekli):
            uyelik_gecisleri.uyeligi_dusur(uyeler[4], drop_kind=DropKind.DEVAMSIZLIK, end_date=gun)
    dusen = uyelik_gecisleri.uyeligi_dusur(uyeler[4], drop_kind=DropKind.DEVAMSIZLIK)
    assert dusen.end_date == _GUNLER[2]


@pytest.mark.kural_davranis(f"{YK}.devamsizlik_siniri")
def test_yedegin_serisi_cagri_gununden_sonra_baslar() -> None:
    """Yedek, kendisini çağıran günün toplantısında üye sayılmaz: sonraki iki özürsüz devamsızlık ne
    öneri ne eksik veri üretir, üçüncüsü önerir."""
    donem = o.donem()
    *asillar, yedek = o.yk_kurulu(donem, asil=4, yedek=1)
    _toplanti(donem, _GUNLER[0], asillar, "++++")
    cagrilan = uyelik_gecisleri.yedek_cagir(
        yedek, organ="YK", promoted_on=_GUNLER[0], gerekce=uyum.Gerekce(metin="Uydurma.")
    )
    for gun in _GUNLER[1:3]:
        _toplanti(donem, gun, [*asillar, cagrilan], "++++-")
    metinler = [oneri.metin for oneri in uyelik_gecisleri.oneriler(cagrilan)]
    assert uyelik_gecisleri.DEVAMSIZLIK_EKSIK_KATILIM not in metinler
    assert _dusme_onerileri(cagrilan) == []
    _toplanti(donem, _GUNLER[3], [*asillar, cagrilan], "++++-")
    (oneri,) = _dusme_onerileri(cagrilan)
    assert oneri.gun == _GUNLER[3]


@pytest.mark.kural_davranis(f"{YK}.devamsizlik_siniri")
def test_kayitsiz_toplanti_eksik_veri_uyarisi() -> None:
    """Satırı olmayan toplantı (servis dışı veri) sınırı belirsiz bırakıyorsa düşme önerilmez, eksik
    veri hatırlatılır; kalan toplantılar sınıra yetmiyorsa hatırlatma da yoktur."""
    donem = o.donem()
    uyeler = o.yk_kurulu(donem)
    hedef = uyeler[4]
    _seri(donem, uyeler, "--")
    BoardMeetingAttendance.objects.filter(
        membership=hedef, meeting__held_at=o.saat(_GUNLER[1])
    ).delete()
    metinler = [oneri.metin for oneri in uyelik_gecisleri.oneriler(hedef)]
    assert uyelik_gecisleri.DEVAMSIZLIK_EKSIK_KATILIM not in metinler
    _toplanti(donem, _GUNLER[2], uyeler, "++++-")
    metinler = [oneri.metin for oneri in uyelik_gecisleri.oneriler(hedef)]
    assert uyelik_gecisleri.DEVAMSIZLIK_EKSIK_KATILIM in metinler
    assert _dusme_onerileri(hedef) == []


@pytest.mark.kural_davranis(f"{YK}.devamsizlik_siniri")
def test_dk_de_dusme_yok() -> None:
    """md. 13/6 yalnız yönetim kurulunundur: öneri yok; `DEVAMSIZLIK` türü gerekçe ister."""
    donem = o.donem()
    uyeler = o.dk_kurulu(donem)
    for gun in _GUNLER[:3]:
        toplanti = _planli(donem, gun, organ="DK")
        kurullar.katilim_toplu_yaz(
            toplanti, [_satir(u, i) for u, i in zip(uyeler, "-++", strict=True)]
        )
        kurullar.toplanti_yapildi(toplanti, held_at=o.saat(gun))
    assert _dusme_onerileri(uyeler[0]) == []
    with pytest.raises(GerekceGerekli):
        uyelik_gecisleri.uyeligi_dusur(uyeler[0], drop_kind=DropKind.DEVAMSIZLIK)


@pytest.mark.kural_davranis(f"{YK}.devamsizlik_siniri")
def test_kaydi_olmayan_devamsizlikla_dusurme_gerekce_ister() -> None:
    donem = o.donem()
    uyelik = o.yk_kurulu(donem)[0]
    with pytest.raises(GerekceGerekli):
        uyelik_gecisleri.uyeligi_dusur(uyelik, drop_kind=DropKind.DEVAMSIZLIK)
    dusen = uyelik_gecisleri.uyeligi_dusur(
        uyelik, drop_kind=DropKind.DEVAMSIZLIK, gerekce=uyum.Gerekce(metin="Uydurma.")
    )
    assert dusen.status == MembershipStatus.DUSTU
    assert _satirlar(dusen, uyelik_gecisleri.DEVAMSIZLIK_AKISI)


@pytest.mark.kural_davranis(f"{YK}.devamsizlik_siniri")
def test_katilim_ucu_ucuncu_ozursuzde_oneri() -> None:
    """Uçlar: planla, toplu katılım, sonuç; üçüncü özürsüzde yanıtta öneri vardır, üyelik düşmez.
    Bir satırı geçersiz toplu katılımın hiçbir satırı yazılmaz (U5)."""
    donem = o.donem()
    uyeler = o.yk_kurulu(donem)
    yabanci = o.dk_ogretmeni(donem, o.ogretmen())
    liste = f"/api/v1/oab/terms/{donem.pk}/yk-meetings/"
    with o.rol_olarak(AccountRole.SEKRETER):
        istemci = APIClient()
        for sira, gun in enumerate(_GUNLER[:3]):
            yanit = istemci.post(liste, {"scheduled_at": o.saat(gun).isoformat()}, format="json")
            assert yanit.status_code == 201, yanit.content
            kok = f"/api/v1/oab/yk-meetings/{yanit.json()['toplanti']['id']}"
            satirlar = [
                {"membership": u.pk, "present": i == "+"}
                for u, i in zip(uyeler, "++++-", strict=True)
            ]
            if sira == 0:
                bozuk = [*satirlar, {"membership": yabanci.pk, "present": True}]
                yanit = istemci.put(f"{kok}/attendance/", {"katilim": bozuk}, format="json")
                assert yanit.status_code == 400
                assert not BoardMeetingAttendance.objects.exists()
            yanit = istemci.put(f"{kok}/attendance/", {"katilim": satirlar}, format="json")
            assert yanit.status_code == 200, yanit.content
            yanit = istemci.post(
                f"{kok}/result/",
                {"held_at": o.saat(gun).isoformat(), "status": "YAPILDI"},
                format="json",
            )
            assert yanit.status_code == 200, yanit.content
            oneriler = [s for s in yanit.json()["oneriler"] if s["drop_kind"] == "DEVAMSIZLIK"]
            assert len(oneriler) == (1 if sira == 2 else 0)
        assert oneriler[0]["uyelik"] == uyeler[4].pk
        assert oneriler[0]["gun"] == _GUNLER[2].isoformat()
        veri = istemci.get(liste).json()
    assert len(veri["toplantilar"]) == 3 and veri["kural_surumu_guncellenmeli"] is False
    assert veri["olaganustu_cagri"] is None
    uyeler[4].refresh_from_db()
    assert uyeler[4].status == MembershipStatus.SECILDI


def test_toplanti_uclari_dk_toplantisini_gormez() -> None:
    donem = o.donem()
    dk = _planli(donem, date(2026, 11, 3), organ="DK")
    yk = _planli(donem, date(2026, 11, 3))
    with o.rol_olarak(AccountRole.SEKRETER):
        istemci = APIClient()
        yanit = istemci.post(
            f"/api/v1/oab/yk-meetings/{dk.pk}/cancel/", {"cancel_reason": "Uydurma"}, format="json"
        )
        assert yanit.status_code == 404
        yanit = istemci.post(
            f"/api/v1/oab/terms/{donem.pk}/yk-meetings/",
            {"kind": "GOREV_BOLUMU", "scheduled_at": o.saat(date(2026, 11, 3)).isoformat()},
            format="json",
        )
        assert yanit.status_code == 400
        yanit = istemci.post(
            f"/api/v1/oab/yk-meetings/{yk.pk}/cancel/", {"cancel_reason": "Uydurma"}, format="json"
        )
    assert yanit.status_code == 200 and yanit.json()["toplanti"]["status"] == "IPTAL"


# ---------------------------------------------------------------------------
# F3a-2: aylık toplantı (md. 13/3) ve olağanüstü çağrı (md. 13/8)
# ---------------------------------------------------------------------------
@pytest.mark.kural_davranis(f"{YK}.toplanti_sikligi")
def test_toplantisiz_ders_ayi_uyari_yaz_ayi_uyarisiz() -> None:
    """Dönem 10.10.2026'da başlar, ders yılı 25.06.2027'de biter. Programın ilk ayı (önceki dönem
    yok) ve yaz ayları denetlenmez; yalnız yeter sayısız toplantının olduğu ayda bilgi vardır."""
    donem = o.donem()
    uyeler = o.yk_kurulu(donem)
    _toplanti(donem, date(2026, 11, 3), uyeler, "+++++")
    _toplanti(donem, date(2026, 12, 1), uyeler, "+++--")

    def durumlar(bugun: date) -> dict[str, str]:
        return {
            f"{a.ay:%m.%Y}": a.durum for a in yk_toplantilari.aylik_toplantilar(donem, bugun=bugun)
        }

    assert durumlar(date(2027, 1, 10)) == {
        "11.2026": "TOPLANDI",
        "12.2026": "YETER_SAYI_YOK",
        "01.2027": "BEKLENIYOR",
    }
    yil_sonu = durumlar(date(2027, 9, 1))
    assert list(yil_sonu) == [
        "11.2026", "12.2026", "01.2027", "02.2027", "03.2027", "04.2027", "05.2027", "06.2027",
    ]  # fmt: skip
    assert set(list(yil_sonu.values())[2:]) == {"TOPLANTI_YOK"}
    ocak = yk_toplantilari.aylik_toplantilar(donem, bugun=date(2027, 2, 1))[2]
    assert "toplantısı kaydı yok" in ocak.metin and "md. 13/3" in ocak.metin


@pytest.mark.kural_davranis(f"{YK}.olaganustu_cagri_ay")
def test_yedeklerle_3_altina_dusunce_1_ay_uyarisi() -> None:
    """Tetik: görevdeki asıl + çağrılabilir yedek üçün altına indiği gün; süre bir takvim ayı."""
    donem = o.donem()
    uyeler = o.yk_kurulu(donem, asil=3, yedek=1)
    uyelik_gecisleri.uyeligi_dusur(uyeler[0], drop_kind="ISTIFA", end_date=date(2026, 11, 2))
    assert yk_toplantilari.olaganustu_cagri(donem, bugun=date(2026, 12, 20)) is None
    uyelik_gecisleri.uyeligi_dusur(uyeler[1], drop_kind="ISTIFA", end_date=date(2026, 11, 10))
    son = yk_toplantilari.olaganustu_cagri(donem, bugun=date(2026, 12, 10))
    assert son is not None
    assert (son.tetik_gunu, son.son_gun) == (date(2026, 11, 10), date(2026, 12, 10))
    assert (son.sonuc["durum"], son.cagrildi) == ("uygun", False)
    gec = yk_toplantilari.olaganustu_cagri(donem, bugun=date(2026, 12, 11))
    assert gec is not None and gec.sonuc["durum"] == "uyari"
    assert "bu süre geçti" in gec.sonuc["mesaj"] and "13/8" in gec.sonuc["atif"]


def _ay_durumlari(donem: OabTerm, bugun: date) -> dict[str, str]:
    donem.refresh_from_db()
    return {f"{a.ay:%m.%Y}": a.durum for a in yk_toplantilari.aylik_toplantilar(donem, bugun=bugun)}


@pytest.mark.kural_davranis(f"{YK}.toplanti_sikligi")
def test_genel_kurulun_ayinda_onceki_kurulun_toplantisi_sayilir() -> None:
    """Önceki dönem varsa genel kurulun ayı da denetlenir; o ay önceki kurul toplandıysa uyarı yoktur.
    Bitmiş dönem son gününün ayında durur."""
    donem = o.donem()
    onceki = OabTerm.objects.create(
        name="Uydurma önceki dönem",
        rule_package=donem.rule_package,
        school_year=donem.school_year,
        start_date=date(2025, 10, 11),
        end_date=date(2026, 10, 9),
        status=TermStatus.KAPANISTA,
    )
    assert _ay_durumlari(donem, date(2026, 11, 2))["10.2026"] == "TOPLANTI_YOK"
    BoardMeeting.objects.create(term=onceki, organ="YK", meeting_no=1, kind="AYLIK")
    BoardMeeting.objects.filter(term=onceki).update(
        status=MeetingStatus.YAPILDI, held_at=o.saat(date(2026, 10, 5))
    )
    assert _ay_durumlari(donem, date(2026, 11, 2))["10.2026"] == "TOPLANDI"
    assert max(_ay_durumlari(onceki, date(2027, 3, 1)), key=lambda a: (a[3:], a[:2])) == "10.2026"


@pytest.mark.kural_davranis(f"{YK}.toplanti_sikligi")
def test_programa_ay_ortasinda_baslanan_ay_denetlenmez() -> None:
    donem = o.donem()
    OabTerm.objects.filter(pk=donem.pk).update(program_start_date=date(2026, 12, 10))
    assert _ay_durumlari(donem, date(2027, 2, 2)) == {
        "01.2027": "TOPLANTI_YOK",
        "02.2027": "BEKLENIYOR",
    }
    OabTerm.objects.filter(pk=donem.pk).update(program_start_date=date(2026, 12, 1))
    assert "12.2026" in _ay_durumlari(donem, date(2027, 2, 2))


@pytest.mark.kural_davranis(f"{YK}.olaganustu_cagri_ay")
def test_olaganustu_cagrinin_gorunumu(monkeypatch: pytest.MonkeyPatch) -> None:
    """Uç: süre geçince gecikme metni; yalnız planlanmış ya da iptal edilmiş genel kurul çağrı sayılmaz,
    çağrılmış olan uyarıyı susturur. Bitmiş dönemde süre dönemin son gününde durur."""
    donem = o.donem()
    uyeler = o.yk_kurulu(donem, asil=3)
    uyelik_gecisleri.uyeligi_dusur(uyeler[0], drop_kind="ISTIFA", end_date=date(2026, 11, 10))
    o.bugunu_sabitle(monkeypatch, date(2026, 12, 11))

    def cagri() -> dict[str, Any]:
        with o.rol_olarak(AccountRole.SEKRETER):
            yanit = APIClient().get(f"/api/v1/oab/terms/{donem.pk}/yk-meetings/")
        return dict(yanit.json()["olaganustu_cagri"])

    veri = cagri()
    assert (veri["tetik_gunu"], veri["son_gun"]) == ("2026-11-10", "2026-12-10")
    assert (veri["cagrildi"], veri["gecikti"]) == (False, True)
    assert "bu süre geçti" in veri["metin"]
    kurul = GeneralAssembly.objects.create(
        term=donem, kind=AssemblyKind.OLAGANUSTU, first_meeting_at=o.saat(date(2026, 12, 20))
    )
    for durum in (AssemblyStatus.PLANLANDI, AssemblyStatus.IPTAL):
        GeneralAssembly.objects.filter(pk=kurul.pk).update(status=durum, cancel_reason="Uydurma.")
        assert cagri()["gecikti"] is True
    GeneralAssembly.objects.filter(pk=kurul.pk).update(
        status=AssemblyStatus.CAGRILDI,
        called_by=AssemblyCaller.YONETIM_KURULU,
        call_reason="Uydurma.",
    )
    veri = cagri()
    assert (veri["cagrildi"], veri["gecikti"], veri["metin"]) == (True, False, "")
    GeneralAssembly.objects.filter(pk=kurul.pk).update(status=AssemblyStatus.IPTAL)
    OabTerm.objects.filter(pk=donem.pk).update(
        status=TermStatus.KAPANISTA, end_date=date(2026, 12, 5)
    )
    assert cagri()["gecikti"] is False


@pytest.mark.kural_davranis(f"{YK}.olaganustu_cagri_ay")
def test_hepsi_ayni_gun_dusen_kurulda_tetik_vardir() -> None:
    donem = o.donem()
    for uyelik in o.yk_kurulu(donem):
        OrganMembership.objects.filter(pk=uyelik.pk).update(start_date=None)
        uyelik.refresh_from_db()
        uyelik_gecisleri.uyeligi_dusur(uyelik, drop_kind="ISTIFA", end_date=date(2026, 11, 10))
    assert yk_toplantilari.yeter_sayi_alti_gunu(donem, gun=date(2026, 12, 1)) == date(2026, 11, 10)
