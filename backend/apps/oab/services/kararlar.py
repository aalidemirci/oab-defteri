"""Yönetim kurulu kararının kabulü, reddi, deftere işlenmesi, sakat karar ve düzeltme (tasarım §5.2.4,
§7.2; plan F3 U6, U7; F3a-3).

Program karar defterinin yerine geçmez (md. 13/5, 23/2): karar deftere el ile yazılır, burada kararın
programdaki karşılığı tutulur. Taslak `kurullar.karar_taslagi_olustur` ile yazılır; durum makinesi ve
"defterde yazılı karar değişmez" koruması modeldedir (`BoardDecision.save`).

KABUL VE RET. Toplantı `YAPILDI` olmalıdır (sert). Kabul en az karar yeter sayısı kadar kabul oyu ister
(`yonetim_kurulu.karar_yeter_sayi`, md. 13/3; sert, hesap bütünlüğü); kabul ve ret oylarının toplamı
toplantıya katılanı aşamaz (sert). Yeter sayıyı bulan ve ret oyundan çok kabul oyu alan karar ret diye
yazılmaz (oylarla çelişen sonuç; hesap bütünlüğü). Yeter sayıyı bulmayan karar defterde fiilen yazılıysa
ret iletisi sakat karar yolunu gösterir (U6). Karar günü toplantı günüdür. Kabul edilmiş, deftere henüz
işlenmemiş kararın metni ve oyları düzeltilebilir (aynı denetimlerle).

Görev bölümü kaydının kararı reddedilir ya da iptal edilirse görevler kayıtta yürürlükte kalır: uyarı +
gerekçe (`kurullar.GOREV_DAYANAKSIZ_AKISI`).

DEFTERE İŞLEME (`Eylem.ISARET_KARAR_DEFTERE_ISLENDI`; yalnız sekreter, ²). Defter verilmezse kullanımdaki
karar defteridir; açıkça verilen dolmuş ya da arşivdeki deftere de işlenir (o deftere fiilen yazılmış karar
sonradan işaretlenebilir). Sıra no ve sayfa; (defter, sıra no) tekildir, programdan önceki son sıra no ve altı kullanılmış sayılır
(sert; kullanıcı kararı S5, U7). Sıra no sıradaki numara değilse (atlar ya da geri giderse) uyarı +
gerekçe (`SIRA_AKISI`; Yönetmelik hükmü değildir). Defterin noter tasdiki aynı kimlik ve kök nedenle
yeniden denetlenir (md. 23/2). İşaret kapanmış dönemin kararına da konur (O2 beyaz listesi; iz satırı
`KAPALI_DONEM` etiketlidir). Kapanmış döneme yeni uyum satırı yazılamadığından o kararın sıra ve
metin uyarıları ile yer düzeltmesinin satırı, defterin tasdiki gibi, açık birlik dönemine yazılır (F3a-3
kararı); açık dönem yoksa bunlardan birini doğuran yazım yapılmaz. Metni girilmemiş karar işlenirken uyarı + gerekçe istenir (`METINSIZ_AKISI`; metin işaretten
sonra girilemez).

DEFTERDEKİ YERİN DÜZELTİLMESİ (`defter_yerini_duzelt`; yalnız sekreter). Programa yanlış yazılan defter,
sıra no ya da sayfa gerekçeyle düzeltilir; aynı tekillik denetimleri koşar, düzeltme kapanmış akış satırında
ve izde kalır. Metin ve oylar değişmez.

SAKAT KARAR (`Eylem.KARAR_DEFTERDE_SAKAT`; yalnız sekreter, ²; tasarım §15 B-17). Defterde fiilen yazılı
ama toplantı ya da karar yeter sayısı olmayan karar: defter, sıra no, sayfa, oylar ve şifreli açıklama;
metin tutulmaz. Açıklama zorunludur, sapmanın gerekçesidir (`SAKAT_AKISI`). Toplantının katılımı
kayıttakidir. Yeter sayıyı bulan karar sakat girilmez (hesap bütünlüğü). Sakat karar hiçbir akışa
bağlanmaz (`temsilciler.BAGLANABILIR_KARAR_DURUMLARI`).

DÜZELTME. Defterde yazılı karar değişmez; yeni karar düzelttiği karara bağlanır (`amends`).
"""

from __future__ import annotations

