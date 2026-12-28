"""Resmî defterlerin kaydı, tasdiki ve durumu (tasarım §5.2.8 `OfficialBook`; plan F3 §5.2, §6.1; F3a-3).

Program defterlerin yerine geçmez (CLAUDE.md "Konum"): kayıt, defterin programdaki karşılığıdır (tasdik,
sayfa sayısı, programdan önceki son sıra no, durum). Defter dönemsizdir, devredilir; kilidi kendi
durumudur (O2).

KİM (plan F3 §6.1 "Defterler"). Karar defterini sekreter, gelen-giden evrak defterini program yöneticisi
ve yönetim kurulu rolleri (`Eylem.EVRAK_KAYDI`, ⁷) yazar. Gelir-gider defteri muhasibindir, kaydı mali
başlangıçla gelir (F3b); bu servis onu henüz yazmaz. Karar defterinin geçiş kaydı program yöneticisinindir
(`gecis.karar_defteri_kaydet`).

TASDİK (md. 23/2). Karar defterinin noter tasdiki `yonetim_kurulu.karar_defteri_noter_tasdiki`
(`kurullar.tasdik_denetimi`), öteki defterlerin il/ilçe millî eğitim müdürlüğü tasdiki
`defter.mem_tasdiki` ile denetlenir (kullanıcı kararı S6 (a), 12.12.2026). İkisi de uyarı + gerekçedir,
gerekçe defter başına birdir (O3: kök neden defterdir, aynı defterde metin yeniden sorulmaz). Denetim
defter kaydedilirken, bilgisi düzeltilirken ve kullanılırken (karar deftere işlenirken, evrak
kaydedilirken) koşar; satır açık birlik dönemine yazılır, açık dönem yoksa (yeni açılan okulun ilk genel
kurulundan önce) denetim ilk kullanıma kalır. Dönemin kural sürümü `defter.mem_tasdiki`'ni taşımıyorsa
defterin kaydı ve düzeltilmesi kural sürümü güncellemesini bekler (plan F3 U1); var olan defterin
kullanımı beklemez, denetim güncellemeden sonraki ilk kullanımda koşar.

DURUM. `KULLANIMDA → DOLDU → ARSIVDE` ve `KULLANIMDA → IPTAL` (modelde korunur). İptal yanlış kaydın
düzeltilmesidir: gerekçe zorunludur, defterde programa girilmiş kayıt varsa yapılmaz (hesap bütünlüğü:
kayıtların defter ve sıra no bağı kopar). Kullanımda karar defteri varken ikincisi kaydedilirse uyarı +
gerekçe (`IKINCI_DEFTER_AKISI`: sıra no tekilliği defter kaydı başınadır). Geçiş kurulumunun karar defteri kaydı "Geçiş kurulumu
tamamlandı" işaretinden sonra iptal edilmez (tasarım §7.9; `GecisKapali`).
"""

from __future__ import annotations

from collections.abc import Mapping
from datetime import date
from typing import Any, Final

from django.db import transaction
from django.db.models import Max
from django.utils import timezone

from apps.oab.hatalar import GecisKapali, KuralSurumuGuncellenmeli
from apps.oab.kurallar import BilinmeyenKural, yazma_kapisi
from apps.oab.models import (
    BoardDecision,
    BookCertifier,
    BookKind,
    BookStatus,
    DefterDurumuGecersiz,
    DocumentRecord,
    OabTerm,
    OfficialBook,
    TermStatus,
)
from apps.oab.models.kurul import DEFTER_DURUM_GECISI_GECERSIZ
from apps.oab.services import iz, kurullar, uyum
from apps.okul import denetim_izi, rol_izinleri
from apps.okul.models import AccountRole, AuditAction, AuditLabel, AuditTrail
from apps.okul.oturum import yazar
from apps.okul.services import app_password
from shared.exceptions import RolYetkisiz

DEFTER_TURU_YOK = "Bu türdeki defter bu sürümde programa kaydedilmez."
DEFTER_IPTAL = "İptal edilmiş defter kaydı değiştirilmez."
SAYI_GECERSIZ = "Sayılar 1 ya da daha büyük tam sayı olmalıdır."
SAYI_EKSI = "Sayılar 0 ya da daha büyük tam sayı olmalıdır."
DURUM_GECERSIZ = "Defterin durumu geçersiz."
KAPANIS_ACILISTAN_ONCE = "Defterin kapanış günü açılış gününden önce olamaz."
KAPANIS_GELECEKTE = "Defterin kapanış günü bugünden sonra olamaz."
IPTAL_GEREKCESI_GEREKLI = "İptal gerekçesi yazılmalıdır."
KAYITLI_DEFTER_IPTAL_EDILMEZ = (
    "Bu defterde programa girilmiş kayıt var; defter kaydı iptal edilmez (hesap bütünlüğü: kayıtların "
    "defter ve sıra no bağı kopar)."
)
TASDIK_KURAL_SURUMU = (
    "Açık birlik dönemi, defterin il/ilçe millî eğitim müdürlüğü tasdikinin (md. 23/2) kuralını "
    "taşımayan bir kural sürümüne bağlı. Defterden önce program yöneticisi Birlik Dönemi'nden kural "
    "sürümü güncellemesini onaylamalıdır."
)

