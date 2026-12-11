"""
Sample-sheet runner: align and measure every sample of the stacks mounted in the loaders.

    stacks = {1: "/path/FR_20261211.xlsx:SiSi",     # loader 1 <- sheet SiSi of that file
              2: "/path/FR_20261211.xlsx:SipSiC",
              3: "/path/other_user.xlsx"}            # single-sheet file: no sheet name needed
    run_sheet(stacks, dry_run=True)                  # check everything, print the plan
    run_sheet(stacks)                                # run
    run_sheet(stacks, only=["L02_SipSiC_18_25"])     # rerun some samples
    run_sheet("/path/mounting.yml")                  # same, assignment saved in a file
    run_sheet(stacks, "/path/loaders.yaml")          # with another loader file

Stacks and loaders: users prepare one sheet per stack, without knowing where it will be
mounted; the loader of each stack is given when the samples are mounted, either as a dict
{loader number: "file" or "file:sheet"} or as a YAML file with the same content
(relative paths are then relative to that file):
    1: FR_20261211.xlsx:SiSi
    2: FR_20261211.xlsx:SipSiC
A file with several sheets must be given with the sheet name.

Sample names in BLISS are prefixed with the loader: sample "SiSi_17_1000" in loader 1 is
"L01_SiSi_17_1000" (newsample, saved position L01_SiSi_17_1000_dial, run log, only=).
Names therefore only have to be unique within a sheet.

Sheet (.xlsx, or .csv), one row per sample, column names in the first row (.xlsx and .xlsm are
read with the Python standard library, no openpyxl needed; an old .xls needs xlrd):
    slot          position in the stack, 1 = bottom-most, then 2, 3, ... with no gap
    name          sample name: letters, digits, _ and -, unique in the sheet
    thickness_mm  total thickness of the assembly (e.g. 1.55 for 2 x 775 um)
    length_mm     optional, sample length along the beam, default 4
    align         optional, alignment function, default "default_align"; "none" = no alignment
    measure       optional, measurement function, default "default_measure"; "none" = no measurement
The first row under the column names may describe the columns: it is skipped if its slot
is not a number. Blank rows are skipped. Any other column is passed to the recipes in
sample.extra (e.g. a count time).

Loaders: the loader number is the number of the kinematic mount (km) it sits on, 1 to 13,
as in gmt.km(), in two staggered rows across the beam (top view, beam going down):
    wall |     6    5    4    3   2   1       | door
         |  13   12   11   10   9   8   7     |
Each loader is described by three positions that do not depend on the samples:
    vypi   position of the loader across the beam
    vzpi   bottom of the column (slot 1 side); slot 1 interface = bottom + direction * t1/2,
           the next slots follow with the thicknesses (vzpi_direction -1: vzpi decreases)
    vxpi   far end of the samples from vxpi 0: loaders are mounted head to head, the far end
           is at +10 mm (km 1-6) or -10 mm (km 7-13), so a sample of length L is centred at
           +(10 - L/2) or -(10 - L/2)
They are read from the loader file, by default XRR_DEFAULT_LOADER_FILE (loaders/loaders_gmt.yaml,
every km from the km table); a loader missing from it falls back on the km table. When many
loaders are mounted, measure their vypi once with survey_loaders() and write it to the file
with set_loader_vypi().
Motor coordinates: dials are 0 at mid-course after homing (gmt.refcage); vxpi user = dial,
vypi and vzpi user positions are offset to mid-range (100 and 37.5 mm). The loader file holds
USER positions; the run moves and compares user positions; the aligned positions themselves
are saved as dials (<name>_dial), and their user vypi, vzpi, vxpi in a database of their own
for samplescope (pos -> pos_aligned, tpos -> tpos_aligned; see update_aligned_positions).

Loader file: mempositions YAML (same format as mpos.py writetoyaml and samplescope, which
shows the far end of the bottom of the column), an entry may give any of the three motors:
    _profile:
      loader: [vypi, vzpi, vxpi]
    _mposbase:
      L01:
        profile: loader
        motlist: [vypi, vzpi, vxpi]
        motpos: [23.65, 74.7, 10.0]      # loader, bottom of the column, far end of the samples
        date: 10/12/2026 10:50:00
    vzpi_direction: -1                   # optional: sign of the vzpi step from slot n to n+1

Recipes (the align and measure functions) are looked up by name in the BLISS session, so
they can be written in any user macro file loaded in the session. A function with one
required argument gets the sample (see XrrSample), e.g. default_align(sample); a function
whose arguments all have defaults is called without any, e.g. align, alignAM, measure,
measureAM. They may return a dict, which is written to the run log.
A recipe signals a failed sample by raising an exception (e.g. XrrSampleFailed):
the sample is marked failed in the log and the run goes on with the next one.
Ctrl-C stops the run.
"""

import csv as _csv
import datetime as _datetime
import fnmatch as _fnmatch
import inspect as _inspect
import os as _os
import posixpath as _posixpath
import re as _re
import time as _time
import traceback as _traceback
import xml.etree.ElementTree as _ElementTree
import zipfile as _zipfile


# XRR_DEFAULT_LENGTH_MM (4 mm, sample length when the sheet gives none): see sample_measurement.py
XRR_DEFAULT_ALIGN = "default_align"       # recipes.py
XRR_DEFAULT_MEASURE = "default_measure"   # recipes.py
XRR_NO_RECIPE = "none"
XRR_SHEET_COLUMNS = ("slot", "name", "thickness_mm", "length_mm", "align", "measure")
XRR_REQUIRED_COLUMNS = ("slot", "name", "thickness_mm")
XRR_SHEET_EXTENSIONS = (".xlsx", ".xlsm", ".xls", ".csv")
XRR_XLSX_EXTENSIONS = (".xlsx", ".xlsm")   # read without openpyxl; .xls needs xlrd
XRR_THICKNESS_RANGE_MM = (0.2, 5.0)    # outside this range the sheet is refused
XRR_POSITION_PROFILE = "xyz_bg1_the"   # mempositions profile used by save_xrr_position

