"""Writes docs/diagrams/architecture.drawio (9 pages). Run: python scripts/generate_diagrams.py
Export: draw.io -x -f png -p <page, from 1> -o docs/diagrams/<n>.png docs/diagrams/architecture.drawio
"""

import pathlib
from xml.sax.saxutils import escape

OUT = pathlib.Path(__file__).resolve().parent.parent / "docs" / "diagrams" / "architecture.drawio"

# One color meaning on every page
OURS = "#1971C2"  # built in this repo
EXT = "#E8590C"  # outside systems and people's tools
DATA = "#2B8A3E"  # data stores, queues, caches
INFRA = "#495057"  # hosting, CI, network
RED = "#C92A2A"  # failure path
GREY = "#868E96"
FILL = {OURS: "#E7F5FF", EXT: "#FFF4E6", DATA: "#EBFBEE", INFRA: "#F1F3F5", RED: "#FFF5F5"}

# AWS architecture icon colors (official categories)
AWS_COMPUTE = "#ED7100"
AWS_DB = "#C925D1"
AWS_STORAGE = "#7AA116"
AWS_NET = "#8C4FFF"
AWS_SEC = "#DD344C"
AWS_MGMT = "#E7157B"
AWS_APP = "#E7157B"


class Page:
    def __init__(self, key, name, w=1500, h=900):
        self.key, self.name, self.w, self.h = key, name, w, h
        self.cells, self.n = [], 1

    def id(self):
        self.n += 1
        return f"{self.key}{self.n}"

    def add(self, style, value="", x=0, y=0, w=120, h=60, parent="1", edge=False, src=None, tgt=None, points=None):
        cid = self.id()
        a = f'id="{cid}" value="{escape(value, {chr(34): "&quot;"})}" style="{style}" parent="{parent}"'
        if edge:
            a += ' edge="1"' + (f' source="{src}"' if src else "") + (f' target="{tgt}"' if tgt else "")
            pts = ""
            if points:
                pts = '<Array as="points">' + "".join(f'<mxPoint x="{px}" y="{py}"/>' for px, py in points) + "</Array>"
            geo = f'<mxGeometry relative="1" as="geometry">{pts}</mxGeometry>'
        else:
            a += ' vertex="1"'
            geo = f'<mxGeometry x="{x}" y="{y}" width="{w}" height="{h}" as="geometry"/>'
        self.cells.append(f"<mxCell {a}>{geo}</mxCell>")
        return cid

    def title(self, text, sub=""):
        self.add("text;html=1;fontSize=20;fontStyle=1;align=left;verticalAlign=middle;", text, 40, 16, 1000, 32)
        if sub:
            self.add(
                "text;html=1;fontSize=12;fontColor=#495057;align=left;verticalAlign=middle;", sub, 40, 46, 1300, 22
            )

    def box(self, label, x, y, w, h, color, bold=False, size=12):
        return self.add(
            f"rounded=1;arcSize=8;html=1;whiteSpace=wrap;fillColor={FILL.get(color, '#FFFFFF')};strokeColor={color};"
            f"strokeWidth=1.5;fontSize={size};{'fontStyle=1;' if bold else ''}",
            label,
            x,
            y,
            w,
            h,
        )

    def db(self, label, x, y, w=120, h=74, color=DATA):
        return self.add(
            f"shape=cylinder3;boundedLbl=1;backgroundOutline=1;size=10;html=1;whiteSpace=wrap;fillColor={FILL[color]};"
            f"strokeColor={color};strokeWidth=1.5;fontSize=11;",
            label,
            x,
            y,
            w,
            h,
        )

    def queue(self, label, x, y, w=150, h=48):
        return self.add(
            f"shape=mxgraph.basic.layered_rect;dx=8;html=1;whiteSpace=wrap;fillColor={FILL[DATA]};strokeColor={DATA};"
            "strokeWidth=1.5;fontSize=11;",
            label,
            x,
            y,
            w,
            h,
        )

    def redis(self, label, x, y, size=54):
        # Official Redis logo shape from the draw.io "mscae" / "cisco" set is not stable; use the AWS ElastiCache icon.
        return self.aws("elasticache_for_redis", label, x, y, AWS_DB, size)

    def group(self, label, x, y, w, h, color, dashed=True):
        return self.add(
            f"rounded=1;arcSize=3;html=1;fillColor=none;{'dashed=1;' if dashed else ''}strokeColor={color};strokeWidth=2;"
            f"verticalAlign=top;align=left;spacingLeft=10;spacingTop=4;fontStyle=1;fontColor={color};fontSize=12;",
            label,
            x,
            y,
            w,
            h,
        )

    def aws_group(self, kind, label, x, y, w, h, stroke, dashed=False):
        icons = {
            "cloud": "group_aws_cloud_alt",
            "region": "group_region",
            "vpc": "group_vpc2",
            "public": "group_security_group",
            "private": "group_security_group",
            "az": None,
        }
        icon = icons.get(kind)
        style = (
            f"points=[];outlineConnect=0;html=1;whiteSpace=wrap;fontSize=12;fontStyle=1;container=1;collapsible=0;"
            f"recursiveResize=0;shape=mxgraph.aws4.group;grIcon=mxgraph.aws4.{icon};strokeColor={stroke};fillColor=none;"
            f"verticalAlign=top;align=left;spacingLeft=30;fontColor={stroke};{'dashed=1;' if dashed else 'dashed=0;'}"
            if icon
            else f"rounded=0;html=1;fillColor=none;dashed=1;strokeColor={stroke};verticalAlign=top;align=center;fontColor={stroke};fontSize=12;fontStyle=1;"
        )
        return self.add(style, label, x, y, w, h)

    def aws(self, res, label, x, y, color, size=54):
        return self.add(
            f"sketch=0;outlineConnect=0;fontColor=#232F3E;gradientColor=none;fillColor={color};strokeColor=#ffffff;dashed=0;"
            f"verticalLabelPosition=bottom;verticalAlign=top;align=center;html=1;fontSize=11;fontStyle=0;aspect=fixed;"
            f"shape=mxgraph.aws4.resourceIcon;resIcon=mxgraph.aws4.{res};labelBackgroundColor=#FFFFFF;",
            label,
            x,
            y,
            size,
            size,
        )

    def person(self, label, x, y):
        return self.add(
            "shape=umlActor;verticalLabelPosition=bottom;verticalAlign=top;html=1;outlineConnect=0;fontSize=12;"
            "strokeColor=#343A40;fillColor=#FFFFFF;",
            label,
            x,
            y,
            30,
            56,
        )

    def arrow(self, s, t, label="", color=GREY, dashed=False, points=None, both=False):
        return self.add(
            f"edgeStyle=orthogonalEdgeStyle;rounded=1;html=1;endArrow=block;endFill=1;strokeColor={color};strokeWidth=1.5;"
            f"fontSize=10;labelBackgroundColor=#FFFFFF;{'dashed=1;' if dashed else ''}{'startArrow=block;startFill=1;' if both else ''}",
            label,
            edge=True,
            src=s,
            tgt=t,
            points=points,
        )

    def line(self, s, t, label=""):
        return self.add(
            f"endArrow=none;html=1;strokeColor={GREY};fontSize=10;labelBackgroundColor=#FFFFFF;",
            label,
            edge=True,
            src=s,
            tgt=t,
        )

    def text(self, label, x, y, w=300, h=24, size=11, bold=False, color="#212529", align="left"):
        return self.add(
            f"text;html=1;whiteSpace=wrap;align={align};verticalAlign=middle;fontSize={size};fontColor={color};"
            f"{'fontStyle=1;' if bold else ''}",
            label,
            x,
            y,
            w,
            h,
        )

    def legend(self, x, y):
        self.text("Legend", x, y, 120, 20, 12, True)
        for i, (c, t) in enumerate(
            [
                (OURS, "Built in this repo"),
                (EXT, "Outside system / user tool"),
                (DATA, "Data store / queue / cache"),
                (INFRA, "Hosting / CI / network"),
                (RED, "Failure path"),
            ]
        ):
            self.add(
                f"rounded=1;html=1;fillColor={FILL[c]};strokeColor={c};strokeWidth=1.5;", "", x, y + 26 + i * 22, 16, 14
            )
            self.text(t, x + 24, y + 21 + i * 22, 190, 22, 11)

    def table(self, title, fields, x, y, color=DATA, w=240):
        h = 26 + 16 * len(fields)
        cid = self.add(
            f"swimlane;fontStyle=1;startSize=26;fillColor={FILL.get(color, '#fff')};strokeColor={color};html=1;fontSize=12;",
            title,
            x,
            y,
            w,
            h,
        )
        self.add(
            "text;html=1;align=left;verticalAlign=top;spacingLeft=6;fontSize=10;whiteSpace=wrap;",
            "<br>".join(fields),
            0,
            26,
            w,
            h - 26,
            parent=cid,
        )
        return cid

    def az(self, path, label, x, y, size=50):
        return self.add(
            f"image;aspect=fixed;html=1;points=[];align=center;fontSize=11;image=img/lib/azure2/{path}.svg;"
            "verticalLabelPosition=bottom;verticalAlign=top;labelBackgroundColor=#FFFFFF;",
            label,
            x,
            y,
            size,
            size,
        )

    def phone(self, label, x, y, color=OURS):
        return self.add(
            f"shape=mxgraph.android.phone2;strokeWidth=2;html=1;fillColor={FILL[color]};strokeColor={color};"
            "verticalLabelPosition=bottom;verticalAlign=top;fontSize=11;whiteSpace=wrap;",
            label,
            x,
            y,
            50,
            90,
        )

    def state(self, label, x, y, color=OURS, w=150, h=50):
        return self.add(
            f"rounded=1;arcSize=30;html=1;whiteSpace=wrap;fillColor={FILL[color]};strokeColor={color};fontSize=11;",
            label,
            x,
            y,
            w,
            h,
        )

    def dot(self, x, y):
        return self.add("ellipse;html=1;fillColor=#212529;strokeColor=none;", "", x, y, 20, 20)

    def xml(self):
        edges = [c for c in self.cells if 'edge="1"' in c]
        others = [c for c in self.cells if 'edge="1"' not in c]
        body = '<mxCell id="0"/><mxCell id="1" parent="0"/>' + "".join(edges + others)
        return (
            f'<diagram id="{self.key}" name="{escape(self.name)}"><mxGraphModel dx="{self.w}" dy="{self.h}" grid="1" gridSize="10" '
            f'guides="1" tooltips="1" connect="1" arrows="1" fold="1" page="1" pageScale="1" pageWidth="{self.w}" '
            f'pageHeight="{self.h}" math="0" shadow="0"><root>{body}</root></mxGraphModel></diagram>'
        )


