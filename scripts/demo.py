"""Record the real local dashboard with captions. Optional Playwright + ffmpeg."""
import argparse
import json
from pathlib import Path
import subprocess
import tempfile

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
PAGE = """<!doctype html><style>
body{margin:0;background:#132433;color:#fff;font:23px 'Segoe UI',sans-serif}
iframe{width:100%;height:790px;border:0;display:block}
footer{height:106px;display:flex;align-items:center;gap:34px;padding:0 56px}
strong{color:#62e6c1;font:600 17px Consolas,monospace;letter-spacing:.08em;white-space:nowrap}
span{max-width:1030px;line-height:1.35}
#progress{height:4px;background:#62e6c1;transition:width .45s}
</style><iframe src="report.html"></iframe><div id=progress></div><footer><strong>CI MEMORY</strong><span></span></footer>"""


def record(folder, report, slow):
    page = folder / "demo.html"
    page.write_text(PAGE, encoding="utf-8")
    (folder / "report.html").write_bytes(report.read_bytes())
    with sync_playwright() as p:
        browser = p.chromium.launch()
        size = {"width": 1440, "height": 900}
        ctx = browser.new_context(viewport=size, record_video_dir=folder,
                                  record_video_size=size)
        tab = ctx.new_page()
        tab.goto(page.as_uri())
        frame = tab.frames[-1]
        frame.wait_for_selector("#cases tbody tr")
        doc = json.loads(frame.locator("#data").text_content())
        pairs = doc["results"]
        def say(n, title, caption, seconds=6):
            tab.evaluate("""([n,title,caption])=>{
              document.querySelector('strong').textContent=String(n).padStart(2,'0')+' / '+title
              document.querySelector('span').textContent=caption
              document.getElementById('progress').style.width=n*10+'%'
            }""", [n, title, caption])
            tab.wait_for_timeout(int(1000 * slow * seconds))

        def focus(target):
            target.evaluate("(el)=>el.scrollIntoView({behavior:'smooth',block:'center'})")

        def click(name):
            frame.get_by_role("button", name=name, exact=True).click()

        def show(name):
            el = frame.locator("summary").filter(has_text=name).first
            el.click()
            focus(el.locator(".."))

        if doc.get("suite") == "advanced":
            walk_advanced(doc, frame, say, click, focus, show)
            video = tab.video
            ctx.close()
            browser.close()
            return video.path()

        graph = next(r for r in pairs if r["id"] == "graph-extra")
        left, right = graph["baseline"], graph["shared"]
        say(1, "CI MEMORY", "What does it cost to send every CI log to three agents? "
            "We replayed ten Python failures with full history and with shared Meko memory.", 7)
        item = frame.locator("#cases tbody tr").filter(has_text=graph["title"])
        focus(item)
        say(2, "THE TASK", "One case recreates an optional PyG import that breaks test collection. "
            "Both teams get the same failing code and the same four possible edits.")
        item.locator("button").click()
        click("Test runs")
        show("Original CI failure")
        say(3, "THE FAILURE", "Pytest fails before a single test runs. The GraphSAGE dependency "
            "is missing on a runner that only needs core functionality.")
        click("Agent trace")
        click("Triage")
        focus(frame.locator("#stage-pair"))
        say(4, "TRIAGE", "Both triage agents read identical prompts. The Meko agent stores a "
            "symptom, a list of failing tests and a code clue under this case ID.")
        click("Repair")
        focus(frame.locator("#stage-pair"))
        prompts = [a["steps"][1]["prompt_tokens"] for a in (left, right)]
        say(5, "REPAIR", f"Repair receives the source, edit choices and one retrieved clue. "
            f"That brings its input from {prompts[0]:,} to {prompts[1]:,} tokens.", 7)
        show("Meko trace")
        say(6, "THE HANDOFF", "This is the actual memory search. Every hit must match the task "
            "and come from another agent. A missing or unrelated hit stops the run.", 7)
        click("Source & edits")
        focus(frame.locator("#evidence details[open]"))
        say(7, "THE FIX", "The first choice can be wrong. Pytest tries the remaining edits in order. "
            "Here, moving the import into the export function restores collection.", 7)
        click("Agent trace")
        click("Review")
        focus(frame.locator("#stage-pair"))
        say(8, "REVIEW", "The reviewer chooses a regression test using the failure and verified edit. "
            "We rerun that test on clean copies before and after the repair.", 7)
        click("Test runs")
        frame.locator("summary").filter(has_text="After repair").evaluate_all(
            "nodes => nodes.forEach(n => n.parentElement.open=true)")
        focus(frame.locator("#evidence .pair"))
        say(9, "THE CHECK", "The selected test goes from a collection error to a pass. "
            "The report includes the raw test logs and each attempted edit.")
        frame.locator("#close").click()
        frame.evaluate("window.scrollTo({top:0,behavior:'instant'})")
        a, b = [sum(r[k]["first_choice"] == r["expected"] for r in pairs)
                for k in ("baseline", "shared")]
        say(10, "RESULTS", f"First choices were correct on {a} of 10 cases with full history "
            f"and {b} with Meko. The final score includes CI retries. This measures handoffs "
            "on a fixed menu of patches.", 9)
        video = tab.video
        ctx.close()
        browser.close()
        return video.path()