# Loader geometry (see the module docstring and gmt.km)
XRR_KM_NUMBERS = range(1, 14)          # kinematic mounts 1-6 (first row) and 7-13 (second row)
XRR_KM_VXPI_FAR_END_MM = 10.0          # far end of the samples: +10 (km 1-6) or -10 (km 7-13)
XRR_LOADER_BASE_VZPI = 74.7            # user vzpi of the bottom of the column (slot 1 side), below the
                                       # end of the vzpi travel (75; limit 75.2 after refcage); since Dec 2026
                                       # (ihma726, ihma802 measured 74.88-74.98)
                                       # whatever the loader: refine with check_column_height
XRR_VZPI_DIRECTION = -1                # vzpi step from slot n to n+1
XRR_DEFAULT_LOADER_FILE = _os.path.join(globals().get("_HERE", "."), "loaders", "loaders_gmt.yaml")


def bliss_sample_name(loader, name):
    """Name used in BLISS for a sample of a loader: L01_<name>."""
    return f"L{loader:02d}_{name}"


class XrrSample:
    """
    One row of a stack sheet, as given to the recipes.

    name:             name in BLISS, prefixed with the loader (L01_<sheet name>)
    sheet_name:       name as written in the sheet
    loader:           loader number (from the mounting)
    source:           "file:sheet" the row comes from; row_number: row in that sheet
    slot, thickness_mm, length_mm, align, measure: from the sheet
    extra:            other columns of the sheet, as a dict
    first_in_loader:  True if no sample of this loader was aligned before in this run
    previous:         last sample of the same loader aligned in this run (dict: name, slot,
                      thickness_mm, estimated_vzpi, estimated_vxpi, user positions vxpi, vypi, vzpi and
                      dials vxpi_dial, vypi_dial, vzpi_dial, bg1_dial), or None
    results:          dict filled during the run (written to the log)
    """

    def __init__(self, loader, source, row_number, slot, sheet_name, thickness_mm, length_mm,
                 align, measure, extra):
        self.loader = loader
        self.source = source
        self.row_number = row_number
        self.slot = slot
        self.sheet_name = sheet_name
        self.name = bliss_sample_name(loader, sheet_name)
        self.thickness_mm = thickness_mm
        self.length_mm = length_mm
        self.align = align
        self.measure = measure
        self.extra = extra
        self.first_in_loader = True
        self.previous = None
        self.results = {}

    def __repr__(self):
        return (f"XrrSample({self.name}, loader {self.loader}, slot {self.slot}, "
                f"{self.thickness_mm} mm, length {self.length_mm} mm, {self.align}, {self.measure})")


# ---------------------------------------------------------------------------
# Reading and checking the inputs
# ---------------------------------------------------------------------------

def _is_empty(value):
    if value is None:
        return True
    if isinstance(value, float) and value != value:  # NaN from pandas
        return True
    return isinstance(value, str) and value.strip() == ""


def _is_number(value):
    try:
        float(value)
        return True
    except (TypeError, ValueError):
        return False


def _as_int(value):
    number = float(value)
    if number != int(number):
        raise ValueError(f"{value} is not an integer")
    return int(number)


def _as_name(value):
    """Cell to sample name (a name typed as 25 in Excel comes back as 25.0)."""
    if isinstance(value, float) and value == int(value):
        value = int(value)
    return str(value).strip()


def _loader_number(key):
    """L01, L1, loader1, 1 -> 1"""
    match = _re.search(r"(\d+)\s*$", str(key))
    if match is None:
        raise ValueError(f"loader name {key!r} does not end with a number")
    return int(match.group(1))


def read_loader_file(path):
    """
    Read loader positions (mempositions YAML format, user positions: vypi of the loader,
    vzpi of the bottom of the column, vxpi of the far end of the samples).
    Returns ({loader number: {motor: value} for any of vypi, vzpi, vxpi}, vzpi_direction).
    Values are matched to motors by the names in motlist, not by order.
    """
    import yaml
    with open(path) as f:
        data = yaml.safe_load(f)
    if not isinstance(data, dict) or not isinstance(data.get("_mposbase"), dict):
        raise ValueError(f"{path}: no _mposbase section (mempositions YAML format expected)")
    loaders = {}
    for key, entry in data["_mposbase"].items():
        number = _loader_number(key)
        if number in loaders:
            raise ValueError(f"{path}: loader {number} defined twice")
        if number not in XRR_KM_NUMBERS:
            raise ValueError(f"{path}: loader {key}: the loader number is the kinematic mount, "
                             f"{XRR_KM_NUMBERS.start} to {XRR_KM_NUMBERS.stop - 1}")
        motors = dict(zip(entry["motlist"], entry["motpos"]))
        known = {m: float(motors[m]) for m in ("vypi", "vzpi", "vxpi") if m in motors}
        if not known:
            raise ValueError(f"{path}: loader {key} has none of vypi, vzpi, vxpi "
                             f"(motlist is {entry['motlist']})")
        loaders[number] = known
    direction = data.get("vzpi_direction", XRR_VZPI_DIRECTION)
    if direction not in (-1, 1):
        raise ValueError(f"{path}: vzpi_direction must be -1 or 1, not {direction!r}")
    return loaders, direction


def km_vypi_dial(km_number):
    """vypi dial of a kinematic mount (as gmt.km)."""
    if 1 <= km_number <= 6:
        return 76.35 - (km_number - 1) * 30.1
    if 7 <= km_number <= 13:
        return 91.4 - (km_number - 7) * 30.1
    raise ValueError(f"kinematic mount {km_number}: must be 1 to 13")


def km_vxpi_side(km_number):
    """+1 for the first row (km 1-6, far end at vxpi +10), -1 for the second (km 7-13)."""
    km_vypi_dial(km_number)  # checks the number
    return 1 if km_number <= 6 else -1


def _vypi_dial_to_user(dial):
    return vypi.sign * dial + vypi.offset


def km_default_position(km_number):
    """Loader positions (user) from the km table: {"vypi", "vzpi" (bottom), "vxpi" (far end)}."""
    return {"vypi": _vypi_dial_to_user(km_vypi_dial(km_number)),
            "vzpi": XRR_LOADER_BASE_VZPI,
            "vxpi": km_vxpi_side(km_number) * XRR_KM_VXPI_FAR_END_MM}


