"""Session state shared by the pages of the app.

Streamlit forgets a widget's value when you open a page that does not show that widget.
keep() re-saves every value at the top of each page, so answers survive page switches.
Non-widget keys the pages share:

- toets_doc, toets_full, toets_profile: the assessment on the Classificatietoets page,
  its full profile, and the four fields the requirements page uses;
- toets_touched: True once you changed an answer there (or started blank / loaded a file);
- link_inputs: what the requirements page used last, read by the "How it links" page.
"""

from __future__ import annotations

import streamlit as st

NOT_SETTABLE = {"t_upload"}  # file uploaders cannot be set through session state


def keep() -> None:
    for key in list(st.session_state):
        if key not in NOT_SETTABLE and not str(key).startswith("FormSubmitter"):
            st.session_state[key] = st.session_state[key]
