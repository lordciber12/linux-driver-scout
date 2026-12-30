"""Optional dark-theme desktop viewer (tkinter / ttk, standard library only).

The GUI is a *viewer*. It shows the same read-only scan as the command line
and the HTML report. It never executes anything: the action plan is text, shown
behind a consent screen, with Copy buttons so that *you* can paste the commands
into a terminal yourself.

The logic lives in pure functions (``build_view_model`` and friends) that need
no display, so they are unit-tested without Tk. ``tkinter`` is imported only
when the window is actually opened.
"""
import os
import re
import sys
from typing import Dict, List, Optional, Tuple

from . import __version__
from .recommend import LABEL

# ---- palette -----------------------------------------------------------
BG = "#0d1117"
PANEL = "#161b22"
PANEL_HI = "#1c2330"
BORDER = "#30363d"
TEXT = "#e6edf3"
MUTED = "#8b949e"
CYAN = "#22d3ee"
VIOLET = "#8b5cf6"
GREEN = "#3fb950"
AMBER = "#d29922"
RED = "#f85149"

STATUS_COLORS = {
    "bound": GREEN,
    "no_driver": RED,
    "module_available_not_loaded": AMBER,
    "firmware_missing": AMBER,
    "alternative_available": VIOLET,
    "unknown": MUTED,
    "system": CYAN,
}

TAB_EVIDENCE = "Evidence"
TAB_COMPAT = "Compatibility & origin"
TAB_REC = "Recommendation (not certain)"
TAB_PLAN = "Action plan (manual)"
TAB_TITLES = (TAB_EVIDENCE, TAB_COMPAT, TAB_REC, TAB_PLAN)

CONSENT_BUTTON = "I understand, show me the commands"
NEVER_EXECUTES = "Driver Scout never runs these commands. You copy them and run them yourself."

NO_DISPLAY_HELP = (
    "Driver Scout GUI cannot start: %s\n"
    "You can still get the same information without a window:\n"
    "  python3 -m driver_scout scan --html report.html   (open report.html in a browser)\n"
    "  python3 -m driver_scout scan                      (plain-text table)"
)

_SECTION_RE = re.compile(r"^[A-Z][A-Z /]+[A-Z]\b")


# ---- pure view-model (no Tk) --------------------------------------------

def status_color(status: str) -> str:
    return STATUS_COLORS.get(status, MUTED)


def extract_commands(plan_text: str) -> List[Tuple[str, str]]:
    """Return (section, command) pairs from a plan text.

    Plans indent each command by exactly four spaces; evidence, notes and
    numbered steps use other indentation, so they are not picked up.
    """
    section = ""
    found = []  # type: List[Tuple[str, str]]
    for line in plan_text.splitlines():
        if line and not line.startswith(" "):
            match = _SECTION_RE.match(line)
            if match:
                section = match.group(0).strip()
            continue
        if line.startswith("    ") and not line.startswith("     ") and line.strip():
            found.append((section, line.strip()))
    return found


def evidence_text(item: dict) -> str:
    dev = item["device"]
    lines = ["Device: %s %s (%s:%s) %s" % (
        dev["bus"], dev["address"], dev.get("vendor_id") or "????",
        dev.get("device_id") or "????", dev.get("name") or "")]
    lines.append("Status: %s | certainty: %s | driver: %s" % (
        item["status"], item["certainty"], dev.get("driver") or "none bound"))
    if dev.get("serial"):
        lines.append("Serial: %s" % dev["serial"])
    lines.append("")
    if item["evidence"]:
        for ev in item["evidence"]:
            lines.append("- [%s] %s" % (ev["source"], ev["detail"]))
    else:
        lines.append("- (no evidence lines)")
    return "\n".join(lines).rstrip()


