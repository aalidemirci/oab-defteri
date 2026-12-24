"""Resmî defter, kurul toplantısı, katılım ve karar (tasarım §5.2.4, §5.2.8; plan F1c kararları).

F1c bu modelleri EKRANSIZ kurar (plan "F1c uygulama kararları": F2-F3 modellerine bağımlılık): görev
bölümü kaydı toplantı ve karar taslağı üretir, yedek çağrısı karar bağı taşır. Alanlar tasarımdaki
gibi tamdır. Toplantı yeter sayısını `kurullar.toplanti_yapildi` arar (F3a-2); karar yeter sayısı,
deftere işleme, sakat karar ve düzeltme kararı `kararlar`, defterin kaydı ve durumu `defterler`
servisindedir (F3a-3).

Program karar defterinin yerine geçmez (CLAUDE.md "Konum"): karar defterine kararlar el ile yazılır,
defter noter tasdiklidir (md. 13/5, 23/2). `BoardDecision` defterdeki kararın programdaki karşılığıdır;
kararın varsayılanı `TASLAK`'tır.

TOPLANTININ DURUM MAKİNESİ (tasarım §7.2; plan F3a-2): toplantı `PLANLANDI` doğar; `YAPILDI`,
`YETER_SAYI_YOK` ve `IPTAL` son durumdur. İptalde gerekçe zorunludur (serviste; şifreli
`cancel_reason`). Koruma kararınki gibi `save()`'dedir.

KARARIN DURUM MAKİNESİ (tasarım §7.2; plan F1c 6. adım): karar `TASLAK` doğar (defterde fiilen yazılı
sakat karar `DEFTERDE_SAKAT` girilir); geçişler `TASLAK` → `KABUL_EDILDI` · `REDDEDILDI` · `IPTAL`,
`KABUL_EDILDI` → `DEFTERE_ISLENDI`'dir; öteki durumlar son durumdur. Koruma `save()`'dedir (üyelikteki
gibi): hangi servis yazarsa yazsın geçiş veritabanındaki durumla denetlenir. Deftere işlenen kararın
defter, sıra no ve sayfası veritabanı kısıtıdır. Defterde yazılı kararın (`DEFTERE_ISLENDI`,
`DEFTERDE_SAKAT`) metni ve oyları değişmez (sert, tasarım §7.2; altın kural 4): düzeltme yeni kararladır
(`amends`). Programa yanlış yazılmış defter, sıra no ve sayfa gerekçeyle düzeltilir
(`kararlar.defter_yerini_duzelt`); sayfa fotoğrafı sonradan eklenir.

DEFTERİN DURUM MAKİNESİ (tasarım §5.2.8; plan F3 §5.2): defter `KULLANIMDA` açılır; `KULLANIMDA` →
`DOLDU` · `IPTAL`, `DOLDU` → `ARSIVDE`. Koruma öteki iki makine gibi `save()`'dedir.

Şifreli alanlar serbest metindir (tasarım §5.3): toplantı gündemi, karar metni ve muhalefet şerhi.
Hiçbiri KVKK boşaltma kümesinde değildir (birlik kaydıdır, §5.4); içerik MAC'indedir, değer listesine
girmez. Toplantı katılımında özrün nedeni tutulmaz (sağlık verisi olabilir).
"""

from __future__ import annotations

from typing import Any, ClassVar, Final

from django.db import models
from django.db.models import Q

from apps.oab.models._base import (
    BookCertifier,
    BookKind,
    BookStatus,
    DecisionKind,
    DecisionStatus,
    MeetingKind,
    MeetingStatus,
    MembershipRole,
    OabBaseModel,
    OrganType,
)
from apps.okul.models import Attachment
from shared.crypto import EncryptedTextField

#: Toplantısı tutulan organlar (tasarım §5.2.4 `BoardMeeting.organ`).
KURUL_ORGANLARI = (OrganType.YONETIM_KURULU, OrganType.DENETLEME_KURULU)

