# Fennark Posting

Automated LinkedIn campaign generation and scheduling for DevCraft, Works and SourceYard by Fennark.

## Target and cadence
- Audience: Indian engineering and coding students.
- Growth targets: 10,000 relevant website users and 50,000 post impressions. Targets only; measure actuals.
- Image cadence: 2 posts/day, approximately 60/month.
- Brand rotation: deterministic rotation across all three pages, targeting roughly 20 posts per brand per 30-day month.
- Slots: 09:00 and 17:00 Asia/Kolkata. Buffer's channel queue settings determine the actual publish times.

## Pipeline
GitHub Actions calls Gemini to generate one independent 16:9 image and a post package (caption, brand URL, CTA, hashtags, alt text and metadata), commits it to public Storage, then queues the image post in Buffer.

## Required GitHub Actions secrets
- GEMINI_API_KEY — Google AI Studio / Gemini API key.
- STORAGE_GITHUB_TOKEN — fine-grained token with Contents: Read and write on rutujdhodapkar/Storage.
- BUFFER_API_KEY — Buffer API key with asset and post creation scopes.

## Required repository variables
- BUFFER_ORGANIZATION_ID
- BUFFER_CHANNEL_DEVCRAFT
- BUFFER_CHANNEL_WORKS
- BUFFER_CHANNEL_SOURCEYARD

## Brand positioning
See BRAND-POSITIONING.md for the purpose, LinkedIn About copy, audience and content pillars for each brand.

## Safety and operation
- Scheduled runs queue posts; manual runs default to dry-run.
- Never commit API keys.
- Missing secrets, generation failures or missing image payloads fail the run.
- Review generated captions and imagery before enabling live manual runs.
- Buffer queue availability and channel capabilities affect scheduling.
