import os
import re
import secrets
from datetime import UTC, datetime

from fastapi import Depends, FastAPI, Form, HTTPException, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from starlette.middleware.sessions import SessionMiddleware

from app.content import render_markdown
from app.db import connect, execute, fetch_all, fetch_one
from app.security import (
    check_csrf,
    csrf_token,
    hash_password,
    session_secret,
    verify_password,
)
from app.views import templates

app = FastAPI(title="Thu Vien Dao Hoc")
app.mount("/static", StaticFiles(directory="app/static"), name="static")
app.add_middleware(
    SessionMiddleware, secret_key=session_secret(), same_site="lax", https_only=True
)


def slugify(value):
    import unicodedata

    value = (
        unicodedata.normalize("NFKD", value).encode("ascii", "ignore").decode().lower()
    )
    value = re.sub(r"[^a-z0-9]+", "-", value).strip("-")
    return value or secrets.token_hex(4)


@app.on_event("startup")
def bootstrap_admin():
    username = os.getenv("ADMIN_USERNAME", "").strip()
    password = os.getenv("ADMIN_PASSWORD", "")
    if not username or len(password) < 12:
        print(
            "ADMIN_USERNAME/ADMIN_PASSWORD chua duoc cau hinh; bo qua tao tai khoan quan tri."
        )
        return
    with connect() as conn, conn.cursor() as cur:
        cur.execute("SELECT id FROM admins LIMIT 1")
        if cur.fetchone() is None:
            cur.execute(
                "INSERT INTO admins(username,password_hash) VALUES (%s,%s)",
                (username, hash_password(password)),
            )


def admin_required(request: Request):
    if not request.session.get("admin_id"):
        raise HTTPException(status_code=303, headers={"Location": "/admin/login"})
    return request.session["admin_id"]


def page(request, name, **context):
    context.update(
        {
            "request": request,
            "is_admin": bool(request.session.get("admin_id")),
            "csrf": csrf_token(request),
        }
    )
    return templates.TemplateResponse(name, context)


@app.get("/", response_class=HTMLResponse)
def home(request: Request):
    categories = fetch_all("""SELECT c.*, COUNT(a.id) AS article_count
        FROM categories c LEFT JOIN articles a ON a.category_id=c.id
        AND a.status='published' AND a.published_at <= NOW()
        WHERE c.visible=true GROUP BY c.id ORDER BY c.sort_order,c.name""")
    articles = fetch_all("""SELECT a.id,a.title,a.slug,a.excerpt,a.published_at,c.name AS category_name,c.slug AS category_slug
        FROM articles a LEFT JOIN categories c ON c.id=a.category_id
        WHERE a.status='published' AND a.published_at <= NOW()
        ORDER BY a.published_at DESC LIMIT 8""")
    return page(request, "home.html", categories=categories, articles=articles)


@app.get("/tim-kiem", response_class=HTMLResponse)
def search(request: Request, q: str = ""):
    q = q.strip()[:100]
    results = []
    if q:
        results = fetch_all(
            """SELECT a.title,a.slug,a.excerpt,a.published_at,c.name AS category_name
            FROM articles a LEFT JOIN categories c ON c.id=a.category_id
            WHERE a.status='published' AND a.published_at <= NOW()
            AND (a.title ILIKE %s OR a.excerpt ILIKE %s OR a.body ILIKE %s)
            ORDER BY a.published_at DESC LIMIT 50""",
            (f"%{q}%",) * 3,
        )
    return page(request, "search.html", q=q, results=results)


@app.get("/chuyen-muc/{slug}", response_class=HTMLResponse)
def category(request: Request, slug: str):
    cat = fetch_one("SELECT * FROM categories WHERE slug=%s AND visible=true", (slug,))
    if not cat:
        raise HTTPException(404, "Khong tim thay chuyen muc")
    children = fetch_all(
        "SELECT * FROM categories WHERE parent_id=%s AND visible=true ORDER BY sort_order,name",
        (cat["id"],),
    )
    articles = fetch_all(
        """SELECT id,title,slug,excerpt,published_at FROM articles
        WHERE category_id=%s AND status='published' AND published_at<=NOW()
        ORDER BY published_at DESC""",
        (cat["id"],),
    )
    return page(
        request, "category.html", category=cat, children=children, articles=articles
    )


@app.get("/bai-viet/{slug}", response_class=HTMLResponse)
def article(request: Request, slug: str):
    item = fetch_one(
        """SELECT a.*,c.name AS category_name,c.slug AS category_slug
        FROM articles a LEFT JOIN categories c ON c.id=a.category_id
        WHERE a.slug=%s AND a.status='published' AND a.published_at<=NOW()""",
        (slug,),
    )
    if not item:
        raise HTTPException(404, "Khong tim thay bai viet")
    execute("UPDATE articles SET views=views+1 WHERE id=%s", (item["id"],))
    related = fetch_all(
        """SELECT title,slug,excerpt FROM articles
        WHERE category_id IS NOT DISTINCT FROM %s AND id<>%s
        AND status='published' AND published_at<=NOW()
        ORDER BY published_at DESC LIMIT 4""",
        (item["category_id"], item["id"]),
    )
    return page(
        request,
        "article.html",
        article=item,
        rendered=render_markdown(item["body"]),
        related=related,
    )