from collections.abc import Iterator, Mapping
from contextlib import contextmanager
from dataclasses import dataclass
from typing import Any, Final

from django.db import transaction
from django.utils import timezone

from apps.oab.hatalar import DonemKapali
from apps.oab.kurallar import kural, yazma_kapisi
from apps.oab.models import (
    BoardDecision,
    BoardMeeting,
    BookKind,
    BookStatus,
    DecisionKind,
    DecisionStatus,
    MeetingStatus,
    OabTerm,
    OfficialBook,
    OrganType,
)
from apps.oab.models.kurul import DEFTERDEKI_KARAR_DURUMLARI
from apps.oab.services import defterler, donem_kilidi, iz, kurullar, uyum
from apps.okul import denetim_izi, rol_izinleri
from apps.okul.models import Attachment, AttachmentSensitivity
from apps.okul.oturum import yazar
from apps.okul.services import app_password, dosya_deposu

YALNIZ_YK = "Bu işlem yalnız yönetim kurulu kararında yapılır."
YALNIZ_TASLAK = "Yalnız taslak kararın sonucu yazılır."
SONUC_GECERSIZ = "Kararın sonucu kabul edildi ya da reddedildi olmalıdır."
TOPLANTI_YAPILMADI = (
    "Karar yalnız yapılmış toplantıda alınır; önce toplantının sonucunu kaydedin (md. 13/3)."
)
OY_GECERSIZ = "Oy sayıları 0 ya da daha büyük tam sayı olmalıdır."
OYLAR_KATILANDAN_COK = (
    "Kabul ve ret oylarının toplamı ({toplam}) toplantıya katılan üye sayısını ({katilan}) aşamaz."
)
RET_OYLARLA_CELISIR = (
    "Karar yeter sayısı (md. 13/3) bulunmuş ve kabul oyu ret oyundan çok; karar reddedildi olarak yazılmaz "
    "(hesap bütünlüğü; oy çokluğu ölçütü programın denetimidir)."
)
DUZELTILEMEZ = (
    "Yalnız taslağın ve kabul edilip deftere henüz işlenmemiş kararın bilgisi düzeltilir; defterde "
    "yazılı karar yeni bir kararla düzeltilir."
)
TASLAKTA_OY_YOK = "Taslağın oyları, kararın sonucu yazılırken girilir."
YALNIZ_KABUL_ISLENIR = "Deftere yalnız kabul edilmiş karar işlenir."
DEFTER_YOK = "Kullanımda karar defteri yok; önce karar defterini kaydedin."
DEFTER_TURU_GECERSIZ = "Karar yalnız yönetim kurulu karar defterine işlenir."
DEFTER_IPTAL_EDILMIS = "Bu defterin kaydı iptal edilmiş; karar iptal edilmiş deftere işlenmez."
SIRA_NO_GECERSIZ = "Sıra no ve sayfa 1 ya da daha büyük tam sayı olmalıdır."
SIRA_NO_KULLANILDI = (
    "Bu defterde {no} sıra no'lu karar var; sıra no defterde tekildir (hesap bütünlüğü)."
)
SIRA_NO_PROGRAMDAN_ONCE = (
    "{no} sıra no'su programdan önce defterde kullanıldı (programdan önceki son sıra no {son}); sıra no "
    "defterde tekildir (hesap bütünlüğü)."
)
#: Sıra atlamanın akış satırı (plan F3 §3.4; gelen-giden evrak emsali; Yönetmelik maddesi değildir).
SIRA_AKISI: Final = "akis.karar_defteri_sira_atlama"
SIRA_ATLIYOR: Final = (
    "Kararın sıra no'su ({no}) defterdeki sıradaki numara değil ({beklenen} bekleniyordu); sıra {yon} "
    "(program uyarısıdır, Yönetmelik hükmü değildir)."
)
#: Metni girilmeden deftere işlenen kararın akış satırı (O3: eksik, kapatıcı geçişte sapmaya döner).
METINSIZ_AKISI: Final = "akis.metinsiz_karar_deftere_isleme"
METINSIZ_KARAR: Final = (
    "Kararın metni programa girilmedi; karar deftere işlendikten sonra metin girilemez (program "
    "uyarısıdır, Yönetmelik hükmü değildir)."
)
#: Defterdeki yerin düzeltilmesinin kapanmış akış satırı (modül başlığı "Defterdeki yerin düzeltilmesi").
YER_DUZELTME_AKISI: Final = "akis.kararin_defterdeki_yeri_duzeltme"
YER_DUZELTME: Final = (
    "Kararın programdaki defter bilgisinin düzeltilmesi: sıra no {eski_no}, sayfa {eski_sayfa} yerine "
    "sıra no {no}, sayfa {sayfa}."
)
YER_BASKA_DEFTERDE: Final = "Karar başka bir karar defterine alınır."
YER_YALNIZ_DEFTERDEKI = "Defter bilgisi yalnız defterde yazılı kararda düzeltilir."
SAKAT_AKISI: Final = "akis.defterde_sakat_karar"
SAKAT_KARAR: Final = (
    "Karar defterinde yazılı bu kararda {eksik} yok (md. 13/3); karar geçerli sayılmaz, "
    "hiçbir işleme bağlanmaz."
)
SAKAT_ACIKLAMASI_GEREKLI = "Defterde sakat kararın açıklaması yazılmalıdır."
SAKAT_TOPLANTISI = (
    "Defterde sakat karar yalnız yapılmış ya da yeter sayısı sağlanamamış toplantıya girilir."
)
SAKAT_DEGIL = (
    "Toplantı ve karar yeter sayısı bulunmuş; karar defterde sakat olarak girilmez, kabul edilip deftere "
    "işlenir (md. 13/3)."
)
FOTOGRAF_YALNIZ_DEFTERDEKI = "Sayfa fotoğrafı yalnız defterde yazılı karara eklenir."


