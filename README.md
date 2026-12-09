# EPG PRO mizouh1984 (Enigma2) v2.9.0

Full-HD **1920x1080** (with automatic 1280x720 HD fallback) XMLTV EPG Importer plugin for Enigma2 receivers (OpenATV, OpenPLi, Egami, VTi, Pure2, DreamOS).

## Key Features
- **Bouquet Checklist Entry Screen (`BouquetSelector.py`)**: Opens straight into your EPG bouquets checklist so you pick which bouquets receive EPG. Press **MENU** anytime to open Settings & Performance!
- **Satellite-Aware EPG Sync (`SatelliteScanner.py`)**: Automatically reads `/etc/enigma2/lamedb` and tuner settings to import EPG strictly for the satellites installed on your receiver.
- **On-Channel-Press (On-Zap) Auto-Fetch**: When tuning to a channel with missing EPG, automatically fetches guide data for that satellite in the background.
- **Auto Self-Update + Daily Sync**: Automatically checks `version.json` on GitHub and downloads daily EPG updates at your scheduled time.
- **Preloaded Famous EPG Bouquets (113 channels)**: beIN Sports MENA, MBC Group, SSC & Gulf Sports, OSN, Canal+ France, Sky Deutschland, Sky Italia, Movistar+ Spain, Sky UK, Turksat 42E, Polsat Poland.

## Quick Install on Enigma2 (Telnet / SSH)
```sh
wget -O /tmp/epg-pro-mizouh1984.ipk "https://github.com/mizouh1984/epg-pro-mizouh1984/releases/latest/download/enigma2-plugin-extensions-epg-pro-mizouh1984_2.9.0_all.ipk"
opkg install --force-overwrite /tmp/epg-pro-mizouh1984.ipk
```

Branch: `main`
