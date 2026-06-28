import json
from fastapi import FastAPI
from fastapi import Request
from mangum import Mangum
from fastapi.middleware.cors import CORSMiddleware
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from src.app.api.v1.agent_router import router as agent_router
from src.utils.logger import logger
from src.db.postgresql_driver import test_db_connection, get_engine

app = FastAPI()

origins = [
    "*"
]

app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(agent_router)


handler = Mangum(app)

@app.middleware("http")
async def log_request_body(request: Request, call_next):
    if request.method == "POST":
        body = await request.body()
        print("--- RAW INCOMING JSON ---")
        try:
            print(json.dumps(json.loads(body), indent=2))
        except:
            print(body.decode())
        print("-------------------------")
    response = await call_next(request)
    return response

@app.get("/")
async def root():
    return {"message": "Welcome to the Traffic Congestion Visualization Agent!"}

@app.get("/health")
async def health():
    return {"status": "The server is healthy"}

@app.get("/db-health")
async def db_health():
    if test_db_connection(get_engine()):
        return {"status": "The database is healthy"}
    else:
        return {"status": "The database is unhealthy"}

@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request, exc):
    errors = exc.errors()
    # Fix 500 error: 'bytes' object is not JSON serializable
    for error in errors:
        if "input" in error and isinstance(error["input"], bytes):
            try:
                error["input"] = error["input"].decode()
            except:
                error["input"] = str(error["input"])
    
    print(f"DEBUG ERROR: {errors}") 
    return JSONResponse(status_code=422, content={"detail": errors})

if __name__ == "__main__":
    logger.info("Starting the server")
    import uvicorn
    uvicorn.run("main:app",reload=True, host="127.0.0.1", port=8000)