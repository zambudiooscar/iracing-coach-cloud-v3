
iRacing Coach - Enterprise Voice Hybrid

This package includes hybrid TTS (ElevenLabs fallback to local pyttsx3 male voice), invite-only registration, Postgres + Redis, Render template and admin invite management.

To test locally:
1. docker compose up --build
2. Create an invite via POST /admin/invite/create
3. Register with POST /register using the invite code
4. Run client simulator with PILOT_ID returned at registration

Env:
- INVITE_STORE_PATH: path for invites (default /data/invite_codes.json)
- ELEVENLABS_API_KEY: optional
