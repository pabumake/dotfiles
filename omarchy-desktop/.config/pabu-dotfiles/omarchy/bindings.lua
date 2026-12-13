-- SUPER+SHIFT+D normally opens Docker. Replace it with the dock.
hl.unbind("SUPER + SHIFT + D")
o.bind("SUPER + SHIFT + D", "Dock", "omarchy-shell -q rosakodu.dock toggleReveal")

-- SUPER+RETURN opens the Herdr app instead of the default terminal. Herdr has
-- no `-e <command>` mode, so xdg-terminal-exec keeps using an installed
-- terminal emulator for Omarchy menus and TUI launchers.
hl.unbind("SUPER + RETURN")
o.bind("SUPER + RETURN", "Herdr", "herdr-app")
