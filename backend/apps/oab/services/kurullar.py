"""Karar defteri, kurul toplantısı, katılım ve karar taslağı (tasarım §5.2.4, §5.2.8; plan F1c-5).

Ekransız yapı taşlarıdır (plan "F1c uygulama kararları"): yönetim kurulu görev bölümü ve yedek
çağrısı (6. adım) toplantı, katılım ve karar taslağını bunlarla yazar; karar defterinin geçiş kaydı
(son sıra no ve sayfa) 8. adımın sihirbazındadır. Rol kapıları o adımların uçlarındadır.

Toplantının sonucu dışında kural kullanmazlar (`yazma_kapisi()` çağrılmaz): kararın kabulü ve reddi,
deftere işleme ve sakat karar `kararlar`, defterlerin kaydı ve durumu `defterler` servisindedir (F3a-3).
Dönemli kayıt dönem kilidinden geçer (O2); her yazım veriyle aynı işlemde iz satırı yazar.

Öteki kurallı servis karar defterinin noter tasdikidir (`tasdik_denetimi`, `yonetim_kurulu.karar_defteri_noter_
tasdiki`, md. 23/2; plan F1c 8. adım notları): kayıt yazmaz, defterin uyum satırını `uyum.denetle` ile
yazar (o da `yazma_kapisi()`'ndan geçer). Konu defterdir, gerekçe defter başına birdir (O3): geçiş
kurulumu (8. adım) ve "deftere işlendi" işareti (`kararlar.deftere_isle`) aynı kimlik ve kök nedenle denetler.

KARAR TASLAĞI. Yönetim kurulu toplantısına her türde karar taslağı yazılır (F3a-3; bağlı akışları kendi
fazlarındadır). Görev bölümü kararını görev bölümü kaydı açar (`gorev_bolumu`): başka toplantıya yalnız
defterde yazılı görev bölümü kararını düzelten karar olarak yazılır. Denetleme Kurulu toplantısına yalnız
görev bölümü kararı yazılır. Düzeltme kararı (`amends`) yalnız defterde yazılı kararı düzeltir.
Yedek çağırma kararı yalnız yönetim kurulu toplantısına yazılır: Denetleme Kurulunun yedeği karar
olmadan, program yöneticisinin üyelik kaydıyla çağrılır (md. 14/6; tasarım E65). Katılım yalnız
görevdeki asıla yazılır (seçilmiş asıl ya da yedekten çağrılan; `selectors.gorevdeki_asil_mi`):
çağrılmamış yedek kurulun üyesi değildir, katılımı yeter sayıyı ve devamsızlık zincirini bozar
(md. 12/1, 12/3, 13/6).
Kararın varsayılanı `TASLAK`'tır: program karar defterinin yerine geçmez, karar defterine el ile
yazılır (md. 13/5).

TOPLANTININ SONUCU (tasarım §7.2; plan F3a-2): `PLANLANDI → YAPILDI | YETER_SAYI_YOK | IPTAL`; durum
makinesi modeldedir (`BoardMeeting.save`). İlk ikisinde toplantı günü görevdeki her asıl üyenin
katılım satırı aranır (sert, kullanıcı kararı S5; devamsızlık sayımı); kadro bugünün değil toplantı
gününündür (`_gunun_kadrolari`), sonradan girilen toplantı da doğru sayılır. Toplantı
planlanandan başka gün yapıldıysa katılım o günle yazılır (`katilim_toplu_yaz(gun=…)`); sayım yalnız
toplantı günü görevde olanın satırını sayar, planlanan güne göre yazılmış öteki satır sayılmaz.
Kadro o gün değiştiyse (düşme, yedek çağrısı, olağanüstü seçim) günün başındaki ya da sonundaki
kadrodan birinin satırları tam olmalıdır; katılan da tek kadrodan sayılır. Günü gelmemiş ya da birlik döneminin dışına düşen sonuç uyarı + gerekçedir. Yönetim
kurulunda `YAPILDI` toplantı yeter sayısını ister (`yonetim_kurulu.toplanti_yeter_sayi`, md. 13/3;
sert, hesap bütünlüğü; çağrılmış yedek asıl sayılır), altı `YETER_SAYI_YOK`'tur; Denetleme Kurulunda
bu yeter sayı aranmaz. `IPTAL` gerekçelidir. Yapılmamış toplantının karar taslakları iptal olur ve
ona taslak yazılmaz. Görev bölümü toplantısı da bu geçişten geçer (`gorev_bolumu`).

TASLAĞIN İPTALİ (6. adım): durum makinesi modeldedir (`BoardDecision.save`); `karar_durumu_yaz` yalnız
taslağı iptal eder (`TASLAK → IPTAL`), öteki geçişler `kararlar` servisindedir.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import date, datetime
from typing import Any, Final

from django.db import transaction
from django.db.models import Max
from django.utils import timezone

from apps.oab import selectors
from apps.oab.kurallar import VERI_YOK, kural, yazma_kapisi
from apps.oab.models import (
    BoardDecision,
    BoardMeeting,
    BoardMeetingAttendance,
    BookCertifier,
    BookKind,
    DecisionKind,
    DecisionStatus,
    KararDurumuGecersiz,
    MeetingKind,
    MeetingStatus,
    MembershipRole,
    MembershipStatus,
    OabTerm,
    OfficialBook,
    OrganMembership,
    OrganType,
)
from apps.oab.models.kurul import DEFTERDEKI_KARAR_DURUMLARI, KURUL_ORGANLARI
from apps.oab.services import donem_kilidi, iz, uyum
from apps.okul import denetim_izi

TOPLANTI_ORGANI_GECERSIZ = "Toplantı yalnız yönetim kurulu ve Denetleme Kurulu için kaydedilir."
TOPLANTI_TURU_GECERSIZ = "Toplantı türü geçersiz."
TOPLANTI_IPTAL = "İptal edilmiş toplantıya kayıt yazılmaz."
KATILIM_UYELIGI_TUTMUYOR = "Katılım yalnız toplantının dönemindeki aynı kurulun üyeliğine yazılır."
KATILIM_SECILMEMIS = "Katılım yalnız seçilmiş üyeye yazılır."
KATILIM_GOREVDEKI_ASIL_DEGIL = (
    "Katılım yalnız görevdeki asıl üyeye yazılır; çağrılmamış yedeğe yazılmaz."
)
OZURLU_KATILIM = "Katılan üye özürlü sayılmaz."
KARAR_TURU_GECERSIZ = "Kararın türü geçersiz."
DK_KARARI_YALNIZ_GOREV_BOLUMU = "Denetleme Kurulu toplantısına yalnız görev bölümü kararı yazılır."
GOREV_BOLUMU_KARARI_KAYITTAN = (
    "Görev bölümü kararının taslağı görev bölümü kaydıyla açılır; başka toplantıya yalnız defterdeki "
    "görev bölümü kararını düzelten karar yazılır."
)
DUZELTILEN_KARAR_DEFTERDE_DEGIL = (
    "Düzeltme kararı yalnız defterde yazılı kararı düzeltir; deftere işlenmemiş kararın kendisi "
    "düzeltilir ya da taslağı iptal edilir."
)
DUZELTILEN_KARAR_BASKA_KURULUN = "Düzeltilen karar aynı kurulun kararı olmalıdır."
#: Yürürlükteki ya da sonucu beklenen kararın durumları (reddedilen, iptal edilen ve sakat karar dışında).
GECERLI_KARAR_DURUMLARI: Final = (
    DecisionStatus.DEFTERE_ISLENDI,
    DecisionStatus.KABUL_EDILDI,
    DecisionStatus.TASLAK,
)
#: Yeter sayısı bulunmayan kararın yolu (plan F3 U6): ret iletilerine eklenir.
SAKAT_YOLU: Final = "Karar, karar defterinde fiilen yazılıysa defterde sakat karar olarak girilir."
#: Görev bölümü kaydının kararı reddedilince ya da iptal edilince görevler dayanaksız kalır (akış satırı).
GOREV_DAYANAKSIZ_AKISI: Final = "akis.gorev_bolumu_dayanaksiz"
GOREV_DAYANAKSIZ: Final = (
    "Bu karar yönetim kurulunun kayıtlı görev bölümünün dayanağıdır; karar düşünce görevler kayıtta "
    "yürürlükte kalır. Görev bölümünü yeniden kaydedin (program uyarısıdır, Yönetmelik hükmü değildir)."
)
YEDEK_CAGIRMA_YALNIZ_YK = "Yedek çağırma kararı yalnız yönetim kurulu toplantısına yazılır."
TASDIK_MAKAMI_GECERSIZ = "Tasdik eden makam geçersiz."
KATILIM_O_GUN_GOREVDE_DEGIL = "Katılım yalnız toplantı günü görevde olan asıl üyeye yazılır."
KATILIM_TEKRAR = "Bir üyenin katılım satırı bir kez girilir."
TOPLANTI_PLANLANMIS_DEGIL = "Yalnız planlanmış toplantının sonucu yazılır."
KATILIM_EKSIK = (
    "Toplantı günü görevdeki her asıl üyenin katılım satırı (katıldı, özürlü ya da özürsüz) "
    "girilmeden toplantının sonucu kaydedilmez."
)
GOREVDE_ASIL_YOK = "Toplantı günü bu kurulun görevde asıl üyesi yok; toplantının gününü denetleyin."
YETER_SAYI_YALNIZ_YK = (
    "Yeter sayı sağlanamadı sonucu yalnız yönetim kurulu toplantısına yazılır (md. 13/3)."
)
YETER_SAYI_VAR = "Toplantı yeter sayısı sağlanmış; toplantı yapıldı olarak kaydedilir."
YETER_SAYISIZ_TASLAK = (
    "Yeter sayısı sağlanamayan toplantıda karar alınamaz; toplantıya karar taslağı yazılmaz (md. 13/3). "
    f"{SAKAT_YOLU}"
)
TOPLANTI_IPTAL_GEREKCESI = "Toplantının iptal gerekçesi yazılmalıdır."
DUZELTME_SONUCU_DEGISTIRIR = (
    "Bu düzeltme toplantının yeter sayı sonucunu değiştirir; kaydedilmiş sonuçla çelişen katılım "
    "yazılmaz."
)
DUZELTME_OYLARLA_CELISIR = (
    "Bu düzeltme toplantıya katılanların sayısını, kararlarda yazılı oyların altına düşürür; oylarla "
    "çelişen katılım yazılmaz (hesap bütünlüğü)."
)
ILERI_TARIHLI_TOPLANTI_AKISI: Final = "akis.kurul_ileri_tarihli_toplanti"
ILERI_TARIHLI_TOPLANTI: Final = (
    "Toplantının günü ({gun}) henüz gelmedi; sonucu toplantı yapıldıktan sonra girilir. Kayıt "
    "gerekçesiyle geçer (program uyarısıdır)."
)
DONEM_DISI_TOPLANTI_AKISI: Final = "akis.kurul_donem_disi_toplanti"
DONEM_DISI_TOPLANTI: Final = (
    "Toplantının günü ({gun}) bu birlik döneminin tarihleri dışında; dönemi ve günü denetleyin. Kayıt "
    "gerekçesiyle geçer (program uyarısıdır)."
)
KARAR_GECISI_YALNIZ_IPTAL = (
    "Bu işlem yalnız taslağı iptal eder; kararın sonucu oylarıyla, deftere işlenmesi defter bilgisiyle "
    "yazılır."
)


@dataclass(frozen=True, slots=True)
class KatilimSatiri:
    """Toplantıda bir üyenin katılımı (katıldı · özürlü · özürsüz; özrün nedeni tutulmaz)."""

    uyelik: OrganMembership
    present: bool
    excused: bool = False


@transaction.atomic
def karar_defteri_olustur(
    *,
    certified_by: str = "",
    certified_on: date | None = None,
    certification_no: str = "",
    page_count: int | None = None,
    last_no_before_program: int | None = None,
    last_page_before_program: int | None = None,
    opened_on: date | None = None,
) -> OfficialBook:
    """Karar defteri kaydı (`OLUSTUR`). Dönemsizdir; tasdik bilgisi boş bırakılabilir (§7.9 adım 4)."""
    if certified_by and certified_by not in BookCertifier.values:
        raise ValueError(TASDIK_MAKAMI_GECERSIZ)
    hesap = iz.yazar_hesabi()
    defter = OfficialBook.objects.create(
        kind=BookKind.KARAR_DEFTERI,
        certified_by=certified_by,
        certified_on=certified_on,
        certification_no=certification_no,
        page_count=page_count,
        last_no_before_program=last_no_before_program,
        last_page_before_program=last_page_before_program,
        opened_on=opened_on,
        created_by_id=hesap,
        updated_by_id=hesap,
    )
    denetim_izi.degisiklik(defter, onceki=None)
    return defter


#: Karar defterinin noter tasdiki (md. 23/2; modül başlığı). Düz atama: D6'nın statik taraması
#: `uyum.denetle(TASDIK_KURALI, …)` çağrısının kimliğini bu satırdan okur.
TASDIK_KURALI = "yonetim_kurulu.karar_defteri_noter_tasdiki"


def tasdik_kok_nedeni(defter: OfficialBook) -> str:
    """Karar defterinin tasdik sapmasının kök nedeni: defter başına bir gerekçe (§5 O3)."""
    return f"karar_defteri:{defter.pk}"


def tasdik_gozlenen(defter: OfficialBook) -> Any:
    """Kuralın gözlenen değeri: tasdik eden makam. Makam ya da tasdik günü girilmemişse `VERI_YOK`;
    kural `eksik_veri: sapma`dır, eksik tasdik bilgisi de uyarı + gerekçedir."""
    if not defter.certified_by or defter.certified_on is None:
        return VERI_YOK
    return defter.certified_by


def tasdik_denetimi(
    defter: OfficialBook, *, donem: OabTerm, gerekce: str = "", tarih: date | None = None
) -> uyum.UyumSonucu:
    """Karar defterinin noter tasdiki (md. 23/2): noter tasdiki ve günü girilmişse uygun (açık satır
    kapanır); tasdik bilgisi eksikse ya da il/ilçe millî eğitim müdürlüğü tasdiki girilmişse uyarı +
    gerekçe. Konu defterdir; gerekçe defterin kök nedenine bağlanır, aynı defterde yeniden sorulmaz.
    `tarih` olay günüdür (defterin kullanıldığı gün; verilmezse bugün)."""
    return uyum.denetle(
        TASDIK_KURALI,
        tasdik_gozlenen(defter),
        donem=donem,
        konu=defter,
        tarih=tarih if tarih is not None else timezone.localdate(),
        gerekce=uyum.Gerekce(metin=gerekce, kok_neden=tasdik_kok_nedeni(defter)),
    )


@transaction.atomic
def toplanti_olustur(
    *,
    donem: OabTerm,
    organ: str,
    kind: str,
    scheduled_at: datetime | None = None,
    place: str = "",
    agenda: str = "",
) -> BoardMeeting:
    """Kurul toplantısı kaydı (`PLANLANDI`); toplantı no'su dönem ve organ içinde sıradır."""
    if organ not in KURUL_ORGANLARI:
        raise ValueError(TOPLANTI_ORGANI_GECERSIZ)
    if kind not in MeetingKind.values:
        raise ValueError(TOPLANTI_TURU_GECERSIZ)
    guncel = OabTerm.objects.select_related("rule_package").get(pk=donem.pk)
    donem_kilidi.yazma_denetimi(guncel)
    son = BoardMeeting.objects.filter(term=guncel, organ=organ).aggregate(son=Max("meeting_no"))
    hesap = iz.yazar_hesabi()
    toplanti = BoardMeeting.objects.create(
        term=guncel,
        organ=organ,
        meeting_no=(son["son"] or 0) + 1,
        kind=kind,
        scheduled_at=scheduled_at,
        place=place,
        agenda=agenda,
        created_by_id=hesap,
        updated_by_id=hesap,
    )
    denetim_izi.degisiklik(toplanti, onceki=None)
    return toplanti


