"""Mevzuat atıf kilidi: depodaki her "md. X/Y-z" `docs/mevzuat/` metninde karşılığını bulur.

Denetçi `scripts/mevzuat/mevzuat_atif.py`'dir (yazarın mevzuat deposundan aynen; ayarı
`mevzuat_proje.py`). Kural paketinin atıf kilidi AYRIDIR ve paket için esastır
(`backend/apps/oab/tests/kurallar/atif_ortak.py`, `test_kural_paketi.py`); bu test onun görmediği
serbest metni denetler: evrak kurucuları, şablonlar, ön yüz, kılavuz, kod yorumları, plan ve tasarım.
İş bölümü ve kalan UYARI'ların gerekçesi: `docs/mevzuat/BENIOKU.md` §9.

Backend imajında git yoktur: git'siz ortamda dizin yürünür (`_belgeler`), kapsam aynıdır.
"""

from __future__ import annotations

import ast
import functools
import html
import importlib
import re
import shutil
import sys
from pathlib import Path
from typing import Any

import pytest

KOK = Path(__file__).resolve().parents[2]
KORPUS = KOK / "docs" / "mevzuat"
sys.path.insert(0, str(KOK / "scripts" / "mevzuat"))

MA: Any = importlib.import_module("mevzuat_atif")
KT: Any = importlib.import_module("mevzuat_kutugu")

#: Programın kendisi: buradaki atıfı kullanıcı görür ya da yazdırır; adı eksik atıf da kalamaz.
PROGRAM = ("backend/", "frontend/src/", "desktop/", "packaging/")
_BAGLANTI = re.compile(r"\[([^\[\]]*)\]\((?:[^()\s]*/)?mevzuat/([a-z0-9-]+\.md)#([a-z0-9-]+)\)")
_ALINTI = re.compile(r'<Mevzuat kaynak="([^"]+)">(.*?)</Mevzuat>', re.DOTALL)


def _goreli(yol: str) -> str:
    return Path(yol).resolve().relative_to(KOK).as_posix()


@functools.cache
def _belgeler() -> tuple[str, ...]:
    """Taranacak dosyalar: git varsa izlenen ve yeni dosyalar, yoksa dizin yürüyüşü."""
    izlenen = tuple(MA._git_belgeleri(None)) if shutil.which("git") else ()
    return izlenen or tuple(y for y in MA.belgeler([str(KOK)]) if MA._kapsamda(_goreli(y)))


@functools.cache
def _sonuclar() -> tuple[dict[str, Any], ...]:
    return tuple(MA.denetle(y) for y in _belgeler())


def _bulgular(duzey: str, onek: tuple[str, ...] = ("",)) -> list[str]:
    return [
        f"{r['yol']}: md. {b['atif']} — {b['ileti']} … {b['baglam']}"
        for r in _sonuclar()
        if r["yol"].startswith(onek)
        for b in r["bulgu"]
        if b["duzey"] == duzey
    ]


def _test_dosyasi(satir: str) -> bool:
    yol = satir.split(": ", 1)[0]
    return "/tests/" in yol or ".test." in yol


def test_kapsam_bos_degil() -> None:
    """Nöbetçi: tarama gerçekten çalıştı (boş liste bütün testleri yeşil yapardı)."""
    yollar = {r["yol"] for r in _sonuclar()}
    assert "backend/apps/oab/services/genel_kurul_evraki.py" in yollar
    assert "docs/tasarim/2026-10-31-genel-tasarim.md" in yollar
    assert any(y.startswith("frontend/src/modules/kilavuz/bolumler/") for y in yollar)
    assert sum(r["tamam"] for r in _sonuclar()) > 3000


def test_atif_hatasi_yok() -> None:
    """Hiçbir belgede hükümde karşılığı olmayan atıf yok. Düşerse atıf hükme bakılarak düzeltilir;
    susturmak için `mevzuat_proje.py`'ye VARSAYILAN ya da ISTISNA eklenmez."""
    hatalar = _bulgular("HATA")
    assert not hatalar, "\n".join(hatalar)


