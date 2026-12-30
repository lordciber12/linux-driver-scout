"""Self-contained dark HTML report: inline CSS and a little inline JS, no
external scripts, styles, fonts or images. Links appear only as plain anchors
to the documented source pages of recommendations."""
import html
from typing import Dict, List, Optional

from . import __version__
from .recommend import LABEL, Recommendation

STATUS_CLASS = {
    "bound": "ok", "no_driver": "bad", "module_available_not_loaded": "warn",
    "firmware_missing": "bad", "alternative_available": "info", "unknown": "mute",
}
CERT_CLASS = {"confirmed": "ok", "inferred": "info", "recommendation": "rec"}

CSS = """
:root{color-scheme:dark;--bg:#0f1318;--panel:#171d25;--line:#2a323d;--text:#dfe5ec;--mute:#8d99a8;
--ok:#3fb27f;--bad:#e5534b;--warn:#d9a441;--info:#58a6ff;--rec:#c792ea}
*{box-sizing:border-box}[hidden]{display:none!important}body{margin:0;background:var(--bg);color:var(--text);
font:15px/1.5 system-ui,-apple-system,"Segoe UI",Roboto,sans-serif}
main{max-width:1100px;margin:0 auto;padding:16px}h1{font-size:1.4rem;margin:.2em 0}
h2{font-size:1.05rem;margin:1.4em 0 .5em}.sub{color:var(--mute);font-size:.9rem}
.cards{display:grid;grid-template-columns:repeat(auto-fit,minmax(130px,1fr));gap:10px;margin:14px 0}
.card{background:var(--panel);border:1px solid var(--line);border-radius:8px;padding:10px 12px}
.card b{display:block;font-size:1.6rem}.card span{color:var(--mute);font-size:.8rem}
.chips{display:flex;flex-wrap:wrap;gap:8px;margin:10px 0}
.chip{background:var(--panel);color:var(--text);border:1px solid var(--line);border-radius:999px;
padding:4px 12px;cursor:pointer;font:inherit}.chip[aria-pressed=true]{border-color:var(--info);color:var(--info)}
.tablewrap{overflow-x:auto}table{width:100%;border-collapse:collapse;background:var(--panel);
border:1px solid var(--line);border-radius:8px}th,td{padding:8px 10px;text-align:left;
border-bottom:1px solid var(--line);vertical-align:top}th{color:var(--mute);font-size:.8rem;text-transform:uppercase}
.badge{display:inline-block;border-radius:5px;padding:1px 8px;font-size:.8rem;border:1px solid;white-space:nowrap}
.b-ok{color:var(--ok)}.b-bad{color:var(--bad)}.b-warn{color:var(--warn)}.b-info{color:var(--info)}
.b-mute{color:var(--mute)}.b-rec{color:var(--rec);border-style:dashed}
button.more{background:none;border:1px solid var(--line);color:var(--info);border-radius:5px;cursor:pointer;font:inherit}
tr.detail td{background:#12171d}tr.detail[hidden]{display:none}
.panel{border:1px solid var(--line);border-radius:8px;padding:10px 12px;margin:10px 0}
.panel h3{margin:0 0 6px;font-size:.95rem}
.recblock{border:2px dashed var(--rec);background:#1b1624}
ul{margin:.3em 0;padding-left:1.2em}pre{white-space:pre-wrap;word-break:break-word;background:#0b0e12;
border:1px solid var(--line);border-radius:6px;padding:10px;font-size:.85rem;overflow-x:auto}
a{color:var(--info)}code{background:#0b0e12;padding:0 4px;border-radius:4px}
.foot{color:var(--mute);font-size:.8rem;margin:24px 0}
@media(max-width:640px){thead{display:none}table,tbody,tr,td{display:block}
tr.row{border-bottom:2px solid var(--line);padding:6px 0}td{border:0;padding:3px 10px}
td::before{content:attr(data-label) ": ";color:var(--mute)}}
"""

