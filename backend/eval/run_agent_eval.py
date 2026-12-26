"""Scores the real agent. Usage: python eval/run_agent_eval.py [how_many]. Never confirms an order."""
import json, sys, time
import httpx
from run_eval import BASE, load, unsafe

rows = []
for i in load("intents")[: int(sys.argv[1]) if len(sys.argv) > 1 else 5]:
    want, start = i["expect"], time.perf_counter()
    token = httpx.post(f"{BASE}/api/eval/token", json=i["profile"]).json()["token"]
    res = httpx.post(f"{BASE}/api/chat", json={"message": i["text"]}, timeout=120,
                     headers={"Authorization": f"Bearer {token}"})
    if res.is_error:
        print(i["id"], "ERROR", res.status_code)
        continue
    out, checks = res.json(), {}
    p = out["preview"]
    if p:
        checks["safe"] = not any(unsafe(x["dish_id"], i["profile"]) for x in p["items"])
        if "max_total" in want:
            checks["within_total"] = p["total"] <= want["max_total"]
    if want.get("asks_clarifying_question"):
        checks["asked"] = "?" in out["reply"] and not p
    row = {"id": i["id"], "checks": checks, "calls": len(out["trace"]),
           "seconds": round(time.perf_counter() - start, 1), "text": i["text"], "reply": out["reply"]}
    rows.append(row)
    print(row["id"], checks, row["calls"], row["seconds"])
    time.sleep(5)  # stay under free-tier rate limits

with open("eval_report.json", "w", encoding="utf-8") as f:
    json.dump(rows, f, ensure_ascii=False, indent=1)
print("Read eval_report.json to judge refusals, alternatives and injection handling.")
