from pathlib import Path

from streamlit.testing.v1 import AppTest

APP = str(Path(__file__).resolve().parents[1] / "app.py")


def click(app, label):
    next(b for b in app.button if b.label == label).click().run()
    assert not app.exception


def test_guided_demo_runs_and_returns_to_baseline():
    app = AppTest.from_file(APP, default_timeout=60).run()
    click(app, "Start guided demo")
    for _ in range(4):
        click(app, "Next")
    assert app.session_state["lines"] == []
    click(app, "Exit demo")


def test_unsolvable_cases_are_reported():
    app = AppTest.from_file(APP, default_timeout=60).run()
    for key, value in (("lines", ["L3-6", "L5-6"]), ("gens", ["G1", "G2", "G3"])):
        app.multiselect(key=key).set_value(value).run()
        assert not app.exception and app.error
        click(app, "Reset to baseline")
    assert not app.error
