// Yönetim Kurulu Toplantıları ekranı (plan F3 F3a-4b): liste, ders ayları, olağanüstü çağrı ve kural sürümü
// bandı, adresteki toplantı, planlama, katılım (günün kadrosu), sonuç (gerekçe akışı), iptal, kararın bütün
// yolu, yarım metin, sakat karar, sayfa fotoğrafı, düşme önerisi, rol süzmesi ve kapanmış dönem. Veriler
// uydurmadır.

import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter, useLocation } from "react-router-dom";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { ApiError } from "../../lib/api";
import { ConfirmProvider } from "../../ui/ConfirmProvider";
import { SnackbarProvider } from "../../ui/SnackbarProvider";
import type { BirlikDonemi } from "../birlik-donemi/api";
import { DUSME_PENCERESI_BASLIGI } from "../organlar/metinler";
import type { Uyelik } from "../organlar/api";
import type { YetenekAdi } from "../oturum/api";
import { SALT_OKUR_ILETISI } from "../oturum/RolKapisi";
import { YetkiDegeri, hazirYetki } from "../oturum/yetki";
import { GEREKCEYLE_KAYDET, GEREKCE_ETIKETI } from "../uyum/metinler";
import type { Karar, ToplantiListesi, YkToplantisi } from "./api";

const ykMock = vi.hoisted(() => ({
  liste: vi.fn(),
  planla: vi.fn(),
  katilim: vi.fn(),
  sonuc: vi.fn(),
  iptal: vi.fn(),
  taslakEkle: vi.fn(),
  sakatKarar: vi.fn(),
  kararDuzelt: vi.fn(),
  kararSonucu: vi.fn(),
  kararIptal: vi.fn(),
  deftereIsle: vi.fn(),
  defterYeriniDuzelt: vi.fn(),
  sayfaFotografi: vi.fn(),
}));
vi.mock("./api", async (importOriginal) => ({
  ...(await importOriginal<typeof import("./api")>()),
  ykToplantiApi: ykMock,
}));

const organlarMock = vi.hoisted(() => ({ kadro: vi.fn(), uyelikler: vi.fn(), dusur: vi.fn() }));
vi.mock("../organlar/api", async (importOriginal) => ({
  ...(await importOriginal<typeof import("../organlar/api")>()),
  organlarApi: organlarMock,
}));

const donemMock = vi.hoisted(() => ({ donemler: vi.fn() }));
vi.mock("../birlik-donemi/api", async (importOriginal) => ({
  ...(await importOriginal<typeof import("../birlik-donemi/api")>()),
  birlikDonemiApi: donemMock,
}));

const defterMock = vi.hoisted(() => ({ kararDefterleri: vi.fn() }));
vi.mock("../defterler/api", async (importOriginal) => ({
  ...(await importOriginal<typeof import("../defterler/api")>()),
  defterlerApi: defterMock,
}));

const evrakMock = vi.hoisted(() => ({
  liste: vi.fn(),
  uret: vi.fn(),
  dosya: vi.fn(),
  toplantiListesi: vi.fn(),
  toplantiUret: vi.fn(),
}));
vi.mock("../evrak/api", async (importOriginal) => ({
  ...(await importOriginal<typeof import("../evrak/api")>()),
  evrakApi: evrakMock,
  toplantiEvraki: (id: number) => ({
    anahtar: `yk-toplanti/${id}`,
    liste: () => evrakMock.toplantiListesi(id),
    uret: () => evrakMock.toplantiUret(id),
  }),
}));

const ekMock = vi.hoisted(() => ({ ekIndir: vi.fn() }));
vi.mock("../genel-kurul/api", async (importOriginal) => ({
  ...(await importOriginal<typeof import("../genel-kurul/api")>()),
  genelKurulApi: ekMock,
}));

const kaydetMock = vi.hoisted(() => ({ saveBlob: vi.fn() }));
vi.mock("../../lib/download", async (importOriginal) => ({
  ...(await importOriginal<typeof import("../../lib/download")>()),
  saveBlob: kaydetMock.saveBlob,
}));

const yarimMock = vi.hoisted(() => ({ oku: vi.fn(), kaydet: vi.fn(), temizle: vi.fn() }));
vi.mock("../uyum/api", () => ({ yarimMetinApi: yarimMock }));

import { KARAR_METNI_UST } from "./KararMetniPencereleri";
import { kararEylemleri } from "./ToplantiAyrintisi";
import YkToplantilariPage from "./YkToplantilariPage";
import { gununKadrosu, katilimGovdesi } from "./kadro";
import * as M from "./metinler";
import { KARAR_METNI_BAGLAMI } from "./yarimMetin";

const DONEM: BirlikDonemi = {
  id: 3,
  name: "2026-2027 birlik dönemi",
  school_year: 1,
  start_date: "2026-10-10",
  end_date: null,
  status: "ACIK",
  program_start_date: "2026-11-11",
  opened_by_assembly: null,
  transition_completed_on: null,
  yk_meeting_day_rule: "",
  kural_paketi: { paket: "OAB-2023.12", rev: 3 },
  kural_kopyasi_tutuyor: true,
};
const KAPALI: BirlikDonemi = {
  ...DONEM,
  id: 2,
  name: "2025-2026 birlik dönemi",
  status: "KAPANDI",
};

function uye(id: number, ad: string, ek: Partial<Uyelik> = {}): Uyelik {
  return {
    id,
    term: 3,
    person: id + 100,
    person_name: ad,
    organ: "YK",
    role: "UYE",
    seat_type: "ASIL",
    seat_group: "",
    seat_order: null,
    elected_by: "GENEL_KURUL",
    source: "DEVRALINAN",
    evidence_note: "",
    representation: "",
    mem_approval_no: "",
    status: "SECILDI",
    start_date: "2026-10-10",
    end_date: null,
    votes: null,
    promoted_on: null,
    promoted_by_decision: null,
    representative_decision: null,
    drop_kind: "",
    eligibility_declared_on: null,
    single_birlik_declared_on: null,
    expertise_required: false,
    eligibility_bar: "YOK",
    eligibility_bar_found_on: null,
    retained_until_assembly: false,
    external_assignment_start: null,
    external_assignment_end: null,
    ...ek,
  };
}

