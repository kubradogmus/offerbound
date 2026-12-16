<p align="center"><a href="README.md">English</a> · <b>Türkçe</b></p>

# Offerbound

**Daha az başvur, önemli olanlara daha iyi hazırlan.**

Offerbound, iş aramanın çoğu aracın atladığı kısmı için ücretsiz ve açık kaynak bir araç seti: mülakata hazırlanmak. Hikâyelerini sayaçla ve mülakatçı sesiyle sesli prova edersin, herhangi bir iş ilanını kendi deneyiminden cevaplanmış olası sorulara çevirirsin, başvurularını, dürtmelerini ve takiplerini tek yerde tutarsın.

- 🌐 **Web sitesi:** tarayıcıda çalışır, kurulum yok. Verilerin kendi tarayıcında kalır.
- 🤖 **AI CLI modları:** Claude Code, Codex ve diğer AI kodlama CLI'leri için isteğe bağlı talimatlar: CV uyarlama, günlük başvuru rutini, mock interview ve dahası.
- 🔒 **Dürüst tasarım:** cevaplar yalnızca senin yazıp onayladığın hikâyelerden üretilir. Hiçbir şey uydurulmaz.

## Neden

İş arayanlar en kötü kısmın başvurudan sonraki sessizlik olduğunu söylüyor, işe alımcılar ise AI ile yazılmış başvurulara boğuluyor. Çözüm daha fazla başvuru değil. Offerbound daha az ama daha iyi başvuru göndermene, istediğin işleri takip etmene ve mülakata ezberlenmiş elli cevap yerine prova edilmiş beş hikâyeyle girmene yardım eder.

[career-ops](https://github.com/career-ops-hq/career-ops) gibi iş bulma araçlarını tamamlar: onlar rolü bulup değerlendirmene, Offerbound mülakatı kazanmana yardım eder.

## Özellikler

| | Ne yapar |
|---|---|
| **Deneme mülakatı** | Sorular arka arkaya gelir, sesli cevaplarsın, sonra gerçekten ne söylediğinin değerlendirmesi çıkar: en çok kullandığın kelimeler (alternatifleriyle), kullandığın ve ilanda olup söylemediğin terimler, STAR kapsamı, dolgu kelimeler, hız ve süre. Claude içinde her cevaba geri bildirim ve en olası takip sorusu da gelir; tek tıkla çalışabilirsin. Google'ın [Interview Warmup](https://grow.google/certificates/interview-warmup/) aracı gibi, ama her rol ya da hazırladığın iş için. |
| **Pratik** | Tek tek soru, iki dakikalık sayaç, uygun hikâye, 1–5 öz değerlendirme ve gidişat. |
| **Mülakatçı sesi** | Her soruyu sesli okur. |
| **Cevap transkripti** | Sesli cevabını yazıya döker; dakikadaki kelimeyi, dolgu kelimelerini ve sayı kullanıp kullanmadığını gösterir. |
| **İşe hazırlık** | İlanı yapıştır: her madde için olası soru, hikâye bankandan cevap, boşluklar ve dürüst köprü cevapları. Tek tıkla pratik destesine dönüşür. |
| **Hikâye bankası** | STAR hikâyeleri + role bağlayan tek cümle. Altı gerçek, anonimleştirilmiş hikâye ve başka rollerden örneklerle gelir. |
| **İş kuyruğu** | Başvuru rutininin bulduğu roller. *Apply* ya da *Skip* seç; rutin seçtiklerine otomatik başvurur. |
| **Başvurular** | Mükerrer uyarısı, huni, dürtme bekleyenler. CSV ile içe ve dışa aktarma. |
| **Playbook** | AI kodlama aracıyla canlı alıştırma için 8 adım, cevap kalıpları, dürtme mesajı ve hikâyelerinden mock interview prompt'u. |
| **Mülakatlar ve cevaplar** | Gmail'de cevap bekleyen iş başvurusu e-postalarını bulur, Google Takvim'deki boş saatlerini çıkarır ve uygun saatleri öneren ya da onaylayan bir cevap taslağı yazar. Asla göndermez: taslağı düzenler, kopyalar ya da Gmail'e taslak olarak kaydedip kendin gönderirsin. Yaklaşan mülakatları da listeler ve tek tıkla hazırlığa götürür. |

## Otomatik başvuru

`profile.md` içindeki `auto_submit` ayarı:
- `off` (varsayılan): her şeyi hazırlar, hiçbir şey göndermez.
- `selected`: yeni ilanlar İş kuyruğuna düşer; işaretlediklerine bir sonraki çalıştırmada otomatik başvurulur.
- `all`: filtreden ve mükerrer kontrolünden geçen her ilana otomatik başvurur.

Hiçbir seviyede şifre girilmez, hesap açılmaz, CAPTCHA çözülmez, ödeme yapılmaz, deneyim uydurulmaz.

## Hızlı başlangıç

Sadece site: canlı demoyu aç ya da `index.html` dosyasını tarayıcıda aç.

AI CLI ile:
```bash
git clone https://github.com/<github-kullanici-adin>/offerbound.git
cd offerbound
cp templates/profile.example.md profile.md
cp templates/stories.example.md stories.md
cp templates/cv.example.json cv.json
claude
```

## Lisans
MIT.

## Testler ve eval'ler

```bash
npm install
npm test              # 30 birim ve uçtan uca test (Playwright), internetsiz
npm run evals         # golden set gerçek komutlarla (ANTHROPIC_API_KEY gerekir)
npm run evals:replay  # kayıtlı model cevaplarını yeniden puanla, anahtar gerekmez
```

**Eval'ler.** `evals/golden.json` dört yapay zekâ özelliği için 13 kurgusal örnek içerir: sesli cevabı STAR hikâyesine çevirme, cevap bekleyen iş e-postalarını bulma, takvimdeki boş saatlerle cevap taslağı yazma ve CV uyarlama. `evals/graders.js` her cevabı sabit kurallarla kontrol eder: uydurma sayı ya da araç yok, uydurma sonuç yok, yalnızca boş saatler öneriliyor, CV'deki roller aynı kalıyor, eksikler açıkça yazılıyor.

Son çalıştırma (7 Aralık 2026, uygulama içinde Claude): **13/13 örnek, 71/71 kontrol**.

