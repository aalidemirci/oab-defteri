"""Yönetim kurulu toplantılarından okunan denetimler: devamsızlık serisi, aylık toplantı ve olağanüstü
çağrı süresi (tasarım §7.2; plan F3a-2, U35, S7; md. 13/3, 13/6, 13/8).

Hiçbiri yazmaz ve saklanmaz, kayıttan hesaplanır (`uyelikler.kadro_uyarilari` gibi). Eşikler kural
paketindendir; dönemin kopyası F3'ün kuralını taşımıyorsa `BilinmeyenKural` çağırana çıkar (plan F3 U1).

"YÖNETİM KURULU TOPLANTISI" (tek tanım; kullanıcı kararı S7): günü gelmiş, `YAPILDI` ya da
`YETER_SAYI_YOK` durumundaki toplantı; tür ayrımı yoktur (görev bölümü ve olağanüstü toplantı da girer).

DEVAMSIZLIK (md. 13/6; `yonetim_kurulu.devamsizlik_siniri`; U35): üyenin görevde olduğu toplantılar
sırayla sayılır; katıldığı ya da özürlü olduğu toplantı seriyi bitirir. Seri sınırı bulduysa sonraki
katılım öneriyi kaldırmaz: hükmün sonucu (görevin sona ermesi) o toplantıda doğmuştur; toplantılar
sonradan girildiğinde de görünür. Satırı olmayan toplantı seriyi belirsiz bırakır: satır özürsüz sayılsa
sınıra ulaşılacaksa sonuç eksik veridir. Yedekten çağrılan üyenin serisi çağrı gününden sonraki
toplantıyla başlar (o günün toplantısı onu çağıran toplantı olabilir); seçildiği günün toplantısı yalnız
satırı yazılmışsa sayılır (olağanüstü seçimin günü önceki kurul toplanmış olabilir). Sonuç
öneridir (`uyelik_gecisleri.oneriler`), üyelik onayla düşer; düşme günü serinin sınırı bulduğu
toplantının günüdür. Denetleme Kurulunda bu hüküm yoktur.

AYLIK TOPLANTI (md. 13/3; `yonetim_kurulu.toplanti_sikligi`): ay, ders yılının en az bir iş gününü
içeren takvim ayıdır; Temmuz ve Ağustos sayılmaz (S7, yorum). Ayın toplantısı hangi birlik döneminde
kaydedilmişse sayılır: genel kurulun ayında önceki kurulun toplantısı yeter. Programa ayın ortasında
başlandıysa o ay denetlenmez (önceki toplantı programda değildir). Süren ayda toplantı yoksa uyarı
değil, beklenen iştir.

OLAĞANÜSTÜ ÇAĞRI (md. 13/8; `yonetim_kurulu.olaganustu_cagri_ay`): görevdeki asıl ve çağrılabilir yedek
sayısı karar yeter sayısının altına düştüğü günden bir takvim ayı. Hiç oluşmamış kurulda tetik yoktur
(kadro uyarısı `kadro_uyarilari`'ndadır). Bitmiş dönemde süre dönemin son gününe kadar sayılır: yeni
genel kurul yeni kurulu seçmiştir.
"""

from __future__ import annotations

import calendar
from dataclasses import dataclass
from datetime import date, timedelta
from typing import Any, Final

from django.utils import timezone

from apps.oab.kurallar import VERI_YOK, kural
from apps.oab.kurallar.erisim import DenetimSonucu, atifli_metin
from apps.oab.kurallar.erisim import denetle as paket_denetle
from apps.oab.models import (
    AssemblyKind,
    AssemblyStatus,
    BoardMeeting,
    BoardMeetingAttendance,
    GeneralAssembly,
    MeetingStatus,
    MembershipStatus,
    OabTerm,
    OrganMembership,
    OrganType,
    TermStatus,
)
from apps.oab.services import takvim
from apps.okul.models import SchoolYear
from apps.okul.services.calendar import closed_periods_from
from shared.working_days import is_closed_day_in

_YK: Final = OrganType.YONETIM_KURULU

#: "Yönetim kurulu toplantısı"nın durumları (S7; modül başlığı).
TOPLANTI_DURUMLARI: Final = (MeetingStatus.YAPILDI, MeetingStatus.YETER_SAYI_YOK)

#: Ders yılı içinde sayılmayan takvim ayları (tasarım §7.2 "yaz tatili ayları dışarıda"; S7).
YAZ_AYLARI: Final = frozenset({calendar.JULY, calendar.AUGUST})

YETER_SAYI_SAGLANAMADI: Final = (
    "Bu ayın yönetim kurulu toplantısında toplantı yeter sayısı sağlanamadı."
)
AY_TOPLANTISI_BEKLENIYOR: Final = "Bu ay yönetim kurulu toplantısı kaydı henüz yok."


# ---------------------------------------------------------------------------
# Devamsızlık (md. 13/6)
# ---------------------------------------------------------------------------
@dataclass(frozen=True, slots=True)
class Devamsizlik:
    """Üyenin devamsızlık denetimi: kural sonucu ve serinin sınırı bulduğu toplantının günü."""

    sonuc: DenetimSonucu
    gun: date | None = None