def compat_text(item: dict) -> str:
    candidates = ", ".join(item.get("candidate_modules") or []) or "none"
    return "\n".join([
        "Bound driver version: %s" % (item.get("version") or "not read"),
        "Candidate modules (kernel modules.alias, inferred): %s" % candidates,
        "Compatibility: %s" % (item.get("compatibility") or "not read"),
        "Origin: %s" % (item.get("origin") or "not read"),
        "",
        "\"not read\" means Driver Scout did not read this value from your system;",
        "it does not mean the answer is good or bad.",
    ])


def recommendation_text(recs: List[dict]) -> str:
    lines = ["%s" % LABEL.upper(), ""]
    if not recs:
        lines.append("No recommendation in the built-in knowledge base matches this entry.")
        return "\n".join(lines)
    for rec in recs:
        packages = ", ".join(rec["packages"]) if rec["packages"] else "none known"
        lines += [
            rec["title"],
            "  certainty: %s | tested on real hardware: %s | reviewed: %s" % (
                rec["certainty"], "yes" if rec["tested"] else "no", rec["last_reviewed"]),
            "  %s" % rec["summary"],
            "  packages: %s" % packages,
        ]
        if rec.get("source_url"):
            lines.append("  source (%s): %s   [not opened by Driver Scout]" % (
                rec.get("source_kind"), rec["source_url"]))
        else:
            lines.append("  source: no source page for this distro family")
        for look in rec.get("lookups") or []:
            lines.append("  local lookup: %s version %s origin %s -> %s" % (
                look["package"], look.get("version") or "unknown",
                look.get("origin") or "unknown", look.get("status")))
        for caveat in rec.get("caveats") or []:
            lines.append("  caveat: %s" % caveat)
        lines.append("")
    return "\n".join(lines).rstrip()


def _row(kind: str, index: int, item: Optional[dict], recs: List[dict], plan_text: str) -> dict:
    if item is None:  # system-level suggestions
        status = "system"
        row = {
            "kind": kind, "index": index, "address": "(system)", "bus": "sys", "id": "",
            "name": "System-level suggestions", "driver": "-", "status": status,
            "certainty": "recommendation",
            "evidence": "System-level suggestions are not tied to one device.\n"
                        "They come from the built-in knowledge base, not from a scan of a device.",
            "compat": "Not applicable: this entry is not a device.",
        }
    else:
        dev = item["device"]
        status = item["status"]
        row = {
            "kind": kind, "index": index, "address": dev["address"], "bus": dev["bus"],
            "id": "%s:%s" % (dev.get("vendor_id") or "????", dev.get("device_id") or "????"),
            "name": dev.get("name") or "-", "driver": dev.get("driver") or "-",
            "status": status, "certainty": item["certainty"],
            "evidence": evidence_text(item), "compat": compat_text(item),
        }
    row.update({
        "color": status_color(status),
        "has_rec": bool(recs),
        "rec": recommendation_text(recs),
        "plan": plan_text if recs else "",
        "commands": extract_commands(plan_text) if recs else [],
    })
    return row


def build_view_model(system: dict, items: List[dict], recs_by_index: List[List[dict]],
                     plans_by_index: List[str], system_recs: List[dict], system_plan: str,
                     family: Optional[str]) -> dict:
    """Everything the window shows, as plain data. ``items`` are redacted public dicts."""
    statuses = [i["status"] for i in items]
    n_recs = sum(len(r) for r in recs_by_index) + len(system_recs)
    cards = [
        {"title": "Devices", "value": len(items), "color": CYAN},
        {"title": "Bound", "value": statuses.count("bound"), "color": GREEN},
        {"title": "No driver", "value": statuses.count("no_driver"), "color": RED},
        {"title": "Firmware missing", "value": statuses.count("firmware_missing"), "color": AMBER},
        {"title": "Recommendations", "value": n_recs, "color": VIOLET},
    ]
    rows = [_row("device", i, item, recs_by_index[i], plans_by_index[i])
            for i, item in enumerate(items)]
    if system_recs:
        rows.append(_row("system", len(items), None, system_recs, system_plan))
    chips = [{"key": "all", "label": "All", "color": CYAN}]
    chips += [{"key": s, "label": s, "color": status_color(s)} for s in sorted(set(statuses))]
    chips.append({"key": "rec", "label": "has recommendation", "color": VIOLET})
    return {
        "title": "Linux Driver Scout",
        "version": __version__,
        "subtitle": "distro: %s | kernel: %s | family: %s" % (
            system.get("distro") or "unknown", system.get("kernel") or "unknown",
            family or "not recognised"),
        "safety_line": "Read-only scan. Nothing is executed or changed. Serials, MACs and hostname redacted.",
        "cards": cards,
        "chips": chips,
        "columns": ["Address", "ID", "Name", "Driver", "Status", "Certainty"],
        "rows": rows,
        "tabs": list(TAB_TITLES),
        "rec_label": LABEL,
        "footer": "Statuses are facts read from this machine or inferred from it. "
                  "Recommendations are labelled \"%s\"." % LABEL,
    }


