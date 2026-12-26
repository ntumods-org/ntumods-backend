# Before you start

## Login isn't built yet

Reading comments works for everyone. Posting, editing, deleting, reporting and "my comments" need a logged-in user, and right now a logged-out request gets this:

```json
403
{"detail": "Authentication credentials were not provided."}
```

Build the logged-out state first: show the comments, and a "Log in to comment" message instead of the write box. Once we pick a login method, only the way the request is sent changes. The endpoints and the JSON stay the same. After login is added this might come back as 401 instead of 403, so treat both as "send them to log in".

## Every new comment waits for review for now

We don't have the moderation model yet, so a mod approves each comment in Django admin. A new comment won't show on the course page until then. (maybe we should?)

Later the model will publish clean comments right away, so don't hardcode "always pending". Just use the `status` you get back. The statuses are explained in [The comment object](2-comment-object.md#status).

Next: [The comment object](2-comment-object.md)