const NUR = uye(11, "Uydurnur Örnekkaya");
const GUL = uye(12, "Uydurgül Denemeoğlu");
const DUSEN = uye(13, "Uydurcan Eskikaya", { status: "DUSTU", end_date: "2026-11-20" });
const YEDEKTEN = uye(14, "Uydurhan Sınamacı", { seat_type: "YEDEK", promoted_on: "2026-11-20" });
const YEDEK = uye(15, "Uydurnaz Yedekoğlu", { seat_type: "YEDEK" });
const UYELER = [NUR, GUL, DUSEN, YEDEKTEN, YEDEK];

function karar(id: number, ek: Partial<Karar> = {}): Karar {
  return {
    id,
    meeting: 12,
    kind: "OLAGAN",
    status: "TASLAK",
    text: "Uydurma karar metni.",
    votes_for: null,
    votes_against: null,
    dissent: "",
    decision_date: null,
    book: null,
    decision_no: null,
    page_no: null,
    entered_at: null,
    page_photo: null,
    amends: null,
    ...ek,
  };
}
const KABUL = karar(21, { status: "KABUL_EDILDI", votes_for: 4, votes_against: 1 });
const DEFTERDE = karar(22, {
  status: "DEFTERE_ISLENDI",
  votes_for: 5,
  votes_against: 0,
  book: 7,
  decision_no: 9,
  page_no: 14,
  entered_at: "2026-11-05",
  page_photo: 77,
});

function toplanti(ek: Partial<YkToplantisi> = {}): YkToplantisi {
  return {
    id: 12,
    term: 3,
    meeting_no: 2,
    kind: "AYLIK",
    scheduled_at: "2026-11-10T15:30:00+03:00",
    held_at: null,
    place: "Uydurma salon",
    agenda: "Birinci madde\nİkinci madde",
    status: "PLANLANDI",
    cancel_reason: "",
    katilim: [],
    katilan: null,
    kararlar: [],
    ...ek,
  };
}
const KAPANISTA: BirlikDonemi = { ...KAPALI, status: "KAPANISTA", end_date: "2026-11-15" };
const YAPILAN: Partial<YkToplantisi> = {
  status: "YAPILDI",
  katilan: 1,
  held_at: "2026-11-10T15:45:00+03:00",
  katilim: [
    { membership: 11, present: true, excused: false },
    { membership: 12, present: false, excused: true },
    { membership: 13, present: false, excused: false },
  ],
};

function liste(toplantilar: YkToplantisi[], ek: Partial<ToplantiListesi> = {}): ToplantiListesi {
  return {
    toplantilar,
    aylar: [],
    olaganustu_cagri: null,
    baslangic_gundemi: ["Uydurma gündem bir", "Uydurma gündem iki"],
    kural_surumu_guncellenmeli: false,
    ...ek,
  };
}

const YONETICI: YetenekAdi[] = ["yk_toplanti_yazma", "uyelik_dusurme", "kural_surumu_guncelleme"];
const SEKRETER: YetenekAdi[] = [
  "yk_toplanti_yazma",
  "karar_defteri_yazma",
  "yk_toplanti_evraki",
  "uyelik_dusurme",
];

function Adres() {
  const { pathname, search } = useLocation();
  return <output data-testid="adres">{pathname + search}</output>;
}

function bas(yetenekler: readonly YetenekAdi[] = SEKRETER, yol = "/yonetim-kurulu") {
  return render(
    <YetkiDegeri value={hazirYetki(yetenekler)}>
      <MemoryRouter initialEntries={[yol]}>
        <SnackbarProvider>
          <ConfirmProvider>
            <YkToplantilariPage />
            <Adres />
          </ConfirmProvider>
        </SnackbarProvider>
      </MemoryRouter>
    </YetkiDegeri>,
  );
}
/** Ayrıntıyı doğrudan adresle açar. */
async function ayrinti(t: YkToplantisi, yetenekler: readonly YetenekAdi[] = SEKRETER) {
  ykMock.liste.mockResolvedValue(liste([t]));
  bas(yetenekler, `/yonetim-kurulu?toplanti=${t.id}`);
  await screen.findByRole("heading", { name: M.BILGILER_BASLIGI });
}
const yanit = (t: YkToplantisi) => ({ toplanti: t, oneriler: [] });
const pencere = () => screen.getByRole("dialog");
const dugme = (ad: string | RegExp) => screen.getByRole("button", { name: ad });
const kaydet = () => userEvent.click(within(pencere()).getByRole("button", { name: "Kaydet" }));
const GEREKCE_ISTEGI = new ApiError(
  400,
  "gerekce_gerekli",
  "Uydurma uyarı; gerekçe yazın (md. 13/3).",
);

beforeEach(() => {
  ykMock.liste.mockResolvedValue(liste([toplanti()]));
  donemMock.donemler.mockResolvedValue([DONEM]);
  organlarMock.kadro.mockResolvedValue({ oneriler: [] });
  organlarMock.uyelikler.mockResolvedValue(UYELER);
  evrakMock.liste.mockResolvedValue([]);
  evrakMock.toplantiListesi.mockResolvedValue([]);
  defterMock.kararDefterleri.mockResolvedValue({
    defterler: [
      {
        id: 7,
        status: "KULLANIMDA",
        certified_by: "NOTER",
        certified_on: "2026-09-01",
        certification_no: "Uydurma-1",
        page_count: 100,
        opened_on: "2026-09-01",
        closed_on: null,
        last_no_before_program: null,
        last_page_before_program: null,
        siradaki_no: 10,
        son_sayfa: 15,
      },
    ],
    varsayilan: 7,
  });
  yarimMock.oku.mockResolvedValue(null);
  yarimMock.kaydet.mockResolvedValue(undefined);
  yarimMock.temizle.mockResolvedValue(undefined);
  kaydetMock.saveBlob.mockResolvedValue("kaydedildi");
});
afterEach(() => {
  vi.resetAllMocks();
});

describe("günün kadrosu", () => {
  it("sonradan başlayan ve çağrılmamış yedek girmez; o gün düşen ve o gün çağrılan girer", () => {
    expect(gununKadrosu(UYELER, "2026-11-10")).toEqual([NUR, GUL, DUSEN]);
    expect(gununKadrosu(UYELER, "2026-11-20")).toEqual([NUR, GUL, DUSEN, YEDEKTEN]);
    expect(gununKadrosu(UYELER, "2026-11-21")).toEqual([NUR, GUL, YEDEKTEN]);
  });
  it("seçilmemiş üyenin satırı gönderilmez", () => {
    expect(katilimGovdesi([NUR, GUL, DUSEN], { 11: "KATILDI", 12: "OZURLU", 13: "" })).toEqual([
      { membership: 11, present: true, excused: false },
      { membership: 12, present: false, excused: true },
    ]);
  });
});

