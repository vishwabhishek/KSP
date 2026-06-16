import os
import asyncio
from llama_index.core import Settings
from llama_index.core.agent import ReActAgent
from llama_index.llms.gemini import Gemini
from llama_index.embeddings.huggingface import HuggingFaceEmbedding
from llama_index.core.tools import FunctionTool

# Init Embed Model
embed = HuggingFaceEmbedding(
    model_name="sentence-transformers/all-MiniLM-L6-v2",
    trust_remote_code=False,
    cache_folder=".hf_cache",
)
Settings.embed_model = embed

API_KEY = os.getenv("GEMINI_API_KEY")
llm = Gemini(model="models/gemini-2.5-flash-lite", api_key=API_KEY)
Settings.llm = llm

# Dummy Tool
def calculate_threat(area: str) -> str:
    """Calculate the crime threat score for an area."""
    return f"Threat score for {area} is 84.6 (CRITICAL)"

tool = FunctionTool.from_defaults(fn=calculate_threat)

agent = ReActAgent(
    tools=[tool],
    llm=llm,
    verbose=True
)

async def test():
    handler = agent.run(user_msg="Check the threat score for Hubballi and tell me if it is critical.")
    print("Handler methods:", dir(handler))
    
    # Let's inspect the stream of events
    if hasattr(handler, "stream_events"):
        print("Has stream_events!")
        # We can run a task to consume events
        async def consume():
            async for ev in handler.stream_events():
                print("Event type:", type(ev))
                print("Event str:", str(ev))
        
        await asyncio.gather(handler, consume())

asyncio.run(test())
