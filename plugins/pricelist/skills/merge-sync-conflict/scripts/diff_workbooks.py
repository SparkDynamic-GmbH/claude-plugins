#!/usr/bin/env python3
"""Compare the SharePoint price-list workbook with the app's export.

Usage: diff_workbooks.py workbook.xlsx app.xlsx [--out diff.json]

Standard library only. Rows are matched on the article identity the app uses
(PriceListItemKey); only stored columns are compared, calculated ones are not.
"""
import argparse
import json
import re
import sys
import zipfile
import xml.etree.ElementTree as ET

NS = {"m": "http://schemas.openxmlformats.org/spreadsheetml/2006/main"}
REL = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id"

# Column letter -> field name (as list_fields names them) and kind.
TEXT = {
    "B": "vendorSku", "C": "softwareOneSku", "D": "comsoftSku", "E": "vendor",
    "F": "distributor", "G": "productName", "I": "licenseForm", "J": "customerClass",
    "K": "qtyFrom", "L": "qtyTo", "M": "licenseUnit", "N": "os", "O": "language",
    "P": "version", "Q": "delivery", "R": "currency", "AJ": "category",
    "AK": "groupId", "AL": "productId", "AM": "variantId", "AO": "shopArticleName",
    "AR": "sizeUnit",
}
NUMBER = {
    "S": "listPrice", "T": "purchaseDiscountPct", "V": "resellerADiscountPct",
    "W": "resellerBDiscountPct", "X": "resellerCDiscountPct",
}
FLAG = {"A": ("onLinecard", True), "AN": ("purchasePriceOnRequest", False)}
# Calculated columns that may carry a hand-typed override.
OVERRIDE = {
    "H": "fullDescription", "U": "ep", "Y": "resellerPriceA", "Z": "resellerPriceB",
    "AA": "resellerPriceC", "AQ": "sizeAmount", "AS": "size", "AT": "variantTitle",
}
KEY_COLUMNS = ["B", "F", "J", "I", "M", "K", "L", "N", "O", "P", "R", "Q"]
TRUE_WORDS = {"TRUE", "1", "YES", "Y", "JA", "J"}
FALSE_WORDS = {"FALSE", "0", "NO", "N", "NEIN"}


def read_book(path):
    """Returns {sheet name: {row number: {column letter: text}}}, cached values only."""
    with zipfile.ZipFile(path) as z:
        strings = []
        if "xl/sharedStrings.xml" in z.namelist():
            root = ET.parse(z.open("xl/sharedStrings.xml")).getroot()
            for si in root.findall("m:si", NS):
                strings.append("".join(t.text or "" for t in si.iter("{%s}t" % NS["m"])))
        rels = ET.parse(z.open("xl/_rels/workbook.xml.rels")).getroot()
        targets = {r.get("Id"): r.get("Target") for r in rels}
        book = ET.parse(z.open("xl/workbook.xml")).getroot()
        sheets = {}
        for sheet in book.find("m:sheets", NS):
            target = targets[sheet.get(REL)]
            part = target.lstrip("/") if target.startswith("/") else "xl/" + target
            sheets[sheet.get("name")] = lambda part=part: read_sheet(path, part, strings)
        return sheets


def read_sheet(path, part, strings):
    rows = {}
    tag_row, tag_c = "{%s}row" % NS["m"], "{%s}c" % NS["m"]
    tag_v, tag_is, tag_t = "{%s}v" % NS["m"], "{%s}is" % NS["m"], "{%s}t" % NS["m"]
    with zipfile.ZipFile(path) as z, z.open(part) as stream:
        for _, el in ET.iterparse(stream):
            if el.tag != tag_row:
                continue
            cells = {}
            for c in el.findall(tag_c):
                ref = c.get("r") or ""
                col = re.sub(r"\d", "", ref)
                kind = c.get("t")
                v = c.find(tag_v)
                if kind == "inlineStr":
                    inline = c.find(tag_is)
                    text = "".join(t.text or "" for t in inline.iter(tag_t)) if inline is not None else ""
                elif v is None or v.text is None:
                    text = ""
                elif kind == "s":
                    text = strings[int(v.text)]
                elif kind == "b":
                    text = "TRUE" if v.text == "1" else "FALSE"
                else:
                    text = v.text
                if text != "":
                    cells[col] = text
            if cells:
                rows[int(el.get("r"))] = cells
            el.clear()
    return rows


def price_sheet(sheets, path):
    for name, load in sheets.items():
        rows = load()
        header = rows.get(1, {})
        if header.get("B", "").strip() == "Hersteller SKU" and header.get("S", "").strip() == "Listpreis":
            return name, rows
    sys.exit(f"{path}: no price-list sheet (expected 'Hersteller SKU' in B1 and 'Listpreis' in S1). "
             f"Sheets: {', '.join(sheets)}")


def number(text):
    try:
        return float(text.strip().replace(",", "."))
    except (ValueError, AttributeError):
        return None


def flag(text, default):
    word = (text or "").strip().upper()
    if word in TRUE_WORDS:
        return True
    if word in FALSE_WORDS:
        return False
    return default


def same_number(a, b):
    if a is None or b is None:
        return a is b
    return abs(a - b) <= 1e-9 * max(1.0, abs(a), abs(b))


