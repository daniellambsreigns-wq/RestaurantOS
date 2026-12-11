import { Link, Navigate, useNavigate } from "react-router-dom";
import { useMutation } from "@tanstack/react-query";
import { client, token, api, values, Problem, Field } from "./lib";

const Logo = () => <Link to="/" className="flex items-center gap-2 text-lg font-bold"><img src="/logo.svg" alt="" className="h-10 w-10" />RestaurantOS</Link>;

const Art = () => <svg viewBox="0 0 360 220" className="w-full max-w-md" aria-hidden="true">
  <path d="M180 0v40" stroke="#1E1B18" strokeWidth="3" /><path d="M150 66a30 28 0 0 1 60 0z" fill="#D9B48F" />
  <g fill="#1E1B18"><rect x="80" y="140" width="200" height="12" rx="6" /><rect x="175" y="150" width="10" height="55" /><rect x="145" y="202" width="70" height="8" rx="4" /></g>
  <g stroke="#2D4232" strokeWidth="10" fill="none" strokeLinecap="round"><path d="M40 95v110M40 160h45v45M320 95v110M320 160h-45v45" /></g>
  <g fill="#F7F1E5"><ellipse cx="125" cy="138" rx="30" ry="5" /><ellipse cx="235" cy="138" rx="30" ry="5" /><path d="M170 108h20l-4 18h-12zM178 126h4v14h-4z" />
    <rect x="218" y="40" width="130" height="38" rx="19" /></g>
  <path d="M233 59l7 7 12-13" stroke="#2D4232" strokeWidth="4" fill="none" /><text x="262" y="64" fontSize="13" fill="#1E1B18">Table for 2</text>
</svg>;

export default function Auth({ signup }: { signup?: boolean }) {
  const go = useNavigate();
  const m = useMutation({ mutationFn: async (v: Record<string, string>) => {
    if (signup) await api("/auth/register", v);
    return api("/auth/login", { email: v.email, password: v.password });
  }, onSuccess: d => { client.clear(); sessionStorage.setItem("token", d.access_token); go("/staff"); } });
  if (token()) return <Navigate to="/staff" replace />;
  return <div className="grid min-h-screen bg-white md:grid-cols-2">
    <div className="flex flex-col p-6"><Logo />
      <form key={signup ? "s" : "l"} className="m-auto w-full max-w-sm space-y-4 py-8" onSubmit={e => m.mutate(values(e))}>
        <h1 className="text-3xl font-bold">{signup ? "Sign up your restaurant" : "Welcome back"}</h1>
        <p>{signup ? "Create your own private booking workspace." : "Please enter your details."}</p>
        {signup && <><Field label="Restaurant name" name="restaurant_name" minLength={2} />
          <Field label="Web address (e.g. mama-kitchen)" name="slug" pattern="[a-z0-9\-]{3,50}" title="3 to 50 lowercase letters, numbers or hyphens" /></>}
        <Field label="Email address" name="email" type="email" />
        <Field label="Password (8 characters or more)" name="password" type="password" minLength={8} maxLength={72} />
        <Problem error={m.error} />
        <button className="w-full" disabled={m.isPending}>{signup ? "Create account" : "Sign in"}</button>
        <p className="text-center">{signup ? "Already have an account? " : "Don't have an account? "}
          <Link className="font-semibold underline" to={signup ? "/login" : "/signup"}>{signup ? "Sign in" : "Sign up"}</Link></p>
      </form></div>
    <aside className="flex flex-col items-center justify-center gap-5 bg-[#C84B31] p-8 text-white">
      <img src="/logo.svg" alt="RestaurantOS logo" className="h-20 w-20" />
      <h2 className="max-w-md text-center font-serif text-3xl">Fill your tables without the phone-and-notebook mix-ups</h2>
      <p className="max-w-md text-center">Guests request a table online. Your team approves it, picks the table and sees the day at a glance. RestaurantOS blocks double bookings.</p>
      <Art /></aside>
  </div>;
}
