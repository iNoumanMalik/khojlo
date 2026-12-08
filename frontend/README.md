# Khojlo app (Flutter)

The Khojlo mobile and web app: Flutter + Riverpod, using the `material_ui` and `cupertino_ui`
packages (Flutter 3.47+). Setup, running on a phone, maps and push notifications are in the
[root README](../README.md); private settings (`dart_defines.json`) are in
[docs/team_setup.md](../docs/team_setup.md).

```bash
flutter pub get
flutter run --dart-define-from-file=dart_defines.json   # add -d chrome for the web
flutter analyze                                         # keep it at zero issues
flutter test
```

Code layout: `lib/core/` (theme, widgets, models, network, router, activity tracker) and
`lib/features/<area>/` (data, providers and screens per feature).
