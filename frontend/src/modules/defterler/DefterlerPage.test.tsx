// Defterler ekranı (plan F3 §6.1): iki defterin yazanı ayrıdır (rol süzmesi ve salt okur notu); tasdik
// uyarısı defterin türüne göredir (md. 23/2); düzeltmede yalnız değişen alan gider; yalnız geçerli durum
// geçişi çizilir; gerekçe, geçiş kilidi ve sunucunun reddi ekranda görünür. Veriler UYDURMADIR.

import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { ApiError } from "../../lib/api";
import { todayIso } from "../../lib/format";
import { SnackbarProvider } from "../../ui/SnackbarProvider";
import type { EvrakDefteri } from "../gelen-giden-evrak/api";
import { SALT_OKUR_ILETISI } from "../oturum/RolKapisi";
import { YetkiDegeri, hazirYetki } from "../oturum/yetki";
import type { KararDefteri } from "./api";

const defterlerMock = vi.hoisted(() => ({
  kararDefterleri: vi.fn(),
  kararDefteriKaydet: vi.fn(),
  kararDefteriDuzelt: vi.fn(),
  kararDefteriDurumu: vi.fn(),
  evrakDefteriDuzelt: vi.fn(),
  evrakDefteriDurumu: vi.fn(),
}));
vi.mock("./api", () => ({ defterlerApi: defterlerMock }));

const gelenGidenMock = vi.hoisted(() => ({ defterler: vi.fn(), defterKaydet: vi.fn() }));
vi.mock("../gelen-giden-evrak/api", () => ({ gelenGidenApi: gelenGidenMock }));

const yarimMetinMock = vi.hoisted(() => ({ oku: vi.fn(), kaydet: vi.fn(), temizle: vi.fn() }));
vi.mock("../uyum/api", () => ({ yarimMetinApi: yarimMetinMock }));

import DefterlerPage from "./DefterlerPage";
import {
  DEFTERLER_ACIKLAMASI,
  DEFTERLER_OKUNAMADI_TR,
  DEFTER_IPTAL_BASLIGI,
  DEFTER_YOK_TR,
  DOLDU_BASLIGI,
  DUGME_ARSIV,
  DUGME_DOLDU,
  DUGME_DUZELT,
  DUGME_DUZELTMEYI_KAYDET,
  DUGME_IPTAL,
  DUGME_KARAR_DEFTERI,
  DURUM_KAYDEDILDI,
  SAYFA_SAYISI_GECERSIZ,
  TARIH_YARIM,
  TASDIK_BASKA_MAKAM,
  TASDIK_EKSIK,
} from "./metinler";

const KARAR: KararDefteri = {
  id: 5,
  status: "KULLANIMDA",
  certified_by: "NOTER",
  certified_on: "2026-09-01",
  certification_no: "44",
  page_count: 100,
  opened_on: "2026-09-02",
  closed_on: null,
  last_no_before_program: 12,
  last_page_before_program: 20,
  siradaki_no: 16,
  son_sayfa: 27,
};

const EVRAK: EvrakDefteri = {
  id: 2,
  status: "KULLANIMDA",
  certified_by: "IL_ILCE_MEM",
  certified_on: "2026-09-03",
  certification_no: "12",
  page_count: 50,
  opened_on: "2026-09-04",
  closed_on: null,
  last_no_before_program: null,
  siradaki_no: 3,
};

const KARAR_ADI = "02.09.2026 günü açılan defter";
const EVRAK_ADI = "04.09.2026 günü açılan defter";

function bas(yetenekler: string[]) {
  return render(
    <YetkiDegeri value={hazirYetki(yetenekler)}>
      <MemoryRouter>
        <SnackbarProvider>
          <DefterlerPage />
        </SnackbarProvider>
      </MemoryRouter>
    </YetkiDegeri>,
  );
}

const SEKRETER = ["karar_defteri_yazma", "evrak_kaydi"];
const karar = () => screen.getByRole("region", { name: "Karar Defteri" });
const evrak = () => screen.getByRole("region", { name: "Gelen-Giden Evrak Defteri" });

