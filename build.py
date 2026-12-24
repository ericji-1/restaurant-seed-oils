"""Classify menu items by ingredient text. Run: python build.py"""
import csv
import re
from pathlib import Path

import duckdb
import pandas as pd

HERE = Path(__file__).parent
SEEDS = r"canola|rapeseed|soy(bean)?|corn|cottonseed|sunflower|safflower|grape ?seed|rice ?bran"
# "vegetable oil (one or more of: corn, cottonseed)" names seeds without repeating "oil"
OIL_LIST = re.compile(r"\boils?(?: blend)?\s*[(\[:]([^)\]]*)")
VAGUE_OIL = re.compile(r"\b(vegetable|frying|fryer|cooking|salad) oils?\b(?!(?: blend)?\s*[(\[:])")
NOT_INGREDIENTS = re.compile(r"\b(no added sugars?|no sugar added|sugar[- ]free|sugar snap peas?)\b")
# Allergy and shared-equipment notes, e.g. "Contains: Milk, Soy." - these are not ingredients
ALLERGENS = re.compile(
    r"\b(?:may )?contains?\s*:?\s*(?:(?:milk|eggs?|soy|wheat|sesame|fish|(?:macadamia nuts )?\(?tree ?nuts?\)?|peanuts?|shellfish|and)"
    r"(?!\w)[\s,.&]*)+(?=$|\(|or\b|contains?\b|manufactured|packaged|may\b|due to)"
    r"|\(?due to the nature of how .*come in contact with.*$"
    r"|\b(?:manufactured|packaged|produced|processed) (?:on|in) [^.]*\b(?:equipment|facility|line)\b[^.]*"
    r"|\bmay be cooked in the same oil[^.]*")
DRINK = re.compile(
    r"\b(coffees?|lattes?|latt[ée]s?|macchiatos?|cappuccinos?|americano|espresso|dunkalatte|cold brew|teas?|matcha|chai|refreshers?|lemonades?|cola|coke|"
    r"pepsi|sprite|starry|fanta|dr\.? pepper|root beer|mello yello|mountain dew|powerade|gatorade|red bull|rockstar|energy|hi- ?c|"
    r"juice|water|smartwater|milks?|shakes?|coolatta|chiller|frozen chocolate|hot chocolate|drinks?|beverages?|soda|slush|infusion|"
    r"shirley temple|sun drop|barq.s|fuze|minute maid|honest kids|joe|punch|dasani|zero|cream soda|ginger ale|topo chico|lemon sour|sparkling|sunzest|cold foam)\b", re.I)
NOT_DRINK = re.compile(r"\b(milk chocolate|roll|cake|donut|bread|biscuit|cheese|sandwich|sauce|bagel|muffin|syrup|dressing|zero-sugar syrup|creamer|glaze|"
                       r"bun|croissant|chicken|boba|dippin|munchkins)\b", re.I)
# Phrases a guide defines in an entry of its own, e.g. Arby's "Vegetable Oil: corn oil, soybean oil..."
DEFINED_OILS = {"cooked in vegetable oil": "Vegetable Oil", "butter flavored vegetable oil": "Butter Flavored Vegetable Oil"}
POSSIBLE = re.compile(r"\b(may contain|and/or|one or more of)\b")

with open(HERE / "rules.csv", encoding="utf-8", newline="") as f:
    RULES = [(re.compile(rf"\b(?:{r['term']})s?\b"), r["group"]) for r in csv.DictReader(f)]


def classify(text):
    text = re.sub(r"\s+", " ", (text or "").lower()).strip()
    if not text:
        return dict(seed_oil_free="unknown", additive_free="unknown", clean="unknown",
                    hits="", possible=False, high_oleic=False)
    while (trimmed := ALLERGENS.sub("", text).strip()) != text:
        text = trimmed
    text = NOT_INGREDIENTS.sub(" ", text)
    hits = {(group, m.group()) for rule, group in RULES for m in rule.finditer(text)}
    for oils in OIL_LIST.findall(text):
        hits |= {("seed_oil", m.group() + " oil") for m in re.finditer(rf"\b(?:{SEEDS})\b", oils)}
    groups = {g for g, _ in hits}
    vague = bool(VAGUE_OIL.search(text))
    return dict(
        seed_oil_free="fail" if "seed_oil" in groups else "unknown" if vague else "pass",
        additive_free="fail" if "additive" in groups else "pass",
        clean="fail" if groups else "unknown" if vague else "pass",
        hits="; ".join(f"{g}: {t}" for g, t in sorted(hits)),
        # shortcut: flags the whole item, not the exact ingredient; refine if reported per ingredient
        possible=bool(hits and POSSIBLE.search(text)),
        high_oleic=bool(re.search(r"high[- ]oleic", text)),
    )


def main():
    con = duckdb.connect()
    for t in ("restaurants", "items", "local"):
        con.read_csv(str(HERE / "data" / f"{t}.csv"), header=True, all_varchar=True).create(t)
    checks = {
        "missing source or date": "select * from items where source is null or try_cast(date_checked as date) is null",
        "local row missing source or date": "select * from local where source is null or try_cast(date_checked as date) is null",
        "duplicate items": "select restaurant, item from items group by all having count(*) > 1",
        "unknown restaurant": "select * from items anti join restaurants on items.restaurant = restaurants.name",
    }
    for name, sql in checks.items():
        bad = con.sql(sql).fetchall()
        if bad:
            raise SystemExit(f"{name}: {len(bad)} rows, first: {bad[0]}")
    items = con.sql("select * from items").df()
    defined = {(r.restaurant, r.item): r.ingredients for r in items.itertuples()}
    texts = []
    for row in items.itertuples():
        text = "" if pd.isna(row.ingredients) else row.ingredients
        for phrase, entry in DEFINED_OILS.items():
            if phrase in text.lower() and (row.restaurant, entry) in defined:
                text += f", {entry} ({defined[row.restaurant, entry]})"
        texts.append(text)
    names = items["item"] + " " + items["category"].fillna("")
    items["kind"] = ["drink" if DRINK.search(n) and not NOT_DRINK.search(n) else "food" for n in names]
    results = items.join(pd.DataFrame([classify(t) for t in texts]))
    results.to_csv(HERE / "data" / "results.csv", index=False, encoding="utf-8")
    print(f"{len(results)} items from {results.restaurant.nunique()} restaurants")


if __name__ == "__main__":
    main()
