// Karar metninin yarım metni (hesabın tek, şifreli kaydı; tasarım §7 "Yarım kalan metin").
//
// * Bağlam karar ya da toplantı taşımaz: metin başka bir karar için yazılmış olabilir. Bu yüzden alana
//   kendiliğinden konmaz, önizlemeyle teklif edilir.
// * Sunucunun yarım metin sınırı karar metninin sınırıdır. Sığmayan yazma pencereyi bozmaz: ekran metnin
//   saklanmadığını söyler, metin alanda kalır; metin kısalınca kayıt kendiliğinden sürer.
// * Teklif çözülmeden pencere kapanırsa ve bu pencere kaydı ezdiyse eski metin geri yazılır.

import { useCallback, useEffect, useRef, useState } from "react";

import { useAutosave } from "../../hooks/useAutosave";
import { ApiError } from "../../lib/api";
import { yarimMetinApi } from "../uyum/api";

export const KARAR_METNI_BAGLAMI = "yonetim_kurulu.karar_metni";

export interface YarimMetinDurumu {
  /** Önceki pencereden kalan metin (yoksa null). */
  teklif: string | null;
  /** Son yazılan metin sunucunun sınırına sığmadı. */
  sigmiyor: boolean;
  /** Alan değişti: kısa aralıkla saklanır. */
  degisti: (metin: string) => void;
  /** Teklif kullanıldı: metni alana koymak çağıranındır. */
  kullan: () => void;
  /** Teklif silindi. */
  sil: () => void;
  /** Pencere kaydedildi ya da vazgeçildi. */
  bitir: () => void;
}

export function useYarimKararMetni(): YarimMetinDurumu {
  const [teklif, setTeklif] = useState<string | null>(null);
  const [sigmiyor, setSigmiyor] = useState(false);
  const teklifRef = useRef<string | null>(null);
  // Sunucudaki kayıt bu pencerenin mi? (yazdı ya da teklifi kullandı)
  const bizim = useRef(false);
  const kapandi = useRef(false);
  // İlk okuma bitmeden yazılmaz (kendi yazdığımız metin teklif sanılmasın); silme son yazmayı bekler.
  const okuma = useRef<Promise<void>>(Promise.resolve());
  const sonYazma = useRef<Promise<void>>(Promise.resolve());

  useEffect(() => {
    let iptal = false;
    okuma.current = yarimMetinApi
      .oku()
      .then((t) => {
        if (iptal || t === null || t.baglam !== KARAR_METNI_BAGLAMI || !t.metin.trim()) return;
        teklifRef.current = t.metin;
        setTeklif(t.metin);
      })
      .catch(() => undefined);
    return () => {
      iptal = true;
    };
  }, []);

  const kaydet = useCallback((metin: string): Promise<void> => {
    const is = (async () => {
      await okuma.current;
      if (kapandi.current) return;
      try {
        await yarimMetinApi.kaydet(metin, KARAR_METNI_BAGLAMI);
        bizim.current = true;
        setSigmiyor(false);
      } catch (e) {
        // Her yazma metnin bütününü taşır: kaçan yazmayı bir sonraki değişiklik tamamlar.
        if (e instanceof ApiError && e.status === 400) setSigmiyor(true);
      }
    })();
    sonYazma.current = is;
    return is;
  }, []);

  const { notifyChange, markSaved } = useAutosave<{ metin: string }>({
    save: (d) => kaydet(d.metin ?? ""),
  });

  const degisti = useCallback((metin: string) => notifyChange({ metin }), [notifyChange]);

  const teklifiKapat = useCallback(() => {
    teklifRef.current = null;
    setTeklif(null);
  }, []);

  const kullan = useCallback(() => {
    bizim.current = true;
    teklifiKapat();
  }, [teklifiKapat]);

  const sil = useCallback(() => {
    // Kayıt bu pencerenin yeni metniyse eski metin zaten ezilmiştir.
    if (!bizim.current) {
      yarimMetinApi.temizle(KARAR_METNI_BAGLAMI).catch(() => undefined);
    }
    teklifiKapat();
  }, [teklifiKapat]);

  const bitir = useCallback(() => {
    markSaved(); // bekleyen yazma iptal edilir
    kapandi.current = true;
    const eski = teklifRef.current;
    void sonYazma.current
      .then(() => {
        if (!bizim.current) return undefined;
        return eski !== null
          ? yarimMetinApi.kaydet(eski, KARAR_METNI_BAGLAMI)
          : yarimMetinApi.temizle(KARAR_METNI_BAGLAMI);
      })
      .catch(() => undefined);
  }, [markSaved]);

  return { teklif, sigmiyor, degisti, kullan, sil, bitir };
}
