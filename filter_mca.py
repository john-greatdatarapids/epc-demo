"""
Filter MDE MCA public result files down to what the EPC demo needs.

Usage:
    python filter_mca.py /path/to/folder/with/xlsx/files  output.csv

Reads every .xlsx (or .xls) file in the folder (one per year). Handles both MDE layouts:
2013-2018 (MCA only, "Report Category/Description") and 2019 on
(All Standards-Based MCA/MTAS/ALTMCA, "Group Category/Student Group"),
keeps the statewide, district and school rows for the chosen grades and subject,
keeps a small set of columns, and writes one combined CSV.

Requires: pip install openpyxl   (and xlrd, only if any files are .xls)
"""
import csv
import glob
import os
import re
import sys

import warnings

import openpyxl

# MDE workbooks carry print-area settings openpyxl can't parse; they don't affect the data.
warnings.filterwarnings("ignore", category=UserWarning, module="openpyxl")

try:
    import xlrd  # only needed for .xls files
except ImportError:
    xlrd = None

GRADES = {"03"}          # add "04", "05", ... to keep more grades
SUBJECT = "R"            # R = reading, M = math
TESTS = None             # None keeps every test name; the run prints what each file has
# Sheets are matched by name. 2013-2018: "Public School Districts" (state +
# districts) and "Public Schools". 2019+: "State", "District" and "School".
# County, region and authorizer tabs are skipped.

OUT_COLS = [
    "year", "level", "district_number", "district_type", "district_name",
    "school_number", "school_name", "county_name", "econ_dev_region",
    "test_name", "grade", "subject", "report_category", "report_description",
    "filtered", "count_tested", "count_d", "count_p", "count_m", "count_e",
    "pct_m", "pct_e", "pct_proficient", "pct_proficient_reported",
    "count_valid_mca", "filtered_mca", "schema", "grade_enrollment", "source_file",
]


def norm(h):
    """Collapse line breaks and extra spaces in MDE header names."""
    return re.sub(r"\s+", " ", str(h or "")).strip().lower()


def pick(row, ix, *names):
    for n in names:
        i = ix.get(n)
        if i is not None and i < len(row):
            return row[i]
    return None


def code(v, width):
    """MDE codes can arrive as text ('0001') or numbers (1.0): return zero-padded text."""
    if v is None:
        return ""
    if isinstance(v, float) and v.is_integer():
        v = int(v)
    t = str(v).strip()
    if t == "" or t.lower() in ("no data", "n/a", "na", "*"):
        return ""
    if t.endswith(".0") and t[:-2].isdigit():
        t = t[:-2]
    return t.zfill(width) if t.isdigit() else t


def subject_code(v):
    t = str(v or "").strip().upper()
    return {"READING": "R", "MATH": "M", "MATHEMATICS": "M", "SCIENCE": "S"}.get(t, t)


def file_kind(path):
    """Tell a file's real format from its first bytes, whatever its extension says."""
    with open(path, "rb") as f:
        head = f.read(8)
    if head.startswith(b"PK"):
        return "xlsx"
    if head.startswith(b"\xd0\xcf\x11\xe0"):
        return "xls"
    return "unknown"


def open_book(path):
    """Yield (sheet name, row iterator) for .xlsx or .xls files."""
    if file_kind(path) == "xls":
        if xlrd is None:
            sys.exit("This folder has .xls files: pip install xlrd")
        book = xlrd.open_workbook(path)
        for sh in book.sheets():
            yield sh.name, (sh.row_values(i) for i in range(sh.nrows))
    else:
        wb = openpyxl.load_workbook(path, read_only=True, data_only=True)
        for name in wb.sheetnames:
            ws = wb[name]
            # Some files store a wrong sheet size, which makes read-only mode
            # return truncated rows; this forces openpyxl to read the real extent.
            ws.reset_dimensions()
            yield name, ws.iter_rows(values_only=True)
        wb.close()


def to_num(v):
    if v is None or str(v).strip() == "":
        return None
    t = str(v).strip().replace(",", "")
    if t.endswith("%"):
        try:
            return float(t[:-1])
        except ValueError:
            return None
    try:
        return float(v)
    except ValueError:
        return None


def school_year_end(v):
    """'12-13' -> 2013; '2013' -> 2013."""
    s = str(v or "").strip()
    m = re.match(r"^(\d{2})-(\d{2})$", s)
    if m:
        return 2000 + int(m.group(2))
    m = re.match(r"^(\d{4})", s)
    return int(m.group(1)) if m else None


def pct(v, schema):
    """2013-2018 files give percents (44.2); 2019+ files give fractions (0.4062)."""
    x = to_num(v)
    if x is None:
        return None
    # "45.76%" text is already a percent; a bare 0.4576 is a fraction.
    if isinstance(v, str) and v.strip().endswith("%"):
        return round(x, 1)
    return round(x * 100, 1) if schema == "2019+" and x <= 1 else x


def sheet_kind(name):
    n = name.lower().strip()
    if "county" in n or "region" in n or "authorizer" in n:
        return None
    if n == "state" or n.startswith("state"):
        return "district"   # state rows are kept the same way as district rows
    if "school" in n and "district" not in n:
        return "school"
    if "district" in n:
        return "district"
    return None


