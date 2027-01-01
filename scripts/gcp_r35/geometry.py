"""Measure DPR1 reference and implementation boundaries without saving DOM text."""

from pathlib import Path
import json
import runpy
import sys
from playwright.sync_api import Page

measure = """() => {
 const boxes = {}
 const selectors = ['aside','header','h1','.stats','.panel','.matrix','.thumb','.tile','dialog[open]','.stage']
 for (const selector of selectors) {
   const nodes = document.querySelectorAll(selector)
   const el = nodes[selector==='dialog[open]'?nodes.length-1:0]
   if (el && el.offsetWidth) {
     const {x,y,width,height} = el.getBoundingClientRect()
     boxes[selector] = [x,y,width,height].map(Math.round)
   }
 }
 return boxes
}"""


def capture(page, file):
    Path(file).with_suffix(".json").write_text(json.dumps(page.evaluate(measure)))


if __name__ == "__main__":
    original = Page.screenshot

    def screenshot(page, **opts):
        capture(page, opts["path"])
        return original(page, **opts)

    Page.screenshot = screenshot
    kit = Path("docs/backend/gcp-r35")
    sys.path.insert(0, str(kit))
    runpy.run_path(str(kit / "replay.py"), run_name="__main__")
