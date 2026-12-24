"""Yönetim kurulu toplantısının ve gelen-giden evrakın belgeleri: E15, E16, E23, E65 (tasarım §9.5-9.6;
plan F3 §4.1, F3a-4a).

İçerik modeli burada bir kez kurulur; kayıt, dosya ve basım kuralları öteki evrakınkidir
(`gorev_evraki`, `genel_kurul_evraki` modül başlıkları). Uyarı kutusu belgeye basılmaz: basım uyarıları
üretimin yanıtındadır. Sabit metinler sözlüktedir (sözlük §1 "Yönetim kurulu evrakı (F3)").

E15 — YÖNETİM KURULU TOPLANTI GÜNDEMİ VE KARAR TASLAĞI (GNL-OAB-FR-007; md. 13/3, 13/5, 13/6, 18/1). Konu
toplantıdır; planlanmış toplantıda gündem olarak da basılır (katılım ve sonuç hücreleri boş). Karar
taslağıdır: taslak ibaresi ve KDT, "deftere işlendi" işaretinden sonra da kalkmaz. Karar defteri sıra
no'su yalnız deftere işlenmiş kararda basılır. Yeter sayısı sağlanamayan toplantıda karar bölümü yerine
"toplantı yapılamadı" satırı vardır (U17); reddedilen karar "alınmadı"dır (kabul oyu karar yeter sayısının
altındaysa karar kabul edilemez, `kararlar.karar_sonucu_yaz`). Harcama kararında bütçe kalemi ve alım
komisyonu üyeleri "………"dır (model F4'tedir). İptal edilen karar basılmaz; defterdeki sakat karar
taslak metni olmadığından basılmaz, uyarısı yanıttadır. Üyenin görevi toplantıdaki görevidir
(`kurullar.toplantidaki_gorev`); bilinmiyorsa "………" basılır, uyarısı yanıttadır. İmza: toplantıya katılan
üyeler.

E16 — YÖNETİM KURULU TOPLANTI VE KATILIM İZLEME ÇİZELGESİ (GNL-OAB-FR-008; md. 7/2, 12/3, 13/3, 13/6,
13/8). Konu birlik dönemidir. Satırlar gerçek toplantılardandır (ay iskeleti yoktur). A. Toplantılar ·
B. Üyelerin katılımı (satır kişi, sütun toplantı; tablo başına `TOPLANTI_SUTUNU` toplantı, U16;
düşüp yeniden seçilen kişi tek satırdır) ·
C. Devamsızlık ve üyelik değişiklikleri. O gün görevde olmayan üyenin satırı kalır, sayılmaz. Aylık
yazılı bildirimin tarihi "………"dır (E31 F4'tedir).

E23 — GELEN-GİDEN EVRAK DEFTERİNE GEÇİRİLECEK KAYITLAR (md. 23/1-c, 23/2; DFT). Konu defter, dönem anahtarı
takvim yılıdır (U22). Defter dönemsiz olduğundan evrak kaydı da dönemsizdir. Atlanan numaralar ayrı
satırda işaretlidir (U23). Programın hazırladığı ve kaydedilmemiş giden yazı basım uyarısıdır.

E65 — YEDEK ÜYENİN ASIL ÜYELİĞE ÇAĞRI YAZISI (RYUE; md. 13/6, 12/3; Denetleme Kurulunda md. 14/6). Konu
çağrılmış yedeğin üyeliğidir. Muhatap gerçek kişidir (RYUE md. 14/3), adres basılmaz (elden; U24). Boşalan
üyelik ve düşme nedeni kişi adı ve ayrıntı taşımaz; "Diğer" türünün nedeni yazılmaz (görev alma engelini
ele verebilir, `uyelik_gecisleri` modül başlığı). Düşen üyeliklerle çağrılar tarih sırasıyla eşlenir;
yedeğin seçilmesinden önce boşalmış üyelik (olağanüstü seçimle yenilenen kurulunki) eşlenmez. md. 14/6
yalnız süresi kayıtta sınırı aşan görevlendirmede anılır; oy sırası denetlenememiş çağrıda sıraya uyulduğu
da uyulmadığı da yazılmaz.
Sıra dışı çağrının gerekçesi başka bir yedeğin durumunu anlatabilir: yazıya gerekçenin kayıtta olduğu
satırı girer, metni girmez (altın kural 5). "Sayı:" ve tarih giden evrak kaydındandır (U39); kayıt yoksa
sayı "………", tarih üretim günüdür.

ÜRETEN (`_uretim_yetkisi`; tasarım §9.6): E15 ve E16 sekreter; E23 sekreter ve program yöneticisi; E65
yönetim kurulu yedeğinde sekreter, Denetleme Kurulu yedeğinde program yöneticisi. Basım her okur roldedir.
"""

from __future__ import annotations

import hashlib
import re
from collections.abc import Callable
from dataclasses import dataclass
from datetime import date, timedelta
from typing import Any, Final

from django.db import models, transaction
from django.http import FileResponse, Http404
from django.utils import timezone

from apps.oab import selectors
from apps.oab.kurallar import BilinmeyenKural, YururlukteDegerYok, kural, yazma_kapisi
from apps.oab.models import (
    BoardDecision,
    BoardMeeting,
    BoardMeetingAttendance,
    BookKind,
    ComplianceItem,
    ComplianceKind,
    DecisionKind,
    DecisionStatus,
    DocumentDirection,
    DocumentFormat,
    DocumentRecord,
    DocumentStatus,
    DropKind,
    GeneratedDocument,
    MeetingKind,
    MeetingStatus,
    MembershipRole,
    MembershipStatus,
    OabTerm,
    OfficialBook,
    OrganMembership,
    OrganType,
    SeatGroup,
    SeatType,
)
from apps.oab.services import (
    defterler,
    gelen_giden_evrak,
    kurullar,
    uyelik_gecisleri,
    yk_toplantilari,
)
from apps.oab.services import evrak as evrak_servisi
from apps.oab.services import genel_kurul_evraki as gke
from apps.oab.services.gorev_evraki import (
    BOS,
    GOREV_SIRASI,
    KOD_GECERSIZ,
    KONU_BILGI,
    UNVAN_BIRLIK_BASKANI,
    UNVAN_SEKRETER,
    UYARI_GOREV_BOS,
    Uretim,
    _ad,
    _an,
    _antet,
    _gorevli,
    _gun,
    _imzalar,
    _karar_defteri,
    _Uyarilar,
)
from apps.okul import denetim_izi, rol_izinleri
from apps.okul.models import AccountRole
from apps.okul.oturum import yazar
from apps.okul.services import app_password, dosya_deposu
from shared import evrak
from shared.crypto import is_corrupt
from shared.exceptions import RolYetkisiz

E15: Final = "E15"
E16: Final = "E16"
E23: Final = "E23"
E65: Final = "E65"
KODLAR: Final = (E15, E16, E23, E65)

#: Belge adları (tasarım §9.5 kataloğu; kısaltmalar açık yazılır, sözlük §3 "Kısaltma").
BELGE_ADLARI: Final[dict[str, str]] = {
    E15: "Yönetim kurulu toplantı gündemi ve karar taslağı",
    E16: "Yönetim kurulu toplantı ve katılım izleme çizelgesi",
    E23: "Gelen-giden evrak defterine geçirilecek kayıtlar",
    E65: "Yedek üyenin asıl üyeliğe çağrı yazısı",
}
#: Kaydedilen dosyanın adının belge kısmı (sözlük §3 "Kaydedilen dosya adı"; ad + kapsam + tarih).
DOSYA_ADI_KOKLERI: Final[dict[str, str]] = {
    E15: "Yönetim-Kurulu-Toplantı-Gündemi-ve-Karar-Taslağı",
    E16: "Yönetim-Kurulu-Toplantı-ve-Katılım-Çizelgesi",
    E23: "Gelen-Giden-Evrak-Defterine-Geçirilecek-Kayıtlar",
    E65: "Yedek-Üyenin-Çağrı-Yazısı",
}
BICIMLER: Final[dict[str, tuple[str, ...]]] = {
    E15: (DocumentFormat.PDF, DocumentFormat.DOCX),
    E16: (DocumentFormat.PDF, DocumentFormat.DOCX, DocumentFormat.XLSX),
    E23: (DocumentFormat.PDF, DocumentFormat.XLSX),
    E65: (DocumentFormat.PDF, DocumentFormat.DOCX),
}
_SEKRETER: Final = AccountRole.SEKRETER.value
_YONETICI: Final = AccountRole.YONETICI.value
URETEN_ROLLER: Final[dict[str, frozenset[str]]] = {
    E15: frozenset({_SEKRETER}),
    E16: frozenset({_SEKRETER}),
    E23: frozenset({_SEKRETER, _YONETICI}),
}
#: E65'i üreten rol, yedeğin kuruluna göre (tasarım §9.6 E65).
E65_URETENLER: Final[dict[str, frozenset[str]]] = {
    OrganType.YONETIM_KURULU: frozenset({_SEKRETER}),
    OrganType.DENETLEME_KURULU: frozenset({_YONETICI}),
}
#: Basımın okuma satırı (tasarım §4.4.2 "Okuma").
OKUMA_SATIRLARI: Final[dict[str, rol_izinleri.Satir]] = {
    E15: rol_izinleri.Satir.M4,
    E16: rol_izinleri.Satir.M4,
    E23: rol_izinleri.Satir.M10,
    E65: rol_izinleri.Satir.M2,
}

