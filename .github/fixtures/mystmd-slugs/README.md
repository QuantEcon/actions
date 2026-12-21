# mystmd-slugs fixture

A mystmd site whose page names each test one of mystmd's rules for a page's slug, the path it
serves the page at (#402). `preview-netlify`, `preview-cloudflare` and `preview-workers` link a
changed lecture at its slug with `engine: mystmd`, and work the slug out themselves, in
`scripts/preview-comment.cjs`, so the action harness
([`.github/workflows/test-actions-build.yml`](../../workflows/test-actions-build.yml)) checks that
rule against a real build.

`build-mystmd` copies this folder twice, as it is and with `folders: true`, builds each with
`build-lectures` and upstream mystmd, and runs `preview-comment.cjs toc-select` on every page, as
the deploy's change detection does. Each page must be written at the link it is given, as
`<link>/index.html` in `_build/html`, with its own `Slug check:` line on it, and the build must
write no page that is not linked: `___.md`, whose name gives no slug, gets neither a page nor a
link. With `folders: true`, neither does `part/___.md`, whose slug's own part is empty: its folder,
`part/`, is `part/index.md`'s page. A folder whose name gives no slug, as `___/a.md` would have,
fails mystmd 1.13.0's build, so this site has none.

`myst.yml` says beside each page which rule it tests. This README is not in the toc, so it is
not a page.
