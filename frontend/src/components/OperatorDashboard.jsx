import { useEffect, useState } from "react";
import { ArrowLeft, Check, Compass, Headphones, IndianRupee, LockKeyhole, LogOut, MessageCircle, Phone, RefreshCw, Search, Users } from "lucide-react";
import expeditionPhoto from "../assets/hero.png";
import ReactMarkdown from "react-markdown";
import { API } from "../api";

import { forgetSession, getSession, sessionFetch } from "../session";

const staff = new URLSearchParams(window.location.search).has("staff");

async function dashboardFetch(path, key, options = {}) {
  if (staff) return fetch(API + path, { ...options, cache: "no-store", headers: { ...options.headers, "X-Operator-Key": key } });
  let session = await getSession();
  if (!session) throw new Error("Customer demo access is required.");
  let response = await sessionFetch(session, path, options);
  if (response.status === 401) {
    forgetSession(session);
    session = await getSession();
    if (session) response = await sessionFetch(session, path, options);
  }
  return response;
}

async function fetchDashboard(key) {
  const [summary, enquiries] = await Promise.all([dashboardFetch("/operator/summary", key), dashboardFetch("/operator/enquiries", key)]);
  if (staff && summary.status === 401) throw new Error("Invalid operator access key.");
  if (!summary.ok || !enquiries.ok) throw new Error("Unable to load enquiries. Try again.");
  return { summary: await summary.json(), enquiries: (await enquiries.json()).enquiries };
}

const statuses = {
  human_review: "Needs review",
  resolved: "Resolved",
  quoted: "Price quoted",
  sample_available: "Sample slots found",
  unavailable: "Unavailable",
  rejected: "Outside demo requirements",
  clarification: "Needs more details",
  information: "Information",
};
const button = "inline-flex min-h-10 items-center justify-center gap-2 rounded-xl px-3.5 py-2 text-sm font-semibold disabled:opacity-55";
const primary = button + " bg-[#135246] text-white hover:bg-[#0b3f35]";
const secondary = button + " border border-[#d4e1d9] bg-white text-[#135246] hover:bg-[#eef5ed]";
const input = "min-w-0 rounded-xl border border-[#d4e1d9] bg-white px-3 py-2.5 text-sm";
const dateFormat = new Intl.DateTimeFormat(undefined, { dateStyle: "medium", timeStyle: "short" });

