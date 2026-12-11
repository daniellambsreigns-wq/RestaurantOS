import { useState } from "react";
import { useQuery, useMutation } from "@tanstack/react-query";
import { client, api, values, Problem, Field } from "./lib";
import { WalkIn, Reports, Share, Settings } from "./Extras";

const day = (offset = 0) => new Date(Date.now() + 3 * 36e5 + offset * 864e5).toISOString().slice(0, 10);
const color: Record<string, string> = { pending: "bg-amber-100 text-amber-800", waitlisted: "bg-purple-100 text-purple-800", approved: "bg-[#2D4232] text-white" };
const tabs = ["all", "pending", "waitlisted", "approved"];

export default function Dashboard({ out }: { out: () => void }) {
  const [view, setView] = useState("Bookings"); const [tab, setTab] = useState("all"); const [date, setDate] = useState(day());
  const bookings = useQuery({ queryKey: ["res"], queryFn: () => api<any[]>("/reservations"), refetchInterval: 15000 });
  const tables = useQuery({ queryKey: ["tables"], queryFn: () => api<any[]>("/tables") });
  const act = useMutation({ mutationFn: (v: { path: string; body?: object }) => api(v.path, v.body ?? {}), onSettled: () => client.invalidateQueries() });
  const all = bookings.data ?? [], live = all.filter(b => !["rejected", "cancelled"].includes(b.status));
  const today = live.filter(b => b.starts.startsWith(day()));
  const stats = [["Today's bookings", today.length], ["Guests today", today.reduce((n, b) => n + b.guests, 0)],
    ["Awaiting approval", all.filter(b => b.status === "pending").length],
    ["Next 7 days", live.filter(b => b.starts.slice(0, 10) > day() && b.starts.slice(0, 10) <= day(7)).length]];
  const config = useQuery({ queryKey: ["settings"], queryFn: () => api("/settings") });
  const first = Number(config.data?.opens.slice(0, 2) ?? 9), last = Number(config.data?.closes.slice(0, 2) ?? 22);
  const hours = Array.from({ length: last - first + 1 }, (_, i) => String(i + first).padStart(2, "0"));
  const quiet = "!px-3 !py-2 !bg-transparent !text-[#1E1B18]", on = "!px-3 !py-2";
  return <div className="gap-4 md:flex">
    <aside className="mb-4 flex gap-2 md:w-44 md:flex-col">{["Bookings", "Tables", "Walk-in", "Reports", "Share", "Settings", "Test chat"].map(v =>
      <button key={v} className={view === v ? on : quiet} onClick={() => setView(v)}>{v}</button>)}
      <button className={quiet} onClick={out}>Sign out</button></aside>
    <section className="min-w-0 flex-1 space-y-4">
      <h1 className="text-2xl font-bold">{view}</h1><Problem error={bookings.error ?? tables.error ?? act.error} />
      {view === "Walk-in" ? <WalkIn tables={tables.data ?? []} /> : view === "Reports" ? <Reports all={all} /> : view === "Share" ? <Share /> : view === "Settings" ? <Settings /> : view === "Test chat" ? <TestChat /> : view === "Bookings" ? <>
        <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">{stats.map(([k, n]) => <div key={k} className="rounded-xl bg-white p-4">{k}<div className="text-3xl font-bold">{bookings.data ? n : "…"}</div></div>)}</div>
        <div className="flex flex-wrap gap-1">{tabs.map(t => <button key={t} className={tab === t ? on : quiet} onClick={() => setTab(t)}>{t}</button>)}</div>
        <div className="divide-y rounded-xl bg-white">
          {bookings.data && !all.some(b => tab === "all" || b.status === tab) && <p className="p-4">No bookings here yet.</p>}
          {all.filter(b => tab === "all" || b.status === tab).map(b => <div key={b.id} className="flex flex-wrap items-center gap-2 p-3">
            <div className="min-w-48 flex-1"><b>{b.name}</b>, {b.guests} guests<br />{b.starts.slice(0, 16).replace("T", " ")}, {b.phone}<br />{b.notes}</div>
            <span className={`rounded-full px-3 py-1 text-sm ${color[b.status] ?? "bg-slate-100"}`}>{b.status}</span>
            {["pending", "waitlisted"].includes(b.status) && <form className="flex gap-1" onSubmit={e => { const v = values(e); act.mutate({ path: `/reservations/${b.id}/approve`, body: { table_id: Number(v.table) } }); }}>
              <select name="table" aria-label="Table" required className="!w-28 !p-2"><option value="">Table</option>{tables.data?.filter(t => t.capacity >= b.guests).map(t => <option key={t.id} value={t.id}>{t.name}</option>)}</select>
              <button className={on}>Approve</button></form>}
            {({ pending: ["waitlist", "reject"], waitlisted: ["reject"], approved: ["complete", "no-show", "cancel"] } as Record<string, string[]>)[b.status]?.map(a =>
              <button key={a} className={quiet} onClick={() => confirm(`${a} this booking?`) && act.mutate({ path: `/reservations/${b.id}/${a}` })}>{a}</button>)}
          </div>)}</div>
        <h2 className="text-xl font-bold">Table calendar</h2>
        <input type="date" aria-label="Calendar date" className="!w-auto" value={date} onChange={e => setDate(e.target.value)} />
        <div className="overflow-x-auto rounded-xl bg-white"><table className="w-full text-sm"><thead><tr><th className="p-2">Time</th>{tables.data?.map(t => <th key={t.id}>{t.name} ({t.capacity})</th>)}</tr></thead>
          <tbody>{hours.map(h => <tr key={h} className="border-t"><td className="p-2">{h}:00</td>{tables.data?.map(t => <td key={t.id} className="p-1">
            {all.filter(b => b.table_id === t.id && ["approved", "completed"].includes(b.status) && b.starts.startsWith(`${date}T${h}`)).map(b =>
              <div key={b.id} className="rounded bg-[#D9B48F] p-1">{b.starts.slice(11, 16)} {b.name}</div>)}</td>)}</tr>)}</tbody></table></div>
      </> : <>
        <p>{tables.data?.map(t => `${t.name}: ${t.capacity} seats`).join(", ") || "Add your first table."}</p>
        <form className="flex max-w-lg items-end gap-2" onSubmit={e => { const v = values(e); act.mutate({ path: "/tables", body: { name: v.name, capacity: Number(v.capacity) } }); e.currentTarget.reset(); }}>
          <Field label="Table name" name="name" /><Field label="Seats" name="capacity" type="number" min={1} max={50} /><button>Add</button></form>
      </>}
    </section></div>;
}

function TestChat() {
  const [log, setLog] = useState<string[]>([]);
  const m = useMutation({ mutationFn: (text: string) => api("/chat/test", { text }),
    onSuccess: (d, text) => { setLog(l => [...l, `You: ${text}`, `Assistant: ${d.reply}`]); client.invalidateQueries(); } });
  return <div className="max-w-lg space-y-3"><p>Try: Table for 4 tomorrow at 7pm. Confirmed requests appear in Bookings.</p>
    {log.map((line, i) => <p key={i} className="rounded-lg bg-white p-3">{line}</p>)}<Problem error={m.error} />
    <form className="flex gap-2" onSubmit={e => { const v = values(e); m.mutate(v.text); e.currentTarget.reset(); }}>
      <input name="text" aria-label="Message" required /><button disabled={m.isPending}>Send</button></form></div>;
}