pages = []


def msg(p, xs, a, b, label, y, color="#212529"):
    p.add(
        f"endArrow=block;endFill=1;html=1;strokeColor={color};fontSize=10;labelBackgroundColor=#FFFFFF;verticalAlign=bottom;fontColor={color};",
        label,
        edge=True,
    )
    p.cells[-1] = p.cells[-1].replace(
        '<mxGeometry relative="1" as="geometry"></mxGeometry>',
        f'<mxGeometry relative="1" as="geometry"><mxPoint x="{xs[a]}" y="{y}" as="sourcePoint"/><mxPoint x="{xs[b]}" y="{y}" as="targetPoint"/></mxGeometry>'
        if a != b
        # A call to itself: a short loop to the right of the lifeline.
        else f'<mxGeometry relative="1" as="geometry"><mxPoint x="{xs[a]}" y="{y - 8}" as="sourcePoint"/><mxPoint x="{xs[a]}" y="{y + 8}" as="targetPoint"/>'
        f'<Array as="points"><mxPoint x="{xs[a] + 40}" y="{y - 8}"/><mxPoint x="{xs[a] + 40}" y="{y + 8}"/></Array></mxGeometry>',
    )


def lifelines(p, cols, top=90, gap=270, x0=60, height=780):
    xs = []
    for i, (n, c) in enumerate(cols):
        x = x0 + i * gap
        xs.append(x + 90)
        p.box(f"<b>{n}</b>", x, top, 180, 40, c)
        p.add(
            f"line;strokeWidth=1;direction=south;html=1;dashed=1;strokeColor={GREY};", "", x + 89, top + 40, 2, height
        )
    return xs