@dataclass(frozen=True)
class KararKaydi:
    """Yetki kapısının sorduğu kayıt (`rol_izinleri.YetkiKaydi`): kararın dönemi kapanmış mı."""

    donem_kapali: bool
    sahip_rol: str | None = None


# ---------------------------------------------------------------------------
# Yardımcılar
# ---------------------------------------------------------------------------
def _guncel(karar: BoardDecision) -> BoardDecision:
    guncel = BoardDecision.objects.select_related("meeting__term__rule_package").get(pk=karar.pk)
    if guncel.meeting.organ != OrganType.YONETIM_KURULU:
        raise ValueError(YALNIZ_YK)
    return guncel


def _tam_sayi(deger: object, en_az: int, ileti: str) -> int:
    if not isinstance(deger, int) or isinstance(deger, bool) or deger < en_az:
        raise ValueError(ileti)
    return deger


def _oylari_dogrula(toplanti: BoardMeeting, votes_for: object, votes_against: object) -> int:
    """Oylar geçerli mi ve toplamları katılanı aşmıyor mu (sert)? Kabul oyunu döner."""
    kabul = _tam_sayi(votes_for, 0, OY_GECERSIZ)
    toplam = kabul + _tam_sayi(votes_against, 0, OY_GECERSIZ)
    katilan = kurullar.katilan_sayisi(toplanti)
    if toplam > katilan:
        raise ValueError(OYLAR_KATILANDAN_COK.format(toplam=toplam, katilan=katilan))
    return kabul


def _karar_yeter_sayisi(toplanti: BoardMeeting) -> int:
    return int(
        kural(
            "yonetim_kurulu.karar_yeter_sayi",
            tarih=kurullar.toplanti_gunu(toplanti),
            donem=toplanti.term,
        )
    )


def _karar_yeter_sayisini_ara(karar: BoardDecision, votes_for: int) -> None:
    """Kabulün karar yeter sayısı (md. 13/3; sert, hesap bütünlüğü); ileti sakat karar yolunu gösterir."""
    uyum.denetle(
        "yonetim_kurulu.karar_yeter_sayi",
        votes_for,
        donem=karar.meeting.term,
        konu=karar,
        tarih=kurullar.toplanti_gunu(karar.meeting),
        ek_ileti=kurullar.SAKAT_YOLU,
    )


def _yaz(karar: BoardDecision, alanlar: Mapping[str, Any]) -> BoardDecision:
    onceki = denetim_izi.anlik(karar)
    for ad, deger in alanlar.items():
        setattr(karar, ad, deger)
    karar.updated_by_id = iz.yazar_hesabi()
    karar.save(update_fields=[*alanlar, "updated_at", "updated_by"])
    denetim_izi.degisiklik(karar, onceki=onceki)
    return karar


