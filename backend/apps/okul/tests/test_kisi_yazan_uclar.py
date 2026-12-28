"""Kişi yazan uçların ilk hesap kapısı (tasarım §5.3; plan §2.4).

"Parola kurulmadan kişi yazan uç 409" maddesinin kanıtı (ilk program yöneticisi
hesabı kurulmadan, 409 `parola_gerekli`). Test `config.urls`'ün
BÜTÜN desenlerini dolaşır:

1. `RequiresAdminPassword` taşıyan uçlar kümesi, aşağıdaki AÇIK listeye
   (`KISI_YAZAN_UCLAR`) birebir eşit olmalıdır.
2. Liste dışındaki `/api/` uçları da ANLIK GÖRÜNTÜYLE (`DIGER_UCLAR`)
   sabitlenir: yeni bir uç eklenince test düşer ve ekleyen, ucun kişi yazıp
   yazmadığına bilinçli karar verir (kişi yazıyorsa izin sınıfını takar ve
   üstteki listeye, yazmıyorsa alttaki listeye ekler).
3. `parolasiz` ortamda (ilk açılış, parola kurulmamış) listedeki her uç, desteklediği
   her yazma yöntemiyle **409 `parola_gerekli`** döner; okuma yöntemleri açıktır.

Savunma derinliği: izin sınıfı unutulsa bile şifreli alan anahtarsız yazmaz
(`KeyMissingError` → yine 409; `shared/tests/test_exceptions.py`).

Öğrenci uçları F1b 5. adımda söküldü (tasarım §5.1 ALMA); kapı personel ve veli listesi
uçlarıyla sınanır (plan "F1b-5 uygulama kararları": kapı testleri öğrenci yerine veli listesi ve
personel üzerinden).
"""

from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest
from django.urls import URLPattern, URLResolver, get_resolver, reverse
from rest_framework.test import APIClient

from apps.oab.models import OabPerson, OrganMembership
from apps.okul.models import ParentRoster, Personnel
from apps.okul.permissions import RequiresAdminPassword

