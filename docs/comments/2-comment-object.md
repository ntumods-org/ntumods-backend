# The comment object

Every endpoint that returns a comment uses this shape:

```json
{
  "id": 1,
  "course": "MH1100",
  "author_name": "alice",
  "content": "Lectures are clear but the finals are hard. Do the tutorials!",
  "is_anonymous": false,
  "is_edited": false,
  "is_mine": true,
  "status": "pending",
  "created_at": "2026-12-26T11:36:31.897941+08:00"
}
```

| Field | What to do with it |
|---|---|
| `id` | Use it in the `/comments/{id}/` URLs |
| `course` | Course code |
| `author_name` | Show it as is. For anonymous comments it's already `"Anonymous"`, and the real name is never sent |
| `content` | Plain text, up to 2000 characters. Render it as text, not HTML |
| `is_anonymous` | True if the author hid their name |
| `is_edited` | Show a small "(edited)" |
| `is_mine` | True if the logged-in user wrote it. Show edit and delete, and hide report |
| `status` | `pending`, `published` or `hidden`, see below |
| `created_at` | ISO time in Singapore time (+08:00) |

## Status

| Status | Who can see it | What to show |
|---|---|---|
| `published` | Everyone | Normal comment |
| `pending` | Only the author | "Waiting for review" |
| `hidden` | Only the author | "Hidden by a moderator" |

Deleted comments never come back from any endpoint, not even to the person who wrote them.

Next: [Reading comments](3-reading-comments.md)
