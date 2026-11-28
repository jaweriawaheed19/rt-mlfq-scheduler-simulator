"""RT-MLFQ Scheduler Lab: Streamlit entry point.

Run from the project folder with:

    streamlit run app.py
"""

import streamlit as st

from scheduler_lab import __version__

st.set_page_config(page_title="RT-MLFQ Scheduler Lab", page_icon=":material/memory:", layout="wide")

from ui.state import init_state  # noqa: E402
from ui.theme import inject_css  # noqa: E402
from views import compare, details, guide, home, mlfq, realtime  # noqa: E402

init_state()
inject_css()

pages = [
    st.Page(home.render, title="Home", icon=":material/home:", url_path="home", default=True),
    st.Page(realtime.render, title="Real-Time Scheduling", icon=":material/timer:", url_path="realtime"),
    st.Page(mlfq.render, title="MLFQ Simulator", icon=":material/stacked_bar_chart:", url_path="mlfq"),
    st.Page(compare.render, title="Comparison Lab", icon=":material/compare_arrows:", url_path="comparison"),
    st.Page(details.render, title="Simulation Details", icon=":material/list_alt:", url_path="details"),
    st.Page(guide.render, title="Help and Guide", icon=":material/menu_book:", url_path="guide"),
]

navigation = st.navigation(pages)

with st.sidebar:
    st.caption(f"RT-MLFQ Scheduler Lab v{__version__}")
    st.caption("Python · Streamlit · Plotly")

navigation.run()
