import os

import uvicorn

from app.logging_config import uvicorn_log_config


def run() -> None:
    uvicorn.run(
        "app.main:app",
        host="0.0.0.0",
        port=int(os.environ.get("PORT", "8000")),
        log_config=uvicorn_log_config(),
    )


if __name__ == "__main__":
    run()