describe("kararın eylemleri", () => {
  const hepsi = { yazar: true, defter: true, duzeltme: true };
  it("reddedilen ve iptal edilen kararda eylem yok; kabul edilen iptal edilemez", () => {
    expect(kararEylemleri({ status: "REDDEDILDI" }, { status: "YAPILDI" }, hepsi)).toEqual([]);
    expect(kararEylemleri({ status: "IPTAL" }, { status: "YAPILDI" }, hepsi)).toEqual([]);
    expect(kararEylemleri({ status: "KABUL_EDILDI" }, { status: "YAPILDI" }, hepsi)).toEqual([
      "defterYeri",
      "duzelt",
    ]);
  });
  it("taslağın sonucu yalnız yapılmış toplantıda girilir", () => {
    expect(kararEylemleri({ status: "TASLAK" }, { status: "PLANLANDI" }, hepsi)).not.toContain(
      "kararSonucu",
    );
    expect(kararEylemleri({ status: "TASLAK" }, { status: "YAPILDI" }, hepsi)).toContain(
      "kararSonucu",
    );
  });
});

describe("liste", () => {
  it("toplantılar, aylar ve çağrı bandı; satır adresi değiştirir, geri dönülür", async () => {
    ykMock.liste.mockResolvedValue(
      liste([toplanti(), toplanti({ id: 11, meeting_no: 1, kind: "GOREV_BOLUMU", ...YAPILAN })], {
        aylar: [
          {
            ay: "2026-11-01",
            durum: "TOPLANTI_YOK",
            metin: "Uydurma ay uyarısı.",
            son_gun: "2026-11-30",
          },
        ],
        olaganustu_cagri: {
          tetik_gunu: "2026-11-20",
          son_gun: "2026-12-20",
          cagrildi: false,
          gecikti: true,
          metin: "Uydurma süre uyarısı (md. 13/8).",
          atif: "md. 13/8",
        },
      }),
    );
    bas();
    expect(await screen.findByText("Görev bölümü")).toBeInTheDocument();
    expect(screen.getByText("Kasım 2026")).toBeInTheDocument();
    expect(screen.getByText("Uydurma ay uyarısı.")).toBeInTheDocument();
    expect(screen.getByText(/son gün 20.12.2026/)).toBeInTheDocument();
    expect(screen.getByText(/Uydurma süre uyarısı/)).toBeInTheDocument();
    expect(screen.getByRole("link", { name: M.GENEL_KURUL_AC })).toHaveAttribute(
      "href",
      "/genel-kurul",
    );
    expect(screen.getByText(M.CIZELGE_ADI)).toBeInTheDocument();
    await userEvent.click(dugme(/^2\. toplantı/));
    expect(screen.getByTestId("adres")).toHaveTextContent("?toplanti=12");
    await userEvent.click(dugme(M.DUGME_LISTEYE_DON));
    expect(screen.getByTestId("adres")).toHaveTextContent(/^\/yonetim-kurulu$/);
  });

  it("dönem yoksa toplantılar okunmaz", async () => {
    donemMock.donemler.mockResolvedValue([]);
    bas();
    expect(await screen.findByText("Birlik dönemi açılmadı")).toBeInTheDocument();
    expect(ykMock.liste).not.toHaveBeenCalled();
  });

  it("okunamazsa sunucunun iletisi görünür", async () => {
    ykMock.liste.mockRejectedValue(new ApiError(500, "error", "Uydurma okuma hatası."));
    bas();
    expect(await screen.findByText("Uydurma okuma hatası.")).toBeInTheDocument();
  });

  it("kural sürümü bandı: yetkisi olana yol, olmayana başvuru", async () => {
    ykMock.liste.mockResolvedValue(liste([], { kural_surumu_guncellenmeli: true }));
    const { unmount } = bas(YONETICI);
    expect(await screen.findByRole("link", { name: M.KURAL_SURUMU_AC })).toBeInTheDocument();
    unmount();
    bas(SEKRETER);
    expect(await screen.findByText(M.KURAL_SURUMU_BASVURUN)).toBeInTheDocument();
    expect(screen.queryByRole("link", { name: M.KURAL_SURUMU_AC })).not.toBeInTheDocument();
  });

  it("adresteki toplantı öteki dönemdeyse o dönem açılır; hiçbirinde yoksa söylenir", async () => {
    donemMock.donemler.mockResolvedValue([KAPALI, DONEM]);
    ykMock.liste.mockImplementation(async (d: number) =>
      d === 2 ? liste([toplanti({ id: 5, term: 2, ...YAPILAN })]) : liste([toplanti()]),
    );
    const { unmount } = bas(SEKRETER, "/yonetim-kurulu?toplanti=5");
    expect(await screen.findByRole("heading", { name: M.BILGILER_BASLIGI })).toBeInTheDocument();
    expect(screen.getByRole("combobox")).toHaveValue("2");
    unmount();
    bas(SEKRETER, "/yonetim-kurulu?toplanti=99");
    expect(await screen.findByText(M.TOPLANTI_BULUNAMADI)).toBeInTheDocument();
  });

  it("arama sürerken seçilen dönem geri alınmaz", async () => {
    donemMock.donemler.mockResolvedValue([KAPALI, DONEM]);
    let coz: (l: ToplantiListesi) => void = () => undefined;
    ykMock.liste.mockImplementation((d: number) =>
      d === 2 && ykMock.liste.mock.calls.filter(([x]) => x === 2).length === 1
        ? new Promise<ToplantiListesi>((r) => {
            coz = r;
          })
        : Promise.resolve(liste(d === 2 ? [toplanti({ id: 5, term: 2 })] : [toplanti()])),
    );
    bas(SEKRETER, "/yonetim-kurulu?toplanti=5");
    await waitFor(() => expect(ykMock.liste).toHaveBeenCalledWith(2));
    const secici = screen.getByLabelText(/^Birlik dönemi/);
    // Aynı dönemi yeniden seçmek adresi temizler ve aramayı bırakır.
    fireEvent.change(secici, { target: { value: "3" } });
    await waitFor(() => expect(screen.getByTestId("adres")).not.toHaveTextContent("toplanti="));
    coz(liste([toplanti({ id: 5, term: 2 })]));
    await screen.findByRole("table", { name: M.LISTE_BASLIGI });
    expect(secici).toHaveValue("3");
  });

  it("salt okuyan rolde yazma düğmesi yok", async () => {
    await ayrinti(toplanti({ ...YAPILAN, kararlar: [KABUL, karar(20)] }), []);
    expect(screen.getByText(SALT_OKUR_ILETISI)).toBeInTheDocument();
    for (const ad of [M.DUGME_KATILIM_DUZELT, M.DUGME_TASLAK_EKLE, M.DUGME_SAKAT]) {
      expect(screen.queryByRole("button", { name: ad })).not.toBeInTheDocument();
    }
    expect(screen.queryByRole("button", { name: /^Karar \d/ })).not.toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Belgeyi oluştur" })).not.toBeInTheDocument();
  });

  it("devamsızlık önerisi adla görünür, onay düşme penceresindedir", async () => {
    organlarMock.kadro.mockResolvedValue({
      oneriler: [
        {
          uyelik: 12,
          tur: "DUSURME",
          metin: "Uydurma devamsızlık önerisi (md. 13/6).",
          gun: "2026-11-10",
          drop_kind: "DEVAMSIZLIK",
        },
        { uyelik: 11, tur: "HATIRLATMA", metin: "Başka hatırlatma.", gun: null, drop_kind: "" },
      ],
    });
    bas();
    expect(await screen.findByText(/Uydurma devamsızlık önerisi/)).toBeInTheDocument();
    expect(screen.queryByText(/Başka hatırlatma/)).not.toBeInTheDocument();
    await userEvent.click(dugme(M.dusmeEtiketi("Uydurgül Denemeoğlu")));
    expect(screen.getByRole("dialog", { name: DUSME_PENCERESI_BASLIGI })).toBeInTheDocument();
    expect(organlarMock.dusur).not.toHaveBeenCalled();
  });
});

