"""Üretilen evrak kaydı (tasarım §5.2.8 `GeneratedDocument`, §9.1-2 "Evrak izi"; plan F1c 9. adım) ve
gelen-giden evrak kaydı (`DocumentRecord`, §5.2.8; plan F2 3. adım; sınıfın belgesinde).

Her üretim bir satırdır: evrak kodu, konu (genel bağ), dönem, kural paketi, üreten hesap ve zaman,
içerik JSON'u (`content_json`, şifreli; `shared.evrak.kanonik_json`) ve onun kanonik özeti
(`content_sha256`; docx zip baytı değil). Yeniden basım kayıtlı JSON'dan çizilir ve aynı özeti verir
(`shared.evrak.belge_coz`; tasarım §6.2-6). Aynı konunun aynı evrakının yeniden üretimi yeni sürüm
satırıdır, önceki satır `YERINI_ALDI` olur ve silinmez; kapanmış dönemde de yazılabilir (O2 beyaz
listesi). Yazma kuralları `services.evrak`'tadır.

DOSYALAR (`files` → `Attachment`): ekler genel bağla bu satıra bağlanır (`Attachment.owner_type`
`oab.GeneratedDocument`, `owner_id` satırın kimliği; tasarım §5.2.10). Ayrı bir çoka-çok alanı
yoktur: tek yazar dosya deposudur (`apps.okul.services.dosya_deposu`), model bu bağı `ekler()` ile
okur. Bu model dosya deposunun ilk sahibidir (plan F1b-3; `apps.oab.apps` kaydeder) ve DOCX türünü
yalnız o alır.

KİP VE TOPLANTI (plan F2 §7 U34; F2 3. adım): aynı genel kurula aynı koddan birden çok geçerli belge
olur — kişisiz ve adlı kip (`variant`: E07 davet ve teslim çizelgesi, E08 boş satırlı ve adlı cetvel)
ile birinci ve ikinci toplantı (`meeting`: E05, E06 ilanı, E64 yeter sayı tespiti). Tek geçerli satır
kısıtı (`uq_generateddocument_gecerli`) ve yeniden üretimin süzgeci (`services.evrak.kaydet`) bu iki
alanla genişler; F1c belgeleri ikisini boş yazar, davranışları değişmez. Sürüm numarası kod ve konu
başınadır (`uq_generateddocument_surum` değişmez). Evrak kodu kip eki almaz (`EVRAK_KODU`). Adlı kip
veli adı taşır: `personal_list` doğrudur (kısıt).

DÖNEM ANAHTARI (`period_key`; plan F3 §7 U22; F3a-4a): konusu dönemden bağımsız olup takvim yılı ya da
ayı başına üretilen belgeleri ayırır (E23: defter + `yyyy`; E19: banka hesabı + `yyyy-aa`). Aynı kısıta
ve aynı süzgece girer; öteki belgelerde boştur.

VELİ ADI TAŞIYAN BELGE (R9; `personal_list`): program dosyasını ve içerik JSON'unu saklamaz —
`content_json` boştur (veritabanı kısıtı), dosya deposu bu sahibe ek yazmaz; satırda tür, tarih, satır
sayısı ve özet durur. Hesap teslim pusulasının (E63) dosyası saklanmaz, yalnız içerik JSON'u.

DEĞİŞMEZLİK (altın kural 4): satır silinmez (`ImmutableRecord`); yazıldıktan sonra yalnız durum
(`GECERLI` → `YERINI_ALDI`) ve ıslak imza işareti (`wet_signed_on`) değişir, öteki alanlar değişmez
(`save` `update_fields` ister ve yalnız bu alanlara izin verir).
"""

from __future__ import annotations

import re
from typing import Any, ClassVar

from django.db import models
from django.db.models import Q
from django.db.models.functions import Length
from django.db.models.lookups import Exact

from apps.oab.models._base import (
    AssemblyMeeting,
    DocumentDirection,
    DocumentFormat,
    DocumentStatus,
    DocumentVariant,
    OabBaseModel,
    SilinmezOabModel,
    SilinmezQuerySet,
)
from apps.okul.models import Attachment, ImmutableRecord
from shared.crypto import EncryptedTextField

