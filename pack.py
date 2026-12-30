"""builds pack.pdf and test_sheet.xlsx from stories.json and the numbers in options.json."""
import html
import json
import subprocess
from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.worksheet.datavalidation import DataValidation
from playwright.sync_api import sync_playwright

HERE = Path(__file__).parent
STORIES = json.loads((HERE / "stories.json").read_text())
N = json.loads((HERE / "options.json").read_text())
INK, SOFT, PALE, YELLOW = "#10302a", "#5d7a70", "#e3ebe4", "#ffd84d"


def box(x, y, text, kind="step", w=128, h=50):
    """one box on a map. kind is step, question, bad or end."""
    fill = {"step": "#fff", "question": PALE, "bad": YELLOW, "end": INK}[kind]
    ink = "#fff" if kind == "end" else INK
    lines = text.split("|")
    top = y + h / 2 - (len(lines) - 1) * 6.5 + 4
    words = "".join(f'<text x="{x + w / 2}" y="{top + i * 13}" text-anchor="middle" fill="{ink}">{html.escape(l)}</text>' for i, l in enumerate(lines))
    return f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{20 if kind in ("question", "end") else 4}" fill="{fill}" stroke="{INK}" stroke-width="1.2"/>{words}'


def arrow(points, word="", at=None):
    path = "M" + " L".join(f"{x} {y}" for x, y in points)
    label = f'<text x="{at[0]}" y="{at[1]}" fill="{SOFT}" font-style="italic">{word}</text>' if word else ""
    return f'<path d="{path}" fill="none" stroke="{INK}" stroke-width="1.2" marker-end="url(#tip)"/>{label}'


def lanes(names, parts, height=110, width=700):
    rows = "".join(f'<rect x="0" y="{i * height}" width="{width}" height="{height}" fill="{"#f6f9f6" if i % 2 else "#fff"}" stroke="#c5d3ca"/>'
                   f'<text transform="translate(16 {i * height + height / 2}) rotate(-90)" text-anchor="middle" font-weight="700" fill="{INK}">{n}</text>' for i, n in enumerate(names))
    return (f'<svg viewBox="0 0 {width} {height * len(names)}" xmlns="http://www.w3.org/2000/svg" font-family="Source Sans 3, Arial" font-size="11">'
            f'<defs><marker id="tip" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto"><path d="M0 0 L10 5 L0 10z" fill="{INK}"/></marker></defs>{rows}{"".join(parts)}</svg>')


TODAY = lanes(["Patient", "Reception"], [
    box(35, 30, "Needs to change|an appointment", "end"), arrow([(163, 55), (188, 55)]),
    box(188, 30, "Rings the clinic"), arrow([(316, 55), (341, 55)]),
    box(341, 30, "Still holding|after 5 minutes?", "question"), arrow([(469, 55), (524, 55)], "yes", (484, 49)),
    box(524, 30, "Gives up and|tries again later", "bad"), arrow([(588, 30), (588, 14), (252, 14), (252, 30)]),
    arrow([(405, 80), (405, 140)], "no", (411, 108)),
    box(341, 140, "Answers, finds the|record, changes it"), arrow([(469, 165), (524, 165)]),
    box(524, 140, "Writes it down|again by hand", "bad"),
])
NEXT = lanes(["Patient", "System", "Reception"], [
    box(35, 140, "Text goes out|7 days before", "end"), arrow([(99, 140), (99, 80)]),
    box(35, 30, "Replies 1, 2, 3|or in words"), arrow([(163, 55), (252, 55), (252, 140)]),
    box(188, 140, "Is it an|urgent clinic?", "question"), arrow([(316, 165), (341, 165)], "no", (320, 159)),
    box(341, 140, "Did it understand|the reply?", "question"), arrow([(469, 165), (524, 165)], "yes", (484, 159)),
    box(524, 140, "Keeps, changes or|cancels the slot"), arrow([(588, 140), (588, 80)]),
    box(524, 30, "Gets a text saying|what happened", "end"),
    arrow([(252, 190), (252, 275), (341, 275)], "yes", (258, 212)), arrow([(405, 190), (405, 250)], "no", (411, 212)),
    box(341, 250, "Goes on one list,|answered that day"), arrow([(469, 275), (524, 275)]),
    box(524, 250, "A person rings back"), arrow([(652, 275), (680, 275), (680, 55), (652, 55)]),
], height=110)


