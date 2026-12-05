import { useRef } from "react";
import { ArrowDownRight, ArrowUpRight, CalendarDays, Compass, Headphones, IndianRupee, Languages, MessageCircle, MoveRight, Waves } from "lucide-react";
import AiraWidget from "./components/AiraWidget";
import OperatorDashboard from "./components/OperatorDashboard";

const examples = [
  { icon: IndianRupee, label: "Get a price", prompt: "How much is rafting for six people?" },
  { icon: CalendarDays, label: "Check a slot", prompt: "Any rafting slots for nine people?" },
  { icon: Headphones, label: "Change a booking", prompt: "Can I move booking AIRA-42 to Sunday morning?" },
];

function CustomerDemo() {
  const widget = useRef(null);
  const open = (mode, prompt = "") => widget.current?.open(mode, prompt);

  return (
    <div className="demo-page min-h-screen">
      <header className="site-bar mx-auto flex max-w-7xl items-center justify-between px-5 py-5 sm:px-9">
        <a className="brand" href="/" aria-label="AdventureOS home">
          <span className="brand-icon"><Compass size={21} aria-hidden="true" /></span>
          <span>Adventure<span className="text-teal-700">OS</span></span>
        </a>
        <a className="operator-link" href="/operator">Operator dashboard <ArrowUpRight size={16} aria-hidden="true" /></a>
      </header>

      <main className="mx-auto max-w-7xl px-5 pb-12 sm:px-9">
        <section className="demo-hero" aria-labelledby="hero-title">
          <div className="hero-content">
            <p className="hero-kicker"><Waves size={20} aria-hidden="true" /> AIRA by AdventureOS</p>
            <h1 id="hero-title">Plan your next <em>adventure.</em></h1>
            <p className="hero-copy">Get a group quote, check sample slots, or get help with a booking. Chat or talk to AIRA in English, Hindi, and Hinglish.</p>
            <div className="hero-actions">
              <button className="primary-action" onClick={() => open("chat")}>
                <MessageCircle size={19} aria-hidden="true" /> Start a chat
              </button>
              <button className="outline-action" onClick={() => open("voice")}>
                <Headphones size={20} aria-hidden="true" /> Talk to AIRA
              </button>
            </div>
          </div>
          <figure className="hero-photo">
            <img src="/aira-rafting.jpg" alt="A group paddles through whitewater in a mountain gorge" width="1440" height="960" fetchPriority="high" />
            <figcaption><span className="photo-dot" /> RapidQuest Adventures demo</figcaption>
          </figure>
        </section>

        <section className="demo-examples" aria-labelledby="demo-examples">
          <div className="examples-heading">
            <div>
              <h2 id="demo-examples">Try an enquiry</h2>
              <p>Choose a sample prompt to get started.</p>
            </div>
            <button className="track-link" onClick={() => open("track")}>Track a request <ArrowDownRight size={17} aria-hidden="true" /></button>
          </div>
          <div className="example-grid">
            {examples.map(({ icon: Icon, label, prompt }) => (
              <button className="example-card" key={prompt} onClick={() => open("chat", prompt)}>
                <span className="example-icon"><Icon size={20} aria-hidden="true" /></span>
                <span><strong>{label}</strong><span>{prompt}</span></span>
                <MoveRight className="example-arrow" size={19} aria-hidden="true" />
              </button>
            ))}
          </div>
        </section>

        <footer className="demo-footer">
          <p>Fictional activities and bookings for demonstration.</p>
          <p><Languages size={17} aria-hidden="true" /> English · हिन्दी · Hinglish</p>
        </footer>
      </main>
      <AiraWidget ref={widget} />
    </div>
  );
}

export default function App() {
  if (window.location.pathname === "/embed") return <AiraWidget embedded />;
  if (window.location.pathname === "/operator") return <OperatorDashboard />;
  return <CustomerDemo />;
}
