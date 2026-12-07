# -*- coding: utf-8 -*-
"""User-facing text, shared by the plugin and the service.

All words come from strings.po (string ids) or from the data files (Kodi and TV menu labels);
this module only assembles them. It does not import Kodi: it receives `get(string_id)`.
"""

STR = {
    "src_download": 30002, "src_local": 30003, "tv_samsung": 30012, "tv_lg": 30013, "tv_generic": 30014,
    "root_probe": 30100, "root_check": 30101, "root_tv": 30102, "root_download": 30103, "root_support": 30104,
    "play_no_instr": 30105, "show_instr": 30106,
    "pack_missing": 30130, "downloading": 30131, "download_file": 30132, "download_ok": 30133,
    "err_network": 30134, "err_hash": 30135, "err_list": 30136, "err_not_offered": 30137, "err_cancelled": 30138,
    "err_local_missing": 30139, "err_local_unverified": 30140, "err_local_hash": 30141, "err_no_folder": 30142,
    "playback_failed": 30143, "files_verified": 30144, "pattern_folder": 30145, "download_all_ok": 30147,
    "local_no_download": 30148,
    "check_title": 30150, "st_ok": 30151, "st_check": 30152, "st_info": 30153, "st_unknown": 30154,
    "where": 30155, "off": 30156,
    "root_images": 30107, "slideshow": 30108, "show_no_instr": 30109, "slideshow_hint": 30146,
    "image_pack_status": 30196, "h_kodi": 30456, "root_sdr": 30198, "sdr_pack_status": 30197,
    "root_hdr": 30199, "hdr_pack_status": 30207,
    "refresh_off": 30160, "refresh_ok": 30161, "whitelist_missing": 30162, "whitelist_4096": 30163,
    "whitelist_ok": 30164, "mode_always": 30165, "mode_on_start_stop": 30166, "mode_on_start": 30167,
    "whitelist_empty": 30168, "pulldown_on": 30170, "double_on": 30172, "limited_off": 30173, "limited_on": 30174,
    "dither_on": 30175, "unknown": 30176, "gui_mode": 30177, "osd_note": 30178,
    "tv_title": 30180, "tv_unverified": 30181, "tv_empty": 30182,
    "support_title": 30190, "pack_status": 30191, "hdmi": 30192, "hdmi_na": 30193, "source": 30194,
    "tv_model": 30195,
    "h_purpose": 30450, "h_expect": 30451, "h_adjust": 30452, "h_tv": 30453, "h_record": 30454, "h_mistakes": 30455,
    "prep_item": 30460, "prep_title": 30461, "prep_intro": 30462, "prep_kodi": 30463,
    "results": 30470, "results_none": 30471, "results_clear": 30472, "results_clear_q": 30473,
    "results_saved": 30474, "not_answered": 30475, "results_hdmi": 30476, "results_file": 30477,
    "results_kodi": 30478, "not_recorded": 30479,
}
STATUS_KEY = {"ok": "st_ok", "check": "st_check", "info": "st_info", "unknown": "st_unknown"}
# offsets from a pattern's "text" id
PURPOSE, EXPECT, ADJUST, RECORD, MISTAKES, HINT = range(6)


class Texts(object):
    def __init__(self, get):
        self.get = get

    def L(self, key, *args):
        text = self.get(STR[key])
        return text % args if args else text

    def pattern_text(self, pattern, offset):
        return self.get(pattern["text"] + offset)

    def title(self, pattern):
        return self.get(pattern["title"])

    # -- instructions -------------------------------------------------------------------------------------

    def tv_lines(self, profile, setting_ids):
        by_id = dict((s["id"], s) for s in profile["settings"])
        lines = ["- %s: %s" % (by_id[i]["name"], by_id[i]["path"]) for i in setting_ids if i in by_id]
        if not lines:
            return [self.L("tv_empty")]
        if not profile.get("verified") and profile["id"] != "generic":
            lines.append(self.L("tv_unverified"))
        return lines

    def kodi_lines(self, setting_ids, locations):
        out = []
        for sid in setting_ids:
            loc = locations.get(sid)
            if loc:
                out += ["- %s" % loc["name"], "    " + self.L("where", loc["path"], loc["level"])]
        return out

    def instructions(self, pattern, profile, kodi_locations=None):
        out = []
        for key, offset in (("h_purpose", PURPOSE), ("h_expect", EXPECT), ("h_adjust", ADJUST)):
            out += ["[B]%s[/B]" % self.L(key), self.pattern_text(pattern, offset), ""]
        kodi = self.kodi_lines(pattern.get("kodi", []), kodi_locations or {})
        if kodi:
            out += ["[B]%s[/B]" % self.L("h_kodi")] + kodi + [""]
        out += ["[B]%s[/B]" % self.L("h_tv", profile["name"])] + self.tv_lines(profile, pattern.get("tv", [])) + [""]
        for key, offset in (("h_record", RECORD), ("h_mistakes", MISTAKES)):
            out += ["[B]%s[/B]" % self.L(key), self.pattern_text(pattern, offset), ""]
        return "\n".join(out).rstrip()

    def plot(self, pattern):
        return "%s[CR][CR]%s" % (self.pattern_text(pattern, PURPOSE), self.pattern_text(pattern, EXPECT))

    def prep(self, profile, prep_ids):
        return "\n".join([self.L("prep_intro"), ""] + self.tv_lines(profile, prep_ids) + ["", self.L("prep_kodi")])

    # -- Kodi settings check ------------------------------------------------------------------------------

    def finding(self, key, args):
        if key == "refresh_ok":
            return self.L("refresh_ok", self.L("mode_" + args[0]))
        return self.L(key, *args)

    def finding_line(self, finding):
        status, _, key, args = finding
        return "[%s] %s" % (self.L(STATUS_KEY[status]), self.finding(key, args))

    # -- questions and results ------------------------------------------------------------------------------

    def option_label(self, option):
        return self.get(option["label"]) if "label" in option else option["value"]

    def answer_text(self, question, chosen):
        """chosen: list of option indexes, or None when the question was skipped."""
        if chosen is None:
            return self.L("not_answered")
        labels = [self.option_label(question["options"][i]) for i in chosen]
        return ", ".join(labels) if labels else "-"

    def results_summary(self, entries, catalog_patterns):
        """Latest entry per pattern, in catalogue order."""
        if not entries:
            return self.L("results_none")
        latest = {}
        for e in entries:
            latest[e["pattern"]] = e
        out = []
        for p in catalog_patterns:
            e = latest.get(p["id"])
            if e is None:
                continue
            out.append("[B]%s[/B]  (%s, %s)" % (self.title(p), e["time"], e.get("tv", "")))
            for qa in e["answers"]:
                out.append("- %s %s" % (qa["question"], qa["answer"]))
            out.append(self.L("results_hdmi", e.get("hdmi") or self.L("not_recorded")))
            if e.get("kodi"):
                out.append(self.L("results_kodi"))
                out += ["  " + line for line in e["kodi"]]
            out.append("")
        return "\n".join(out).rstrip() or self.L("results_none")