#: Sertifika no ve yer adlarının üst sınırı (karakter).
KISA_METIN_MAX = 64
YER_MAX = 128

#: Kararın açılabildiği durumlar (modül başlığı "Kararın durum makinesi").
KARAR_ACILIS_DURUMLARI: Final = frozenset({DecisionStatus.TASLAK, DecisionStatus.DEFTERDE_SAKAT})

#: Kararın izinli durum geçişleri (tasarım §7.2); listede olmayan durum son durumdur.
KARAR_GECISLERI: Final[dict[str, frozenset[str]]] = {
    DecisionStatus.TASLAK: frozenset(
        {DecisionStatus.KABUL_EDILDI, DecisionStatus.REDDEDILDI, DecisionStatus.IPTAL}
    ),
    DecisionStatus.KABUL_EDILDI: frozenset({DecisionStatus.DEFTERE_ISLENDI}),
}

#: Toplantının izinli durum geçişleri (tasarım §7.2); listede olmayan durum son durumdur.
TOPLANTI_GECISLERI: Final[dict[str, frozenset[str]]] = {
    MeetingStatus.PLANLANDI: frozenset(
        {MeetingStatus.YAPILDI, MeetingStatus.YETER_SAYI_YOK, MeetingStatus.IPTAL}
    ),
}

#: Defterin izinli durum geçişleri (tasarım §5.2.8); listede olmayan durum son durumdur.
DEFTER_GECISLERI: Final[dict[str, frozenset[str]]] = {
    BookStatus.KULLANIMDA: frozenset({BookStatus.DOLDU, BookStatus.IPTAL}),
    BookStatus.DOLDU: frozenset({BookStatus.ARSIVDE}),
}

#: Defterde fiilen yazılı kararın durumları.
DEFTERDEKI_KARAR_DURUMLARI: Final = (
    DecisionStatus.DEFTERE_ISLENDI,
    DecisionStatus.DEFTERDE_SAKAT,
)

#: Defterde yazılı kararın değişmeyen alanları (modül başlığı "Kararın durum makinesi").
DEFTERDEKI_KARARIN_SABITLERI: Final = (
    "meeting_id",
    "kind",
    "text",
    "votes_for",
    "votes_against",
    "dissent",
    "decision_date",
    "entered_by_id",
    "entered_at",
    "amends_id",
)

DEFTER_ACILIS_DURUMU_GECERSIZ = "Defter yalnız kullanımda olarak açılır."
DEFTER_DURUM_GECISI_GECERSIZ = "Defter bu duruma geçirilemez."
DEFTERDEKI_KARAR_DEGISMEZ = (
    "Defterde yazılı kararın metni ve oyları değişmez; düzeltme yeni bir kararla yapılır."
)
TOPLANTI_ACILIS_DURUMU_GECERSIZ = "Toplantı yalnız planlanmış olarak açılır."
TOPLANTI_DURUM_GECISI_GECERSIZ = "Toplantı bu duruma geçirilemez."
KARAR_ACILIS_DURUMU_GECERSIZ = "Karar yalnız taslak olarak açılır."
KARAR_DURUM_GECISI_GECERSIZ = "Karar bu duruma geçirilemez."


class KararDurumuGecersiz(ValueError):
    """İzinli olmayan karar durumu geçişi (modül başlığı "Kararın durum makinesi")."""


class DefterDurumuGecersiz(ValueError):
    """İzinli olmayan defter durumu geçişi (modül başlığı "Defterin durum makinesi")."""


class ToplantiDurumuGecersiz(ValueError):
    """İzinli olmayan toplantı durumu geçişi (modül başlığı "Toplantının durum makinesi")."""


