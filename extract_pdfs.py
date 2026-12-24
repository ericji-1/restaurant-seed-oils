"""Download the chains' official ingredient PDFs and write data/items.csv. Run: python extract_pdfs.py"""
import collections
import csv
import re
import urllib.request
from concurrent.futures import ProcessPoolExecutor
from datetime import date
from pathlib import Path

import pdfplumber
import pypdfium2

HERE = Path(__file__).parent
PDFS = HERE / "data" / "pdf"
CDN = "https://assets.ctfassets.net/"
SOURCES = {
    "Subway": "https://media.subway.com/dam/urn:aaid:aem:eae61d17-af8c-4ca8-b2f8-38308dcaad91/original/as/us-ingredients-en.pdf",
    "Jason's Deli": "https://static.eagle.bigzpoon.com/5ebad1f05489f400101804c5/ingredients/jd_all_regions.pdf",
    "Arby's": CDN + "30q5w5l98nbx/4I5XmfhoWp607lZdGDPlse/1ac35a247ceca42126a156553550dd94/Arbys_Menu_Items_and_Ingredients_NOV_2026.pdf",
    "Sonic": CDN + "whnlxz6bna9d/4xtbQa3OSZNBX3Zrl4tnQf/a5a9f12e10c96d5a15c7ebc873a75721/61131-17_SUM26_IngredientStatementGuide_FA2_ps-rg_WCAG.pdf",
    "Dunkin'": CDN + "ubkcphxhphh0/4M2wXyC5B3yPyD5DlI4MHA/84696105765eb3f1b77160de9f70da36/DD_W7_allergy_ingredient_guide.pdf",
    "Jack in the Box": CDN + "5hs630wuugof/2dNDqyRWQpGGjW1MRqp397/b8f86fa5007d189390e20b6a3aa28218/Ingredient_and_Allergen_Statements__02_12_26_.pdf",
    "Buffalo Wild Wings": CDN + "6dxmiqksdkqb/4BBTSF83VmSFJS1otn5aBA/5e0ca775f7d919b1a56136a0873d0456/BWW_AW4_Ingredient_List__2_.pdf",
}
SUBWAY_SECTIONS = {"BREADS": "Bread", "CHEESE": "Cheese", "VEGETABLES": "Vegetables", "SOUPS": "Soup", "PIZZA (round)": "Pizza",
                   "CONDIMENTS & SEASONINGS": "Sauces", "COOKIES & SIDES": "Cookies and sides"}


def squash(text):
    return re.sub(r"\s+", " ", text or "").strip()


def tables(pdf):
    return [[squash(c) for c in row] for page in pdf.pages for table in page.extract_tables() for row in table]


def jasons(pdf):
    for name, region, text, *_ in (r for r in tables(pdf) if len(r) >= 3):
        if text and name not in ("NAME", "EAST", "WEST") and region != "STATES":
            yield (name or "Coffee drink (name missing in guide)") + (f" ({region.title()})" if region in ("EAST", "WEST") else ""), "", text


def sonic(pdf):
    category = ""
    for name, text in (r for r in tables(pdf) if len(r) == 2):
        if text == "INGREDIENTS":
            category = name.capitalize()
        elif name and text:
            yield name.lstrip("∆ "), category, text


def dunkin(pdf):
    """Each product is a run of labeled lines. Sizes with identical ingredients are kept once."""
    item, seen = {}, set()
    labeled = re.compile(r"^(PRODUCT NAME|CATEGORY|FLAVOR|INGREDIENTS|ALLERGENS)\b ?(.*)$")
    lines = [line for page in pypdfium2.PdfDocument(pdf.path) for line in page.get_textpage().get_text_bounded().splitlines()]
    for line in [*lines, "PRODUCT NAME"]:
        m = labeled.match(line)
        label, value = m.groups() if m else ("", line)
        if label == "PRODUCT NAME" and item.get("INGREDIENTS"):
            name = re.sub(r" - (Extra Large|Small|Medium|Large)$", "", item["PRODUCT NAME"])
            flavor = item.get("FLAVOR", "").replace("None", "")
            key = (name, flavor, item["INGREDIENTS"])
            if key not in seen:
                seen.add(key)
                yield name + (f" ({flavor})" if flavor and flavor != name else ""), item.get("CATEGORY", ""), item["INGREDIENTS"]
        if label == "PRODUCT NAME":
            item = {}
        if label:
            item[label] = value
            last = label
        elif value and item:  # wrapped line
            item[last] += " " + value


# Allergy lines are bold too, and "OR" introduces another supplier's version of the same item
NOT_A_NAME = re.compile(r"^contains .*manufactured|^product that contains|^(?:(?:may )?contains?|milk|soy|eggs?|wheat|fish|sesame|peanuts?|tree nuts?|shellfish|or|and|[\s,.:&])+$", re.I)


