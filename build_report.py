"""Build the revised six-page report from results/v2/study.json (ReportLab)."""
import argparse
import json
import math
from pathlib import Path
from reportlab.graphics.shapes import Drawing, Circle, Line, Polygon, PolyLine, Rect, String
from reportlab.lib.colors import HexColor, white
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.platypus import PageBreak, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("--data", type=Path, default=Path("results/v2/study.json"))
parser.add_argument("--output", type=Path, default=Path("CPS_UAV_Safety_Report.pdf"))
args = parser.parse_args()
data = json.loads(args.data.read_text(encoding="utf-8"))
INK, MUTED, TEAL, AMBER, RULE, SHADE = map(HexColor, ("#152638","#4B6172","#007576","#9F4C21","#CDDAE0","#EFF5F6"))
ST = {
 "label":ParagraphStyle("Label",fontName="Helvetica-Bold",fontSize=9,leading=12,textColor=TEAL,spaceAfter=11),
 "h":ParagraphStyle("Head",fontName="Helvetica-Bold",fontSize=25,leading=28,textColor=INK,spaceAfter=12),
 "cover":ParagraphStyle("Cover",fontName="Helvetica-Bold",fontSize=36,leading=38,textColor=INK,spaceAfter=12),
 "deck":ParagraphStyle("Deck",fontName="Helvetica",fontSize=14,leading=19,textColor=MUTED,spaceAfter=17),
 "body":ParagraphStyle("Body",fontName="Helvetica",fontSize=10.8,leading=16,textColor=INK,spaceAfter=10),
 "sub":ParagraphStyle("Sub",fontName="Helvetica-Bold",fontSize=12.2,leading=15,textColor=INK,spaceBefore=8,spaceAfter=5),
 "note":ParagraphStyle("Note",fontName="Helvetica",fontSize=9,leading=13,textColor=MUTED,spaceAfter=9),
}
story=[]
def p(text, style="body"): story.append(Paragraph(text,ST[style]))
def page(label, heading):
    story.append(PageBreak())
    p(label,"label")
    p(heading,"h")
def table(rows, sizes):
    t=Table(rows, colWidths=sizes, hAlign="LEFT", repeatRows=1)
    t.setStyle(TableStyle([("BACKGROUND",(0,0),(-1,0),INK),("TEXTCOLOR",(0,0),(-1,0),white),
        ("FONTNAME",(0,0),(-1,0),"Helvetica-Bold"),("FONTSIZE",(0,0),(-1,-1),9),
        ("ALIGN",(1,0),(-1,-1),"CENTER"),("ROWBACKGROUNDS",(0,1),(-1,-1),[white,SHADE]),
        ("TOPPADDING",(0,0),(-1,-1),7),("BOTTOMPADDING",(0,0),(-1,-1),7),
        ("LINEBELOW",(0,-1),(-1,-1),0.6,RULE)]))
    story.extend([t,Spacer(1,6)])
def arrow(g, points, c=TEAL):
    g.add(PolyLine(points,strokeColor=c,strokeWidth=1.4))
    (xa,ya),(x,y)=points[-2:]
    dx=(x>xa)-(x<xa)
    dy=(y>ya)-(y<ya)
    g.add(Polygon([x,y,x-6*dx+2.8*dy,y-6*dy-2.8*dx,x-6*dx-2.8*dy,y-6*dy+2.8*dx],fillColor=c,strokeColor=c))
