# Projeyi anlayarak teslim et — Türkçe çalışma notu

## 1. Ne yaptık?
Telefon yerine bir JSON mesajı gönderiyoruz. FastAPI mesajı alıyor. `dialogue.py` içindeki kurallar ad, hizmet ve saati yakalıyor. SQLite bu bilgileri saklıyor. Kullanıcı açıkça "yes" derse randevu oluşturuluyor. Yerel takvimde ikinci bir randevu aynı saat aralığına denk gelirse reddediliyor.

## 2. Hangi dosyayı neden açmalıyım?
- `app/main.py`: uygulamanın girişleri (API), veri kayıtları ve randevu kararları. `inbound` fonksiyonunu bul. Önce çağrı kimliği, sonra tekrar kontrolü, sonra konuşma durumu, en son takvim çağrısı geliyor.
- `app/dialogue.py`: konuşma kuralları. `collect` metinden alanları çıkarır; `prompt` hangi sorunun sorulacağını belirler. LLM kullanılmıyor, bu nedenle bilgisayarın çok az kaynak harcar.
- `app/calendar.py`: dış takvimle HTTP iletişimi. `book` fonksiyonu JSON gönderir, sonucu doğrular. Başarısızsa sahte onay vermez.
- `tests/test_booking.py`: örnek girdiler ve beklenen sonuçlar. `assert` koşulu yanlışsa test başarısız olur.
- `app/demo.html`: tarayıcıdaki arayüz. JavaScript `fetch` ile Python API'ye istekte bulunur.

## 3. PowerShell komutları
`python -m venv .venv` ayrı Python ortamı kurar. `pip install` kütüphaneleri yükler. `pytest` otomatik kontrolleri çalıştırır. `uvicorn` Python uygulamasını yerel web sunucusu olarak başlatır. `127.0.0.1` kendi bilgisayarındır. `8000` bağlantı noktasıdır.

## 4. Mülakat için kendin dene
1. Tarayıcıda 3 adımlı demoyu çalıştır. Yanıt JSON'undaki `status`, `turn`, `booking_id` alanlarına bak.
2. İlk mesajda yalnız hizmeti söyle; ad ve zaman sorulduğunu gözlemle.
3. "no" de; takvim kaydı olmamalı.
4. Aynı tarih ve saatte başka çağrı oluştur; ilk randevuya çakışırsa yeni saat sorulmalı.
5. `tests/test_booking.py` dosyasında bir beklenen sonucu geçici olarak değiştir; pytest'in neden hata verdiğini açıkla. Değişikliği geri alıp testleri yeniden çalıştır.
6. `dialogue.py` içindeki `SERVICES` listesini ve UI örneğini incele. Yeni bir hizmet eklemeyi dene; test yaz, sonra değişikliği geri al ya da README'yi güncelle.

## 5. İngilizce, dürüst teknik anlatım
"I built a small FastAPI service that simulates an inbound call. It collects three fields, asks for confirmation, and stores the call state in SQLite. I chose a deterministic conversation policy instead of an LLM because the task is narrow and I wanted a predictable, testable flow. Duplicate webhook deliveries are handled using event IDs. The local calendar rejects overlapping bookings. The external Cal.com adapter only confirms an accepted booking and does not automatically retry ambiguous outcomes."

Gerçek dış takvim testi yapılana kadar sonuna şunu ekle: "The external adapter has been tested with mocked HTTP responses; the live calendar verification is still pending." Kendi anladığın kısımları anlat. Yardım aldığın yerleri sorarlarsa dürüstçe belirt. Görev sadece teknik demo, gerçek sesli arama veya üretim sistemi değildir.

## V3: Randevudan sonra konuşma neden devam ediyor?

`booked` artık konuşmanın sonu değil. `rescheduling` yeni saat toplar, `awaiting_reschedule_confirmation` yeni saati onaylatır. Eski randevu değişmeden bekler. `awaiting_cancel_confirmation` ise iptal için ayrıca izin ister. Kullanıcı hayır derse mevcut randevu korunur. `needs_review` sunucunun uzak takvimde işlemin gerçekleşip gerçekleşmediğini kesin olarak bilemediği durumdur; otomatik tekrar yapılmaz.

`language.py` yazım hatası ve eş anlamlıları dönüştürür; `local_nlu.py` isteğe bağlı olarak yerel Ollama modelinden sadece açıklama önerisi alır. Kararı ve gerçek takvim işlemini `main.py` içindeki Python kontrol kodu gerçekleştirir. Testler gerçek müşteri verisi değildir.
