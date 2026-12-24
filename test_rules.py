from build import classify

# (ingredients, seed_oil_free, additive_free, clean)
CASES = [
    ("Corn, vegetable oil (contains one or more of the following: corn, cottonseed, sunflower), salt", "fail", "pass", "fail"),
    ("Potatoes, high oleic safflower oil, salt", "fail", "pass", "fail"),
    ("Potatoes, vegetable oil, salt", "unknown", "pass", "unknown"),
    ("Potatoes, vegetable oil (palm), salt", "pass", "pass", "pass"),
    ("Potatoes, peanut oil, salt", "pass", "pass", "fail"),
    ("Chicken, extra virgin olive oil, salt", "pass", "pass", "pass"),
    ("Wheat flour, milk, butter, corn, salt", "pass", "pass", "pass"),  # grains and dairy allowed
    ("Tomato, cane sugar", "pass", "pass", "fail"),
    ("Sugar snap peas, green beans, vanilla bean", "pass", "pass", "pass"),
    ("Almond milk (no sugar added)", "pass", "pass", "pass"),
    ("Cream, guar gum, Red 40", "pass", "fail", "fail"),
    ("Chocolate, sunflower lecithin", "pass", "fail", "fail"),
    ("Black beans, salt", "pass", "pass", "fail"),
    ("Bread, olive oil. Contains: Milk, Soy, Wheat. May contain peanuts.", "pass", "pass", "pass"),
    ("Flour, contains 2% or less of: soy flour", "pass", "pass", "fail"),
    ("Beans, water, extra virgin olive oil", "pass", "pass", "fail"),
    ("Milk, salt, natamycin", "pass", "fail", "fail"),
    ("Oats, butter. Contains: Macadamia nuts (tree nuts) , Milk, Soy. (Due to the nature of how these cookies are displayed they may come in contact with other peanut cookies.)", "pass", "pass", "pass"),
    ("Potatoes, salt. Contains Milk, Soy Or Potatoes, rice. Contains Wheat. Manufactured on a line that also runs soy", "pass", "pass", "pass"),
    ("Fish. May be cooked in the same oil as menu items that contain Soy and Milk.", "pass", "pass", "pass"),
    ("Contains: soy flour, water", "pass", "pass", "fail"),
    ("Chicken. Cooked In Canola Blend Frying Oil", "fail", "pass", "fail"),
    ("", "unknown", "unknown", "unknown"),
    (None, "unknown", "unknown", "unknown"),
]

for text, *expected in CASES:
    r = classify(text)
    got = [r["seed_oil_free"], r["additive_free"], r["clean"]]
    assert got == expected, (text, got, expected, r["hits"])

assert classify("canola and/or olive oil, soybean oil")["possible"]
assert classify("high-oleic sunflower oil")["high_oleic"]
assert "legume" not in classify("soybean oil, soy lecithin")["hits"]
print(f"{len(CASES) + 3} checks passed")
