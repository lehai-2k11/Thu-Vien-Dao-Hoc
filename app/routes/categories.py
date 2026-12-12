from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import HTMLResponse

from app.database import fetch_all, fetch_one
from app.views import templates

router = APIRouter()


@router.get("/chuyen-muc", response_class=HTMLResponse)
def category_index(request: Request):
    try:
        items = fetch_all(
            """
            SELECT id, name, slug, description
            FROM categories
            WHERE is_visible = TRUE
            ORDER BY sort_order ASC, name ASC
            """
        )
    except Exception:
        items = []
    return templates.TemplateResponse(
        request=request,
        name="categories.html",
        context={"categories": items, "category": None, "articles": []},
    )


@router.get("/chuyen-muc/{slug}", response_class=HTMLResponse)
def category_detail(request: Request, slug: str):
    try:
        category = fetch_one(
            """
            SELECT id, name, slug, description
            FROM categories
            WHERE slug = %s AND is_visible = TRUE
            """,
            (slug,),
        )
        if not category:
            raise HTTPException(status_code=404, detail="Không tìm thấy chuyên mục.")
        articles = fetch_all(
            """
            SELECT title, slug, excerpt, published_at
            FROM articles
            WHERE category_id = %s AND status = 'published'
            ORDER BY sort_order ASC, published_at DESC NULLS LAST
            """,
            (category["id"],),
        )
    except HTTPException:
        raise
    except Exception:
        category, articles = None, []

    if not category:
        raise HTTPException(status_code=404, detail="Không tìm thấy chuyên mục.")

    return templates.TemplateResponse(
        request=request,
        name="categories.html",
        context={"categories": [], "category": category, "articles": articles},
    )
