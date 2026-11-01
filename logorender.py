#!/usr/bin/env python3
"""Логотипы для пасхалки: любой файл (SVG, PNG, JPG, WEBP) в JPG на белом фоне с полями.

Запуск: в stdin JSON {"items": [{"src": "/путь/лого.svg", "out": "/путь/лого.jpg"}]},
на выход по строке JSON на каждый файл: {"out", "ok"} или {"out", "ok": false, "error"}.
"""
import base64, json, mimetypes, sys
from pathlib import Path

from playwright.sync_api import sync_playwright

LONG = 2000   # длинная сторона самого логотипа, точек
PAD = 0.12    # поля вокруг, доля от короткой стороны


def main():
    items = json.load(sys.stdin)["items"]
    with sync_playwright() as p:
        b = p.chromium.launch()
        pg = b.new_page(viewport={"width": 800, "height": 600})
        for it in items:
            try:
                # пустая страница не открывает file://, поэтому картинка идёт внутри адреса data:
                src = Path(it["src"])
                mime = "image/svg+xml" if src.suffix.lower() == ".svg" else mimetypes.guess_type(src.name)[0] or "image/png"
                data = f"data:{mime};base64,{base64.b64encode(src.read_bytes()).decode()}"
                pg.set_content('<body style="margin:0;background:#fff"><div id="c" style="display:inline-block;background:#fff">'
                               f'<img id="i" src="{data}" style="display:block"></div></body>')
                pg.wait_for_function("document.getElementById('i').complete", timeout=15000)
                w, h = pg.evaluate("[document.getElementById('i').naturalWidth, document.getElementById('i').naturalHeight]")
                if not w or not h:
                    raise RuntimeError("картинка не открылась")
                k = LONG / max(w, h)
                w, h = round(w * k), round(h * k)
                pad = round(min(w, h) * PAD) + 40
                pg.set_viewport_size({"width": w + 2 * pad, "height": h + 2 * pad})
                pg.evaluate(f"""() => {{ const i = document.getElementById('i'); i.style.width = '{w}px'; i.style.height = '{h}px';
                                document.getElementById('c').style.padding = '{pad}px'; }}""")
                pg.locator("#c").screenshot(path=it["out"], type="jpeg", quality=92)
                print(json.dumps({"out": it["out"], "ok": True}), flush=True)
            except Exception as e:  # noqa: BLE001
                print(json.dumps({"out": it["out"], "ok": False, "error": str(e)[:200]}, ensure_ascii=False), flush=True)
        b.close()


if __name__ == "__main__":
    main()
