"""Escape report text and build the downloadable HTML document."""
from html import escape


def report(tables, notes, heading="Research candidate"):
    html = ['<!doctype html><meta charset="utf-8"><title>FundLens research</title>',
            '<style>body{font:15px system-ui;color:#143241;margin:4%}table{border-collapse:collapse}th,td{padding:6px;border-bottom:1px solid #ccc}h2{color:#067669}</style>',
            f'<h1>FundLens / {escape(heading)}</h1>',f'<p>{escape(notes)}</p>']
    for label,t in tables.items():
        html += [f'<h2>{escape(label)}</h2>',t.to_html(escape=True,float_format=lambda v:f"{v:,.5f}")]
    return "".join(html).encode("utf8")
