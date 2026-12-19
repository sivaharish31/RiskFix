# Pre-publish checklist

**NEVER PASTE THIS FILE ANYWHERE.** It names the words that must not appear in published
content, which is exactly why it lives apart from the posts. Copy from `social.md`,
`social-team.md` or `article.md` only.

Run the scan below before every publish and again on the final captions file. It must print
nothing.

```powershell
Select-String -Path content\*.md -Pattern 'hack|student' -Exclude CHECKLIST.md
```

## Every item that is published

- [ ] The banned word is absent from every title, body, hashtag, image alt text, screenshot
      filename, video title, description, tags, chapter names, thumbnail text and **spoken
      words**. Rule details are in issue #15
- [ ] No event-style or education-themed hashtags
- [ ] Framed as an engineering idea and result: not an event, not a competition, not a team of
      students
- [ ] Everything in English and publicly linkable. A Google Drive link is not acceptable for the
      article or the video
- [ ] All data labelled **demo data**, on screen and in text. Nothing presented as real audit
      evidence
- [ ] The demo is described as running on the **H2 profile**, locally. Nothing claims a
      hosted deployment
- [ ] No API key, `.env` content or `application.properties` anywhere: not in a code snippet,
      not in a terminal in frame, not in a screenshot

## Posts

- [ ] LinkedIn under 800 characters, hashtags on the last line
- [ ] Repo link in the LinkedIn **main post**, not a comment
- [ ] Article URL and the Hindsight repo link in the first comment
- [ ] Code.in tagged
- [ ] Reddit submitted as a **Link** post
- [ ] Re-read the content guide for any change to the constraints above

## Article

- [ ] Published on a public platform; opened in a private window while logged out
- [ ] Real screenshot of the memory on/off comparison added, filename and alt text scanned
- [ ] Screenshots retaken after the Phase 2 screens landed: the files from 17 December show the
      old UI

## Video

- [ ] Uploaded public on YouTube; opened logged out
- [ ] Auto-generated captions **read in full** before going public
- [ ] Title, description, tags and chapter names scanned
- [ ] Every frame checked for a terminal showing `.env` or a key