# Kişi (personel) yazan uçlar — izin sınıfını taşımalıdır.
# Ayrılış, birleştirme ve ayrılış havuzu kararı da kişi yazar.
KISI_YAZAN_UCLAR = frozenset(
    {
        "personnel-list",
        "personnel-detail",
        "personnel-leave",
        "personnel-merge",
        "import-personnel-preview",
        "import-personnel-commit",
        "leave-pool-resolve",
        # Veli listesi (T5): aktarım (önizleme ve uygulama) ve "Veli listesini sil".
        "parent-roster",
        "import-parents-preview",
        "import-parents-commit",
        # Birlik kişileri (F1c 4. adım): elle kayıt, güncelleme, personelden ve veli listesinden kopya.
        "oab-person-list",
        "oab-person-detail",
        "oab-person-from-personnel",
        "oab-person-from-parent",
        # Organ üyelikleri (F1c 5. adım): kişi kaydına bağlı üyelik ve şifreli dayanak notu.
        "oab-membership-list",
        "oab-membership-detail",
        # F1c 6. adım: görev bölümü (görev ve şifreli gündem/karar metni), yedek çağrısı, düşme
        # (şifreli gerekçe), iptal (şifreli gerekçe), görev alma engeli (özel nitelikli dayanak),
        # temsilci ve alım komisyonu üyeliği.
        "oab-yk-duty-assignment",
        "oab-dk-duty-assignment",
        "oab-membership-substitute-call-yk",
        # F3a-2: yönetim kurulu toplantısı (şifreli gündem), katılım satırları, sonuç (şifreli gerekçe)
        # ve iptal (şifreli gerekçe).
        "oab-yk-meeting-list",
        "oab-yk-meeting-attendance",
        "oab-yk-meeting-result",
        "oab-yk-meeting-cancel",
        # F3a-3: karar (şifreli metin, şerh ve açıklama), deftere işleme ve defterler (şifreli gerekçe),
        # sayfa fotoğrafı, karar bağının üyeliğe yazılması.
        "oab-yk-meeting-decisions",
        "oab-yk-meeting-defective-decision",
        "oab-decision-detail",
        "oab-decision-result",
        "oab-decision-cancel",
        "oab-decision-book-entry",
        "oab-decision-page-photo",
        "oab-decision-book-list",
        "oab-decision-book-detail",
        "oab-decision-book-status",
        "oab-membership-call-decision",
        "oab-membership-representative-decision",
        "oab-membership-substitute-call-dk",
        "oab-membership-drop",
        "oab-membership-cancel",
        "oab-membership-eligibility-basis",
        "oab-representative-list",
        "oab-purchase-committee-list",
        # F1c 10. adım: E01-E03'ün üretimi (şifreli içerik JSON'u kişi adı taşır).
        "oab-document-e01",
        "oab-document-e02",
        "oab-document-e03",
        # F3a-4a: yönetim kurulu evrakının üretimi (şifreli içerik kişi adı taşır).
        "oab-document-e15",
        "oab-document-e16",
        "oab-document-e23",
        "oab-document-e65",
        # F1c 11. adım: geçiş kurulumunun devralınan kurul ve temsilci kaydı (üyelik, şifreli kanıt
        # notu) ve programdan önceki seçilme sayılarının beyanı (kişi kaydının sayaç alanları).
        "oab-transition-inherited",
        "oab-transition-election-counts",
        # F2 11. adım: genel kurulun kişi yazan uçları — veli satırının katılım işareti, aday, seçim ve
        # seçimin iptali (üyelik), divan ve iptali (üyelik), tutanağın kişi bağları, dönem geçişinin onayı
        # (dönemsiz veli satırlarını döneme bağlar), genel kurul evrakının üretimi (şifreli içerik kişi
        # adı taşır; Denetleme Kurulunun E05'i ve veli adlı çıktının evrak kaydı dahil).
        "oab-assembly-attendance-marks",
        "oab-assembly-candidates",
        "oab-agenda-item-election",
        "oab-agenda-item-election-cancel",
        "oab-assembly-presiding-board",
        "oab-assembly-presiding-board-cancel",
        "oab-assembly-minutes",
        "oab-assembly-term-transition",
        "oab-assembly-document",
        "oab-assembly-document-e05-audit-board",
        "oab-assembly-document-named",
    }
)

