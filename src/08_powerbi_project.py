"""Write the Power BI project (PBIP) for the NYC 311 dashboard.

Creates powerbi/NYC311.pbip with a semantic model (model.bim: Power Query sources, relationships, DAX
measures) and a two-page report (report.json). Open the .pbip in Power BI Desktop, set the DataFolder
parameter to this repo's folder if it differs, and refresh.
"""
import json
import os
import uuid

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(REPO, "powerbi")
NAME = "NYC311"
DATA_FOLDER = REPO.rstrip("\\/") + "\\"

BLUE = "#257DE0"
ORANGE = "#E8833A"
QUINT_COLOURS = ["#84B9F3", "#519CED", "#257DE0", "#1B64BE", "#0E3D7E"]
QUINT_LABELS = ["Q1 lowest income", "Q2", "Q3", "Q4", "Q5 highest income"]


# ---------------------------------------------------------------- semantic model
def csv_source(rel_path, types, extra_steps=""):
    type_list = ", ".join("{\"%s\", %s}" % (c, t) for c, t in types)
    lines = [
        "let",
        f"    Source = Csv.Document(File.Contents(DataFolder & \"{rel_path}\"), [Delimiter = \",\", Encoding = 65001, QuoteStyle = QuoteStyle.Csv]),",
        "    Promoted = Table.PromoteHeaders(Source, [PromoteAllScalars = true]),",
        f"    Typed = Table.TransformColumnTypes(Promoted, {{{type_list}}}, \"en-US\")" + ("," if extra_steps else ""),
    ]
    if extra_steps:
        lines += extra_steps.rstrip().split("\n")
        lines.append("in")
        lines.append("    Result")
    else:
        lines.append("in")
        lines.append("    Typed")
    return lines


def col(name, dtype, fmt=None, summarize="none", hidden=False, sort_by=None, source=None):
    c = {"name": name, "dataType": dtype, "sourceColumn": source or name, "summarizeBy": summarize,
         "lineageTag": str(uuid.uuid5(uuid.NAMESPACE_URL, "col/" + name))}
    if fmt:
        c["formatString"] = fmt
    if hidden:
        c["isHidden"] = True
    if sort_by:
        c["sortByColumn"] = sort_by
    return c


def measure(name, expr, fmt, folder=None, desc=None):
    m = {"name": name, "expression": expr, "formatString": fmt,
         "lineageTag": str(uuid.uuid5(uuid.NAMESPACE_URL, "measure/" + name))}
    if folder:
        m["displayFolder"] = folder
    if desc:
        m["description"] = desc
    return m


QUINT_LABEL_M = (
    "if [income_quintile] = 1 then \"Q1 lowest income\" else if [income_quintile] = 5 then \"Q5 highest income\" "
    "else \"Q\" & Text.From([income_quintile])"
)

