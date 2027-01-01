# Daily Instagram Reel auto-poster (10:00 AM IST)

Posts one episode a day, starting at Episode 5 (rows marked "Complete" are skipped).

## 1. Instagram and Meta setup (once)
1. Switch Instagram to a Professional account (Creator or Business).
2. Create a Facebook Page and link the Instagram account to it.
3. At developers.facebook.com create an app for Instagram content publishing, using the **Facebook Login** setup (needed for direct video upload).
4. In Graph API Explorer, select your app and grant: instagram_basic, instagram_content_publish, pages_show_list, pages_read_engagement, business_management.
5. Exchange that token for a long-lived user token (Access Token Debugger > Extend Access Token).
6. In the Explorer, using the long-lived token, run:
   `me/accounts?fields=name,access_token,instagram_business_account`
   - `instagram_business_account.id` is IG_USER_ID
   - `access_token` (of your Page) is IG_ACCESS_TOKEN
7. Check the Page token in the Debugger to see its expiry.

## 2. GitHub
1. Create a **private** repository and push this folder to its default branch (GitHub Desktop is easiest; include the hidden `.github` folder).
2. Put videos in `videos/`, named exactly as in the "Video File" column. Git rejects files over 100 MB; the website upload stops at 25 MB.
3. Settings > Secrets and variables > Actions: add `IG_USER_ID` and `IG_ACCESS_TOKEN`.
4. Settings > Actions > General > Workflow permissions: Read and write.

## 3. Test
Actions > Daily Instagram Reel > Run workflow with **dry_run ticked**. The log shows the episode and caption.
Unticking it posts immediately; that day's scheduled run is then skipped.

## Notes
- Progress is stored in `state/posted.json`. The spreadsheet Status column is not updated.
- A failed run posts nothing further until the next run; GitHub emails you. Re-run manually with dry_run unticked.
- To pause: Actions > Daily Instagram Reel > ... > Disable workflow.
- Never put the token in a file in the repository.
