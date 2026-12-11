import { useEffect, useState } from "react";
import { useQuery, useMutation } from "@tanstack/react-query";
import QRCode from "qrcode";
import { client, api, values, Problem, Field } from "./lib";

export function WalkIn({ tables }: { tables: any[] }) {
  const m = useMutation({ mutationFn: (v: Record<string, string>) => api("/walkins", { ...v, guests: Number(v.guests), table_id: Number(v.table_id) }), onSuccess: () => client.invalidateQueries() });
  return <form className="max-w-md space-y-3" onSubmit={e => m.mutate(values(e))}>
    <p>For walk-ins and phone calls. The booking is approved at once if the table is free.</p>
    <Field label="Guest name" name="name" /><Field label="Phone (optional)" name="phone" required={false} />
    <Field label="Date and time" name="starts" type="datetime-local" /><Field label="Guests" name="guests" type="number" min={1} />
    <label className="block">Table<select name="table_id" required><option value="">Choose</option>{tables.map(t => <option key={t.id} value={t.id}>{t.name} ({t.capacity})</option>)}</select></label>
    <Problem error={m.error} />{m.isSuccess && <p role="status">Booking added.</p>}<button disabled={m.isPending}>Add booking</button></form>;
}

export function Reports({ all }: { all: any[] }) {
  const count = (list: string[]) => Object.entries(list.reduce((o: Record<string, number>, k) => ({ ...o, [k]: (o[k] ?? 0) + 1 }), {})).sort((a, b) => b[1] - a[1]);
  const returning = count(all.filter(b => b.phone && ["approved", "completed"].includes(b.status)).map(b => b.phone)).filter(x => x[1] > 1).length;
  function download() {
    const cell = (v: unknown) => `"${String(v ?? "").replace(/^[=+\-@]/, "'$&").replace(/"/g, '""')}"`;
    const keys = ["starts", "name", "phone", "guests", "status"];
    const a = document.createElement("a");
    a.href = URL.createObjectURL(new Blob([[keys, ...all.map(b => keys.map(k => b[k]))].map(r => r.map(cell).join(",")).join("\n")], { type: "text/csv" }));
    a.download = "bookings.csv"; a.click();
  }
  const Box = ({ title, rows }: { title: string; rows: [string, number][] }) => <div className="rounded-xl bg-white p-4"><b>{title}</b>{rows.map(([k, n]) => <p key={k}>{k}: {n}</p>)}{!rows.length && <p>No data yet.</p>}</div>;
  return <div className="space-y-3"><div className="grid gap-3 md:grid-cols-3">
    <Box title="By status" rows={count(all.map(b => b.status))} />
    <Box title="Busiest times" rows={count(all.filter(b => !["rejected", "cancelled"].includes(b.status)).map(b => b.starts.slice(11, 13) + ":00")).slice(0, 5)} />
    <Box title="Guests" rows={[["Returning (by phone)", returning]]} /></div><button onClick={download}>Export CSV</button></div>;
}

export function Share() {
  const q = useQuery({ queryKey: ["settings"], queryFn: () => api("/settings") });
  const [qr, setQr] = useState("");
  const link = q.data ? `${location.origin}/r/${q.data.slug}` : "";
  useEffect(() => { if (link) QRCode.toDataURL(link, { width: 320 }).then(setQr); }, [link]);
  return <div className="space-y-3"><Problem error={q.error} /><p>Your booking link: <a className="break-all underline" href={link}>{link}</a></p>
    {qr && <><img src={qr} alt="QR code for your booking page" /><a className="underline" href={qr} download="booking-qr.png">Download QR code</a></>}
    {location.hostname === "localhost" && <p>This link only works on this computer. Print the code after the app is online.</p>}</div>;
}

export function Settings() {
  const q = useQuery({ queryKey: ["settings"], queryFn: () => api("/settings"), refetchOnWindowFocus: false });
  const m = useMutation({ mutationFn: async (form: HTMLFormElement) => {
    const f = new FormData(form), v = Object.fromEntries(["opens", "closes", "location"].map(k => [k, f.get(k)]));
    const res = await fetch("/api/settings", { method: "PUT", headers: { "Content-Type": "application/json", Authorization: `Bearer ${sessionStorage.getItem("token")}` },
      body: JSON.stringify({ ...v, duration_min: Number(f.get("duration_min")), max_party: Number(f.get("max_party")), closed_days: f.getAll("closed").join("") }) });
    if (!res.ok) throw new Error("Could not save. Check the times and your permissions.");
  }, onSuccess: () => client.invalidateQueries() });
  const d = q.data;
  if (!d) return <><p>Loading…</p><Problem error={q.error} /></>;
  return <form className="max-w-md space-y-3" onSubmit={e => { e.preventDefault(); m.mutate(e.currentTarget); }}>
    <Field label="Opens" name="opens" type="time" defaultValue={d.opens.slice(0, 5)} /><Field label="Closes" name="closes" type="time" defaultValue={d.closes.slice(0, 5)} />
    <Field label="Minutes per booking" name="duration_min" type="number" min={15} max={480} defaultValue={d.duration_min} />
    <Field label="Largest group" name="max_party" type="number" min={1} max={100} defaultValue={d.max_party} />
    <Field label="Location" name="location" required={false} defaultValue={d.location} />
    <fieldset><legend>Closed days</legend>{"Mon Tue Wed Thu Fri Sat Sun".split(" ").map((n, i) => <label key={n} className="mr-3 inline-flex gap-1"><input className="!w-auto" type="checkbox" name="closed" value={i} defaultChecked={d.closed_days.includes(String(i))} />{n}</label>)}</fieldset>
    <Problem error={m.error} />{m.isSuccess && <p role="status">Saved.</p>}<button disabled={m.isPending}>Save settings</button></form>;
}