# ---------------------------------------------------------------------------
# Kabul, ret ve düzeltme
# ---------------------------------------------------------------------------
@transaction.atomic
def karar_sonucu_yaz(
    karar: BoardDecision,
    *,
    status: str,
    votes_for: int,
    votes_against: int,
    dissent: str = "",
    gerekce: uyum.Gerekce | None = None,
) -> BoardDecision:
    """`TASLAK → KABUL_EDILDI | REDDEDILDI` (`GUNCELLE` + `DURUM`; modül başlığı "Kabul ve ret")."""
    yazma_kapisi()
    guncel = _guncel(karar)
    toplanti = guncel.meeting
    donem_kilidi.yazma_denetimi(toplanti.term)
    if status not in (DecisionStatus.KABUL_EDILDI, DecisionStatus.REDDEDILDI):
        raise ValueError(SONUC_GECERSIZ)
    if guncel.status != DecisionStatus.TASLAK:
        raise ValueError(YALNIZ_TASLAK)
    if toplanti.status != MeetingStatus.YAPILDI:
        raise ValueError(TOPLANTI_YAPILMADI)
    kabul = _oylari_dogrula(toplanti, votes_for, votes_against)
    if status == DecisionStatus.KABUL_EDILDI:
        _karar_yeter_sayisini_ara(guncel, kabul)
    elif kabul >= _karar_yeter_sayisi(toplanti) and kabul > votes_against:
        raise ValueError(RET_OYLARLA_CELISIR)
    else:
        kurullar.gorev_dayanagini_denetle(guncel, gerekce=gerekce)
    return _yaz(
        guncel,
        {
            "votes_for": votes_for,
            "votes_against": votes_against,
            "dissent": dissent.strip(),
            "decision_date": kurullar.toplanti_gunu(toplanti),
            "status": status,
        },
    )


@transaction.atomic
def karar_bilgisini_duzelt(
    karar: BoardDecision,
    *,
    text: str | None = None,
    votes_for: int | None = None,
    votes_against: int | None = None,
    dissent: str | None = None,
) -> BoardDecision:
    """Taslağın metnini; kabul edilip deftere işlenmemiş kararın metnini, oylarını ve muhalefet şerhini
    düzeltir (`GUNCELLE`; yalnız verilenler)."""
    yazma_kapisi()
    guncel = _guncel(karar)
    donem_kilidi.yazma_denetimi(guncel.meeting.term)
    if guncel.status not in (DecisionStatus.TASLAK, DecisionStatus.KABUL_EDILDI):
        raise ValueError(DUZELTILEMEZ)
    alanlar: dict[str, Any] = {}
    if text is not None:
        alanlar["text"] = text.strip()
    oylu = any(deger is not None for deger in (votes_for, votes_against, dissent))
    if oylu and guncel.status == DecisionStatus.TASLAK:
        raise ValueError(TASLAKTA_OY_YOK)
    if votes_for is not None or votes_against is not None:
        yeni_kabul = guncel.votes_for if votes_for is None else votes_for
        yeni_ret = guncel.votes_against if votes_against is None else votes_against
        kabul = _oylari_dogrula(guncel.meeting, yeni_kabul, yeni_ret)
        _karar_yeter_sayisini_ara(guncel, kabul)
        alanlar |= {"votes_for": yeni_kabul, "votes_against": yeni_ret}
    if dissent is not None:
        alanlar["dissent"] = dissent.strip()
    return _yaz(guncel, alanlar) if alanlar else guncel


# ---------------------------------------------------------------------------
# Defter bilgisi
# ---------------------------------------------------------------------------
def _karar_defteri(defter: OfficialBook | None) -> OfficialBook:
    if defter is None:
        bulunan = defterler.karar_defteri()
        if bulunan is None:
            raise ValueError(DEFTER_YOK)
        return bulunan
    guncel = OfficialBook.objects.get(pk=defter.pk)
    if guncel.kind != BookKind.KARAR_DEFTERI:
        raise ValueError(DEFTER_TURU_GECERSIZ)
    if guncel.status == BookStatus.IPTAL:
        raise ValueError(DEFTER_IPTAL_EDILMIS)
    return guncel


