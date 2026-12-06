import { lazy, Suspense, useCallback, useEffect, useImperativeHandle, useRef, useState } from "react";
import { ArrowLeft, Bot, CircleHelp, Headphones, Languages, LoaderCircle, MessageCircle, RotateCcw, Search, Send, X } from "lucide-react";
import ReactMarkdown from "react-markdown";
import { forgetSession, getSession, resetSession, sessionFetch } from "../session";

const AiraVoice = lazy(() => import("./AiraVoice"));
const greeting = {
  role: "assistant",
  text: "Hi, I’m AIRA. I can help with group prices, sample availability, and booking changes.",
};
const samplePrompts = [
  ["Rafting quote", "How much is rafting for six people?"],
  ["Sample slots", "Any rafting slots for nine people?"],
  ["Talk to an operator", "I want to talk to an operator"],
  ["Booking change", "Can I move booking AIRA-42 to Sunday morning?"],
];
const casePattern = /\bAR-[A-F0-9]{12}\b/i;
const primary = "inline-flex min-h-11 items-center justify-center gap-2 rounded-xl bg-[#135246] px-4 py-2.5 text-sm font-semibold text-white hover:bg-[#0b3f35] disabled:opacity-55";
const secondary = "inline-flex min-h-11 items-center justify-center gap-2 rounded-xl border border-[#d2e1da] px-4 py-2.5 text-sm font-semibold text-[#174b40] hover:bg-[#edf6ef]";
const inputStyle = "w-full min-w-0 rounded-xl border border-[#cedcd4] bg-white px-3 py-2.5 text-sm placeholder:text-[#61736a]";

function chatError(text, limited) {
  if (/\p{Script=Devanagari}/u.test(text)) {
    return limited ? "बहुत से अनुरोध आए हैं। थोड़ी देर बाद फिर कोशिश करें।"
      : "इस समय जवाब नहीं मिल सका। कृपया फिर से कोशिश करें।";
  }
  if (/\b(kitna|kitne|kitni|chahiye|kya|karo|karna|hum|hai|hain|mein)\b/i.test(text)) {
    return limited ? "Kaafi requests aayi hain. Thodi der baad phir try karein."
      : "Abhi jawab nahi mila. Phir se try karein.";
  }
  return limited ? "You’ve reached the demo limit. Try again in a minute."
    : "AIRA couldn’t respond. Your message is ready to retry.";
}

function CallbackForm({ session, reference, onContactSaved }) {
  const [feedback, setFeedback] = useState("");
  const [saving, setSaving] = useState(false);
  async function submit(event) {
    event.preventDefault();
    const fields = new FormData(event.currentTarget);
    const customer_name = fields.get("customer_name").trim();
    if (!customer_name) { setFeedback("Please enter your name."); return; }
    const phone = fields.get("phone").replace(/[ ()-]/g, "");
    if (!/^\+[1-9]\d{7,14}$/.test(phone)) {
      setFeedback("Include your country code, for example +91 followed by your mobile number.");
      return;
    }
    setSaving(true);
    try {
      const path = onContactSaved ? "/session/contact" : "/cases/" + encodeURIComponent(reference) + "/callback";
      const response = await sessionFetch(session, path, {
        method: onContactSaved ? "PUT" : "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ phone, customer_name }),
      });
      if (onContactSaved) {
        if (response.ok) onContactSaved();
        else setFeedback("Your contact details could not be saved. Please try again.");
        return;
      }
      setFeedback(response.ok ? "Callback requested. Your operator can now call you about this case."
        : "Could not request a callback. Check that your case is still open.");
    } catch {
      setFeedback("Connection unavailable. Please try again.");
    } finally {
      setSaving(false);
    }
  }
  return <form className="mt-3 space-y-2" onSubmit={submit}>
    {onContactSaved && <p className="font-semibold">Before we start, what’s your name and phone number?</p>}
    <label className="block">Your name
      <input className={inputStyle} name="customer_name" autoComplete="name" required maxLength={80} />
    </label>
    <label className="block">Callback number
      <input name="phone" type="tel" autoComplete="tel" placeholder="+91 …" required maxLength={28}
        className={inputStyle} onChange={() => setFeedback("")} />
    </label>
    <p>{onContactSaved ? "If you ask for an operator or AIRA needs help with your question, we’ll share these details with the operator handling your enquiry." : "Share your name and number with the operator for a call about this case."}</p>
    <button className={secondary} disabled={saving}>{onContactSaved ? "Save and continue" : "Request a callback"}</button>
    {feedback && <p role="status">{feedback}</p>}
  </form>;
}

