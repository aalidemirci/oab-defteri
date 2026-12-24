"""Uyum hattı (tasarım §5 O3, §6.1): uygun, eksik, sapma.

Kayıt yazan servis kuralı `uyum.denetle("<kimlik>", gözlenen, ...)` ile sorar; adı bilinçli olarak aynıdır,
D6'nın statik taraması kimliği böyle görür (paket erişimi `paket_denetle` diye içe alınır).

* **Uygun:** açık `EKSIK` ya da `SAPMA` satırı varsa kapanır (`resolved_at`).
* **Eksik:** kayıt gerekçesiz yazılır, `EKSIK` satırı açılır (gerekçe istemez, R5).
* **Uyarı:** gerekçesiz geçmez. Açık `EKSIK` varsa satır `SAPMA`'ya döner, yoksa yeni `SAPMA` açılır.
  Açık `SAPMA`'nın iletisi aynıysa yeniden sorulmaz; ileti değiştiyse yeni gerekçe istenir.
* **Sert:** kaydedilmez. İstisna `hesaplanan_deger`: programın hesapladığı değerden farklı gerçek değer
  (`fiili_kayit=True`) kaydedilir, fark aynı kural kimliğiyle uyarı + gerekçe olur (D1, KE-23).
* **Denetlenmedi:** olay tarihindeki metin korpusta yok; satır açılmaz, bilgi notu döner (MA-12).

Toplu gerekçe: aynı kural ve kök neden için tek `ComplianceJustification` birden çok satıra bağlanır;
`toplu_gerekce: false` olan kuralda kök neden yok sayılır, her kayıt kendi gerekçesini ister.

Akış satırı (`akis_sapmasi`): tasarımın bir akışa bağladığı, Yönetmelik maddesine ve kural paketine
dayanmayan uyarı + gerekçe (yönetim kurulu kararı bağlanmamış yedek çağrısı, tasarım §7.2; plan F1c
kararları). Hiçbir maddenin satırına yazılmaz (atıf basılmaz): kimliği `akis.` önekli, paketi ve
revizyonu boş `SAPMA` satırıdır; gerekçe öteki sapmalar gibi şifreli `ComplianceJustification`'dadır.
Akış eksiği (`akis_eksigi`; F2 7. adım): aynı biçimde atıfsız, ama henüz girilmemiş bir bağın
hatırlatmasıdır (üyelerin yazılı başvurusunun gelen evrak kaydı, plan F2 §7 U12): `EKSIK` satırıdır,
gerekçe istemez; bağ girilince kapanır (`acik_satiri_kapat`), kapatıcı geçişte hâlâ açıksa öteki
eksikler gibi gerekçeyle sapmaya döner (O3; gerekçesi toplu açıktır).

Rol görünümü (`uyum_satiri_gorunumu`): görev alma engeli satırının kural kimliği (`uyelik.suc_engeli`,
`yonetim_kurulu.tek_birlik`) satırda ve denetim izinde kalır; onu yalnız program yöneticisi ve yönetim
kurulu rolleri görür, Denetleme Kurulu ve müdür "görev alma engeli" genel adını görür (kullanıcı kararı
10.11.2026: engelin dayanağını yalnız bu roller okur; tasarım §4.4.2 ¹¹). Organlar ekranının kadro
okuması (`views.OrganRosterView`, F1c 11. adım) üyeliklerin uyum satırlarını bu görünümle döndürür; pano
(12. adım) da bu görünümü kullanır.
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field
from datetime import date
from typing import Any, Final

from django.db import models, transaction
from django.utils import timezone

from apps.oab.hatalar import GerekceGerekli, KuralSert
from apps.oab.kurallar import (
    VERI_YOK,
    BilinmeyenKural,
    YururlukteDegerYok,
    atifli_metin,
    kural_kaydi,
    yazma_kapisi,
)
from apps.oab.kurallar.erisim import DenetimSonucu, DonemBagi
from apps.oab.kurallar.erisim import denetle as paket_denetle
from apps.oab.models import (
    ComplianceItem,
    ComplianceJustification,
    ComplianceKind,
    ComplianceObligation,
    GeneralAssembly,
    OabTerm,
    RulePackage,
)
from apps.oab.services import donem_kilidi, iz, kural_bagi
from apps.okul import denetim_izi, rol_izinleri
from apps.okul.models import AccountRole
from apps.okul.oturum import yazar
from shared.exceptions import RolYetkisiz

_ACIK_TURLER = (ComplianceKind.SAPMA, ComplianceKind.EKSIK)
#: Akış satırı kimliklerinin öneki (kural paketinin kimlikleri bu önekle başlamaz).
AKIS_ONEKI = "akis."


@dataclass(frozen=True)
class Gerekce:
    """Kullanıcının gerekçesi; `kok_neden` boşsa bu kayda özeldir."""

    metin: str = ""
    kok_neden: str = ""
    sablon: str = ""


@dataclass(frozen=True)
class UyumSonucu:
    """Paket denetiminin sonucu ve açılan ya da açık kalan uyum satırı."""

    sonuc: DenetimSonucu
    satir: ComplianceItem | None = field(default=None)


def _toplu_acik(
    kural_id: str, *, donem: DonemBagi, tarih: date | None, olaylar: Mapping[str, date] | None
) -> bool:
    try:
        return bool(
            kural_kaydi(kural_id, tarih=tarih, donem=donem, olaylar=olaylar)["toplu_gerekce"]
        )
    except YururlukteDegerYok:
        return True


def _kapanis_toplu_acik(satir: ComplianceItem, *, donem: OabTerm, tarih: date) -> bool:
    if satir.rule_id.startswith(AKIS_ONEKI):
        return (
            True  # akış satırı kural paketinde değildir; gerekçesi toplu açıktır (`akis_sapmasi`)
        )
    try:
        return _toplu_acik(satir.rule_id, donem=donem, tarih=tarih, olaylar=None)
    except BilinmeyenKural:
        if satir.rev is None:  # eksik satırı revizyonla yazılır; tür daraltması
            raise
        # Kural dönemin bağlı revizyonunda yok (geri alınmış geçiş): bayrak satırın revizyonundan okunur.
        kopya = RulePackage.objects.get(package=satir.rule_package, rev=satir.rev)
        return _toplu_acik(
            satir.rule_id, donem=kural_bagi.KopyaBagi(rule_package=kopya), tarih=tarih, olaylar=None
        )


def _gerekce_bagla(
    kural_id: str, gerekce: Gerekce | None, *, toplu_acik: bool, uyari: str
) -> ComplianceJustification:
    """Gerekçe satırı: toplu gerekçede var olan satıra bağlanır, yoksa yenisi yazılır."""
    metin = "" if gerekce is None else gerekce.metin.strip()
    kok = "" if gerekce is None or not toplu_acik else gerekce.kok_neden.strip()
    if kok:
        mevcut = ComplianceJustification.objects.filter(rule_id=kural_id, root_cause=kok).first()
        if mevcut is not None:
            return mevcut
    if not metin:
        raise GerekceGerekli(detail=f"Bu kayıt için gerekçe yazılmalıdır. {uyari}".strip())
    hesap = iz.hesap_zorunlu()
    satir = ComplianceJustification.objects.create(
        rule_id=kural_id,
        root_cause=kok,
        text=metin,
        template="" if gerekce is None else gerekce.sablon,
        justified_by_id=hesap,
        justified_at=timezone.now(),
        created_by_id=hesap,
        updated_by_id=hesap,
    )
    denetim_izi.degisiklik(satir, onceki=None)
    return satir


def _acik_satir(donem: OabTerm, konu: models.Model, kural_id: str) -> ComplianceItem | None:
    return ComplianceItem.objects.filter(
        term=donem,
        subject_type=denetim_izi.model_etiketi(type(konu)),
        subject_id=denetim_izi.kimlik_metni(type(konu), konu.pk),
        rule_id=kural_id,
        resolved_at__isnull=True,
        kind__in=_ACIK_TURLER,
    ).first()


def _satir_yaz(
    donem: OabTerm,
    konu: models.Model,
    kural_id: str,
    sonuc: DenetimSonucu,
    *,
    tur: ComplianceKind,
    gerekce: ComplianceJustification | None = None,
    label: str = "",
) -> ComplianceItem:
    hesap = iz.yazar_hesabi()
    satir = ComplianceItem.objects.create(
        term=donem,
        kind=tur,
        subject_type=denetim_izi.model_etiketi(type(konu)),
        subject_id=denetim_izi.kimlik_metni(type(konu), konu.pk),
        rule_id=kural_id,
        rule_package=sonuc["paket"],
        rev=sonuc["rev"],
        message=sonuc["mesaj"],
        justification_group=gerekce,
        created_by_id=hesap,
        updated_by_id=hesap,
    )
    denetim_izi.degisiklik(satir, onceki=None, label=label, compliance_item=satir.pk)
    return satir


def acik_satirlar(kural_id: str, *, konu: models.Model) -> list[ComplianceItem]:
    """Kaydın bu kuraldaki açık satırları, hangi dönemde olursa olsun (konunun dönemi kapanmışsa satır açık
    döneme yazılmıştır; `kararlar`)."""
    return list(
        ComplianceItem.objects.select_related("term__rule_package").filter(
            subject_type=denetim_izi.model_etiketi(type(konu)),
            subject_id=denetim_izi.kimlik_metni(type(konu), konu.pk),
            rule_id=kural_id,
            resolved_at__isnull=True,
            kind__in=_ACIK_TURLER,
        )
    )


def _kapat(satir: ComplianceItem, *, label: str = "") -> None:
    onceki = denetim_izi.anlik(satir)
    satir.resolved_at = timezone.now()
    satir.updated_by_id = iz.yazar_hesabi()
    satir.save(update_fields=["resolved_at", "updated_at", "updated_by"])
    denetim_izi.degisiklik(satir, onceki=onceki, label=label, compliance_item=satir.pk)


def _sapmaya_cevir(satir: ComplianceItem, gerekce: ComplianceJustification, *, sonuc: Any) -> None:
    onceki = denetim_izi.anlik(satir)
    satir.kind = ComplianceKind.SAPMA
    satir.justification_group = gerekce
    if sonuc is not None:
        satir.message = sonuc["mesaj"]
        satir.rule_package = sonuc["paket"]
        satir.rev = sonuc["rev"]
    satir.updated_by_id = iz.yazar_hesabi()
    satir.save(
        update_fields=[
            "kind",
            "justification_group",
            "message",
            "rule_package",
            "rev",
            "updated_at",
            "updated_by",
        ]
    )
    denetim_izi.degisiklik(satir, onceki=onceki, compliance_item=satir.pk)


def _sert_gerekcesi(
    kural_id: str, *, donem: OabTerm, tarih: date | None, olaylar: Mapping[str, date] | None
) -> str | None:
    try:
        return kural_kaydi(kural_id, tarih=tarih, donem=donem, olaylar=olaylar).get(
            "sert_gerekcesi"
        )
    except YururlukteDegerYok:
        return None


@transaction.atomic
def denetle(
    kural_id: str,
    gozlenen: Any = VERI_YOK,
    *,
    donem: OabTerm,
    konu: models.Model,
    tarih: date | None = None,
    okul: Mapping[str, Any] | None = None,
    olaylar: Mapping[str, date] | None = None,
    gerekce: Gerekce | None = None,
    fiili_kayit: bool = False,
    hazirlik_yazimi: bool = False,
    ek_ileti: str = "",
    ek_fikra: str | None = None,
) -> UyumSonucu:
    """Kaydın kurala uyumunu denetler, sonuca göre uyum satırını yazar (modül başlığı).

    `ek_ileti`: uyarı ya da sert sonucun iletisine eklenen kullanıcı kararı atfı (tasarım §6.1
    "kullanıcı kararı atıfla görünür"; ör. olağanüstü genel kurulda ikinci toplantı kurallarının A-1
    atfı, plan F2 §7 U10). Paket değişmez; ek, satırın iletisine ve gerekçe isteğine girer.
    `ek_fikra`: sonucun atfı kuralın aynı maddedeki bu ek fıkrasıdır (`erisim.ek_fikra_atfi`; ör.
    olağanüstü genel kurulun ilanında md. 9/6, kullanıcı kararı AS-6).
    """
    yazma_kapisi()
    donem = OabTerm.objects.select_related("rule_package").get(pk=donem.pk)
    donem_kilidi.yazma_denetimi(donem, hazirlik_yazimi=hazirlik_yazimi)
    sonuc = paket_denetle(
        kural_id, gozlenen, tarih=tarih, donem=donem, okul=okul, olaylar=olaylar, ek_fikra=ek_fikra
    )
    if ek_ileti and sonuc["durum"] in ("uyari", "sert"):
        sonuc = DenetimSonucu(**{**sonuc, "mesaj": f"{sonuc['mesaj'].rstrip()} {ek_ileti}"})
    durum = sonuc["durum"]
    acik = _acik_satir(donem, konu, kural_id)
    if durum == "denetlenmedi":
        return UyumSonucu(sonuc)
    if durum == "uygun":
        if acik is not None:
            _kapat(acik)
        return UyumSonucu(sonuc)
    if durum == "eksik":
        if acik is not None:
            return UyumSonucu(sonuc, acik)
        return UyumSonucu(sonuc, _satir_yaz(donem, konu, kural_id, sonuc, tur=ComplianceKind.EKSIK))
    if durum == "sert":
        if not (
            fiili_kayit
            and _sert_gerekcesi(kural_id, donem=donem, tarih=tarih, olaylar=olaylar)
            == "hesaplanan_deger"
        ):
            raise KuralSert(detail=atifli_metin(sonuc))
        sonuc = DenetimSonucu(**{**sonuc, "durum": "uyari"})
    if acik is not None and acik.kind == ComplianceKind.SAPMA and acik.message == sonuc["mesaj"]:
        return UyumSonucu(sonuc, acik)  # aynı sapmanın gerekçesi alınmış, yeniden sorulmaz
    toplu = _toplu_acik(kural_id, donem=donem, tarih=tarih, olaylar=olaylar)
    bagli = _gerekce_bagla(kural_id, gerekce, toplu_acik=toplu, uyari=atifli_metin(sonuc))
    if acik is not None:
        _sapmaya_cevir(acik, bagli, sonuc=sonuc)
        return UyumSonucu(sonuc, acik)
    return UyumSonucu(
        sonuc, _satir_yaz(donem, konu, kural_id, sonuc, tur=ComplianceKind.SAPMA, gerekce=bagli)
    )


# ---------------------------------------------------------------------------
# Uyum satırının role göre görünümü (görev alma engeli; tasarım §4.4.2 ¹¹)
# ---------------------------------------------------------------------------
#: Dayanağı ele veren görev alma engeli kuralları: kimlik ve atıf suç engelini (md. 12/5, 14/7) başka
#: birlik yönetiminden (md. 12/4) ayırır, bu yüzden dayanağın kendisi gibi okunur.
ENGEL_KURALLARI: Final = frozenset({"uyelik.suc_engeli", "yonetim_kurulu.tek_birlik"})
#: Dayanağı okumayan rolün gördüğü genel ad ve metin (kimlik kural paketinin kimliği değildir).
ENGEL_GENEL_KIMLIGI: Final = "gorev_alma_engeli"
ENGEL_GENEL_ADI: Final = "Görev alma engeli"
ENGEL_GENEL_METNI: Final = "Bu kişi için görev almaya engel durum işaretlendi."


def engel_dayanagini_okur_mu(rol: str | None) -> bool:
    """Görev alma engelinin dayanağını (ve onu ele veren kural kimliğini) okuyan rol mü? Yalnız program
    yöneticisi ve yönetim kurulu rolleri (kullanıcı kararı 10.11.2026; tasarım §4.4.2 ¹¹). Rol yoksa ya
    da bilinmiyorsa okumaz (fail-closed)."""
    return rol is not None and (rol == rol_izinleri.YONETICI or rol in rol_izinleri.YK_ROLLERI)


def uyum_satiri_gorunumu(
    satir: ComplianceItem | Mapping[str, Any], rol: str | None
) -> dict[str, Any]:
    """Uyum satırının (`ComplianceItem`) ya da üyeliğin uyarı özeti satırının (`rule_warnings`) role göre
    gösterilecek hâli (yazmaz; pano ve kadro ekranları kullanır, plan F1c 6. adım notları).

    Görev alma engeli satırının kural kimliği ve atfı dayanağı ele verir (`ENGEL_KURALLARI`): program
    yöneticisi ve yönetim kurulu rolleri satırı olduğu gibi görür; Denetleme Kurulu, müdür ve rolü
    bilinmeyen oturum yalnız genel adı görür (kimlik `ENGEL_GENEL_KIMLIGI`, atıfsız genel metin). Satırın
    kendisi (uyum satırında ve denetim izinde kural kimliği) değişmez. Gerekçe metni hiçbir rolde
    görünüme girmez (şifreli; okuması ayrı yoldadır).
    """
    if isinstance(satir, ComplianceItem):
        gorunum: dict[str, Any] = {
            "id": satir.pk,
            "kind": satir.kind,
            "subject_type": satir.subject_type,
            "subject_id": satir.subject_id,
            "rule_id": satir.rule_id,
            "rule_package": satir.rule_package,
            "rev": satir.rev,
            "message": satir.message,
            "resolved_at": satir.resolved_at,
        }
        kimlik_alani, metin_alani, atif_alani = "rule_id", "message", None
    else:
        gorunum = dict(satir)
        kimlik_alani, metin_alani, atif_alani = "kural", "mesaj", "atif"
    if gorunum.get(kimlik_alani) not in ENGEL_KURALLARI or engel_dayanagini_okur_mu(rol):
        return gorunum
    gorunum[kimlik_alani] = ENGEL_GENEL_KIMLIGI
    gorunum[metin_alani] = ENGEL_GENEL_METNI
    gorunum["ad"] = ENGEL_GENEL_ADI
    if atif_alani is not None:
        gorunum[atif_alani] = ""
    return gorunum


@transaction.atomic
def akis_sapmasi(
    akis_id: str,
    mesaj: str,
    *,
    donem: OabTerm,
    konu: models.Model,
    gerekce: Gerekce | None = None,
    hazirlik_yazimi: bool = False,
) -> ComplianceItem:
    """Akış satırı (modül başlığı): gerekçesiz geçmez; aynı iletili açık satır varsa yeniden sorulmaz.

    `hazirlik_yazimi`: genel kurul hazırlığının satırı (yeni okulun ilk genel kurulunda dönem
    hazırlık dönemidir; `donem_kilidi.yazma_denetimi`)."""
    yazma_kapisi()
    if not akis_id.startswith(AKIS_ONEKI):
        raise ValueError("Akış satırının kimliği akış önekiyle başlar.")
    donem = OabTerm.objects.select_related("rule_package").get(pk=donem.pk)
    donem_kilidi.yazma_denetimi(donem, hazirlik_yazimi=hazirlik_yazimi)
    acik = _acik_satir(donem, konu, akis_id)
    if acik is not None and acik.kind == ComplianceKind.SAPMA and acik.message == mesaj:
        return acik
    bagli = _gerekce_bagla(akis_id, gerekce, toplu_acik=True, uyari=mesaj)
    if acik is not None:  # ileti değişmiş açık akış satırı: yeni gerekçeyle güncellenir
        onceki = denetim_izi.anlik(acik)
        acik.kind = ComplianceKind.SAPMA
        acik.justification_group = bagli
        acik.message = mesaj
        acik.updated_by_id = iz.yazar_hesabi()
        acik.save(
            update_fields=["kind", "justification_group", "message", "updated_at", "updated_by"]
        )
        denetim_izi.degisiklik(acik, onceki=onceki, compliance_item=acik.pk)
        return acik
    hesap = iz.yazar_hesabi()
    satir = ComplianceItem.objects.create(
        term=donem,
        kind=ComplianceKind.SAPMA,
        subject_type=denetim_izi.model_etiketi(type(konu)),
        subject_id=denetim_izi.kimlik_metni(type(konu), konu.pk),
        rule_id=akis_id,
        rule_package="",
        rev=None,
        message=mesaj,
        justification_group=bagli,
        created_by_id=hesap,
        updated_by_id=hesap,
    )
    denetim_izi.degisiklik(satir, onceki=None, compliance_item=satir.pk)
    return satir


def uyarilari_topla(*yazimlar: Callable[[], object]) -> None:
    """Aynı işin birkaç uyarısı: gerekçesiz geçmeyenlerin iletileri tek `GerekceGerekli`'de birlikte
    döner; kullanıcı tek gerekçeyi bütün uyarıları görerek yazar. Çağıran işlemin (`atomic`) içindedir."""
    iletiler: list[str] = []
    for yaz in yazimlar:
        try:
            yaz()
        except GerekceGerekli as exc:
            iletiler.append(
                str(exc.detail).removeprefix(str(GerekceGerekli.default_detail)).strip()
            )
    if iletiler:
        raise GerekceGerekli(
            detail=" ".join([str(GerekceGerekli.default_detail), *filter(None, iletiler)])
        )


@transaction.atomic
def akis_eksigi(
    akis_id: str,
    mesaj: str,
    *,
    donem: OabTerm,
    konu: models.Model,
    hazirlik_yazimi: bool = False,
) -> ComplianceItem:
    """Akış eksiği (modül başlığı): gerekçe istemez; kaydın bu kimlikte açık satırı varsa yenisi
    açılmaz, o döner."""
    yazma_kapisi()
    if not akis_id.startswith(AKIS_ONEKI):
        raise ValueError("Akış satırının kimliği akış önekiyle başlar.")
    donem = OabTerm.objects.select_related("rule_package").get(pk=donem.pk)
    donem_kilidi.yazma_denetimi(donem, hazirlik_yazimi=hazirlik_yazimi)
    acik = _acik_satir(donem, konu, akis_id)
    if acik is not None:
        return acik
    hesap = iz.yazar_hesabi()
    satir = ComplianceItem.objects.create(
        term=donem,
        kind=ComplianceKind.EKSIK,
        subject_type=denetim_izi.model_etiketi(type(konu)),
        subject_id=denetim_izi.kimlik_metni(type(konu), konu.pk),
        rule_id=akis_id,
        rule_package="",
        rev=None,
        message=mesaj,
        created_by_id=hesap,
        updated_by_id=hesap,
    )
    denetim_izi.degisiklik(satir, onceki=None, compliance_item=satir.pk)
    return satir


@transaction.atomic
def bilinmeyen_beyan_sapmasi(
    kural_id: str,
    *,
    donem: OabTerm,
    konu: models.Model,
    mesaj: str,
    gerekce: Gerekce | None,
    tarih: date | None = None,
    hazirlik_yazimi: bool = False,
) -> ComplianceItem | None:
    """Kullanıcının "bilinmiyor" beyanı: kuralın denetleyeceği bilgi sonra da gelmeyecek (tasarım §7.9
    adım 3, §5 O3 "toplu gerekçe"). Eksik değildir, uyarı + gerekçedir: satır `SAPMA` olur.

    Açık `EKSIK` satırı varsa `SAPMA`'ya döner; aynı iletili açık `SAPMA` varsa yeniden sorulmaz;
    yoksa yeni `SAPMA` açılır. Gerekçe toplu gerekçe kuralına uyar (`kok_neden`; `_gerekce_bagla`):
    aynı kök nedenli gerekçe varsa ona bağlanır, metin yeniden istenmez. Kuralın olay günündeki metni
    yoksa ya da kural bu okulda uygulanmıyorsa satır açılmaz (`None`). `hazirlik_yazimi`: genel kurul
    hazırlığının satırı (olağan genel kurulun seçtiği üyelik hazırlık dönemindedir; F2 6. adım).
    """
    yazma_kapisi()
    donem = OabTerm.objects.select_related("rule_package").get(pk=donem.pk)
    donem_kilidi.yazma_denetimi(donem, hazirlik_yazimi=hazirlik_yazimi)
    sonuc = paket_denetle(kural_id, VERI_YOK, tarih=tarih, donem=donem)
    if sonuc["durum"] in ("denetlenmedi", "uygun"):
        return None
    sonuc = DenetimSonucu(**{**sonuc, "durum": "uyari", "mesaj": mesaj})
    acik = _acik_satir(donem, konu, kural_id)
    if acik is not None and acik.kind == ComplianceKind.SAPMA and acik.message == mesaj:
        return acik
    toplu = _toplu_acik(kural_id, donem=donem, tarih=tarih, olaylar=None)
    bagli = _gerekce_bagla(kural_id, gerekce, toplu_acik=toplu, uyari=atifli_metin(sonuc))
    if acik is not None:
        _sapmaya_cevir(acik, bagli, sonuc=sonuc)
        return acik
    return _satir_yaz(donem, konu, kural_id, sonuc, tur=ComplianceKind.SAPMA, gerekce=bagli)


@transaction.atomic
def acik_satiri_kapat(kural_id: str, *, donem: OabTerm, konu: models.Model) -> bool:
    """Kaydın bu kuraldaki açık `EKSIK` ya da `SAPMA` satırını kapatır (bilgi girildi, uyarı kalktı;
    O3 "Sapma, kayıt düzeltilip uyarı kalkınca `resolved_at` alır"). Kapanan satır varsa `True`."""
    guncel = OabTerm.objects.select_related("rule_package").get(pk=donem.pk)
    donem_kilidi.yazma_denetimi(guncel)
    acik = _acik_satir(guncel, konu, kural_id)
    if acik is None:
        return False
    _kapat(acik)
    return True


@transaction.atomic
def iptalde_eksikleri_kapat(
    donem: OabTerm, konular: Sequence[models.Model], *, hazirlik_yazimi: bool = False
) -> list[ComplianceItem]:
    """İptal edilen kaydın (ve ona bağlı kayıtların) açık `EKSIK` satırlarını kapatır.

    O3'te eksik, sonradan girilecek veridir; iptal edilen kayıtta bu veri hiç girilmeyecek, satır açık
    kalırsa dönemin tamamlanacaklar listesinde kalıcı olur ve dönem kapanışında (`kapanis_gecisi`)
    gerçekleşmeyecek iş için gerekçe ister. Satır silinmez: `resolved_at` alır, kapanışı iz satırına
    düşer (altın kural 4). Gerekçesi alınmış `SAPMA` satırlarına dokunulmaz. F1c emsali: karar
    defterinin iptalinde tasdik satırı, devralınan üyeliğin iptalinde sayaç satırları kapanır.
    Kapanan satırlar döner.
    """
    guncel = OabTerm.objects.select_related("rule_package").get(pk=donem.pk)
    donem_kilidi.yazma_denetimi(guncel, hazirlik_yazimi=hazirlik_yazimi)
    kapananlar: list[ComplianceItem] = []
    for konu in konular:
        satirlar = ComplianceItem.objects.filter(
            term=guncel,
            kind=ComplianceKind.EKSIK,
            resolved_at__isnull=True,
            subject_type=denetim_izi.model_etiketi(type(konu)),
            subject_id=denetim_izi.kimlik_metni(type(konu), konu.pk),
        ).order_by("pk")
        for satir in satirlar:
            _kapat(satir)
            kapananlar.append(satir)
    return kapananlar


@transaction.atomic
def duzeltme_kaydi(
    akis_id: str,
    mesaj: str,
    *,
    donem: OabTerm,
    konu: models.Model,
    gerekce: Gerekce | None,
) -> ComplianceItem:
    """Geçiş kaydının gerekçeli düzeltmesinin kaydı (plan F1c 8. adımın kararı: "yeni beyanla gerekçeli
    düzeltilir") ve kararın defter bilgisinin düzeltilmesinin (`kararlar.defter_yerini_duzelt`) satırı: akış satırı (`akis.` önekli, atıfsız) `SAPMA` olarak yazılır ve AYNI anda kapanır;
    düzeltmenin gerekçesi, kimi ve zamanı satırda ve gerekçede kalır, açık sapma listesine düşmez.

    Her düzeltme yeni satırdır (açık satır tekilliği kapanmış satırı saymaz); gerekçe toplu gerekçe
    kuralına uyar (aynı kök nedenli düzeltmeler bir gerekçeye bağlanır). Gerekçesiz geçmez.
    """
    yazma_kapisi()
    if not akis_id.startswith(AKIS_ONEKI):
        raise ValueError("Akış satırının kimliği akış önekiyle başlar.")
    donem = OabTerm.objects.select_related("rule_package").get(pk=donem.pk)
    donem_kilidi.yazma_denetimi(donem)
    bagli = _gerekce_bagla(akis_id, gerekce, toplu_acik=True, uyari=mesaj)
    hesap = iz.yazar_hesabi()
    satir = ComplianceItem.objects.create(
        term=donem,
        kind=ComplianceKind.SAPMA,
        subject_type=denetim_izi.model_etiketi(type(konu)),
        subject_id=denetim_izi.kimlik_metni(type(konu), konu.pk),
        rule_id=akis_id,
        rule_package="",
        rev=None,
        message=mesaj,
        justification_group=bagli,
        resolved_at=timezone.now(),
        created_by_id=hesap,
        updated_by_id=hesap,
    )
    denetim_izi.degisiklik(satir, onceki=None, compliance_item=satir.pk)
    return satir


@transaction.atomic
def kapanis_gecisi(
    donem: OabTerm,
    *,
    gerekceler: Mapping[str, Gerekce],
    tarih: date,
    konu: models.Model | None = None,
    hazirlik_yazimi: bool = False,
) -> list[ComplianceItem]:
    """Kapatıcı geçişte hâlâ açık `EKSIK` satırları `SAPMA`'ya çevirir (O3).

    `konu` verilmezse dönemin bütün eksikleri (dönem kapanışı). `tarih` kapanış olayının günüdür
    (toplu gerekçe bayrağı o günkü kayıttan okunur). Gerekçesi eksik kural varsa hiçbir satır değişmez.
    `toplu_gerekce: false` olan kuralda birden çok satır çevrilecekse de değişmez: çağıran bu kuralları
    `konu` ile kayıt kayıt geçirir (F4'ün dönem kapanışı kayıt başına metin toplar).
    `hazirlik_yazimi`: genel kurulun kapatıcı geçişi (tutanağın tamamlanması; yeni okulun ilk genel
    kurulunda dönem hazırlık dönemidir, F2 6. adım).
    """
    yazma_kapisi()
    donem = OabTerm.objects.select_related("rule_package").get(pk=donem.pk)
    donem_kilidi.yazma_denetimi(donem, hazirlik_yazimi=hazirlik_yazimi)
    satirlar = ComplianceItem.objects.filter(
        term=donem, kind=ComplianceKind.EKSIK, resolved_at__isnull=True
    )
    if konu is not None:
        satirlar = satirlar.filter(
            subject_type=denetim_izi.model_etiketi(type(konu)),
            subject_id=denetim_izi.kimlik_metni(type(konu), konu.pk),
        )
    cevrilenler = list(satirlar.order_by("pk"))
    eksik_kurallar = sorted({s.rule_id for s in cevrilenler} - set(gerekceler))
    if eksik_kurallar:
        raise GerekceGerekli
    toplu_bayragi = {s.pk: _kapanis_toplu_acik(s, donem=donem, tarih=tarih) for s in cevrilenler}
    sayilar = Counter(s.rule_id for s in cevrilenler)
    if any(sayilar[s.rule_id] > 1 and not toplu_bayragi[s.pk] for s in cevrilenler):
        raise GerekceGerekli(
            detail="Bu kuralda her kayıt kendi gerekçesini ister; kayıtlar tek tek gerekçelendirilmelidir."
        )
    for satir in cevrilenler:
        bagli = _gerekce_bagla(
            satir.rule_id,
            gerekceler[satir.rule_id],
            toplu_acik=toplu_bayragi[satir.pk],
            uyari=satir.message,
        )
        _sapmaya_cevir(satir, bagli, sonuc=None)
    return cevrilenler


@transaction.atomic
def takvim_satiri_yaz(
    obligation: str,
    *,
    donem: OabTerm,
    due_date: date,
    mesaj: str,
    responsible_role: str,
    konu: models.Model | None = None,
    hazirlik_yazimi: bool = False,
) -> ComplianceItem:
    """Takvim satırı (`TAKVIM`; tasarım §5.2.7 "modelde karşılığı olmayan yükümlülükler"): yükümlülük,
    son gün, sorumlu rol ve atıflı kişisiz ileti. Kural kimliği yoktur (kural paketinde süre ya da değer
    taşımaz); gerekçe istemez. Yapıldığı gün panonun kaleminden işlenir (`takvim_satiri_yapildi`, F2
    12. adım); kanıt eki henüz yoktur. İzlidir."""
    if obligation not in ComplianceObligation.values:
        raise ValueError("Takvim satırının yükümlülüğü tanımlı yükümlülüklerden biri olmalıdır.")
    guncel = OabTerm.objects.select_related("rule_package").get(pk=donem.pk)
    donem_kilidi.yazma_denetimi(guncel, hazirlik_yazimi=hazirlik_yazimi)
    hesap = iz.yazar_hesabi()
    satir = ComplianceItem.objects.create(
        term=guncel,
        kind=ComplianceKind.TAKVIM,
        subject_type="" if konu is None else denetim_izi.model_etiketi(type(konu)),
        subject_id="" if konu is None else denetim_izi.kimlik_metni(type(konu), konu.pk),
        message=mesaj,
        obligation=obligation,
        due_date=due_date,
        responsible_role=responsible_role,
        created_by_id=hesap,
        updated_by_id=hesap,
    )
    denetim_izi.degisiklik(satir, onceki=None, compliance_item=satir.pk)
    return satir


#: Takvim satırının "yapıldı" işaretinin iletileri.
TAKVIM_SATIRI_DEGIL: Final = "Yalnız takvim satırı yapıldı olarak işaretlenir."
TAKVIM_ZATEN_YAPILDI: Final = "Bu iş daha önce yapıldı olarak işaretlendi."
TAKVIM_GUNU_GELECEKTE: Final = "Yapıldığı gün bugünden sonra olamaz."
#: Genel kuruldan doğan (konusu genel kurul olan) takvim satırında yapıldığı günün `due_date`'ten önce
#: olması uyarı + gerekçedir (kullanıcı kararı AS-62, 12.12.2026): `due_date` bu satırlarda genel
#: kurulun yapıldığı gündür (ibra edilmedi bildirimi ve TEFBİS girişleri; `genel_kurul.tutanagi_tamamla`,
#: `TEFBIS_TAKVIMI`). Yönetmelik maddesine ve kural paketine dayanmaz: atıfsız akış satırıdır (konu
#: takvim satırıdır). Öteki fazların satırları (ör. defter tasdiki, TÜFE bildirimi) gerçek son gün
#: taşır; onlarda son günden önce yapmak olağandır, uyarı yoktur.
TAKVIM_GUNU_GENEL_KURULDAN_ONCE_AKISI: Final = "akis.takvim_genel_kuruldan_once"
TAKVIM_GUNU_GENEL_KURULDAN_ONCE: Final = (
    "Yapıldığı gün genel kurulun yapıldığı günden ({gun:%d.%m.%Y}) önce; iş genel kuruldan doğar "
    "(program uyarısıdır, Yönetmelik hükmü değildir)."
)

#: Takvim satırının "yapıldı" işaretini yazan roller, yükümlülüğü yapan role göre (plan F2 §6.3
#: "Roller"). İbra edilmedi bildirimini yeni yönetim kurulu ve okul yönetimi yapar (md. 11/1-ç "yeni
#: yönetim kurulu ve okul yönetimi tarafından … resmî yazıyla bildirilir"): program yöneticisi ve
#: birliğin yazışmalarını yürüten sekreter (md. 13/4). TEFBİS'e kaydı okul idaresi yapar (md. 23/5):
#: yalnız program yöneticisi. Burada olmayan yükümlülükte yazan satırın sorumlu rolüdür
#: (`responsible_role`; öteki fazların satırları kendi fazlarında eklenir).
TAKVIM_ISARETLEYENLERI: Final[Mapping[str, frozenset[str]]] = {
    ComplianceObligation.IBRA_EDILMEDI_BILDIRIMI: frozenset(
        {rol_izinleri.YONETICI, AccountRole.SEKRETER.value}
    ),
    ComplianceObligation.TEFBIS_YONETIM_BILGISI: frozenset({rol_izinleri.YONETICI}),
    ComplianceObligation.TEFBIS_BANKA_BILGISI: frozenset({rol_izinleri.YONETICI}),
    ComplianceObligation.TEFBIS_BUTCE_GIRISI: frozenset({rol_izinleri.YONETICI}),
}


def takvim_isaretleyenleri(satir: ComplianceItem) -> frozenset[str]:
    """Takvim satırını "yapıldı" diye işaretleyebilen roller (`TAKVIM_ISARETLEYENLERI`; yoksa satırın
    sorumlu rolü)."""
    roller = TAKVIM_ISARETLEYENLERI.get(satir.obligation)
    if roller is not None:
        return roller
    return frozenset({satir.responsible_role}) if satir.responsible_role else frozenset()


@transaction.atomic
def takvim_satiri_yapildi(
    satir: ComplianceItem, *, done_on: date, gerekce: Gerekce | None = None
) -> ComplianceItem:
    """Takvim satırının yapıldığı gün (tasarım §5.2.7 `done_on`; §7.10 "kalemin kapanması: …
    `ComplianceItem` satırı `done_on` … alınca"): satır silinmez, yapıldığı gün yazılır, pano kalemi
    düşer. İzlidir.

    Yazan, satırın işini yapan roldür (`takvim_isaretleyenleri`): TEFBİS girişlerinde program
    yöneticisi (md. 23/5), ibra edilmedi bildiriminde program yöneticisi ve sekreter (md. 11/1-ç,
    13/4); uç kapısı M9'u bu iki role daraltır, servis satıra göre yeniden daraltır. Kanıt eki bu
    adımda yoktur (`evidence` boş kalır). Yapıldığı gün bugünden sonra olamaz (sert). Konusu genel
    kurul olan satırda genel kurulun yapıldığı günden (`due_date`) önceki gün uyarı + gerekçedir
    (kullanıcı kararı AS-62, 12.12.2026; akış satırı `TAKVIM_GUNU_GENEL_KURULDAN_ONCE_AKISI`, konusu
    takvim satırı): gerekçesiz ret hiçbir şey yazmaz. Dönem kilidi denetlenir (kapanıştaki dönem
    yazılır, kapanmış dönem yazılmaz).
    """
    guncel = ComplianceItem.objects.select_related("term__rule_package").get(pk=satir.pk)
    kim = yazar()
    if kim is None or kim.sistem_mi or kim.rol not in takvim_isaretleyenleri(guncel):
        raise RolYetkisiz
    if guncel.kind != ComplianceKind.TAKVIM:
        raise ValueError(TAKVIM_SATIRI_DEGIL)
    if guncel.done_on is not None:
        raise ValueError(TAKVIM_ZATEN_YAPILDI)
    if done_on > timezone.localdate():
        raise ValueError(TAKVIM_GUNU_GELECEKTE)
    label = donem_kilidi.yazma_denetimi(guncel.term)
    if (
        guncel.subject_type == denetim_izi.model_etiketi(GeneralAssembly)
        and guncel.due_date is not None
        and done_on < guncel.due_date
    ):
        akis_sapmasi(
            TAKVIM_GUNU_GENEL_KURULDAN_ONCE_AKISI,
            TAKVIM_GUNU_GENEL_KURULDAN_ONCE.format(gun=guncel.due_date),
            donem=guncel.term,
            konu=guncel,
            gerekce=gerekce,
        )
    onceki = denetim_izi.anlik(guncel)
    guncel.done_on = done_on
    guncel.updated_by_id = iz.yazar_hesabi()
    guncel.save(update_fields=["done_on", "updated_at", "updated_by"])
    denetim_izi.degisiklik(guncel, onceki=onceki, label=label, compliance_item=guncel.pk)
    return guncel


@transaction.atomic
def eksik_kapat(satir: ComplianceItem, *, beyaz_liste: bool = False) -> ComplianceItem:
    """Bilgi girilince `EKSIK` satırı kapanır; kapanmış dönemde yalnız işaretin kapattığı satır (O2)."""
    guncel = ComplianceItem.objects.select_related("term__rule_package").get(pk=satir.pk)
    if guncel.kind != ComplianceKind.EKSIK:
        raise ValueError("Yalnız eksik satırı bilgi girilince kapanır.")
    label = donem_kilidi.yazma_denetimi(guncel.term, beyaz_liste=beyaz_liste)
    if guncel.resolved_at is None:
        _kapat(guncel, label=label)
    return guncel