def articles(rows):
    """{item key: {'row': n, 'values': {...}, 'overrides': {...}}}, in sheet order."""
    out, seen = {}, {}
    for n in sorted(rows):
        if n <= 1:
            continue
        cells = rows[n]
        if not cells.get("B", "").strip() and not cells.get("G", "").strip():
            continue
        parts = [cells.get(c, "").strip(" ") for c in KEY_COLUMNS]
        parts[10] = parts[10].strip().upper()  # currency, normalised as the import does
        key = "|".join(parts)
        seen[key] = seen.get(key, 0) + 1
        if seen[key] > 1:
            key = f"{key}#{seen[key]}"

        values = {name: cells.get(col, "").strip() for col, name in TEXT.items()}
        values["currency"] = values["currency"].upper()
        for col, name in NUMBER.items():
            values[name] = number(cells.get(col, ""))
        raw_price = cells.get("S", "").strip()
        values["listPriceText"] = raw_price if raw_price and values["listPrice"] is None else ""
        for col, (name, default) in FLAG.items():
            values[name] = flag(cells.get(col), default)
        overrides = {name: cells.get(col, "").strip() for col, name in OVERRIDE.items()}
        out[key] = {"row": n, "values": values, "overrides": overrides}
    return out


def differs(a, b):
    if isinstance(a, float) or isinstance(b, float) or a is None or b is None:
        fa = a if not isinstance(a, str) else number(a)
        fb = b if not isinstance(b, str) else number(b)
        return not same_number(fa, fb)
    return a != b


def override_differs(a, b):
    fa, fb = number(a), number(b)
    if fa is not None and fb is not None:
        return abs(fa - fb) > 0.005  # calculated money: a cent apart is rounding
    return a != b


def label(entry):
    v = entry["values"]
    return {"sku": v["vendorSku"], "vendor": v["vendor"], "product": v["productName"]}


def workbook_rates(sheets, skip):
    rates = {}
    for name, load in sheets.items():
        if name == skip:
            continue
        for n, cells in load().items():
            pair = cells.get("A", "").strip().upper()
            rate = number(cells.get("B", ""))
            if re.fullmatch(r"[A-Z]{3}/[A-Z]{3}", pair) and rate:
                rates[pair] = rate
        if rates:
            return rates
    return rates


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("workbook", help="the SharePoint workbook")
    parser.add_argument("app", help="the app's export")
    parser.add_argument("--out", default="diff.json")
    args = parser.parse_args()

    wb_sheets = read_book(args.workbook)
    wb_name, wb_rows = price_sheet(wb_sheets, args.workbook)
    _, app_rows = price_sheet(read_book(args.app), args.app)
    theirs, ours = articles(wb_rows), articles(app_rows)

    changed, overrides = [], []
    for key, w in theirs.items():
        a = ours.get(key)
        if a is None:
            continue
        fields = {
            name: {"workbook": w["values"][name], "app": a["values"][name]}
            for name in w["values"]
            if differs(w["values"][name], a["values"][name])
        }
        if fields:
            changed.append({"key": key, "workbookRow": w["row"], **label(a), "fields": fields})
            continue
        cells = {
            name: {"workbook": w["overrides"][name], "app": a["overrides"][name]}
            for name in w["overrides"]
            if override_differs(w["overrides"][name], a["overrides"][name])
        }
        if cells:
            overrides.append({"key": key, "workbookRow": w["row"], **label(a), "cells": cells})

    only_workbook = [
        {"key": k, "workbookRow": e["row"], **label(e), "values": e["values"]}
        for k, e in theirs.items() if k not in ours
    ]
    only_app = [{"key": k, **label(e), "values": e["values"]} for k, e in ours.items() if k not in theirs]

    result = {
        "workbookSheet": wb_name,
        "articles": {"workbook": len(theirs), "app": len(ours)},
        "changed": changed,
        "onlyInWorkbook": only_workbook,
        "onlyInApp": only_app,
        "overrides": overrides,
        "workbookRates": workbook_rates(wb_sheets, wb_name),
    }
    with open(args.out, "w", encoding="utf-8") as f:
        json.dump(result, f, ensure_ascii=False, indent=1)

    def by_vendor(items):
        counts = {}
        for item in items:
            counts[item["vendor"]] = counts.get(item["vendor"], 0) + 1
        return ", ".join(f"{v or '(blank)'} {n}" for v, n in sorted(counts.items(), key=lambda x: -x[1])[:12]) or "-"

    print(f"sheet '{wb_name}': {len(theirs)} articles in the workbook, {len(ours)} in the app")
    for title, items in (("changed", changed), ("only in workbook", only_workbook),
                         ("only in app", only_app), ("override cells differ", overrides)):
        print(f"{title}: {len(items)}  [{by_vendor(items)}]")
    columns = {}
    for item in changed:
        for name in item["fields"]:
            columns[name] = columns.get(name, 0) + 1
    if columns:
        print("changed columns: " + ", ".join(f"{k} {v}" for k, v in sorted(columns.items(), key=lambda x: -x[1])))
    print(f"exchange rates in the workbook: {result['workbookRates'] or '-'}")
    print(f"details: {args.out}")


if __name__ == "__main__":
    main()