def toplanti_gunu(toplanti: BoardMeeting) -> date:
    """Toplantının yerel günü: yapıldıysa yapıldığı, değilse planlanan gün; ikisi de yoksa bugün."""
    an = toplanti.held_at or toplanti.scheduled_at
    return timezone.localdate() if an is None else timezone.localtime(an).date()


def karar_gunu(karar: BoardDecision) -> date | None:
    """Kararın günü: yazılmışsa karar günü, değilse toplantının yapıldığı gün; toplantı yapılmadıysa
    `None`."""
    if karar.decision_date is not None:
        return karar.decision_date
    an = karar.meeting.held_at
    return None if an is None else timezone.localtime(an).date()


def _yazilabilir_toplanti(toplanti: BoardMeeting) -> BoardMeeting:
    guncel = BoardMeeting.objects.select_related("term__rule_package").get(pk=toplanti.pk)
    donem_kilidi.yazma_denetimi(guncel.term)
    if guncel.status == MeetingStatus.IPTAL:
        raise ValueError(TOPLANTI_IPTAL)
    return guncel


def _planlanmis_toplanti(toplanti: BoardMeeting) -> BoardMeeting:
    guncel = _yazilabilir_toplanti(toplanti)
    if guncel.status != MeetingStatus.PLANLANDI:
        raise ValueError(TOPLANTI_PLANLANMIS_DEGIL)
    return guncel


