#!/usr/bin/env python3
"""Лого канала или блогера: открывает страницу автора в Chromium и сохраняет аватар.

VK отдаёт простому запросу заглушку «устаревший браузер», TikTok прячет аватар в данных страницы,
поэтому нужен настоящий браузер. Порядок поиска: аватар TikTok, аватар VK (картинка с ava=1),
фото профиля Instagram, аватар Дзена (фон элемента avatar), og:image страницы.

Запуск: в stdin JSON {"pages": [{"url": "...", "out": "/путь/файл.img"}], "proxy": ""},
на выход по строке JSON на каждую страницу: {"url", "ok", "file"} или {"url", "ok": false, "error"}.
"""
import json, re, sys

from playwright.sync_api import sync_playwright

UA = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/141.0 Safari/537.36"
FIND = """() => {
  const s = [...document.scripts].map(x => x.textContent).join(' ');
  const tt = s.match(/"avatarLarger":"([^"]+)"/);
  if (tt) return JSON.parse('"' + tt[1] + '"');
  const imgs = [...document.images];
  const vk = imgs.map(i => i.currentSrc || i.src).find(u => /[?&]ava=1/.test(u));
  if (vk) return vk;
  const ig = imgs.find(i => /^(Фото профиля|.*profile picture)/i.test(i.alt || ''));
  if (ig) return ig.currentSrc || ig.src;
  for (const e of document.querySelectorAll('[class*="avatar"]')) {
    const m = getComputedStyle(e).backgroundImage.match(/url\("?([^")]+)"?\)/);
    if (m && /get-zen-logos/.test(m[1])) return m[1].replace(/\/[a-z0-9_]+$/, '/orig');
  }
  const og = document.querySelector('meta[property="og:image"]');
  return og ? og.content : '';
}"""


def biggest(url):
    """у VK в ссылке есть список размеров as=…: берём самый крупный вместо cs=…"""
    sizes = re.search(r"[?&]as=([^&]+)", url)
    if not sizes or "cs=" not in url:
        return url
    best = max(sizes.group(1).split(","), key=lambda s: int(s.split("x")[0] or 0))
    return re.sub(r"cs=\d+x\d+", f"cs={best}", url)


def main():
    spec = json.load(sys.stdin)
    launch = {"proxy": {"server": spec["proxy"]}} if spec.get("proxy") else {}
    with sync_playwright() as p:
        b = p.chromium.launch(**launch)
        ctx = b.new_context(user_agent=UA, locale="ru-RU")
        pg = ctx.new_page()
        for item in spec["pages"]:
            try:
                pg.goto(item["url"], wait_until="domcontentloaded", timeout=40000)
                pg.wait_for_timeout(2500)
                src = pg.evaluate(FIND)
                if not src:
                    raise RuntimeError("на странице нет аватара")
                r = ctx.request.get(biggest(src), headers={"Referer": item["url"]}, timeout=30000)
                if not r.ok or len(r.body()) < 500:
                    raise RuntimeError(f"картинка не скачалась ({r.status})")
                with open(item["out"], "wb") as f:
                    f.write(r.body())
                print(json.dumps({"url": item["url"], "ok": True, "file": item["out"]}), flush=True)
            except Exception as e:  # noqa: BLE001
                print(json.dumps({"url": item["url"], "ok": False, "error": str(e)[:200]},
                                 ensure_ascii=False), flush=True)
        b.close()


if __name__ == "__main__":
    main()