def filter_rows(rows: List[dict], key: str) -> List[dict]:
    if key == "all":
        return list(rows)
    if key == "rec":
        return [r for r in rows if r["has_rec"]]
    return [r for r in rows if r["status"] == key]


def load_view_model(root: str, dmesg: Optional[str] = None,
                    family: Optional[str] = None) -> dict:
    """Run the same read-only scan as the CLI and build the view-model."""
    from . import cli, collectors, plan
    from .redact import redact_text
    dmesg_text = collectors.read_text(dmesg) if dmesg else None
    result = cli.scan(root, dmesg_text)
    extra = cli.analyze(result, family, False)
    hostname = result["hostname"]
    items = [cli.finding_to_public(f, hostname, False) for f in result["findings"]]
    recs = [[r.to_dict() for r in rl] for rl in extra["per_device"]]
    plans = [redact_text(plan.build_plan(f, r, extra["family"], result["system"]), hostname)
             for f, r in zip(result["findings"], extra["per_device"])]
    system_recs = [r.to_dict() for r in extra["system"]]
    system_plan = redact_text(
        plan.build_plan(None, extra["system"], extra["family"], result["system"]), hostname)
    return build_view_model(result["system"], items, recs, plans, system_recs, system_plan,
                            extra["family"])


def display_problem() -> Optional[str]:
    """Return a human reason if a window cannot be opened, else None."""
    try:
        import tkinter  # noqa: F401
    except ImportError:
        return ("the Python tkinter module is not installed "
                "(on Debian/Ubuntu it is the package python3-tk; on Fedora python3-tkinter)")
    if sys.platform.startswith("linux") and not (
            os.environ.get("DISPLAY") or os.environ.get("WAYLAND_DISPLAY")):
        return "no graphical display found (DISPLAY is not set)"
    return None


# ---- Tk window ----------------------------------------------------------

def draw_logo(canvas, size: int = 56) -> None:
    """Magnifier over a chip, drawn with canvas primitives (no image files)."""
    s = size / 64.0

    def c(*pts):
        return [p * s for p in pts]

    pin = max(2, int(3 * s))
    canvas.delete("all")
    for i in range(5):  # chip pins
        off = 14 + i * 9
        canvas.create_line(*c(off, 6, off, 14), fill=VIOLET, width=pin)
        canvas.create_line(*c(off, 50, off, 58), fill=VIOLET, width=pin)
        canvas.create_line(*c(6, off, 14, off), fill=VIOLET, width=pin)
        canvas.create_line(*c(50, off, 58, off), fill=VIOLET, width=pin)
    canvas.create_rectangle(*c(12, 12, 52, 52), outline=VIOLET, fill=PANEL, width=pin)
    canvas.create_rectangle(*c(22, 22, 42, 42), outline="#5b3fb5", fill="#241a45", width=1)
    canvas.create_oval(*c(26, 24, 52, 50), outline=CYAN, width=max(3, int(5 * s)))
    canvas.create_line(*c(46, 46, 59, 59), fill=CYAN, width=max(3, int(6 * s)), capstyle="round")