def _sira_nosunu_dogrula(
    defter: OfficialBook, decision_no: int, page_no: int, *, haric: int = 0
) -> int:
    """Sıra no kullanılabilir mi (sert)? Defterin bu yazımdan önceki sıradaki numarasını döner;
    `haric` yeri düzeltilen kararın kendisidir."""
    no = _tam_sayi(decision_no, 1, SIRA_NO_GECERSIZ)
    _tam_sayi(page_no, 1, SIRA_NO_GECERSIZ)
    son = defter.last_no_before_program
    if son is not None and no <= son:
        raise ValueError(SIRA_NO_PROGRAMDAN_ONCE.format(no=no, son=son))
    if BoardDecision.objects.filter(book=defter, decision_no=no).exclude(pk=haric).exists():
        raise ValueError(SIRA_NO_KULLANILDI.format(no=no))
    return defterler.siradaki_karar_no(defter)


def _uyum_donemi(donem: OabTerm) -> OabTerm:
    """Sıra ve metin uyarılarının, yer düzeltmesinin dönemi: kapanmış dönemin kararında açık dönem (modül
    başlığı)."""
    if not donem.donem_kapali:
        return donem
    acik = defterler.acik_donem()
    if acik is None:
        raise DonemKapali
    return acik


def _defter_uyarilari(
    karar: BoardDecision,
    defter: OfficialBook,
    *,
    no: int,
    beklenen: int,
    gerekce: uyum.Gerekce | None,
) -> None:
    """Defterin noter tasdiki (md. 23/2), sıra no'nun sırası ve girilmemiş metin (akış satırları; sakat
    kararda metin tutulmaz); hepsi uyarı + gerekçe."""

    def sira() -> None:
        if no == beklenen:
            return
        yon = "atlıyor" if no > beklenen else "geri gidiyor"
        uyum.akis_sapmasi(
            SIRA_AKISI,
            SIRA_ATLIYOR.format(no=no, beklenen=beklenen, yon=yon),
            donem=_uyum_donemi(karar.meeting.term),
            konu=karar,
            gerekce=gerekce,
        )

    def metin() -> None:
        if karar.status == DecisionStatus.DEFTERDE_SAKAT or karar.text:
            return
        uyum.akis_sapmasi(
            METINSIZ_AKISI,
            METINSIZ_KARAR,
            donem=_uyum_donemi(karar.meeting.term),
            konu=karar,
            gerekce=gerekce,
        )

    uyum.uyarilari_topla(lambda: defterler.tasdiki_denetle(defter, gerekce=gerekce), sira, metin)


@contextmanager
def _etiketli(etiket: str) -> Iterator[None]:
    """Kapanmış döneme beyaz listedeki yazmanın etiketi (`KAPALI_DONEM`); açık dönemde etiketsiz."""
    if not etiket:
        yield
        return
    with denetim_izi.etiketle(etiket):
        yield


@transaction.atomic
def deftere_isle(
    karar: BoardDecision,
    *,
    decision_no: int,
    page_no: int,
    defter: OfficialBook | None = None,
    gerekce: uyum.Gerekce | None = None,
) -> BoardDecision:
    """`KABUL_EDILDI → DEFTERE_ISLENDI` (modül başlığı "Deftere işleme")."""
    yazma_kapisi()
    app_password.require_password_set()
    guncel = _guncel(karar)
    donem = guncel.meeting.term
    rol_izinleri.yetki_oturum(
        rol_izinleri.Eylem.ISARET_KARAR_DEFTERE_ISLENDI, KararKaydi(donem.donem_kapali)
    )
    etiket = donem_kilidi.yazma_denetimi(donem, beyaz_liste=True)
    if guncel.status != DecisionStatus.KABUL_EDILDI:
        raise ValueError(YALNIZ_KABUL_ISLENIR)
    kitap = _karar_defteri(defter)
    beklenen = _sira_nosunu_dogrula(kitap, decision_no, page_no)
    _defter_uyarilari(guncel, kitap, no=decision_no, beklenen=beklenen, gerekce=gerekce)
    with _etiketli(etiket):
        return _yaz(
            guncel,
            {
                "book": kitap,
                "decision_no": decision_no,
                "page_no": page_no,
                "entered_by_id": iz.hesap_zorunlu(),
                "entered_at": timezone.now(),
                "status": DecisionStatus.DEFTERE_ISLENDI,
            },
        )