weekly = {
    "name": "Weekly",
    "description": "Requests per year x ISO week x borough x category (bi/e01_weekly_cube.csv). Still-open requests count as not closed.",
    "columns": [
        col("year", "int64"),
        col("week_start", "dateTime", fmt="d mmm yyyy"),
        col("borough", "string", hidden=True),
        col("category", "string"),
        col("request_count", "int64", fmt="#,0", hidden=True, source="requests"),
        col("closed_24h", "int64", fmt="#,0", hidden=True),
        col("closed_7d", "int64", fmt="#,0", hidden=True),
        col("still_open", "int64", fmt="#,0", hidden=True),
        col("bad_close_dates", "int64", fmt="#,0", hidden=True),
        col("full_week", "boolean", hidden=True),
    ],
    "partitions": [{
        "name": "Weekly",
        "mode": "import",
        "source": {"type": "m", "expression": csv_source(
            "bi\\e01_weekly_cube.csv",
            [("year", "Int64.Type"), ("week_start", "type date"), ("borough", "type text"), ("category", "type text"),
             ("requests", "Int64.Type"), ("closed_24h", "Int64.Type"), ("closed_7d", "Int64.Type"),
             ("still_open", "Int64.Type"), ("bad_close_dates", "Int64.Type")],
            "    FirstWeek = List.Min(Typed[week_start]),\n"
            "    LastWeek = List.Max(Typed[week_start]),\n"
            "    Result = Table.AddColumn(Typed, \"full_week\", each [week_start] <> FirstWeek and [week_start] <> LastWeek, type logical)",
        )},
    }],
    "measures": [
        measure("Requests", "SUM ( Weekly[request_count] )", "#,0", desc="Number of 311 service requests."),
        measure("Closed in 24 h %", "DIVIDE ( SUM ( Weekly[closed_24h] ), [Requests] )", "0.0%",
                desc="Share closed within 24 hours. Still-open requests count as not closed."),
        measure("Closed in 7 days %", "DIVIDE ( SUM ( Weekly[closed_7d] ), [Requests] )", "0.0%"),
        measure("Still open %", "DIVIDE ( SUM ( Weekly[still_open] ), [Requests] )", "0.0%"),
        measure("Years selected", "DISTINCTCOUNT ( Weekly[year] )", "0"),
        measure("Requests (full weeks)",
                "CALCULATE ( [Requests], KEEPFILTERS ( Weekly[full_week] = TRUE () ) )", "#,0",
                desc="Leaves out the partial first and last weeks of the period."),
        measure("Requests per 1,000 residents a year",
                "VAR pop = SUM ( Borough[population_2020] )\n"
                "RETURN DIVIDE ( [Requests], pop ) * 1000 / [Years selected]",
                "#,0.0", desc="Requests divided by 2020 Census population, per year selected."),
    ],
}

borough = {
    "name": "Borough",
    "columns": [
        col("borough", "string", hidden=True),
        col("Borough name", "string", sort_by="sort_order"),
        col("population_2020", "int64", fmt="#,0", hidden=True),
        col("sort_order", "int64", hidden=True),
    ],
    "partitions": [{
        "name": "Borough",
        "mode": "import",
        "source": {"type": "m", "expression": csv_source(
            "bi\\e04_dim_borough.csv",
            [("borough", "type text"), ("borough_name", "type text"), ("population_2020", "Int64.Type")],
            "    WithUnspecified = Table.InsertRows(Typed, Table.RowCount(Typed), {[borough = \"UNSPECIFIED\", borough_name = \"Unspecified\", population_2020 = null]}),\n"
            "    Renamed = Table.RenameColumns(WithUnspecified, {{\"borough_name\", \"Borough name\"}}),\n"
            "    Result = Table.AddIndexColumn(Renamed, \"sort_order\", 1, 1, Int64.Type)",
        )},
    }],
}

income = {
    "name": "Income group",
    "description": "Closure rates by ZIP income quintile, raw and adjusted to the citywide complaint mix (outputs/a09_equity_resolution.csv).",
    "columns": [
        col("income_quintile", "int64", hidden=True),
        col("Income group", "string", sort_by="income_quintile"),
        col("requests", "int64", fmt="#,0", hidden=True),
        col("raw_pct_closed_24h", "double", hidden=True),
        col("mix_adjusted_pct_closed_24h", "double", hidden=True),
        col("raw_pct_closed_7d", "double", hidden=True),
        col("mix_adjusted_pct_closed_7d", "double", hidden=True),
        col("closed_only_median_hours", "double", hidden=True),
    ],
    "partitions": [{
        "name": "Income group",
        "mode": "import",
        "source": {"type": "m", "expression": csv_source(
            "outputs\\a09_equity_resolution.csv",
            [("income_quintile", "Int64.Type"), ("requests", "Int64.Type"), ("closed_only_median_hours", "type number"),
             ("raw_pct_closed_24h", "type number"), ("mix_adjusted_pct_closed_24h", "type number"),
             ("raw_pct_closed_7d", "type number"), ("mix_adjusted_pct_closed_7d", "type number")],
            "    Kept = Table.SelectColumns(Typed, {\"income_quintile\", \"requests\", \"closed_only_median_hours\", \"raw_pct_closed_24h\", \"mix_adjusted_pct_closed_24h\", \"raw_pct_closed_7d\", \"mix_adjusted_pct_closed_7d\"}),\n"
            f"    Result = Table.AddColumn(Kept, \"Income group\", each {QUINT_LABEL_M}, type text)",
        )},
    }],
    "measures": [
        measure("Raw share", "DIVIDE ( SUMX ( 'Income group', 'Income group'[raw_pct_closed_24h] * 'Income group'[requests] ), SUM ( 'Income group'[requests] ) ) / 100",
                "0.0%", desc="Share closed within 24 hours, as filed."),
        measure("Share adjusted for complaint mix", "AVERAGE ( 'Income group'[mix_adjusted_pct_closed_24h] ) / 100",
                "0.0%", desc="Share closed within 24 hours if every income group had the citywide mix of 138 complaint types (direct standardisation). Read per group."),
        measure("Median hours to close (closed only)", "AVERAGE ( 'Income group'[closed_only_median_hours] )", "0.0"),
    ],
}