def test_programda_belirsiz_atif_yok() -> None:
    """Program kodunda ve ekranda mevzuatı belirsiz ya da korpusta sınanamayan atıf yok: OAB
    Yönetmeliği dışındaki hüküm adıyla yazılır ("BSG Yön. md. 9/2-c")."""
    uyarilar = [u for u in _bulgular("UYARI", PROGRAM) if not _test_dosyasi(u)]
    assert not uyarilar, "\n".join(uyarilar)


@pytest.mark.parametrize(
    ("metin", "duzey"),
    [
        ("Yeter sayı (§ 9/2).", None),
        ("Yeter sayı (§ 9/19).", "HATA"),
        ("Divan (§ 10/1-z).", "HATA"),
        ("OAB Yön. § 99", "HATA"),
        ("RYUE § 18/99", "HATA"),
        ("KVKK § 5/2-ç", None),
        ("KVKK § 5/2-y", "HATA"),
    ],
)
@pytest.mark.parametrize("uzanti", [".py", ".tsx", ".md"])
def test_kasitli_hatali_atif_yakalanir(
    metin: str, duzey: str | None, uzanti: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Kilit gerçekten kilitliyor: uydurma belgede yanlış atıf HATA verir, doğru atıf vermez. Örnekler
    "§" ile yazılır, "md." çalışma anında konur; yoksa denetçi bu dosyanın kendisini yakalar."""
    monkeypatch.setattr(
        MA, "PROJE", str(tmp_path)
    )  # Windows'ta geçici dizin başka sürücüde olabilir
    belge = tmp_path / f"uydurma{uzanti}"
    kalip = {".py": '"""{}"""\n', ".tsx": "export const A = <p>{}</p>;\n", ".md": "{}\n"}[uzanti]
    belge.write_text(kalip.format(metin.replace("§", "md.")), encoding="utf-8")
    sonuc = MA.denetle(str(belge))
    assert sonuc["sayi"] == 1
    assert [b["duzey"] for b in sonuc["bulgu"]] == ([] if duzey is None else [duzey])


def _baglanti_kusuru(etiket: str, dosya: str, capa: str) -> str | None:
    yol = KORPUS / dosya
    if not yol.is_file():
        return "dosya yok"
    if f'<a id="{capa}"></a>' not in yol.read_text(encoding="utf-8"):
        return "çapa yok"
    madde = re.fullmatch(r"(gecici-)?madde-(\d+)", capa)
    # Etiket tek bir "md. X/Y-z" ise çapayla ve hükümle karşılaştırılır; bileşik etikette yalnız çapa.
    atif = re.fullmatch(r"(?:.*\s)?md\. (\d+)(?:/(\d+))?(?:-([a-zçğıöşü]))?", etiket)
    if madde is None or atif is None:
        return None
    if atif[1] != madde[2]:
        return f"etiket md. {atif[1]}, çapa {capa}"
    no = ("Geçici " if madde[1] else "") + atif[1]
    durum, ileti = MA.sina(dosya, no, int(atif[2]) if atif[2] else None, atif[3])
    return None if durum == "TAMAM" else str(ileti)


def test_mevzuat_baglantilari_hukme_gider() -> None:
    """Belgelerdeki `[…](…mevzuat/x.md#madde-N)` bağlantısının dosyası ve çapası vardır, etiketteki
    madde çapanınkidir. Denetçi bağlantının hedefini okumaz, bu denetim onu tamamlar."""
    kusurlar: list[str] = []
    sayi = 0
    for belge in _belgeler():
        if not belge.endswith(".md"):
            continue
        for etiket, dosya, capa in _BAGLANTI.findall(Path(belge).read_text(encoding="utf-8")):
            sayi += 1
            if kusur := _baglanti_kusuru(etiket, dosya, capa):
                kusurlar.append(f"{_goreli(belge)}: [{etiket}] → {dosya}#{capa}: {kusur}")
    assert sayi > 500
    assert not kusurlar, "\n".join(kusurlar)


def test_baglanti_kusuru_yakalanir() -> None:
    oab = "meb-okul-aile-birligi-yonetmeligi.md"
    assert _baglanti_kusuru("md. 9/2", oab, "madde-9") is None
    assert _baglanti_kusuru("md. 9/2", oab, "madde-10") is not None
    olmayan_fikra = 19  # düz yazılsaydı denetçi bu dosyayı yakalardı
    assert _baglanti_kusuru(f"md. 9/{olmayan_fikra}", oab, "madde-9") is not None
    assert _baglanti_kusuru("md. 9", oab, "madde-99") == "çapa yok"
    assert _baglanti_kusuru("md. 9", "olmayan.md", "madde-9") == "dosya yok"


def _sade(metin: str) -> str:
    """Karşılaştırma biçimi: değişiklik şerhi, etiket, boşluk ve noktalama atılır."""
    metin = re.sub(r"\((?:Ek|Değişik|Mülga)[^)]*\)", "", metin)
    metin = re.sub(r'\{"\s*"\}|<[^>]+>', " ", metin)
    metin = html.unescape(metin).replace("İ", "i").replace("I", "ı").lower()
    return re.sub(r"[\W_]+", "", metin)


def test_kilavuz_alintilari_hukumle_birebir() -> None:
    """Kılavuzdaki `<Mevzuat>` kutularının metni, kaynağında yazılı maddede birebir geçer. Ön yüz
    testi (`KilavuzPage.test.tsx`) kutuyu kendi kopyasıyla karşılaştırır; hükme bağ buradadır."""
    kusurlar: list[str] = []
    sayi = 0
    for yol in sorted((KOK / "frontend" / "src" / "modules" / "kilavuz").rglob("*.tsx")):
        if ".test." in yol.name:
            continue
        for kaynak, govde in _ALINTI.findall(yol.read_text(encoding="utf-8")):
            sayi += 1
            atiflar = list(MA.atiflar([kaynak]))
            assert len(atiflar) == 1, kaynak
            mevzuat = MA.yukle(atiflar[0]["kaynak"] or KT.varsayilan(_goreli(str(yol))))
            hukum = _sade(mevzuat.maddeler[atiflar[0]["madde"]])
            for parca in re.split(r"\(…\)|\[…\]|…", govde):
                if _sade(parca) not in hukum:
                    kusurlar.append(f"{yol.name} [{kaynak}]: {parca.strip()}")
    assert sayi >= 14
    assert not kusurlar, "\n".join(kusurlar)


def _kisa_adlar() -> dict[str, str]:
    """`erisim._KISA_ADLAR` kaynaktan okunur: içe aktarmak Django'yu bu sürece yüklerdi, üstelik
    kapı bu testleri backend'i yola koymadan koşar (`gates.sh`, "desktop + packaging: pytest")."""
    kaynak = (KOK / "backend/apps/oab/kurallar/erisim.py").read_text(encoding="utf-8")
    for dugum in ast.parse(kaynak).body:
        if isinstance(dugum, ast.AnnAssign) and ast.unparse(dugum.target) == "_KISA_ADLAR":
            assert dugum.value is not None
            return dict(ast.literal_eval(dugum.value))
    raise AssertionError("erisim.py içinde _KISA_ADLAR bulunamadı")


def test_kisa_adlar_kural_paketiyle_ayni() -> None:
    """Kural paketinin bastığı kısa ad (`erisim._KISA_ADLAR`) denetçide aynı metne gider: biri
    değişir öteki kalırsa ekrandaki atıf yanlış mevzuatta sınanırdı."""
    kisa_adlar = _kisa_adlar()
    assert len(kisa_adlar) >= 13
    for dosya, kisa in kisa_adlar.items():
        assert (KORPUS / dosya).is_file(), dosya
        if kisa in KT.KISALTMA:
            assert KT.KISALTMA[kisa] == dosya, kisa
    assert KT.varsayilan("backend/apps/oab/services/genel_kurul.py") == next(
        d for d, k in kisa_adlar.items() if not k
    )
