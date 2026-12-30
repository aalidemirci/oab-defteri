"""Kantin arz bedeli, pay dağılımı ve kira kuralları (`pd`, tasarım §6.4.7, §10.3; plan F3 §3).

Kurallar `r1` ve `r3`'le pakettedir. Burada yalnız paketin sözleşmesi sınanır: koşul, yürürlük ve olay
günü. Davranış testleri (`kural_davranis`) kira takvimi ve pay hesabıyla F3d'de gelir; işaretsiz test
davranış testi yerine sayılmaz (D6).
"""

from __future__ import annotations

from datetime import date
from types import SimpleNamespace
from typing import Any

import pytest

from apps.oab.kurallar import OlayTarihiGerekli, denetle, kural
from apps.oab.kurallar.erisim import DENETLENMEDI_NOTU
from apps.oab.tests.kurallar import paket_ortak
from apps.okul.models import CanteenMode

KIRA = {"okul.kantin": CanteenMode.KIRAYA_VERILIYOR.value}


def _donem() -> Any:
    return SimpleNamespace(rule_package=SimpleNamespace(content=paket_ortak.EN_YENI))


def test_kdv_istisnasi_yalniz_kiraya_verilen_kantinde() -> None:
    kid = "kantin.kdv_istisnasi"
    assert denetle(kid, False, okul=KIRA)["durum"] == "sert"
    assert denetle(kid, True, okul=KIRA)["durum"] == "uygun"
    isletme = {"okul.kantin": CanteenMode.BIRLIKCE_ISLETILIYOR.value}
    sonuc = denetle(kid, False, okul=isletme)
    assert (sonuc["durum"], sonuc["mesaj"]) == ("uygun", "")


def test_ay_sayisi_imza_gunune_bakar() -> None:
    """DOĞRULANMADI-16: 01.12.2023'ten önce imzalanan sözleşmenin ay sayısı denetlenmez; dönem kuralı
    imza günü verilmeden işlem anıyla hesaplanmaz."""
    kid = "kira.ay_sayisi"
    once = denetle(kid, 10, donem=_donem(), olaylar={"imza_gunu": date(2023, 11, 30)})
    assert (once["durum"], once["mesaj"]) == ("denetlenmedi", DENETLENMEDI_NOTU)
    sonra = denetle(kid, 10, donem=_donem(), olaylar={"imza_gunu": date(2023, 12, 1)})
    assert sonra["durum"] == "uyari" and "10 ay üzerinden" in sonra["mesaj"]
    with pytest.raises(OlayTarihiGerekli):
        denetle(kid, 10, donem=_donem())


@pytest.mark.parametrize(
    ("kid", "gun"),
    [
        ("kira.odeme_gunleri", 20),
        ("arz_bedeli.sozlesme_vade_gunu", 11),
        ("arz_bedeli.yonetmelik_vade_gunu", 21),
    ],
)
def test_vade_metni_odeme_yapildigini_varsaymaz(kid: str, gun: int) -> None:
    """Ödenmemiş taksitte gözlenen değer bugündür (plan F3 §3.3): "ödendi" demek yanlış bilgi olurdu."""
    sonuc = denetle(kid, gun, okul=KIRA)
    assert sonuc["durum"] == "uyari"
    assert "görünmüyor" in sonuc["mesaj"] and "{" not in sonuc["mesaj"]


def test_kdv_istisnasi_yayim_gununde_baslar() -> None:
    """7103 sayılı Kanun 27.03.2018'de yayımlandı, 30. maddesi o gün yürürlüğe girdi (7103 sayılı Kanun md. 93/1-g)."""
    kid = "kantin.kdv_istisnasi"
    assert denetle(kid, False, tarih=date(2018, 3, 26), okul=KIRA)["durum"] == "denetlenmedi"
    assert denetle(kid, False, tarih=date(2018, 3, 27), okul=KIRA)["durum"] == "sert"


def test_ceyrek_yilda_dort_doneme_boler() -> None:
    assert 12 / kural("arz_bedeli.donem_ay") == 4
