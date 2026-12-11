import { useState } from "react";
import { createRoot } from "react-dom/client";
import { BrowserRouter, Routes, Route, Link, useParams, useNavigate, useLocation, Navigate } from "react-router-dom";
import { QueryClientProvider, useQuery } from "@tanstack/react-query";
import "./style.css";
import { client, token, api, Problem } from "./lib";
import Book from "./Book";
import Dashboard from "./Dashboard";
import Auth from "./Auth";
import Admin from "./Admin";

function Discover() {
  const q = useQuery({ queryKey: ["restaurants"], queryFn: () => api<any[]>("/restaurants") });
  const [search, setSearch] = useState("");
  const list = q.data?.filter(r => r.name.toLowerCase().includes(search.toLowerCase()));
  return <><h1 className="text-3xl font-bold">Book a table</h1>
    <input aria-label="Search by name" placeholder="Search by name" value={search} onChange={e => setSearch(e.target.value)} />
    {q.isLoading && <p>Loading restaurants…</p>}<Problem error={q.error} />
    {list?.length === 0 && <p>No restaurants found.</p>}
    <ul className="divide-y rounded-lg bg-white">{list?.map(r => <li key={r.slug}>
      <Link className="block p-4" to={`/r/${r.slug}`}><b>{r.name}</b><br />Open {r.opens.slice(0, 5)} to {r.closes.slice(0, 5)}</Link></li>)}</ul></>;
}

function Status() {
  const { ref } = useParams();
  const q = useQuery({ queryKey: ["booking", ref], queryFn: () => api(`/bookings/${ref}`), refetchInterval: 15000 });
  return <><h1 className="text-2xl font-bold">Your booking</h1><Problem error={q.error} />
    {q.data && <p>{new Date(q.data.starts).toLocaleString()}, {q.data.guests} guests. Status: <b>{q.data.status}</b></p>}
    <p>The restaurant must approve your request. Bookmark this page to check it.</p></>;
}

function Staff() {
  const go = useNavigate();
  if (!token()) return <Navigate to="/login" replace />;
  return <Dashboard out={() => { sessionStorage.clear(); client.clear(); go("/login"); }} />;
}

function Shell() {
  const path = useLocation().pathname;
  if (path === "/login") return <Auth />;
  if (path === "/signup") return <Auth signup />;
  return <><nav className="flex justify-between bg-[#1E1B18] p-4 text-white"><Link to="/" className="flex items-center gap-2"><img src="/logo.svg" alt="" className="h-9 w-9" /><b>RestaurantOS</b></Link><Link to="/staff">For restaurants</Link></nav>
    <main className="mx-auto max-w-6xl space-y-4 p-4"><Routes>
      <Route path="/" element={<Discover />} /><Route path="/r/:slug" element={<Book />} />
      <Route path="/booking/:ref" element={<Status />} /><Route path="/admin" element={<Admin />} /><Route path="/staff" element={<Staff />} />
      <Route path="*" element={<p>Page not found.</p>} />
    </Routes></main></>;
}

createRoot(document.getElementById("root")!).render(
  <QueryClientProvider client={client}><BrowserRouter><Shell /></BrowserRouter></QueryClientProvider>);
