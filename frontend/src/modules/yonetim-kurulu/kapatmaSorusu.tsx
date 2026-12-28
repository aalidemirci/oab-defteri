// Kaydedilmemiş metin varken kapatmayı sorar. Soru pencerenin içindedir: üst üste iki pencere aynı Esc ve
// Tab tuşunu birlikte yakalar.

import { useCallback, useEffect, useRef, useState } from "react";
import type { ReactNode } from "react";

import Button from "../../ui/Button";
import * as M from "./metinler";

const YAZI_ALANI = "input, select, textarea";

export function useKapatmaSorusu(kirli: boolean, kapat: () => void) {
  const [soruluyor, setSoruluyor] = useState(false);
  const bantRef = useRef<HTMLDivElement>(null);
  /** Sorudan önce yazılan alan: "Yazmaya devam et" odağı ona geri verir. */
  const oncekiAlan = useRef<HTMLElement | null>(null);
  const pencere = useRef<Element | null>(null);

  useEffect(() => {
    // Odak düğmeye geçer; pencerenin kaydırma alanı da onunla başa gelir.
    if (!soruluyor) return;
    pencere.current = bantRef.current?.closest('[role="dialog"]') ?? null;
    bantRef.current?.querySelector("button")?.focus();
  }, [soruluyor]);

  const iste = useCallback(() => {
    if (!kirli) {
      kapat();
      return;
    }
    const odak = document.activeElement;
    if (odak instanceof HTMLElement && odak.matches(YAZI_ALANI)) oncekiAlan.current = odak;
    setSoruluyor(true);
  }, [kirli, kapat]);

  const devam = () => {
    const onceki = oncekiAlan.current;
    const alan =
      onceki !== null && pencere.current?.contains(onceki)
        ? onceki
        : pencere.current?.querySelector<HTMLElement>("textarea");
    alan?.focus();
    setSoruluyor(false);
  };
  /** Kayıt başlarken soru kalkar: süren kaydın penceresi kapatılmaz. */
  const kaldir = useCallback(() => setSoruluyor(false), []);

  const bant: ReactNode = soruluyor && (
    <div
      ref={bantRef}
      role="alert"
      className="space-y-2 rounded-shape-sm bg-tertiary-container px-4 py-3 text-on-tertiary-container"
    >
      <p className="text-label-large">{M.KAPATMA_BASLIGI}</p>
      <p className="text-body-medium">{M.KAPATMA_METNI}</p>
      <div className="flex flex-wrap gap-2">
        <Button variant="tonal" onClick={devam}>
          {M.DUGME_YAZMAYA_DON}
        </Button>
        <Button variant="text" onClick={kapat}>
          {M.DUGME_METNI_BIRAK}
        </Button>
      </div>
    </div>
  );
  return { iste, kaldir, bant };
}