def o_gun_gorevde_mi(uye: OrganMembership, gun: date) -> bool:
    """Üye o gün görevdeki asıl mıydı? Seçilme, çağrı ve düşme günleri dahildir."""
    baslangic = uye.promoted_on or uye.start_date
    return (
        uye.status in (MembershipStatus.SECILDI, MembershipStatus.DUSTU)
        and selectors.gorevdeki_asil_mi(uye)
        and (baslangic is None or baslangic <= gun)
        and (uye.end_date is None or uye.end_date >= gun)
    )


def _gunun_kadrolari(
    toplanti: BoardMeeting, gun: date
) -> tuple[list[OrganMembership], list[OrganMembership]]:
    """Kurulun o günkü iki kadrosu: günün başındaki (o gün düşen dahil, o gün seçilen ve çağrılan
    hariç) ve günün sonundaki (tersi). Kadro o gün değişmediyse ikisi aynıdır; toplantının hangisinden
    önce yapıldığını program bilmez (modül başlığı)."""
    gorevde = [
        u
        for u in selectors.membership_list(toplanti.term, toplanti.organ)
        if o_gun_gorevde_mi(u, gun)
    ]
    return (
        [u for u in gorevde if (u.promoted_on or u.start_date) != gun],
        [u for u in gorevde if u.end_date != gun],
    )


