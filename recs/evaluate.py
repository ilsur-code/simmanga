"""Офлайн-проверка подбора: прячем часть библиотеки и смотрим, найдёт ли подбор её снова.

Библиотека делится на 5 частей. По очереди одна часть дочитанного и брошенного
прячется, подбор строится по остальному, и смотрим:
  * сколько спрятанных дочитанных тайтлов попало в топ-10 / 50 / 100 подбора
    (чем больше, тем лучше: подбор нашёл то, что тебе действительно зашло);
  * сколько спрятанных брошенных попало туда же (чем меньше, тем лучше);
  * в какой доле пар «дочитанное против брошенного» дочитанное стоит выше
    (50% значит подбор их не различает, 100% значит различает идеально).

Для сравнения те же цифры считаются для простых способов: «популярное на сайте»
и для каждой части подбора по отдельности.

    python -m recs.evaluate data/mangalib_346151_library.json --catalog data/catalog.json
"""

from __future__ import annotations

import argparse
import json
import random
from pathlib import Path

from recs.recommend import NEGATIVE, POSITIVE, WEIGHTS, Recommender

METHODS = {
    "Популярное на сайте": {"popularity": 1.0},
    "Только оценка сайта": {"quality": 1.0},
    "Теги и «Похожие» поровну": {"tags": 1.0, "graph": 1.0},
    "Только теги": {"tags": 1.0},
    "Только «Похожие»": {"graph": 1.0},
    "Итоговый подбор": WEIGHTS,
    "Итоговый без «формы» (тип, онгоинг, год)": {**WEIGHTS, "use_form": False},
    "Итоговый, свежее важнее (полураспад 3 года)": {**WEIGHTS, "half_life": 3.0},
}
TOP_K = (10, 50, 100)


def _folds(items: list, k: int, rng: random.Random) -> list[list]:
    items = items[:]
    rng.shuffle(items)
    return [items[i::k] for i in range(k)]


def evaluate(library: list, catalog: dict, methods=METHODS, k: int = 5, seed: int = 1) -> dict:
    rng = random.Random(seed)
    titles = catalog["titles"]
    pos = [t for t in library if t.status in POSITIVE]
    neg = [t for t in library if t.status in NEGATIVE]
    pos_folds, neg_folds = _folds(pos, k, rng), _folds(neg, k, rng)

    stats = {
        name: {"pos_hits": {K: 0 for K in TOP_K}, "neg_hits": {K: 0 for K in TOP_K}, "pairs": 0, "wins": 0.0}
        for name in methods
    }
    totals = {"pos": 0, "neg": 0, "pos_in_pool": 0, "pool": 0}
    for hidden_pos, hidden_neg in zip(pos_folds, neg_folds):
        hidden = {t.slug_url for t in hidden_pos + hidden_neg}
        train = [t for t in library if t.slug_url not in hidden]
        hp = {t.slug_url for t in hidden_pos}
        hn = {t.slug_url for t in hidden_neg}
        totals["pos"] += len(hp)
        totals["neg"] += len(hn)
        for name, weights in methods.items():
            weights = dict(weights)
            half_life = weights.pop("half_life", None)
            use_form = weights.pop("use_form", True)
            model = Recommender(train, catalog, weights=weights, half_life=half_life, use_form=use_form)
            pool = model.candidates()
            if name == next(iter(methods)):
                totals["pool"] += len(pool)
                totals["pos_in_pool"] += len(hp & set(pool))
            ranked = [r["slug_url"] for r in model.score(pool, explain=False)]
            for K in TOP_K:
                top = set(ranked[:K])
                stats[name]["pos_hits"][K] += len(top & hp)
                stats[name]["neg_hits"][K] += len(top & hn)
            # Пары «дочитанное против брошенного»: оцениваем все спрятанные с карточкой.
            known = [s for s in hidden if s in titles]
            scored = {r["slug_url"]: r["score"] for r in model.score(pool + [s for s in known if s not in pool], explain=False)}
            for a in hp & scored.keys():
                for b in hn & scored.keys():
                    stats[name]["pairs"] += 1
                    stats[name]["wins"] += 1.0 if scored[a] > scored[b] else 0.5 if scored[a] == scored[b] else 0.0
    totals["pool"] //= k
    return {"totals": totals, "methods": stats}


def format_report(report: dict) -> str:
    t = report["totals"]
    lines = [
        f"Спрятано дочитанных: {t['pos']}, брошенных: {t['neg']}. "
        f"Кандидатов в каждом прогоне: около {t['pool']}.",
        f"Из спрятанных дочитанных в кандидаты вообще попало {t['pos_in_pool']} из {t['pos']}.",
        "",
        "Способ | дочитанное в топ-10 / 50 / 100 | брошенное в топ-10 / 50 / 100 | дочитанное выше брошенного",
    ]
    for name, s in report["methods"].items():
        pos = " / ".join(str(s["pos_hits"][K]) for K in TOP_K)
        neg = " / ".join(str(s["neg_hits"][K]) for K in TOP_K)
        auc = f"{100 * s['wins'] / s['pairs']:.0f}%" if s["pairs"] else "—"
        lines.append(f"{name} | {pos} | {neg} | {auc}")
    rnd = " / ".join(f"{t['pos'] * K / max(t['pool'], 1):.1f}" for K in TOP_K)
    lines.append(f"Наугад (ожидаемо) | {rnd} | — | 50%")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    from recs.library import apply_feedback, load_library

    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("library", type=Path)
    parser.add_argument("--catalog", type=Path, default=Path("data/catalog.json"))
    parser.add_argument("--seed", type=int, default=1)
    parser.add_argument("--feedback", type=Path, help="твои оценки и причины броска (json)")
    args = parser.parse_args(argv)
    catalog = json.loads(args.catalog.read_text(encoding="utf-8"))
    library = apply_feedback(load_library(args.library), args.feedback)
    report = evaluate(library, catalog, seed=args.seed)
    print(format_report(report))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