# ---------- 1. Context ----------
p = Page("ctx", "1 System context", 1450, 700)
p.title("System context (C4 level 1)", "Patients call the clinic; the receptionist answers, books, or hands over")
pat = p.person("Patient (phone)", 60, 170)
staff = p.person("Front desk (handover)", 60, 430)
app = p.box(
    "<b>Voice receptionist</b><br>answers, books, confirms by outbound call,<br>hands over, logs every call",
    420,
    290,
    340,
    110,
    OURS,
)
tw = p.box("<b>Twilio</b><br>phone number, Elastic SIP trunk", 900, 110, 280, 60, EXT)
ai = p.box(
    "<b>Speech and model APIs</b><br>Deepgram STT, Claude, ElevenLabs TTS<br>(local: whisper, qwen3.5, Kokoro)",
    900,
    220,
    300,
    70,
    EXT,
)
cal = p.box("<b>Clinic calendar</b><br>CalDAV or Google Calendar", 900, 340, 280, 60, EXT)
mgr = p.box(
    "<b>Clinic manager</b><br>dashboard: transcripts, outcomes,<br>sentiment, latency", 900, 450, 280, 70, INFRA
)
p.arrow(pat, tw, "calls", points=[(75, 140), (1040, 140)])
p.arrow(tw, app, "SIP")
p.arrow(app, ai, "audio, text, tools")
p.arrow(app, cal, "free slots, book")
p.arrow(app, staff, "handover", color=EXT)
p.arrow(app, mgr, "")
p.legend(1230, 540)
pages.append(p)