def _katilim_kadrosunu_ara(toplanti: BoardMeeting, gun: date) -> None:
    """Toplantı günü görevdeki asılların hepsinin katılım satırı olmalıdır (sert; S5). Kadro o gün
    değiştiyse iki kadrodan birinin tam olması yeter; görev bölümünü günün sonundaki kurul yapar."""
    once, sonra = _gunun_kadrolari(toplanti, gun)
    kadrolar = [sonra] if toplanti.kind == MeetingKind.GOREV_BOLUMU else [once, sonra]
    dolu = [{u.pk for u in kadro} for kadro in kadrolar if kadro]
    if not dolu:
        raise ValueError(GOREVDE_ASIL_YOK)
    yazilan = set(toplanti.attendances.values_list("membership_id", flat=True))
    if not any(kadro <= yazilan for kadro in dolu):
        raise ValueError(KATILIM_EKSIK)


def _katilan_sayisi(toplanti: BoardMeeting, gun: date) -> int:
    """Toplantı günü görevde olup katılan kişi sayısı (yeter sayı kişiyi sayar;
    `selectors.kadro_sayilari` gibi). Kadro o gün değiştiyse iki kadrodan katılanı çok olan sayılır:
    düşen üye ile yerine çağrılan yedek aynı koltuktur, birlikte sayılmaz."""
    katilan = set(toplanti.attendances.filter(present=True).values_list("membership_id", flat=True))
    return max(
        len({u.person_id for u in kadro if u.pk in katilan})
        for kadro in _gunun_kadrolari(toplanti, gun)
    )


def katilan_sayisi(toplanti: BoardMeeting) -> int:
    """Sonucu yazılmış toplantıya katılan üye sayısı (kararın oylarının üst sınırı)."""
    return _katilan_sayisi(toplanti, toplanti_gunu(toplanti))


def _oylar_sigiyor_mu(toplanti: BoardMeeting, gun: date) -> bool:
    """Toplantının oyları yazılmış her kararında kabul ve ret toplamı katılanı aşmıyor mu?"""
    katilan = _katilan_sayisi(toplanti, gun)
    return all(
        (kabul or 0) + (ret or 0) <= katilan
        for kabul, ret in toplanti.decisions.values_list("votes_for", "votes_against")
    )


def _toplanti_ani(toplanti: BoardMeeting) -> datetime:
    return toplanti.held_at or toplanti.scheduled_at or timezone.now()


