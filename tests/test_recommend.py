import json
import unittest
from urllib.parse import urlparse

from driver_scout import cli, recommend
from driver_scout.model import CERTAINTIES
from tests import helpers


def fixture_findings():
    root, cleanup = helpers.materialize_system()
    try:
        result = cli.scan(root, helpers.read(helpers.DMESG))
    finally:
        cleanup()
    return {f.device.address: f for f in result["findings"]}


class KnowledgeBaseTests(unittest.TestCase):
    def setUp(self):
        self.entries = recommend.load_entries()

    def test_well_formed(self):
        self.assertEqual(recommend.validate_entries(self.entries), [])
        self.assertTrue(10 <= len(self.entries) <= 14)

    def test_required_fields(self):
        for e in self.entries:
            for key in ("id", "match", "packages", "source_url", "source_kind",
                        "last_reviewed", "caveats", "tested"):
                self.assertIn(key, e)
            self.assertEqual(e["last_reviewed"], "2026-12-30")
            self.assertIs(e["tested"], False)
            self.assertEqual(set(e["packages"]), set(recommend.FAMILIES))

    def test_urls_https_and_allow_listed(self):
        urls = []
        for e in self.entries:
            urls.append((e["source_url"], e["source_kind"]))
            urls += [(s["url"], s["kind"]) for s in e.get("sources", {}).values()]
        self.assertTrue(urls)
        for url, kind in urls:
            parts = urlparse(url)
            self.assertEqual(parts.scheme, "https", url)
            host = parts.hostname
            self.assertTrue(any(host == d or host.endswith("." + d)
                                for d in recommend.ALLOWED_SOURCE_DOMAINS), url)
            self.assertIn(kind, ("distro", "vendor"))

    def test_host_check_rejects_lookalikes(self):
        for bad in ("http://nvidia.com/x", "https://evilnvidia.com/x", "https://nvidia.com.evil.org/",
                    "https://github.com/x/y", "https://rpmfusion.org/", "ftp://debian.org/"):
            self.assertFalse(recommend.host_allowed(bad), bad)
        self.assertTrue(recommend.host_allowed("https://wiki.debian.org/wl"))

    def test_no_third_party_sources_mentioned_as_recommendations(self):
        text = json.dumps(self.entries).lower()
        for word in ("ppa:", "aur.archlinux", "github.com", "copr", "rpmfusion", "rpm fusion",
                     "curl ", "wget ", "| sh", "| bash"):
            self.assertNotIn(word, text)

    def test_bad_entry_is_reported(self):
        bad = json.loads(json.dumps(self.entries))
        bad[0]["source_url"] = "http://example.com/x"
        bad[1]["tested"] = True
        self.assertGreaterEqual(len(recommend.validate_entries(bad)), 2)

    def test_per_family_packages(self):
        by_id = {e["id"]: e["packages"] for e in self.entries}
        nv = by_id["nvidia-proprietary"]
        self.assertIn("nvidia-driver", nv["debian"])
        self.assertTrue(nv["ubuntu"][0].startswith("nvidia-driver-"))
        self.assertIsNone(nv["fedora"])
        self.assertEqual(nv["arch"], ["nvidia"])
        self.assertIsNone(nv["opensuse"])
        bw = by_id["broadcom-wl"]
        self.assertEqual(bw["ubuntu"], ["bcmwl-kernel-source"])
        self.assertEqual(bw["debian"], ["broadcom-sta-dkms"])
        for fam in ("fedora", "arch", "opensuse"):
            self.assertIsNone(bw[fam])
        fw = by_id["linux-firmware"]
        self.assertEqual(fw["debian"], ["firmware-linux"])
        self.assertEqual(fw["opensuse"], ["kernel-firmware"])
        self.assertEqual(by_id["firmware-iwlwifi"]["debian"], ["firmware-iwlwifi"])
        self.assertEqual(by_id["firmware-misc-nonfree"]["debian"], ["firmware-misc-nonfree"])
        sof = by_id["sof-firmware"]
        self.assertEqual((sof["debian"], sof["arch"], sof["fedora"]),
                         (["firmware-sof-signed"], ["sof-firmware"], ["alsa-sof-firmware"]))
        for fam in recommend.FAMILIES:
            self.assertEqual(by_id["fwupd-lvfs"][fam], ["fwupd"])

    def test_distro_family(self):
        f = recommend.distro_family
        self.assertEqual(f({"ID": "ubuntu"}), "ubuntu")
        self.assertEqual(f({"ID": "linuxmint", "ID_LIKE": "ubuntu debian"}), "ubuntu")
        self.assertEqual(f({"ID": "raspbian", "ID_LIKE": "debian"}), "debian")
        self.assertEqual(f({"ID": "fedora"}), "fedora")
        self.assertEqual(f({"ID": "arch"}), "arch")
        self.assertEqual(f({"ID": "opensuse-tumbleweed", "ID_LIKE": "opensuse suse"}), "opensuse")
        self.assertIsNone(f({"ID": "manjaro", "ID_LIKE": "arch"}))
        self.assertIsNone(f({"ID": "synthlinux"}))
        self.assertIsNone(f({}))