#: Evrak kataloğu kodu (tasarım §9.5: E01…E79); denetim izinin `BASIM` deseniyle aynı biçim.
EVRAK_KODU = re.compile(r"E\d{2}")
#: Dönem anahtarının biçimi: takvim yılı ya da ayı (modül başlığı "DÖNEM ANAHTARI").
DONEM_ANAHTARI = re.compile(r"[0-9]{4}(-(0[1-9]|1[0-2]))?")
#: Yazıldıktan sonra değişebilen alanlar (modül başlığı "DEĞİŞMEZLİK").
DEGISEBILEN_ALANLAR: frozenset[str] = frozenset(
    {"status", "wet_signed_on", "updated_at", "updated_by"}
)
#: Durum geçişleri: geçerli kayıt yeniden üretimle yerini bırakır; geri dönüş yok.
DURUM_GECISLERI: dict[str, frozenset[str]] = {
    DocumentStatus.GECERLI: frozenset({DocumentStatus.YERINI_ALDI}),
    DocumentStatus.YERINI_ALDI: frozenset(),
}


class EvrakKaydiGecersiz(ValueError):
    """Üretilen evrak kaydı modelin kuralını bozuyor (Türkçe ileti; içerik taşımaz)."""


class _SilinmezQuerySet(models.QuerySet):  # type: ignore[type-arg]  # Any davranışı korunur
    def delete(self) -> tuple[int, dict[str, int]]:
        raise ImmutableRecord("Üretilen evrak kaydı silinmez (tasarım §5.2.8).")


