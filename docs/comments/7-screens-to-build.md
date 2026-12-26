# Screens to build

1. **Comments on the course page.** Published comments, newest first, with a "load more" button or pages. Show "Anonymous" names as they come, and "(edited)" when `is_edited` is true. See [Reading comments](3-reading-comments.md).
2. **Write box.** A textarea with a 2000 character counter and a "Post anonymously" checkbox. After posting, say it's waiting for review. See [Writing comments](4-writing-comments.md).
3. **Edit and delete** on the user's own comments (`is_mine`). Warn that edits are reviewed again, and confirm before deleting.
4. **Report dialog.** A reason dropdown from the table in [Reporting](5-reporting.md) and an optional details box. Show it only for logged-in users and not on their own comments.
5. **My comments page.** All of the user's comments with a badge for `pending`, `published` and `hidden`.

## Not there yet

- Login (see [Before you start](1-before-you-start.md)).
- The moderation model. Until then every comment is reviewed by hand.
- Replies, likes, and sorting other than newest first.
- There's no seperate endpoint for "how many comments does this course have". Use `count` from the list with `page_size=1`.

Back to the [start](README.md)