# ---------- 2. Containers ----------
p = Page("cnt", "2 Containers", 1500, 860)
p.title("Containers (C4 level 2)", "A call is a LiveKit room; the agent worker joins it")
sip = p.box("<b>LiveKit SIP</b><br>phone leg into a room", 60, 140, 220, 70, OURS)
lk = p.box("<b>LiveKit server</b><br>rooms, WebRTC media,<br>agent dispatch", 360, 140, 240, 80, OURS)
ag = p.box(
    "<b>Agent worker</b> (LiveKit Agents)<br>Silero VAD, STT, LLM + tools, TTS,<br>turn metrics, post-call summary",
    360,
    330,
    300,
    90,
    OURS,
)
stt = p.box("<b>STT</b><br>faster-whisper / Deepgram", 760, 250, 230, 60, EXT)
llm = p.box("<b>LLM</b><br>qwen3.5 / Claude", 760, 340, 230, 60, EXT)
tts = p.box("<b>TTS</b><br>Kokoro / ElevenLabs", 760, 430, 230, 60, EXT)
cal = p.db("Calendar<br>CalDAV (Radicale)", 700, 560, 170, 80)
pg = p.db("PostgreSQL<br>calls, turns, bookings", 960, 560, 190, 90)
api = p.box("<b>API</b> (FastAPI)<br>calls, stats, outbound", 360, 700, 240, 60, OURS)
web = p.box("<b>Dashboard</b> (React)", 60, 700, 220, 60, OURS)
sim = p.box("<b>Simulated caller</b><br>scripted lines, measures<br>voice-to-voice latency", 60, 330, 220, 80, INFRA)
p.arrow(sip, lk, "")
p.arrow(lk, ag, "dispatch, audio", both=True)
p.arrow(sim, lk, "WebRTC", dashed=True, points=[(170, 250), (480, 250)])
p.arrow(ag, stt, "", points=[(700, 350), (700, 280)])
p.arrow(ag, llm, "", points=[(720, 375), (720, 370)])
p.arrow(ag, tts, "", points=[(700, 400), (700, 460)])
p.arrow(ag, cal, "tools", points=[(560, 500), (785, 500)])
p.arrow(ag, pg, "turns, outcome", points=[(620, 520), (1055, 520)])
p.arrow(web, api, "")
p.arrow(api, pg, "", points=[(1055, 730)])
p.arrow(api, lk, "outbound dispatch", dashed=True)
p.legend(1230, 680)
pages.append(p)