class GeneratedDocument(OabBaseModel):
    """Programın ürettiği bir evrakın kaydı (modül başlığı)."""

    IZ_DEGER_ALANLARI: ClassVar[tuple[str, ...]] = (
        "doc_type",
        "subject_type",
        "subject_id",
        "variant",
        "meeting",
        "period_key",
        "term",
        "version",
        "formats",
        "content_sha256",
        "personal_list",
        "row_count",
        "rule_package",
        "generated_at",
        "generated_by",
        "wet_signed_on",
        "status",
    )
    IZ_OZET_ALANLARI: ClassVar[tuple[str, ...]] = (
        "created_at",
        "created_by",
        "updated_at",
        "updated_by",
        "doc_type",
        "subject_type",
        "subject_id",
        "variant",
        "meeting",
        "period_key",
        "term",
        "version",
        "formats",
        "content_sha256",
        "content_json",
        "personal_list",
        "row_count",
        "rule_package",
        "generated_at",
        "generated_by",
        "wet_signed_on",
        "status",
    )
    IZ_DURUM_ALANLARI: ClassVar[tuple[str, ...]] = ("status",)
    IZ_DONEM_ALANI: ClassVar[str] = "term"

    doc_type = models.CharField("evrak kodu", max_length=8)
    #: Konunun model etiketi (`okul.Account` biçimi) ve kimlik metni (`denetim_izi.kimlik_metni`).
    subject_type = models.CharField("konu kaydın modeli", max_length=64)
    subject_id = models.CharField("konu kaydın kimliği", max_length=64)
    #: Kip (modül başlığı "Kip ve toplantı"); F1c belgelerinde boş.
    variant = models.CharField(
        "kip", max_length=8, choices=DocumentVariant.choices, blank=True, default=""
    )
    #: Genel kurulun toplantısı (modül başlığı "Kip ve toplantı"); F1c belgelerinde boş.
    meeting = models.CharField(
        "toplantı", max_length=8, choices=AssemblyMeeting.choices, blank=True, default=""
    )
    #: Dönem anahtarı (modül başlığı "Dönem anahtarı"); dönemi olmayan belgelerde boş.
    period_key = models.CharField("dönem anahtarı", max_length=7, blank=True, default="")
    term = models.ForeignKey(
        "oab.OabTerm",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="generated_documents",
        verbose_name="birlik dönemi",
    )
    version = models.PositiveIntegerField("sürüm")
    #: Üretilen biçimler (`DocumentFormat` değerleri, sıralı ve tekrarsız).
    formats = models.JSONField("biçimler", default=list)
    content_sha256 = models.CharField("içerik özeti", max_length=64)
    content_json = EncryptedTextField("içerik", blank=True, default="")
    #: Veli adı taşıyan belge (R9): içerik ve dosya saklanmaz.
    personal_list = models.BooleanField("veli adı taşır", default=False)
    row_count = models.PositiveIntegerField("satır sayısı", null=True, blank=True)
    rule_package = models.ForeignKey(
        "oab.RulePackage",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="+",
        verbose_name="kural paketi",
    )
    generated_at = models.DateTimeField("üretim anı")
    generated_by = models.ForeignKey(
        "okul.Account",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="+",
        verbose_name="üreten hesap",
    )
    wet_signed_on = models.DateField("ıslak imza günü", null=True, blank=True)
    status = models.CharField(
        "durum", max_length=16, choices=DocumentStatus.choices, default=DocumentStatus.GECERLI
    )

    objects = _SilinmezQuerySet.as_manager()

    class Meta:
        verbose_name = "üretilen evrak"
        verbose_name_plural = "üretilen evrak"
        ordering = ["-id"]
        base_manager_name = "objects"
        indexes = [
            models.Index(
                fields=["subject_type", "subject_id", "doc_type"], name="oab_gendoc_konu_idx"
            ),
        ]
        constraints = [
            models.CheckConstraint(
                condition=Q(status__in=DocumentStatus.values), name="ck_generateddocument_status"
            ),
            models.CheckConstraint(
                condition=Q(version__gte=1), name="ck_generateddocument_version"
            ),
            models.CheckConstraint(
                condition=Q(Exact(Length("content_sha256"), 64)),
                name="ck_generateddocument_sha256",
            ),
            models.CheckConstraint(
                condition=~Q(subject_type="") & ~Q(subject_id=""),
                name="ck_generateddocument_konu",
            ),
            # Veli adı taşıyan belgenin içeriği saklanmaz (R9); ötekinin içeriği vardır.
            models.CheckConstraint(
                condition=Q(personal_list=True, content_json="")
                | (Q(personal_list=False) & ~Q(content_json="")),
                name="ck_generateddocument_icerik",
            ),
            models.CheckConstraint(
                condition=Q(variant__in=["", *DocumentVariant.values]),
                name="ck_generateddocument_variant",
            ),
            models.CheckConstraint(
                condition=Q(meeting__in=["", *AssemblyMeeting.values]),
                name="ck_generateddocument_meeting",
            ),
            # Adlı kip veli adı taşır (R9): içeriği ve dosyası saklanmaz.
            models.CheckConstraint(
                condition=~Q(variant=DocumentVariant.ADLI) | Q(personal_list=True),
                name="ck_generateddocument_adli_kip",
            ),
            models.UniqueConstraint(
                fields=["doc_type", "subject_type", "subject_id", "version"],
                name="uq_generateddocument_surum",
            ),
            # Aynı konunun aynı evrakında, kip, toplantı ve dönem anahtarı başına tek geçerli kayıt
            # (yeniden üretim öncekinin yerini alır; F2 U34, F3 U22).
            models.UniqueConstraint(
                fields=[
                    "doc_type",
                    "subject_type",
                    "subject_id",
                    "variant",
                    "meeting",
                    "period_key",
                ],
                condition=Q(status=DocumentStatus.GECERLI),
                name="uq_generateddocument_gecerli",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.doc_type} sürüm {self.version}"

    def ekler(self) -> models.QuerySet[Attachment]:
        """Bu kayda bağlı ekler (`files`; modül başlığı "DOSYALAR")."""
        return Attachment.objects.filter(
            owner_type=self._meta.label, owner_id=str(self.pk)
        ).order_by("uploaded_at", "id")

    def _ilk_kayit_denetimi(self) -> None:
        if not (isinstance(self.doc_type, str) and EVRAK_KODU.fullmatch(self.doc_type)):
            raise EvrakKaydiGecersiz("Evrak kodu biçimsiz.")
        if self.status != DocumentStatus.GECERLI:
            raise EvrakKaydiGecersiz("Üretilen evrak geçerli durumda açılır.")
        if self.variant not in ("", *DocumentVariant.values) or self.meeting not in (
            "",
            *AssemblyMeeting.values,
        ):
            raise EvrakKaydiGecersiz("Evrakın kipi ya da toplantısı geçersiz.")
        if self.period_key and not DONEM_ANAHTARI.fullmatch(self.period_key):
            raise EvrakKaydiGecersiz("Evrakın dönem anahtarı geçersiz.")
        bicimler = self.formats
        if (
            not isinstance(bicimler, list)
            or not bicimler
            or not set(bicimler) <= set(DocumentFormat.values)
            or bicimler != sorted(set(bicimler))
        ):
            raise EvrakKaydiGecersiz("Evrakın biçim listesi geçersiz.")

    def save(self, *args: Any, **kwargs: Any) -> None:
        """Yeni satır kurala uymalı; var olan satırda yalnız `DEGISEBILEN_ALANLAR` yazılır."""
        if self._state.adding:
            self._ilk_kayit_denetimi()
        else:
            alanlar = kwargs.get("update_fields")
            if alanlar is None or not set(alanlar) <= DEGISEBILEN_ALANLAR:
                raise ImmutableRecord(
                    "Üretilen evrakın içeriği değişmez; yeniden üretim yeni sürüm satırıdır."
                )
            if "status" in alanlar:
                eski = (
                    type(self)
                    ._base_manager.filter(pk=self.pk)
                    .values_list("status", flat=True)
                    .first()
                )
                if (
                    eski is not None
                    and eski != self.status
                    and self.status not in DURUM_GECISLERI.get(str(eski), frozenset())
                ):
                    raise EvrakKaydiGecersiz("Üretilen evrakın durumu bu yöne değişmez.")
        super().save(*args, **kwargs)

    def delete(self, *args: Any, **kwargs: Any) -> tuple[int, dict[str, int]]:
        raise ImmutableRecord("Üretilen evrak kaydı silinmez (tasarım §5.2.8).")


class DocumentRecord(SilinmezOabModel):
    """Gelen-giden evrak kaydı (tasarım §5.2.8; ADR-0028'in `OabDocumentRecord`'u, kaynak modülde
    yazılmamıştı).

    Defteri gelen-giden evrak defteridir (`OfficialBook(GELEN_GIDEN_EVRAK_DEFTERI)`; tür denetimi ve
    müdür yazısının programca işlenmesi `services.gelen_giden_evrak`'tadır, dipnot 7). (defter, yıl,
    kayıt no) tekildir — sert; sıra atlama uyarıdır (servis). Karşı taraf ve konu serbest metindir,
    şifrelidir (tasarım §5.3); dış sayı (karşı tarafın ya da EBYS'nin sayısı) açıktır. Giden yazının
    programdaki karşılığı `generated_document`'tır; gelen kayıtta boştur (kısıt). Ekler `Attachment`'a
    genel bağla bağlanır (`ekler()`; dosya deposunun sahibidir, F2 7. adım). Kayıt silinmez (altın
    kural 4).
    """

    IZ_DEGER_ALANLARI: ClassVar[tuple[str, ...]] = (
        "book",
        "direction",
        "year",
        "record_no",
        "date",
        "external_ref",
        "generated_document",
        "term",
    )
    IZ_OZET_ALANLARI: ClassVar[tuple[str, ...]] = (
        "created_at",
        "created_by",
        "updated_at",
        "updated_by",
        "book",
        "direction",
        "year",
        "record_no",
        "date",
        "counterparty",
        "subject",
        "external_ref",
        "generated_document",
        "term",
    )
    IZ_DURUM_ALANLARI: ClassVar[tuple[str, ...]] = ()
    IZ_DONEM_ALANI: ClassVar[str] = "term"

    book = models.ForeignKey(
        "oab.OfficialBook",
        on_delete=models.PROTECT,
        related_name="document_records",
        verbose_name="gelen-giden evrak defteri",
    )
    direction = models.CharField("yön", max_length=8, choices=DocumentDirection.choices)
    year = models.PositiveSmallIntegerField("yıl")
    record_no = models.PositiveIntegerField("kayıt no")
    date = models.DateField("tarih")
    counterparty = EncryptedTextField("karşı taraf", blank=True, default="")
    subject = EncryptedTextField("konu", blank=True, default="")
    #: Karşı tarafın ya da EBYS'nin sayısı.
    external_ref = models.CharField("dış sayı", max_length=64, blank=True, default="")
    generated_document = models.ForeignKey(
        GeneratedDocument,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="+",
        verbose_name="giden yazının üretilen evrakı",
    )
    term = models.ForeignKey(
        "oab.OabTerm",
        on_delete=models.PROTECT,
        related_name="document_records",
        verbose_name="birlik dönemi",
    )

    objects = SilinmezQuerySet.as_manager()

    class Meta:
        verbose_name = "gelen-giden evrak kaydı"
        verbose_name_plural = "gelen-giden evrak kayıtları"
        ordering = ["book", "year", "record_no"]
        base_manager_name = "objects"
        constraints = [
            models.CheckConstraint(
                condition=Q(direction__in=DocumentDirection.values),
                name="ck_documentrecord_direction",
            ),
            models.CheckConstraint(
                condition=Q(record_no__gte=1), name="ck_documentrecord_record_no"
            ),
            # Programdaki üretilen evrak yalnız giden yazının karşılığıdır.
            models.CheckConstraint(
                condition=Q(generated_document__isnull=True) | Q(direction=DocumentDirection.GIDEN),
                name="ck_documentrecord_giden_evrak",
            ),
            # (defter, yıl, kayıt no) tekil — sert (tasarım §5.2.8).
            models.UniqueConstraint(
                fields=["book", "year", "record_no"], name="uq_documentrecord_defter_yil_no"
            ),
        ]

    def __str__(self) -> str:
        return f"{self.get_direction_display()} evrak {self.year}/{self.record_no}"

    def ekler(self) -> models.QuerySet[Attachment]:
        """Bu kayda bağlı ekler (`attachments`; genel bağ)."""
        return Attachment.objects.filter(
            owner_type=self._meta.label, owner_id=str(self.pk)
        ).order_by("uploaded_at", "id")
