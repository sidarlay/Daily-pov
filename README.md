# Daily POV
Günde 4 kez çalışır, Buffer sırasını 10 videoda tutar; günde 25 video çıkar. Buffer, saatinde telefona bildirim yollar; müziği seçip paylaşan sizsiniz.

## Bir kerelik kurulum
1. GitHub'da `daily-pov` adlı **Public** bir depo açın, bu dosyaları yükleyin.
2. **Settings > Pages > Source**: "GitHub Actions" seçin.
3. **Settings > Secrets and variables > Actions > New repository secret** ile iki anahtar ekleyin:
   - `PIXABAY_KEY` (pixabay.com/api/docs)
   - `BUFFER_KEY` (Buffer ayarları > API)
4. **Actions > Videolar > Run workflow**, adet 1 ile deneyin.

Depo herkese açıktır: yazı listesi ve videolar görünür, anahtarlar görünmez.

## Değiştirmek
- `liste.csv`: yazılar ve klip araması. `ayarlar.json`: günlük sayı, süre.
- `yayin` değeri `automatic` yapılırsa Buffer sormadan, müziksiz paylaşır.