def block_diagram():
    g=Drawing(488,227)
    def box(x,y,w,title,detail):
        g.add(Rect(x,y,w,41,rx=4,ry=4,fillColor=SHADE,strokeColor=RULE))
        g.add(String(x+w/2,y+25,title,textAnchor="middle",fontName="Helvetica-Bold",fontSize=9,fillColor=INK))
        g.add(String(x+w/2,y+11,detail,textAnchor="middle",fontName="Helvetica",fontSize=8,fillColor=MUTED))
    box(2,146,125,"Position sources","Primary + reference")
    box(164,170,143,"Normal controller","Route tracking")
    box(164,99,143,"Monitor","Residual + confirmation")
    box(164,32,143,"Fallback controller","Velocity damping")
    box(345,124,139,"Command selector","Clip and apply")
    box(345,32,139,"One-axis plant","Velocity and position")
    for pts in [[(127,177),(145,177),(145,191),(164,191)],[(127,151),(146,151),(146,120),(164,120)],
                [(307,191),(325,191),(325,154),(345,154)],[(307,120),(329,120),(329,141),(345,141)],
                [(307,52),(319,52),(319,130),(345,130)],[(416,124),(416,73)],
                [(415,32),(415,15),(64,15),(64,146)]]:
        arrow(g,pts)
    return g

sweep=data["sweep"]
stress=data["stress"]
def take(policy,threshold,sigma=.25,bias=.8):
    return next(r for r in sweep if (r["sigma"],r["bias"],r["policy"],r["threshold"])==(sigma,bias,policy,threshold))
def run(case,policy): return next(r for r in stress if (r["case"],r["policy"])==(case,policy))
def curve():
    g=Drawing(488,248)
    x0,x1,y0,y1=51,475,46,205
    def x(v): return x0+(x1-x0)*math.log10(1+v)/math.log10(101)
    def y(v): return y0+(y1-y0)*v/9
    for t in (0,1,2,4,6,9):
        g.add(Line(x0,y(t),x1,y(t),strokeColor=RULE,strokeWidth=.55))
        g.add(String(x0-7,y(t)-2,str(t),textAnchor="end",fontSize=8,fillColor=MUTED))
    for t in (0,1,5,10,25,50,100):
        g.add(String(x(t),y0-16,str(t),textAnchor="middle",fontSize=8,fillColor=MUTED))
    g.add(String(263,7,"Nominal runs with a false switch (%)  /  log(1 + rate) spacing",textAnchor="middle",fontSize=8.6,fillColor=INK))
    g.add(String(51,215,"Penalized 90th-percentile delay (s)",fontSize=9,fillColor=INK))
    for i,(policy,label,c) in enumerate([("n3","N=3",TEAL),("n5","N=5",INK),("two_of_three","2 of 3",AMBER)]):
        vals=[take(policy,v) for v in data["thresholds"]]
        pts=[(x(100*r["false"]/r["seeds"]),y(r["p90_penalized"])) for r in vals]
        g.add(PolyLine(pts,strokeColor=c,strokeWidth=1.1))
        for xx,yy in pts:
            g.add(Circle(xx,yy,2.3,fillColor=c,strokeColor=white,strokeWidth=.4))
        g.add(Circle(290+63*i,232,3,fillColor=c,strokeColor=c))
        g.add(String(299+63*i,229,label,fontSize=8.7,fillColor=INK))
    return g

p("CS F436  /  TOPIC 2  /  REVISED MINI-PROJECT","label")
p("UAV safety under<br/>uncertain navigation","cover")
p("How sensor confirmation changes detection delay, false fallback, and physical drift","deck")
p("1. Problem description","sub")
p("A cyber-physical feedback controller [1] uses a position estimate to decide how to move the aircraft. If a sensor supplies biased data, the controller can command motion away from the desired route while apparently correcting its input. A monitor that switches to braking on the first unusual sample can limit that movement. The same policy can also interrupt normal operation on sensor noise. Waiting for several confirmations changes both effects.")
p("Research question","sub")
p("How do the threshold and confirmation rule trade early intervention against false fallback, and when does successful switching leave the modeled vehicle far from its route?")
p("Contribution","sub")
p("This study implements a paired-seed detector sweep and a separate closed-loop experiment. It compares five streak lengths with a two-of-three voting rule. It measures both the decision to switch and the position left behind by braking. The acceptance test checks the actuator trace against an independently specified switching schedule.")
p(f"The detector sweep contains <b>{data['detector_runs']:,} trials</b>. The closed-loop experiment contains <b>{data['stress_runs']:,} runs</b> with a different seed range. In the reference sweep slice, three consecutive readings at 0.70 m produced 1/200 nominal false switches and 0.60 s median detection delay. Two-of-three voting at the same threshold produced 74/200 false switches and 0.20 s median delay among post-fault detections.")
p("Scope","sub")
p("The prototype uses a one-axis plant and synthetic sensor faults. It studies decision timing and cross-track displacement over 12 seconds. All measurements in this report come from simulation.")

