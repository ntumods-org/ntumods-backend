# Rate limits and errors

## Rate limits

| What | Limit per user |
|---|---|
| Posting and editing, together | 3 per minute |
| Reports | 20 per hour |

Over the limit you get:

```
429
Retry-After: 60
{"detail": "Request was throttled. Expected available in 60 seconds."}
```

`Retry-After` is in seconds. Disable the button and show something like "Slow down a bit, try again in 60s".

**Failed requests count too.** A 400 for an empty comment still uses up one of the 3. So check on the frontend before sending: trim the text, don't send empty text, and keep it at 2000 characters or less (1000 for report details). A character counter on the text box helps alot here. Reading and deleting are never limited.

## Errors in general

- 400: `{"field_name": ["message", ...]}`. Show it next to that field.
- Everything else (403, 404, 405, 429): `{"detail": "message"}`.

Next: [Screens to build](7-screens-to-build.md)