#: Kullanımda karar defteri varken ikinci defter kaydının akış satırı (modül başlığı "Durum").
IKINCI_DEFTER_AKISI: Final = "akis.ikinci_karar_defteri"
IKINCI_DEFTER: Final = (
    "Kullanımda bir karar defteri kaydı zaten var. Aynı defteri ikinci kez kaydetmeyin; eski defter "
    'dolduysa önce onun durumunu "Doldu" olarak kaydedin (program uyarısıdır, Yönetmelik hükmü '
    "değildir)."
)

#: Karar defteri dışındaki defterlerin tasdiki (md. 23/2; modül başlığı). Düz atama: D6'nın statik
#: taraması kimliği bu satırdan okur.
MEM_TASDIK_KURALI = "defter.mem_tasdiki"

#: Düzeltilebilen defter bilgileri: programdan önceki son sıra no numaraların tabanıdır, düzeltilmez
#: (kayıt taşımayan yanlış defter iptal edilir).
DUZELTILEN_ALANLAR: Final = (
    "certified_by",
    "certified_on",
    "certification_no",
    "page_count",
    "opened_on",
)


def _kapi(tur: str) -> None:
    """Defterin yazma kapısı (modül başlığı "Kim")."""
    app_password.require_password_set()
    if tur == BookKind.GELEN_GIDEN_EVRAK_DEFTERI:
        rol_izinleri.yetki_oturum(rol_izinleri.Eylem.EVRAK_KAYDI)
        return
    if tur != BookKind.KARAR_DEFTERI:
        raise ValueError(DEFTER_TURU_YOK)
    kim = yazar()
    if kim is None or kim.sistem_mi or kim.rol != AccountRole.SEKRETER.value:
        raise RolYetkisiz


def _sayi(deger: object, *, en_az: int = 1) -> None:
    if deger is None:
        return
    if not isinstance(deger, int) or isinstance(deger, bool) or deger < en_az:
        raise ValueError(SAYI_GECERSIZ if en_az else SAYI_EKSI)


def acik_donem() -> OabTerm | None:
    """Defterin uyum satırlarının yazıldığı dönem (defter dönemsizdir; modül başlığı "Tasdik")."""
    donem: OabTerm | None = (
        OabTerm.objects.select_related("rule_package").filter(status=TermStatus.ACIK).first()
    )
    return donem


# ---------------------------------------------------------------------------
# Tasdik
# ---------------------------------------------------------------------------
def mem_tasdik_denetimi(
    defter: OfficialBook, *, donem: OabTerm, gerekce: str = "", tarih: date | None = None
) -> uyum.UyumSonucu:
    """Karar defteri dışındaki defterin il/ilçe millî eğitim müdürlüğü tasdiki (md. 23/2): tasdik ve günü
    girilmişse uygun (açık satır kapanır), eksikse ya da makam başkaysa uyarı + gerekçe."""
    return uyum.denetle(
        MEM_TASDIK_KURALI,
        kurullar.tasdik_gozlenen(defter),
        donem=donem,
        konu=defter,
        tarih=tarih if tarih is not None else timezone.localdate(),
        gerekce=uyum.Gerekce(metin=gerekce, kok_neden=f"defter:{defter.pk}"),
    )


def tasdiki_denetle(
    defter: OfficialBook, *, gerekce: uyum.Gerekce | None, kullanim: bool = False
) -> uyum.UyumSonucu | None:
    """Defterin türüne göre tasdik denetimi, açık birlik döneminde (modül başlığı "Tasdik"). `kullanim`:
    var olan defterin kullanımı; dönemin kural sürümü kuralı taşımıyorsa beklemez."""
    donem = acik_donem()
    if donem is None:
        return None
    metin = "" if gerekce is None else gerekce.metin
    if defter.kind == BookKind.KARAR_DEFTERI:
        return kurullar.tasdik_denetimi(defter, donem=donem, gerekce=metin)
    try:
        return mem_tasdik_denetimi(defter, donem=donem, gerekce=metin)
    except BilinmeyenKural as exc:
        if kullanim:
            return None
        raise KuralSurumuGuncellenmeli(detail=TASDIK_KURAL_SURUMU) from exc


