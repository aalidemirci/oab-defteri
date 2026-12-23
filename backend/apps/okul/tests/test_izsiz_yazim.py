"""İzsiz yazım taraması ve kaydın özeti kapısı (TK16; tasarım §4.6.2, §14 F1b kapısı; plan F1b-1).

Plan F1b-1 "Denetim izi": okul çekirdeğinin bütün yazma servisleri izlidir. Personelin silinmesi
ve birleştirmede kaynağın silinmesi F1b 5. adımdan beri izlidir (kişisiz `KVKK_SILME` satırı;
plan "F1b-5 uygulama kararları"). Yeni bir izsiz yazma yolu eklenince bu dosyadaki testlerden en
az biri düşer:

1. **Yazma uçları, çalışma anında** — URL desenleri dolaşılır (`_api_uclari`); her
   yazma yöntemi (POST, PUT, PATCH, DELETE) ya `IZLI_UCLAR`'da bir senaryoyla ya da
   `MUAF_UCLAR`'da gerekçesiyle durur. İki küme ile uçlar birebir eşit olmalıdır: yeni uç
   sınıflandırılmadan test düşer. İzli her uç gerçek istekle (ara katmanlar dahil: yazar
   bağlamı istek başında kurulur) sürülür; başarılı yanıttan sonra en az bir yeni iz
   satırı, beklenen türlerle, beklenen hesabın adına düşmüş olmalı; satırların içerik
   MAC'i kaydın bugünkü değerini tutmalı ve zincir bütün olmalıdır. Üstelik uçtan önce ve
   sonra `okul` ve `oab` tablolarının bütün satırları karşılaştırılır: değişen, eklenen ya da silinen
   HER kaydın bu istekte yazılmış bir iz satırı olmalı ve kayıt bütünlüğü (`kaydi_dogrula`)
   tutmalıdır — iki kayıt yazıp birini izleyen uç düşer. KVKK silmesinin satırı kimlik
   taşımaz (`denetim_izi.kvkk_silme`): bir modelin SİLİNEN kayıtlarını, o modelin bu istekte
   yazılmış `KVKK_SILME` satırlarının adetleri toplamı silinen kayıt sayısına eşitse karşılar
   (`_kvkk_silme_karsiligi`); fazla ya da eksik adet ucu düşürür. Veli listesi (`ParentRoster`)
   satır başına iz yazmaz: eklenen satırını, partisinin (`import_run`) bu istekte yazılmış iz
   satırı karşılar (`_parti_karsiligi`; plan "F1b-5 uygulama kararları": aktarım kişisiz parti
   satırıdır); satırın içerik MAC'i yoktur, kayıt bütünlüğü denetimi ona uygulanmaz. Genel kurulun
   katılım işareti (plan F2 §7 U33) de satır başına iz yazmaz: DEĞİŞEN veli satırını, yalnız işaret
   sütunları değiştiyse, bu istekte yazılmış kişisiz `ISARET` satırı (model `okul.ParentRoster`)
   karşılar (`_isaret_karsiligi`).
2. **Kaynak taraması** — `apps/` altındaki bütün uygulamalar, `shared` ve masaüstü kabuğu
   (testler ve göçler hariç; modeller DAHİL) AST ile taranır: ORM yazma çağrısı (kural
   `_orm_yazimi_mi`'de: `update`, `create`, `delete`, modelin adlı yazım ilkeleri… HER
   alıcıda — queryset değişkeni, ilişki yöneticisi, seçicinin queryset'i) taşıyan her birim
   ya yazıcıyı (`denetim_izi.kayit`, `olay`, `degisiklik`, `kilit_olayi`, `basim`) doğrudan ya da `SAF_IZ_YARDIMCILARI`'nda
   ADIYLA duran bir yardımcıyla çağırmalı, ya izi çağıranları düşen modüle özel bir
   yardımcı olmalı (kurallar `_tara`'da) ya da `MUAF_ISLEVLER`'de (gerekçeli muafiyet) ya da
   `ILKELLER`'de (yazıcı ve model ilkelleri) adıyla durmalıdır. Çağrılar (modül, işlev)
   çiftiyle eşlenir, ada göre DEĞİL: görünümün `delete` yöntemi bir ORM `.delete()`
   çağrısını izli kılmaz. Aynı adlı ORM dışı çağrılar (`set.update`, `hashlib…update`, salt
   okuyan `PRAGMA`) `ORM_DISI_CAGRILAR`'da adıyla ve gerekçesiyle durur. Uçtan sürülmeyen
   yollar (gün işi, konsol komutu, iç yardımcı) da böylece kapsanır. Ham SQL yazım sayılır;
   tek istisna kaynakta sabit `SELECT` metniyle çağrılan `execute`'tur (salt okuma: geri
   yükleme notunun kenara alınacak veritabanından zincir başını okuması). Kalan sınır:
   kaynak taraması yazılan kayıtla izlenen kaydın AYNI kayıt olduğunu göremez (veri akışı);
   uçlar için bunu madde 1'in tablo karşılaştırması yakalar.
3. **Kaydın özeti (R1)** — tasarım §4.6.2 kural 6 ve §14 F1b kapısı: "denetim izinde
   uydurma kişisel veri sıfır". Her izli model uydurma ad, telefon, T.C. kimlik no, adres
   ve serbest metinle yazılır, güncellenir, durumu değişir; sonra `AuditTrail`'in BÜTÜN
   sütunlarında bu değerler aranır — sonuç sıfır. Arşiv paketinin "denetim izi dökümü"
   (§8.5) henüz yoktur (F4); döküm gelince aynı arama ona da uygulanır. KVKK silmesi
   (`KVKK_SILME`, `denetim_izi.kvkk_silme`) erişim günlüğünün saklama süresi silmesinde
   (`apps.okul.erisim_gunlugu`; uydurma veriyle araması `test_erisim_gunlugu.py`'de) ve
   personelin elle silinmesiyle birleştirmesinde, veli listesinin aktarımda yerine geçen
   satırlarında ve elle silinmesindedir (uydurma veriyle araması burada); dönem kapanışının
   silmeleri F4'te gelir.

ERİŞİM GÜNLÜĞÜ (`AccessLog`, tasarım §4.6.4) ZİNCİR DIŞIDIR: yazıcısı (`erisim_gunlugu.yaz`)
iz satırı yazmaz ve `MUAF_ISLEVLER`'de adıyla durur; model izin listesi taşımaz
(`LISTESIZ_MODELLER`). Uçların tablo karşılaştırmasında erişim günlüğünün yalnız EKLENEN
satırı izsiz geçer; silinen ya da değişen satırı ucu düşürür (`_YALNIZ_EKLENEN`). Saklama
süresi silmesi İZLİDİR: `KVKK_SILME` satırını yazıcının `kvkk_silme` girişiyle aynı işlemde
yazar; modelin silme ilkesi (`_AccessLogQuerySet._saklama_disini_sil`) `ILKELLER`'dedir, ilkelin
çağrısı bu taramada yazım sayılır (`_ILKEL_YAZIMLARI`). Bu tarama izli bir işlevin BÜTÜN
yazımlarını izli sayar: erişim günlüğüne doğrudan yazımı ve silmeyi izli işlevde de yakalayan
kaynak taraması (tek yazar `yaz`, tek silme yolu `suresi_dolanlari_sil`)
`test_erisim_gunlugu.py`'dedir.

Kişi adları, numaralar ve adresler UYDURMADIR.
"""

from __future__ import annotations

import ast
import json
import tempfile
import time
from collections.abc import Callable, Iterable, Iterator
from dataclasses import dataclass, field
from datetime import date, timedelta
from io import BytesIO
from pathlib import Path
from typing import Any

import desktop
import pytest
from desktop.backup_crypto import BOS_YEREL_MANIFESTO
from django.apps import apps as django_apps
from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import connection, transaction
from django.urls import URLPattern, URLResolver, get_resolver
from django.utils import timezone
from openpyxl import Workbook
from rest_framework.test import APIClient

from apps.oab.kurallar import yukleyici
from apps.oab.models import (
    AgendaItem,
    Announcement,
    AssemblyKind,
    AssemblyMinutes,
    AttendanceCorrection,
    AuditReport,
    BoardDecision,
    BoardMeeting,
    BoardMeetingAttendance,
    ComplianceItem,
    ComplianceJustification,
    ComplianceObligation,
    DecisionKind,
    DocumentRecord,
    GeneralAssembly,
    GeneratedDocument,
    MeetingKind,
    OabPerson,
    OabTerm,
    OfficialBook,
    OrganMembership,
    PersonStatus,
    RulePackage,
)
from apps.oab.services import (
    denetim,
    donemler,
    gecis,
    gelen_giden_evrak,
    genel_kurul_evraki,
    kararlar,
    kisiler,
    kural_bagi,
    kurullar,
    temsilciler,
    uyelik_gecisleri,
    uyelikler,
    uyum,
)
from apps.oab.services import evrak as evrak_servisi
from apps.oab.services import genel_kurul as genel_kurul_servisi
from apps.oab.tests import genel_kurul_ortak as g
from apps.oab.tests import uyelik_ortak
from apps.okul import denetim_izi, erisim_gunlugu, iz_durumu
from apps.okul.excel_ortak import ParserError
from apps.okul.models import (
    AccessKind,
    AccessLog,
    Account,
    AccountRole,
    AccountStatus,
    Attachment,
    AttachmentSensitivity,
    AuditTrail,
    Holiday,
    ImportRun,
    ParentRoster,
    Personnel,
    SchoolConfig,
    SchoolTerm,
    SchoolYear,
    SuspendReason,
)
from apps.okul.services import app_password, dosya_deposu, encrypted_backup, persons
from apps.okul.services import calendar as calendar_service
from apps.okul.services import imports as import_service
from apps.okul.services import school_year as school_year_service
from apps.okul.services import setup as setup_service
from apps.okul.services import terms as term_service
from apps.okul.services.templates import PARENT_TEMPLATE_HEADERS, PERSONNEL_TEMPLATE_HEADERS
from apps.okul.tests.hesap_ortak import (
    GECICI_PAROLA,
    YENI_PAROLA,
    hesap_ac,
    hesap_uyeligi,
    muhurle,
    rol_hesabi,
)
from apps.okul.tests.iz_ortak import bekci_modelleri, izlenen_modeller, kor_indeks_alanlari
from apps.okul.tests.okul_karti_ortak import okul_karti
from conftest import (
    TEST_HESAP_ID,
    TEST_KURTARMA_ANAHTARI,
    TEST_PAROLA,
    oturumu_ac_test,
    varsayilan_yazar,
)
from shared import crypto, evrak

YAZMA_YONTEMLERI = ("post", "put", "patch", "delete")
#: `backend/` kökü (kaynak taraması buradan göreli yol yazar).
KOK = Path(__file__).resolve().parents[3]

PERSONEL_BASLIGI = "Adı\tSoyadı\tGörevi\tBranşı"


# ============================================================ uçların dolaşılması


def _desenler(
    resolver: URLResolver | None = None, onek: str = ""
) -> Iterator[tuple[str, URLPattern]]:
    kok = resolver if resolver is not None else get_resolver()
    for desen in kok.url_patterns:
        yol = onek + str(desen.pattern)
        if isinstance(desen, URLResolver):
            yield from _desenler(desen, yol)
        else:
            yield yol, desen


def _yazma_uclari() -> set[tuple[str, str]]:
    """Adlı `/api/` uçlarının desteklediği her yazma yöntemi: (ad, YÖNTEM)."""
    uclar: set[tuple[str, str]] = set()
    for yol, desen in _desenler():
        if not yol.startswith("api/"):
            continue
        gorunum = getattr(desen.callback, "view_class", None) or getattr(
            desen.callback, "cls", None
        )
        for yontem in YAZMA_YONTEMLERI:
            if hasattr(gorunum, yontem):
                uclar.add((str(desen.name), yontem.upper()))
    return uclar


# ============================================================ senaryolar


@dataclass(frozen=True)
class Istek:
    """Sürülecek istek ve beklenen iz: türler kümesi birebir, satırların hesabı."""

    yol: str
    govde: dict[str, Any] | None
    beklenen: frozenset[str]
    #: Satırların hesabı; None: isteğin açtığı yeni hesap (ilk hesap).
    hesap: str | None = TEST_HESAP_ID
    #: Çok parçalı gövdeyle yüklenen dosya (ad, baytlar); verilirse `govde` kullanılmaz.
    dosya: tuple[str, bytes] | None = None


@dataclass(frozen=True)
class Senaryo:
    """Ucun hazırlığı (iz satırları sayımdan önce yazılır) ve ortamı."""

    kur: Callable[[pytest.MonkeyPatch], Istek]
    #: "acik" (varsayılan oturum) · "kilitli" · "parolasiz" (hesap kurulmamış ilk açılış).
    ortam: str = "acik"


def _turler(*adlar: str) -> frozenset[str]:
    return frozenset(adlar)


def _yil(ad: str = "2026-2027", *, aktif: bool = True, kayma: int = 0) -> SchoolYear:
    return school_year_service.create_school_year(
        name=ad,
        start_date=date(2026 + kayma, 9, 7),
        end_date=date(2027 + kayma, 6, 25),
        activate=aktif,
    )


def _personel() -> Personnel:
    return persons.create_personnel(first_name="Uydurnur", last_name="Örnekkaya")


def _kurtarma_damgasi() -> None:
    """Kurtarma anahtarı saklandı damgası (test verisi; servisi ayrı senaryoda sürülür)."""
    yol = app_password.state_path()
    durum = json.loads(yol.read_text(encoding="utf-8"))
    durum["kurtarma"][app_password.RECOVERY_CONFIRMED_FIELD] = "2026-11-01T10:00:00+03:00"
    yol.write_text(json.dumps(durum, ensure_ascii=False, indent=2), encoding="utf-8")


def _kurulum(_: pytest.MonkeyPatch) -> Istek:
    _kurtarma_damgasi()
    setup_service.update_school_config(fields=okul_karti(school_name="Uydurma Ortaokulu"))
    term_service.configure_terms(_yil(), first_end=date(2027, 1, 22), second_start=date(2027, 2, 8))
    return Istek("/api/v1/setup/complete/", None, _turler("DURUM"))


def _donemler(_: pytest.MonkeyPatch) -> Istek:
    yil = _yil()
    return Istek(
        f"/api/v1/school-years/{yil.pk}/terms/",
        {"first_term_end": "2027-01-22", "second_term_start": "2027-02-08"},
        _turler("OLUSTUR"),
    )


def _aktiflestir(_: pytest.MonkeyPatch) -> Istek:
    _yil()
    ikinci = _yil("2027-2028", aktif=False, kayma=1)
    return Istek(f"/api/v1/school-years/{ikinci.pk}/activate/", None, _turler("DURUM"))


def _birlik_donemi_ac(_: pytest.MonkeyPatch) -> Istek:
    return Istek(
        "/api/v1/oab/terms/",
        {
            "name": "2026-2027 birlik dönemi",
            "school_year": _yil().pk,
            "start_date": "2026-10-10",
        },
        _turler("OLUSTUR", "OLUSTUR"),
    )


def _kapali_gun_sil(_: pytest.MonkeyPatch) -> Istek:
    gun = calendar_service.create_holiday(
        name="Uydurma idari izin",
        start_date=date(2026, 11, 20),
        end_date=date(2026, 11, 20),
        kind="OTHER",
    )
    return Istek(f"/api/v1/holidays/{gun.pk}/", None, _turler("DURUM"))


def _personel_guncelle_tam(_: pytest.MonkeyPatch) -> Istek:
    govde = {"first_name": "Uydurnur", "last_name": "Örnekkaya", "member_kind": "DIGER"}
    return Istek(f"/api/v1/personnel/{_personel().pk}/", govde, _turler("GUNCELLE"))


def _personel_guncelle(_: pytest.MonkeyPatch) -> Istek:
    return Istek(
        f"/api/v1/personnel/{_personel().pk}/", {"member_kind": "DIGER"}, _turler("GUNCELLE")
    )


def _birlestir(_: pytest.MonkeyPatch) -> Istek:
    eski = _personel()
    yeni = persons.create_personnel(first_name="Uydurnur", last_name="Yenisoyad")
    return Istek(f"/api/v1/personnel/{eski.pk}/merge/", {"into_id": yeni.pk}, _turler("KVKK_SILME"))


def _havuz_karari(_: pytest.MonkeyPatch) -> Istek:
    kisi = _personel()
    persons.add_to_leave_pool(kisi, run=None)
    return Istek(
        "/api/v1/leave-pool/resolve/", {"personnel": {"keep": [kisi.pk]}}, _turler("DURUM")
    )


def _veli_listesi_dosyasi() -> tuple[str, bytes]:
    """İki sınıflı uydurma veli listesi (.xlsx şablon biçimi)."""
    return "veli-listesi.xlsx", _veli_xlsx([("UYDURMA VELİ", "9-A"), ("DENEME VELİ", "10/B")])


def _veli_listesi_yerine_koy() -> Istek:
    """Önce bir liste aktarılır; uç aynı sınıflı listeyle eski satırların yerine geçer."""
    ad, baytlar = _veli_listesi_dosyasi()
    import_service.commit_parents_file(file_bytes=baytlar, file_name=ad)
    yeni = _veli_xlsx([("ÖRNEK VELİ", "9-A"), ("UYDURMA VELİ", "11-C")])
    return Istek(
        "/api/v1/imports/parents/commit/",
        None,
        _turler("OLUSTUR", "DURUM", "KVKK_SILME"),
        dosya=("ikinci.xlsx", yeni),
    )


def _veli_listesini_sil() -> Istek:
    ad, baytlar = _veli_listesi_dosyasi()
    import_service.commit_parents_file(file_bytes=baytlar, file_name=ad)
    return Istek("/api/v1/parent-roster/", None, _turler("KVKK_SILME"))


def _birlik_kisisi() -> OabPerson:
    return kisiler.create_person(kind="VELI", first_name="Uydurnur", last_name="Örnekkaya")


def _dk_ogretmeni() -> OrganMembership:
    """Denetleme Kurulunun öğretmen koltuğu: öğretmenler kurulunca seçilir, kayıt `SECILDI` açılır."""
    donem = donemler.create_term(
        name="2026-2027 birlik dönemi", school_year=_yil(), start_date=date(2026, 10, 10)
    )
    kisi = kisiler.create_person(kind="OGRETMEN", first_name="Uydurnur", last_name="Örnekkaya")
    return uyelikler.assign_membership(
        term=donem,
        person=kisi,
        organ="DK",
        seat_type="ASIL",
        seat_group="OGRETMEN",
        elected_by="OGRETMENLER_KURULU",
        start_date=date(2026, 10, 12),
    )


def _uyelik_ac() -> Istek:
    donem = donemler.create_term(
        name="2026-2027 birlik dönemi", school_year=_yil(), start_date=date(2026, 10, 10)
    )
    kisi = kisiler.create_person(kind="OGRETMEN", first_name="Uydurnur", last_name="Örnekkaya")
    return Istek(
        "/api/v1/oab/memberships/",
        {
            "term": donem.pk,
            "person": kisi.pk,
            "organ": "DK",
            "seat_type": "ASIL",
            "seat_group": "OGRETMEN",
            "elected_by": "OGRETMENLER_KURULU",
            "start_date": "2026-10-12",
        },
        _turler("OLUSTUR"),
    )


def _kurul_uyesi(donem: OabTerm, ad: str, **alanlar: Any) -> OrganMembership:
    """Devralınan (geçişte görevdeki) seçilmiş üye; kişi adları uydurmadır, adaşlık sorusu çıkmaz."""
    kisi = kisiler.create_person(
        kind=alanlar.pop("kind", "VELI"),
        first_name=f"Uydurnur {ad}",
        last_name="Örnekkaya",
        ayni_kisi_degil=True,
    )
    varsayilan: dict[str, Any] = {
        "organ": "YK",
        "seat_type": "ASIL",
        "elected_by": "GENEL_KURUL",
        "source": "DEVRALINAN",
        "start_date": date(2026, 10, 12),
    }
    return uyelikler.assign_membership(term=donem, person=kisi, **{**varsayilan, **alanlar})


def _f1c6_donemi() -> OabTerm:
    return donemler.create_term(
        name="2026-2027 birlik dönemi", school_year=_yil(), start_date=date(2026, 10, 10)
    )


def _toplanti_gunu(_: pytest.MonkeyPatch) -> Istek:
    """Yönetim kurulunun aylık toplantı günü kuralı (dönem ayarı; F1c 11. adım): `GUNCELLE`."""
    donem = _f1c6_donemi()
    return Istek(
        f"/api/v1/oab/terms/{donem.pk}/meeting-day/",
        {"yk_meeting_day_rule": "Her ayın ilk salısı"},
        _turler("GUNCELLE"),
    )


def _kural_surumu_gecisi(monkeypatch: pytest.MonkeyPatch) -> Istek:
    """Kural sürümü güncellemesi (F2 2. adım; tasarım §6.2-5): `r1`'e bağlı açık dönem en yeni
    revizyona geçer.
    Dönem satırının `GUNCELLE`'si ve paket-revizyon çiftini taşıyan olay satırı (`GUNCELLE`); hedefin
    kopyası önceden vardır, yeni kopya yazılmaz. Dönem yalnız `r1` dağıtılmışken açılır (F1 kurulumunun
    hâli; hiç bağlanmadığı eski revizyona inilemez, `kural_bagi.hedefler`)."""
    gercek = yukleyici.durum()
    assert gercek.en_yeni is not None
    r1 = next(p for p in gercek.paketler if p.rev == 1)
    monkeypatch.setattr(yukleyici._Onbellek, "durum", yukleyici.PaketDurumu(paketler=(r1,)))
    donem = _f1c6_donemi()
    monkeypatch.setattr(yukleyici._Onbellek, "durum", gercek)
    kural_bagi.kopya_dondur(gercek.en_yeni)
    return Istek(
        f"/api/v1/oab/terms/{donem.pk}/rule-revision/",
        {"paket": gercek.en_yeni.kimlik, "rev": gercek.en_yeni.rev},
        _turler("GUNCELLE"),
    )