@app.get("/gioi-thieu", response_class=HTMLResponse)
def about(request: Request):
    return page(request, "about.html")


@app.get("/admin/login", response_class=HTMLResponse)
def login_page(request: Request):
    return page(request, "admin/login.html", error=None)


@app.post("/admin/login")
def login(
    request: Request,
    username: str = Form(...),
    password: str = Form(...),
    csrf: str = Form(...),
):
    if not check_csrf(request, csrf):
        raise HTTPException(403, "Phien lam viec het han")
    admin = fetch_one("SELECT * FROM admins WHERE username=%s", (username.strip(),))
    if not admin or not verify_password(password, admin["password_hash"]):
        return page(
            request, "admin/login.html", error="Ten dang nhap hoac mat khau khong dung."
        )
    request.session.clear()
    request.session["admin_id"] = admin["id"]
    return RedirectResponse("/admin", status_code=303)


@app.post("/admin/logout")
def logout(request: Request, csrf: str = Form(...)):
    if not check_csrf(request, csrf):
        raise HTTPException(403)
    request.session.clear()
    return RedirectResponse("/", status_code=303)


@app.get("/admin", response_class=HTMLResponse)
def admin_home(request: Request, admin_id=Depends(admin_required)):
    stats = fetch_one("""SELECT COUNT(*) FILTER (WHERE status='published') AS published,
        COUNT(*) FILTER (WHERE status='draft') AS drafts, COALESCE(SUM(views),0) AS views FROM articles""")
    popular = fetch_all(
        "SELECT title,slug,views FROM articles ORDER BY views DESC LIMIT 8"
    )
    return page(request, "admin/dashboard.html", stats=stats, popular=popular)


@app.get("/admin/bai-viet", response_class=HTMLResponse)
def admin_articles(request: Request, admin_id=Depends(admin_required)):
    items = fetch_all("""SELECT a.*,c.name AS category_name FROM articles a
        LEFT JOIN categories c ON c.id=a.category_id ORDER BY a.updated_at DESC""")
    return page(request, "admin/articles.html", articles=items)


@app.get("/admin/bai-viet/moi", response_class=HTMLResponse)
def new_article_page(request: Request, admin_id=Depends(admin_required)):
    cats = fetch_all("SELECT id,name FROM categories ORDER BY sort_order,name")
    return page(request, "admin/editor.html", article=None, categories=cats, error=None)


@app.post("/admin/bai-viet/moi")
def create_article(
    request: Request,
    title: str = Form(...),
    category_id: str = Form(""),
    excerpt: str = Form(""),
    body: str = Form(""),
    status: str = Form("draft"),
    published_at: str = Form(""),
    csrf: str = Form(...),
    admin_id=Depends(admin_required),
):
    if not check_csrf(request, csrf):
        raise HTTPException(403)
    title = title.strip()
    if not title:
        raise HTTPException(400, "Can nhap tieu de")
    status = status if status in ("draft", "published") else "draft"
    cat_id = int(category_id) if category_id.isdigit() else None
    slug = slugify(title)
    with connect() as conn, conn.cursor() as cur:
        cur.execute("SELECT id FROM articles WHERE slug=%s", (slug,))
        if cur.fetchone():
            slug += "-" + secrets.token_hex(2)
        pub = published_at or datetime.now(UTC).isoformat()
        cur.execute(
            """INSERT INTO articles(title,slug,excerpt,body,category_id,status,published_at)
            VALUES(%s,%s,%s,%s,%s,%s,%s)""",
            (title, slug, excerpt.strip(), body, cat_id, status, pub),
        )
    return RedirectResponse("/admin/bai-viet", status_code=303)


@app.get("/admin/bai-viet/{article_id}/sua", response_class=HTMLResponse)
def edit_article_page(
    request: Request, article_id: int, admin_id=Depends(admin_required)
):
    item = fetch_one("SELECT * FROM articles WHERE id=%s", (article_id,))
    if not item:
        raise HTTPException(404)
    cats = fetch_all("SELECT id,name FROM categories ORDER BY sort_order,name")
    return page(request, "admin/editor.html", article=item, categories=cats, error=None)


