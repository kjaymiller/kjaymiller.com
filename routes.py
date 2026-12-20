import os
import json
import re
from datetime import datetime
from html import escape

from itertools import batched

from render_engine_pg import (
    get_db_connection,
    PGPageParser,
    PostgresQuery,
)

from render_engine import (
    Page,
    RedirectPage,
    Site,
    Collection,
)
from render_engine.archive import Archive
from render_engine.blog import Blog as _Blog
from render_engine_microblog import MicroBlog
from render_engine_markdown import MarkdownPageParser
from render_engine_aggregators.feed import AggregateFeed
from render_engine_lunr import LunrTheme

from render_engine_json import JSONPageParser

from re_plugin_pack import DateNormalizer, NextPrevPlugin

import markdown2
from slugify import slugify
from render_engine.engine import engine as _jinja_engine


def _md_filter(text):
    if not text:
        return ""
    return markdown2.markdown(
        text,
        extras=[
            "fenced-code-blocks",
            "tables",
            "footnotes",
            "mermaid",
            "link-shortrefs",
        ],
    )


_jinja_engine.filters["md"] = _md_filter


app = Site()
with open("settings.json") as json_file:
    settings = json.loads(json_file.read())
app.site_vars.update(**settings)
app.register_themes(LunrTheme)
app.register_plugins(DateNormalizer)
app.plugin_manager.plugin_settings["LunrPlugin"].update(
    {"collections": ["pages", "blog"]}
)

app.site_vars.update({"SITE_URL": os.getenv("RE_SITE_URL", "")})
app.site_vars.update(head=["_head.html"])
app.render_html_site_map = True

markdown_extras = [
    "admonitions",
    "footnotes",
    "fenced-code-blocks",
    "header-ids",
    "highlightjs-lang",
    "link-shortrefs",
    "mermaid",
    "tables",
]


def _md_excerpt(text, limit=300):
    """Render a short excerpt, preserving inline links from the first paragraph."""
    if not text:
        return ""
    rendered = markdown2.markdown(text, extras=markdown_extras)
    match = re.search(r"<p>(.*?)</p>", rendered, re.S)
    if match:
        fragment = match.group(1)
        if len(re.sub(r"<[^>]+>", "", fragment)) <= limit:
            return fragment
        text = re.sub(r"<[^>]+>", "", fragment)
    else:
        text = re.sub(r"<[^>]+>", "", rendered)
    text = " ".join(text.split())
    if len(text) > limit:
        text = text[:limit].rsplit(" ", 1)[0] + "…"
    return escape(text)


_jinja_engine.filters["md_excerpt"] = _md_excerpt

# Initialize database connection early for collections
conn = get_db_connection(os.getenv("CONNECTION_STRING"))


def _post_url(_type: str, slug: str) -> str:
    """Return the URL for a timeline entry based on its collection type."""
    slug = slugify(slug)
    if _type in ("blog", "microblog"):
        return f"/{_type}/{slug}"
    return f"/{_type}/{slug}.html"


_jinja_engine.globals["post_url"] = _post_url


@app.page
class _404(Page):
    skip_site_map = True
    no_prerender = True
    template = "404.html"
    path_name = "_404.html"


@app.page
class Conferences(Page):
    Parser = PGPageParser
    template = "conferences_map.html"
    content_path = PostgresQuery(connection=conn, collection_name="conferences")


@app.page
class GuestAppearances(Page):
    Parser = JSONPageParser
    content_path = "data/guest_appearances.json"
    template = "guest_appearances.html"
    parser_extras = {"markdown_extras": markdown_extras}


@app.collection
class Pages(Collection):
    Parser = MarkdownPageParser
    parser_extras = {"markdown_extras": markdown_extras}
    content_path = "content/pages"
    template = "page.html"


class SlugOnlyPage(Page):
    """Render a collection entry at ``<route>/<slug>/`` with a .html redirect."""

    def _clean_url(self) -> str:
        route = str(self.routes[0] if self.routes else "./").strip("/")
        if route in ("", "."):
            return f"/{self._slug}/"
        return f"/{route}/{self._slug}/"

    def url_for(self) -> str:
        return self._clean_url()

    def render(self, theme_manager):
        if not getattr(self, "_slug_only_applied", False):
            redirect = RedirectPage(
                redirect_url=self._clean_url(),
                path_name=self.path_name,
            )
            redirect.routes = self.routes
            redirect.site = self.site
            redirect.render(theme_manager)
            self._path_name = f"{self._slug}/index.html"
            self._slug_only_applied = True
        return super().render(theme_manager)