# Anlık görüntü: kişi YAZMAYAN bütün `/api/` uçları. Yeni uç → bilinçli sınıflandırma.
DIGER_UCLAR = frozenset(
    {
        # Erişim günlüğünün okuma ekranı (plan F1b-2): yalnız okur (GET), iz bırakmaz.
        "access-log",
        # Kullanıcılar (plan F1b-2): hesap yazar, kişi sicili (personel) yazmaz. Açık
        # oturumda rol kapısı ve servisin yetki kapısı keser; kurulumda yazar ve veri anahtarı
        # yoktur (servis reddeder).
        "account-close",
        "account-detail",
        "account-handover-slip",
        "account-list",
        "account-options",
        "account-reset-password",
        "account-unsuspend",
        # Çık (tasarım §4.2): kişi yazmaz; her oturum durumunda parolasız.
        "app-quit",
        # Seçilen yedek dosyasının başlığını okur, hiçbir şey yazmaz.
        "backup-inspect",
        "backup-list",
        # Yedek Raporu: `BASIM` satırı yazar, kişi yazmaz.
        "backup-report",
        "backup-restore",
        # Dış yedek hatırlatması (tasarım §16 R6) veri dizinindeki dosyaya (tarih ve
        # süre) yazar — kişi sicili yazmaz.
        "backup-external-reminder",
        # Son oturum kartı (T15, §13 D4): kişisiz özet; POST yalnız süreç içi
        # "Kontrol ettim" onayıdır, hiçbir kayıt yazmaz.
        "dashboard-last-session",
        "encrypted-backup-download",
        "holiday-detail",
        "holiday-list",
        "holiday-seed",
        # Havuz listesi yalnız okur (GET); karar ucu yukarıdaki listededir.
        "leave-pool",
        "school-year-activate",
        "school-year-list",
        "school-year-terms",
        # Kilit ekranının hesap listesi: tanıtıcı + rol etiketi; kişi adı okumaz, yazmaz.
        "security-accounts",
        "security-change-password",
        "security-enable",
        # Boşta kilit süresi (Ayarlar → Güvenlik): okul ayarı, kişi yazmaz.
        "security-idle-lock",
        # Bütünlük kartları (tasarım §4.6.3; kendi, denetim ve iki depo kartları): denetim
        # izinden kişisiz özet; sahipsiz sarmalın onayla silinmesi `guvenlik.json`'a yazar —
        # kişi sicili yazmaz.
        "security-integrity",
        "security-integrity-audit",
        "security-integrity-orphan-wraps",
        # Parola yenilenme bildirimi: oturumdaki hesabın bayrağı (izli), kişi sicili yazmaz.
        "security-integrity-reset-notice",
        # Geri yükleme kartının "Gördüm"ü (plan F1b-2): yalnız `ISARET` iz satırı yazar.
        "security-integrity-restore-seen",
        "security-integrity-two-store",
        "security-lock",
        "security-recover",
        "security-recovery-key-confirm",
        "security-recovery-key-pdf",
        "security-recovery-key-renew",
        # Oturum özeti (tasarım §4.4.3): kişisiz.
        "security-session",
        "security-state-reset",
        "security-status",
        "security-unlock",
        "oab-okul-karti-bilgileri",
        # E01-E03'ün listesi ve basımı (F1c 10. adım): okur; basım `BASIM` iz satırı yazar, kişi
        # yazmaz.
        "oab-term-documents",
        "oab-document-download",
        # Kadro okuması (F1c 5. adım): yalnız okur (GET). Görev alma engelinin ucu 6. adımda yazma
        # (PUT) aldı, kişi yazan listesindedir.
        "oab-organ-roster",
        # Birlik dönemi (F1c-3): kişi verisi yazmaz, kapı `Eylem.BIRLIK_DONEMI_YAZMA`.
        "oab-term-detail",
        # Yönetim kurulunun aylık toplantı günü (dönem ayarı, kişisiz) ve bağlanabilecek kararların
        # listesi (kişisiz okuma; F1c 11. adım).
        "oab-term-meeting-day",
        "oab-term-linkable-decisions",
        # Kural sürümü güncellemesi (F2 2. adım): dönemin kural bağını yazar, kişi yazmaz; kapı
        # `Eylem.KURAL_SURUMU_SECIMI`.
        "oab-term-rule-revision",
        "oab-term-list",
        # Geçiş kurulumu (F1c 11. adım): durum okuması (kişisiz), dönem ve karar defteri kaydının
        # iptali (şifreli gerekçe, kişi yazmaz), karar defteri ve "Geçiş kurulumu tamamlandı" işareti.
        # Kapı `Eylem.BIRLIK_DONEMI_YAZMA`; şifreli gerekçe anahtarsız yazılmaz.
        "oab-term-cancel",
        "oab-transition",
        # Gerekçe kutusunun yarım metni (hesabın kendi şifreli kaydı; kişi sicili yazmaz).
        "oab-draft-text",
        # Genel Bakış'ın pano kalemleri (F1c 12. adım): kişisiz, yalnız okur, hiçbir şey yazmaz.
        "oab-dashboard",
        "oab-transition-decision-book",
        "oab-transition-decision-book-cancel",
        "oab-transition-complete",
        # F2 11. adım: genel kurulun kişi yazmayan uçları (kayıt, çağrı, ilan, toplantı sayıları, gündem,
        # karar, ibra, iptal, dosya ekleri, tutanağın tamamlanması; şifreli serbest metin anahtarsız
        # yazılmaz, servis ilk hesap kapısını yeniden sorar), evrak kataloğu ve listesi, yıllık iş
        # takvimi ve basımı (kişisiz), gelen-giden evrak (karşı taraf ve konu şifreli serbest metin;
        # kişi kaydı değildir) ve kullanıcı eklerinin indirilmesi.
        "oab-assembly-list",
        "oab-assembly-detail",
        "oab-assembly-agenda-order",
        "oab-assembly-call",
        "oab-assembly-principal-call",
        "oab-assembly-audit-board-call",
        "oab-assembly-call-decision",
        "oab-assembly-call-document",
        "oab-assembly-cancel",
        "oab-assembly-announcement",
        "oab-assembly-second-announcement",
        "oab-announcement-evidence",
        "oab-announcement-attachments",
        "oab-assembly-first-meeting",
        "oab-assembly-second-meeting",
        "oab-assembly-attendance-corrections",
        "oab-assembly-agenda",
        "oab-agenda-item-removal",
        "oab-agenda-item-result",
        "oab-agenda-item-election-form",
        "oab-agenda-item-discharge",
        "oab-agenda-item-attachments",
        "oab-agenda-item-audit-board-attachment",
        "oab-assembly-minutes-complete",
        "oab-assembly-document-catalog",
        "oab-assembly-documents",
        "oab-term-annual-calendar",
        "oab-document-e14",
        "oab-compliance-item-done",
        "oab-document-e04",
        "oab-document-book-detail",
        "oab-document-book-list",
        "oab-document-book-status",
        "oab-document-record-list",
        "oab-document-record-attachments",
        "oab-document-outgoing-record",
        "oab-attachment-download",
        "setup-complete",
        "setup-roadmap",
        "setup-school-config",
        "setup-status",
        "template-personnel",
        # Veli listesi şablonu: boş şablon dosyası, kişi okumaz ve yazmaz.
        "template-parents",
        "update-installer",
        "update-latest",
    }
)

