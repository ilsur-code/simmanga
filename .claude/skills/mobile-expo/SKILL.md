---
name: mobile-expo
description: Use when building or changing a mobile app for iOS or Android, or a cross-platform app with React Native or Expo. Triggers include "мобильное приложение", "мобилка", "iOS", "Android", "Expo", "React Native", "TestFlight", "App Store", "Google Play", "экран приложения", "иконка приложения". Covers the Expo stack on Windows, screen design via Mobbin references, building with EAS, beta testing and release.
---

# Мобильные приложения (Expo)

Вместе с этим скиллом всегда подключай `design-quality`.

## Стек по умолчанию
- Expo (последний SDK) + TypeScript + Expo Router (навигация на файлах).
- Стили: NativeWind (Tailwind для React Native) или StyleSheet — выбери один вариант на проект и не смешивай.
- Анимации: react-native-reanimated + react-native-gesture-handler. Хаптики: expo-haptics. Эффекты частиц и сложная графика: @shopify/react-native-skia.
- Данные: Supabase. Аналитика: PostHog (есть SDK для React Native) — ставить сразу.
- Перед использованием библиотеки проверь через Context7, что она совместима с текущим SDK Expo.

## Важно: я на Windows
- Локально запускать через Expo Go или development build на Android-эмуляторе или своём телефоне.
- iOS собирается **только в облаке через EAS Build** (`eas build -p ios`). Локальной сборки iOS без Mac нет.
- Отправка в сторы: `eas submit`. Нужен Apple Developer аккаунт ($99/год). Регистрировать его через приложение Apple Developer, а не через сайт — так меньше проблем.
- Инструменты, которым нужен Mac (Xcode agentic coding, showtime, SwiftUI), здесь недоступны. Если без них никак — скажи мне.

## Порядок работы над приложением
1. Уточни: главная задача пользователя, 3–5 ключевых сценариев, нужен ли вход в аккаунт и офлайн-режим.
2. Сначала карта экранов и логика (можно ASCII-схемой экранов), потом визуал.
3. Референсы: найди похожие экраны в Mobbin MCP (онбординг, оплата, профиль и т.д.) и https://scrn.gallery (приложения из СНГ). Покажи мне 2–3 варианта и только потом делай.
4. Если есть макет — бери его из Figma MCP. Figma-киты iOS 27 / macOS 27 есть в Figma Community.
5. Следуй платформенным нормам: iOS Human Interface Guidelines и Material 3. Учитывай safe area, жесты «назад», тач-зоны от 44pt.

## Инструменты — меню, бери по задаче
> Из разбора Telegram-каналов. Не нужно использовать всё. Перед использованием проверь, что инструмент жив и совместим. Сторонние скиллы — только после проверки кода.
| Что | Ссылка | Для чего |
|---|---|---|
| App Store Connect CLI | https://github.com/rorkai/App-Store-Connect-CLI | TestFlight, отправка на ревью, группы тестеров из терминала |
| Dresser | https://dresser.mishanaer.com | Мокапы устройств из скриншота (для стора и соцсетей) |
| Шаблоны иконок и кнопок | https://github.com/mishanaer/testflight | Иконка приложения |
| lidar skill | https://lidar.mishanaer.com/skill.md | Мониторинг позиций приложения в чартах App Store / Google Play (сторонний скилл, читать перед установкой) |
| mobile-ui-design skill | https://github.com/amthai/mobile-ui-design | Дизайн 10–12 ключевых экранов в Figma: бриф → направление → рефы Mobbin → дизайн (сторонний, читать перед установкой) |
| PostHog / Amplitude | https://posthog.com | Продуктовая аналитика, у Amplitude есть MCP |

## Релиз и бета-тест
- Бета: TestFlight (iOS) и внутреннее тестирование Google Play. Плюс чат бета-тестеров в Telegram для обратной связи.
- Сценарий из каналов: маленький продукт под свою боль → TestFlight → чат тестеров → рассказывать о процессе публично.

## Если нужен десктоп или нативный iOS
- Десктоп (Windows, macOS): Tauri + React.
- Нативный iOS (SwiftUI, SceneKit) — только с Mac. Предложи, только если Expo реально не справляется.

## Чеклист перед сдачей
- [ ] Маленький (iPhone SE) и большой экран, тёмная тема, крупный системный шрифт.
- [ ] Состояния: загрузка, пусто, ошибка, нет сети.
- [ ] Клавиатура не закрывает поля ввода.
- [ ] Разрешения (камера, уведомления, геолокация) запрашиваются в момент, когда нужны, с понятным текстом.
- [ ] `npx expo-doctor` без ошибок, приложение запускается.
- [ ] Ключи — в EAS Secrets или `.env`, не в коде.
