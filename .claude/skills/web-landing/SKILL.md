---
name: web-landing
description: Use when building or changing a website, landing page, marketing page, portfolio, or web app (Next.js, React, Tailwind, shadcn). Triggers include "сайт", "лендинг", "landing", "веб-приложение", "страница", "портфолио", "дашборд", "сверстай", "задеплой". Covers the default stack, component, animation, shader and font libraries to pick from, deploy options, and a pre-ship checklist.
---

# Веб и лендинги

Вместе с этим скиллом всегда подключай `design-quality`.

## Стек по умолчанию
- Next.js (App Router) + TypeScript + Tailwind CSS + shadcn/ui. Конструктор стиля shadcn: https://ui.shadcn.com/create
- Иконки: lucide-react (идёт с shadcn).
- Данные: Supabase. Аналитика: PostHog — ставить сразу.
- Перед использованием любой библиотеки проверь её актуальную документацию через Context7.

## Порядок работы над лендингом
1. Уточни: для кого страница, одно главное действие (купить, оставить заявку, скачать), есть ли тексты, бренд и референсы.
2. Если есть макет — бери его из Figma MCP или Paper MCP, не придумывай заново. Paper умеет копировать вёрстку живого сайта на канвас: https://paper.design/snapshot-extension
3. Сначала структура блоков (заголовок, ценность, доказательства, CTA), потом визуал.
4. Сначала базовые компоненты shadcn. Эффекты добавляй точечно: 1–2 «вау»-места на страницу, а не везде.
5. Правки по живой странице удобно получать через Agentation (https://agentation.dev): я кликаю по элементу в браузере и пишу комментарий, ты получаешь его через MCP.

## Библиотеки — меню, бери по задаче
> Из разбора Telegram-каналов. Не нужно использовать всё: выбери минимум под задачу. Перед использованием проверь, что библиотека жива и совместима со стеком. Устарела — пропусти и скажи мне.

### Компоненты
| Что | Ссылка | Когда брать |
|---|---|---|
| shadcn/ui | https://ui.shadcn.com | Основа всегда |
| Spell | https://spell.sh (tilt-карточка: https://spell.sh/docs/tilt-card) | Эффектные карточки, интерактив |
| Skiper UI | https://skiper-ui.com/components | Готовые анимированные блоки |
| Unlumen UI | https://ui.unlumen.com/components | Анимированные компоненты |
| mishanaer.com/ui | https://mishanaer.com/ui | Статус с морфингом, матричная анимация, форма пароля, QR, баннер с частицами |
| Interior.dev | https://www.interior.dev | Компоненты интерфейса |
| libraries.dev | https://libraries.dev/waves | Эффекты (волны и др.) |
| Sonner | https://sonner.emilkowal.ski | Тосты-уведомления |

### Анимации и переходы
| Что | Ссылка | Когда брать |
|---|---|---|
| Motion (framer-motion) | https://motion.dev | Основная библиотека анимаций в React |
| Transitions.dev | https://transitions.dev | Переходы между состояниями и страницами |
| Torph | https://torph.lochie.me/examples | Морфинг текста |
| Beam | https://beam.jakubantalik.com | Пульсирующие градиенты |
| Gooey | https://gooey.jakubantalik.com | Liquid-анимации для React |
| unicode-animations | `npm install unicode-animations` | Моноширинные (ASCII) анимации |
| easings.net | https://easings.net | Подбор изинга |
| Web-хаптики | https://haptics.lochie.me | Вибро-отклик на мобильном вебе — только по запросу |

### Шейдеры и 3D
| Что | Ссылка | Когда брать |
|---|---|---|
| Paper Shaders | https://shaders.paper.design | Фоны и градиенты, код без зависимостей. Брать первыми |
| Evil Rabbit Shaders | https://shaders.evilrabbit.com | Шейдерные эффекты |
| radiofun | https://github.com/radiofun | Опенсорсные шейдерные анимации |
| three.js + GSAP | https://threejs.org, https://gsap.com | Только если 3D действительно нужен |
| Hunyuan 3D | — | 3D-модель из фото для three.js |
| OKLCH-градиенты | https://jakub.kr/work/gradients | Плавные градиенты без «грязи» |

### Диаграммы и прочее
- Beautiful Mermaid (Craft) — красивые SVG-диаграммы из текста: https://agents.craft.do/mermaid
- DialKit — панель с ползунками, чтобы подбирать размеры, отступы и анимации руками: https://joshpuckett.me/dialkit. **Только в dev-сборке**, в продакшен не попадает.
- Каталоги, где искать ещё: https://shed.uisamurai.ru (каталог библиотек для вайбкодинга), https://desengs.com (ресурсы design engineering).

### Шрифты
- Geist / Geist Mono (стандарт для Next.js), Geist Pixel (https://vercel.com/font?type=pixel), Geist Rounded (https://mishanaer.com/ui/geist-rounded).
- Open Runde (https://github.com/lauridskern/open-runde), Allo (https://allo.joshpuckett.me), IBM Plex Mono — для ASCII и моноширинного.
- Areal (https://abcdinamo.com/typefaces/areal) — **без кириллицы**.
- Сайт на русском — проверь поддержку кириллицы у каждого шрифта.

## Деплой и хостинг
| Вариант | Когда |
|---|---|
| Vercel (через Vercel MCP) | По умолчанию для Next.js |
| layero.ru | Нужен доступ из РФ, аналог Vercel/Railway, деплой через CLI |
| openberth.io | Деплой одной командой на свой сервер |
| Hetzner VPS | Свой сервер под бэкенд или агента |
Деплой в продакшен — только после моего «да».

## Чеклист перед сдачей
- [ ] Адаптив: телефон 375px, планшет, десктоп. Ничего не вылезает за экран.
- [ ] Состояния: загрузка, пустые данные, ошибка, наведение, фокус с клавиатуры.
- [ ] Производительность: картинки через `next/image`, нет тяжёлых библиотек ради одного эффекта, анимации учитывают `prefers-reduced-motion`.
- [ ] SEO и превью: `title`, `description`, OG-картинка (для портфолио можно видео), favicon, свой домен.
- [ ] Доступность: контраст, `alt` у картинок, кнопки — это `<button>`, ссылки — это `<a>`.
- [ ] Отступы проверены через https://gridray.dev («рентген» отступов).
- [ ] Доступность сайта для AI-агентов (GEO) — по желанию проверить на https://is-agentic.com.
- [ ] `npm run build` проходит без ошибок. Страница просмотрена в браузере (Playwright) на мобильной и десктопной ширине.
- [ ] Секреты в `.env.local`, а не в коде.
