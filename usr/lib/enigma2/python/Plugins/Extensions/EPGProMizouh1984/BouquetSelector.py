# -*- coding: utf-8 -*-
from __future__ import absolute_import, print_function
import os
import sys
from enigma import getDesktop, eTimer, gFont, eListboxPythonMultiContent
try:
    from enigma import RT_HALIGN_LEFT, RT_VALIGN_CENTER
except ImportError:
    RT_HALIGN_LEFT = 0
    RT_VALIGN_CENTER = 8

try:
    from xml.etree.cElementTree import iterparse, Element, SubElement, ElementTree
except ImportError:
    from xml.etree.ElementTree import iterparse, Element, SubElement, ElementTree

from Screens.Screen import Screen
from Screens.MessageBox import MessageBox
from Components.ActionMap import ActionMap
from Components.MenuList import MenuList
try:
    from Components.MultiContent import MultiContentEntryText
except ImportError:
    MultiContentEntryText = None
from Components.Sources.StaticText import StaticText
from Components.Label import Label
from Components.ProgressBar import ProgressBar
from Components.config import config
from . import _, set_plugin_language
from .EPGImport import get_bg_import_manager
from .EPGUpdater import EPGUpdaterManager
from .SatelliteScanner import detect_installed_satellites

PLUGIN_VERSION = "3.0.1"
CHANNELS_XML = "/etc/epg-pro-mizouh1984/custom.channels.xml"

BQ_SKIN_FHD = """
<screen name="EPGProMizouh1984Bouquets" position="0,0" size="1920,1080" flags="wfNoBorder" backgroundColor="#090d16" title="EPG PRO mizouh1984">
    <eLabel position="0,0" size="1920,104" backgroundColor="#0f172a" zPosition="-1" />
    <eLabel position="0,104" size="1920,2" backgroundColor="#1e293b" />
    <widget name="version_label" position="60,24" size="640,56" font="Regular;34" foregroundColor="#38bdf8" backgroundColor="#0f172a" transparent="1" valign="center" />
    <widget name="satellites_label" position="700,24" size="560,56" font="Regular;22" foregroundColor="#34d399" backgroundColor="#0f172a" transparent="1" halign="right" valign="center" />
    <widget source="key_menu" render="Label" position="1290,24" size="265,54" font="Regular;22" halign="center" valign="center" foregroundColor="#f8fafc" backgroundColor="#334155" />
    <widget source="key_info" render="Label" position="1575,24" size="285,54" font="Regular;22" halign="center" valign="center" foregroundColor="#ffffff" backgroundColor="#0f766e" />

    <eLabel position="60,132" size="1200,726" backgroundColor="#111827" zPosition="-1" />
    <widget name="list_title" position="90,148" size="1140,42" font="Regular;26" foregroundColor="#e2e8f0" backgroundColor="#111827" transparent="1" valign="center" />
    <eLabel position="90,196" size="1140,2" backgroundColor="#1e293b" />
    <widget name="list" position="90,212" size="1140,624" foregroundColor="#f1f5f9" backgroundColor="#111827" backgroundColorSelected="#0284c7" foregroundColorSelected="#ffffff" scrollbarMode="showOnDemand" />

    <eLabel position="1290,132" size="570,726" backgroundColor="#111827" zPosition="-1" />
    <widget name="bouquet_summary" position="1320,160" size="510,84" font="Regular;26" foregroundColor="#34d399" backgroundColor="#111827" transparent="1" />
    <widget name="schedule_info_label" position="1320,260" size="510,40" font="Regular;24" foregroundColor="#e2e8f0" backgroundColor="#111827" transparent="1" />
    <widget name="hint_menu_label" position="1320,318" size="510,96" font="Regular;23" foregroundColor="#94a3b8" backgroundColor="#111827" transparent="1" />
    <eLabel position="1320,428" size="510,2" backgroundColor="#1e293b" />
    <widget name="update_status" position="1320,452" size="510,180" font="Regular;23" foregroundColor="#2dd4bf" backgroundColor="#111827" transparent="1" />

    <widget name="status_label" position="60,876" size="1800,42" font="Regular;25" foregroundColor="#38bdf8" backgroundColor="#090d16" transparent="1" />
    <widget name="progress" position="60,928" size="1800,18" foregroundColor="#0ea5e9" backgroundColor="#1e293b" />

    <eLabel position="0,972" size="1920,108" backgroundColor="#0f172a" zPosition="-1" />
    <widget source="key_red" render="Label" position="60,994" size="420,62" font="Regular;26" halign="center" valign="center" foregroundColor="#ffffff" backgroundColor="#991b1b" />
    <widget source="key_green" render="Label" position="510,994" size="420,62" font="Regular;26" halign="center" valign="center" foregroundColor="#ffffff" backgroundColor="#166534" />
    <widget source="key_yellow" render="Label" position="960,994" size="420,62" font="Regular;26" halign="center" valign="center" foregroundColor="#ffffff" backgroundColor="#a16207" />
    <widget source="key_blue" render="Label" position="1410,994" size="450,62" font="Regular;26" halign="center" valign="center" foregroundColor="#ffffff" backgroundColor="#1d4ed8" />
</screen>
"""

