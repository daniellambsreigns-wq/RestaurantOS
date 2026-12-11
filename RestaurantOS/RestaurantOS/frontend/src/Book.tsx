import { useState } from "react";
import { useParams, useNavigate } from "react-router-dom";
import { useMutation } from "@tanstack/react-query";
import { api, values, Problem, Field } from "./lib";

export default function Book() {
  const { slug } = useParams(); const go = useNavigate();
  const [step, setStep] = useState(0);
  const [d, setD] = useState<Record<string, string>>({ guests: "2" });
  const m = useMutation({ mutationFn: () => api(`/restaurants/${slug}/reservations`, {
    starts: d.starts, guests: Number(d.guests), name: d.name, phone: d.phone, email: d.email,
    notes: [d.occasion && `Occasion: ${d.occasion}.`, d.requests].filter(Boolean).join(" ") }),
    onSuccess: r => go(`/booking/${r.ref}`) });
  return <form className="mx-auto max-w-md space-y-3 rounded-xl bg-white p-5" onSubmit={e => {
      const v = values(e); if (step < 2) { setD({ ...d, ...v }); setStep(step + 1); } else m.mutate(); }}>
    <h1 className="text-2xl font-bold">{["Book a table", "Your details", "Check your booking"][step]}</h1>
    <p>Step {step + 1} of 3</p>
    {step === 0 && <><Field key="s" label="Date and time (Uganda time)" name="starts" type="datetime-local" defaultValue={d.starts} />
      <Field key="g" label="Guests" name="guests" type="number" min={1} defaultValue={d.guests} /></>}
    {step === 1 && <><Field key="n" label="Full name" name="name" defaultValue={d.name} />
      <Field key="p" label="Phone" name="phone" type="tel" defaultValue={d.phone} /><Field key="e" label="Email" name="email" type="email" defaultValue={d.email} />
      <label className="block">Special occasion (optional)<select name="occasion" defaultValue={d.occasion}><option value="">None</option><option>Birthday</option><option>Anniversary</option><option>Business meal</option></select></label>
      <label className="block">Requests (optional)<textarea name="requests" maxLength={450} defaultValue={d.requests} /></label></>}
    {step === 2 && <dl className="grid grid-cols-[auto_1fr] gap-2">{Object.entries({ When: d.starts.replace("T", " "), Guests: d.guests, Name: d.name, Phone: d.phone, Email: d.email, Occasion: d.occasion || "None", Requests: d.requests || "None" })
      .map(([k, v]) => <div className="contents" key={k}><dt className="font-semibold">{k}</dt><dd className="break-all">{v}</dd></div>)}</dl>}
    <Problem error={m.error} />
    <div className="flex gap-2">{step > 0 && <button type="button" className="!bg-[#1E1B18]" onClick={() => setStep(step - 1)}>Back</button>}
      <button className="flex-1" disabled={m.isPending}>{step < 2 ? "Continue" : "Send booking request"}</button></div>
  </form>;
}
