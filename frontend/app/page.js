"use client";
import { useEffect, useState } from "react";

const ALLERGENS = ["dairy", "egg", "gluten", "peanut", "shellfish", "soy", "tree_nut"];
const STAGES = ["PLACED", "ACCEPTED", "PREPARING", "OUT_FOR_DELIVERY", "DELIVERED"];
const CITIES = ["Bengaluru", "Mumbai", "Delhi", "Hyderabad", "Chennai", "Pune"];

async function api(path, token, body, method) {
  const res = await fetch("/api" + path, {
    method: method || (body ? "POST" : "GET"),
    headers: { "Content-Type": "application/json", ...(token && { Authorization: "Bearer " + token }) },
    body: body && JSON.stringify(body),
  });
  const data = await res.json().catch(() => ({}));
  if (!res.ok) throw new Error(typeof data.detail === "string" ? data.detail : "Request failed (" + res.status + ")");
  return data;
}

function stripAsterisks(s) {
  return String(s ?? "").replace(/\*{1,2}/g, "");
}

function formatInline(text) {
  const clean = String(text ?? "");
  const parts = clean.split(/(\*\*[^*]+\*\*|\*[^*\n]+\*)/g);
  return parts.map((part, idx) => {
    if (part.startsWith("**") && part.endsWith("**") && part.length > 4) {
      return <strong key={idx}>{part.slice(2, -2)}</strong>;
    }
    if (part.startsWith("*") && part.endsWith("*") && part.length > 2) {
      return <em key={idx}>{part.slice(1, -1)}</em>;
    }
    return <span key={idx}>{stripAsterisks(part)}</span>;
  });
}

function parseGenieReply(text) {
  const lines = String(text ?? "").split("\n");
  const intro = [];
  const items = [];
  const outro = [];
  let mode = "intro";

  for (const raw of lines) {
    const line = raw.trim();
    if (!line) continue;
    const bulletMatch = line.match(/^(?:[-*•]+|\d+[.)])\s+(.+)$/);
    if (bulletMatch) {
      mode = "items";
      const body = bulletMatch[1];
      const match = body.match(/^\*\*(.+?)\*\*\s+from\s+([^(]+?)(?:\s*\((.+)\))?$/i);
      if (match) {
        items.push({
          raw: stripAsterisks(body),
          dish: stripAsterisks(match[1].trim()),
          restaurant: stripAsterisks(match[2].trim()),
          meta: stripAsterisks((match[3] || "").trim()),
        });
      } else {
        const cleanBody = stripAsterisks(body);
        items.push({ raw: cleanBody, dish: cleanBody, restaurant: "", meta: "" });
      }
    } else if (mode === "items" && /^(would you like|want me to|can i add|reply|let me know)/i.test(line)) {
      mode = "outro";
      outro.push(line);
    } else if (mode === "items") {
      outro.push(line);
    } else {
      intro.push(line);
    }
  }
  return { intro, items, outro };
}

function Auth({ onToken }) {
  const [isNew, setNew] = useState(true);
  const [error, setError] = useState("");
  async function submit(e) {
    e.preventDefault();
    const f = new FormData(e.target);
    const body = { email: f.get("email"), password: f.get("password") };
    if (isNew) Object.assign(body, { diet: f.get("diet"), city: f.get("city"), address: f.get("address"),
      allergens: f.getAll("allergens"), budget: Number(f.get("budget")) || null });
    try { onToken((await api(isNew ? "/auth/signup" : "/auth/login", null, body)).token); }
    catch (err) { setError(err.message); }
  }
  return (
    <main className="auth">
      <div className="auth-form">
        <form onSubmit={submit}>
          <div className="brand">Twiggy Genie</div>
          <div>
            <h1>{isNew ? "Create your account" : "Welcome back"}</h1>
            <p className="muted">{isNew ? "Tell Genie how you eat." : "Log in to order with Genie."}</p>
          </div>
          <label>Email<input name="email" type="email" autoComplete="email" required /></label>
          <label>Password<input name="password" type="password" placeholder="At least 8 characters" minLength={8}
            autoComplete={isNew ? "new-password" : "current-password"} required /></label>
          {isNew && <>
            <div className="pair">
              <label>Diet<select name="diet">{["veg", "jain", "eggetarian", "nonveg"].map(d => <option key={d}>{d}</option>)}</select></label>
              <label>City<select name="city">{CITIES.map(c => <option key={c}>{c}</option>)}</select></label>
            </div>
            <div className="pair">
              <label>Delivery address<input name="address" /></label>
              <label>Budget in ₹<input name="budget" type="number" min="1" placeholder="Optional" /></label>
            </div>
            <fieldset><legend>Allergies</legend><div className="chips">{ALLERGENS.map(a =>
              <label className="chip" key={a}><input type="checkbox" name="allergens" value={a} />
                <span>{a.replace("_", " ")}</span></label>)}</div></fieldset>
          </>}
          {error && <p className="error" role="alert">{error}</p>}
          <button className="primary">{isNew ? "Create account" : "Log in"}</button>
          <button type="button" className="link" onClick={() => { setNew(!isNew); setError(""); }}>
            {isNew ? "I already have an account" : "Create a new account"}</button>
        </form>
      </div>
      <div className="hero">
        <img src="/twiggy-genie.png" alt="Twiggy Genie mascot" />
        <p>Your AI food-ordering genie: spicy, budget-friendly and allergy-aware.</p>
      </div>
    </main>
  );
}