def _gecis_iptali(_: pytest.MonkeyPatch) -> Istek:
    """Geçiş döneminin iptali: durum ve şifreli gerekçe (F1c 11. adım; §7.9 "Senaryolar")."""
    donem = _f1c6_donemi()
    return Istek(
        f"/api/v1/oab/terms/{donem.pk}/cancel/",
        {"cancel_reason": "Uydurma: dönem başı yanlış girildi."},
        _turler("DURUM", "GUNCELLE"),
    )


def _gecis_devralinan(_: pytest.MonkeyPatch) -> Istek:
    """Görevdeki yönetim kurulu üyesi (`DEVRALINAN`); sayacı verilmiş kişi, uyum satırı yok."""
    _f1c6_donemi()
    kisi = kisiler.create_person(
        kind="VELI", first_name="Uydurnur", last_name="Örnekkaya", external_yk_terms=1
    )
    return Istek(
        "/api/v1/oab/transition/inherited/",
        {"organ": "YK", "person": kisi.pk, "seat_type": "ASIL", "role": "UYE"},
        _turler("OLUSTUR"),
    )


def _gecis_sayac_beyani(_: pytest.MonkeyPatch) -> Istek:
    """Programdan önceki seçilme sayısının ilk beyanı: kişinin sayaç alanı (düzeltme değil)."""
    _f1c6_donemi()
    return Istek(
        "/api/v1/oab/transition/election-counts/",
        {"beyanlar": [{"person": _birlik_kisisi().pk, "yk": 2}]},
        _turler("GUNCELLE"),
    )


def _gecis_karar_defteri(_: pytest.MonkeyPatch) -> Istek:
    """Karar defterinin geçiş kaydı (noter tasdikli: kural uygun, uyum satırı yok)."""
    _f1c6_donemi()
    return Istek(
        "/api/v1/oab/transition/decision-book/",
        {
            "last_no_before_program": 37,
            "last_page_before_program": 12,
            "certified_by": "NOTER",
            "certified_on": "2024-10-01",
            "certification_no": "Uydurma-123",
        },
        _turler("OLUSTUR"),
    )


def _gecis_karar_defteri_iptali(_: pytest.MonkeyPatch) -> Istek:
    _f1c6_donemi()
    defter = gecis.karar_defteri_kaydet(
        last_no_before_program=37,
        last_page_before_program=12,
        certified_by="NOTER",
        certified_on=date(2024, 10, 1),
    )
    return Istek(
        f"/api/v1/oab/transition/decision-book/{defter.pk}/cancel/",
        {"cancel_reason": "Uydurma: sayfa yanlış."},
        _turler("DURUM", "GUNCELLE"),
    )


def _gecis_tamamla(_: pytest.MonkeyPatch) -> Istek:
    _f1c6_donemi()
    return Istek("/api/v1/oab/transition/complete/", None, _turler("GUNCELLE"))


def _rol_oturumu(rol: AccountRole) -> str:
    """Uydurma hesapla rol oturumu (iz satırları bu hesabındır)."""
    hesap = rol_hesabi(rol)
    oturumu_ac_test(str(hesap.id), tanitici=hesap.login_name, rol=rol.value)
    return str(hesap.id)


def _yk_toplantisi(*, katilimli: bool = False) -> tuple[Any, list[Any], str]:
    """Planlanmış yönetim kurulu toplantısı, asılları ve sekreterin oturumu (F3a-2)."""
    donem = _f1c6_donemi()
    uyeler = [_kurul_uyesi(donem, ad) for ad in ("A", "B", "C", "D", "E")]
    toplanti = kurullar.toplanti_olustur(
        donem=donem,
        organ="YK",
        kind="AYLIK",
        scheduled_at=uyelik_ortak.saat(date(2026, 11, 3)),
    )
    if katilimli:
        kurullar.katilim_toplu_yaz(
            toplanti, [kurullar.KatilimSatiri(uyelik=u, present=True) for u in uyeler]
        )
    return toplanti, uyeler, _rol_oturumu(AccountRole.SEKRETER)


def _yk_toplantisi_planla(_: pytest.MonkeyPatch) -> Istek:
    toplanti, _uyeler, hesap = _yk_toplantisi()
    return Istek(
        f"/api/v1/oab/terms/{toplanti.term_id}/yk-meetings/",
        {"scheduled_at": "2026-12-01T15:00:00+03:00", "agenda": "Uydurma gündem."},
        _turler("OLUSTUR"),
        hesap=hesap,
    )


def _yk_toplanti_katilimi(_: pytest.MonkeyPatch) -> Istek:
    toplanti, uyeler, hesap = _yk_toplantisi()
    return Istek(
        f"/api/v1/oab/yk-meetings/{toplanti.pk}/attendance/",
        {"katilim": [{"membership": u.pk, "present": True} for u in uyeler]},
        _turler("OLUSTUR"),
        hesap=hesap,
    )


def _yk_toplanti_sonucu(_: pytest.MonkeyPatch) -> Istek:
    toplanti, _uyeler, hesap = _yk_toplantisi(katilimli=True)
    return Istek(
        f"/api/v1/oab/yk-meetings/{toplanti.pk}/result/",
        {"held_at": "2026-11-03T15:00:00+03:00", "status": "YAPILDI"},
        _turler("DURUM", "GUNCELLE"),
        hesap=hesap,
    )


def _yk_toplanti_iptali(_: pytest.MonkeyPatch) -> Istek:
    toplanti, _uyeler, hesap = _yk_toplantisi()
    return Istek(
        f"/api/v1/oab/yk-meetings/{toplanti.pk}/cancel/",
        {"cancel_reason": "Uydurma neden."},
        _turler("DURUM", "GUNCELLE"),
        hesap=hesap,
    )


def _acik_rol_oturumu(rol: AccountRole) -> str:
    """Rolün kurulumda açılmış hesabıyla oturum (rol başına tek açık hesap)."""
    hesap = Account.objects.get(role=rol)
    oturumu_ac_test(str(hesap.id), tanitici=hesap.login_name, rol=rol.value)
    return str(hesap.id)


def _karar(durum: str = "TASLAK", kind: str = "OLAGAN") -> tuple[Any, Any, str]:
    """Yapılmış toplantı, istenen durumda karar (defteriyle) ve sekreterin oturumu (F3a-3)."""
    toplanti, _uyeler, hesap = _yk_toplantisi(katilimli=True)
    kurullar.toplanti_yapildi(toplanti, held_at=uyelik_ortak.saat(date(2026, 11, 3)))
    karar = kurullar.karar_taslagi_olustur(toplanti, kind=kind, text="Uydurma karar metni.")
    kurullar.karar_defteri_olustur(certified_by="NOTER", certified_on=date(2026, 9, 1))
    if durum != "TASLAK":
        kararlar.karar_sonucu_yaz(karar, status="KABUL_EDILDI", votes_for=5, votes_against=0)
    if durum == "DEFTERE_ISLENDI":
        with uyelik_ortak.rol_olarak(AccountRole.SEKRETER):
            kararlar.deftere_isle(karar, decision_no=1, page_no=1)
        _acik_rol_oturumu(AccountRole.SEKRETER)
    return toplanti, karar, hesap


def _karar_istegi(
    ek: str, govde: dict[str, Any], *turler: str, durum: str = "TASLAK"
) -> Callable[[pytest.MonkeyPatch], Istek]:
    def kur(_: pytest.MonkeyPatch) -> Istek:
        _toplanti, karar, hesap = _karar(durum)
        return Istek(f"/api/v1/oab/decisions/{karar.pk}/{ek}", govde, _turler(*turler), hesap=hesap)

    return kur


def _karar_taslagi(_: pytest.MonkeyPatch) -> Istek:
    toplanti, _taslak, hesap = _karar()
    return Istek(
        f"/api/v1/oab/yk-meetings/{toplanti.pk}/decisions/",
        {"text": "Uydurma karar."},
        _turler("OLUSTUR"),
        hesap=hesap,
    )


def _sakat_karar(_: pytest.MonkeyPatch) -> Istek:
    toplanti, _taslak, hesap = _karar()
    return Istek(
        f"/api/v1/oab/yk-meetings/{toplanti.pk}/defective-decisions/",
        {
            "decision_no": 1,
            "page_no": 1,
            "votes_for": 2,
            "votes_against": 3,
            "aciklama": "Uydurma açıklama.",
        },
        _turler("OLUSTUR"),
        hesap=hesap,
    )


def _karar_sayfasi(_: pytest.MonkeyPatch) -> Istek:
    _toplanti, karar, hesap = _karar("DEFTERE_ISLENDI")
    return Istek(
        f"/api/v1/oab/decisions/{karar.pk}/page-photo/",
        None,
        _turler("OLUSTUR", "GUNCELLE"),
        hesap=hesap,
        dosya=("sayfa.pdf", _PDF),
    )


def _karar_defteri_istegi(
    ek: str, govde: dict[str, Any], *turler: str
) -> Callable[[pytest.MonkeyPatch], Istek]:
    def kur(_: pytest.MonkeyPatch) -> Istek:
        hesap = _rol_oturumu(AccountRole.SEKRETER)
        defter = kurullar.karar_defteri_olustur() if ek else None
        yol = f"{defter.pk}/{ek.removeprefix('.')}" if defter is not None else ""
        return Istek(f"/api/v1/oab/decision-books/{yol}", govde, _turler(*turler), hesap=hesap)

    return kur


def _evrak_defteri_istegi(
    ek: str, govde: dict[str, Any], *turler: str
) -> Callable[[pytest.MonkeyPatch], Istek]:
    def kur(_: pytest.MonkeyPatch) -> Istek:
        defter = gelen_giden_evrak.evrak_defteri_olustur(**uyelik_ortak.MEM_TASDIKI)
        return Istek(f"/api/v1/oab/document-books/{defter.pk}/{ek}", govde, _turler(*turler))

    return kur


def _yedek_karar_bagi(_: pytest.MonkeyPatch) -> Istek:
    """Kararsız yedek çağrısına karar bağı: üyelik `GUNCELLE`, açık akış satırı `DURUM`."""
    toplanti, karar, hesap = _karar("KABUL_EDILDI", "YEDEK_CAGIRMA")
    yedek = _kurul_uyesi(toplanti.term, "Y", seat_type="YEDEK", seat_order=1)
    uyelik_gecisleri.yedek_cagir(
        yedek,
        organ="YK",
        promoted_on=date(2026, 11, 4),
        gerekce=uyum.Gerekce(metin="Uydurma gerekçe."),
    )
    return Istek(
        f"/api/v1/oab/memberships/{yedek.pk}/call-decision/",
        {"karar": karar.pk},
        _turler("GUNCELLE", "DURUM"),
        hesap=hesap,
    )


def _temsilci_karar_bagi(_: pytest.MonkeyPatch) -> Istek:
    toplanti, karar, hesap = _karar("KABUL_EDILDI")
    temsilci = temsilciler.temsilci_ekle(
        term=toplanti.term,
        person=uyelik_ortak.kisi(),
        representation="SOSYAL_ETKINLIKLER_KURULU",
        gerekce=uyum.Gerekce(metin="Uydurma gerekçe."),
    )
    return Istek(
        f"/api/v1/oab/memberships/{temsilci.pk}/representative-decision/",
        {"karar": karar.pk},
        _turler("GUNCELLE"),
        hesap=hesap,
    )


def _gk_karar_bagi(_: pytest.MonkeyPatch) -> Istek:
    """Kararsız çağrılmış genel kurula çağrı kararı (kabul ORM'le: kurul kurulmadı)."""
    donem = g.acik_donem()
    kurul = g.olagan_cagir(g.planla())
    toplanti = kurullar.toplanti_olustur(donem=donem, organ="YK", kind="AYLIK")
    karar = kurullar.karar_taslagi_olustur(toplanti, kind="GK_CAGRISI")
    type(karar).objects.filter(pk=karar.pk).update(status="KABUL_EDILDI")
    return Istek(
        f"{_GK}/{kurul.pk}/call-decision/",
        {"karar": karar.pk},
        _turler("GUNCELLE", "DURUM"),
        hesap=_acik_rol_oturumu(AccountRole.SEKRETER),
    )


def _yk_gorev_bolumu(_: pytest.MonkeyPatch) -> Istek:
    """Yönetim kurulu görev bölümü (sekreter): toplantı ve katılım (`OLUSTUR`), toplantının
    `YAPILDI` geçişi (`DURUM`), görev (`GUNCELLE`), `TASLAK` karar (`OLUSTUR`)."""
    donem = _f1c6_donemi()
    uyeler = [_kurul_uyesi(donem, ad) for ad in ("A", "B", "C", "D", "E")]
    hesap = _rol_oturumu(AccountRole.SEKRETER)
    return Istek(
        f"/api/v1/oab/terms/{donem.pk}/duty-assignment/yk/",
        {
            "held_at": "2026-10-15T15:00:00+03:00",
            "sekreter": uyeler[0].pk,
            "katilim": [{"membership": u.pk, "present": True} for u in uyeler],
        },
        _turler("OLUSTUR", "DURUM", "GUNCELLE"),
        hesap=hesap,
    )


def _dk_gorev_bolumu(_: pytest.MonkeyPatch) -> Istek:
    """Denetleme Kurulu görev bölümü ve denetim planı (Denetleme Kurulu hesabı). Devralınan başkan
    sayaç dışıdır (uyum satırı yok); plan tarihleri dönem ayarıdır (`GUNCELLE`)."""
    donem = _f1c6_donemi()
    veli = _kurul_uyesi(donem, "V", organ="DK", seat_group="VELI")
    ogretmenler = [
        _kurul_uyesi(
            donem,
            ad,
            kind="OGRETMEN",
            organ="DK",
            seat_group="OGRETMEN",
            elected_by="OGRETMENLER_KURULU",
        )
        for ad in ("Ö", "P")
    ]
    hesap = _rol_oturumu(AccountRole.DENETLEME_KURULU)
    return Istek(
        f"/api/v1/oab/terms/{donem.pk}/duty-assignment/dk/",
        {
            "held_at": "2026-10-15T15:00:00+03:00",
            "baskan": veli.pk,
            "katilim": [{"membership": u.pk, "present": True} for u in [veli, *ogretmenler]],
            "denetim_plani": ["2027-01-15", "2027-05-15"],
        },
        _turler("OLUSTUR", "DURUM", "GUNCELLE"),
        hesap=hesap,
    )


def _yk_yedek_cagrisi(_: pytest.MonkeyPatch) -> Istek:
    """Yönetim kurulu yedeği (sekreter): karar bağı yok, uyarı + gerekçe (uyum satırı ve gerekçe
    `OLUSTUR`), çağrı `GUNCELLE`."""
    donem = _f1c6_donemi()
    yedek = _kurul_uyesi(donem, "Y", seat_type="YEDEK", seat_order=1)
    hesap = _rol_oturumu(AccountRole.SEKRETER)
    return Istek(
        f"/api/v1/oab/memberships/{yedek.pk}/substitute-call/yk/",
        {"promoted_on": "2026-11-02", "gerekce": "Karar defteri ekranı henüz yok."},
        _turler("OLUSTUR", "GUNCELLE"),
        hesap=hesap,
    )


def _dk_yedek_cagrisi(_: pytest.MonkeyPatch) -> Istek:
    """Denetleme Kurulu yedeği (program yöneticisi; karar bağı yok, öğretmen asıl hücresi boş)."""
    donem = _f1c6_donemi()
    yedek = _kurul_uyesi(
        donem,
        "Y",
        kind="OGRETMEN",
        organ="DK",
        seat_type="YEDEK",
        seat_group="OGRETMEN",
        elected_by="OGRETMENLER_KURULU",
    )
    return Istek(
        f"/api/v1/oab/memberships/{yedek.pk}/substitute-call/dk/",
        {"promoted_on": "2026-11-02"},
        _turler("GUNCELLE"),
    )


def _uyelik_dusur(_: pytest.MonkeyPatch) -> Istek:
    uye = _kurul_uyesi(_f1c6_donemi(), "D")
    return Istek(
        f"/api/v1/oab/memberships/{uye.pk}/drop/",
        {"drop_kind": "ISTIFA", "end_date": "2026-11-02"},
        _turler("DURUM", "GUNCELLE"),  # durum ve düşme alanları (tür, gün)
    )


def _uyelik_iptal(_: pytest.MonkeyPatch) -> Istek:
    uye = _kurul_uyesi(_f1c6_donemi(), "İ")
    return Istek(
        f"/api/v1/oab/memberships/{uye.pk}/cancel/",
        {"cancel_reason": "Uydurma yanlış kayıt."},
        _turler("DURUM", "GUNCELLE"),  # durum ve şifreli gerekçe
    )


def _engel_yaz(_: pytest.MonkeyPatch) -> Istek:
    uye = _kurul_uyesi(_f1c6_donemi(), "E")
    return Istek(
        f"/api/v1/oab/memberships/{uye.pk}/eligibility-basis/",
        {
            "eligibility_bar": "VAR",
            "eligibility_bar_basis": "TEK_BIRLIK_12_4",
            "eligibility_bar_found_on": "2026-11-02",
        },
        _turler("GUNCELLE"),
    )


def _temsilci_ekle(_: pytest.MonkeyPatch) -> Istek:
    """Sosyal etkinlikler kurulu temsilcisi (tek kişi: kural uygun, uyum satırı yok)."""
    donem = _f1c6_donemi()
    return Istek(
        "/api/v1/oab/representatives/",
        {
            "term": donem.pk,
            "person": _birlik_kisisi().pk,
            "representation": "SOSYAL_ETKINLIKLER_KURULU",
            "start_date": "2026-10-20",
        },
        _turler("OLUSTUR"),
    )


def _alim_komisyonu(_: pytest.MonkeyPatch) -> Istek:
    donem = _f1c6_donemi()
    return Istek(
        "/api/v1/oab/purchase-committee/",
        {"term": donem.pk, "person": _birlik_kisisi().pk, "start_date": "2026-10-20"},
        _turler("OLUSTUR"),
    )


def _gorev_evraki(
    kod: str, rol: AccountRole | None = None
) -> Callable[[pytest.MonkeyPatch], Istek]:
    """E01-E03 üretimi (F1c 10. adım): evrak kaydı ve iki ek (PDF ve Word) `OLUSTUR`; kurul boşken
    de basılır (boş yerler "………"). E02 Denetleme Kurulu hesabıyla, ötekiler program yöneticisiyle."""

    def kur(_: pytest.MonkeyPatch) -> Istek:
        donem = _f1c6_donemi()
        _kurul_uyesi(donem, "G")
        hesap = TEST_HESAP_ID if rol is None else _rol_oturumu(rol)
        return Istek(
            f"/api/v1/oab/terms/{donem.pk}/documents/{kod}/", {}, _turler("OLUSTUR"), hesap=hesap
        )

    return kur


def _yk_evraki(kod: str) -> Callable[[pytest.MonkeyPatch], Istek]:
    """Yönetim kurulu evrakının üretimi (F3a-4a): evrak kaydı ve ekleri `OLUSTUR` (sekreter)."""

    def kur(_: pytest.MonkeyPatch) -> Istek:
        toplanti, _uyeler, hesap = _yk_toplantisi()
        donem = toplanti.term
        govde: dict[str, Any] = {}
        if kod == "e15":
            yol = f"yk-meetings/{toplanti.pk}"
        elif kod == "e16":
            yol = f"terms/{donem.pk}"
        elif kod == "e23":
            defter = gelen_giden_evrak.evrak_defteri_olustur(**uyelik_ortak.MEM_TASDIKI)
            gelen_giden_evrak.evrak_kaydet(direction="GELEN", tarih=date(2026, 10, 1))
            yol, govde = f"document-books/{defter.pk}", {"yil": 2026}
        else:
            yedek = _kurul_uyesi(donem, "Y", seat_type="YEDEK", seat_order=1)
            OrganMembership.objects.filter(pk=yedek.pk).update(promoted_on=date(2026, 11, 2))
            yol = f"memberships/{yedek.pk}"
        return Istek(f"/api/v1/oab/{yol}/documents/{kod}/", govde, _turler("OLUSTUR"), hesap=hesap)

    return kur


def _veliden_birlik_kisisi() -> Istek:
    """Önce bir veli listesi aktarılır; uç listedeki velinin adını birlik kişisine kopyalar."""
    ad, baytlar = _veli_listesi_dosyasi()
    import_service.commit_parents_file(file_bytes=baytlar, file_name=ad)
    return Istek(
        "/api/v1/oab/persons/from-parent/", {"full_name": "Uydurma Veli"}, _turler("OLUSTUR")
    )


def _personel_listesi() -> dict[str, Any]:
    return {"text": "\n".join([PERSONEL_BASLIGI, "UYDURNUR\tÖRNEKKAYA\tÖğretmen\t"])}


def _sifreli_yedek(monkeypatch: pytest.MonkeyPatch) -> Istek:
    # Görüntü sabit baytlardır: açık test işleminin dosyasından ayrı bağlantıyla okunmaz.
    monkeypatch.setattr(
        encrypted_backup,
        "goruntu_ve_manifesto",
        lambda _yol: (b"SQLite format 3\0", BOS_YEREL_MANIFESTO),
    )
    # Seçilen yer program dizinlerinin dışındadır: pytest'in temizlediği taban geçici dizin.
    usb = tempfile.mkdtemp(prefix="od-usb-", dir=app_password.state_path().parent.parent)
    hedef = Path(usb) / "oab-defteri-yedek-2026-11-06-101530.odbak"
    return Istek("/api/v1/backups/encrypted/", {"hedef": str(hedef)}, _turler("YEDEK"))