def walk_advanced(doc, frame, say, click, focus, show):
    row = next(r for r in doc["results"] if r["id"] == "audit-gap")
    say(1, "CI MEMORY", "Which failing test should we run again? Three coding agents handled ten "
        "CI failures twice. One team forwarded the logs. The other shared evidence in Meko.", 8)
    item = frame.locator("#cases tbody tr").filter(has_text=row["title"])
    focus(item)
    say(2, "THE TASK", "Each case has four proposed edits, one failing test and two passing tests. "
        "Here a webhook processor accepts a duplicate delivery too early.", 7)
    item.locator("button").click()
    click("Test runs")
    show("Original CI failure")
    say(3, "THE FAILURE", "The first event arrived at tick zero. Python treats zero as false. "
        "A cooldown check skipped that event and accepted tick two instead of tick three.", 8)
    click("Source & edits")
    focus(frame.locator("#evidence details[open]"))
    say(4, "REPAIR", "Triage records the failure. Repair picks an edit. Pytest verifies each "
        "attempt. The working edit distinguishes a missing timestamp from zero.", 7)
    click("Agent trace")
    click("Review")
    focus(frame.locator("#stage-pair"))
    say(5, "REVIEW", "On the right, Review receives two records from Meko. One names the failing "
        "test. The other contains the verified change. Compare the test choices.", 8)
    show("Meko trace")
    say(6, "THE TRACE", "Each hit has a query, a score and a memory ID. We also verify the saved "
        "prompts, cross-agent handoffs and case receipts against the local datapack.", 8)
    click("Test runs")
    frame.locator("summary").filter(has_text="Before repair").evaluate_all(
        "nodes=>nodes.forEach(n => n.parentElement.open=true)")
    focus(frame.locator("#evidence .pair"))
    say(7, "THE CHECK", "We ran each chosen test on the original and patched versions. "
        "The full-history choice already passed before the fix. The Meko choice reproduced the failure.", 8)
    frame.locator("#close").click()
    focus(frame.locator("#sensitivity"))
    say(8, "POSITION BIAS", "Changing the menu order exposed a weakness. Only one first choice "
        "was correct in both orders. The final success rate depends on bounded CI retries.", 8)
    focus(frame.locator("#control-review"))
    say(9, "THE CONTROL", "How much did retrieval add? We kept the verified patch and replayed Review "
        "with all three short failure notes. Search passes just one.", 8)
    frame.evaluate("window.scrollTo({top:0,behavior:'instant'})")
    say(10, "RESULTS", "The Meko workflow used 52.1% fewer coding-model tokens. It found nine valid "
        "regression tests versus three. First-choice repair accuracy fell by one case.", 9)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--report", type=Path, default=ROOT / "results/report.html")
    ap.add_argument("--out", type=Path, default=ROOT / "results/demo.mp4")
    ap.add_argument("--speed", type=float, default=1.0)
    args = ap.parse_args()
    with tempfile.TemporaryDirectory() as tmp:
        video = record(Path(tmp), args.report, 1 / args.speed)
        subprocess.run(["ffmpeg", "-loglevel", "error", "-nostdin", "-y", "-i", video, "-an",
                        "-c:v", "libx264", "-crf", "18", "-threads", "3", "-pix_fmt", "yuv420p",
                        "-movflags", "+faststart", args.out], check=True)
