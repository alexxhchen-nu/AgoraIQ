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

## Publishing, loading and floating next-step controls

Publishing (flows): a short dialog first says what will happen and who can
see it, then the same dialog shows the live link with "Copy link", a "live"
status, "Anyone with the link can access" and an "Unpublish" button:
[Plane, publishing a page](https://mobbin.com/flows/a1a0fe8f-b514-422d-93e4-c293e65e819d?tab=screens),
[Notion, publish tab](https://mobbin.com/flows/5459d6ef-38c0-4a55-bf1e-329cca6d4bdd?tab=screens),
[Adobe Express, publish options](https://mobbin.com/flows/5d09be9a-d3f2-4ad0-9fcf-b82254f83366?tab=screens).
Audience is stated in words before publishing:
[Kajabi](https://mobbin.com/screens/5a66e666-c332-4373-9e2d-47095450d82a),
[Substack](https://mobbin.com/screens/3c845084-0bdc-415a-9d08-0f7053dd8e34),
[Behance](https://mobbin.com/screens/7fb7a445-72f1-4deb-992a-d232982654ac).

Loading: a few dots, centred, often with one plain sentence under them:
[Coinbase](https://mobbin.com/screens/f86b5b1a-a34a-4001-a67b-758eed1a3e9e),
[Spotify](https://mobbin.com/screens/417e8997-a527-4442-970b-1cf58217606a),
[Skillshare](https://mobbin.com/screens/88c2216e-6a4f-4a3b-8376-47849f6974e1).

Floating next step: a bar or buttons fixed over the content with Back and
Next, sometimes with a count such as 1/5:
[Julienne](https://mobbin.com/screens/98649fbb-7de2-4bbf-b9a5-72e9bed2629d),
[Greptile](https://mobbin.com/screens/ae38624e-550e-4be7-8b61-20b9887b0277),
[Bolt.new](https://mobbin.com/screens/71f19118-6662-48e0-b1e9-10b8a606a9c5).

Applied: the loading state is dots plus one sentence; the Study page shows a
floating glass "Up next" bar once the header block has scrolled away; the
Report panel states the audience in words and asks for a deliberate slide
before anything is published, and will show the link with Copy and Unpublish
once publishing exists (ticket 12).

## Adding material (ticket 04)

Choosing a source: option cards with an icon, a name and one line, grouped:
[Zapier](https://mobbin.com/screens/fda9be6b-7e6a-4dc3-a08c-e5e9fab954c2),
[Databricks](https://mobbin.com/screens/b5bd331d-eeb6-4987-8808-a954395519b7),
[Notion](https://mobbin.com/screens/0616d54f-6fba-4d7e-bf92-2780564f5363).

Upload area: a dashed box with one sentence and one line naming the formats
and the size limit:
[Unify](https://mobbin.com/screens/d1974624-ee4b-468a-b603-b472b193e11d),
[Chatbase](https://mobbin.com/screens/2690363e-5752-4d08-aa03-6ad2dbc42f27),
[Fiverr](https://mobbin.com/screens/9feef30c-b0e1-4cde-ac17-6d149f641206).

Progress and errors, one row per file with its own status and reason:
[PandaDoc](https://mobbin.com/screens/6e7783c1-2ce2-4ba2-832d-bab89ec45f67),
[AWS](https://mobbin.com/screens/d0b2a1fa-99a9-4c29-ba83-f77a3f850d40),
[Whop](https://mobbin.com/screens/03fc821c-eec1-4278-bf97-8f8ac202d34c),
[Proton](https://mobbin.com/screens/12f6528d-e78a-4540-9087-784c0baa9172).

Summary after import: imported, failed with the reason, duplicates skipped:
[Shopify](https://mobbin.com/screens/16fc3a9e-faeb-4ae3-8bec-59851031656d),
[Square](https://mobbin.com/screens/a13e0b6c-1806-4f5c-a390-956c0fe93ad5),
[Remote](https://mobbin.com/screens/df714691-d3d1-41b2-b193-8719780717d3).

Applied: option cards in two groups, a dashed upload box with the limit line,
a one-line summary ("Added 2 · Skipped 1 · Not added 1") above one row per
file, and the Sources step turning done as soon as one source is added.
Not applied: real per-file upload progress (the server takes the batch in one
request, so the panel shows dots and one sentence), and a "fix and reimport"
action (the reason is shown instead).

