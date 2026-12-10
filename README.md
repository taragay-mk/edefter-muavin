# edefter-muavin

GİB e-Defter **GL-COR XBRL** formatındaki Yevmiye `.zip` arşivlerini ve doğrudan `.xml` dosyalarını okuyup:

1. Tüm dönemleri tek bir birleşik **Muavin** Excel dosyasında (`Muavin_<ilkAy>-<sonAy>.xlsx`) toplar,
2. Tarih, Fiş No, Kebir/Alt Hesap, Borç/Alacak ve kaynak izlenebilirliği (`Kaynak ZIP`, `Kaynak Dosya`) sütunlarıyla biçimlendirir,
3. Terminalde `rich` ile arşiv bazlı özet tablo ve **Borç / Alacak denge kontrolü** sunar.

---

## Kurulum

### Linux (CachyOS / Arch)
```bash
# uv kurulumu (yoksa)
sudo pacman -S uv

# Global CLI olarak kur
uv tool install git+https://github.com/taragay-mk/edefter-muavin.git
```

### Windows 11 (PowerShell)
```powershell
# uv kurulumu (yoksa)
winget install --id=astral-sh.uv -e

# Global CLI olarak kur
uv tool install git+https://github.com/taragay-mk/edefter-muavin.git
```

---

## Kullanım

İşlenecek `.zip` ve/veya `.xml` dosyalarının bulunduğu klasöre geçip çalıştırın:

```bash
# Mevcut klasördeki tüm ZIP ve Yevmiye XML dosyalarını işle
edefter-muavin

# Farklı giriş klasörü ve çıktı dosyası belirterek (12+ ZIP onayını atla)
edefter-muavin --input-dir ./edefter_arsiv --output ./Muavin_2026.xlsx --yes
```

### Desteklenen Giriş Yapısı
* **ZIP arşivleri:** İçinde `{VKN}/{YYYY}/{MM}/{VKN}-{YYYYMM}-Y-{SIRA}.xml` yol yapısındaki dosyalar otomatik bulunur (`-YB-` Yevmiye Beratı/Bilgileri dosyaları otomatik hariç tutulur).
  * Örnek: `1234567890/2026/01/1234567890-202601-Y-000000.xml`
* **Düz XML dosyaları:** Çalışma klasöründeki `{VKN}-{YYYYMM}-Y-{SIRA}.xml` (veya `-YB-` içermeyen yevmiye `.xml`) dosyaları doğrudan okunur.
* **Büyük toplu işlem onayı:** Klasörde 12'den fazla kaynak varsa başlamadan önce onay istenir (`--yes` / `-y` ile atlanabilir).

---

## Çıktı Yapısı

Oluşturulan Excel dosyası tek bir **Muavin** sayfası içerir ve **Tarih → Fiş No** sırasıyla artan dizilir:

| Sütun | Kaynak XML Alanı | Açıklama |
|---|---|---|
| Tarih | `gl-cor:postingDate` | Satır muhasebe tarihi (`GG.AA.YYYY`) |
| Fiş No | `gl-cor:entryNumber` | Yevmiye fiş numarası |
| Kebir Kodu | `gl-cor:accountMainID` | Ana hesap kodu |
| Hesap Kodu | `gl-cor:accountSubID` | Alt hesap kodu (yoksa ana hesap kodu) |
| Hesap Adı | `gl-cor:accountSubDescription` | Alt hesap adı (yoksa ana hesap adı) |
| Açıklama | `gl-cor:detailComment` | Satır açıklaması (yoksa `entryComment`) |
| Borç | `gl-cor:amount` (`D`) | Borç tutarı |
| Alacak | `gl-cor:amount` (`C`) | Alacak tutarı |
| Kaynak ZIP | — | Verinin geldiği ZIP adı (düz XML ise `-`) |
| Kaynak Dosya | — | Verinin geldiği XML dosya adı |

---

## Kalite Kontrol Listesi

- [ ] Terminal raporunda tüm beklenen ZIP/XML kaynakları `✓` durumunda
- [ ] Özet panelinde `✓ Denge sağlandı` görünüyor (Borç = Alacak, tolerans ≤ 0,01)
- [ ] Çıktı dosyası adı (`Muavin_<ilkAy>-<sonAy>.xlsx`) beklenen aralığı gösteriyor
- [ ] Excel satır sayısı terminaldeki "Toplam satır" değeriyle eşleşiyor
- [ ] Varsa sarı uyarı bloğundaki `Geçersiz tutar` / `PARSE HATASI` kayıtları incelendi

## Sorun Giderme

| Belirti | Olası Sebep | Çözüm |
|---|---|---|
| `✗ DENGE HATASI` | Eksik/bozuk ZIP veya geçersiz tutar (`0,00` alınan satır) | Uyarı bloğundaki fişleri inceleyin; ilgili ZIP'i e-Defter portalından yeniden indirin. |
| `✗ Eşleşen XML yok` | ZIP içi yol `VKN/YYYY/MM/...-Y-...xml` yapısına uymuyor | Arşiv içeriğini kontrol edin; GİB yevmiye ZIP'i olduğunu doğrulayın. |
| `Geçersiz tutar` uyarısı | `gl-cor:amount` sayısal değil | Fiş numarasını kaynak muhasebe sisteminde teyit edin. |
| `✗ Geçersiz ZIP` | Bozuk veya eksik inmiş arşiv | ZIP dosyasını yeniden indirin. |

---

## Geliştirme & Yerel Kontroller

```bash
uv sync --dev
uv run ruff check src tests
uv run ruff format --check src tests
uv run pytest -v
```

## Lisans

MIT
