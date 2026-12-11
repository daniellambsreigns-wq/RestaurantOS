import { useState } from "react";
import { values, Field } from "./lib";

export default function Admin() {
  const [key, setKey] = useState(""); const [rows, setRows] = useState<any[]>(); const [error, setError] = useState("");
  async function call(k: string, path = "", body?: object) {
    setError("");
    try {
      const res = await fetch("/api/admin/restaurants" + path, { method: body ? "POST" : "GET",
        headers: { "x-admin-key": k, "Content-Type": "application/json" }, body: body && JSON.stringify(body) });
      if (!res.ok) throw new Error((await res.json()).detail);
      if (body) return call(k);
      setRows(await res.json()); setKey(k);
    } catch (e) { setError(String(e)); }
  }
  return <div className="space-y-3"><h1 className="text-2xl font-bold">Platform admin</h1>{error && <p role="alert">{error}</p>}
    {!rows ? <form className="max-w-sm space-y-3" onSubmit={e => call(values(e).key)}><Field label="Admin key" name="key" type="password" /><button>Open</button></form> : <>
      <p>{rows.length} restaurants, {rows.filter(r => r.suspended).length} suspended</p>
      {rows.map(r => <form key={r.id + r.paid_until + r.suspended} className="flex flex-wrap items-end gap-3 rounded-xl bg-white p-3"
        onSubmit={e => { const v = values(e); call(key, `/${r.id}`, { paid_until: v.paid_until, suspended: v.suspended === "on" }); }}>
        <b className="flex-1">{r.name}</b><Field label="Paid until" name="paid_until" type="date" required={false} defaultValue={r.paid_until} />
        <label className="flex gap-1"><input className="!w-auto" type="checkbox" name="suspended" defaultChecked={r.suspended} />Suspended</label><button>Save</button></form>)}
    </>}</div>;
}