def _sirasi_duzelenleri_kapat(defterler_pk: set[int | None]) -> None:
    """Yer düzeltmesinden sonra sıra no'su artık kendinden önceki numarayı izleyen kararların açık sıra
    uyarıları kapanır (yanlış numara öteki kararlarda da uyarı doğurmuştu)."""
    kararlar = BoardDecision.objects.filter(book__in=defterler_pk, decision_no__isnull=False)
    onceki: tuple[int | None, int] = (None, 0)
    for karar in kararlar.select_related("book").order_by("book_id", "decision_no"):
        no = int(karar.decision_no or 0)
        if onceki[0] != karar.book_id:
            son = 0 if karar.book is None else karar.book.last_no_before_program
            onceki = (karar.book_id, int(son or 0))
        if no == onceki[1] + 1:
            for satir in uyum.acik_satirlar(SIRA_AKISI, konu=karar):
                if not satir.term.donem_kapali:
                    uyum.acik_satiri_kapat(SIRA_AKISI, donem=satir.term, konu=karar)
        onceki = (karar.book_id, no)


@transaction.atomic
def defter_yerini_duzelt(
    karar: BoardDecision,
    *,
    decision_no: int,
    page_no: int,
    defter: OfficialBook | None = None,
    gerekce: uyum.Gerekce | None = None,
) -> BoardDecision:
    """Defterde yazılı kararın programa yanlış yazılmış defterini, sıra no'sunu ve sayfasını düzeltir
    (`GUNCELLE`; modül başlığı "Defterdeki yerin düzeltilmesi"); defter verilmezse aynı defterdir. Kararın
    açık sıra uyarısı kapanır, gerekçe düzeltmenin satırındadır."""
    yazma_kapisi()
    app_password.require_password_set()
    guncel = _guncel(karar)
    donem = guncel.meeting.term
    rol_izinleri.yetki_oturum(
        rol_izinleri.Eylem.ISARET_KARAR_DEFTERE_ISLENDI, KararKaydi(donem.donem_kapali)
    )
    etiket = donem_kilidi.yazma_denetimi(donem, beyaz_liste=True)
    if guncel.status not in DEFTERDEKI_KARAR_DURUMLARI:
        raise ValueError(YER_YALNIZ_DEFTERDEKI)
    kitap = _karar_defteri(guncel.book if defter is None else defter)
    _sira_nosunu_dogrula(kitap, decision_no, page_no, haric=guncel.pk)
    if (guncel.book_id, guncel.decision_no, guncel.page_no) == (kitap.pk, decision_no, page_no):
        return guncel
    uyum_donemi = _uyum_donemi(donem)
    mesaj = YER_DUZELTME.format(
        eski_no=guncel.decision_no, eski_sayfa=guncel.page_no, no=decision_no, sayfa=page_no
    )
    if kitap.pk != guncel.book_id:
        mesaj = f"{mesaj} {YER_BASKA_DEFTERDE}"
    defter_kimlikleri = {kitap.pk, guncel.book_id}
    uyum.uyarilari_topla(
        lambda: defterler.tasdiki_denetle(kitap, gerekce=gerekce),
        lambda: uyum.duzeltme_kaydi(
            YER_DUZELTME_AKISI, mesaj, donem=uyum_donemi, konu=guncel, gerekce=gerekce
        ),
    )
    uyum.acik_satiri_kapat(SIRA_AKISI, donem=uyum_donemi, konu=guncel)
    with _etiketli(etiket):
        guncel = _yaz(guncel, {"book": kitap, "decision_no": decision_no, "page_no": page_no})
    _sirasi_duzelenleri_kapat(defter_kimlikleri)
    return guncel


# ---------------------------------------------------------------------------
# Defterde sakat karar
# ---------------------------------------------------------------------------
def _sakatligi(toplanti: BoardMeeting, votes_for: int) -> str:
    """Kararda eksik olan yeter sayı; eksik yoksa ret (modül başlığı "Sakat karar")."""
    if toplanti.status == MeetingStatus.YETER_SAYI_YOK:
        return "toplantı yeter sayısı"
    if toplanti.status != MeetingStatus.YAPILDI:
        raise ValueError(SAKAT_TOPLANTISI)
    if votes_for >= _karar_yeter_sayisi(toplanti):
        raise ValueError(SAKAT_DEGIL)
    return "karar yeter sayısı"