def _tasdik_satirini_kapat(defter: OfficialBook) -> None:
    donem = acik_donem()
    if donem is not None:
        kimlik = (
            kurullar.TASDIK_KURALI if defter.kind == BookKind.KARAR_DEFTERI else MEM_TASDIK_KURALI
        )
        uyum.acik_satiri_kapat(kimlik, donem=donem, konu=defter)


# ---------------------------------------------------------------------------
# Karar defterinin sırası (plan F3 U7)
# ---------------------------------------------------------------------------
def karar_defteri() -> OfficialBook | None:
    """Kullanımdaki karar defterinin en yenisi; yoksa `None`."""
    defter: OfficialBook | None = (
        OfficialBook.objects.filter(kind=BookKind.KARAR_DEFTERI, status=BookStatus.KULLANIMDA)
        .order_by("-id")
        .first()
    )
    return defter


def siradaki_karar_no(defter: OfficialBook) -> int:
    """Defterin sıradaki karar no'su: programdan önceki son sıra no ile defterde yazılı kararların en
    büyük no'sundan büyük olanın bir fazlası."""
    son = BoardDecision.objects.filter(book=defter).aggregate(son=Max("decision_no"))["son"]
    return max(int(son or 0), int(defter.last_no_before_program or 0)) + 1


def son_karar_sayfasi(defter: OfficialBook) -> int | None:
    """Defterde yazılı son kararın sayfası (öneri); karar yoksa programdan önceki son sayfa."""
    son = (
        BoardDecision.objects.filter(book=defter, decision_no__isnull=False)
        .order_by("-decision_no")
        .values_list("page_no", flat=True)
        .first()
    )
    sayfa = son if son is not None else defter.last_page_before_program
    return None if sayfa is None else int(sayfa)


# ---------------------------------------------------------------------------
# Kayıt ve düzeltme
# ---------------------------------------------------------------------------
@transaction.atomic
def karar_defteri_ac(
    *,
    certified_by: str = "",
    certified_on: date | None = None,
    certification_no: str = "",
    page_count: int | None = None,
    last_no_before_program: int | None = None,
    last_page_before_program: int | None = None,
    opened_on: date | None = None,
    gerekce: uyum.Gerekce | None = None,
) -> OfficialBook:
    """Yeni karar defterini kaydeder (sekreter; dolan defterin yerine açılan ya da geçiş kurulumunda
    girilmemiş defter); noter tasdiki denetlenir (md. 23/2)."""
    yazma_kapisi()
    _kapi(BookKind.KARAR_DEFTERI)
    _sayi(page_count)
    for son in (last_no_before_program, last_page_before_program):
        _sayi(son, en_az=0)  # 0: defter boştur
    ikinci = karar_defteri() is not None
    defter = kurullar.karar_defteri_olustur(
        certified_by=certified_by,
        certified_on=certified_on,
        certification_no=certification_no.strip(),
        page_count=page_count,
        last_no_before_program=last_no_before_program,
        last_page_before_program=last_page_before_program,
        opened_on=opened_on,
    )

    def ikinci_defter() -> None:
        donem = acik_donem()
        if ikinci and donem is not None:
            uyum.akis_sapmasi(
                IKINCI_DEFTER_AKISI, IKINCI_DEFTER, donem=donem, konu=defter, gerekce=gerekce
            )

    uyum.uyarilari_topla(lambda: tasdiki_denetle(defter, gerekce=gerekce), ikinci_defter)
    return defter


def ikinci_defter_satirlarini_kapat() -> None:
    """Kullanımda birden çok karar defteri kalmadıysa ikinci defterin açık akış satırı kapanır."""
    donem = acik_donem()
    defterler = OfficialBook.objects.filter(kind=BookKind.KARAR_DEFTERI)
    if donem is None or defterler.filter(status=BookStatus.KULLANIMDA).count() > 1:
        return
    for defter in defterler:
        uyum.acik_satiri_kapat(IKINCI_DEFTER_AKISI, donem=donem, konu=defter)


def _yaz(defter: OfficialBook, alanlar: Mapping[str, Any]) -> OfficialBook:
    onceki = denetim_izi.anlik(defter)
    for ad, deger in alanlar.items():
        setattr(defter, ad, deger)
    defter.updated_by_id = iz.yazar_hesabi()
    defter.save(update_fields=[*alanlar, "updated_at", "updated_by"])
    denetim_izi.degisiklik(defter, onceki=onceki)
    return defter


