
import { useState, useEffect, useRef } from "react";
import ReactMarkdown from "react-markdown";

import {
  Bot,
  X,
  MessageCircle,
  Phone,
  Send,
  ArrowLeft,
  Mic,
  Globe
} from "lucide-react";

export default function AiraWidget() {

  const [isOpen, setIsOpen] = useState(false);
  const [mode, setMode] = useState("home");
  const [message, setMessage] = useState("");
  const [isLoading, setIsLoading] = useState(false);

  const messagesEndRef = useRef(null);
  const requestInProgress = useRef(false);

  const [messages, setMessages] = useState([
    {
      role: "assistant",
      text: "Hey, adventurer! I'm AIRA. How can I help you today?"
    }
  ]);

  // Automatically scroll to the latest message

  useEffect(() => {
    if (isOpen && mode === "chat") {
      messagesEndRef.current?.scrollIntoView({
        behavior: "smooth",
        block: "nearest"
      });
    }
  }, [messages, isLoading, mode, isOpen]);

  // Send customer messages to the backend

  const sendMessage = async () => {

    if (!message.trim() || requestInProgress.current) return;

    requestInProgress.current = true;

    const userMessage = message.trim();

    const history = messages
      .filter((item) => !item.isError)
      .slice(-12)
      .map(({ role, text }) => ({ role, text }));

    setMessages((previous) => [
      ...previous,
      {
        role: "user",
        text: userMessage
      }
    ]);

    setMessage("");
    setIsLoading(true);

    try {

      const response = await fetch(
        "http://127.0.0.1:8000/chat",
        {
          method: "POST",

          headers: {
            "Content-Type": "application/json"
          },

          body: JSON.stringify({
            message: userMessage,
            history: history
          })
        }
      );

      if (!response.ok) {
        throw new Error("Backend request failed");
      }

      const data = await response.json();

      if (typeof data.reply !== "string") {
        throw new Error("Invalid AI response");
      }

      setMessages((previous) => [
        ...previous,
        {
          role: "assistant",
          text: data.reply
        }
      ]);

    } catch (error) {

      console.error("AIRA Error:", error);

      setMessages((previous) => [
        ...previous,
        {
          role: "assistant",
          text: "Sorry, I'm temporarily unavailable. Please try again.",
          isError: true
        }
      ]);

    } finally {

      setIsLoading(false);
      requestInProgress.current = false;

    }
  };

  return (
    <div className="fixed bottom-5 right-5 z-50">

      {isOpen && (
        <div className="mb-4 w-[360px] max-w-[calc(100vw-40px)] overflow-hidden rounded-3xl border border-orange-100 bg-white shadow-2xl">

          {/* Header */}

          <div className="flex items-center justify-between bg-orange-600 p-4 text-white">

            <div className="flex items-center gap-3">

              {mode !== "home" && (
                <button
                  aria-label="Go back"
                  onClick={() => setMode("home")}
                >
                  <ArrowLeft size={20} />
                </button>
              )}

              <div className="rounded-full bg-white/20 p-3">
                <Bot size={28} />
              </div>

              <div>
                <h2 className="text-lg font-bold">
                  AIRA
                </h2>

                <p className="text-xs text-orange-100">
                  Your Adventure Assistant
                </p>
              </div>

            </div>

            <button
              aria-label="Close assistant"
              onClick={() => setIsOpen(false)}
            >
              <X size={22} />
            </button>

          </div>

          {/* Home Screen */}

          {mode === "home" && (
            <div className="space-y-5 p-6">

              <div className="mx-auto flex h-24 w-24 items-center justify-center rounded-full bg-orange-100 text-orange-600">
                <Bot size={55} />
              </div>

              <div className="text-center">

                <h2 className="text-2xl font-bold text-gray-900">
                  Hey, Adventurer! 👋
                </h2>

                <p className="mt-2 text-sm text-gray-500">
                  Let's make your next adventure unforgettable.
                  How can I help you?
                </p>

              </div>

              <button
                onClick={() => setMode("chat")}
                className="flex w-full items-center justify-center gap-3 rounded-xl bg-orange-600 py-3 font-semibold text-white hover:bg-orange-700"
              >
                <MessageCircle size={20} />
                Chat with AIRA
              </button>

              <button
                onClick={() => setMode("voice")}
                className="flex w-full items-center justify-center gap-3 rounded-xl border border-orange-600 py-3 font-semibold text-orange-600 hover:bg-orange-50"
              >
                <Phone size={20} />
                Talk to AIRA
              </button>

              <div className="flex items-center justify-center gap-2 text-xs text-gray-500">
                <Globe size={15} />
                English · Hindi · Hinglish
              </div>

            </div>
          )}

          {/* Chat Screen */}

          {mode === "chat" && (
            <div>

              <div
                aria-live="polite"
                className="h-80 space-y-4 overflow-y-auto bg-gray-50 p-4"
              >

                {messages.map((item, index) => (
                  <div
                    key={index}
                    className={`flex ${
                      item.role === "user"
                        ? "justify-end"
                        : "justify-start"
                    }`}
                  >

                    <div
                      className={`max-w-[85%] break-words rounded-2xl px-4 py-3 text-sm ${
                        item.role === "user"
                          ? "bg-orange-600 text-white"
                          : "border bg-white text-gray-700"
                      }`}
                    >

                      {item.role === "assistant" ? (

                        <div className="space-y-2 [&_ul]:list-disc [&_ul]:pl-4 [&_ol]:list-decimal [&_ol]:pl-4 [&_li]:mb-1 [&_strong]:font-semibold">

                          <ReactMarkdown
                            disallowedElements={["img", "a"]}
                            unwrapDisallowed
                          >
                            {item.text}
                          </ReactMarkdown>

                        </div>

                      ) : (

                        <p>{item.text}</p>

                      )}

                    </div>

                  </div>
                ))}

                {/* AI Typing Indicator */}

                {isLoading && (
                  <div className="flex justify-start">

                    <div className="flex items-center gap-1 rounded-2xl border bg-white px-4 py-3">

                      <span className="h-2 w-2 animate-bounce rounded-full bg-orange-500" />

                      <span className="h-2 w-2 animate-bounce rounded-full bg-orange-500 [animation-delay:150ms]" />

                      <span className="h-2 w-2 animate-bounce rounded-full bg-orange-500 [animation-delay:300ms]" />

                    </div>

                  </div>
                )}

                <div ref={messagesEndRef} />

              </div>

              {/* Message Input */}

              <div className="flex gap-2 border-t p-3">

                <input
                  type="text"
                  aria-label="Your message"
                  placeholder="Ask me anything..."
                  value={message}
                  maxLength={2000}
                  onChange={(e) => setMessage(e.target.value)}
                  onKeyDown={(e) => {
                    if (e.key === "Enter") sendMessage();
                  }}
                  className="min-w-0 flex-1 rounded-xl border px-3 py-2 text-sm outline-none focus:border-orange-500"
                />

                <button
                  aria-label="Send message"
                  onClick={sendMessage}
                  disabled={isLoading || !message.trim()}
                  className="rounded-xl bg-orange-600 p-3 text-white transition hover:bg-orange-700 disabled:cursor-not-allowed disabled:opacity-50"
                >
                  <Send size={18} />
                </button>

              </div>

            </div>
          )}

          {/* Voice Screen */}

          {mode === "voice" && (
            <div className="space-y-5 p-8 text-center">

              <div className="mx-auto flex h-28 w-28 items-center justify-center rounded-full bg-orange-100 text-orange-600">
                <Mic size={48} />
              </div>

              <h2 className="text-xl font-bold">
                Talk to AIRA
              </h2>

              <p className="text-sm text-gray-500">
                Speak in your preferred language.
              </p>

              <button
                disabled
                className="w-full cursor-not-allowed rounded-xl bg-orange-300 py-3 font-semibold text-white"
              >
                Start Voice Call
              </button>

              <p className="text-xs text-gray-400">
                ElevenLabs integration coming next
              </p>

            </div>
          )}

          {/* Footer */}

          <div className="border-t bg-gray-50 py-3 text-center text-xs text-gray-400">
            Powered by AdventureOS
          </div>

        </div>
      )}

      {/* Floating Mascot Button */}

      <div className="flex justify-end">

        <button
          aria-label={isOpen ? "Close AIRA" : "Open AIRA"}
          onClick={() => setIsOpen(!isOpen)}
          className="flex h-16 w-16 items-center justify-center rounded-full bg-orange-600 text-white shadow-xl transition duration-300 hover:scale-110 hover:bg-orange-700"
        >
          {isOpen ? <X size={30} /> : <Bot size={34} />}
        </button>

      </div>

    </div>
  );
}