BQ_SKIN_HD = """
<screen name="EPGProMizouh1984Bouquets" position="0,0" size="1280,720" flags="wfNoBorder" backgroundColor="#090d16" title="EPG PRO mizouh1984">
    <eLabel position="0,0" size="1280,70" backgroundColor="#0f172a" zPosition="-1" />
    <widget name="version_label" position="40,14" size="420,42" font="Regular;23" foregroundColor="#38bdf8" backgroundColor="#0f172a" transparent="1" valign="center" />
    <widget name="satellites_label" position="460,14" size="380,42" font="Regular;17" foregroundColor="#34d399" backgroundColor="#0f172a" transparent="1" halign="right" valign="center" />
    <widget source="key_menu" render="Label" position="860,16" size="180,38" font="Regular;16" halign="center" valign="center" foregroundColor="#f8fafc" backgroundColor="#334155" />
    <widget source="key_info" render="Label" position="1052,16" size="188,38" font="Regular;16" halign="center" valign="center" foregroundColor="#ffffff" backgroundColor="#0f766e" />

    <eLabel position="40,88" size="800,482" backgroundColor="#111827" zPosition="-1" />
    <widget name="list_title" position="58,98" size="764,32" font="Regular;19" foregroundColor="#e2e8f0" backgroundColor="#111827" transparent="1" valign="center" />
    <widget name="list" position="58,136" size="764,418" foregroundColor="#f1f5f9" backgroundColor="#111827" backgroundColorSelected="#0284c7" foregroundColorSelected="#ffffff" scrollbarMode="showOnDemand" />

    <eLabel position="856,88" size="384,482" backgroundColor="#111827" zPosition="-1" />
    <widget name="bouquet_summary" position="874,106" size="348,60" font="Regular;18" foregroundColor="#34d399" backgroundColor="#111827" transparent="1" />
    <widget name="schedule_info_label" position="874,174" size="348,30" font="Regular;17" foregroundColor="#e2e8f0" backgroundColor="#111827" transparent="1" />
    <widget name="hint_menu_label" position="874,218" size="348,66" font="Regular;16" foregroundColor="#94a3b8" backgroundColor="#111827" transparent="1" />
    <widget name="update_status" position="874,310" size="348,110" font="Regular;16" foregroundColor="#2dd4bf" backgroundColor="#111827" transparent="1" />

    <widget name="status_label" position="40,584" size="1200,30" font="Regular;18" foregroundColor="#38bdf8" backgroundColor="#090d16" transparent="1" />
    <widget name="progress" position="40,620" size="1200,12" foregroundColor="#0ea5e9" backgroundColor="#1e293b" />

    <eLabel position="0,648" size="1280,72" backgroundColor="#0f172a" zPosition="-1" />
    <widget source="key_red" render="Label" position="40,662" size="280,42" font="Regular;18" halign="center" valign="center" foregroundColor="#ffffff" backgroundColor="#991b1b" />
    <widget source="key_green" render="Label" position="340,662" size="280,42" font="Regular;18" halign="center" valign="center" foregroundColor="#ffffff" backgroundColor="#166534" />
    <widget source="key_yellow" render="Label" position="640,662" size="280,42" font="Regular;18" halign="center" valign="center" foregroundColor="#ffffff" backgroundColor="#a16207" />
    <widget source="key_blue" render="Label" position="940,662" size="300,42" font="Regular;18" halign="center" valign="center" foregroundColor="#ffffff" backgroundColor="#1d4ed8" />
</screen>
"""


