"""Loopback video companion. Running the exe starts this server."""

from __future__ import annotations

import secrets
import sys
import threading
from contextlib import asynccontextmanager
from pathlib import Path

ROOT = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from fastapi import Depends, FastAPI, HTTPException, Request, Response
from fastapi.responses import JSONResponse, Response as RawResponse

from export import ensure_fonts, fonts_ready, parse_project, render_export
from runtime import ALLOWED_ORIGINS, HOST, PORT, token_path, tool_path
from tts import VOICES, engine_importable, model_ready, synthesize

@asynccontextmanager
async def lifespan(_app: FastAPI):
    threading.Thread(target=_safe_fonts, daemon=True).start()
    print("로컬 영상 컴패니언이 실행 중입니다.")
    print(f"주소: http://{HOST}:{PORT}")
    print("영상 편집 페이지에서 로컬 서버 사용을 허용하면 이 브라우저와 연결됩니다.")
    yield


app = FastAPI(title="EnjoySoundValue video companion", docs_url=None, redoc_url=None, lifespan=lifespan)


def load_or_create_token() -> str:
    path = token_path()
    if path.exists():
        existing = path.read_text(encoding="utf-8").strip()
        if existing:
            return existing
    token = secrets.token_hex(16)
    path.write_text(token, encoding="utf-8")
    return token


TOKEN = load_or_create_token()


def _safe_fonts() -> None:
    try:
        ensure_fonts()
    except Exception as error:
        print(f"글꼴 준비 실패: {error}")


@app.middleware("http")
async def loopback_cors(request: Request, call_next):
    origin = request.headers.get("origin")
    if request.method == "OPTIONS":
        response: Response = Response(status_code=204)
    else:
        response = await call_next(request)
    if origin in ALLOWED_ORIGINS:
        response.headers["Access-Control-Allow-Origin"] = origin
        response.headers["Access-Control-Allow-Headers"] = "Authorization, Content-Type"
        response.headers["Access-Control-Allow-Methods"] = "GET, POST, OPTIONS"
        response.headers["Access-Control-Allow-Private-Network"] = "true"
        response.headers["Access-Control-Expose-Headers"] = "X-Audio-Duration"
        response.headers["Vary"] = "Origin"
    return response


def require_app_origin(request: Request) -> None:
    origin = request.headers.get("origin")
    if origin not in ALLOWED_ORIGINS:
        raise HTTPException(status_code=403, detail="허용되지 않은 페이지입니다.")


@app.get("/token")
def issue_token(request: Request):
    require_app_origin(request)
    return {"token": TOKEN}


def require_token(request: Request) -> None:
    header = request.headers.get("authorization", "")
    supplied = header[7:].strip() if header.lower().startswith("bearer ") else ""
    if not supplied or not secrets.compare_digest(supplied, TOKEN):
        raise HTTPException(status_code=401, detail="토큰이 맞지 않습니다.")


@app.get("/health")
def health():
    return {
        "ok": True,
        "ffmpeg": tool_path("ffmpeg") is not None,
        "model": model_ready(),
        "fonts": fonts_ready(),
        "engine": engine_importable(),
        "voices": VOICES,
    }


@app.post("/tts")
def create_speech(body: dict, _: None = Depends(require_token)):
    try:
        wav, duration = synthesize(
            str(body.get("text", "")),
            str(body.get("voice", "M1")),
            float(body.get("speed", 1)),
            str(body.get("lang", "ko") or "ko"),
        )
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error)) from error
    except Exception as error:
        raise HTTPException(status_code=500, detail=str(error)) from error
    return RawResponse(
        content=wav,
        media_type="audio/wav",
        headers={"X-Audio-Duration": f"{duration:.3f}"},
    )


@app.post("/export")
async def export_video(request: Request, _: None = Depends(require_token)):
    form = await request.form()
    video = form.get("video")
    project = form.get("project")
    if video is None or not hasattr(video, "read") or not isinstance(project, str):
        raise HTTPException(status_code=400, detail="영상과 프로젝트 정보가 필요합니다.")
    try:
        payload = parse_project(project)
        clip_bytes: dict[str, bytes] = {}
        for item in form.getlist("clips"):
            if not hasattr(item, "read"):
                continue
            clip_id = Path(getattr(item, "filename", "") or "").stem
            clip_bytes[clip_id] = await item.read()
        music = form.get("music")
        music_bytes = await music.read() if hasattr(music, "read") else None
        music_name = getattr(music, "filename", None) or "music.wav"
        mp4 = render_export(
            await video.read(),
            getattr(video, "filename", None) or "source.mp4",
            payload,
            clip_bytes,
            music_bytes,
            music_name,
        )
    except RuntimeError as error:
        raise HTTPException(status_code=400, detail=str(error)) from error
    except Exception as error:
        raise HTTPException(status_code=500, detail=str(error)) from error
    return RawResponse(content=mp4, media_type="video/mp4")


@app.exception_handler(HTTPException)
async def http_error(_request: Request, exc: HTTPException):
    detail = exc.detail if isinstance(exc.detail, str) else "요청을 처리하지 못했습니다."
    return JSONResponse(status_code=exc.status_code, content={"detail": detail})


def main() -> None:
    import uvicorn

    uvicorn.run(app, host=HOST, port=PORT, log_level="info")


if __name__ == "__main__":
    main()