@app.post("/admin/bai-viet/{article_id}/sua")
def edit_article(
    request: Request,
    article_id: int,
    title: str = Form(...),
    category_id: str = Form(""),
    excerpt: str = Form(""),
    body: str = Form(""),
    status: str = Form("draft"),
    published_at: str = Form(""),
    csrf: str = Form(...),
    admin_id=Depends(admin_required),
):
    if not check_csrf(request, csrf):
        raise HTTPException(403)
    old = fetch_one("SELECT id FROM articles WHERE id=%s", (article_id,))
    if not old:
        raise HTTPException(404)
    title = title.strip()
    slug = slugify(title)
    duplicate = fetch_one(
        "SELECT id FROM articles WHERE slug=%s AND id<>%s", (slug, article_id)
    )
    if duplicate:
        slug += "-" + secrets.token_hex(2)
    cat_id = int(category_id) if category_id.isdigit() else None
    status = status if status in ("draft", "published") else "draft"
    pub = published_at or datetime.now(UTC).isoformat()
    execute(
        """UPDATE articles SET title=%s,slug=%s,excerpt=%s,body=%s,category_id=%s,
        status=%s,published_at=%s,updated_at=NOW() WHERE id=%s""",
        (title, slug, excerpt.strip(), body, cat_id, status, pub, article_id),
    )
    return RedirectResponse("/admin/bai-viet", status_code=303)


@app.post("/admin/bai-viet/{article_id}/xoa")
def delete_article(
    request: Request,
    article_id: int,
    csrf: str = Form(...),
    admin_id=Depends(admin_required),
):
    if not check_csrf(request, csrf):
        raise HTTPException(403)
    execute("DELETE FROM articles WHERE id=%s", (article_id,))
    return RedirectResponse("/admin/bai-viet", status_code=303)


@app.get("/admin/chuyen-muc", response_class=HTMLResponse)
def admin_categories(request: Request, admin_id=Depends(admin_required)):
    cats = fetch_all("""SELECT c.*,p.name AS parent_name FROM categories c
        LEFT JOIN categories p ON p.id=c.parent_id ORDER BY c.sort_order,c.name""")
    return page(request, "admin/categories.html", categories=cats)


@app.post("/admin/chuyen-muc")
def add_category(
    request: Request,
    name: str = Form(...),
    description: str = Form(""),
    parent_id: str = Form(""),
    csrf: str = Form(...),
    admin_id=Depends(admin_required),
):
    if not check_csrf(request, csrf):
        raise HTTPException(403)

    name = name.strip()
    if not name:
        raise HTTPException(400, "Can nhap ten chuyen muc")

    pid = int(parent_id) if parent_id.isdigit() else None

    # Kiểm tra chuyên mục cha có tồn tại không
    if pid is not None:
        parent = fetch_one("SELECT id FROM categories WHERE id=%s", (pid,))
        if not parent:
            raise HTTPException(400, "Chuyen muc cha khong ton tai")

    slug = slugify(name)

    if fetch_one("SELECT id FROM categories WHERE slug=%s", (slug,)):
        slug += "-" + secrets.token_hex(2)

    execute(
        """INSERT INTO categories(name,slug,description,parent_id)
           VALUES(%s,%s,%s,%s)""",
        (name, slug, description.strip(), pid),
    )

    return RedirectResponse("/admin/chuyen-muc", status_code=303)


@app.post("/admin/chuyen-muc/{category_id}/xoa")
def remove_category(
    request: Request,
    category_id: int,
    csrf: str = Form(...),
    admin_id=Depends(admin_required),
):
    if not check_csrf(request, csrf):
        raise HTTPException(403)
    execute("DELETE FROM categories WHERE id=%s", (category_id,))
    return RedirectResponse("/admin/chuyen-muc", status_code=303)


@app.get("/admin/ho-so", response_class=HTMLResponse)
def profile_page(request: Request, admin_id=Depends(admin_required)):
    admin = fetch_one("SELECT username FROM admins WHERE id=%s", (admin_id,))
    return page(request, "admin/profile.html", admin=admin, error=None, success=None)


@app.post("/admin/ho-so")
def update_profile(
    request: Request,
    username: str = Form(...),
    old_password: str = Form(...),
    new_password: str = Form(""),
    csrf: str = Form(...),
    admin_id=Depends(admin_required),
):
    if not check_csrf(request, csrf):
        raise HTTPException(403)
    admin = fetch_one("SELECT * FROM admins WHERE id=%s", (admin_id,))
    if not verify_password(old_password, admin["password_hash"]):
        return page(
            request,
            "admin/profile.html",
            admin=admin,
            error="Mat khau hien tai khong dung.",
            success=None,
        )
    username = username.strip()
    if not username:
        raise HTTPException(400)
    if new_password and len(new_password) < 12:
        return page(
            request,
            "admin/profile.html",
            admin=admin,
            error="Mat khau moi can it nhat 12 ky tu.",
            success=None,
        )
    if new_password:
        execute(
            "UPDATE admins SET username=%s,password_hash=%s WHERE id=%s",
            (username, hash_password(new_password), admin_id),
        )
    else:
        execute("UPDATE admins SET username=%s WHERE id=%s", (username, admin_id))
    return page(
        request,
        "admin/profile.html",
        admin={"username": username},
        error=None,
        success="Da cap nhat ho so.",
    )
