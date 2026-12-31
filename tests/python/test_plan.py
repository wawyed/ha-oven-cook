import pytest

from custom_components.oven_cook.plan import format_plan, parse_plan


@pytest.mark.parametrize(("text", "stages"), [
    ("10+10", [10, 10]), ("10,10,5", [10, 10, 5]), (" 30 ", [30]), ("10 + 15", [10, 15]),
    ("10+15+5", [10, 15, 5]), ("5", [5]), ("1", [1]), ("4+1", [4, 1]), ("180", [180]), ("5+5+5+5+5", [5] * 5),
])
def test_parse(text, stages):
    assert parse_plan(text) == stages


@pytest.mark.parametrize("text", ["10++10", "", "   ", "abc", "10+", "+10", None])
def test_rejects_malformed(text):
    with pytest.raises(ValueError, match="(?i)plan"):
        parse_plan(text)


@pytest.mark.parametrize("text", ["0", "181"])
def test_stage_length_limits(text):
    with pytest.raises(ValueError, match="1 to 180"):
        parse_plan(text)


def test_at_most_five_stages():
    with pytest.raises(ValueError, match="five stages"):
        parse_plan("5+5+5+5+5+5")


def test_stored_form_never_has_a_comma():
    assert format_plan([30]) == "30"
    assert format_plan([10, 15, 5]) == "10+15+5"