class OfficialBook(OabBaseModel):
    """Resmî defter (tasarım §5.2.8). Dönemsizdir, devredilir; kilidi kendi durumudur (O2)."""

    IZ_DEGER_ALANLARI: ClassVar[tuple[str, ...]] = (
        "kind",
        "certified_by",
        "certified_on",
        "certification_no",
        "page_count",
        "lines_per_page",
        "last_no_before_program",
        "last_page_before_program",
        "opened_on",
        "closed_on",
        "status",
    )
    IZ_OZET_ALANLARI: ClassVar[tuple[str, ...]] = (
        "created_at",
        "created_by",
        "updated_at",
        "updated_by",
        *IZ_DEGER_ALANLARI,
        "cancel_reason",
    )
    IZ_DURUM_ALANLARI: ClassVar[tuple[str, ...]] = ("status",)

    kind = models.CharField("tür", max_length=32, choices=BookKind.choices)
    certified_by = models.CharField(
        "tasdik eden makam", max_length=12, choices=BookCertifier.choices, blank=True, default=""
    )
    certified_on = models.DateField("tasdik günü", null=True, blank=True)
    certification_no = models.CharField(
        "tasdik no", max_length=KISA_METIN_MAX, blank=True, default=""
    )
    page_count = models.PositiveIntegerField("sayfa sayısı", null=True, blank=True)
    #: Gelir-gider defterinde sayfa başına satır (E17 baskısı ve toplu işaret; F3).
    lines_per_page = models.PositiveSmallIntegerField("sayfa başına satır", null=True, blank=True)
    #: Geçiş kurulumunda defterdeki son sıra no ve sayfa (§7.9 adım 4).
    last_no_before_program = models.PositiveIntegerField(
        "programdan önceki son sıra no", null=True, blank=True
    )
    last_page_before_program = models.PositiveIntegerField(
        "programdan önceki son sayfa", null=True, blank=True
    )
    opened_on = models.DateField("açılış günü", null=True, blank=True)
    closed_on = models.DateField("kapanış günü", null=True, blank=True)
    status = models.CharField(
        "durum", max_length=12, choices=BookStatus.choices, default=BookStatus.KULLANIMDA
    )
    #: `IPTAL`'de zorunlu: yanlış geçiş kaydının gerekçesi (şifreli; kim `updated_by` ve iz satırıdır;
    #: `OrganMembership.cancel_reason` gibi; plan F1c 8. adımın kararı).
    cancel_reason = EncryptedTextField("iptal gerekçesi", blank=True, default="")

    class Meta:
        verbose_name = "resmî defter"
        verbose_name_plural = "resmî defterler"
        ordering = ["-id"]
        constraints = [
            models.CheckConstraint(
                condition=Q(kind__in=BookKind.values), name="ck_officialbook_kind"
            ),
            models.CheckConstraint(
                condition=Q(certified_by__in=["", *BookCertifier.values]),
                name="ck_officialbook_certified_by",
            ),
            models.CheckConstraint(
                condition=Q(status__in=BookStatus.values), name="ck_officialbook_status"
            ),
            models.CheckConstraint(
                condition=Q(closed_on__isnull=True)
                | Q(opened_on__isnull=True)
                | Q(closed_on__gte=models.F("opened_on")),
                name="ck_officialbook_kapanis_sirasi",
            ),
        ]

    def __str__(self) -> str:
        return str(self.get_kind_display())

    def save(self, *args: Any, **kwargs: Any) -> None:
        """Durum makinesini veritabanındaki duruma karşı denetler, sonra kaydeder (modül başlığı)."""
        if self._state.adding:
            if self.status != BookStatus.KULLANIMDA:
                raise DefterDurumuGecersiz(DEFTER_ACILIS_DURUMU_GECERSIZ)
        else:
            update_fields = kwargs.get("update_fields")
            if update_fields is None or "status" in update_fields:
                eski = (
                    type(self)
                    ._base_manager.filter(pk=self.pk)
                    .values_list("status", flat=True)
                    .first()
                )
                if (
                    eski is not None
                    and eski != self.status
                    and self.status not in DEFTER_GECISLERI.get(str(eski), frozenset())
                ):
                    raise DefterDurumuGecersiz(DEFTER_DURUM_GECISI_GECERSIZ)
        super().save(*args, **kwargs)