page("SYSTEM AND PROTOCOL","2. Architecture and methods")
story.append(block_diagram())
p("Figure 1. A fixed-step feedback loop. The selector applies one command each tick. Both controllers use the same measured velocity, which is ideal in the reference case and perturbed in the velocity stress case.","note")
p("The state is cross-track position x and lateral velocity v, initially zero. At each 0.10 s tick, independent Gaussian errors perturb the primary and reference position readings. The normal controller requests -1.2 times the last primary position minus 1.6 times measured velocity. The fallback requests -2.5 times measured velocity. The selector clips acceleration to ±3 m/s². The plant applies the command plus any external disturbance, updates velocity, and then updates position.")
p("The monitor compares the absolute position difference against a threshold. A streak policy requires N consecutive exceedances and resets its counter on a healthy sample. The comparator accepts two exceedances within the last three samples. Both monitored rules switch immediately on a missing primary reading and latch fallback. The no-monitor baseline holds the most recent primary reading on loss.")
p("Sweep and closed-loop sampling","sub")
p("The sweep uses N = 1-5 plus voting, thresholds 0.25-1.20 m, sensor noise SDs 0.12, 0.25 and 0.40 m, and sustained single-source offsets of 0.45, 0.80, 1.60 and 4.00 m. Faults start at 3.0 s. Seeds 0-199 are paired across policies. Nominal trials are run once per threshold, noise level and policy. The residual can be generated without running the plant because true position cancels in the subtraction.")
p("Closed-loop tests use seeds 1000-1199, a fixed 0.70 m threshold and 0.25 m noise SD. Seven cases cover nominal noise, isolated outliers, persistent bias, missing data, shared bias, gusts, and biased/noisy velocity. The four policies are no monitor, N=1, N=3, and two of three.")

page("LITERATURE AND STUDY DESIGN","3. How this experiment extends prior work")
p("Adolf et al. demonstrate that runtime monitoring can help diagnose UAS behavior from logs and on a test rig [2]. The prototype adopts per-tick logging but asks a narrower quantitative question: how do several rules differ when they see paired inputs? NASA Safeguard motivates an independent position source [3]. The shared-bias case probes the limitation of that assumption by giving both inputs the same offset.")
p("Slagel et al. formalize runtime-assurance switching and the timing required for a backup controller [4]. This study evaluates one concrete selector with synthetic traces and an acceptance oracle. It also measures displacement after switching, which exposes the risk of a backup controller that damps velocity using a biased estimate. These comparisons are specific to this model and are the project contribution.")
p("Choice of comparator","sub")
p("A no-monitor controller provides an untreated reference. Two-of-three voting is the stronger comparator because it tolerates an isolated healthy sample inside a run of exceedances. Window rules are familiar in process monitoring [5]. Simplex switches from an advanced controller to a trusted backup [7]. CUSUM accumulates evidence over time [8], whereas this streak rule resets after a healthy sample. Here the test uses the absolute residual and carries no claim of equivalent Shewhart false-alarm rates. Both policies share the same threshold, sensors, latching behavior, and fallback controller.")
p("Metrics and treatment of missed detection","sub")
p("The false-switch fraction is the fraction of 12 s nominal runs that ever latch fallback. Post-fault detection time is measured from 3.0 s. Median detection delay is conditional on a post-fault switch. The 90th percentile additionally assigns a 9.0 s penalty to prematurely latched and missed runs, so a low conditional median cannot hide poor coverage. A 9.0 s penalty represents the full observation window. The experiment reports early and missed counts separately.")
p("Peak deviation and final offset both use absolute true position and include all runs. Final offset is measured at 12 s. Post-fallback drift is the maximum distance from the position at switching, evaluated only over runs that switch. These metrics distinguish suppressing motion from returning to the route.")
p("The exact one-sided 95% upper bound after 0/200 independent nominal alarms is 1.49% [6]. This bound applies to that synthetic condition and run length. It does not estimate a fleet-wide or in-flight probability.", "note")

