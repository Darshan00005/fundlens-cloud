"""Private Community Cloud entry point. app.py remains the local research dashboard."""
import hashlib
import json
import os
from pathlib import Path
import runpy

import streamlit as st


def main():
    st.set_page_config(page_title="FundLens | Private research preview", layout="wide")
    st.caption("PRIVATE RESEARCH PREVIEW  /  Production publication blocked  /  Paid AI disabled")
    mode = os.getenv("FUNDLENS_PREVIEW_MODE", "demo")
    if mode not in {"demo", "methodology", "holdings", "research"} or os.getenv("FUNDLENS_ALLOW_PAID_ROUTING") == "1":
        st.error("Invalid preview configuration. Paid routing must stay off.")
        return
    if mode in {"demo", "methodology"}:
        st.sidebar.link_button("Open 10 real funds on this PC", "http://127.0.0.1:8501/", type="primary")
        st.sidebar.caption("Opens the local FundLens server in another tab. Start FundLens.cmd on the research PC first. Cloud examples stay separate.")
        runpy.run_path("app.py", run_name="__main__", init_globals={"DEMO_ONLY": True})
        return
    try:
        pins = json.loads(Path("preview_hashes.json").read_text(encoding="utf8"))
        if Path("config/benchmark.json").exists():
            raise ValueError("Unapproved benchmark")
        for name, expected in pins.items():
            path = Path(name)
            if mode == "holdings" and name.startswith("data/external/"):
                if path.exists():
                    raise ValueError("Unexpected market data")
                continue
            if (not path.resolve().is_relative_to(Path.cwd()) or path.is_symlink() or
                    hashlib.sha256(path.read_bytes()).hexdigest() != expected):
                raise ValueError("Unexpected input")
    except (OSError,ValueError,AttributeError):
        st.error("Preview inputs missing or changed. The research dashboard is locked.")
        return
    runpy.run_path("app.py", run_name="__main__")


main()