beforeEach(() => {
  defterlerMock.kararDefterleri.mockResolvedValue({ defterler: [KARAR], varsayilan: 5 });
  gelenGidenMock.defterler.mockResolvedValue({ defterler: [EVRAK], varsayilan: 2 });
  yarimMetinMock.oku.mockResolvedValue(null);
  yarimMetinMock.kaydet.mockResolvedValue(undefined);
  yarimMetinMock.temizle.mockResolvedValue(undefined);
});

afterEach(() => {
  vi.clearAllMocks();
});

describe("Defterler", () => {
  it("iki defterin tasdiki, sayfası, numarası; konum cümlesi; tasdiki tamken uyarı yok", async () => {
    bas(SEKRETER);
    expect(screen.getByText(DEFTERLER_ACIKLAMASI)).toHaveTextContent(
      "Program bu defterlerin yerine geçmez: kararlar karar defterine el ile yazılarak imzalanır (md. 13/5)",
    );
    expect(await screen.findByText(KARAR_ADI)).toBeInTheDocument();
    expect(await screen.findByText(EVRAK_ADI)).toBeInTheDocument();
    const deger = (bolum: HTMLElement, etiket: string) =>
      within(bolum).getByText(etiket).nextElementSibling;
    expect(deger(karar(), "Sıradaki karar sıra no'su")).toHaveTextContent("16");
    expect(deger(karar(), "Son kararın sayfası")).toHaveTextContent("27");
    expect(deger(karar(), "Tasdik eden makam")).toHaveTextContent("Noter");
    expect(deger(karar(), "Tasdik günü")).toHaveTextContent("01.09.2026");
    expect(deger(evrak(), "Bu yılın sıradaki numarası")).toHaveTextContent(
      `${new Date().getFullYear()}/3`,
    );
    expect(screen.queryByText(TASDIK_EKSIK)).toBeNull();
  });

  it("rol süzmesi: her defteri kendi yazanı düzenler; okuyan rolde tek not, düğme yok", async () => {
    const { unmount } = bas(["evrak_kaydi"]);
    await screen.findByText(KARAR_ADI);
    await screen.findByText(EVRAK_ADI);
    expect(within(karar()).queryByRole("button")).toBeNull();
    expect(within(karar()).getByText(SALT_OKUR_ILETISI)).toBeInTheDocument();
    expect(within(evrak()).queryByText(SALT_OKUR_ILETISI)).toBeNull();
    expect(
      within(evrak()).getByRole("button", { name: `${DUGME_DUZELT}: ${EVRAK_ADI}` }),
    ).toBeInTheDocument();
    unmount();
    bas(["son_oturum_onay"]);
    await screen.findByText(KARAR_ADI);
    await screen.findByText(EVRAK_ADI);
    expect(screen.queryByRole("button")).toBeNull();
    expect(screen.getAllByText(SALT_OKUR_ILETISI)).toHaveLength(1);
  });

  it("tasdik uyarısı: günü eksik ya da makamı başka defterde çıkar, iptal edilmişte çıkmaz", async () => {
    defterlerMock.kararDefterleri.mockResolvedValue({
      defterler: [
        { ...KARAR, certified_on: null },
        { ...KARAR, id: 6, opened_on: null, certified_by: "", status: "IPTAL" },
      ],
      varsayilan: 5,
    });
    gelenGidenMock.defterler.mockResolvedValue({
      defterler: [{ ...EVRAK, certified_by: "NOTER" }],
      varsayilan: 2,
    });
    bas(SEKRETER);
    expect(await screen.findByText(TASDIK_EKSIK)).toBeInTheDocument();
    expect(await screen.findByText(TASDIK_BASKA_MAKAM.evrak)).toBeInTheDocument();
    expect(screen.getAllByText("Dayanak: md. 23/2")).toHaveLength(2);
    // İptal edilmiş defterin düğmesi yoktur.
    expect(
      screen.queryByRole("button", { name: `${DUGME_DUZELT}: Açılış günü girilmemiş defter` }),
    ).toBeNull();
  });

  it("karar defteri kaydı: sayılar denetlenir, eksik tasdikte gerekçeyle gider, liste yenilenir", async () => {
    const user = userEvent.setup();
    defterlerMock.kararDefterleri.mockResolvedValue({ defterler: [], varsayilan: null });
    defterlerMock.kararDefteriKaydet
      .mockRejectedValueOnce(
        new ApiError(
          400,
          "gerekce_gerekli",
          "Bu kayıt için gerekçe yazılmalıdır. Uydurma tasdik uyarısı (md. 23/2).",
        ),
      )
      .mockResolvedValueOnce(KARAR);
    bas(SEKRETER);
    expect(await screen.findByText(DEFTER_YOK_TR.karar)).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: DUGME_KARAR_DEFTERI }));
    const pencere = screen.getByRole("dialog");
    expect(within(pencere).getByLabelText("Tasdik eden makam")).toHaveValue("NOTER");
    await user.type(within(pencere).getByLabelText("Sayfa sayısı"), "0");
    await user.click(within(pencere).getByRole("button", { name: DUGME_KARAR_DEFTERI }));
    expect(within(pencere).getByText(SAYFA_SAYISI_GECERSIZ)).toBeInTheDocument();
    expect(defterlerMock.kararDefteriKaydet).not.toHaveBeenCalled();
    await user.clear(within(pencere).getByLabelText("Sayfa sayısı"));
    await user.type(within(pencere).getByLabelText("Programdan önceki son karar sıra no'su"), "0");
    await user.type(within(pencere).getByLabelText("Programdan önceki son sayfa"), "20");
    await user.click(within(pencere).getByRole("button", { name: DUGME_KARAR_DEFTERI }));
    const govde = {
      certified_by: "NOTER",
      certified_on: null,
      certification_no: "",
      page_count: null,
      opened_on: null,
      last_no_before_program: 0,
      last_page_before_program: 20,
    };
    expect(defterlerMock.kararDefteriKaydet).toHaveBeenLastCalledWith(govde);
    await user.type(await within(pencere).findByLabelText(/^Gerekçe/), "Uydurma: noterde.");
    defterlerMock.kararDefterleri.mockResolvedValue({ defterler: [KARAR], varsayilan: 5 });
    await user.click(within(pencere).getByRole("button", { name: "Gerekçeyle kaydet" }));
    expect(defterlerMock.kararDefteriKaydet).toHaveBeenLastCalledWith({
      ...govde,
      gerekce: "Uydurma: noterde.",
    });
    expect(await screen.findByText(KARAR_ADI)).toBeInTheDocument();
    expect(screen.queryByRole("dialog")).toBeNull();
  });

  it("düzeltmede yalnız değişen alan gider; değişiklik yoksa istek gitmez", async () => {
    const user = userEvent.setup();
    defterlerMock.evrakDefteriDuzelt.mockResolvedValue(EVRAK);
    bas(SEKRETER);
    const dugme = await screen.findByRole("button", { name: `${DUGME_DUZELT}: ${EVRAK_ADI}` });
    await user.click(dugme);
    await user.click(screen.getByRole("button", { name: DUGME_DUZELTMEYI_KAYDET }));
    await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull());
    expect(defterlerMock.evrakDefteriDuzelt).not.toHaveBeenCalled();
    await user.click(dugme);
    const pencere = screen.getByRole("dialog", { name: DUGME_DUZELT });
    expect(within(pencere).queryByLabelText("Programdan önceki son sıra no")).toBeNull();
    fireEvent.change(within(pencere).getByLabelText("Tasdik günü"), {
      target: { value: "2026-09-10" },
    });
    await user.click(within(pencere).getByRole("button", { name: DUGME_DUZELTMEYI_KAYDET }));
    expect(defterlerMock.evrakDefteriDuzelt).toHaveBeenCalledWith(2, {
      certified_on: "2026-09-10",
    });
    expect(defterlerMock.kararDefteriDuzelt).not.toHaveBeenCalled();
    await waitFor(() => expect(gelenGidenMock.defterler).toHaveBeenCalledTimes(2));
  });

  it("yarım bırakılan tarih kayıtlı günü silmez", async () => {
    const user = userEvent.setup();
    bas(SEKRETER);
    await user.click(await screen.findByRole("button", { name: `${DUGME_DUZELT}: ${KARAR_ADI}` }));
    const pencere = screen.getByRole("dialog");
    const alan = within(pencere).getByLabelText("Tasdik günü");
    fireEvent.change(alan, { target: { value: "" } });
    Object.defineProperty(alan, "validity", { value: { badInput: true } });
    await user.click(within(pencere).getByRole("button", { name: DUGME_DUZELTMEYI_KAYDET }));
    expect(within(pencere).getByText(TARIH_YARIM)).toBeInTheDocument();
    expect(defterlerMock.kararDefteriDuzelt).not.toHaveBeenCalled();
  });

  it("durum: kullanımdaki defter doldu olur, dolan arşive kalkar; başka geçiş çizilmez", async () => {
    const user = userEvent.setup();
    const dolu: KararDefteri = { ...KARAR, status: "DOLDU", closed_on: todayIso() };
    defterlerMock.kararDefteriDurumu.mockResolvedValue(dolu);
    bas(["karar_defteri_yazma"]);
    const ad = (d: string) => ({ name: `${d}: ${KARAR_ADI}` });
    await user.click(await screen.findByRole("button", ad(DUGME_DOLDU)));
    expect(screen.queryByRole("button", ad(DUGME_ARSIV))).toBeNull();
    defterlerMock.kararDefterleri.mockResolvedValue({ defterler: [dolu], varsayilan: null });
    const pencere = screen.getByRole("dialog", { name: DOLDU_BASLIGI });
    await user.click(within(pencere).getByRole("button", { name: DUGME_DOLDU }));
    expect(defterlerMock.kararDefteriDurumu).toHaveBeenLastCalledWith(5, {
      status: "DOLDU",
      closed_on: todayIso(),
    });
    expect(await screen.findByText(DURUM_KAYDEDILDI)).toBeInTheDocument();
    await user.click(await screen.findByRole("button", ad(DUGME_ARSIV)));
    expect(screen.queryByRole("button", ad(DUGME_DOLDU))).toBeNull();
    expect(screen.queryByRole("button", ad(DUGME_IPTAL))).toBeNull();
    await user.click(within(screen.getByRole("dialog")).getByRole("button", { name: DUGME_ARSIV }));
    expect(defterlerMock.kararDefteriDurumu).toHaveBeenLastCalledWith(5, { status: "ARSIVDE" });
  });

  it("iptal gerekçe ister; geçiş kilidi ve kayıtlı defterin reddi pencerede görünür", async () => {
    const user = userEvent.setup();
    defterlerMock.kararDefteriDurumu
      .mockRejectedValueOnce(new ApiError(409, "gecis_kapali", "Uydurma: geçiş tamamlandı."))
      .mockRejectedValueOnce(new ApiError(400, "invalid", "Uydurma: defterde kayıt var."));
    bas(["karar_defteri_yazma"]);
    await user.click(await screen.findByRole("button", { name: `${DUGME_IPTAL}: ${KARAR_ADI}` }));
    const pencere = screen.getByRole("dialog", { name: DEFTER_IPTAL_BASLIGI });
    const iptalEt = within(pencere).getByRole("button", { name: "İptal et" });
    await user.click(iptalEt);
    expect(within(pencere).getByRole("alert")).toHaveTextContent("İptal gerekçesi yazın.");
    expect(defterlerMock.kararDefteriDurumu).not.toHaveBeenCalled();
    await user.type(within(pencere).getByLabelText(/İptal gerekçesi/), "Uydurma: yanlış defter.");
    await user.click(iptalEt);
    expect(defterlerMock.kararDefteriDurumu).toHaveBeenCalledWith(5, {
      status: "IPTAL",
      cancel_reason: "Uydurma: yanlış defter.",
    });
    expect(await within(pencere).findByText("Uydurma: geçiş tamamlandı.")).toBeInTheDocument();
    await user.click(iptalEt);
    expect(await within(pencere).findByText("Uydurma: defterde kayıt var.")).toBeInTheDocument();
  });

  it("bir listenin okunamaması öteki defteri kapatmaz", async () => {
    defterlerMock.kararDefterleri.mockRejectedValue(new Error("ağ"));
    bas(SEKRETER);
    expect(await screen.findByRole("alert")).toHaveTextContent(DEFTERLER_OKUNAMADI_TR.karar);
    expect(await screen.findByText(EVRAK_ADI)).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: DUGME_KARAR_DEFTERI })).toBeNull();
  });
});
