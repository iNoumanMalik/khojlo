# Khojlo brand kit

The Khojlo logo is the **K-window**: a dark shop under a gold-and-cream awning, with a glowing gold window whose bars form the letter **k**. The name is set in Fraunces SemiBold, converted to outlines, so no font has to be installed to use these files.

Use the SVG files whenever you can: they stay sharp at any size. The PNGs are exports of the same artwork.

## Colours

| Name | Hex | Used for |
|---|---|---|
| Ink | `#2B2620` | The shop wall, the k bars, the wordmark |
| Gold | `#E3A73D` | The awning |
| Gold deep | `#C98A22` | The edge of the window glow |
| Window light | `#F6D48A` | The centre of the window glow |
| Cream | `#FBF6EE` | The awning's light stripes, page background |

## Folders

| Folder | What is in it |
|---|---|
| [`mark/`](mark/) | The mark on its own (the approved sketch, untouched, a 130 × 140 tile): `khojlo-mark.svg` and PNGs at 512, 1024 and 2048 px wide. |
| [`logo/`](logo/) | The mark with the name, in `svg/` and `png/` (800, 1600 and 3200 px wide). Two layouts, **horizontal** and **stacked**, each in these colourways (see below). |
| [`app-icon/`](app-icon/) | The app icon in three shapes, **rounded**, **square** and **circle**, as SVG and as PNG at 128, 192, 256, 512 and 1024 px. |
| [`favicon/`](favicon/) | The website favicon set: `favicon.ico`, `favicon.svg`, 16 / 32 / 48 / 96 px PNGs and `apple-touch-icon.png` (180 px). Standard web file names are kept on purpose. |
| [`android/`](android/) | The adaptive-icon layers (background and foreground, SVG and 1024 px PNG), the 512 px Google Play icon, and ready-made `launcher-icons/` for old Android versions (square and round, five densities). |
| [`banners/`](banners/) | A social post image (1200 × 630, cream and ink), a slide (1920 × 1080, ink) and a splash screen picture (1080 × 1920, cream). |

### Logo colourways

| File ends with | Looks like | Use it on |
|---|---|---|
| `…-horizontal` / `…-stacked` | Ink name, full shop tile, transparent background | Light and cream backgrounds. The default. |
| `…-on-dark` | Cream name, awning and window with no tile, on an ink background | Ink or dark photo backgrounds |
| `…-horizontal-light-text` | Cream name next to the full tile, transparent background | Dark backgrounds where the tile should stay visible |

## The square and favicon variants

- **Square app icon.** App stores need a square icon, but the sketch tile is slightly taller than wide. In the square version only the awning is widened to reach both edges (stripes 7.7% wider). The window, the k bars, their sizes and spacing are unchanged. iOS and Android apply their own rounding to it.
- **Small favicons.** At 16 and 32 px the favicon shows only the k window (no awning), so it stays readable.

## Where the app uses these files

| Place | Files in the app | Comes from |
|---|---|---|
| Browser tab icon | `frontend/web/favicon.ico`, `favicon.svg` | `favicon/favicon.ico`, `favicon/favicon.svg` |
| iPhone home-screen icon for the website | `frontend/web/apple-touch-icon.png` | `favicon/apple-touch-icon.png` |
| Installable web app icons (`manifest.json`) and web push notification icon | `frontend/web/icons/Icon-192.png`, `Icon-512.png` | `app-icon/png/khojlo-app-icon-rounded-192.png`, `…-512.png` |
| Same, for masked (maskable) icons | `frontend/web/icons/Icon-maskable-192.png`, `Icon-maskable-512.png` | `app-icon/png/khojlo-app-icon-square-192.png`, `…-512.png` |
| Android launcher icons | `frontend/android/app/src/main/res/` | Generated, see below |
| iOS app icons | `frontend/ios/Runner/Assets.xcassets/AppIcon.appiconset/` | Generated, see below |
| Android notification icon (status bar) | `frontend/android/app/src/main/res/drawable/ic_stat_khojlo.xml`; for web push, `frontend/web/icons/notification-badge-96.png` | Drawn from `favicon/favicon.svg`: only the k window, in white on transparent, because Android ignores colours there |
| Launch animation | `frontend/lib/core/ui/splash_overlay.dart` | Drawn in code from the mark's geometry (`mark/khojlo-mark.svg`), so it stays sharp when the animation zooms into the window |
| Logo on shared business cards | `frontend/lib/core/widgets/khojlo_mark.dart` | Drawn in code from `mark/khojlo-mark.svg` |
| Launch screen (before the app has started) | Android: `res/drawable/splash_icon.xml` (Android 12+) and `res/drawable-v23/launch_background.xml`; iOS: `LaunchImage.imageset/` and `Base.lproj/LaunchScreen.storyboard` | Just the ink tile (132 × 142 points), dead centre on cream. It is the first frame of the launch animation, so a slow start waits on the tile instead of a blank screen. Its size is `_tileWidth` in `splash_overlay.dart` |

**Android and iOS icons are generated** by [`flutter_launcher_icons`](https://pub.dev/packages/flutter_launcher_icons). Its settings are at the bottom of `frontend/pubspec.yaml` and point straight at this folder:

- iOS and old Android icons: `app-icon/png/khojlo-app-icon-square-1024.png`
- Android adaptive icon: `android/khojlo-adaptive-icon-background-1024.png` and `android/khojlo-adaptive-icon-foreground-1024.png`

To regenerate them after changing a source file:

```bash
cd frontend
dart run flutter_launcher_icons
```

Not used by the app yet, but kept for you: `logo/` (for the website, slides and the report), `banners/`, `android/khojlo-play-store-icon-512.png` (upload it on the Play Console), `app-icon/` circle and rounded shapes, and `mark/`.

## If the logo changes again

1. Replace the master files here (start with the SVGs), keeping the file names.
2. Copy the web files again as listed in the table above.
3. Run `dart run flutter_launcher_icons` in `frontend/`.
4. Update the splash drawing in `frontend/lib/core/ui/splash_overlay.dart` if the mark itself changed. If the tile's shape or size changed, also redraw the launch screen files from the table above and keep `_tileWidth` in step with them. Update `khojlo_mark.dart` the same way, and redraw the notification icons if the window or the k changed.
