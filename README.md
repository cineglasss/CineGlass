<div dir="rtl">

# CineGlass

واجهة محلية للأفلام والمسلسلات بواجهة زجاجية داكنة مبنية على FastAPI. تستخدم TVmaze للبيانات الوصفية، وتتصل اختيارياً بـ `walterwhite-69/Moviebox-API` لاستخراج مصادر التشغيل.

![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB?logo=python) ![FastAPI](https://img.shields.io/badge/FastAPI-local-009688?logo=fastapi) ![License](https://img.shields.io/badge/License-MIT-blue)

> تنبيه: مستودع Moviebox-API مؤرشف للقراءة فقط منذ 14 نوفمبر 2026. ويذكر README الخاص به: “It doesnt work properly, Moviebox blocking the bypass”. لذلك قد يتعطل البحث أو تشغيل الفيديو عند تغيير المصدر الخارجي.

## المميزات
- بحث موحد في Moviebox وTVmaze مع ملصقات وتقييمات وملخصات TVmaze عند تطابق الاسم.
- تفاصيل المسلسلات والمواسم والحلقات من TVmaze، بدون API Key.
- FastAPI على `0.0.0.0:8000` مع طباعة رابط localhost وLAN.
- محرك Moviebox في بيئة افتراضية مستقلة، ويستمع على `127.0.0.1:8001` فقط.
- وسيط HTTPS للفيديو وHLS، يعيد كتابة روابط قوائم التشغيل النسبية، يمرر Range، ويحوّل SRT إلى WebVTT.
- واجهة عربية زجاجية داكنة ومشغل Plyr مع hls.js واختيار الجودة والترجمة.

## تثبيت سريع
يتطلب Linux أو macOS و`git` وPython 3.10+ مع `venv`:

```bash
curl -fsSL https://raw.githubusercontent.com/cineglasss/CineGlass/main/install.sh | bash -s -- https://github.com/cineglasss/CineGlass.git
```

يثبت CineGlass وMoviebox-API في بيئتين منفصلتين دون root. يثبت المحرك من commit `d840d5d32f9e5c24cb13eacd318f946f84e4756b`.

## التشغيل والاختبار

```bash
cineglass
# افتح http://127.0.0.1:8000
pytest
```

عنوان الشبكة المحلية يظهر في الطرفية. لا تعرض المنفذ للإنترنت أو لشبكة عامة، فالواجهة بلا تسجيل دخول. إذا لم يتوفر المحرك، تبقى بيانات TVmaze متاحة ويتعطل البث.

التشغيل اليدوي من المصدر: `python3 -m venv .venv && . .venv/bin/activate && pip install -e '.[test]' && python -m cineglass.runner`.

## الإعدادات
- `CINEGLASS_HOST` (افتراضياً `0.0.0.0`) و`CINEGLASS_PORT` (`8000`).
- `MOVIEBOX_API_URL` (`http://127.0.0.1:8001` ويجب أن يبقى loopback).
- `CINEGLASS_HOME` و`CINEGLASS_MOVIEBOX_DIR` و`CINEGLASS_MOVIEBOX_PYTHON`.

## ملفات المشروع
```text
cineglass/app.py                 مسارات البحث والتفاصيل والبث
cineglass/metadata_service.py    عميل TVmaze مع cache وإعادة محاولة
cineglass/moviebox_bridge.py    عميل Moviebox API المحلي
cineglass/proxy.py               وسيط الفيديو والترجمة وHLS
cineglass/safety.py              تحقق URL وIP ومعرفات المصدر
cineglass/runner.py              تشغيل المحرك ثم FastAPI
cineglass/static/                CSS وJavaScript
cineglass/templates/index.html   واجهة التطبيق
install.sh                       تثبيت معزول وأمر cineglass
tests/test_logic.py              اختبارات المنطق
```

## الاعتماديات والتراخيص
شيفرة CineGlass مرخصة MIT. Moviebox-API مشروع مستقل مرخص MIT ويحتفظ بإشعاراته عند تثبيته. توثيق TVmaze يذكر CC BY-SA لبيانات API؛ يعرض التطبيق إسناد TVmaze ويجب مراعاة شروط الإسناد والمشاركة بالمثل. حقوق صور الملصقات لمزوديها. Plyr.js 3.7.8 وhls.js 1.5.18 يُحمّلان من jsDelivr وقت التشغيل.

- [TVmaze API](https://www.tvmaze.com/api)
- [Moviebox-API](https://github.com/walterwhite-69/Moviebox-API)

CineGlass لا يستضيف الفيديو ولا يخزنه. استخدم فقط المصادر التي يحق لك الوصول إليها، والتزم بالقوانين وشروط المواقع. وسيط الروابط يقبل HTTPS العام فقط ويرفض عناوين IP المحلية، لكن هذا لا يغني عن جدار ناري ومراجعة أمنية مستقلة.

## حدود التحقق
اختبارات المنطق لا تثبت استخراج فيديو حقيقي من Moviebox. حالة المستودع الخارجي وقيوده موضحة أعلاه. يلزم اختبار التثبيت والبث على جهاز فعلي قبل الاعتماد عليه.

</div>
