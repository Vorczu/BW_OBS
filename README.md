# OBS BW Zoom Effect

Python script for OBS Studio that triggers a cinematic effect on the active scene:
1. Enables a black-and-white filter (desaturation).
2. Restarts and plays the media source named `vscript_bw` (or another name set in options).
3. Performs a smooth 5-second zoom into the selected bottom corner.
4. Automatically returns to the normal view.

## Script File

- `obs_bw_zoom_effect.py`

## Requirements

- OBS Studio with Python scripting support enabled.
- Available color filter (`color_filter_v2` or `color_filter`).
- Existing Media Source named in `media_source_name` (default: `vscript_bw`).

## Installation in OBS

1. Open `Tools -> Scripts`.
2. Click `+` and select `obs_bw_zoom_effect.py`.
3. Configure the script settings in the panel.
4. Optionally assign a hotkey for `VScript BW Zoom - start`.

## Script Settings

- `Media source name to play`: name of the media source to play.
- `Zoom (x)`: zoom strength, for example `1.35`.
- `Zoom in duration (seconds)`: zoom-in duration.
- `Return duration (seconds)`: return-to-normal duration.
- `Zoom corner`: zoom direction.
- Available `Zoom corner` values: `Bottom-right`, `Bottom-left`.

## Running the Effect

1. Script button: `Run effect now`.
2. OBS hotkey: `VScript BW Zoom - start`.

## How It Works

- The script gets the active scene and stores position/scale for all scene items.
- It adds a temporary B/W filter to the scene source (or reuses one with the same name).
- It starts playback of the selected media source using `obs_source_media_restart`.
- It animates scene item transforms to create zoom toward bottom-left or bottom-right.
- After the animation, it restores original transforms and disables/removes the temporary filter.

## Common Issues

1. No audio/media effect.
Solution: check that `media_source_name` exactly matches the source name in OBS.
2. No B/W filter effect.
Solution: ensure OBS has the color filter module available (`obs-filters`).
3. Wrong zoom direction.
Solution: change `Zoom corner` to the desired option and run again.
