"""Bağış, gelir, makbuz ve defter kuralları (`ml`, tasarım §6.4.5, §10.3; plan F3 §3).

Kurallar `r3`'le pakete girdi (F3a-1). Burada yalnız paketin bu gruptaki sözleşmesi sınanır: koşulsuzluk,
eksik verinin karşılığı ve ekrana çıkan metin. Davranış testleri (`kural_davranis`) servisleriyle gelir:
kasa ve bağış F3b'de, koçan ve defter F3c'de. İşaretsiz test davranış testi yerine sayılmaz (D6).
"""

from __future__ import annotations

import pytest

from apps.oab.kurallar import atifli_metin, denetle
from apps.oab.models import BookCertifier


@pytest.mark.parametrize(
    "kid",
    [
        "bagis.kayit_doneminde_toplanmaz",
        "bagis.ayni_teslim",
        "gelir.bankada_toplanir",
        "makbuz.muhur_ve_karar_kaydi",
    ],
)
def test_girilmemis_veri_eksiktir_gerekce_istemez(kid: str) -> None:
    """Altın kural 3: henüz girilmemiş veri "eksik"tir; gerekçe yalnız bilinçli sapmada istenir."""
    assert denetle(kid)["durum"] == "eksik"


@pytest.mark.parametrize("kid", ["bagis.sartli_amac", "makbuz.seri_cilt_sira_tekil"])
def test_hesap_butunlugu_kurallari_sert_doner(kid: str) -> None:
    assert denetle(kid, False)["durum"] == "sert"
    assert denetle(kid, True)["durum"] == "uygun"


def test_defter_tasdiki_makam_enumuyla_denetlenir() -> None:
    """md. 23/2: karar defteri dışındaki defteri il/ilçe millî eğitim müdürlüğü tasdik eder. Gözlenen değer
    `OfficialBook.certified_by`'dır; girilmemiş tasdik baştan sapmadır (karar defteri kuralı gibi)."""
    kid = "defter.mem_tasdiki"
    assert denetle(kid, BookCertifier.IL_ILCE_MEM.value)["durum"] == "uygun"
    assert denetle(kid, BookCertifier.NOTER.value)["durum"] == "uyari"
    eksik = denetle(kid)
    assert eksik["durum"] == "uyari"
    assert atifli_metin(eksik).endswith("(md. 23/2).")


def test_diploma_kolu_talep_ve_karsilik_yasagi_der() -> None:
    """Genelge 2011/40 bağış talebini ve karşılığı yasaklar; metin o dönemdeki her bağışı yasak saymaz
    (plan F3 §3.2, §9 S7)."""
    mesaj = denetle("bagis.kayit_doneminde_toplanmaz", False)["mesaj"]
    assert "diploma verilirken bağış talep edilemez" in mesaj
    assert "karşılığında birlik hesabına para yatırılamaz" in mesaj
    # Diploma kolunun dayanağı md. 15/2 değil Genelgedir: atıfta ikisi de basılır.
    sonuc = denetle("bagis.kayit_doneminde_toplanmaz", False)
    assert atifli_metin(sonuc).endswith("(md. 15/2; G.2011/40 (1-2)).")
