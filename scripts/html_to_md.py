"""Turn the Knowledge Base's article HTML into Markdown, for llms-full.txt.

Covers the markup the site's content uses (headings, paragraphs, lists,
tables, callouts, links, strong/em/code, sup/sub, citation markers) with
the standard library only. Not a general HTML-to-Markdown converter.
"""
from __future__ import annotations

import html.parser
import re
from urllib.parse import urljoin

VOID = {"br", "img", "hr", "meta", "link", "input"}
BLOCK = {"h1", "h2", "h3", "h4", "h5", "h6", "p", "ul", "ol", "li", "table", "thead",
         "tbody", "tr", "th", "td", "div", "section", "article", "blockquote", "figure"}
SKIP = {"script", "style", "nav", "form", "aside", "footer"}


class Node:
    def __init__(self, tag: str, attrs: dict | None = None, parent: "Node | None" = None):
        self.tag = tag
        self.attrs = attrs or {}
        self.parent = parent
        self.children: list[Node | str] = []

    def classes(self) -> set[str]:
        return set(self.attrs.get("class", "").split())


class _TreeBuilder(html.parser.HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.root = Node("root")
        self.cur = self.root

    def handle_starttag(self, tag, attrs):
        node = Node(tag, {k: v or "" for k, v in attrs}, self.cur)
        self.cur.children.append(node)
        if tag not in VOID:
            self.cur = node

    def handle_startendtag(self, tag, attrs):
        self.cur.children.append(Node(tag, {k: v or "" for k, v in attrs}, self.cur))

    def handle_endtag(self, tag):
        node = self.cur
        while node is not self.root and node.tag != tag:
            node = node.parent
        if node is not self.root:
            self.cur = node.parent

    def handle_data(self, data):
        self.cur.children.append(data)


def parse(html_text: str) -> Node:
    b = _TreeBuilder()
    b.feed(html_text)
    b.close()
    return b.root


def _squash(text: str) -> str:
    return re.sub(r"\s+", " ", text.replace("\xa0", " "))


class Converter:
    """base_url: the page's own URL, for resolving relative links.
    heading_shift: added to every heading level (1 turns <h1> into ##)."""

    def __init__(self, base_url: str, heading_shift: int = 0):
        self.base_url = base_url
        self.shift = heading_shift

    # inline ---------------------------------------------------------------
    def inline(self, node: Node | str) -> str:
        if isinstance(node, str):
            return _squash(node)
        tag = node.tag
        if tag in SKIP:
            return ""
        if tag == "br":
            return "\n"
        if tag == "sup" and "cite" in node.classes():
            return "".join(self.inline(c) for c in node.children)
        inner = "".join(self.inline(c) for c in node.children)
        if tag == "a":
            href = node.attrs.get("href", "")
            text = inner.strip()
            if not href or href.startswith("#"):
                return text  # in-page anchors (citation markers) keep their "[n]" text
            url = urljoin(self.base_url, href).replace("(", "%28").replace(")", "%29")
            return f"[{text}]({url})"
        if tag in ("strong", "b"):
            return self._wrap(inner, "**")
        if tag in ("em", "i"):
            return self._wrap(inner, "*")
        if tag == "code":
            return f"`{inner.strip()}`"
        if tag == "sup":
            return f"^{inner.strip()}"
        if tag == "sub":
            return f"_{inner.strip()}"
        return inner

    @staticmethod
    def _wrap(inner: str, mark: str) -> str:
        stripped = inner.strip()
        if not stripped:
            return inner
        lead = " " if inner[:1].isspace() else ""
        trail = " " if inner[-1:].isspace() else ""
        return f"{lead}{mark}{stripped}{mark}{trail}"

    def inline_text(self, nodes) -> str:
        text = "".join(self.inline(c) for c in nodes)
        return "\n".join(line.strip() for line in text.strip().split("\n"))

    # blocks ---------------------------------------------------------------
    def blocks(self, node: Node) -> list[str]:
        """Markdown blocks for a container's children, inline runs grouped
        into paragraphs."""
        out: list[str] = []
        run: list = []

        def flush():
            text = self.inline_text(run)
            if text:
                out.append(text)
            run.clear()

        for c in node.children:
            if isinstance(c, Node) and c.tag in SKIP:
                continue
            if isinstance(c, Node) and c.tag in BLOCK:
                flush()
                out += self.block(c)
            else:
                run.append(c)
        flush()
        return out

    def block(self, node: Node) -> list[str]:
        tag = node.tag
        if tag in ("h1", "h2", "h3", "h4", "h5", "h6"):
            level = min(int(tag[1]) + self.shift, 6)
            return [f"{'#' * level} {self.inline_text(node.children)}"]
        if tag == "p":
            text = self.inline_text(node.children)
            return [text] if text else []
        if tag in ("ul", "ol"):
            return [self.list_block(node)]
        if tag == "table":
            return [self.table(node)]
        if tag == "div" and "callout" in node.classes():
            inner = "\n\n".join(self.blocks(node))
            return ["\n".join(f"> {line}" if line else ">" for line in inner.split("\n"))]
        return self.blocks(node)

    def list_block(self, node: Node, depth: int = 0) -> str:
        lines = []
        n = 0
        for li in node.children:
            if not isinstance(li, Node) or li.tag != "li":
                continue
            n += 1
            marker = f"{n}." if node.tag == "ol" else "-"
            pad = "  " * depth
            inline_parts, nested = [], []
            for c in li.children:
                if isinstance(c, Node) and c.tag in ("ul", "ol"):
                    nested.append(self.list_block(c, depth + 1))
                elif isinstance(c, Node) and c.tag == "p":
                    inline_parts += [" "] + c.children + [" "]
                else:
                    inline_parts.append(c)
            text = self.inline_text(inline_parts).replace("\n", " ")
            lines.append(f"{pad}{marker} {text}")
            lines += nested
        return "\n".join(lines)

    def table(self, node: Node) -> str:
        rows: list[list[str]] = []
        header_rows = 0

        def walk(n: Node, in_head: bool):
            nonlocal header_rows
            for c in n.children:
                if not isinstance(c, Node):
                    continue
                if c.tag == "tr":
                    cells = [
                        self.inline_text(td.children).replace("\n", " ").replace("|", "\\|")
                        for td in c.children
                        if isinstance(td, Node) and td.tag in ("td", "th")
                    ]
                    rows.append(cells)
                    if in_head:
                        header_rows += 1
                elif c.tag in ("thead", "tbody", "tfoot"):
                    walk(c, c.tag == "thead")

        walk(node, False)
        if not rows:
            return ""
        width = max(len(r) for r in rows)
        rows = [r + [""] * (width - len(r)) for r in rows]
        head = rows[0]
        body = rows[max(header_rows, 1):]
        lines = ["| " + " | ".join(head) + " |", "|" + "---|" * width]
        lines += ["| " + " | ".join(r) + " |" for r in body]
        return "\n".join(lines)


def to_markdown(html_text: str, base_url: str, heading_shift: int = 0) -> str:
    conv = Converter(base_url, heading_shift)
    return "\n\n".join(b for b in conv.blocks(parse(html_text)) if b.strip())