def write_loader_file(path, loaders, direction=None):
    """
    Write loader positions {km: {"vypi", "vzpi", "vxpi"}} (user positions) as mempositions
    YAML, readable by read_loader_file, mempositions.readfromyaml and samplescope.
    direction: vzpi_direction written in the file, default XRR_VZPI_DIRECTION.
    """
    import yaml
    direction = XRR_VZPI_DIRECTION if direction is None else direction
    stamp = _datetime.datetime.now().strftime("%d/%m/%Y %H:%M:%S")
    base = {}
    for km in sorted(loaders):
        motors = [m for m in ("vypi", "vzpi", "vxpi") if m in loaders[km]]
        base[f"L{km:02d}"] = {"profile": "loader", "motlist": motors,
                              "motpos": [round(float(loaders[km][m]), 4) for m in motors],
                              "date": stamp}
    data = {"_profile": {"loader": ["vypi", "vzpi", "vxpi"]}, "_mposbase": base,
            "vzpi_direction": direction}
    header = ("# Loader positions (USER positions), one entry per kinematic mount L01..L13:\n"
              "#   vypi of the loader, vzpi of the bottom of the column (slot 1 side),\n"
              "#   vxpi of the far end of the samples (+10 km 1-6, -10 km 7-13).\n"
              "# Written by write_loader_file; update vypi with set_loader_vypi.\n")
    with open(path, "w") as f:
        f.write(header)
        yaml.safe_dump(data, f, sort_keys=False, default_flow_style=None)


def set_loader_vypi(values, path=None):
    """
    Write measured vypi (user) of some loaders, {km: vypi}, to the loader file (default
    XRR_DEFAULT_LOADER_FILE), keeping the other positions. Missing entries are filled from
    the km table.
    """
    path = XRR_DEFAULT_LOADER_FILE if path is None else path
    if _os.path.exists(path):
        loaders, direction = read_loader_file(path)
    else:
        loaders, direction = {}, XRR_VZPI_DIRECTION
    for km, value in values.items():
        entry = dict(km_default_position(km), **loaders.get(km, {}))
        print(GREEN(f"L{km:02d}: vypi {entry['vypi']:.4f} -> {float(value):.4f}"))
        entry["vypi"] = float(value)
        loaders[km] = entry
    for km in list(loaders):
        loaders[km] = dict(km_default_position(km), **loaders[km])
    write_loader_file(path, loaders, direction)
    print(GREEN(f"written to {path}"))


def loader_table(samples, loader_file=None):
    """
    Positions of every mounted loader from the loader file (default XRR_DEFAULT_LOADER_FILE),
    or from the km table for a loader missing from it. Returns ({loader: {"vypi",
    "vzpi" (slot 1 interface), "bottom_vzpi", "vxpi_far_end", "side", "source"}}, vzpi_direction).
    """
    loader_file = XRR_DEFAULT_LOADER_FILE if loader_file is None else loader_file
    if _os.path.exists(loader_file):
        measured, direction = read_loader_file(loader_file)
    else:
        print(ORANGE(f"no loader file {loader_file}: positions from the km table"))
        measured, direction = {}, XRR_VZPI_DIRECTION
    table = {}
    for loader in sorted({s.loader for s in samples}):
        if loader not in XRR_KM_NUMBERS:
            continue  # refused by check_samples
        side = km_vxpi_side(loader)
        slot1 = [s for s in samples if s.loader == loader and s.slot == 1]
        t1 = slot1[0].thickness_mm if slot1 else 0.0
        found = measured.get(loader, {})
        position = dict(km_default_position(loader), **found)
        table[loader] = {"vypi": position["vypi"],
                         "bottom_vzpi": position["vzpi"],
                         "vzpi": position["vzpi"] + direction * t1 / 2,
                         "vxpi_far_end": position["vxpi"],
                         "side": side,
                         "source": ("loader file" if len(found) == 3 else
                                    "km table" if not found else
                                    "loader file (" + ", ".join(sorted(found)) + ") + km table")}
    unused = sorted(set(measured) - set(table))
    if unused:
        print(ORANGE(f"loader file: loader(s) {unused} not mounted, ignored"))
    return table, direction


def sample_vxpi(sample, table):
    """vxpi of the centre of a sample: far end of its loader minus half its length."""
    entry = table[sample.loader]
    return entry["vxpi_far_end"] - entry["side"] * sample.length_mm / 2


def _split_stack(spec):
    """"file.xlsx:sheet" -> ("file.xlsx", "sheet"); "file.xlsx" -> ("file.xlsx", None)"""
    spec = str(spec).strip()
    if ":" in spec:
        path, sheet = spec.rsplit(":", 1)
        if path.lower().endswith(XRR_SHEET_EXTENSIONS):
            return path, sheet
    return spec, None


def read_mounting(stacks):
    """
    Stack of each loader, from a dict {loader: "file[:sheet]"} or a YAML file with the same
    content (relative paths: relative to that file, otherwise to the current directory).
    Returns ({loader: (path, sheet or None)}, folder for the run log).
    """
    base = None
    if isinstance(stacks, str):
        import yaml
        base = _os.path.dirname(_os.path.abspath(stacks))
        with open(stacks) as f:
            stacks = yaml.safe_load(f)
        if not isinstance(stacks, dict):
            raise ValueError(f"mounting file: expected 'loader: file[:sheet]' lines")
    mounting = {}
    seen = {}
    for key, spec in stacks.items():
        loader = key if isinstance(key, int) else _loader_number(key)
        if loader in mounting:
            raise ValueError(f"mounting: loader {loader} given twice")
        path, sheet = _split_stack(spec)
        if base is not None and not _os.path.isabs(path):
            path = _os.path.join(base, path)
        path = _os.path.abspath(path)
        where = (path, sheet)
        if where in seen:
            raise ValueError(f"mounting: {spec} given for loaders {seen[where]} and {loader}")
        seen[where] = loader
        mounting[loader] = where
    if not mounting:
        raise ValueError("mounting: no stack given")
    if base is None:
        base = _os.path.dirname(mounting[min(mounting)][0])
    return mounting, base


# --- .xlsx without openpyxl ----------------------------------------------------------------
# An .xlsx file is a zip of XML parts: xl/workbook.xml lists the sheets, its relationships
# (xl/_rels/workbook.xml.rels) give the part of each sheet and of the shared strings, and each
# worksheet holds its cells (<c r="B3" t="s"><v>2</v></c>: shared string 2). Formulas are read
# from the value Excel stored with them, as pandas does; dates come back as day numbers.

def _xml_local(name):
    """Tag or attribute name without its namespace."""
    return name.rsplit("}", 1)[-1]


