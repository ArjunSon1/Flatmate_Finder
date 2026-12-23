# Email setup

The live site sends email over HTTPS, because Render's free plan blocks the normal email ports.
Enter every value in Render's dashboard. Never commit them or paste them in chat.

## Option A: Gmail (recommended)

1. Create a new Gmail account used only for this app.
2. In [Google Cloud Console](https://console.cloud.google.com/), signed in as that account,
   create a project and enable the **Gmail API**.
3. Set up the OAuth consent screen: user type **External**.
4. Set the publishing status to **In production**. In "Testing", the token stops working after
   7 days. Google will show an "unverified app" warning, which is fine for your own account.
5. Create an OAuth client of type **Web application** with this redirect address:
   `https://developers.google.com/oauthplayground`
6. Open the [OAuth Playground](https://developers.google.com/oauthplayground/). In its settings
   (gear icon), tick **Use your own OAuth credentials** and enter the client ID and secret.
7. In step 1 of the Playground, enter the scope `https://www.googleapis.com/auth/gmail.send`,
   authorize with the new Gmail account, then exchange the code for tokens.
8. In Render, set:
   - `EMAIL_PROVIDER` = `gmail`
   - `EMAIL_FROM` = the new Gmail address
   - `GMAIL_CLIENT_ID`, `GMAIL_CLIENT_SECRET`, `GMAIL_REFRESH_TOKEN`

## Option B: Brevo (faster to set up)

Brevo replaces gmail.com senders with its own address, so emails land in spam more often.

1. Create a Brevo account, verify the sender address and create an API key.
2. In Render, set `EMAIL_PROVIDER` = `brevo`, `EMAIL_FROM` and `BREVO_API_KEY`.