def bold_led(pdf, columns, first_page=0, skip_fonts="PFormula|Barlow-Medium"):
    """Guides where each entry starts with its name in bold. `columns` are the left edges of the text columns."""
    name, body = "", ""
    edges = [*columns, 10_000]
    for page in pdf.pages[first_page:]:
        words = page.extract_words(extra_attrs=["fontname"], x_tolerance=1.5)
        for left, right in zip(edges, edges[1:]):
            lines = collections.defaultdict(list)
            for w in sorted((w for w in words if left - 5 <= w["x0"] < right - 5 and not re.search(skip_fonts, w["fontname"])), key=lambda w: w["bottom"]):
                lines[next((k for k in lines if abs(k - w["bottom"]) < 3), w["bottom"])].append(w)
            for line in lines.values():
                line.sort(key=lambda w: w["x0"])
                n = next((i for i, w in enumerate(line) if "Bold" not in w["fontname"]), len(line))
                bold, rest = " ".join(w["text"] for w in line[:n]), " ".join(w["text"] for w in line[n:])
                if not n or (body and NOT_A_NAME.match(bold)):
                    body = f"{body} {bold} {rest}".strip()
                elif name and not body:  # name wrapped onto a second line
                    name, body = f"{name} {bold}", rest
                else:
                    if name:
                        yield name, "", body
                    name, body = bold, rest
    yield name, "", body


def subway(pdf):
    raw = "\n".join(p.extract_text() for p in pdf.pages)
    vocab = collections.Counter(w.lower() for w in re.findall(r"[A-Za-z]+", raw))

    def join(m):  # the PDF splits some words ("Soybean o il"); rejoin when the whole word occurs elsewhere
        a, b = m[1], m[2]
        whole, rarest = vocab[(a + b).lower()], min(vocab[a.lower()], vocab[b.lower()])
        return a if whole >= 2 and rarest < whole and (min(len(a), len(b)) < 3 or rarest <= 2) else m[0]

    for _ in range(2):
        raw = re.sub(r"\b([A-Za-z]+) (?=([A-Za-z]+)\b)", join, raw)
    raw = re.sub(r" -|- ", "-", raw)
    caps, tail = r"[A-ZÑ0-9&/,.'’®\-]*", r"|,|®|\([^)]*\)"
    head = re.compile(rf"^((?:[A-ZÑ0-9]{caps}|&{tail})(?: (?:[A-ZÑ0-9&]{caps}{tail}))*)\s*(?::\s*|\s+(?=[A-Z0-9][a-z0-9]))(.*)$")
    category, entry = None, None
    for line in map(str.strip, raw.split("\n")):
        if line in SUBWAY_SECTIONS or line.startswith("MEAT, POULTRY"):
            category = SUBWAY_SECTIONS.get(line, "Meat and eggs")
        elif category and line and not re.match(r"^(XX\d+|pipi|\d+)$", line):
            m = head.match(line)
            if m and len(re.sub("[^A-Z]", "", re.sub(r"\(.*?\)", "", m[1]))) >= 3 and not re.match("EDTA|CONTAINS|MSG|BH[AT]", m[1]):
                if entry:
                    yield entry
                name = re.sub(r"\s+,", ",", m[1].replace("®", "")).strip().replace("HAS HBROWNS", "HASH BROWNS")
                entry = (name.capitalize(), category, m[2])
            else:
                entry = (*entry[:2], f"{entry[2]} {line}")
    yield entry


READERS = {
    "Subway": subway, "Jason's Deli": jasons, "Sonic": sonic, "Dunkin'": dunkin,
    "Arby's": lambda pdf: bold_led(pdf, [27, 277, 527], 2),  # the first two pages are recipes
    "Buffalo Wild Wings": lambda pdf: bold_led(pdf, [36, 282, 528], 2),
    "Jack in the Box": lambda pdf: bold_led(pdf, [58]),
}


BOILERPLATE = re.compile(r"(TM & © 2026 Arby|The ingredient and allergen information contained in).*|Page \d+ of \d+|Page \d+ \d\d/\d\d/\d\d")


def read_chain(chain):
    path = PDFS / (re.sub(r"\W+", "_", chain.lower()) + ".pdf")
    if not path.exists():
        with urllib.request.urlopen(SOURCES[chain], timeout=60) as r:
            path.write_bytes(r.read())
    checked = date.fromtimestamp(path.stat().st_mtime).isoformat()
    rows, count = [], collections.Counter()
    with pdfplumber.open(path) as pdf:
        for name, category, text in READERS[chain](pdf):
            name = squash(name).rstrip(" :")
            text = squash(BOILERPLATE.sub(" ", squash(text)))
            if name.startswith(("Ingredient & Allergen Statements", "Crustacean Shellfish, Tree Nuts")):  # Jack in the Box intro
                continue
            count[name.lower()] += 1
            if count[name.lower()] > 1:
                name += f" (listing {count[name.lower()]})"
            rows.append([chain, name, category, text, SOURCES[chain], checked])
    return rows


if __name__ == "__main__":
    PDFS.mkdir(parents=True, exist_ok=True)
    with ProcessPoolExecutor(4) as pool:
        results = list(pool.map(read_chain, SOURCES))
    with open(HERE / "data" / "items.csv", "w", encoding="utf-8", newline="") as f:
        out = csv.writer(f)
        out.writerow(["restaurant", "item", "category", "ingredients", "source", "date_checked"])
        for rows in results:
            print(rows[0][0], len(rows))
            out.writerows(rows)