function Img({ src, className, alt = "", fallback = "🍽️" }) {
  const [bad, setBad] = useState(false);
  return bad ? <span className={className + " noimg"}>{fallback}</span>
    : <img className={className} src={src} alt={alt} onError={() => setBad(true)} />;
}
const picture = c => "/food/" + c.toLowerCase().replaceAll(" ", "-") + ".jpg";

function Discover({ token, busy, onAsk, onAdd }) {
  const [places, setPlaces] = useState(null);
  useEffect(() => { api("/search", token).then(setPlaces).catch(() => setPlaces([])); }, []);
  if (!places) return <p className="muted">Loading suggestions…</p>;
  if (!places.length) return <p className="muted">Nothing suitable is open right now.</p>;
  return <>
    <h3>Suggested dishes</h3>
    <div className="feed">{places.slice(0, 4).map(r => { const d = r.dishes[0]; return (
      <div className="card" key={d.id}><Img className="thumb" src={picture(r.cuisine)} />
        <b>{d.name}</b><span className="muted">{r.name}</span>
        <span className="tags">₹{d.price} | {d.eta_minutes} min | {d.veg_type}</span>
        <div className="row"><button disabled={busy} onClick={() => onAdd(d.id)}>Add to cart</button>
          <button disabled={busy} onClick={() => onAsk(`Tell me about ${d.name} from ${r.name}`)}>Ask Genie</button></div>
      </div>); })}</div>
    <h3>Popular restaurants</h3>
    <div className="feed">{places.slice(0, 4).map(r => (
      <button className="card" key={r.id} disabled={busy} onClick={() => onAsk(`Show me dishes from ${r.name}`)}>
        <Img className="thumb" src={picture(r.cuisine)} /><b>{r.name}</b>
        <span className="tags">{r.cuisine} | {r.rating} ★</span></button>))}</div>
  </>;
}

