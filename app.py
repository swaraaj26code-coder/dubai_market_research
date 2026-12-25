"""Entry point that Vercel looks for. Run locally with: uvicorn app:app --reload"""

from dvi.web import app

__all__ = ["app"]