def _xlsx_relationships(archive, part):
    """{id: (type, part)} of a part of the package ("" for the package itself)."""
    folder, base = _posixpath.split(part)
    rels = _posixpath.join(folder, "_rels", base + ".rels")
    if rels not in archive.namelist():
        return {}
    relationships = {}
    for rel in _ElementTree.fromstring(archive.read(rels)):
        if _xml_local(rel.tag) != "Relationship" or rel.get("TargetMode") == "External":
            continue
        target = rel.get("Target", "")
        target = (target.lstrip("/") if target.startswith("/")
                  else _posixpath.normpath(_posixpath.join(folder, target)))
        relationships[rel.get("Id")] = (rel.get("Type", "").rsplit("/", 1)[-1], target)
    return relationships


def _xlsx_text(item):
    """Text of a string item: plain <t>, or rich-text runs <r><t> (not the phonetic <rPh>)."""
    parts = []
    for child in item:
        name = _xml_local(child.tag)
        if name == "t":
            parts.append(child.text or "")
        elif name == "r":
            parts += [t.text or "" for t in child if _xml_local(t.tag) == "t"]
    return "".join(parts)


def _xlsx_workbook(archive):
    """([(sheet name, worksheet part)] in workbook order, shared strings)."""
    workbook = next((target for kind, target in _xlsx_relationships(archive, "").values()
                     if kind == "officeDocument"), "xl/workbook.xml")
    relationships = _xlsx_relationships(archive, workbook)
    sheets = []
    for element in _ElementTree.fromstring(archive.read(workbook)).iter():
        if _xml_local(element.tag) == "sheet":
            rid = next((v for k, v in element.attrib.items() if _xml_local(k) == "id"), None)
            kind, part = relationships.get(rid, (None, None))
            if kind == "worksheet":  # not chart sheets
                sheets.append((element.get("name"), part))
    strings = []
    for kind, part in relationships.values():
        if kind == "sharedStrings":
            strings = [_xlsx_text(item) for item in _ElementTree.fromstring(archive.read(part))
                       if _xml_local(item.tag) == "si"]
    return sheets, strings


def _xlsx_column(reference):
    """Column of a cell reference, from 0: "C12" -> 2."""
    number = 0
    for char in reference:
        if not char.isalpha():
            break
        number = number * 26 + ord(char.upper()) - ord("A") + 1
    return number - 1


def _xlsx_value(cell, strings):
    """Value of a <c> cell: str, int, float, bool, or None when empty."""
    kind = cell.get("t", "n")
    if kind == "inlineStr":
        item = next((c for c in cell if _xml_local(c.tag) == "is"), None)
        return None if item is None else _xlsx_text(item)
    value = next((c.text for c in cell if _xml_local(c.tag) == "v"), None)
    if value is None:
        return None
    if kind == "s":
        return strings[int(value)]
    if kind == "b":
        return value.strip() in ("1", "true")
    if kind in ("str", "e", "d"):  # formula text, error (#N/A), ISO date
        return value
    try:
        return int(value)
    except ValueError:
        return float(value)


def _xlsx_rows(xml, strings):
    """Cell values of a worksheet: rows[i] is spreadsheet row i + 1 (None: empty cell),
    up to the last row with a value."""
    cells = {}
    row_number = 0
    for row in _ElementTree.fromstring(xml).iter():
        if _xml_local(row.tag) != "row":
            continue
        row_number = int(row.get("r", row_number + 1))
        column = -1
        for cell in row:
            if _xml_local(cell.tag) != "c":
                continue
            reference = cell.get("r")
            column = _xlsx_column(reference) if reference else column + 1
            value = _xlsx_value(cell, strings)
            if value is not None:
                cells.setdefault(row_number, {})[column] = value
    width = max((max(row) + 1 for row in cells.values()), default=0)
    return [[cells.get(r, {}).get(c) for c in range(width)]
            for r in range(1, max(cells, default=0) + 1)]


def _choose_sheet(path, names, sheet):
    """The sheet to read: the one given, or the only one of the file."""
    if sheet is None:
        if len(names) != 1:
            raise ValueError(f"{path} has {len(names)} sheets {names}: give file:sheet")
        return names[0]
    if sheet not in names:
        raise ValueError(f"{path} has no sheet {sheet!r} (sheets: {names})")
    return sheet


def _rows_to_table(rows):
    """pandas table of sheet rows, column names in the first row (as pandas.read_excel:
    "Unnamed: 3" for a column without name, "name.1" for a repeated name)."""
    import pandas as pd
    header, body = (rows[0], rows[1:]) if rows else ([], [])
    columns = []
    for i, name in enumerate(header):
        name = f"Unnamed: {i}" if _is_empty(name) else _as_name(name)
        base, n = name, 0
        while name in columns:
            n += 1
            name = f"{base}.{n}"
        columns.append(name)
    return pd.DataFrame(body, columns=columns, dtype=object)


def read_excel_sheet(path, sheet=None):
    """
    (sheet name, pandas table) of a sheet of an Excel file, column names in its first row;
    sheet None: the file must have only one. .xlsx and .xlsm are read with the standard
    library (no openpyxl needed); .xls goes through pandas, which needs xlrd.
    """
    if not path.lower().endswith(XRR_XLSX_EXTENSIONS):
        import pandas as pd
        try:
            workbook = pd.ExcelFile(path)
        except ImportError as e:
            raise ValueError(f"{path}: {e}; or save it as .xlsx or .csv") from None
        sheet = _choose_sheet(path, workbook.sheet_names, sheet)
        return sheet, workbook.parse(sheet, dtype=object)
    try:
        with _zipfile.ZipFile(path) as archive:
            sheets, strings = _xlsx_workbook(archive)
            sheet = _choose_sheet(path, [name for name, _ in sheets], sheet)
            rows = _xlsx_rows(archive.read(dict(sheets)[sheet]), strings)
    except (_zipfile.BadZipFile, KeyError, IndexError, _ElementTree.ParseError) as e:
        raise ValueError(f"{path}: not a readable .xlsx file ({type(e).__name__}: {e}); "
                         f"save it again from Excel (without password), or as .csv") from None
    return sheet, _rows_to_table(rows)