# ---------- 3. Deployment ----------
p = Page("dep", "3 Deployment (AWS)", 1500, 820)
p.title(
    "Deployment (AWS, Terraform)", "Media straight to the LiveKit instance over UDP; workers and API in private subnets"
)
cloud = p.aws_group("cloud", "AWS account (eu-west-2)", 40, 90, 1120, 680, "#232F3E")
vpc = p.aws_group("vpc", "VPC 10.80.0.0/16", 70, 130, 1060, 610, "#8C4FFF")
items = [
    ("ec2", "EC2 c7g.large, public IP<br>LiveKit + SIP + Redis + Caddy", AWS_COMPUTE),
    ("ecs", "ECS Fargate: agent workers<br>2 to 10 (CPU 50%)", AWS_COMPUTE),
    ("ecs", "ECS Fargate: API x2", AWS_COMPUTE),
    ("rds", "RDS PostgreSQL 17<br>Multi-AZ", AWS_DB),
    ("application_load_balancer", "ALB (TLS) + WAF<br>dashboard API", AWS_NET),
    ("nat_gateway", "NAT: calls to speech<br>and model APIs", AWS_NET),
    ("secrets_manager", "Secrets Manager<br>LiveKit, Deepgram, ElevenLabs,<br>Anthropic, calendar", AWS_SEC),
    ("cloudwatch_2", "CloudWatch logs 90 d<br>alarms", AWS_MGMT),
    ("identity_and_access_management", "IAM: SSM instead of SSH,<br>IMDSv2 only", AWS_SEC),
    ("ecr", "ECR image", AWS_COMPUTE),
]
for i, (r, lbl, c) in enumerate(items):
    p.aws(r, lbl, 130 + (i % 4) * 250, 200 + (i // 4) * 170, c)
tw = p.box(
    "<b>Twilio Elastic SIP trunk</b><br>origination to the LiveKit IP;<br>SIP allowed only from Twilio ranges",
    1200,
    200,
    260,
    90,
    EXT,
)
apis = p.box("<b>Deepgram, ElevenLabs,<br>Anthropic APIs</b>", 1200, 420, 260, 70, EXT)
p.arrow(tw, cloud, "SIP + RTP")
pages.append(p)

# ---------- 4. Data flow ----------
p = Page("df", "4 Data flow", 1500, 700)
p.title("Data flow", "One caller turn, from sound to sound, and what is stored")
nodes = [
    ("caller audio<br>(room track)", EXT),
    ("VAD: end of turn", OURS),
    ("STT text", OURS),
    ("LLM: reply or tool call", OURS),
    ("TTS audio<br>(streamed)", OURS),
    ("turn row<br>text + latency parts", DATA),
    ("booking<br>CalDAV + Postgres", DATA),
    ("call row<br>outcome", DATA),
    ("summary + sentiment<br>after the call", DATA),
]
ids = []
for i, (lbl, c) in enumerate(nodes):
    ids.append(p.box(lbl, 40 + (i % 5) * 285, 140 if i < 5 else 380, 200, 70, c))
for a, b, lbl in [
    (0, 1, "frames"),
    (1, 2, "utterance"),
    (2, 3, "transcript"),
    (3, 4, "text"),
    (3, 5, "metrics"),
    (3, 6, "book_appointment"),
    (3, 7, "set outcome"),
    (7, 8, "on shutdown"),
]:
    p.arrow(ids[a], ids[b], lbl)
pages.append(p)

# ---------- 5. Sequence ----------
p = Page("seq", "5 Sequence: a booking call", 1600, 900)
p.title("Sequence: a caller books a checkup (failure paths in red)", "")
cols = [
    ("Caller", EXT),
    ("LiveKit (SIP/room)", OURS),
    ("Agent worker", OURS),
    ("STT / LLM / TTS", EXT),
    ("Calendar", DATA),
    ("Postgres", DATA),
]
xs = lifelines(p, cols, gap=250, height=780)
y = 160
for a, b, t, c in [
    (0, 1, "call the clinic number", "#212529"),
    (1, 2, "dispatch: join room, call row", "#212529"),
    (2, 0, "greeting (TTS)", "#212529"),
    (0, 2, '"a checkup on Wednesday morning"', "#212529"),
    (2, 3, "STT, then LLM: check_availability", "#212529"),
    (2, 4, "free slots (hours, lunch, overlaps)", "#212529"),
    (2, 0, '"nine, nine thirty or ten?"', "#212529"),
    (0, 2, "name, phone, confirm", "#212529"),
    (2, 4, "book: re-check, write", "#212529"),
    (4, 2, "slot taken meanwhile: offer others", RED),
    (2, 5, "booking row, outcome booked, turn latencies", "#212529"),
    (0, 2, '"I want a person": transfer_to_human (SIP transfer)', RED),
    (0, 1, "hang up", "#212529"),
    (2, 5, "summary + sentiment", "#212529"),
]:
    msg(p, xs, a, b, t, y, c)
    y += 48
pages.append(p)

# ---------- 6. Use cases ----------
p = Page("uc", "6 Use cases", 1300, 700)
p.title("Use cases", "")
p.group("Voice receptionist", 330, 90, 620, 560, OURS, dashed=False)
u1 = p.person("Patient", 120, 200)
u2 = p.person("Front desk", 120, 450)
u3 = p.person("Clinic manager", 1080, 300)
ucs = [
    "Ask hours, prices, parking",
    "Book an appointment",
    "Get a reminder call, confirm or cancel",
    "Be handed to a person",
    "Take over a handed-off call",
    "Read transcripts and outcomes",
    "Watch latency and sentiment",
]
uid = [
    p.add(
        "ellipse;html=1;whiteSpace=wrap;fillColor=#E7F5FF;strokeColor=#1971C2;fontSize=11;",
        t,
        470,
        120 + i * 72,
        300,
        50,
    )
    for i, t in enumerate(ucs)
]
for a, i in [(u1, 0), (u1, 1), (u1, 2), (u1, 3), (u2, 4), (u3, 5), (u3, 6)]:
    p.line(a, uid[i])
pages.append(p)

# ---------- 7. Modules ----------
p = Page("mod", "7 Modules", 1500, 700)
p.title("Modules (Python package receptionist)", "")
mods = [
    ("agent", "Receptionist and Reminder agents, tools,<br>session, metrics, summary"),
    ("calendar", "slot rules, CalDAV and memory calendars"),
    ("business", "hours, services, FAQ facts"),
    ("store", "calls, turns, bookings (Postgres)"),
    ("api", "dashboard API, outbound dispatch"),
    ("config", "endpoints and keys"),
]
for i, (n_, d) in enumerate(mods):
    p.box(f"<b>{n_}</b><br>{d}", 60 + (i % 3) * 460, 130 + (i // 3) * 140, 420, 90, OURS)
p.box("<b>scripts/call_sim.py</b><br>simulated caller over WebRTC", 60, 450, 420, 70, INFRA)
p.box("<b>tests</b><br>calendar rules, CalDAV live, agent in text mode", 520, 450, 420, 70, INFRA)
pages.append(p)

# ---------- 8. ERD ----------
p = Page("erd", "8 ERD", 1300, 600)
p.title("ERD (PostgreSQL)", "")
t1 = p.table(
    "calls",
    [
        "id PK (room name)",
        "direction inbound|outbound",
        "caller, scenario",
        "started_at, ended_at",
        "outcome CHECK",
        "sentiment CHECK, summary",
    ],
    60,
    120,
    w=270,
)
t2 = p.table(
    "turns",
    [
        "id PK",
        "call_id FK",
        "role caller|agent|tool",
        "text, at",
        "latency_ms, eou_ms",
        "llm_ttft_ms, tts_ttfb_ms",
        "index (call_id, id)",
    ],
    420,
    120,
    w=270,
)
t3 = p.table(
    "bookings",
    ["id PK (= CalDAV uid)", "call_id FK", "start_at, minutes CHECK > 0", "service, name, phone"],
    780,
    120,
    w=270,
)
p.arrow(t2, t1, "n:1")
p.arrow(t3, t1, "n:1")
pages.append(p)

# ---------- 9. State machines ----------
p = Page("sm", "9 State machines", 1400, 640)
p.title("A call (top) and a slot (bottom)", "")
d0 = p.dot(40, 165)
gr = p.state("greeting", 100, 150, OURS)
li = p.state("listening", 330, 150, OURS)
th = p.state("thinking / tool", 560, 90, OURS)
sp = p.state("speaking", 560, 210, OURS)
ho = p.state("handed over", 820, 90, EXT)
en = p.state("ended: summary", 820, 210, DATA)
p.arrow(d0, gr, "join")
p.arrow(gr, li, "")
p.arrow(li, th, "end of turn")
p.arrow(th, sp, "reply")
p.arrow(sp, li, "done or barge-in", dashed=True, points=[(635, 280), (405, 280)])
p.arrow(th, ho, "transfer_to_human")
p.arrow(sp, en, "goodbye / hang up")
e0 = p.dot(40, 465)
fr = p.state("free", 100, 450, DATA)
of = p.state("offered", 330, 450, OURS)
bk = p.state("booked", 560, 450, DATA)
p.arrow(e0, fr, "")
p.arrow(fr, of, "check_availability")
p.arrow(of, bk, "book (re-checked)")
p.arrow(of, fr, "taken by another caller", dashed=True, points=[(405, 540), (175, 540)])
pages.append(p)

OUT.parent.mkdir(parents=True, exist_ok=True)
OUT.write_text(
    '<mxfile host="generate_diagrams.py">' + "".join(pg.xml() for pg in pages) + "</mxfile>\n", encoding="utf-8"
)
print(f"{OUT}: {len(pages)} pages")
