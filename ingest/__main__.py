"""Импорт по ссылке на профиль: сайт определяется по адресу.

    python -m ingest https://shikimori.one/Nick https://anilist.co/user/Nick Anixart_Bookmarks.csv
"""

from __future__ import annotations

import argparse
import sys
import urllib.parse

from ingest import anilist, anixart, mal, mangalib, shikimori

MODULES = {
    "anilist.co": anilist,
    "myanimelist.net": mal,
    **{host: shikimori for host in shikimori.HOSTS},
    **{host: anixart for host in anixart.HOSTS},
}


def module_for(url: str):
    if url.lower().endswith(".csv"):  # экспорт закладок Anixart
        return anixart
    host = urllib.parse.urlparse(url if "://" in url else f"https://{url}").netloc.lower()
    host = host.removeprefix("www.")
    if host in MODULES:
        return MODULES[host]
    if "/user/" in url:  # mangalib.org, slashlib.me, hentailib.me, ranobelib.me...
        return mangalib
    raise SystemExit(f"Не знаю такой сайт: {url}")


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("profiles", nargs="+", help="ссылки на профили")
    parser.add_argument("--out", default="data", help="папка для результата")
    args = parser.parse_args(argv)
    modules = [module_for(url) for url in args.profiles]
    for module, url in zip(modules, args.profiles):
        module.main([url, "--out", args.out])
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
