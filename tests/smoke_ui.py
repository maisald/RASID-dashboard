"""Smoke test: runs every page's render() against stub streamlit/plotly (no UI). Catches NameError/ImportError/attribute slips."""
import sys, types, os
from unittest.mock import MagicMock
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

class SS(dict):
    __getattr__ = lambda s, k: s[k] if k in s else (_ for _ in ()).throw(AttributeError(k))
    def __setattr__(s, k, v): s[k] = v

class Col(MagicMock):
    def __enter__(s): return s
    def __exit__(s, *a): return False

st = MagicMock(name="streamlit")
st.session_state = SS()
def columns(spec, **k):
    n = spec if isinstance(spec, int) else len(spec)
    return [Col() for _ in range(n)]
st.columns = columns
st.tabs = lambda labels: [Col() for _ in labels]
st.fragment = lambda *a, **k: (a[0] if a and callable(a[0]) else (lambda f: f))
st.cache_data = lambda *a, **k: (a[0] if a and callable(a[0]) else (lambda f: f))
st.cache_resource = st.cache_data
for n in ("expander", "container", "sidebar", "spinner"):
    setattr(st, n, lambda *a, **k: Col())
st.button = lambda *a, **k: False
st.checkbox = lambda label, value=False, **k: value
st.radio = lambda label, options, **k: st.session_state.get(k.get("key"), options[0])
st.multiselect = lambda label, options, **k: st.session_state.get(k.get("key"), list(options))
st.selectbox = lambda label, options, **k: st.session_state.get(k.get("key"), list(options)[0])
st.slider = lambda label, mn=0, mx=1, v=None, step=None, **k: st.session_state.get(k.get("key"), v if v is not None else mn)
st.select_slider = lambda label, options=(), **k: st.session_state.get(k.get("key"), list(options)[0])
st.number_input = lambda label, *a, **k: st.session_state.get(k.get("key"), 0)
st.text_input = lambda *a, **k: ""
st.setdefault = None
sys.modules["streamlit"] = st
for m in ("plotly", "plotly.graph_objects", "plotly.subplots", "plotly.express"):
    sys.modules[m] = MagicMock()

from components.state import init_state, get_dataset
import views.p1_overview as p1, views.p2_live_radar as p2, views.p3_modeling as p3, views.p4_control_design as p4
import views.p5_performance as p5, views.p6_experimental as p6, views.p7_report as p7
st.session_state.setdefault = lambda k, v: st.session_state.__setitem__(k, st.session_state.get(k, v)) or st.session_state[k]
init_state()
ds = get_dataset()
print("dataset rows:", len(ds.full), "idx", ds.idx)
st.session_state["demo_idx"] = 40 if "demo_idx" in st.session_state else None
bad = 0
for name, mod in [("p1", p1), ("p2", p2), ("p3", p3), ("p4", p4), ("p5", p5), ("p6", p6), ("p7", p7)]:
    try:
        mod.render(ds); print("OK ", name)
    except Exception as e:
        import traceback; bad += 1; print("FAIL", name, type(e).__name__, e); traceback.print_exc(limit=4)
sys.exit(bad)