class PublishedOnly:
    """Exclude drafts from file-backed collections."""

    def __iter__(self):
        for page in super().__iter__():
            if not getattr(page, "draft", False):
                yield page


class BlogArchive(Archive):
    """Archive pages with clean /blog/<page>/ URLs."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if self.archive_index:
            self._path_name = f"{self._slug}/index.html"

    def _clean_url(self) -> str:
        if self.archive_index:
            return f"/blog/{self._slug}/"
        return "/blog/"

    def url_for(self) -> str:
        return self._clean_url()

    def render(self, theme_manager):
        if self.archive_index:
            redirect = RedirectPage(
                redirect_url=self._clean_url(),
                path_name=f"{self._slug}.html",
            )
            redirect.routes = self.routes
            redirect.site = self.site
            redirect.render(theme_manager)
        return super().render(theme_manager)


@app.collection
class Blog(PublishedOnly, _Blog):
    routes = ["blog"]
    template = "blog.html"
    content_type = SlugOnlyPage
    Parser = MarkdownPageParser
    content_path = "content"
    archive_template = "blog_list.html"
    has_archive = True
    items_per_page = 20
    parser_extras = {"markdown_extras": markdown_extras}
    plugins = [(NextPrevPlugin, {"reversed": True})]

    @property
    def archives(self):
        sorted_pages = list(self.sorted_pages)
        items_per_page = getattr(self, "items_per_page", len(sorted_pages))
        archives = [sorted_pages]

        if items_per_page != len(sorted_pages):
            paginated_archives = list(batched(sorted_pages, items_per_page))
            archives.extend(paginated_archives)
            self.template_vars["num_of_pages"] = len(paginated_archives)
        else:
            self.template_vars["num_of_pages"] = 1

        for index, pages in enumerate(archives):
            yield BlogArchive(
                pages=pages,
                template=getattr(self, "archive_template", None),
                template_vars=self.template_vars,
                title=self._title,
                routes=self.routes,
                archive_index=index,
                plugin_manager=getattr(self, "plugin_manager", None),
                is_index=not index,
            )


@app.collection
class MicroBlog(PublishedOnly, MicroBlog):
    Parser = MarkdownPageParser
    content_type = SlugOnlyPage
    template_vars = {"microblog_entry": "custom_microblog_post.html"}
    content_path = "content/microblog"
    template = "microblog_post.html"
    archive_template = "microblog_archive.html"
    routes = ["microblog"]
    parser_extras = {"markdown_extras": markdown_extras}
    items_per_page = 10000
    skip_site_map = True


@app.page
class AllPosts(AggregateFeed):
    collections = [MicroBlog]


def _fetch_latest_posts(limit=15):
    """Merge the file-backed blog and microblog collections by date desc."""
    posts = []
    for type_name, collection in (("blog", Blog), ("microblog", MicroBlog)):
        for page in collection.sorted_pages:
            posts.append(
                {
                    "_type": type_name,
                    "id": page._slug,
                    "slug": page._slug,
                    "title": getattr(page, "title", None),
                    "content": page.content,
                    "description": getattr(page, "description", None),
                    "external_link": getattr(page, "external_link", None),
                    "image_url": getattr(page, "image_url", None),
                    "date": getattr(page, "date", None),
                    "mastodon_url": getattr(page, "mastodon_url", None),
                    "bluesky_url": getattr(page, "bluesky_url", None),
                    "webmentions_count": getattr(page, "webmentions_count", 0),
                }
            )

    def _sort_key(post):
        value = post["date"]
        if isinstance(value, str):
            try:
                value = datetime.fromisoformat(value)
            except ValueError:
                value = None
        return (value is not None, value or datetime.min)

    posts.sort(key=_sort_key, reverse=True)
    return posts[:limit]


@app.page
class Index(Page):
    template = "custom_index.html"
    template_vars = {
        "latest_posts": _fetch_latest_posts(15),
    }


@app.page
class Links(Page):
    template = "links.html"
    title = "Links"
    slug = "links"
    template_vars = {
        "links": {
            "social": [
                {
                    "text": "LinkedIn",
                    "url": "https://linkedin.com/in/kjaymiller",
                },
                {
                    "text": "Mastodon",
                    "url": "https://mastodon.social/@kjaymiller",
                },
                {
                    "text": "Bluesky",
                    "url": "https://bsky.app/profile/kjaymiller.com",
                },
            ],
            "Org and Work": [
                {
                    "text": "Black Python Devs",
                    "url": "https://blakpythondevs.com",
                },
                {
                    "text": "Aiven Blogposts",
                    "url": "https://aiven.io/blog/author/jay-miller",
                },
            ],
        }
    }


if __name__ == "__main__":
    app.render()