describe("toplantı", () => {
  it("planla: gündem dolu gelir, zaman yerel farkla gider, yeni toplantı açılır", async () => {
    const yeni = toplanti({ id: 13, meeting_no: 3 });
    ykMock.planla.mockResolvedValue(yanit(yeni));
    bas();
    await userEvent.click(await screen.findByRole("button", { name: M.DUGME_PLANLA }));
    expect(screen.getByLabelText(M.ALAN_GUNDEM)).toHaveValue(
      "Uydurma gündem bir\nUydurma gündem iki",
    );
    await userEvent.click(dugme(M.DUGME_PLANLA_KAYDET));
    expect(screen.getByText(M.ZAMAN_GEREKLI)).toBeInTheDocument();
    expect(ykMock.planla).not.toHaveBeenCalled();
    fireEvent.change(screen.getByLabelText(/Toplantının günü ve saati/), {
      target: { value: "2026-12-08T15:30" },
    });
    await userEvent.type(screen.getByLabelText(M.ALAN_YER), " Salon ");
    ykMock.liste.mockResolvedValue(liste([yeni, toplanti()]));
    await userEvent.click(dugme(M.DUGME_PLANLA_KAYDET));
    await waitFor(() =>
      expect(ykMock.planla).toHaveBeenCalledWith(3, {
        kind: "AYLIK",
        scheduled_at: "2026-12-08T15:30:00+03:00",
        place: "Salon",
        agenda: "Uydurma gündem bir\nUydurma gündem iki",
      }),
    );
    expect(await screen.findByRole("heading", { name: /^3\. toplantı/ })).toBeInTheDocument();
  });

  it("katılım: her üye seçilmeden gitmez; gün değişince kadro değişir", async () => {
    ykMock.katilim.mockResolvedValue(yanit(toplanti()));
    await ayrinti(toplanti());
    await userEvent.click(dugme(M.DUGME_KATILIM));
    const sec = (ad: string) => within(pencere()).getByLabelText(`${ad} · ${M.KATILIM_BASLIGI}`);
    expect(within(pencere()).queryByText(/Uydurhan Sınamacı/)).not.toBeInTheDocument();
    await kaydet();
    expect(screen.getByText(M.KATILIM_EKSIK)).toBeInTheDocument();
    fireEvent.change(screen.getByLabelText(/^Toplantının günü/), {
      target: { value: "2026-11-21" },
    });
    expect(within(pencere()).queryByText(/Uydurcan Eskikaya/)).not.toBeInTheDocument();
    await userEvent.selectOptions(sec("Uydurnur Örnekkaya"), M.KATILDI);
    await userEvent.selectOptions(sec("Uydurgül Denemeoğlu"), M.OZURLU);
    await userEvent.selectOptions(sec("Uydurhan Sınamacı"), M.OZURSUZ);
    await kaydet();
    await waitFor(() =>
      expect(ykMock.katilim).toHaveBeenCalledWith(12, {
        held_on: "2026-11-21",
        katilim: [
          { membership: 11, present: true, excused: false },
          { membership: 12, present: false, excused: true },
          { membership: 14, present: false, excused: false },
        ],
      }),
    );
  });

  it("o gün düşen üyenin satırı boş bırakılabilir", async () => {
    ykMock.katilim.mockResolvedValue(yanit(toplanti()));
    await ayrinti(toplanti());
    await userEvent.click(dugme(M.DUGME_KATILIM));
    fireEvent.change(screen.getByLabelText(/^Toplantının günü/), {
      target: { value: "2026-11-20" },
    });
    for (const u of [NUR, GUL, YEDEKTEN]) {
      await userEvent.selectOptions(
        screen.getByLabelText(`${u.person_name} · ${M.KATILIM_BASLIGI}`),
        "KATILDI",
      );
    }
    await kaydet();
    await waitFor(() => expect(ykMock.katilim).toHaveBeenCalled());
    const govde = ykMock.katilim.mock.calls[0][1];
    expect(govde.katilim.map((s: { membership: number }) => s.membership)).toEqual([11, 12, 14]);
  });

  it("katılımda girilen başka gün sonuç penceresine taşınır", async () => {
    ykMock.katilim.mockResolvedValue(yanit(toplanti({ katilim: YAPILAN.katilim })));
    ykMock.sonuc.mockResolvedValue(yanit(toplanti(YAPILAN)));
    await ayrinti(toplanti());
    await userEvent.click(dugme(M.DUGME_KATILIM));
    fireEvent.change(screen.getByLabelText(/^Toplantının günü/), {
      target: { value: "2026-11-12" },
    });
    for (const u of [NUR, GUL, DUSEN]) {
      await userEvent.selectOptions(
        screen.getByLabelText(`${u.person_name} · ${M.KATILIM_BASLIGI}`),
        "KATILDI",
      );
    }
    await kaydet();
    await waitFor(() => expect(screen.queryByRole("dialog")).not.toBeInTheDocument());
    await userEvent.click(dugme(M.DUGME_SONUC));
    expect(screen.getByLabelText(/^Toplantının günü ve saati/)).toHaveValue("2026-11-12T15:30");
    await userEvent.selectOptions(screen.getByLabelText(/^Sonuç/), "YAPILDI");
    await kaydet();
    await waitFor(() =>
      expect(ykMock.sonuc).toHaveBeenCalledWith(
        12,
        expect.objectContaining({ held_at: expect.stringContaining("2026-11-12T15:30") }),
      ),
    );
  });

  it("üyeler okunamadıysa kadro boş sanılmaz; yeniden denenir", async () => {
    organlarMock.uyelikler.mockRejectedValueOnce(new ApiError(500, "hata", "Uydurma hata."));
    await ayrinti(toplanti());
    await userEvent.click(dugme(M.DUGME_KATILIM));
    expect(screen.queryByText(M.KADRO_BOS)).not.toBeInTheDocument();
    expect(within(pencere()).getByText(M.KADRO_OKUNAMADI)).toBeInTheDocument();
    expect(within(pencere()).getByRole("button", { name: "Kaydet" })).toBeDisabled();
    await userEvent.click(within(pencere()).getByRole("button", { name: "Yeniden dene" }));
    expect(
      await screen.findByLabelText(`${NUR.person_name} · ${M.KATILIM_BASLIGI}`),
    ).toBeInTheDocument();
  });

  it("kapanıştaki dönemin yarım işi bitirilir, yeni toplantı planlanmaz", async () => {
    donemMock.donemler.mockResolvedValue([KAPANISTA, DONEM]);
    const eski = toplanti({ id: 5, term: 2, kararlar: [karar(20, { meeting: 5 })] });
    ykMock.liste.mockImplementation(async (d: number) => liste(d === 2 ? [eski] : []));
    bas(SEKRETER, "/yonetim-kurulu?toplanti=5");
    await screen.findByRole("heading", { name: M.BILGILER_BASLIGI });
    for (const ad of [
      M.DUGME_SONUC,
      M.DUGME_TOPLANTI_IPTAL,
      M.DUGME_KATILIM,
      M.DUGME_TASLAK_EKLE,
    ]) {
      expect(dugme(ad)).toBeInTheDocument();
    }
    await userEvent.click(dugme(M.DUGME_LISTEYE_DON));
    await screen.findByRole("table", { name: M.LISTE_BASLIGI });
    expect(screen.queryByRole("button", { name: M.DUGME_PLANLA })).not.toBeInTheDocument();
  });

  it("kayıt sürerken Esc pencereyi kapatmaz; ret görünür", async () => {
    let reddet: (e: unknown) => void = () => undefined;
    ykMock.iptal.mockResolvedValue(yanit(toplanti()));
    ykMock.taslakEkle.mockReturnValue(
      new Promise((_, r) => {
        reddet = r;
      }),
    );
    await ayrinti(toplanti());
    await userEvent.click(dugme(M.DUGME_TASLAK_EKLE));
    await kaydet();
    await userEvent.keyboard("{Escape}");
    expect(pencere()).toBeInTheDocument();
    reddet(new ApiError(409, "hata", "Uydurma ret."));
    expect(await screen.findByText(/Uydurma ret/)).toBeInTheDocument();
  });

  it("sonucu yazılmış toplantının katılımı düzeltilirken gün gönderilmez", async () => {
    ykMock.katilim.mockResolvedValue(yanit(toplanti(YAPILAN)));
    await ayrinti(toplanti(YAPILAN));
    await userEvent.click(dugme(M.DUGME_KATILIM_DUZELT));
    await kaydet();
    await waitFor(() => expect(ykMock.katilim).toHaveBeenCalled());
    expect(ykMock.katilim.mock.calls[0][1]).toEqual({ katilim: YAPILAN.katilim });
  });

  it("sonuç: gerekçe istenince kutu açılır, aynı istek gerekçeyle yinelenir", async () => {
    ykMock.sonuc.mockRejectedValueOnce(GEREKCE_ISTEGI);
    ykMock.sonuc.mockResolvedValue(yanit(toplanti(YAPILAN)));
    await ayrinti(toplanti());
    await userEvent.click(dugme(M.DUGME_SONUC));
    await kaydet();
    expect(screen.getByText(M.SONUC_SECIN)).toBeInTheDocument();
    await userEvent.selectOptions(screen.getByLabelText(/^Sonuç/), "YAPILDI");
    await kaydet();
    await userEvent.type(
      await screen.findByLabelText(new RegExp(`^${GEREKCE_ETIKETI}`)),
      "Uydurma gerekçe",
    );
    await userEvent.click(dugme(GEREKCEYLE_KAYDET));
    await waitFor(() =>
      expect(ykMock.sonuc).toHaveBeenLastCalledWith(12, {
        held_at: "2026-11-10T15:30:00+03:00",
        status: "YAPILDI",
        gerekce: "Uydurma gerekçe",
      }),
    );
  });

  it("sunucunun reddi pencerede kalır", async () => {
    ykMock.sonuc.mockRejectedValue(
      new ApiError(400, "validation_error", "Uydurma ret: katılım satırları eksik."),
    );
    await ayrinti(toplanti());
    await userEvent.click(dugme(M.DUGME_SONUC));
    await userEvent.selectOptions(screen.getByLabelText(/^Sonuç/), "YETER_SAYI_YOK");
    await kaydet();
    expect(await within(pencere()).findByText(/Uydurma ret/)).toBeInTheDocument();
  });

  it("iptal gerekçesiz gitmez", async () => {
    ykMock.iptal.mockResolvedValue(yanit(toplanti({ status: "IPTAL" })));
    await ayrinti(toplanti());
    await userEvent.click(dugme(M.DUGME_TOPLANTI_IPTAL));
    await userEvent.click(dugme("İptal et"));
    expect(ykMock.iptal).not.toHaveBeenCalled();
    await userEvent.type(screen.getByLabelText(/İptal gerekçesi/), "Uydurma neden");
    await userEvent.click(dugme("İptal et"));
    await waitFor(() => expect(ykMock.iptal).toHaveBeenCalledWith(12, "Uydurma neden"));
  });

  it("iptal edilmiş toplantı salt okurdur; okunamayan alan boş sanılmaz", async () => {
    await ayrinti(
      toplanti({
        status: "IPTAL",
        cancel_reason: null,
        place: null,
        kararlar: [karar(20, { status: "IPTAL", text: null })],
      }),
    );
    expect(screen.getAllByText(M.OKUNAMADI)).toHaveLength(2);
    expect(screen.getByText(M.METIN_OKUNAMADI)).toBeInTheDocument();
    for (const ad of [M.DUGME_SONUC, M.DUGME_KATILIM, M.DUGME_TASLAK_EKLE, "Belgeyi oluştur"]) {
      expect(screen.queryByRole("button", { name: ad })).not.toBeInTheDocument();
    }
  });
});