JS = """
(function(){
var chips=document.querySelectorAll('.chip'),rows=document.querySelectorAll('tr.row');
function apply(f){rows.forEach(function(r){
var show=f==='all'||(f==='rec'?r.dataset.rec==='1':r.dataset.status===f);
r.hidden=!show;var d=document.getElementById(r.dataset.detail);if(d&&!show){d.hidden=true;}});
chips.forEach(function(c){c.setAttribute('aria-pressed',c.dataset.filter===f?'true':'false');});}
chips.forEach(function(c){c.addEventListener('click',function(){apply(c.dataset.filter);});});
document.querySelectorAll('button.more').forEach(function(b){b.addEventListener('click',function(){
var d=document.getElementById(b.dataset.target);d.hidden=!d.hidden;
b.setAttribute('aria-expanded',d.hidden?'false':'true');});});
})();
"""


def e(value: object) -> str:
    return html.escape("" if value is None else str(value), quote=True)


def badge(text: str, cls: str) -> str:
    return '<span class="badge b-%s">%s</span>' % (cls, e(text))


def _source_anchor(rec: Dict) -> str:
    if not rec.get("source_url"):
        return "no source page for this distro family"
    return ('<a href="%s" rel="noopener noreferrer">%s</a> (%s; not opened by Driver Scout)'
            % (e(rec["source_url"]), e(rec["source_url"]), e(rec.get("source_kind"))))


def _lookup_html(rec: Dict) -> str:
    if not rec.get("lookups"):
        return ""
    items = []
    for look in rec["lookups"]:
        items.append("<li><code>%s</code>: version %s, origin %s &rarr; %s%s</li>" % (
            e(look["package"]), e(look.get("version") or "unknown"),
            e(look.get("origin") or "unknown"), e(look.get("status")),
            (" (%s)" % e(look["detail"])) if look.get("detail") else ""))
    return "<ul>%s</ul>" % "".join(items)


def _rec_block(rec: Dict) -> str:
    packages = ", ".join(rec["packages"]) if rec["packages"] else "none known"
    caveats = "".join("<li>%s</li>" % e(c) for c in rec["caveats"])
    return (
        '<div class="panel recblock"><h3>Recommendation (not certain): %s</h3>'
        '<p>%s %s &middot; tested: %s &middot; reviewed %s</p>'
        '<p>%s. Packages: %s.</p><p>Source: %s</p>%s<ul>%s</ul></div>'
        % (e(rec["title"]), badge(rec["certainty"], "rec"), badge(LABEL, "rec"),
           "yes" if rec["tested"] else "no", e(rec["last_reviewed"]), e(rec["summary"]),
           e(packages), _source_anchor(rec), _lookup_html(rec), caveats))


def _evidence_html(item: Dict) -> str:
    evidence = "".join("<li><b>%s</b>: %s</li>" % (e(x["source"]), e(x["detail"]))
                       for x in item["evidence"])
    return '<div class="panel"><h3>Evidence</h3><ul>%s</ul></div>' % evidence


def _compat_html(item: Dict) -> str:
    candidates = ", ".join(item["candidate_modules"]) or "none"
    return (
        '<div class="panel"><h3>Compatibility &amp; origin</h3><ul>'
        "<li>Bound driver version: %s</li><li>Candidate modules (modules.alias): %s</li>"
        "<li>Compatibility: %s</li><li>Origin: %s</li></ul></div>"
        % (e(item.get("version") or "not read"), e(candidates),
           e(item.get("compatibility") or "not read"), e(item.get("origin") or "not read")))


