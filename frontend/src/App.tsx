import { useCallback, useEffect, useMemo, useRef, useState, type ReactNode } from "react";
import { deleteJson, getJson, patchJson, postJson } from "./api";

type ChatMessage = {
  id: number;
  role: string;
  content: string;
  intent: string | null;
  created_at: string;
};

type Reminder = {
  id: number;
  title: string;
  due_at: string;
  completed: boolean;
};

type CalendarEvent = {
  id: number;
  title: string;
  start_at: string;
  end_at: string | null;
  location: string | null;
  notes: string | null;
};

type Preference = {
  id: number;
  key: string;
  value: string;
  confidence: number;
  updated_at: string;
};

function formatDt(iso: string) {
  try {
    return new Date(iso).toLocaleString(undefined, {
      dateStyle: "medium",
      timeStyle: "short",
    });
  } catch {
    return iso;
  }
}

function BoldText({ text }: { text: string }) {
  const nodes: ReactNode[] = [];
  const re = /\*\*(.+?)\*\*/g;
  let last = 0;
  let m: RegExpExecArray | null;
  let i = 0;
  while ((m = re.exec(text)) !== null) {
    if (m.index > last) {
      nodes.push(text.slice(last, m.index));
    }
    nodes.push(<strong key={i++}>{m[1]}</strong>);
    last = m.index + m[0].length;
  }
  if (last < text.length) {
    nodes.push(text.slice(last));
  }
  return <>{nodes}</>;
}