function CaseStatus({ session, initialReference, onExpired }) {
  const [reference, setReference] = useState(initialReference);
  const [outcome, setOutcome] = useState(null);
  const [busy, setBusy] = useState(false);

  async function lookUp(event) {
    event.preventDefault();
    setBusy(true);
    setOutcome(null);
    try {
      const response = await sessionFetch(session, "/cases/" + encodeURIComponent(reference.trim().toUpperCase()));
      if (response.status === 401) { onExpired(session); return; }
      if (!response.ok) {
        setOutcome({ error: response.status === 404 ? "That case wasn’t found in this chat."
          : "Case status is temporarily unavailable. Try again shortly." });
        return;
      }
      setOutcome(await response.json());
    } catch {
      setOutcome({ error: "Case status is temporarily unavailable. Try again shortly." });
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="space-y-4 p-5">
      <p className="text-sm leading-relaxed text-[#4f6460]">Enter the case reference from your conversation with AIRA.</p>
      <form className="space-y-3" onSubmit={lookUp}>
        <label htmlFor="aira-case-reference" className="block text-sm font-semibold">Case reference</label>
        <input id="aira-case-reference" value={reference} onChange={event => setReference(event.target.value)}
          className={inputStyle} placeholder="AR-…" maxLength={18} required />
        <button type="submit" className={primary + " w-full"} disabled={busy || !reference.trim()}>
          <Search size={17} aria-hidden="true" /> {busy ? "Checking…" : "Check status"}
        </button>
      </form>
      {outcome?.error && <p role="alert" className="text-sm text-red-800">{outcome.error}</p>}
      {outcome?.status && (
        <div role="status" className="rounded-xl bg-[#e9f3ec] p-4 text-sm">
          <strong className="block">{outcome.reference} · {outcome.status === "resolved" ? "Resolved" : "Awaiting operator review"}</strong>
          {outcome.status !== "resolved" && <CallbackForm key={outcome.reference} session={session} reference={outcome.reference} />}
          {outcome.booking_reference && <p className="mt-1">Booking {outcome.booking_reference}</p>}
          {[outcome.preferred_date, outcome.preferred_time].filter(Boolean).join(", ") &&
            <p>{[outcome.preferred_date, outcome.preferred_time].filter(Boolean).join(", ")}</p>}
        </div>
      )}
    </div>
  );
}

export default function AiraWidget({ embedded = false, ref }) {
  const [isOpen, setOpen] = useState(false);
  const [mode, setMode] = useState("home");
  const [session, setSession] = useState(null);
  const [access, setAccess] = useState("idle");
  const [accessKey, setAccessKey] = useState("");
  const [hasContact, setHasContact] = useState(false);
  const [accessFeedback, setAccessFeedback] = useState("");
  const [messages, setMessages] = useState([greeting]);
  const [draft, setDraft] = useState("");
  const [pending, setPending] = useState("");
  const [confirmReset, setConfirmReset] = useState(false);
  const [resetting, setResetting] = useState(false);
  const [error, setError] = useState("");
  const [caseReference, setCaseReference] = useState("");
  const launcherRef = useRef(null);
  const headingRef = useRef(null);
  const inputRef = useRef(null);
  const endRef = useRef(null);
  const sending = useRef(false);

  useEffect(() => {
    if (embedded && window.parent !== window) {
      window.parent.postMessage({ type: "aira:resize", open: isOpen }, "*");
    }
  }, [embedded, isOpen]);

  const connect = useCallback(async (key = "") => {
    setAccess("loading");
    setAccessFeedback("");
    try {
      let active = await getSession(key);
      let history;
      if (active) {
        history = await sessionFetch(active, "/history/" + active.id);
        if (history.status === 401 || history.status === 404) {
          forgetSession(active);
          active = await getSession(key);
          history = active ? await sessionFetch(active, "/history/" + active.id) : null;
        }
      }
      if (!active) {
        setAccess("gated");
        if (key) setAccessFeedback("Enter a valid demo access key.");
        return;
      }
      if (!history?.ok) throw new Error("Couldn’t load conversation");

      const data = await history.json();
      setHasContact(data.has_contact === true);
      setMessages(data.messages.length ? data.messages : [greeting]);
      setSession(active);
      setAccessKey("");
      setAccess("ready");
    } catch {
      setAccess("error");
      setAccessFeedback("AIRA couldn’t connect. Try again.");
    }
  }, []);

  const open = useCallback((nextMode, prompt = "") => {
    setOpen(true);
    setMode(nextMode);
    setConfirmReset(false);
    if (prompt) setDraft(prompt);
    if (nextMode !== "home" && access === "idle") connect();
  }, [access, connect]);

  useImperativeHandle(ref, () => ({ open }), [open]);

  useEffect(() => {
    if (!isOpen) return;
    const target = mode === "chat" && access === "ready" ? inputRef.current : headingRef.current;
    target?.focus({ preventScroll: true });
  }, [access, isOpen, mode, session]);

  useEffect(() => {
    if (isOpen && mode === "chat") endRef.current?.scrollIntoView({ block: "nearest" });
  }, [isOpen, mode, messages, pending]);

  function close() {
    setOpen(false);
    setMode("home");
    setConfirmReset(false);
    launcherRef.current?.focus();
  }

  function onExpired(expired) {
    forgetSession(expired);
    setSession(null);
    setMessages([greeting]);
    connect();
  }

  async function resetChat() {
    if (!session || sending.current || resetting) return;
    setResetting(true);
    setError("");
    try {
      const fresh = await resetSession(session);
      setSession(fresh);
      setMessages([greeting]);
      setDraft("");
      setCaseReference("");
      setConfirmReset(false);
    } catch {
      setError("AIRA couldn’t start a new chat. Your current chat is still open.");
    } finally {
      setResetting(false);
    }
  }

  function addTurn(text, reply) {
    setMessages(previous => [...previous, { role: "user", text }, { role: "assistant", text: reply }]);
  }

  async function send(event) {
    event.preventDefault();
    const text = draft.trim();
    if (!session || !text || sending.current || resetting || confirmReset) return;
    sending.current = true;
    setPending(text);
    setDraft("");
    setError("");
    let sent = false;

    try {
      const response = await sessionFetch(session, "/chat", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ message: text }),
        signal: AbortSignal.timeout(55000),
      });
      if (response.status === 401) { onExpired(session); return; }
      if (!response.ok) {
        setError(chatError(text, response.status === 429));
        return;
      }
      const { reply } = await response.json();
      if (typeof reply !== "string") throw new Error("Invalid reply");
      addTurn(text, reply);
      sent = true;
    } catch {
      setError(chatError(text, false));
    } finally {
      setPending("");
      if (!sent) setDraft(current => current || text);
      sending.current = false;
    }
  }

  function track(reference = "") {
    setCaseReference(reference);
    open("track");
  }

  function startTalk() {
    if (access === "ready") setMode("voice");
  }

  const title = { home: "How can I help?", chat: "AIRA chat", voice: "Talk to AIRA", track: "Track a request" }[mode];

  return (
    <div className="fixed right-4 bottom-[max(1rem,env(safe-area-inset-bottom))] z-50 sm:right-5"
      onKeyDown={event => { if (event.key === "Escape" && isOpen) close(); }}>
      {isOpen && (
        <section id="aira-panel" aria-labelledby="aira-panel-title"
          className="mb-3 flex max-h-[calc(100dvh-92px)] w-[min(390px,calc(100vw-32px))] flex-col overflow-hidden rounded-3xl border border-[#ceded5] bg-white shadow-[0_22px_70px_#102f2a35]">
          <header className="flex items-center gap-2 bg-[#103d34] px-4 py-3 text-white">
            {mode !== "home" && (
              <button type="button" aria-label="Back to assistant menu" onClick={() => { setMode("home"); setConfirmReset(false); }} disabled={resetting}
                className="grid size-9 shrink-0 place-items-center rounded-lg hover:bg-white/15"><ArrowLeft size={19} /></button>
            )}
            <span className="grid size-9 shrink-0 place-items-center rounded-xl bg-[#d5ebda] text-[#174b40]" aria-hidden="true"><Bot size={21} /></span>
            <h2 id="aira-panel-title" tabIndex={-1} ref={headingRef} className="min-w-0 flex-1 text-base font-semibold">{title}</h2>
            {mode === "chat" && access === "ready" && hasContact && (
              <button type="button" aria-label="Reset chat" title="Reset chat" aria-expanded={confirmReset}
                onClick={() => { setConfirmReset(value => !value); setError(""); }} disabled={Boolean(pending) || resetting}
                className="grid size-9 shrink-0 place-items-center rounded-lg hover:bg-white/15 disabled:opacity-55"><RotateCcw size={18} /></button>
            )}
            {mode === "chat" && access === "ready" && hasContact && (
              <button type="button" aria-label="Switch to voice" onClick={startTalk} disabled={Boolean(pending) || confirmReset || resetting}
                className="grid size-9 shrink-0 place-items-center rounded-lg hover:bg-white/15"><Headphones size={19} /></button>
            )}
            <button type="button" aria-label="Close assistant" onClick={close}
              className="grid size-9 shrink-0 place-items-center rounded-lg hover:bg-white/15"><X size={20} /></button>
          </header>

          <div className="flex min-h-0 flex-1 flex-col overflow-auto">
            {mode === "home" && (
              <div className="space-y-4 p-5">
                <p className="text-sm leading-relaxed text-[#4f6460]">Ask about prices, sample slots, or a booking change.</p>
                <div className="grid grid-cols-2 gap-2">
                  <button type="button" className={primary} onClick={() => open("chat")}><MessageCircle size={18} /> Chat</button>
                  <button type="button" className={secondary} onClick={() => open("voice")}><Headphones size={18} /> Talk</button>
                </div>
                <button type="button" className={secondary + " w-full"} onClick={() => track()}><CircleHelp size={17} /> Track a request</button>
                <p className="flex items-center gap-2 text-xs text-[#4f6460]"><Languages size={16} aria-hidden="true" /> English · हिन्दी · Hinglish</p>
              </div>
            )}

            {mode !== "home" && (access === "idle" || access === "loading") && (
              <p role="status" className="flex items-center justify-center gap-2 p-8 text-sm text-[#4f6460]">
                <LoaderCircle size={18} className="animate-spin" aria-hidden="true" /> Connecting to AIRA…
              </p>
            )}

            {mode !== "home" && access === "gated" && (
              <form className="space-y-3 p-5" onSubmit={event => { event.preventDefault(); connect(accessKey); }}>
                <label htmlFor="aira-access-key" className="block text-sm font-semibold">Demo access key</label>
                <input id="aira-access-key" type="password" required autoComplete="off" value={accessKey}
                  onChange={event => setAccessKey(event.target.value)} className={inputStyle} />
                {accessFeedback && <p role="alert" className="text-sm text-red-800">{accessFeedback}</p>}
                <button className={primary + " w-full"} type="submit">Open demo</button>
              </form>
            )}

            {["chat","voice"].includes(mode) && access === "ready" && !hasContact && (
              <div className="p-5"><CallbackForm session={session} onContactSaved={() => setHasContact(true)} /></div>
            )}
            {mode !== "home" && access === "error" && (
              <div className="space-y-3 p-5">
                <p role="alert" className="text-sm text-red-800">{accessFeedback}</p>
                <button type="button" className={secondary + " w-full"} onClick={() => connect(accessKey)}>Retry connection</button>
              </div>
            )}

            {mode === "chat" && access === "ready" && hasContact && (
              <>
                {confirmReset && (
                  <div role="group" aria-label="Confirm chat reset" className="space-y-2 border-b border-[#dce5dc] p-4">
                    <p className="text-sm">Start over with a blank chat? We’ll keep your contact details. Earlier requests stay with the operator, and their status is tied to the old chat.</p>
                    <div className="flex gap-2">
                      <button type="button" className={primary} onClick={resetChat} disabled={resetting}>
                        {resetting ? "Resetting…" : "Start new chat"}
                      </button>
                      <button type="button" className={secondary} onClick={() => { setConfirmReset(false); setError(""); }} disabled={resetting}>Cancel</button>
                    </div>
                  </div>
                )}
                <div role="log" aria-label="Chat transcript" className="min-h-28 flex-1 space-y-3 overflow-y-auto bg-[#f5f8f3] p-4 [max-height:345px]">
                  {[...messages, ...(pending ? [{ role: "user", text: pending }] : [])].map((item, index) => {
                    const reference = item.role === "assistant" && item.text.match(casePattern)?.[0];
                    return (
                      <div key={index} className={item.role === "user" ? "flex justify-end" : "flex justify-start"}>
                        <div className={"max-w-[91%] break-words rounded-2xl px-3.5 py-2.5 text-sm leading-relaxed " +
                          (item.role === "user" ? "rounded-br-md bg-[#135246] text-white" : "rounded-bl-md border border-[#dce5dc] bg-white")}>
                          {item.role === "user" ? <p>{item.text}</p> :
                            <div className="space-y-2 [&_ol]:list-decimal [&_ol]:pl-5 [&_ul]:list-disc [&_ul]:pl-5">
                              <ReactMarkdown disallowedElements={["img", "a"]} unwrapDisallowed>{item.text}</ReactMarkdown>
                              {reference && <details className="mt-2"><summary className="cursor-pointer font-semibold">Update callback details</summary>
                                <CallbackForm session={session} reference={reference} />
                              </details>}
                              {reference && <button type="button" className="font-semibold text-[#135246] underline underline-offset-2"
                                onClick={() => track(reference)}>Check case status</button>}
                            </div>}
                        </div>
                      </div>
                    );
                  })}
                  {pending && <p role="status" className="text-xs text-[#4f6460]">AIRA is replying…</p>}
                  <div ref={endRef} />
                </div>
                {messages.length <= 1 && !pending && (
                  <div className="flex flex-wrap gap-1.5 border-t border-[#e8eee8] px-3 pt-3" aria-label="Example prompts">
                    {samplePrompts.map(([label, prompt]) => (
                      <button key={label} type="button" className="rounded-full border border-[#dce5dc] px-2.5 py-1 text-xs font-medium text-[#174b40] hover:bg-[#edf6ef]"
                        onClick={() => { setDraft(prompt); inputRef.current?.focus(); }}>{label}</button>
                    ))}
                  </div>
                )}
                {error && <p role="alert" className="px-4 pt-2 text-xs text-red-800">{error}</p>}
                <form className="flex items-center gap-2 p-3" onSubmit={send}>
                  <input ref={inputRef} className={inputStyle} aria-label="Your message" placeholder="Ask about an adventure…" value={draft}
                    onChange={event => setDraft(event.target.value)} maxLength={2000} disabled={confirmReset || resetting} />
                  <button type="submit" aria-label="Send message" className={primary + " shrink-0 !px-3"} disabled={Boolean(pending) || confirmReset || resetting || !draft.trim()}><Send size={18} /></button>
                </form>
              </>
            )}

            {mode === "voice" && access === "ready" && hasContact && (
              <Suspense fallback={<p role="status" className="p-5 text-sm">Loading voice…</p>}>
                <AiraVoice session={session} onExpired={onExpired} onOpenChat={() => setMode("chat")} onTurn={addTurn} />
              </Suspense>
            )}

            {mode === "track" && access === "ready" && <CaseStatus key={caseReference} session={session} initialReference={caseReference} onExpired={onExpired} />}
          </div>
        </section>
      )}

      <div className="flex justify-end">
        <button ref={launcherRef} type="button" aria-label={isOpen ? "Close AIRA" : "Open AIRA"}
          aria-controls={isOpen ? "aira-panel" : undefined} aria-expanded={isOpen} onClick={() => isOpen ? close() : setOpen(true)}
          className="grid size-14 place-items-center rounded-2xl border border-white/50 bg-[#135246] text-white shadow-[0_10px_25px_#102f2a42] hover:bg-[#0b3f35]">
          {isOpen ? <X size={24} aria-hidden="true" /> : <Bot size={26} aria-hidden="true" />}
        </button>
      </div>
    </div>
  );
}
