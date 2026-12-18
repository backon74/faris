import { defineConfig, devices } from "@playwright/test";

const PORT = 3100;

export default defineConfig({
  testDir: "./tests",
  forbidOnly: Boolean(process.env.CI),
  retries: process.env.CI ? 1 : 0,
  use: {
    ...devices["Desktop Chrome"],
    baseURL: `http://localhost:${PORT}`,
    viewport: { width: 1280, height: 820 },
    launchOptions: {
      args: [
        // A fake microphone, so the voice tests run without a person.
        "--use-fake-ui-for-media-stream",
        "--use-fake-device-for-media-stream",
        // Test machines draw 3D slowly. The page then shows its still version.
        "--disable-3d-apis",
      ],
    },
  },
  webServer: {
    command: `npm run build && npm run start -- -p ${PORT}`,
    port: PORT,
    reuseExistingServer: !process.env.CI,
    timeout: 120_000,
  },
});
