# -*- coding: utf-8 -*-
from __future__ import absolute_import, print_function
import os
from enigma import getDesktop, eTimer, gFont
try:
    from xml.etree.cElementTree import iterparse, Element, SubElement, ElementTree
except ImportError:
    from xml.etree.ElementTree import iterparse, Element, SubElement, ElementTree

from Screens.Screen import Screen
from Screens.MessageBox import MessageBox
from Components.ActionMap import ActionMap
from Components.SelectionList import SelectionList, SelectionEntryComponent
from Components.Sources.StaticText import StaticText
from Components.Label import Label
from Components.ProgressBar import ProgressBar
from Components.config import config
from . import _, set_plugin_language
from .EPGImport import EPGImportEngine
from .EPGUpdater import EPGUpdaterManager
from .SatelliteScanner import detect_installed_satellites

PLUGIN_VERSION = "2.9.0"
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


class BouquetSelectorScreen(Screen):
    def __init__(self, session, open_settings_cb=None):
        try:
            set_plugin_language(config.plugins.epg_pro_mizouh1984.language.value, persist=False)
        except Exception:
            pass

        try:
            self.desktop_w = getDesktop(0).size().width()
        except Exception:
            self.desktop_w = 1920
        self.skin = BQ_SKIN_FHD if self.desktop_w >= 1900 else BQ_SKIN_HD

        Screen.__init__(self, session)
        self.open_settings_cb = open_settings_cb
        # Unique skinName prevents OpenPLi/OpenATV global "Setup" skin from hiding self["list"]
        self.skinName = ["EPGProMizouh1984Bouquets"]

        detected_sats = sorted(list(detect_installed_satellites()))
        self.sats_text = ", ".join(detected_sats) if detected_sats else "7.0W, 25.5E, 26.0E, 13.0E, 19.2E, 28.2E, 42.0E"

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
        self["update_status"] = Label(_("GitHub OTA: %s") % "mizouh1984/epg-pro-mizouh1984")
        self["status_label"] = Label("")
        self["progress"] = ProgressBar()

        self.channel_records = []
        self.initial_checked = {}
        self._engine = None
        self._import_state = None
        self._update_state = None

        self._ui_timer = eTimer()
        self._ui_timer.callback.append(self._poll_async_tasks)

        self.entries = self.load_bouquets()
        self["list"] = SelectionList(self.entries)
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
            if self.desktop_w >= 1900 and hasattr(self["list"], "l") and self["list"].l:
                self["list"].l.setFont(0, gFont("Regular", 27))
                self["list"].l.setItemHeight(48)
        except Exception:
            pass

    def close_screen(self):
        try:
            self._ui_timer.stop()
        except Exception:
            pass
        self.close()

    def load_bouquets(self):
        self.channel_records = []
        self.initial_checked = {}
        bouquet_order = []
        bouquet_meta = {}

        if os.path.exists(CHANNELS_XML):
            for event, elem in iterparse(CHANNELS_XML, events=("end",)):
                if elem.tag == "channel":
                    xmltv_id = elem.attrib.get("id", "")
                    name = elem.attrib.get("name", xmltv_id)
                    bouquet = elem.attrib.get("bouquet", "Famous EPG")
                    sat = elem.attrib.get("sat", "")
                    sref = (elem.text or "").strip()
                    enabled = elem.attrib.get("enabled", "1") == "1"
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

        items = []
        for idx, b_name in enumerate(bouquet_order):
            meta = bouquet_meta[b_name]
            is_checked = meta["enabled_count"] > 0
            self.initial_checked[b_name] = is_checked
            sat_tag = "/".join(meta["sats"][:3]) if meta["sats"] else "ALL"
            label = "[%s] %s (%d ch)" % (sat_tag, b_name, meta["total"])
            items.append(SelectionEntryComponent(label, b_name, idx, is_checked))
        return items

    def update_summary(self):
        if "list" not in self or not self["list"].list:
            self["bouquet_summary"].setText(_("No bouquets found in %s") % CHANNELS_XML)
            return
        selected_bq = sum(1 for item in self["list"].list if item[0][3])
        total_bq = len(self["list"].list)
        selected_names = set(item[0][1] for item in self["list"].list if item[0][3])
        active_ch = sum(
            1 for r in self.channel_records
            if r["bouquet"] in selected_names and (r["enabled"] or not self.initial_checked.get(r["bouquet"], False))
        )
        self["bouquet_summary"].setText(
            _("Selected Bouquets: %d / %d\nEstimated Channels: %d / %d")
            % (selected_bq, total_bq, active_ch, len(self.channel_records))
        )

    def toggle_current(self):
        self["list"].toggleSelection()
        self.update_summary()

    def toggle_all(self):
        all_checked = all(bool(item[0][3]) for item in self["list"].list)
        new_state = not all_checked
        rebuilt = []
        for idx, item in enumerate(self["list"].list):
            meta = item[0]
            rebuilt.append(SelectionEntryComponent(meta[0], meta[1], idx, new_state))
        self.entries = rebuilt
        self["list"].setList(self.entries)
        self.update_summary()

    def write_bouquet_selection(self):
        selected_map = {}
        for item in self["list"].list:
            b_name = item[0][1]
            selected_map[b_name] = bool(item[0][3])

        root = Element("channels")
        enabled_total = 0
        for rec in self.channel_records:
            b_name = rec["bouquet"]
            now_checked = selected_map.get(b_name, False)
            prev_checked = self.initial_checked.get(b_name, False)
            if not now_checked:
                ch_enabled = False
            elif not prev_checked:
                ch_enabled = True
            else:
                ch_enabled = rec["enabled"]
            rec["enabled"] = ch_enabled
            if ch_enabled:
                enabled_total += 1
            ch = SubElement(
                root,
                "channel",
                {
                    "id": rec["id"],
                    "name": rec["name"],
                    "bouquet": b_name,
                    "sat": rec["sat"],
                    "enabled": "1" if ch_enabled else "0",
                },
            )
            ch.text = rec["sref"]

        for b_name, checked in selected_map.items():
            self.initial_checked[b_name] = checked

        parent_dir = os.path.dirname(CHANNELS_XML)
        if parent_dir and not os.path.exists(parent_dir):
            os.makedirs(parent_dir)
        tree = ElementTree(root)
        tree.write(CHANNELS_XML, encoding="utf-8", xml_declaration=True)
        return enabled_total

    def save_bouquets(self):
        count = self.write_bouquet_selection()
        self.update_summary()
        self["status_label"].setText(_("Saved! %d active channels ready for EPG import.") % count)

    def save_and_import(self):
        count = self.write_bouquet_selection()
        self.update_summary()
        if self._engine and self._engine.is_running:
            self["status_label"].setText(_("Import already in progress..."))
            return
        self["status_label"].setText(_("Importing EPG for %d selected channels...") % count)
        self._import_state = {"percent": 5, "msg": _("Importing EPG for %d selected channels...") % count, "done": False, "summary": None}
        self._engine = EPGImportEngine(
            on_progress=self._bg_on_progress,
            on_complete=self._bg_on_complete,
        )
        self._engine.start_async()
        self._ui_timer.start(250, False)

    def _bg_on_progress(self, percent, message):
        if self._import_state is not None:
            self._import_state["percent"] = int(percent)
            self._import_state["msg"] = str(message)

    def _bg_on_complete(self, summary):
        if self._import_state is not None:
            self._import_state["percent"] = 100
            self._import_state["summary"] = summary
            self._import_state["done"] = True

    def _poll_async_tasks(self):
        still_active = False
        if self._import_state is not None:
            st = self._import_state
            try:
                self["progress"].setValue(st["percent"])
            except Exception:
                pass
            if st["done"]:
                summary = st.get("summary") or {}
                done_msg = _("Completed: %d events in %.1fs (%d errors)") % (
                    summary.get("events", 0),
                    summary.get("duration", 0.0),
                    summary.get("errors", 0),
                )
                self["status_label"].setText(done_msg)
                self._import_state = None
                self.session.open(MessageBox, done_msg, MessageBox.TYPE_INFO, timeout=6)
            else:
                self["status_label"].setText(st["msg"])
                still_active = True

        if self._update_state is not None:
            ust = self._update_state
            self["update_status"].setText(ust["msg"])
            if ust["done"]:
                ok = ust["ok"]
                msg = ust["msg"]
                self._update_state = None
                if ok:
                    self.entries = self.load_bouquets()
                    self["list"].setList(self.entries)
                    self.update_summary()
                    self.session.open(
                        MessageBox,
                        _("Update downloaded successfully!\n%s") % msg,
                        MessageBox.TYPE_INFO,
                        timeout=8,
                    )
                else:
                    self.session.open(MessageBox, msg, MessageBox.TYPE_ERROR, timeout=8)
            else:
                still_active = True

        if not still_active:
            self._ui_timer.stop()

    def open_settings(self):
        if self.open_settings_cb:
            self.open_settings_cb(self.on_settings_closed)

    def on_settings_closed(self, *args):
        # Refresh language & reload bouquets immediately after returning from Settings
        self.entries = self.load_bouquets()
        self["list"].setList(self.entries)
        self.refresh_ui_texts()

    def download_update(self):
        self["update_status"].setText(_("Checking GitHub for plugin & bouquet updates..."))
        self._update_state = {"msg": _("Checking GitHub for plugin & bouquet updates..."), "done": False, "ok": False}
        updater = EPGUpdaterManager(
            repo=config.plugins.epg_pro_mizouh1984.github_repo.value,
            branch="main",
            current_version=PLUGIN_VERSION,
        )
        updater.check_and_install_async(
            on_status=self._bg_upd_status,
            on_done=self._bg_upd_done,
        )
        self._ui_timer.start(250, False)

    def _bg_upd_status(self, msg):
        if self._update_state is not None:
            self._update_state["msg"] = str(msg)

    def _bg_upd_done(self, ok, msg):
        if self._update_state is not None:
            self._update_state["ok"] = bool(ok)
            self._update_state["msg"] = str(msg)
            self._update_state["done"] = True
