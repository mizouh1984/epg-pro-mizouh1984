<div align="center">

# 📺 EPG PRO mizou1984 (Enigma2)

**إضافة استيراد دليل البرامج الإلكتروني (XMLTV EPG) الاحترافية لأجهزة Enigma2 بواجهة Full-HD 1920x1080**  
*Full-HD 1920x1080 (with automatic 1280x720 HD fallback) Smart XMLTV EPG Importer Plugin for Enigma2 Receivers*

[![Latest Version](https://img.shields.io/github/v/release/mizouh1984/epg-pro-mizouh1984?style=for-the-badge&label=LATEST%20VERSION&color=00d4ff)](https://github.com/mizouh1984/epg-pro-mizouh1984/releases/latest)
[![Release Date](https://img.shields.io/github/release-date/mizouh1984/epg-pro-mizouh1984?style=for-the-badge&label=LAST%20UPDATE&color=0ea5e9)](https://github.com/mizouh1984/epg-pro-mizouh1984/releases/latest)
[![Total Downloads](https://img.shields.io/github/downloads/mizouh1984/epg-pro-mizouh1984/total?style=for-the-badge&label=TOTAL%20DOWNLOADS&color=7c3aed)](https://github.com/mizouh1984/epg-pro-mizouh1984/releases)
[![Latest Downloads](https://img.shields.io/github/downloads/mizouh1984/epg-pro-mizouh1984/latest/total?style=for-the-badge&label=LATEST%20DOWNLOADS&color=10b981)](https://github.com/mizouh1984/epg-pro-mizouh1984/releases/latest)
[![Platform](https://img.shields.io/badge/Enigma2-OE2.0%20%7C%20OE2.5%20%7C%20OE2.6%20%7C%20Python%202%2F3-orange?style=for-the-badge)](#)

🌐 **[الموقع الرسمي وصفحة التحميل المباشر | Official Website & Live Stats](https://mizouh1984.github.io/epg-pro-mizouh1984/)**  
📦 **[تحميل أحدث إصدار مباشرة | Download Latest Release](https://github.com/mizouh1984/epg-pro-mizouh1984/releases/latest)**

</div>

---

## 📖 نظرة عامة | Overview

**EPG PRO mizou1984** هي إضافة متكاملة وخفيفة الوزن مصممة لأجهزة الاستقبال العاملة بنظام **Enigma2**، تتيح جلب وتحديث دليل البرامج الإلكتروني (**XMLTV EPG**) بدقة وسرعة عالية مع محرك معالجة متطور في الذاكرة (Delta + Streaming RAM Parser) دون استهلاك موارد المعالج أو تجميد الواجهة.

> **EPG PRO mizou1984** is a lightweight, high-performance XMLTV EPG Importer plugin built for **Enigma2** receivers. It opens directly into an interactive Bouquet Checklist, automatically detects your configured satellites, and supports one-click OTA updates from GitHub.

---

## ✨ المميزات الرئيسية | Key Features

| الميزة / Feature | الوصف التقني / Description |
| :--- | :--- |
| 📋 **قائمة اختيار الباقات الذكية** <br> *Bouquet & Channel Selector* | عند فتح الإضافة تظهر قائمة الباقات لاختيار وتفعيل ما يناسبك بسرعة، مع فتح الإعدادات المتقدمة عبر زر **`MENU`**. |
| 🔄 **التحديث المباشر بضغطة زر (`INFO` OTA)** <br> *One-Click GitHub OTA Update* | زر مخصص (`INFO` / `EPG`) للتحقق من أحدث إصدار وتحديث الإضافة وقوائم القنوات والمصادر مباشرة من GitHub. |
| 🛰️ **المزامنة الذكية حسب الأقمار** <br> *Satellite-Aware EPG Sync (`SatelliteScanner.py`)* | قراءة ملف `/etc/enigma2/lamedb` وإعدادات التيونر تلقائياً لجلب دليل البرامج للأقمار المثبتة على جهازك فقط. |
| ⚡ **الجلب التلقائي عند التنقل** <br> *On-Channel-Press (On-Zap) Auto-Fetch* | بمجرد الوقوف على قناة لا تحتوي على بيانات EPG، تقوم الإضافة بجلب بيانات القمر الخاص بها في الخلفية تلقائياً. |
| 🌍 **دعم متعدد اللغات (6 لغات مدمجة)** <br> *Multi-Language Support* | العربية (`ar`)، الإنجليزية (`en`)، الفرنسية (`fr`)، الألمانية (`de`)، الإسبانية (`es`)، والتركية (`tr`) بتبديل فوري. |
| 🖥️ **واجهة Full-HD متكاملة وتوافق شامل** <br> *Universal Enigma2 Skin & Compatibility* | سكينات مدمجة بدقة **1920x1080 Full-HD** مع التحويل التلقائي إلى **1280x720 HD**، وتوافق كامل مع Python 2 و Python 3. |

---

## 📡 الباقات المدعومة مسبقاً | Preloaded EPG Bouquets (43 Channels/Groups)

- 🌍 **الشرق الأوسط وشمال أفريقيا (MENA):** `beIN Sports MENA` • `MBC Group` • `SSC & Gulf Sports` • `OSN`
- 🇪🇺 **الباقات الأوروبية والعالمية:** `Canal+ France` • `Sky UK` • `Sky Deutschland` • `Sky Italia` • `Movistar+ Spain` • `Polsat Poland` • `Turksat 42°E`

---

## 💻 الصور والأجهزة المدعومة | Supported Images & Receivers

تعمل الإضافة بكفاءة على جميع معماريات أجهزة Enigma2 (`arm`, `armv7ahf-neon`, `mipsel`, `aarch64`, `all`) وعلى كافة الصور الشهيرة:
- **OE2.0 / Python 2 & Python 3:** `OpenATV` • `OpenPLi` • `EGAMI` • `OpenBH` • `VTi` • `Pure2` • `OpenViX` • `OpenSPA` • `SatDreamGR` • `TeamBlue`
- **DreamOS (OE2.5 / OE2.6):** `Dream-Elite` • `Newnigma2` • `Merlin` • `Gemini GP4`

---

## 🚀 التثبيت والتحديث التلقائي | Auto Install & Update (Telnet / SSH)

يقوم هذا الأمر باكتشاف نوع نظام جهازك تلقائياً (`ipk` أو `deb`) وجلب **أحدث إصدار منشور** على GitHub وتثبيته مباشرة دون الحاجة لتعديل الرابط عند صدور أي تحديث:

### باستخدام `wget`:
```sh
wget -qO- [https://raw.githubusercontent.com/mizouh1984/epg-pro-mizouh1984/main/installer.sh](https://raw.githubusercontent.com/mizouh1984/epg-pro-mizouh1984/main/installer.sh) | sh