survival = {
    "name": "Time to close",
    "description": "Kaplan-Meier share of requests still open by hour, all categories (outputs/a15_km_time_to_close.csv).",
    "columns": [
        col("income_quintile", "int64", hidden=True),
        col("Income group", "string", sort_by="income_quintile"),
        col("Hours since opened", "int64", fmt="0"),
        col("share_still_open", "double", hidden=True),
    ],
    "partitions": [{
        "name": "Time to close",
        "mode": "import",
        "source": {"type": "m", "expression": csv_source(
            "outputs\\a15_km_time_to_close.csv",
            [("income_quintile", "Int64.Type"), ("category", "type text"), ("hours", "Int64.Type"), ("share_still_open", "type number")],
            "    AllCategories = Table.SelectRows(Typed, each [category] = \"All\"),\n"
            "    Kept = Table.SelectColumns(AllCategories, {\"income_quintile\", \"hours\", \"share_still_open\"}),\n"
            "    Renamed = Table.RenameColumns(Kept, {{\"hours\", \"Hours since opened\"}}),\n"
            f"    Result = Table.AddColumn(Renamed, \"Income group\", each {QUINT_LABEL_M}, type text)",
        )},
    }],
    "measures": [
        measure("Still open", "AVERAGE ( 'Time to close'[share_still_open] )", "0%",
                desc="Kaplan-Meier estimate of the share still open."),
    ],
}

model = {
    "name": NAME,
    "compatibilityLevel": 1567,
    "model": {
        "culture": "en-US",
        "dataAccessOptions": {"legacyRedirects": True, "returnErrorValuesAsNull": True},
        "defaultPowerBIDataSourceVersion": "powerBI_V3",
        "sourceQueryCulture": "en-US",
        "tables": [weekly, borough, income, survival],
        "relationships": [{
            "name": str(uuid.uuid5(uuid.NAMESPACE_URL, "rel/weekly-borough")),
            "fromTable": "Weekly", "fromColumn": "borough",
            "toTable": "Borough", "toColumn": "borough",
        }],
        "expressions": [{
            "name": "DataFolder",
            "kind": "m",
            "expression": f"\"{DATA_FOLDER}\" meta [IsParameterQuery = true, Type = \"Text\", IsParameterQueryRequired = true]",
            "annotations": [{"name": "PBI_ResultType", "value": "Text"}],
        }],
        "annotations": [
            {"name": "__PBI_TimeIntelligenceEnabled", "value": "0"},
            {"name": "PBI_QueryOrder", "value": json.dumps(["DataFolder", "Weekly", "Borough", "Income group", "Time to close"])},
            {"name": "PBIDesktopVersion", "value": "2.148.1226.0"},
        ],
    },
}


# ---------------------------------------------------------------- report helpers
def lit(v):
    return {"expr": {"Literal": {"Value": v}}}


def s(v):
    return lit("'" + v + "'")


def colour(hex_):
    return {"solid": {"color": s(hex_)}}