def render_report(system: Dict, items: List[Dict], recs_by_index: List[List[Dict]],
                  plans_by_index: List[str], system_recs: List[Dict], system_plan: str,
                  family: Optional[str]) -> str:
    """Build the report. ``items`` are already redacted public dicts."""
    statuses = [i["status"] for i in items]
    n_recs = sum(len(r) for r in recs_by_index) + len(system_recs)
    cards = [
        ("Devices", len(items)), ("Bound", statuses.count("bound")),
        ("No driver", statuses.count("no_driver")),
        ("Firmware missing", statuses.count("firmware_missing")),
        ("Recommendations", n_recs),
    ]
    card_html = "".join('<div class="card"><b>%d</b><span>%s</span></div>' % (n, e(t))
                        for t, n in cards)
    present = sorted(set(statuses))
    chips = ['<button class="chip" data-filter="all" aria-pressed="true">All</button>']
    chips += ['<button class="chip" data-filter="%s" aria-pressed="false">%s</button>' % (e(s), e(s))
              for s in present]
    chips.append('<button class="chip" data-filter="rec" aria-pressed="false">has recommendation</button>')

    rows = []
    for idx, item in enumerate(items):
        dev = item["device"]
        recs = recs_by_index[idx]
        detail_id = "d%d" % idx
        ident = "%s:%s" % (dev["vendor_id"] or "????", dev["device_id"] or "????")
        rows.append(
            '<tr class="row" data-status="%s" data-rec="%d" data-detail="%s">'
            '<td data-label="Address">%s %s</td><td data-label="ID">%s</td>'
            '<td data-label="Name">%s</td><td data-label="Driver">%s</td>'
            '<td data-label="Status">%s</td><td data-label="Certainty">%s</td>'
            '<td><button class="more" data-target="%s" aria-expanded="false">details</button></td></tr>'
            % (e(item["status"]), 1 if recs else 0, detail_id, e(dev["bus"]), e(dev["address"]),
               e(ident), e(dev["name"] or "-"), e(dev["driver"] or "-"),
               badge(item["status"], STATUS_CLASS.get(item["status"], "mute")),
               badge(item["certainty"], CERT_CLASS.get(item["certainty"], "mute")), detail_id))
        extra = ""
        if dev.get("serial"):
            extra = "<p class=\"sub\">Serial: %s</p>" % e(dev["serial"])
        recblocks = "".join(_rec_block(r) for r in recs)
        plan = ""
        if recs:
            plan = ('<div class="panel"><h3>Manual action plan (text only, never executed)</h3>'
                    "<pre>%s</pre></div>" % e(plans_by_index[idx]))
        rows.append('<tr class="detail" id="%s" hidden><td colspan="7">%s%s%s%s%s</td></tr>'
                    % (detail_id, extra, _evidence_html(item), _compat_html(item), recblocks, plan))

    sys_html = ""
    if system_recs:
        sys_html = ("<h2>System-level suggestions</h2>%s"
                    '<div class="panel"><h3>Manual action plan (text only, never executed)</h3>'
                    "<pre>%s</pre></div>"
                    % ("".join(_rec_block(r) for r in system_recs), e(system_plan)))

    return (
        '<!DOCTYPE html>\n<html lang="en"><head><meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width, initial-scale=1">'
        "<title>Linux Driver Scout report</title><style>%s</style></head><body><main>"
        "<h1>Linux Driver Scout report</h1>"
        '<p class="sub">Version %s &middot; distro: %s &middot; kernel: %s &middot; family: %s'
        " &middot; read-only scan; nothing was changed. Serials, MAC addresses and the hostname are"
        " redacted by default.</p>"
        '<div class="cards">%s</div><div class="chips">%s</div>'
        '<div class="tablewrap"><table><thead><tr><th>Address</th><th>ID</th><th>Name</th>'
        "<th>Driver</th><th>Status</th><th>Certainty</th><th></th></tr></thead><tbody>%s</tbody></table></div>"
        "%s<p class=\"foot\">Statuses and certainties other than &ldquo;recommendation&rdquo; are facts read "
        "from this machine or inferred from it. Recommendations come from a small built-in knowledge "
        "base and are %s.</p><script>%s</script></main></body></html>\n"
        % (CSS, e(__version__), e(system.get("distro") or "unknown"), e(system.get("kernel") or "unknown"),
           e(family or "not recognised"), card_html, "".join(chips), "".join(rows), sys_html,
           e(LABEL), JS))
