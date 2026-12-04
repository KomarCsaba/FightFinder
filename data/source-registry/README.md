# Source registry

One YAML file per gym data source, reviewed before the source is enabled
(`data_sources.usage_permitted = true`). Template:

```yaml
gym: example-gym-slug
url: https://example.com/orarend
kind: html            # html | js_html | pdf | image | spreadsheet | csv | api
adapter: example_gym  # key in app/collectors/adapters
terms_reviewed_on: 2026-01-01
robots_txt_allows: true
permission: public timetable, no login; contacted gym on 2026-01-01
max_frequency: daily
notes: ""
```

No real sources are registered yet.
