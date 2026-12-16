import { useCallback, useEffect, useState } from "react";
import { CalendarCheck, Frown, Meh, Phone, PhoneForwarded, PhoneOutgoing, RefreshCw, Smile } from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { Tabs, TabsList, TabsTrigger } from "@/components/ui/tabs";

type Call = { id: string; direction: string; caller: string | null; started_at: string; outcome: string | null; sentiment: string | null; summary: string | null; scenario: string | null; seconds: number | null; latency_p50_ms: number | null; turns: number };
type Turn = { role: string; text: string; latency_ms: number | null; eou_ms: number | null; llm_ttft_ms: number | null; tts_ttfb_ms: number | null };
type Detail = Call & { turns: Turn[] };
type Stats = { outcomes: { outcome: string; n: number }[]; sentiment: { sentiment: string; n: number }[]; latency: { p50: number; p95: number; eou_p50: number; llm_p50: number; tts_p50: number; turns: number } };
type Booking = { id: string; start_at: string; service: string; name: string; phone: string; call_id: string };

const get = async <T,>(p: string): Promise<T> => (await fetch(`/api${p}`)).json();
const OUTCOME: Record<string, { label: string; cls: string; icon: typeof Phone }> = {
  booked: { label: "Booked", cls: "text-green-700", icon: CalendarCheck },
  answered: { label: "Answered", cls: "text-blue-700", icon: Phone },
  handoff: { label: "Handed over", cls: "text-amber-700", icon: PhoneForwarded },
  reminder_confirmed: { label: "Confirmed", cls: "text-green-700", icon: PhoneOutgoing },
  reminder_cancelled: { label: "Cancelled", cls: "text-red-700", icon: PhoneOutgoing },
  abandoned: { label: "No outcome", cls: "text-muted-foreground", icon: Phone },
};
const Outcome = ({ o }: { o: string | null }) => {
  const s = OUTCOME[o ?? "abandoned"] ?? OUTCOME.abandoned;
  const I = s.icon;
  return (
    <span className={`flex items-center gap-1 ${s.cls}`}>
      <I className="size-4" /> {s.label}
    </span>
  );
};
const Mood = ({ s }: { s: string | null }) =>
  s === "positive" ? <Smile className="size-4 text-green-700" aria-label="positive" /> : s === "negative" ? <Frown className="size-4 text-red-700" aria-label="negative" /> : <Meh className="size-4 text-muted-foreground" aria-label="neutral" />;

/** One agent turn's measured reply time (end of speech to first audio) as a stacked bar: end of
 * turn, LLM first token, TTS first audio, and the rest (full first sentence, tool calls). */
function LatencyBar({ t, max }: { t: Turn; max: number }) {
  const known = (t.eou_ms ?? 0) + (t.llm_ttft_ms ?? 0) + (t.tts_ttfb_ms ?? 0);
  const parts = [
    ["end of turn", t.eou_ms ?? 0, "bg-slate-400"],
    ["LLM first token", t.llm_ttft_ms ?? 0, "bg-blue-600"],
    ["TTS first audio", t.tts_ttfb_ms ?? 0, "bg-amber-500"],
    ["first sentence and tool calls", Math.max(0, (t.latency_ms ?? 0) - known), "bg-slate-300"],
  ] as const;
  return (
    <div className="flex items-center gap-2">
      <div className="flex h-2.5 w-48 gap-px overflow-hidden rounded-full bg-muted">
        {parts.map(([label, v, c]) => (
          <div key={label} className={`h-full ${c}`} style={{ width: `${(v / max) * 100}%` }} title={`${label}: ${v} ms`} />
        ))}
      </div>
      <span className="text-xs tabular-nums text-muted-foreground">{t.latency_ms} ms</span>
    </div>
  );
}

