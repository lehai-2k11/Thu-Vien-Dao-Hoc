from fastapi import APIRouter, Request
from fastapi.responses import HTMLResponse

from app.database import fetch_all
from app.views import templates

router = APIRouter()


@router.get("/", response_class=HTMLResponse)
def homepage(request: Request):
    categories = []
    recent_articles = []
    database_ready = True

    try:
        categories = fetch_all(
            """
            SELECT id, name, slug, description
            FROM categories
            WHERE is_visible = TRUE
            ORDER BY sort_order ASC, name ASC
            LIMIT 8
            """
        )
        recent_articles = fetch_all(
            """
            SELECT a.title, a.slug, a.excerpt, a.published_at,
                   c.name AS category_name, c.slug AS category_slug
            FROM articles a
            LEFT JOIN categories c ON c.id = a.category_id
            WHERE a.status = 'published'
            ORDER BY a.published_at DESC NULLS LAST, a.created_at DESC
            LIMIT 6
            """
        )
    except Exception:
        database_ready = False

    return templates.TemplateResponse(
        request=request,
        name="home.html",
        context={
            "categories": categories,
            "recent_articles": recent_articles,
            "database_ready": database_ready,
        },
    )
