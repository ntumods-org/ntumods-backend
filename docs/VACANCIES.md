# Vacancies API (for frontend)

This is for whoever shows vacancies and waitlists on the course page or the planner. There is one endpoint. It needs no login, and it keeps working when NTU's site is down, because it only reads our own database.

```
GET /vacancies/?codes=SC1007,MH1100
```

Send up to 10 course codes separated by commas. You can try it in Swagger: run the backend and open http://127.0.0.1:8000/.

## What you get

```json
{
  "state": "live",
  "courses": [
    {
      "code": "SC1007",
      "semester": "2026 2",
      "listed": true,
      "checked_at": "2027-01-12T09:59:50+08:00",
      "changed_at": "2027-01-12T09:55:12+08:00",
      "indexes": [
        { "index": "10294", "vacancies": 3, "waitlist": 0 },
        { "index": "10295", "vacancies": 0, "waitlist": 12 }
      ]
    }
  ]
}
```

| Field | Meaning |
|---|---|
| `code` | Course code. Courses come back in the order you asked. Codes we don't know are left out. |
| `semester` | Year and semester as NTU writes it. Empty if we haven't read this course yet. |
| `listed` | `false` if NTU says the course isn't offered. The last numbers are still there. |
| `checked_at` | When NTU last answered for this course. `null` if it never has. |
| `changed_at` | When any of its numbers last changed. `null` if we haven't seen a change. |
| `indexes` | Match these to the course's indexes by `index`. |
| `vacancies`, `waitlist` | A number, or `null` if NTU didn't show one. |

More than 10 codes gives a 400. If you leave `codes` out, you only get the `state`.

## What to show

`state` is about the whole system, not one course.

| `state` | Meaning | Suggested text |
|---|---|---|
| `live` | Numbers are updating | Updated 1 min ago |
| `closed` | NTU's page is closed. It opens from 9am to 10pm. | Numbers from 9:58 pm. Updates start again at 9 am. |
| `ntu_down` | We are asking but NTU isn't answering | NTU's site isn't responding. Numbers from 12 min ago. |
| `stopped` | Our own reader has a problem | Updates are delayed. Numbers from 25 min ago. |
| `off_season` | It isn't course registration or add/drop | Hide the numbers |

## Things to watch out for

- **Always show how old the numbers are**, using `checked_at`. Even when the state is `live`, one course can be older than the others.
- **`null` is not 0.** Show a dash. Showing 0 would tell students the index is full.
- **An index can be missing** from `indexes`, for example if NTU just added it. Show a dash there too.
- **The first look at a course can be up to 30 minutes old.** Asking for it tells our reader that someone is looking, so newer numbers are usually there the next time you ask. Just after 9am it can take a few minutes, because every course needs new numbers at once. After that they are normally 1 to 2 minutes old. When students are looking at hundreds of different courses at once, expect 3 to 5 minutes.

## How often to ask

Ask again every 30 seconds while the page is open and visible, and only for the courses on screen. Asking faster doesn't help, because replies are kept for 15 seconds. If the state is `closed` or `off_season`, every 5 minutes is enough.

Put all the courses in one request instead of sending one request each.

## Not available yet

- The history of an index. We save every change from the first day, so it can be added later.
- Alerts when a seat opens.