def _sonraki_gorev_bolumu_ani(toplanti: BoardMeeting) -> datetime | None:
    """Aynı kurulun bu toplantıdan sonra yapılmış ilk görev bölümünün anı."""
    return (
        BoardMeeting.objects.filter(
            term=toplanti.term_id,
            organ=toplanti.organ,
            kind=MeetingKind.GOREV_BOLUMU,
            status=MeetingStatus.YAPILDI,
            held_at__gt=_toplanti_ani(toplanti),
        )
        .exclude(pk=toplanti.pk)
        .order_by("held_at")
        .values_list("held_at", flat=True)
        .first()
    )


def toplantidaki_gorev(
    toplanti: BoardMeeting, uye: OrganMembership, satir: BoardMeetingAttendance | None
) -> str:
    """Üyenin toplantıdaki görevi; bilinmiyorsa boş dize. Katılım satırında saklanan görev esastır.
    Saklanmamışsa üyelikteki görev, ancak toplantıdan sonra görev bölümü yapılmadıysa o günkü görevdir."""
    if satir is not None and satir.role:
        return str(satir.role)
    return "" if _sonraki_gorev_bolumu_ani(toplanti) is not None else str(uye.role)


def _katilim_gorevini_yaz(satir: BoardMeetingAttendance, gorev: str) -> None:
    if satir.role == gorev:
        return
    onceki = denetim_izi.anlik(satir)
    satir.role = gorev
    satir.updated_by_id = iz.yazar_hesabi()
    satir.save(update_fields=["role", "updated_at", "updated_by"])
    denetim_izi.degisiklik(satir, onceki=onceki)


def _gorevleri_sakla(toplanti: BoardMeeting) -> None:
    """Sonucu yazılan toplantının katılım satırlarına üyelerin görevini koyar. Görev bölümü toplantısında
    görevler sonuçtan sonra verilir: orada `gorev_bolumundeki_gorevleri_sakla` yazar."""
    if toplanti.kind == MeetingKind.GOREV_BOLUMU:
        return
    for satir in toplanti.attendances.select_related("membership").order_by("pk"):
        _katilim_gorevini_yaz(satir, toplantidaki_gorev(toplanti, satir.membership, satir))


def gorev_bolumundeki_gorevleri_sakla(
    gorev_bolumu: BoardMeeting, atamalar: Mapping[str, OrganMembership], *, butun_gorevler: bool
) -> None:
    """Görev bölümünün verdiği görevleri katılım satırlarına işler; görevler üyeliklere dağıtılmadan ÖNCE
    çağrılır. Görev bölümü geç girildiyse ondan sonra (varsa sonraki görev bölümünden önce) yapılmış
    toplantıların satırları da yenilenir.

    Yalnız verilen görevler değişir: görev verilen üye görevi alır, o görevin önceki sahibi (bu arada
    düşmüş olsa da) üye olur, öteki satır kendi görevinde kalır. Üyelikteki görev kopyalanmaz: sonraki bir
    görev bölümünün görevi olabilir. `butun_gorevler`: kurulun bütün görevleri verildi; önceki görevi
    bilinmeyen öteki üyeler de üyedir."""
    toplantilar = BoardMeeting.objects.filter(
        term=gorev_bolumu.term_id,
        organ=gorev_bolumu.organ,
        status__in=(MeetingStatus.YAPILDI, MeetingStatus.YETER_SAYI_YOK),
        held_at__gt=_toplanti_ani(gorev_bolumu),
    ).exclude(pk=gorev_bolumu.pk)
    sonraki = _sonraki_gorev_bolumu_ani(gorev_bolumu)
    if sonraki is not None:
        toplantilar = toplantilar.filter(held_at__lt=sonraki)
    yeni_gorevler = {uye.pk: str(gorev) for gorev, uye in atamalar.items()}
    verilen = set(yeni_gorevler.values())
    for toplanti in (gorev_bolumu, *toplantilar.order_by("held_at", "pk")):
        for satir in toplanti.attendances.select_related("membership").order_by("pk"):
            gorev = toplantidaki_gorev(toplanti, satir.membership, satir)
            if satir.membership_id in yeni_gorevler:
                gorev = yeni_gorevler[satir.membership_id]
            elif gorev in verilen or (butun_gorevler and not gorev):
                gorev = str(MembershipRole.UYE)
            _katilim_gorevini_yaz(satir, gorev)


def _yeter_sayi_var_mi(toplanti: BoardMeeting, gun: date) -> bool:
    esik = int(kural("yonetim_kurulu.toplanti_yeter_sayi", tarih=gun, donem=toplanti.term))
    return _katilan_sayisi(toplanti, gun) >= esik


def _yeter_sayiyi_ara(toplanti: BoardMeeting, gun: date) -> None:
    """Yönetim kurulunun toplantı yeter sayısı (md. 13/3; sert, hesap bütünlüğü). Hüküm yönetim
    kurulunundur; Denetleme Kurulu toplantısında aranmaz (md. 14)."""
    if toplanti.organ == OrganType.YONETIM_KURULU:
        uyum.denetle(
            "yonetim_kurulu.toplanti_yeter_sayi",
            _katilan_sayisi(toplanti, gun),
            donem=toplanti.term,
            konu=toplanti,
            tarih=gun,
        )