function Genie({ token }) {
  const [log, setLog] = useState([]);
  const [text, setText] = useState("");
  const [busy, setBusy] = useState(false);
  const [waiting, setWaiting] = useState(false);
  const [cart, setCart] = useState({ items: [], total: 0 });
  const [order, setOrder] = useState(null);
  const [error, setError] = useState("");

  const loadCart = () => api("/cart", token).then(setCart).catch(e => setError(e.message));
  useEffect(() => { loadCart(); }, []);
  useEffect(() => {
    if (!order || ["DELIVERED", "CANCELLED"].includes(order.status)) return;
    const t = setTimeout(() => api("/orders/" + order.order_id, token)
      .then(setOrder).catch(e => { setError(e.message); setOrder({ ...order }); }), 3000);
    return () => clearTimeout(t);
  }, [order]);

  async function send(message) {
    if (!message.trim() || busy) return;
    setBusy(true); setError(""); setText(""); setWaiting(false);
    setLog(l => [...l, { who: "You", text: message }]);
    try {
      const r = await api("/chat", token, { message });
      setLog(l => [...l, { who: "Genie", text: r.reply, trace: r.trace, chips: r.suggestions }]);
      setWaiting(r.awaiting_confirmation);
      const id = r.trace.some(t => t.tool === "place_order" && t.ok) && r.reply.match(/ID: (\w+)/);
      if (id) setOrder(await api("/orders/" + id[1], token));
    } catch (e) { setError(e.message); }
    await loadCart();
    setBusy(false);
  }
  async function add(dish_id) {
    setWaiting(false); setError("");
    const have = cart.items.find(i => i.dish_id === dish_id)?.qty || 0;
    try { await api("/cart", token, { dish_id, quantity: have + 1 }, "PUT"); }
    catch (e) { setError(e.message); }
    loadCart();
  }
  async function remove(dish_id) {
    setWaiting(false);
    try { await api("/cart", token, { dish_id, quantity: 0 }, "PUT"); }
    catch (e) { setError(e.message); }
    loadCart();
  }

  const stage = order ? STAGES.indexOf(order.status) : -1;
  return (
    <main className="app">
      <section className="chat">
        <div className="log" aria-live="polite">
          {log.length === 0 ? <><p className="muted">Try “What’s a quick, allergy-safe meal near me?”.</p>
            <Discover token={token} busy={busy} onAsk={send} onAdd={add} /></>
            : <details><summary>Browse suggestions</summary><Discover token={token} busy={busy} onAsk={send} onAdd={add} /></details>}
          {log.map((m, i) => {
            if (m.who === "You") {
              return <div className="bubble you" key={i}>{m.text}</div>;
            }
            const parsed = parseGenieReply(m.text);
            return (
              <div className="bubble genie" key={i}>
                {parsed.intro.map((line, li) => <div key={"in" + li}>{formatInline(line)}</div>)}
                {parsed.items.length > 0 && (
                  <div className="chat-list" style={{ display: "flex", flexDirection: "column", gap: 8, margin: "8px 0" }}>
                    {parsed.items.map((item, j) => (
                      <div
                        key={j}
                        className="chat-item"
                        style={{
                          display: "flex",
                          alignItems: "center",
                          justifyContent: "space-between",
                          gap: 10,
                          padding: "8px 10px",
                          borderRadius: 10,
                          background: "rgba(255,255,255,0.7)",
                        }}
                      >
                        <div>
                          <div>
                            <strong>{item.dish}</strong>
                            {item.restaurant ? <span className="muted"> · {item.restaurant}</span> : null}
                          </div>
                          {item.meta ? <div className="muted" style={{ fontSize: 12 }}>{item.meta}</div>
                            : !item.restaurant ? <div>{formatInline(item.raw)}</div> : null}
                        </div>
                        <button
                          type="button"
                          className="primary"
                          disabled={busy}
                          aria-label={`Add ${item.dish} to cart`}
                          onClick={() => send(`Add ${item.dish}${item.restaurant ? ` from ${item.restaurant}` : ""} to cart`)}
                          style={{ minWidth: 34, height: 34, padding: 0, fontSize: 18, lineHeight: 1 }}
                        >
                          +
                        </button>
                      </div>
                    ))}
                  </div>
                )}
                {parsed.outro.map((line, li) => <div key={"out" + li}>{formatInline(line)}</div>)}
                {m.chips?.map(c => <button className="chipbtn" key={c} disabled={busy} onClick={() => send(c)}>{c}</button>)}
              </div>
            );
          })}
          {busy && <p className="muted">Genie is working…</p>}
          {error && <p className="error" role="alert">{error}</p>}
          {waiting && <button className="primary confirm" onClick={() => send("yes")} disabled={busy}>Yes, confirm</button>}
        </div>
        <form className="composer" onSubmit={e => { e.preventDefault(); send(text); }}>
          <input value={text} onChange={e => setText(e.target.value)} aria-label="Message" placeholder="What would you like to eat?" />
          <button className="primary" disabled={busy}>Send</button>
        </form>
      </section>
      <aside>
        <div className="card"><h3>Cart</h3>
          {cart.items.length === 0 && <p className="muted">Your cart is empty. Ask Genie for a dish.</p>}
          {cart.items.map(i => <div className="row" key={i.dish_id}>
            <span>{i.qty} × {i.name}</span>
            <span className="row">₹{i.qty * i.price}
              <button onClick={() => remove(i.dish_id)} disabled={busy}>Remove</button></span>
          </div>)}
          <div className="row total"><span>Total</span><span>₹{cart.total}</span></div>
        </div>
        {order && <div className="card"><h3>Order</h3><p>{order.restaurant}</p>
          {order.status === "CANCELLED" ? <p className="error">Order cancelled</p> :
            <ol className="steps">{STAGES.map((s, i) => <li key={s} aria-current={i === stage ? "step" : undefined}
              className={(i <= stage ? "done" : "") + (i === stage ? " now" : "")}>
              {(s[0] + s.slice(1).toLowerCase()).replaceAll("_", " ")}</li>)}</ol>}
          {["PLACED", "ACCEPTED"].includes(order.status) && <button className="danger" onClick={() =>
            api("/orders/" + order.order_id + "/cancel", token, null, "POST").then(setOrder)
              .catch(e => setError(e.message))}>Cancel order</button>}
        </div>}
      </aside>
    </main>
  );
}

export default function Page() {
  const [token, setToken] = useState("");
  return token
    ? <><header><div className="brand"><Img className="logo" src="/twiggy-genie.png" fallback="🧞" />Twiggy Genie</div><button onClick={() => setToken("")}>Log out</button></header>
        <Genie token={token} /></>
    : <Auth onToken={setToken} />;
}