def _native_text(val):
    if sys.version_info[0] < 3:
        try:
            if isinstance(val, unicode):
                return val.encode("utf-8", "ignore")
        except Exception:
            pass
    return str(val) if val is not None else ""


class CompatCheckList(MenuList):
    """Skin-independent checkable MenuList safe across EGAMI, OpenATV, OpenPLi, VTi & DreamOS."""

    def __init__(self, rows=None, item_height=46, font_size=26, row_width=1140):
        self._rows = list(rows or [])
        self._item_height = int(item_height)
        self._font_size = int(font_size)
        self._row_width = int(row_width)
        self._use_multi = eListboxPythonMultiContent is not None and MultiContentEntryText is not None
        if self._use_multi:
            try:
                MenuList.__init__(self, [], True, eListboxPythonMultiContent)
            except TypeError:
                self._use_multi = False
                MenuList.__init__(self, [])
        else:
            MenuList.__init__(self, [])
        if getattr(self, "l", None) is not None:
            try:
                self.l.setFont(0, gFont("Regular", self._font_size))
                self.l.setItemHeight(self._item_height)
            except Exception:
                pass
        self._rebuild(keep_index=0)

    def apply_style(self, item_height=None, font_size=None, row_width=None):
        changed = False
        if item_height is not None:
            self._item_height = int(item_height)
            changed = True
        if font_size is not None:
            self._font_size = int(font_size)
            changed = True
        if row_width is not None:
            self._row_width = int(row_width)
            changed = True
        if getattr(self, "l", None) is not None:
            try:
                self.l.setFont(0, gFont("Regular", self._font_size))
                self.l.setItemHeight(self._item_height)
            except Exception:
                pass
        if changed:
            self._rebuild(keep_index=self.getSelectedIndex())

    def _build_entry(self, row):
        checked = bool(row.get("checked", False)) if isinstance(row, dict) else False
        label = _native_text(row.get("label", "")) if isinstance(row, dict) else _native_text(row)
        if not self._use_multi:
            prefix = "[+] " if checked else "[ ] "
            return (prefix + label, row)
        mark = _native_text("✓")
        badge = "[%s]" % mark if checked else "[  ]"
        mark_color = 0x34d399 if checked else 0x94a3b8
        text_color = 0xf8fafc if checked else 0xcbd5e1
        h = self._item_height
        w = max(400, self._row_width)
        return [
            row,
            MultiContentEntryText(
                pos=(10, 0),
                size=(70, h),
                font=0,
                flags=RT_HALIGN_LEFT | RT_VALIGN_CENTER,
                text=badge,
                color=mark_color,
                color_sel=0xffffff,
            ),
            MultiContentEntryText(
                pos=(84, 0),
                size=(w - 94, h),
                font=0,
                flags=RT_HALIGN_LEFT | RT_VALIGN_CENTER,
                text=label,
                color=text_color,
                color_sel=0xffffff,
            ),
        ]

    def _rebuild(self, keep_index=None):
        entries = [self._build_entry(r) for r in self._rows]
        if hasattr(self, "setList"):
            self.setList(entries)
        elif getattr(self, "l", None) is not None:
            self.l.setList(entries)
        if keep_index is not None and entries:
            idx = max(0, min(int(keep_index), len(entries) - 1))
            if hasattr(self, "moveToIndex"):
                try:
                    self.moveToIndex(idx)
                except Exception:
                    pass

    def getSelectedIndex(self):
        try:
            idx = MenuList.getSelectedIndex(self)
            return int(idx) if idx is not None else 0
        except Exception:
            return 0

    def get_rows(self):
        return list(self._rows)

    def set_rows(self, rows):
        self._rows = list(rows or [])
        self._rebuild(keep_index=0)

    def toggleSelection(self):
        if not self._rows:
            return
        idx = self.getSelectedIndex()
        if 0 <= idx < len(self._rows) and isinstance(self._rows[idx], dict):
            self._rows[idx]["checked"] = not bool(self._rows[idx].get("checked", False))
            self._rebuild(keep_index=idx)

    def set_all(self, state):
        if not self._rows:
            return
        flag = bool(state)
        for r in self._rows:
            if isinstance(r, dict):
                r["checked"] = flag
        self._rebuild(keep_index=self.getSelectedIndex())

    def all_checked(self):
        return bool(self._rows) and all(bool(r.get("checked", False)) for r in self._rows if isinstance(r, dict))


