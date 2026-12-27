# Storage setup

Both services have a free plan. Enter every value in Render's dashboard. Never commit them.

## Photos: Cloudinary

Members cannot finish their profile until this works, because a profile needs a photo.

1. Create a free account at [cloudinary.com](https://cloudinary.com/). Do not add a card.
2. Open the API keys page in the settings.
3. In Render, set:
   - `IMAGE_STORE` = `cloudinary`
   - `CLOUDINARY_CLOUD_NAME`, `CLOUDINARY_API_KEY`, `CLOUDINARY_API_SECRET`

## ID files: Supabase (optional)

Without this, set `ID_STORE` to `disabled`. ID upload is then off and everything else works.

1. Create a free project at [supabase.com](https://supabase.com/), in the Singapore region.
2. In Storage, create a bucket named `id-files`. **Keep it private.**
3. In the project's API settings, copy the project URL and a **secret** key.
4. In Render, set:
   - `ID_STORE` = `supabase`
   - `SUPABASE_URL`, `SUPABASE_SECRET_KEY`

Supabase pauses free projects after about a week without activity. ID upload then says "try again
later". Resume the project in Supabase's dashboard.