def read_stack(path, sheet, loader):
    """
    Read one stack: a sheet of an Excel file (sheet None: the file must have only one), or a
    .csv file. Returns a list of XrrSample for that loader. Raises ValueError with every
    unreadable row.
    """
    if path.lower().endswith(".csv"):
        import pandas as pd
        table = pd.read_csv(path, dtype=object)
        source = path
    else:
        sheet, table = read_excel_sheet(path, sheet)
        source = f"{path}:{sheet}"
    table.columns = [str(c).strip() for c in table.columns]
    missing = [c for c in XRR_REQUIRED_COLUMNS if c not in table.columns]
    if missing:
        raise ValueError(f"{source}: missing column(s) {missing}; columns found: {list(table.columns)}")

    samples = []
    errors = []
    for index, row in table.iterrows():
        row_number = index + 2  # spreadsheet row, after the column names
        if all(_is_empty(row[c]) for c in XRR_REQUIRED_COLUMNS):
            continue  # blank row
        if index == 0 and not _is_number(row["slot"]):
            continue  # description of the columns
        try:
            empty = [c for c in XRR_REQUIRED_COLUMNS if _is_empty(row[c])]
            if empty:
                raise ValueError(f"empty {', '.join(empty)}")

            def optional(column):
                return row[column] if column in table.columns else None
            samples.append(XrrSample(
                loader=loader,
                source=source,
                row_number=row_number,
                slot=_as_int(row["slot"]),
                sheet_name=_as_name(row["name"]),
                thickness_mm=float(row["thickness_mm"]),
                length_mm=(XRR_DEFAULT_LENGTH_MM if _is_empty(optional("length_mm"))
                           else float(optional("length_mm"))),
                align=(XRR_DEFAULT_ALIGN if _is_empty(optional("align"))
                       else str(optional("align")).strip()),
                measure=(XRR_DEFAULT_MEASURE if _is_empty(optional("measure"))
                         else str(optional("measure")).strip()),
                extra={c: row[c] for c in table.columns
                       if c not in XRR_SHEET_COLUMNS and not _is_empty(row[c])},
            ))
        except Exception as e:
            errors.append(f"row {row_number}: {e}")
    if errors:
        raise ValueError(f"{source}:\n  " + "\n  ".join(errors))
    if not samples:
        raise ValueError(f"{source}: no sample")
    return samples


def read_stacks(stacks):
    """
    Read every stack of the mounting. Returns (samples sorted by loader and slot,
    {loader: source}, folder for the run log). Raises ValueError listing every problem.
    """
    mounting, log_folder = read_mounting(stacks)
    samples, sources, errors = [], {}, []
    for loader in sorted(mounting):
        path, sheet = mounting[loader]
        try:
            stack = read_stack(path, sheet, loader)
            samples += stack
            sources[loader] = stack[0].source
        except Exception as e:
            errors.append(f"loader {loader}: {e}")
    if errors:
        raise ValueError("stacks refused:\n  " + "\n  ".join(errors))
    return _sort_samples(samples), sources, log_folder


def _find_recipe(name):
    """Recipe function by name: in the BLISS session first, then in these macros."""
    if name == XRR_NO_RECIPE:
        return None
    try:
        from bliss import current_session
        env = current_session.env_dict
    except Exception:
        env = {}
    recipe = env.get(name, globals().get(name))
    if recipe is None:
        raise ValueError(f"recipe {name!r} is not defined in the session")
    if not callable(recipe):
        raise ValueError(f"recipe {name!r} is not a function")
    _recipe_takes_sample(recipe, name)
    return recipe


def _recipe_takes_sample(recipe, name="recipe"):
    """
    True if the recipe has one required argument (it gets the sample), False if all its
    arguments have defaults (called without any). More than one required: refused.
    """
    try:
        parameters = _inspect.signature(recipe).parameters.values()
    except (TypeError, ValueError):
        return True
    required = [p for p in parameters
                if p.default is p.empty and p.kind in (p.POSITIONAL_ONLY, p.POSITIONAL_OR_KEYWORD)]
    if len(required) > 1:
        raise ValueError(f"recipe {name!r} needs {len(required)} arguments "
                         f"({', '.join(p.name for p in required)}): it may take only the sample")
    return len(required) == 1


def _call_recipe(recipe, sample):
    if _recipe_takes_sample(recipe):
        return recipe(sample)
    return recipe()


def check_samples(samples, positions=None, session=True):
    """
    Check every stack before anything moves. Raises ValueError listing every problem.
    session: also check what the recipes of the sheets need in the session. A sample with an
    align recipe: the measurement group of the fast scans (check_fast_scan_counters, the
    default of the alignment) and the detector restart (XRR_DETECTOR_RESTART); with a measure
    recipe: the counters of XRR_MEASURE_COUNTERS.
    """
    errors = []
    names = {}
    for s in samples:
        where = f"{s.source} row {s.row_number} ({s.sheet_name})"
        if not _re.fullmatch(r"[A-Za-z0-9_\-]+", s.sheet_name):
            errors.append(f"{where}: name may only contain letters, digits, _ and -")
        if s.name in names:
            errors.append(f"{where}: name already used in row {names[s.name]}")
        names.setdefault(s.name, s.row_number)
        if s.loader not in XRR_KM_NUMBERS:
            errors.append(f"{where}: loader {s.loader}: the loader number is the kinematic "
                          f"mount, {XRR_KM_NUMBERS.start} to {XRR_KM_NUMBERS.stop - 1}")
        if s.slot < 1:
            errors.append(f"{where}: slot must be 1 or more")
        low, high = XRR_THICKNESS_RANGE_MM
        if not low <= s.thickness_mm <= high:
            errors.append(f"{where}: thickness {s.thickness_mm} mm outside {low}-{high} mm")
        if not 0 < s.length_mm <= 2 * XRR_KM_VXPI_FAR_END_MM:
            errors.append(f"{where}: length {s.length_mm} mm must be positive and at most "
                          f"{2 * XRR_KM_VXPI_FAR_END_MM} mm")
        for recipe_name in (s.align, s.measure):
            try:
                _find_recipe(recipe_name)
            except ValueError as e:
                errors.append(f"{where}: {e}")

    # slots: 1, 2, 3, ... with no gap and no repeat within each stack, so the vzpi
    # of each sample can be estimated from the thicknesses of the samples below it
    for loader in sorted({s.loader for s in samples}):
        stack = [s for s in samples if s.loader == loader]
        slots = sorted(s.slot for s in stack)
        if slots != list(range(1, len(slots) + 1)):
            errors.append(f"loader {loader} ({stack[0].source}): slots must be 1 to {len(slots)} "
                          f"with no gap or repeat, found {slots} (keep a row with align and "
                          f"measure 'none' for a sample not to measure)")

    if session and any(s.align != XRR_NO_RECIPE for s in samples):
        try:
            check_fast_scan_counters()
        except RuntimeError as e:
            errors.append(str(e))
        try:
            _session_object(XRR_DETECTOR_RESTART)
        except NameError as e:
            errors.append(f"{e}: it restarts the detector when it switches off "
                          f"(XRR_DETECTOR_RESTART)")
    if session and any(s.measure != XRR_NO_RECIPE for s in samples):
        try:
            measure_counters()
        except NameError as e:
            errors.append(f"XRR_MEASURE_COUNTERS {XRR_MEASURE_COUNTERS}: {e}")

    if positions is not None:
        profiles = getattr(positions, "_profile", None)
        if isinstance(profiles, dict) and XRR_POSITION_PROFILE not in profiles:
            errors.append(f"position database has no profile {XRR_POSITION_PROFILE!r} "
                          f"(define it with pdef)")

    if errors:
        raise ValueError("stacks refused:\n  " + "\n  ".join(errors))


