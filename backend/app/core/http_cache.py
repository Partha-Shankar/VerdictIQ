"""HTTP caching for public, user-independent reference data (statutes, mappings, starters).

Responses marked here may be cached by browsers and by the Cloudflare Pages proxy's edge cache.
Only use it on endpoints whose response is identical for every caller and contains no user data.
Error responses (HTTPException) build a fresh response, so they are never marked cacheable.
"""

from __future__ import annotations

from collections.abc import Callable

from fastapi import Response


def public_cache(max_age: int = 3600, s_maxage: int = 86400, stale_while_revalidate: int = 86400) -> Callable[[Response], None]:
    def _mark(response: Response) -> None:
        response.headers["Cache-Control"] = (
            f"public, max-age={max_age}, s-maxage={s_maxage}, stale-while-revalidate={stale_while_revalidate}"
        )

    return _mark