def _gun_denetimi(toplanti: BoardMeeting, gun: date, gerekce: uyum.Gerekce | None) -> None:
    """Sonucu yazılan toplantının günü bugünden sonraysa ya da birlik döneminin dışındaysa akış sapması
    (uyarı + gerekçe; genel kuruldaki gibi). Görev bölümü toplantısı da bundan geçer."""
    donem = toplanti.term
    if (donem.start_date is not None and gun < donem.start_date) or (
        donem.end_date is not None and gun > donem.end_date
    ):
        uyum.akis_sapmasi(
            DONEM_DISI_TOPLANTI_AKISI,
            DONEM_DISI_TOPLANTI.format(gun=gun.strftime("%d.%m.%Y")),
            donem=donem,
            konu=toplanti,
            gerekce=gerekce,
        )
    if gun <= timezone.localdate():
        return
    uyum.akis_sapmasi(
        ILERI_TARIHLI_TOPLANTI_AKISI,
        ILERI_TARIHLI_TOPLANTI.format(gun=gun.strftime("%d.%m.%Y")),
        donem=toplanti.term,
        konu=toplanti,
        gerekce=gerekce,
    )


def _durumu_yaz(toplanti: BoardMeeting, durum: str, alanlar: Mapping[str, Any]) -> BoardMeeting:
    onceki = denetim_izi.anlik(toplanti)
    toplanti.status = durum
    for ad, deger in alanlar.items():
        setattr(toplanti, ad, deger)
    toplanti.updated_by_id = iz.yazar_hesabi()
    toplanti.save(update_fields=[*alanlar, "status", "updated_at", "updated_by"])
    denetim_izi.degisiklik(toplanti, onceki=onceki)
    return toplanti


def _taslaklari_iptal_et(toplanti: BoardMeeting) -> None:
    """Yapılmamış toplantının karar taslakları aynı işlemde iptal olur: geçerli karar yalnız yapılmış
    toplantıda alınır (md. 13/3)."""
    for karar in toplanti.decisions.filter(status=DecisionStatus.TASLAK).order_by("pk"):
        karar_durumu_yaz(karar, DecisionStatus.IPTAL)


@transaction.atomic
def toplanti_yapildi(
    toplanti: BoardMeeting, *, held_at: datetime, gerekce: uyum.Gerekce | None = None
) -> BoardMeeting:
    """`PLANLANDI → YAPILDI` (`DURUM`): o gün görevdeki her asılın katılım satırı (sert) ve yönetim
    kurulunda toplantı yeter sayısı (md. 13/3; sert) aranır."""
    yazma_kapisi()
    guncel = _planlanmis_toplanti(toplanti)
    gun = timezone.localtime(held_at).date()
    _katilim_kadrosunu_ara(guncel, gun)
    _yeter_sayiyi_ara(guncel, gun)
    _gun_denetimi(guncel, gun, gerekce)
    guncel = _durumu_yaz(guncel, MeetingStatus.YAPILDI, {"held_at": held_at})
    _gorevleri_sakla(guncel)
    return guncel


@transaction.atomic
def toplanti_yeter_sayi_yok(
    toplanti: BoardMeeting, *, held_at: datetime, gerekce: uyum.Gerekce | None = None
) -> BoardMeeting:
    """`PLANLANDI → YETER_SAYI_YOK` (`DURUM`; yalnız yönetim kurulu): katılım satırları yine zorunludur
    (devamsızlık sayımı); katılan yeter sayıyı buluyorsa bu sonuç yazılmaz (hesap bütünlüğü)."""
    yazma_kapisi()
    guncel = _planlanmis_toplanti(toplanti)
    if guncel.organ != OrganType.YONETIM_KURULU:
        raise ValueError(YETER_SAYI_YALNIZ_YK)
    gun = timezone.localtime(held_at).date()
    _katilim_kadrosunu_ara(guncel, gun)
    if _yeter_sayi_var_mi(guncel, gun):
        raise ValueError(YETER_SAYI_VAR)
    _gun_denetimi(guncel, gun, gerekce)
    guncel = _durumu_yaz(guncel, MeetingStatus.YETER_SAYI_YOK, {"held_at": held_at})
    _gorevleri_sakla(guncel)
    _taslaklari_iptal_et(guncel)
    return guncel


@transaction.atomic
def toplanti_iptal_et(toplanti: BoardMeeting, *, cancel_reason: str) -> BoardMeeting:
    """`PLANLANDI → IPTAL` (`DURUM`): gerekçe zorunludur (sert, O1)."""
    guncel = _planlanmis_toplanti(toplanti)
    neden = cancel_reason.strip()
    if not neden:
        raise ValueError(TOPLANTI_IPTAL_GEREKCESI)
    guncel = _durumu_yaz(guncel, MeetingStatus.IPTAL, {"cancel_reason": neden})
    _taslaklari_iptal_et(guncel)
    return guncel


def _katilim_satirini_dogrula(
    toplanti: BoardMeeting, satir: KatilimSatiri, gun: date
) -> OrganMembership:
    """Satırın üyesi toplantının dönemindeki aynı kurulun, o gün görevdeki asılı olmalıdır. Toplantıdan
    sonra düşen üyenin satırı yazılır (o gün düşen dahil); sonradan çağrılan yedeğinki yazılmaz."""
    uye = OrganMembership.objects.get(pk=satir.uyelik.pk)
    if (uye.term_id, uye.organ) != (toplanti.term_id, toplanti.organ):
        raise ValueError(KATILIM_UYELIGI_TUTMUYOR)
    if uye.status not in (MembershipStatus.SECILDI, MembershipStatus.DUSTU):
        raise ValueError(KATILIM_SECILMEMIS)
    if not selectors.gorevdeki_asil_mi(uye):
        raise ValueError(KATILIM_GOREVDEKI_ASIL_DEGIL)
    if not o_gun_gorevde_mi(uye, gun):
        raise ValueError(KATILIM_O_GUN_GOREVDE_DEGIL)
    if satir.present and satir.excused:
        raise ValueError(OZURLU_KATILIM)
    return uye


