# Куча инструментов для Claude Code (сбор, без установки)

> Статус: **только собираем**. Ничего не установлено. Перед установкой каждого пункта нужно прочитать код и проверить его сканером (см. раздел 5).
> Звёзды и версии взяты из сторонних обзоров (на 11.12.2026). Актуальные цифры нужно смотреть на GitHub.

---

## 1. Awesome-списки (каталоги, где искать всё остальное)
| Репозиторий | Что это |
|---|---|
| [hesreallyhim/awesome-claude-code](https://github.com/hesreallyhim/awesome-claude-code) | Главный курируемый список: скиллы, агенты, хуки, плагины, команды. Начинать с него |
| [jqueryscript/awesome-claude-code](https://github.com/jqueryscript/awesome-claude-code) | Альтернативный список, есть ссылки на официальные скиллы и `claude-plugins-official` |
| [VoltAgent/awesome-agent-skills](https://github.com/VoltAgent/awesome-agent-skills) | Большой каталог скиллов, хуков и оркестраторов (уже был в разборе каналов) |
| [rohitg00/awesome-claude-code-toolkit](https://github.com/rohitg00/awesome-claude-code-toolkit) | Набор: 135 агентов, 176+ плагинов, хуки, правила. ⚠️ Ставится целым маркетплейсом, поэтому ставить всё сразу не стоит |
| [ComposioHQ/awesome-claude-plugins](https://github.com/ComposioHQ/awesome-claude-plugins) | Список плагинов, которые авторы считают готовыми к работе |
| `claude-plugins-official` (Anthropic) | Официальный маркетплейс, подключается в Claude Code по умолчанию. Самый безопасный источник |

## 2. Память между сессиями
| Инструмент | Что делает | Заметки |
|---|---|---|
| [thedotmack/claude-mem](https://github.com/thedotmack/claude-mem) | Автоматически записывает, что происходило в сессиях, делает выжимки, хранит их локально (SQLite + векторный поиск ChromaDB) и подмешивает в новые сессии. Веб-просмотрщик на localhost:37777 | Ставится как плагин: `/plugin marketplace add thedotmack/claude-mem`. Нужен Node 18+, при первом запуске сам доустанавливает Bun и uv. ⚠️ Есть **фейковый форк sloki13/claude-mem** с криптотокеном $CMEM. Брать только `thedotmack` |
| Встроенная память Claude Code | Папка `memory/` + `MEMORY.md`, которая уже работает в этой сессии | Без сторонних зависимостей. Для начала её может хватить |

## 3. Фреймворки «как работать» (планирование → код → проверка)
| Фреймворк | Суть | Когда подходит |
|---|---|---|
| [Get Shit Done (GSD)](https://github.com/gsd-build/get-shit-done) | Метапромптинг и spec-driven подход против «гниения контекста». Шесть команд: init → discuss → plan → execute → verify → ship. Установка: `npx get-shit-done-cc@latest`, проверка: `/gsd:help` | Быстро довести фичу или проект соло, без лишней бюрократии |
| [obra/superpowers](https://github.com/obra/superpowers) | Набор скиллов, который держит Claude в цикле «брейншторм → TDD → дебаг → ревью» | Самый лёгкий вариант. Рекомендуют начинать с него при соло-работе в одном репозитории |
| [GitHub Spec Kit](https://github.com/github/spec-kit) | Спецификация — главный источник правды и хранится в Git | Когда спецификацию должны читать не только разработчики |
| [BMAD-METHOD](https://github.com/bmad-code-org/BMAD-METHOD) | Ролевая модель (аналитик, PM, архитектор, разработчик) с проверками на каждом этапе | Команда, много ролей. Для соло тяжеловат |

> Обзоры советуют **не ставить всё подряд**: один автор из 19 плагинов, установленных за неделю, отключил большинство. Лучше выбрать один фреймворк (GSD или Superpowers) и пожить с ним.

## 4. Obsidian — общий «второй мозг» на все проекты (на будущее)
Сначала можно без интеграций: хранилище Obsidian — это просто папка с .md-файлами. Достаточно положить в неё CLAUDE.md с правилами и дать Claude доступ к этой папке.

| Инструмент | Что делает |
|---|---|
| [vinipx/brain](https://github.com/vinipx/brain) | Готовая заготовка хранилища под Claude Code, 19 слэш-команд |
| [AgriciDaniel/claude-obsidian](https://github.com/AgriciDaniel/claude-obsidian) | Сам раскладывает источники по заметкам и связывает их в граф (по паттерну LLM Wiki Карпатого) |
| [noesskeetit/second-brain-mcp](https://github.com/noesskeetit/second-brain-mcp) | MCP-сервер: семантический поиск по хранилищу. Каждая запись требует подтверждения человеком (это плюс для безопасности) |
| [hydepwns/vault-tree](https://github.com/hydepwns/vault-tree) | Даёт Claude понимание вики-ссылок, бэклинков и frontmatter без запущенного Obsidian |
| [iansinnott/obsidian-claude-code-mcp](https://mcpservers.org/servers/iansinnott/obsidian-claude-code-mcp) | Плагин внутри Obsidian (Obsidian должен быть запущен) |

Идея на потом: одна заметка на проект, заметки на библиотеки и скиллы, связи «проект ↔ используемые инструменты». Сюда же можно перенести этот файл и `Разбор_тг_каналов_2026.md`.

## 5. Сканеры безопасности для скиллов, плагинов и MCP (на будущее)
⚠️ Сканер — тоже чужой код, и его тоже нужно проверять. Они ловят известные паттерны, а не всё подряд.

| Инструмент | Что проверяет |
|---|---|
| [cc-audit](https://docs.rs/crate/cc-audit/latest) (Rust, MIT) | Скиллы, хуки и MCP: 100+ правил (утечка данных, повышение прав, закрепление в системе, prompt injection) |
| [mondoohq/skillcheck](https://awesome.ecosyste.ms/projects/github.com%2Fmondoohq%2Fskillcheck) (Go) | Сверяет установленные скиллы, плагины и MCP с базой хешей |
| [eltociear/skill-audit-mcp](https://claudemarketplaces.com/mcp/eltociear/skill-audit-mcp) | Статический сканер: 17 паттернов атак, отчёт в SARIF |
| [aliksir/claude-code-skill-security-check](https://awesome.ecosyste.ms/projects/github.com%2Faliksir%2Fclaude-code-skill-security-check) | Аудит community-скиллов изнутри Claude Code |
| AgentShield (`security-scan` из affaan-m/everything-claude-code) | Проверяет `.claude/`: CLAUDE.md, settings.json, MCP и хуки |
| [sinewaveai/agent-security-scanner-mcp](https://socket.dev/npm/package/agent-security-scanner-mcp) | MCP-«фаервол» от prompt injection и проверка выдуманных (несуществующих) пакетов |
| [Socket.dev](https://socket.dev) | Проверка npm-пакетов на вредоносный код, в том числе дрейнеры |

**Почему это нужно:** в 2025–2026 годах было несколько волн вредоносных npm-пакетов с криптодрейнерами (тайпсквоттинг, подмена бренда, хуки `postinstall`), в том числе через зависимости, которые добавил AI-агент. Свой минимальный чек-лист перед установкой:
1. Ссылка ведёт на **оригинальный** репозиторий (не форк, не похожее имя).
2. Прочитать SKILL.md и хуки: нет ли `curl | sh`, отправки данных наружу, чтения `~/.ssh`, кошельков, `.env`.
3. В npm-пакетах посмотреть `postinstall` и зависимости.
4. Прогнать сканер (cc-audit или skillcheck).
5. Сначала ставить в проект, а не глобально.

---

## Источники
- [awesome-claude-code (README)](https://raw.githubusercontent.com/hesreallyhim/awesome-claude-code/HEAD/README.md), [DEV: репозиторий, который нужен каждому](https://dev.to/tienbku/the-github-repository-every-claude-code-user-needs-to-bookmark-2b6f)
- [claude-mem — гайд DataCamp](https://www.datacamp.com/ru/tutorial/claude-mem-guide), [Augment: claude-mem](https://www.augmentcode.com/learn/claude-mem-persistent-memory-claude-code)
- [GSD — документация](https://www.mintlify.com/gsd-build/get-shit-done/introduction), [DEV: гайд по GSD](https://dev.to/alikazmidev/the-complete-beginners-guide-to-gsd-get-shit-done-framework-for-claude-code-24h0)
- [DataCamp: spec-driven с Claude Code](https://www.datacamp.com/tutorial/spec-driven-development-with-claude-code), [Spec Kit vs Superpowers](https://dev.to/truongpx396/spec-kit-vs-superpowers-a-comprehensive-comparison-practical-guide-to-combining-both-52jj)
- [Obsidian + Claude Code: полный гайд](https://dev.to/starmorph/obsidian-claude-code-the-complete-integration-guide-8c7)
- [Cyfirma: npm-кампания с криптомалварью](https://www.cyfirma.com/research/new-npm-supply-chain-campaign-identified-a-multi-stage-cryptocurrency-malware-with-more-than-2-7-million-downloads/), [The Hacker News: атаки через AI-агентов](https://thehackernews.com/2026/04/new-wave-of-dprk-attacks-uses-ai.html)
- [Composio: топ плагинов 2026](https://composio.dev/blog/top-claude-code-plugins)