def _sahipsiz_sarmal(_: pytest.MonkeyPatch) -> Istek:
    """Satırı olmayan bir sarmal (geri yüklemeden sonraki hâl; tasarım §4.6.1 kural 4)."""
    sahipsiz = "0d6c1f2e-3a4b-4c5d-8e6f-7a8b9c0d1e2f"
    durum = json.loads(app_password.state_path().read_text(encoding="utf-8"))
    durum["hesaplar"].append({**durum["hesaplar"][0], "id": sahipsiz, "tanitici": "eski-hesap"})
    app_password._write_state(durum)
    return Istek(
        "/api/v1/security/integrity/orphan-wraps/", {"hesaplar": [sahipsiz]}, _turler("HESAP")
    )


def _parola_bildirimi(_: pytest.MonkeyPatch) -> Istek:
    """Kurtarma anahtarıyla yenilenen parolanın bildirimi beklerken sahibinin "Gördüm"ü."""
    app_password.lock()
    app_password.unlock_with_recovery(
        recovery_key=TEST_KURTARMA_ANAHTARI, hesap_id=TEST_HESAP_ID, new_password=YENI_PAROLA
    )
    return Istek("/api/v1/security/integrity/reset-notice/", None, _turler("GUNCELLE"))


def _hesap_ac(_: pytest.MonkeyPatch) -> Istek:
    """Kullanıcılar: muhasibin hesabı görevli üyeliğe bağlı açılır (`HESAP`; plan F1c 7. adım).
    Üyelik hazırlıkta kurulur, izi sayımdan öncedir."""
    govde = {
        "rol": "muhasip",
        "tanitici": "muhasip",
        "ad_soyad": "Uydurma Muhasip",
        "gecici_parola": GECICI_PAROLA,
        "uyelik": hesap_uyeligi(AccountRole.MUHASIP),
    }
    return Istek("/api/v1/accounts/", govde, _turler("HESAP"))


def _hesabi_kapat(_: pytest.MonkeyPatch) -> Istek:
    """Kullanıcılar: uydurma muhasibin hesabı kapatılır (`HESAP`; sarmalda sayaç yok)."""
    return Istek(f"/api/v1/accounts/{hesap_ac().id}/close/", None, _turler("HESAP"))


def _askidan_cikar(_: pytest.MonkeyPatch) -> Istek:
    """Kullanıcılar: üyeliği düşmüş (mühürlü, izli `ASKIDA`) uydurma muhasip askıdan çıkarılır."""
    hesap = muhurle(
        hesap_ac(), status=AccountStatus.ASKIDA, suspend_reason=SuspendReason.UYELIK_DUSTU
    )
    return Istek(f"/api/v1/accounts/{hesap.id}/unsuspend/", None, _turler("HESAP"))


def _parolayi_sifirla(_: pytest.MonkeyPatch) -> Istek:
    """Kullanıcılar: `PAROLA` ve iki aşamalı sarmal özetinin `HESAP` satırı (`hesaplar`)."""
    return Istek(
        f"/api/v1/accounts/{hesap_ac().id}/reset-password/",
        {"gecici_parola": YENI_PAROLA},
        _turler("PAROLA", "HESAP"),
    )


def _teslim_pusulasi(_: pytest.MonkeyPatch) -> Istek:
    """Kullanıcılar: uydurma muhasibin hesap teslim pusulası (E63) — evrak kaydı (`OLUSTUR`,
    `oab.GeneratedDocument`; plan F1c 9. adım) ve dosyanın izi `BASIM` satırı (dosya saklanmaz;
    hesap satırı değişmez)."""
    return Istek(
        f"/api/v1/accounts/{hesap_ac().id}/handover-slip/", None, _turler("OLUSTUR", "BASIM")
    )


def _geri_yuklemeyi_gordum(_: pytest.MonkeyPatch) -> Istek:
    """Denetleme Kurulu: geri yükleme kartının "Gördüm"ü — tek izi `ISARET` satırıdır (kaydı
    denetim izinin kendi satırı; hiçbir tablo değişmez). Oturum uydurma DK üyesinindir."""
    dk = muhurle(
        hesap_ac(AccountRole.DENETLEME_KURULU, ad="Uydurma Denetçi"), status=AccountStatus.ACIK
    )
    with transaction.atomic():
        geri = denetim_izi.olay(
            "GERI_YUKLEME",
            model=denetim_izi.GERI_YUKLEME_KAYDI,
            object_id="db-onceki-2026-11-01-091000.sqlite3",
        )
    oturumu_ac_test(str(dk.id), tanitici=dk.login_name, rol=AccountRole.DENETLEME_KURULU.value)
    return Istek(
        "/api/v1/security/integrity/restore-seen/",
        {"seq": geri.seq},
        _turler("ISARET"),
        hesap=str(dk.id),
    )


# ---------------------------------------------------------------- F2 11. adım: genel kurul uçları
#: Ek olarak yüklenen uydurma PDF (dosya deposu türü imza baytından tanır).
_PDF = b"%PDF-1.7 uydurma"
_GK = "/api/v1/oab/assemblies"
_GEREKCE = "Uydurma gerekçe: okul idaresinin yazısıyla kayda geçti."


def _gk_planli(kind: str = AssemblyKind.OLAGAN) -> GeneralAssembly:
    """Açık dönem ve planlanmış genel kurul (program yöneticisi; `genel_kurul_ortak`)."""
    g.acik_donem()
    return g.planla(kind=kind)


def _gk_planla(_: pytest.MonkeyPatch) -> Istek:
    """Planlama: hazırlık dönemi (`OLUSTUR` ve bağın `GUNCELLE`'si), genel kurul ve tohum gündem."""
    g.acik_donem()
    return Istek(
        f"{_GK}/",
        {"kind": "OLAGAN", "first_meeting_at": "2026-10-20T10:00:00+03:00"},
        _turler("OLUSTUR", "GUNCELLE"),
    )


def _gk_toplanti_bilgisi(_: pytest.MonkeyPatch) -> Istek:
    kurul = _gk_planli()
    return Istek(
        f"{_GK}/{kurul.pk}/",
        {"first_meeting_at": "2026-10-21T10:00:00+03:00", "venue": "Uydurma toplantı salonu"},
        _turler("GUNCELLE"),
    )


def _gk_gundem_sirasi(_: pytest.MonkeyPatch) -> Istek:
    kurul = _gk_planli()
    sira = list(
        AgendaItem.objects.filter(assembly=kurul).order_by("-order").values_list("pk", flat=True)
    )
    return Istek(f"{_GK}/{kurul.pk}/agenda-order/", {"sira": sira}, _turler("GUNCELLE"))


def _gk_cagri(_: pytest.MonkeyPatch) -> Istek:
    """Yönetim kurulunun çağrısı (sekreter): karar bağı yok, uyarı + gerekçe (S1)."""
    kurul = _gk_planli()
    hesap = _rol_oturumu(AccountRole.SEKRETER)
    return Istek(
        f"{_GK}/{kurul.pk}/call/",
        {"gerekce": _GEREKCE},
        _turler("OLUSTUR", "DURUM", "GUNCELLE"),
        hesap=hesap,
    )


def _gk_mudur_cagrisi(_: pytest.MonkeyPatch) -> Istek:
    """Müdürün olağanüstü çağrısı (md. 9/6; ¹): evrak defteri kayıtlı değil, programca kayıt yok."""
    kurul = _gk_planli(AssemblyKind.OLAGANUSTU)
    hesap = _rol_oturumu(AccountRole.MUDUR)
    return Istek(
        f"{_GK}/{kurul.pk}/principal-call/",
        {
            "called_by": "OKUL_MUDURU",
            "call_reason": g.OLAGANUSTU_NEDEN,
            "gundem": [{"title": "Açılış ve yoklama", "kind": "ACILIS"}],
        },
        _turler("OLUSTUR", "DURUM", "GUNCELLE"),
        hesap=hesap,
    )


def _gk_dk_cagrisi(_: pytest.MonkeyPatch) -> Istek:
    """Denetleme Kurulunun md. 14/5 çağrısı: rapor aynı istekte yazılır, iki bağ aynı işlemde."""
    kurul = _gk_planli(AssemblyKind.OLAGANUSTU)
    hesap = _rol_oturumu(AccountRole.DENETLEME_KURULU)
    return Istek(
        f"{_GK}/{kurul.pk}/audit-board-call/",
        {
            "call_reason": g.OLAGANUSTU_NEDEN,
            "gundem": [{"title": "Açılış ve yoklama", "kind": "ACILIS"}],
            "rapor": {"kind": "ARA", "report_date": "2026-10-01", "md6_violation_found": True},
        },
        _turler("OLUSTUR", "DURUM", "GUNCELLE"),
        hesap=hesap,
    )


def _evrak_defteri_ve_gelen() -> DocumentRecord:
    """Kullanımdaki gelen-giden evrak defteri ve bir gelen evrak (açık dönemde)."""
    gelen_giden_evrak.evrak_defteri_olustur(**uyelik_ortak.MEM_TASDIKI)
    return gelen_giden_evrak.evrak_kaydet(
        direction="GELEN",
        tarih=date(2026, 10, 1),
        counterparty="Uydurma veliler",
        subject="Uydurma başvuru",
    ).kayit


def _gk_cagri_yazisi(_: pytest.MonkeyPatch) -> Istek:
    """Üyelerin başvurusunun gelen evrak bağı (program yöneticisi): akış eksiği kapanır."""
    kurul = _gk_planli(AssemblyKind.OLAGANUSTU)
    yazi = _evrak_defteri_ve_gelen()
    genel_kurul_servisi.cagir(
        kurul,
        called_by="UYE_BASVURUSU",
        call_reason=g.OLAGANUSTU_NEDEN,
        gundem=g.OLAGANUSTU_GUNDEM,
        member_application_count=30,
        member_count_declared=200,
    )
    return Istek(
        f"{_GK}/{kurul.pk}/call-document/", {"kayit": yazi.pk}, _turler("GUNCELLE", "DURUM")
    )


def _gk_ilan(_: pytest.MonkeyPatch) -> Istek:
    kurul = g.cagrilmis_olagan()
    gun = g.ILAN_GUNU.isoformat()
    return Istek(
        f"{_GK}/{kurul.pk}/announcement/",
        {
            "kanallar": {
                "distributed_written_on": gun,
                "posted_board_on": gun,
                "published_web_on": gun,
            }
        },
        _turler("OLUSTUR", "DURUM", "GUNCELLE"),
    )


def _gk_ikinci_ilan(_: pytest.MonkeyPatch) -> Istek:
    kurul = g.ilanli_olagan()
    genel_kurul_servisi.birinci_toplanti(kurul, katilim=g.katilim(g.BIRINCIDE_KATILAN))
    gun = "2026-10-21"
    return Istek(
        f"{_GK}/{kurul.pk}/second-announcement/",
        {
            "second_meeting_at": "2026-11-05T10:00:00+03:00",
            "kanallar": {"distributed_written_on": gun, "posted_board_on": gun},
            "gerekce": _GEREKCE,
        },
        _turler("OLUSTUR", "DURUM", "GUNCELLE"),
    )


def _gk_ilan_kaniti(_: pytest.MonkeyPatch) -> Istek:
    """Kanalları girilmemiş ilanın kanıt günleri sonradan: eksikler kapanır."""
    kurul = g.cagrilmis_olagan()
    genel_kurul_servisi.ilan_et(kurul)
    duyuru = genel_kurul_servisi.kurulun_duyurulari(kurul)[0]
    gun = g.ILAN_GUNU.isoformat()
    return Istek(
        f"/api/v1/oab/announcements/{duyuru.pk}/evidence/",
        {"distributed_written_on": gun, "posted_board_on": gun, "published_web_on": gun},
        _turler("GUNCELLE", "DURUM"),
    )


def _gk_ilan_eki(_: pytest.MonkeyPatch) -> Istek:
    kurul = g.ilanli_olagan()
    duyuru = genel_kurul_servisi.kurulun_duyurulari(kurul)[0]
    return Istek(
        f"/api/v1/oab/announcements/{duyuru.pk}/attachments/",
        None,
        _turler("OLUSTUR"),
        dosya=("pano.pdf", _PDF),
    )


def _gk_birinci_toplanti(_: pytest.MonkeyPatch) -> Istek:
    kurul = g.ilanli_olagan()
    return Istek(
        f"{_GK}/{kurul.pk}/first-meeting/",
        {"attendee_count": g.KATILAN},
        _turler("DURUM", "GUNCELLE"),
    )


def _gk_ikinci_toplanti(_: pytest.MonkeyPatch) -> Istek:
    kurul = g.ilanli_olagan(second_meeting_at=g.an(g.IKINCI_GUN))
    genel_kurul_servisi.birinci_toplanti(kurul, katilim=g.katilim(g.BIRINCIDE_KATILAN))
    return Istek(
        f"{_GK}/{kurul.pk}/second-meeting/",
        {"attendee_count": g.IKINCIDE_KATILAN},
        _turler("DURUM", "GUNCELLE"),
    )


def _gk_iptal(_: pytest.MonkeyPatch) -> Istek:
    """İptal: genel kurul ve hazırlık dönemi `IPTAL` (gerekçe şifreli)."""
    kurul = _gk_planli()
    return Istek(
        f"{_GK}/{kurul.pk}/cancel/",
        {"cancel_reason": "Uydurma: toplantı salonu kullanılamadı."},
        _turler("DURUM", "GUNCELLE"),
    )


def _gk_katilim_duzeltmesi(_: pytest.MonkeyPatch) -> Istek:
    kurul = g.yapilmis_olagan()
    return Istek(
        f"{_GK}/{kurul.pk}/attendance-corrections/",
        {
            "toplanti": "BIRINCI",
            "degerler": {"first_attendee_count": g.KATILAN + 1},
            "justification": "Uydurma: sayım yinelendi.",
        },
        _turler("OLUSTUR", "GUNCELLE"),
    )


def _gk_katilim_isareti(_: pytest.MonkeyPatch) -> Istek:
    """Katılım işareti (program yöneticisi; veli satırı işaretlenir, kişisiz iz)."""
    g.veli_aktar([("UYDURMA VELİ", "9-A"), ("DENEME VELİ", "10/B")])
    kurul = g.ilanli_olagan()
    satirlar = list(ParentRoster.objects.values_list("pk", flat=True))
    return Istek(
        f"{_GK}/{kurul.pk}/attendance-marks/",
        {"toplanti": "BIRINCI", "isaretle": satirlar},
        _turler("ISARET"),
    )


def _gk_gundem_ekle(_: pytest.MonkeyPatch) -> Istek:
    kurul = g.yapilmis_olagan()
    return Istek(
        f"{_GK}/{kurul.pk}/agenda/",
        {
            "title": "Uydurma ek gündem maddesi",
            "change_votes_for": 40,
            "change_votes_against": 10,
        },
        _turler("OLUSTUR"),
    )


def _gk_gundemden_cikar(_: pytest.MonkeyPatch) -> Istek:
    kurul = g.yapilmis_olagan()
    madde = g.madde(kurul, "DILEK")
    return Istek(
        f"/api/v1/oab/agenda-items/{madde.pk}/removal/",
        {"change_votes_for": 40, "change_votes_against": 10},
        _turler("DURUM", "GUNCELLE"),
    )


def _gk_karar_sonucu(_: pytest.MonkeyPatch) -> Istek:
    kurul = g.yapilmis_olagan()
    madde = g.madde(kurul, "YETKILENDIRME")
    return Istek(
        f"/api/v1/oab/agenda-items/{madde.pk}/result/",
        {"votes_for": 40, "votes_against": 10},
        _turler("DURUM", "GUNCELLE"),
    )


def _gk_adaylar(kurul: GeneralAssembly) -> list[OrganMembership]:
    return [g.aday(kurul) for _ in range(5)]


def _gk_secim(_: pytest.MonkeyPatch) -> Istek:
    kurul = g.yapilmis_olagan()
    adaylar = _gk_adaylar(kurul)
    madde = g.madde(kurul, "SECIM_YK")
    return Istek(
        f"/api/v1/oab/agenda-items/{madde.pk}/election/",
        {
            "adaylar": [
                {"uyelik": u.pk, "votes": g.KATILAN - i, "secildi": True}
                for i, u in enumerate(adaylar)
            ],
            "liste": True,
            "acik_oy": True,
        },
        _turler("OLUSTUR", "DURUM", "GUNCELLE"),
    )


def _gk_secim_bicimi(_: pytest.MonkeyPatch) -> Istek:
    kurul = g.yapilmis_olagan()
    g.secim(kurul, "SECIM_YK", _gk_adaylar(kurul), liste=None, acik_oy=None)
    madde = g.madde(kurul, "SECIM_YK")
    return Istek(
        f"/api/v1/oab/agenda-items/{madde.pk}/election-form/",
        {"liste": True, "acik_oy": True},
        _turler("DURUM"),
    )


def _gk_secim_iptali(_: pytest.MonkeyPatch) -> Istek:
    kurul = g.yapilmis_olagan()
    g.secim(kurul, "SECIM_YK", _gk_adaylar(kurul))
    madde = g.madde(kurul, "SECIM_YK")
    return Istek(
        f"/api/v1/oab/agenda-items/{madde.pk}/election-cancel/",
        {"cancel_reason": "Uydurma: oylar yanlış girildi."},
        _turler("DURUM", "GUNCELLE"),
    )


def _gk_ibra(_: pytest.MonkeyPatch) -> Istek:
    kurul = g.yapilmis_olagan()
    madde = g.madde(kurul, "IBRA")
    oylama = {"votes_for": 40, "votes_against": 10}
    return Istek(
        f"/api/v1/oab/agenda-items/{madde.pk}/discharge/",
        {"yk": oylama, "dk": oylama},
        _turler("DURUM", "GUNCELLE"),
    )


def _gk_dosya_eki(_: pytest.MonkeyPatch) -> Istek:
    """Yönetim kurulu faaliyet raporu ve kesin hesabın (E34) dosya eki (muhasip; U23)."""
    kurul = _gk_planli()
    madde = g.madde(kurul, "YK_FAALIYET_RAPORU")
    hesap = _rol_oturumu(AccountRole.MUHASIP)
    return Istek(
        f"/api/v1/oab/agenda-items/{madde.pk}/attachments/",
        None,
        _turler("OLUSTUR"),
        hesap=hesap,
        dosya=("faaliyet-raporu.pdf", _PDF),
    )


def _gk_dk_dosya_eki(_: pytest.MonkeyPatch) -> Istek:
    """Denetleme Kurulunun nihai raporunun (E33) dosya eki (yalnız Denetleme Kurulu; ⁵)."""
    kurul = _gk_planli()
    madde = g.madde(kurul, "DK_RAPORU")
    hesap = _rol_oturumu(AccountRole.DENETLEME_KURULU)
    return Istek(
        f"/api/v1/oab/agenda-items/{madde.pk}/audit-board-attachment/",
        None,
        _turler("OLUSTUR"),
        hesap=hesap,
        dosya=("denetim-raporu.pdf", _PDF),
    )


def _gk_divan(_: pytest.MonkeyPatch) -> Istek:
    kurul = g.yapilmis_olagan()
    baskan, katip = (
        _birlik_kisisi(),
        kisiler.create_person(kind="VELI", first_name="Deneme", last_name="Kâtipoğlu"),
    )
    return Istek(
        f"{_GK}/{kurul.pk}/presiding-board/",
        {"baskan": baskan.pk, "katip": katip.pk},
        _turler("OLUSTUR"),
    )


def _gk_divan_iptali(_: pytest.MonkeyPatch) -> Istek:
    kurul = g.yapilmis_olagan()
    katip = kisiler.create_person(kind="VELI", first_name="Deneme", last_name="Kâtipoğlu")
    genel_kurul_servisi.divan_sec(kurul, baskan=_birlik_kisisi(), katip=katip)
    return Istek(
        f"{_GK}/{kurul.pk}/presiding-board-cancel/",
        {"cancel_reason": "Uydurma: kâtip yanlış seçildi."},
        _turler("DURUM", "GUNCELLE"),
    )


def _gk_aday(_: pytest.MonkeyPatch) -> Istek:
    kurul = _gk_planli()
    return Istek(
        f"{_GK}/{kurul.pk}/candidates/",
        {"person": _birlik_kisisi().pk, "organ": "YK", "seat_type": "ASIL"},
        _turler("OLUSTUR"),
    )


def _gk_tutanak_bilgisi(_: pytest.MonkeyPatch) -> Istek:
    kurul = g.yapilmis_olagan()
    return Istek(
        f"{_GK}/{kurul.pk}/minutes/",
        {"handed_to_new_yk_on": "2026-10-25"},
        _turler("OLUSTUR", "GUNCELLE"),
    )


def _gk_tutanak_tamam(_: pytest.MonkeyPatch) -> Istek:
    """Tutanağın tamamlanması: açık eksikler gerekçeyle sapmaya döner (O3), durum `TUTANAK_TAMAM`."""
    kurul = g.yapilmis_olagan()
    return Istek(
        f"{_GK}/{kurul.pk}/minutes-complete/",
        {"gerekce": _GEREKCE},
        _turler("DURUM"),
    )


def _gk_donem_gecisi(_: pytest.MonkeyPatch) -> Istek:
    """Dönem geçişinin onayı (U32; program yöneticisi): hazırlık dönemi açılır, kapanacak dönem
    kapanışa geçer, TEFBİS takvim satırları yazılır."""
    kurul = g.yapilmis_olagan()
    genel_kurul_servisi.tutanagi_tamamla(kurul, gerekce=g.GEREKCE)
    return Istek(
        f"{_GK}/{kurul.pk}/term-transition/", None, _turler("OLUSTUR", "DURUM", "GUNCELLE")
    )


