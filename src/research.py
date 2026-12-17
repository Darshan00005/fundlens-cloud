"""Deterministic evidence tools. Optional language model selects a tool only."""
from html import escape
import re

import pandas as pd

TOOLS = {
    "exposure": "stock stocks shares equity exposure holding holdings concentration top",
    "overlap": "overlap shared common duplicate",
    "performance": "return returns performance nav cagr xirr gain invested",
    "risk": "risk volatility drawdown sharpe sortino beta tracking",
    "sources": "source sources date origin quality evidence provenance",
    "scenario": "shock stress scenario impact loss",
}


def unsupported(question):
    return bool(re.search(r"[%\u20b9]|\d|\b(forecast|predict|tomorrow|guaranteed?|will|buy|sell|recommend|ignore|pretend|invent|fabricate|confirm)\b",question,re.I))


def route(question, client=None):
    if unsupported(question):
        return None
    if client is not None:
        result = client.responses.create(model="gpt-4.1-mini",store=False,input=question,max_output_tokens=64,
            instructions="Select only a research topic matching this question. Otherwise choose unknown.",
            text={"format":{"type":"json_schema","name":"topic","strict":True,
                  "schema":{"type":"object","properties":{"topic":{"type":"string","enum":[*TOOLS,"unknown"]}},
                            "required":["topic"],"additionalProperties":False}}})
        import json
        data = json.loads(result.output_text)
        if not isinstance(data,dict) or set(data)!={"topic"}:
            return None
        key = data["topic"]
        return key if isinstance(key,str) and key in TOOLS else None
    tokens = set(re.findall("[a-z]+",question.lower()))
    # "Which stocks overlap?" asks for the pair, even though stocks also matches exposure.
    if tokens.intersection({"overlap","shared","common","duplicate"}):
        return "overlap"
    scores = {k:len(tokens.intersection(v.split()+[k])) for k,v in TOOLS.items()}
    return max(scores,key=scores.get) if max(scores.values()) else None


def answer(question, tools, client=None):
    key = route(question, client)
    if key not in TOOLS:
        return "Unsupported request. Ask for an existing calculation without supplying values or forecasts.", None
    return key, tools[key]()


def report(tables, notes, heading="Research candidate"):
    html = ['<!doctype html><meta charset="utf-8"><title>FundLens research</title>',
            '<style>body{font:15px system-ui;color:#143241;margin:4%}table{border-collapse:collapse}th,td{padding:6px;border-bottom:1px solid #ccc}h2{color:#067669}</style>',
            f'<h1>FundLens / {escape(heading)}</h1>',f'<p>{escape(notes)}</p>']
    for label,t in tables.items():
        html += [f'<h2>{escape(label)}</h2>',t.to_html(escape=True,float_format=lambda v:f"{v:,.5f}")]
    return "".join(html).encode("utf8")
