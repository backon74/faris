# Shared code

TypeScript used by both `web/` and `mobile/`.

| File | Contents |
|---|---|
| `api.ts` | Types for the API in Section 5 of the design contract. Written by hand for now; replaced by types generated from the backend OpenAPI schema. |
| `mascot.ts` | Faris state machine (contract Section 7) |
| `i18n/` | Interface text in English and Arabic. Both files must have the same keys. |

Run the tests with `npm test` (Node 22.18 or newer, nothing to install).
