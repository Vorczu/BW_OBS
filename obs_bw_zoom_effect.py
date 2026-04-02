import time
import obspython as obs


FILTER_NAME = "__vscript_bw_temp_filter__"
FILTER_IDS = ("color_filter_v2", "color_filter")
TICK_INTERVAL_MS = 16


media_source_name = "vscript_bw"
zoom_factor = 1.35
zoom_in_duration = 5.0
zoom_out_duration = 2.0
zoom_corner = "bottom_right"


hotkey_id = obs.OBS_INVALID_HOTKEY_ID
effect_running = False
phase = "idle"
phase_start_time = 0.0

scene_source_ref = None
scene_ref = None
created_temp_filter = False
item_states = []
canvas_width = 1920.0
canvas_height = 1080.0


def script_description():
    return (
        "Effect for the active scene:\n"
        "1) enables a black-and-white filter,\n"
        "2) plays the media source named 'vscript_bw',\n"
        "3) performs a slow zoom into the selected bottom corner,\n"
        "4) returns to the normal view.\n\n"
        "You can run the effect with the button below or with a hotkey."
    )


def script_defaults(settings):
    obs.obs_data_set_default_string(settings, "media_source_name", "vscript_bw")
    obs.obs_data_set_default_double(settings, "zoom_factor", 1.35)
    obs.obs_data_set_default_double(settings, "zoom_in_duration", 5.0)
    obs.obs_data_set_default_double(settings, "zoom_out_duration", 2.0)
    obs.obs_data_set_default_string(settings, "zoom_corner", "bottom_right")


def script_properties():
    props = obs.obs_properties_create()
    obs.obs_properties_add_text(
        props,
        "media_source_name",
        "Media source name to play",
        obs.OBS_TEXT_DEFAULT,
    )
    obs.obs_properties_add_float_slider(props, "zoom_factor", "Zoom (x)", 1.05, 3.00, 0.01)
    obs.obs_properties_add_float_slider(
        props, "zoom_in_duration", "Zoom in duration (seconds)", 0.5, 30.0, 0.1
    )
    obs.obs_properties_add_float_slider(
        props, "zoom_out_duration", "Return duration (seconds)", 0.2, 30.0, 0.1
    )
    corner_prop = obs.obs_properties_add_list(
        props,
        "zoom_corner",
        "Zoom corner",
        obs.OBS_COMBO_TYPE_LIST,
        obs.OBS_COMBO_FORMAT_STRING,
    )
    obs.obs_property_list_add_string(corner_prop, "Bottom-right", "bottom_right")
    obs.obs_property_list_add_string(corner_prop, "Bottom-left", "bottom_left")
    obs.obs_properties_add_button(props, "run_now", "Run effect now", _on_run_button_clicked)
    return props


def script_update(settings):
    global media_source_name
    global zoom_factor
    global zoom_in_duration
    global zoom_out_duration
    global zoom_corner

    media_source_name = obs.obs_data_get_string(settings, "media_source_name")
    zoom_factor = max(1.01, obs.obs_data_get_double(settings, "zoom_factor"))
    zoom_in_duration = max(0.1, obs.obs_data_get_double(settings, "zoom_in_duration"))
    zoom_out_duration = max(0.1, obs.obs_data_get_double(settings, "zoom_out_duration"))
    selected_corner = obs.obs_data_get_string(settings, "zoom_corner")
    zoom_corner = selected_corner if selected_corner in ("bottom_right", "bottom_left") else "bottom_right"


def script_load(settings):
    global hotkey_id

    hotkey_id = obs.obs_hotkey_register_frontend(
        "vscript_bw_zoom_start",
        "VScript BW Zoom - start",
        _on_hotkey,
    )
    hotkey_saved = obs.obs_data_get_array(settings, "vscript_bw_zoom_start")
    obs.obs_hotkey_load(hotkey_id, hotkey_saved)
    obs.obs_data_array_release(hotkey_saved)


def script_save(settings):
    hotkey_saved = obs.obs_hotkey_save(hotkey_id)
    obs.obs_data_set_array(settings, "vscript_bw_zoom_start", hotkey_saved)
    obs.obs_data_array_release(hotkey_saved)


def script_unload():
    _stop_effect()


def _on_hotkey(pressed):
    if pressed:
        _start_effect()


def _on_run_button_clicked(props, prop):
    _start_effect()
    return True


def _start_effect():
    global effect_running
    global phase
    global phase_start_time
    global scene_source_ref
    global scene_ref
    global created_temp_filter
    global item_states
    global canvas_width
    global canvas_height

    if effect_running:
        _stop_effect()

    scene_source_ref = obs.obs_frontend_get_current_scene()
    if scene_source_ref is None:
        obs.script_log(obs.LOG_WARNING, "Could not get the active scene.")
        return

    scene_ref = obs.obs_scene_from_source(scene_source_ref)
    if scene_ref is None:
        obs.script_log(obs.LOG_WARNING, "Active scene is unavailable.")
        obs.obs_source_release(scene_source_ref)
        scene_source_ref = None
        return

    item_states = _capture_scene_items(scene_ref)
    canvas_width, canvas_height = _get_canvas_size(scene_source_ref)

    created_temp_filter = _enable_bw_filter(scene_source_ref)
    _restart_media_source(media_source_name)

    effect_running = True
    phase = "zoom_in"
    phase_start_time = time.monotonic()
    obs.timer_remove(_animation_tick)
    obs.timer_add(_animation_tick, TICK_INTERVAL_MS)