# ---------------------------------------------------------------------------
# Sabit metinler (sözlük §1 "Yönetim kurulu evrakı (F3)")
# ---------------------------------------------------------------------------
#: Yönetim kurulu toplantısının düzenlenebilir başlangıç gündemi (GNL-OAB-FR-007 B; plan F3 §7 U18).
BASLANGIC_GUNDEMI: Final = (
    "Önceki toplantı kararlarının uygulanma durumu",
    "Aylık gelir-gider ve banka durumu, ay sonu bildirimi",
    "Bağışlar, makbuz koçanları, şartlı bağışların amacına uygun kullanımı",
    "Okul yönetiminden gelen yazılı talepler ve harcama kararları",
    "Kantin: kira tahsilatı, arz bedeli ve paylar, sözleşme yükümlülükleri",
    "Birlik personeli (varsa): ücret, sosyal güvenlik, izin, karşılık",
    "Etkinlik ve kampanyalar",
    "Kurul ve komisyon temsilcileri, okul müdürlüğüyle yazışmalar",
    "Diğer",
)

E15_BOLUMLER: Final = ("A. Toplantı ve katılım", "B. Gündem", "C. Kararlar")
SATIR_TOPLANTI: Final = "Toplantı"
TOPLANTI_ADI: Final = "{no} no'lu toplantı ({tur})"
SATIR_ZAMAN_YER: Final = "Tarih, saat ve yer"
SATIR_YETER_SAYI: Final = "Toplantı yeter sayısı (md. 13/3)"
SATIR_KARAR_YETER_SAYISI: Final = "Karar yeter sayısı (md. 13/3)"
SATIR_KATILAN: Final = "Katılan üye sayısı"
KATILIM_BASLIKLARI: Final = (
    "Görevi",
    "Adı ve soyadı",
    "Katıldı",
    "Özürlü",
    "Özürsüz",
    "İmza",
)
ISARET: Final = "X"
GOREVDE_DEGIL: Final = "{ad} (toplantı günü görevde değil)"
GUNDEM_BASLIKLARI: Final = ("No", "Gündem maddesi", "İlgili belge", "Görüşme özeti")
KARAR_BASLIKLARI: Final = ("Karar defteri sıra no ve sayfası", "Karar", "Oylama", "Sorumlu ve süre")
KARAR_METNI: Final = "{tur}: {metin}"
KARAR_DUZELTIR: Final = "Düzelttiği karar: karar defteri sıra no {no}."
KARAR_SERHI: Final = "Muhalefet şerhi: {metin}"
HARCAMA_BOSLUKLARI: Final = "Bütçe kalemi: ……… Alım komisyonu üyeleri: ………"
OYLAR: Final = "Kabul: {kabul}, ret: {ret}."
KARAR_ALINDI: Final = "Karar alındı."
KARAR_ALINMADI: Final = "Karar alınmadı."
TOPLANTI_YAPILAMADI: Final = (
    "Toplantı yeter sayısı sağlanamadığından toplantı yapılamadı; karar alınmadı."
)

E16_BOLUMLER: Final = (
    "A. Toplantılar",
    "B. Üyelerin katılımı",
    "C. Devamsızlık ve üyelik değişiklikleri",
)
TOPLANTI_BASLIKLARI: Final = (
    "Toplantı no",
    "Tarih ve saat",
    "Tür",
    "Katılan",
    "Sonuç",
    "Karar defteri sıra no",
    "Aylık yazılı bildirim (md. 18/5)",
)
SONUC_YAPILDI: Final = "Yapıldı"
SONUC_YAPILAMADI: Final = "Yeter sayı sağlanamadı"
UYE_BASLIGI: Final = "Üye"
TOPLANTI_SUTUN_ADI: Final = "{no} ({gun})"
#: Katılım tablosunun toplantı sütunu sayısı: üye sütunuyla birlikte biçim kararı olan en geniş tablo.
TOPLANTI_SUTUNU: Final = evrak.GENIS_TABLO_EN_COK - 1
KATILDI: Final = "Katıldı"
OZURLU: Final = "Özürlü"
OZURSUZ: Final = "Özürsüz"
SAYILMAZ: Final = "{durum} (görevde değil)"
YOK: Final = "—"
DEGISIKLIK_BASLIKLARI: Final = (
    "Üye",
    "Neden",
    "Görevin sona erdiği gün",
    "Çağrılan yedek (oy sırası)",
    "Çağrı günü",
    "Yeni görev bölümü",
)
YEDEK_ADI: Final = "{ad} ({sira})"
NEDEN_DEVAMSIZ: Final = (
    "Üst üste {sinir} toplantıya özürsüz katılmadı (md. 13/6; sınırı bulan toplantı: {gun})"
)
NEDEN_DUSME: Final[dict[str, str]] = {
    DropKind.OGRENCI_AYRILDI: "Öğrencisinin okuldan ayrılması ya da öğrenciliğin sona ermesi",
    DropKind.DEVAMSIZLIK: "Özürsüz devamsızlık (md. 13/6)",
    DropKind.ISTIFA: "İstifa",
    DropKind.BASKA_KURUMDA_GOREV: "Başka kurumda görevlendirme",
    DropKind.OLAGANUSTU_GK_SECIMI: "Olağanüstü genel kurulda yeni kurulun seçilmesi",
    DropKind.DIGER: "Üyeliğin sona ermesi",
}
DEGISIKLIK_YOK: Final = "Kayıtlı devamsızlık ve üyelik değişikliği yok."
TOPLANTI_KAYDI_YOK: Final = "Dönemde sonucu girilmiş yönetim kurulu toplantısı yok."
YETER_SAYI_ALTI: Final = (
    "Yönetim kurulunun üye sayısı yedeklerle birlikte {tetik} günü karar yeter sayısının altına düştü; "
    "genel kurulun olağanüstü toplantıya çağrılacağı son gün {son} (md. 13/8)."
)

E23_BASLIKLARI: Final = (
    "Kayıt no",
    "Tarih",
    "Gelen ya da giden",
    "Karşı taraf",
    "Konu",
    "Dış sayı",
)
SATIR_DEFTER: Final = "Defter"
SATIR_TASDIK: Final = "Tasdik: makam, tarih ve no"
SATIR_YIL: Final = "Yıl"
SATIR_KAYIT_SAYISI: Final = "Kayıt sayısı"
SIRA_ATLAMASI: Final = "Sıra atlaması: kayıt yok"