def _sort_samples(samples):
    return sorted(samples, key=lambda s: (s.loader, s.slot))


def _estimated_vzpi(sample, samples, loaders, direction):
    """vzpi of the sample interface from the loader table and the thicknesses below it."""
    below = sorted((s for s in samples if s.loader == sample.loader and s.slot <= sample.slot),
                   key=lambda s: s.slot)
    vzpi = loaders[sample.loader]["vzpi"]
    for lower, upper in zip(below[:-1], below[1:]):
        vzpi += direction * (lower.thickness_mm + upper.thickness_mm) / 2
    return vzpi


def _print_plan(samples, sources, loaders, direction):
    print(GREEN(f"{len(samples)} sample(s) in {len(sources)} loader(s):"))
    for loader in sorted(sources):
        stack = [s for s in samples if s.loader == loader]
        height = sum(s.thickness_mm for s in stack)
        print(GREEN(f"\nloader {loader} <- {sources[loader]}: {len(stack)} samples, "
                    f"column {height:.3f} mm, vypi {loaders[loader]['vypi']:.3f} "
                    f"({loaders[loader]['source']})"))
        print(f"  {'slot':>4}  {'name in BLISS':<30} {'thick':>6} {'length':>6} {'vzpi est':>9} "
              f"{'vxpi est':>9}  align / measure")
        for s in stack:
            print(f"  {s.slot:>4}  {s.name:<30} {s.thickness_mm:>6.3f} {s.length_mm:>6.2f} "
                  f"{_estimated_vzpi(s, samples, loaders, direction):>9.3f} "
                  f"{sample_vxpi(s, loaders):>9.3f}  {s.align} / {s.measure}")


# ---------------------------------------------------------------------------
# The run
# ---------------------------------------------------------------------------

# Aligned positions for samplescope. save_xrr_position saves dials, in the order vxpi, vypi,
# vzpi: samplescope, which shows and moves user positions, cannot use them. run_sheet also
# writes the aligned USER positions of vypi, vzpi, vxpi into a database of their own, named
# after the position object: pos -> pos_aligned, tpos -> tpos_aligned. Test runs thus stay out
# of the real one, nothing more is written to the position database, and the database of a
# run is found again from the object it was run with. samplescope lists it (Select Database).
# Only vypi, vzpi, vxpi: their offsets are fixed (mid-range), while the bg1 user position is
# redefined for each sample. The dials in the position database stay the reference:
# update_aligned_positions rewrites the aligned database from them.
_ALIGNED_SUFFIX = "_aligned"
_ALIGNED_PROFILE = "xrr_aligned"
_ALIGNED_MOTORS = ("vypi", "vzpi", "vxpi")   # samplescope x, y, z on gmt


def _default_positions(positions=None):
    """positions, else the session's pos."""
    if positions is not None:
        return positions
    try:
        positions = _session_object("pos")
    except NameError:
        positions = None
    if positions is None:
        raise ValueError("no position database: pass positions=<mempositions object>")
    return positions


def _positions_name(positions):
    """Name of a mempositions object in the session (pos, tpos...), else its database name."""
    for namespace in (_session_env(), globals()):
        for key, value in list(namespace.items()):
            if value is positions and not key.startswith("_"):
                return key
    return str(getattr(positions, "dbname", "positions"))


def _aligned_database_name(positions):
    return _positions_name(positions) + _ALIGNED_SUFFIX


def _aligned_position_name(position_name):
    """Name in the aligned database: without "_dial" (gpos would take user values as dials)."""
    return position_name.replace("_dial", "")


def _aligned_database(positions):
    """
    The mempositions object of the aligned positions of `positions` (<name>_aligned), with its
    own profile database of the same name holding the profile _ALIGNED_PROFILE.
    """
    name = _aligned_database_name(positions)
    database = type(positions)(dbname=name, dbprofilename=name)
    motors = list(_ALIGNED_MOTORS)
    if database._profile.get(_ALIGNED_PROFILE) != motors:
        if _ALIGNED_PROFILE in database._profile:
            database.pdel(_ALIGNED_PROFILE)    # positions kept (no purge)
        database.pdef(_ALIGNED_PROFILE, *[_session_object(m) for m in motors])
        if database._profile.get(_ALIGNED_PROFILE) != motors:
            raise RuntimeError(f"{name}: profile {_ALIGNED_PROFILE} could not be defined "
                               f"with {', '.join(motors)}")
    return database


def _save_aligned_position(database, position_name, user_positions):
    """Save {motor: user position} of _ALIGNED_MOTORS; an existing position is overwritten."""
    database.wpos(_aligned_position_name(position_name),
                  [float(user_positions[m]) for m in _ALIGNED_MOTORS],
                  _ALIGNED_PROFILE, ask=False)