class BouquetSelectorScreen(Screen):
    def __init__(self, session, open_settings_cb=None):
        try:
            cfg = getattr(getattr(config, "plugins", None), "epg_pro_mizouh1984", None)
            if cfg and hasattr(cfg, "language") and cfg.language is not None:
                set_plugin_language(cfg.language.value, persist=False)
        except Exception:
            pass

        try:
            desk = getDesktop(0)
            sz = desk.size() if desk is not None else None
            self.desktop_w = int(sz.width()) if sz is not None else 1920
        except Exception:
            self.desktop_w = 1920
        self.skin = BQ_SKIN_FHD if self.desktop_w >= 1900 else BQ_SKIN_HD

        Screen.__init__(self, session)
        self.open_settings_cb = open_settings_cb
        # Unique skinName prevents OpenPLi/OpenATV/EGAMI global "Setup" skin from hiding self["list"]
        self.skinName = ["EPGProMizouh1984Bouquets"]

        try:
            detected_sats = sorted(list(detect_installed_satellites() or []))
        except Exception:
            detected_sats = []
        self.sats_text = ", ".join(detected_sats) if detected_sats else "0.8W, 7.0W, 25.5E, 26.0E, 13.0E, 16.0E, 19.2E, 23.5E, 28.2E, 30.0W, 39.0E, 42.0E, IPTV"

        self["key_red"] = StaticText("")
        self["key_green"] = StaticText("")
        self["key_yellow"] = StaticText("")
        self["key_blue"] = StaticText("")
        self["key_menu"] = StaticText("")
        self["key_info"] = StaticText("")

        self["version_label"] = Label("EPG PRO mizouh1984 v%s" % PLUGIN_VERSION)
        self["satellites_label"] = Label("")
        self["list_title"] = Label("")
        self["bouquet_summary"] = Label("")
        self["schedule_info_label"] = Label("")
        self["hint_menu_label"] = Label("")
        self["update_status"] = Label(_("OTA Updates: Ready"))
        self["status_label"] = Label("")
        self["progress"] = ProgressBar()

        self.channel_records = []
        self.initial_checked = {}
        self._watching_import = False
        self._update_state = None
        self._startup_check_state = None
        self._startup_prompted = False

        self._ui_timer = eTimer()
        self._ui_timer.callback.append(self._poll_async_tasks)

        self.entries = self.load_bouquets()
        item_h = 48 if self.desktop_w >= 1900 else 36
        font_sz = 27 if self.desktop_w >= 1900 else 20
        row_w = 1140 if self.desktop_w >= 1900 else 764
        self["list"] = CompatCheckList(self.entries, item_height=item_h, font_size=font_sz, row_width=row_w)
        self.refresh_ui_texts()

        self["bq_actions"] = ActionMap(
            ["MenuActions", "SetupActions", "ColorActions", "EPGSelectActions", "OkCancelActions"],
            {
                "ok": self.toggle_current,
                "menu": self.open_settings,
                "cancel": self.close_screen,
                "red": self.close_screen,
                "save": self.save_bouquets,
                "green": self.save_bouquets,
                "yellow": self.save_and_import,
                "blue": self.toggle_all,
                "info": self.download_update,
                "epg": self.download_update,
            },
            -3,
        )
        self.onLayoutFinish.append(self.on_screen_ready)

    def _get_cfg(self):
        return getattr(getattr(config, "plugins", None), "epg_pro_mizouh1984", None)

    def _get_github_repo(self):
        cfg = self._get_cfg()
        val = ""
        if cfg and hasattr(cfg, "github_repo") and cfg.github_repo is not None:
            val = (cfg.github_repo.value or "").strip()
        if not val or val.startswith("hamouzmizou/"):
            return "mizouh1984/epg-pro-mizouh1984"
        return val

    def refresh_ui_texts(self):
        self.setTitle(_("EPG PRO mizouh1984 — Bouquets"))
        self["key_red"].setText(_("Cancel"))
        self["key_green"].setText(_("Save Bouquets"))
        self["key_yellow"].setText(_("Import Now"))
        self["key_blue"].setText(_("Toggle All"))
        self["key_menu"].setText(_("MENU: Settings"))
        self["key_info"].setText(_("INFO: Download Update"))
        self["satellites_label"].setText(_("Satellites: %s") % self.sats_text)
        self["list_title"].setText(_("Select EPG Bouquets (OK to check/uncheck)"))
        self["schedule_info_label"].setText(_("Daily Auto-Sync: %02d:%02d") % (4, 0))
        self["hint_menu_label"].setText(_("Press MENU to open EPG Settings & Performance"))
        self["status_label"].setText(_("Check desired bouquets with OK, press Green to Save or Yellow to Import"))
        self.update_summary()

    def on_screen_ready(self):
        try:
            self["progress"].setValue(0)
            if "list" in self and hasattr(self["list"], "apply_style"):
                item_h = 48 if self.desktop_w >= 1900 else 36
                font_sz = 27 if self.desktop_w >= 1900 else 20
                row_w = 1140 if self.desktop_w >= 1900 else 764
                self["list"].apply_style(item_height=item_h, font_size=font_sz, row_width=row_w)
        except Exception:
            pass

        # Attach to an already-running background import if user reopened the plugin
        mgr = get_bg_import_manager(self.session)
        st = mgr.get_state() if mgr else {}
        if st.get("running"):
            self._watching_import = True
            self._ui_timer.start(350, False)

        # Optional background startup update check (silent if offline/404, skipped if disabled in Menu)
        cfg = self._get_cfg()
        check_on_start = True
        if cfg and hasattr(cfg, "check_update_on_start") and cfg.check_update_on_start is not None:
            check_on_start = bool(cfg.check_update_on_start.value)

        if not check_on_start:
            self["update_status"].setText(_("Online update check: Disabled in Menu"))
            return

        if not self._startup_prompted and self._startup_check_state is None and self._update_state is None:
            self._startup_check_state = {"done": False, "has_update": False, "latest": PLUGIN_VERSION, "changelog": ""}
            updater = EPGUpdaterManager(
                repo=self._get_github_repo(),
                branch="main",
                current_version=PLUGIN_VERSION,
            )
            updater.check_version_async(on_result=self._bg_version_check_done)
            self._ui_timer.start(350, False)

    def _bg_version_check_done(self, has_update, latest, changelog, err_msg):
        if self._startup_check_state is not None:
            self._startup_check_state["has_update"] = bool(has_update)
            self._startup_check_state["latest"] = str(latest or PLUGIN_VERSION)
            self._startup_check_state["changelog"] = str(changelog or "")
            self._startup_check_state["done"] = True

    def _on_startup_update_confirm(self, confirmed):
        if confirmed:
            self.download_update()

    def close_screen(self):
        try:
            self._ui_timer.stop()
        except Exception:
            pass
        # Background import continues autonomously via global BackgroundImportManager + Live TV OSD popup
        self.close()

    def load_bouquets(self):
        self.channel_records = []
        self.initial_checked = {}
        bouquet_order = []
        bouquet_meta = {}

        if os.path.exists(CHANNELS_XML):
            try:
                for _event, elem in iterparse(CHANNELS_XML, events=("end",)):
                    if elem.tag == "channel":
                        attrib = elem.attrib or {}
                        xmltv_id = (attrib.get("id") or "").strip()
                        name = (attrib.get("name") or xmltv_id).strip()
                        bouquet = (attrib.get("bouquet") or "Famous EPG").strip() or "Famous EPG"
                        sat = (attrib.get("sat") or "").strip()
                        sref = (elem.text or "").strip()
                        enabled = (attrib.get("enabled") or "1") == "1"
                        self.channel_records.append({
                            "id": xmltv_id,
                            "name": name,
                            "bouquet": bouquet,
                            "sat": sat,
                            "sref": sref,
                            "enabled": enabled,
                        })
                        if bouquet not in bouquet_meta:
                            bouquet_order.append(bouquet)
                            bouquet_meta[bouquet] = {
                                "sats": [],
                                "total": 0,
                                "enabled_count": 0,
                            }
                        meta = bouquet_meta[bouquet]
                        meta["total"] += 1
                        if enabled:
                            meta["enabled_count"] += 1
                        if sat and sat not in meta["sats"]:
                            meta["sats"].append(sat)
                        elem.clear()
            except Exception:
                pass

        items = []
        for b_name in bouquet_order:
            meta = bouquet_meta.get(b_name) or {"sats": [], "total": 0, "enabled_count": 0}
            is_checked = meta["enabled_count"] > 0
            self.initial_checked[b_name] = is_checked
            sat_tag = "/".join(meta["sats"][:3]) if meta["sats"] else "ALL"
            label = "[%s] %s (%d ch)" % (sat_tag, b_name, meta["total"])
            items.append({
                "label": label,
                "value": b_name,
                "checked": is_checked,
            })
        return items

    def update_summary(self):
        rows = self["list"].get_rows() if ("list" in self and self["list"] is not None and hasattr(self["list"], "get_rows")) else []
        if not rows:
            self["bouquet_summary"].setText(_("No bouquets found in %s") % CHANNELS_XML)
            return
        selected_bq = sum(1 for row in rows if row.get("checked"))
        total_bq = len(rows)
        selected_names = set(row.get("value", "") for row in rows if row.get("checked"))
        active_ch = sum(
            1 for r in self.channel_records
            if r.get("bouquet") in selected_names and (r.get("enabled") or not self.initial_checked.get(r.get("bouquet"), False))
        )
        self["bouquet_summary"].setText(
            _("Selected Bouquets: %d / %d\nEstimated Channels: %d / %d")
            % (selected_bq, total_bq, active_ch, len(self.channel_records))
        )

    def toggle_current(self):
        if "list" in self and hasattr(self["list"], "toggleSelection"):
            self["list"].toggleSelection()
        self.update_summary()

    def toggle_all(self):
        if "list" in self and hasattr(self["list"], "all_checked"):
            new_state = not self["list"].all_checked()
            self["list"].set_all(new_state)
            self.entries = self["list"].get_rows()
        self.update_summary()

    def write_bouquet_selection(self):
        rows = self["list"].get_rows() if ("list" in self and self["list"] is not None and hasattr(self["list"], "get_rows")) else []
        selected_map = {}
        for row in rows:
            b_name = row.get("value", "")
            selected_map[b_name] = bool(row.get("checked", False))

        root = Element("channels")
        enabled_total = 0
        for rec in self.channel_records:
            b_name = rec.get("bouquet", "Famous EPG")
            now_checked = selected_map.get(b_name, False)
            prev_checked = self.initial_checked.get(b_name, False)
            if not now_checked:
                ch_enabled = False
            elif not prev_checked:
                ch_enabled = True
            else:
                ch_enabled = bool(rec.get("enabled", False))
            rec["enabled"] = ch_enabled
            if ch_enabled:
                enabled_total += 1
            ch = SubElement(
                root,
                "channel",
                {
                    "id": rec.get("id", ""),
                    "name": rec.get("name", ""),
                    "bouquet": b_name,
                    "sat": rec.get("sat", ""),
                    "enabled": "1" if ch_enabled else "0",
                },
            )
            ch.text = rec.get("sref", "")

        for b_name, checked in selected_map.items():
            self.initial_checked[b_name] = checked

        parent_dir = os.path.dirname(CHANNELS_XML)
        if parent_dir and not os.path.exists(parent_dir):
            os.makedirs(parent_dir)
        tree = ElementTree(root)
        tree.write(CHANNELS_XML, encoding="utf-8", xml_declaration=True)
        return enabled_total

    def save_bouquets(self):
        try:
            count = self.write_bouquet_selection()
            self.update_summary()
            self["status_label"].setText(_("Saved! %d active channels ready for EPG import.") % count)
        except Exception as exc:
            self["status_label"].setText(_("Failed to save bouquets: %s") % str(exc))

    def save_and_import(self):
        try:
            count = self.write_bouquet_selection()
        except Exception as exc:
            self["status_label"].setText(_("Failed to save bouquets: %s") % str(exc))
            return
        self.update_summary()
        mgr = get_bg_import_manager(self.session)
        started, _msg = mgr.start_import(session=self.session)
        if not started:
            self["status_label"].setText(_("Import already in progress..."))
            self._watching_import = True
            self._ui_timer.start(350, False)
            return
        self._watching_import = True
        self["status_label"].setText(_("Background import started for %d channels (you may exit safely)...") % count)
        try:
            self["progress"].setValue(5)
        except Exception:
            pass
        self._ui_timer.start(350, False)

    def _poll_async_tasks(self):
        still_active = False

        if self._startup_check_state is not None:
            chk = self._startup_check_state
            if chk["done"]:
                self._startup_check_state = None
                if chk["has_update"] and not self._startup_prompted:
                    self._startup_prompted = True
                    latest = chk["latest"]
                    changelog = chk.get("changelog", "")
                    short_log = (changelog[:140] + "...") if len(changelog) > 140 else changelog
                    self["update_status"].setText(_("New update v%s available! Press INFO to update.") % latest)
                    prompt_msg = _(
                        "New update available: v%s (current: v%s)\n%s\n\nDo you want to update now?"
                    ) % (latest, PLUGIN_VERSION, short_log)
                    self.session.openWithCallback(
                        self._on_startup_update_confirm,
                        MessageBox,
                        prompt_msg,
                        MessageBox.TYPE_YESNO,
                    )
            else:
                still_active = True

        if self._watching_import:
            mgr = get_bg_import_manager(self.session)
            st = mgr.get_state() if mgr else {}
            try:
                self["progress"].setValue(st.get("percent", 0))
            except Exception:
                pass
            if st.get("running"):
                self["status_label"].setText(st.get("msg", ""))
                still_active = True
            elif st.get("done"):
                summary = st.get("summary") or {}
                done_msg = _("Completed: %d events in %.1fs (%d errors)") % (
                    summary.get("events", 0),
                    summary.get("duration", 0.0),
                    summary.get("errors", 0),
                )
                self["status_label"].setText(done_msg)
                self._watching_import = False
                if mgr:
                    mgr.consume_ui_completion()
                self.session.open(MessageBox, done_msg, MessageBox.TYPE_INFO, timeout=8)
            else:
                self._watching_import = False

        if self._update_state is not None:
            ust = self._update_state
            self["update_status"].setText(ust["msg"])
            if ust["done"]:
                ok = ust["ok"]
                msg = ust["msg"]
                level = ust.get("level", "error")
                self._update_state = None
                if ok:
                    self.entries = self.load_bouquets()
                    if "list" in self and hasattr(self["list"], "set_rows"):
                        self["list"].set_rows(self.entries)
                    self.update_summary()
                    if self._is_plugin_restart_needed(msg):
                        self.session.openWithCallback(
                            self._on_restart_gui_confirm,
                            MessageBox,
                            _("Update installed successfully!\n%s\n\nRestart Enigma2 GUI now to activate?") % msg,
                            MessageBox.TYPE_YESNO,
                        )
                    else:
                        self.session.open(
                            MessageBox,
                            _("Update downloaded successfully!\n%s") % msg,
                            MessageBox.TYPE_INFO,
                            timeout=8,
                        )
                elif level == "info":
                    self.session.open(MessageBox, msg, MessageBox.TYPE_INFO, timeout=8)
                else:
                    self.session.open(MessageBox, msg, MessageBox.TYPE_ERROR, timeout=8)
            else:
                still_active = True

        if not still_active:
            try:
                self._ui_timer.stop()
            except Exception:
                pass

    def open_settings(self):
        if self.open_settings_cb:
            self.open_settings_cb(self.on_settings_closed)

    def on_settings_closed(self, *args):
        # Refresh language & reload bouquets immediately after returning from Settings
        self.entries = self.load_bouquets()
        if "list" in self and hasattr(self["list"], "set_rows"):
            self["list"].set_rows(self.entries)
        self.refresh_ui_texts()

    def download_update(self):
        self["update_status"].setText(_("Checking for plugin & bouquet updates..."))
        self._update_state = {
            "msg": _("Checking for plugin & bouquet updates..."),
            "done": False,
            "ok": False,
            "level": "info",
        }
        updater = EPGUpdaterManager(
            repo=self._get_github_repo(),
            branch="main",
            current_version=PLUGIN_VERSION,
        )
        updater.check_and_install_async(
            on_status=self._bg_upd_status,
            on_done=self._bg_upd_done,
        )
        self._ui_timer.start(350, False)

    def _bg_upd_status(self, msg):
        if self._update_state is not None:
            self._update_state["msg"] = str(msg)

    def _is_plugin_restart_needed(self, msg):
        try:
            bpath = os.path.join(os.path.dirname(__file__), "BouquetSelector.py")
            if os.path.exists(bpath):
                with open(bpath, "rb") as fp:
                    txt = fp.read(2048).decode("utf-8", "ignore")
                if ('PLUGIN_VERSION = "%s"' % PLUGIN_VERSION) not in txt and "PLUGIN_VERSION =" in txt:
                    return True
        except Exception:
            pass
        low = str(msg or "").lower()
        return ("updated to" in low) or ("restart enigma2" in low) or ("تم التحديث" in str(msg or ""))

    def _on_restart_gui_confirm(self, confirmed):
        if confirmed:
            try:
                from Screens.Standby import TryQuitMainloop
                self.session.open(TryQuitMainloop, 3)
            except Exception:
                pass

    def _bg_upd_done(self, ok, msg, level="error"):
        if self._update_state is not None:
            self._update_state["ok"] = bool(ok)
            self._update_state["msg"] = str(msg)
            self._update_state["level"] = str(level or ("info" if ok else "error"))
            self._update_state["done"] = True