def table(head, rows, widths=None):
    cols = "".join(f'<col style="width:{w}%">' for w in widths or [])
    return f"<table><colgroup>{cols}</colgroup><thead><tr>{''.join(f'<th>{h}</th>' for h in head)}</tr></thead><tbody>" + "".join("<tr>" + "".join(f"<td>{c}</td>" for c in r) + "</tr>" for r in rows) + "</tbody></table>"


def option_row(name, key, cost):
    o = N[key]
    return [name, f"{o['answered']['middle']:.0f}%", f"{o['answered_monday_before_10']['middle']:.0f}%", cost]


def story(s):
    tests = "".join(f"<li><b>{s['n']}.{i}</b> Given {html.escape(g)}, when {html.escape(w)}, then {html.escape(t)}.</li>" for i, (g, w, t) in enumerate(s["tests"], 1))
    return f'<article class="story"><h3><span class="{s["when"].lower()}">{s["when"]}</span> {s["n"]}. As a {html.escape(s["who"])}, I want {html.escape(s["want"])}, so that {html.escape(s["why"])}.</h3><p class="from">Where it came from. {html.escape(s["from"])}.</p><ul>{tests}</ul></article>'


RISKS = [
    ["Somebody texts that they are ill and nobody reads it until morning", "Low", "Very high", "Story 8. The clinical safety lead signs it off before a single text goes out (DCB0160).", "Clinical safety lead"],
    ["People without a mobile get a worse service", "High", "High", "Story 4. Count missed appointments for this group every week, separately.", "Clinic manager"],
    ["The number on the record is wrong, so a stranger gets the text", "Medium", "High", "Story 7. Reception checks the number at every visit from week 1.", "Reception lead"],
    ["Fewer people reply than we hope", "Medium", "Medium", "The rota change does not depend on replies, and it goes first.", "Project lead"],
    ["The booking system cannot free a slot by itself", "Medium", "High", "Ask the supplier in week 1 and see it done on a test record. If it cannot, stories 2 and 3 become a list for reception.", "IT lead"],
    ["Reception hears this as their jobs going", "Medium", "Medium", "The reception lead is in the room from day one and decides how the list in story 6 works.", "Clinic manager"],
]
PLAN = [
    ["1 and 2", "Move one person to the phones from 8:30 to 11. Ask the supplier the hard question. Start the privacy assessment.", "Calls answered goes up, or we find out why not"],
    ["3 and 4", "Agree the wording of every text with patients, a translator and the safety lead", "Safety lead signs the wording"],
    ["5 to 7", "Set up stories 1 to 8 on a test system. Reception runs all the tests.", "Every Must test passes, or it does not go live"],
    ["8 and 9", "One clinic only, about 60 patients a week", "No urgent message missed, no slot lost"],
    ["10", "Stop and decide. Carry on, change it or switch it off", "The clinic manager decides, using the four numbers"],
    ["11 and 12", "The other clinics, two at a time", "Same four numbers, every week"],
]