def run_gui(root_dir: str = "/", dmesg: Optional[str] = None,
            family: Optional[str] = None) -> int:
    problem = display_problem()
    if problem:
        print(NO_DISPLAY_HELP % problem, file=sys.stderr)
        return 1
    if not os.path.isdir(root_dir):
        print("error: root is not a directory: %s" % root_dir, file=sys.stderr)
        return 2
    import tkinter as tk
    try:
        window = tk.Tk()
    except tk.TclError as exc:
        print(NO_DISPLAY_HELP % ("tkinter could not open a window (%s)" % exc), file=sys.stderr)
        return 1
    model = load_view_model(root_dir, dmesg, family)
    App(window, model)
    window.mainloop()
    return 0


class App:
    def __init__(self, window, model: dict) -> None:
        import tkinter as tk
        from tkinter import ttk
        self.tk, self.ttk = tk, ttk
        self.window = window
        self.model = model
        self.visible = []  # type: List[dict]
        self.current = None
        self.chip_buttons = {}  # type: Dict[str, tuple]
        self.active_filter = "all"
        window.title("Linux Driver Scout %s" % model["version"])
        window.geometry("1120x760")
        window.minsize(900, 600)
        window.configure(bg=BG)
        self._style()
        self._header()
        self._cards()
        self._chips()
        tk.Label(window, text=model["footer"], bg=BG, fg=MUTED, anchor="w",
                 font=("TkDefaultFont", 9)).pack(side="bottom", fill="x", padx=16, pady=(0, 8))
        self._body()
        self._refill()

    # -- construction
    def _style(self) -> None:
        ttk = self.ttk
        style = ttk.Style(self.window)
        try:
            style.theme_use("clam")
        except self.tk.TclError:
            pass
        style.configure("Treeview", background=PANEL, fieldbackground=PANEL, foreground=TEXT,
                        bordercolor=BORDER, rowheight=26, borderwidth=0)
        style.configure("Treeview.Heading", background=PANEL_HI, foreground=CYAN,
                        bordercolor=BORDER, relief="flat", font=("TkDefaultFont", 10, "bold"))
        style.map("Treeview", background=[("selected", "#243044")],
                  foreground=[("selected", TEXT)])
        style.map("Treeview.Heading", background=[("active", PANEL_HI)])
        style.configure("TNotebook", background=BG, bordercolor=BORDER, borderwidth=0)
        style.configure("TNotebook.Tab", background=PANEL, foreground=MUTED, padding=(14, 6),
                        bordercolor=BORDER)
        style.map("TNotebook.Tab", background=[("selected", PANEL_HI)],
                  foreground=[("selected", CYAN)])
        style.configure("Vertical.TScrollbar", background=PANEL_HI, troughcolor=BG,
                        bordercolor=BORDER, arrowcolor=MUTED)

    def _header(self) -> None:
        tk = self.tk
        frame = tk.Frame(self.window, bg=BG)
        frame.pack(fill="x", padx=16, pady=(14, 6))
        logo = tk.Canvas(frame, width=56, height=56, bg=BG, highlightthickness=0)
        logo.pack(side="left")
        draw_logo(logo, 56)
        text = tk.Frame(frame, bg=BG)
        text.pack(side="left", padx=12)
        title = tk.Frame(text, bg=BG)
        title.pack(anchor="w")
        tk.Label(title, text="Linux Driver ", bg=BG, fg=TEXT,
                 font=("TkDefaultFont", 20, "bold")).pack(side="left")
        tk.Label(title, text="Scout", bg=BG, fg=CYAN,
                 font=("TkDefaultFont", 20, "bold")).pack(side="left")
        tk.Label(title, text="  v%s" % self.model["version"], bg=BG, fg=VIOLET,
                 font=("TkDefaultFont", 10)).pack(side="left", pady=(8, 0))
        tk.Label(text, text=self.model["subtitle"], bg=BG, fg=MUTED, anchor="w").pack(anchor="w")
        tk.Label(text, text=self.model["safety_line"], bg=BG, fg=GREEN, anchor="w").pack(anchor="w")

    def _cards(self) -> None:
        tk = self.tk
        frame = tk.Frame(self.window, bg=BG)
        frame.pack(fill="x", padx=16, pady=6)
        for card in self.model["cards"]:
            box = tk.Frame(frame, bg=PANEL, highlightbackground=BORDER, highlightthickness=1)
            box.pack(side="left", fill="x", expand=True, padx=(0, 8))
            tk.Label(box, text=str(card["value"]), bg=PANEL, fg=card["color"],
                     font=("TkDefaultFont", 22, "bold")).pack(pady=(6, 0))
            tk.Label(box, text=card["title"], bg=PANEL, fg=MUTED).pack(pady=(0, 6))

    def _chips(self) -> None:
        tk = self.tk
        frame = tk.Frame(self.window, bg=BG)
        frame.pack(fill="x", padx=16, pady=(4, 6))
        tk.Label(frame, text="Filter:", bg=BG, fg=MUTED).pack(side="left", padx=(0, 8))
        for chip in self.model["chips"]:
            btn = tk.Button(frame, text=chip["label"], relief="flat", bd=0, padx=10, pady=3,
                            cursor="hand2", command=lambda k=chip["key"]: self._set_filter(k))
            btn.pack(side="left", padx=(0, 6))
            self.chip_buttons[chip["key"]] = (btn, chip["color"])
        self._paint_chips()

    def _paint_chips(self) -> None:
        for key, (btn, color) in self.chip_buttons.items():
            if key == self.active_filter:
                btn.configure(bg=color, fg=BG, activebackground=color, activeforeground=BG)
            else:
                btn.configure(bg=PANEL_HI, fg=color, activebackground=PANEL_HI,
                              activeforeground=color)

    def _body(self) -> None:
        tk, ttk = self.tk, self.ttk
        paned = tk.PanedWindow(self.window, orient="vertical", bg=BG, sashwidth=6, bd=0)
        paned.pack(fill="both", expand=True, padx=16, pady=4)
        top = tk.Frame(paned, bg=BG)
        columns = self.model["columns"]
        self.tree = ttk.Treeview(top, columns=columns, show="headings", selectmode="browse",
                                 height=7)
        widths = {"Address": 130, "ID": 100, "Name": 260, "Driver": 110, "Status": 230,
                  "Certainty": 110}
        for name in columns:
            self.tree.heading(name, text=name)
            self.tree.column(name, width=widths.get(name, 100), anchor="w")
        scroll = ttk.Scrollbar(top, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=scroll.set)
        self.tree.pack(side="left", fill="both", expand=True)
        scroll.pack(side="right", fill="y")
        for status, color in STATUS_COLORS.items():
            self.tree.tag_configure(status, foreground=color)
        self.tree.bind("<<TreeviewSelect>>", self._on_select)
        paned.add(top, minsize=120)

        bottom = tk.Frame(paned, bg=BG)
        self.badge = tk.Label(bottom, text="Select a device", bg=BG, fg=MUTED, anchor="w",
                              font=("TkDefaultFont", 11, "bold"))
        self.badge.pack(fill="x", pady=(6, 4))
        self.notebook = ttk.Notebook(bottom)
        self.notebook.pack(fill="both", expand=True)
        self.texts = {}  # type: Dict[str, object]
        for title in TAB_TITLES[:3]:
            frame = tk.Frame(self.notebook, bg=PANEL)
            if title == TAB_REC:
                # visually separated: violet frame and a labelled banner
                frame.configure(highlightbackground=VIOLET, highlightcolor=VIOLET,
                                highlightthickness=2)
                tk.Label(frame, text="  " + self.model["rec_label"], bg=VIOLET, fg="#ffffff",
                         font=("TkDefaultFont", 10, "bold"), anchor="w").pack(fill="x")
            self.texts[title] = self._text(frame)
            self.notebook.add(frame, text=title)
        plan_frame = tk.Frame(self.notebook, bg=PANEL)
        tk.Label(plan_frame, bg=PANEL, fg=TEXT, justify="left", anchor="w", wraplength=900,
                 text="The action plan is text for you to read. It opens behind a consent "
                      "screen.\n%s" % NEVER_EXECUTES).pack(fill="x", padx=12, pady=(12, 6))
        self.plan_button = tk.Button(plan_frame, text="Open action plan...", relief="flat",
                                     bg=VIOLET, fg="#ffffff", activebackground=CYAN,
                                     padx=14, pady=6, cursor="hand2", command=self._open_plan)
        self.plan_button.pack(anchor="w", padx=12, pady=6)
        self.plan_note = tk.Label(plan_frame, bg=PANEL, fg=MUTED, anchor="w", text="")
        self.plan_note.pack(fill="x", padx=12)
        self.notebook.add(plan_frame, text=TAB_PLAN)
        paned.add(bottom, minsize=200)

    def _text(self, parent):
        text = self.tk.Text(parent, wrap="word", bg=PANEL, fg=TEXT, insertbackground=TEXT,
                            relief="flat", padx=12, pady=10, height=8, state="disabled",
                            selectbackground="#243044", font=("TkFixedFont", 10))
        text.pack(fill="both", expand=True)
        return text

    # -- behaviour
    def _set_filter(self, key: str) -> None:
        self.active_filter = key
        self._paint_chips()
        self._refill()

    def _refill(self) -> None:
        self.tree.delete(*self.tree.get_children())
        self.visible = filter_rows(self.model["rows"], self.active_filter)
        for pos, row in enumerate(self.visible):
            where = ("%s %s" % (row["bus"], row["address"]) if row["kind"] == "device"
                     else row["address"])
            self.tree.insert("", "end", iid=str(pos), tags=(row["status"],), values=(
                where, row["id"], row["name"], row["driver"], "\u25cf " + row["status"],
                row["certainty"]))
        if self.visible:
            self.tree.selection_set("0")
        else:
            self._show(None)

    def _set_text(self, widget, content: str) -> None:
        widget.configure(state="normal")
        widget.delete("1.0", "end")
        widget.insert("1.0", content)
        widget.configure(state="disabled")

    def _show(self, row: Optional[dict]) -> None:
        self.current = row
        if row is None:
            self.badge.configure(text="No device matches this filter", fg=MUTED)
            for widget in self.texts.values():
                self._set_text(widget, "")
            self.plan_button.configure(state="disabled")
            return
        self.badge.configure(text="\u25cf %s    %s    %s" % (row["status"], row["address"],
                                                           row["name"]), fg=row["color"])
        self._set_text(self.texts[TAB_EVIDENCE], row["evidence"])
        self._set_text(self.texts[TAB_COMPAT], row["compat"])
        self._set_text(self.texts[TAB_REC], row["rec"])
        if row["has_rec"]:
            self.plan_button.configure(state="normal")
            self.plan_note.configure(
                text="%d command(s) listed in the plan; none are run by Driver Scout."
                     % len(row["commands"]))
        else:
            self.plan_button.configure(state="disabled")
            self.plan_note.configure(text="No recommendation for this entry, so there is no plan.")

    def _on_select(self, _event=None) -> None:
        sel = self.tree.selection()
        if sel:
            self._show(self.visible[int(sel[0])])

    def _copy(self, text: str, note) -> None:
        self.window.clipboard_clear()
        self.window.clipboard_append(text)
        note.configure(text="Copied to the clipboard. Nothing was run.")

    def _open_plan(self) -> None:
        row = self.current
        if not row or not row["has_rec"]:
            return
        tk = self.tk
        dlg = tk.Toplevel(self.window)
        dlg.title("Action plan (manual): consent")
        dlg.configure(bg=BG)
        dlg.geometry("880x640+110+60")
        dlg.transient(self.window)
        dlg.grab_set()
        self.dialog = dlg
        body = tk.Frame(dlg, bg=BG)
        body.pack(fill="both", expand=True, padx=16, pady=14)
        tk.Button(body, text="Close", relief="flat", bg=PANEL_HI, fg=TEXT, padx=12,
                  command=dlg.destroy).pack(side="bottom", anchor="e", pady=(8, 0))
        tk.Label(body, text="Before you continue", bg=BG, fg=AMBER,
                 font=("TkDefaultFont", 16, "bold"), anchor="w").pack(fill="x")
        tk.Label(body, bg=BG, fg=TEXT, justify="left", anchor="w", wraplength=820, text=(
            "%s\n\n"
            "- This is a %s. It may be wrong for your machine.\n"
            "- You run the commands yourself, as root, in a terminal. Driver Scout does not.\n"
            "- Save your kernel version and package list first; the plan shows how.\n"
            "- Read the caveats, the risks and the revert steps before typing anything."
            % (NEVER_EXECUTES, LABEL))).pack(fill="x", pady=10)
        reveal = tk.Button(body, text=CONSENT_BUTTON, relief="flat", bg=VIOLET, fg="#ffffff",
                           activebackground=CYAN, padx=14, pady=6, cursor="hand2")
        reveal.pack(anchor="w")
        holder = tk.Frame(body, bg=BG)
        holder.pack(fill="both", expand=True, pady=10)

        def show_commands() -> None:
            reveal.configure(state="disabled")
            note = tk.Label(holder, bg=BG, fg=GREEN, anchor="w", text="")
            top = tk.Frame(holder, bg=BG)
            top.pack(fill="x")
            all_cmds = "\n".join(c for _s, c in row["commands"])
            tk.Button(top, text="Copy all commands", relief="flat", bg=PANEL_HI, fg=CYAN,
                      state="normal" if all_cmds else "disabled",
                      command=lambda: self._copy(all_cmds, note)).pack(side="left", padx=(0, 6))
            tk.Button(top, text="Copy full plan (text)", relief="flat", bg=PANEL_HI, fg=CYAN,
                      command=lambda: self._copy(row["plan"], note)).pack(side="left")
            note.pack(fill="x", pady=(4, 4))
            cmd_frame = tk.Frame(holder, bg=PANEL, highlightbackground=BORDER,
                                 highlightthickness=1)
            cmd_frame.pack(fill="x")
            if not row["commands"]:
                tk.Label(cmd_frame, bg=PANEL, fg=MUTED, anchor="w", padx=8, pady=6,
                         text="This plan offers no command (see the text below).").pack(fill="x")
            for section, cmd in row["commands"]:
                line = tk.Frame(cmd_frame, bg=PANEL)
                line.pack(fill="x", padx=6, pady=2)
                tk.Label(line, text=section.lower()[:18], bg=PANEL, fg=MUTED, width=18,
                         anchor="w").pack(side="left")
                tk.Label(line, text=cmd, bg=PANEL, fg=TEXT, anchor="w",
                         font=("TkFixedFont", 10)).pack(side="left", fill="x", expand=True)
                tk.Button(line, text="Copy", relief="flat", bg=PANEL_HI, fg=CYAN,
                          command=lambda c=cmd: self._copy(c, note)).pack(side="right")
            area = tk.Text(holder, wrap="word", bg=PANEL, fg=TEXT, relief="flat", padx=10,
                           pady=8, height=10, font=("TkFixedFont", 9))
            area.pack(fill="both", expand=True, pady=(8, 0))
            area.insert("1.0", row["plan"])
            area.configure(state="disabled")

        self.reveal_commands = show_commands
        reveal.configure(command=show_commands)
