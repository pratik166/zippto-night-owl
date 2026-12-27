"""Build report/Zippto_Night_Owl_report.pdf and report/CFO_memo.pdf from outputs/."""
from pathlib import Path
import re
import pandas as pd
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, PageBreak, Image, Preformatted

# Fill these in, then rerun this script
DASHBOARD_URL = "https://zippto-night-owl-ypaoa6adjnlccm5mjoqz36.streamlit.app/"
REPO_URL = "https://github.com/pratik166/zippto-night-owl"

R = Path(__file__).parent; out = lambda n: pd.read_csv(R / "outputs" / f"{n}.csv")
ss = getSampleStyleSheet()
ss["BodyText"].fontSize = 10.5; ss["BodyText"].leading = 13.5
for h in ("Heading1", "Heading2"): ss[h].textColor = colors.HexColor("#14365f")
P = lambda t: Paragraph(t, ss["BodyText"]); H1 = lambda t: Paragraph(t, ss["Heading1"]); H2 = lambda t: Paragraph(t, ss["Heading2"])
B = lambda items: [Paragraph(t, ss["BodyText"], bulletText="•") for t in items]
cell = ss["BodyText"].clone("cell", fontSize=8.5, leading=10.5)

def T(rows, widths):
    t = Table([[Paragraph(str(c), cell) for c in r] for r in rows], colWidths=[w * mm for w in widths], repeatRows=1)
    t.setStyle(TableStyle([("GRID", (0, 0), (-1, -1), .4, colors.HexColor("#b8c4d4")),
                           ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#e3ebf5")), ("VALIGN", (0, 0), (-1, -1), "TOP")]))
    return t

def build(name, story):
    SimpleDocTemplate(str(R / "report" / name), pagesize=A4, leftMargin=18 * mm, rightMargin=18 * mm,
                      topMargin=15 * mm, bottomMargin=15 * mm, title="Zippto Night Owl").build(story)

q = {m: s.strip() for m, s in zip(*[iter(re.split(r"^-- name: (\w+).*$", (R / "sql/02_questions.sql").read_text(), flags=re.M)[1:])] * 2)}
net = out("q02_net_gmv_by_city")

memo = [
    H1("CFO memo: should Zippto keep delivering at night?"),
    P("<b>Decision.</b> Do not keep night delivery as it runs today. (1) End free night delivery and charge the Rs 25 fee. "
      "(2) Close night operations in Gurugram and Hyderabad. (3) Keep Bengaluru. (4) Give Mumbai 8 weeks to reach "
      "break-even volume (37.1 orders per store per night; it did 36.5 among fee-paying users, scaled up), else close it."),
    P("On the cost-sheet basis, 8 weeks of nights lost about <b>Rs 6.3 lakh</b>. With fees restored in Bengaluru and Mumbai only, "
      "the same period would have made about <b>Rs 0.6 lakh</b> (Bengaluru +0.73 lakh, Mumbai -0.09 lakh)."),
    H2("Evidence"),
    P("<b>1. Night orders lose money.</b> Each earns Rs 113.71 and costs Rs 58 rider, Rs 7 packaging and Rs 70.23 store: "
      "<b>-Rs 21.52</b> per order, against +Rs 97.17 by day. Every city is negative: Bengaluru -1.77, Mumbai -9.41, "
      "Gurugram -50.65, Hyderabad -52.14. The gap is volume: Gurugram and Hyderabad stores average about 23 orders a night."),
    P("<b>2. Free delivery costs more than it brings.</b> It lifted night orders per user 14.9% (95% CI about 10% to 19%) but did "
      "not bring more users into nights (21.5% vs 21.2%, p = 0.38). Variable margin per user over all hours fell Rs 7.47 "
      "(CI Rs 1.16 to 13.77)."),
    P("<b>3. The lift did not last.</b> It was 36.6% in week 9, 7.5% in week 15 and 0.0% in week 16. Fee-paying users' night "
      "ordering stayed level. Growth's habit case is not supported for free delivery."),
    H2("What Growth has right"),
    P("Night demand looks additional: day orders stayed flat after launch (about 17,900 a week before and 18,000 after), and 85.7% "
      "of night customers ordered at night again. This is a before/after comparison, not a controlled test."),
    H2("Risks and limits"),
    *B(["<b>Refunds can flip the answer.</b> Night refunds are 2.72% of GMV (day 1.81%). The cost sheet leaves them out. If each "
        "refund is a full loss, Bengaluru is about -Rs 0.6 lakh and Mumbai -Rs 1.2 lakh over 8 weeks. Fix night refunds before "
        "treating either city as profitable.",
        "Charging the fee was tested only as 'Rs 25 versus free'. Higher fees or minimum baskets are untested.",
        "Scenarios scale the control group to all users and assume closing one city does not change another. Store cost is "
        "assumed fully avoidable on closure; exit costs are not in the data.",
        "Eight weeks of history. Night volume fell from 3,946 to 3,538 orders a week, mostly as the free-delivery lift faded."]),
    P("<b>Review in 8 weeks:</b> orders per store per night (target above 38), night refund rate, night margin per order by city."),
]
build("CFO_memo.pdf", memo)

story = [H1("Zippto Night Owl: analysis report"),
         P(f"Dashboard: {DASHBOARD_URL or 'link to be added'}<br/>Code: {REPO_URL or 'link to be added'}<br/>"
           "Data: 3 August to 22 November 2026. All times IST."), PageBreak()] + memo + [PageBreak()]

story += [H1("1. Data quality (M1)"), T([
    ["Issue", "Rows affected", "Fix", "Effect"],
    ["UTC and IST mixed (legacy_pos stamps end in Z)", "102,224 raw rows", "Add 5:30 to Z stamps", "Night orders since launch: 23,741 unfixed, 29,343 fixed"],
    ["City spellings", "102,359 rows; 13 spellings", "Trim, lower-case, map to 4 names", "13 values to 4"],
    ["Duplicate order_id (only 1,133 rows are byte-identical)", "3,702 extra rows: 3,579 orders, 123 refunds", "Normalise, keep one per order_id; copies agree on all analysed fields", "340,249 to 336,547 rows"],
    ["Refunds as negative rows (id has -R suffix, stamped 6 h later)", "10,128 raw; 10,005 unique", "Join to parent; use parent's time and city", "Kept as a column, not as orders"],
    ["Test orders (customer C_TEST_QA, T ids, GMV Rs 1)", "917 raw; 900 after dedup", "Drop on is_test", "870 delivered test orders removed"],
    ["Cancelled orders", "8,691 after dedup (30 are tests)", "Exclude", "Delivered only"]], [48, 36, 45, 45]),
    Spacer(1, 8), H2("Counts, step by step"), T([["Step", "Rows"], ["Raw", "340,249"], ["After removing duplicates", "336,547"],
    ["Less 10,005 refund rows", "326,542"], ["Less 8,691 cancelled", "317,851"], ["Less 870 delivered test orders", "316,981"]], [90, 30]),
    P("Also checked: order city matches store city, every customer is in the customer table, no night orders before launch or at "
      "non-night stores, refunds never exceed their order. 12 orders above Rs 3,000 were kept."), PageBreak()]

bands = out("cm_by_hour_band_city").pivot(index="hour_band", columns="city", values="cm_per_order")
story += [H1("2. Unit economics (M2)"),
    P("Margin per order = 22% of (GMV - discount) + delivery fee - rider cost by IST hour - Rs 7 packaging - night store cost. "
      "Store cost is Rs 2,300 for each of 16 night stores for 56 nights; no store-night was empty. "
      "<b>Night orders are not margin-positive</b> (-Rs 21.52). Before store cost they earn Rs 48.71."),
    T([["Per order, INR", "Net revenue", "Rider", "Packaging", "Store", "Margin", "Refunds deducted"]] +
      out("q06_cm_per_order").values.tolist(), [30, 25, 18, 22, 18, 20, 28]),
    H2("Margin per order by hour band and city"),
    T([["Hour band"] + list(bands.columns)] + [[i] + [f"{v:.2f}" for v in r] for i, r in bands.iterrows()], [34, 30, 30, 30, 30]),
    H2("8-week night contribution under other policies, INR"),
    T([["Policy", "Contribution"]] + [[a, f"{b:,.0f}"] for a, b in out("scenarios").values], [120, 35]),
    P("Fee-paying scenarios use control-group behaviour scaled to all users. With refunds deducted in full:"),
    T([["Fee-paying scope", "Cost-sheet basis", "Refunds deducted"]] +
      [[a, f"{b:,.0f}", f"{c:,.0f}"] for a, b, c in out("scenarios_refunds").values], [70, 40, 40]), PageBreak()]

qs = (R / "data/raw/questions.md").read_text()
ans = ["316,981",
       "; ".join(f"{i+1}. {r.city} Rs {r.net_gmv:,.0f}" for i, r in enumerate(net.itertuples())),
       "16.89% (29,343 of 173,726)", "Night Rs 475.08; day Rs 575.30",
       "Night 80.31%; day 66.58% (promise is 15 min at night, 10 by day; within 10 min: night 28.35%, day 66.58%)",
       "Night -Rs 21.52; day +Rs 97.17", "Hyderabad (-Rs 52.14)", "85.72% (7,687 of 8,968)", "Night 2.72%; day 1.81%",
       "3,702 (3,579 order rows + 123 refund rows)", "102,224", "Free 0.7467; control 0.6501; lift +14.85%"]
text = ["Delivered orders after cleaning", "Net GMV by city since launch", "Night share of orders", "AOV, night and day",
        "On-time %", "Contribution margin per order", "Most negative night margin city", "Night repeat rate", "Refund rate",
        "Duplicate rows removed", "Raw rows stamped in UTC", "Night orders per assigned user and lift"]
story += [H1("3. The 12 questions (M3)"), T([["#", "Question", "Answer", "Query"]] +
          [[i + 1, text[i], ans[i], list(q)[i]] for i in range(12)], [8, 40, 80, 46]),
          P("Query text is in the appendix and in sql/. Every answer was recomputed separately in pandas (verify.py) and matched."), PageBreak()]

eff = out("exp_effects")
f = lambda v: f"{v:.4f}" if abs(v) < 1 else f"{v:,.2f}"
story += [H1("4. Experiment readout (M4)"),
    P("Unit: assigned customer, including those who never ordered. Window: 8 weeks from assignment on 28 September. "
      "Control 20,902, free delivery 21,098 (sample-ratio p = 0.34; city mix p = 0.49)."),
    T([["Pre-period covariate", "Control", "Free", "Std. diff", "p"]] +
      [[r.covariate, f"{r.control:,.2f}", f"{r.free_delivery:,.2f}", f"{r.std_mean_diff:.3f}", f"{r.p:.3f}"] for r in out("exp_balance").itertuples()], [50, 28, 28, 25, 20]),
    P("Tenure differs by 3 days (p = 0.009), a very small gap (std. difference -0.026). Adjusting for tenure, prior orders and city "
      "leaves conclusions unchanged (outputs/exp_adjusted.csv)."), H2("Effects (free minus control)"),
    T([["Metric", "Control", "Free", "Difference", "95% CI", "p"]] +
      [[r.metric, f(r.control), f(r.free_delivery), f(r.diff), f"{f(r.ci_low)} to {f(r.ci_high)}", "<0.001" if r.p < .001 else f"{r.p:.3f}"]
       for r in eff.rename(columns={"diff": "diff"}).itertuples()], [58, 19, 19, 21, 40, 16]),
    P("Conversion means at least one night order. Per-order rows use standard errors clustered by customer. No multiple-testing "
      "correction; the all-hours margin results (p = 0.02 and 0.006) are the least robust. Variable margin excludes store cost, "
      "which the fee does not change."),
    H2("Novelty"), Image(str(R / "outputs/novelty.png"), width=160 * mm, height=68.6 * mm),
    P("The lift fell by about 0.0034 night orders per user each week (95% CI 0.0025 to 0.0043, p < 0.001). The 8-week average "
      "overstates what free delivery will do from here. Among users who ordered at night in weeks 9-10, 54.3% (control) and "
      "53.1% (free) did so again in weeks 15-16."), PageBreak()]

story += [H1("5. Dashboard (M5)"),
    P("Streamlit app (app.py): orders, GMV, AOV, margin per order, repeat rate and on-time %, filtered by city, hour band, week and "
      "experiment group, with drill-down from city to store to order."),
    H1("6. AI judgment (M7)"),
    P("<b>Where AI helped.</b> Claude (Anthropic) profiled the data, wrote the SQL, statistics, dashboard code and this report."),
    P("<b>How it was checked.</b> All 12 answers were computed twice, in SQL and in separate pandas code, and compared by "
      "verify.py. Both were written by the same AI, so this catches coding slips, not a wrong reading of a definition. Duplicate "
      "copies were compared field by field after normalising, and row counts were reconciled step by step."),
    P("<b>One place it was wrong.</b> Its first scenario pooled Bengaluru and Mumbai and showed a profit, which pointed to keeping "
      "both. Splitting by city showed that Mumbai alone loses about Rs 9,000 over 8 weeks. The recommendation therefore puts "
      "Mumbai on a time limit instead."),
    H2("Judgment calls to confirm"),
    *B(["Margin follows the cost sheet and excludes refunds; the refund-deducted figures are shown beside it.",
        "Refunds are dated to the parent order, not the refund row.", "AOV is gross GMV, before discounts.",
        "On-time compares against each order's own promise."]), PageBreak(), H1("Appendix: queries"),
    P("Cleaning SQL is in sql/01_clean.sql; unit economics in sql/03_unit_economics.sql.")]
for name, s in q.items():
    story += [H2(name), Preformatted(s, ss["Code"].clone("c", fontSize=7, leading=8.5), maxLineLength=110, newLineChars="    ")]
build("Zippto_Night_Owl_report.pdf", story)