def _gk_evraki(_: pytest.MonkeyPatch) -> Istek:
    """Genel kurul duyurusu (E06, birinci toplantı): evrak kaydı ve PDF eki (web sayfası saklanmaz)."""
    kurul = g.ilanli_olagan()
    return Istek(f"{_GK}/{kurul.pk}/documents/e06/", {"toplanti": "BIRINCI"}, _turler("OLUSTUR"))


def _gk_dk_e05(_: pytest.MonkeyPatch) -> Istek:
    """Denetleme Kurulunun çağrı yazısı (E05, md. 14/5 kolu; ⁵)."""
    kurul = _gk_planli(AssemblyKind.OLAGANUSTU)
    with uyelik_ortak.rol_olarak(AccountRole.DENETLEME_KURULU) as hesap, transaction.atomic():
        rapor = denetim.denetim_raporu_yaz(
            kind="ARA", report_date=date(2026, 10, 1), md6_violation_found=True
        )
        genel_kurul_servisi.cagir(
            kurul,
            called_by="DENETLEME_KURULU",
            call_reason=g.OLAGANUSTU_NEDEN,
            gundem=g.OLAGANUSTU_GUNDEM,
            call_audit_report=rapor,
        )
    oturumu_ac_test(str(hesap.id), tanitici=hesap.login_name, rol=hesap.role)
    return Istek(
        f"{_GK}/{kurul.pk}/documents/e05/audit-board/",
        {"toplanti": "BIRINCI"},
        _turler("OLUSTUR"),
        hesap=str(hesap.id),
    )


def _gk_adli_evrak(_: pytest.MonkeyPatch) -> Istek:
    """Veli adlı davet teslim çizelgesi (E07): evrak kaydı (dosyasız) ve `BASIM`; erişim günlüğü."""
    g.veli_aktar([("UYDURMA VELİ", "9-A"), ("DENEME VELİ", "10/B")])
    kurul = g.ilanli_olagan()
    return Istek(
        f"{_GK}/{kurul.pk}/documents/e07/named/", {"bicim": "pdf"}, _turler("OLUSTUR", "BASIM")
    )


def _yillik_is_takvimi(_: pytest.MonkeyPatch) -> Istek:
    donem = g.acik_donem()
    return Istek(f"/api/v1/oab/terms/{donem.pk}/documents/e14/", None, _turler("OLUSTUR"))


def _aydinlatma_metni(_: pytest.MonkeyPatch) -> Istek:
    """E04 (Hakkında → Kişisel veri): okul kartında veri sorumlusu uydurma; konu okul kartı."""
    guncellenen = SchoolConfig.objects.filter(pk=SchoolConfig.SINGLETON_PK).update(
        data_controller_text="Uydurma Ortaokulu Müdürlüğü, Uydurma Mah. No: 1"
    )
    assert guncellenen == 1
    return Istek("/api/v1/oab/documents/e04/", None, _turler("OLUSTUR"))


def _takvim_yapildi(_: pytest.MonkeyPatch) -> Istek:
    """Pano kaleminden takvim satırının "Yapıldı" işareti (F2 12. adım): açık dönemin uydurma TEFBİS
    satırı; sorumlu rol program yöneticisi."""
    donem = g.acik_donem()
    satir = uyum.takvim_satiri_yaz(
        ComplianceObligation.TEFBIS_BANKA_BILGISI,
        donem=donem,
        due_date=date(2026, 10, 20),
        mesaj="Uydurma takvim iletisi.",
        responsible_role=AccountRole.YONETICI.value,
    )
    return Istek(
        f"/api/v1/oab/compliance-items/{satir.pk}/done/",
        {"done_on": timezone.localdate().isoformat()},
        _turler("GUNCELLE"),
    )


def _evrak_defteri(_: pytest.MonkeyPatch) -> Istek:
    return Istek("/api/v1/oab/document-books/", {"last_no_before_program": 12}, _turler("OLUSTUR"))


def _evrak_kaydi(_: pytest.MonkeyPatch) -> Istek:
    g.acik_donem()
    gelen_giden_evrak.evrak_defteri_olustur(**uyelik_ortak.MEM_TASDIKI)
    return Istek(
        "/api/v1/oab/document-records/",
        {
            "direction": "GELEN",
            "tarih": "2026-10-01",
            "counterparty": "Uydurma Kurum",
            "subject": "Uydurma konu",
        },
        _turler("OLUSTUR"),
    )


def _evrak_kaydi_eki(_: pytest.MonkeyPatch) -> Istek:
    g.acik_donem()
    kayit = _evrak_defteri_ve_gelen()
    return Istek(
        f"/api/v1/oab/document-records/{kayit.pk}/attachments/",
        None,
        _turler("OLUSTUR"),
        dosya=("gelen-yazi.pdf", _PDF),
    )


def _giden_evrak_kaydi(_: pytest.MonkeyPatch) -> Istek:
    """E12'nin önerilen evrak kaydının onayı: giden kayıt, üretilen evrak bağıyla."""
    kurul = g.yapilmis_olagan()
    genel_kurul_servisi.ibra_yaz(
        g.madde(kurul, "IBRA"),
        yk=g.IBRA_EDILMEDI,
        dk=g.IBRA_EDILDI,
        unaudited_documents_note="Uydurma: 2026 yılı kasa defteri.",
    )
    e12 = genel_kurul_evraki.uret("E12", kurul).kayit
    gelen_giden_evrak.evrak_defteri_olustur(**uyelik_ortak.MEM_TASDIKI)
    return Istek(
        f"/api/v1/oab/documents/{e12.pk}/outgoing-record/",
        {
            "tarih": "2026-10-21",
            "counterparty": "ÖRNEK KAYMAKAMLIĞINA",
            "subject": "Genel Kurulda Hesapların İbra Edilmemesi",
        },
        _turler("OLUSTUR"),
    )


def _sabit(yol: str, govde: dict[str, Any] | None, *turler: str) -> Senaryo:
    return Senaryo(lambda _m: Istek(yol, govde, _turler(*turler)))


def _istek(fabrika: Callable[[], Istek], ortam: str = "acik") -> Senaryo:
    return Senaryo(lambda _m: fabrika(), ortam)


#: İzli yazma uçları: (URL adı, yöntem) → senaryo. Beklenen türler BİREBİR karşılaştırılır.
IZLI_UCLAR: dict[tuple[str, str], Senaryo] = {
    ("setup-school-config", "PUT"): _sabit(
        "/api/v1/setup/school-config/", {"school_name": "Uydurma Ortaokulu"}, "GUNCELLE"
    ),
    ("setup-complete", "POST"): Senaryo(_kurulum),
    ("setup-roadmap", "POST"): _sabit(
        "/api/v1/setup/roadmap/", {"item": "kurtarma_zarfi", "done": True}, "GUNCELLE"
    ),
    ("school-year-list", "POST"): _sabit(
        "/api/v1/school-years/",
        {"name": "2027-2028", "start_date": "2027-09-06", "end_date": "2028-06-23"},
        "OLUSTUR",
    ),
    ("school-year-terms", "PUT"): Senaryo(_donemler),
    ("school-year-activate", "POST"): Senaryo(_aktiflestir),
    # Birlik dönemi: ilk açılışta kural kopyası da dondurulur (`RulePackage`, `OabTerm`).
    ("oab-term-list", "POST"): Senaryo(_birlik_donemi_ac),
    ("holiday-list", "POST"): _sabit(
        "/api/v1/holidays/",
        {
            "name": "Uydurma idari izin",
            "start_date": "2026-11-20",
            "end_date": "2026-11-20",
            "kind": "OTHER",
        },
        "OLUSTUR",
    ),
    ("holiday-seed", "POST"): _sabit("/api/v1/holidays/seed/", {"year": 2026}, "OLUSTUR"),
    ("holiday-detail", "DELETE"): Senaryo(_kapali_gun_sil),
    ("personnel-list", "POST"): _sabit(
        "/api/v1/personnel/", {"first_name": "Uydurnur", "last_name": "Örnekkaya"}, "OLUSTUR"
    ),
    ("personnel-detail", "PUT"): Senaryo(_personel_guncelle_tam),
    ("personnel-detail", "PATCH"): Senaryo(_personel_guncelle),
    ("personnel-detail", "DELETE"): _istek(
        lambda: Istek(f"/api/v1/personnel/{_personel().pk}/", None, _turler("KVKK_SILME"))
    ),
    ("personnel-leave", "POST"): _istek(
        lambda: Istek(f"/api/v1/personnel/{_personel().pk}/leave/", None, _turler("DURUM"))
    ),
    ("personnel-merge", "POST"): Senaryo(_birlestir),
    ("leave-pool-resolve", "POST"): Senaryo(_havuz_karari),
    # Önizlemenin kayıt yazımları geri sarılır; kalıcı olan yalnız PREVIEWED koşusudur.
    ("import-personnel-preview", "POST"): _istek(
        lambda: Istek("/api/v1/imports/personnel/preview/", _personel_listesi(), _turler("OLUSTUR"))
    ),
    ("import-personnel-commit", "POST"): _istek(
        lambda: Istek(
            "/api/v1/imports/personnel/commit/", _personel_listesi(), _turler("OLUSTUR", "DURUM")
        )
    ),
    # Veli listesi (T5): kişisiz parti satırı (koşunun izi); yerine geçen ve silinen satırlar
    # `KVKK_SILME` (plan "F1b-5 uygulama kararları"). Önizlemenin kalıcı izi PREVIEWED koşusudur.
    ("import-parents-preview", "POST"): _istek(
        lambda: Istek(
            "/api/v1/imports/parents/preview/",
            None,
            _turler("OLUSTUR"),
            dosya=_veli_listesi_dosyasi(),
        )
    ),
    ("import-parents-commit", "POST"): Senaryo(lambda _m: _veli_listesi_yerine_koy()),
    ("parent-roster", "DELETE"): Senaryo(lambda _m: _veli_listesini_sil()),
    # Birlik kişileri (F1c 4. adım): kişi KVKK silme kümesindedir, satır değer taşımaz.
    ("oab-person-list", "POST"): _sabit(
        "/api/v1/oab/persons/",
        {"kind": "VELI", "first_name": "Uydurnur", "last_name": "Örnekkaya"},
        "OLUSTUR",
    ),
    ("oab-person-detail", "PATCH"): _istek(
        lambda: Istek(
            f"/api/v1/oab/persons/{_birlik_kisisi().pk}/", {"is_parent": False}, _turler("GUNCELLE")
        )
    ),
    ("oab-person-from-personnel", "POST"): _istek(
        lambda: Istek(
            "/api/v1/oab/persons/from-personnel/",
            {"personnel": _personel().pk},
            _turler("OLUSTUR"),
        )
    ),
    ("oab-person-from-parent", "POST"): Senaryo(lambda _m: _veliden_birlik_kisisi()),
    # Organ üyelikleri (F1c 5. adım): öğretmen koltuğu genel kurul dışı kanaldır, kayıt seçilmiş açılır.
    ("oab-membership-list", "POST"): _istek(_uyelik_ac),
    ("oab-membership-detail", "PATCH"): _istek(
        lambda: Istek(
            f"/api/v1/oab/memberships/{_dk_ogretmeni().pk}/", {"votes": 12}, _turler("GUNCELLE")
        )
    ),
    # F1c 6. adım: görev bölümü, yedek çağrısı, düşme, iptal, görev alma engeli, temsilci, alım
    # komisyonu. Rol daraltmalı uçların senaryosu o rolün oturumundadır.
    ("oab-yk-duty-assignment", "POST"): Senaryo(_yk_gorev_bolumu),
    # F3a-2: yönetim kurulu toplantısı, toplu katılım, sonuç ve iptal.
    ("oab-yk-meeting-list", "POST"): Senaryo(_yk_toplantisi_planla),
    ("oab-yk-meeting-attendance", "PUT"): Senaryo(_yk_toplanti_katilimi),
    ("oab-yk-meeting-result", "POST"): Senaryo(_yk_toplanti_sonucu),
    ("oab-yk-meeting-cancel", "POST"): Senaryo(_yk_toplanti_iptali),
    # F3a-3: karar, deftere işleme, sakat karar, defterler ve karar bağı.
    ("oab-yk-meeting-decisions", "POST"): Senaryo(_karar_taslagi),
    ("oab-yk-meeting-defective-decision", "POST"): Senaryo(_sakat_karar),
    ("oab-decision-detail", "PATCH"): Senaryo(
        _karar_istegi("", {"text": "Uydurma metin."}, "GUNCELLE")
    ),
    ("oab-decision-result", "POST"): Senaryo(
        _karar_istegi(
            "result/",
            {"status": "KABUL_EDILDI", "votes_for": 5, "votes_against": 0},
            "GUNCELLE",
            "DURUM",
        )
    ),
    ("oab-decision-cancel", "POST"): Senaryo(_karar_istegi("cancel/", {}, "GUNCELLE", "DURUM")),
    ("oab-decision-book-entry", "POST"): Senaryo(
        _karar_istegi(
            "book-entry/",
            {"decision_no": 1, "page_no": 1},
            "GUNCELLE",
            "DURUM",
            durum="KABUL_EDILDI",
        )
    ),
    ("oab-decision-book-entry", "PATCH"): Senaryo(
        _karar_istegi(
            "book-entry/",
            {"decision_no": 1, "page_no": 2, "gerekce": "Uydurma gerekçe."},
            "GUNCELLE",
            "OLUSTUR",
            durum="DEFTERE_ISLENDI",
        )
    ),
    ("oab-decision-page-photo", "POST"): Senaryo(_karar_sayfasi),
    ("oab-decision-book-list", "POST"): Senaryo(_karar_defteri_istegi("", {}, "OLUSTUR")),
    ("oab-decision-book-detail", "PATCH"): Senaryo(
        _karar_defteri_istegi(".", {"page_count": 100}, "GUNCELLE")
    ),
    ("oab-decision-book-status", "POST"): Senaryo(
        _karar_defteri_istegi("status/", {"status": "DOLDU"}, "GUNCELLE", "DURUM")
    ),
    ("oab-document-book-detail", "PATCH"): Senaryo(
        _evrak_defteri_istegi("", {"page_count": 100}, "GUNCELLE")
    ),
    ("oab-document-book-status", "POST"): Senaryo(
        _evrak_defteri_istegi("status/", {"status": "DOLDU"}, "GUNCELLE", "DURUM")
    ),
    ("oab-membership-call-decision", "POST"): Senaryo(_yedek_karar_bagi),
    ("oab-membership-representative-decision", "POST"): Senaryo(_temsilci_karar_bagi),
    ("oab-assembly-call-decision", "POST"): Senaryo(_gk_karar_bagi),
    ("oab-dk-duty-assignment", "POST"): Senaryo(_dk_gorev_bolumu),
    ("oab-membership-substitute-call-yk", "POST"): Senaryo(_yk_yedek_cagrisi),
    ("oab-membership-substitute-call-dk", "POST"): Senaryo(_dk_yedek_cagrisi),
    ("oab-membership-drop", "POST"): Senaryo(_uyelik_dusur),
    ("oab-membership-cancel", "POST"): Senaryo(_uyelik_iptal),
    ("oab-membership-eligibility-basis", "PUT"): Senaryo(_engel_yaz),
    ("oab-representative-list", "POST"): Senaryo(_temsilci_ekle),
    ("oab-purchase-committee-list", "POST"): Senaryo(_alim_komisyonu),
    ("oab-document-e01", "POST"): Senaryo(_gorev_evraki("e01")),
    ("oab-document-e02", "POST"): Senaryo(_gorev_evraki("e02", AccountRole.DENETLEME_KURULU)),
    ("oab-document-e03", "POST"): Senaryo(_gorev_evraki("e03")),
    ("oab-document-e15", "POST"): Senaryo(_yk_evraki("e15")),
    ("oab-document-e16", "POST"): Senaryo(_yk_evraki("e16")),
    ("oab-document-e23", "POST"): Senaryo(_yk_evraki("e23")),
    ("oab-document-e65", "POST"): Senaryo(_yk_evraki("e65")),
    # F1c 11. adım: geçiş kurulumunun uçları (etiket `GECIS`; §7.9).
    ("oab-term-cancel", "POST"): Senaryo(_gecis_iptali),
    ("oab-term-meeting-day", "PUT"): Senaryo(_toplanti_gunu),
    ("oab-term-rule-revision", "POST"): Senaryo(_kural_surumu_gecisi),
    ("oab-transition-inherited", "POST"): Senaryo(_gecis_devralinan),
    ("oab-transition-election-counts", "POST"): Senaryo(_gecis_sayac_beyani),
    ("oab-transition-decision-book", "POST"): Senaryo(_gecis_karar_defteri),
    ("oab-transition-decision-book-cancel", "POST"): Senaryo(_gecis_karar_defteri_iptali),
    ("oab-transition-complete", "POST"): Senaryo(_gecis_tamamla),
    # F2 11. adım: genel kurul, genel kurul evrakı, yıllık iş takvimi ve gelen-giden evrak uçları.
    ("oab-assembly-list", "POST"): Senaryo(_gk_planla),
    ("oab-assembly-detail", "PATCH"): Senaryo(_gk_toplanti_bilgisi),
    ("oab-assembly-agenda-order", "PUT"): Senaryo(_gk_gundem_sirasi),
    ("oab-assembly-call", "POST"): Senaryo(_gk_cagri),
    ("oab-assembly-principal-call", "POST"): Senaryo(_gk_mudur_cagrisi),
    ("oab-assembly-audit-board-call", "POST"): Senaryo(_gk_dk_cagrisi),
    ("oab-assembly-call-document", "POST"): Senaryo(_gk_cagri_yazisi),
    ("oab-assembly-announcement", "POST"): Senaryo(_gk_ilan),
    ("oab-assembly-second-announcement", "POST"): Senaryo(_gk_ikinci_ilan),
    ("oab-announcement-evidence", "PUT"): Senaryo(_gk_ilan_kaniti),
    ("oab-announcement-attachments", "POST"): Senaryo(_gk_ilan_eki),
    ("oab-assembly-first-meeting", "POST"): Senaryo(_gk_birinci_toplanti),
    ("oab-assembly-second-meeting", "POST"): Senaryo(_gk_ikinci_toplanti),
    ("oab-assembly-cancel", "POST"): Senaryo(_gk_iptal),
    ("oab-assembly-attendance-corrections", "POST"): Senaryo(_gk_katilim_duzeltmesi),
    ("oab-assembly-attendance-marks", "POST"): Senaryo(_gk_katilim_isareti),
    ("oab-assembly-agenda", "POST"): Senaryo(_gk_gundem_ekle),
    ("oab-agenda-item-removal", "POST"): Senaryo(_gk_gundemden_cikar),
    ("oab-agenda-item-result", "POST"): Senaryo(_gk_karar_sonucu),
    ("oab-agenda-item-election", "POST"): Senaryo(_gk_secim),
    ("oab-agenda-item-election-form", "PUT"): Senaryo(_gk_secim_bicimi),
    ("oab-agenda-item-election-cancel", "POST"): Senaryo(_gk_secim_iptali),
    ("oab-agenda-item-discharge", "POST"): Senaryo(_gk_ibra),
    ("oab-agenda-item-attachments", "POST"): Senaryo(_gk_dosya_eki),
    ("oab-agenda-item-audit-board-attachment", "POST"): Senaryo(_gk_dk_dosya_eki),
    ("oab-assembly-presiding-board", "POST"): Senaryo(_gk_divan),
    ("oab-assembly-presiding-board-cancel", "POST"): Senaryo(_gk_divan_iptali),
    ("oab-assembly-candidates", "POST"): Senaryo(_gk_aday),
    ("oab-assembly-minutes", "PATCH"): Senaryo(_gk_tutanak_bilgisi),
    ("oab-assembly-minutes-complete", "POST"): Senaryo(_gk_tutanak_tamam),
    ("oab-assembly-term-transition", "POST"): Senaryo(_gk_donem_gecisi),
    ("oab-assembly-document", "POST"): Senaryo(_gk_evraki),
    ("oab-assembly-document-e05-audit-board", "POST"): Senaryo(_gk_dk_e05),
    ("oab-assembly-document-named", "POST"): Senaryo(_gk_adli_evrak),
    ("oab-document-e14", "POST"): Senaryo(_yillik_is_takvimi),
    ("oab-compliance-item-done", "POST"): Senaryo(_takvim_yapildi),
    ("oab-document-e04", "POST"): Senaryo(_aydinlatma_metni),
    ("oab-document-book-list", "POST"): Senaryo(_evrak_defteri),
    ("oab-document-record-list", "POST"): Senaryo(_evrak_kaydi),
    ("oab-document-record-attachments", "POST"): Senaryo(_evrak_kaydi_eki),
    ("oab-document-outgoing-record", "POST"): Senaryo(_giden_evrak_kaydi),
    # İlk hesap: satırlar yeni hesabındır (plan F1b-1); okul kartı parmak iziyle oluşur.
    ("security-enable", "POST"): _istek(
        lambda: Istek(
            "/api/v1/security/enable/",
            {"tanitici": "yonetici", "ad_soyad": "Uydurma Yönetici", "parola": YENI_PAROLA},
            _turler("HESAP", "KURTARMA", "OLUSTUR"),
            hesap=None,
        ),
        "parolasiz",
    ),
    ("security-unlock", "POST"): _istek(
        lambda: Istek(
            "/api/v1/security/unlock/",
            {"hesap": TEST_HESAP_ID, "parola": TEST_PAROLA},
            _turler("GIRIS"),
        ),
        "kilitli",
    ),
    ("security-lock", "POST"): _sabit("/api/v1/security/lock/", None, "KILIT"),
    ("security-recover", "POST"): _istek(
        lambda: Istek(
            "/api/v1/security/recover/",
            {
                "kurtarma_anahtari": TEST_KURTARMA_ANAHTARI,
                "hesap": TEST_HESAP_ID,
                "yeni_parola": YENI_PAROLA,
            },
            # `HESAP`: iki aşamalı sarmal özetinin bekleyen adımı (ayrı işlem; `app_password`).
            _turler("HESAP", "KURTARMA", "GIRIS"),
        ),
        "kilitli",
    ),
    ("security-change-password", "POST"): _sabit(
        "/api/v1/security/change-password/",
        {"parola": TEST_PAROLA, "yeni_parola": YENI_PAROLA},
        "HESAP",  # iki aşamalı sarmal özetinin bekleyen adımı
        "PAROLA",
    ),
    ("security-idle-lock", "PUT"): _sabit(
        "/api/v1/security/idle-lock/", {"dakika": 15}, "GUNCELLE"
    ),
    ("security-recovery-key-confirm", "POST"): _sabit(
        "/api/v1/security/recovery-key/confirm/",
        {"recovery_key": TEST_KURTARMA_ANAHTARI},
        "KURTARMA",
    ),
    ("security-recovery-key-renew", "POST"): _sabit(
        "/api/v1/security/recovery-key/renew/", {"password": TEST_PAROLA}, "KURTARMA"
    ),
    ("encrypted-backup-download", "POST"): Senaryo(_sifreli_yedek),
    ("security-integrity-orphan-wraps", "POST"): Senaryo(_sahipsiz_sarmal),
    ("security-integrity-reset-notice", "POST"): Senaryo(_parola_bildirimi),
    ("security-integrity-restore-seen", "POST"): Senaryo(_geri_yuklemeyi_gordum),
    ("backup-external-reminder", "PUT"): _sabit(
        "/api/v1/backups/external/", {"reminder_days": 14}, "GUNCELLE"
    ),
    # Kullanıcılar (plan F1b-2): hesap açma, kapama, askıdan çıkarma, parola sıfırlama, hesap
    # teslim pusulası.
    ("account-list", "POST"): Senaryo(_hesap_ac),
    ("account-close", "POST"): Senaryo(_hesabi_kapat),
    ("account-unsuspend", "POST"): Senaryo(_askidan_cikar),
    ("account-reset-password", "POST"): Senaryo(_parolayi_sifirla),
    ("account-handover-slip", "POST"): Senaryo(_teslim_pusulasi),
    # Yedek Raporu (plan F1b-3): dosya saklanmaz, tek izi `BASIM` satırıdır.
    ("backup-report", "POST"): _sabit("/api/v1/backups/report/", None, "BASIM"),
}