page("DETECTOR SWEEP","4. Faster detection can cost false fallback")
story.append(curve())
p("Figure 2. Sensor noise SD 0.25 m, sustained offset 0.80 m. Each marker is a tested threshold. Lines link thresholds within each policy. The x-axis uses log(1 + percentage) spacing to show low false-switch rates. The 9 s ceiling includes penalized early and missed detections.","note")
rows=[["Rule / threshold","False switches","Post-fault / early / missed","Median (s)","p90 (s)"]]
for k,t,label in [("n3",.55,"N=3 / 0.55 m"),("n3",.70,"N=3 / 0.70 m"),("two_of_three",.70,"2 of 3 / 0.70 m"),("two_of_three",.85,"2 of 3 / 0.85 m"),("n3",.85,"N=3 / 0.85 m"),("n5",.55,"N=5 / 0.55 m"),("n5",.85,"N=5 / 0.85 m")]:
    a=take(k,t)
    rows.append([label,f'{a["false"]}/200',f'{a["detected"]} / {a["early"]} / {a["missed"]}',f'{a["median_delay"]:.2f}',f'{a["p90_penalized"]:.2f}'])
table(rows,[121,84,144,70,62])
p("At 0.70 m, two-of-three triggered faster than N=3 among detections, but it caused 74 nominal false switches and 25 premature switches in the fault runs. Moving the voting threshold to 0.85 m reduced nominal false switches to 10 and lowered penalized p90 to 1.10 s. Increasing confirmation can backfire when the bias is weak: at 0.85 m, N=5 missed 74/200 faults.", "body")
p("At equal observed zero false switches, N=5 at 0.55 m and N=3 at 0.85 m both detected all 200 in this slice, but their p90 delays were 2.30 s and 3.50 s respectively. These are comparisons of observed settings, without an optimality or statistical-significance claim.", "body")

page("CLOSED-LOOP STRESS TESTS","5. Braking leaves residual displacement")
rows=[["Case / controller","Fallback","Median peak (m)","Final |x| (m)","Drift* (m)"]]
for case,name in [("bias","4 m primary bias"),("gust","Primary bias + gust"),("velocity","Primary bias + velocity error"),("shared","Shared 4 m bias")]:
    for pol,tag in [("n3","N=3"),("two_of_three","2 of 3")]:
        a=run(case,pol)
        rows.append([f'{name} / {tag}',f'{a["fallback"]}/200',f'{a["peak"]:.4f}',f'{a["final"]:.4f}',f'{a["drift"]:.4f}' if a["drift"] is not None else "-"])
table(rows,[194,67,95,73,63])
p("* Drift is the largest distance from the switch position. The median uses switched runs only. In the shared-bias case, N=3 switched in three runs and two-of-three in 96. Those counts exactly match nominal switches on the same seeds.", "note")
p("Under the strong primary bias, no monitor left 4.002 m median final offset. N=3 reduced the final offset to 0.2685 m with ideal velocity. Its median final offset increased to 0.3715 m with the gust and to 1.719 m with biased, noisy velocity. Its median post-switch drift rose from 0.181 m to 1.589 m in the velocity stress. A correct switch therefore does not establish recovery.")
p("The gust adds 0.80 m/s² from 5.0 s to 7.0 s. In the velocity stress, both controllers receive true velocity plus 0.15 m/s bias and AR(1) error with coefficient 0.85 and stationary SD 0.35 m/s. This models a shared control input with imperfect sensing. It does not model a full navigation estimator or a validated wind profile.")
p("Why the shared-bias failure matters","sub")
p("A 4 m offset applied to both position sources cancels in the residual. Their switch timing matches nominal cases, even though the true position can depart substantially. N=3 produced a 4.003 m median final offset in this case. Redundancy only improves observability when the reference adds information that survives the failure.")