class BoardMeeting(OabBaseModel):
    """Yönetim kurulu ya da Denetleme Kurulu toplantısı (tasarım §5.2.4)."""

    IZ_DEGER_ALANLARI: ClassVar[tuple[str, ...]] = (
        "term",
        "organ",
        "meeting_no",
        "kind",
        "scheduled_at",
        "held_at",
        "status",
    )
    IZ_OZET_ALANLARI: ClassVar[tuple[str, ...]] = (
        "created_at",
        "created_by",
        "updated_at",
        "updated_by",
        "term",
        "organ",
        "meeting_no",
        "kind",
        "scheduled_at",
        "held_at",
        "place",
        "agenda",
        "status",
        "cancel_reason",
    )
    IZ_DURUM_ALANLARI: ClassVar[tuple[str, ...]] = ("status",)
    IZ_DONEM_ALANI: ClassVar[str] = "term"

    term = models.ForeignKey(
        "oab.OabTerm",
        on_delete=models.PROTECT,
        related_name="board_meetings",
        verbose_name="birlik dönemi",
    )
    organ = models.CharField("organ", max_length=16, choices=OrganType.choices)
    #: Dönem ve organ içinde sıra.
    meeting_no = models.PositiveIntegerField("toplantı no")
    kind = models.CharField("tür", max_length=16, choices=MeetingKind.choices)
    scheduled_at = models.DateTimeField("planlanan zaman", null=True, blank=True)
    held_at = models.DateTimeField("yapıldığı zaman", null=True, blank=True)
    place = models.CharField("yer", max_length=YER_MAX, blank=True, default="")
    agenda = EncryptedTextField("gündem", blank=True, default="")
    status = models.CharField(
        "durum", max_length=16, choices=MeetingStatus.choices, default=MeetingStatus.PLANLANDI
    )
    #: `IPTAL`'de zorunlu (şifreli; kim `updated_by` ve iz satırıdır; `OfficialBook.cancel_reason` gibi).
    cancel_reason = EncryptedTextField("iptal gerekçesi", blank=True, default="")

    class Meta:
        verbose_name = "kurul toplantısı"
        verbose_name_plural = "kurul toplantıları"
        ordering = ["-id"]
        constraints = [
            models.CheckConstraint(
                condition=Q(organ__in=KURUL_ORGANLARI), name="ck_boardmeeting_organ"
            ),
            models.CheckConstraint(
                condition=Q(kind__in=MeetingKind.values), name="ck_boardmeeting_kind"
            ),
            models.CheckConstraint(
                condition=Q(status__in=MeetingStatus.values), name="ck_boardmeeting_status"
            ),
            # Yapılmış (ya da yeter sayısı sağlanamamış) toplantının zamanı vardır.
            models.CheckConstraint(
                condition=~Q(status__in=(MeetingStatus.YAPILDI, MeetingStatus.YETER_SAYI_YOK))
                | Q(held_at__isnull=False),
                name="ck_boardmeeting_yapildi_zamani",
            ),
            models.UniqueConstraint(
                fields=["term", "organ", "meeting_no"], name="uq_boardmeeting_donem_organ_no"
            ),
        ]

    def __str__(self) -> str:
        return f"{self.get_organ_display()} toplantısı {self.meeting_no}"

    def save(self, *args: Any, **kwargs: Any) -> None:
        """Durum makinesini veritabanındaki duruma karşı denetler, sonra kaydeder (modül başlığı)."""
        if self._state.adding:
            if self.status != MeetingStatus.PLANLANDI:
                raise ToplantiDurumuGecersiz(TOPLANTI_ACILIS_DURUMU_GECERSIZ)
        else:
            update_fields = kwargs.get("update_fields")
            if update_fields is None or "status" in update_fields:
                eski = (
                    type(self)
                    ._base_manager.filter(pk=self.pk)
                    .values_list("status", flat=True)
                    .first()
                )
                if (
                    eski is not None
                    and eski != self.status
                    and self.status not in TOPLANTI_GECISLERI.get(str(eski), frozenset())
                ):
                    raise ToplantiDurumuGecersiz(TOPLANTI_DURUM_GECISI_GECERSIZ)
        super().save(*args, **kwargs)