class MatchingTests(unittest.TestCase):
    def setUp(self):
        self.findings = fixture_findings()

    def ids(self, address, family="debian"):
        return [r.entry_id for r in recommend.recommend_for(self.findings[address], family)]

    def test_fixture_matches(self):
        self.assertEqual(self.ids("0000:00:14.3"), ["firmware-iwlwifi"])
        self.assertEqual(self.ids("0000:01:00.0"), ["nvidia-proprietary"])
        self.assertEqual(self.ids("0000:03:00.0"), ["broadcom-wl"])
        self.assertEqual(self.ids("1-2"), ["firmware-atheros"])
        self.assertEqual(self.ids("0000:04:00.0"), [])  # Realtek NIC with an in-kernel driver

    def test_fallback_used_only_without_specific_entry(self):
        from driver_scout.model import Device, Finding, make_evidence
        dev = Device("pci", "0000:09:00.0", "1234", "5678", "020000")
        ev = [make_evidence("dmesg", "firmware foo/bar.bin failed to load (error -2): x")]
        finding = Finding(dev, "firmware_missing", "confirmed", ev)
        self.assertEqual([r.entry_id for r in recommend.recommend_for(finding, "arch")],
                         ["linux-firmware"])
        ev2 = [make_evidence("dmesg", "firmware iwlwifi-x.ucode failed to load (error -2): x")]
        finding = Finding(dev, "firmware_missing", "confirmed", ev2)
        self.assertEqual([r.entry_id for r in recommend.recommend_for(finding, "arch")],
                         ["firmware-iwlwifi"])

    def test_nvidia_audio_function_and_already_bound_not_matched(self):
        from driver_scout.model import Device, Finding
        audio = Device("pci", "0000:01:00.1", "10de", "10f1", "040300")
        self.assertEqual(recommend.recommend_for(Finding(audio, "no_driver", "confirmed"), "debian"), [])
        gpu = Device("pci", "0000:01:00.0", "10de", "1c82", "030000", driver="nvidia")
        self.assertEqual(recommend.recommend_for(Finding(gpu, "bound", "confirmed"), "debian"), [])

    def test_sof_by_driver_and_firmware(self):
        from driver_scout.model import Device, Finding, make_evidence
        dev = Device("pci", "0000:00:1f.3", "8086", "51ca", "040100", driver="snd_sof_pci_intel_tgl")
        ev = [make_evidence("dmesg", "firmware intel/sof/sof-tgl.ri failed to load (error -2): x")]
        got = recommend.recommend_for(Finding(dev, "firmware_missing", "confirmed", ev), "fedora")
        self.assertEqual([r.entry_id for r in got], ["sof-firmware"])
        self.assertEqual(got[0].packages, ["alsa-sof-firmware"])

    def test_every_family_gives_recommendation_or_explicit_none(self):
        nvidia = self.findings["0000:01:00.0"]
        expect = {"debian": True, "ubuntu": True, "fedora": False, "arch": True, "opensuse": False}
        for fam, has in expect.items():
            rec = recommend.recommend_for(nvidia, fam)[0]
            self.assertEqual(bool(rec.packages), has, fam)
            if not has:
                self.assertIn("no official", rec.summary)
                self.assertEqual(rec.install_commands, [])
        fedora = recommend.recommend_for(nvidia, "fedora")[0]
        self.assertIn("no official Fedora package known", fedora.summary)
        self.assertIn("nvidia.com", fedora.source_url)
        self.assertEqual(fedora.source_kind, "vendor")

    def test_unknown_family_suggests_no_package(self):
        rec = recommend.recommend_for(self.findings["0000:03:00.0"], None)[0]
        self.assertIsNone(rec.packages)
        self.assertIn("not recognised", rec.summary)

    def test_certainty_is_never_a_fact(self):
        everything = []
        for finding in self.findings.values():
            self.assertNotEqual(finding.certainty, "recommendation")
            for fam in recommend.FAMILIES + (None,):
                everything += recommend.recommend_for(finding, fam)
        everything += recommend.system_recommendations("debian")
        self.assertTrue(everything)
        for rec in everything:
            self.assertEqual(rec.certainty, "recommendation")
            self.assertNotEqual(rec.certainty, "confirmed")
            self.assertIn(rec.certainty, CERTAINTIES)
            self.assertEqual(rec.label, "recommendation, not a guarantee")
            self.assertFalse(rec.tested)

    def test_scan_json_keeps_recommendations_separate(self):
        import contextlib
        import io
        root, cleanup = helpers.materialize_system()
        self.addCleanup(cleanup)
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            cli.main(["scan", "--json", "--root", root, "--family", "debian"])
        data = json.loads(out.getvalue())
        for item in data["findings"]:
            self.assertNotEqual(item["certainty"], "recommendation")
            for rec in item["recommendations"]:
                self.assertEqual(rec["certainty"], "recommendation")
        self.assertEqual(data["system_recommendations"][0]["entry_id"], "fwupd-lvfs")


