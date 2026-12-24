import asyncio, json, os
import asyncpg
from dotenv import load_dotenv
from google import genai

load_dotenv()

for name in ["restaurants", "dishes", "intents"]:
    with open(f"data/raw/{name}.json", encoding="utf-8") as f:
        print(name, len(json.load(f)))

async def check_db():
    url = os.environ["DATABASE_URL"].replace("+asyncpg", "")
    conn = await asyncpg.connect(url)
    print("database OK")
    await conn.close()

asyncio.run(check_db())

client = genai.Client()
reply = client.models.generate_content(
    model=os.environ["GEMINI_MODEL"], contents="Reply with OK"
)
print("model:", reply.text)