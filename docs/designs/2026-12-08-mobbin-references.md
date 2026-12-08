# Interface references from Mobbin (2026-12-08)

Purpose: ground the Study-centred app in patterns that shipped products
already use. These are conventions, not proof that a pattern works better.
We borrow interaction patterns only. No layouts, text or assets are copied.
Searches were made on the web platform through Mobbin's MCP.

## Project lists

- Table with column headers and a row action:
  [Optimal Workshop](https://mobbin.com/screens/2f03450e-f72f-4704-96c5-df9d46d571cb),
  [Hex](https://mobbin.com/screens/4c23fb72-4aeb-4883-998a-549f0c2cd80d).
- A dashed "create new" card above the list, status chip per row:
  [User Interviews](https://mobbin.com/screens/4352aba8-3335-44c3-8da7-9dee62aeecf3).
- Card grid for very few items:
  [Lyssna](https://mobbin.com/screens/9f6922ca-abcd-47ed-8e5f-809fd0fd559b).

Applied in ticket 02 follow-up: Studies page is a table (Name, Up next, Last
activity, Actions) under a dashed "Start a new Study" card. On a phone each row
becomes a labelled card.

## Steps and progress

- Checklist with a count and a bar:
  [Outseta](https://mobbin.com/screens/b1bcf27d-e787-4a4d-81f7-a1ec5515f5fe),
  [Remote](https://mobbin.com/screens/ccae60b5-a85f-4803-a8ee-7d21e645b1bd),
  [Todoist](https://mobbin.com/screens/8abbf832-146c-4049-b2d7-c99e3113d869).
- Current step is a highlighted row with one primary button:
  [Wix](https://mobbin.com/screens/ba505e36-28c4-4b67-a1f5-d59e715d1e37).
- Numbered cards, each with one line of explanation and its action:
  [Adaline](https://mobbin.com/screens/c617c1d0-6d58-46c3-81e5-a598bb5b188c).

To apply in ticket 03: show "2 of 5 steps done" with a bar in the header
block; keep one line of explanation under each step in the rail.

## Settings

- Providers as a table (name, environment variable in monospace, configured or
  not, last updated, edit) and a toast after saving:
  [Braintrust](https://mobbin.com/screens/df7dc902-f414-4799-80e0-6c0b833d0fe0).
- A short "how it works" box above a default-model select:
  [Retool](https://mobbin.com/screens/fb50d9b9-96bc-4f79-ad46-c19672f1552c).
- Rows with the title and help on the left and the control on the right, with
  reset and "defaults to X" hints:
  [Relevance AI](https://mobbin.com/screens/c2a24da7-c90a-447c-a418-52feaad57343),
  [Descript](https://mobbin.com/screens/149858f8-610d-45c7-bf97-f72bd2bfd6f1).

To apply in tickets 10 and 11: label and help left, control right; keys listed
with name, environment variable name and a configured state; "reset to
defaults"; a short confirmation after saving. Key values are never shown.