YAZMA_YONTEMLERI = ("post", "put", "patch", "delete")

PAROLA_GEREKLI_GOVDESI = {
    "code": "parola_gerekli",
    "message": (
        "Kişi kaydı için önce program yöneticisi hesabını kurun (Kurulum Sihirbazı'nın ilk adımı)."
    ),
    "fields": {},
}


def _desenler(
    resolver: URLResolver | None = None, onek: str = ""
) -> Iterator[tuple[str, URLPattern]]:
    """(tam yol şablonu, desen) çiftleri — iç içe `include`'lar dahil."""
    kok = resolver if resolver is not None else get_resolver()
    for desen in kok.url_patterns:
        yol = onek + str(desen.pattern)
        if isinstance(desen, URLResolver):
            yield from _desenler(desen, yol)
        else:
            yield yol, desen


def _api_uclari() -> dict[str, URLPattern]:
    """Adlı bütün `/api/` desenleri (SPA catch-all `api/` dışında kalır)."""
    uclar: dict[str, URLPattern] = {}
    for yol, desen in _desenler():
        if yol.startswith("api/"):
            assert desen.name, f"Adsız API deseni: {yol}"
            assert desen.name not in uclar, f"Aynı ad iki kez: {desen.name}"
            uclar[desen.name] = desen
    return uclar


def _gorunum_sinifi(desen: URLPattern) -> Any:
    return getattr(desen.callback, "view_class", None) or getattr(desen.callback, "cls", None)


def _izin_siniflari(desen: URLPattern) -> list[Any]:
    return list(getattr(_gorunum_sinifi(desen), "permission_classes", []) or [])


def _url(desen: URLPattern) -> str:
    """Converter'lı yolları örnek değerle doldurur (`<int:pk>` → 1)."""
    ornek = {ad: 1 for ad in desen.pattern.converters}
    return reverse(str(desen.name), kwargs=ornek)


def test_kisi_yazan_uclar_izin_sinifini_tasir_ve_liste_tam() -> None:
    uclar = _api_uclari()
    korunan = {ad for ad, desen in uclar.items() if RequiresAdminPassword in _izin_siniflari(desen)}
    assert korunan == KISI_YAZAN_UCLAR


def test_liste_disi_uclar_anlik_goruntuyle_sabit() -> None:
    """Yeni bir API ucu eklendiyse: kişi yazıyor mu? Karar verip doğru listeye ekleyin."""
    uclar = set(_api_uclari())
    assert uclar - KISI_YAZAN_UCLAR == DIGER_UCLAR
    assert KISI_YAZAN_UCLAR <= uclar


