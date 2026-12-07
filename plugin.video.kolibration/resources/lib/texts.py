# -*- coding: utf-8 -*-
"""User-facing text, shared by the plugin and the service.

All words come from strings.po (string ids) or from the data files (Kodi and TV menu labels);
this module only assembles them. It does not import Kodi: it receives `get(string_id)`.
"""

STR = {
    "src_download": 30002, "src_local": 30003, "tv_samsung": 30012, "tv_lg": 30013, "tv_generic": 30014,
    "root_setup": 30100, "root_check": 30101, "root_steps": 30102, "root_download": 30103, "root_support": 30104,
    "pack_missing": 30130, "downloading": 30131, "download_file": 30132, "download_ok": 30133,
    "err_network": 30134, "err_hash": 30135, "err_list": 30136, "err_not_offered": 30137, "err_cancelled": 30138,
    "err_local_missing": 30139, "err_local_unverified": 30140, "err_local_hash": 30141, "err_no_folder": 30142,
    "playback_failed": 30143, "files_verified": 30144, "pattern_folder": 30145, "download_all_ok": 30147,
    "local_no_download": 30148,
    "check_title": 30150, "st_ok": 30151, "st_check": 30152, "st_info": 30153, "st_unknown": 30154,
    "where": 30155, "off": 30156,
    "refresh_off": 30160, "refresh_ok": 30161, "whitelist_missing": 30162, "whitelist_4096": 30163,
    "whitelist_ok": 30164, "mode_always": 30165, "mode_on_start_stop": 30166, "mode_on_start": 30167,
    "whitelist_empty": 30168, "pulldown_on": 30170, "double_on": 30172, "limited_off": 30173, "limited_on": 30174,
    "dither_on": 30175, "unknown": 30176, "gui_mode": 30177, "osd_note": 30178,
    "tv_title": 30180, "tv_unverified": 30181,
    "support_title": 30190, "pack_status": 30191, "hdmi": 30192, "hdmi_na": 30193, "source": 30194,
    "tv_model": 30195, "sdr_pack_status": 30196,
    "step_heading": 30300, "show_pattern": 30301, "next": 30302, "previous": 30303, "read_again": 30304,
    "finish": 30305, "close": 30306, "setup_done": 30307,
    "h_tv": 30310, "h_kodi": 30311, "h_how": 30312, "pattern_note": 30313, "why": 30314, "not_on_tv": 30315,
}
STATUS_KEY = {"ok": "st_ok", "check": "st_check", "info": "st_info", "unknown": "st_unknown"}


class Texts(object):
    def __init__(self, get):
        self.get = get

    def L(self, key, *args):
        text = self.get(STR[key])
        return text % args if args else text

    # -- setup steps --------------------------------------------------------------------------------------

    def step_title(self, step):
        return self.get(step["title"])

    def step_heading(self, number, total, step):
        return self.L("step_heading", number, total, self.step_title(step))

    def tv_lines(self, profile, setting_ids, why=None):
        """One block per TV setting the profile knows: recommended value, where, and why."""
        by_id = dict((s["id"], s) for s in profile["settings"])
        lines = []
        for sid in setting_ids:
            if sid not in by_id:
                continue
            lines += ["- %s" % by_id[sid]["name"], "    " + by_id[sid]["path"]]
            if why and sid in why:
                lines.append("    " + self.L("why", self.get(why[sid])))
        return lines

    def kodi_lines(self, setting_ids, locations):
        out = []
        for sid in setting_ids:
            loc = locations.get(sid)
            if loc:
                out += ["- %s" % loc["name"], "    " + self.L("where", loc["path"], loc["level"])]
        return out

    def step_text(self, step, profile, why, kodi_locations):
        out = []
        tv = self.tv_lines(profile, step["tv"], why)
        out += ["[B]%s[/B]" % self.L("h_tv", profile["name"])] + (tv or [self.L("not_on_tv")]) + [""]
        kodi = self.kodi_lines(step.get("kodi", []), kodi_locations)
        if kodi:
            out += ["[B]%s[/B]" % self.L("h_kodi")] + kodi + [""]
        out += ["[B]%s[/B]" % self.L("h_how"), self.get(step["text"])]
        if step.get("pattern"):
            out += ["", self.L("pattern_note", step["pattern"])]
        if tv and not profile.get("verified") and profile["id"] != "generic":
            out += ["", self.L("tv_unverified")]
        return "\n".join(out)

    def plot(self, step):
        return self.get(step["text"])

    # -- Kodi settings check ------------------------------------------------------------------------------

    def finding(self, key, args):
        if key == "refresh_ok":
            return self.L("refresh_ok", self.L("mode_" + args[0]))
        return self.L(key, *args)

    def finding_line(self, finding):
        status, _, key, args = finding
        return "[%s] %s" % (self.L(STATUS_KEY[status]), self.finding(key, args))
