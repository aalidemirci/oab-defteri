// Toplantı gününün kadrosu: sunucunun `kurullar.o_gun_gorevde_mi` koşulunun karşılığı (seçilme, çağrı ve
// düşme günleri dahil). Görev bölümü penceresinin `toplantiKadrosu`'ndan ayrıdır: o, düştüğü gün
// toplantıya katılan üyeyi almaz.

import type { KatilimSatiri, Uyelik } from "../organlar/api";

export type Katilim = "KATILDI" | "OZURLU" | "OZURSUZ";

const baslangic = (u: Uyelik) => u.promoted_on ?? u.start_date;

/** O gün görevdeki asıl üyeler. */
export function gununKadrosu(uyelikler: readonly Uyelik[], gun: string): Uyelik[] {
  return uyelikler.filter((u) => {
    if (u.status !== "SECILDI" && u.status !== "DUSTU") return false;
    if (u.seat_type !== "ASIL" && u.promoted_on === null) return false;
    const ilk = baslangic(u);
    return (ilk === null || ilk <= gun) && (u.end_date === null || u.end_date >= gun);
  });
}

/** Üyeliği o gün başlayan ya da sona eren üye: toplantının önce mi sonra mı yapıldığı bilinmez, satırı
 * isteğe bağlıdır (kadronun tamlığını sunucu denetler). */
export function oGunDegisti(u: Uyelik, gun: string): boolean {
  return baslangic(u) === gun || u.end_date === gun;
}

/** Kayıtlı katılım satırlarından pencerenin seçimi. */
export function kayitliSecim(satirlar: readonly KatilimSatiri[]): Record<number, Katilim> {
  return Object.fromEntries(
    satirlar.map((s) => [s.membership, s.present ? "KATILDI" : s.excused ? "OZURLU" : "OZURSUZ"]),
  );
}

/** Seçimden gövdenin satırları; seçilmemiş üye gönderilmez. */
export function katilimGovdesi(
  kadro: readonly Uyelik[],
  secim: Readonly<Record<number, Katilim | "">>,
): KatilimSatiri[] {
  return kadro.flatMap((u) => {
    const deger = secim[u.id];
    if (!deger) return [];
    return [{ membership: u.id, present: deger === "KATILDI", excused: deger === "OZURLU" }];
  });
}
