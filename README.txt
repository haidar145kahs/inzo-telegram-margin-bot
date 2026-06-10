INZO Telegram Margin Bot

هذا البوت يحسب:
1. الهامش المطلوب
2. أقصى لوت حسب الرصيد

طريقة التشغيل محلياً على جهازك:

1. أنشئ بوت من BotFather:
   - افتح تيليغرام
   - ابحث عن @BotFather
   - اكتب /newbot
   - اختر اسم البوت و username
   - انسخ BOT TOKEN

2. ثبت Python 3.10 أو أحدث.

3. افتح Terminal داخل فولدر المشروع وشغل:

   pip install -r requirements.txt

4. انسخ ملف .env.example وسمّه .env

   Windows:
   copy .env.example .env

   Mac/Linux:
   cp .env.example .env

5. افتح ملف .env وحط التوكن:

   BOT_TOKEN=YOUR_TOKEN_HERE

6. شغل البوت:

   python bot.py

7. افتح البوت على تيليغرام واكتب:

   /start

النشر 24/7:
يمكن رفعه على Render/Railway/VPS كـ worker.
في Render استخدم:
Build Command:
pip install -r requirements.txt

Start Command:
python bot.py

Environment Variable:
BOT_TOKEN = التوكن من BotFather

ملاحظات:
- لا تشارك BOT_TOKEN مع أي شخص.
- إذا انكشف التوكن، من BotFather استخدم /revoke لتوليد توكن جديد.
- أزواج Minor تستخدم معدلات تحويل ثابتة داخل الكود من FIXED_USD_RATES.