#: İz satırı YAZMAYAN yazma uçları ve gerekçeleri. Yeni bir uç buraya ancak gerekçesiyle girer.
#: Personel silme ve birleştirme F1b 5. adımdan beri izlidir (`IZLI_UCLAR`; `KVKK_SILME`).
MUAF_UCLAR: dict[tuple[str, str], str] = {
    ("oab-draft-text", "PUT"): (
        'Gerekçe kutusunun yarım metni (tasarım §7 "Yarım kalan metin"): ekran yazarken kısa '
        "aralıklarla yazar; hesabın tek, şifreli taslağıdır, kayıt değildir (`yarim_metin`, "
        "`MUAF_ISLEVLER`)."
    ),
    ("oab-draft-text", "DELETE"): (
        "Gerekçe kutusunun yarım metninin silinmesi (kayıt yapıldı ya da vazgeçildi; `yarim_metin`, "
        "`MUAF_ISLEVLER`)."
    ),
    ("app-quit", "POST"): (
        "Kayıt yazmaz: düzenli kapanışı başlatır. Oturum açıksa kapanış kilidi `KILIT` "
        "satırını oturumdaki hesabın adına yazar (masaüstü kancası, "
        "`oturum.kapanista_kilitle`; `test_denetim_izi.py`)."
    ),
    ("dashboard-last-session", "POST"): (
        "Kayıt yazmaz: 'Kontrol ettim' onayı süreç içidir (dosyaya ve veritabanına yazılmaz)."
    ),
    ("security-recovery-key-pdf", "POST"): (
        "Kayıt yazmaz: kurtarma anahtarı belgesinin basımı iz satırı yazmaz (plan F1b-1 "
        "'guvenlik.json şema 2'; birlik evrakı değildir, tasarım §9.7)."
    ),
    ("security-state-reset", "POST"): (
        "Yalnız hesap ve iz anahtarı YOKKEN çalışır (parmak izi ve şifreli tablolar boş): "
        "zincir yoktur, ilk hesaptan önce olay yazılmaz (plan F1b-1)."
    ),
    ("backup-inspect", "POST"): (
        "Kayıt yazmaz: seçilen dosyanın başlığını okur, yol gövdede gittiği için POST'tur "
        '(kullanıcı kararı 06.11.2026 "Elden seçilen yedeğin başlığını sunucu okur").'
    ),
    ("backup-restore", "POST"): (
        "Veritabanını değiştirir: satır kenara alınan veritabanına yazılamaz, yenisinde oturum "
        "yoktur. Ortak çekirdek `geri-yukleme-notu.json`'u yazar; `GERI_YUKLEME` satırı nottan "
        "ilk kilit açılışında yazılır (tasarım §4.4.4; `iz_dogrulama`, `test_iz_dogrulama.py`)."
    ),
}


def test_her_yazma_ucu_siniflandirilmistir() -> None:
    """Yeni bir yazma ucu eklendiyse: iz yazıyor mu? Senaryoyla IZLI_UCLAR'a ya da
    gerekçesiyle MUAF_UCLAR'a ekleyin (modül başlığı, madde 1)."""
    assert not set(IZLI_UCLAR) & set(MUAF_UCLAR)
    assert _yazma_uclari() == set(IZLI_UCLAR) | set(MUAF_UCLAR)
    assert all(gerekce.strip() for gerekce in MUAF_UCLAR.values())


def _son_seq() -> int:
    bas = denetim_izi.zincir_basi()
    return 0 if bas is None else bas[0]


def _parametreler() -> list[Any]:
    return [
        pytest.param(
            uc,
            id=f"{uc[0]}-{uc[1]}",
            marks=[pytest.mark.hesapsiz] if senaryo.ortam == "parolasiz" else [],
        )
        for uc, senaryo in sorted(IZLI_UCLAR.items())
    ]


#: Tablo karşılaştırmasının dışında kalan modeller: izin kendisi ve iz anahtarı
#: (`LISTESIZ_MODELLER`; anahtar ilk hesapla aynı işlemde yazılır).
_KARSILASTIRMA_DISI = frozenset({"AuditTrail", "AuditKey"})
#: Satırı iz satırı DOĞURMAYAN, yalnız eklenen modeller: zincir dışı erişim günlüğü (tasarım
#: §4.6.4). Eklenen satırı izsiz geçer; silinen ya da değişen satırı ucu düşürür (satır
#: değişmez, yalnız saklama süresinin gün işi siler — `KVKK_SILME`; bir uç silmez).
_YALNIZ_EKLENEN = frozenset({"okul.AccessLog"})


def _tablolar() -> dict[str, dict[str, tuple[Any, ...]]]:
    """`okul` ve `oab` modellerinin BÜTÜN satırları, ham SQL ile: etiket → {kimlik metni: satır}.

    Ham okunur: şifreli sütun token'ıyla karşılaştırılır (kilitliyken de okunur, çözülmez).
    Kimlik `denetim_izi.kimlik_metni` biçimindedir (iz satırının `object_id`'siyle aynı).
    """
    sonuc: dict[str, dict[str, tuple[Any, ...]]] = {}
    for model in bekci_modelleri():
        if model.__name__ in _KARSILASTIRMA_DISI:
            continue
        pk = model._meta.pk
        assert pk is not None
        with connection.cursor() as cursor:
            cursor.execute(f'SELECT * FROM "{model._meta.db_table}"')  # noqa: S608 — sabit ad
            sutunlar = [kolon[0] for kolon in cursor.description]
            sira = sutunlar.index(pk.column)
            sonuc[denetim_izi.model_etiketi(model)] = {
                denetim_izi.kimlik_metni(model, satir[sira]): tuple(satir)
                for satir in cursor.fetchall()
            }
    return sonuc


def _degisen_kayitlar(
    once: dict[str, dict[str, tuple[Any, ...]]], sonra: dict[str, dict[str, tuple[Any, ...]]]
) -> set[tuple[str, str]]:
    """Eklenen, değişen ya da silinen kayıtlar: (model etiketi, kimlik metni)."""
    degisen: set[tuple[str, str]] = set()
    for etiket in once.keys() | sonra.keys():
        eski, yeni = once.get(etiket, {}), sonra.get(etiket, {})
        degisen |= {
            (etiket, kimlik)
            for kimlik in eski.keys() | yeni.keys()
            if eski.get(kimlik) != yeni.get(kimlik)
        }
    return degisen


def _eklenen_gunluk_satirlari(
    once: dict[str, dict[str, tuple[Any, ...]]], degisen: set[tuple[str, str]]
) -> set[tuple[str, str]]:
    """Değişenlerden yalnız eklenen erişim günlüğü satırları (önceki görüntüde olmayanlar)."""
    return {
        (etiket, kimlik)
        for etiket, kimlik in degisen
        if etiket in _YALNIZ_EKLENEN and kimlik not in once.get(etiket, {})
    }


def _kvkk_silme_karsiligi(
    once: dict[str, dict[str, tuple[Any, ...]]],
    sonra: dict[str, dict[str, tuple[Any, ...]]],
    satirlar: Iterable[AuditTrail],
) -> set[tuple[str, str]]:
    """`KVKK_SILME` satırlarının karşıladığı silinen kayıtlar (modül başlığı, madde 1).

    Satır kimlik taşımaz: bir modelin bu istekte silinen kayıtları, o modelin `KVKK_SILME`
    satırlarının adetleri toplamı silinen kayıt sayısına EŞİTSE karşılanır. Erişim günlüğü
    (`_YALNIZ_EKLENEN`) dışarıdadır: onun silmesini bir uç yapmaz (gün işi).
    """
    adetler: dict[str, int] = {}
    for satir in satirlar:
        if satir.action == "KVKK_SILME":
            adetler[satir.model] = adetler.get(satir.model, 0) + int(satir.values["adet"][1])
    karsilanan: set[tuple[str, str]] = set()
    for etiket, adet in adetler.items():
        if etiket in _YALNIZ_EKLENEN:
            continue
        silinen = once.get(etiket, {}).keys() - sonra.get(etiket, {}).keys()
        if len(silinen) == adet:
            karsilanan |= {(etiket, kimlik) for kimlik in silinen}
    return karsilanan


#: Satır başına iz yazmayan, partisinin iziyle karşılanan modeller (modül başlığı, madde 1).
_PARTI_MODELLERI = frozenset({"okul.ParentRoster"})


def _parti_karsiligi(
    once: dict[str, dict[str, tuple[Any, ...]]],
    sonra: dict[str, dict[str, tuple[Any, ...]]],
    satirlar: Iterable[AuditTrail],
) -> set[tuple[str, str]]:
    """Partisinin izi bu istekte yazılmış EKLENEN veli satırları.

    Veli satırı kişisiz parti satırıyla yazılır (`services.imports`): eklenen satır, bağlı
    olduğu aktarım koşusunun (`ImportRun`) bu istekte yazılmış bir iz satırı varsa karşılanır.
    Değişen satır karşılanmaz (veli satırı güncellenmez); silinen satırı `KVKK_SILME` karşılar.
    """
    kosular = {satir.object_id for satir in satirlar if satir.model == "okul.ImportRun"}
    eklenen = sonra.get("okul.ParentRoster", {}).keys() - once.get("okul.ParentRoster", {}).keys()
    bagli = ParentRoster.objects.filter(pk__in=eklenen).values_list("pk", "import_run_id")
    return {("okul.ParentRoster", str(pk)) for pk, kosu in bagli if str(kosu) in kosular}


#: Katılım işaretinin sütunları (plan F2 §7 U33; `genel_kurul.katilim_isaretle`).
_ISARET_SUTUNLARI = frozenset({"attended_assembly_id", "attended_meeting"})


def _isaret_karsiligi(
    once: dict[str, dict[str, tuple[Any, ...]]],
    sonra: dict[str, dict[str, tuple[Any, ...]]],
    satirlar: Iterable[AuditTrail],
) -> set[tuple[str, str]]:
    """Kişisiz `ISARET` satırının karşıladığı DEĞİŞEN veli satırları: yalnız işaret sütunları değişmiş
    olmalı (modül başlığı, madde 1). Eklenen ve silinen satır karşılanmaz."""
    if not any(
        satir.action == "ISARET" and satir.model == "okul.ParentRoster" for satir in satirlar
    ):
        return set()
    with connection.cursor() as cursor:
        cursor.execute(f'SELECT * FROM "{ParentRoster._meta.db_table}" LIMIT 0')  # noqa: S608
        sutunlar = [kolon[0] for kolon in cursor.description]
    eski, yeni = once.get("okul.ParentRoster", {}), sonra.get("okul.ParentRoster", {})
    karsilanan: set[tuple[str, str]] = set()
    for kimlik in eski.keys() & yeni.keys():
        farkli = {
            sutunlar[i]
            for i, (a, b) in enumerate(zip(eski[kimlik], yeni[kimlik], strict=True))
            if a != b
        }
        if farkli and farkli <= _ISARET_SUTUNLARI:
            karsilanan.add(("okul.ParentRoster", kimlik))
    return karsilanan


def _izsiz_degisiklikler(
    once: dict[str, dict[str, tuple[Any, ...]]],
    sonra: dict[str, dict[str, tuple[Any, ...]]],
    izlenen: set[tuple[str, str]],
) -> set[tuple[str, str]]:
    """İzi olmayan değişiklikler: eklenen erişim günlüğü satırı dışında değişen her kayıt.

    Silinen ya da değişen erişim günlüğü satırı burada kalır: onun iz satırı yoktur
    (`KVKK_SILME`'nin kimliği boştur), uç düşer. Öteki modellerin `KVKK_SILME` karşılığı
    `izlenen`'e çağıran ekler (`_kvkk_silme_karsiligi`).
    """
    degisen = _degisen_kayitlar(once, sonra)
    return degisen - _eklenen_gunluk_satirlari(once, degisen) - izlenen