page("VERIFICATION AND REFERENCES","6. Independent checks and limitations")
p("The production detector uses a counter or a rolling window, then latches. The acceptance oracle never asks that detector for the expected decision. It converts immutable residuals to symbols and finds the first literal streak or earliest pair of exceedance indices no more than two ticks apart. Missing measurements are evaluated as explicit events. The actuator checker then verifies the observed mode and braking command against that schedule.")
p("Verification evidence","sub")
p("The tests compare 3^7 event streams across six policies (13,122 comparisons), check the selected actuator output on all 5,600 closed-loop traces, and use manually expected switch ticks for short examples. Mutating a valid trace to switch early, switch late, drop the latch, or apply the wrong acceleration caused the checker to reject each example. These tests support implementation correctness under the modeled contract. They do not prove a physical safety envelope.")
p("Limits and next experiment","sub")
p("The synthetic plant is one-dimensional with clipped linear control, synchronous measurements, and a 12 s horizon. The drift results depend on the prescribed disturbance and velocity error. For this simulated noise level, N=3 at 0.70 m is a reasonable candidate, subject to the tested false-alarm and delay trade-off. A next experiment could evaluate a bounded position-aware fallback and an independently validated velocity source using hardware-in-the-loop trajectories.")
p("References","sub")
for n,name,url in [
 (1,"Alur, R. <i>Principles of Cyber-Physical Systems</i>, MIT Press, 2015. Chapters 2-3.","https://mitpress.mit.edu/9780262548922/principles-of-cyber-physical-systems/"),
 (2,"Adolf, F.-M. et al. Stream Runtime Monitoring on UAS. <i>Runtime Verification</i>, 2017. Author manuscript: arXiv:1804.04487.","https://arxiv.org/abs/1804.04487"),
 (3,"Young, S. D. et al. Safeguard: Progress and Test Results for a Reliable Independent On-Board Safety Net for UAS, 2017. NASA 20170009617.","https://ntrs.nasa.gov/citations/20170009617"),
 (4,"Slagel, J. T. et al. A Verification Framework for Runtime Assurance of Autonomous UAS. 43rd DASC, 2024. NASA 20240007986.","https://ntrs.nasa.gov/citations/20240007986"),
 (5,"NIST/SEMATECH e-Handbook, Section 6.3.2. Variables Control Charts and window rules.","https://itl.nist.gov/div898/handbook/pmc/section3/pmc32.htm"),
 (6,"NIST Dataplot Reference, Exact Binomial Confidence Limits.","https://www.itl.nist.gov/div898/software/dataplot/refman2/auxillar/exacbici.htm"),
 (7,"Sha, L. Using Simplicity to Control Complexity. IEEE Software, 2001.","https://doi.org/10.1109/52.914725"),
 (8,"Page, E. S. Continuous Inspection Schemes. Biometrika 41, 100-115, 1954.","https://doi.org/10.1093/biomet/41.1-2.100")
]:
    p(f'[{n}] {name} <link href="{url}" color="#007576">Source</link>.',"note")
p('<link href="https://cyber-psi-seven.vercel.app/" color="#007576">Interactive dashboard</link> / <link href="https://github.com/292akhil2929-cmyk/cyber" color="#007576">Source, data, and acceptance tests</link>.',"note")
def footer(c,doc):
    c.setStrokeColor(RULE)
    c.line(53,42,542,42)
    c.setFillColor(MUTED)
    c.setFont("Helvetica",8)
    c.drawString(53,27,"CS F436 / UAV SAFETY / EXPERIMENT AND EVIDENCE")
    c.drawRightString(542,27,str(doc.page))
doc=SimpleDocTemplate(str(args.output),pagesize=A4,leftMargin=53,rightMargin=53,topMargin=48,bottomMargin=56,
                      title="UAV Safety Under Uncertain Navigation")
doc.build(story,onFirstPage=footer,onLaterPages=footer)

