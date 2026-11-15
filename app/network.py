"""Bounded public-web capture with DNS pinning and per-redirect validation."""
import http.client
import ipaddress
import socket
import ssl
import re
import xml.etree.ElementTree as ET
from urllib.parse import urlsplit, urljoin

from .core import Problem, canonical_url, read_html

MAX_DOWNLOAD = 3 * 1024 * 1024


def decode_body(payload, charset=None):
    if charset is None:
        declaration = re.search(br"<meta\b[^>]*\bcharset\s*=\s*[\"']?([a-zA-Z0-9_-]+)", payload[:4096], re.I)
        charset = declaration[1].decode("ascii") if declaration else "utf-8"
    try:
        return payload.decode(charset, errors="replace")
    except LookupError:
        raise Problem("网页编码不支持，请使用原文粘贴", 502)


def resolve_public(url):
    url = canonical_url(url)
    parsed = urlsplit(url)
    try:
        port = parsed.port or (443 if parsed.scheme == "https" else 80)
    except ValueError:
        raise Problem("链接端口无效")
    if port not in (80, 443):
        raise Problem("网页抓取仅支持 80/443 公网端口")
    try:
        addresses = socket.getaddrinfo(parsed.hostname, port, type=socket.SOCK_STREAM)
    except socket.gaierror:
        raise Problem("无法解析此域名，请检查链接或网络", 502)
    if not addresses or any(not ipaddress.ip_address(row[4][0]).is_global for row in addresses):
        raise Problem("不能抓取本机、内网或保留地址")
    return parsed, port, addresses[0][4][0]


class PinnedHTTP(http.client.HTTPConnection):
    def __init__(self, host, port, address):
        super().__init__(host, port, timeout=18)
        self.address = address

    def connect(self):
        self.sock = socket.create_connection((self.address, self.port), self.timeout)


class PinnedHTTPS(PinnedHTTP):
    def connect(self):
        super().connect()
        self.sock = ssl.create_default_context().wrap_socket(self.sock, server_hostname=self.host)


def download(url, redirects=0):
    if redirects > 4:
        raise Problem("网页重定向次数过多", 502)
    parsed, port, address = resolve_public(url)
    connection = (PinnedHTTPS if parsed.scheme == "https" else PinnedHTTP)(parsed.hostname, port, address)
    try:
        path = parsed.path or "/"
        if parsed.query:
            path += "?" + parsed.query
        connection.request("GET", path, headers={"User-Agent": "CampusInbox/1.0 (personal reading tool)",
                                                 "Accept": "text/html,application/rss+xml,application/atom+xml,text/plain",
                                                 "Accept-Encoding": "identity"})
        response = connection.getresponse()
        if response.status in (301, 302, 303, 307, 308):
            location = response.getheader("Location")
            if not location:
                raise Problem("网页重定向缺少目标地址", 502)
            return download(urljoin(url, location), redirects + 1)
        if response.status != 200:
            raise Problem(f"网页返回 HTTP {response.status}；可改用粘贴原文", 502)
        mime = response.getheader("Content-Type", "")
        if not any(x in mime.lower() for x in ("text/", "xml", "json")):
            raise Problem("此链接不是可读取的网页或订阅源")
        payload = response.read(MAX_DOWNLOAD + 1)
        if len(payload) > MAX_DOWNLOAD:
            raise Problem("网页超过 3 MB，请使用原文粘贴")
        html = decode_body(payload, response.headers.get_content_charset())
        return html, mime, url
    except (OSError, http.client.HTTPException):
        raise Problem("网页读取失败或超时；部分平台限制抓取，可改用粘贴原文", 502)
    finally:
        connection.close()


def capture(url):
    html, mime, final_url = download(url)
    result = read_html(html) if "html" in mime else {"title": "网页资料", "content": html[:60000]}
    if len(result["content"].strip()) < 20:
        raise Problem("未取得足够正文；此页面可能需登录或动态加载，请粘贴原文", 422)
    return {**result, "url": final_url, "source": urlsplit(final_url).hostname}


def feed(url):
    body, _, final_url = download(url)
    if "<!DOCTYPE" in body.upper() or "<!ENTITY" in body.upper():
        raise Problem("不支持含外部实体的 XML")
    try:
        root = ET.fromstring(body)
    except ET.ParseError:
        raise Problem("这不是有效的 RSS/Atom 订阅源")
    atom = "{http://www.w3.org/2005/Atom}"
    rows = root.findall("./channel/item") or root.findall(f"{atom}entry")
    result = []
    for node in rows[:30]:
        def get(*tags):
            for tag in tags:
                element = node.find(tag)
                if element is not None:
                    value = "".join(element.itertext()).strip()
                    if value:
                        return value
            return ""
        link = get("link")
        if not link:
            element = node.find(f"{atom}link")
            link = element.get("href", "") if element is not None else ""
        if link:
            try:
                link = canonical_url(urljoin(final_url, link))
            except Problem:
                link = ""
        content = get("{http://purl.org/rss/1.0/modules/content/}encoded", "description", f"{atom}content", f"{atom}summary")
        clean = read_html(content)["content"]
        title = get("title", f"{atom}title").strip()[:240]
        if title:
            result.append({"title": title, "content": clean or title, "url": link,
                           "source": "RSS · " + (urlsplit(final_url).hostname or "订阅源")})
    if not result:
        raise Problem("订阅源里没有可读取的条目")
    return result