def _gorevde(uyelik: OrganMembership, gun: date) -> bool:
    """Seriye giren toplantı günü mü (modül başlığı "Devamsızlık")?"""
    if uyelik.end_date is not None and uyelik.end_date <= gun:
        return False
    if uyelik.promoted_on is not None:
        return uyelik.promoted_on < gun
    return uyelik.start_date is None or uyelik.start_date <= gun


def devamsizlik(uyelik: OrganMembership, *, bugun: date | None = None) -> Devamsizlik | None:
    """Üyenin üst üste özürsüz devamsızlığı; yönetim kurulu dışında `None` (modül başlığı)."""
    if uyelik.organ != _YK or uyelik.term_id is None:
        return None
    gun = bugun or timezone.localdate()
    toplantilar = [
        (pk, timezone.localtime(an).date())
        for pk, an in BoardMeeting.objects.filter(
            term_id=uyelik.term_id, organ=_YK, status__in=TOPLANTI_DURUMLARI
        )
        .order_by("held_at", "pk")
        .values_list("pk", "held_at")
        if an is not None
    ]
    satirlar: dict[int, tuple[bool, bool]] = {
        toplanti: (present, excused)
        for toplanti, present, excused in BoardMeetingAttendance.objects.filter(
            membership=uyelik
        ).values_list("meeting_id", "present", "excused")
    }
    sinir = int(kural("yonetim_kurulu.devamsizlik_siniri", tarih=gun, donem=uyelik.term))
    kesin = 0  # kayıtlı özürsüz satırların süren serisi
    olasi = 0  # satırı olmayan toplantı özürsüz sayılsa seri
    belirsiz = False
    sinir_gunu: date | None = None
    for pk, toplanti_gunu in toplantilar:
        if toplanti_gunu > gun or not _gorevde(uyelik, toplanti_gunu):
            continue
        satir = satirlar.get(pk)
        if satir is None and uyelik.start_date == toplanti_gunu:
            continue
        if satir is None:
            kesin, olasi = 0, olasi + 1
        elif any(satir):
            kesin = olasi = 0
        else:
            kesin, olasi = kesin + 1, olasi + 1
        if kesin >= sinir:
            sinir_gunu = toplanti_gunu
            break
        belirsiz = belirsiz or olasi >= sinir
    gozlenen: Any = VERI_YOK if belirsiz and sinir_gunu is None else kesin
    sonuc = paket_denetle(
        "yonetim_kurulu.devamsizlik_siniri", gozlenen, tarih=gun, donem=uyelik.term
    )
    return Devamsizlik(sonuc, sinir_gunu)


# ---------------------------------------------------------------------------
# Aylık toplantı (md. 13/3)
# ---------------------------------------------------------------------------
@dataclass(frozen=True, slots=True)
class AyDurumu:
    """Bir ders ayının toplantı durumu: `TOPLANDI`, `YETER_SAYI_YOK` (bilgi), `TOPLANTI_YOK` (uyarı) ya
    da süren ayda `BEKLENIYOR`; `son_gun` ayın son günüdür."""

    ay: date
    durum: str
    metin: str
    son_gun: date


def _ay_sonu(ay_basi: date) -> date:
    return takvim.ay_ekle(ay_basi, 1) - timedelta(days=1)


def _ilk_ay(donem: OabTerm) -> date | None:
    """Denetimin başladığı ayın ilk günü (modül başlığı "Aylık toplantı")."""
    if donem.start_date is None:
        return None
    baslangic = max(donem.start_date, donem.program_start_date or donem.start_date)
    ay_basi = baslangic.replace(day=1)
    onceki_donem_var = (
        OabTerm.objects.exclude(status=TermStatus.IPTAL)
        .filter(start_date__lt=donem.start_date)
        .exists()
    )
    if baslangic == ay_basi or (baslangic == donem.start_date and onceki_donem_var):
        return ay_basi
    return takvim.ay_ekle(ay_basi, 1)


def ders_ayi_mi(ay_basi: date) -> bool:
    """Ay, bir ders yılının en az bir iş gününü içeriyor mu? (S7; Temmuz ve Ağustos dışarıda)."""
    if ay_basi.month in YAZ_AYLARI:
        return False
    son = _ay_sonu(ay_basi)
    kapali = closed_periods_from(ay_basi)
    for yil in SchoolYear.objects.filter(start_date__lte=son, end_date__gte=ay_basi):
        gun = max(ay_basi, yil.start_date)
        while gun <= min(son, yil.end_date):
            if not is_closed_day_in(gun, kapali, include_school_breaks=False):
                return True
            gun += timedelta(days=1)
    return False


