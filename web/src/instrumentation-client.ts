import posthog from "posthog-js";

// Аналитика включается, только когда в окружении есть ключ проекта PostHog.
const token = process.env.NEXT_PUBLIC_POSTHOG_PROJECT_TOKEN;
if (token) {
  posthog.init(token, {
    api_host: process.env.NEXT_PUBLIC_POSTHOG_HOST ?? "https://eu.i.posthog.com",
    defaults: "2026-08-30",
  });
}