class Q:
    """Builds a prototypeQuery plus projections for one visual."""

    def __init__(self):
        self.froms = {}
        self.select = []
        self.order = []

    def _alias(self, entity):
        if entity not in self.froms:
            self.froms[entity] = "t%d" % len(self.froms)
        return self.froms[entity]

    def field(self, entity, prop, kind="Column"):
        a = self._alias(entity)
        ref = f"{entity}.{prop}"
        expr = {kind: {"Expression": {"SourceRef": {"Source": a}}, "Property": prop}}
        if not any(x["Name"] == ref for x in self.select):
            self.select.append(dict(expr, Name=ref))
        return ref, expr

    def order_by(self, expr, descending=True):
        self.order.append({"Direction": 2 if descending else 1, "Expression": expr})

    def query(self):
        q = {"Version": 2,
             "From": [{"Name": a, "Entity": e, "Type": 0} for e, a in self.froms.items()],
             "Select": self.select}
        if self.order:
            q["OrderBy"] = self.order
        return q


def title_objs(text, size=12):
    return {
        "title": [{"properties": {"show": lit("true"), "text": s(text), "fontSize": lit(f"{size}D"),
                                  "fontColor": colour("#252423")}}],
    }


visual_count = [0]


def container(x, y, w, h, visual):
    visual_count[0] += 1
    name = "v%02d" % visual_count[0]
    cfg = {"name": name,
           "layouts": [{"id": 0, "position": {"x": x, "y": y, "z": visual_count[0] * 1000, "width": w, "height": h}}],
           "singleVisual": visual}
    return {"x": x, "y": y, "z": visual_count[0] * 1000, "width": w, "height": h,
            "config": json.dumps(cfg), "filters": "[]"}


def textbox(x, y, w, h, runs):
    paragraphs = []
    for para in runs:
        paragraphs.append({"textRuns": [{"value": t, "textStyle": st} for t, st in para]})
    vis = {"visualType": "textbox", "drillFilterOtherVisuals": True,
           "objects": {"general": [{"properties": {"paragraphs": paragraphs}}]}}
    return container(x, y, w, h, vis)


def slicer(x, y, w, h, entity, prop, title):
    q = Q()
    ref, _ = q.field(entity, prop)
    vis = {"visualType": "slicer",
           "projections": {"Values": [{"queryRef": ref, "active": True}]},
           "prototypeQuery": q.query(),
           "drillFilterOtherVisuals": True,
           "objects": {"data": [{"properties": {"mode": s("Dropdown")}}],
                       "header": [{"properties": {"text": s(title), "fontColor": colour("#252423")}}],
                       "selection": [{"properties": {"selectAllCheckboxEnabled": lit("true")}}]}}
    return container(x, y, w, h, vis)


def card(x, y, w, h, measure_name, label):
    q = Q()
    ref, _ = q.field("Weekly", measure_name, "Measure")
    vis = {"visualType": "card",
           "projections": {"Values": [{"queryRef": ref}]},
           "prototypeQuery": q.query(),
           "drillFilterOtherVisuals": True,
           "objects": {"labels": [{"properties": {"fontSize": lit("24D"), "color": colour("#0E3D7E"),
                                                  "labelDisplayUnits": lit("1D")}}],
                       "categoryLabels": [{"properties": {"show": lit("false")}}]},
           "vcObjects": dict(title_objs(label, 11),
                             background=[{"properties": {"show": lit("true"), "color": colour("#F3F7FC")}}])}
    return container(x, y, w, h, vis)


def bar_or_column(x, y, w, h, vtype, entity_cat, cat, measures, title, sort_measure=None, colours=None,
                  legend=False, labels=True):
    q = Q()
    cref, _ = q.field(entity_cat, cat)
    yrefs = []
    for ent, m in measures:
        r, e = q.field(ent, m, "Measure")
        yrefs.append(r)
        if sort_measure == m:
            q.order_by(e, True)
    objects = {"labels": [{"properties": {"show": lit("true" if labels else "false"), "labelPrecision": lit("1L")}}],
               "legend": [{"properties": {"show": lit("true" if legend else "false"), "position": s("Top")}}],
               "valueAxis": [{"properties": {"gridlineColor": colour("#E7E7E7")}}]}
    if colours:
        objects["dataPoint"] = [
            {"properties": {"fill": colour(c)}, "selector": {"metadata": r}} for r, c in zip(yrefs, colours)
        ]
    vis = {"visualType": vtype,
           "projections": {"Category": [{"queryRef": cref, "active": True}], "Y": [{"queryRef": r} for r in yrefs]},
           "prototypeQuery": q.query(),
           "drillFilterOtherVisuals": True,
           "objects": objects,
           "vcObjects": title_objs(title)}
    return container(x, y, w, h, vis)