E65_KONU: Final = "Asıl Üyeliğe Çağrı"
E65_YK_CAGRI: Final = (
    "Okulumuz Okul-Aile Birliği yönetim kurulunda {neden} boşalan asıl üyeliğe, Millî Eğitim Bakanlığı "
    "Okul-Aile Birliği Yönetmeliğinin 13 üncü maddesinin altıncı fıkrası uyarınca {gun} tarihinde "
    "çağrıldınız."
)
E65_YK_CAGRI_12_3: Final = (
    "Okulumuz Okul-Aile Birliği yönetim kurulunda {neden} boşalan asıl üyeliğe, Millî Eğitim Bakanlığı "
    "Okul-Aile Birliği Yönetmeliğinin 12 nci maddesinin üçüncü fıkrası uyarınca {gun} tarihinde "
    "çağrıldınız."
)
E65_SIRA: Final = "Çağrı, seçimde aldığınız oy sırasına göre yapılmıştır ({sira}. yedek üye)."
E65_SIRA_DISI: Final = "Çağrı oy sırasının dışında yapılmıştır ({sira}. yedek üye); gerekçesi birliğin kayıtlarındadır."
#: Çağrı günü oy sırası girilmemiş yedek vardı: sıraya uyulduğu söylenmez.
E65_SIRA_BELIRSIZ: Final = "Seçimdeki yedek üyelik sıranız: {sira}."
E65_KARAR: Final = (
    "Çağrıya ilişkin yönetim kurulu kararının tarihi {gun}, karar defterindeki sıra numarası {no}."
)
E65_GOREV_BOLUMU: Final = (
    "Yedek üyenin çağrılmasıyla oluşan yeni yönetim kurulu, aynı Yönetmeliğin 12 nci maddesinin üçüncü "
    "fıkrası uyarınca {sure} gün içinde, en geç {son} tarihinde toplanarak görev dağılımını yapar."
)
E65_DK_CAGRI: Final = (
    "Okulumuz Okul-Aile Birliği Denetleme Kurulunda, öğretmen üyenin başka kurumda {ay} aydan uzun "
    "süreyle görevlendirilmesi nedeniyle boşalan asıl üyeliğe, Millî Eğitim Bakanlığı Okul-Aile Birliği "
    "Yönetmeliğinin 14 üncü maddesinin altıncı fıkrası uyarınca {gun} tarihinde çağrıldınız."
)
#: md. 14/6'nın saydığı neden dışındaki boşalmada madde anılmaz (altın kural 1).
E65_DK_CAGRI_ATIFSIZ: Final = (
    "Okulumuz Okul-Aile Birliği Denetleme Kurulunda {neden} boşalan {koltuk} asıl üyeliğine "
    "{gun} tarihinde çağrıldınız."
)
#: Denetleme Kurulunun koltuk grubu, yazının cümlesinde (md. 14/1).
E65_KOLTUKLAR: Final[dict[str, str]] = {SeatGroup.VELI: "veli", SeatGroup.OGRETMEN: "öğretmen"}
E65_BITIS: Final = "Bilgilerinize sunulur."
#: Boşalmanın nedeni, yazının cümlesinde (kişi adı ve ayrıntı yok; modül başlığı).
E65_NEDENLER: Final[dict[str, str]] = {
    DropKind.OGRENCI_AYRILDI: (
        "bir üyenin öğrencisinin okuldan ayrılması ya da öğrenciliğinin sona ermesi nedeniyle"
    ),
    DropKind.DEVAMSIZLIK: "bir üyenin özürsüz devamsızlıkla görevinin sona ermesi nedeniyle",
    DropKind.ISTIFA: "bir üyenin istifası nedeniyle",
    DropKind.BASKA_KURUMDA_GOREV: "bir üyenin başka kurumda görevlendirilmesi nedeniyle",
    DropKind.DIGER: "bir üyenin üyeliğinin sona ermesi nedeniyle",
}
#: md. 13/6'nın yedek çağrısına bağladığı düşme nedenleri; ötekilerde md. 12/3 anılır.
MD_13_6_NEDENLERI: Final = frozenset({DropKind.OGRENCI_AYRILDI, DropKind.DEVAMSIZLIK})

# Basım uyarıları (belgeye basılmaz)
UYARI_KURAL_YOK: Final = (
    "Birlik döneminin kural sürümünde o gün için değeri olmayan kural var; bağlı satır basılmadı ya da "
    "yeri ……… basıldı."
)
UYARI_GUNDEM_YOK: Final = "Toplantının gündemi girilmemiş; gündem satırı ……… basıldı."
UYARI_METIN_OKUNAMADI: Final = "Kayıtlı bir metin okunamadı; yeri ……… basıldı."
UYARI_KARAR_YOK: Final = "Toplantıda karar kaydı yok; karar satırı ……… basıldı."
UYARI_KARAR_METNI_YOK: Final = "Metni girilmemiş karar var; metnin yeri ……… basıldı."
UYARI_HARCAMA: Final = (
    "Harcama kararının bütçe kalemi ve alım komisyonu üyeleri programda henüz tutulmuyor; yerleri "
    "……… basıldı."
)
UYARI_SAKAT_KARAR: Final = "Defterde sakat olarak kayıtlı karar taslak metnine alınmadı."
UYARI_KATILIM_EKSIK: Final = "Katılım satırı girilmemiş üye var; yeri boş ya da ……… basıldı."
UYARI_GOREV_BILINMIYOR: Final = (
    "Bazı üyelerin bu toplantıdaki görevi kayıtta yok; yeri ……… basıldı. Toplantıdan sonra yeni görev "
    "bölümü yapılmış."
)
UYARI_AYLIK_BILDIRIM: Final = (
    "Okul müdürüne aylık yazılı bildirimin tarihi programda henüz tutulmuyor; yeri ……… basıldı."
)
UYARI_SIRA_ATLAMASI: Final = "Defterde atlanan kayıt no var; dökümde işaretlendi."
UYARI_KAYITSIZ_GIDEN: Final = "Programın hazırladığı ve giden evrak kaydı yapılmamış yazı var: {adlar}. Kaydedilirse döküme girer."
UYARI_NEDEN_YOK: Final = (
    "Çağrıdan önce düşmüş ve yeri doldurulmamış asıl üyelik bulunamadı; boşalma nedeni ……… basıldı."
)
UYARI_NEDEN_BELIRSIZ: Final = (
    "Çağrı günü farklı nedenlerle boşalmış birden çok asıl üyelik vardı; neden, düşme sırasına göre "
    "yazıldı. Yazıyı imzalamadan önce kontrol edin."
)
UYARI_OY_SIRASI_YOK: Final = "Yedeğin oy sırası girilmemiş; yeri ……… basıldı."
UYARI_SIRA_DOGRULANAMADI: Final = (
    "Çağrı günü oy sırası girilmemiş yedek vardı; çağrının oy sırasına uygunluğu doğrulanamadı. Yazıyı "
    "imzalamadan önce kontrol edin."
)
UYARI_GOREVLENDIRME_SURESI: Final = (
    "Öğretmen üyenin başka kurumdaki görevlendirmesinin başlangıcı ya da bitişi girilmemiş; süre "
    "doğrulanamadığından yazıda md. 14/6 anılmadı."
)
UYARI_KARAR_BAGI_YOK: Final = (
    "Çağrıya yönetim kurulu kararı bağlanmamış; kararın tarihi ve sıra numarası ……… basıldı."
)
UYARI_KARAR_ISLENMEDI: Final = (
    "Çağrı kararı karar defterine işlenmemiş; karar defterindeki sıra numarası ……… basıldı."
)
UYARI_E65_SAYI: Final = (
    "Yazının giden evrak kaydı yok; “Sayı:” yeri ……… basıldı. Yazıyı gelen-giden evraka kaydedip "
    "yeniden oluşturun."
)

# Retler
KONU_GECERSIZ: Final = "Bu evrak bu kayıttan üretilmez."
TOPLANTI_IPTAL: Final = "İptal edilmiş toplantının evrakı oluşturulmaz."
YIL_GECERSIZ: Final = "Dökümün yılı dört haneli takvim yılı olmalıdır."
KAYIT_YOK: Final = "Bu defterde bu yılın evrak kaydı yok; döküm oluşturulmadı."
CAGRI_YOK: Final = "Çağrı yazısı yalnız asıl üyeliğe çağrılmış yedek üye için oluşturulur."

#: Gündem satırının başındaki sıra no (belge kendi sıra no'sunu basar).
_MADDE_NO = re.compile(r"^(\d{1,2})\s*[.)]\s+")
_UYE: Final = str(MembershipRole.UYE.label)


# ---------------------------------------------------------------------------
# Ortak yardımcılar
# ---------------------------------------------------------------------------
def _metin(deger: object, uyarilar: _Uyarilar) -> str:
    """Şifreli serbest metin, tek satırda; okunamazsa "………" ve basım uyarısı."""
    if is_corrupt(deger):
        uyarilar.ekle(UYARI_METIN_OKUNAMADI)
        return BOS
    return " ".join(str(deger).split())


def _esik(oku: Callable[[], Any], uyarilar: _Uyarilar) -> str:
    """Kural paketindeki sayı; dönemin kural sürümünde o gün için değer yoksa "………" ve basım uyarısı.
    `oku` kuralı çağırır: kimlik çağrı yerinde açık yazılır (`test_koddaki_kural_cagrilari_pakette`)."""
    try:
        return str(int(oku()))
    except (BilinmeyenKural, YururlukteDegerYok):
        uyarilar.ekle(UYARI_KURAL_YOK)
        return BOS