class BoardMeetingAttendance(OabBaseModel):
    """Bir üyenin bir toplantıdaki katılımı (tasarım §5.2.4; §12.A AYNEN). Özrün nedeni tutulmaz.

    `role` üyenin o toplantıdaki görevidir: üyelikteki görev sonraki görev bölümünde değişir, toplantının
    belgesi (E15) değişmez. Toplantının sonucu yazılırken konur (`services.kurullar`); boş, görevin
    bilinmediğidir (alan eklenmeden önceki kayıt; toplantıdan sonraki bir görev bölümünün ardından girilen
    sonuç)."""

    IZ_DEGER_ALANLARI: ClassVar[tuple[str, ...]] = (
        "meeting",
        "membership",
        "present",
        "excused",
        "role",
    )
    IZ_OZET_ALANLARI: ClassVar[tuple[str, ...]] = (
        "created_at",
        "created_by",
        "updated_at",
        "updated_by",
        "meeting",
        "membership",
        "present",
        "excused",
        "role",
    )
    IZ_DURUM_ALANLARI: ClassVar[tuple[str, ...]] = ()
    #: Dönemi toplantısındandır (`AuditTrail.term`).
    IZ_DONEM_ALANI: ClassVar[str] = "meeting__term"

    meeting = models.ForeignKey(
        BoardMeeting,
        on_delete=models.PROTECT,
        related_name="attendances",
        verbose_name="toplantı",
    )
    membership = models.ForeignKey(
        "oab.OrganMembership",
        on_delete=models.PROTECT,
        related_name="attendances",
        verbose_name="üyelik",
    )
    present = models.BooleanField("katıldı")
    #: Katılmayanda anlamlıdır: yalnız özürsüz devamsızlık sayılır (md. 13/6; F3).
    excused = models.BooleanField("özürlü", default=False)
    #: Toplantı günündeki görev; boş dize "bilinmiyor"dur (sınıf notu).
    role = models.CharField(
        "toplantıdaki görevi",
        max_length=20,
        choices=MembershipRole.choices,
        blank=True,
        default="",
    )

    class Meta:
        verbose_name = "toplantı katılımı"
        verbose_name_plural = "toplantı katılımları"
        ordering = ["pk"]
        constraints = [
            models.UniqueConstraint(
                fields=["meeting", "membership"], name="uq_boardmeetingattendance_uyelik"
            ),
            models.CheckConstraint(
                condition=Q(present=False) | Q(excused=False),
                name="ck_boardmeetingattendance_ozur",
            ),
        ]

    def __str__(self) -> str:
        return "katıldı" if self.present else ("özürlü" if self.excused else "özürsüz")


