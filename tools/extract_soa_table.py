"""Convert an SOA XTbML mortality table (mort.soa.org format) to tidy CSV files.

Usage:
    python tools/extract_soa_table.py t3265.xml data/vbt15_male_ns_anb

Writes <prefix>_select.csv  (issue_age, duration, qx)  if the table has a select part
and    <prefix>_ultimate.csv (attained_age, qx).

Download the XML from https://mort.soa.org (table id 3265 = 2015 VBT Smoker Distinct
Male Non-Smoker ANB, 3291 = 2017 Loaded CSO Smoker Distinct Nonsmoker Male ANB).
Standard library only.
"""
import csv
import sys
import xml.etree.ElementTree as ET


def parse(path):
    root = ET.parse(path).getroot()
    name = root.findtext("./ContentClassification/TableName", "").strip()
    tables = []
    for table in root.findall("Table"):
        axes = table.findall("./MetaData/AxisDef")
        values = table.find("Values")
        rows = []
        if len(axes) == 2:  # select: Age -> Duration
            for outer in values.findall("Axis"):
                age = int(outer.get("t"))
                for y in outer.find("Axis").findall("Y"):
                    if y.text and y.text.strip():
                        rows.append((age, int(y.get("t")), float(y.text)))
            tables.append(("select", rows))
        else:  # ultimate: Age
            for y in values.find("Axis").findall("Y"):
                if y.text and y.text.strip():
                    rows.append((int(y.get("t")), float(y.text)))
            tables.append(("ultimate", rows))
    return name, tables


def main(xml_path, prefix):
    name, tables = parse(xml_path)
    for kind, rows in tables:
        header = ["issue_age", "duration", "qx"] if kind == "select" else ["attained_age", "qx"]
        out = f"{prefix}_{kind}.csv"
        with open(out, "w", newline="") as f:
            w = csv.writer(f)
            w.writerow(header)
            w.writerows(rows)
        print(f"{name}: wrote {len(rows)} rows to {out}")


if __name__ == "__main__":
    main(*sys.argv[1:3])