def _gorevlinin_adi(donem: OabTerm | None, role: str, unvan: str, uyarilar: _Uyarilar) -> str:
    """Yönetim kurulunda bugün görevdeki görevlinin adı; görev boşsa "………" ve basım uyarısı."""
    asillar = [] if donem is None else selectors.gorevdeki_asillar(donem, OrganType.YONETIM_KURULU)
    gorevli = _gorevli(asillar, role)
    if gorevli is None:
        uyarilar.ekle(UYARI_GOREV_BOS.format(gorev=unvan))
        return BOS
    return _ad(gorevli.person, uyarilar)


def _sekreter_ve_baskan(
    donem: OabTerm, uyarilar: _Uyarilar
) -> tuple[evrak.ImzaSahibi, evrak.ImzaSahibi]:
    """Sekreter ve Birlik Başkanı, soldan sağa (üst unvan sağda; RYUE md. 17/11)."""
    return (
        evrak.ImzaSahibi(
            _gorevlinin_adi(donem, MembershipRole.SEKRETER, UNVAN_SEKRETER, uyarilar),
            UNVAN_SEKRETER,
        ),
        evrak.ImzaSahibi(
            _gorevlinin_adi(donem, MembershipRole.BASKAN, UNVAN_BIRLIK_BASKANI, uyarilar),
            UNVAN_BIRLIK_BASKANI,
        ),
    )


# ---------------------------------------------------------------------------
# E15 — toplantı gündemi ve karar taslağı
# ---------------------------------------------------------------------------
@dataclass(frozen=True)
class _KadroSatiri:
    uyelik: OrganMembership
    katilim: BoardMeetingAttendance | None
    gorevde: bool
    #: Toplantıdaki görevi; boş dize "bilinmiyor".
    gorev: str


def _kadro_degisim_gunu_mu(uyelik: OrganMembership, gun: date) -> bool:
    """Üye o gün mü göreve geldi ya da görevden ayrıldı? O günün toplantısında satırı aranmaz: toplantı
    değişiklikten önce de sonra da yapılmış olabilir (`kurullar`, "iki kadro")."""
    return gun in (uyelik.promoted_on or uyelik.start_date, uyelik.end_date)


def _toplanti_kadrosu(toplanti: BoardMeeting) -> list[_KadroSatiri]:
    """Belgenin üye satırları: katılım satırı yazılmış üyeler ve toplantı günü görevde olup satırı
    olmayanlar. İptal edilmiş üyelik alınmaz."""
    gun = kurullar.toplanti_gunu(toplanti)
    katilim = {k.membership_id: k for k in toplanti.attendances.all()}
    satirlar: list[_KadroSatiri] = []
    for uyelik in selectors.membership_list(toplanti.term, toplanti.organ):
        if uyelik.status == MembershipStatus.IPTAL:
            continue
        gorevde = kurullar.o_gun_gorevde_mi(uyelik, gun)
        satir = katilim.get(uyelik.pk)
        if satir is None and (
            not gorevde
            or uyelik.end_date == gun
            or (katilim and _kadro_degisim_gunu_mu(uyelik, gun))
        ):
            continue
        satirlar.append(
            _KadroSatiri(
                uyelik, satir, gorevde, kurullar.toplantidaki_gorev(toplanti, uyelik, satir)
            )
        )
    return sorted(
        satirlar,
        key=lambda s: (
            GOREV_SIRASI.index(s.gorev) if s.gorev in GOREV_SIRASI else len(GOREV_SIRASI)
        ),
    )


def gundem_maddeleri(metin: str) -> list[str]:
    """Gündem metninin maddeleri: satır başına bir madde. Baştaki sayı yalnız sıra no ise atılır: liste
    1'den numaralıdır ve sayı maddenin sırasına eşittir ("12. sınıf …", "2. dönem …" korunur)."""
    satirlar = [s for ham in metin.splitlines() if (s := ham.strip())]
    nolar = [int(m.group(1)) if (m := _MADDE_NO.match(s)) else None for s in satirlar]
    if not nolar or nolar[0] != 1:
        return satirlar
    return [
        _MADDE_NO.sub("", s) if no == sira else s
        for sira, (s, no) in enumerate(zip(satirlar, nolar, strict=True), start=1)
    ]


def _gundem_satirlari(toplanti: BoardMeeting, uyarilar: _Uyarilar) -> tuple[tuple[str, ...], ...]:
    if is_corrupt(toplanti.agenda):
        uyarilar.ekle(UYARI_METIN_OKUNAMADI)
        return (("1", BOS, "", ""),)
    maddeler = gundem_maddeleri(str(toplanti.agenda))
    if not maddeler:
        uyarilar.ekle(UYARI_GUNDEM_YOK)
        return (("1", BOS, "", ""),)
    return tuple((str(no), madde, "", "") for no, madde in enumerate(maddeler, start=1))


def _karar_hucreleri(karar: BoardDecision, uyarilar: _Uyarilar) -> tuple[str, ...]:
    metin = _metin(karar.text, uyarilar)
    if not metin:
        uyarilar.ekle(UYARI_KARAR_METNI_YOK)
        metin = BOS
    parcalar = [KARAR_METNI.format(tur=DecisionKind(karar.kind).label, metin=metin)]
    if karar.amends is not None:
        no = BOS if karar.amends.decision_no is None else str(karar.amends.decision_no)
        parcalar.append(KARAR_DUZELTIR.format(no=no))
    if karar.kind == DecisionKind.HARCAMA:
        uyarilar.ekle(UYARI_HARCAMA)
        parcalar.append(HARCAMA_BOSLUKLARI)
    if serh := _metin(karar.dissent, uyarilar):
        parcalar.append(KARAR_SERHI.format(metin=serh))
    oylama = OYLAR.format(
        kabul=BOS if karar.votes_for is None else karar.votes_for,
        ret=BOS if karar.votes_against is None else karar.votes_against,
    )
    if karar.status == DecisionStatus.REDDEDILDI:
        oylama = f"{oylama} {KARAR_ALINMADI}"
    elif karar.status in (DecisionStatus.KABUL_EDILDI, DecisionStatus.DEFTERE_ISLENDI):
        oylama = f"{oylama} {KARAR_ALINDI}"
    return _karar_defteri(karar), " ".join(parcalar), oylama, ""


def _karar_bolumu(toplanti: BoardMeeting, uyarilar: _Uyarilar) -> evrak.Paragraf | evrak.Tablo:
    """C bölümü: yeter sayısı sağlanamayan toplantıda tek satır (U17), ötekinde karar tablosu."""
    kararlar = list(
        toplanti.decisions.select_related("amends")
        .exclude(status=DecisionStatus.IPTAL)
        .order_by("pk")
    )
    if any(k.status == DecisionStatus.DEFTERDE_SAKAT for k in kararlar):
        uyarilar.ekle(UYARI_SAKAT_KARAR)
    if toplanti.status == MeetingStatus.YETER_SAYI_YOK:
        return evrak.Paragraf(TOPLANTI_YAPILAMADI)
    satirlar = [
        _karar_hucreleri(k, uyarilar) for k in kararlar if k.status != DecisionStatus.DEFTERDE_SAKAT
    ]
    if not satirlar:
        if toplanti.status == MeetingStatus.YAPILDI:
            uyarilar.ekle(UYARI_KARAR_YOK)
        satirlar = [(BOS, "", "", "")]
    return evrak.Tablo(basliklar=KARAR_BASLIKLARI, satirlar=tuple(satirlar), oranlar=(2, 6, 3, 3))