def _stop_effect():
    global effect_running
    global phase
    global phase_start_time
    global scene_source_ref
    global scene_ref
    global created_temp_filter
    global item_states

    obs.timer_remove(_animation_tick)

    if scene_ref is not None and item_states:
        _restore_scene_items()

    if scene_source_ref is not None:
        _disable_bw_filter(scene_source_ref, created_temp_filter)
        obs.obs_source_release(scene_source_ref)

    effect_running = False
    phase = "idle"
    phase_start_time = 0.0
    scene_source_ref = None
    scene_ref = None
    created_temp_filter = False
    item_states = []


def _animation_tick():
    global phase
    global phase_start_time

    if not effect_running:
        obs.timer_remove(_animation_tick)
        return

    now = time.monotonic()

    if phase == "zoom_in":
        progress = (now - phase_start_time) / max(zoom_in_duration, 0.001)
        if progress >= 1.0:
            progress = 1.0
        _apply_zoom(progress)
        if progress >= 1.0:
            phase = "zoom_out"
            phase_start_time = now
        return

    if phase == "zoom_out":
        progress = (now - phase_start_time) / max(zoom_out_duration, 0.001)
        if progress >= 1.0:
            progress = 1.0
        _apply_zoom(1.0 - progress)
        if progress >= 1.0:
            _stop_effect()


def _capture_scene_items(scene):
    states = []
    items = obs.obs_scene_enum_items(scene)
    if items is None:
        return states

    for item in items:
        pos = obs.vec2()
        scale = obs.vec2()
        obs.obs_sceneitem_get_pos(item, pos)
        obs.obs_sceneitem_get_scale(item, scale)
        states.append(
            {
                "id": obs.obs_sceneitem_get_id(item),
                "pos_x": float(pos.x),
                "pos_y": float(pos.y),
                "scale_x": float(scale.x),
                "scale_y": float(scale.y),
            }
        )

    obs.sceneitem_list_release(items)
    return states


def _restore_scene_items():
    for state in item_states:
        item = obs.obs_scene_find_sceneitem_by_id(scene_ref, state["id"])
        if item is None:
            continue

        pos = obs.vec2()
        scale = obs.vec2()
        pos.x = state["pos_x"]
        pos.y = state["pos_y"]
        scale.x = state["scale_x"]
        scale.y = state["scale_y"]
        obs.obs_sceneitem_set_pos(item, pos)
        obs.obs_sceneitem_set_scale(item, scale)


def _apply_zoom(amount):
    if scene_ref is None:
        return

    amount = _clamp(amount, 0.0, 1.0)
    eased = _ease_in_out(amount)
    factor = 1.0 + (zoom_factor - 1.0) * eased
    anchor_x = canvas_width if zoom_corner == "bottom_right" else 0.0

    for state in item_states:
        item = obs.obs_scene_find_sceneitem_by_id(scene_ref, state["id"])
        if item is None:
            continue

        pos = obs.vec2()
        scale = obs.vec2()

        pos.x = anchor_x + (state["pos_x"] - anchor_x) * factor
        pos.y = canvas_height + (state["pos_y"] - canvas_height) * factor
        scale.x = state["scale_x"] * factor
        scale.y = state["scale_y"] * factor

        obs.obs_sceneitem_set_pos(item, pos)
        obs.obs_sceneitem_set_scale(item, scale)


def _enable_bw_filter(scene_source):
    filter_source = obs.obs_source_get_filter_by_name(scene_source, FILTER_NAME)
    created_here = False

    if filter_source is None:
        settings = obs.obs_data_create()
        obs.obs_data_set_double(settings, "saturation", -1.0)

        for filter_id in FILTER_IDS:
            filter_source = obs.obs_source_create(filter_id, FILTER_NAME, settings, None)
            if filter_source is not None:
                obs.obs_source_filter_add(scene_source, filter_source)
                created_here = True
                break

        obs.obs_data_release(settings)

    if filter_source is None:
        obs.script_log(
            obs.LOG_WARNING,
            "Failed to create B/W filter. Check if obs-filters plugin is enabled.",
        )
        return False

    obs.obs_source_set_enabled(filter_source, True)
    obs.obs_source_release(filter_source)
    return created_here


def _disable_bw_filter(scene_source, remove_filter):
    filter_source = obs.obs_source_get_filter_by_name(scene_source, FILTER_NAME)
    if filter_source is None:
        return

    if remove_filter:
        obs.obs_source_filter_remove(scene_source, filter_source)
    else:
        obs.obs_source_set_enabled(filter_source, False)

    obs.obs_source_release(filter_source)


def _restart_media_source(source_name):
    source = obs.obs_get_source_by_name(source_name)
    if source is None:
        obs.script_log(obs.LOG_WARNING, "Media source not found: %s" % source_name)
        return

    obs.obs_source_media_restart(source)
    obs.obs_source_media_play_pause(source, False)
    obs.obs_source_release(source)


def _get_canvas_size(scene_source):
    ovi = obs.obs_video_info()
    if obs.obs_get_video_info(ovi):
        return float(ovi.base_width), float(ovi.base_height)

    width = obs.obs_source_get_width(scene_source)
    height = obs.obs_source_get_height(scene_source)
    if width > 0 and height > 0:
        return float(width), float(height)

    return 1920.0, 1080.0


def _clamp(value, min_v, max_v):
    return max(min_v, min(max_v, value))


def _ease_in_out(t):
    return t * t * (3.0 - 2.0 * t)