def aylik_toplantilar(donem: OabTerm, *, bugun: date | None = None) -> list[AyDurumu]:
    """Dönemin başlamış ders aylarının toplantı durumu, eskiden yeniye (modül başlığı)."""
    gun = bugun or timezone.localdate()
    ay = _ilk_ay(donem)
    if ay is None:
        return []
    son = min(gun, donem.end_date) if donem.end_date is not None else gun
    aylar: dict[date, set[str]] = {}
    for an, durum in BoardMeeting.objects.filter(
        organ=_YK, status__in=TOPLANTI_DURUMLARI
    ).values_list("held_at", "status"):
        toplanti_gunu = None if an is None else timezone.localtime(an).date()
        if toplanti_gunu is not None and toplanti_gunu <= gun:
            aylar.setdefault(toplanti_gunu.replace(day=1), set()).add(durum)
    sonuclar: list[AyDurumu] = []
    while ay <= son:
        ay_sonu = _ay_sonu(ay)
        if ders_ayi_mi(ay):
            durumlar = aylar.get(ay, set())
            sonuc = paket_denetle(
                "yonetim_kurulu.toplanti_sikligi",
                1 if durumlar else 0,
                tarih=min(ay_sonu, gun),
                donem=donem,
            )
            if MeetingStatus.YAPILDI in durumlar:
                sonuclar.append(AyDurumu(ay, "TOPLANDI", "", ay_sonu))
            elif durumlar:
                sonuclar.append(AyDurumu(ay, "YETER_SAYI_YOK", YETER_SAYI_SAGLANAMADI, ay_sonu))
            elif ay_sonu >= gun:
                sonuclar.append(AyDurumu(ay, "BEKLENIYOR", AY_TOPLANTISI_BEKLENIYOR, ay_sonu))
            elif sonuc["durum"] == "uyari":
                sonuclar.append(AyDurumu(ay, "TOPLANTI_YOK", atifli_metin(sonuc), ay_sonu))
        ay = takvim.ay_ekle(ay, 1)
    return sonuclar


# ---------------------------------------------------------------------------
# Karar yeter sayısının altı: bir ay içinde olağanüstü çağrı (md. 13/8)
# ---------------------------------------------------------------------------
@dataclass(frozen=True, slots=True)
class OlaganustuCagri:
    """md. 13/8'in tetiği: kurulun karar yeter sayısının altına düştüğü gün, çağrının son günü, bugünkü
    kural sonucu ve olağanüstü genel kurulun çağrılıp çağrılmadığı."""

    tetik_gunu: date
    son_gun: date
    cagrildi: bool
    sonuc: DenetimSonucu


def yeter_sayi_alti_gunu(donem: OabTerm, *, gun: date) -> date | None:
    """Görevdeki asıl ve çağrılabilir yedek sayısının karar yeter sayısının altına (kesintisiz olarak)
    düştüğü gün; altında değilse ya da kurul hiç oluşmadıysa `None`."""
    kayitlar = list(
        OrganMembership.objects.filter(
            term=donem, organ=_YK, status__in=(MembershipStatus.SECILDI, MembershipStatus.DUSTU)
        ).values_list("person_id", "start_date", "end_date")
    )
    esik = int(kural("yonetim_kurulu.karar_yeter_sayi", tarih=gun, donem=donem))

    def sayi(olay_gunu: date) -> int:
        return len(
            {
                kisi
                for kisi, baslangic, bitis in kayitlar
                if (baslangic is None or baslangic <= olay_gunu)
                and (bitis is None or bitis > olay_gunu)
            }
        )

    tetik: date | None = None
    gunler = {g for _, baslangic, bitis in kayitlar for g in (baslangic, bitis) if g is not None}
    for olay_gunu in sorted((g for g in gunler if g <= gun), reverse=True):
        if sayi(olay_gunu) >= esik:
            return tetik
        tetik = olay_gunu
    # Seçilme günü bilinmeyen kayıtlar ilk olaydan önce de görevdedir (hepsi aynı gün düşmüş olabilir).
    if tetik is not None and sayi(tetik - timedelta(days=1)) >= esik:
        return tetik
    return None


def olaganustu_cagri(donem: OabTerm, *, bugun: date | None = None) -> OlaganustuCagri | None:
    """md. 13/8 tetiklendiyse durumu; tetik yoksa `None`. Çağrılmış olağanüstü genel kurul varsa süre
    uyarısı aranmaz: süreyi çağrının kendisi denetler (`genel_kurul.cagir`)."""
    gun = bugun or timezone.localdate()
    if donem.end_date is not None:
        gun = min(gun, donem.end_date)
    tetik = yeter_sayi_alti_gunu(donem, gun=gun)
    if tetik is None:
        return None
    cagrildi = any(
        kurul.first_meeting_at is not None
        and timezone.localtime(kurul.first_meeting_at).date() >= tetik
        for kurul in GeneralAssembly.objects.filter(
            term=donem, kind=AssemblyKind.OLAGANUSTU
        ).exclude(status__in=(AssemblyStatus.PLANLANDI, AssemblyStatus.IPTAL))
    )
    ay = int(kural("yonetim_kurulu.olaganustu_cagri_ay", tarih=tetik, donem=donem))
    sonuc = paket_denetle(
        "yonetim_kurulu.olaganustu_cagri_ay",
        takvim.ay_farki(tetik, gun),
        tarih=tetik,
        donem=donem,
    )
    return OlaganustuCagri(tetik, takvim.ay_ekle(tetik, ay), cagrildi, sonuc)