def _katilim_satirini_yaz(
    toplanti: BoardMeeting, uye: OrganMembership, *, present: bool, excused: bool
) -> BoardMeetingAttendance:
    hesap = iz.yazar_hesabi()
    satir = BoardMeetingAttendance.objects.filter(meeting=toplanti, membership=uye).first()
    if satir is None:
        satir = BoardMeetingAttendance.objects.create(
            meeting=toplanti,
            membership=uye,
            present=present,
            excused=excused,
            # Sonucu yazılmamış toplantıda görev sonuçla birlikte konur (`_gorevleri_sakla`).
            role=(
                ""
                if toplanti.status == MeetingStatus.PLANLANDI
                else toplantidaki_gorev(toplanti, uye, None)
            ),
            created_by_id=hesap,
            updated_by_id=hesap,
        )
        denetim_izi.degisiklik(satir, onceki=None)
        return satir
    if (satir.present, satir.excused) == (present, excused):
        return satir
    onceki = denetim_izi.anlik(satir)
    satir.present, satir.excused = present, excused
    satir.updated_by_id = hesap
    satir.save(update_fields=["present", "excused", "updated_at", "updated_by"])
    denetim_izi.degisiklik(satir, onceki=onceki)
    return satir


@transaction.atomic
def katilim_toplu_yaz(
    toplanti: BoardMeeting, satirlar: Sequence[KatilimSatiri], *, gun: date | None = None
) -> list[BoardMeetingAttendance]:
    """Toplantının katılım satırlarını yazar ya da günceller: önce bütün satırlar doğrulanır, biri
    geçersizse hiçbiri yazılmaz (plan F3 U5). Sonucu yazılmış toplantıda düzeltme yapılabilir; yönetim
    kurulu toplantısının yeter sayı sonucunu değiştiren ya da katılanı kararlarda yazılı oyların altına
    düşüren düzeltme yazılmaz (hesap bütünlüğü).

    `gun` planlanmış toplantının yapıldığı gündür (planlanandan başka günse); sonucu yazılmış toplantıda
    gün kayıttakidir."""
    guncel = _yazilabilir_toplanti(toplanti)
    planli = guncel.status == MeetingStatus.PLANLANDI
    if not planli or gun is None:
        gun = toplanti_gunu(guncel)
    kimlikler = [satir.uyelik.pk for satir in satirlar]
    if len(set(kimlikler)) != len(kimlikler):
        raise ValueError(KATILIM_TEKRAR)
    uyeler = [_katilim_satirini_dogrula(guncel, satir, gun) for satir in satirlar]
    # Sonuç sonraki bir üyelik kaydıyla (ör. geriye dönük düşme) zaten çelişiyorsa düzeltme engellenmez:
    # yalnız sonucu bu düzeltme bozuyorsa yazılmaz.
    yapildi = guncel.status == MeetingStatus.YAPILDI
    denetlenir = (
        guncel.organ == OrganType.YONETIM_KURULU
        and not planli
        and _yeter_sayi_var_mi(guncel, gun) == yapildi
    )
    oylar_denetlenir = not planli and _oylar_sigiyor_mu(guncel, gun)
    yazilan = [
        _katilim_satirini_yaz(guncel, uye, present=satir.present, excused=satir.excused)
        for uye, satir in zip(uyeler, satirlar, strict=True)
    ]
    if denetlenir and _yeter_sayi_var_mi(guncel, gun) != yapildi:
        raise ValueError(DUZELTME_SONUCU_DEGISTIRIR)
    if oylar_denetlenir and not _oylar_sigiyor_mu(guncel, gun):
        raise ValueError(DUZELTME_OYLARLA_CELISIR)
    return yazilan


def katilim_yaz(
    toplanti: BoardMeeting, uyelik: OrganMembership, *, present: bool, excused: bool = False
) -> BoardMeetingAttendance:
    """Tek üyenin katılımı (`katilim_toplu_yaz`; toplantı ve üyelik başına tek satır)."""
    (satir,) = katilim_toplu_yaz(
        toplanti, [KatilimSatiri(uyelik=uyelik, present=present, excused=excused)]
    )
    return satir


def _duzeltilen_karar(toplanti: BoardMeeting, karar: BoardDecision) -> BoardDecision:
    """Düzeltme kararının düzelttiği karar: aynı kurulun, defterde yazılı kararı (tasarım §7.2). Dönemi
    aranmaz: önceki dönemin defterdeki kararı yeni dönemde de düzeltilir."""
    guncel = BoardDecision.objects.select_related("meeting").get(pk=karar.pk)
    if guncel.meeting.organ != toplanti.organ:
        raise ValueError(DUZELTILEN_KARAR_BASKA_KURULUN)
    if guncel.status not in DEFTERDEKI_KARAR_DURUMLARI:
        raise ValueError(DUZELTILEN_KARAR_DEFTERDE_DEGIL)
    return guncel


