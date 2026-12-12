import markdown
import bleach

ALLOWED_TAGS = set(bleach.sanitizer.ALLOWED_TAGS) | {
    "p","h1","h2","h3","h4","hr","br","blockquote","pre","code",
    "table","thead","tbody","tr","th","td","img","figure","figcaption"
}
ALLOWED_ATTRS = {
    **bleach.sanitizer.ALLOWED_ATTRIBUTES,
    "a": ["href","title","rel"],
    "img": ["src","alt","title","loading"],
    "th": ["align"], "td": ["align"],
}
def render_markdown(source: str) -> str:
    raw = markdown.markdown(source or "", extensions=["extra", "sane_lists"])
    return bleach.clean(raw, tags=ALLOWED_TAGS, attributes=ALLOWED_ATTRS,
                        protocols=["http","https","mailto"], strip=True)
