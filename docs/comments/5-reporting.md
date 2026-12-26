# Reporting

```
POST /comments/1/report/
{"reason": "spam", "details": "Same text posted 5 times"}
```

Login needed, and you can't report your own comment. Limit: 20 reports per hour.

`details` is optional, up to 1000 characters. `reason` has to be one of these:

| `reason` | Label you can use |
|---|---|
| `abuse` | Insults or threatens someone |
| `hate` | Attacks a group of people |
| `sexual` | Sexual content |
| `personal_info` | Shares personal information |
| `spam` | Spam or advertising |
| `other` | Something else |

```json
201 (new report) or 200 (they already reported this one)
{"id": 1, "reason": "spam", "details": "Same text posted 5 times", "created_at": "..."}
```

Both mean it worked, so show the same "Thanks, a moderator will take a look". Each person counts once per comment. When 3 different people report a comment, it goes back to review on its own, so it can disappear from the list on the next refresh.

Other answers:
- 403 `{"detail": "You cannot report your own comment."}`. Hide the button when `is_mine` is true and you won't see this.
- 404 if the comment isn't published (or doesn't exist).
- 400 `{"reason": ["\"nope\" is not a valid choice."]}` for a reason that isn't in the list.

Next: [Rate limits and errors](6-rate-limits-and-errors.md)