@transaction.atomic
def karar_taslagi_olustur(
    toplanti: BoardMeeting,
    *,
    kind: str,
    text: str = "",
    decision_date: date | None = None,
    amends: BoardDecision | None = None,
) -> BoardDecision:
    """Karar taslağı (`TASLAK`, `OLUSTUR`; modül başlığı "Karar taslağı")."""
    if kind not in DecisionKind.values:
        raise ValueError(KARAR_TURU_GECERSIZ)
    guncel = _yazilabilir_toplanti(toplanti)
    if guncel.status == MeetingStatus.YETER_SAYI_YOK:
        raise ValueError(YETER_SAYISIZ_TASLAK)
    if guncel.organ != OrganType.YONETIM_KURULU and kind != DecisionKind.GOREV_BOLUMU:
        raise ValueError(
            YEDEK_CAGIRMA_YALNIZ_YK
            if kind == DecisionKind.YEDEK_CAGIRMA
            else DK_KARARI_YALNIZ_GOREV_BOLUMU
        )
    duzeltilen = None if amends is None else _duzeltilen_karar(guncel, amends)
    if (
        kind == DecisionKind.GOREV_BOLUMU
        and guncel.kind != MeetingKind.GOREV_BOLUMU
        and (duzeltilen is None or duzeltilen.kind != DecisionKind.GOREV_BOLUMU)
    ):
        raise ValueError(GOREV_BOLUMU_KARARI_KAYITTAN)
    hesap = iz.yazar_hesabi()
    karar = BoardDecision.objects.create(
        meeting=guncel,
        kind=kind,
        text=text,
        decision_date=decision_date,
        amends=duzeltilen,
        created_by_id=hesap,
        updated_by_id=hesap,
    )
    denetim_izi.degisiklik(karar, onceki=None)
    if kind == DecisionKind.GOREV_BOLUMU and guncel.organ == OrganType.YONETIM_KURULU:
        _gorev_dayanagi_yazildi(guncel)
    return karar


def _son_gorev_bolumu_mu(toplanti: BoardMeeting) -> bool:
    """Dönemin yürürlükteki yönetim kurulu görev bölümü bu toplantının mı (sonradan yenisi yapılmadı mı)?"""
    son = (
        BoardMeeting.objects.filter(
            term=toplanti.term_id,
            organ=toplanti.organ,
            kind=MeetingKind.GOREV_BOLUMU,
            status=MeetingStatus.YAPILDI,
        )
        .order_by("-held_at", "-pk")
        .first()
    )
    return son is not None and son.pk == toplanti.pk


def _gorev_dayanagi_yazildi(toplanti: BoardMeeting) -> None:
    """Yeni görev bölümü kararı dayanaksız kalmış görev bölümünün açık uyarılarını kapatır."""
    for onceki in BoardMeeting.objects.filter(
        term=toplanti.term_id, organ=toplanti.organ, kind=MeetingKind.GOREV_BOLUMU
    ):
        uyum.acik_satiri_kapat(GOREV_DAYANAKSIZ_AKISI, donem=toplanti.term, konu=onceki)


def gorev_dayanagini_denetle(karar: BoardDecision, *, gerekce: uyum.Gerekce | None) -> None:
    """Reddedilen ya da iptal edilen karar yönetim kurulunun kayıtlı görev bölümünün tek dayanağıysa uyarı
    + gerekçe (`GOREV_DAYANAKSIZ_AKISI`; konusu toplantıdır)."""
    toplanti = karar.meeting
    if (
        karar.kind != DecisionKind.GOREV_BOLUMU
        or toplanti.organ != OrganType.YONETIM_KURULU
        or toplanti.kind != MeetingKind.GOREV_BOLUMU
        or toplanti.status != MeetingStatus.YAPILDI
        or not _son_gorev_bolumu_mu(toplanti)
        or toplanti.decisions.filter(
            kind=DecisionKind.GOREV_BOLUMU, status__in=GECERLI_KARAR_DURUMLARI
        )
        .exclude(pk=karar.pk)
        .exists()
    ):
        return
    uyum.akis_sapmasi(
        GOREV_DAYANAKSIZ_AKISI,
        GOREV_DAYANAKSIZ,
        donem=toplanti.term,
        konu=toplanti,
        gerekce=gerekce,
    )


@transaction.atomic
def karar_durumu_yaz(
    karar: BoardDecision, hedef: str, *, gerekce: uyum.Gerekce | None = None
) -> BoardDecision:
    """Taslağın iptali (`DURUM`; modül başlığı "Taslağın iptali"); geçiş modelin durum makinesine
    uymalıdır (`KararDurumuGecersiz`)."""
    guncel = BoardDecision.objects.select_related("meeting__term__rule_package").get(pk=karar.pk)
    if hedef != DecisionStatus.IPTAL:
        raise KararDurumuGecersiz(KARAR_GECISI_YALNIZ_IPTAL)
    donem_kilidi.yazma_denetimi(guncel.meeting.term)
    if guncel.status == hedef:
        return guncel
    if guncel.status == DecisionStatus.TASLAK:
        gorev_dayanagini_denetle(guncel, gerekce=gerekce)
    onceki = denetim_izi.anlik(guncel)
    guncel.status = hedef
    guncel.updated_by_id = iz.yazar_hesabi()
    guncel.save(update_fields=["status", "updated_at", "updated_by"])
    denetim_izi.degisiklik(guncel, onceki=onceki)
    return guncel
