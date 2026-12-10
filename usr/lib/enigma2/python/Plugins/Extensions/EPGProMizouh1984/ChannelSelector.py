# -*- coding: utf-8 -*-
from __future__ import absolute_import, print_function
import os
import sys
from enigma import getDesktop, gFont, eListboxPythonMultiContent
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
from Components.ActionMap import ActionMap
from Components.MenuList import MenuList
try:
    from Components.MultiContent import MultiContentEntryText
except ImportError:
    MultiContentEntryText = None
from Components.Sources.StaticText import StaticText
from Components.Label import Label
from . import _

CHANNELS_XML = "/etc/epg-pro-mizouh1984/custom.channels.xml"

CH_SKIN_FHD = """
<screen name="EPGProMizouh1984Channels" position="0,0" size="1920,1080" flags="wfNoBorder" backgroundColor="#090d16" title="SELECT CHANNEL">
    <eLabel position="0,0" size="1920,104" backgroundColor="#0f172a" zPosition="-1" />
    <widget source="Title" render="Label" position="60,26" size="1120,52" font="Regular;34" foregroundColor="#38bdf8" backgroundColor="#0f172a" transparent="1" valign="center" />
    <widget name="bouquet_summary" position="1120,26" size="740,52" font="Regular;24" foregroundColor="#34d399" backgroundColor="#0f172a" transparent="1" halign="right" valign="center" />
    <eLabel position="60,136" size="1800,806" backgroundColor="#111827" zPosition="-1" />
    <widget name="list" position="90,160" size="1740,758" foregroundColor="#f1f5f9" backgroundColor="#111827" backgroundColorSelected="#0284c7" foregroundColorSelected="#ffffff" scrollbarMode="showOnDemand" />
    <eLabel position="0,972" size="1920,108" backgroundColor="#0f172a" zPosition="-1" />
    <widget source="key_red" render="Label" position="60,994" size="420,62" font="Regular;26" halign="center" valign="center" foregroundColor="#ffffff" backgroundColor="#991b1b" />
    <widget source="key_green" render="Label" position="510,994" size="420,62" font="Regular;26" halign="center" valign="center" foregroundColor="#ffffff" backgroundColor="#166534" />
    <widget source="key_yellow" render="Label" position="960,994" size="420,62" font="Regular;26" halign="center" valign="center" foregroundColor="#ffffff" backgroundColor="#a16207" />
    <widget source="key_blue" render="Label" position="1410,994" size="450,62" font="Regular;26" halign="center" valign="center" foregroundColor="#ffffff" backgroundColor="#1d4ed8" />
</screen>
"""

CH_SKIN_HD = """
<screen name="EPGProMizouh1984Channels" position="0,0" size="1280,720" flags="wfNoBorder" backgroundColor="#090d16" title="SELECT CHANNEL">
    <eLabel position="0,0" size="1280,70" backgroundColor="#0f172a" zPosition="-1" />
    <widget source="Title" render="Label" position="40,16" size="720,38" font="Regular;22" foregroundColor="#38bdf8" backgroundColor="#0f172a" transparent="1" valign="center" />
    <widget name="bouquet_summary" position="740,16" size="500,38" font="Regular;18" foregroundColor="#34d399" backgroundColor="#0f172a" transparent="1" halign="right" valign="center" />
    <eLabel position="40,90" size="1200,536" backgroundColor="#111827" zPosition="-1" />
    <widget name="list" position="60,104" size="1160,508" foregroundColor="#f1f5f9" backgroundColor="#111827" backgroundColorSelected="#0284c7" foregroundColorSelected="#ffffff" scrollbarMode="showOnDemand" />
    <eLabel position="0,648" size="1280,72" backgroundColor="#0f172a" zPosition="-1" />
    <widget source="key_red" render="Label" position="40,662" size="280,42" font="Regular;18" halign="center" valign="center" foregroundColor="#ffffff" backgroundColor="#991b1b" />
    <widget source="key_green" render="Label" position="340,662" size="280,42" font="Regular;18" halign="center" valign="center" foregroundColor="#ffffff" backgroundColor="#166534" />
    <widget source="key_yellow" render="Label" position="640,662" size="280,42" font="Regular;18" halign="center" valign="center" foregroundColor="#ffffff" backgroundColor="#a16207" />
    <widget source="key_blue" render="Label" position="940,662" size="300,42" font="Regular;18" halign="center" valign="center" foregroundColor="#ffffff" backgroundColor="#1d4ed8" />
</screen>
"""


def _ch_native_text(val):
    if sys.version_info[0] < 3:
        try:
            if isinstance(val, unicode):
                return val.encode("utf-8", "ignore")
        except Exception:
            pass
    return str(val) if val is not None else ""


