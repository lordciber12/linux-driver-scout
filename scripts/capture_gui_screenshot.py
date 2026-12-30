#!/usr/bin/env python3
"""Developer helper: open the real Driver Scout window on the synthetic fixture
tree and save real screenshots. Run it under a virtual display, for example:

    xvfb-run -a -s "-screen 0 1280x860x24" python3 scripts/capture_gui_screenshot.py

Needs python3-tk, Xvfb and ImageMagick's ``import``. It is not part of the
installed package (the package itself never starts processes).
"""
import os
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)

from driver_scout import gui  # noqa: E402
from tests import helpers  # noqa: E402

OUT = os.path.join(ROOT, "docs", "images")


def grab(name):
    path = os.path.join(OUT, name)
    subprocess.run(["import", "-window", "root", "-crop", "1120x760+0+0", "+repage", path],
                   check=True)
    print("saved", path)


def main():
    import tkinter as tk
    fixture_root, cleanup = helpers.materialize_system()
    try:
        model = gui.load_view_model(fixture_root, helpers.DMESG, "debian")
        window = tk.Tk()
        app = gui.App(window, model)
        window.update()

        def pick_recommendation_row():
            for pos, row in enumerate(app.visible):
                if row["has_rec"] and row["kind"] == "device":
                    app.tree.selection_set(str(pos))
                    return

        def step1():
            window.update_idletasks()
            grab("gui-real.png")
            pick_recommendation_row()
            app.notebook.select(2)
            window.after(500, step2)

        def step2():
            grab("gui-recommendation-real.png")
            app._open_plan()
            window.after(500, step3)

        def step3():
            grab("gui-consent-real.png")
            app.reveal_commands()
            window.after(500, step4)

        def step4():
            grab("gui-commands-real.png")
            window.destroy()

        window.after(800, step1)
        window.mainloop()
    finally:
        cleanup()
    return 0


if __name__ == "__main__":
    sys.exit(main())