def e15_belgesi(toplanti: BoardMeeting) -> tuple[evrak.Belge, tuple[str, ...]]:
    """E15'in içerik modeli ve basım uyarıları (modül başlığı)."""
    uyarilar = _Uyarilar()
    donem = toplanti.term
    gun = kurullar.toplanti_gunu(toplanti)
    planli = toplanti.status == MeetingStatus.PLANLANDI
    yer = toplanti.place.strip() or BOS
    bilgi = (
        (
            SATIR_TOPLANTI,
            TOPLANTI_ADI.format(no=toplanti.meeting_no, tur=MeetingKind(toplanti.kind).label),
        ),
        (SATIR_ZAMAN_YER, f"{_an(toplanti.held_at or toplanti.scheduled_at)} · {yer}"),
        (
            SATIR_YETER_SAYI,
            _esik(lambda: kural("yonetim_kurulu.toplanti_yeter_sayi", gun, donem), uyarilar),
        ),
        (
            SATIR_KARAR_YETER_SAYISI,
            _esik(lambda: kural("yonetim_kurulu.karar_yeter_sayi", gun, donem), uyarilar),
        ),
        (SATIR_KATILAN, BOS if planli else str(kurullar.katilan_sayisi(toplanti))),
    )
    katilim_satirlari: list[tuple[str, ...]] = []
    imzalar: list[evrak.ImzaSahibi] = []
    for satir in _toplanti_kadrosu(toplanti):
        ad = _ad(satir.uyelik.person, uyarilar)
        if not satir.gorev:
            uyarilar.ekle(UYARI_GOREV_BILINMIYOR)
        gorev = str(MembershipRole(satir.gorev).label) if satir.gorev else BOS
        k = satir.katilim
        if k is None and not planli:
            uyarilar.ekle(UYARI_KATILIM_EKSIK)
        katilim_satirlari.append(
            (
                gorev,
                ad if satir.gorevde else GOREVDE_DEGIL.format(ad=ad),
                ISARET if k is not None and k.present else "",
                ISARET if k is not None and k.excused else "",
                ISARET if k is not None and not k.present and not k.excused else "",
                "",
            )
        )
        # Planlanmış toplantının taslağı bütün üyelere, sonucu girilmiş olanınki katılanlara açılır.
        if satir.gorevde and (planli or (k is not None and k.present)):
            imzalar.append(evrak.ImzaSahibi(ad, gorev))
    belge = evrak.Belge(
        kod=E15,
        antet=_antet(),
        bloklar=(
            evrak.Baslik(BELGE_ADLARI[E15], alt=evrak.TASLAK_IBARESI),
            evrak.AltBaslik(E15_BOLUMLER[0]),
            evrak.Tablo(basliklar=KONU_BILGI, satirlar=bilgi, oranlar=(2, 3)),
            evrak.Tablo(
                basliklar=KATILIM_BASLIKLARI,
                satirlar=tuple(katilim_satirlari) or ((BOS, BOS, "", "", "", ""),),
                oranlar=(4, 6, 2, 2, 2, 4),
            ),
            evrak.AltBaslik(E15_BOLUMLER[1]),
            evrak.Tablo(
                basliklar=GUNDEM_BASLIKLARI,
                satirlar=_gundem_satirlari(toplanti, uyarilar),
                oranlar=(1, 6, 3, 4),
            ),
            evrak.AltBaslik(E15_BOLUMLER[2]),
            _karar_bolumu(toplanti, uyarilar),
            evrak.KonumCumlesi(evrak.KDT),
            *_imzalar(
                imzalar or [evrak.ImzaSahibi(BOS, _UYE)],
                "" if toplanti.held_at is None else _gun(gun),
            ),
            evrak.Dipnot(evrak.KISISEL_VERI_DIPNOTU),
        ),
    )
    return belge, tuple(uyarilar.liste)


# ---------------------------------------------------------------------------
# Düşen üyelikler ve çağrılan yedekler (E16, E65)
# ---------------------------------------------------------------------------
def _doldurur(cagrilan: OrganMembership, dusen: OrganMembership) -> bool:
    """Çağrılan yedek, düşenin boşalttığı asıl üyeliğe gelmiş olabilir mi? Olağanüstü genel kurulun
    seçimiyle düşenin yerine yedek çağrılmaz; yedek seçilmeden önce boşalan üyelik eski kurulundur; Denetleme Kurulunda koltuk grubu aynıdır."""
    return (
        dusen.pk != cagrilan.pk
        and dusen.drop_kind != DropKind.OLAGANUSTU_GK_SECIMI
        and dusen.end_date is not None
        and cagrilan.promoted_on is not None
        and dusen.end_date <= cagrilan.promoted_on
        and (cagrilan.start_date is None or dusen.end_date >= cagrilan.start_date)
        and (
            cagrilan.organ != OrganType.DENETLEME_KURULU or dusen.seat_group == cagrilan.seat_group
        )
    )


def _dusen_ve_cagrilanlar(
    uyelikler: list[OrganMembership],
) -> list[tuple[OrganMembership | None, OrganMembership | None]]:
    """Boşalan asıl üyelikler ve yerlerine çağrılan yedekler. Kayıtta bağ yoktur: çağrılar tarih
    sırasıyla en önce boşalan üyelikle eşlenir."""
    dusenler = sorted(
        (
            u
            for u in uyelikler
            if u.status == MembershipStatus.DUSTU
            and u.end_date is not None
            and selectors.gorevdeki_asil_mi(u)
        ),
        key=lambda u: (u.end_date or date.min, u.pk),
    )
    cagrilanlar = sorted(
        (
            u
            for u in uyelikler
            if u.promoted_on is not None
            and u.status in (MembershipStatus.SECILDI, MembershipStatus.DUSTU)
        ),
        key=lambda u: (u.promoted_on or date.min, u.pk),
    )
    es: dict[int, OrganMembership] = {}
    sahipsiz: list[OrganMembership] = []
    for cagrilan in cagrilanlar:
        bosalan = next((d for d in dusenler if d.pk not in es and _doldurur(cagrilan, d)), None)
        if bosalan is None:
            sahipsiz.append(cagrilan)
        else:
            es[bosalan.pk] = cagrilan
    return [*((d, es.get(d.pk)) for d in dusenler), *((None, c) for c in sahipsiz)]


# ---------------------------------------------------------------------------
# E16 — toplantı ve katılım izleme çizelgesi
# ---------------------------------------------------------------------------
def _toplanti_satiri(toplanti: BoardMeeting) -> tuple[str, ...]:
    """A bölümünün satırı. Deftere işlenmemiş kararın sıra no'su "………"dır."""
    kararlar = list(toplanti.decisions.all())
    nolar = [
        str(no)
        for no in sorted(
            k.decision_no
            for k in kararlar
            if k.status == DecisionStatus.DEFTERE_ISLENDI and k.decision_no is not None
        )
    ]
    if any(k.status in (DecisionStatus.TASLAK, DecisionStatus.KABUL_EDILDI) for k in kararlar):
        nolar.append(BOS)
    return (
        str(toplanti.meeting_no),
        _an(toplanti.held_at),
        str(MeetingKind(toplanti.kind).label),
        str(kurullar.katilan_sayisi(toplanti)),
        SONUC_YAPILDI if toplanti.status == MeetingStatus.YAPILDI else SONUC_YAPILAMADI,
        ", ".join(nolar) or YOK,
        BOS,
    )


def _katilim_hucresi(
    uyelik: OrganMembership,
    toplanti: BoardMeeting,
    satir: BoardMeetingAttendance | None,
    uyarilar: _Uyarilar,
) -> str:
    gun = kurullar.toplanti_gunu(toplanti)
    gorevde = kurullar.o_gun_gorevde_mi(uyelik, gun)
    if satir is None:
        if not gorevde or _kadro_degisim_gunu_mu(uyelik, gun):
            return YOK
        uyarilar.ekle(UYARI_KATILIM_EKSIK)
        return BOS
    durum = KATILDI if satir.present else OZURLU if satir.excused else OZURSUZ
    return durum if gorevde else SAYILMAZ.format(durum=durum)


def _hucrenin_uyeligi(
    uyelikleri: list[OrganMembership],
    toplanti: BoardMeeting,
    satirlar: dict[tuple[int, int], BoardMeetingAttendance],
) -> OrganMembership:
    """Kişinin, hücresi basılacak üyeliği: o gün görevde olup katılım satırı yazılmış olan, yoksa o gün
    görevde olan (kadronun değiştiği gün dışında), yoksa satırı yazılmış olan."""
    gun = kurullar.toplanti_gunu(toplanti)

    def oncelik(uyelik: OrganMembership) -> tuple[bool, bool, bool]:
        gorevde = kurullar.o_gun_gorevde_mi(uyelik, gun)
        yazili = (toplanti.pk, uyelik.pk) in satirlar
        return gorevde and yazili, gorevde and not _kadro_degisim_gunu_mu(uyelik, gun), yazili

    return max(uyelikleri, key=oncelik)