def update_aligned_positions(positions=None, names=None):
    """
    Write the aligned positions saved in `positions` (default: the session's pos) into its
    aligned database (pos -> pos_aligned, tpos -> tpos_aligned), as user vypi, vzpi, vxpi
    computed from the saved dials with the current offsets, with their alignment date.
    For alignments made before run_sheet kept this database, or to rewrite it if it was
    changed (e.g. saved over from samplescope) or if an offset was redefined.
    names: sample names or patterns, with or without "_dial" (e.g. ["L01_*"]); default all
           the positions saved by the alignment (profile xyz_bg1_the).
    Other positions of the aligned database are kept. Returns {name: {motor: user position}}.
    """
    positions = _default_positions(positions)
    positions._syncread()
    if isinstance(names, str):
        names = [names]
    patterns = [_aligned_position_name(n) for n in names] if names else None
    found = {}
    for key, entry in positions._mposbase.items():
        if "_dial" not in key or entry.get("profile") != XRR_POSITION_PROFILE:
            continue
        name = _aligned_position_name(key)
        if patterns and not any(_fnmatch.fnmatchcase(name, p) for p in patterns):
            continue
        dials = dict(zip(entry.get("motlist", []), entry.get("motpos", [])))
        missing = [m for m in _ALIGNED_MOTORS if m not in dials]
        if missing:
            print(ORANGE(f"{key}: no {', '.join(missing)}, not written"))
            continue
        user = {m: float(_session_object(m).dial2user(dials[m])) for m in _ALIGNED_MOTORS}
        found[name] = (user, entry.get("date"))
    target = _aligned_database_name(positions)
    if not found:
        print(ORANGE(f"no aligned position in {_positions_name(positions)}"
                     + (f" matching {names}" if names else "") + f": {target} not changed"))
        return {}
    database = _aligned_database(positions)
    for name, (user, _) in sorted(found.items()):
        _save_aligned_position(database, name, user)
    # wpos dates them now: give them back their alignment date
    database._syncread()
    for name, (_, date) in found.items():
        if date and name in database._mposbase:
            database._mposbase[name]["date"] = date
    database._syncwrite()
    print(GREEN(f"{len(found)} aligned position(s) written to {target} (user "
                f"{', '.join(_ALIGNED_MOTORS)}): in samplescope, Select Database > {target}"))
    return {name: user for name, (user, _) in sorted(found.items())}


def _aligned_positions():
    """User positions of vxpi, vypi, vzpi (what the run moves and compares; user and dial
    differ for vypi and vzpi) and their dials, plus the bg1 dial (bg1 user is reset to 0
    per sample, so only its dial can be compared between samples)."""
    return {"vxpi": vxpi.position, "vypi": vypi.position, "vzpi": vzpi.position,
            "vxpi_dial": vxpi.dial, "vypi_dial": vypi.dial, "vzpi_dial": vzpi.dial,
            "bg1_dial": bg1.dial}


def _dataset_folder():
    try:
        from bliss import current_session
        return current_session.scan_saving.root_path
    except Exception:
        return ""


_XRR_LOG_FIELDS = ("name", "sheet_name", "source", "loader", "slot", "status", "error", "start", "align_s", "measure_s",
                   "vxpi", "vypi", "vzpi", "vxpi_dial", "vypi_dial", "vzpi_dial", "bg1_dial",
                   "vzpi_step", "vzpi_step_expected",
                   "vxpi_change", "bg1_change", "position_name", "dataset", "recipe_results")


def _write_log_row(log_path, row):
    """Append a row to the CSV log (header first in a new file); row None: header only."""
    new_file = not _os.path.exists(log_path)
    with open(log_path, "a", newline="") as f:
        writer = _csv.DictWriter(f, fieldnames=_XRR_LOG_FIELDS, extrasaction="ignore")
        if new_file:
            writer.writeheader()
        if row is not None:
            writer.writerow({k: row.get(k, "") for k in _XRR_LOG_FIELDS})


def _go_to_start(sample, samples, loaders, direction, current_vypi):
    """Move to the best estimate of the sample interface. Returns the vypi target."""
    target_vypi = loaders[sample.loader]["vypi"]
    estimated_vzpi = _estimated_vzpi(sample, samples, loaders, direction)
    if sample.previous is not None:
        # last sample of this loader aligned in this run (not always the slot just
        # below, if one failed): start from it, stepping by the thicknesses in between
        # vxpi: aligned vxpi of that sample, shifted by the difference of the centres
        # (all samples of a loader share the same far end)
        target_vzpi = sample.previous["vzpi"] + estimated_vzpi - sample.previous["estimated_vzpi"]
        target_vxpi = sample.previous["vxpi"] + sample_vxpi(sample, loaders) - sample.previous["estimated_vxpi"]
    else:
        target_vzpi = estimated_vzpi
        target_vxpi = sample_vxpi(sample, loaders)
    if current_vypi is None or abs(current_vypi - target_vypi) > 1e-3:
        print(GREEN(f"going to loader {sample.loader}: vypi {target_vypi:.3f}"))
    # user positions (loader table and previous sample are user positions). bg1: the
    # horizontal of the previous aligned sample (its saved dial), the best starting point
    # within a stack, set as user 0. A sample that failed in between may have redefined the
    # bg1 user offset: it is not used.
    if sample.previous is not None:
        target_bg1 = bg1.dial2user(sample.previous["bg1_dial"])
    else:
        target_bg1 = 0
    umv(vypi, target_vypi, vzpi, target_vzpi, vxpi, target_vxpi, bg1, target_bg1)
    if sample.previous is not None:
        bg1.position = 0
    return target_vypi


