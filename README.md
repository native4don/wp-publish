# wp-publish

Publish Markdown pages to a WordPress site through its REST API.

- Each page is listed in a `pages.yml` beside the documents: the file, its slug, its language, a shared key for its translations, and an optional parent page.
- Signs in with a WordPress Application Password kept in a credential file readable only by you.
- Runs as a dry run unless told to publish.
- Records each published page's id by key and language in `published.yml`, ready for pairing translations later.

## Importing posts

`wp-import-posts POSTS_YML --credentials FILE [--publish]` imports HTML post files as posts.

- Each post is listed in a `posts.yml` beside the files: the file, its slug, and optionally its status (draft unless set), date, tags, categories, and the pictures it uses (each a local file and the address the post body uses for it).
- Each post file starts with a front matter block holding its title and date, followed by its HTML body.
- Pictures are uploaded to the media library, and the post body is pointed at the new copies. A picture already there is reused only when both its file name and its file size match, since different pictures can share a name.
- Each upload is recorded in `uploaded.yml` beside `posts.yml`, so a re-run reuses it instead of uploading again.
- Tags and categories are found by name, or created.
- A post already on the site, found by slug, is left alone, so a re-run never overwrites edits made in WordPress.
- Square-bracket text in a post is listed in the report but does not stop the import.
- Runs as a dry run unless told to publish.

MIT License.