class LookupTests(unittest.TestCase):
    APT_OFFICIAL = """linux-firmware:
  Installed: (none)
  Candidate: 20240909-1
  Version table:
     20240909-1 500
        500 http://deb.debian.org/debian trixie/non-free-firmware amd64 Packages
"""
    APT_PPA = """foo:
  Installed: (none)
  Candidate: 2.0
  Version table:
     2.0 500
        500 https://ppa.launchpadcontent.net/someone/x/ubuntu jammy/main amd64 Packages
"""
    APT_MIXED = """foo:
  Candidate: 2.0
  Version table:
     2.0 500
        500 http://archive.ubuntu.com/ubuntu jammy/main amd64 Packages
        500 https://ppa.launchpadcontent.net/someone/x/ubuntu jammy/main amd64 Packages
"""

    def test_apt_official(self):
        info = recommend.parse_apt_policy(self.APT_OFFICIAL)
        self.assertEqual(info["version"], "20240909-1")
        self.assertTrue(info["official"])
        self.assertEqual(info["origin"], "deb.debian.org")

    def test_apt_third_party_and_mixed(self):
        self.assertFalse(recommend.parse_apt_policy(self.APT_PPA)["official"])
        self.assertFalse(recommend.parse_apt_policy(self.APT_MIXED)["official"])
        self.assertFalse(recommend.parse_apt_policy("x:\n  Candidate: (none)\n")["official"])

    def test_repo_parsers(self):
        dnf = "Name : x\nVersion : 1.0\nRelease : 2.fc40\nRepository : updates\n"
        self.assertTrue(recommend.parse_lookup("fedora", dnf)["official"])
        self.assertEqual(recommend.parse_lookup("fedora", dnf)["version"], "1.0-2.fc40")
        self.assertFalse(recommend.parse_lookup("fedora", dnf.replace("updates", "copr:x"))["official"])
        pac = "Repository : extra\nName : nvidia\nVersion : 550.1-1\n"
        self.assertTrue(recommend.parse_lookup("arch", pac)["official"])
        self.assertFalse(recommend.parse_lookup("arch", pac.replace("extra", "chaotic-aur"))["official"])
        zyp = "Repository : Main Repository (OSS)\nName : kernel-firmware\nVersion : 1-1\n"
        self.assertTrue(recommend.parse_lookup("opensuse", zyp)["official"])
        self.assertFalse(recommend.parse_lookup("opensuse", zyp.replace("Main Repository (OSS)", "home:x"))["official"])

    def test_lookup_uses_runner_and_labels_status(self):
        from driver_scout.safe_exec import Result
        calls = []

        def fake(argv):
            calls.append(argv)
            return Result(argv, 0, self.APT_PPA, "")

        info = recommend.lookup_package("ubuntu", "foo", fake)
        self.assertEqual(calls, [["apt-cache", "policy", "foo"]])
        self.assertEqual(info["status"], "third-party repo: not recommended by Driver Scout")
        ok = recommend.lookup_package("debian", "foo", lambda a: Result(a, 0, self.APT_OFFICIAL, ""))
        self.assertEqual(ok["status"], "official")
        missing = recommend.lookup_package("arch", "foo", lambda a: Result(a, None, "", "", found=False))
        self.assertEqual(missing["status"], "unknown")

    def test_lookup_commands_are_all_allowed_by_safe_exec(self):
        from driver_scout import safe_exec
        for fam in recommend.FAMILIES:
            safe_exec.validate(recommend.lookup_argv(fam, "linux-firmware"))

    def test_attach_skips_templates_and_null(self):
        from driver_scout.safe_exec import Result
        seen = []
        recs = recommend.system_recommendations("debian")
        entries = recommend.load_entries()
        nv = recommend.build_recommendation(
            [e for e in entries if e["id"] == "nvidia-proprietary"][0], "ubuntu")
        recommend.attach_lookups(recs + [nv], lambda a: (seen.append(a), Result(a, 0, self.APT_OFFICIAL, ""))[1])
        self.assertEqual(seen, [["apt-cache", "policy", "fwupd"]])
        self.assertEqual(nv.lookups, [])


if __name__ == "__main__":
    unittest.main()
