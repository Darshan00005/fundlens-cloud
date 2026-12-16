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
    default = "amfi" if Path("amfi").is_dir() else "demo"
    private = Path("private_research.json").exists()
    mode = os.getenv("FUNDLENS_PREVIEW_MODE", "research" if private else default)
    if private and mode != "research":
        st.error("Private research package requires research mode. Clear the preview mode override.")
        return
    if mode not in {"demo", "methodology", "holdings", "research", "amfi"} or os.getenv("FUNDLENS_ALLOW_PAID_ROUTING") == "1":
        st.error("Invalid preview configuration. Paid routing must stay off.")
        return
    if mode in {"demo", "methodology", "amfi"}:
        st.sidebar.link_button("Open full holdings on this PC", "http://127.0.0.1:8501/", type="primary")
        st.sidebar.caption("Opens the local FundLens server in another tab. Start FundLens.cmd on the research PC first.")
        if mode == "amfi":
            try:
                from io import BytesIO
                import pandas as pd
                from src.market import checked, REFERENCE
                from src.schema_detector import FUNDS
                pins = json.loads(Path("preview_hashes.json").read_text())
                frames = {}
                for key in ("nav", "proxy"):
                    path = Path("amfi") / (key + ".parquet")
                    if path.is_symlink() or not path.resolve().is_relative_to(Path.cwd()):
                        raise ValueError("Unsafe path")
                    data = checked(path, pins["data/external/derived/" + path.name])
                    frames[key] = pd.read_parquet(BytesIO(data))
                records = json.loads(checked(Path("amfi/sources.json"), pins["amfi/sources.json"]))
                if (set(frames["nav"]) != set(FUNDS) or list(frames["proxy"]) != [REFERENCE]
                        or len(records) != 13 or Path("config/benchmark.json").exists()):
                    raise ValueError("Unexpected private inputs")
            except (OSError, ValueError, KeyError, TypeError):
                st.error("AMFI preview locked. Check the private NAV package.")
                return
            if not st.sidebar.toggle("Use illustrative baskets instead"):
                runpy.run_path("app.py", run_name="__main__", init_globals={"AMFI_ONLY": (frames, records)})
                return
        runpy.run_path("app.py", run_name="__main__", init_globals={"DEMO_ONLY": True})
        return
    try:
        pins = json.loads(Path("preview_hashes.json").read_text(encoding="utf8"))
        if private:
            if json.loads(Path("private_research.json").read_text()) != {"mode":"research"}:
                raise ValueError("Unexpected mode")
            required = {"config/direct_growth.csv", "config/archive_checks.json", "config/benchmark.json"}
            required.update(".audit/rc/" + name for name in (
                "dataset_manifest.json", "holdings.csv", "holdings.parquet", "fund_summary.csv", "fund_summary.parquet"))
            required.update("data/external/derived/" + name for name in (
                "sources.json", "caps.parquet", "schemes.parquet", "nav.parquet", "proxy.parquet"))
            if set(pins) != required:
                raise ValueError("Incomplete pin list")
        if not private and (Path("config/benchmark.json").exists() or "config/benchmark.json" in pins):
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
    except (OSError,ValueError,AttributeError,TypeError):
        st.error("Preview inputs missing or changed. The research dashboard is locked.")
        return
    runpy.run_path("app.py", run_name="__main__")


main()
