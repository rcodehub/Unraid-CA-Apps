My Unraid Community Apps Repo

Templates for Unraid Community Applications live in `templates/` (`<app>.xml` and `<app>.png`).

## How templates get here

**Pulled (no tokens):** the apps listed in `apps.json` are copied by the *Pull app templates*
workflow every 3 hours, or right away with Actions → Pull app templates → Run workflow. It
takes the template and icon from each app's **latest GitHub release** (never unreleased work),
sets `<Date>` to the release date and points `<TemplateURL>` and `<Icon>` here. The app
repositories need no secrets; this repository uses its own built-in token.

To add an app, add an entry to `apps.json`:

```json
{"name": "my-app", "repo": "rcodehub/my-app", "template": "unraid/my-My-App.xml", "icon": "unraid/icon.png"}
```

`name` is the file name here (lower case), `template` and `icon` are paths in the app's
repository. The app needs at least one GitHub release. An app whose publish workflow fills in
the template (build number, recent changes) attaches the finished file to each release and adds
`"asset": "unraid-template.xml"` (the attached file's name); it is then used instead of the
repository's copy. `<Date>`, `<TemplateURL>` and `<Icon>` are always set here.

**Committed directly (third-party apps):** templates for apps that aren't mine, using the
upstream image unchanged, are edited by hand in `templates/` and aren't in `apps.json`:
`immich-folderautoalbums`, and `torqvoice` with its database `torqvoice-db`.

**Pushed (older apps):** some apps still push their template here from their own workflow with
a `CA_REPO_TOKEN` secret. They can move to `apps.json` once their releases carry the finished
template.
