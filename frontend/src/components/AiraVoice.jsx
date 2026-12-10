import { useEffect, useRef, useState } from "react";
import { ConversationProvider, useConversation, useConversationClientTool } from "@elevenlabs/react";
import { Headphones, MessageCircle, Mic } from "lucide-react";
import { sessionFetch } from "../session";

const START_TIMEOUT_MS = 25000;

export default function AiraVoice(props) {
  return <ConversationProvider><VoiceCall {...props} /></ConversationProvider>;
}

function cancelAttempt(attemptRef) {
  const attempt = attemptRef.current;
  if (attempt) {
    clearTimeout(attempt.timer);
    attempt.controller.abort();
    attemptRef.current = null;
  }
}

function VoiceCall({ session, onTurn, onOpenChat, onExpired }) {
  const [consented, setConsented] = useState(false);
  const [phase, setPhase] = useState("idle");
  const [error, setError] = useState("");
  const attemptRef = useRef(null);

  const { startSession, endSession, isSpeaking } = useConversation({
    onStatusChange: ({ status }) => {
      if (status === "connected" && attemptRef.current) {
        clearTimeout(attemptRef.current.timer);
        attemptRef.current.connected = true;
        setPhase("connected");
        setError("");
      }
    },
    onError: (message, details) => {
      if (!attemptRef.current) return;
      const reason = [message, details?.name, details?.errorType].join(" ");
      let detail = "The voice connection reported a problem. You can continue in chat.";
      if (/NotAllowedError|permission denied|permission dismissed/i.test(reason)) {
        detail = "Allow microphone access for this site and try again.";
      } else if (/NotFoundError|requested device not found/i.test(reason)) {
        detail = "Connect or select a microphone, then try again.";
      } else if (/waiting for agent|agent.*not available|call_initialization_error/i.test(reason)) {
        detail = "AIRA couldn’t join the call. Retry or continue in chat.";
      }
      setError(detail);
      if (!attemptRef.current.connected) {
        cancelAttempt(attemptRef);
        endSession();
        setPhase("idle");
      }
    },
    onDisconnect: details => {
      if (!attemptRef.current) return;
      const wasConnected = attemptRef.current.connected;
      cancelAttempt(attemptRef);
      setPhase("idle");
      if (details.reason !== "user") {
        setError(previous => previous || (wasConnected
          ? "The voice connection dropped. Retry or continue in chat."
          : "AIRA couldn’t join the voice service. Retry or continue in chat."));
      }
    },
  });

  useConversationClientTool("check_enquiry", async ({ message }) => {
    const text = typeof message === "string" ? message.trim() : "";
    if (!text || text.length > 2000) return { error: "Please repeat the enquiry briefly." };
    const signal = attemptRef.current?.controller.signal;
    if (!signal || signal.aborted) return { error: "The call ended." };

    try {
      const response = await sessionFetch(session, "/chat", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ message: text }),
        signal,
      });
      if (response.status === 401) onExpired(session);
      if (!response.ok) throw new Error("Chat failed");
      const { reply } = await response.json();
      if (typeof reply !== "string") throw new Error("Invalid reply");
      onTurn(text, reply);
      return { reply };
    } catch {
      return { error: "AIRA couldn’t check this enquiry. Please try again." };
    }
  });

  useEffect(() => () => {
    cancelAttempt(attemptRef);
    endSession();
  }, [endSession]);

  async function startCall() {
    if (!consented || attemptRef.current) return;
    if (!navigator.mediaDevices?.getUserMedia) {
      setError("Voice needs a secure page and a microphone-enabled browser.");
      return;
    }

    const attempt = { controller: new AbortController(), connected: false };
    attemptRef.current = attempt;
    setPhase("token");
    setError("");

    function fail(detail) {
      if (attemptRef.current !== attempt) return;
      cancelAttempt(attemptRef);
      endSession();
      setError(detail);
      setPhase("idle");
    }

    attempt.timer = setTimeout(() => {
      fail("The call took too long to connect. Retry or continue in chat.");
    }, START_TIMEOUT_MS);

    try {
      const response = await sessionFetch(session, "/voice/token?transport=websocket", { signal: attempt.controller.signal });
      if (attemptRef.current !== attempt) return;
      if (response.status === 401) {
        onExpired(session);
        return;
      }
      if (response.status === 429) {
        fail("You’ve reached the voice limit. Wait a minute or continue in chat.");
        return;
      }
      if (response.status === 503) {
        fail("Voice calls are unavailable while ElevenLabs is being configured. You can continue in chat.");
        return;
      }
      if (!response.ok) throw new Error("Token request failed");

      const { signed_url: signedUrl } = await response.json();
      if (attemptRef.current !== attempt) return;
      if (typeof signedUrl !== "string" || !signedUrl) throw new Error("Missing signed voice URL");
      setPhase("joining");
      await startSession({ signedUrl, connectionType: "websocket" });
    } catch {
      fail("AIRA couldn’t start the call. Retry or continue in chat.");
    }
  }

  function stopCall() {
    cancelAttempt(attemptRef);
    endSession();
    setPhase("idle");
    setError("");
  }

  const active = phase !== "idle";
  const status = {
    idle: error ? "" : "Ready when you are",
    token: "Requesting voice access…",
    joining: "Connecting to AIRA…",
    connected: isSpeaking ? "AIRA is speaking" : "Listening",
  }[phase];

  return (
    <div className="space-y-4 p-5">
      <div className="rounded-2xl bg-[#edf6ee] px-4 py-6 text-center">
        <span className={"mx-auto mb-3 grid size-14 place-items-center rounded-2xl " +
          (phase === "connected" ? "bg-[#135246] text-white" : "bg-white text-[#135246]")}>
          {phase === "connected" ? <Mic size={25} aria-hidden="true" /> : <Headphones size={25} aria-hidden="true" />}
        </span>
        <p role="status" className="min-h-5 text-sm font-semibold text-[#174b40]">{status}</p>
        {error && <p role="alert" className="text-sm leading-relaxed text-red-800">{error}</p>}
      </div>
      <label className="flex items-start gap-2.5 text-sm leading-relaxed text-[#4f6460]">
        <input type="checkbox" checked={consented} disabled={active}
          className="mt-1 size-4 shrink-0 accent-[#135246]" onChange={event => setConsented(event.target.checked)} />
        <span>I agree to share microphone audio with ElevenLabs and save my adventure enquiries in this chat.</span>
      </label>
      <button type="button" disabled={!active && !consented} onClick={active ? stopCall : startCall}
        className="flex min-h-11 w-full items-center justify-center gap-2 rounded-xl bg-[#135246] py-2.5 text-sm font-semibold text-white hover:bg-[#0b3f35] disabled:opacity-55">
        {phase === "connected" ? "End call" : active ? "Cancel connection" : error ? "Retry voice call" : "Start voice call"}
      </button>
      <button type="button" onClick={onOpenChat}
        className="flex min-h-10 w-full items-center justify-center gap-2 rounded-xl border border-[#d2e1da] text-sm font-semibold text-[#174b40] hover:bg-[#edf6ef]">
        <MessageCircle size={17} aria-hidden="true" /> Continue in chat
      </button>
    </div>
  );
}
