import os
from openai import OpenAI
from dotenv import load_dotenv

load_dotenv()
FUELIX_API_KEY = os.environ.get("FUELIX_API_KEY")


client = OpenAI(
    base_url="https://api.fuelix.ai/v1",
    api_key=FUELIX_API_KEY,
)

history = [{"role": "system", "content": "You are a helpful banking assistant."}]
print("Chatbot ready. Type 'quit' to exit.")
while True:
    user = input("You: ")
    if user.lower() == "quit":
        break
    history.append({"role": "user", "content": user})
    resp = client.chat.completions.create(
        model="claude-sonnet-4-5",
        messages=history,
    )
    reply = resp.choices[0].message.content
    history.append({"role": "assistant", "content": reply})
    print("Bot:", reply)