# Fennark Posting

Publishes the six daily image-post packages created by the ChatGPT brand workflows.

## Daily pipeline

ChatGPT generates one independent image and one caption per brand/slot, then commits the package to the public `rutujdhodapkar/Storage` repository:

`fennark-posts/YYYY-MM-DD/HH0000-page-N-brand/`

Each package must contain:
- `image.png`
- `caption.txt`
- `post.json`

The publisher workflows below consume exactly one package each. They do not generate images, edit Storage, or commit run logs back into this repository.

| Brand | Package generated (IST) | GitHub publisher runs (IST) |
|---|---:|---:|
| DevCraft by Fennark | 08:00 | 09:00 |
| Works by Fennark | 09:00 | 10:00 |
| SourceYard by Fennark | 10:00 | 11:00 |
| DevCraft by Fennark | 15:00 | 17:00 |
| Works by Fennark | 16:00 | 18:00 |
| SourceYard by Fennark | 17:00 | 19:00 |

GitHub Actions cron uses UTC; each workflow has its own schedule and concurrency group. No workflow shares a publishing job or package path with another slot.

## Required GitHub Actions secrets

Configure under **Settings → Secrets and variables → Actions → Secrets**:

- `BUFFER_API_KEY`: Buffer API key with `assets:write` and `assets:read` scopes. Keep it in GitHub Secrets; never commit it.
  
## Required repository variables

Configure under **Settings → Secrets and variables → Actions → Variables**:

- `BUFFER_ORGANIZATION_ID`
- `BUFFER_CHANNEL_DEVCRAFT`
- `BUFFER_CHANNEL_WORKS`
- `BUFFER_CHANNEL_SOURCEYARD`

## Publishing behavior

Each workflow checks out the public Storage repository, validates only its own dated package, asks Buffer's upload service to import the public image URL, waits for the asset to be ready if necessary, and creates one image post for the matching channel.

Posts are added to the matching Buffer channel's queue (`addToQueue`). Buffer's configured queue schedule determines the final publication time. The GitHub workflow execution times above are not a guarantee that LinkedIn publishes at that exact minute.

## Manual validation

Use **Actions → the specific publisher workflow → Run workflow** and leave `dry_run` enabled. This validates that the expected package exists and contains a caption and image without calling Buffer. Disable `dry_run` only when you intentionally want to create a Buffer post.

## Notes

- Images are uploaded from stable raw GitHub URLs; no browser upload is involved.
- The previous all-pages generator workflow and its outdated Buffer media-upload implementation have been retired.
- ChatGPT asset-generation schedules must run before their corresponding publisher workflow. Missing packages fail loudly rather than silently publishing an empty post.