export default function App() {
  const [tab, setTab] = useState<"chat" | "reminders" | "calendar" | "memory">("chat");
  const [input, setInput] = useState("");
  const [sending, setSending] = useState(false);
  const [history, setHistory] = useState<ChatMessage[]>([]);
  const [reminders, setReminders] = useState<Reminder[]>([]);
  const [events, setEvents] = useState<CalendarEvent[]>([]);
  const [prefs, setPrefs] = useState<Preference[]>([]);
  const [error, setError] = useState<string | null>(null);
  const bottomRef = useRef<HTMLDivElement>(null);

  const refreshAll = useCallback(async () => {
    setError(null);
    try {
      const [h, r, e, p] = await Promise.all([
        getJson<ChatMessage[]>("/api/chat/history?limit=200"),
        getJson<Reminder[]>("/api/reminders"),
        getJson<CalendarEvent[]>("/api/events"),
        getJson<Preference[]>("/api/preferences"),
      ]);
      setHistory(h);
      setReminders(r);
      setEvents(e);
      setPrefs(p);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load data");
    }
  }, []);

  useEffect(() => {
    void refreshAll();
  }, [refreshAll]);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [history, sending]);

  const displayMessages = useMemo(() => {
    return history.filter((m) => m.role === "user" || m.role === "assistant");
  }, [history]);

  async function sendMessage() {
    const msg = input.trim();
    if (!msg || sending) return;
    setInput("");
    setSending(true);
    setError(null);
    try {
      const res = await postJson<{ reply: string; intent: string | null }>("/api/chat", {
        message: msg,
      });
      setHistory((prev) => [
        ...prev,
        {
          id: Date.now(),
          role: "user",
          content: msg,
          intent: null,
          created_at: new Date().toISOString(),
        },
        {
          id: Date.now() + 1,
          role: "assistant",
          content: res.reply,
          intent: res.intent,
          created_at: new Date().toISOString(),
        },
      ]);
      await refreshAll();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Chat failed");
    } finally {
      setSending(false);
    }
  }

  async function completeReminder(id: number) {
    try {
      await patchJson(`/api/reminders/${id}/complete`, {});
      await refreshAll();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Update failed");
    }
  }

  async function removeReminder(id: number) {
    try {
      await deleteJson(`/api/reminders/${id}`);
      await refreshAll();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Delete failed");
    }
  }

  async function removeEvent(id: number) {
    try {
      await deleteJson(`/api/events/${id}`);
      await refreshAll();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Delete failed");
    }
  }

  async function removePref(id: number) {
    try {
      await deleteJson(`/api/preferences/${id}`);
      await refreshAll();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Delete failed");
    }
  }

  return (
    <div className="app">
      <aside className="sidebar">
        <div className="brand">
          <span className="brand-mark" aria-hidden />
          <div>
            <div className="brand-title">Virtual Assistant</div>
            <div className="brand-sub">NLP · Schedule · Memory</div>
          </div>
        </div>
        <nav className="nav">
          {(
            [
              ["chat", "Assistant"],
              ["reminders", "Reminders"],
              ["calendar", "Calendar"],
              ["memory", "Memory"],
            ] as const
          ).map(([id, label]) => (
            <button
              key={id}
              type="button"
              className={`nav-btn ${tab === id ? "active" : ""}`}
              onClick={() => setTab(id)}
            >
              {label}
            </button>
          ))}
        </nav>
        <div className="sidebar-foot">
          <p className="hint">
            Natural language in chat: reminders, events, preferences. Optional LLM via{" "}
            <code>LLM_API_KEY</code>.
          </p>
        </div>
      </aside>

      <main className="main">
        {error ? <div className="banner error">{error}</div> : null}

        {tab === "chat" ? (
          <section className="panel chat-panel">
            <header className="panel-head">
              <h1>Conversation</h1>
              <p className="panel-desc">
                Ask questions, set reminders, schedule events, or teach the assistant your preferences.
              </p>
            </header>
            <div className="messages">
              {displayMessages.length === 0 ? (
                <div className="empty">
                  <p>No messages yet. Try:</p>
                  <ul>
                    <li>Remind me to email the report tomorrow at 9am</li>
                    <li>What&apos;s on my schedule today?</li>
                    <li>Remember that I prefer short bullet answers</li>
                    <li>help</li>
                  </ul>
                </div>
              ) : null}
              {displayMessages.map((m) => (
                <div key={m.id} className={`bubble ${m.role}`}>
                  <div className="bubble-meta">{m.role === "user" ? "You" : "Assistant"}</div>
                  <div className="bubble-body">
                    {m.content.split("\n").map((line, idx) => (
                      <p key={idx}>
                        <BoldText text={line || " "} />
                      </p>
                    ))}
                  </div>
                  {m.intent ? <span className="intent-pill">{m.intent}</span> : null}
                </div>
              ))}
              <div ref={bottomRef} />
            </div>
            <form
              className="composer"
              onSubmit={(e) => {
                e.preventDefault();
                void sendMessage();
              }}
            >
              <input
                className="composer-input"
                placeholder="Type a message…"
                value={input}
                onChange={(e) => setInput(e.target.value)}
                disabled={sending}
              />
              <button type="submit" className="composer-send" disabled={sending || !input.trim()}>
                {sending ? "…" : "Send"}
              </button>
            </form>
          </section>
        ) : null}

        {tab === "reminders" ? (
          <section className="panel">
            <header className="panel-head">
              <h1>Reminders</h1>
              <p className="panel-desc">Synced with the assistant and REST API.</p>
            </header>
            <ul className="card-list">
              {reminders.map((r) => (
                <li key={r.id} className={`card ${r.completed ? "muted" : ""}`}>
                  <div>
                    <div className="card-title">{r.title}</div>
                    <div className="card-meta">{formatDt(r.due_at)}</div>
                  </div>
                  <div className="card-actions">
                    {!r.completed ? (
                      <button type="button" className="btn small" onClick={() => void completeReminder(r.id)}>
                        Done
                      </button>
                    ) : null}
                    <button type="button" className="btn small ghost" onClick={() => void removeReminder(r.id)}>
                      Delete
                    </button>
                  </div>
                </li>
              ))}
              {reminders.length === 0 ? <li className="empty-inline">No reminders.</li> : null}
            </ul>
          </section>
        ) : null}

        {tab === "calendar" ? (
          <section className="panel">
            <header className="panel-head">
              <h1>Calendar</h1>
              <p className="panel-desc">Events created from chat or API.</p>
            </header>
            <ul className="card-list">
              {events.map((ev) => (
                <li key={ev.id} className="card">
                  <div>
                    <div className="card-title">{ev.title}</div>
                    <div className="card-meta">{formatDt(ev.start_at)}</div>
                    {ev.location ? <div className="card-sub">{ev.location}</div> : null}
                  </div>
                  <div className="card-actions">
                    <button type="button" className="btn small ghost" onClick={() => void removeEvent(ev.id)}>
                      Delete
                    </button>
                  </div>
                </li>
              ))}
              {events.length === 0 ? <li className="empty-inline">No events.</li> : null}
            </ul>
          </section>
        ) : null}

        {tab === "memory" ? (
          <section className="panel">
            <header className="panel-head">
              <h1>Learned preferences</h1>
              <p className="panel-desc">
                Statements you asked the assistant to remember inform future replies (included in the LLM system
                context when configured).
              </p>
            </header>
            <ul className="card-list">
              {prefs.map((pr) => (
                <li key={pr.id} className="card">
                  <div>
                    <div className="card-title">
                      <span className="pill">{pr.key}</span> {pr.value}
                    </div>
                    <div className="card-meta">{formatDt(pr.updated_at)}</div>
                  </div>
                  <div className="card-actions">
                    <button type="button" className="btn small ghost" onClick={() => void removePref(pr.id)}>
                      Forget
                    </button>
                  </div>
                </li>
              ))}
              {prefs.length === 0 ? <li className="empty-inline">No saved preferences yet.</li> : null}
            </ul>
          </section>
        ) : null}
      </main>
    </div>
  );
}
