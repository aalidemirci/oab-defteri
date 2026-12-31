"""Mevzuat atıf denetçisinin OAB Defteri'ne özel ayarları.

Aynı klasördeki `mevzuat_atif.py`, `mevzuat_kutugu.py`, `mevzuat_esitle.py` ve `mevzuat_adlari.json`
yazarın mevzuat deposundan (`evrakmotoru/arac`) AYNEN alınır, burada değiştirilmez; projeye özel her
şey bu dosyadadır. Kullanım ve kurallar: `docs/mevzuat/BENIOKU.md` §9.
"""

import os

KOK = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
MEVZUAT = os.path.join(KOK, "docs", "mevzuat")
UZANTI = (".py", ".ts", ".tsx", ".html", ".md", ".json", ".txt", ".yml", ".sh")
#: `docs/kesif/` tarihî kayıttır (envanter, denetim, soru turları): geriye dönük yazılmaz. Ötekiler
#: çekirdeğin kendisi ve git'in izlemediği üretim çıktılarıdır (test, git'siz konteynerde dizini gezer).
ATLA = (
    "docs/kesif/",
    "scripts/mevzuat/",
    "dist",
    "build",
    "coverage",
    "htmlcov",
    ".venv",
    ".mypy_cache",
    ".pytest_cache",
    ".ruff_cache",
    ".ornek-evrak",
    "deneme-verisi",
)

OAB = "meb-okul-aile-birligi-yonetmeligi.md"
RYUE = "resmi-yazismalarda-uygulanacak-usul-ve-esaslar-hakkinda-yonetmelik.md"
BSG = "meb-bilgi-ve-sistem-guvenligi-yonergesi.md"
SERVIS_UE = "okul-servisi-calistirma-usul-esaslari.md"
KANTIN_HIJYEN = "okul-kantinlerine-dair-ozel-hijyen-kurallari-yonetmeligi.md"
KDVK = "3065-katma-deger-vergisi-kanunu.md"
OOEIKY = "meb-okul-oncesi-egitim-ve-ilkogretim-kurumlari-yonetmeligi.md"

#: Genel tasarım §6.4 ve `apps/oab/kurallar/erisim.py` `_KISA_ADLAR` ile aynı kısaltmalar.
KISALTMA = {
    "RYUE": RYUE,
    "BSG": BSG,
    "BSG Yön.": BSG,
    "BSG Yönergesi": BSG,
    "{YONERGE}": BSG,  # kılavuz bölümlerinin sabiti (HesaplarVeOturum.tsx)
    "Usul ve Esaslar": SERVIS_UE,  # E04 metninde Servis Usul ve Esasları'nın kısa adı
    "OSAY": "okul-servis-araclari-yonetmeligi.md",
    "RPD": "meb-rehberlik-ve-psikolojik-danisma-hizmetleri-yonetmeligi.md",
    "DAHY": "devlet-arsiv-hizmetleri-hakkinda-yonetmelik.md",
    "GVK": "193-gelir-vergisi-kanunu.md",
    "KDVK": KDVK,
    "KDV Kanunu": KDVK,
    "Okul Kantinlerine Dair Özel Hijyen Kuralları Yön.": KANTIN_HIJYEN,
    "Okul Öncesi ve İlköğretim Kurumları Yön.": OOEIKY,
    # Korpusta metni olmayanlar: atıf tanınır, UYARI olur, sınanamaz.
    "6183": "6183-amme-alacaklarinin-tahsil-usulu-hakkinda-kanun.md",
    "7103 sayılı Kanun": "7103-vergi-kanunlari-degisikligi-kanunu.md",
}

#: Yönetmeliğin ekleri ayrı metindir; "EK-2 md. 7" sözleşmenin maddesidir, Yönetmeliğin değil.
IC = ("EK-1", "EK-2", "EK-3")

#: Adsız "md. 9/2" hangi mevzuattır. Projede OAB Yönetmeliği kısaltmasız yazılır (genel tasarım §6.4);
#: evrakın resmî yazı çizim katmanında tek mevzuat Resmî Yazışma Yönetmeliğidir. İlk eşleşen geçerlidir.
VARSAYILAN = [
    ("backend/shared/", RYUE),
    ("backend/templates/documents/evrak.html", RYUE),
    ("", OAB),
]

ISTISNA = [
    (
        "kurallar/paketler/OAB-2023.12.r3.json",
        OAB,
        {"93"},
        "değişiklik notundaki md. 93/1-g, aynı cümlede anılan 7103 sayılı Kanunundur; paket yayımlandı, "
        "metni değiştirilemez",
    ),
]

_KURUM_ICI = "madde metni kanonikle aynı; kanonik nüshanın notları kurum içi bilgi taşıdığı için açık depoya alınmaz"
YEREL = {
    "193-gelir-vergisi-kanunu.md": "kanonikte yok; kısmi (md. 89, 94), mevzuat.gov.tr 31.10.2026",
    "2886-devlet-ihale-kanunu.md": "kanonikte yok; kısmi (md. 51, 75, 83, 84), mevzuat.gov.tr 31.10.2026",
    "3065-katma-deger-vergisi-kanunu.md": "kanonikte yok; kısmi (md. 17/4-d), mevzuat.gov.tr 31.10.2026",
    "meb-okul-aile-birligi-yonetmeligi-ek-1-bagis-alindi-belgesi.md": "kanonikte yok; mevzuat.gov.tr ek dosyası",
    "meb-okul-aile-birligi-yonetmeligi-ek-2-kantin-kiralama-sozlesmesi.md": _KURUM_ICI,
    "okul-aile-birligi-yonetmeligi-degisikligi-genelgesi-2024-35.md": _KURUM_ICI,
    "okul-servis-araclari-yonetmeligi.md": _KURUM_ICI,
    "okul-kantinlerinde-gida-ve-hijyen-denetimi-genelgesi-2020-8.md": "metin kanonikle aynı; yayımlanmış kural "
    "paketinin bağlandığı bolum-a-1-a/b/c çapaları kanonikte yok",
    "meb-okul-oncesi-egitim-ve-ilkogretim-kurumlari-yonetmeligi.md": "kanonik nüsha yalnız md. 78'i içerir; kural "
    "paketinin dayandığı md. 57 mevzuat.gov.tr'den 31.10.2026'da alındı",
}
