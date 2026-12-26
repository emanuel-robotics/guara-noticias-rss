import datetime
import email.utils
import html
import re
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET

BASE_URL = "https://guarainoticias.com.br/"
LIMIT = 40


def fetch_html(url: str) -> str:
    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) GuaraRSS/1.0",
            "Accept-Language": "pt-BR,pt;q=0.9",
        },
    )
    with urllib.request.urlopen(req, timeout=30) as resp:
        return resp.read().decode("utf-8", errors="replace")


def clean_next_image(raw_src: str) -> str:
    if not raw_src:
        return ""
    src = html.unescape(raw_src)
    match = re.search(r"[?&]url=([^&]+)", src)
    if match:
        decoded = urllib.parse.unquote(match.group(1))
        last_https = decoded.rfind("https://")
        if last_https != -1:
            decoded = decoded[last_https:]
        return decoded
    return urllib.parse.urljoin(BASE_URL, src)


def extract_items(page_html: str):
    seen = set()
    items = []

    for m in re.finditer(
        r'<a\b[^>]*href=["\']([^"\']+)["\'][^>]*>(.*?)</a>',
        page_html,
        re.DOTALL | re.IGNORECASE,
    ):
        href = urllib.parse.urljoin(BASE_URL, html.unescape(m.group(1).strip()))
        parsed = urllib.parse.urlparse(href)

        # Pega exclusivamente links de notícias
        if "guarainoticias.com.br" not in parsed.netloc or not parsed.path.startswith("/noticia/"):
            continue

        inner = m.group(2)
        text = re.sub(r"<[^>]+>", " ", inner)
        title = re.sub(r"\s+", " ", html.unescape(text)).strip()

        if len(title) < 20 or href in seen:
            continue

        img_match = re.search(r'<img\b[^>]*src=["\']([^"\']+)["\']', inner, re.IGNORECASE)
        img_url = clean_next_image(img_match.group(1)) if img_match else ""

        seen.add(href)
        items.append({"title": title, "link": href, "img": img_url})
        if len(items) >= LIMIT:
            break

    return items


def main():
    page_html = fetch_html(BASE_URL)
    items = extract_items(page_html)
    if not items:
        raise RuntimeError("Nenhuma notícia encontrada em /noticia/ no HTML.")

    now_rfc = email.utils.format_datetime(datetime.datetime.now(datetime.timezone.utc))

    rss = ET.Element("rss", version="2.0")
    channel = ET.SubElement(rss, "channel")
    ET.SubElement(channel, "title").text = "Guará Notícias"
    ET.SubElement(channel, "link").text = BASE_URL
    ET.SubElement(channel, "description").text = "Notícias de Guaraí e região"
    ET.SubElement(channel, "language").text = "pt-BR"
    ET.SubElement(channel, "lastBuildDate").text = now_rfc

    for it in items:
        el = ET.SubElement(channel, "item")
        ET.SubElement(el, "title").text = it["title"]
        ET.SubElement(el, "link").text = it["link"]
        guid = ET.SubElement(el, "guid", isPermaLink="true")
        guid.text = it["link"]
        ET.SubElement(el, "pubDate").text = now_rfc

        if it["img"]:
            safe_img = html.escape(it["img"], quote=True)
            ET.SubElement(el, "description").text = f'<p><img src="{safe_img}" alt=""></p>'
            ET.SubElement(el, "enclosure", url=it["img"], type="image/jpeg")

    tree = ET.ElementTree(rss)
    ET.indent(tree, space="  ")
    tree.write("feed.xml", encoding="utf-8", xml_declaration=True)


if __name__ == "__main__":
    main()
