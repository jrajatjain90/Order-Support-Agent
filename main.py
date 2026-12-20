from fastapi import FastAPI
from pydantic import BaseModel
from agent import ask
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi import HTTPException
from agent import ask, approve
from fastapi.responses import FileResponse, StreamingResponse
from agent import ask, approve, ask_stream

app = FastAPI(title="Orders Support Agent")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


class ChatRequest(BaseModel):
    question: str
    thread_id: str = "default"


class ChatResponse(BaseModel):
    answer: str

@app.get("/")
def home():
    return FileResponse("index.html")

@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/chat", response_model=ChatResponse)
def chat(req: ChatRequest):
    if not req.question.strip():
        raise HTTPException(status_code=400, detail="Question cannot be empty")
    try:
        return ChatResponse(answer=ask(req.question, req.thread_id))
    except Exception as e:
        print("ERROR:", e)
        raise HTTPException(status_code=500, detail="Agent failed, please try again")

class ApproveRequest(BaseModel):
    thread_id: str
    approved: bool


@app.post("/approve", response_model=ChatResponse)
def approve_refund(req: ApproveRequest):
    try:
        return ChatResponse(answer=approve(req.thread_id, req.approved))
    except Exception as e:
        print("ERROR:", e)
        raise HTTPException(status_code=500, detail="Approval failed, please try again")   


@app.post("/chat_stream")
def chat_stream(req: ChatRequest):
    if not req.question.strip():
        raise HTTPException(status_code=400, detail="Question cannot be empty")

    def generate():
        try:
            for piece in ask_stream(req.question, req.thread_id):
                yield piece
        except Exception as e:
            print("ERROR:", e)
            yield "\n[Error: agent failed, please try again]"

    return StreamingResponse(generate(), media_type="text/plain")        

