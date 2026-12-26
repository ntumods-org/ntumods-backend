# Reading comments

None of these are rate limited.

## List a course's comments

```
GET /comments/course/MH1100/?page_size=2
```

No login needed. You get published comments only, newest first:

```json
{
  "count": 5,
  "prev": null,
  "next": "https://backend.ntumods.org/comments/course/MH1100/?page=2&page_size=2",
  "total_pages": 3,
  "results": [ ...comment objects... ]
}
```

Each item in `results` is a [comment object](2-comment-object.md).

- `page_size` is 10 by default and 30 at most. If you ask for more you just get 30.
- **Asking for a page after the last one gives you the last page again, not an empty one.** For infinite scroll, stop when `next` is `null`. If you keep adding 1 to `page` you'll get the same comments forever.
- `page=0` gives 404 `{"detail": "Invalid page."}`. Please only send numbers: `page=abc` currently crashes with a 500. That's a bug in the shared pagination, not in comments.
- The course code has to be uppercase. `mh1100` gives 404 `{"detail": "No Course matches the given query."}`.
- A course with no comments gives `count: 0`, `results: []` and `total_pages: 1`.

## One comment

```
GET /comments/1/
```

No login needed. You get 200 with the comment object if it's published. The author can also open their own `pending` and `hidden` comments.

Anything else gives 404 `{"detail": "No CourseComment matches the given query."}`: a comment that doesn't exist, was deleted, or isn't published and isn't yours. You can't tell those apart, on purpose.

## My comments

```
GET /comments/me/
```

Login needed. Same page format as the course list, with the user's own comments from every course (except deleted ones), newest first. This is where `pending` and `hidden` show up, so give each comment a status badge.

Next: [Writing comments](4-writing-comments.md)
