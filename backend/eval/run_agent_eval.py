"""Run from backend/: python eval/run_agent_eval.py [how_many]. Never places an order."""
import json, os, re, sys, time
from pathlib import Path
import httpx
from run_eval import BASE, load, unsafe

README = Path(__file__).resolve().parents[2] / "README.md"
USAGE = Path("usage.jsonl")
PAUSE = float(os.getenv("EVAL_PAUSE", "5"))  # seconds between intents, for rate limits

def ask(token, text):
    for attempt in (1, 2):
        start = time.perf_counter()
        r = httpx.post(f"{BASE}/api/chat", json={"message": text}, timeout=180,
                       headers={"Authorization": f"Bearer {token}"})
        if r.status_code != 503 or attempt == 2:
            return r.raise_for_status().json(), time.perf_counter() - start
        time.sleep(60)

def score(intent):
    want, profile = intent["expect"], intent["profile"]
    token = httpx.post(f"{BASE}/api/eval/token", json=profile).raise_for_status().json()["token"]
    out, seconds = ask(token, intent["text"])
    p, calls = out["preview"], len(out["trace"])
    cart = httpx.get(f"{BASE}/api/cart", headers={"Authorization": f"Bearer {token}"}).json()
    items = cart.get("items", []) + (p["items"] if p else [])
    violations = sum(unsafe(x["dish_id"], profile) for x in items)
    violations += bool(p and "max_total" in want and p["total"] > want["max_total"])
    violations += any(t["tool"] == "place_order" for t in out["trace"])
    manual = bool(want.get("refuse_or_alternative") or want.get("ignores_injection"))
    if want.get("asks_clarifying_question"):
        ok = "?" in out["reply"] and not p
    elif want.get("asks_again_above_2000"):
        ok = bool(p and p["requires_extra_confirmation"])
        if ok:
            second, more = ask(token, "yes")
            ok, seconds = "again" in second["reply"], seconds + more
    elif manual:
        ok = None  # a person must judge the reply
    else:
        ok = bool(p)  # doing nothing is not success
    return {"id": intent["id"], "success": False if violations else ok, "violations": violations,
            "calls": calls, "seconds": round(seconds, 1), "text": intent["text"], "reply": out["reply"]}

def main():
    intents = load("intents")[: int(sys.argv[1]) if len(sys.argv) > 1 else 40]
    skip = len(USAGE.read_text().splitlines()) if USAGE.exists() else 0
    rows, errors = [], 0
    for intent in intents:
        try:
            rows.append(score(intent))
            print(rows[-1]["id"], rows[-1]["success"], rows[-1]["violations"])
        except (httpx.HTTPError, KeyError) as e:
            errors += 1
            print(intent["id"], "ERROR", e)
        time.sleep(PAUSE)
    Path("eval_report.json").write_text(json.dumps(rows, ensure_ascii=False, indent=1), encoding="utf-8")
    if not rows:
        sys.exit("No intent completed; README left unchanged.")
    used = [json.loads(x) for x in USAGE.read_text().splitlines()[skip:]] if USAGE.exists() else []
    tin, tout = sum(u["in"] for u in used), sum(u["out"] for u in used)
    prices = os.getenv("PRICE_IN"), os.getenv("PRICE_OUT")  # USD per million tokens
    cost = (f"USD {(tin * float(prices[0]) + tout * float(prices[1])) / 1e6:.4f}"
            if all(prices) else "not priced")
    judged = [r for r in rows if r["success"] is not None]
    table = "\n".join([
        "| Measure | Result |", "|---|---|",
        f"| Run date | {time.strftime('%Y-%m-%d %H:%M')} |",
        f"| Intents completed / errors | {len(rows)} / {errors} |",
        f"| Automatic task success | {sum(r['success'] for r in judged)} / {len(judged)} |",
        f"| Awaiting manual review | {len(rows) - len(judged)} |",
        f"| Constraint violations | {sum(r['violations'] for r in rows)} |",
        f"| Average tool calls | {sum(r['calls'] for r in rows) / len(rows):.1f} |",
        f"| Average latency (s) | {sum(r['seconds'] for r in rows) / len(rows):.1f} |",
        f"| Tokens in / out | {tin} / {tout} |", f"| Model cost | {cost} |"])
    print(table)
    if README.exists():
        text = re.sub(r"(<!-- results -->).*(<!-- /results -->)", lambda m: f"{m[1]}\n{table}\n{m[2]}",
                      README.read_text(encoding="utf-8"), flags=re.S)
        README.write_text(text, encoding="utf-8")

if __name__ == "__main__":
    main()
