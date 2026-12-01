from app.services.shopping import merge_ingredients


def test_same_ingredient_and_unit_are_added_together():
    rows = [(1, 2.0, "cup"), (1, 1.0, "cup"), (2, 3.0, "")]
    assert merge_ingredients(rows) == {(1, "cup"): 3.0, (2, ""): 3.0}


def test_different_units_stay_separate():
    rows = [(1, 2.0, "cup"), (1, 1.0, "lb")]
    assert merge_ingredients(rows) == {(1, "cup"): 2.0, (1, "lb"): 1.0}


def test_no_rows_gives_an_empty_list():
    assert merge_ingredients([]) == {}


def test_totals_are_rounded_to_avoid_float_noise():
    rows = [(1, 0.1, "cup"), (1, 0.2, "cup")]
    assert merge_ingredients(rows) == {(1, "cup"): 0.3}


def test_accepts_any_iterable():
    assert merge_ingredients(iter([(1, 1.0, "tsp"), (1, 1.5, "tsp")])) == {(1, "tsp"): 2.5}
