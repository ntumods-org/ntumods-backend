# Comments API (for frontend)

This is for whoever builds the comment section on the course page. The backend part is done, so here is what it does, what you send and what you get back, and a few things that will bite you if you dont know them.

You can try everything in Swagger. Run the backend locally and open http://127.0.0.1:8000/. Production will be at https://backend.ntumods.org after it's deployed and someone runs the migration.

## Read in this order

1. [Before you start](1-before-you-start.md): login isn't built yet, and new comments wait for review
2. [The comment object](2-comment-object.md): the fields and what each status means
3. [Reading comments](3-reading-comments.md): the course list, one comment, and my comments
4. [Writing comments](4-writing-comments.md): post, edit and delete
5. [Reporting](5-reporting.md): the report button and its reasons
6. [Rate limits and errors](6-rate-limits-and-errors.md): 429s and the error format
7. [Screens to build](7-screens-to-build.md): the UI we need, and what isn't there yet

## All endpoints

All bodies are JSON (`Content-Type: application/json`).

| Method | URL | Login | Does | Details |
|---|---|---|---|---|
| GET | `/comments/course/{code}/` | No | Published comments of a course, newest first | [Reading](3-reading-comments.md#list-a-courses-comments) |
| POST | `/comments/course/{code}/` | Yes | Write a comment | [Writing](4-writing-comments.md#write-a-comment) |
| GET | `/comments/{id}/` | No | One comment | [Reading](3-reading-comments.md#one-comment) |
| PATCH | `/comments/{id}/` | Yes, author | Edit | [Writing](4-writing-comments.md#edit) |
| DELETE | `/comments/{id}/` | Yes, author | Delete | [Writing](4-writing-comments.md#delete) |
| POST | `/comments/{id}/report/` | Yes, not the author | Report | [Reporting](5-reporting.md) |
| GET | `/comments/me/` | Yes | My comments, with their status | [Reading](3-reading-comments.md#my-comments) |

If something here doesn't match what the API does, it's probably the doc that's wrong, so ping me.