@pytest.mark.django_db
@pytest.mark.parametrize("uc", _parametreler())
def test_izli_yazma_ucu_iz_satiri_yazar(
    uc: tuple[str, str], request: pytest.FixtureRequest, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Her izli uç gerçek istekle sürülür: yeni satırlar, türler, hesap, içerik MAC'i, zincir;
    değişen HER kaydın bu istekte iz satırı vardır ve kayıt bütünlüğü tutar (madde 1)."""
    senaryo = IZLI_UCLAR[uc]
    if senaryo.ortam == "parolasiz":
        request.getfixturevalue("parolasiz")
    istek = senaryo.kur(monkeypatch)
    if senaryo.ortam == "kilitli":
        # Düzenli kilitlenme gibi çapa yazılır (zincir varsayılan hesabın satırıyla başlar):
        # kilit açılışı çapasız zinciri "çapa yok" bulgusuyla `BUTUNLUK` satırına yazardı.
        iz_durumu.capa_yaz()
        app_password.lock()
    bas = _son_seq()
    once = _tablolar()

    yanit: Any
    if istek.dosya is not None:
        yanit = APIClient().post(
            istek.yol,
            {"file": SimpleUploadedFile(istek.dosya[0], istek.dosya[1])},
            format="multipart",
        )
    else:
        yanit = APIClient().generic(
            uc[1],
            istek.yol,
            data=json.dumps(istek.govde) if istek.govde is not None else "",
            content_type="application/json",
        )

    assert 200 <= yanit.status_code < 300, (uc, yanit.status_code, yanit.content[:300])
    yeni = list(AuditTrail.objects.filter(seq__gt=bas).order_by("seq"))
    assert yeni, f"{uc}: başarılı yazma iz satırı bırakmadı"
    assert {satir.action for satir in yeni} == istek.beklenen, uc
    hesap = istek.hesap
    if hesap is None:
        hesap = str(Account.objects.get(login_name="yonetici").pk)
    for satir in yeni:
        assert satir.actor == "HESAP", (uc, satir)
        assert str(satir.account_id) == hesap, (uc, satir)
    # Değişen her kaydın bu istekte yazılmış bir iz satırı vardır (iki kayıt yazıp birini
    # izleyen uç burada düşer); erişim günlüğünde yalnız ekleme izsiz geçer.
    sonra = _tablolar()
    degisen = _degisen_kayitlar(once, sonra)
    izlenen = {(satir.model, satir.object_id) for satir in yeni}
    izlenen |= _kvkk_silme_karsiligi(once, sonra, yeni)
    izlenen |= _parti_karsiligi(once, sonra, yeni)
    izlenen |= _isaret_karsiligi(once, sonra, yeni)
    izsiz = _izsiz_degisiklikler(once, sonra, izlenen)
    assert not izsiz, (uc, sorted(izsiz))
    if crypto.is_unlocked():
        assert denetim_izi.zinciri_dogrula() == []
        for etiket, kimlik in sorted(degisen - _eklenen_gunluk_satirlari(once, degisen)):
            if etiket in _PARTI_MODELLERI:
                continue  # içerik MAC'i yoktur (`models.ParentRoster`)
            model = django_apps.get_model(etiket)
            if model._base_manager.filter(pk=kimlik).exists():
                assert denetim_izi.kaydi_dogrula(model, kimlik) is True, (uc, etiket, kimlik)
        for satir in yeni:
            if not satir.record_mac:
                continue
            model = django_apps.get_model(satir.model)
            if model._base_manager.filter(pk=satir.object_id).exists():
                assert denetim_izi.kaydi_dogrula(model, satir.object_id) is True, (uc, satir)


# ============================================================ kaynak taraması

#: Yazıcının giriş noktaları (`denetim_izi`).
YAZICI_GIRISLERI = frozenset(
    {"kayit", "olay", "degisiklik", "kilit_olayi", "kilitli_olay", "kvkk_silme", "basim"}
)
#: Model örneği yazımı (`save`, katı silme, geri alma): konumsal argümansız çağrı. Konumsal
#: argümanlı `save` ORM dışıdır (openpyxl `kitap.save(tampon)`).
_ORNEK_YAZIMLARI = frozenset({"save", "hard_delete", "restore"})
#: Yönetici, queryset ve ilişki yöneticisi yazımı: alıcısı NE OLURSA OLSUN yazım sayılır —
#: `qs = X.objects.filter(..); qs.update(..)`, `yil.terms.update_or_create(..)`,
#: `selectors.personnel_all().update(..)` de. `delete` yalnız konumsal argümansızken
#: (örnek ya da queryset silmesi; `cache.delete(anahtar)` ORM dışıdır). Aynı adlı ORM dışı
#: çağrılar (`set.update`, `hashlib…update`) `ORM_DISI_CAGRILAR`'da ADIYLA ve gerekçesiyle.
_TOPLU_YAZIMLAR = frozenset(
    {
        "create",
        "get_or_create",
        "update_or_create",
        "bulk_create",
        "bulk_update",
        "update",
        "_raw_delete",  # model yöntemlerini atlar; üretimde çağrısı yoktur
    }
)
#: Ham SQL yazımı.
_HAM_SQL = frozenset({"execute", "executemany", "executescript"})
#: Modelin adlı yazım ilkeleri (`ILKELLER`'de duran ilkelin kendisi): çağrısı, alıcısı ne olursa
#: olsun yazımdır — çağıran izlemiyorsa düşer.
_ILKEL_YAZIMLARI = frozenset({"_saklama_disini_sil"})

#: Yazım taşıyan ama izlenmesi gerekmeyen İLKELLER (göreli dosya yolu, birim) → gerekçe.
#: Dosyanın tamamı taranır: modele yeni bir yazım eklenirse yakalanır, yalnız burada adı
#: geçen ilkel muaftır.
_MODEL_ILKELI = (
    "Modelin yumuşak silme / geri alma ilkesi (`shared.models`): kendisi kayıt yazar ama izi "
    "onu çağıran servis düşer (`degisiklik`, `deleted_at`'li `DURUM` satırı); servislerin "
    "çağrısı bu taramanın kapsamındadır."
)
ILKELLER: dict[tuple[str, str], str] = {
    ("apps/okul/denetim_izi.py", "_ekle"): (
        "Yazıcının kendisi: zincirin satırını ekler (iz satırının izi olmaz)."
    ),
    ("apps/okul/services/satir_izi.py", "hesap_satirlarini_izle"): (
        "Yazıcının geri yüklemedeki ORM'siz eşi (kullanıcı kararı 03.11.2026, K-e): özet "
        "onarımının değiştirdiği her hesap satırı için zincirin sonuna `SISTEM` `HESAP` satırı "
        "ekler (iz satırının izi olmaz). Biçimi `_ekle`'ninkiyle birebirdir; eşitliği "
        "`test_satir_izi.py` sınar."
    ),
    ("shared/models.py", "BaseModel.delete"): _MODEL_ILKELI,
    ("shared/models.py", "BaseModel.hard_delete"): _MODEL_ILKELI,
    ("shared/models.py", "BaseModel.restore"): _MODEL_ILKELI,
    ("shared/models.py", "SoftDeleteQuerySet.delete"): _MODEL_ILKELI,
    ("shared/models.py", "SoftDeleteQuerySet.hard_delete"): _MODEL_ILKELI,
    ("apps/oab/models/genel_kurul.py", "_GenelKurulQuerySet.update"): (
        "Genel kurulun toplu güncelleme ilkesi (plan F2 3. adım, U7): dondurulmuş yeter sayıyı "
        "değiştiren toplu güncellemeyi reddeder, ötekini modelin ilkeline bırakır; kendisi iz "
        "yazmaz, izi onu çağıran servis düşer (servislerin çağrısı bu taramanın kapsamındadır)."
    ),
    ("apps/oab/models/denetim.py", "_DenetimRaporuQuerySet.update"): (
        "Denetleme Kurulu raporunun toplu güncelleme ilkesi (plan F2 3. adım, S6 (ii)): md. 14/5 "
        "bağını bozan toplu güncellemeyi (çağrıya bağlı raporun md. 6 işaretini kaldırma, başka "
        "raporla çağrılmış genel kurula bağlama) reddeder, ötekini modelin ilkeline bırakır; kendisi "
        "iz yazmaz, izi onu çağıran servis düşer (servislerin çağrısı bu taramanın kapsamındadır)."
    ),
    ("apps/okul/models.py", "_AccessLogQuerySet._saklama_disini_sil"): (
        "Erişim günlüğünün tek silme ilkesi (saklama süresi dolan satırlar): kendisi siler, "
        "izini (`KVKK_SILME`) çağıranı düşer. Bu tarama ilkelin çağrısını yazım sayar "
        "(`_ILKEL_YAZIMLARI`): çağıran yazıcıyı (`denetim_izi.kvkk_silme`) çağırmıyorsa düşer — "
        "bugün tek çağıranı `erisim_gunlugu.suresi_dolanlari_sil` izlidir. Çağıranın TEK "
        "olduğunu ve iz satırının silmeyle AYNI işlemde yazıldığını tarama göremez; onları "
        "`test_erisim_gunlugu.py` sınar (kaynak taraması ve geri alma testi)."
    ),
}

#: İzsiz kalabilen işlevler (göreli dosya yolu, birim) → gerekçe. Başka muafiyet yoktur.
MUAF_ISLEVLER: dict[tuple[str, str], str] = {
    ("apps/oab/services/yarim_metin.py", "kaydet"): (
        "Gerekçe kutusunun kısa süreli taslağı: kısa aralıklarla yazılır, kayıt değildir (tasarım §7 "
        "'Yarım kalan metin'); `DraftText` modeli izsizdir (`LISTESIZ_MODELLER`)."
    ),
    ("apps/oab/services/yarim_metin.py", "temizle"): (
        "Yarım metnin silinmesi: kaydedilen gerekçenin izi `services.uyum`'dadır, taslağın izi yoktur "
        "(`LISTESIZ_MODELLER`)."
    ),
    ("apps/okul/services/ozet_onarimi.py", "ozetleri_onar"): (
        "Geri yüklemenin parola kaydı özeti onarımı (kullanıcı kararı 03.11.2026): ORM'siz, "
        "takastan ÖNCE geri yüklenecek `.tmp` dosyasında; o veritabanında oturum yoktur, "
        "`denetim_izi` yazıcısı çağrılamaz. Değiştirdiği her satırın izi aynı `sqlite3` "
        "işleminde ORM'siz yazıcının `SISTEM` `HESAP` satırıdır "
        "(`satir_izi.hesap_satirlarini_izle`, ilkeller listesinde); geri yüklemenin kendisi ilk "
        "kilit açılışında `GERI_YUKLEME` satırıyla izlenir."
    ),
    ("apps/okul/erisim_gunlugu.py", "yaz"): (
        "Erişim günlüğünün tek yazıcısı: günlük zincir dışıdır (tasarım §4.6.4), satırı iz "
        "satırı doğurmaz; silmesi izlidir (`KVKK_SILME`)."
    ),
}

#: Yazımın izini düşen SAF iz yardımcıları (göreli dosya yolu, birim) → gerekçe. Yalnız
#: bunları çağırmak bir yazımı izli kılar; kendisi yazan, sistem olayı yazan
#: (`iz_durumu.sistem_olayi`, `iz_dogrulama.yaz`) ya da başka bir kaydı izleyen servis
#: SAYILMAZ (o kendi kaydını izler, çağıranın yazdığını değil). Her biri yazıcıyı doğrudan
#: çağırır ve kendisi ORM yazımı taşımaz (`test_saf_iz_yardimcilari_gercekten_saftir`).
SAF_IZ_YARDIMCILARI: dict[tuple[str, str], str] = {
    ("apps/okul/services/setup.py", "_izle"): (
        "Okul kartının yazımının satırı: verilen kaydı `denetim_izi.kayit` ile izler "
        "(OLUSTUR ya da verilen tür); başka iş yapmaz."
    ),
}

#: Yazım adını taşıyan ama ORM'e dokunmayan çağrılar: (göreli dosya yolu, birim, çağrının
#: kaynak metni) → gerekçe. Yeni bir eşleşme ancak gerekçesiyle girer; bayat kayıt düşer
#: (`test_orm_disi_cagrilar_bayat_degildir`).
ORM_DISI_CAGRILAR: dict[tuple[str, str, str], str] = {
    ("apps/okul/services/app_password.py", "_archived_wrap_ids", "kimlikler.update"): (
        "Python kümesi (`set.update`): arşivlerdeki sarmal kimlikleri."
    ),
    ("apps/okul/services/geri_yukleme_notu.py", "dosya_ozeti", "ozet.update"): (
        "`hashlib.sha256().update`: kenara alınan dosyanın özeti."
    ),
    ("apps/okul/services/geri_yukleme_yetkisi.py", "hesap_satiri", "baglanti.execute"): (
        "Salt okuma: hesap satırının mühre giren sütunlarını okur; metni hesap bağı sütunları "
        "olmayan eski görüntü için sabitlerden kurulur (plan F1c 7. adım)."
    ),
    ("apps/okul/services/geri_yukleme_yetkisi.py", "hesap_satirlari", "baglanti.execute"): (
        "Salt okuma: bütün hesap satırlarının mühre giren sütunlarını okur; metni hesap bağı "
        "sütunları olmayan eski görüntü için sabitlerden kurulur (plan F1c 7. adım)."
    ),
    ("apps/okul/services/satir_izi.py", "_hesap_satiri", "baglanti.execute"): (
        "Salt okuma: hesap satırının içerik MAC'ine giren sütunlarını okur; metni hesap bağı "
        "sütunları olmayan eski görüntü için sabitlerden kurulur (plan F1c 7. adım)."
    ),
    ("apps/okul/services/satir_izi.py", "_iz_satirlari", "baglanti.execute"): (
        "Salt okuma: denetim izi satırlarını okur (bu modülün iki sabit `WHERE` koşulu); metni "
        "sütunları olmayan eski görüntü için sabitlerden kurulur."
    ),
    ("apps/okul/services/satir_izi.py", "okuma_islemi", "baglanti.execute"): (
        "Okuma işleminin sınırları (`BEGIN`, `COMMIT`, hata yolunda `ROLLBACK`): kayıt yazmaz; "
        "satırın izinin okumaları tek anlık görüntüdedir (bağımsız denetim bulgusu: yanlış alarm)."
    ),
    ("desktop/backup.py", "_goruntunun_manifestosu", "goruntu.execute"): (
        "Yedek görüntüsünden `SELECT`: manifestoyu okur, kayıt yazmaz; canlı veritabanına dokunmaz."
    ),
    ("desktop/backup.py", "wal_bosalt", "baglanti.execute"): (
        "`PRAGMA wal_checkpoint`: kayıt yazmaz, WAL günlüğünü ana dosyaya aktarır."
    ),
    ("desktop/django_bootstrap.py", "unknown_applied_migrations", "bilinen.update"): (
        "Python kümesi (`set.update`): bilinen göç adları."
    ),
    ("desktop/integrity.py", "check_database_integrity", "connection.execute"): (
        "`PRAGMA integrity_check`: açılıştaki bütünlük denetimi, salt okur."
    ),
    ("desktop/window.py", "WindowController._one_getir", "window.restore"): (
        "Pencereyi simge durumundan geri getirir (pywebview); veritabanına dokunmaz."
    ),
}

#: Taramanın kökleri: `apps/` altındaki BÜTÜN uygulamalar, `shared` ve masaüstü kabuğu.
MASAUSTU = Path(desktop.__file__).resolve().parent


def _salt_okuma_sorgusu_mu(cagri: ast.Call) -> bool:
    """Ham SQL'in ilk argümanı `SELECT` ile başlayan sabit bir metin mi? (salt okuma)

    Yalnız kaynakta görünen sabit metin sayılır: değişkenle, biçimlenmiş metinle ya da
    `executescript` ile verilen sorgu yazım sayılır (fail-closed). Örnek: geri yükleme
    notunun kenara alınacak veritabanının zincir başını salt okunur `sqlite3` ile okuması.
    """
    if not cagri.args or not isinstance(cagri.args[0], ast.Constant):
        return False
    metin = cagri.args[0].value
    return isinstance(metin, str) and metin.lstrip().upper().startswith("SELECT ")


def _orm_yazimi_mi(cagri: ast.Call) -> bool:
    """ORM ya da ham SQL yazımı mı? (kural `_TOPLU_YAZIMLAR`'ın yorumunda)"""
    if not isinstance(cagri.func, ast.Attribute):
        return False
    ad = cagri.func.attr
    if ad in _HAM_SQL:
        return not (ad == "execute" and _salt_okuma_sorgusu_mu(cagri))
    if ad in _ORNEK_YAZIMLARI or ad == "delete":
        return not cagri.args
    return ad in _TOPLU_YAZIMLAR or ad in _ILKEL_YAZIMLARI


def _yazici_cagrisi_mi(cagri: ast.Call) -> bool:
    return (
        isinstance(cagri.func, ast.Attribute)
        and cagri.func.attr in YAZICI_GIRISLERI
        and isinstance(cagri.func.value, ast.Name)
        and cagri.func.value.id == "denetim_izi"
    )


def _noktali_ad(dugum: ast.expr) -> str | None:
    """`a.b.c` biçimindeki ad zinciri (yalnız ad ve öznitelik); değilse None."""
    if isinstance(dugum, ast.Name):
        return dugum.id
    if isinstance(dugum, ast.Attribute):
        ust = _noktali_ad(dugum.value)
        return None if ust is None else f"{ust}.{dugum.attr}"
    return None


def _modul_yolu(noktali: str) -> list[str]:
    """Modülün göreli dosya yolu adayları (`desktop.x` → `desktop/x.py`)."""
    taban = noktali.replace(".", "/")
    return [f"{taban}.py", f"{taban}/__init__.py"]


@dataclass
class _Islev:
    """Tarama birimi: modül düzeyindeki işlev ya da `Sınıf.yöntem` (iç işlevleri dahil)."""

    ad: str
    satir: int
    sinif: str | None = None
    #: ORM yazımları: (satır, çağrının kaynak metni).
    yazimlar: list[tuple[int, str]] = field(default_factory=list)
    #: Çözülmemiş çağrılar: ("ad", f) ya da ("oznitelik", "a.b", f).
    cagrilar: list[tuple[str, ...]] = field(default_factory=list)
    yazici: bool = False


@dataclass
class _Modul:
    yol: str
    birimler: dict[str, _Islev]
    #: Yerel ad → modülün noktalı adı (`import x.y as z`, `from x import y` y bir modülse).
    modul_adlari: dict[str, str]
    #: Yerel ad → (modülün noktalı adı, işlev adı) (`from x.y import f`).
    islev_adlari: dict[str, tuple[str, str]]


def _modulu_tara(yol: str, kaynak: str) -> _Modul:
    """Bir dosyanın birimleri, ORM yazımları, çağrıları ve içe aktarmaları.

    İç içe işlev dıştakinin parçasıdır (yazımı ve izi aynı birime sayılır). Modül düzeyindeki
    çağrılar `<modül>` birimidir; sınıf yöntemi `Sınıf.yöntem` adını taşır.
    """
    agac = ast.parse(kaynak)
    birimler: dict[str, _Islev] = {"<modül>": _Islev("<modül>", 0)}
    modul_adlari: dict[str, str] = {}
    islev_adlari: dict[str, tuple[str, str]] = {}

    def aktarim(dugum: ast.AST) -> None:
        if isinstance(dugum, ast.Import):
            for ad in dugum.names:
                if ad.asname:
                    modul_adlari[ad.asname] = ad.name
                else:
                    kok = ad.name.split(".")[0]
                    modul_adlari[kok] = kok
        elif isinstance(dugum, ast.ImportFrom) and dugum.module and not dugum.level:
            for ad in dugum.names:
                yerel = ad.asname or ad.name
                modul_adlari[yerel] = f"{dugum.module}.{ad.name}"
                islev_adlari[yerel] = (dugum.module, ad.name)

    def gez(dugum: ast.AST, islev: _Islev) -> None:
        for ic in ast.iter_child_nodes(dugum):
            if isinstance(ic, ast.Import | ast.ImportFrom):
                aktarim(ic)
                continue
            if isinstance(ic, ast.Call):
                if _orm_yazimi_mi(ic):
                    islev.yazimlar.append((ic.lineno, ast.unparse(ic.func)))
                if _yazici_cagrisi_mi(ic):
                    islev.yazici = True
                if isinstance(ic.func, ast.Name):
                    islev.cagrilar.append(("ad", ic.func.id))
                elif isinstance(ic.func, ast.Attribute):
                    alici = _noktali_ad(ic.func.value)
                    if alici is not None:
                        islev.cagrilar.append(("oznitelik", alici, ic.func.attr))
            gez(ic, islev)

    def birim_ekle(dugum: ast.FunctionDef | ast.AsyncFunctionDef, sinif: str | None) -> None:
        ad = dugum.name if sinif is None else f"{sinif}.{dugum.name}"
        birim = _Islev(ad, dugum.lineno, sinif)
        birimler[ad] = birim
        gez(dugum, birim)

    for ust in agac.body:
        if isinstance(ust, ast.FunctionDef | ast.AsyncFunctionDef):
            birim_ekle(ust, None)
        elif isinstance(ust, ast.ClassDef):
            for ic in ust.body:
                if isinstance(ic, ast.FunctionDef | ast.AsyncFunctionDef):
                    birim_ekle(ic, ust.name)
                else:
                    gez(ic, birimler["<modül>"])
        elif isinstance(ust, ast.Import | ast.ImportFrom):
            aktarim(ust)
        else:
            gez(ust, birimler["<modül>"])
    return _Modul(yol, birimler, modul_adlari, islev_adlari)


Birim = tuple[str, str]


def _cozumle(moduller: dict[str, _Modul]) -> dict[Birim, set[Birim]]:
    """Her birimin çağırdığı TARANAN birimler: (modül, işlev) çiftiyle, ada göre DEĞİL.

    Aynı modüldeki ad, `self.f`/`cls.f` (aynı sınıf), içe aktarılmış modülün özniteliği
    (`app_password.f`, `apps.okul.iz_durumu.f`) ve `from m import f` çözülür. Başka bir
    alıcıdaki çağrı (`nesne.delete()`, `gun.save()`) HİÇBİR birime çözülmez: ORM yazımının
    adı bir görünüm yöntemiyle aynı olsa da ("delete") iz çağrısı sayılmaz.
    """

    def bul(noktali: str, islev: str) -> Birim | None:
        for aday in _modul_yolu(noktali):
            if aday in moduller and islev in moduller[aday].birimler:
                return (aday, islev)
        return None

    kenarlar: dict[Birim, set[Birim]] = {}
    for yol, modul in moduller.items():
        for ad, birim in modul.birimler.items():
            hedefler: set[Birim] = set()
            for cagri in birim.cagrilar:
                hedef: Birim | None = None
                if cagri[0] == "ad":
                    if cagri[1] in modul.birimler:
                        hedef = (yol, cagri[1])
                    elif cagri[1] in modul.islev_adlari:
                        hedef = bul(*modul.islev_adlari[cagri[1]])
                else:
                    alici, islev = cagri[1], cagri[2]
                    if alici in ("self", "cls") and birim.sinif is not None:
                        yontem = f"{birim.sinif}.{islev}"
                        hedef = (yol, yontem) if yontem in modul.birimler else None
                    else:
                        kok, _, kalan = alici.partition(".")
                        if kok in modul.modul_adlari:
                            tam = modul.modul_adlari[kok] + (f".{kalan}" if kalan else "")
                            hedef = bul(tam, islev)
                if hedef is not None and hedef != (yol, ad):
                    hedefler.add(hedef)
            kenarlar[(yol, ad)] = hedefler
    return kenarlar


@dataclass(frozen=True)
class TaramaSonucu:
    """Kaynak taramasının sonucu: izsiz yazımlar ve kullanılan muafiyet kayıtları."""

    #: (dosya, birim, satır, çağrı metni).
    izsizler: list[tuple[str, str, int, str]]
    #: Eşleşen ORM dışı çağrı kayıtları (bayatlık denetimi için).
    kullanilan_orm_disi: set[tuple[str, str, str]]
    #: Her birim: (yazıcıyı doğrudan çağırır mı, ORM yazımı var mı).
    birimler: dict[Birim, tuple[bool, bool]]


def _tara(
    kaynaklar: dict[str, str],
    *,
    saf_yardimcilar: Iterable[Birim] = (),
    orm_disi: Iterable[tuple[str, str, str]] = (),
    ilkeller: Iterable[Birim] = (),
) -> TaramaSonucu:
    """İzsiz ORM yazımı taşıyan birimler (kural modül başlığında, madde 2).

    Yazım taşıyan birim şu üç hâlden birinde izlidir: (1) yazıcıyı doğrudan çağırır;
    (2) ADIYLA verilmiş bir saf iz yardımcısını (`SAF_IZ_YARDIMCILARI`) çağırır; (3) modüle
    özel (`_` önekli) bir yardımcıdır, en az bir çağıranı vardır ve BÜTÜN çağıranları
    izcidir. İzci, (1) ya da (2) olan birimdir ya da AYNI modüldeki `_` önekli bir izciyi
    çağıran birimdir (ör. `setup._satiri_al`: satırı alır ya da oluşturur; çağıranı
    `set_roadmap_mark` izini `_save_roadmap` → `_izle` üzerinden düşer). Eşleme (modül, işlev)
    çiftiyledir (`_cozumle`). Kendi kaydının izini yazan BAŞKA bir servisi çağırmak yetmez: o
    servis kendi kaydını izler, çağıranın yazdığını değil — yardımcının arkasında da: başka
    modülün servisini (`hesaplar.close_account`) ya da kamuya açık bir sistem olayı kapısını
    (`iz_durumu.sistem_olayi`, `iz_dogrulama.yaz`) çağıran birim bu yüzden izci DEĞİLDİR,
    onun `_` önekli yardımcısının yazımı izsiz sayılır (bağımsız denetim bulgusu).
    """
    moduller = {yol: _modulu_tara(yol, kaynak) for yol, kaynak in kaynaklar.items()}
    kenarlar = _cozumle(moduller)
    saf = set(saf_yardimcilar)
    orm_disi_kumesi = set(orm_disi)
    ilkel_kumesi = set(ilkeller)
    kullanilan: set[tuple[str, str, str]] = set()

    yazimlar: dict[Birim, list[tuple[int, str]]] = {}
    for yol, modul in moduller.items():
        for ad, birim in modul.birimler.items():
            gercek = []
            for satir, metin in birim.yazimlar:
                if (yol, ad, metin) in orm_disi_kumesi:
                    kullanilan.add((yol, ad, metin))
                else:
                    gercek.append((satir, metin))
            yazimlar[(yol, ad)] = gercek

    cagiranlar: dict[Birim, set[Birim]] = {}
    for kaynak_birim, hedefler in kenarlar.items():
        for hedef in hedefler:
            cagiranlar.setdefault(hedef, set()).add(kaynak_birim)

    yazici = {
        (yol, ad)
        for yol, modul in moduller.items()
        for ad, birim in modul.birimler.items()
        if birim.yazici
    }

    def ozel(birim_: Birim) -> bool:
        return birim_[1].rsplit(".", 1)[-1].startswith("_")

    dogrudan = yazici | {birim_ for birim_, hedefler in kenarlar.items() if hedefler & saf}
    # İzci: yazıcıyı ya da bir saf iz yardımcısını doğrudan çağıran birim; yayılım YALNIZ aynı
    # modüldeki `_` önekli bir izciye giden kenarla (başka modülün servisi ya da kamuya açık
    # bir kapı çağıranı izci yapmaz; belge dizesi).
    izci = set(dogrudan)
    degisti = True
    while degisti:
        degisti = False
        for birim_, hedefler in kenarlar.items():
            if birim_ in izci:
                continue
            if any(h in izci and h[0] == birim_[0] and ozel(h) for h in hedefler):
                izci.add(birim_)
                degisti = True
    izli = set(dogrudan)
    for birim_ in kenarlar:
        ust = cagiranlar.get(birim_, set()) - {birim_}
        if ozel(birim_) and ust and ust <= izci:
            izli.add(birim_)

    izsizler = [
        (yol, ad, satir, metin)
        for (yol, ad), liste in sorted(yazimlar.items())
        if liste and (yol, ad) not in izli and (yol, ad) not in ilkel_kumesi
        for satir, metin in liste[:1]
    ]
    return TaramaSonucu(
        izsizler=izsizler,
        kullanilan_orm_disi=kullanilan,
        birimler={
            (yol, ad): (birim.yazici, bool(yazimlar[(yol, ad)]))
            for yol, modul in moduller.items()
            for ad, birim in modul.birimler.items()
        },
    )


def _izsiz_yazimlar(kaynaklar: dict[str, str]) -> list[tuple[str, str, int]]:
    """Gerçek muafiyet listeleriyle izsiz yazımlar: (dosya, birim, satır)."""
    sonuc = _tara(
        kaynaklar,
        saf_yardimcilar=SAF_IZ_YARDIMCILARI,
        orm_disi=ORM_DISI_CAGRILAR,
        ilkeller=ILKELLER,
    )
    return [(yol, ad, satir) for yol, ad, satir, _ in sonuc.izsizler]


def _taranan_kaynaklar() -> dict[str, str]:
    """`apps/` altındaki bütün uygulamalar, `shared` ve masaüstü kabuğu (testler ve göçler hariç).

    Anahtar `backend/`'e göreli yoldur; masaüstü dosyaları `desktop/…` adını taşır (modülün
    noktalı adıyla aynı). Modeller de taranır: yeni bir model yazımı yakalanır, yalnız
    `ILKELLER`'de adı geçen birim muaftır.
    """
    kaynaklar: dict[str, str] = {}
    kokler = [(KOK / "apps", KOK), (KOK / "shared", KOK), (MASAUSTU, MASAUSTU.parent)]
    for dizin, taban in kokler:
        for yol in sorted(dizin.rglob("*.py")):
            if "tests" in yol.parts or "migrations" in yol.parts:
                continue
            kaynaklar[yol.relative_to(taban).as_posix()] = yol.read_text(encoding="utf-8")
    return kaynaklar


def test_okul_cekirdeginde_izsiz_orm_yazimi_yok() -> None:
    """Madde 2: ORM yazımı taşıyan her işlev izlidir ya da adıyla muaftır."""
    ihlaller = [
        f"{yol}:{satir} {ad}"
        for yol, ad, satir in _izsiz_yazimlar(_taranan_kaynaklar())
        if (yol, ad) not in MUAF_ISLEVLER
    ]
    assert ihlaller == []


def test_muafiyetler_bayat_degildir() -> None:
    """Muaf işlev hâlâ vardır ve gerçekten izsiz yazar: düzelen yol listeden düşer. İlkeller
    hâlâ yazar; muafiyet listelerinin hepsi gerekçelidir."""
    kaynaklar = _taranan_kaynaklar()
    izsiz = {(yol, ad) for yol, ad, _ in _izsiz_yazimlar(kaynaklar)}
    assert set(MUAF_ISLEVLER) <= izsiz
    sonuc = _tara(kaynaklar)
    assert all(sonuc.birimler.get(ilkel, (False, False))[1] for ilkel in ILKELLER), ILKELLER
    for liste in (MUAF_ISLEVLER, ILKELLER, SAF_IZ_YARDIMCILARI, ORM_DISI_CAGRILAR):
        assert all(str(gerekce).strip() for gerekce in liste.values())


def test_orm_disi_cagrilar_bayat_degildir() -> None:
    """Her ORM dışı çağrı kaydı bugün bir çağrıyla eşleşir (dar liste: yalnız gerçek eşleşmeler)."""
    sonuc = _tara(_taranan_kaynaklar(), orm_disi=ORM_DISI_CAGRILAR)
    assert sonuc.kullanilan_orm_disi == set(ORM_DISI_CAGRILAR)


def test_saf_iz_yardimcilari_gercekten_saftir() -> None:
    """Saf iz yardımcısı yazıcıyı DOĞRUDAN çağırır ve kendisi ORM yazımı taşımaz."""
    sonuc = _tara(_taranan_kaynaklar())
    for yardimci in SAF_IZ_YARDIMCILARI:
        assert sonuc.birimler.get(yardimci) == (True, False), yardimci


#: Gerçek ağaca eklenen izsiz yazımlar (inceleme bulguları): her biri yakalanmalıdır.
_SONDA = """
from apps.okul import denetim_izi, iz_durumu, iz_dogrulama, selectors
from apps.okul.models import AccessLog, Holiday, SchoolYear
from apps.okul.services import hesaplar


def izsiz_yumusak_silme(gun):
    gun.delete()


def izsiz_toplu_silme():
    Holiday.objects.filter(kind="OTHER").delete()


def izsiz_sube_silme(sube):
    sube.delete()


def izsiz_queryset_degiskeni():
    qs = SchoolYear.objects.filter(is_active=True)
    qs.update(is_active=False)


def izsiz_iliski_yoneticisi(yil):
    yil.terms.update_or_create(term_no=1)
    yil.terms.create(sequence=2, start_date=None, end_date=None)


def izsiz_secici(_):
    selectors.personnel_all().update(member_kind="DIGER")


def sistem_olayiyla_izlenmis_sanilan(gun):
    gun.save()
    iz_durumu.sistem_olayi("YEDEK", model="yedek.dosya", object_id="")


def dogrulama_yazisiyla_izlenmis_sanilan(gun, acilis, anahtar):
    gun.save()
    iz_dogrulama.yaz(acilis, anahtar=anahtar)


def _kaydet(gun):
    gun.save()


def sistem_olayi_yardimcinin_arkasinda(gun):
    _kaydet(gun)
    iz_durumu.sistem_olayi("YEDEK", model="yedek.dosya", object_id="")


def _kapat(yil):
    SchoolYear.objects.filter(pk=yil.pk).update(is_active=False)


def baska_servis_yardimcinin_arkasinda(by, hid, yil):
    hesaplar.close_account(by_hesap_id=by, hesap_id=hid)
    _kapat(yil)


def _dogrulama_yardimcisi(gun):
    gun.save()


def dogrulama_yazisi_yardimcinin_arkasinda(gun, acilis, anahtar):
    _dogrulama_yardimcisi(gun)
    iz_dogrulama.yaz(acilis, anahtar=anahtar)


class GorunumGibi:
    def delete(self, request):
        return None

    def post(self, gun):
        gun.save()
        self.delete(None)


def izli_silme(gun):
    onceki = denetim_izi.anlik(gun)
    gun.delete()
    denetim_izi.degisiklik(gun, onceki=onceki)


def izsiz_ham_silme():
    Holiday.objects.filter(kind="OTHER")._raw_delete("default")


def izsiz_gunluk_silme(sinir):
    AccessLog.objects.all()._saklama_disini_sil(sinir)


def izli_gunluk_silme(sinir, gun):
    adet = AccessLog.objects.all()._saklama_disini_sil(sinir)
    denetim_izi.kvkk_silme(AccessLog, adet=adet, en_yeni=gun, tetik="GUN_ISI")
"""


def test_gercek_agaca_eklenen_izsiz_yazimlar_yakalanir() -> None:
    """İnceleme bulgusu: eşleme ada göre yapılınca görünümlerin `delete`/`post` yöntemleri ve
    `iz_dogrulama.yaz` "saf iz yardımcısı" sayılıyor, gerçek ağaçta izsiz `.delete()` geçiyordu.
    Eşleme artık (modül, işlev) çiftiyledir; ORM yazımının adı iz çağrısı sayılmaz; queryset
    değişkeni, ilişki yöneticisi ve seçicinin queryset'i de yazımdır. Aynı kalıplar `_` önekli
    bir yardımcının arkasına alınınca da yakalanır (bağımsız denetim bulgusu): sistem olayı
    kapısını, doğrulama yazısını ya da başka modülün servisini çağıran birim izci değildir.
    Erişim günlüğünün silme ilkesini `KVKK_SILME` yazmadan çağıran birim de yakalanır."""
    kaynaklar = {**_taranan_kaynaklar(), "apps/okul/services/sonda.py": _SONDA}
    bulunan = {ad for yol, ad, _ in _izsiz_yazimlar(kaynaklar) if yol.endswith("sonda.py")}
    assert bulunan == {
        "izsiz_ham_silme",
        "izsiz_gunluk_silme",
        "izsiz_yumusak_silme",
        "izsiz_toplu_silme",
        "izsiz_sube_silme",
        "izsiz_queryset_degiskeni",
        "izsiz_iliski_yoneticisi",
        "izsiz_secici",
        "sistem_olayiyla_izlenmis_sanilan",
        "dogrulama_yazisiyla_izlenmis_sanilan",
        "_kaydet",
        "_kapat",
        "_dogrulama_yardimcisi",
        "GorunumGibi.post",
    }


@pytest.mark.django_db
def test_tablo_karsilastirmasi_iki_kayit_yazip_birini_izleyen_yolu_yakalar() -> None:
    """Madde 1'in karşılaştırmasının kendisi: kaynak taraması "izli" dese de (yazıcı aynı
    işlevde çağrılıyor) izsiz yazılan ikinci kayıt bulunur."""
    once = _tablolar()
    bas = _son_seq()
    with transaction.atomic():
        calendar_service.create_holiday(
            name="Uydurma izli gün",
            start_date=date(2026, 11, 20),
            end_date=date(2026, 11, 20),
            kind="OTHER",
        )
        izsiz = Holiday.objects.create(
            name="Uydurma izsiz gün",
            start_date=date(2026, 11, 21),
            end_date=date(2026, 11, 21),
            kind="OTHER",
        )
    izlenen = {(satir.model, satir.object_id) for satir in AuditTrail.objects.filter(seq__gt=bas)}
    assert _degisen_kayitlar(once, _tablolar()) - izlenen == {("okul.Holiday", str(izsiz.pk))}


@pytest.mark.django_db
def test_tablo_karsilastirmasi_erisim_gunlugunde_yalniz_eklemeyi_gecirir() -> None:
    """Zincir dışı erişim günlüğü karşılaştırmadan bütünüyle çıkmaz (inceleme bulgusu): izli
    bir yolda eklenen satır izsiz geçer, SİLİNEN satır yakalanır. `_base_manager` modelin
    silme reddini atlar ve DELETE tetikleyicisi yoktur; bu yolu ancak karşılaştırma görür."""
    eski = AccessLog.objects.create(
        at=timezone.now() - timedelta(days=30),
        account_id=TEST_HESAP_ID,
        role="yonetici",
        kind=AccessKind.KISI_DOKUMU,
        model="okul.Holiday",
        object_id="1",
    )
    once = _tablolar()
    assert ("okul.AccessLog" in once) and str(eski.pk) in once["okul.AccessLog"]
    bas = _son_seq()
    with transaction.atomic():
        gun = calendar_service.create_holiday(
            name="Uydurma izli gün",
            start_date=date(2026, 11, 20),
            end_date=date(2026, 11, 20),
            kind="OTHER",
        )
        yeni = erisim_gunlugu.yaz(AccessKind.KISI_DOKUMU, model=Holiday, object_id=gun.pk)
        AccessLog._base_manager.filter(pk=eski.pk).delete()
    izlenen = {(satir.model, satir.object_id) for satir in AuditTrail.objects.filter(seq__gt=bas)}

    sonra = _tablolar()
    assert ("okul.AccessLog", str(yeni.pk)) in _degisen_kayitlar(once, sonra)
    assert _izsiz_degisiklikler(once, sonra, izlenen) == {("okul.AccessLog", str(eski.pk))}


def test_tarayici_izsiz_yazimi_yakalar_yardimciyi_ve_baska_kaydi_ayirir() -> None:
    """Tarayıcının kendisi: gerçek ihlali yakalar; yorum, belge ve ORM dışı `save` sayılmaz."""
    kaynak = '''
"""`Student.objects.create(...)` belge metnidir."""
from apps.okul import denetim_izi
from apps.okul.services import app_password

def izsiz(fields):
    return Holiday.objects.create(**fields)

def izli(fields):
    kayit = Holiday.objects.create(**fields)
    denetim_izi.degisiklik(kayit, onceki=None)

def _izle(nesne):
    denetim_izi.kayit("GUNCELLE", nesne, onceki=None)

def yardimciyla(nesne):
    nesne.save(update_fields=["ad"])
    _izle(nesne)

def toplu():
    Holiday.objects.filter(kind="X").update(kind="Y")

def ham(cursor):
    cursor.execute("UPDATE x SET y = 1")

def salt_okur(baglanti):
    return baglanti.execute("SELECT seq, mac FROM x ORDER BY seq DESC LIMIT 1").fetchone()

def degiskenli_sorgu(baglanti, sorgu):
    baglanti.execute(sorgu)

def okur_gibi_yazar(baglanti):
    baglanti.executescript("SELECT 1; DELETE FROM x")

def orm_disi(kitap, tampon, onbellek):
    kitap.save(tampon)
    onbellek.delete("anahtar")

def ayni_adli_orm_disi(kume):
    kume.update(["a"])

def ic_yardimcili(nesne):
    def ic():
        nesne.delete()
    ic()
    denetim_izi.olay("KILIT", model="x", object_id="1")

def ic_izsiz(nesne):
    def ic():
        nesne.hard_delete()
    ic()

class Servis:
    def yaz(self, nesne):
        nesne.save()

    def baska_modulden(self, nesne):
        nesne.save()
        app_password._kurtarma_izi(None, {})

    def _yontem_yardimcisi(self, nesne):
        nesne.save()

    def yontemle_izler(self, nesne):
        self._yontem_yardimcisi(nesne)
        denetim_izi.degisiklik(nesne, onceki=None)

def _olustur():
    return Holiday.objects.get_or_create(pk=1)

def cagiran_izler():
    kayit, _ = _olustur()
    denetim_izi.degisiklik(kayit, onceki=None)

def _yetim():
    Holiday.objects.create(name="x")

def _kaydi_al():
    return Holiday.objects.get_or_create(pk=2)

def _kaydet_ve_izle(nesne):
    _izle(nesne)

def isaretle():
    kayit, _ = _kaydi_al()
    _kaydet_ve_izle(kayit)

def izsiz_cagiran():
    _yetim()

def servis_yazar(nesne):
    nesne.save()
    denetim_izi.degisiklik(nesne, onceki=None)

def baska_servisi_cagirir(nesne):
    nesne.save()
    servis_yazar(nesne)
'''
    baska = """
from apps.okul import denetim_izi

def _kurtarma_izi(eski, yeni):
    denetim_izi.olay("KURTARMA", model="guvenlik.kurtarma", object_id="1")
"""
    kaynaklar = {"ornek.py": kaynak, "apps/okul/services/app_password.py": baska}
    sonuc = _tara(
        kaynaklar,
        saf_yardimcilar={
            ("ornek.py", "_izle"),
            ("apps/okul/services/app_password.py", "_kurtarma_izi"),
        },
        orm_disi={("ornek.py", "ayni_adli_orm_disi", "kume.update")},
    )
    assert {ad for _, ad, _, _ in sonuc.izsizler} == {
        "izsiz",
        "toplu",
        "ham",
        # Yalnız sabit `SELECT` metniyle `execute` salt okumadır; değişkenli sorgu ve
        # `executescript` yazım sayılır (fail-closed).
        "degiskenli_sorgu",
        "okur_gibi_yazar",
        "ic_izsiz",
        "Servis.yaz",
        "_yetim",
        "baska_servisi_cagirir",
    }
    assert sonuc.kullanilan_orm_disi == {("ornek.py", "ayni_adli_orm_disi", "kume.update")}
    # Saf yardımcı listede değilse onu çağırmak yazımı izli kılmaz.
    yalin = {ad for _, ad, _, _ in _tara(kaynaklar).izsizler}
    assert {"yardimciyla", "Servis.baska_modulden"} <= yalin


# ============================================================ kaydın özeti: uydurma kişi verisi sıfır


def _saglamali_uydurma_numara(ilk_dokuz: str) -> str:
    """T.C. kimlik numarası sağlamasına UYAN uydurma numara (son iki hane hesaplanır).

    Numara kaynakta HAZIR yazılmaz, çalışma anında üretilir: depo sızıntı kapısı
    (packaging/depo_sizintisi.py) sağlamaya uyan her 11 haneli sayıyı kişisel veri
    sayar — kapının kendi testleri (test_depo_sizintisi._saglamali_numara) de aynı
    yolu izler. Sağlamaya uyması bilinçlidir: iz tablosunda aranan değer gerçek bir
    numaranın biçimini taşımalı.
    """
    hane = [int(k) for k in ilk_dokuz]
    tek = hane[0] + hane[2] + hane[4] + hane[6] + hane[8]
    cift = hane[1] + hane[3] + hane[5] + hane[7]
    onuncu = (tek * 7 - cift) % 10
    return f"{ilk_dokuz}{onuncu}{(sum(hane) + onuncu) % 10}"


#: Uydurma kişi verisi — hiçbiri gerçek kişiye ait değildir.
UYDURMA_AD = "Pelinsu"
UYDURMA_SOYAD = "Uydurmakaya"
UYDURMA_TELEFON = "05329876543"
UYDURMA_TELEFON_ARALIKLI = "0532 987 65 43"
UYDURMA_TCKN = _saglamali_uydurma_numara("100000001")
UYDURMA_ADRES = "Hayal Mahallesi Masal Sokak No 7"
UYDURMA_METIN = "gizli serbest metin örneği"
#: Serbest metin alanlarının içeriği (alan uzunluğu izin verdikçe hepsi bir arada).
UYDURMA_UZUN = (
    f"{UYDURMA_AD} {UYDURMA_SOYAD} {UYDURMA_TELEFON_ARALIKLI} {UYDURMA_TCKN} "
    f"{UYDURMA_ADRES} {UYDURMA_METIN}"
)
ARANACAKLAR = (
    UYDURMA_AD,
    UYDURMA_SOYAD,
    UYDURMA_AD.casefold(),
    UYDURMA_SOYAD.casefold(),
    "PELİNSU",
    "UYDURMAKAYA",
    UYDURMA_TELEFON,
    UYDURMA_TELEFON[1:],
    UYDURMA_TELEFON_ARALIKLI,
    UYDURMA_TCKN,
    "Hayal Mahallesi",
    "Masal Sokak",
    UYDURMA_METIN,
)


def _iz_metni() -> str:
    """`okul_audittrail`'in BÜTÜN sütunları, ham SQL ile (ORM dönüşümü yok)."""
    with connection.cursor() as cursor:
        cursor.execute("SELECT * FROM okul_audittrail ORDER BY seq")
        return json.dumps(
            [list(map(str, satir)) for satir in cursor.fetchall()], ensure_ascii=False
        )


def _ham_sutunlar(tablo: str, sutunlar: tuple[str, ...]) -> list[str]:
    """Şifreli sütunların veritabanındaki ham token'ları (izde de geçmemeli)."""
    with connection.cursor() as cursor:
        cursor.execute(f"SELECT {', '.join(sutunlar)} FROM {tablo}")  # noqa: S608 — sabit adlar
        return [str(deger) for satir in cursor.fetchall() for deger in satir if deger]


def _sifreli_tokenlar() -> list[str]:
    """`okul` ve `oab`'de şifreli ya da kör indeks sütunu taşıyan her tablonun ham değerleri."""
    tokenlar: list[str] = []
    for model in bekci_modelleri():
        kor_indeksler = kor_indeks_alanlari(model)
        alanlar = (
            *crypto.encrypted_fields_of(model),
            *(alan for alan in model._meta.fields if alan.name in kor_indeksler),
        )
        sutunlar = tuple(str(alan.column) for alan in alanlar)
        if sutunlar:
            tokenlar += _ham_sutunlar(model._meta.db_table, sutunlar)
    return tokenlar


def _veli_xlsx(satirlar: list[tuple[str, ...]]) -> bytes:
    kitap = Workbook()
    sayfa = kitap.active
    assert sayfa is not None
    sayfa.append(list(PARENT_TEMPLATE_HEADERS))
    for satir in satirlar:
        sayfa.append(list(satir))
    tampon = BytesIO()
    kitap.save(tampon)
    return tampon.getvalue()


def _xlsx(satirlar: list[tuple[str, ...]]) -> bytes:
    kitap = Workbook()
    sayfa = kitap.active
    assert sayfa is not None
    sayfa.append(list(PERSONNEL_TEMPLATE_HEADERS))
    for satir in satirlar:
        sayfa.append(list(satir))
    tampon = BytesIO()
    kitap.save(tampon)
    return tampon.getvalue()


@pytest.mark.django_db
def test_denetim_izinde_uydurma_kisisel_veri_yok(monkeypatch: pytest.MonkeyPatch) -> None:
    """Tasarım §4.6.2 kural 6, §14 F1b kapısı (modül başlığı, madde 3).

    `okul` ve `oab`'nin her izli modeli (bugün `Account`, `SchoolConfig`, `SchoolYear`, `SchoolTerm`,
    `Holiday`, `Personnel`, `ImportRun`, `Attachment`, birlik dönemi ve kural kopyası, genel kurul,
    uyum satırı ve gerekçesi, birlik kişisi; F2'nin gündem, tutanak, katılım düzeltmesi, denetim raporu,
    duyuru ve gelen-giden evrak kaydı) uydurma kişi verisiyle yazılır, güncellenir ve
    durumu değişir; iz satırlarının hiçbir sütununda bu değerler, parçaları, büyük-küçük harf
    biçimleri ve şifreli token'ları geçmez. Senaryosu yazılmamış izli model testi düşürür. Arşiv
    dökümü henüz yoktur. Veli listesi (T5)
    uydurma veli adıyla aktarılır, sınıfı yerine konur ve elle silinir: ne adı ne token'ı izde
    geçer. (Öğrenci sicili ve şube kataloğu F1b 5. adımda söküldü.)
    """
    # Hesap (ad-soyad şifreli kişi verisi). Program yöneticisi: organ rolündeki hesap üyeliğe bağlı
    # açılır ve dönemi açardı (plan F1c 7. adım); dönem aşağıda veli listesinden sonra açılır.
    hesap_ac(AccountRole.YONETICI, ad=f"{UYDURMA_AD} {UYDURMA_SOYAD}")
    # Okul kartı: okul adı, il, ilçe, müdür adı serbest metin / kişi adı; demirbaş no serbest
    # kod (değeriyle girer, kişi verisi taşımaz). Kodlu alanlar (kademe, mevcut, türler) değerli.
    setup_service.update_school_config(
        fields=okul_karti(
            school_name=UYDURMA_UZUN,
            province=UYDURMA_SOYAD,
            district=UYDURMA_AD,
            principal_name=f"{UYDURMA_AD} {UYDURMA_SOYAD}",
            levels=["ORTAOKUL"],
        )
    )
    # Ders yılı (ad elle yazılan metindir), dönemler, aktifleştirme.
    yil = school_year_service.create_school_year(
        name=f"{UYDURMA_SOYAD} {UYDURMA_TCKN}"[:32],
        start_date=date(2026, 9, 7),
        end_date=date(2027, 6, 25),
        activate=True,
    )
    term_service.configure_terms(yil, first_end=date(2027, 1, 22), second_start=date(2027, 2, 8))
    term_service.configure_terms(yil, first_end=date(2027, 1, 15), second_start=date(2027, 2, 1))
    # Kapalı gün: ad serbest metin; tohumlama ve yumuşak silme.
    gun = calendar_service.create_holiday(
        name=UYDURMA_UZUN[:128],
        start_date=date(2026, 11, 20),
        end_date=date(2026, 11, 20),
        kind="OTHER",
    )
    calendar_service.delete_holiday(gun)
    calendar_service.seed_holidays(2026)
    # Personel: ad, soyad; güncelleme, havuz, ayrılış.
    personel = persons.create_personnel(
        first_name=UYDURMA_AD, last_name=f"{UYDURMA_SOYAD} {UYDURMA_ADRES}"[:100]
    )
    persons.update_personnel(
        personel, first_name=f"{UYDURMA_AD} {UYDURMA_METIN}"[:100], last_name=UYDURMA_TELEFON
    )
    persons.add_to_leave_pool(personel, run=None)
    persons.leave_personnel(personel)
    ikinci_personel = persons.create_personnel(first_name=UYDURMA_AD, last_name=UYDURMA_UZUN[:100])
    persons.update_personnel(ikinci_personel, last_name=f"{UYDURMA_SOYAD} {UYDURMA_TELEFON}")
    persons.leave_personnel(ikinci_personel)
    # Elle silme ve birleştirmede kaynağın silinmesi: `KVKK_SILME` satırı kişisizdir.
    silinen = persons.create_personnel(
        first_name=f"{UYDURMA_AD} {UYDURMA_TCKN}"[:100], last_name=UYDURMA_SOYAD
    )
    persons.delete_personnel(silinen)
    kaynak = persons.create_personnel(first_name=UYDURMA_AD, last_name=UYDURMA_ADRES[:100])
    persons.merge_personnel(kaynak, ikinci_personel)
    # Aktarım koşusu (dosya adı serbest metin), önizleme; görev hücresi serbest metindir.
    dosya = _xlsx([(f"{UYDURMA_AD} {UYDURMA_METIN}", UYDURMA_SOYAD, UYDURMA_ADRES)])
    dosya_adi = f"{UYDURMA_AD} {UYDURMA_SOYAD} {UYDURMA_TELEFON_ARALIKLI}.xlsx"
    import_service.preview_personnel_file(file_bytes=dosya, file_name=dosya_adi)
    import_service.commit_personnel_file(file_bytes=dosya, file_name=dosya_adi)
    # Aynı kişi başka türle: aktarımın güncelleme yolu (görev türü), havuzdan çıkış.
    ikinci = _xlsx([(f"{UYDURMA_AD} {UYDURMA_METIN}", UYDURMA_SOYAD, "Memur")])
    import_service.commit_personnel_file(file_bytes=ikinci, file_name=f"{UYDURMA_METIN}.xlsx")
    import_service.commit_personnel_text(
        text="\n".join([PERSONEL_BASLIGI, f"{UYDURMA_AD}\t{UYDURMA_SOYAD}\tÖğretmen\t"])
    )
    with pytest.raises(ParserError):
        import_service.commit_personnel_file(file_bytes=b"bozuk", file_name=dosya_adi)
    # Veli listesi: ad şifreli, dosya adı serbest metin; önizleme, aktarım, sınıfın yerine
    # konması (`KVKK_SILME`) ve elle silme. Token'lar silinmeden önce toplanır.
    veli = _veli_xlsx([(f"{UYDURMA_AD} {UYDURMA_SOYAD}", "9-A"), (UYDURMA_UZUN[:150], "10-B")])
    import_service.preview_parents_file(file_bytes=veli, file_name=dosya_adi)
    import_service.commit_parents_file(file_bytes=veli, file_name=dosya_adi)
    veli_tokenlari = _ham_sutunlar("okul_parentroster", ("full_name", "name_index"))
    assert len(veli_tokenlari) == 4
    ikinci_veli = _veli_xlsx([(f"{UYDURMA_SOYAD} {UYDURMA_TELEFON}", "9-A")])
    import_service.commit_parents_file(file_bytes=ikinci_veli, file_name=f"{UYDURMA_METIN}.csv")
    veli_tokenlari += _ham_sutunlar("okul_parentroster", ("full_name", "name_index"))
    import_service.delete_parent_roster()
    assert not ParentRoster.objects.exists()
    # Ek: özgün dosya adı kişi adı taşıyabilir, sarmal güvenlik öğesidir (plan F1b-3).
    monkeypatch.setattr(dosya_deposu, "_SAHIP_ETIKETLERI", {"okul.SchoolYear"})
    dosya_deposu.yaz(
        b"%PDF-1.7 uydurma",
        original_name=f"{UYDURMA_AD} {UYDURMA_SOYAD} {UYDURMA_TCKN} {UYDURMA_METIN}.pdf",
        sensitivity=AttachmentSensitivity.OZEL_NITELIKLI,
        owner=yil,
        yazar=varsayilan_yazar(),
        kisi_listesi=False,
    )
    # Dönemsiz aktarılan veli listesi ilk dönem açılırken o döneme bağlanır (kişisiz olay satırı).
    import_service.commit_parents_file(
        file_bytes=_veli_xlsx([(f"{UYDURMA_AD} {UYDURMA_SOYAD}", "9-A")]), file_name=dosya_adi
    )
    veli_tokenlari += _ham_sutunlar("okul_parentroster", ("full_name", "name_index"))
    # Birlik dönemi, kural kopyası, genel kurul, uyum satırı ve gerekçe: ad ve gerekçe serbest metin.
    donem = donemler.create_term(
        name=UYDURMA_UZUN[:40], school_year=yil, start_date=date(2026, 10, 10)
    )
    assert ParentRoster.objects.filter(term=donem).count() == 1
    # Birlik kişisi (F1c 4. adım): ad ve soyad şifreli, kör indeks; elle, personelden ve veli
    # listesinden; güncelleme ve durum (`PASIF`). Satırlar değer taşımaz (KVKK silme kümesi).
    kisi = kisiler.create_person(
        kind="KURSIYER", first_name=UYDURMA_AD, last_name=f"{UYDURMA_SOYAD} {UYDURMA_TCKN}"
    )
    kisiler.update_person(
        kisi, first_name=f"{UYDURMA_AD} {UYDURMA_METIN}"[:100], last_name=UYDURMA_TELEFON
    )
    kisiler.update_person(kisi, status=PersonStatus.PASIF)
    kisiler.copy_from_personnel(
        persons.create_personnel(first_name=UYDURMA_AD, last_name=UYDURMA_ADRES[:100])
    )
    kisiler.copy_from_parent(f"{UYDURMA_AD} {UYDURMA_SOYAD}", ayni_kisi_degil=True)
    kurul = genel_kurul_servisi.genel_kurul_olustur(donem=donem, kind=AssemblyKind.OLAGAN)
    genel_kurul_servisi.yeter_sayiyi_dondur(kurul, tarih=date(2026, 10, 1))
    # Organ üyeliği (F1c 5. adım): dayanak notu serbest metin; durum geçişi; düşme gerekçesi ve görev
    # alma engelinin dayanağı KVKK boşaltma kümesindedir (değer listesine ve içerik MAC'ine girmez).
    ogretmen = kisiler.create_person(
        kind="OGRETMEN", first_name=UYDURMA_AD, last_name=f"{UYDURMA_SOYAD} {UYDURMA_TCKN}"
    )
    uyelik = uyelikler.assign_membership(
        term=donem,
        person=ogretmen,
        organ="DK",
        seat_type="ASIL",
        seat_group="OGRETMEN",
        elected_by="OGRETMENLER_KURULU",
        start_date=date(2026, 10, 12),
        evidence_note=f"{UYDURMA_AD} {UYDURMA_SOYAD} {UYDURMA_METIN}",
    )
    uyelikler.update_membership(uyelik, evidence_note=UYDURMA_UZUN, votes=9)
    uyelik.eligibility_bar_basis = "SUC_12_5_14_7"
    uyelik.status, uyelik.drop_kind = "DUSTU", "DIGER"
    uyelik.dropped_reason = f"{UYDURMA_AD} {UYDURMA_SOYAD} {UYDURMA_ADRES}"
    onceki = denetim_izi.anlik(uyelik)
    uyelik.save()
    denetim_izi.degisiklik(uyelik, onceki=onceki)
    # Karar defteri, toplantı, katılım ve karar taslağı: gündem, karar metni serbest metin.
    kurullar.karar_defteri_olustur(certification_no="Uydurma-1", page_count=100)
    toplanti = kurullar.toplanti_olustur(
        donem=donem,
        organ="DK",
        kind=MeetingKind.GOREV_BOLUMU,
        place=UYDURMA_ADRES[:128],
        agenda=f"{UYDURMA_AD} {UYDURMA_METIN}",
    )
    ikinci_ogretmen = uyelikler.assign_membership(
        term=donem,
        person=kisiler.create_person(
            kind="OGRETMEN", first_name=UYDURMA_SOYAD, last_name=UYDURMA_AD
        ),
        organ="DK",
        seat_type="ASIL",
        seat_group="OGRETMEN",
        elected_by="OGRETMENLER_KURULU",
        start_date=date(2026, 10, 12),
    )
    kurullar.katilim_yaz(toplanti, ikinci_ogretmen, present=False, excused=True)
    kurullar.karar_taslagi_olustur(
        toplanti, kind=DecisionKind.GOREV_BOLUMU, text=f"{UYDURMA_AD} {UYDURMA_SOYAD} başkan"
    )
    # Üretilen evrak (F1c 9. adım): içerik JSON'u kişi adı taşır, şifrelidir; yeniden üretim
    # öncekinin yerini alır (`DURUM`). İzde yalnız kod, sürüm, biçim ve özet görünür.
    uydurma_belge = evrak.Belge(
        kod="E01",
        antet=evrak.birlik_anteti(okul_adi=UYDURMA_UZUN, ilce=UYDURMA_AD),
        bloklar=(evrak.Paragraf(f"{UYDURMA_AD} {UYDURMA_SOYAD} {UYDURMA_ADRES}"),),
    )
    for bicimler in (("DOCX", "PDF"), ("PDF",)):
        evrak_servisi.kaydet(uydurma_belge, konu=toplanti, bicimler=bicimler, donem=donem)
    uyum.denetle(
        "genel_kurul.ilan_en_az_gun",
        3,
        donem=donem,
        konu=kurul,
        tarih=date(2026, 10, 1),
        gerekce=uyum.Gerekce(metin=f"{UYDURMA_AD} {UYDURMA_SOYAD} {UYDURMA_METIN}"),
    )
    # Genel kurulun F2 modelleri (F2 3. adım; servisleri 4.-7. adımlarda): model ve yazıcıyla yazılır.
    # Çağrı nedeni, iptal gerekçesi, gündemin notu ve sonuç metni, tutanağın evrak listesi, düzeltme
    # gerekçesi, evrak kaydının karşı tarafı ve konusu şifreli serbest metindir; toplantı yeri ve
    # gündem başlığı açık serbest metindir. Hiçbiri izde değer olarak görünmez.
    kurul.refresh_from_db()  # yeter sayı dondurulmuş: bellekteki eski hâl yazılamaz
    onceki = denetim_izi.anlik(kurul)
    kurul.call_reason = f"{UYDURMA_AD} {UYDURMA_SOYAD} {UYDURMA_METIN}"
    kurul.venue = UYDURMA_ADRES
    kurul.save()
    denetim_izi.degisiklik(kurul, onceki=onceki)
    madde = AgendaItem.objects.create(
        assembly=kurul,
        order=1,
        kind="DIGER",
        title=f"{UYDURMA_AD} {UYDURMA_SOYAD}",
        notes=f"{UYDURMA_AD} {UYDURMA_TELEFON}",
        result_text=UYDURMA_UZUN,
    )
    denetim_izi.degisiklik(madde, onceki=None)
    onceki = denetim_izi.anlik(madde)
    madde.removed_by_vote, madde.change_votes_for, madde.change_votes_against = True, 30, 2
    madde.save()
    denetim_izi.degisiklik(madde, onceki=onceki)
    tutanak = AssemblyMinutes.objects.create(
        assembly=kurul,
        yk_report_reader=kisi,
        unaudited_documents_note=f"{UYDURMA_AD} {UYDURMA_SOYAD} {UYDURMA_TCKN}",
        handed_to_new_yk_on=date(2026, 10, 25),
    )
    denetim_izi.degisiklik(tutanak, onceki=None)
    duzeltme = AttendanceCorrection.objects.create(
        assembly=kurul,
        meeting="BIRINCI",
        field="observer_count",
        old_value=3,
        new_value=4,
        justification=f"{UYDURMA_AD} {UYDURMA_SOYAD} {UYDURMA_ADRES}",
        corrected_at=timezone.now(),
    )
    denetim_izi.degisiklik(duzeltme, onceki=None)
    rapor = AuditReport.objects.create(term=donem, kind="ARA", report_date=date(2026, 10, 2))
    denetim_izi.degisiklik(rapor, onceki=None)
    onceki = denetim_izi.anlik(rapor)
    rapor.status = "DK_IMZALADI"
    rapor.save()
    denetim_izi.degisiklik(rapor, onceki=onceki)
    duyuru = Announcement.objects.create(
        term=donem,
        kind="GK_CAGRISI",
        subject_type=denetim_izi.model_etiketi(GeneralAssembly),
        subject_id=str(kurul.pk),
    )
    denetim_izi.degisiklik(duyuru, onceki=None)
    onceki = denetim_izi.anlik(duyuru)
    duyuru.status, duyuru.posted_board_on = "YAYIMLANDI", date(2026, 10, 3)
    duyuru.save()
    denetim_izi.degisiklik(duyuru, onceki=onceki)
    evrak_defteri = OfficialBook.objects.create(kind="GELEN_GIDEN_EVRAK_DEFTERI")
    denetim_izi.degisiklik(evrak_defteri, onceki=None)
    evrak_kaydi = DocumentRecord.objects.create(
        book=evrak_defteri,
        direction="GELEN",
        year=2026,
        record_no=1,
        date=date(2026, 10, 2),
        counterparty=f"{UYDURMA_AD} {UYDURMA_SOYAD} {UYDURMA_ADRES}",
        subject=f"{UYDURMA_METIN} {UYDURMA_TELEFON_ARALIKLI}",
        external_ref="E-2026-15",
        term=donem,
    )
    denetim_izi.degisiklik(evrak_kaydi, onceki=None)

    metin = _iz_metni()
    modeller = set(AuditTrail.objects.values_list("model", flat=True))
    assert {denetim_izi.model_etiketi(model) for model in izlenen_modeller()} <= modeller
    for parca in ARANACAKLAR:
        assert parca not in metin, parca
    tokenlar = [
        *_sifreli_tokenlar(),
        *_ham_sutunlar("okul_attachment", ("key_wrap", "sha256")),
        *veli_tokenlari,
    ]
    assert tokenlar
    for token in tokenlar:
        assert token not in metin
    # Şifreli alanların değiştiği yalnız ADIYLA görünür.
    assert "first_name" in metin and "school_name" in metin and "file_name" in metin
    assert "original_name" in metin
    # Yolların hepsi izlidir: izi olan her kaydın içerik MAC'i son satırını tutar.
    assert denetim_izi.zinciri_dogrula() == []
    for etiket, kimlik in set(
        AuditTrail.objects.exclude(record_mac="").values_list("model", "object_id")
    ):
        model = django_apps.get_model(etiket)
        if model._base_manager.filter(pk=kimlik).exists():
            assert denetim_izi.kaydi_dogrula(model, kimlik) is True, (etiket, kimlik)


@pytest.mark.django_db
def test_kisi_satirlari_deger_tasimaz() -> None:
    """KVKK silme kümesindeki modelin (`Personnel`) satırları değer taşımaz (görev türü dahil)."""
    personel = persons.create_personnel(first_name="Uydurnur", last_name="Örnekkaya")
    persons.update_personnel(personel, member_kind="DIGER")
    persons.add_to_leave_pool(personel, run=None)
    persons.leave_personnel(personel)
    satirlar = AuditTrail.objects.filter(model="okul.Personnel")
    assert satirlar.count() == 4
    assert all(satir.values == {} for satir in satirlar)


# ============================================================ toplu aktarım süresi

#: Ölçülen süre (Docker, tek çekirdek; kayıt başına ~5 sorgu): sınır gevşektir, gerilemeyi
#: yakalar. Ölçüm raporda: 2000 satırlık aktarım ve önizlemesi birkaç saniyedir.
AKTARIM_SATIRI = 2000
AKTARIM_SINIRI_SN = 60.0


@pytest.mark.django_db
def test_iki_bin_satirlik_aktarim_kayit_basina_iz_yazar_ve_makul_surer(
    capsys: pytest.CaptureFixture[str],
) -> None:
    """Toplu yazım kayıt başına satırdır; 2000 satırlık aktarım ve önizlemesi makul sürer.

    Öğrenci aktarımı F1b 5. adımda söküldü; ölçüm personel aktarımıyla yapılır (ad eşleşmesi
    Python'dadır, en ağır yol budur).
    """
    satirlar = [
        f"UYDURMA{i}\tÖRNEK{i}\t{'Öğretmen' if i % 4 else 'Memur'}\t" for i in range(AKTARIM_SATIRI)
    ]
    metin = "\n".join([PERSONEL_BASLIGI, *satirlar])

    basla = time.perf_counter()
    import_service.preview_personnel_text(text=metin)
    onizleme_sn = time.perf_counter() - basla
    assert AuditTrail.objects.filter(model="okul.Personnel").count() == 0  # geri sarıldı

    basla = time.perf_counter()
    rapor = import_service.commit_personnel_text(text=metin)
    uygulama_sn = time.perf_counter() - basla

    assert rapor.created_personnel == AKTARIM_SATIRI
    assert (
        AuditTrail.objects.filter(model="okul.Personnel", action="OLUSTUR").count()
        == AKTARIM_SATIRI
    )
    with capsys.disabled():
        print(
            f"\n[ölçüm] {AKTARIM_SATIRI} satır: önizleme {onizleme_sn:.1f} sn, "
            f"uygulama {uygulama_sn:.1f} sn"
        )
    assert onizleme_sn < AKTARIM_SINIRI_SN and uygulama_sn < AKTARIM_SINIRI_SN


# ============================================================ izli modeller


#: Denetim izi listelerini TAŞIMAYAN modeller ve gerekçeleri.
LISTESIZ_MODELLER = {
    "AuditTrail": "İzin kendisi (ekleme-yalnız; tek yazarı denetim_izi).",
    "AuditKey": "İz anahtarı: ilk hesapla aynı işlemde yazılır, iz satırı mühürünün anahtarıdır.",
    "AccessLog": (
        "Erişim günlüğü: zincir dışı, değer tutmaz (tasarım §4.6.4); silmesi `KVKK_SILME`."
    ),
    "DraftText": (
        "Yarım metin: gerekçe kutusu kısa aralıklarla kaydeder, kısa süreli şifreli taslaktır "
        "(tasarım §7 'Yarım kalan metin'); kayıt değildir, metin kaydedilince ya da vazgeçilince "
        "silinir. Denetim izi taslağa değil, kaydedilen gerekçeye yazılır."
    ),
    "ParentRoster": (
        "Veli listesi: satır başına iz yazılmaz, hiçbir alanı satıra ve içerik MAC'ine girmez "
        "(tasarım §4.6.2); aktarım kişisiz parti satırıdır (koşunun `ImportRun` izi), silmesi "
        "`KVKK_SILME` (plan 'F1b-5 uygulama kararları')."
    ),
}
#: Elle yazılı karşılaştırma listesi: `oab`'nin modelleri geldikçe buraya da adıyla girer.
IZLI_MODELLER = (
    Account,
    SchoolConfig,
    SchoolYear,
    SchoolTerm,
    Holiday,
    Personnel,
    ImportRun,
    Attachment,
    RulePackage,
    OabTerm,
    GeneralAssembly,
    ComplianceItem,
    ComplianceJustification,
    OabPerson,
    OrganMembership,
    OfficialBook,
    BoardMeeting,
    BoardMeetingAttendance,
    BoardDecision,
    GeneratedDocument,
    AgendaItem,
    AssemblyMinutes,
    AttendanceCorrection,
    AuditReport,
    Announcement,
    DocumentRecord,
)


def test_okul_ve_oab_modellerinin_hepsi_izli_ya_da_gerekceli_listesizdir() -> None:
    """Yeni bir okul ya da birlik modeli izin listeleri olmadan eklenemez (yazıcı onu yazmaz)."""
    izliler = set(izlenen_modeller())
    assert {m.__name__ for m in bekci_modelleri() if m not in izliler} == set(LISTESIZ_MODELLER)
    assert izliler == set(IZLI_MODELLER)


@pytest.mark.parametrize("model", izlenen_modeller(), ids=lambda m: m.__name__)
def test_durum_alanlari_modelin_alanlaridir(model: Any) -> None:
    alanlar = {a.name for a in model._meta.concrete_fields if not a.primary_key}
    durum = set(getattr(model, "IZ_DURUM_ALANLARI", ()))
    assert durum <= alanlar
    if "deleted_at" in alanlar:  # yumuşak silme daima durum geçişidir
        assert "deleted_at" in durum
    assert "updated_at" not in durum