describe("karar", () => {
  it("taslak eklenir; görev bölümü türü aylık toplantıda sunulmaz", async () => {
    ykMock.taslakEkle.mockResolvedValue(yanit(toplanti()));
    await ayrinti(toplanti());
    await userEvent.click(dugme(M.DUGME_TASLAK_EKLE));
    const tur = screen.getByLabelText(M.ALAN_KARAR_TURU);
    expect(within(tur).queryByRole("option", { name: "Görev bölümü kararı" })).toBeNull();
    await userEvent.selectOptions(tur, "HARCAMA");
    fireEvent.change(screen.getByLabelText(M.ALAN_KARAR_METNI), {
      target: { value: " Uydurma metin " },
    });
    await kaydet();
    await waitFor(() =>
      expect(ykMock.taslakEkle).toHaveBeenCalledWith(12, {
        kind: "HARCAMA",
        text: "Uydurma metin",
      }),
    );
  });

  it("sınırı aşan metin kesilmez ve gönderilmez", async () => {
    await ayrinti(toplanti());
    await userEvent.click(dugme(M.DUGME_TASLAK_EKLE));
    const uzun = "u".repeat(KARAR_METNI_UST + 5);
    fireEvent.change(screen.getByLabelText(M.ALAN_KARAR_METNI), { target: { value: uzun } });
    await kaydet();
    expect(
      screen.getByText(M.metinUzunMetni(KARAR_METNI_UST, KARAR_METNI_UST + 5)),
    ).toBeInTheDocument();
    expect(screen.getByLabelText(M.ALAN_KARAR_METNI)).toHaveValue(uzun);
    expect(ykMock.taslakEkle).not.toHaveBeenCalled();
  });

  it("sonuç: oylar ve sonuç zorunlu, muhalefet şerhi gider", async () => {
    const t = toplanti({ ...YAPILAN, kararlar: [karar(20)] });
    ykMock.kararSonucu.mockResolvedValue(yanit(t));
    await ayrinti(t);
    await userEvent.click(dugme(`Karar 1 · Olağan karar: ${M.DUGME_KARAR_SONUCU}`));
    expect(within(pencere()).getByText(M.katilanMetni(1))).toBeInTheDocument();
    await kaydet();
    expect(screen.getAllByText(M.OY_GEREKLI)).toHaveLength(2);
    await userEvent.type(screen.getByLabelText(/^Kabul oyu/), "4");
    await userEvent.type(screen.getByLabelText(/^Ret oyu/), "0");
    await userEvent.type(screen.getByLabelText(M.ALAN_MUHALEFET), "Uydurma şerh");
    await userEvent.selectOptions(screen.getByLabelText(/^Kararın sonucu/), "KABUL_EDILDI");
    await kaydet();
    await waitFor(() =>
      expect(ykMock.kararSonucu).toHaveBeenCalledWith(20, {
        status: "KABUL_EDILDI",
        votes_for: 4,
        votes_against: 0,
        dissent: "Uydurma şerh",
      }),
    );
  });

  it("düzeltmede yalnız değişen gider; değişiklik yoksa istek gitmez", async () => {
    const t = toplanti({ ...YAPILAN, kararlar: [KABUL] });
    ykMock.kararDuzelt.mockResolvedValue(yanit(t));
    await ayrinti(t);
    const ac = () => userEvent.click(dugme(new RegExp(M.DUGME_KARAR_DUZELT)));
    await ac();
    await kaydet();
    await waitFor(() => expect(screen.queryByRole("dialog")).not.toBeInTheDocument());
    expect(ykMock.kararDuzelt).not.toHaveBeenCalled();
    await ac();
    await userEvent.clear(screen.getByLabelText(/^Kabul oyu/));
    await userEvent.type(screen.getByLabelText(/^Kabul oyu/), "5");
    await kaydet();
    await waitFor(() => expect(ykMock.kararDuzelt).toHaveBeenCalledWith(21, { votes_for: 5 }));
  });

  it("deftere işlendi: yalnız sekreterde, önerilen yerle; sapmada gerekçe", async () => {
    const t = toplanti({ ...YAPILAN, kararlar: [KABUL] });
    ykMock.deftereIsle.mockRejectedValueOnce(GEREKCE_ISTEGI);
    ykMock.deftereIsle.mockResolvedValue(yanit(t));
    await ayrinti(t);
    await userEvent.click(dugme(/: Deftere işlendi$/));
    expect(await screen.findByDisplayValue("10")).toBeInTheDocument();
    await userEvent.clear(screen.getByLabelText(/^Sayfa/));
    await userEvent.type(screen.getByLabelText(/^Sayfa/), "16");
    await kaydet();
    await userEvent.type(
      await screen.findByLabelText(new RegExp(`^${GEREKCE_ETIKETI}`)),
      "Uydurma",
    );
    await userEvent.click(dugme(GEREKCEYLE_KAYDET));
    await waitFor(() =>
      expect(ykMock.deftereIsle).toHaveBeenLastCalledWith(21, {
        defter: 7,
        decision_no: 10,
        page_no: 16,
        gerekce: "Uydurma",
      }),
    );
  });

  it("defter değişince dokunulmamış yer önerilir, elle yazılan korunur; defter yoksa gitmez", async () => {
    const { defterler } = await defterMock.kararDefterleri();
    const ikinci = { ...defterler[0], id: 8, siradaki_no: 3, son_sayfa: 2 };
    defterMock.kararDefterleri.mockResolvedValue({
      defterler: [...defterler, ikinci],
      varsayilan: 7,
    });
    await ayrinti(toplanti({ ...YAPILAN, kararlar: [KABUL] }));
    await userEvent.click(dugme(/: Deftere işlendi$/));
    expect(await screen.findByDisplayValue("10")).toBeInTheDocument();
    await userEvent.clear(screen.getByLabelText(/^Sayfa/));
    await userEvent.type(screen.getByLabelText(/^Sayfa/), "16");
    await userEvent.selectOptions(screen.getByLabelText(/^Karar defteri \*/), "8");
    expect(screen.getByLabelText(/^Karar defteri sıra no/)).toHaveValue("3");
    expect(screen.getByLabelText(/^Sayfa/)).toHaveValue("16");
    await userEvent.click(dugme("Vazgeç"));

    defterMock.kararDefterleri.mockResolvedValue({ defterler: [], varsayilan: null });
    await userEvent.click(dugme(/: Deftere işlendi$/));
    expect(await screen.findByText(M.DEFTER_YOK)).toBeInTheDocument();
    expect(ykMock.deftereIsle).not.toHaveBeenCalled();
  });

  it("yazılmış muhalefet şerhi ve değişen oy sorulmadan kapanmaz", async () => {
    const t = toplanti({ ...YAPILAN, kararlar: [karar(20), KABUL] });
    await ayrinti(t);
    await userEvent.click(dugme(new RegExp(M.DUGME_KARAR_SONUCU)));
    expect(screen.getByText(M.katilanMetni(1))).toBeInTheDocument();
    await userEvent.type(screen.getByLabelText(M.ALAN_MUHALEFET), "Uydurma şerh");
    await userEvent.keyboard("{Escape}");
    expect(screen.getByText(M.KAPATMA_BASLIGI)).toBeInTheDocument();
    await userEvent.click(dugme(M.DUGME_METNI_BIRAK));
    expect(screen.queryByRole("dialog")).not.toBeInTheDocument();

    await userEvent.click(dugme(new RegExp(M.DUGME_KARAR_DUZELT)));
    await userEvent.type(screen.getByLabelText(/^Ret oyu/), "0");
    await userEvent.keyboard("{Escape}");
    expect(screen.getByText(M.KAPATMA_BASLIGI)).toBeInTheDocument();
  });

  it("program yöneticisi deftere işlendi işareti ve sakat karar göremez", async () => {
    await ayrinti(toplanti({ ...YAPILAN, kararlar: [KABUL] }), YONETICI);
    expect(dugme(new RegExp(M.DUGME_KARAR_DUZELT))).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: /Deftere işlendi/ })).not.toBeInTheDocument();
    expect(screen.queryByRole("button", { name: M.DUGME_SAKAT })).not.toBeInTheDocument();
  });

  it("kapanmış dönemde yalnız defter işaretleri; düzeltme kararı açık dönemin toplantısına", async () => {
    donemMock.donemler.mockResolvedValue([KAPALI, DONEM]);
    const eski = toplanti({ id: 5, term: 2, ...YAPILAN, kararlar: [DEFTERDE, KABUL] });
    ykMock.liste.mockImplementation(async (d: number) =>
      d === 2 ? liste([eski]) : liste([toplanti(), toplanti({ id: 14, status: "IPTAL" })]),
    );
    ykMock.taslakEkle.mockResolvedValue(yanit(toplanti({ kararlar: [karar(30, { amends: 22 })] })));
    bas(SEKRETER, "/yonetim-kurulu?toplanti=5");
    await screen.findByRole("heading", { name: M.BILGILER_BASLIGI });
    for (const ad of [M.DUGME_KATILIM_DUZELT, M.DUGME_TASLAK_EKLE, M.DUGME_SAKAT]) {
      expect(screen.queryByRole("button", { name: ad })).not.toBeInTheDocument();
    }
    expect(screen.queryByRole("button", { name: /Metni ve oyları düzelt/ })).toBeNull();
    expect(dugme(/: Deftere işlendi$/)).toBeInTheDocument();
    expect(dugme(new RegExp(M.DUGME_YER_DUZELT))).toBeInTheDocument();
    await userEvent.click(dugme(new RegExp(M.DUGME_DUZELTME_KARARI)));
    const secici = screen.getByLabelText(/^Düzeltme kararının alınacağı toplantı/);
    await waitFor(() => expect(within(secici).getAllByRole("option")).toHaveLength(2));
    await userEvent.selectOptions(secici, "12");
    await kaydet();
    await waitFor(() =>
      expect(ykMock.taslakEkle).toHaveBeenCalledWith(12, {
        kind: "OLAGAN",
        text: "",
        amends: 22,
      }),
    );
    await waitFor(() => expect(screen.getByTestId("adres")).toHaveTextContent("?toplanti=12"));
  });

  it("defter bilgisi kayıtlı değerlerle dolar", async () => {
    const t = toplanti({ ...YAPILAN, kararlar: [DEFTERDE] });
    ykMock.defterYeriniDuzelt.mockResolvedValue(yanit(t));
    await ayrinti(t);
    await userEvent.click(dugme(new RegExp(M.DUGME_YER_DUZELT)));
    await waitFor(() => expect(screen.getByLabelText(/^Karar defteri \*/)).toHaveValue("7"));
    expect(screen.getByLabelText(/^Karar defteri sıra no/)).toHaveValue("9");
    await kaydet();
    await waitFor(() =>
      expect(ykMock.defterYeriniDuzelt).toHaveBeenCalledWith(22, {
        defter: 7,
        decision_no: 9,
        page_no: 14,
      }),
    );
  });

  it("sakat karar: açıklama zorunlu, geçerli sayılmadığı söylenir", async () => {
    const t = toplanti({
      ...YAPILAN,
      kararlar: [{ ...DEFTERDE, status: "DEFTERDE_SAKAT" }],
    });
    ykMock.sakatKarar.mockResolvedValue(yanit(t));
    await ayrinti(t);
    expect(screen.getByText(M.SAKAT_NOTU)).toBeInTheDocument();
    await userEvent.click(dugme(M.DUGME_SAKAT));
    await screen.findByDisplayValue("10");
    await userEvent.type(screen.getByLabelText(/^Kabul oyu/), "2");
    await userEvent.type(screen.getByLabelText(/^Ret oyu/), "1");
    await kaydet();
    expect(screen.getByText(M.ACIKLAMA_GEREKLI)).toBeInTheDocument();
    expect(ykMock.sakatKarar).not.toHaveBeenCalled();
    await userEvent.type(screen.getByLabelText(/^Açıklama/), "Uydurma açıklama");
    await kaydet();
    await waitFor(() =>
      expect(ykMock.sakatKarar).toHaveBeenCalledWith(12, {
        kind: "OLAGAN",
        votes_for: 2,
        votes_against: 1,
        aciklama: "Uydurma açıklama",
        defter: 7,
        decision_no: 10,
        page_no: 15,
      }),
    );
  });

  it("sayfa fotoğrafı yüklenir ve kaydedilir", async () => {
    ykMock.sayfaFotografi.mockResolvedValue({ id: 78 });
    ekMock.ekIndir.mockResolvedValue({ blob: new Blob(["x"], { type: "image/png" }), ad: null });
    await ayrinti(toplanti({ ...YAPILAN, kararlar: [DEFTERDE] }));
    await userEvent.click(dugme(new RegExp(M.DUGME_FOTOGRAF_KAYDET)));
    await waitFor(() =>
      expect(kaydetMock.saveBlob).toHaveBeenCalledWith(expect.any(Blob), "Ek_77.png"),
    );
    await userEvent.click(dugme(new RegExp(M.DUGME_FOTOGRAF_DEGISTIR)));
    await kaydet();
    expect(screen.getByText(M.DOSYA_SECIN)).toBeInTheDocument();
    const dosya = new File(["x"], "uydurma.png", { type: "image/png" });
    await userEvent.upload(screen.getByLabelText(M.ALAN_DOSYA), dosya);
    await kaydet();
    await waitFor(() => expect(ykMock.sayfaFotografi).toHaveBeenCalledWith(22, dosya));
  });

  it("taslağın iptali", async () => {
    const t = toplanti({ kararlar: [karar(20)] });
    ykMock.kararIptal.mockResolvedValue(yanit(t));
    await ayrinti(t);
    await userEvent.click(dugme(new RegExp(M.DUGME_TASLAK_IPTAL)));
    await userEvent.click(within(pencere()).getByRole("button", { name: M.DUGME_TASLAK_IPTAL }));
    await waitFor(() => expect(ykMock.kararIptal).toHaveBeenCalledWith(20, {}));
  });
});