def run_sheet(stacks, loader_file=None, positions=None, dry_run=False, only=None, log=None):
    """
    Align and measure every sample of the mounted stacks, in loader then slot order.

    stacks:       {loader number: "file" or "file:sheet"}, or a YAML file with the same
                  content (see the module docstring)
    loader_file:  loader positions (mempositions YAML, see the module docstring), default
                  XRR_DEFAULT_LOADER_FILE; loaders missing from it use the km table
    positions:    mempositions object where the aligned positions are saved as <name>_dial
                  (default: the session's `pos`); existing positions are overwritten. The
                  user vypi, vzpi, vxpi also go to a database named after it (pos ->
                  pos_aligned, tpos -> tpos_aligned), which samplescope can display (see
                  update_aligned_positions)
    dry_run:      check everything and print the plan, move nothing
    only:         list of BLISS sample names (L01_...) to run, the others are skipped
    log:          run log (CSV), default: xrr_run_<date>.csv next to the mounting file
                  (or the first stack file)
    """
    positions = _default_positions(positions)

    samples, sources, log_folder = read_stacks(stacks)
    check_samples(samples, positions)
    loaders, direction = loader_table(samples, loader_file)
    if only is not None:
        unknown = [n for n in only if n not in {s.name for s in samples}]
        if unknown:
            raise ValueError(f"only: unknown sample name(s) {unknown} (use the BLISS names, L01_...)")
    _print_plan(samples, sources, loaders, direction)
    aligned_name = _aligned_database_name(positions)
    print(f"\naligned positions: dials in {_positions_name(positions)} (<name>_dial), user "
          f"{', '.join(_ALIGNED_MOTORS)} in {aligned_name} (samplescope)")
    if dry_run:
        folder = _os.path.dirname(_os.path.abspath(log)) if log else log_folder
        if not _os.access(folder or ".", _os.W_OK):
            print(ORANGE(f"the run log cannot be written in {folder}: give log=<writable file>"))
        print(GREEN("\ndry run: stacks accepted, nothing moved"))
        return

    if log is None:
        stamp = _datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
        log = _os.path.join(log_folder, f"xrr_run_{stamp}.csv")
    # create the log now: an unwritable folder stops the run before anything moves
    try:
        _write_log_row(log, None)
    except OSError as e:
        raise OSError(f"cannot write the run log {log} ({e}): give log=<writable file>") from None
    print(GREEN(f"run log: {log}"))

    previous_by_loader = {}  # loader -> last aligned sample of this loader (see XrrSample)
    current_vypi = None
    aligned_database = None  # opened at the first aligned sample
    aligned_saved = 0
    summary = {"ok": [], "failed": [], "skipped": []}

    for sample in samples:
        if only is not None and sample.name not in only:
            summary["skipped"].append(sample.name)
            continue

        sample.previous = previous_by_loader.get(sample.loader)
        sample.first_in_loader = sample.previous is None
        row = {"name": sample.name, "sheet_name": sample.sheet_name, "source": sample.source,
               "loader": sample.loader, "slot": sample.slot,
               "start": _datetime.datetime.now().isoformat(timespec="seconds")}
        print(GREEN(f"\n=== {sample.name}: loader {sample.loader}, slot {sample.slot} ==="))

        try:
            current_vypi = _go_to_start(sample, samples, loaders, direction, current_vypi)
            newsample(sample.name)

            align_recipe = _find_recipe(sample.align)
            if align_recipe is not None:
                newdataset("alignment")
                t0 = _time.time()
                result = _call_recipe(align_recipe, sample)
                row["align_s"] = round(_time.time() - t0)
                if isinstance(result, dict):
                    sample.results.update(result)

                # moves bg1 to 0 and saves the dials; overwrites without asking (a question
                # at the keyboard would block an unattended run)
                save_xrr_position(positions, sample.name, ask=False)
                row["position_name"] = _dial_position_name(sample.name)
                aligned = _aligned_positions()
                row.update({k: round(v, 5) for k, v in aligned.items()})
                # user positions for samplescope: a failure here does not stop the sample
                # (the dials above are the reference, update_aligned_positions rewrites them)
                try:
                    if aligned_database is None:
                        aligned_database = _aligned_database(positions)
                    _save_aligned_position(aligned_database, sample.name, aligned)
                    aligned_saved += 1
                except Exception as e:
                    print(ORANGE(f"{sample.name}: not saved in {aligned_name} "
                                 f"({type(e).__name__}: {e})"))
                if sample.previous is not None:
                    # sanity checks within a stack: logged, and printed if suspicious
                    row["vzpi_step"] = round(aligned["vzpi"] - sample.previous["vzpi"], 4)
                    row["vzpi_step_expected"] = round(
                        _estimated_vzpi(sample, samples, loaders, direction)
                        - sample.previous["estimated_vzpi"], 4)
                    row["vxpi_change"] = round(aligned["vxpi"] - sample.previous["vxpi"], 4)
                    row["bg1_change"] = round(aligned["bg1_dial"] - sample.previous["bg1_dial"], 4)
                    if abs(row["vzpi_step"] - row["vzpi_step_expected"]) > 0.2 * sample.thickness_mm:
                        print(ORANGE(f"vzpi step {row['vzpi_step']} mm, expected about "
                                     f"{row['vzpi_step_expected']} mm"))
                previous_by_loader[sample.loader] = dict(
                    aligned, name=sample.name, slot=sample.slot, thickness_mm=sample.thickness_mm,
                    estimated_vzpi=_estimated_vzpi(sample, samples, loaders, direction),
                    estimated_vxpi=sample_vxpi(sample, loaders))

            measure_recipe = _find_recipe(sample.measure)
            if measure_recipe is not None:
                newdataset("measurement")
                row["dataset"] = _dataset_folder()
                t0 = _time.time()
                result = _call_recipe(measure_recipe, sample)
                row["measure_s"] = round(_time.time() - t0)
                if isinstance(result, dict):
                    sample.results.update(result)

            row["status"] = "ok"
            summary["ok"].append(sample.name)

        except Exception as e:
            _traceback.print_exc()
            row["status"] = "failed"
            row["error"] = f"{type(e).__name__}: {e}"
            summary["failed"].append(sample.name)
            print(RED(f"{sample.name} FAILED ({row['error']}): going on with the next sample"))
            try:
                elog_print(f"XRR run: {sample.name} failed: {row['error']}")
            except Exception:
                pass
            try:
                filters.auto()
            except Exception:
                pass
        except BaseException:
            # Ctrl-C or a scan abort: the run stops (this sample is not logged), attenuators
            # back to automatic as after a failure
            try:
                filters.auto()
            except Exception:
                pass
            raise

        row["recipe_results"] = repr(sample.results) if sample.results else ""
        try:
            _write_log_row(log, row)
        except OSError as e:
            print(RED(f"could not write the run log {log}: {e}"))

    print(GREEN(f"\nrun finished: {len(summary['ok'])} ok, {len(summary['failed'])} failed, "
                f"{len(summary['skipped'])} skipped (log: {log})"))
    if aligned_saved:
        print(f"aligned positions in samplescope: Select Database > {aligned_name}")
    if summary["failed"]:
        print(RED(f"failed: {summary['failed']}"))
        print(f"rerun them with: run_sheet({stacks!r}, {loader_file!r}, only={summary['failed']!r})")
    return summary
