# -*- coding: utf-8 -*-
from __future__ import absolute_import, print_function
import os
from enigma import getDesktop, gFont
try:
    from xml.etree.cElementTree import iterparse, Element, SubElement, ElementTree
except ImportError:
    from xml.etree.ElementTree import iterparse, Element, SubElement, ElementTree

from Screens.Screen import Screen
from Components.ActionMap import ActionMap
from Components.SelectionList import SelectionList, SelectionEntryComponent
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


class ChannelSelectorScreen(Screen):
    def __init__(self, session):
        try:
            self.desktop_w = getDesktop(0).size().width()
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
        self["list"] = SelectionList(self.entries)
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
            if self.desktop_w >= 1900 and hasattr(self["list"], "l") and self["list"].l:
                self["list"].l.setFont(0, gFont("Regular", 27))
                self["list"].l.setItemHeight(48)
        except Exception:
            pass

    def load_channels(self):
        items = []
        if not os.path.exists(CHANNELS_XML):
            return items
        idx = 0
        for event, elem in iterparse(CHANNELS_XML, events=("end",)):
            if elem.tag == "channel":
                xmltv_id = elem.attrib.get("id", "")
                name = elem.attrib.get("name", xmltv_id)
                bouquet = elem.attrib.get("bouquet", "Famous EPG")
                sat = elem.attrib.get("sat", "")
                sref = (elem.text or "").strip()
                enabled = elem.attrib.get("enabled", "1") == "1"
                label = "[%s | %s] %s" % (sat or "SAT", bouquet, name)
                items.append(
                    SelectionEntryComponent(
                        label,
                        (xmltv_id, sref, name, bouquet, sat),
                        idx,
                        enabled,
                    )
                )
                idx += 1
                elem.clear()
        return items

    def update_summary(self):
        selected = sum(1 for item in self["list"].list if item[0][3])
        total = len(self["list"].list)
        self["bouquet_summary"].setText(
            _("Selected Channels: %d / %d (All Famous EPG Bouquets)") % (selected, total)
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

    def enable_all_famous(self):
        rebuilt = []
        for idx, item in enumerate(self["list"].list):
            meta = item[0]
            rebuilt.append(SelectionEntryComponent(meta[0], meta[1], idx, True))
        self.entries = rebuilt
        self["list"].setList(self.entries)
        self.update_summary()

    def save_channels(self):
        root = Element("channels")
        for item in self["list"].list:
            meta = item[0]
            value, selected = meta[1], meta[3]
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
        tree = ElementTree(root)
        tree.write(CHANNELS_XML, encoding="utf-8", xml_declaration=True)
        self.close(True)