class CompatChannelList(MenuList):
    """Skin-independent checkable channel list safe on EGAMI, OpenATV, OpenPLi, VTi & DreamOS."""

    def __init__(self, rows=None, item_height=46, font_size=26, row_width=1740):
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
        label = _ch_native_text(row.get("label", "")) if isinstance(row, dict) else _ch_native_text(row)
        if not self._use_multi:
            prefix = "[+] " if checked else "[ ] "
            return (prefix + label, row)
        mark = _ch_native_text("✓")
        badge = "[%s]" % mark if checked else "[  ]"
        mark_color = 0x34d399 if checked else 0x94a3b8
        text_color = 0xf8fafc if checked else 0xcbd5e1
        h = self._item_height
        w = max(500, self._row_width)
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


class ChannelSelectorScreen(Screen):
    def __init__(self, session):
        try:
            desk = getDesktop(0)
            sz = desk.size() if desk is not None else None
            self.desktop_w = int(sz.width()) if sz is not None else 1920
        except Exception:
            self.desktop_w = 1920
        self.skin = CH_SKIN_FHD if self.desktop_w >= 1900 else CH_SKIN_HD

        Screen.__init__(self, session)
        self.skinName = ["EPGProMizouh1984Channels"]
        self.setTitle(_("SELECT CHANNEL — Famous EPG Bouquets (Full HD)"))

        self["key_red"] = StaticText(_("Cancel"))
        self["key_green"] = StaticText(_("Save & Load All"))
        self["key_yellow"] = StaticText(_("Toggle All"))
        self["key_blue"] = StaticText(_("Enable All Famous"))
        self["bouquet_summary"] = Label("")

        self.entries = self.load_channels()
        item_h = 48 if self.desktop_w >= 1900 else 36
        font_sz = 27 if self.desktop_w >= 1900 else 20
        row_w = 1740 if self.desktop_w >= 1900 else 1160
        self["list"] = CompatChannelList(self.entries, item_height=item_h, font_size=font_sz, row_width=row_w)
        self.update_summary()

        self["ch_actions"] = ActionMap(
            ["SetupActions", "ColorActions", "OkCancelActions"],
            {
                "ok": self.toggle_current,
                "cancel": self.close,
                "red": self.close,
                "save": self.save_channels,
                "green": self.save_channels,
                "yellow": self.toggle_all,
                "blue": self.enable_all_famous,
            },
            -3,
        )
        self.onLayoutFinish.append(self.on_screen_ready)

    def on_screen_ready(self):
        try:
            if "list" in self and hasattr(self["list"], "apply_style"):
                item_h = 48 if self.desktop_w >= 1900 else 36
                font_sz = 27 if self.desktop_w >= 1900 else 20
                row_w = 1740 if self.desktop_w >= 1900 else 1160
                self["list"].apply_style(item_height=item_h, font_size=font_sz, row_width=row_w)
        except Exception:
            pass

    def load_channels(self):
        items = []
        if not os.path.exists(CHANNELS_XML):
            return items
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
                    label = "[%s | %s] %s" % (sat or "SAT", bouquet, name)
                    items.append({
                        "label": label,
                        "value": (xmltv_id, sref, name, bouquet, sat),
                        "checked": enabled,
                    })
                    elem.clear()
        except Exception:
            pass
        return items

    def update_summary(self):
        rows = self["list"].get_rows() if ("list" in self and self["list"] is not None and hasattr(self["list"], "get_rows")) else []
        selected = sum(1 for row in rows if row.get("checked"))
        total = len(rows)
        self["bouquet_summary"].setText(
            _("Selected Channels: %d / %d (All Famous EPG Bouquets)") % (selected, total)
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

    def enable_all_famous(self):
        if "list" in self and hasattr(self["list"], "set_all"):
            self["list"].set_all(True)
            self.entries = self["list"].get_rows()
        self.update_summary()

    def save_channels(self):
        rows = self["list"].get_rows() if ("list" in self and self["list"] is not None and hasattr(self["list"], "get_rows")) else []
        root = Element("channels")
        for row in rows:
            value = row.get("value") or ("", "", "", "Famous EPG", "")
            selected = bool(row.get("checked", False))
            xmltv_id, sref, name, bouquet, sat = value
            ch = SubElement(
                root,
                "channel",
                {
                    "id": xmltv_id,
                    "name": name,
                    "bouquet": bouquet,
                    "sat": sat,
                    "enabled": "1" if selected else "0",
                },
            )
            ch.text = sref
        parent_dir = os.path.dirname(CHANNELS_XML)
        if parent_dir and not os.path.exists(parent_dir):
            os.makedirs(parent_dir)
        tree = ElementTree(root)
        tree.write(CHANNELS_XML, encoding="utf-8", xml_declaration=True)
        self.close(True)
