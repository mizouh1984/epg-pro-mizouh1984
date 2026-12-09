<div align="center">

# 📺 EPG Pro mizouh1984 (Enigma2)

**Full-HD 1920x1080 (with automatic 1280x720 HD fallback) XMLTV EPG Importer plugin for Enigma2 receivers**  
*(OpenATV • OpenPLi • EGAMI • VTi • Pure2 • DreamOS)*

[![Latest Version](https://img.shields.io/github/v/release/mizouh1984/epg-pro-mizouh1984?style=for-the-badge&label=LATEST%20VERSION&color=00d4ff)](https://github.com/mizouh1984/epg-pro-mizouh1984/releases/latest)
[![Total Downloads](https://img.shields.io/github/downloads/mizouh1984/epg-pro-mizouh1984/total?style=for-the-badge&label=TOTAL%20DOWNLOADS&color=7c3aed)](https://github.com/mizouh1984/epg-pro-mizouh1984/releases)
[![Latest Downloads](https://img.shields.io/github/downloads/mizouh1984/epg-pro-mizouh1984/latest/total?style=for-the-badge&label=LATEST%20DOWNLOADS&color=10b981)](https://github.com/mizouh1984/epg-pro-mizouh1984/releases/latest)

🌐 **[الموقع الرسمي وصفحة التحميل المباشر | Official Website](https://mizouh1984.github.io/epg-pro-mizouh1984/)**

</div>

---

## ✨ Key Features | المميزات الرئيسية

- **Satellite-Aware EPG Sync (`SatelliteScanner.py`)**: Automatically reads `/etc/enigma2/lamedb` and tuner settings to import EPG strictly for the satellites installed on your receiver.
- **On-Channel-Press (On-Zap) Auto-Fetch**: When tuning to a channel with missing EPG, automatically fetches guide data for that satellite in the background.
- **Auto Self-Update + Daily Sync**: Automatically checks GitHub Releases / `version.json` and downloads daily EPG updates at your scheduled time.
- **Universal Enigma2 Launch Fix**: Self-contained FHD/HD skins, universal `ConfigListScreen` initialization, safe `ConfigClock` handling, and pure-Python `.po` translation loader.
- **Preloaded Famous EPG Bouquets (43 channels)**: beIN Sports MENA, MBC Group, SSC & Gulf Sports, OSN, Canal+ France, Sky Deutschland, Sky Italia, Movistar+ Spain, Sky UK, Turksat 42E, Polsat Poland.

---

## 🚀 Quick Install & Auto-Update (Telnet / SSH)

### 1️⃣ التثبيت والتحديث التلقائي الذكي (موصى به — يدعم OE2.0 و DreamOS تلقائياً):
```sh
wget -qO- [https://raw.githubusercontent.com/mizouh1984/epg-pro-mizouh1984/main/installer.sh](https://raw.githubusercontent.com/mizouh1984/epg-pro-mizouh1984/main/installer.sh) | sh