@transaction.atomic
def defter_bilgisini_duzelt(
    defter: OfficialBook, *, gerekce: uyum.Gerekce | None = None, **alanlar: Any
) -> OfficialBook:
    """Defterin tasdik bilgisini, sayfa sayısını ve açılış gününü düzeltir (`DUZELTILEN_ALANLAR`; yalnız
    verilenler); tasdik yeniden denetlenir, bilgi tamamlanınca açık satır kapanır."""
    yazma_kapisi()
    guncel = OfficialBook.objects.get(pk=defter.pk)
    _kapi(guncel.kind)
    if guncel.status == BookStatus.IPTAL:
        raise ValueError(DEFTER_IPTAL)
    if not set(alanlar) <= set(DUZELTILEN_ALANLAR):
        raise TypeError("Düzeltilmeyen defter alanı.")
    makam = alanlar.get("certified_by", "")
    if makam and makam not in BookCertifier.values:
        raise ValueError(kurullar.TASDIK_MAKAMI_GECERSIZ)
    _sayi(alanlar.get("page_count"))
    acilis = alanlar.get("opened_on", guncel.opened_on)
    if guncel.closed_on is not None and acilis is not None and guncel.closed_on < acilis:
        raise ValueError(KAPANIS_ACILISTAN_ONCE)
    guncel = _yaz(guncel, alanlar)
    tasdiki_denetle(guncel, gerekce=gerekce)
    return guncel


# ---------------------------------------------------------------------------
# Durum
# ---------------------------------------------------------------------------
def _gecis_kaydi_kilitli_mi(defter: OfficialBook) -> bool:
    """Geçiş kurulumunun karar defteri kaydı mı ve geçiş tamamlandı mı? (tasarım §7.9) Geçiş kaydı
    oluşturma izinin `GECIS` etiketinden tanınır (`gecis.karar_defteri_kaydet`)."""
    if defter.kind != BookKind.KARAR_DEFTERI:
        return False
    return (
        AuditTrail.objects.filter(
            model=denetim_izi.model_etiketi(OfficialBook),
            object_id=denetim_izi.kimlik_metni(OfficialBook, defter.pk),
            action=AuditAction.OLUSTUR,
            label=AuditLabel.GECIS,
        ).exists()
        and OabTerm.objects.filter(
            opened_by_assembly__isnull=True, transition_completed_on__isnull=False
        )
        .exclude(status=TermStatus.IPTAL)
        .exists()
    )


def iptal_edilebilirligi_ara(defter: OfficialBook) -> None:
    """Kayıt taşıyan defter iptal edilmez (modül başlığı "Durum"; sert, hesap bütünlüğü)."""
    if (
        BoardDecision.objects.filter(book=defter).exists()
        or DocumentRecord.objects.filter(book=defter).exists()
    ):
        raise ValueError(KAYITLI_DEFTER_IPTAL_EDILMEZ)


@transaction.atomic
def defter_durumu_yaz(
    defter: OfficialBook,
    hedef: str,
    *,
    closed_on: date | None = None,
    cancel_reason: str = "",
) -> OfficialBook:
    """Defterin durum geçişi (`DURUM`; modül başlığı "Durum"). `closed_on` dolan defterin kapanış günüdür
    (verilmezse bugün); iptalde gerekçe zorunludur ve açık tasdik satırı kapanır."""
    guncel = OfficialBook.objects.get(pk=defter.pk)
    _kapi(guncel.kind)
    if hedef not in (BookStatus.DOLDU, BookStatus.ARSIVDE, BookStatus.IPTAL):
        raise ValueError(DURUM_GECERSIZ)
    if guncel.status == hedef:  # aynı duruma ikinci yazım kapanış gününü ya da gerekçeyi ezmez
        raise DefterDurumuGecersiz(DEFTER_DURUM_GECISI_GECERSIZ)
    alanlar: dict[str, Any] = {"status": hedef}
    if hedef == BookStatus.DOLDU:
        gun = closed_on or timezone.localdate()
        if gun > timezone.localdate():
            raise ValueError(KAPANIS_GELECEKTE)
        if guncel.opened_on is not None and gun < guncel.opened_on:
            raise ValueError(KAPANIS_ACILISTAN_ONCE)
        alanlar["closed_on"] = gun
    if hedef == BookStatus.IPTAL:
        neden = cancel_reason.strip()
        if not neden:
            raise ValueError(IPTAL_GEREKCESI_GEREKLI)
        if _gecis_kaydi_kilitli_mi(guncel):
            raise GecisKapali
        iptal_edilebilirligi_ara(guncel)
        alanlar["cancel_reason"] = neden
    guncel = _yaz(guncel, alanlar)
    if hedef == BookStatus.IPTAL:
        _tasdik_satirini_kapat(guncel)
    if guncel.kind == BookKind.KARAR_DEFTERI:
        ikinci_defter_satirlarini_kapat()
    return guncel