def process(path, writer, tests_seen):
    kept = 0
    for sheet, rows in open_book(path):
        kind = sheet_kind(sheet)
        if kind is None:
            continue
        # The header is usually row 1, but some files put a title above it.
        header = None
        for _ in range(15):
            candidate = next(rows, None)
            if candidate is None:
                break
            names = {norm(h) for h in candidate}
            if "grade" in names and "subject" in names:
                header = candidate
                break
        if header is None:
            print(f"  {os.path.basename(path)} / {sheet}: no header row with Grade and Subject found, skipped")
            continue
        ix = {norm(h): i for i, h in enumerate(header)}
        before = kept
        # 2013-2018 files say "Report Category/Description" and "Count Tested";
        # 2019+ files say "Group Category/Student Group" and "Total Tested".
        schema = "2019+" if "student group" in ix else "2013-2018"
        for r in rows:
            grade = code(pick(r, ix, "grade"), 2)
            if grade not in GRADES:
                continue
            if subject_code(pick(r, ix, "subject")) != SUBJECT:
                continue
            test = str(pick(r, ix, "test name") or "").strip()
            if TESTS and test not in TESTS:
                continue
            dist_no = code(pick(r, ix, "district number"), 4)
            sch_no = code(pick(r, ix, "school number"), 3)
            # A row's level comes from its tab: state rows (district 9999) sit on
            # the state or district tab, district rows on the district tab, and
            # school rows on the school tab. Some years write "no data" for the
            # school number on district rows, so the tab is the reliable guide.
            if dist_no == "9999":
                level = "state"
            elif kind == "district":
                if sch_no not in ("", "000") and sheet.strip().lower() != "district" and "district" not in sheet.lower():
                    continue
                level = "district"
            else:
                if sch_no in ("", "000"):
                    continue   # district or state summary repeated on the school tab
                level = "school"
            if kind == "school" and level == "state":
                continue
            tested = to_num(pick(r, ix, "total tested", "count tested"))
            cm = to_num(pick(r, ix, "count level m"))
            ce = to_num(pick(r, ix, "count level e"))
            # Computed the same way for every year: (Meets + Exceeds) / tested.
            prof = round(100 * (cm + ce) / tested, 1) if tested and cm is not None and ce is not None else None
            key = (os.path.basename(path), test)
            tests_seen[key] = tests_seen.get(key, 0) + 1
            writer.writerow({
                "year": school_year_end(pick(r, ix, "data year")),
                "level": level,
                "district_number": dist_no,
                "district_type": code(pick(r, ix, "district type"), 2),
                "district_name": pick(r, ix, "district name", "district name/charter authorizer name"),
                "school_number": sch_no,
                "school_name": pick(r, ix, "school name"),
                "county_name": pick(r, ix, "district county name", "county name"),
                "econ_dev_region": code(pick(r, ix, "eco dev rgn", "economic development region"), 2),
                "test_name": test,
                "grade": grade,
                "subject": SUBJECT,
                "report_category": pick(r, ix, "group category", "report category"),
                "report_description": pick(r, ix, "student group", "report description"),
                "filtered": pick(r, ix, "filter all", "filtered"),
                "count_tested": code(pick(r, ix, "total tested", "count tested"), 0),
                "count_d": code(pick(r, ix, "count level d"), 0),
                "count_p": code(pick(r, ix, "count level p"), 0),
                "count_m": code(pick(r, ix, "count level m"), 0),
                "count_e": code(pick(r, ix, "count level e"), 0),
                "pct_m": pct(pick(r, ix, "percent level m"), schema),
                "pct_e": pct(pick(r, ix, "percent level e"), schema),
                "pct_proficient": prof,
                "pct_proficient_reported": pct(pick(r, ix, "percent proficient"), schema),
                "count_valid_mca": code(pick(r, ix, "count valid scores mca"), 0),
                "filtered_mca": pick(r, ix, "filter mca"),
                "schema": schema,
                "grade_enrollment": code(pick(r, ix, "october 1 grade enrollment"), 0),
                "source_file": os.path.basename(path),
            })
            kept += 1
        print(f"  {os.path.basename(path)} / {sheet}: {kept - before:,} rows")
    return kept


def main():
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    folder, out = sys.argv[1], sys.argv[2]
    files = sorted(glob.glob(os.path.join(folder, "*.xlsx")) + glob.glob(os.path.join(folder, "*.xls")))
    # "~$" files are Excel's lock files for workbooks that are open right now.
    files = [p for p in files if not os.path.basename(p).startswith(("~$", "."))]
    if not files:
        sys.exit(f"No .xlsx or .xls files in {folder}")
    with open(out, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=OUT_COLS)
        w.writeheader()
        total = 0
        tests_seen = {}
        for p in files:
            kind = file_kind(p)
            if kind == "unknown":
                with open(p, "rb") as fh:
                    start = fh.read(60)
                print(f"{os.path.basename(p)}: SKIPPED, not a real Excel file (starts with {start!r})")
                continue
            n = process(p, w, tests_seen)
            total += n
            print(f"{os.path.basename(p)}: {n:,} rows kept")
    print("\nRows kept by file and test name:")
    for (fname, test), n in sorted(tests_seen.items()):
        print(f"  {fname}: {test or '(blank)'}: {n:,}")
    print(f"Done: {total:,} rows written to {out} ({os.path.getsize(out) / 1e6:.1f} MB)")


if __name__ == "__main__":
    main()