export default function App() {
  const [tab, setTab] = useState("calls");
  const [calls, setCalls] = useState<Call[]>([]);
  const [stats, setStats] = useState<Stats | null>(null);
  const [detail, setDetail] = useState<Detail | null>(null);
  const [bookings, setBookings] = useState<Booking[]>([]);
  const [dialed, setDialed] = useState<string | null>(null);

  const load = useCallback(async () => {
    setCalls(await get<Call[]>("/calls?limit=100"));
    setStats(await get<Stats>("/stats"));
    setBookings(await get<Booking[]>("/bookings"));
  }, []);
  useEffect(() => {
    load();
  }, [load]);

  const total = stats?.outcomes.reduce((a, o) => a + o.n, 0) ?? 0;
  const share = (k: string) => (total ? Math.round(((stats?.outcomes.find((o) => o.outcome === k)?.n ?? 0) / total) * 100) : 0);
  const maxLat = Math.max(1, ...(detail?.turns ?? []).map((t) => t.latency_ms ?? 0));

  return (
    <div className="min-h-screen bg-muted/40">
      <header className="border-b bg-background">
        <div className="mx-auto flex max-w-7xl items-center gap-3 px-6 py-3">
          <Phone className="size-5" />
          <span className="font-semibold">Northside Dental · receptionist</span>
          <Tabs value={tab} onValueChange={(v) => setTab(String(v))} className="ml-6">
            <TabsList>
              <TabsTrigger value="calls">Calls</TabsTrigger>
              <TabsTrigger value="bookings">Bookings</TabsTrigger>
            </TabsList>
          </Tabs>
          <Button size="sm" variant="outline" className="ml-auto" onClick={load}>
            <RefreshCw className="size-4" /> Refresh
          </Button>
        </div>
      </header>
      <main className="mx-auto max-w-7xl space-y-6 px-6 py-6">
        {stats && (
          <div className="grid grid-cols-2 gap-3 md:grid-cols-3 lg:grid-cols-6">
            {[
              ["Calls", String(total), ""],
              ["Booked", `${share("booked")}%`, "of calls"],
              ["Handed over", `${share("handoff")}%`, "to a person"],
              ["Reply time p50", `${stats.latency.p50 ?? "-"} ms`, `end of speech to first audio, p95 ${stats.latency.p95 ?? "-"} ms`],
              ["LLM first token", `${stats.latency.llm_p50 ?? "-"} ms`, "median"],
              ["TTS first audio", `${stats.latency.tts_p50 ?? "-"} ms`, `end of turn ${stats.latency.eou_p50 ?? "-"} ms`],
            ].map(([l, v, s]) => (
              <Card key={l} className="gap-1 py-4">
                <CardContent className="px-4">
                  <div className="text-xs text-muted-foreground">{l}</div>
                  <div className="text-2xl font-semibold tabular-nums">{v}</div>
                  {s && <div className="text-xs text-muted-foreground">{s}</div>}
                </CardContent>
              </Card>
            ))}
          </div>
        )}
        {tab === "calls" && (
          <div className="grid gap-6 lg:grid-cols-[1fr_460px]">
            <Card className="pb-0">
              <CardHeader>
                <CardTitle className="text-base">Calls</CardTitle>
                <CardDescription>Outcome from the agent's tools; sentiment and summary written after the call</CardDescription>
              </CardHeader>
              <Table>
                <TableHeader>
                  <TableRow>
                    <TableHead>Started</TableHead>
                    <TableHead>Direction</TableHead>
                    <TableHead>Outcome</TableHead>
                    <TableHead>Mood</TableHead>
                    <TableHead className="text-right">Length</TableHead>
                    <TableHead className="text-right">Reply p50</TableHead>
                  </TableRow>
                </TableHeader>
                <TableBody>
                  {calls.map((c) => (
                    <TableRow key={c.id} className={`cursor-pointer ${detail?.id === c.id ? "bg-muted" : ""}`} onClick={async () => setDetail(await get<Detail>(`/calls/${c.id}`))}>
                      <TableCell className="tabular-nums">{new Date(c.started_at).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" })}</TableCell>
                      <TableCell>
                        <Badge variant="outline">{c.direction}</Badge>
                      </TableCell>
                      <TableCell>
                        <Outcome o={c.outcome} />
                      </TableCell>
                      <TableCell>
                        <Mood s={c.sentiment} />
                      </TableCell>
                      <TableCell className="text-right tabular-nums">{c.seconds != null ? `${c.seconds} s` : "-"}</TableCell>
                      <TableCell className="text-right tabular-nums">{c.latency_p50_ms != null ? `${c.latency_p50_ms} ms` : "-"}</TableCell>
                    </TableRow>
                  ))}
                </TableBody>
              </Table>
            </Card>
            <Card>
              <CardHeader>
                <CardTitle className="text-base">Transcript</CardTitle>
                <CardDescription>{detail?.summary ?? "Pick a call."}</CardDescription>
              </CardHeader>
              <CardContent className="space-y-3 text-sm">
                {detail?.turns.map((t, i) =>
                  t.role === "tool" ? (
                    <div key={i} className="rounded border border-dashed px-2 py-1 font-mono text-xs text-muted-foreground">
                      {t.text}
                    </div>
                  ) : (
                    <div key={i} className={t.role === "agent" ? "" : "pl-8"}>
                      <div className="mb-0.5 text-xs text-muted-foreground">{t.role === "agent" ? "Receptionist" : "Caller"}</div>
                      <div className={`rounded-lg px-3 py-2 ${t.role === "agent" ? "bg-blue-50" : "bg-muted"}`}>{t.text}</div>
                      {t.role === "agent" && t.latency_ms != null && (
                        <div className="mt-1">
                          <LatencyBar t={t} max={maxLat} />
                        </div>
                      )}
                    </div>
                  ),
                )}
                {detail && (
                  <div className="flex gap-3 pt-2 text-xs text-muted-foreground">
                    <span className="flex items-center gap-1"><span className="inline-block size-2 rounded-full bg-slate-400" /> end of turn</span>
                    <span className="flex items-center gap-1"><span className="inline-block size-2 rounded-full bg-blue-600" /> LLM first token</span>
                    <span className="flex items-center gap-1"><span className="inline-block size-2 rounded-full bg-amber-500" /> TTS first audio</span>
                    <span className="flex items-center gap-1"><span className="inline-block size-2 rounded-full bg-slate-300" /> first sentence and tool calls</span>
                  </div>
                )}
              </CardContent>
            </Card>
          </div>
        )}
        {tab === "bookings" && (
          <Card className="pb-0">
            <CardHeader>
              <CardTitle className="text-base">Bookings made by phone</CardTitle>
              <CardDescription>In the clinic calendar (CalDAV). A reminder call dispatches the agent outbound.</CardDescription>
            </CardHeader>
            <Table>
              <TableHeader>
                <TableRow>
                  <TableHead>When</TableHead>
                  <TableHead>Service</TableHead>
                  <TableHead>Patient</TableHead>
                  <TableHead>Phone</TableHead>
                  <TableHead />
                </TableRow>
              </TableHeader>
              <TableBody>
                {bookings.map((b) => (
                  <TableRow key={b.id}>
                    <TableCell className="tabular-nums">{new Date(b.start_at).toLocaleString([], { weekday: "short", day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" })}</TableCell>
                    <TableCell>{b.service}</TableCell>
                    <TableCell>{b.name}</TableCell>
                    <TableCell className="tabular-nums">{b.phone}</TableCell>
                    <TableCell className="text-right">
                      <Button
                        size="sm"
                        variant="outline"
                        onClick={async () => {
                          const r = await (await fetch(`/api/outbound/${b.id}`, { method: "POST" })).json();
                          setDialed(r.room);
                        }}
                      >
                        <PhoneOutgoing className="size-4" /> Reminder call
                      </Button>
                    </TableCell>
                  </TableRow>
                ))}
              </TableBody>
            </Table>
            {dialed && <p className="px-6 py-3 text-sm text-muted-foreground">Dispatched to room {dialed}.</p>}
          </Card>
        )}
      </main>
    </div>
  );
}
