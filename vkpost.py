#!/usr/bin/env python3
"""Видео из поста VK: открывает пост в Chromium и выписывает ссылки на ролики и клипы в нём.

yt-dlp не понимает ссылки vk.ru/wall…, а для vk.com/wall… без входа в аккаунт находит пустой пост.
Простой запрос VK отдаёт заглушку «устаревший браузер», поэтому нужен настоящий браузер.

Запуск: vkpost.py ССЫЛКА, на выход JSON {"videos": ["https://vk.com/video-1_2", …]}.
"""
import json, re, sys

from playwright.sync_api import sync_playwright

UA = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/141.0 Safari/537.36"


def main():
    url = sys.argv[1]
    pid = re.search(r"wall(-?\d+_\d+)", url).group(1)
    ids = {}
    with sync_playwright() as p:
        b = p.chromium.launch()
        pg = b.new_page(user_agent=UA, locale="ru-RU")
        # VK иногда дорисовывает пост дольше обычного: ждём ролик в посте, при неудаче открываем ещё раз
        for _ in range(2):
            pg.goto(url, wait_until="domcontentloaded", timeout=40000)
            try:
                pg.wait_for_selector(f'#post{pid} a[href*="video"], #post{pid} a[href*="clip"], #post{pid} [data-video]',
                                     timeout=15000)
            except Exception:  # noqa: BLE001
                pass
            # только сам пост: ниже на странице лента с чужими роликами
            post = pg.locator(f"#post{pid}")
            html = post.first.inner_html() if post.count() else pg.content()
            for kind, vid in re.findall(r"(video|clip)(-?\d+_\d+)", html):
                ids.setdefault(vid, kind)
            if ids:
                break
            print(f"в посте не нашлось видео, страница «{pg.title()}»", file=sys.stderr)
        b.close()
    print(json.dumps({"videos": [f"https://vk.com/{kind}{vid}" for vid, kind in ids.items()]}))


if __name__ == "__main__":
    main()