def page():
    w = N["one week"]
    why = N["one week"]["why"]
    text = N["text, by how many people reply"]
    top = max(why.values())
    bars = "".join(f'<div class="bar"><span>{r}</span><i style="width:{v / top * 52}%"></i><b>{v / w["first calls"]:.0%}</b></div>' for r, v in sorted(why.items(), key=lambda x: -x[1]))
    must = sum(s["when"] == "Must" for s in STORIES)
    return f"""<!doctype html><meta charset="utf-8"><title>Requirements pack, Saltmere Clinic phones</title><style>
@page {{ size: A4; margin: 17mm 16mm }}
body {{ font: 10.6pt/1.48 "Source Sans 3", Arial, sans-serif; color: {INK}; margin: 0 }}
h1 {{ font-size: 25pt; line-height: 1.08; margin: 0 0 8pt; max-width: 15em }}
h2 {{ font-size: 15pt; margin: 20pt 0 5pt; break-after: avoid }}
h3 {{ font-size: 10.8pt; line-height: 1.4; margin: 0 0 2pt; break-after: avoid }}
p {{ margin: 0 0 7pt; max-width: 44em }}
.made {{ background: {PALE}; padding: 8pt 11pt; margin: 10pt 0 }}
.answer {{ font-size: 12.5pt; line-height: 1.45 }}
table {{ width: 100%; border-collapse: collapse; margin: 6pt 0 10pt; font-size: 9.6pt; line-height: 1.38 }}
th {{ text-align: left; border-bottom: 1.4pt solid {INK}; padding: 3pt 8pt 3pt 0; vertical-align: bottom }}
td {{ border-bottom: .5pt solid #c5d3ca; padding: 4pt 8pt 4pt 0; vertical-align: top }}
table, .story, svg, .bars {{ break-inside: avoid }}
svg {{ width: 100%; margin: 4pt 0 8pt }}
.story {{ border-top: .5pt solid #c5d3ca; padding: 7pt 0 5pt }}
.story ul {{ margin: 2pt 0 0; padding-left: 14pt; font-size: 9.8pt }} .story li {{ margin: 0 0 2pt }}
.from {{ color: {SOFT}; font-size: 9.4pt; margin: 0 }}
.must, .should, .could {{ font-size: 8.4pt; margin-right: 3pt; padding: 0 6pt; border-radius: 8pt; border: .8pt solid {INK} }}
.must {{ background: {INK}; color: #fff }} .should {{ background: {PALE} }}
.y {{ background: {YELLOW}; padding: 0 2pt }}
.bar {{ display: flex; align-items: center; gap: 7pt; margin: 2pt 0 }} .bar span {{ width: 15em }} .bar i {{ background: {INK}; height: 9pt; display: block }}
</style>
<h1>The phones at Saltmere Clinic, and what to do about them</h1>
<p>Requirements pack. Clovers Akitoye, December 2026.</p>
<p class="made"><b>Saltmere is made up.</b> So are the people in it and the calls. I built the phone line in code, with numbers I chose, so that there was something to investigate. The method is the real part.</p>
<p class="answer">The clinic wants to buy an app. My advice is to move one person onto the phones from 8:30 to 11 first, because that costs nothing to buy and helps the most. Then let people change an appointment by replying to a text. Together they take answered calls from {N['today']['answered']['middle']:.0f}% to {N['text and third person']['answered']['middle']:.0f}%. Leave the app.</p>

<h2>What is going wrong</h2>
<p>In one ordinary week the phone rang {w['calls']:,} times and {w['answered']:,} of those calls were answered. Only {w['first calls']:,} were somebody's first try. The rest were the same people ringing back, so the clinic is making its own queue longer.</p>
<p>Nearly half of the people who ring want to change an appointment or check when it is. No clinical skill is needed for either one.</p>
<div class="bars">{bars}</div>

<h2>How it works today</h2>{TODAY}
<p><span class="y">Yellow</span> is where time gets lost. The loop at the top is the big one.</p>

<h2>What would help most</h2>
<p>I played 200 weeks of calls through each option.</p>
{table(["Option", "Calls answered in a week", "Answered on Monday before 10", "What it needs"], [
    option_row("Leave it as it is", "today", "Nothing"),
    option_row("Change by text", "text", "A text service that can talk to the booking system"),
    option_row("One more person, 8:30 to 11", "third person", "A change to the rota"),
    option_row("Both", "text and third person", "Both of the above")], [27, 20, 23, 30])}
<p>The texts look like the obvious fix and they come second. The mornings are so full that one more pair of hands does more. That depends on how many people reply, and I had to guess 40%. If only 10% reply the texts take it to {text['10%']:.0f}%, and if 60% reply it is {text['60%']:.0f}%, which is about as good as the extra person. So do the rota first, then find out the real number with one clinic.</p>
<p>Even with both, Monday before 10 only gets to {N['text and third person']['answered_monday_before_10']['middle']:.0f}%. That is better and it is still not good, and I would tell the clinic so at the start.</p>

<h2>Who wants what</h2>
{table(["Who", "What they want", "What I would do about it"], [
    ["Clinic manager", "An app, because another clinic has one", "Show her the table above. An app is more to download for the people who struggle most."],
    ["Reception lead", "Fewer calls, and no new screen to check", "One list, and nothing else to look at (story 6)."],
    ["Consultant", "Nobody moving an urgent appointment without a reason", "She is right. Urgent clinics are left out, and new ones count as urgent until she says so (story 5)."],
    ["Ada, 78, landline", "To speak to somebody", "The phone stays, and it gets quicker for her because other people stop ringing (story 4)."],
    ["IT lead", "Nothing that talks to the booking system without a test", "First question to the supplier, week 1."]], [18, 36, 46])}
<p>The manager and the consultant want opposite things. The manager wants every clinic in, because half a service looks silly. The consultant wants urgent ones out. When two people disagree I ask what happens if each of them is wrong. If the manager is wrong, somebody with a lump waits another month. If the consultant is wrong, a few people have to ring. So the consultant gets her way.</p>

<h2>How it should work</h2>{NEXT}

<h2>What to build, in order</h2>
<p>{len(STORIES)} stories, and {sum(len(s['tests']) for s in STORIES)} tests between them. {must} are Must, which means it does not go live without them. Something is a Must only if a person gets hurt, left out or loses an appointment without it, or if the whole thing does nothing without it.</p>
{''.join(story(s) for s in STORIES)}

<h2>Not this time</h2>
{table(["Asked for", "Why not"], [
    ["An app", "It does what the text does, for fewer people, for more money."],
    ["An AI that answers the phone", "Fix the mornings and see what is left. It would also need its own safety case."],
    ["Test results by text", "Bad news should not arrive on a bus. That is a decision for the clinicians and it needs its own project."]], [28, 72])}

<h2>What could go wrong</h2>
{table(["Risk", "Chance", "Harm", "What we do", "Who owns it"], RISKS, [27, 9, 10, 38, 16])}

<h2>12 weeks</h2>
{table(["Weeks", "What happens", "Before moving on"], PLAN, [12, 52, 36])}

<h2>The four numbers to watch</h2>
{table(["Number", "Now", "Aim after 12 weeks"], [
    ["Calls answered in a week", f"{N['today']['answered']['middle']:.0f}%", f"{N['text and third person']['answered']['middle']:.0f}%, the best guess above"],
    ["Answered on Monday before 10", f"{N['today']['answered_monday_before_10']['middle']:.0f}%", f"{N['text and third person']['answered_monday_before_10']['middle']:.0f}%"],
    ["Missed appointments, with a mobile and without", "Not counted today, so count it in week 1", "The gap between the two does not grow"],
    ["Replies nobody looked at the same day", "Does not exist yet", "0"]], [40, 28, 32])}

<h2>What I still do not know</h2>
<ul><li>Whether the booking system can free a slot by itself. The whole of stories 2 and 3 hangs on it.</li><li>How many mobile numbers on the records are right.</li><li>What the back office stops doing from 8:30 to 11, because that person is coming from somewhere.</li><li>What the texts cost. I have not put a price in because I do not have one.</li></ul>
"""