def line(x, y, w, h, entity, xcol, ent_m, m, title, series=None, series_colours=None, ytitle=None, xtitle=True):
    q = Q()
    xref, _ = q.field(entity, xcol)
    yref, _ = q.field(ent_m, m, "Measure")
    proj = {"Category": [{"queryRef": xref, "active": True}], "Y": [{"queryRef": yref}]}
    objects = {"categoryAxis": [{"properties": {"axisType": s("Scalar"),
                                                "showAxisTitle": lit("true" if xtitle else "false")}}],
               "valueAxis": [{"properties": {"start": lit("0D"), "gridlineColor": colour("#E7E7E7"),
                                             "showAxisTitle": lit("true" if ytitle else "false")}}],
               "lineStyles": [{"properties": {"strokeWidth": lit("2L")}}]}
    if series:
        sref, sexpr = q.field(entity, series)
        proj["Series"] = [{"queryRef": sref}]
        objects["legend"] = [{"properties": {"show": lit("true"), "position": s("Right")}}]
        objects["dataPoint"] = [
            {"properties": {"fill": colour(c)},
             "selector": {"data": [{"scopeId": {"Comparison": {
                 "ComparisonKind": 0,
                 "Left": {"Column": {"Expression": {"SourceRef": {"Entity": entity}}, "Property": series}},
                 "Right": {"Literal": {"Value": "'" + lab + "'"}}}}}]}}
            for lab, c in zip(QUINT_LABELS, series_colours)
        ]
    else:
        objects["dataPoint"] = [{"properties": {"fill": colour(BLUE)}}]
    vis = {"visualType": "lineChart", "projections": proj, "prototypeQuery": q.query(),
           "drillFilterOtherVisuals": True, "objects": objects, "vcObjects": title_objs(title)}
    return container(x, y, w, h, vis)


H1 = {"fontSize": "20pt", "fontWeight": "bold", "color": "#252423"}
SUB = {"fontSize": "11pt", "color": "#605E5C"}
BODY = {"fontSize": "12pt", "color": "#252423"}
BOLD = {"fontSize": "12pt", "color": "#252423", "fontWeight": "bold"}

# ---------------------------------------------------------------- page 1: overview
p1 = [
    textbox(20, 6, 1240, 72, [[("NYC 311 Service Requests, 2023-2024", H1)],
                              [("6.7 million requests from NYC Open Data. The filters apply to every chart on this page.", SUB)]]),
    slicer(20, 84, 300, 56, "Weekly", "year", "Year"),
    slicer(340, 84, 300, 56, "Borough", "Borough name", "Borough"),
    slicer(660, 84, 300, 56, "Weekly", "category", "Category"),
    card(20, 150, 300, 88, "Requests", "Requests"),
    card(340, 150, 300, 88, "Closed in 24 h %", "Closed within 24 hours"),
    card(660, 150, 300, 88, "Closed in 7 days %", "Closed within 7 days"),
    card(980, 150, 280, 88, "Still open %", "Still open"),
    line(20, 250, 1240, 210, "Weekly", "week_start", "Weekly", "Requests (full weeks)",
         "Weekly requests (partial first and last weeks left out)", xtitle=False),
    bar_or_column(20, 470, 640, 310, "clusteredBarChart", "Weekly", "category", [("Weekly", "Requests")],
                  "Requests by category", sort_measure="Requests", colours=[BLUE]),
    bar_or_column(680, 470, 580, 310, "clusteredBarChart", "Borough", "Borough name",
                  [("Weekly", "Requests per 1,000 residents a year")],
                  "Requests per 1,000 residents a year, by borough", sort_measure="Requests per 1,000 residents a year",
                  colours=[BLUE]),
]