def _katilim_tablolari(
    toplantilar: list[BoardMeeting], uyelikler: list[OrganMembership], uyarilar: _Uyarilar
) -> list[evrak.Tablo]:
    """B bölümü: tablo başına en çok `TOPLANTI_SUTUNU` toplantı; o toplantıların hiçbirinde satırı
    olmayan ve görevde bulunmayan üye o tabloda yoktur. Satır kişinindir: dönem içinde düşüp yeniden
    seçilen kişinin üyelikleri tek satırda birleşir."""
    satirlar = {
        (k.meeting_id, k.membership_id): k
        for k in BoardMeetingAttendance.objects.filter(meeting__in=toplantilar)
    }
    kisiler: dict[int, list[OrganMembership]] = {}
    for uyelik in uyelikler:
        kisiler.setdefault(uyelik.person_id, []).append(uyelik)
    tablolar: list[evrak.Tablo] = []
    for bas in range(0, len(toplantilar), TOPLANTI_SUTUNU):
        dilim = toplantilar[bas : bas + TOPLANTI_SUTUNU]
        govde: list[tuple[str, ...]] = []
        for uyelikleri in kisiler.values():
            hucreler = []
            for t in dilim:
                secilen = _hucrenin_uyeligi(uyelikleri, t, satirlar)
                hucreler.append(
                    _katilim_hucresi(secilen, t, satirlar.get((t.pk, secilen.pk)), uyarilar)
                )
            if any(hucre != YOK for hucre in hucreler):
                govde.append((_ad(uyelikleri[0].person, uyarilar), *hucreler))
        gunler = [
            TOPLANTI_SUTUN_ADI.format(no=t.meeting_no, gun=_gun(kurullar.toplanti_gunu(t)))
            for t in dilim
        ]
        tablolar.append(
            evrak.Tablo(
                basliklar=(UYE_BASLIGI, *gunler),
                satirlar=tuple(govde) or ((BOS,) * (len(gunler) + 1),),
                oranlar=(3, *(2 for _ in dilim)),
            )
        )
    return tablolar


def _sonraki_gorev_bolumu(donem: OabTerm, cagri: date) -> date | None:
    """Çağrı günü ya da sonra yapılan ilk görev bölümü toplantısının günü (md. 12/3)."""
    gunler = [
        timezone.localtime(an).date()
        for an in BoardMeeting.objects.filter(
            term=donem,
            organ=OrganType.YONETIM_KURULU,
            kind=MeetingKind.GOREV_BOLUMU,
            status=MeetingStatus.YAPILDI,
        ).values_list("held_at", flat=True)
        if an is not None
    ]
    return min((gun for gun in gunler if gun >= cagri), default=None)


def _devamsizlik_siniri(gun: date, donem: OabTerm, uyarilar: _Uyarilar) -> str:
    return _esik(lambda: kural("yonetim_kurulu.devamsizlik_siniri", gun, donem), uyarilar)


def _degisiklik_satirlari(
    donem: OabTerm, uyelikler: list[OrganMembership], uyarilar: _Uyarilar
) -> list[tuple[str, ...]]:
    """C bölümü: düşen üyeler ve yerlerine çağrılanlar, ardından devamsızlık sınırını bulmuş ama
    üyeliği henüz düşürülmemiş üyeler."""
    satirlar: list[tuple[str, ...]] = []
    for dusen, cagrilan in _dusen_ve_cagrilanlar(uyelikler):
        sol: tuple[str, ...] = (YOK, YOK, YOK)
        if dusen is not None:
            sol = (
                _ad(dusen.person, uyarilar),
                NEDEN_DUSME[str(dusen.drop_kind)],
                _gun(dusen.end_date),
            )
        sag: tuple[str, ...] = (YOK, YOK, YOK)
        if cagrilan is not None and cagrilan.promoted_on is not None:
            sira = BOS if cagrilan.seat_order is None else str(cagrilan.seat_order)
            sag = (
                YEDEK_ADI.format(ad=_ad(cagrilan.person, uyarilar), sira=sira),
                _gun(cagrilan.promoted_on),
                _gun(_sonraki_gorev_bolumu(donem, cagrilan.promoted_on)),
            )
        satirlar.append((*sol, *sag))
    for uyelik in uyelikler:
        if uyelik.status != MembershipStatus.SECILDI or not selectors.gorevdeki_asil_mi(uyelik):
            continue
        try:
            durum = yk_toplantilari.devamsizlik(uyelik)
        except (BilinmeyenKural, YururlukteDegerYok):
            uyarilar.ekle(UYARI_KURAL_YOK)
            break
        if durum is None or durum.gun is None:
            continue
        sinir = _devamsizlik_siniri(durum.gun, donem, uyarilar)
        satirlar.append(
            (
                _ad(uyelik.person, uyarilar),
                NEDEN_DEVAMSIZ.format(sinir=sinir, gun=_gun(durum.gun)),
                YOK,
                YOK,
                YOK,
                YOK,
            )
        )
    return satirlar


def e16_belgesi(donem: OabTerm) -> tuple[evrak.Belge, tuple[str, ...]]:
    """E16'nın içerik modeli ve basım uyarıları (modül başlığı)."""
    uyarilar = _Uyarilar()
    toplantilar = list(
        BoardMeeting.objects.select_related("term")
        .prefetch_related("decisions")
        .filter(
            term=donem,
            organ=OrganType.YONETIM_KURULU,
            status__in=yk_toplantilari.TOPLANTI_DURUMLARI,
        )
        .order_by("held_at", "pk")
    )
    uyelikler = [
        u
        for u in selectors.membership_list(donem, OrganType.YONETIM_KURULU)
        if u.status in (MembershipStatus.SECILDI, MembershipStatus.DUSTU)
    ]
    uyarilar.ekle(UYARI_AYLIK_BILDIRIM if toplantilar else TOPLANTI_KAYDI_YOK)
    bloklar: list[evrak.Blok] = [
        evrak.Baslik(BELGE_ADLARI[E16], alt=donem.name),
        evrak.AltBaslik(E16_BOLUMLER[0]),
    ]
    if toplantilar:
        bloklar.append(
            evrak.Tablo(
                basliklar=TOPLANTI_BASLIKLARI,
                satirlar=tuple(_toplanti_satiri(t) for t in toplantilar),
                oranlar=(3, 4, 4, 3, 4, 4, 4),
            )
        )
    else:
        bloklar.append(evrak.Paragraf(TOPLANTI_KAYDI_YOK))
    bloklar.append(evrak.AltBaslik(E16_BOLUMLER[1]))
    if toplantilar:
        bloklar += _katilim_tablolari(toplantilar, uyelikler, uyarilar)
    else:
        bloklar.append(evrak.Paragraf(TOPLANTI_KAYDI_YOK))
    bloklar.append(evrak.AltBaslik(E16_BOLUMLER[2]))
    if degisiklikler := _degisiklik_satirlari(donem, uyelikler, uyarilar):
        bloklar.append(
            evrak.Tablo(
                basliklar=DEGISIKLIK_BASLIKLARI,
                satirlar=tuple(degisiklikler),
                oranlar=(4, 5, 3, 4, 3, 3),
            )
        )
    else:
        bloklar.append(evrak.Paragraf(DEGISIKLIK_YOK))
    try:
        cagri = yk_toplantilari.olaganustu_cagri(donem)
    except (BilinmeyenKural, YururlukteDegerYok):
        uyarilar.ekle(UYARI_KURAL_YOK)
        cagri = None
    if cagri is not None:
        bloklar.append(
            evrak.Paragraf(
                YETER_SAYI_ALTI.format(tetik=_gun(cagri.tetik_gunu), son=_gun(cagri.son_gun))
            )
        )
    bloklar.append(evrak.Imza(sahipler=_sekreter_ve_baskan(donem, uyarilar)))
    bloklar.append(evrak.Dipnot(evrak.KISISEL_VERI_DIPNOTU))
    return evrak.Belge(kod=E16, antet=_antet(), bloklar=tuple(bloklar)), tuple(uyarilar.liste)


# ---------------------------------------------------------------------------
# E23 — gelen-giden evrak defterine geçirilecek kayıtlar
# ---------------------------------------------------------------------------
def _kayitsiz_giden_yazilar(yil: int) -> list[str]:
    """O yıl hazırlanmış, geçerli ve giden kaydı yapılmamış yazıların adları (kişisiz)."""
    adlar = {**gke.BELGE_ADLARI, **BELGE_ADLARI}
    kodlar = {
        str(kayit.doc_type)
        for kayit in GeneratedDocument.objects.filter(
            doc_type__in=gelen_giden_evrak.GIDEN_KAYDEDILEN_KODLAR,
            status=DocumentStatus.GECERLI,
        )
        if timezone.localtime(kayit.generated_at).year == yil
        and gelen_giden_evrak.giden_kaydi(kayit) is None
    }
    return [adlar[kod] for kod in sorted(kodlar)]


