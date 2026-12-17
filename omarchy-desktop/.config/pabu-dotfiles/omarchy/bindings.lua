-- SUPER+SHIFT+D normally opens Docker. Replace it with the dock.
hl.unbind("SUPER + SHIFT + D")
o.bind("SUPER + SHIFT + D", "Dock", "omarchy-shell -q rosakodu.dock toggleReveal")

-- SUPER+RETURN opens the Herdr app instead of the default terminal. Herdr has
-- no `-e <command>` mode, so xdg-terminal-exec keeps using an installed
-- terminal emulator for Omarchy menus and TUI launchers.
hl.unbind("SUPER + RETURN")
o.bind("SUPER + RETURN", "Herdr", "herdr-app")

-- SUPER+Q closes the focused window only after it is held, like Vorssaint's
-- Delayed Quit (Cmd+Q) on macOS. The pabu.hold-to-quit shell plugin shows a
-- progress bar; releasing Q early cancels. SUPER+W still closes at once.
-- Hold time in milliseconds, 250 to 2000. 800 is Vorssaint's default.
local hold_to_quit_ms = 800
-- The window is taken from hyprctl at the press, not from the shell, whose
-- idea of the focused window can lag behind.
local hold_to_quit_start = "omarchy-shell -q pabu.hold-to-quit start " .. hold_to_quit_ms
  .. [[ "$(hyprctl activewindow -j | jq -r '.address // empty')"]]
hl.unbind("SUPER + Q")
o.bind_hold("SUPER + Q", "Hold to close window", hold_to_quit_start,
  "Cancel hold to close window", "omarchy-shell -q pabu.hold-to-quit cancel")
