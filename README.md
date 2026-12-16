# EPG PRO mizouh1984 (Enigma2) v3.0.0

Full-HD **1920x1080** (with automatic 1280x720 HD fallback) XMLTV EPG Importer plugin for Enigma2 receivers (OpenATV, OpenPLi, Egami, VTi, Pure2, DreamOS).

## Key Features
- **Custom `mizou1984` Plugin Icon (`plugin.png`)**: Crisp badge visible in Enigma2 Plugin Browser & Extensions Menu.
- **Startup GitHub OTA Update Prompt**: Automatically checks `version.json` when opening the plugin and prompts to install new releases immediately.
- **True Background EPG Import + Live TV OSD Notification**: Exit the plugin anytime while importing; an OSD completion popup alerts you when finished.
- **Zero-Freeze Indexed Fuzzy Matcher**: O(1) exact index + bounded token Levenshtein lookup eliminates stalls on 5,000+ channel `lamedb` setups.
- **Preloaded Famous EPG Bouquets (461 channels)**: beIN Sports MENA, MBC Group, SSC & Gulf Sports, OSN, Eutelsat 16.0°E (DigitAlb, MAXtv, Total TV Balkans, AntikSat/Romania), Canal+ France, Sky Deutschland, Sky Italia, Movistar+ Spain, Sky UK, Turksat 42E, Polsat Poland.

## Quick Install on Enigma2 (Telnet / SSH)
```sh
wget -O /tmp/epg-pro-mizouh1984.ipk "https://github.com/mizouh1984/epg-pro-mizouh1984/releases/latest/download/enigma2-plugin-extensions-epg-pro-mizouh1984_3.0.0_all.ipk"
opkg install --force-overwrite --force-downgrade /tmp/epg-pro-mizouh1984.ipk
```

Branch: `main`
