"""Run: streamlit run app.py"""
from pathlib import Path

import altair as alt
import duckdb
import streamlit as st

DATA = Path(__file__).parent / "data"
TESTS = {"Seed-oil-free": "seed_oil_free", "Additive-free": "additive_free",
         "Clean (no seed oils, additives, added sugar or legumes)": "clean"}
BLUE = "#257de0" if st.context.theme.type != "dark" else "#338ced"

st.set_page_config(page_title="What's in restaurant food?", layout="wide")
st.title("How much of a restaurant menu is free of seed oils?")
st.caption("Based on ingredient guides the restaurants publish. Entries are mostly components (a bread, a "
           "sauce), not whole meals; Dunkin' lists finished products. Not allergy or medical advice.")

results = duckdb.read_csv(str(DATA / "results.csv"), all_varchar=True)
names = [r[0] for r in duckdb.sql("select distinct restaurant from results order by 1").fetchall()]
left, right, third = st.columns(3)
chosen = left.multiselect("Restaurants", names, default=names)
label = right.selectbox("Test", TESTS)
kinds = {"Food": ["food"], "Drinks": ["drink"], "Food and drinks": ["food", "drink"]}
kind = kinds[third.selectbox("Show", kinds)]
test = TESTS[label]
if not chosen:
    st.info("Choose at least one restaurant.")
    st.stop()

rows = duckdb.sql("select * from results where list_contains($names, restaurant) and list_contains($kind, kind)",
                  params={"names": chosen, "kind": kind})
if not len(rows):
    st.info("No entries match. These restaurants may not list any drinks.")
    st.stop()
summary = duckdb.sql(f"""
    select restaurant, count(*) as entries,
           round(100.0 * count(*) filter ({test} = 'pass') / count(*), 1) as pass_pct,
           round(100.0 * count(*) filter ({test} = 'fail') / count(*), 1) as fail_pct,
           round(100.0 * count(*) filter ({test} = 'unknown') / count(*), 1) as unknown_pct
    from rows group by 1 order by pass_pct desc""").df()
reasons = duckdb.sql("""
    select r.label as reason, round(100.0 * count(*) filter (contains(coalesce(hits, ''), r.grp || ':')) / count(*), 1) as flagged_pct
    from rows, (values ('Added sugar', 'added_sugar'), ('Additives', 'additive'),
                       ('Seed oils', 'seed_oil'), ('Legumes', 'legume')) r(label, grp)
    group by 1 order by 2 desc""").df()


def bars(df, y, x, title):
    base = alt.Chart(df).encode(
        y=alt.Y(f"{y}:N", sort=None, title=None),
        x=alt.X(f"{x}:Q", title=title, scale=alt.Scale(domain=[0, 100])),
        tooltip=list(df.columns))
    return (base.mark_bar(color=BLUE, size=20, cornerRadiusEnd=4)
            + base.mark_text(align="left", dx=5).encode(text=alt.Text(f"{x}:Q", format=".0f"))
            ).properties(height=60 + 40 * len(df))


a, b = st.columns(2)
a.subheader("Entries that pass")
a.altair_chart(bars(summary, "restaurant", "pass_pct", "% of entries that pass the test"))
a.dataframe(summary, hide_index=True)
b.subheader("What rules entries out")
b.altair_chart(bars(reasons, "reason", "flagged_pct", "% of entries flagged (an entry can have several)"))
b.dataframe(reasons, hide_index=True)

st.subheader("Find something to eat")
only_pass = st.checkbox("Show only entries that pass", value=True)
where = f"where {test} = 'pass'" if only_pass else ""
found = duckdb.sql(f"""select restaurant, item, {test} as result, hits as flagged, ingredients, source, date_checked
                       from rows {where} order by restaurant, item""").df()
st.write(f"{len(found)} entries")
st.dataframe(found, hide_index=True, column_config={"source": st.column_config.LinkColumn(display_text="guide")})

st.subheader("Local restaurants that state their oils")
st.caption("What each restaurant or a certifier says publicly, not a kitchen inspection. These were found because they "
           "advertise it, so they do not show how common seed oils are in each city.")
local = duckdb.read_csv(str(DATA / "local.csv"), all_varchar=True)
st.dataframe(duckdb.sql("select * from local order by city, claim, restaurant").df(), hide_index=True,
             column_config={"source": st.column_config.LinkColumn(display_text="source")})
