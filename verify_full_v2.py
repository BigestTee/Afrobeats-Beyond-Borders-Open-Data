from pathlib import Path
import sys
from streamlit.testing.v1 import AppTest

root = Path(__file__).resolve().parent
sys.path.insert(0, str(root / "full_v2"))
app = AppTest.from_file(str(root / "full_v2/app.py"), default_timeout=60)
app.run()
assert not app.exception, list(app.exception)
app.text_input[0].set_value("Portfolio review")
app.button[0].click().run()
app.multiselect[0].set_value(["Wizkid", "Rema"]).run()
app.multiselect[0].set_value([]).run()
app.selectbox[0].set_value("Annual ListenBrainz sample").run()
assert not app.exception and len(app.get("plotly_chart")) == 1
nav = [(widget.key, widget.label) for widget in app.sidebar.button if widget.key.startswith("navigation-")]
assert len(nav) == 12, nav
for key, label in nav:
    app.sidebar.button(key=key).click().run()
    assert not app.exception, (label, list(app.exception))
    print(label, len(app.get("plotly_chart")), len(app.dataframe), flush=True)
    if label.endswith("Global Market Performance"):
        region = app.multiselect[1].options[0]
        app.multiselect[1].set_value([region]).run()
        assert not app.exception
        app.multiselect[1].set_value([]).run()
    elif label.endswith("Country Comparison"):
        app.multiselect[2].set_value(["Nigeria", "United Kingdom"]).run()
    elif label.endswith("Track & Artist Performance"):
        app.radio[0].set_value("Recordings").run()
    elif label.endswith("Afrobeats Artists & Tracks"):
        app.text_input[0].set_value("song").run()
    assert not app.exception, (label, list(app.exception))
