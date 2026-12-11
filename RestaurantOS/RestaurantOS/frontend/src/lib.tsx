import { FormEvent } from "react";
import { QueryClient } from "@tanstack/react-query";
export const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
export const token = () => sessionStorage.getItem("token");

export async function api<T = any>(path: string, body?: object): Promise<T> {
  const res = await fetch("/api" + path, {
    method: body ? "POST" : "GET",
    headers: { "Content-Type": "application/json", ...(token() ? { Authorization: `Bearer ${token()}` } : {}) },
    body: body && JSON.stringify(body),
  });
  const data = await res.json().catch(() => ({}));
  if (res.status === 401 && path !== "/auth/login") { sessionStorage.clear(); location.assign("/staff"); }
  if (!res.ok) throw new Error(typeof data.detail === "string" ? data.detail
    : data.detail?.map((d: any) => `${d.loc.at(-1)}: ${d.msg}`).join(", ") ?? "Cannot reach the server");
  return data;
}
export const values = (e: FormEvent<HTMLFormElement>) => { e.preventDefault(); return Object.fromEntries(new FormData(e.currentTarget)) as Record<string, string>; };
export const Problem = ({ error }: { error: Error | null }) => error ? <p role="alert" className="text-red-700">{error.message}</p> : null;
export const Field = ({ label, ...p }: { label: string } & React.InputHTMLAttributes<HTMLInputElement>) =>
  <label className="block">{label}<input name={p.name} required {...p} /></label>;

