"""OS Scheduler Lab: Streamlit entry point.

Run from the project folder with:

    streamlit run app.py
"""

import streamlit as st

st.set_page_config(page_title="OS Scheduler Lab", page_icon=":material/memory:", layout="wide")

from ui.state import init_state  # noqa: E402
from ui.theme import inject_css  # noqa: E402
from views import compare, details, guide, home, mlfq, realtime  # noqa: E402

init_state()
inject_css()

pages = [
    st.Page(home.render, title="Home", icon=":material/home:", default=True),
    st.Page(realtime.render, title="Real-Time Scheduling", icon=":material/timer:"),
    st.Page(mlfq.render, title="MLFQ Simulator", icon=":material/stacked_bar_chart:"),
    st.Page(compare.render, title="Comparison Lab", icon=":material/compare_arrows:"),
    st.Page(details.render, title="Simulation Details", icon=":material/list_alt:"),
    st.Page(guide.render, title="Help and Guide", icon=":material/menu_book:"),
]

navigation = st.navigation(pages)

with st.sidebar:
    st.caption("OS Scheduler Lab v1.0")
    st.caption("Python · Streamlit · Plotly")

navigation.run()
