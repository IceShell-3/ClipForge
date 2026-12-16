# Queue preview, clipping only

ClipForge is a clipping app. A finished export can be watched in the Render Queue before it is downloaded. Screens and numbers that are not about clipping come off the product.

## Goals

- Show a video player on a finished render job, using the same file URL as Download.
- Keep Download on that row. A click still saves the MP4.
- Remove Campaigns and Analytics & Earnings from the app.
- Stop reporting campaign counts, view counts, and earnings.

## Non-goals

- A second file URL, a blob copy of the export, or autoplay.
- A change to single-clip export or to the reel branch.
- Dropping the campaigns table or writing a migration.
- Removing project, clip, render, or storage numbers from the dashboard.

## Render Queue

A job with an output file shows a `video` element in that row. The element has native controls, does not autoplay, and its source is the job download URL. Queued, running, failed, and cancelled jobs do not show a player. If the file is missing, the row shows the existing error and no player.

Download stays a link with the `download` attribute.

## File response

`GET /api/renders/{job_id}/download` remains the only file URL. The response is inline and still carries the file name, so the player can play it and the Download link can save it. The path must stay inside the exports directory. Seeking uses that same response. The file is not copied into browser memory.

## Clipping-only surface

Remove these nav items and delete their pages:

- Campaigns
- Analytics & Earnings

The dashboard no longer shows Active Campaigns, Total Views, Estimated Earnings, or Confirmed Earnings.

`GET /api/dashboard` no longer includes `active_campaigns`, `total_views`, `estimated_earnings_usd`, or `confirmed_earnings_usd`.

The dashboard still shows project, clip, and render counts, and the storage readout. The campaigns table stays unused by the UI.

## Tests

- Dashboard response and frontend types omit the four removed fields.
- The shell no longer offers Campaigns or Analytics & Earnings.
- A finished render job renders a `video` element whose source is that job's download URL.
- The existing end-to-end check still finds the Download MP4 link.

## Success criteria

- A completed export can be played in the Render Queue, then downloaded from the same row.
- The nav and dashboard no longer mention campaigns, views, or earnings.
- The dashboard API no longer sends those four fields.
- Project, clip, render, and storage figures still appear.
