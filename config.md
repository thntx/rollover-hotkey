# Rollover Hotkey

- `increase_shortcut`: key that adds 1 hour to the day reset time. Default `<`.
- `decrease_shortcut`: key that subtracts 1 hour. Default `>` (Shift+`<`).
- `default_rollover`: the "home" reset hour (0-23). Auto-filled with your current
  value on first run. Change it here to set your own default.
- `reset_on_review_end`: when `true`, the reset time returns to `default_rollover`
  every time you leave the reviewer.
- `auto_extend_on_reviews`: when `true`, entering the reviewer arms a one-shot
  timer that fires exactly when only `threshold` minutes are left before the day
  ends; at that moment the reset time is bumped +1 hour so intraday cards don't
  roll over to tomorrow, and the timer re-arms for the next boundary (~1h later).
  Leaving or finishing reviews cancels the timer.
- `extend_threshold_minutes`: threshold in minutes (default 10). The "Detect from
  decks" button in the settings dialog fills this with the largest learning /
  relearning step found across your deck presets.
