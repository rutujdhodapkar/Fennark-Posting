# Fennark Posting

Daily content and LinkedIn scheduling automation for the three Fennark pages.

## Schedule
- Runs daily at 19:30 UTC (01:00 Asia/Kolkata).
- Generates one distinct LinkedIn visual and one post per page.
- Includes each brand's website link and relevant hashtags.
- Uploads media to Buffer, then schedules posts through Buffer.

## Required GitHub Actions secrets
Configure these under **Settings → Secrets and variables → Actions**:

- `BUFFER_API_KEY`: a newly rotated Buffer API key. Do not commit credentials.
- `OPENAI_API_KEY`: OpenAI API key used for text and image generation.

## Required repository variables
Configure these under **Settings → Secrets and variables → Actions → Variables**:

- `BUFFER_ORGANIZATION_ID`: Buffer organization ID.
- `BUFFER_CHANNEL_DEVCRAFT`: LinkedIn channel ID for DevCraft by Fennark.
- `BUFFER_CHANNEL_WORKS`: LinkedIn channel ID for Works by Fennark.
- `BUFFER_CHANNEL_SOURCEYARD`: LinkedIn channel ID for SourceYard by Fennark.

## Safety
The workflow refuses to schedule unless required secrets and channel IDs exist. It schedules posts in Buffer; Buffer publishes them at the scheduled time.

The API key previously pasted into chat must be revoked and replaced before enabling the workflow.