def make_sheet():
    book = Workbook()
    sheet = book.active
    sheet.title = "Tests"
    sheet.append(["Test", "Story", "Priority", "Given", "When", "Then", "Pass or fail", "What really happened", "Who tested it", "Date"])
    for s in STORIES:
        for i, (given, when, then) in enumerate(s["tests"], 1):
            sheet.append([f"{s['n']}.{i}", f"{s['n']}. {s['want']}", s["when"], given, when, then])
            sheet.cell(sheet.max_row, 1).number_format = "@"
    for cell in sheet[1]:
        cell.font, cell.fill = Font(bold=True, color="FFFFFF"), PatternFill("solid", fgColor=INK[1:])
    for column, width in zip("ABCDEFGHIJ", [7, 38, 10, 36, 34, 48, 12, 36, 16, 12]):
        sheet.column_dimensions[column].width = width
    for row in sheet.iter_rows():
        for cell in row:
            cell.alignment = Alignment(wrap_text=True, vertical="top")
    answers = DataValidation(type="list", formula1='"Pass,Fail"', allow_blank=True)
    sheet.add_data_validation(answers)
    answers.add(f"G2:G{sheet.max_row}")
    sheet.freeze_panes = "B2"
    book.save(HERE / "test_sheet.xlsx")


def make_pdf():
    source = HERE / "pack.html"
    source.write_text(page())
    with sync_playwright() as p:
        browser = p.chromium.launch(executable_path="/usr/bin/google-chrome", args=["--no-sandbox"])
        tab = browser.new_page()
        tab.goto(source.as_uri())
        tab.pdf(path=str(HERE / "pack.pdf"), prefer_css_page_size=True, print_background=True, display_header_footer=True, header_template="<span></span>",
                footer_template='<div style="font-size:8px;width:100%;text-align:center;color:#5d7a70"><span class="pageNumber"></span></div>')
        browser.close()
    source.unlink()


if __name__ == "__main__":
    make_sheet()
    make_pdf()