@transaction.atomic
def sakat_karar_gir(
    toplanti: BoardMeeting,
    *,
    decision_no: int,
    page_no: int,
    votes_for: int,
    votes_against: int,
    aciklama: str,
    kind: str = DecisionKind.OLAGAN,
    defter: OfficialBook | None = None,
    gerekce: uyum.Gerekce | None = None,
) -> BoardDecision:
    """Defterde fiilen yazılı sakat karar (`DEFTERDE_SAKAT`, `OLUSTUR`; modül başlığı "Sakat karar").
    `aciklama` sakatlığın, `gerekce` defterin tasdik ve sıra uyarılarının gerekçesidir."""
    yazma_kapisi()
    app_password.require_password_set()
    guncel = BoardMeeting.objects.select_related("term__rule_package").get(pk=toplanti.pk)
    # Kapı kayıtsız sorulur: kapanmış dönemi rol yetkisizliği değil dönem kilidi bildirir.
    rol_izinleri.yetki_oturum(rol_izinleri.Eylem.KARAR_DEFTERDE_SAKAT)
    donem_kilidi.yazma_denetimi(guncel.term)
    if guncel.organ != OrganType.YONETIM_KURULU:
        raise ValueError(YALNIZ_YK)
    if kind not in DecisionKind.values:
        raise ValueError(kurullar.KARAR_TURU_GECERSIZ)
    neden = aciklama.strip()
    if not neden:
        raise ValueError(SAKAT_ACIKLAMASI_GEREKLI)
    eksik = _sakatligi(guncel, _tam_sayi(votes_for, 0, OY_GECERSIZ))
    _oylari_dogrula(guncel, votes_for, votes_against)
    kitap = _karar_defteri(defter)
    beklenen = _sira_nosunu_dogrula(kitap, decision_no, page_no)
    hesap = iz.hesap_zorunlu()
    karar = BoardDecision.objects.create(
        meeting=guncel,
        kind=kind,
        votes_for=votes_for,
        votes_against=votes_against,
        status=DecisionStatus.DEFTERDE_SAKAT,
        book=kitap,
        decision_no=decision_no,
        page_no=page_no,
        decision_date=kurullar.toplanti_gunu(guncel),
        entered_by_id=hesap,
        entered_at=timezone.now(),
        created_by_id=hesap,
        updated_by_id=hesap,
    )
    denetim_izi.degisiklik(karar, onceki=None)
    uyum.akis_sapmasi(
        SAKAT_AKISI,
        SAKAT_KARAR.format(eksik=eksik),
        donem=guncel.term,
        konu=karar,
        gerekce=uyum.Gerekce(metin=neden),
    )
    _defter_uyarilari(karar, kitap, no=decision_no, beklenen=beklenen, gerekce=gerekce)
    return karar


# ---------------------------------------------------------------------------
# Sayfa fotoğrafı
# ---------------------------------------------------------------------------
@transaction.atomic
def sayfa_fotografi_ekle(karar: BoardDecision, icerik: bytes, *, dosya_adi: str) -> Attachment:
    """Defterde yazılı kararın sayfasının fotoğrafı (isteğe bağlı; "deftere işlendi" işaretinin alanıdır,
    kapanmış dönemde de eklenir). Yeni fotoğraf eskisinin yerine geçer; eski dosya silinmez, kararın eki
    olarak kalır (altın kural 4)."""
    app_password.require_password_set()
    guncel = _guncel(karar)
    donem = guncel.meeting.term
    rol_izinleri.yetki_oturum(
        rol_izinleri.Eylem.ISARET_KARAR_DEFTERE_ISLENDI, KararKaydi(donem.donem_kapali)
    )
    etiket = donem_kilidi.yazma_denetimi(donem, beyaz_liste=True)
    if guncel.status not in DEFTERDEKI_KARAR_DURUMLARI:
        raise ValueError(FOTOGRAF_YALNIZ_DEFTERDEKI)
    with _etiketli(etiket):
        ek = dosya_deposu.yaz(
            icerik,
            original_name=dosya_adi,
            sensitivity=AttachmentSensitivity.NORMAL,
            owner=guncel,
            yazar=yazar(),
            kisi_listesi=False,
        )
        _yaz(guncel, {"page_photo": ek})
    return ek