# ---------------------------------------------------------------- page 2: income and closing time
p2 = [
    textbox(20, 6, 1240, 72, [[("Do lower-income areas wait longer?", H1)],
                               [("ZIP codes grouped into income fifths by median household income (Census ACS 2018-2022).", SUB)]]),
    bar_or_column(20, 84, 620, 430, "clusteredColumnChart", "Income group", "Income group",
                  [("Income group", "Raw share"), ("Income group", "Share adjusted for complaint mix")],
                  "Closed within 24 hours: raw vs adjusted for complaint mix", colours=[BLUE, ORANGE], legend=True),
    line(660, 84, 600, 430, "Time to close", "Hours since opened", "Time to close", "Still open",
         "How long requests stay open (Kaplan-Meier, first 30 days)", series="Income group",
         series_colours=QUINT_COLOURS),
    textbox(20, 530, 1240, 250, [
        [("What it shows. ", BOLD),
         ("As filed, requests from the lowest-income fifth of ZIP codes were less likely to close within 24 hours "
          "(53.5%) than the highest-income fifth (58.0%). Lower-income areas file far more heat and hot-water "
          "complaints, which take longer. Giving every group the same citywide mix of 138 complaint types brings "
          "them to 58.5% and 58.6%: the gap comes from which complaints are filed, not from how the same complaint "
          "is handled.", BODY)],
        [("Notes. ", BOLD),
         ("Still-open requests count as not closed. The survival curve keeps open requests as censored instead of "
          "dropping them. Income is by area, not by the person who called, and this shows association, not cause. "
          "The filters on the first page do not apply to this page. Data: NYC Open Data 311 Service Requests; "
          "source code and SQL: github.com/RyanHui05/nyc311-sql-dashboard.", BODY)],
    ]),
]


def section(name, display, visuals, ordinal):
    return {"name": name, "displayName": display, "displayOption": 1, "width": 1280, "height": 800,
            "ordinal": ordinal, "filters": "[]", "config": "{}", "visualContainers": visuals}


THEME = {
    "name": "NYC311",
    "dataColors": [BLUE, ORANGE, "#1B64BE", "#84B9F3", "#0E3D7E", "#519CED", "#8C8C8C", "#B5B5B5"],
    "foreground": "#252423",
    "background": "#FFFFFF",
    "tableAccent": BLUE,
    "textClasses": {
        "label": {"fontFace": "Segoe UI", "color": "#252423", "fontSize": 10},
        "title": {"fontFace": "Segoe UI Semibold", "color": "#252423", "fontSize": 12},
    },
}

report_config = {
    "version": "5.59",
    "themeCollection": {"customTheme": {"name": "NYC311Theme.json", "version": "5.59", "type": 1}},
    "activeSectionIndex": 0,
    "linguisticSchemaSyncVersion": 0,
    "objects": {"outspacePane": [{"properties": {"expanded": lit("false")}}]},
}

report = {
    "config": json.dumps(report_config),
    "layoutOptimization": 0,
    "resourcePackages": [{"resourcePackage": {
        "name": "RegisteredResources", "type": 1, "disabled": False,
        "items": [{"type": 201, "path": "NYC311Theme.json", "name": "NYC311Theme.json"}]}}],
    "sections": [section("ReportSection1", "Overview", p1, 0),
                 section("ReportSection2", "Income and closing time", p2, 1)],
}


# ---------------------------------------------------------------- write files
def write(rel, obj, raw=False):
    path = os.path.join(OUT, rel)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(obj if raw else json.dumps(obj, indent=2, ensure_ascii=False))
    print("wrote", os.path.relpath(path, REPO))


write(f"{NAME}.pbip", {"version": "1.0", "artifacts": [{"report": {"path": f"{NAME}.Report"}}],
                       "settings": {"enableAutoRecovery": True}})
write(f"{NAME}.SemanticModel/definition.pbism", {"version": "1.0", "settings": {}})
write(f"{NAME}.SemanticModel/model.bim", model)
write(f"{NAME}.Report/definition.pbir", {"version": "1.0", "datasetReference": {
    "byPath": {"path": f"../{NAME}.SemanticModel"}, "byConnection": None}})
write(f"{NAME}.Report/report.json", report)
write(f"{NAME}.Report/StaticResources/RegisteredResources/NYC311Theme.json", THEME)
write(".gitignore", "**/.pbi/localSettings.json\n**/.pbi/cache.abf\n", raw=True)