describe("yarım kalan karar metni", () => {
  const ac = async () => {
    await ayrinti(toplanti());
    await userEvent.click(dugme(M.DUGME_TASLAK_EKLE));
  };
  const alan = () => screen.getByLabelText(M.ALAN_KARAR_METNI);
  const yaz = (metin: string) => fireEvent.change(alan(), { target: { value: metin } });
  const KALAN = { metin: "Yarım uydurma", baglam: KARAR_METNI_BAGLAMI, guncelleme: "" };

  it("alana kendiliğinden konmaz; kullanılınca gelir, kayıttan sonra silinir", async () => {
    yarimMock.oku.mockResolvedValue(KALAN);
    ykMock.taslakEkle.mockResolvedValue(yanit(toplanti()));
    await ac();
    expect(await screen.findByText("Yarım uydurma")).toBeInTheDocument();
    expect(alan()).toHaveValue("");
    await userEvent.click(dugme(M.DUGME_YARIM_KULLAN));
    expect(alan()).toHaveValue("Yarım uydurma");
    await kaydet();
    await waitFor(() => expect(yarimMock.temizle).toHaveBeenCalledWith(KARAR_METNI_BAGLAMI));
  });

  it("başka kutunun yarım metni teklif edilmez ve silinmez", async () => {
    yarimMock.oku.mockResolvedValue({ ...KALAN, baglam: "yonetim_kurulu.karar_sonucu" });
    ykMock.taslakEkle.mockResolvedValue(yanit(toplanti()));
    await ac();
    await kaydet();
    await waitFor(() => expect(screen.queryByRole("dialog")).not.toBeInTheDocument());
    expect(screen.queryByText("Yarım uydurma")).not.toBeInTheDocument();
    expect(yarimMock.temizle).not.toHaveBeenCalled();
  });

  it("sığmayan metin alanda kalır, not görünür; kısalınca yeniden saklanır", async () => {
    yarimMock.kaydet.mockRejectedValueOnce(new ApiError(400, "validation_error", "Uzun."));
    await ac();
    const uzun = "u".repeat(KARAR_METNI_UST + 1);
    yaz(uzun);
    const not = await screen.findByText(M.YARIM_METIN_SIGMIYOR, {}, { timeout: 3000 });
    expect(alan()).toHaveValue(uzun);
    yaz("kısa");
    await waitFor(() => expect(not).not.toBeInTheDocument(), { timeout: 3000 });
    expect(yarimMock.kaydet).toHaveBeenLastCalledWith("kısa", KARAR_METNI_BAGLAMI);
  });

  it("çözülmeden kapanan teklif geri yazılır", async () => {
    yarimMock.oku.mockResolvedValue(KALAN);
    await ac();
    await screen.findByText("Yarım uydurma");
    yaz("yeni metin");
    await waitFor(
      () => expect(yarimMock.kaydet).toHaveBeenCalledWith("yeni metin", KARAR_METNI_BAGLAMI),
      { timeout: 3000 },
    );
    await userEvent.click(dugme("Vazgeç"));
    await userEvent.click(dugme(M.DUGME_METNI_BIRAK));
    await waitFor(() =>
      expect(yarimMock.kaydet).toHaveBeenLastCalledWith("Yarım uydurma", KARAR_METNI_BAGLAMI),
    );
    expect(yarimMock.temizle).not.toHaveBeenCalled();
  });

  it("yazılmış metin varken Esc pencereyi kapatmaz, sorar", async () => {
    await ac();
    yaz("yeni metin");
    alan().focus();
    await userEvent.keyboard("{Escape}");
    expect(screen.getByText(M.KAPATMA_BASLIGI)).toBeInTheDocument();
    await userEvent.click(dugme(M.DUGME_YAZMAYA_DON));
    expect(alan()).toHaveFocus();
    expect(alan()).toHaveValue("yeni metin");
    expect(screen.queryByText(M.KAPATMA_BASLIGI)).not.toBeInTheDocument();
  });
});
