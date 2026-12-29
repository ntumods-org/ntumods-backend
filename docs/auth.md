# Login with Microsoft and Google

All endpoints are under `https://backend.ntumods.org/auth/`. Field names are in `snake_case`, like the rest of the API.

## Flow

1. The frontend generates a random `state`, keeps it in `sessionStorage`, and sends the browser (a page navigation, not a fetch) to `GET /auth/login/microsoft/?state=<state>` or `GET /auth/login/google/?state=<state>`.
2. The user logs in with the provider, which returns them to the backend.
3. The backend sends the browser to the frontend's `/login` page, with either
   - `?code=<code>&state=<state>` on success, or
   - `?error=<error code>` on failure.
4. The frontend checks that `state` equals the one it stored, then exchanges the code with `POST /auth/token/`.

`state` must be 32 to 128 characters out of `A-Z a-z 0-9 _ -`; `crypto.randomUUID()` works. If it does not match in step 4, discard the code: someone may be trying to log the user in to an account that is not theirs.

The code works once and expires after a minute. Tokens are never put in a URL.

## Endpoints

### `POST /auth/token/`

Request: `{ "code": "..." }`

Response `200`:

```json
{
  "access_token": "eyJ...",
  "refresh_token": "eyJ...",
  "token_type": "Bearer",
  "expires_in": 1800,
  "user": {
    "id": 42,
    "name": "Tan Ah Kow",
    "email": "tanahkow001@e.ntu.edu.sg",
    "avatar": null
  }
}
```

`expires_in` is the lifetime of the access token in seconds. `avatar` is a URL or `null`; it is always `null` for users who have only logged in with Microsoft.

Response `400` with `"code": "invalid_code"`: the code is wrong, expired or already used. Start the login again.

### `POST /auth/token/refresh/`

Request: `{ "refresh_token": "..." }`

Response `200`: `{ "access_token": "eyJ...", "token_type": "Bearer", "expires_in": 1800 }`

The refresh token is not replaced. It lasts 30 days from the login, after which the user logs in again.

Response `401`: the refresh token is expired or revoked, or the account is disabled. Clear the stored login.

### `GET /auth/me/`

Requires the access token. Returns the same `user` object as above.

### `POST /auth/logout/`

Request: `{ "refresh_token": "..." }`. Response: `204`, even if the token is no longer valid.

An access token that was already issued keeps working until it expires, so the frontend must delete it too.

## Using the access token

Send `Authorization: Bearer <access_token>`. A missing, invalid or expired token gives `401`; refresh once and retry.

Only endpoints that need a login check the token. For a new one, set `authentication_classes = [JWTAuthentication]` and `permission_classes = [IsAuthenticated]` on the view, as in `CurrentUserView`.

## Error codes

| `error` | Meaning |
| --- | --- |
| `access_denied` | The user cancelled, or did not give permission |
| `email_not_allowed` | Not an NTU email, or the provider has not verified it |
| `account_disabled` | An admin has disabled the account |
| `provider_unavailable` | The provider is not set up on this server |
| `invalid_request` | `state` is missing or malformed |
| `login_failed` | Anything else; the user can try again |

## Accounts

- An account is created on the first login. Logging in with the other provider and the same email leads to the same account.
- A login is never linked to an account made in the admin page, even if the email is the same.
- Only emails in `LOGIN_ALLOWED_EMAIL_DOMAINS` (comma-separated, default `e.ntu.edu.sg`) can log in.

## Setup

Register an app with each provider, and set the client IDs and secrets from `.env.example`. The redirect URIs to register are:

- `<BACKEND_URL>/auth/callback/microsoft/`
- `<BACKEND_URL>/auth/callback/google/`

In production, set `BACKEND_URL=https://backend.ntumods.org` and `FRONTEND_URL=https://www.ntumods.org`, use a `SECRET_KEY` of at least 32 characters (it signs the tokens), and run `python manage.py migrate`.

To test the frontend locally, run the backend locally too: a server always redirects to its own `FRONTEND_URL`, so the production backend cannot return to `localhost`.