class BoardDecision(OabBaseModel):
    """Kurul kararının programdaki karşılığı (tasarım §5.2.4; §12.A `is_draft` → `status`)."""

    IZ_DEGER_ALANLARI: ClassVar[tuple[str, ...]] = (
        "meeting",
        "kind",
        "votes_for",
        "votes_against",
        "status",
        "book",
        "decision_no",
        "page_no",
        "decision_date",
        "entered_by",
        "entered_at",
        "page_photo",
        "amends",
    )
    IZ_OZET_ALANLARI: ClassVar[tuple[str, ...]] = (
        "created_at",
        "created_by",
        "updated_at",
        "updated_by",
        "meeting",
        "kind",
        "text",
        "votes_for",
        "votes_against",
        "dissent",
        "status",
        "book",
        "decision_no",
        "page_no",
        "decision_date",
        "entered_by",
        "entered_at",
        "page_photo",
        "amends",
    )
    IZ_DURUM_ALANLARI: ClassVar[tuple[str, ...]] = ("status",)
    #: Dönemi toplantısındandır (`AuditTrail.term`).
    IZ_DONEM_ALANI: ClassVar[str] = "meeting__term"

    meeting = models.ForeignKey(
        BoardMeeting,
        on_delete=models.PROTECT,
        related_name="decisions",
        verbose_name="toplantı",
    )
    kind = models.CharField("tür", max_length=16, choices=DecisionKind.choices)
    text = EncryptedTextField("karar metni", blank=True, default="")
    votes_for = models.PositiveSmallIntegerField("kabul oyu", null=True, blank=True)
    votes_against = models.PositiveSmallIntegerField("ret oyu", null=True, blank=True)
    dissent = EncryptedTextField("muhalefet şerhi", blank=True, default="")
    status = models.CharField(
        "durum", max_length=16, choices=DecisionStatus.choices, default=DecisionStatus.TASLAK
    )
    book = models.ForeignKey(
        OfficialBook,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="decisions",
        verbose_name="karar defteri",
    )
    decision_no = models.PositiveIntegerField("defter sıra no", null=True, blank=True)
    page_no = models.PositiveIntegerField("defter sayfası", null=True, blank=True)
    decision_date = models.DateField("karar günü", null=True, blank=True)
    entered_by = models.ForeignKey(
        "okul.Account",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="+",
        verbose_name="deftere işleyen hesap",
    )
    entered_at = models.DateTimeField("deftere işlenme zamanı", null=True, blank=True)
    page_photo = models.ForeignKey(
        Attachment,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="+",
        verbose_name="defter sayfasının fotoğrafı",
    )
    amends = models.ForeignKey(
        "self",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="+",
        verbose_name="düzelttiği karar",
    )

    class Meta:
        verbose_name = "kurul kararı"
        verbose_name_plural = "kurul kararları"
        ordering = ["-id"]
        constraints = [
            models.CheckConstraint(
                condition=Q(kind__in=DecisionKind.values), name="ck_boarddecision_kind"
            ),
            models.CheckConstraint(
                condition=Q(status__in=DecisionStatus.values), name="ck_boarddecision_status"
            ),
            # (defter, sıra no) tekil — sert (tasarım §5.2.4).
            models.UniqueConstraint(
                fields=["book", "decision_no"],
                condition=Q(book__isnull=False, decision_no__isnull=False),
                name="uq_boarddecision_defter_sira",
            ),
            # Defterde yazılı kararın defteri, sıra no'su ve sayfası vardır.
            models.CheckConstraint(
                condition=~Q(status__in=DEFTERDEKI_KARAR_DURUMLARI)
                | Q(book__isnull=False, decision_no__isnull=False, page_no__isnull=False),
                name="ck_boarddecision_defter_bilgisi",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.get_kind_display()} kararı"

    def save(self, *args: Any, **kwargs: Any) -> None:
        """Durum makinesini veritabanındaki duruma karşı denetler, sonra kaydeder (modül başlığı)."""
        if self._state.adding:
            if self.status not in KARAR_ACILIS_DURUMLARI:
                raise KararDurumuGecersiz(KARAR_ACILIS_DURUMU_GECERSIZ)
        else:
            update_fields = kwargs.get("update_fields")
            kayitli = type(self)._base_manager.filter(pk=self.pk).first()
            if kayitli is not None and (update_fields is None or "status" in update_fields):
                eski = str(kayitli.status)
                if eski != self.status and self.status not in KARAR_GECISLERI.get(
                    eski, frozenset()
                ):
                    raise KararDurumuGecersiz(KARAR_DURUM_GECISI_GECERSIZ)
            if kayitli is not None and kayitli.status in DEFTERDEKI_KARAR_DURUMLARI:
                yazilan = [
                    alan
                    for alan in DEFTERDEKI_KARARIN_SABITLERI
                    if update_fields is None
                    or alan in update_fields
                    or alan.removesuffix("_id") in update_fields
                ]
                if any(getattr(self, alan) != getattr(kayitli, alan) for alan in yazilan):
                    raise KararDurumuGecersiz(DEFTERDEKI_KARAR_DEGISMEZ)
        super().save(*args, **kwargs)
