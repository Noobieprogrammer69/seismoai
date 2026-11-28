import { request, type FullConfig } from '@playwright/test';

export default async function setup(config: FullConfig) {
  const client = await request.newContext({ baseURL: config.projects[0].use.baseURL });
  const deadline = Date.now() + 60000;
  try {
    while (Date.now() < deadline) {
      try {
        const response = await client.get('/api/health', { timeout: 3000 });
        if (response.ok()) return;
      } catch {
        /* A restarted web container may not yet have a DNS entry. */
      }
      await new Promise((resolve) => setTimeout(resolve, 1000));
    }
    throw Error(
      'SeismoAI web/API did not become ready within 60 seconds. Start docker compose up -d --wait api web first.'
    );
  } finally {
    await client.dispose();
  }
}
