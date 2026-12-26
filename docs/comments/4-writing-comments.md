# Writing comments

All of these need login. Posting and editing share a limit of 3 per minute, see [Rate limits and errors](6-rate-limits-and-errors.md).

## Write a comment

```
POST /comments/course/MH1100/
{"content": "Good module", "is_anonymous": false}
```

`is_anonymous` is optional and false by default. On success you'll recieve 201 with the new comment, and it will usually be `pending`. Don't add it to the public list. Show "Thanks! Your comment will appear after it's reviewed", or show it only to the author with a pending badge.

Errors come back per field, so you can show them under the text box:

```json
400
{"content": ["This field may not be blank."]}
{"content": ["This field is required."]}
{"content": ["Ensure this field has no more than 2000 characters."]}
```

Text that's only spaces counts as blank.

## Edit

```
PATCH /comments/1/
{"content": "New text"}
```

Send only the fields that change: `content`, `is_anonymous` or both. You get back 200 with the updated comment.

**If the text changes, the comment goes back to `pending`** and disappears from the course page until it's reviewed again. Warn the user before they save, something like "Edited comments are reviewed again". Changing only `is_anonymous` doesn't do this.

Someone else's comment gives 403 `{"detail": "You can only change your own comments."}`. Use PATCH, because PUT gives 405.

## Delete

```
DELETE /comments/1/
```

204 with no body. It's gone for everyone, and there's no undo, so ask "Delete this comment?" first. Deleting isn't rate limited.

Next: [Reporting](5-reporting.md)
