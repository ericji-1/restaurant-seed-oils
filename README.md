# How much of a restaurant menu is free of seed oils?

Seven US restaurant chains publish full ingredient guides, but only as long PDFs. This project turns those guides into
one dataset of 1,298 entries and measures how much of the food survives three tests.

![Dashboard](dashboard.png)

## Findings

Share of **food** entries that pass each test (907 entries, drinks excluded):

| Chain | Entries | Seed-oil-free | Additive-free | Clean |
|---|---|---|---|---|
| Subway | 73 | 68% | 44% | 25% |
| Sonic | 123 | 63% | 22% | 6% |
| Jason's Deli | 238 | 52% | 48% | 28% |
| Buffalo Wild Wings | 112 | 51% | 42% | 29% |
| Jack in the Box | 120 | 47% | 33% | 19% |
| Arby's | 75 | 31% | 23% | 7% |
| Dunkin' | 166 | 13% | 4% | 2% |
| **Average of chains** | | **46%** | **31%** | **16%** |

1. **Seed oils are not the most common obstacle.** On average, added sugar appears in 69% of a chain's food entries,
   listed additives in 69% and seed oils in 53%.
2. **Seed oils rarely come alone.** Of 496 food entries with a seed oil, 465 (94%) were flagged for something else too.
3. **Soybean oil dominates.** It appears in 429 of those 496 entries. Canola is next, in at least 114.
4. **Bread and sauces are the hard part.** Among entries with bread-type names, 27% are seed-oil-free; among sauces and
   dressings, 29%.

**If you want to avoid seed oils:** choose plain vegetables, natural cheese and unbreaded meat, and check the bread and
sauce first.

Averages weight each chain equally, so a long menu does not dominate. The dashboard pools all entries instead, so its
figures differ slightly (55% rather than 53% for seed oils). Dunkin' lists finished products, such as a whole
sandwich, while the others mostly list components, such as a bun. A finished product has more chances to fail, so
Dunkin's low score is not directly comparable.

## Local restaurants

Ten restaurants in Los Angeles, Miami, Chicago and Austin whose oils are stated publicly, in `data/local.csv`. Seven
claim a full no-seed-oil policy; three make the claim for some items only. Eight rest on the restaurant's own website,
one on a third-party certifier and one on a search excerpt of the restaurant's ordering page. Directories and apps were used only as leads.

These restaurants were found because they advertise their oils. They are a sourced list, not a sample, so they cannot
show how common seed oils are in a city or be compared with the chains above. Austin replaced Indianapolis, where only
single dishes could be confirmed.

## Tests

- **Seed-oil-free:** no canola, soybean, corn, cottonseed, sunflower, safflower, grapeseed or rice bran oil.
- **Additive-free:** no listed colors, sweeteners, preservatives, emulsifiers or gums.
- **Clean:** passes both, with no added sugar or legumes (including soy and peanut). Grains and dairy are allowed.

How unclear labels are handled:

- "Contains one or more of" counts as a fail, and so does an alternate recipe that contains a flagged ingredient.
- "Vegetable oil" with no oil named is unknown, never a pass, unless the same guide defines it elsewhere.
- Allergy and shared-equipment notes are ignored.
- Natural flavors, citric acid, ascorbic acid, phosphates and modified starch are not flagged.

The full term list is in `rules.csv`.

## Data

Official guides, linked in `extract_pdfs.py` and on every row of `data/items.csv`. Most are dated 2026: Subway (October),
Jason's Deli (May), Arby's (November), Sonic (summer), Dunkin' (September), Jack in the Box (January) and Buffalo Wild
Wings (August). `data/restaurants.csv` also lists five chains that were checked but not collected, and why.

## Checks

- `test_rules.py` covers tricky label wording.
- `build.py` stops on duplicates, unknown restaurants, and missing sources or dates.
- Extracted text was compared with a second PDF engine.
- An AI assistant (Claude) read 100 random entries and labeled them without seeing the classifier's answers. All 300
  judgments matched. The same assistant helped write the rules, so this is a consistency check, not independent proof
  of accuracy. Reading the entries also exposed two items that had been merged during extraction, now fixed.
- `score_labels.py` compares the classifier with those labels, or with a person's. **A human check has not been done yet.**

## Limits

- Only chains that publish full guides are included. They may not represent chains that do not.
- Frying oil is not always part of an item's ingredient list, so some fried items may pass when they should not.
- Entries are not weighted by sales, and ingredients change and vary by location.
- This measures ingredients, not health effects. Mainstream nutrition evidence generally does not support the claim
  that seed oils are harmful. Not allergy or medical advice.

## Run it

```
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
.venv\Scripts\python extract_pdfs.py
.venv\Scripts\python build.py
.venv\Scripts\python test_rules.py
.venv\Scripts\streamlit run app.py
```