export default function OperatorDashboard() {
  const [key, setKey] = useState("");
  const [dashboard, setDashboard] = useState(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [search, setSearch] = useState("");
  const [filter, setFilter] = useState("human_review");

  async function readDashboard() {
    setDashboard(await fetchDashboard(key));
  }

  useEffect(() => {
    if (staff) return;
    let active = true;
    fetchDashboard("").then(data => { if (active) setDashboard(data); })
      .catch(err => { if (active) setError(err.message); });
    return () => { active = false; };
  }, []);

  async function load(event) {
    event?.preventDefault();
    setBusy(true);
    setError("");
    setNotice("");
    try {
      await readDashboard();
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  async function resolve(event, item) {
    event.preventDefault();
    const note = new FormData(event.currentTarget).get("resolution").trim();
    if (!note) return;
    setBusy(true);
    setError("");
    setNotice("");
    try {
      const response = await dashboardFetch("/operator/enquiries/" + item.id + "/resolve", key, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ note }),
      });
      if (response.status === 409) {
        await readDashboard();
        setNotice("This enquiry was already resolved.");
        return;
      }
      if (!response.ok) throw new Error("Couldn’t resolve this enquiry. Try again.");
      setNotice(item.case_reference ? item.case_reference + " was resolved." : "Enquiry resolved.");
      await readDashboard();
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  if (!staff && !dashboard) {
    return <main className="p-8"><h1 className="text-2xl font-bold">Demo operator dashboard</h1>
      <p role="status">{error || "Opening dashboard…"}</p>
      {error && <button className={secondary} onClick={load}>Retry</button>}
    </main>;
  }

  if (!dashboard) {
    return (
      <main className="grid min-h-screen place-items-center bg-[#edf2eb] px-5 py-10">
        <form onSubmit={load} className="w-full max-w-md space-y-5 rounded-3xl border border-[#dce5dc] bg-white p-7 shadow-sm sm:p-9">
          <span className="grid size-12 place-items-center rounded-2xl bg-[#e7f2e7] text-[#135246]"><LockKeyhole size={23} aria-hidden="true" /></span>
          <div>
            <h1 className="text-2xl font-bold tracking-tight">Operator dashboard</h1>
            <p className="mt-1 text-sm text-[#4f6460]">Sign in to review RapidQuest enquiries.</p>
          </div>
          <label className="block text-sm font-semibold" htmlFor="operator-key">Operator access key</label>
          <input id="operator-key" className={input + " w-full"} type="password" value={key} required
            onChange={event => setKey(event.target.value)} />
          {error && <p role="alert" className="text-sm text-red-800">{error}</p>}
          <button className={primary + " w-full"} disabled={busy}>{busy ? "Opening…" : "Open dashboard"}</button>
          <a href="/" className="flex items-center gap-2 text-sm font-semibold text-[#135246]">
            <ArrowLeft size={16} aria-hidden="true" /> Back to the AIRA demo
          </a>
        </form>
      </main>
    );
  }

  const { summary, enquiries } = dashboard;
  const term = search.trim().toLowerCase();
  const visible = enquiries.filter(item => {
    const status = item.resolved_at ? "resolved" : item.decision_status;
    const searchable = [item.case_reference, item.booking_reference, item.customer_message, item.assistant_reply];
    return (filter === "all" || status === filter) && searchable.some(value => value?.toLowerCase().includes(term));
  });
  const stats = [
    ["Needs review", summary.review_enquiries, Headphones],
    ["Total enquiries", summary.total_enquiries, MessageCircle],
    ["Customer sessions", summary.total_customers, Users],
    ["Price quotes", summary.quotes, IndianRupee],
  ];

  return (
    <div className="min-h-screen bg-[#f6f6f0]">
      <header className="border-b border-[#dce5dc] bg-white">
        <div className="mx-auto flex max-w-6xl flex-wrap items-center justify-between gap-3 px-5 py-4">
          <a href="/" className="brand"><span className="brand-icon"><Compass size={21} aria-hidden="true" /></span>AdventureOS</a>
          <div className="flex flex-wrap gap-2">
            <button type="button" className={secondary} onClick={load} disabled={busy}><RefreshCw size={16} aria-hidden="true" /> Refresh</button>
            {staff ? <button type="button" className={secondary} disabled={busy} onClick={() => {
              setDashboard(null); setKey(""); setNotice(""); setError(""); setSearch(""); setFilter("human_review");
            }}><LogOut size={16} aria-hidden="true" /> Sign out</button> : <a href="/operator?staff" className={secondary}>Staff access</a>}
          </div>
        </div>
      </header>
      <main className="mx-auto max-w-6xl space-y-5 px-5 py-7">
        <section className="ops-banner">
          <img src={expeditionPhoto} alt="" />
          <div>
            <p className="ops-org">RapidQuest Adventures</p>
            <h1>Operator dashboard</h1>
            <p>{staff ? "All customer enquiries" : "Enquiries from this browser’s demo session"}</p>
          </div>
        </section>
        <div className="ops-metrics">
          {stats.map(([label, value, Icon]) => (
            <div key={label}>
              <span><Icon size={16} aria-hidden="true" />{label}</span>
              <strong>{value ?? 0}</strong>
            </div>
          ))}
        </div>
        <section aria-labelledby="operator-queue" className="ops-queue space-y-4">
          <h2 id="operator-queue" className="text-2xl font-bold tracking-tight">Enquiry inbox</h2>
          <div className="flex flex-wrap gap-2" aria-label="Quick filters">
            {[["human_review", "Needs review"], ["resolved", "Resolved"], ["all", "All activity"]].map(([value,label]) =>
              <button type="button" key={value} className="ops-tab" aria-pressed={filter === value}
                onClick={() => setFilter(value)}>{label}</button>)}
          </div>
          <div className="flex flex-wrap gap-2">
            <label className={"flex min-w-48 flex-1 items-center gap-2 " + input}>
              <Search size={17} aria-hidden="true" />
              <input aria-label="Search enquiries" className="w-full" placeholder="Search by case, booking, or message" value={search}
                onChange={event => setSearch(event.target.value)} />
            </label>
            <select aria-label="Filter enquiries by status" value={filter} className={input}
              onChange={event => setFilter(event.target.value)}>
              <option value="all">All activity</option>
              {Object.entries(statuses).map(([value, label]) => <option key={value} value={value}>{label}</option>)}
            </select>
          </div>
          {error && <p role="alert" className="rounded-xl bg-red-50 p-3 text-sm text-red-800">{error}</p>}
          {notice && <p role="status" className="flex items-center gap-2 rounded-xl bg-[#edf6ef] p-3 text-sm text-[#135246]"><Check size={18} aria-hidden="true" />{notice}</p>}
          {!visible.length && <p className="rounded-xl bg-[#f5f8f3] p-6 text-center text-sm text-[#4f6460]">
            {filter === "human_review" && !term ? "No enquiries are awaiting review." : "No enquiries match your search."}
          </p>}
          {visible.map(item => {
            const status = item.resolved_at ? "resolved" : item.decision_status;
            const fields = [
              ["Booking reference", item.booking_reference],
              ["Enquiry", item.intent?.replaceAll("_", " ")],
              ["Language", item.language],
              ["Activity", item.activity],
              ["Group size", item.group_size],
              ["Preferred slot", [item.preferred_date, item.preferred_time].filter(Boolean).join(" · ")],
            ].filter(([, value]) => value);
            return (
              <article key={item.id} className="ops-case space-y-3" data-review={status === "human_review"}>
                <div className="flex flex-wrap items-start justify-between gap-2">
                  <div>
                    <h3 className="font-semibold">{item.case_reference || "Customer " + item.session_id.slice(0, 8)}</h3>
                    <p className="text-xs text-[#4f6460]">{dateFormat.format(new Date(item.created_at))}</p>
                  </div>
                  <span className={"rounded-full px-3 py-1 text-xs font-semibold " +
                    (status === "human_review" ? "bg-[#fff0d5] text-[#814900]" : "bg-[#e8f1e8] text-[#135246]")}>
                    {statuses[status] || status.replaceAll("_", " ")}
                  </span>
                </div>
                {item.callback_phone && <div className="flex flex-wrap items-center justify-between gap-2 rounded-xl bg-[#edf6ef] p-3">
                  <div><p className="text-xs font-semibold">Callback requested</p>{item.customer_name && <p className="font-semibold">{item.customer_name}</p>}<p>{item.callback_phone}</p></div>
                  <a className={secondary} href={"tel:" + item.callback_phone}><Phone size={16} />Call customer</a>
                </div>}
                {fields.length > 0 && <dl className="flex flex-wrap gap-x-6 gap-y-2 text-sm">
                  {fields.map(([label, value]) => <div key={label}><dt className="text-xs text-[#4f6460]">{label}</dt><dd className="font-medium">{value}</dd></div>)}
                </dl>}
                <div className="rounded-xl bg-[#f2f5ef] p-3 text-sm">
                  <p className="mb-1 font-semibold">Latest customer message</p>
                  <p>{item.customer_message}</p>
                </div>
                <details className="text-sm">
                  <summary className="cursor-pointer font-semibold text-[#135246]">AIRA’s reply</summary>
                  <div className="mt-2 space-y-2 [&_ul]:list-disc [&_ul]:pl-5">
                    <ReactMarkdown disallowedElements={["img", "a"]} unwrapDisallowed>{item.assistant_reply}</ReactMarkdown>
                  </div>
                </details>
                {item.resolution_note && <p className="text-sm"><strong>Operator note</strong> {item.resolution_note}</p>}
                {status === "human_review" && (
                  <form className="flex flex-wrap gap-2" onSubmit={event => resolve(event, item)}>
                    <input name="resolution" aria-label="Resolution note" placeholder="Add an internal resolution note"
                      required maxLength={1000} className={input + " min-w-44 flex-1"} />
                    <button type="submit" className={primary} disabled={busy}>Mark resolved</button>
                  </form>
                )}
              </article>
            );
          })}
        </section>
      </main>
    </div>
  );
}