def e23_belgesi(defter: OfficialBook, yil: int) -> tuple[evrak.Belge, tuple[str, ...]]:
    """E23'ün içerik modeli ve basım uyarıları (modül başlığı)."""
    uyarilar = _Uyarilar()
    kayitlar = list(DocumentRecord.objects.filter(book=defter, year=yil).order_by("record_no"))
    if not kayitlar:
        raise ValueError(KAYIT_YOK)
    satirlar: list[tuple[str, ...]] = []
    beklenen = (gelen_giden_evrak.gecis_oncesi_son_no(defter, yil) or 0) + 1
    for kayit in kayitlar:
        if kayit.record_no > beklenen:
            uyarilar.ekle(UYARI_SIRA_ATLAMASI)
            son = kayit.record_no - 1
            aralik = str(beklenen) if son == beklenen else f"{beklenen}-{son}"
            satirlar.append((aralik, "", "", "", SIRA_ATLAMASI, ""))
        beklenen = kayit.record_no + 1
        satirlar.append(
            (
                str(kayit.record_no),
                _gun(kayit.date),
                str(DocumentDirection(kayit.direction).label),
                _metin(kayit.counterparty, uyarilar),
                _metin(kayit.subject, uyarilar),
                kayit.external_ref,
            )
        )
    if kayitsiz := _kayitsiz_giden_yazilar(yil):
        uyarilar.ekle(UYARI_KAYITSIZ_GIDEN.format(adlar=", ".join(kayitsiz)))
    makam = str(defter.get_certified_by_display()) or BOS
    tasdik_no = defter.certification_no.strip() or BOS
    bilgi = (
        (SATIR_DEFTER, str(BookKind(defter.kind).label)),
        (SATIR_TASDIK, f"{makam} · {_gun(defter.certified_on)} · {tasdik_no}"),
        (SATIR_YIL, str(yil)),
        (SATIR_KAYIT_SAYISI, str(len(kayitlar))),
    )
    sekreter = _gorevlinin_adi(
        defterler.acik_donem(), MembershipRole.SEKRETER, UNVAN_SEKRETER, uyarilar
    )
    belge = evrak.Belge(
        kod=E23,
        antet=_antet(),
        bloklar=(
            evrak.Baslik(BELGE_ADLARI[E23]),
            evrak.Tablo(basliklar=KONU_BILGI, satirlar=bilgi, oranlar=(2, 5)),
            evrak.Tablo(
                basliklar=E23_BASLIKLARI, satirlar=tuple(satirlar), oranlar=(3, 4, 3, 6, 8, 5)
            ),
            evrak.KonumCumlesi(evrak.DFT),
            evrak.Imza(sahipler=(evrak.ImzaSahibi(sekreter, UNVAN_SEKRETER),)),
            evrak.Dipnot(evrak.KISISEL_VERI_DIPNOTU),
        ),
    )
    return belge, tuple(uyarilar.liste)


# ---------------------------------------------------------------------------
# E65 — yedek üyenin çağrı yazısı
# ---------------------------------------------------------------------------
def _bosalan_uyelik(uyelik: OrganMembership, uyarilar: _Uyarilar) -> OrganMembership | None:
    """Yedeğin yerine geldiği düşmüş üyelik (`_dusen_ve_cagrilanlar`); bulunamazsa ya da çağrı günü
    başka nedenle boş duran üyelik de varsa basım uyarısı."""
    ciftler = _dusen_ve_cagrilanlar(selectors.membership_list(uyelik.term, uyelik.organ))
    bosalan = next((d for d, c in ciftler if c is not None and c.pk == uyelik.pk), None)
    if bosalan is None:
        uyarilar.ekle(UYARI_NEDEN_YOK)
        return None
    cagri = uyelik.promoted_on or date.min
    if any(
        dusen is not None
        and dusen.drop_kind != bosalan.drop_kind
        and _doldurur(uyelik, dusen)
        and (cagrilan is None or (cagrilan.promoted_on or date.min) >= cagri)
        for dusen, cagrilan in ciftler
    ):
        uyarilar.ekle(UYARI_NEDEN_BELIRSIZ)
    return bosalan


def _sira_cumlesi(uyelik: OrganMembership, uyarilar: _Uyarilar) -> str:
    """Çağrının oy sırası (md. 13/6), çağrı anında yazılan uyum satırından: sapma sıra dışı, açık eksik
    satırı sırası denetlenememiş çağrıdır; ikisi de yoksa çağrı sırasındadır."""
    sira = BOS if uyelik.seat_order is None else str(uyelik.seat_order)
    if uyelik.seat_order is None:
        uyarilar.ekle(UYARI_OY_SIRASI_YOK)
    satirlar = ComplianceItem.objects.filter(
        rule_id="yonetim_kurulu.yedek_cagirma",
        subject_type=denetim_izi.model_etiketi(OrganMembership),
        subject_id=denetim_izi.kimlik_metni(OrganMembership, uyelik.pk),
    )
    if satirlar.filter(kind=ComplianceKind.SAPMA).exists():
        return E65_SIRA_DISI.format(sira=sira)
    if (
        uyelik.seat_order is None
        or satirlar.filter(kind=ComplianceKind.EKSIK, resolved_at__isnull=True).exists()
    ):
        uyarilar.ekle(UYARI_SIRA_DOGRULANAMADI)
        return E65_SIRA_BELIRSIZ.format(sira=sira)
    return E65_SIRA.format(sira=sira)


def _yk_cagri_paragraflari(
    uyelik: OrganMembership, cagri: date, drop_kind: str, uyarilar: _Uyarilar
) -> list[str]:
    sira_cumlesi = _sira_cumlesi(uyelik, uyarilar)
    karar = uyelik.promoted_by_decision
    karar_gunu = karar_no = BOS
    if karar is None:
        uyarilar.ekle(UYARI_KARAR_BAGI_YOK)
    else:
        karar_gunu = _gun(kurullar.karar_gunu(karar))
        if karar.status == DecisionStatus.DEFTERE_ISLENDI:
            karar_no = str(karar.decision_no)
        else:
            uyarilar.ekle(UYARI_KARAR_ISLENMEDI)
    sure = _esik(lambda: kural("yonetim_kurulu.gorev_bolumu_gun", cagri, uyelik.term), uyarilar)
    son = BOS if sure == BOS else _gun(cagri + timedelta(days=int(sure)))
    cagri_metni = E65_YK_CAGRI if drop_kind in MD_13_6_NEDENLERI else E65_YK_CAGRI_12_3
    return [
        cagri_metni.format(neden=E65_NEDENLER.get(drop_kind, BOS), gun=_gun(cagri)),
        sira_cumlesi,
        E65_KARAR.format(gun=karar_gunu, no=karar_no),
        E65_GOREV_BOLUMU.format(sure=sure, son=son),
    ]


def _dk_cagri_paragrafi(
    uyelik: OrganMembership, cagri: date, bosalan: OrganMembership | None, uyarilar: _Uyarilar
) -> str:
    """md. 14/6 yalnız kayıttaki süre sınırı aştığında anılır; düşme türü süreyi söylemez."""
    if (
        bosalan is not None
        and bosalan.drop_kind == DropKind.BASKA_KURUMDA_GOREV
        and bosalan.seat_group == SeatGroup.OGRETMEN
    ):
        if uyelik_gecisleri.gorevlendirme_denetimi(bosalan) is not None:
            ay = _esik(
                lambda: kural("denetleme_kurulu.ogretmen_gorevlendirme_ay", cagri, uyelik.term),
                uyarilar,
            )
            return E65_DK_CAGRI.format(ay=ay, gun=_gun(cagri))
        if None in (bosalan.external_assignment_start, bosalan.external_assignment_end):
            uyarilar.ekle(UYARI_GOREVLENDIRME_SURESI)
    neden = BOS if bosalan is None else E65_NEDENLER.get(str(bosalan.drop_kind), BOS)
    return E65_DK_CAGRI_ATIFSIZ.format(
        neden=neden, koltuk=E65_KOLTUKLAR.get(uyelik.seat_group, BOS), gun=_gun(cagri)
    )


