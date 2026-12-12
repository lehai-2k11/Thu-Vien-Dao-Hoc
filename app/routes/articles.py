from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import HTMLResponse

from app.database import fetch_one
from app.views import templates

router = APIRouter()


@router.get("/bai-viet/{slug}", response_class=HTMLResponse)
def article_detail(request: Request, slug: str):
    try:
        article = fetch_one(
            """
            SELECT a.title, a.body, a.excerpt, a.published_at,
                   a.updated_at, c.name AS category_name, c.slug AS category_slug
            FROM articles a
            LEFT JOIN categories c ON c.id = a.category_id
            WHERE a.slug = %s AND a.status = 'published'
            """,
            (slug,),
        )
    except Exception:
        article = None

    if not article:
        raise HTTPException(status_code=404, detail="Không tìm thấy bài viết.")

    return templates.TemplateResponse(
        request=request,
        name="article.html",
        context={"article": article},
    )