@pytest.mark.django_db
def test_parolasizken_kisi_yazan_her_uc_yazma_yontemiyle_409_doner(parolasiz: Path) -> None:
    client = APIClient()
    denenen = 0
    for ad, desen in sorted(_api_uclari().items()):
        if ad not in KISI_YAZAN_UCLAR:
            continue
        gorunum = _gorunum_sinifi(desen)
        for yontem in YAZMA_YONTEMLERI:
            if not hasattr(gorunum, yontem):
                continue
            yanit = client.generic(
                yontem.upper(), _url(desen), data="{}", content_type="application/json"
            )
            assert yanit.status_code == 409, (ad, yontem, yanit.status_code)
            assert yanit.json() == PAROLA_GEREKLI_GOVDESI, (ad, yontem)
            denenen += 1
    # 1 liste (POST) + 1 ayrıntı (PUT/PATCH/DELETE) + 2 içe aktarma (POST)
    # + 1 ayrılış (POST) + 1 birleştirme (POST) + 1 havuz kararı (POST)
    # + veli listesi: silme (DELETE) ve 2 aktarım (POST)
    # + birlik kişileri: liste (POST), ayrıntı (PATCH), 2 kopya (POST)
    # + organ üyelikleri: liste (POST), ayrıntı (PATCH)
    # + F1c 6. adım: iki görev bölümü, iki yedek çağrısı, düşme, iptal (POST), engel (PUT),
    # temsilci ve alım komisyonu (POST).
    # + F1c 10. adım: E01, E02, E03 üretimi (POST).
    # + F1c 11. adım: geçişte devralınan kayıt ve seçilme sayısı beyanı (POST).
    # + F2 11. adım: katılım işareti, aday, seçim ve iptali, divan ve iptali, tutanak bilgisi (PATCH),
    # dönem geçişinin onayı, evrak üretimi, Denetleme Kurulunun E05'i ve veli adlı çıktı (POST).
    # + F3a-2: toplantı planlama, sonuç, iptal (POST) ve toplu katılım (PUT).
    # + F3a-3: karar taslağı, sakat karar, sonuç, iptal, deftere işleme, fotoğraf (POST), düzeltme
    # ve defterdeki yer (PATCH); karar defteri kaydı, durumu (POST), bilgisi (PATCH); iki karar bağı (POST).
    # + F3a-4a: E15, E16, E23, E65 üretimi (POST).
    # Aile iskeletinin kütüphane uçları (üyelik, kart basımı, dolaşım masası,
    # teslim, saklama tetiği) F1a-2'de, öğrenci uçları F1b 5. adımda söküldü.
    assert (
        denenen
        == 1
        + 1 * 3
        + 2
        + 1
        + 1
        + 1
        + 1
        + 2
        + 1
        + 1
        + 2
        + 1
        + 1
        + 2
        + 2
        + 1
        + 1
        + 1
        + 2
        + 3
        + 2
        + 11
        + 4
        + 13
        + 4
    )
    assert not Personnel.all_objects.exists()
    assert not ParentRoster.objects.exists()
    assert not OabPerson.objects.exists()
    assert not OrganMembership.objects.exists()


@pytest.mark.django_db
def test_parolasizken_okuma_acik(parolasiz: Path) -> None:
    client = APIClient()
    assert client.get("/api/v1/personnel/").status_code == 200
    assert client.get("/api/v1/leave-pool/").status_code == 200
    assert client.get("/api/v1/parent-roster/").status_code == 200


@pytest.mark.django_db
def test_parola_kuruluyken_kisi_yazilir() -> None:
    """Varsayılan ortam (parola kurulu + kilit açık): izin sınıfı geçirir."""
    yanit = APIClient().post(
        "/api/v1/personnel/",
        {"first_name": "DENEME", "last_name": "ÖĞRETMEN", "member_kind": "DIGER"},
        format="json",
    )
    assert yanit.status_code == 201, yanit.json()