def e65_belgesi(uyelik: OrganMembership) -> tuple[evrak.Belge, tuple[str, ...]]:
    """E65'in içerik modeli ve basım uyarıları (modül başlığı)."""
    uyarilar = _Uyarilar()
    cagri = uyelik.promoted_on
    if cagri is None:
        raise ValueError(CAGRI_YOK)
    bosalan = _bosalan_uyelik(uyelik, uyarilar)
    drop_kind = "" if bosalan is None else str(bosalan.drop_kind)
    if uyelik.organ == OrganType.YONETIM_KURULU:
        paragraflar = _yk_cagri_paragraflari(uyelik, cagri, drop_kind, uyarilar)
    else:
        paragraflar = [_dk_cagri_paragrafi(uyelik, cagri, bosalan, uyarilar)]
    kayit = gelen_giden_evrak.konunun_giden_kaydi(
        E65,
        denetim_izi.model_etiketi(OrganMembership),
        denetim_izi.kimlik_metni(OrganMembership, uyelik.pk),
    )
    if kayit is None:
        uyarilar.ekle(UYARI_E65_SAYI)
    belge = evrak.Belge(
        kod=E65,
        antet=_antet(),
        bloklar=(
            evrak.KisiyeResmiYazi(
                sayi=BOS if kayit is None else f"{kayit.year}/{kayit.record_no}",
                tarih=_gun(timezone.localdate() if kayit is None else kayit.date),
                konu=E65_KONU,
                muhatap=evrak.kisi_muhatabi(_ad(uyelik.person, uyarilar)),
            ),
            *(evrak.MetinParagrafi(metin) for metin in (*paragraflar, E65_BITIS)),
            evrak.ResmiImza(sahipler=_sekreter_ve_baskan(uyelik.term, uyarilar)),
            evrak.Dipnot(evrak.KISISEL_VERI_DIPNOTU),
        ),
    )
    return belge, tuple(uyarilar.liste)


# ---------------------------------------------------------------------------
# Üretim, liste ve basım
# ---------------------------------------------------------------------------
def dosya_adi(kod: str, gun: date, bicim: str, *, donem_anahtari: str = "") -> str:
    """Kaydedilen dosyanın adı: belge + kapsam (yıl) + tarih (sözlük §3). Kişi adı taşımaz."""
    kok = DOSYA_ADI_KOKLERI[kod] + (f"-{donem_anahtari}" if donem_anahtari else "")
    return f"{kok}_{gun:%d.%m.%Y}.{gke.UZANTILAR[bicim]}"


def _uretim_yetkisi(kod: str, guncel: models.Model) -> None:
    """Üreten rol (modül başlığı "ÜRETEN"); E65'te yedeğin kuruluna göre."""
    if isinstance(guncel, OrganMembership):
        roller = E65_URETENLER.get(guncel.organ, frozenset())
    else:
        roller = URETEN_ROLLER[kod]
    kim = yazar()
    if kim is None or kim.sistem_mi or kim.rol not in roller:
        raise RolYetkisiz


#: Kodun konusu olan model.
_KONU_MODELLERI: Final[dict[str, type[models.Model]]] = {
    E15: BoardMeeting,
    E16: OabTerm,
    E23: OfficialBook,
    E65: OrganMembership,
}


def _belge(guncel: models.Model, yil: int | None) -> tuple[evrak.Belge, tuple[str, ...]]:
    """Konunun durumunu denetler ve içerik modelini kurar."""
    if isinstance(guncel, BoardMeeting):
        if guncel.organ != OrganType.YONETIM_KURULU:
            raise ValueError(KONU_GECERSIZ)
        if guncel.status == MeetingStatus.IPTAL:
            raise ValueError(TOPLANTI_IPTAL)
        return e15_belgesi(guncel)
    if isinstance(guncel, OabTerm):
        return e16_belgesi(guncel)
    if isinstance(guncel, OfficialBook):
        if guncel.kind != BookKind.GELEN_GIDEN_EVRAK_DEFTERI:
            raise ValueError(gelen_giden_evrak.DEFTER_TURU_GECERSIZ)
        if yil is None or not 1000 <= yil <= 9999:
            raise ValueError(YIL_GECERSIZ)
        return e23_belgesi(guncel, yil)
    if isinstance(guncel, OrganMembership):
        if (
            guncel.seat_type != SeatType.YEDEK
            or guncel.promoted_on is None
            or guncel.status not in (MembershipStatus.SECILDI, MembershipStatus.DUSTU)
        ):
            raise ValueError(CAGRI_YOK)
        return e65_belgesi(guncel)
    raise ValueError(KONU_GECERSIZ)


def uret(kod: str, konu: models.Model, *, yil: int | None = None) -> Uretim:
    """Evrakı üretir ve kaydeder; yeni sürümün kaydını ve basım uyarılarını döner. `yil` yalnız E23'ün
    takvim yılıdır (dönem anahtarı, U22)."""
    if kod not in KODLAR:
        raise ValueError(KOD_GECERSIZ)
    if not isinstance(konu, _KONU_MODELLERI[kod]) or konu.pk is None:
        raise ValueError(KONU_GECERSIZ)
    yazma_kapisi()
    app_password.require_password_set()
    guncel: models.Model = type(konu)._default_manager.get(pk=konu.pk)
    # Rol, kaydın durumundan önce sorulur: yetkisiz role kaydın hâli söylenmez.
    _uretim_yetkisi(kod, guncel)
    belge, uyarilar = _belge(guncel, yil)
    donem = guncel if isinstance(guncel, OabTerm) else getattr(guncel, "term", None)
    anahtar = str(yil) if kod == E23 else ""
    saklananlar = [bicim for bicim in BICIMLER[kod] if bicim in gke.SAKLANAN_BICIMLER]
    cizimler = {bicim: gke._cizim(belge, bicim) for bicim in saklananlar}
    gun = timezone.localdate()
    with transaction.atomic():
        kayit = evrak_servisi.kaydet(
            belge, konu=guncel, bicimler=BICIMLER[kod], donem=donem, donem_anahtari=anahtar
        )
        for bicim in saklananlar:
            evrak_servisi.dosya_ekle(
                kayit,
                cizimler[bicim],
                bicim=bicim,
                dosya_adi=dosya_adi(kod, gun, bicim, donem_anahtari=anahtar),
            )
    return Uretim(kayit=kayit, uyarilar=uyarilar)


def evrak_listesi(konu: models.Model) -> list[GeneratedDocument]:
    """Konunun bu modüldeki geçerli evrak kayıtları (kod sırasıyla, yeni yıl önce)."""
    return list(
        GeneratedDocument.objects.filter(
            subject_type=denetim_izi.model_etiketi(type(konu)),
            subject_id=denetim_izi.kimlik_metni(type(konu), konu.pk),
            doc_type__in=KODLAR,
            status=DocumentStatus.GECERLI,
        ).order_by("doc_type", "-period_key", "-version")
    )


def _okuma_yetkisi(kod: str) -> None:
    """Basan rol belgenin satırını okuyabilmeli (tasarım §4.4.2 "Okuma"); yoksa 403."""
    kim = yazar()
    if (
        kim is None
        or kim.sistem_mi
        or kim.rol not in rol_izinleri.okuyabilen_roller(OKUMA_SATIRLARI[kod])
    ):
        raise RolYetkisiz


def bas(kayit: GeneratedDocument, bicim: str) -> FileResponse:
    """Kaydın dosyasını verir ve `BASIM` satırını yazar (`genel_kurul_evraki.bas` ile aynı kurallar):
    PDF ve Word dosya deposundan okunur, Excel kayıtlı içerikten çizilir."""
    kod = str(kayit.doc_type)
    if kod not in KODLAR or bicim not in kayit.formats:
        raise Http404
    _okuma_yetkisi(kod)
    gun = timezone.localdate(kayit.generated_at)
    ad = dosya_adi(kod, gun, bicim, donem_anahtari=str(kayit.period_key))
    if bicim in gke.SAKLANAN_BICIMLER:
        ek = kayit.ekler().filter(mime=evrak_servisi.BICIM_TURLERI[bicim]).last()
        if ek is None:
            raise Http404
        yanit = dosya_deposu.indirme_yaniti(ek, dosya_adi=ad)
        ozet = str(ek.sha256)
    else:
        icerik = gke._cizim(evrak_servisi.yeniden_ciz(kayit), bicim)
        yanit = gke.indirme_yaniti(icerik, dosya_adi=ad, mime=gke.MIME_TURLERI[bicim])
        ozet = hashlib.sha256(icerik).hexdigest()
    with transaction.atomic():
        denetim_izi.basim(
            model=str(kayit.subject_type), object_id=str(kayit.subject_id), kod=kod, sha256=ozet
        )
    return yanit


def giden_kayit_onerisi(kayit: GeneratedDocument) -> dict[str, object]:
    """E65'in gelen-giden evrak kaydı önerisi (`gelen_giden_evrak.giden_kayit_onerisi`); yazmaz."""
    if kayit.doc_type != E65:
        raise ValueError(gelen_giden_evrak.URETILEN_EVRAK_GECERSIZ)
    _okuma_yetkisi(E65)
    return gelen_giden_evrak.giden_kayit_onerisi(kayit)
